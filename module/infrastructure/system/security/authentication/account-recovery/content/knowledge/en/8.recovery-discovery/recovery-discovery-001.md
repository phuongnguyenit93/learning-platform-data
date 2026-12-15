# Finding an Appropriate Account Recovery Route

## 1. What Question Does Recovery Discovery Answer?

**Finding a recovery route is the process of determining which permitted workflow can help a user regain control of an account, based on what they have lost, the evidence they can still use, and current policy.** The output of this step is an actionable path forward, not a conclusion that the requester is already the account owner.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an incident may involve losing a password, MFA, passkey, or authentication device. These incidents should not all be routed into a single "forgot password" form and handled the same way.

For example, someone who forgot their password but can still sign in with a passkey may use a normal sign-in method. Someone who lost a phone containing both MFA and email needs a different route; sending a code to the very phone that was lost does not solve the problem.

The discovery step must clarify three questions:

1. Which capability is the user trying to regain?
2. Which acceptable forms of evidence can they still provide?
3. Are the account and operation permitted to use that route?

A system may return results such as: continue with another factor, start a specific recovery flow, route to an identity management unit, require additional conditions, or indicate that no suitable route is available. It must never promise that every account will always have a way to regain access.

## 2. Distinguishing a Recovery Route from a Code Delivery Channel

### 2.1. A Route Consists of Multiple Decisions

"Send SMS" only describes a transport channel. A complete recovery route also requires:

| Component | Question to Answer |
| --- | --- |
| Purpose | Reset password, replace MFA, register a new passkey, or handle a lost device? |
| Subject | Which exact account, tenant, and account type? |
| Usage preconditions | Do the account state and policy allow this route? |
| Evidence | What must be proven and by what means? |
| Channel | Through which trusted channel is information exchanged? |
| Mandatory steps | Is additional evidence, waiting, or approval required? |
| Post-verification privileges | Only set up a factor, or also obtain a session? |
| Unsuccessful outcome | How to proceed if the route is unusable or evidence is insufficient? |

If you only design a list of "email, SMS, support," users may interpret them as equivalent choices. In practice, each choice can provide a different level of evidence and may only suit certain purposes.

### 2.2. Selecting a Route Does Not Prove Ownership

The following actions are not verification evidence:

- Entering a valid-looking email address.
- Clicking "I lost my phone."
- Selecting "I have backup codes."
- Knowing that the account uses a particular type of MFA.
- Receiving a discovery session identifier.
- Finding the URL to the recovery page.

This information can help classify the need. The backend must still validate preconditions and verify evidence in subsequent steps.

A route ID must not double as authority to replace a factor. An actor may know or guess route names; knowing a name must not weaken verification requirements.

## 3. Inventorying What Was Lost and What Remains Usable

### 3.1. Ask Based on Actionable Capabilities

Users often describe incidents in terms of devices: "I changed phones" or "My computer broke." The system needs to translate that description into remaining capabilities without hastily assuming every factor has been lost.

Guiding questions may include:

- Are you still signed in on any device?
- Can you use another registered sign-in method?
- Do you still have previously saved backup codes?
- Can you still access a registered recovery contact channel?
- Is the account self-managed or managed by an organization?

Do not ask users to enter backup codes, MFA seeds, private keys, or passwords directly inside an intake questionnaire meant solely to list possible routes. When a secret must be submitted as evidence, transition to a dedicated step with attempt limits, data protection, and proper request binding.

### 3.2. Losing a Device Does Not Always Mean Losing a Factor

| User-Described Incident | What Needs Clarification | Potentially Suitable Direction |
| --- | --- | --- |
| Forgot password | Is there still a passkey or another sign-in method? | Sign in with an active factor if permitted |
| Lost phone with MFA | Is there another factor, backup code, or suitable session? | Choose a policy-permitted route for lost MFA |
| Lost device with passkey | Can a passkey on another device or another registration be used? | Try a still-usable factor before replacing it |
| Cannot access recovery email | Is there another registered and permitted channel or evidence? | Controlled alternative route, if supported by the product |
| Lost all known factors | Is there another suitable verification process? | Specialized handling or notice that no supported route exists |

Do not assume passkeys are always synced or always tied to a single device. Ask about actual usability and rely on factors the service accepts rather than guessing how users manage their keys.

An open session also does not automatically carry enough authority to change sensitive factors. It may only allow viewing instructions, or still require step-up authentication before making changes.

