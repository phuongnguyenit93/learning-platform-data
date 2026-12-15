# User, Credential, and User Profile

In Keycloak, a **user** is the account or identity representation; a **credential** is the information used to prove identity during authentication; and a **user profile** is the set of profile attributes together with the rules for managing them. These three concepts are closely related but do not replace one another.

For example, learner An has an account in the `learning` realm, has registered a password and an OTP method, and has a display name and preferred language. Changing the display name is not changing the password. Deleting a credential is not deleting the account. And the fact that an account has an email address does not by itself prove that the person logging in controls that mailbox.

## 1. Three layers within the same identity

| Concept | Question answered | Example |
|---|---|---|
| User | Which account is this within the management scope? | An's account in realm `learning` |
| Credential | What evidence is used to authenticate the subject? | Password, OTP, WebAuthn public key credential |
| User profile | What do we know about the account and how are those attributes managed? | Full name, email, employee code, preferred language |

```mermaid
flowchart TB
    R[Realm learning] --> U[User An]
    U --> I[Account identifier and status]
    U --> C[Registered credentials]
    U --> P[Profile attribute values]
    S[Realm User Profile configuration] --> P
    C --> PW[Password]
    C --> OTP[OTP]
    C --> WA[WebAuthn if used]
```

This diagram is a conceptual model, not a database table schema. For users linked to external sources, where data is stored and how credentials are verified depend on the provider and integration configuration.

## 2. A user is a principal with its own lifecycle

A user belongs to a realm context and has an internal identifier. A user can be created manually, through self-registration, through automation workflows, or appear via configured identity source integration.

Information to distinguish when looking at an account:

- **Identifier:** the key that helps the system reference the exact account.
- **Login/display information:** username, email, and full name according to realm policy.
- **Status:** whether the account is enabled and whether additional actions must be completed.
- **Relationships:** group membership, role mappings, or links to external identities.
- **Credentials:** registered methods or sources capable of authenticating the user.

Two accounts displaying the same name "Nguyễn An" can still be two different subjects. Likewise, one person in two realms is not automatically one shared user simply because their username or email is identical.

