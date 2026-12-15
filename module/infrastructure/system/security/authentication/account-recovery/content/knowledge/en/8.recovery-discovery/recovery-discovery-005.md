# Avoiding Channel Disclosure

In the **Recovery Discovery** chapter of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, **channel disclosure** occurs when a recovery-option lookup flow leaks information about which channels or factors are attached to an account. Disclosed details can include a full email address, a few phone digits, a mailbox domain, MFA type, device names, or the fact that the account has a specific fallback route.

Users who lost a password, MFA, passkey, or authentication device need guidance to find their way back into the account. Yet someone who only knows a username can also use that exact interface to gather intelligence for phishing, channel hijacking, or account enumeration. Good design must specify what information is public, what is disclosed only after appropriate evidence, and what scope that disclosure carries.

This lesson focuses on information-disclosure boundaries during the recovery-option discovery phase. Permission to know part of a channel does not mean permission to replace channels, receive tokens at a new address, or disable MFA.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify channel details that can leak via UI, APIs, errors, response timing, and support flows.
- Explain why partially masking an address or phone number does not necessarily prevent disclosure.
- Design public responses that limit account enumeration and stage hints by authorization level.
- Maintain boundaries between controlling a channel, discovering options, and account recovery authority.
- Provide support paths for users who lost channels without allowing a self-chosen new channel to serve as proof of ownership.
- Set verification criteria for returned payloads, code-sending jobs, logs, and error branches.

## 2. Which Information Needs Protection?

Channel disclosure is not limited to returning full addresses. Even a small value can be useful when combined with data from elsewhere.

| Observable Detail | What Outsiders Can Infer | Potential Risks |
|---|---|---|
| Full recovery email | Address linked to the account | Targeting the mailbox or impersonating the service |
| Partial email and domain | Narrows down plausible addresses | Cross-referencing directories, public profiles, or breach data |
| Last few phone digits | Links account to an already-known number | Enriching data to manipulate support or target the subscriber |
| SMS button shown without email | Account has one channel type and lacks another | Tailoring an approach suited to the victim's setup |
| Device or security key name | Device model or how an organization protects accounts | Crafting contextually plausible phishing messages |
| Count of passkeys or backup codes | Account's fallback preparedness | Identifying targets or disruption paths |
| Redirecting to a specific SSO provider | Relationship with an organization or login mechanism | Targeting associated identity infrastructure |
| Only privileged accounts escalate to special support | Protection tier or role of the account | Prioritizing high-impact targets |

Not every piece of information in this table must be hidden unconditionally in every product. An organization may publicly advertise its identity provider. What is essential is making deliberate decisions on acceptable exposure rather than accidentally leaking private configuration via recovery endpoints.

### Distinguishing Account Enumeration from Channel Disclosure

**Account enumeration** is the ability to infer which identifiers have accounts. **Channel disclosure** is the ability to learn additional factors linked to that account. The two issues often appear together, yet they are not identical.

A response that does not directly say an account exists can still leak via "code sent to number ending in 48." Conversely, even when an account is already known to exist from public sources, the service must still protect the account's private channels.

## 3. Adversary Model During the Discovery Phase

A baseline model assumes an adversary knows the victim's email or username, can submit public requests and observe responses, yet does not control authenticators or recovery channels.

The adversary can compare multiple identifiers, toggle UI options, inspect API payloads, or walk through "no longer have phone," "try another way," and "contact support" branches. They can combine returned snippets with known data to construct a convincing pretext.

Variants to evaluate separately include:

- Adversary has the password but has not passed MFA; they should not automatically learn all security factors.
- Adversary has an old session or limited privileges; check that session's permission to view sensitive details.
- Adversary controls the mailbox; email evidence alone no longer rules them out.
- Compromised support account or staff querying outside their assignment; internal interfaces can leak channels too.

The threat model must state clearly which cases are being defended against. Discreet public responses do not solve an adversary who already controls every channel, yet they reduce intelligence gathering prior to takeover.

## 4. Deciding Disclosure Granularity by Authority and Purpose

Returned information should depend on established authority and specific purpose, not merely on the client submitting a valid account name.

| Context | Appropriate Way to Provide Information |
|---|---|
| Unverified, only entered identifier | General guidance and option catalog that do not reflect account-specific configuration |
| Partial evidence, e.g. password without MFA | Only info permitted by policy at that level; do not automatically return all channels |
| Context permitted to discover recovery options | Minimal hints needed; data may be masked per policy |
| Grant for a recovery operation | Only data needed for that operation and case; no automatic right to change other channels |
| User managing security settings | Check privileges and require appropriate authentication before showing sensitive details |
| Support staff | Permissions scoped by role, tenant, and active ticket; limit fields and audit lookups |

