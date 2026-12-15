# Email attribute — Email attribute in identity management

## 1. Email is a multi-role attribute

In an IAM system, email often appears right on the registration screen. Users enter an address, receive notifications, and can then use that same address to sign in. As a result, email is easily mistaken for "the user's identity."

In reality, the same address can serve several distinct purposes:

| Role of email | Question the system must answer |
| --- | --- |
| Profile information | Which contact address did the user declare? |
| Notification channel | Where should the system send notifications? |
| Login identifier | Which account does this string currently map to? |
| Verification channel | Who can receive and use a message sent to this address? |
| Recovery channel | May this mailbox be used to initiate or complete account recovery? |
| Attribute from IdP | What is the identity provider asserting about this address? |
| Policy signal | Is this address trustworthy enough for the access condition under evaluation? |

Each role has its own preconditions. A syntactically valid email may not be deliverable. A deliverable email may not belong to the right person to grant permissions to. A verified email also does not grant administrative privileges by itself.

For example, Linh has internal account `usr-1042`, work email `linh@example.com`, and backup email `linh.personal@example.net`. When Linh changes their name or transfers units, the work address may change. The account, permission history, and audit events must still remain bound to the original subject.

This lesson focuses on how to model, verify, use, and change the email attribute in IAM. Login, SSO, account provisioning, and recovery flows are used to clarify the trust boundaries of this attribute.

## 2. Separating email from the account identifier key

### 2.1. Emails can change or be reassigned

An address is not always permanently tied to one person:

- An employee changes their name or the company's email domain changes.
- A user stops using a personal mailbox.
- An organization reassigns the address of a former employee.
- A shared mailbox is managed by multiple people.
- One person has multiple addresses, aliases, or forwarding addresses.
- An address remains the same, but who has access to the mailbox has changed.

If business data uses email as the primary linking key, changing an email can entail rewriting history, broken links, or unintended transfer of permissions.

A simpler model:

```text
subjectId: usr-1042
    ├── user profile
    ├── email list
    ├── IdP links
    ├── tenant memberships
    ├── effective permissions
    └── audit history
```

`subjectId` is a stable internal key managed by the application. Email is an attribute or a list of attributes attached to that key.

### 2.2. Logging in with email can still use an internal key

Allowing users to enter an email at login does not force the application to use email as its primary key.

```text
Email entered at login
    -> look up per application policy
    -> identify subjectId
    -> authenticate account
    -> create session tied to subjectId
```

If multiple tenants or multiple accounts share a contact address, the lookup mechanism needs extra context or an explicitly designed selection step. Do not take the first record returned from the database and assume it is the right account.

An email address is not a secret either. Knowing an account's email does not prove the requester owns the account.

### 2.3. Linking key in OIDC