### 3.3. Account for Dependencies Between Evidence Sources

Email on a phone and an MFA app on the same phone can be lost at the same time. Two buttons labeled "email" and "MFA" do not guarantee the user still has two independent routes.

Similarly, a device suspected of compromise may affect the session, email, and authentication factors stored on that device. When selecting a route, evaluate relationships, trustworthiness, and current conditions; do not merely count the number of checkboxes the user ticked.

A user's declaration helps guide routing, but does not by itself confirm those channels are registered, still active, or securely controlled.

## 4. Identifying the Account Without Turning Discovery into an Enumeration Tool

### 4.1. Distinguish Finding the Right Account from Disclosing Account Existence

The system may need an email, username, or organization context for internal lookup. However, the person entering that information does not yet have the right to see the full lookup outcome.

The following responses can leak data if returned to anyone:

- "This email already has an account."
- "This account has a passkey and a phone number ending in 27."
- "This person belongs to organization X."
- "The account is suspended."
- "No account exists; you can sign up now with this email."

You must decide what information is public and what level of evidence is required before disclosing account-specific details. The helpfulness of a hint does not eliminate enumeration risk.

### 4.2. Generic Capability Lists and Account-Specific Options Are Two Separate Layers

Before an authenticated or verified context exists, the interface can present the routes the product supports in general:

```text
You can try:
- Another sign-in method.
- Backup codes, if you set them up and still have them.
- A registered recovery channel.
- Your organization's process, if the account is managed by an organization.
```

This list does not assert that a specific account has set up all of these options.

Once an appropriate context is established, the system can display personalized options within permitted bounds. Even a partially masked address or phone number is still information about the account; masking alone must not be treated as sufficient to return to an unverified caller.

### 4.3. Server-Side Identifier Normalization and Mapping

User input may contain typos, formatting variations, or involve multiple tenants. Normalization and lookup rules must follow the service's identity model. Never merge different addresses or accounts automatically just to "help find the right one."

After identifying the subject, the request should bind to the appropriate internal ID. Do not continue using an email string as the sole key across every step if emails can be changed or recycled.

If the user does not remember their identifier, a dedicated appropriate support flow is needed. Never provide an API that searches for people by partial name or a few phone digits and returns all matching accounts to an anonymous caller.

## 5. Policy-Driven Route Selection on the Backend

### 5.1. Filter by Preconditions Before Initiation

A route should only be initiated when all relevant conditions are satisfied:

1. The purpose is supported by the product.
2. The account falls within the scope of that route.
3. Current lifecycle state and restrictions do not forbid the operation.
4. The required factor or channel is registered and still accepted.
5. Evidence can meet the assurance level required by the purpose.
6. Anti-abuse limits allow proceeding.
7. The backend has authoritative data sufficient to make a decision.

This list does not require full verification during discovery itself. It distinguishes "a route that can be started" from "a route whose verification is complete."

If an account is deleted or subject to a decision blocking recovery, discovery must not automatically pick another route to bypass that restriction. If authoritative state cannot be read, do not treat that failure as a reason to open a weaker route.

### 5.2. The Fastest Route Is Not Necessarily the Most Appropriate

You can prioritize a still-usable factor or a less disruptive route when it still satisfies policy. However, routes should not be ranked solely by screen count or completion time.

For example, email may be convenient, but insufficient as evidence to replace MFA for a privileged account group. Ranking email higher for ease of use does not fix that shortfall.

The system should explain the next step in language users understand, within permitted disclosure bounds. It does not need to expose full risk scores or anti-fraud thresholds to provide helpful guidance.

### 5.3. Organizational Accounts and Federated Identities

An account that signs in through an organization-managed identity provider may need recovery at the provider or through organization administration. The application should not create a local password on its own just to offer an easier route.

The redirect target must come from trusted configuration for the exact tenant or scope identified. Do not let the client supply an arbitrary URL that turns an "Organization recovery" button into a phishing link.

An externally federated account may still have a permitted local route if the product is designed that way. Rely on actual configuration rather than inferring a blanket rule from the mere fact that the account is federated.

## 6. Representing Discovery Results and Authorization Boundaries

### 6.1. Conceptual Flow