These are context tiers for design, not a rule that passing one step unlocks all information at the next tier. Specify which evidence suffices for which data types.

### Controlled Progressive Disclosure

Progressive disclosure here means releasing additional details only once required authority is established and those details serve the current step. For example, after a policy-accepted check, a user may choose among permitted options; the full address still need not appear if a minimal label suffices.

Controlling an email only proves email control under the performed check. It does not automatically permit knowing every phone number on the account or replacing MFA. If policy demands stronger evidence, preserve that boundary.

## 5. Designing Public Responses That Limit Enumeration

At a stage lacking authority to view private configuration, a notice like this can be used:

> If the details match and the request is eligible, instructions will be sent via an established method.

This sentence states conditional intake; it does not assert an account exists, a specific channel type exists, or delivery succeeded. Avoid pairing a generic message with payloads, error codes, or redirects that reveal the real answer.

| Leaky Signal | Direction to Fix |
|---|---|
| "Email not found" only on unregistered identifiers | Use a public response that does not confirm existence within the chosen scope |
| Real accounts receive `available_methods`, others get empty list | Do not return account-specific lists when lacking sufficient authority |
| Show "Send SMS" button only if account has a phone number | Use generic choices or wait until a context permitted to disclose |
| Error "No backup email" | Do not let error branches confirm private configuration |
| Receipt or tracking endpoint returns per-account send status | Restrict public status to intake acceptance; do not expose lookup results |
| Headers or redirect URLs contain channel type | Inspect HTTP and navigation layers as well, not only rendered copy |

Generic notices must not include false promises. If you do not yet know whether delivery can happen, do not display "SMS sent successfully." Authorized parties may receive more detailed status per policy; that is a separate disclosure decision.

## 6. Data Masking Does Not Replace Access Control

Values like `m***@example.test` or a number ending in `48` can help users recall a channel. Yet they remain disclosed data and may suffice for an adversary to distinguish among several known addresses or numbers.

Answer three questions before using masked hints:

1. Does the viewer already have permission to know this class of information?
2. Is the retained portion genuinely needed for the current step?
3. When combined with hints elsewhere, can more be reconstructed than intended?

For instance, one page retaining the domain, another retaining the mailbox initial, and support reading a few more characters can reveal more together than each piece individually. Maintain a consistent disclosure policy across all product surfaces rather than treating screens in isolation.

### Send Only Data Permitted for Display

If an API sends the full email and JavaScript masks it on screen, the address can still be read from the response or browser memory. Likewise, data placed in hidden fields, HTML attributes, accessibility labels, or CSS-hidden buttons has already been sent to the client.

Masking must happen before data crosses the authorization boundary, according to the context's privilege level. Check mobile apps, accessibility tools, localization strings, and alternate endpoints too.

There is no single masking scheme suited to every channel. If distinguishing specific destinations is unnecessary, a label like "registered fallback method" may suffice. If hints are needed, keep only the minimum and accept that they still carry identifying value.

## 7. Reducing Signals Across HTTP, Timing, and Caching

### Response Consistency

Outsiders can observe HTTP codes, JSON schemas, element counts, payload sizes, headers, next URLs, and error branches. Using the same message copy is insufficient if the remaining parts vary depending on whether the account has a channel.

Design a public response contract by input class and permitted state. You can report malformed email syntax because that concerns the data the user just typed, not account existence. Differences stemming from private lookup results must be evaluated and constrained.

Inspect resend, code-confirmation, method-switching, and progress-tracking endpoints as well. A discreet initial step helps little if the next step returns "this account only has SMS."

### Response Timing

If existing accounts must call a messaging provider while non-existent accounts return immediately, timing can become a signal. You can decouple public intake from lookup and notification delivery using asynchronous processing, with a structured intake response and appropriately equivalent handling paths.

Do not call this an absolute fixed-time HTTP guarantee. Network latency, system load, and various execution branches can still vary. Adding a fixed sleep or random jitter does not by itself eliminate signals if an observer compares many samples.

Evaluation must rely on real behavior, including error branches and timeouts. Avoid letting email or SMS delivery results reflect directly in the timing or status of an unverified endpoint.