In OIDC, the `iss` and `sub` pair is used to stably identify a subject at an issuer; email is not guaranteed to be unique. Therefore, federated login links should store the issuer–subject key rather than using email as the identity key. See [OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Two IdPs sharing the same `sub` value may not describe the same subject. Conversely, two subjects sharing an email string are not sufficient proof to merge accounts.

The application must separately manage the relationship:

```text
(issuer, externalSubject) -> internalSubjectId
```

When an email changes, the established relationship does not automatically shift to another internal account.

## 3. Data models must preserve meaning and provenance

A single `email: string` field may suffice for profile display, but it usually lacks information needed for sensitive decisions.

Example of a custom application model:

```json
{
  "subjectId": "usr-1042",
  "emails": [
    {
      "id": "email-21",
      "value": "linh@example.com",
      "type": "work",
      "primary": true,
      "source": "enterprise-directory",
      "verificationStatus": "VERIFIED",
      "verifiedAt": "2026-11-20T02:15:00Z",
      "verificationAuthority": "tenant-directory-7",
      "recoveryEnabled": false,
      "deliveryStatus": "UNKNOWN",
      "version": 4
    }
  ]
}
```

These field names are an illustrative design, not a default OIDC or SCIM schema.

| Information group | Meaning |
| --- | --- |
| Email value | Address stored according to input policy |
| Address type | For example work, personal, or other contact |
| Primary | Address preferred for a defined purpose |
| Source | User self-declared, directory, IdP, or support workflow |
| Verification evidence | Status, timestamp, and verifying authority |
| Usage conditions | Whether usable for notifications or recovery |
| Delivery status | Information on deliverability observed by the system |
| Version | Helps prevent updates based on stale data |

Do not use a single flag to stand in for every meaning. `primary=true` does not mean verified; `deliveryStatus=DELIVERED` does not mean the user proved control of the mailbox.

Even the word "primary" needs a clear scope: primary email for display, for contact, or for login? If the system allows only one primary per account, that invariant must be enforced during concurrent updates.

An address with unknown verification status should be represented as lacking sufficient evidence. Do not turn a missing value into `VERIFIED` just for compatibility with a legacy screen.

## 4. What does email verification prove?

### 4.1. Distinguishing types of checks

| Check | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Syntax accepted | String matches formats supported by the application | Mailbox exists or belongs to the right person |
| Domain/DNS check per policy | Technical information exists regarding the domain | Account owner controls the mailbox |
| Provider reports acceptance | Mail-sending system received a delivery result | Intended verifier read or used the message |
| Challenge sent via email completed | Evidence of accessing the message per challenge design | Legal identity or business permissions |
| Directory confirms work email | Administrative source currently links address to subject | Person is allowed to do everything in the org |
| Email has matching domain suffix | Address string contains the expected domain | Current membership or permissions in the tenant |

Sending a link and observing the recipient complete a flow is scoped evidence: access to the message at that point in time under the system's assumptions. Mailboxes can be shared, forwarded, or compromised.

Email verification does not replace HR identity verification, membership checks, or privilege approval.

### 4.2. Evidence is bound to the exact value

Suppose:

```text
email = linh@example.com
verificationStatus = VERIFIED
```

If the user changes it to `other@example.net`, the old verification status cannot be kept. Evidence created for the previous address says nothing about the new address.

Evidence should be treated as bound to at least:

```text
subject
+ specific address
+ verification purpose
+ active request or value version
+ verifying authority
+ timestamp and expiration when applicable
```

In an email-change flow, the current address can remain active while the new address is stored as an unverified candidate. This avoids immediately losing the recovery channel just because the user mistyped a character.

### 4.3. Verification status has a time dimension

`verifiedAt` tells when the system obtained evidence. It does not guarantee the same person still controls the mailbox today.

Requiring re-verification should match risk: for example changing recovery channels, signs of account takeover, directory changing ownership, or address reassignment. There is no universal verification lifetime for every application.

Stale data must also be distinguished from wrong data. A failed delivery may make a contact channel temporarily unusable; it does not determine that someone else now owns that email.

## 5. Email formatting and normalization

### 5.1. Do not use a simple regex as the entire policy

Email addresses have syntax rules more complex than "has an @ and a dot." Applications should pick an appropriate parsing library, define the supported subset of addresses, and apply it consistently across UI, API, storage, and mail sending.

An application may support a subset to ensure compatibility with its mail infrastructure. When rejecting a format outside that subset, distinguish "not yet supported by this application" from claiming the address is invalid in all mail systems.

Input for an email attribute is usually a single address, not a full display-name string like `Linh <linh@example.com>`, unless the API intentionally supports that form.

Control characters must be prevented from entering inappropriate header positions, user input must not be concatenated directly into mail headers, and structured mail-sending APIs should be used.

### 5.2. Uppercase and lowercase

Under SMTP, the local-part must preserve case and may be case-sensitive; the domain part follows DNS and is case-insensitive. Therefore, lowercasing the entire address is not a valid normalization for every mailbox. See [RFC 5321, Section 2.4](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4).

Examples:

```text
Linh@EXAMPLE.COM
Linh@example.com
linh@example.com
```

The domain part can be normalized per the application's DNS handling policy. Whether two local-parts `Linh` and `linh` are treated as identical during account lookup is a product choice that must be documented and evaluated for collisions.

If the system chooses case-insensitive login, apply the same comparison rule during creation, update, lookup, and duplicate checks. Do not migrate legacy data onto a new rule by automatically merging colliding accounts.

### 5.3. Dots, plus signs, and aliases

Do not automatically strip dots or suffixes after `+` for all domains:

```text
linh.team@example.com
linhteam@example.com
linh+project@example.com
linh@example.com
```

Whether these addresses are equivalent depends on the receiving mail system and domain configuration. One provider's rule is not an Internet-wide rule.

Even when two addresses deliver to the same mailbox, merging two application accounts remains a separate identity-linking decision.

### 5.4. Internationalized emails

Addresses with non-ASCII characters must be supported consistently from input validation through mail delivery. SMTPUTF8 is the extension supporting internationalized email addresses. See [RFC 6531](https://www.rfc-editor.org/rfc/rfc6531.html).

Internationalized domains and internationalized local-parts are two separate concerns. Do not apply ASCII domain conversion to the entire address and consider that full support.

Beyond technical compatibility, the UI should account for lookalike characters and how domains are displayed when users confirm address changes.

### 5.5. Separating display value and comparison key when needed

A design can keep:

```text
value: address stored for use and display
comparisonKey: lookup key per application policy
normalizationVersion: version of the key-generation rule
```

The comparison key need not be exposed on public APIs. What matters is that all write and lookup paths use the same rule, while the delivery address is preserved to the extent the system supports it.

When changing rules, analyze data conflicts beforehand. An email "cleanup" transformation can inadvertently collapse two distinct accounts into the same key.

## 6. Uniqueness is a scoped policy

"Email must be unique" needs a complete statement: unique within a tenant, a login system, or the entire product? Must only login emails be unique, or must every contact address be unique?

A product may choose:

| Policy | Consequence to handle |
| --- | --- |
| One login email system-wide | Needs global lookup and duplicate-handling rules |
| One login email per tenant | Login must know or determine the right tenant |
| Shared contact emails allowed | Cannot use that email alone to uniquely select one account |
| Multiple emails per account | Must distinguish primary, alias, and recovery emails |
| Only eligible addresses may log in | Registration and activation flows must separate states |

Data constraints must enforce the chosen policy. For example, if login email must be unique within a tenant, a uniqueness constraint can cover `tenant_id` and `email_comparison_key` for login-eligible records.

Do not rely solely on a flow like:

```text
SELECT to check no duplicate
    -> some time passes
    -> INSERT
```

Two concurrent requests can both pass the check. A constraint in the data store or equivalent synchronization mechanism is required, along with write-conflict handling.

Do not let a self-declared, unverified email reserve a slot indefinitely and block the real mailbox owner from registering. If reservations exist, they need expirations and clear conflict-resolution workflows.

Nor may conflicts be "resolved" by automatically merging permissions, orders, or memberships from two accounts into one another. Merging data is an operation with its own consequences.

## 7. Email verification flow bound to a specific request

An illustrative flow for a new email:

```mermaid
sequenceDiagram
    participant U as User
    participant A as IAM Application
    participant D as Data Store
    participant M as Mail System
    U->>A: Submit email address
    A->>A: Validate input and enforce rate limits
    A->>D: Create email candidate and expiring challenge
    A->>M: Send verification instructions to candidate
    M-->>U: Verification message
    U->>A: Submit proof and confirm purpose
    A->>D: Verify challenge, subject, address, and state
    A->>D: Consume challenge and record evidence
    A-->>U: Return verification result
```

A server-side challenge record might contain:

```text
challengeId
subjectId
tenantId if tenant-scoped
emailCandidateId or value version
purpose = VERIFY_EMAIL
tokenDigest
expiresAt
consumedAt
attemptCount when needed
```

Verification tokens should be unpredictable, time-limited, and managed to prevent reuse. Similar principles regarding single-use tokens, secure storage, and anti-automation are covered by OWASP for password-recovery flows; when applied to email verification, tokens must still be bound to the right purpose. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In a design using high-entropy random opaque tokens, a digest can be stored instead of the raw token. The server must verify tokens using an appropriate mechanism and handle single-use consumption and state updates in a race-safe way.

If short codes are used, attempt limits and send rate limits are especially important. Storing a digest of a small-space code does not by itself make the code resistant to guessing if stored data is leaked.

### 7.1. Constraints to uphold

- A challenge for address A does not verify address B.
- A challenge for subject A must not apply to subject B.
- A challenge in tenant A must not transfer to tenant B.
- A token for email verification must not work as a password-reset token.
- An expired, already-used, or canceled token must not complete the request.
- If the candidate changed, old proof must be rejected or applied only to the old candidate per dedicated workflow.

Clicking a URL may be triggered automatically by mail scanners or link-preview bots. For sensitive operations, the landing page opened from the link should show the user the purpose and require an explicit confirmation step rather than treating every page load as intent to modify the account.

Verification pages should not embed third-party content that leaks tokens via URLs or referrer headers. Tokens should also not appear in unprotected access logs.

## 8. Changing an email can affect account control

### 8.1. Do not overwrite the current address immediately upon receiving the request

If email is used for login or recovery, changing it can change who can take over the account.

A workflow should distinguish:

```text
Current email:
    linh@example.com
    status: verified

Change request:
    newValue: linh.new@example.net
    status: pending verification
    requestId: change-58
    expiresAt: request expiration
```

The account remains `usr-1042`. The new email is not immediately usable as a recovery channel simply because the request was received.

Changing an email requires re-verifying the subject commensurate with risk. OWASP recommends re-authenticating, storing the new address in a pending state, confirming the new address, and handling the old address via an appropriate workflow; the guidance distinguishes accounts with MFA and without MFA. See [OWASP — Changing a User’s Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

Applications using passkeys or SSO must choose a re-authentication method suitable for the account; do not force everyone to enter a local password their account never had.

### 8.2. Completion conditions

A design may require the following conditions:

```text
Request is still valid
AND subject has re-authenticated per policy
AND proof for the exact new address has been verified
AND additional confirmation steps have completed if required
AND no email uniqueness constraint is violated
AND account version has not changed in a way that invalidates the request
```

The commit should atomically update the email, verification evidence, and request state. If the token is consumed and the update fails, or the update succeeds while the token remains reusable, the system can enter a hard-to-recover state or create race conditions.

After the change, update login indexes, caches, active challenges, and notifications per policy. If a session holds a copy of the email, that copy must not be used to write stale data back into the profile.

### 8.3. When access to the old email is lost

This is a recovery flow with its own risks and should not become a shortcut of "didn't get the message so skip confirmation."

Pre-established evidence, authentication with another authenticator, or a controlled support workflow may be required. Support staff permissions to edit emails also need scope, logging, and approvals proportional to the account-takeover power that action confers.

Notifying the old address does not automatically solve every case. The old address may no longer be secure. The system must decide which channel is trustworthy in each situation and avoid sending unnecessary sensitive data.

## 9. Java example: a new value does not inherit old evidence

The following example uses Java 17 or later to express a data invariant: verification evidence belongs to a specific email value.

The code does not implement mail sending, token validation, or user re-authentication. The verification methods in the example are only called from trusted server logic after evidence has been checked.

```java
import java.time.Instant;
import java.util.Objects;

public final class EmailAttributeExample {

    enum VerificationStatus {
        UNVERIFIED,
        VERIFIED
    }

    record VerificationEvidence(
            String authority,
            Instant verifiedAt) {

        VerificationEvidence {
            Objects.requireNonNull(authority);
            Objects.requireNonNull(verifiedAt);
        }
    }

    record EmailAttribute(
            String value,
            VerificationStatus status,
            VerificationEvidence evidence) {

        EmailAttribute {
            Objects.requireNonNull(value);
            Objects.requireNonNull(status);

            if (value.isBlank()) {
                throw new IllegalArgumentException("EMAIL_REQUIRED");
            }

            boolean verified = status == VerificationStatus.VERIFIED;
            if (verified != (evidence != null)) {
                throw new IllegalArgumentException(
                        "INCONSISTENT_VERIFICATION_STATE");
            }
        }

        static EmailAttribute unverified(String validatedValue) {
            return new EmailAttribute(
                    validatedValue,
                    VerificationStatus.UNVERIFIED,
                    null);
        }

        EmailAttribute verifiedByTrustedFlow(
                String expectedValue,
                VerificationEvidence verifiedEvidence) {

            if (!value.equals(expectedValue)) {
                throw new IllegalArgumentException(
                        "EVIDENCE_FOR_DIFFERENT_VALUE");
            }

            return new EmailAttribute(
                    value,
                    VerificationStatus.VERIFIED,
                    Objects.requireNonNull(verifiedEvidence));
        }

        EmailAttribute candidateFor(String validatedNewValue) {
            return unverified(validatedNewValue);
        }
    }

    public static void main(String[] args) {
        var oldEmail = EmailAttribute
                .unverified("linh@example.com")
                .verifiedByTrustedFlow(
                        "linh@example.com",
                        new VerificationEvidence(
                                "application-email-challenge",
                                Instant.parse("2026-11-20T02:15:00Z")));

        var candidate = oldEmail.candidateFor("linh.new@example.net");

        System.out.println(oldEmail.status());
        System.out.println(candidate.status());
        System.out.println(candidate.evidence() == null);

        try {
            candidate.verifiedByTrustedFlow(
                    "linh@example.com",
                    oldEmail.evidence());
        } catch (IllegalArgumentException rejected) {
            System.out.println(rejected.getMessage());
        }
    }
}
```

Expected output:

```text
VERIFIED
UNVERIFIED
true
EVIDENCE_FOR_DIFFERENT_VALUE
```

The names `validatedValue` only express the example's contract: the input has already passed appropriate validation and normalization beforehand. The `isBlank()` check in the constructor is not an email syntax validator.

The `expectedValue` comparison checks against the value bound in the server-side challenge. It is not a general mailbox-equivalence rule.

More importantly, a Java object named `VerificationEvidence` does not automatically become trustworthy proof. Clients must not send JSON and ask the backend to construct `VERIFIED` state directly. API boundaries must only allow editing fields the user is authorized to declare.

In a persistent application, the candidate also needs to be tied to subject, tenant, requestId, and version. The final update must ensure the request is still current and the token is consumed exactly once.

## 10. email and email_verified in OIDC

Example claim excerpt:

```json
{
  "iss": "https://login.example.com",
  "sub": "external-user-781",
  "email": "linh@example.com",
  "email_verified": true
}
```

This is an abbreviated claim set to explain the attributes, not a complete usable ID Token.

In OIDC, `email_verified=true` indicates the OP took steps to assert that the user controlled the email at the time of verification; the exact method depends on the trust context. It does not guarantee current control forever. See [OpenID Connect Core, Section 5.1](https://openid.net/specs/openid-connect-core-1_0.html#StandardClaims).

An application only uses the claims after verifying the response per protocol and issuer policy. If a claim is missing, has the wrong type, or comes from an insufficiently trusted source, do not treat the email as verified by default.

When importing email from an IdP, retain separate provenance rather than recording that the application itself sent a challenge. If a subsequent login returns a different email, treat it as an attribute update per the integration contract, preserving the established subject link.

## 11. Matching email is not enough to link two accounts

Suppose an application already has a local account:

```text
subjectId = usr-1042
email = linh@example.com
```

A new SSO login returns:

```text
issuer = https://another-idp.example.net
sub = external-999
email = linh@example.com
```

If the application simply looks up the email and attaches the SSO session directly to `usr-1042`, access to the local account depends on the new IdP's ability to assert emails.

Even if the new source sends a verification flag, you must evaluate whether that source is trusted for linking to this account. An IdP that lets users freely edit their email is not equivalent to an enterprise directory with agreed governance processes.

A linking flow may require the user to re-authenticate the existing account, authenticate the external identity, and confirm the linking operation. If using enterprise-provisioned mappings, a separate trusted source and correlation key are needed.

OWASP also recommends protecting federated account linking with proof of control of the existing account rather than relying solely on a matching email. See [OWASP — Secure Federated Account Linking](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#secure-federated-account-linking).

### 11.1. Pre-registered unverified accounts

Someone may create a record using another person's email without controlling the mailbox. When the real mailbox owner signs in later, the system should not treat that pending record as a trusted foundation and preserve any previously created login methods or sessions.

A policy is needed to handle incomplete registrations, existing bindings, and proof from the account owner. If transferring control of a pending record to a legitimate user, ensure login paths set up by another party can no longer grant unauthorized access.

### 11.2. Reassigned emails

A new employee receiving a former employee's old email can receive messages sent to that address. This does not automatically make the new employee the old person's subject in the application.

Therefore, enterprise account recovery should be coordinated with HR lifecycles, directories, and authenticator policies. Do not maintain an indefinite "whoever has the mailbox recovers all historical accounts" path without accounting for address reassignment.

## 12. Email in SCIM and account provisioning

SCIM represents `emails` as a multi-valued attribute with sub-attributes such as `value`, `type`, and `primary`. `primary` indicates preference, not proof of mailbox verification. The core schema does not define `emails[].verified` as a standard email verification flag. See [RFC 7643, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.2).

Abbreviated payload example:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "userName": "directory-user-1042",
  "emails": [
    {
      "value": "linh@example.com",
      "type": "work",
      "primary": true
    },
    {
      "value": "linh.personal@example.net",
      "type": "home"
    }
  ]
}
```

There is no verification flag in the payload above. To trust addresses from a provisioning source, the application needs a data-source contract and provenance tracking; do not infer verification simply because the field is populated.

During synchronization, identify the authoritative source for each attribute. For instance, the directory manages work emails while the user manages personal emails. Avoid letting a sync overwrite a verified address with a self-declared value from a lower-trust source.

If the issuer does not provide the email verification time, do not use token issuance time or sync time as `verifiedAt`. Store `observedAt` separately and record that the actual verification timestamp is unknown.

Removing an address, disabling an account, and revoking sessions are changes with different meanings. When an employee leaves, removing only their email does not ensure they lose access. Conversely, an address change does not necessarily mean the account must be deleted.

## 13. Using email in access policies

### 13.1. Domain suffixes do not replace membership

A condition like the following is overly simplistic:

```text
if email contains "@example.com":
    allow access to enterprise tenant
```

It does not answer who provided the email, how it was verified, or whether the person holds an active membership.

String checks can also be wrong if the domain part is not parsed properly. For instance, `person@example.com.other.invalid` does not belong to the `example.com` domain. Check the parser-extracted domain using explicit rules rather than substring matching.

Even with accurate domain comparison, enterprise access decisions still need an authoritative source and membership policy. An email domain can include contractors, shared mailboxes, or people whose assignment has ended.

Email can be one input to ABAC, but input trustworthiness must match the decision. If a user can edit an attribute themselves and that attribute grants privileges, profile editing becomes a self-privilege-escalation path.

### 13.2. Tenant invitations

An invitation sent to an email needs rules binding it to the accepting account:

```text
Invitation:
    tenantId = tenant-a
    intendedEmail = linh@example.com
    requestedRole = member
    expiresAt = expiration time

Upon acceptance:
    identify logged-in subject
    check address proof per invitation policy
    check invitation token and status
    create membership for the right subject and tenant
```

Whether possessing the invitation URL alone suffices is a policy choice that must be specified. A forwarded URL should not accidentally grant privileges to an unintended account.

The invited role must also lie within the inviter's granting authority. Verifying the recipient's email does not fix a bug where a sender can invite others into overprivileged admin roles.

### 13.3. Workloads and contact addresses

A service account may have an operations team contact email. Someone controlling the contact mailbox is not automatically the workload identity and should not receive workload secrets by default.

Workload identities need their own identifier keys, authentication methods, and permissions. Contact emails serve notifications or ownership accountability per policy.

## 14. Email as a recovery channel

If email is used to recover an account, the security of the recovery channel directly affects the security of the account.

These questions should be separated:

| Question | Example related data or policy |
| --- | --- |
| Is this the current address? | Email status and version |
| Is there suitable evidence? | Verification authority, verified address |
| Is it permitted for recovery? | Account configuration and policy |
| What assurance level does the account require? | Account type and privileges |
| Are there risk events? | Recent email change, suspected takeover |
| Which sessions or authenticators need handling after recovery? | Access lifecycle policy |

A verified email used for notifications is not necessarily permitted for recovery. Privileged accounts or workloads may need separate mechanisms.

Codes sent via email should not be equated with phishing-resistant MFA. If the same mailbox can reset passwords and change all other factors, multiple protection layers may collapse onto a single control point.

For public recovery requests, limit account-existence disclosure, rate-limit excessive sending, and avoid exploitable response discrepancies. These considerations are also detailed in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

A generic response does not mean messages must be sent to every submitted address. The backend still needs to determine the right channel and protect the mail system from abuse.

## 15. Protecting attribute edit rights and personal data

### 15.1. Separating user-declared fields from server-decided fields

A self-service API may let users propose a new email value. It should not accept a full internal object like the following and persist it directly:

```json
{
  "value": "other@example.net",
  "verificationStatus": "VERIFIED",
  "verificationAuthority": "trusted-directory",
  "recoveryEnabled": true
}
```

Verification and usage-permission fields must be updated by the server through protected workflows. If using automatic binding, allowlist permitted fields and block editing protected attributes on secondary endpoints.

Support staff, provisioning accounts, and self-service users have different scopes. Record who edited the value, who verified it, and which workflow authorized the change.

### 15.2. Limiting address exposure in APIs and logs

Email is often personally identifiable data. Return full addresses only when the caller and function truly require them. Sharing a tenant does not automatically allow every member to enumerate all emails.

For auditing, prefer stable subject keys and event types:

```json
{
  "eventType": "EMAIL_CHANGE_COMPLETED",
  "actorId": "usr-1042",
  "targetSubjectId": "usr-1042",
  "emailAttributeId": "email-22",
  "changeRequestId": "change-58",
  "result": "SUCCESS"
}
```

If old and new addresses must be stored for investigations, that evidence store must have appropriate read permissions and retention limits. Do not place raw verification tokens or recovery links into events.

Masking helps reduce UI exposure, but it does not turn server-side data anonymous. Hashing emails with an ordinary hash function does not reliably anonymize either, since addresses can be guessed and matched.

Email content rendered in HTML must be escaped for the output context. Having verified the mailbox does not make that string safe HTML.

### 15.3. Ensuring controlled propagation of changes

When an email changes, login indexes, notification systems, and profile replicas may need updating. Consumers should key by `subjectId` and process versions so late-arriving events do not restore the old address.

If email is directory-managed data, letting users edit it locally only for the next sync to overwrite it without notice creates confusing UX and inconsistent trust data.

## 16. Test matrix for the email attribute

Tests should verify data state and access permissions after operations, not merely HTTP status codes:

| Scenario | Expected outcome |
| --- | --- |
| Syntactically valid but unverified address | Does not automatically have verification evidence or recovery rights |
| User edits value after verification | New value does not inherit old evidence |
| Token issued for old candidate | Does not verify new candidate |
| Token used for another subject or tenant | Rejected |
| Expired or consumed token | Does not complete the request again |
| Two concurrent requests claim the same login email | Uniqueness constraint upheld within chosen scope |
| Two requests try to consume one token | At most one effective completion of the change |
| Editing email while submitting verification fields | Client cannot set protected fields directly |
| Claim missing verification flag or wrong type | Not treated as verified by default |
| Two issuers send the same email | Accounts are not automatically merged |
| Email in token changes while issuer–subject stays same | Attribute updated per contract, subject unchanged |
| Provisioning payload has primary without evidence | Mailbox not inferred as verified |
| Normalization rule change causes duplicates | Conflicts detected before applying, data not auto-merged |
| Email reassigned to someone else | Historical data and privileges of old subject not transferred |
| Old update event arrives after new event | Does not overwrite current value backward |
| Excessive verification or recovery requests | Rate limits enforced, preventing unbounded mail sending |

Integration tests are needed for the send, confirm, and commit path because model unit tests do not prove tokens are properly bound at the API.

For email changes, verify the account can still sign in per designed state when a request expires or is canceled. A mail-delivery failure should not immediately sever the existing access channel.

When testing addresses with plus signs, uppercase letters, or international characters, expectations must match the application's supported policy. Do not write tests assuming every alias is the same account or every casing variant is a different mailbox.

## 17. Principles to apply

Email is an attribute that can change, be shared, or be reassigned. Keeping the account identifier key stable ensures those changes do not shift permissions and history to the wrong person.

Every verification record needs provenance and must bind to the exact address. "Has an email," "email verified," "usable for recovery," and "granted business permissions" are states that must be managed separately.

When designing IAM, trace the lifecycle: where the value comes from, who can edit it, what evidence is accepted, what conditions permit its use, and what happens when the value changes. This perspective lets email serve login, SSO, notifications, and recovery while preserving clear boundaries for identity and access rights.
