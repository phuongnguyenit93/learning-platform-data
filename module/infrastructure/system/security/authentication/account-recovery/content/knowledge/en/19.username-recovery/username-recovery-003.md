# Multiple username handling

## 1. Objectives and scope

**Multiple username handling** is how a system handles cases where recovery information leads to multiple usernames or multiple potentially related accounts. The goal is to help users identify the right username without inadvertently disclosing relationships between accounts, granting access to the wrong account, or crossing tenant boundaries.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, recovering a username is an account-identification assistance step. Users must still satisfy sign-in or recovery requirements for password, MFA, or passkeys on the selected account.

An email address receiving a verification code does not mean the person reading the email legitimately owns every account ever linked to that address. A mailbox may be shared, handed over, compromised, or used solely as a notification channel.

This lesson uses illustrative scenarios and architectures; it does not prescribe that every product must allow one email to link to multiple accounts. Designers need to define the product's identity model before choosing how to handle it.

After this lesson, learners can:

- Distinguish multiple aliases of one account from multiple independent accounts.
- Determine which results are permitted for disclosure after verifying the recovery channel.
- Design selection lists and safe handoffs to the right account.
- Prevent account enumeration, tenant hopping, and use of stale results.
- Control pagination, notification sending, and support tools when multiple results exist.

## 2. "Multiple usernames" can represent different models

### 2.1. Do not infer account count from query row count

| Situation | Illustrative example | Appropriate interpretation |
| --- | --- | --- |
| One account has multiple login aliases | `minh.an` and `an.minh` both point to account A | One account, multiple names usable for sign-in |
| One account changed its username | `an2020` changed to `an.nguyen` | Old name may be historical, no longer a valid login name |
| One recovery channel links multiple accounts | Personal email linked to accounts A and B | Two separate accounts requiring the right selection |
| Username is unique only per tenant | `minh` in tenant X differs from `minh` in tenant Y | Tenant context is needed to identify the account |
| One global principal has multiple memberships | One account joins three workspaces | May have only one global username, not three accounts |
| An account signs in via SSO only | Has a display name but no local username/password | Needs guidance toward the appropriate identity provider or portal |
| Stale data or duplicate links | A contact binding entered twice | Data defect, not an extra account to display |

If a query joining accounts, contacts, and aliases returns six rows, the system might actually have only two real accounts. The UI must not automatically display six choices.

### 2.2. Separating identifiers in the data model

A conceptual model might include:

```text
Account:
  stable account_id
  tenant_id or corresponding identity scope
  account_state
  identity_version

LoginName:
  account_id
  tenant_id
  username
  normalized_username
  name type: PRIMARY / ALIAS / HISTORICAL
  login allowed status

RecoveryContactBinding:
  binding_id
  account_id
  tenant_id
  contact_reference
  verification status
  whether permitted for username recovery
  binding_version
  revocation timestamp if any
```

A stable internal identifier is the basis for linkage. Username is mutable data and should not serve as the sole key for routing an existing operation.

The uniqueness scope of usernames must be clearly defined: global or per-tenant. If the product uses a global principal, model memberships separately; do not artificially duplicate accounts just to fit a fixed-tenant design.

## 3. Invariants of a multi-result flow

| Invariant | Design consequence |
| --- | --- |
| Do not expose account count before view authorization | Public requests do not return `matchCount`, usernames, or discovered tenants |
| Contact proof alone is insufficient for all accounts | Each result requires its own disclosure policy check |
| Aliases do not multiply account counts | Group by account identifier and proper scope |
| Historical usernames are not presented as active | Read current status and currently valid names |
| Results stay strictly within the granted scope | Discovery tokens do not allow querying arbitrary account IDs |
| Selecting an account does not create a login session | Transition to sign-in or next recovery step with separate authority |
| No cross-tenant boundary crossing | Data and actions are checked against the authoritative tenant |
| Information is re-checked at time of use | Stale lists do not permit disclosure or continuation after binding revocation |
| Do not auto-modify accounts due to multiple matches | No account merging, bulk resets, or automatic username changes |

