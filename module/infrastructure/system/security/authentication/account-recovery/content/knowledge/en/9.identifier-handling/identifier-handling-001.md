# Username Lookup During Account Recovery

In the **Identifier Handling** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **username lookup during recovery** refers to handling usernames to find the right account or help the account owner retrieve forgotten login information.

Users may still have their password, MFA, or passkey, yet forget their username. Conversely, a requester may know an exact username without controlling any authentication factor. These two situations require different handling.

The goal of this lesson is to locate the correct account while maintaining boundaries on data disclosure and recovery privileges. Knowing a username does not prove ownership; finding a username does not automatically grant permission to reset a password, remove MFA, or create a login session.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between a username, an internal account identifier, a display name, and a recovery channel.
- Separate account lookup by username from the forgotten-username journey.
- Design lookups that are accurate and consistent with registration and login rules.
- Handle username renames, aliases, username reuse, and multiple organization scopes.
- Prevent lookup forms from becoming an account enumeration tool or linking emails to identities.
- Grant credential-discovery permissions with a narrow scope, without conflating them with full account recovery privileges.

## 2. What Role Does a Username Play?

A username is an identifier that a product allows for identifying an account within a given context. It is usually not an authentication secret.

| Component | Illustrative Example | Role |
| --- | --- | --- |
| Username | an.nguyen | Login name following product rules |
| Internal identifier | account-482 | Stable link across transactions, credentials, and the account |
| Display name | An Nguyễn | UI content; may collide across multiple people |
| Contact email | an@example.test | Address for receiving messages; only a recovery channel when properly configured |
| Identity provider identifier | A reference provided by the provider | Link to an external identity according to the integration model |

A display name should not be used as the sole basis to determine the target account. Likewise, not every email in a profile should be treated as a login name or an authorized channel for receiving recovery privileges.

A username may be public on a profile, yet the association between that username and an email address, phone number, organization, or security status may still need protection.

### Two Meanings of Lookup

**Lookup by username:** the user enters a username so the system can internally identify the account to recover.

**Recovering a forgotten username:** the user forgets their username and uses an appropriate path to retrieve their login information.

In the first case, the system must avoid disclosing the lookup result to an unauthorized requester. In the second case, the system must verify the basis for disclosing the login information. A public API must never return a list of usernames to anyone who knows an email address.

## 3. Determine Lookup Scope in Advance

A username string may only be unique within a single organization, not across the entire product. The applicable scope must be known before searching for an account.

For example, Organization A and Organization B both have the username “an”. The system must not search across the whole system and pick the first record, or select the most recently created account.

A lookup key can be understood conceptually as:

~~~text
lookup_key = scope + identifier_type + value_per_product_rules
~~~

The scope must be determined via a context supported by the product, such as an organization's login endpoint or an appropriate selection. Client-submitted data must still be validated by the server; a “tenantId” field does not by itself grant permission to act on that organization.

Asking the user to specify a scope must also avoid leaking additional information. You should not suggest a list of all organizations that have a user with a matching email to someone not yet authorized to know.

### Recovery Privileges Must Keep the Target Account Stable

Once the account is identified, the transaction should bind to the internal identifier and organization scope. Do not store only the username and re-lookup that name at the credential-change step.

If the username changes or is reassigned to someone else while a transaction is in progress, a privilege issued for the old account must not carry over to the new account.

## 4. Normalization Must Be Consistent with Registration and Login

Recovery lookup must use the same identifier comparison rules defined by the product. If login and recovery interpret a string differently, users may be routed to the wrong account.

Decisions that must be explicitly documented include:

- Is the username case-sensitive or case-insensitive?
- Are leading or trailing spaces rejected or handled according to a specific rule?
- Which characters are accepted?
- If Unicode characters are supported, how are normalization and comparison defined?
- Which aliases are accepted and where are they configured?
- When rules change, how are legacy data and conflict cases handled?

Do not automatically lowercase all usernames if the product allows two distinct names differing by case. Do not strip dots, internal spaces, or separator characters just to find more matches.