```mermaid
flowchart TD
    A[Cannot access via current attempt] --> B[Still has a normal sign-in method?]
    B -->|Yes and permitted| C[Redirect to corresponding sign-in]
    B -->|No or recovery needed| D[Identify need and context]
    D --> E[Evaluate preconditions and policy on server]
    E --> F[Suitable route available to start?]
    F -->|Yes| G[Select route within permitted scope]
    G --> H[Initiate request under controls]
    H --> I[Verify and process in subsequent steps]
    F -->|Other conditions required| J[Provide additional guidance or wait]
    F -->|No supported route| K[State limitations and appropriate help path]
```

Not all details in the diagram need to be exposed to the client. The server may evaluate internally and return a neutral message if the caller does not yet have permission to know account state.

### 6.2. A Discovery Context Is Not a Recovery Token

A server-side context may contain:

```text
discovery_context_id
internal_account_id_if_identified
recovery_purpose
policy_reference
permitted_route_references
disclosure_level
created_at
expires_at
abuse_budget_reference
```

These fields are conceptual illustrations. They do not all have to be sent to the client or implemented as a single record.

If a handle is returned externally, define what authority it carries. The handle may only allow continuing the discovery session, not reading profile data or replacing factors. If it permits viewing sensitive information, treat it as a scoped access capability and protect it accordingly.

The backend must re-verify that the requested route belongs to the context, matches the purpose, and is still permitted. Never trust a `route_id` merely because it previously appeared in the UI.

### 6.3. Discovery, Initiation, and Verification Are Separate Actions

Viewing instructions should not automatically issue batches of OTPs. A page load or link previewer must not alter factors, consume backup codes, or cancel an in-flight request.

When the user actively initiates a route, side-effecting actions such as sending a code must be controlled separately: issuance limits, context binding, appropriate responses, and duplicate handling. Only the subsequent verification step evaluates evidence against policy.

## 7. Designing UI to Help Users Choose the Right Route

### 7.1. Start with Understandable Goals

Options can be phrased around the user's problem:

- "I forgot my password."
- "I cannot use my MFA method."
- "I lost the device with my passkey."
- "I no longer have access to my recovery channel."
- "My account is managed by an organization."

These describe the user's need, not verified security facts. If a user picks the wrong option, there should be a way to go back or change selections without generating bursts of new requests.

Do not require users to know terms like "assurance level" or token types just to find help. Short explanations and examples can be used, but do not collect extra personal data simply because an initial routing question was unclear.

### 7.2. State Prerequisites Before Starting

Within a permitted context, a route should inform the user of:

- The type of factor or evidence required.
- Main steps and any potential waiting period.
- The permitted outcome, such as resetting MFA.
- How to go back if the route cannot be completed.
- What the system will never ask them to give support staff.

Do not force users through multiple screens only to reveal at the end that the route requires the exact device they just reported lost.

A general guidance notice could read:

> If you still have a registered sign-in method, try that method first. Otherwise, choose a recovery method you can still use. Selecting a recovery method does not confirm access to the account.

The last sentence fits well in a lesson or detailed explanation; a production UI may use shorter phrasing as long as it does not create confusion about authorization.

### 7.3. "Cannot Use This Method" Must Have Concrete Semantics

This button may return to the general guidance list, request another permitted form of evidence, or transition to a support workflow. It must not automatically:

- Skip mandatory evidence.
- Send an OTP to a new email entered by the requester.
- Mark an old channel as lost or revoked based solely on declaration.
- Grant authority to replace MFA simply because the user exhausted options.
- Escalate every account to support staff authorized to bypass policy.

Distinguish "cannot use" from "does not want to use." An actor may try clicking through every strong option to reach the weakest path.

### 7.4. Maintain Accessibility

Steps need clear labels, logical reading order, and keyboard operability. Do not rely on color or icons alone to indicate that a route is pending or unavailable.

If the user must switch to another device, explain continuation requirements and deadlines. Do not drop session binding simply because they switched devices. If the product supports a handoff mechanism, it must preserve the corresponding account, purpose, and privilege level.

## 8. Abuse Prevention Starting at the Discovery Step

### 8.1. Discovery Can Become a Mass Code-Sending Vector

A bot can enter many addresses, re-select routes, and trigger repeated deliveries. Consequences can include harassment, financial cost, resource exhaustion, or generating side-channel data to infer account existence.

Control context creation, route selection, and evidence issuance together:

