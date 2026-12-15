# Recovery link single use

## 1. Single use is a property of the granted privilege

A recovery email typically contains a URL with a secret token. The recipient opens the link to prove access to the email channel and continue the account recovery process. If the same token could continue granting privileges after a successful use, anyone holding a copy of the email or URL could replay it to take over privileges.

**Single use** means a token is accepted for at most one privilege-granting state transition per design. The system must enforce this limit server-side, even if two browsers, two application servers, or two deployment regions receive the token at the same moment.

This lesson belongs to the email link recovery section of the secure account recovery module. The link may serve password reset or act as a proof step in workflows handling lost MFA, passkey, or device. Email verification does not automatically grant permission to bypass all authentication factors; purpose and privilege level must be decided by recovery policy.

Three properties must be distinguished:

| Property | Question addressed | What is not yet guaranteed |
| --- | --- | --- |
| Unpredictability | Can an outsider guess the token? | A leaked token can still be used |
| Time limitation | Until when is the token accepted? | Within the window it can still be replayed without consumption state |
| Single use | How many times can the token grant privileges? | The first user is not necessarily the account owner if the token was stolen |

The goal is **at most one successful privilege grant**, not guaranteeing every email recipient completes exactly once despite network failures. Availability and failure recovery require separate design and must not be solved by letting a used token continue granting privileges.

## 2. Determining the exact moment the link is consumed

There are two common design approaches:

| Model | Moment the email token is consumed | Consequences to handle |
| --- | --- | --- |
| Consume upon action completion | Same transaction as changing password or completing the permitted step | Pages may be opened multiple times beforehand, yet only one completion is accepted |
| Exchange token for restricted recovery grant | Same transaction creating a temporary grant after user confirmation | Email token expires immediately; temporary grant must also have its own lifecycle and usage limit |

This lesson uses the second model for illustration. The server receives the token via an explicit confirmation operation, marks the token used, and creates a temporary grant allowing continuation of only that transaction. If a system chooses the first model, the single-use decision point must sit at the final operation, not merely on the link landing page.

Example of steps in the grant-exchange model:

```text
GET link landing page
    -> display continuation step, token not consumed yet
POST confirm link usage
    -> consume token and create restricted recovery grant
POST complete per granted privilege
    -> consume restricted grant and apply permitted change
```

A `GET` request may come from an email scanning service, link previewer, browser pre-fetching, or the user reloading the page. Do not consume the token or alter credentials merely because the URL was accessed. A `POST` confirmation step reduces the risk of consumption from ordinary link scanning; it does not prove the clicker is the account owner and does not replace proper CSRF protection.

If the page automatically sends a `POST` immediately upon loading, the benefit of the confirmation step is diminished. The UI should require an explicit user action before transferring privileges.

## 3. Server-side state and data to bind

A token record may contain:

```text
recoveryLink:
    linkId
    tokenDigest
    recoveryRequestId
    principalId
    realmId
    purpose
    issuedAt
    expiresAt
    consumedAt
    revokedAt
    recoveryGeneration
```

This is an illustrative model, not a requirement to embed those fields into the URL. `principalId` is a stable internal account identifier; `recoveryRequestId` identifies the transaction; `purpose` distinguishes email proof, password reset, or other policy-permitted purposes.

`recoveryGeneration` represents the privilege generation of the request or account per design. When sending a replacement link, canceling a request, or experiencing a related security change, the system can advance the generation version to invalidate old privileges. The scope and the events that alter the version must be clearly defined; never use a version number interpreted differently across endpoints.

The validity states of a link can be understood as follows:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CONSUMED: Successfully exchanged for temporary grant
    ACTIVE --> EXPIRED: Past expiration deadline
    ACTIVE --> REVOKED: Revoked or superseded
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

A separate `status` column is not mandatory if timestamp and version fields sufficiently represent the state. Regardless of storage representation, a link is only accepted when all necessary conditions hold simultaneously:

- The token matches the record and the right purpose, account scope, or tenant.
- It is unconsumed, unrevoked, and unexpired according to trusted server time.
- The parent transaction still permits the step being executed; the account remains eligible per policy.
- The privilege generation and associated channel bindings remain valid.

Data cleanup jobs may run late. Not having deleted an expired row does not mean the token is still valid; the endpoint must check expiration itself at the time of granting privilege.

## 4. Generating unpredictable tokens and storing verification digests

Tokens should be generated from a cryptographic random source with sufficient entropy. Do not generate tokens from email, current timestamp, sequential account IDs, or simulation random number generators.

The following Java example generates 32 random bytes, corresponding to 256 bits of random data, then encodes them with URL-safe Base64 without padding. This is an example of creating the secret and digest, not a complete recovery service:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