For example, “an.nguyen” and “annguyen” are considered the same name only if the product rules genuinely define them that way. Visual similarity does not establish an ownership relationship.

### Do Not Use Fuzzy Matching to Automatically Select an Account

Fuzzy matching may fit certain content search features, but it should not automatically decide the recovery account.

Approaches such as picking the closest name, prefix matching and taking the first result, or treating visually similar characters as equivalent can target the wrong account.

If the user cannot remember enough of their username, route them to a dedicated login-discovery path instead of broadening the query until an account matches.

### Avoid Conflicts Across Components

Rules across the UI, authentication service, database, and cache must be consistent. One component being case-sensitive while another is case-insensitive can produce divergent results.

You may store the rule version to manage changes and investigations. However, adding a version does not resolve conflicts if two records collapse into the same key under the new rule. Migrations must detect conflicts and resolve them before using the result to grant privileges.

## 5. Lookup by Username Without Disclosing the Result Publicly

A public flow can accept a username, identify the internal account, and then process it according to policy. It does not need to immediately return whether the account exists.

Example response:

> If the information matches an account and a supported recovery path is available, instructions will be sent.

This response must not implicitly promise delivery to any additional address the requester enters. The destination must come from a channel already established and eligible on the server.

| Disclosing Behavior | Information That Can Be Inferred |
| --- | --- |
| “Username not found” vs. “Email sent” | Account existence |
| Only real usernames proceed to the MFA screen | Authentication configuration |
| Showing profile picture or real name right after lookup | Link between identifier and profile |
| Returning masked email or phone number | Association with contact information |
| Different status codes, redirect paths, or noticeable timing differences | Lookup outcome despite identical wording |
| Resend API returns different details than the initial API | Outcome can be probed through a secondary path |

Masking an email or phone number does not automatically make it safe to expose publicly. Length, email domain, trailing digits, and the number of options can still aid inference.

Sensitive information should also not be sent down in hidden HTML or API payloads and only masked in the UI. Disclosure boundaries must be enforced server-side.

### Internal Results Can Be More Detailed Than Public Responses

Internally, the system may need to distinguish between not found, wrong scope, retired identifier, ineligible account, or data-loading error. These outcomes serve processing and auditing.

They must not be returned in full to an unverified requester by default. An operational error must also not be treated as permission to proceed on an unconfirmed account.

## 6. The Forgotten-Username User Journey

When a user forgets their username, an illustrative path is to use an established recovery channel to receive instructions or complete a scoped verification.

The steps may include:

1. The user selects “forgot username”.
2. The system accepts contact information in a supported format.
3. The server performs a lookup within the appropriate scope and applies account eligibility, channel eligibility, and abuse controls.
4. The public endpoint returns a generic response without displaying a list of accounts.
5. If an eligible path exists, the system sends instructions to a valid channel determined by the server.
6. The requester completes the designed verification step.
7. The system discloses only the login information permitted for this purpose.

~~~mermaid
flowchart TD
    A[Forgot username] --> B[Enter info via supported path]
    B --> C[Accept with appropriate public response]
    C --> D[Lookup and internal eligibility checks]
    D --> E{Eligible path available?}
    E -- Yes --> F[Send instructions to established channel]
    E -- No --> G[Do not disclose lookup result; guide to other path if allowed]
    F --> H[Verify scoped proof]
    H --> I{Eligible to disclose login info?}
    I -- Yes --> J[Display minimum permitted info]
    I -- Not yet --> K[Grant no extra privilege; handle per policy]
    J --> L[Continue login with remaining requirements]
~~~

This is an illustrative design; not every product must have an email path. An account without a suitable channel may require another authenticator, a sufficiently trusted existing session, or a pre-designed support workflow.

### Send Username Directly or Send a Verification Link?

A product can weigh two options:

- Send the permitted login information directly to the established channel.
- Send instructions or a link to a verification step, then display the scoped information.

The first option is simpler, though the information may sit in an inbox for a long time or appear in message previews. The second option can better control scope and expiration if implemented properly, though it adds a step for the user.