| Control Point | What Must Be Prevented |
| --- | --- |
| Public intake | Mass probing, load generation, and state harvesting |
| Context creation or refresh | Resetting budgets by clearing cookies or starting new requests |
| Route initiation | Repeated code sends, keeping multiple active challenges unintentionally |
| Route switching | Accumulating excessive attempts across channels and endpoints |
| Status queries | Turning handles or reason codes into account-probing tools |
| Support escalation | Generating large ticket volumes or pressuring verification bypasses |

Combine limits by source, internal account (once identified), destination, purpose, and service-wide capacity. Counting by IP alone is insufficient if an actor uses multiple sources; counting solely by account can be abused to lock out victims.

### 8.2. Delivery Destinations Must Be Server-Resolved

A requester may enter an email to look up an account, but that does not mean every address they enter is a valid destination for evidence delivery.

When a route requires sending to a registered channel, the backend must fetch the exact permitted channel from an authoritative source. Never accept a new `destination` from the client and send a token capable of recovering the old account to it.

If the goal is to change a contact channel, that is a separate operation with corresponding evidence and authority. Do not disguise it as a convenience step inside discovery.

### 8.3. Responses and Side Effects Can Also Leak Information

A generic message on screen is not enough if:

- Real accounts receive a different HTTP code than non-existent accounts.
- The route list only appears for existing emails.
- Rate limiting behaves consistently differently.
- A status endpoint exposes details even though the intake endpoint hid them.
- The system lets the caller choose a new destination and responds differently based on lookup results.

Inspect the entire flow and all observable channels, not just the copy on the first page. Asynchronous processing and other designs can reduce unnecessary differences, but do not rely on adding a fixed delay as the sole guarantee.

Do not issue real tokens for non-existent accounts just to make responses look identical. Public responses can remain uniform while internal processing differs and still preserves authorization conditions.

### 8.4. Anti-Bot Signals Do Not Replace Evidence

CAPTCHA, cookies, or device signals can assist risk and cost management. They do not prove account ownership.

Conversely, a new device is not by itself sufficient to conclude a user is illegitimate, because they may be recovering after losing their old device. Policy must specify how to request additional evidence, delay, or escalate without opening a verification bypass.

## 9. Switching Routes Without Weakening Security Requirements

### 9.1. New Routes Must Be Re-Evaluated

If one route fails, another permitted route may be considered. Before initiation, re-verify that:

1. The account and purpose remain the ones already identified.
2. The alternative route is still permitted under current policy and state.
3. Required evidence is not replaced by a more convenient declaration.
4. Prior tokens and requests are handled according to explicit rules.
5. Relevant anti-abuse history is preserved.
6. Displayed information stays within disclosure permissions.

Do not aggregate weak pieces of evidence into sufficient verification simply because the user clicked through many screens.

### 9.2. Avoid Loops and Duplicate Issuance

Example of an unhelpful loop:

```text
Lost phone
    -> send SMS to the lost phone
    -> code not received
    -> return to start
    -> send SMS again
```

The UI should recognize declared needs so it does not repeat useless instructions. However, that information is only for navigation; it must not automatically revoke a phone number or change channels on the account.

If a route already has an active request, returning to the selection page should not inadvertently issue an additional independent request. You may resume the appropriate request or create a new one according to explicit rules, but effects on old codes, expirations, and budgets must be clear.

### 9.3. State Can Change After Discovery

A previously listed route is not a guarantee that it will remain usable. While the user is reading instructions, the account may become restricted, a channel may be revoked, or policy may change.

Therefore, initiation and later authorization points must check current conditions. If no longer permitted, subsequent guidance must reflect the new decision within disclosure limits; do not proceed just to preserve UI continuity.

## 10. Route-Finding Scenarios

### 10.1. Forgot Password but Still Have a Passkey

Lan forgot her password but can still use a registered passkey. If the account and application allow signing in with that passkey, the right path may be normal sign-in.

After signing in, changing or adding a password must still follow sensitive-action policy. Succeeding at route discovery does not mean skipping step-up authentication.

The takeaway here is that not every incident called "lost password" needs an out-of-band recovery flow. Using a still-valid factor can resolve access without granting extra recovery privileges.

### 10.2. Lost Phone but Still Have Independent Backup Codes

Minh lost the phone with his MFA app. Minh still has backup codes saved separately beforehand. If policy accepts those codes for the corresponding purpose, discovery can route Minh to a dedicated backup-code verification step.

Minh is not verified just by selecting "I have a code." The next step must check that the code belongs to the account, is valid, unused, within attempt budgets, and sufficient for the requested privilege.