OWASP notes that messages, HTTP status codes, and timing differences can help outsiders enumerate accounts. Generic responses must be implemented consistently across both UI and API. [OWASP — Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

In this lesson, preventing enumeration does not mean authorized users still receive vague answers. Once eligible, the system must provide useful information within what policy permits.

## 4. Normalizing recovery channels without falsely merging identities

### 4.1. Normalization must match verified data

Do not blindly apply all of the following rules to every email:

```text
Convert the entire address to lowercase.
Remove all dots before the @ character.
Remove the part starting with a + sign.
Rewrite multiple domains into one assumed equivalent domain.
```

Those transformations can merge distinct addresses or match accounts outside the scope of verified evidence.

RFC 5321 states that local-part semantics belong to the domain's host and notes that the local-part may be case-sensitive, whereas domains are case-insensitive per DNS rules. Do not infer a universal alias rule for all email providers. [RFC 5321 — Mailbox and General Syntax](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4).

Applications need a normalization policy defined from registration, verification, and contact storage onward. When supporting internationalized addresses or provider-specific rules, use appropriate parsers and policies rather than arbitrary string replacements.

If changing the normalization policy, resolve existing conflicts and re-evaluate bindings. Do not let the username recovery flow use a "broader" algorithm to inflate matches that registration flows never verified.

### 4.2. No fuzzy search before verification

Do not expand an address into:

- Near-miss addresses differing by one character.
- Phonetically similar usernames.
- Phone numbers with matching suffixes.
- Accounts with the same full name or company inferred from the domain.

Such heuristics may help inside controlled support tools, but they are not proof allowing username disclosure over another channel.

Owning a corporate domain also does not automatically grant a requester permission to view every username with an email on that domain. Tenant administrative rights and permission to use a recovery contact are two distinct relationships.

### 4.3. One shared mailbox is not a single human

For example, `support@example.org` may be used by multiple employees. A former employee's address may be reassigned by the organization to someone else. An email verified years ago does not prove the current holder is the person who created the account.

Policy for these cases may require pre-established additional proof, limit output to hints, or route to appropriate support. Do not assume a fresh OTP sent to a mailbox validates every historical link.

## 5. Multi-result username lookup flow

### 5.1. Public step does not expose cardinality

The user enters a contact or selects a service context. The server responds uniformly, for example:

> If this information meets recovery requirements, instructions will be sent through the appropriate channel.

Do not return the following fields to unauthorized callers:

```json
{
  "found": true,
  "matchCount": 4,
  "usernames": ["minh.an", "minh.work", "minh.admin", "minh.old"]
}
```

Even returning "multiple accounts found" confirms a sensitive link between the contact and the system.

Rate limiting, coalescing repeated requests, and asynchronous delivery help curb abuse. The public response need not wait for queries across all tenants or wait for the email provider's response.

### 5.2. Channel verification and scoped discovery permission

Reference flow:

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant C as Established channel
    participant D as Identity store
    U->>R: Request username lookup
    R-->>U: Uniform public response
    R->>D: Check eligibility and plan verification
    R->>C: One appropriate instruction, not bulk lists
    U->>R: Complete request proof
    R->>D: Verify scope, policy, and contact binding
    R->>D: Build permitted result set and discovery grant
    R-->>U: List within granted scope
    U->>R: Choose a result via selection reference
    R->>D: Re-verify target and current permissions
    R-->>U: Username or appropriate continuation guidance
```

A discovery grant is temporary permission to view permitted results. It is neither an account sign-in session nor a reset grant.

If using an email link, `GET` should only render an intake page. An intentional and properly protected submission step verifies the token and creates the discovery context. Do not let link scanners accidentally consume the grant or fetch account data merely by opening the URL.

A token can be single-use to exchange for a time-limited discovery session. Viewing the list may require multiple requests for pagination within that lifetime; do not confuse a "single-use token" with "every result page can be read strictly once."

### 5.3. Permitted result set differs from contact-matched accounts

Let:

```text
M = accounts matching the contact in system data
E = accounts currently eligible for username recovery
D = accounts permitted for disclosure in the verified context

Displayed results = M ∩ E ∩ D
```

An account may match the contact yet fall outside `D` because it requires stronger proof or is disallowed from appearing in a global recovery portal.

Thus, the count of displayed results is not the total number of accounts linked to the contact. Do not add a note saying "two administrative accounts were hidden," because that note itself discloses out-of-scope accounts.

If no results are permitted, the message should state that no username can be provided under the current process and guide toward alternative steps. Do not assert with certainty that the user has never had an account.

## 6. Displaying multiple usernames so users choose accurately

### 6.1. Choosing disclosure level per policy

There are three common presentation approaches to weigh:

| Presentation approach | When it may fit | Risks or limits |
| --- | --- | --- |
| Display full usernames in an authorized context | Current contact binding, appropriate sensitivity, and policy permits | A compromised mailbox can expose usernames |
| Display hints, then require an extra step for full value | Username or account relationship is more sensitive | Hints may collide and require clear continuation flow |
| Direct to organization portal or identity provider | Accounts managed by a tenant or SSO | Should not disclose the organization if context is not yet authorized |

A username might be public elsewhere, yet the link "this contact has an account at that organization" can remain sensitive. Disclosure decisions must evaluate both the identifier and the association created by the list.

NIST emphasizes assessing privacy risks, usage limits, and controlling data disclosure in identity services. This is a reference basis for designing the level of information provided; it is not a rule requiring every system to display the exact same fields. [NIST — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63b/privacy/).

### 6.2. Enough information to distinguish without attaching profiles

Example of a policy-permitted list:

```json
{
  "items": [
    {
      "selectionRef": "sel_demo_random_A",
      "usernameHint": "m***.an",
      "contextLabel": "Personal account",
      "nextAction": "CONTINUE_USERNAME_RECOVERY"
    },
    {
      "selectionRef": "sel_demo_random_B",
      "usernameHint": "m***.hoc",
      "contextLabel": "Learning workspace",
      "nextAction": "CONTINUE_USERNAME_RECOVERY"
    }
  ],
  "nextPageRef": null
}
```

The references above are dummy data; real implementations need unpredictable values and per-use authorization checks.

`contextLabel` appears only if permitted for disclosure. Do not use administrative roles, balances, transaction history, or last sign-in times as convenience labels for someone in a low-assurance recovery flow.

If two hints look identical, such as both becoming `m***n`, an approved differentiator is required: a user-defined label, an already-authorized context, or an additional verification step. Do not force users to guess randomly and run resets to see which account is theirs.

Showing only hints without a valid way to obtain a usable username fails the recovery goal. The flow must lead to the full username or the right sign-in portal once policy conditions are met.

### 6.3. Aliases and historical usernames

For a single account with multiple aliases:

- Create only one account choice.
- Prefer the primary username currently valid for sign-in.
- Display additional aliases only if they remain valid and genuinely help the user.
- Do not return the entire rename history as a bonus after email verification.
- If no valid local login name remains, provide appropriate guidance instead of old usernames.

Deduplication must rely on account ID and identity scope. Two distinct accounts sharing the same username across two tenants must not be merged merely because the username strings match.

### 6.4. Never implicitly pick the "first" account

A `LIMIT 1` query is not a multi-account handling policy. Row order can depend on indexes, creation timestamps, or an implementation change.

When multiple permitted results exist, do not automatically pick:

- The most recently created account.
- The most recently signed-in account.
- The highest-privilege account.
- The first account returned by the database.
- The account whose username looks closest to the input.

If a product has a "default account" rule, that rule must be pre-established, grounded in business logic, and not deprive the user of selecting other permitted results.

## 7. Pagination and list limits

### 7.1. Pagination stays within discovery authorization

A contact can link to many accounts due to legacy data, multiple memberships, or account-creation abuse. Do not dump the entire list into one email or an unbounded response.

Reference design:

- The result set is built after filtering by disclosure conditions.
- Server enforces a maximum items-per-page limit.
- Cursors or page references are bound to the discovery session, result set, scope, and expiration.
- Every page verifies the session and current disclosure conditions.
- Totals, page counts, and "more results" indicators reflect only permitted items.

Do not return `totalMatches=200` if the requester is only allowed to see three items. A cursor should not encode a raw offset across the entire account list and inadvertently leak hidden item counts.

### 7.2. Resource bounds differ from silently truncating results

Illustrative example: at most five items per page, discovery session lasts ten minutes, and a page-read budget applies per policy. These numbers require measurement before deployment.

If the backend hits its maximum work threshold, do not say "here are all your usernames" when only the first portion was processed. You can ask for a more specific, already-authorized context or guide the user to appropriate support.

Do not expose an endpoint allowing continuous probing of tenant IDs to find which tenant owns an account. Adding context filters also needs anti-enumeration protection.

### 7.3. Stable lists, yet permissions are always re-checked

A temporary result set can be saved by account IDs permitted at verification time. This keeps pagination stable and avoids automatically injecting newly created accounts into an old discovery grant.

However, a snapshot is not a blanket license to disclose until expiration regardless of changes. Before every render or selection, re-check relevant bindings and states.

An account newly linked to the contact after the session was issued does not automatically appear in the old result set. If the user wants to search against the new state, the system evaluates a new request under current policy.

## 8. Tenant boundaries and per-account policies

### 8.1. Caller context must not self-expand scope

OWASP recommends treating client-supplied tenant IDs as selections to verify, not proof of access; random identifiers also do not replace authorization. [OWASP — Tenant Identification and Context Management](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html#1-tenant-identification-context-management).

Applied to username recovery:

- Entering a tenant ID does not grant permission to view usernames in that tenant.
- A discovery session issued on tenant X's portal cannot query tenant Y.
- Administrative accounts may require stronger disclosure conditions than standard accounts.
- A global discovery portal, if present, must be an explicitly designed and authorized capability.

An internal service might need to query across tenants to support global discovery. It must use an approved service identity and work scope; do not spoof a tenant from the request to bypass isolation controls.

### 8.2. Account policies can differ

| Entity type | Possible policy choice |
| --- | --- |
| Active personal account | Permit providing username via verified recovery contact |
| Enterprise account | Provide only on the organization's portal or via tenant-approved workflows |
| Privileged account | Require additional proof before full disclosure |
| SSO account | Direct to the configured provider or sign-in portal |
| Account held for incident | Do not use discovery to unlock; follow separate secure handling |
| Deleted account | Do not recover from historical or tombstone data via this flow |
| Service account | Exclude by default from personal self-service recovery |

These are illustrative options. Accounts hidden by policy must not turn into entries bearing sensitive explanatory labels for unauthorized callers.

### 8.3. Caches and background jobs must preserve scope

Caching results keyed only by email can return a list granted for one session to another session. Cache keys and authorization checks must reflect factors that alter results: discovery session, result set, tenant scope, permission version, and policy.

Background jobs sending emails or building result sets must preserve the request's authoritative scope. Do not let a worker query more broadly and dump all results into a template.

Username recovery data should not be cached as public content at a CDN. Sensitive pages require appropriate cache-control headers and must avoid sending data to third-party analytics tools.

## 9. Selecting an account and safe handoff

### 9.1. Selection reference is strictly session-scoped

Do not use a payload like this as the basis for authorization:

```json
{
  "tenantId": "client_chosen_tenant",
  "accountId": "client_chosen_account",
  "action": "RESET_ALL_CREDENTIALS"
}
```

In the proposed design, the client submits a server-issued `selectionRef` for a specific item within the permitted result set. The server looks up that item **within the current session**, rather than looking it up globally and trusting it.

A selection reference needs to be bound to:

- Discovery session and result set.
- Authoritative account ID and tenant.
- Contact binding or relevant proof.
- Binding version, state, and policies requiring re-evaluation.
- Permitted action and expiration.

Unguessable values help reduce probing, but do not replace these checks.

### 9.2. Java pseudocode for the selection step

The snippet below illustrates checks prior to disclosure and creating the next step; helpers represent server-side business components, not a state-declaring client API.

```java
SelectionResult select(
        VerifiedDiscoveryContext context,
        SelectionCommand command) {

    transportPolicy.requireValidCsrfAndOrigin(context, command);
    limits.requireSelectionAllowed(context);

    return transaction.required(() -> {
        DiscoverySession session = sessions.lock(context.sessionRef());
        session.requireBoundTo(context);
        session.requireActiveAt(clock.instant());
        session.requirePurpose("USERNAME_DISCOVERY");

        SelectionEntry entry = selections.lockWithinSession(
                session.id(), command.selectionRef());

        entry.requireUnusedAndUnexpired(clock.instant());
        session.requireContainsResultSet(entry.resultSetId());

        // Read within the authoritative entry's scope, not from client accountId.
        AccountView account = directory.loadCurrent(
                entry.tenantId(), entry.accountId());

        ContactBinding binding = contacts.loadCurrent(
                entry.tenantId(), entry.bindingReference());

        binding.requireSameAccountAndVerifiedContact(
                account.reference(), session.contactProofReference());
        binding.requireVersion(entry.bindingVersion());

        DisclosureDecision decision = policy.recheckSelection(
                session, entry, account, binding);

        decision.requireAllowed();

        // Helper supplies only fields and next step permitted by decision.
        UsernameDisclosure disclosure = renderer.allowedFields(
                account, decision);

        Continuation next = continuations.createWithinDecision(
                session, account, decision);

        entry.markUsed();

        audit.recordUsernameSelection(
                session.id(), account.reference(), decision.code());

        return SelectionResult.of(disclosure, next);
    });
}
```

In the example:

- Session and proof must be verified before constructing `VerifiedDiscoveryContext`.
- The binding-check helper must verify currently valid state, not merely matching address strings.
- `policy.recheckSelection` handles changes in username, account status, and policy since list creation.
- If only hints are allowed, the continuation must not sneak the full username into a URL or prefill field.
- If the account is not yet permitted to disclose details, do not create a broader continuation.
- Lock ordering and read consistency must be designed for the real state store.

If the directory lives in an external system, a local transaction does not produce an atomic snapshot across all systems. Versioning contracts, revocation mechanisms, or authoritative confirmation before disclosure are required; do not assume stale cached data remains valid.

### 9.3. Next steps bind to a single account

When the user selects account A, the system can:

- Provide A's currently valid username if disclosure conditions are met.
- Open the right-context sign-in page with permitted hints.
- Transition to an additional verification step for A.
- Start a separate password reset request for A when the user explicitly chooses that action.

Do not create reset grants for the entire result set, disable MFA across linked accounts, or auto-sign-in merely from viewing the list.

If a handoff token exists, it must bind to one account, tenant, and purpose. `CONTINUE_LOGIN` or `CONTINUE_USERNAME_RECOVERY` privileges must never be interpreted by middleware as `AUTHENTICATED_ACCOUNT`.

A user wishing to act on a second account returns to the list or takes another continuation within the granted scope and lifetime. Selecting account A does not alter account B's state.

### 9.4. Username recovery is not account linking

Two accounts sharing an email remain two distinct objects if the product model defines them as such. Recovery must not merge data, transfer ownership, or combine their histories.

If an account-linking or merging feature exists, it requires separate policy and proof for each account. Picking from a username lookup list is not consent to merge.

## 10. Handling data changes during recovery

### 10.1. Username changes and reuse of old usernames

Suppose when building the list:

```text
account A has username: minh.an
```

Later A renames to `an.minh`, while `minh.an` is assigned to account B.

If the selection stored only the string `minh.an`, choosing the old entry could point wrongly to B. Thus, selections must bind to the stable account ID; at use time, read account A's currently valid username.

A policy may invalidate old selections and require refreshing the list when `identity_version` changes. If continuing with the new name is allowed, re-evaluate disclosure conditions and update displayed info. Never present a historical name as if it were still usable.

Sign-in handoffs must also preserve the stable target account and re-check data at use time. If the hinted username changed, do not silently target a different account now holding that name.

### 10.2. Contact changes or revocations

The following changes can render old proof insufficient:

- The contact is removed from the account.
- The binding transitions to an unverified state.
- The contact is marked as compromised / lost control.
- Tenant policy no longer permits that channel.
- The account is moved to another recovery method.
- The discovery context is revoked due to suspected abuse.

Discovery sessions and selections need version checks or corresponding revocation mechanisms. Short TTLs shrink the risk window, but do not replace state checks.

If a new contact is added to an account after a discovery session was issued, the old session does not gain permission to view that account. Expanding the result set requires a fresh evaluation.

### 10.3. Disabled, deleted, or tenant-migrated accounts

Old lists must not resurrect a deleted account. Data kept for operations or audits does not automatically become a recovery result.

For disabled accounts, distinguish the policy for providing usernames from sign-in permission. Allowing identification of an account does not mean permitting re-enabling it. Conversely, if policy forbids disclosing disabled status, messages must avoid confirming sensitive reasons.

When an account moves tenants, old selections and handoffs must be re-evaluated under the new scope. Do not allow temporary references from the old tenant to continue operating inside the new tenant.

### 10.4. User reports an account in the list is not theirs

Do not automatically delete the account or unlink the contact merely because someone holding a discovery session clicks "not mine." That action could reflect a misattributed link, a shared mailbox, or a reassigned contact.

The system can accept the report within an appropriate scope and open a review workflow. Ownership or recovery channel changes require separate proof and authorization.

If unauthorized linking of a contact to an account is discovered, address the origin of the link, active discovery sessions, and any data that may already have been disclosed.

## 11. Abuse prevention and avoiding bulk sending

### 11.1. Multiple accounts should not multiply emails

A request matching 20 accounts should not automatically generate 20 emails, 20 OTPs, or 20 password reset links. That exposes account relationships inside the inbox, creates annoyance, and adds load on downstream systems.

A notification plan can consist of one verification instruction or one scoped discovery link. Only after the user picks the right account and explicitly requests the next action does the system evaluate sending a notification specific to that account.

Do not place username lists, administrative roles, or organization names in email subjects or lock-screen notifications. If policy permits sending usernames via email after verification, send only data within the approved scope.

### 11.2. Delivery channels must come from established bindings

Do not let callers specify a different `sendTo` to redirect the list to an arbitrary address. If multiple contacts exist, channel choice must also be checked against policy and avoid exposing unauthorized channels.

The user-entered address serves lookup under normalization rules; delivery and authorization decisions must resolve against currently established contact bindings. Do not grab a similar record and send data to a new address merely because two strings look alike.

### 11.3. Rate-limiting layers that must work together

| Scope | Goal |
| --- | --- |
| Request source | Curb bulk contact probing and automation |
| Contact or protected lookup key | Curb email bombing and repeated code requests |
| Tenant or service group | Prevent one scope from exhausting shared resources |
| Discovery session | Bound page reads, selection tries, and handoff creation |
| Global service | Bound fan-out, background jobs, query counts, and result set size |

Contact-bound limits should use appropriate references or protected keys, avoiding raw emails in URL caches or operational logs. Keyed HMAC can support rate-limit lookups; unkeyed hashes of emails do not keep addresses secret against probing from common email lists.

Wait times and attempt thresholds should be tuned to risk, baseline traffic, and user experience. Do not treat an illustrative threshold as a universal standard.

Attacks against username recovery should not automatically lock sign-in for all accounts matching the contact. Unverified requests must also never revoke sessions, disable MFA, or change usernames.

### 11.4. Retries and background jobs must preserve scope

When a worker resends a notification or rebuilds a result page, it must not automatically add accounts outside the granted result set.

Idempotency keys should include the appropriate request scope. Two requests in different tenants or two distinct discovery sessions must not be wrongly coalesced merely because the contact matches.

If data or policy changed, retries must re-check conditions before disclosing. Being permitted on a prior run does not guarantee permission remains valid on a later run.

## 12. Audit and support tools

### 12.1. Log decisions without copying entire lists

Illustrative events:

| Event | What needs to be captured |
| --- | --- |
| `username_recovery.request_accepted` | Request accepted and entry portal scope |
| `username_recovery.contact_proof_completed` | Which proof was checked, lifetime, and outcome |
| `username_recovery.discovery_scope_created` | Which discovery permission was granted and under which policy |
| `username_recovery.result_page_disclosed` | Which page or subset was provided within which scope |
| `username_recovery.selection_accepted` | Selected account and disclosure decision |
| `username_recovery.selection_rejected` | Internal reason such as expired, wrong session, or binding changed |
| `username_recovery.handoff_created` | Target account and continuation purpose |
| `username_recovery.linkage_disputed` | Report of misattributed link requiring investigation |

Audits can store case IDs, discovery session references, result set references, tenant/account references of decisions, and policy versions. There is no need to copy all usernames and contacts into every event.

Tokens, cookies, bearer selection secrets, and verification codes must not be logged in audits. If `selectionRef` acts as a bearer token in a design, use a separate non-actionable audit reference.

Internal counts and exclusion reasons can assist investigations but require appropriate read permissions. Do not reflect those fields out to public APIs or support dashboards lacking matching authorization.

### 12.2. Helpdesk must also obey disclosure scope

An internal tool permitted to look up all accounts by email does not mean staff may read every result aloud to a caller.

Support procedures need to:

- Define approved evidence and scope.
- Restrict which fields can be viewed and provided.
- Record the actor, decision, and selected target.
- Provide a path when users no longer control the contact.
- Not rely on full name, workplace, or public info to grant broader access.

If staff are allowed to run lookups for investigation, that investigative permission must be separated from permission to disclose to a recovery requester.

### 12.3. Metrics to observe

Useful metrics include the rate of requests with multiple permitted results, rate of users picking the wrong account or reporting unrecognized accounts, rate of selections expiring due to data changes, average notifications per request, and cross-session/cross-tenant access attempts.

Counting permitted results and total matching accounts are two distinct metrics. Reports need restricted view access if linking a contact to multiple accounts is sensitive.

Track completion outcomes too: did the user obtain a usable username or reach the right sign-in portal? Counting only emails sent successfully does not evaluate how well multiple username handling works.

## 13. Illustrative scenario

An established contact appears in the following records:

| Record | Status |
| --- | --- |
| Account A: `minh.an` | Active personal account, discovery permitted |
| Alias A: `an.minh` | Still-usable alias of account A itself |
| Account B: `minh.hoc` | Active learning account, permitted by policy in current context |
| Account C: `minh.quantri` | Privileged account in another tenant, not disclosed in this session |
| Account D: `minh.cu` | Deleted; data remains in historical area per policy |

After proof and scope are evaluated:

1. A and alias A are grouped into a single choice.
2. B is a separate choice.
3. C does not appear, nor is there a message stating an admin account is hidden.
4. D is not brought back into the recovery flow.
5. The user selects B; the server re-checks B's binding and policy.
6. The system provides B's username or a continuation step matching the approved disclosure level.
7. Signing into B still enforces password, MFA, or SSO as usual.

If B's contact is revoked after building the list but before selection, selecting B is rejected or requires a new workflow per policy. Do not supply the username just because it was present in the snapshot.

The correct outcome of the scenario is two permitted choices, not five data rows and not automatically picking account A based on query order.

## 14. Verification criteria for implementation

This table states verification requirements for implementers, not a report that a specific system has been tested.

| Scenario | Required outcome |
| --- | --- |
| Contact matches 0, 1, or many accounts before verification | Public response discloses neither count nor usernames |
| One account has multiple aliases | Not multiplied into multiple accounts |
| Two tenants share the same username string | Not wrongly merged |
| Contact changes or binding removed after issuing session | Old disclosure permission is re-evaluated |
| Username changed then old name reassigned to another account | Selection remains bound to account ID, not pointing to new holder |
| Tampering with `selectionRef` to another session | Cannot read or select items outside the session |
| Tampering with tenant ID or account ID in request | Cannot expand granted scope |
| Reading next page with another session's cursor | Rejected |
| Out-of-scope accounts are hidden | Totals and pagination indicators do not leak hidden items |
| Dataset exceeds processing limit | Does not falsely state the list is complete; provides suitable continuation |
| Selecting account A | Does not create reset grants or alter account B |
| SSO-only account | Does not create a local password or wrong reset instructions |
| Deleted account or deactivated tenant | Does not restore permissions from historical data |
| Shared or handed-over mailbox | Policy does not assume ownership of all accounts |
| Repeating a multi-result request | Does not multiply into per-account emails or OTPs |
| Username or label contains HTML | Displayed properly encoded, no code execution |
| Inspecting logs, caches, traces, and support tools | No tokens or lists outside permitted scope |
| Under username enumeration attack | Legitimate user sign-in paths are not bulk-locked |

The flow's completion condition is that an authorized user identifies the target account and continues in the right context. All permissions for sign-in, password reset, or factor recovery must still be decided separately for that account.

## 15. References

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): avoiding account enumeration through responses and observable differences.
- [OWASP — Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): tenant context, object authorization, and data isolation.
- [RFC 5321 — Simple Mail Transfer Protocol](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4): email address semantics and limits of normalization assumptions.
- [NIST SP 800-63B-4 — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63b/privacy/): privacy risks and controls on identity data usage and disclosure.