Regardless of the choice, avoid putting unnecessary account details in email subjects, push notifications, or content that might be viewed on a shared device. The receiving channel must be eligible for disclosure purposes, not merely an address present in the profile.

## 7. When One Contact Channel Is Linked to Multiple Accounts

An email address or phone number may legitimately be linked to multiple accounts under the product model. That does not permit a public API to return every associated username and organization.

Policy must be defined for three questions:

- Which scope the requester is trying to search.
- What proof authorizes disclosing each association.
- What information is strictly needed for the next login step.

Do not automatically pick an account by creation order or most recent activity if that choice could be wrong. Likewise, do not automatically merge accounts just because they share an email.

Once the requester satisfies the appropriate conditions, the product may present minimal choices within the permitted scope. Avoid pulling in data from organizations or profiles outside the transaction scope.

### Federated Accounts and Accounts Without Local Usernames

An application may have accounts that only sign in via an identity provider or via methods that do not require entering a username in the current UI.

Do not invent a local username or password just so the forgot-username form returns a result. The journey must accurately reflect the supported login model.

If guiding the user to an identity provider reveals an association with an organization, that level of disclosure must also be evaluated against the requester's authorization.

## 8. Renames, Aliases, and Username Reuse

### 8.1. Renamed Usernames

The product must decide how long an old name remains accepted, for what purpose, and whether it can be used to initiate recovery.

An old name may be retained for audit purposes without remaining a login alias. Not every historical name should be treated as an active recovery key.

If old names are supported, they must map unambiguously to the exact account and be checked against current policy. Do not infer account ownership from free-text history.

### 8.2. Reassigned Usernames

Suppose “an.nguyen” once belonged to account A and was later legitimately assigned to B. A token issued for A must not affect B just because the token contains that username string.

Recovery privileges must bind to the stable account identifier, scope, action, and transaction. A username in a notification or UI is strictly presentational and must never become the source for re-determining the target account.

### 8.3. Aliases Have Their Own States

An alias may be active, retained only for history, or retired. The lookup mechanism must know which states are permitted for the current action.

If the data contains multiple conflicting records, the outcome must be handled as a condition requiring internal resolution. Do not arbitrarily pick one account and proceed to grant privileges.

### 8.4. Closed or Deleted Accounts

Finding a name in legacy data does not prove the account is still eligible for recovery. Lifecycle state and current policy must still be enforced.

A new account reusing the same username or email does not inherit privileges from a deleted account. The login-discovery path must not become a way to resurrect an old identity.

## 9. Server-Side Lookup Model

A conceptual model can separate:

- Internal account and organization scope.
- Username or alias records by type, comparison key, and state.
- Channels permitted for login-information discovery.
- Transactions scoped specifically for identifier disclosure.
- Verification results and granted privilege scope.

An illustrative query:

~~~sql
SELECT account_id
FROM account_alias
WHERE tenant_id = :tenant_id
  AND alias_type = :alias_type
  AND lookup_key = :lookup_key
  AND state = 'ACTIVE';
~~~

Parameters must be passed via proper parameterization mechanisms. Never concatenate raw user strings into the query.

The database and application model must enforce uniqueness rules appropriate to the scope. If multiple accounts are found for a key that should be unique, do not use “take the first record” to mask the issue.

Results can be handled internally as follows:

~~~text
lookupRecoveryTarget(input, allowedScope):
    parsed = parseSupportedIdentifier(input)

    if parsed is invalid:
        return INVALID_INPUT_UNDER_PUBLIC_FORMAT_RULES

    key = applyProductIdentifierRules(parsed)
    matches = lookupAuthoritativeAliases(
        scope = allowedScope,
        type = parsed.type,
        key = key
    )

    if matches has no account:
        return INTERNAL_NO_MATCH

    if matches has conflicting accounts:
        return INTERNAL_AMBIGUOUS_MATCH

    account = loadAccount(matches.singleAccountId)

    if account is not eligible for the requested recovery purpose:
        return INTERNAL_UNAVAILABLE_FOR_PURPOSE

    return INTERNAL_TARGET(
        accountId = account.id,
        tenantId = account.tenantId,
        purpose = requestedPurpose
    )