### Rate Limits Can Also Leak

If real accounts have an SMS send counter while other identifiers do not, the attempt count before blocking or wait timers can reveal lookup outcomes. Separate public source-and-input rate limits from internal account-based decisions.

A rate-limit response caused by a source sending too many requests can be public if it does not confirm a target account. For internal per-channel or per-account limits, responses must still follow disclosure policy. If counters are keyed by entered identifier, apply them consistently even to unmatched identifiers while managing cost and retention.

Do not rely solely on IP, as multiple users may share a network and adversaries can rotate sources. Also do not let a stranger use resend requests to lock the account or revoke all of the owner's sessions.

### Caching and Observable Data

Responses carrying private channel info must not be served by shared caches to others. Cache policies such as `Cache-Control: no-store` on sensitive responses should be enforced appropriately at the application and intermediary layers.

Never put recovery addresses, phone numbers, or tokens in redirect URLs for tracking convenience. Query strings, referrers, browser history, telemetry, and logs can retain them longer than intended. Using request bodies also fails to protect data automatically if gateways or monitoring tools log payloads verbatim.

## 8. Letting Users Choose Options Without Exposing Private Configuration

### Generic Catalog

At the public stage, the UI can offer choices such as "I can still use an authenticator," "I have backup codes," or "I no longer have these methods." These choices form a general guidance catalog, not confirmation that the account has registered each method.

After the user selects, the server processes according to policy and context. Never let an inapplicable option immediately return configuration details to someone unauthorized to know them. Failure responses for invalid evidence and non-matching cases must follow the same disclosure policy.

### Asking Users to Supply the Channel They Know

A design may ask users to enter the full fallback channel they believe is registered and match it server-side. This reduces the need to display preset hints, yet still requires attempt limits and responses that do not confirm partial correctness.

Do not return "right domain but wrong mailbox" or "matched last few digits" during public matching. Normalization and matching must align with the service's identity model; never merge distinct addresses simply because some providers apply special rules.

If sending a challenge is permitted, the delivery destination must be an accepted channel on the account record under current privileges and policy. A new address or number entered by a requester does not automatically become a trusted channel merely because they received a code there.

If a new address is needed to correspond with support, explicitly record its contact role. Being able to reply at that address must not substitute for evidence authorizing moving the account to a new channel.

### Users Who Lost All Old Channels

Losing channels cannot be solved by gradually disclosing all of an account's addresses and numbers to anyone claiming an incident. Provide routes using remaining authenticators, recovery codes, or a verification workflow designed for that account type.

Support workflows must be able to intake users who lost old emails or devices, yet only provide data and grant authority once corresponding conditions are met. Knowing a name, date of birth, or customer ID may help locate a case, without automatically granting permission to view private channels.

## 9. Server-Side Processing Model

The snippet below illustrates decoupling public intake from lookup results. It is not complete production code.

```text
public_start_discovery(input, request_context):
    validate_public_input_format(input)
    enforce_public_abuse_limits(input, request_context)

    receipt = persist_minimal_intake(
        identifier = input.identifier,
        selected_route = allowed_route(input.route),
        namespace = trusted_namespace(request_context)
    )
    schedule_internal_processing(receipt)

    return generic_intake_response(receipt.public_reference)

process_discovery_intake(receipt):
    account = resolve_account_in_namespace(receipt)

    if account does not match:
        record_internal_outcome_without_public_disclosure()
        return

    if initiation_policy_or_internal_limits_do_not_allow(account, receipt):
        record_internal_outcome_without_public_disclosure()
        return

    route = select_registered_route_allowed_by_policy(account, receipt)
    if no route is allowed:
        record_internal_outcome_without_public_disclosure()
        return

    create_scoped_challenge_and_deliver_to_registered_destination(route)
```

The public receipt only proves the system accepted the request at the stated level. It does not prove an account exists, a message was sent, or recovery authority was granted. A receipt identifier must never become a key to read channel configuration via another endpoint.

Asynchronous processing does not eliminate all leaks on its own. Tracking endpoints, resend jobs, and error branches must still uphold the disclosure contract. Also protect stored input data awaiting processing and avoid retaining it longer than necessary.

### After Appropriate Evidence Exists

```text
get_permitted_recovery_hints(context, case):
    require context may discover channels for this case
    require context.subject == case.subject
    require context.tenant == case.tenant
    require evidence and policy remain valid

    hints = policy.select_minimum_hints_for_current_step(case, context)
    return server_redacted_hints(hints)
```

