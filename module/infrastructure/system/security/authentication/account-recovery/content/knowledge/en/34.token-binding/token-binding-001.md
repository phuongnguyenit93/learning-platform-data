# Binding token to account

## 1. What is binding a token to an account?

In account recovery, **binding token to account** means the server associates a token with the exact account that the token is permitted to act upon, and enforces that binding when the token is used.

For example, a token is issued to reset the password of account A. The token holder must not be able to switch the target to account B by modifying the email, user ID, API path, or browser login state.

The core invariant is:

```text
account being modified
    = account that the server bound to the valid token
```

An unpredictable token string only addresses secret guessing. If an endpoint verifies the token and then selects the account to modify from another client-supplied parameter, the system can still allow account takeover.

OWASP requires recovery tokens to be associated with each user in the database, generated using a cryptographic random source, of adequate length, stored securely, and invalidated after use. See [OWASP Forgot Password Cheat Sheet — General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

In this article, account binding is treated as an authorization contract of the recovery service. The field names, states, and pseudocode below are an illustrative model for applying that contract.

## 2. Dangerous bug: valid token modifying the wrong account

Consider an API that accepts:

```json
{
  "email": "victim@example.invalid",
  "token": "TOKEN_OF_ANOTHER_ACCOUNT",
  "newPassword": "NEW_PASSWORD_DATA"
}
```

A flawed implementation:

```text
if existsValidRecoveryToken(request.token):
    account = findAccountByEmail(request.email)
    updatePassword(account, request.newPassword)
```

The first check only answers whether the token exists and is still valid somewhere. It does not prove that the token grants permission for the account selected in the next step.

An attacker can:

1. Request a recovery token for an account they control.
2. Receive the valid token through their own contact channel.
3. Submit that token together with the victim's email or ID.
4. Abuse the endpoint to change the victim's credentials.

The token may still have good randomness, be unexpired, and be unused. The vulnerability lies in **decoupling token verification from the authorized target**.

A better design is to return a verified context:

```text
verifiedGrant = verifyRecoveryToken(request.token)

updatePassword(
    tenantId = verifiedGrant.tenantId,
    accountId = verifiedGrant.accountId,
    newPassword = request.newPassword
)
```

If the API still includes an account field in the path or body, that field may only be used after matching it exactly against the token's context. It must not override the bound target.

## 3. Choosing a stable account identifier

The token should be bound to a stable internal account identifier, such as `account_id`, rather than relying entirely on a mutable value.

| Value | Problem when used as the sole basis |
| --- | --- |
| Email | Can change, have aliases, be reassigned, or appear across multiple tenants |
| Phone number | Can change owners or be recycled |
| Username | Can change or be reused depending on the product |
| Display name | Not unique and often edited by users |
| Account ID in body | Chosen by the client; must be checked against the verified grant |
| Currently logged-in account | May differ from the account that owns the recovery link |

Email or phone number still plays a role in looking up the account when initiating the request and delivering the recovery message. Once the server has identified the valid target, the token record needs to retain a stable reference to that target.

### Example of email change

```text
T1: account_id = A, email = old@example.invalid
T2: token is issued for account_id A
T3: A changes email
T4: old@example.invalid is used by another account
```

If at T4 the system uses the email from the old request to look up the account again, the token could be redirected to the wrong target. With a stable `account_id`, the token still references A; whether that token is still allowed to work or must be revoked is a separate policy decision.

Do not reuse deleted account IDs for a new account. A token belonging to a deleted account must be rejected rather than applied to a new subject that happens to carry the same ID.

## 4. Multi-dimensional binding: account, tenant, request, and purpose

Knowing only the account is not enough to define the full recovery permission. A token record may require the following attributes:

| Attribute | Meaning |
| --- | --- |
| `tenant_id` | Organization or customer space where the permission is valid |
| `account_id` | Stable target account |
| `recovery_request_id` | Recovery workflow that issued the token |
| `purpose` | Specific operation permitted |
| `recovery_epoch` | Version of the account's recovery authority at issuance |
| `expires_at` | Expiration deadline |
| `state` | Whether the grant is active, consumed, or revoked |
| Sub-target reference | Specific authentication factor or enrollment step, if business logic requires it |

Example:

```text
tenant = organization-1
account = account-A
request = request-18
purpose = RESET_PASSWORD
```

This grant does not automatically permit:

- Resetting account-A's password in a different tenant.
- Removing account-A's MFA.
- Adding a passkey for account-B.
- Reusing the token in a recovery workflow that has been canceled or superseded.

Values in the URL, header, or body are inputs that must be validated. The target tenant must be determined via the application's trusted mechanism and verified against the token's tenant. A browser-chosen header is not sufficient to establish tenant access.

If the architecture uses a global identity with per-tenant memberships, it must clearly state whether the operation modifies a global credential or a tenant-specific setting. Do not issue a tenant-scoped permission and let it silently change a credential shared across the entire system.

### Purpose must be narrowly scoped by recovery type

```text
RESET_PASSWORD
REPLACE_MFA_FACTOR
ENROLL_REPLACEMENT_PASSKEY
REGISTER_REPLACEMENT_DEVICE
```

These are illustrative names, not a mandatory list. The key point is that the endpoint checks the exact permission it requires. A password reset token must not implicitly be treated as authorization to replace any authentication factor.

## 5. Opaque token model and server-side records

One implementation approach is to issue opaque tokens: the client holds a random string, while the meaning and scope of the permission reside in server-managed data.

The token can be split into:

```text
token = selector.secret
```

Where:

- `selector` helps look up the token record; by itself it grants no permission.
- `secret` is a high-entropy secret generated from a cryptographic random source.
- The database stores a secret verifier instead of the raw token.

Example design choice: use 32 random bytes for the secret portion, then encode with Base64url. This number is an illustrative configuration; generation, transmission, storage, and abuse rate limits still need to be evaluated.

A conceptual record:

```json
{
  "tokenRecordId": "rt_demo_42",
  "selector": "sel_demo_42",
  "secretVerifier": "VERIFIER_NOT_RAW_TOKEN",
  "verifierKeyId": "recovery-key-3",
  "tenantId": "tenant_demo_1",
  "accountId": "account_demo_A",
  "recoveryRequestId": "request_demo_18",
  "purpose": "RESET_PASSWORD",
  "recoveryEpoch": 7,
  "state": "ACTIVE",
  "expiresAt": "2026-01-01T03:10:00Z"
}
```

The values above are placeholder data.

One option for constructing the verifier:

```text
secretVerifier = HMAC(
    server_key,
    canonicalEncode("recovery-token:v1", selector, secret)
)
```

`canonicalEncode` represents encoding fields with unambiguous boundaries; do not concatenate arbitrary-length strings in a way that causes ambiguity. The HMAC key must be managed separately from token data, with clear key selection and rotation rules.

The HMAC in the example protects secret verification. **Account binding is still enforced by the authoritative record and server-side authorization logic.** The formula above does not inherently protect every database column against an attacker with write access to the data. The token store and account relationships must have access controls and integrity protection.

For high-entropy random tokens, a design using a cryptographic hash function to store the verifier may also be appropriate. Short codes with a small guessing space require a different analysis: attempt limits, rate limiting, and strict request binding are essential. Do not take a design meant for long random tokens and apply it verbatim to short OTPs.

## 6. Token verification must produce an authoritative context

The verification result should not just be `true` or `false`. The business layer needs to know exactly which permission was verified.

A result model:

```text
VerifiedRecoveryGrant {
    tokenRecordId
    tenantId
    accountId
    recoveryRequestId
    purpose
    recoveryEpoch
    expiresAt
}
```

Only the server-side verification component may construct this context after full checks. Do not bind client-sent JSON directly into the `VerifiedRecoveryGrant` type, because a type name does not turn input data into proof.

The verification flow must:

1. Enforce size limits and validate token format before deep processing.
2. Look up the record by selector, without treating record existence as authentication.
3. Recompute and compare the verifier using an appropriate mechanism to mitigate leakage via secret comparison.
4. Check that the token is active and unexpired against authoritative time.
5. Check that the account, tenant, and recovery request are still valid.
6. Check that the purpose matches the invoked operation.
7. Check that the recovery epoch and policy conditions are still in effect.
8. Construct the context from verified data, not from client-supplied email or alternate IDs.

Pre-verification before rendering a form is useful for UX, but it does not replace verification at the time of committing the final change. While the user is typing a password, the token may have expired, been consumed, or been revoked.

### How should IDs in the request be handled?

If the path is:

```text
POST /accounts/{accountId}/password-recovery/complete
```

then `accountId` must match the account in the verified grant. Another option is to use an endpoint that does not accept a target account:

```text
POST /password-recovery/complete
```

The server derives the account from the token. Both approaches require full validation; the shorter endpoint simply eliminates one source of confusion.

## 7. Performing the change and consuming the token within the same consistency boundary

Binding to the right account must be preserved up to the moment data is updated, even under concurrent requests.

The following pseudocode assumes the account, token, and recovery request reside in the same transactional database:

```text
completePasswordRecovery(rawToken, trustedTenantContext, newPassword):
    parse and enforce size limit on rawToken
    prepare passwordHash per the system's password policy

    BEGIN TRANSACTION

    read and lock token, account, recovery_request
        in the application's consistent lock order

    verify token secret
    verify token is ACTIVE and unexpired
    verify token tenant matches trustedTenantContext
    verify token.purpose == RESET_PASSWORD
    verify request belongs to the same tenant and account as token
    verify request is still allowed to complete
    verify account is still valid
    verify token.recovery_epoch == account.recovery_epoch

    targetTenant = token.tenant_id
    targetAccount = token.account_id

    update password_hash of the exact targetTenant + targetAccount
    transition token to CONSUMED
    handle related recovery grants per policy
    record notification intent and handle necessary sessions

    COMMIT
```

The new password is hashed using the application's password storage mechanism; do not use the token verifier mechanism to store passwords. Preparing the hash outside the transaction can reduce lock hold time, while authorization conditions must be re-checked inside the consistency boundary before updating.

A conditional SQL operation should use identifiers from the server context:

```sql
UPDATE account
SET password_hash = :prepared_password_hash
WHERE tenant_id = :verified_tenant_id
  AND account_id = :verified_account_id
  AND recovery_epoch = :verified_recovery_epoch;
```

This is an illustrative part of the transaction, not the entire endpoint. The application must verify that exactly one account was updated. If the condition fails, roll back rather than still marking the token as used.

When two requests use the same token concurrently, locking or conditional updates must ensure only one completion succeeds. When a token revocation request runs concurrently, the decision must rely on serialized state rather than a stale cache copy.

If credentials and tokens reside in separate services, dedicated coordination, idempotency, and failure-recovery mechanisms must be designed. A transaction in the token store does not automatically make a credential update in another service atomic.

## 8. Preserving binding across intermediate steps

Recovery flows often span multiple steps: verifying a link, rendering a form, requesting additional proof, and then updating credentials.

### Avoiding loss of the target account between steps

A common bug:

```text
Step 1: verify A's token
Step 2: store session.recoveryAllowed = true
Step 3: accept accountId from form and apply change
```

The boolean flag lost the verified account and purpose. Step 3 can be diverted to B.

If exchanging a token for a restricted recovery session, the session must retain an authoritative reference to:

```text
tenant + account + request + purpose + expiry + grant state
```

The client may hold an opaque cookie to reference the session. Authorization attributes must be protected server-side or via an appropriate integrity mechanism. It must be clearly defined whether the exchange consumes the original token and how the replacement session is invalidated upon completion.

### Multiple tabs and multiple accounts

A user might open A's link in a first tab and B's link in a second tab. A global session variable like `currentRecoveryAccount` can be overwritten by the second tab.

Each workflow needs its own identifier. The completion form must reference the exact verified workflow; the server checks it alongside the session context and active grant.

If the browser is logged in as B while opening A's token, the system needs a clear conflict-handling policy, such as requiring a flow switch or terminating the current session before proceeding. Do not treat the currently logged-in account as the update target, and do not automatically grant a full session for A merely from opening the link.

A GET request that renders a page should also not automatically complete credential changes. Write operations need explicit intent and request protections appropriate to the cookie, session, and UI mechanisms in use.

## 9. Account changes, revocation, and limits of binding

### When identifying data changes

When an email or phone number changes, the server must distinguish:

- Account reference: remains the bound internal ID.
- Token delivery channel: the channel selected by policy at issuance time.
- Old token validity: determined by revocation policy.

Do not automatically redirect an existing token to a new address supplied by a recovery completion request. If changing the recovery channel is needed, it must go through a dedicated workflow with corresponding proof.

### Account recovery epoch

One usable mechanism is storing `recovery_epoch` on the account and snapshotting this value into the token at issuance. When a relevant security event occurs, the system increments the epoch; tokens carrying an older epoch are rejected upon use.

Example:

```text
account.recovery_epoch = 7
token.recovery_epoch = 7
=> epoch matches

after a verified recovery:
account.recovery_epoch = 8

old token still carries 7
=> reject
```

This is a group-revocation option that must be applied consistently across token consumption paths. Do not increment the epoch simply because anyone submits a public forgot-password request, if doing so would let an attacker repeatedly break the legitimate account owner's workflow.

### Binding does not prevent all takeover vectors

If an attacker steals A's token, account binding ensures the token continues to affect only A. It does not prove that the person holding the token is the account owner.

Therefore, it remains necessary to protect the delivery channel, prevent secret leakage in logs and URLs, enforce expiration, prevent guessing, support revocation, and require additional proof when risk warrants it.

IP, User-Agent, or device name can serve as risk signals, but should not be treated as account identity. A legitimate user may switch networks or use a new device during the recovery process itself.

### If using self-contained tokens

For a signed token containing claims such as `sub`, tenant, purpose, and expiration, the server must verify integrity and all acceptance conditions before using the claims. Do not take `sub` from a payload that was merely decoded.

A signature also does not inherently guarantee single-use or immediate revocation. If the recovery grant requires those properties, corresponding server state or control mechanisms are needed. All intermediate steps must still preserve the verified account and scope.

## 10. Scenarios illustrating the authorization contract

| Scenario | Expected behavior |
| --- | --- |
| A's token, body requests changing B's password | Reject for target mismatch; do not modify A or B outside the granted operation |
| A's token, A's email has changed | Identify A by stable ID, then evaluate validity per revocation policy |
| Same email appears in two tenants | Accept only for the token's exact tenant and target |
| Password reset token sent to MFA replacement API | Reject for wrong purpose |
| Token of a deleted account | Reject; do not map to a new account |
| Token unexpired but already consumed | Reject subsequent use |
| Old token after epoch has incremented | Reject because recovery authority is stale |
| Logged in as B then opening A's link | Handle conflict per policy; do not update B |
| Two tabs open two different workflows | Each completion form still points to its exact workflow and account |
| Changing selector while keeping the same secret | Fails verification against the target record |
| Modifying account ID in client-sent context | Fails to produce a server-verified context |
| Two concurrent completion requests | Only one use of a single-use grant succeeds |

External responses should avoid revealing which accounts exist or which account a token actually belongs to. Internal audits may record the token record ID, tenant, account, request, purpose, and rejection reason under appropriate access controls. Do not log raw tokens, new passwords, or recovery cookies.

Account binding is maintained end-to-end when the same verified target is used to select the request, check permissions, create the recovery session, and commit the final change. Every time a step re-derives the account from client data, the system risks breaking that binding.