final class RecoveryTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String newToken() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(randomBytes);
    }

    static String digest(String token) throws NoSuchAlgorithmException {
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.UTF_8));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hash);
    }
}
```

The server stores the hash for lookup and sends the original token over the registered email channel. With a high-entropy random secret, this fast hashing differs from protecting human-chosen passwords. Do not apply this example directly to short OTPs or passwords; those secret types carry different guessing risks and protection policies.

Limit input length and validate format before processing. The token is a case-sensitive string; do not automatically lowercase, truncate, or normalize it using email rules. A syntactically valid encoded value must still pass state and authorization checks.

JWTs or signed tokens do not inherently possess single-use semantics. Signatures verify integrity, while `exp` limits time. Even with a `jti`, the server still needs shared state or an equivalent mechanism to decide whether that ID has already been consumed. Random tokens checked against server-side state usually express this requirement more directly.

## 5. Atomic consumption under concurrent requests

A common bug is reading and then writing in two independent operations:

```text
if token.consumedAt is null:
    createRecoveryGrant()
    token.consumedAt = now
```

Two processes can both read null and both create privileges. In-memory locks in a single process do not protect a multi-instance cluster, and invalidating cache afterward cannot undo already-granted privileges.

A proper approach coordinates checking, consuming, and granting inside one storage transaction. The pseudocode below assumes the relevant records fall within that transaction's scope:

```text
exchangeLink(rawToken, expectedRealm, expectedPurpose):
    digest = digestOfValidatedToken(rawToken)
    reference = findImmutableLinkReference(digest)
    if reference is absent:
        return UNUSABLE_LINK

    begin transaction
    request = lockRecoveryRequest(reference.requestId)
    link = lockRecoveryLink(reference.linkId)
    now = trustedServerTimeAfterLocks()

    require request permits this recovery step
    require link matches digest, realm, purpose and request
    require link.consumedAt is null
    require link.revokedAt is null
    require now < link.expiresAt
    require request and channel versions remain valid

    markLinkConsumed(link, now)
    grant = createLimitedGrantForThisRequest(request, link, now)
    recordVerifiedEmailEvidence(request, link)
    appendSecurityEventWithoutSecrets(request, link)
    commit

    return grant through a protected delivery mechanism
```

The initial lookup only finds the record to lock; security-relevant conditions must be re-checked inside the transaction. If no record exists, the token is wrong, or conditions fail, grant no privilege. Cancellation, replacement link issuance, and completion paths must also coordinate over the same state data in a consistent lock order to avoid decisions based on stale versions.

Instead of locking the link first, a conditional update requiring exactly one affected row can be used. Conceptual SQL example for the consumption part:

```sql
UPDATE recovery_link
SET consumed_at = :now
WHERE link_id = :link_id
  AND token_digest = :token_digest
  AND purpose = :purpose
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now
  AND recovery_generation = :expected_generation;