The server selects fields and masking granularity before returning. Never return a full account object expecting the client to strip sensitive fields.

Tokens used to establish a discovery context need purpose, scope, and expiration; if designed for single use, enforce consumption and replay protection. Random tokens require cryptographic randomness and appropriate storage. Page-load GET requests should not alter credentials or consume security-impacting privileges simply because an email scanner opened a link.

Even after a successful check, a channel-discovery grant must not be accepted by MFA-replacement or email-change endpoints as equivalent authority. Purpose enforcement must stay on the server.

## 10. Controlling Notifications and Support Workflows

### Notifications Are Also a Disclosure Point

Sending an email or SMS can inform the recipient of an association with the service. If a mailbox is shared, a phone number was reassigned, or a channel was compromised, notification content can reach an unintended party.

Send only to policy-accepted channels with proper lifecycle management. Keep content minimal for the current purpose without listing other emails, phone numbers, or devices on the account. If a notification carries a token, that token must have commensurate scope, expiration, and usage conditions.

Do not copy all security notifications to a new address provided by a requester before channel-change authority exists. A new support-contact email must not automatically become a destination for recovery privileges.

Rate-limit and avoid unnecessary duplicate sends so adversaries cannot weaponize channel discovery for harassment. Failure to deliver a notification is also not a reason to return private channel data to an unverified caller.

### Support Staff Must Not Read Out Channels to Manufacture Evidence

A problematic practice is staff reading the last few digits and asking whether the caller recognizes them. The adversary just gained extra data and can confirm based on that very hint. Agreeing with information an agent just supplied does not create independent evidence.

Guide users through official interfaces to submit accepted evidence. If verifying details they know, the workflow must define the verification value of those details; reciting personal facts is not automatically sufficient to view or change channels.

Support UIs should display only fields required for the task, scoped by role and tenant. Full channel lookups, exports, or unmasking overrides require explicit authority and auditing. A signed-in staff member does not automatically have permission to view every account.

Never ask users to read passwords, OTPs, recovery codes, or verbatim token links to staff. Knowing a ticket ID only helps locate a case within permitted bounds; it does not prove ownership by the person contacting support.

## 11. Re-Checking Channels Before Use

A hint validly displayed in an earlier step does not prove the channel remains eligible in a later step. While a case is pending, the user may change email, report a lost device, or discover a compromised channel.

When sending a challenge or granting continuation authority, re-check account state, channel version, and relevant policies. If the client picks a channel identifier, the server must look up that identifier strictly within the right account and tenant; never accept another account's channel or an arbitrary destination from the payload.

Selecting a channel from the UI must not automatically modify registered channels. If a change is needed, that is a separate security operation with its own evidence, approvals, and purpose-scoped tokens.

Discovery must also not alter passwords, revoke sessions, or disable MFA simply because of an unverified request. Keeping this boundary prevents turning an information-protection feature into an access-loss vector.

## 12. Real-World Scenario: Finding a Recovery Route After Losing a Phone

Phuong forgot her password and lost the phone containing MFA, yet she still has access to her login mailbox on a computer and keeps recovery codes in a backup location. Someone else knows Phuong's login email, but controls neither the mailbox nor the backup codes.

### Leaky Design

After entering the email, the page returns a masked backup email, a phone number ending in `48`, and a notice that the account has no other passkeys. The API even includes the full address for the client to mask. When selecting "no longer have phone," the page confirms the only remaining path is privileged support.

An outsider who passed zero verification steps already learned the configuration and how to approach support. Combining these facts with data from other sources can help them impersonate Phuong more convincingly.

### Design with Disclosure Boundaries

1. The initial step takes the email and shows a conditional response, stating neither phone numbers nor private method lists. Public choices are a general guidance catalog.
2. The server performs the lookup and delivers a challenge through a registered channel if policy permits. The client receives neither lookup outcomes nor internal addresses from this task.
3. Phuong completes mailbox-control verification through the official interface. Under this example's policy, that context is only permitted to see minimal hints serving the next step.
4. The UI does not return full emails or phone numbers unless necessary. Hint fields are selected and masked on the server.
5. To replace MFA, Phuong must still satisfy the corresponding recovery route, such as using a recovery code and other conditions for her account type. Earlier email verification does not automatically grant authority to remove MFA or change channels as well.
6. When the change step is permitted, the system grants narrow, expiring, limited-use authority; associated sessions and access factors are handled under post-recovery policy.

