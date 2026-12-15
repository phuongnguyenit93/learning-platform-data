# Identifier Alias Policy — Identifier Alias Policy in Account Recovery

## 1. Why Do Aliases Affect Recovery Safety?

A person may sign in using a username, primary email, secondary email, or an organization-issued identifier. Values that resolve to the same account are called **identifier aliases**. Aliases help users locate their accounts when they remember an old address or alternate login name, yet they also create additional paths into the recovery flow.

In account recovery, mis-mapping an alias can be far more severe than a search bug. The system might send a password reset link to the new owner of an old address, allow adding MFA to the wrong account, or mistakenly merge two identities. Therefore, an alias policy must explicitly define which values are recognized, which account they belong to, what purposes they serve, and how long they remain valid.

This lesson belongs to the identifier handling section of the secure account recovery module. The focus is protecting account and recovery-channel selection when users lose their password, MFA, passkey, or authentication device. Aliases help identify the target; simply knowing or entering an alias is not proof of account ownership.

After this lesson, learners can design a clearly scoped alias policy, distinguish normalization from alias recognition, manage binding lifecycles, and prevent granting recovery privileges through stale or ambiguous mappings.

## 2. Separating Account, Alias, and Proof-Delivery Channel

At least four concepts must be distinguished:

| Concept | Meaning | Example |
| --- | --- | --- |
| Internal account identifier | Stable key representing one account | `principalId = p-781` |
| Lookup alias | Value permitted by policy to map to the account | Username `lan.nguyen` |
| Contact address | Place receiving notifications or communications | Billing email |
| Eligible recovery channel | Channel registered, verified, and permitted in recovery policy | Backup email authorized to receive challenges |

An email address may hold multiple roles, yet each role must be granted explicitly. A billing email does not automatically become a login name. A login email does not automatically gain permission to receive MFA-removal links. Verifying a new address only proves control of that address at verification time; it does not prove the controller owns a prior account.

Usernames typically cannot receive mail. When a user enters a username, the system resolves `principalId` and selects a registered, eligible channel belonging to that account. The system must never interpret arbitrary input strings as delivery destinations.

An overarching principle is:

```text
Valid alias -> identify candidate account
Verified proof + policy -> determine recovery privilege
```

These two steps are independent. Finding an account does not grant permission to change passwords, disable MFA, add passkeys, change emails, or revoke sessions.

## 3. Normalization Is Not Alias Recognition

**Normalization** produces a comparison key per system-accepted rules. **Alias recognition** is the decision that an identifier is bound to a specific account. Never turn every visually similar string into equivalent aliases.

For example, a product may treat `Lan.Nguyen` and `lan.nguyen` as the same username if policy from registration onward is case-insensitive. That does not justify inferring that every email address with dots, plus signs, or similar characters belongs to one person.

| Identifier Type | Rules to Define | Dangerous Inference |
| --- | --- | --- |
| Username | Casing, Unicode, character set, length, namespace | Auto-swapping lookalike chars and pointing to another account |
| Email | Address parsing, domain and local-part handling per supported policy | Stripping all dots or `+` suffixes across all providers |
| Phone number | Country, storage format, extension handling if any | Treating a string without a country code as globally unique |
| Federated identity | Trusted issuer and stable subject pair | Auto-linking two identities simply because display emails match |

An email's domain and local-part follow different rules. Never apply a whole-email lowercasing transform or a single provider's quirk unless the system has defined and controlled the semantics of that transform. If a product already enforces a case-insensitive address policy, the recovery flow must use the exact same policy as registration and login while resolving existing collisions.

With Unicode, normalization and confusable detection serve different goals. Two names looking alike does not mean the same principal owns them. A new name may trigger warnings or rejection under anti-spoofing policy; visual similarity should never be used to redirect recovery requests.

A normalization rule change alters the meaning of lookup keys. Before rollout, evaluate whether existing aliases collapse into the same key. When collisions occur, never randomly pick the first record and never auto-merge accounts.

## 4. Data Model and Policy Invariants

The following example describes an alias record. Values are illustrative data, not a mandatory configuration for every product.