```

This statement illustrates only winning consumption rights. Checking parent request state, tenant scope, current generation, and creating the temporary grant must still be coordinated in the same atomic mechanism. Create the grant only if the updated row count is one. If creating the grant fails, the transaction must roll back the consumption mark as well; if the update succeeds yet granting runs in an independent post-commit operation, a failure between steps invalidates the token without creating the grant.

The decision path must use a state source with sufficiently strong consistency. Reading a lagging replica and granting privileges on each server does not guarantee single use. In a multi-region model, a single decision authority or equivalent consensus/transaction mechanism is required for winning consumption rights. When the outcome is indeterminate, do not proceed to grant privilege merely to avoid returning an error.

## 6. Temporary grants after link exchange must also be single-use

Consuming an email token and then issuing an unrestricted temporary grant merely shifts the replay point to another type of secret. The temporary grant must be bound to the right account, transaction, purpose, achieved proof level, and remaining permitted operations.

For example, the temporary grant may allow choosing a new password but not suffice to remove MFA. If recovering a passkey, email proof may only unlock an additional verification step. Never turn the recovery context into a full sign-in session or grant account administration privileges.

Required controls include:

- Short risk-based lifetime that does not extend indefinitely when the user reloads the page.
- Server-side consumed or completed state so only one final action is accepted.
- Revocability when the request is canceled, the channel is removed, or the relevant security version changes.
- Safe transfer of the grant to the browser, such as a context-appropriately protected cookie, along with CSRF protection for cookie-based actions.
- Re-checking policy and transaction state at the final action, rather than trusting every decision made when the email was opened.

An illustrative policy capping the temporary grant lifetime:

```text
grant.expiresAt = min(
    link.expiresAt,
    request.expiresAt,
    grant.issuedAt + configuredGrantLifetime
)
```

Products may choose different rules for proof lifetimes and execution privileges, but must define them explicitly. Exchanging the link for a temporary grant should not create a fresh recovery window unrelated to the original transaction's limits.

At completion, marking the temporary grant used, updating the permitted credentials, and closing the transaction must be coordinated atomically. If changes are applied in an external system, a coordination protocol and handling for indeterminate outcomes at the change executor are needed; a local transaction does not automatically protect cross-service operations.

After success, policy must handle remaining old recovery privileges. One option is incrementing the account's recovery generation to invalidate previously issued links and temporary grants. Issuing new links, incrementing generation, and completing must coordinate so a concurrent operation does not reissue privileges based on an old version. Changes to existing sign-in sessions are a separate post-recovery policy decision that must be executed under control.

## 7. Lost responses, rollbacks, and retry requests

Single use is often broken in branches meant to patch UX failures. Failure points must be distinguished:

| Scenario | Server-side state | Appropriate handling |
| --- | --- | --- |
| Submitted input invalid before token exchange | No privilege granted | Reject per policy; do not count input parsing as a successful privilege grant |
| Token exchange transaction rolled back | Consumption mark and temporary grant not committed | Can retry while token remains valid |
| Committed but response was lost | Token is used; temporary grant may have been created | Do not issue a new grant merely because the client resent the token |
| Received temporary grant but lost browser context | Email token remains used | Use the start-over flow or a separately authenticated context recovery mechanism |
| Recovery completion committed but response lost | Credentials have changed | Do not re-execute the change using the used token; respond via an authorized result-check mechanism |

If safe retry after a lost response is needed, an idempotency key bound to the same operation and a protected client context can be designed. The server stores a bounded result and checks authorization to access that result. An arbitrary idempotency string chosen by the caller is not proof that they are the client that won consumption earlier.

In particular, never let anyone holding a used token call again to retrieve the temporary grant created on the first call. Doing so leaves the email token as a key to obtain privileges after consumption, defeating single-use semantics.

If a result-returning mechanism with sufficiently strong bindings cannot be implemented, the simpler option is reporting that the link is no longer usable and guiding creation of a new request subject to rate limits. Disconnection inconvenience should be considered, but never automatically solved by clearing `consumedAt` or reopening the record.

A repeated request may receive the same outcome message without causing a new effect. Response idempotency does not mean accepting the token a second time to grant additional privileges.

## 8. Email resends and multiple coexisting links

**Each token is single-use** and **only one link is allowed to remain active** are two distinct policies. A system can guarantee the first property while still keeping multiple active tokens for the same account.

When a user requests a resend, choose and explicitly specify the policy:

| Illustrative policy | Implementation | Considerations |
| --- | --- | --- |
| New link replaces old link of the request | Issue new token and invalidate prior generation in the same coordinated operation | Out-of-order emails may cause the user to click an old link by mistake |
| Allow a few links to remain valid concurrently | Each token has single-use state; the transaction still completes only once | Must invalidate remaining privileges when the transaction ends and cap the count |
| Resend the same pending message | Keep the same token per chosen storage and delivery design | Must not reset expiration or consumption mark merely to resend |

Do not reconstruct the original token from a hash. If choosing to store only hashes, the system cannot recover the secret to resend that way; it must issue a new token or use a protected, time-limited secret message store. Token-bearing data in queues or email providers is also a secret requiring access and retention controls.

Under a replacement policy, issuing a new token must not resurrect used tokens or extend transaction lifetime indefinitely. A slow delivery job may still deliver an old email after a new email, so the server must decide validity by current state, not by when the user read the message.

If the resend endpoint can be called with just an email address, an attacker can try repeatedly replacing the victim's link. Rate limits, per-account budgets, and appropriate transaction context must be enforced; do not treat every resend as an independent transaction given a fresh full quota. Public responses must also avoid leaking account existence or when a token was used.

## 9. Revocation, caching, and consistency

An unused link may still have to be rejected when the request is canceled, the account is suspended, or the delivery channel is revoked from its recovery role. A null `consumedAt` is only one condition, not the entire authorization decision.

Token exchange, resend, cancellation, and completion paths must share the same understanding of parent state and security version. If revocation updates only the database while the exchange endpoint trusts stale cache, the token may continue to be used against policy.

Caches can assist record lookup or offload non-authoritative steps. At the consumption point, read and update a state source with appropriate consistency guarantees, or an equivalent atomic mechanism. A short cache TTL does not replace single-use guarantees.

Do not rely solely on an in-memory set marking used tokens. That set can be lost on process restarts, desynchronized across instances, or evicted earlier than token acceptance lifetime. If using a dedicated shared store, simultaneously address durability, atomicity, and coordination with temporary grants or credentials in other stores.

Event-driven revocation notifications may be delayed. The privilege-granting path must have a sufficiently fresh check or equivalent guarantee; never grant privilege first and hope an event fixes the outcome afterward.

## 10. URL protection and UX when a link is unusable

Single use reduces replay risk after success, but does not stop a token thief from winning the first use. Protect the token along the entire path:

- Use HTTPS and build recovery URLs from trusted domain configuration; never arbitrarily take `Host` values or client-sent domains to compose messages.
- Redact tokens in proxy, server, error-tracker, and analytics logs; masking in the application is insufficient if an upstream layer already logged the full URL.
- Secret-handling pages use appropriate cache policies, such as `Cache-Control: no-store`, and appropriate referrer policies, such as `Referrer-Policy: no-referrer`.
- Restrict third-party resources on pages containing tokens. When redirecting to a clean URL, hold pending context in a protected mechanism; that navigation itself must not grant recovery privileges.
- Do not send tokens to arbitrary email addresses at the final step and do not use a client-re-entered email to select which account will be modified.

Do not hard-bind tokens to IP merely to achieve single use: users may open email on another device or switch networks. Device or browser-context binding is an optional risk-based addition that must balance usability; it does not replace atomic consumption state.

When a link is used, expired, revoked, or invalid, the UI should guide the next step without displaying sensitive account data. A message could be: "This link can no longer be used. If you still need recovery, please start a new request." Do not reset the password or auto-sign in merely to help users bypass a link error.

In a context authorized to view the transaction's own status, the system can explain more specifically. On public inputs, avoid turning differences between wrong token, used token, and nonexistent account into a data-enumeration oracle. Do not return the token, token hash, or temporary grant in error messages.

## 11. Example: the same email opened on two devices

Lan requests password recovery for account `p-216`. The system creates transaction `r-563`, token `T`, and sends the link to the eligible email channel. Both Lan's phone and computer receive copies of that email.

1. Both devices open the URL with `GET`. Both may see the confirmation page, yet the token is not consumed and no password reset privilege exists yet.
2. Lan clicks continue on both devices almost simultaneously. The two exchange requests hit two different application instances.
3. The atomic mechanism lets only one transaction consume `T` and create temporary grant `G`. The other request receives no additional temporary grant from `T`.
4. The winning device uses `G` to submit a new password. The server checks privilege, state, and expiration, then coordinates consuming `G` with changing the password and closing `r-563`.
5. Reopening any copy of the email grants no privilege. If policy invalidates old recovery privileges upon success, links and temporary grants from prior generations are also rejected.

If the response in step 3 is lost, the token does not revert to unused. The system recovers the result only via a retry mechanism properly bound to the right client if designed; otherwise, Lan needs to start over per instructions.

If an email thief uses `T` before Lan, single use can still be enforced while the account remains in danger. This is why email trustworthiness must be assessed, additional proof required for sensitive actions like changing MFA, and appropriate security notifications sent after changes.

## 12. Scenarios to verify during implementation

| Scenario | Outcome to guarantee |
| --- | --- |
| Fresh token with right purpose and within deadline | Grants only restricted privilege permitted by policy |
| Same token exchanged concurrently across multiple instances | At most one exchange succeeds in granting privilege |
| Page open, reload, or email scanner GET access | Does not consume token and does not alter credentials |
| Reusing token after exchanging for temporary grant | Creates no new grant and does not return old grant to someone holding only the token |
| Token expired while cleanup job has not run | Rejected at the privilege-check point |
| Token unexpired while transaction canceled or generation changed | Rejected per current state and version |
| Temporary grant creation fails before commit | Leaves no solitary committed consumption mark |
| Response lost after commit | Does not reopen token or grant privilege a second time |
| Email resent and old email arrives late | Complies with published replacement or multi-link policy |
| Token used for wrong tenant or wrong purpose | Does not cross to another account or privilege |
| Temporary grant used to complete concurrently | At most one final change accepted |
| Stale cache, lagging replica, or server restart | Does not lose consumption history or allow replay |
| JWT still bearing valid signature after use | Still rejected by single-use state mechanism |
| Logs, error messages, and analytics tools | Do not leak secrets enabling someone else to win the first use |

A link is truly single-use only when every privilege-granting path respects the atomically decided consumption state. Both the email token and the derived temporary grant must be tracked, because blocking replay at one step is insufficient if the subsequent step still allows reusing recovery privileges.