An adversary who only knows the email receives no private hints via public responses. If they compromise the mailbox, they can pass email verification and learn what policy permits at that tier. Therefore, post-email disclosure granularity must be chosen carefully, and high-impact changes still require independent preconditions.

If Phuong lost both her mailbox and backup codes, the system must route her to a designed verification or support path. Do not automatically send privileges to a new email just to break a deadlock. Sometimes insufficient evidence remains to grant authority; the experience should explain available handling paths and real limitations.

## 13. Operational Observability Without Copying Channel Data Everywhere

Operations teams need to know why challenges failed to deliver, rate-limit counts, and provider errors, yet these details need not appear in public responses.

Separate internal result codes from external messages. Internally, distinguish no matching record, no permitted route, or policy throttling, while unverified callers receive only the permissible intake status.

Observability data should use case IDs, event types, and necessary channel references rather than copying emails, phone numbers, and verbatim tokens. Unkeyed email hashes can still be matched by testing candidate address lists; keyed HMAC or encryption can mitigate some risks without making the data truly anonymous.

Define access rights, retention periods, and intended usage across logs, queues, provider data, and support tools. Channel references can also be linked back to users if a lookup table exists, so they still need protection.

During investigations, you need to know who viewed which fields, under which case, and with what authority. Avoid logging just "recovery viewed" without distinguishing viewing general guidance from accessing full channel data.

## 14. Design Verification Scenarios

| Scenario | Expected Outcome |
|---|---|
| Enter matching and non-matching identifiers | Public response adheres to the same chosen disclosure contract |
| Account has SMS, email-only, or no fallback channel | Unauthorized callers cannot infer configuration from button lists, payloads, or errors |
| API sends full address while UI masks it | Identified as disclosure; data must be restricted before returning to client |
| Open "try another way" or "no longer have device" branches | Alternate branches cannot retrieve configuration hidden at the first step |
| Compare status, headers, length, redirects, and provider errors | No accidental private signals exceeding acceptable disclosure level |
| Send many requests and observe timing or limits | Evaluate actual signals; do not treat generic copy or delay as sufficient |
| Know receipt and call tracking endpoint | Cannot read lookup results or channel lists without authorization |
| Hold channel-discovery token and call MFA-replacement API | Rejected due to purpose mismatch or insufficient privilege |
| Enter a new self-controlled email or phone number | Not automatically treated as a registered recovery channel |
| Client selects a channel ID belonging to another account or tenant | Server rejects based on object scope |
| Channel revoked or reported compromised after showing hints | Re-checked before sending challenge or granting privileges |
| Staff without assignment to a case queries full channels | Access restricted and properly audited |
| Stranger repeatedly requests discovery or resends | Anti-abuse controls do not lock out account or kill valid sessions |

This table describes behaviors to verify during implementation. Inspect actual transmitted payloads and alternate branches, not merely screenshots showing masked strings.

## 15. Applied Exercise

**Prompt:** A recovery discovery endpoint always returns the message "If the account exists, you will receive instructions." However, real accounts return `methods` containing a full email and a masked phone number; unmatched accounts return an empty list. If the SMS provider errors, the endpoint returns a distinct error. The resend page reveals the exact remaining attempts per phone number, and support staff can read all channels after asking the user's name.

**Analysis Tasks:**

1. Identify the remaining disclosure vectors despite the generic message wording.
2. Determine which details belong in a public catalog and which require separate authorization.
3. Design intake, challenge delivery, and progress viewing without returning lookup outcomes to unverified parties.
4. Outline how to assist users who lost old channels without treating a new email as proof of account ownership.
5. Define permissions and auditing for support staff alongside internal observability data.

**Hint:** The disclosure contract must cover payloads, HTTP, error branches, timing, and resend states. Client-side masking does not protect already-returned data. Enforce authorization before providing private hints, use only accepted destinations, and separate discovery, channel verification, channel replacement, and authenticator recovery privileges.

## 16. Key Takeaways

Avoiding channel disclosure means controlling **who is allowed to know what information, at which stage, and for what purpose**. A masked string or generic response sentence is insufficient if APIs, errors, timing, or support desks still expose the underlying data.

An appropriate design offers general guidance at the public stage, minimal disclosure after accepted evidence, and server-side authorization checks. Knowing a channel or controlling a new address does not automatically grant authority to replace MFA, change recovery routes, or create a full session.