```yaml
aliasId: a-204
principalId: p-781
realmId: workspace-vn
kind: EMAIL
lookupKey: lan@example.com
roles:
  - LOGIN
  - RECOVERY_DELIVERY
state: ACTIVE
verifiedAt: 2026-10-01T08:00:00Z
bindingVersion: 4
```

`realmId` represents the identity scope, such as a tenant or independent account space. `roles` specifies granted purposes; `state` denotes validity; `verifiedAt` is a verification record, not a guarantee that the channel has never been compromised.

A production model may separate alias, contact, and recovery-method tables. What matters is maintaining these invariants:

1. **Lookup must resolve uniquely within the proper scope.** For roles used to locate an account, a key comprising namespace or realm, identifier type, and normalized value must resolve to at most one active account.
2. **No ambiguity over identifier type.** If a string could be both a username and an email, the UI or lookup policy must specify the meaning; never try multiple types and pick the first account found.
3. **Aliases are not the transaction's root key.** Once the mapping is resolved, the transaction pins the stable `principalId`; do not repeatedly re-lookup the email to identify which account to modify.
4. **Lookup privilege and challenge-delivery privilege are separate decisions.** Holding the `LOGIN` role does not imply holding `RECOVERY_DELIVERY`.
5. **Bindings have versions and lifecycles.** Changing owners, changing state, or changing usage rights must update the data used to evaluate validity.

If a product allows multiple family members to share a contact email, that email cannot simultaneously act as a unique discovery key for each member without additional policy-approved disambiguating information. Options include withholding the lookup role from shared emails, requiring another identifier, or designing an account-selection step after appropriate verification. Never return the family account list to anyone who merely enters an email.

Similarly, if the same username is permitted across multiple tenants, a trusted tenant context is required throughout the flow. Never let a user change the tenant at the final step to redirect a challenge to a same-named account in another organization.

## 5. Alias Lifecycle: Adding, Using, Revoking, and Transferring

### 5.1. Adding an Alias to an Existing Account

A flow to add an email as a recovery alias may include:

1. The user authenticates to the exact account; sensitive actions require re-authentication or supplemental proof based on risk.
2. The server creates an alias-addition request bound to `principalId`, type, scope, and specific purpose.
3. The system sends verification proof to the proposed address. The pending record is not yet usable for account recovery.
4. Upon receiving valid proof, the server verifies expiration, single-use status, transaction authorization, and lookup-key contention.
5. In an atomic transaction, the system activates the eligible binding, increments the version, and records a security event.
6. Change notifications are sent over appropriate secure channels; high-risk cases may require a waiting period or review workflow.

Verifying the proposed address does not replace authenticating the account owner in step one. If anyone could supply a victim's `principalId` and then verify their own email to add an alias, the system would permit account takeover.

Likewise, never auto-add an alias just because a user is in recovery claiming “my old address no longer works”. Losing all channels requires a dedicated verification workflow; a new address may be used for communication on a support ticket, yet is insufficient to grant privileges on the old account.

### 5.2. States Must Have Clear Meanings

| Illustrative State | Used to Locate Account? | Used to Send Challenges? |
| --- | --- | --- |
| `PENDING` | No | Receives only verification proof for adding the alias, never recovery privileges |
| `ACTIVE` | Per granted roles | Only when holding a recovery role and meeting current policy |
| `SUSPENDED` | Not used to issue privileges; handled per dedicated policy | No |
| `REVOKED` or `RETIRED` | Not used as an active alias | No |

This is an example taxonomy. A product must define its exact states and apply them consistently across APIs, background jobs, caches, and support tools.

An alias suspended due to suspected compromise must not continue receiving reset links merely because it still sits in a contact table. Queries must check role, state, scope, and risk conditions rather than merely grabbing any email belonging to the account.

### 5.3. Revocation and Reuse

When a user drops an old email or phone number, the system must stop using that binding per policy. An address or phone number can be reassigned to someone else; the new holder receiving an OTP today does not prove they own the prior account's history.

Quarantine periods, retaining markers of retired aliases, or prohibiting reassignment of certain identifier types may be used. These choices depend on product, privacy, and retention policies; no single fixed duration fits every case. Historical data needs explicit access controls and retention limits.