If the code is accepted, the continuation scope depends on policy: it might be a sign-in step or a narrow privilege to set up a new factor. Do not assume all backup codes grant the same authority across every product.

### 10.3. Organization-Managed Account

Phuong uses a work account with an organization-managed identity. The application does not offer a local password-reset route for this account type.

Discovery directs Phuong to the organization's process in the appropriate context, rather than creating a new sign-in method. If the organization has disabled the account, still controlling an email address does not automatically override that decision.

A valid redirect destination and clear instructions help users reach the responsible authority, but do not by themselves prove they are eligible for organizational recovery.

### 10.4. No Normal Factors Remain

Huy no longer has a usable password, MFA device, passkey, or recovery channel. The product needs to check whether an alternative verification process is designed for that account type.

A manual process, if one exists, must establish a reliable link between the requester and the exact account. Knowing a name, profile picture, or public details is not sufficient on its own. Submitting an arbitrary identity document also does not automatically prove rights to an account, especially when the service never bound the account to that identity.

If no acceptable evidence exists or no supported process is available, clearly state the limitation within permitted context. Do not switch to guessable questions or ask the user to enter a new email to receive privileges.

## 11. When No Suitable Route Is Found

Classify internally before choosing a message:

| Cause | Meaning | Potentially Appropriate Direction |
| --- | --- | --- |
| Insufficient context | Purpose unknown or subject not appropriately identified | Ask for minimal routing information |
| Selected factor unavailable | Current route cannot be executed | Check permitted alternative routes |
| Temporary restriction | Cannot be initiated at this time | State wait condition within permitted disclosure |
| Account or operation ineligible | Policy forbids the requested route | Do not bypass using an unauthorized route |
| Authoritative data unreadable | Valid route cannot be determined | Handle error, re-evaluate, do not lower requirements |
| No supported route | Product has no suitable workflow | State limitations and help paths that actually exist |

Do not lump service errors into "You are not allowed to recover" or say "No account exists" when the subject simply could not be determined. Likewise, do not promise guaranteed support recovery if the workflow cannot prove ownership.

If creating a new account is a permitted option, keep the new account separate from the old account. Re-registering must not automatically inherit data, roles, or tokens from the old account merely because the same contact info was used.

## 12. Observing Discovery Outcomes and Handoff Conditions

### 12.1. Track Route Discovery Separately from Successful Recovery

Distinct events may include:

- Guidance opened.
- Issue encountered selected.
- Route selected or switched.
- Permitted route initiated.
- No suitable route found.
- Verification started and completed.
- Factor replacement or sign-in completed.

The rate of selecting a route is not the rate of successful recovery. A route may be selected frequently yet stall because it requires the exact lost factor; that indicates routing logic or support options need review.

Also track loops, route-switch counts, time to useful step, drop-off reasons, and code issuance volume. Analytics must protect account data and must not log OTPs, tokens, backup codes, or unnecessary identifiers.

### 12.2. Hand Off to the Next Step with Explicit Constraints

When discovery concludes by initiating a route, the next step must receive authoritative context regarding the account, purpose, chosen route, policy, expiration, and associated budget. Never accept a flag like `discovery_passed=true` as proof authorizing recovery.

Properties to preserve in the specification include:

| Scenario | Property to Guarantee |
| --- | --- |
| Valid sign-in method still available | Can be directed to sign in without opening unnecessary recovery privileges |
| Caller who only knows email selects a route | No privilege granted and no private factors disclosed beyond permitted scope |
| Client tampers with route ID or purpose | Backend validates scope and current preconditions |
| Requester enters a new email to receive codes | Not used as recovery destination for the old account without authority |
| Route switching or context recreation | Does not infinitely reset budgets or lower evidence requirements |
| Page load or link preview opened | Does not alter factors, consume secrets, or send codes outside controlled intent |
| Organization configuration governs account | Routes to the authoritative source; does not create out-of-policy local routes |
| Policy or state changes after listing routes | Re-evaluates before issuance and privilege grant |
| Insufficient data to select a route | Does not treat errors as justification to allow a weaker route |
| No suitable route remains | States real limitations and does not promise unconditional recovery |

Finding a recovery route means the user has been guided into an appropriate workflow to proceed with proving ownership. Identity verification, narrow privilege grants, factor replacement, and session control must still be enforced according to the rules of that workflow.