~~~

These internal results are not a public response contract. The ingestion layer must translate them into responses appropriate to the requester's current authorization.

### Do Not Rely on Cache Results as Final Authority

Caches may hold stale names, outdated states, or recently changed mappings. If caching is used for performance, define how consistency is maintained and re-verify data that affects authorization.

Finding a single record in a cache does not mean the requester has been verified. Before granting privileges or performing sensitive changes, required conditions must be checked against authoritative state.

## 10. Username Discovery Privileges Must Have Their Own Scope

A token or verification outcome used to discover a username should have an explicit purpose. Conceptual example:

~~~text
purpose: DISCOVER_LOGIN_IDENTIFIER
account: fixed account identifier
scope: permitted organization scope
transaction: login-identifier discovery transaction
validity: lifetime per policy
permissions: disclose only information permitted for this purpose
~~~

This is a privilege-model example, not a requirement to use a specific token format.

This privilege must not be accepted by password-reset or MFA-removal APIs simply because it bears a valid signature. Purpose, account, transaction, expiration, and consumption state must still be verified.

If a user retrieves their username and then proceeds with forgot-password, the next step requires its corresponding authorization path. Do not automatically create a full login session after displaying the login name.

When using single-use codes or links, consumption state must be controlled consistently. A canceled, expired, or newly ineligible transaction must not continue simply because the token string remains structurally valid.

### Data Changes Between Issuance and Use

While the user waits to open instructions, the username, channel, account state, or policy may change.

The system needs rules on whether to display current information or require starting over. Never re-lookup the username inside a token and switch to a new account currently using that name.

If the channel is revoked or determined to be no longer eligible, evaluate the impact on issued privileges. Sending an earlier notification does not create a permanent entitlement.

## 11. Anti-Enumeration and Anti-Abuse

Username lookup can be abused to enumerate account lists, link emails to identities, or trigger message floods. Protections must cover the lookup path, instruction delivery, verification, and status queries.

Controls that may be needed include:

- Appropriate rate limits by source, destination, transaction, and context.
- Brute-force controls for verification codes.
- Resend throttling to prevent harassment.
- Monitoring for bulk prefix lookups or identifier variations.
- Uniform handling of responses observable by unverified callers.
- Retry mechanisms when dependencies fail, without relaxing authorization conditions.

Simply adding a random delay does not eliminate timing differences that can be measured repeatedly. Ingestion can be decoupled from processing and delivery, yet the entire public path must still be evaluated for information leakage.

A counter that increments only for real usernames and then returns a distinct rate-limit message can also leak the lookup result. Abuse limits must be designed alongside the response policy.

Unverified lookup requests should not automatically lock all account activity, revoke sessions, or cancel all transactions of the account owner. Otherwise, an adversary could use the support form to cause denial of access.

## 12. Support and Users Without an Eligible Channel

Users may forget their username and lose access to their configured email or phone number. The product must document the paths it genuinely supports, such as:

- Using an authenticator or an existing session that meets policy requirements.
- Using previously issued recovery proof.
- Going through a review workflow if there is an adequate basis and proper authority.
- Concluding with insufficient basis when no viable path exists.

Do not ask for a series of public details and treat correct answers as enough to disclose any account. Date of birth, display name, partial email, or account history recited by the caller may already be known.

Documents also do not automatically tie a person to a username if the product lacks an adequate basis for comparison. Collecting more sensitive data without resolving ownership does not make the recovery path stronger.

Support staff should only view and disclose information needed for their assigned workflow. Do not read out characters bit by bit for callers to guess until right, as the conversation itself can become an enumeration tool.

## 13. Data, Notifications, and Operational Observability

An operational log record may require event code, purpose, scope, processing status, and internal reason. It is not necessary to log raw usernames, emails, or phone numbers at every logging layer.

Data requiring special restriction includes:

- Tokens, OTPs, backup codes, and cookies.
- Still-usable verification links.
- Full lists of accounts attached to a channel.
- Unnecessary identifier details in URLs, analytics events, or data sent to third parties.
- Notification content containing more than what is needed for login-identifier discovery.