If alias reuse for another account is permitted, treat it as a brand-new binding. Never retain the previous owner's recovery privileges, transfer account data, or allow old transactions to execute against the new owner.

## 6. Alias Lookup and Granting Recovery Privileges

A secure flow separates three decisions: parsing the identifier, resolving the mapping, and evaluating recovery policy.

```text
discover(input, trustedRealm):
    key = parseAndCanonicalize(input, declaredIdentifierKind)
    alias = resolveUniqueActiveAlias(trustedRealm, key)

    if alias is absent or ambiguous:
        finishWithoutGrant()
        return genericDiscoveryResponse()

    account = loadByPrincipalId(alias.principalId)
    plan = evaluateRecoveryPolicy(account, alias)

    if plan permits a challenge:
        destination = selectPreviouslyRegisteredEligibleChannel(account, plan)
        createAndDeliverChallenge(account.principalId, destination, plan)

    return genericDiscoveryResponse()
```

This pseudocode depicts decisions, not full production code. Public responses also require asynchronous handling, rate limiting, and timing-difference mitigation. Never let individual branches in pseudocode turn into distinct HTTP responses.

Missing, unverified, revoked, ineligible, or ambiguous cases must never grant recovery privileges. Screens may display a conditional message: “If the information matches an eligible account, recovery instructions will be sent via the registered channel.” Never disclose which alias is the primary email or how many authentication factors the account has.

The challenge destination must come from registered, permitted records. For instance, a user entering a username and adding `sendTo = new-address@example.net` cannot cause a reset link to be sent to that new address. If offering a choice among multiple channels, displaying options and authorizing channel selection must align with the assurance level already reached.

A recovery token should bind to the internal account and a specific purpose, along with necessary validity constraints:

```text
challenge:
    principalId
    purpose
    recoveryTransactionId
    expiresAt
    consumedAt
    deliveryChannelId
    relevantBindingVersion
    relevantSecurityVersion
```

This structure illustrates server-side state; these fields do not need to appear inside public tokens. If tokens are random strings, the server can hash the token to look up the corresponding record. Tokens must be unpredictable, time-limited, and single-use; aliases do not substitute for those requirements.

Upon completion, the system uses the `principalId` bound in the transaction. Never read a client-sent email field at the final step to decide which account receives a password change. Changes to bindings or security state must be re-evaluated per policy before executing the authorized action.

## 7. Handling Contention, Caching, and Concurrent Changes

### Two Requests Claiming the Same Alias

Two transactions can both check “alias does not exist yet”, both verify, and both attempt activation. Checking only in application code is insufficient. Enforce a proper uniqueness constraint in storage for active lookup keys, paired with atomic transactions at confirmation.

If allowing multiple pending claims on one value, explicitly define how activation contention is resolved. One pending claim must not hold a reservation indefinitely, blocking another person from using their own address. On contention, never silently strip an alias from an existing account merely because a new request also verified the address.

### Tokens Still Alive After Alias Changes

Suppose a challenge is created while `a-204` belongs to `p-781`, and the alias is later revoked. If the token stored only the email and re-looked it up at the end, it could point to a different owner. Binding the token to `principalId` prevents that redirection, yet is insufficient if the old channel was flagged unsafe.

Check state and relevant versions. Policy may invalidate challenges tied to a revoked channel, or invalidate more broadly upon account incident detection. A display-name-only change might not require canceling all challenges; changing recovery roles or binding ownership is a security-relevant change.

Final checks, token consumption, and credential changes must be coordinated atomically over the relevant data scope. If version checks allow a concurrent operation to alter the binding before committing results, the system can still act on stale data.

### Caching and Delayed Delivery Jobs

Caches must be invalidated or version-checked when an alias changes state. Short TTLs shrink the stale-data window without guaranteeing correctness for sensitive operations. Authorization paths must query a sufficiently fresh source of truth or an equivalent consistency guarantee.

Delayed delivery jobs must also check whether the binding changed before sending. Stale payloads must not keep delivering secrets to a revoked address. If a message has already left the system and cannot be recalled, server-side challenge invalidation must still prevent the old message from granting privileges outside policy.

## 8. Example: An Old Email Transferred to Someone Else