In OIDC applications, the subject identifier must be interpreted together with the issuer. Display names should not be used as keys to link business records. When choosing `sub` for linking, consider the issuing source and how the system configures subjects. [OpenID Connect Core — Subject Identifier](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

### An account does not necessarily have a local password

A newly created user may not yet have sufficient credentials to complete a login flow. A user logging in through an enterprise IdP also does not necessarily have a password managed locally by Keycloak.

Therefore, "does the user exist?" is different from "which methods can the user authenticate with?". If a user only logs in through an external IdP, a password reset request in Keycloak may not affect their upstream enterprise password.

## 3. Credentials are authentication material, not profile data

Credentials are tied to proving identity. Each type has a different verification mechanism and protection requirement.

| Type | How to understand it | What to distinguish |
|---|---|---|
| Password | Secret supplied by the user, verified via the credential management mechanism | Not a profile field that can be read back for display |
| OTP | Evidence generated from configuration and a secret used for the OTP algorithm | The displayed code and the underlying secret generating it are two different things |
| WebAuthn/passkey | Authentication based on a key pair and an appropriate authenticator | Keycloak uses public key data to verify; the private key resides with the authenticator/passkey ecosystem |

### Password

In local password management, the system stores password verification data using an appropriate hashing mechanism and does not need to provide administrators with a feature to view the original password. When a password is forgotten, the proper workflow is resetting it after appropriate verification, rather than "decrypting the password to send it back."

Algorithms, parameters, and password policies must follow configuration, version, and deployment requirements. Do not hardcode a default algorithm into the conceptual model because defaults can change.

### OTP

With TOTP, the code depends on time and a secret shared between the generator and the verifier. Therefore, exposing the setup secret is more dangerous than merely seeing a single expired code. Never put the secret or setup key into the user profile, tokens, or support logs. [RFC 6238 — TOTP principles](https://www.rfc-editor.org/rfc/rfc6238).

Having both a password and a registered OTP on an account is not enough to conclude that every login enforces two factors. The authentication flow also determines which factors are required, substituted, or skipped under each condition.

### WebAuthn

WebAuthn uses a public key credential within a relying party context. During authentication, the authenticator produces cryptographic proof for the server to verify. A label such as "Backup key" only helps the user recognize the credential; that label is not a secret key and does not grant authentication capability. [W3C Web Authentication — public key credential model](https://www.w3.org/TR/webauthn-2/).

A user may have multiple methods or multiple supported credentials, such as a primary passkey and a fallback method. You must distinguish **registering** a credential from **using** it in a specific authentication attempt.

## 4. User profile has both values and a management schema

"An's profile" consists of concrete values such as name and preferred language. "The realm's User Profile configuration" is the shared rule set describing which attributes are managed, required conditions, validation, and read/write permissions across supported contexts. Keycloak applies this model across profile flows such as registration, account updates, and administration. [Keycloak — User Profile](https://www.keycloak.org/docs/latest/server_admin/#_user-profile).

Example of **illustrative data**, not an import file or a User Profile configuration that can be applied directly:

```json
{
  "realm": "learning",
  "userReference": "user-7f3a",
  "profileValues": {
    "firstName": "An",
    "lastName": "Nguyễn",
    "email": "an@example.com",
    "preferredLanguage": "vi",
    "employeeCode": "EMP-1042"
  },
  "registeredCredentialTypes": ["password", "otp"]
}
```

The example lists only credential type names to illustrate the model. It contains no passwords, OTP secrets, credential exports, or tokens.

An attribute design for this system could look like:

| Attribute | Who updates it in the example design? | Necessary checks |
|---|---|---|
| Display name | User or authorized administrator | Length limits and appropriate character rules |
| Preferred language | User | Accept only the supported code set |
| Employee code | Sync process from the HR system | Do not allow users to self-edit; validate format and source |
| Email | According to account policy | Syntax validation and mailbox ownership verification workflow |

This is a design choice, not the default attribute set or permissions of every realm.

### Validation does not equal real-world verification

A syntactically valid email may still be unverified. An employee code matching the `EMP-1042` pattern may still not belong to the person claiming it. Value validation answers only part of the question; verifying the source and update workflow answers the rest.

Similarly, an attribute named `department=finance` is not by itself evidence that the user belongs to the finance department if the user has permission to edit it themselves. The trustworthiness of an attribute depends on who provides it, who may edit it, and how it is verified.

### Managed and unmanaged attributes

Attributes declared in the User Profile configuration can be governed by explicit rules. Undeclared attributes are subject to the realm's unmanaged attributes policy. Check the active policy rather than assuming that sending an extra field through the API will automatically store or display it.

Adding validation or changing required attributes can also affect existing accounts. In the example, if `employeeCode` is newly required for all learners, individuals without an employee code may be unable to complete profile flows. Attribute requirements must accurately reflect the user population and usage context.

## 5. Roles, claims, and profiles are not the same type of data

Roles and groups represent relationships in the authorization/management model. The profile stores attributes about the user. A claim is information placed into a message or token according to configuration.

For example, having `preferredLanguage=vi` in the profile does not mean every access token contains this claim. Issuing a claim depends on client scopes, protocol mappers, and the corresponding protocol configuration. Include only information that the recipient needs and is allowed to use.

If an application makes authorization decisions based on `employeeCode` or `department`, that attribute becomes a sensitive decision input. Edit permissions and the data source must be controlled. You should never put an `isAdmin=true` flag in a self-declared user field and use that flag to grant administrative privileges.

Credentials must also never be used as profile claims. Applications should receive authentication outcomes and necessary attributes rather than receiving passwords or secrets used to generate authentication evidence.

## 6. Lifecycle: operations have different impacts

| Operation | Primary object changed | What should not be assumed automatically |
|---|---|---|
| Edit full name | Profile values | Does not create a new account or change credentials |
| Reset password | Password credential within the scope of the system managing it | Does not mean deleting the user or changing an external IdP password |
| Remove an OTP/WebAuthn method | Corresponding credential | Does not mean all other methods are deleted |
| Disable account | User status | Does not automatically prove all issued tokens are invalidated immediately by APIs |
| Delete user | Account and related data per system mechanism | Does not automatically determine the lifecycle of every business record in applications |

Credential management also requires recovery workflows. When An loses an OTP device, simply deleting the credential because someone sent an email request is insufficient grounds. You must verify the requester according to the designed procedure, log the action, and guide them to re-register an appropriate method.

User, profile, and credential operations have separate administrative APIs; verify each endpoint's representation and required permissions when automating. Do not use the illustrative JSON structure in this article as an administrative payload. [Keycloak Admin REST API — Users and related representations](https://www.keycloak.org/docs-api/latest/rest-api/index.html#_users).

## 7. Reading scenarios accurately to act on the right object

**An updated their display name, but the application still shows the old name.** Check where the application reads the name from: the current profile, an old token, or a copy in the application database. There is no basis to reset credentials.

**An appears in the user list but cannot log in with a password.** Check account status, identity source, existing credentials, and the authentication flow. The user's existence does not guarantee a local password exists.

**An has OTP in their credential list, but this login did not prompt for OTP.** Check the conditions and branches of the authentication flow, any existing login session, and client requirements. The credential list does not describe the full set of evidence required for a single login.

**An application receives `department=finance` and grants approval privileges.** Check the attribute's source, edit permissions, and claim-issuance policy before trusting that value. A string with the right name does not inherently carry the required level of trust.

Whenever designing or investigating an account, separate three questions: which user is being referred to, which credential is actually used to authenticate, and which profile attribute is being read or modified. Distinguishing these three layers keeps identities stable, protects authentication material, and ensures user data is managed with the right permissions.