Hashing emails or usernames does not automatically make them anonymous data; predictable values can be guessed and matched. Appropriate protections, access controls, and retention periods must be chosen while minimizing collected data.

Useful metrics can include forgotten-username completion rate, delivery errors, cases with no eligible channel, ambiguous results, and signs of bulk enumeration. These help improve the journey without exposing account data.

Lookup results must also not be reused as identity proof in support or risk analysis. “The requester knows the username” only shows they know an identifier, not that they control the account.

## 14. Illustrative Scenarios

### Scenario A: Forgot Username but Still Has Configured Email

An enters an email into the forgot-username path. The public endpoint does not return the login name or confirm account existence.

If the email meets eligibility criteria, the system sends instructions according to policy. After the designed step, An receives the login information within the permitted scope and then continues authenticating with password, MFA, or applicable factors.

**Boundary:** retrieving the username does not automatically create a login session and does not remove MFA.

### Scenario B: Same Username in Two Organizations

Two accounts share the username “binh” in two different organizations. The user starts from an already-determined login scope.

The system queries within the appropriate scope rather than searching globally and picking an arbitrary account. Transaction privileges bind to the exact account and organization.

**Boundary:** do not disclose that the same person or same email has an account in another organization without proper authorization for that disclosure.

### Scenario C: Username Renamed After Privilege Issuance

Chi receives a login-identifier discovery privilege. Afterwards, the old username is changed per policy, and the old name may be used in another context.

The transaction remains bound to Chi's account identifier. The server applies current rules to display info or require appropriate continuation, without transferring privileges by the old name.

**Boundary:** a username may change, but an issued privilege must not change owners based on the name string.

### Scenario D: Knows Username but Has No Proof

Someone enters Dung's exact username and requests sending the login name and a reset link to a new email they provide.

Entering the exact username is not sufficient to accept a new destination. The system uses only an established path or another permitted workflow.

**Boundary:** the identifier-discovery path must not become a channel-swap and account-takeover path.

## 15. Design Pitfalls to Avoid

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Immediately returning a list of usernames by email | Leaks association between channel and accounts | Disclose via a path with appropriate proof and scope |
| Picking the first account on name collision | Recovers the wrong account | Enforce scope and handle ambiguous outcomes |
| Using display name as a unique identifier | Confuses people with the same name | Use established identifiers and proper lookup keys |
| Fuzzy auto-correcting usernames | Merges or selects the wrong identity | Apply consistent rules; do not guess |
| Different normalization between login and recovery | Inconsistent lookup outcomes | Use the same product identifier rules |
| Binding tokens only to username | Privileges may transfer if renamed or reassigned | Bind to internal account, scope, and transaction |
| Accepting a username-discovery token to remove MFA | Exceeds privilege scope | Check purpose and action at every API |
| Sending to an arbitrary email supplied by the requester | Hands information or privileges to an adversary | Server validates path and determines permitted destination |
| Keeping only identical wording | Secondary APIs, timing, or redirects still leak outcomes | Protect all observable public behavior |
| Support revealing characters incrementally for callers to guess | Turns support into an enumeration tool | Verify first; disclose minimally per workflow |

## 16. Design Checklist

A clear username lookup specification should answer:

- Is this looking up an account by username or helping the user recover a forgotten username?
- Within what scope is a username unique?
- Are normalization rules consistent across registration, login, and the database?
- How are old names, retired aliases, and reassigned usernames handled?
- Does the transaction keep the target account and organization stable?
- Can an unverified requester infer outcomes via content, secondary APIs, or behavior?
- If recovering a username via a contact channel, is that channel established and eligible?
- Could the identifier-discovery privilege be misused for password reset, MFA removal, or login?
- What practical supported paths exist for users who no longer have an eligible channel?
- Do logs, notifications, and support staff maintain proper data boundaries?

Secure username lookup must locate the right account and disclose within the right scope. An identifier routes the request; proof decides the privilege; and any credential or session change must still pass its own conditions.