Lan owns account `p-781`, username `lan.nguyen`, old email `lan.old@example.com`, and a newly verified recovery email. Lan revokes the old email from its recovery role. Later, the provider or organization assigns the old address to Minh.

Minh can prove receipt of mail at the old address. That proof pertains to current control of the address; it does not grant Minh permission to reset the password of account `p-781`.

| Scenario | Expected Behavior |
| --- | --- |
| Minh enters the old email when the binding is revoked | Do not issue a challenge for Lan's account via that binding; public response stays generic |
| Lan enters the active username | System locates `p-781` accurately, then picks an eligible channel under current policy |
| Minh registers a new account with the old email, if policy permits | Creates a new binding for the new account; does not inherit Lan's MFA, passkeys, data, or sessions |
| An old token is used after Lan's channel was revoked | Check scope, version, and validity; never re-resolve the email to Minh's account |
| Lan loses both MFA and the new email | Transition to a permitted verification workflow; never auto-accept the old email simply because it appears in history |

Suppose Minh submits a request to “merge accounts because I own this email”. Support staff must never treat a matching address as sufficient proof for both accounts. Merging accounts or transferring aliases is a distinct workflow requiring clear authorization, proof, and conflict checks.

If the system is unaware that an external address changed hands while an old binding remains active, an OTP alone cannot distinguish Lan from Minh. This is the risk of recycled channels, which must be weighed before letting email or phone serve as sole proof—especially for high-impact actions like replacing MFA.

For federated login, an identity provider changing a user's email does not automatically create a new identity. Mapping should rely on a stable subject identifier within a trusted issuer scope. Conversely, two issuers returning the same email does not mean the two accounts should automatically merge.

## 9. Anti-Abuse and Protecting Alias Information

An account with multiple aliases must not receive multiplied sending budgets or extra code-guessing attempts just because an attacker varies the input. Combine limits across request source, normalized identifier key, internal account post-lookup, and recovery transaction.

Per-account limits are applied internally to aggregate aliases belonging to the same principal. Never return distinct counters or cooldowns that leak whether two emails belong to the same account. At the ingestion boundary, public rules must apply uniformly to existing and non-existing identifiers; decisions on whether to send another message can remain internal.

Two email aliases forwarding into the same mailbox are likewise not two independent proofs. Never treat entering two OTPs from the same underlying controlled channel as equivalent to two distinct factors. Risk evaluation must examine the source of proof and shared compromise exposure, not the count of alias strings.

Logs should record account ID, binding ID, version, and event type as needed for investigation. Restrict full emails or phone numbers, and never log OTPs or links containing tokens. If using an identifier HMAC to correlate events or key rate limits, still protect the key and restrict access; that data does not automatically become anonymous.

Support tools should allow viewing and modifying aliases per specific permissions, with an audit log of actions. Do not let every agent search all accounts by an address or reflect alias history via public APIs.

## 10. Scenarios to Verify During Implementation

| Scenario Group | What Must Be Confirmed |
| --- | --- |
| Valid username, email, and phone | Every lookup path uses the exact type, scope, and normalization rules |
| Case, Unicode, dots, plus signs | No unauthorized equivalence created; collisions never picked arbitrarily |
| Pending, suspended, or revoked aliases | Never used as active recovery bindings |
| Shared contact email | Never used as a unique key without sufficient disambiguation |
| Same username across two tenants | Challenges and final actions cannot cross tenant boundaries |
| Two transactions activating the same alias | Storage constraints preserve uniqueness per policy |
| Binding changed while token is valid | Token does not transfer to a new owner; security changes take effect per policy |
| Delayed mail delivery or stale cache | No privileges granted based on revoked bindings |
| Client swaps email, aliasId, or principalId at final step | Target account still comes from the server-bound transaction |
| Multiple aliases pointing to one account | Does not multiply sends, code guesses, or proof trust level |
| Support agent merges or transfers aliases | Proper proof, authorization, and audit trail; never inferred solely from email match |

Verification must cover failure paths and concurrent changes rather than only confirming that entering a primary email delivers mail. A secure alias policy keeps the target account, scope, and proof requirements intact throughout the entire transaction, even when external bindings change.
