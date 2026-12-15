# Validating Asynchronous Push Responses to Prevent Transaction Misbinding

## 1. Opening Scenario: User Taps Right, System Approves Wrong

An employee logs into an application on a laptop and receives a verification notification (*push MFA*) on their phone. While the first prompt is still pending, they try logging in again in another tab. Two separate requests are created: **R1** in Tab A and **R2** in Tab B.

The phone receives R2 first; the user authenticates R2. If the server only records **`mfa_approved=true` on the account** or applies the response to "the latest pending request," the system can **wrongly open session R1**. Even worse if the two requests represent two **transactions with different content**: the user believes they are approving viewing an invoice, while the server completes changing a payout account.

This is **asynchronous response misbinding**: the response may have a valid signature and originate from the right device, yet **is applied to the wrong request**.

This lesson belongs to the **Secure Authentication Flow Design** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module. Its goal is to **understand the nature of multi-factor authentication and related factors**, from a **general security** perspective, independent of programming language, push service, or specific identity provider.

> **Core principle:** An "Approve" response is meaningful only when the verifier proves it belongs to the **right account, right authenticator, right request/session, right purpose, right frozen content, and remains unexpired**. Successful notification delivery **is not** proof of successful authentication; receiving a callback **is not** a reason to automatically grant access.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Explain why push MFA is typically an **asynchronous flow** whose responses can arrive out of order, repeat, or never arrive.
2. Distinguish **push notifications**, **out-of-band authentication channels**, **verified responses**, and **session completion outcomes**.
3. Design binding relationships across **request – account – session – authenticator – purpose – transaction content**.
4. Explain controls against **session mix-up**, **transaction misbinding**, **replay**, **MFA fatigue**, and expired requests.
5. Propose a `pending / approved / denied / expired / cancelled / consumed` state machine with atomic updates.
6. Evaluate result-retrieval patterns via **polling, callback/ping, or result push** without blindly trusting client data.
7. Analyze practical cases: concurrent sessions, late responses, distinct transactions, device changes, and duplicate callbacks.
8. Build a negative-testing checklist, audit logging plan, and safe acceptance criteria.

## 3. Components in a Push MFA Flow

| Component | Function | What Must Be Checked |
|---|---|---|
| **Claimant** | Initiates login or action | Did they genuinely initiate the pending request? |
| **Primary channel** | Browser/app where session started | Which session owns the request? |
| **Verifier/IdP** | Generates challenge, validates response, decides state | Is authentication proof valid and properly bound? |
| **Device authenticator** | Receives challenge, verifies user, responds | Is it a registered authenticator? |
| **Out-of-band (secondary) channel** | Separate path for authenticator to talk to verifier | Is it protected and device-authenticated? |
| **Push delivery service** | Wakes/routes notification to the app | Only a **delivery transport**, never decides auth |
| **Relying Party (RP)** | App consuming IdP outcome to grant session/privileges | Does outcome match the exact session/action RP awaits? |
| **Request state store** | Stores requests, deadlines, authenticators, outcomes | Consistent across nodes and replay-resistant? |

Distinguish two senses of the word **push**:

- **Push notification MFA:** service sends a notification to a phone app so the user opens and resolves a challenge.
- **Push result delivery:** identity system sends the **authentication outcome** to the app/RP via callback. Both flows may coexist yet **are not identical**.

In OIDC CIBA (*Client-Initiated Backchannel Authentication*), the terms `poll`, `ping`, and `push` further describe **how results are delivered to the client**; never infer that merely having a "push" callback means the phone's MFA method meets standards.

## 4. Why Does Asynchrony Increase Misbinding Risk?

A simple synchronous action: browser sends password, server verifies and replies immediately inside one request. With push MFA, there can be **three independent conversations**:

1. **Browser ↔ verifier:** creates request R1, waits for completion.
2. **Verifier ↔ authenticator app:** delivers challenge to device, receives approve/deny.
3. **Verifier ↔ RP/browser:** delivers outcome or lets client poll status to complete the exact original session.

These conversations **do not run in lockstep**. Notifications can lag or arrive after the user logged in by another method; two accounts on a shared device may have multiple prompts; or a response can arrive after the web tab already canceled the session.

~~~mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant V as Verifier
    participant D as Registered Device
    A->>V: Create request R1
    B->>V: Create request R2
    V-->>D: Notify R1
    V-->>D: Notify R2
    D->>V: Valid response for R2
    Note over V: Only R2 transitions state
    V-->>B: R2 completes if conditions hold
    V-->>A: R1 stays pending / expires
~~~

**What must never happen:** verifier sees one response from the phone, writes `user.mfa_ok=true`, and lets both Tab A and Tab B succeed.

## 5. Mandatory Binding Set for Each Request

Each push request needs an **independent record** to correlate responses to exact targets. Fields below are a **conceptual model**, not a mandatory standard schema.

| Field | What Is It For? | Mandatory Check |
|---|---|---|
| `request_id` | Uniquely identifies R1, R2... | Response must match exact pending request |
| `account_id` | Account being authenticated | Never transfer approval from account A to B |
| `tenant_id` (if applicable) | Organization/tenant boundary | Reject requests across tenants |
| `primary_session_ref` | Web/app session that initiated request | Never open another session merely for same account |
| `authenticator_id` | Registered device/key permitted to reply | Never trust responses from unrecognized devices |
| `purpose` | `login`, `step_up`, `change_payee`... | Never use login approval to authorize a transaction |
| `context_digest` | Digest of frozen action content | Content post-approval must remain unchanged |
| `challenge_ref` | Short-lived secret/challenge | Exact value, unused, unexpired |
| `created_at` / `expires_at` | Validity window | Reject if past deadline |
| `state` / `version` | Manage outcomes and concurrent contention | Only one valid state transition |
| `correlation_id` | Links logs across services | Sufficient tracing without leaking secrets |

**`request_id` is not an access-granting ticket.** Even with a long unpredictable identifier, a client must never simply present a `request_id` or send `approved=true` to obtain a session. The response must be **authenticated as coming from the right authenticator**, and the request must still be valid.

### Illustrative Record

~~~text
request_id: R1
tenant: company-X
account: user-A
primary_session: S1
authenticator: device-K
purpose: change_payee
transaction:
  payee: P1
  amount: 5000000
context_digest: digest_of_approved_snapshot
challenge: short_lived_secret_reference
state: pending
expires_at: time_T
version: 1
~~~

Amounts and payees here are **illustrative values**, not real transaction data. In production, avoid exposing excessive sensitive targets on notifications; user-visible info should suffice to confirm the **right action** while protecting privacy.

## 6. Two Types of Binding: Auth Request and Business Transaction

### 6.1. Request Binding

Ensures a secondary-channel response belongs to **exact R1** on the primary channel, not R2. Typical conditions:

- R1 was created by session S1 for the right account/tenant.
- Challenge R1 transferred between channels via a flow with **user participation**, per the applicable OOB method's rules.
- Authenticator K authenticates to the verifier and replies specifically for **R1**, not merely for account A.
- Verifier updates **R1** only while pending and unexpired.
- RP completes **S1** only after verifying the outcome for R1.

### 6.2. Transaction Binding

Tracks **what the user is approving**. If the request changes a beneficiary from P1 to P2, critical details must be **frozen** before issuing the challenge and rechecked before execution.

~~~text
Transaction X:
  - authorized account/organization
  - action type: change beneficiary
  - new beneficiary: P2
  - other critical fields per policy
  - unique transaction reference
Create push request R3 bound to snapshot X.
If transaction data later mutates to Y:
  -> R3's response MUST NOT approve Y.
  -> cancel R3 and create an appropriate new request.
~~~

**Do not equate** request binding with **cryptographically assured transaction signing**. Showing "Change beneficiary P2" and verifying an OTP improves user awareness, yet **does not prove** the device signed full transaction integrity. Assurance depends on protocol, display channel, signing mechanism, and policy.

### Three Common Binding Errors

| Error | Consequence | Remediation |
|---|---|---|
| Storing "MFA approved" per **user** | One response unlocks multiple sessions of the same account | Store/query per **request + session** |
| "Grab latest request" | R2 approved yet R1 receives the result | Look up by **exact ID**, never chronological order |
| "Transaction editable post-approval" | Approve X yet execute Y | Freeze content, check digest/version before commit |

## 7. Authenticating Responses: Callback Does Not Equal Valid Approval

In many architectures, the push delivery service **only sends a wakeup notification** so the app opens. Push payloads may be unencrypted-in-transit-at-provider, delayed, or reordered. A **"delivered"** or **"opened"** event does not prove the authenticator verified the user.

The verifier may accept an outcome only when:

1. **Response source is authenticated** via protected channel/keys bound to the authenticator; never rely on a self-reported device name.
2. **Account and authenticator** remain valid, unrevoked, and policy-compliant.
3. **Request ID/challenge** matches a pending request, exact purpose, and exact session.
4. **User participation evidence** satisfies the applied OOB/UV method; never equate tapping a notification banner with completed authentication.
5. **Decision** is clearly distinguished: approve, deny, error, or no response.
6. **Expiration, attempt limits, anti-replay** are checked at the verifier.
7. **State transitions atomically**, and only then is the permitted outcome issued to the session/app.

When using **webhooks/callbacks** between services, also authenticate the **callback sender**, correlate with the registered request and client, prevent callback replay, and verify signatures/revocations if required by protocol.

**Never accept** an unauthenticated public endpoint like `/mfa/approve?request_id=R1` as sole proof merely because the URL looks "hard to guess." That is an insecure authentication path.

## 8. NIST OOB Push: Not Just Tapping "Approve"

NIST SP 800-63B-4 specifies that an **out-of-band (OOB)** mechanism uses a primary channel and a secondary channel. Completion requires **transferring a short-lived secret/challenge between the two channels**, not simply seeing matching numbers and tapping "Yes."

In a **secondary-device approval** model, the user must **actively transfer** a challenge value from the primary channel to the authenticator on the secondary channel (such as typing a number shown on a computer screen into the authenticator app, or scanning a controlled challenge-carrying QR). The verifier uses that returned value plus authenticator identity to bind the exact authentication transaction.

### Illustrative Model

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Web Session S1
    participant V as Verifier
    participant D as Authenticator App
    W->>V: Initiate R1
    V-->>W: Display challenge C1
    V-->>D: Push prompt to open app
    U->>D: Enter C1 from S1 screen
    D->>V: Authenticated response for R1 + C1
    V->>V: Verify K, R1, C1, state, and deadline
    V-->>W: Complete S1 only if R1 valid
~~~

**Approve/Deny-only push**, or **visual number matching then tapping Yes**, is not considered compliant with NIST's current OOB model. Blind approval invites **MFA fatigue**: adversaries flood prompts until the user taps approve to stop the annoyance.

NIST also emphasizes:

- **OOB is not inherently phishing-resistant**; challenges can still be relayed by users to phishing sites in real time.
- OOB authentication must finish in **at most 10 minutes**; set appropriate lifetimes, potentially shorter.
- Authentication secrets must be accepted **once**, with rate limiting when length requires protection.
- Verifiers sending pushes should **limit frequency/total notifications** after repeated prompts.
- Secondary channels must be protected and authenticators recognized via valid methods.

Source: [NIST SP 800-63B-4, Out-of-Band Authenticators/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

## 9. State Machine for a Push Request

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create R1
    Pending --> Dispatched: Push scheduled/sent
    Dispatched --> Verified: Valid response received
    Dispatched --> Denied: User denied
    Dispatched --> Expired: Past deadline
    Pending --> Cancelled: Session canceled
    Dispatched --> Cancelled: Canceled/logged in via another path
    Dispatched --> Blocked: Limit exceeded/risk
    Verified --> Consumed: Atomically finalized for exact session
    Consumed --> [*]
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Blocked --> [*]
~~~

In implementation, **Verified → Consumed** must be designed as **one atomic decision**, never two separate operations where two workers both read "verified, unused" and grant two sessions.

### State Transition Rules

- `pending/dispatched`: request awaiting response; **no access granted**.
- `consumed`: accepted once for the exact session/transaction; duplicate callbacks grant no new effect.
- `denied`: refusal decision; **never** flips to approved due to a late callback.
- `expired`: any response arriving past deadline is **rejected**.
- `cancelled`: browser canceled, user switched accounts, content changed, or system switched methods; stale responses must not revive the request.
- `blocked`: limiter or suspected fraud policy; responses to this request cannot bypass the block.

**A terminated request must never revert to `pending`.** To reauthenticate, create a **new request ID** with a fresh challenge and clear scope.

## 10. Contention and Duplicate Responses: Must Handle Atomically

Consider two verifier nodes:

~~~text
Time         Verifier A                         Verifier B
---------------------------------------------------------------
t0           Receive Approved(R1)              Receive Approved(R1)
t1           Read state(R1)=pending            Read state(R1)=pending
t2           Grant session S1                  Grant extra session / commit tx
t3           Write state(R1)=consumed          Write state(R1)=consumed
~~~

If state is poorly managed, one response can cause **two effects**.

### Safe Decision Pattern (Language-Agnostic Pseudocode)

~~~text
On receiving response for R:
  Verify response channel/source and authenticator.
  Fetch record R by exact request_id, tenant, and authorized scope.
  If R missing or not pending -> reject/no-op per policy.
  If expired, wrong account, wrong session, wrong purpose -> reject.
  Verify challenge, user participation proof, and signature/channel.
  If purpose is transaction:
    check current snapshot/version matches R.context_digest.
  Transition R from pending -> consumed atomically (only one request wins).
  Only after winning, complete exact session S or action X.
  Log audit and emit outcome event with exact correlation.
~~~

Operational notes:

1. **Conditional compare-and-update** (*compare-and-swap*, transaction, or atomic primitive) must cover status, expiry, and relevant version.
2. **Never rely solely on per-node local caches** to decide whether R was used.
3. **Duplicate callbacks** may return an idempotent status scoped to that exact request and client, without spawning extra sessions/actions.
4. **Network failures between consumption and session creation** need consistent recovery; never reuse R1 to complete another authentication.
5. **Business operations need their own idempotency** when MFA outcomes trigger side effects like changing beneficiaries; "one MFA approval" does not automatically protect business operations from duplicate execution.

For stateful actions, architecture should control **atomicity/consistency of both the authentication decision and the execution decision**. Never use `approved=true` in a message queue as an infinitely replayable ticket.

## 11. Late, Out-of-Order Results and Final State

Latency is normal in asynchronous systems. A late response may have been **valid** when the user tapped, yet **no longer valid** when the verifier receives it.

| Case | Safe Outcome |
|---|---|
| R1 expires, then phone sends "Approve R1" | Reject; never revive R1 |
| User closes Tab A, R1 canceled; R1 response arrives later | Never reopen Session A |
| R2 created after R1; R1 response arrives after R2 | Process R1 against **its own state**, never apply to R2 |
| User denies R1, then Approved(R1) callback appears | Never reverse terminal decision absent a newly authenticated flow |
| Approved(R2) arrives before Approved(R1) | Each response applies only to its matching request and session |
| Push notification sent/received twice | Never duplicate requests or approvals |
| Device replies while web switches accounts | Never issue session for the other account |
| Session S1 rotates to S2 on browser refresh | Do not silently transfer R1's approval to S2 |

**Never use callback arrival time to match outcomes.** Use explicit request identifiers and relationships persisted in trusted state.

## 12. Polling, Ping, and Result Push: Verify Wherever Received

Three common application-layer delivery patterns:

| Pattern | How Outcome Arrives | Typical Mistake |
|---|---|---|
| **Polling** | Client periodically asks verifier for R1 status | Client polls for R2 yet uses outcome to open S1 |
| **Ping/callback** | IdP notifies "result ready," client fetches from auth channel | Trusting callback payload as self-sufficient proof without checking source/client |
| **Push result** | IdP sends auth outcome server-to-server | Accepting tokens/results not bound to an issued request |

Regardless of pattern, **the backend is responsible** for verifying the final outcome from a trusted source. Browser JavaScript or mobile apps must never decide "MFA succeeded" from UI events.

### Lessons from OpenID Connect CIBA

The **OIDC Client-Initiated Backchannel Authentication (CIBA)** standard illustrates an asynchronous protocol featuring:

- `auth_req_id`: authentication request identifier correlating responses/outcomes.
- `expires_in`: request lifetime.
- `interval`: minimum polling interval where applicable.
- `poll`, `ping`, `push`: registered **result-delivery modes** per protocol.
- Client must **authenticate**, verify returned results/claims/tokens, and protect callback endpoints.

In ping/push modes, receiving a callback notification **does not mean** the client may skip verifying request and token. CIBA also binds `auth_req_id` to the client and, in push mode, enforces token binding per specification.

Source: [OpenID Connect CIBA Core 1.0](https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html).

**Note:** CIBA is a **specific protocol**, not a mandatory template for every push MFA product. Never invent CIBA parameter names for custom systems that do not implement the spec.

## 13. Transaction Content Changes While Push Is Pending

**Scenario:** user requests transferring money to P1 for amount X. Verifier issues R3 and the app displays P1/X. Before the response arrives, business logic alters the payee to P2 or changes the amount.

If the system receives "Approved(R3)" and then fetches **the latest transaction record** to execute, the user **approved one thing while the system executed another**.

### Mandatory Controls

- **Freeze a snapshot** of critical data before issuing the request.
- Bind R3 to **transaction identifier, version, and content digest** as confirmed by the user.
- Display clear info over a protected channel so the user recognizes the action; avoid vague prompts like "Approve request."
- When the outcome arrives, verify the **snapshot still matches the action about to commit**.
- If content changed, **cancel R3** and create a new request for the new content after user review.
- Execute the action **once** per transaction identifier; never let duplicate callbacks double-apply changes.

### Binding Is No Silver Bullet Against Fraud

Even when R3 matches the snapshot, users can still be tricked into approving **on a legitimate UI**. For transfers, admin role changes, or recovery updates, **stronger step-up, content verification, and fraud controls** may be needed. A properly bound push does not automatically become a high-assurance digital transaction signature.

## 14. Device Control: Response from Which Exact Authenticator?

Suppose account A registered two devices: **K1** and **K2**. If R4 was targeted to K1, a response from K2 **must not automatically satisfy R4** unless policy explicitly recorded an eligible authenticator set at request creation.

Design rules:

1. Verify the **credential/key or authenticated channel** bound to a valid device, not merely `device_name` or displayed phone number.
2. Store the **allowed authenticator list** for R4, or bind to one specific authenticator, per policy.
3. If K1 is revoked while R4 is pending, a subsequent response from K1 must **be rejected**.
4. If the user actively chooses switching to K2, the system must **cancel or adjust the request via a controlled flow**, typically creating a new request/challenge; never silently trust every response on the account.
5. Protect **enrollment, device replacement, and recovery**, as adversaries can add an unauthorized K3 and self-approve.
6. If a credential syncs across multiple devices, understand the **true level of device identification** obtained; never assume every credential maps to one physical phone.

**An event "push sent to K1" does not mean K1 produced an authenticated response.** Transport and cryptographic identity are separate layers.

## 15. MFA Fatigue, Replay, and Spoofed Responses

### MFA Fatigue (Push Bombing)

Adversaries repeatedly initiate requests so the victim's phone buzzes continuously. The victim may tap accidentally or out of frustration.

**Risk reduction:** limit pushes per account/device and time window, require users to **actively transfer challenges** in compliant OOB, present clear context, support **"Not me" reporting**, and alert on prompt bursts.

### Replay

A valid response for R5 is submitted repeatedly, or transplanted into another request R6.

**Risk reduction:** consume R5 once; R5 responses have zero validity for R6; callbacks enforce anti-replay and server-side state checks.

### Spoofed Responses

An external caller hits a callback API sending `approved=true` with a guessed or captured `request_id`.

**Risk reduction:** authenticate source, protect channel, verify signature/credential and all bindings; never trust any `"Approve"` field merely because the JSON syntax is valid.

### Phishing Relay

An adversary opens a session at the real service, lures the victim to a fake site, and asks them to transfer the challenge to complete the adversary's session.

**Risk reduction:** request-bound OOB still **does not inherently defeat phishing**. For high-value accounts, consider **FIDO2/WebAuthn** bound to verifier/origin, session protection, and recovery controls.

## 16. Three Practical Scenarios to Remember

### Scenario A — Two Login Tabs, R2 Approved Before R1

**Context:** user opens Tabs A and B, both logging into account X. Pushes R1 and R2 reach the phone. User enters R2's challenge, then Tab A checks status.

**Correct system:**

- R2 has its own `request_id`, challenge, and `primary_session_ref`.
- Verifier validates response for exact R2, transitioning only R2.
- Tab B may complete per R2 if all other conditions pass.
- Tab A stays `pending` or expires; **never uses R2's outcome**.

**Bug to catch:** an account-level `mfa_ok` flag letting both tabs succeed.

### Scenario B — Push Answered After Transaction Mutated

**Context:** a request changing payee to P1 is pending. Before user approval, the transaction draft changes to P2.

**Correct system:** R3's result is checked against **snapshot P1**. Because the current action is P2, R3 **must not be used**; the transaction requires a new auth request with the updated content.

**Bug to catch:** callback handlers executing "fetch the user's latest transaction and run it."

### Scenario C — User Canceled Yet Stale Notification Remains on Phone

**Context:** user cancels a transaction, closes the browser, or finishes with another authenticator. Minutes later, the old notification is opened.

**Correct system:** old request is `cancelled` or `expired`; late response **never revives** the transaction or session. The authenticator app should also indicate it is no longer valid.

**Bug to catch:** tapping Approve on the phone grants a session regardless of the ended web flow.

## 17. Additional Case: Multi-Server and Multi-Tenant Systems

An app serving multiple organizations may have `admin` accounts in both tenant A and tenant B. If `request_id` or response correlation is queried **without sufficient scoping**, approvals from one tenant can cross into another.

Similarly, in multi-region setups, a node receiving a response might not yet see a **cancel request** written on another node due to consistency lag.

Controls:

- Bind requests to **tenant/client, account, authenticator, session, purpose, and transaction**, not username alone.
- Use unique request identifiers and state storage/queries with **appropriate consistency**.
- Privilege-granting steps must use **atomic state transition conditions**, never stale cache decisions.
- When the system cannot verify latest state due to store/network errors, **never assume success**; use controlled retry/recovery.
- Secure callback endpoints, channel authentication keys, and authorized result-delivery parties.

This is **proper trust-boundary scoping**, not a requirement that every system run multi-region. Even on a single server, the binding model must be accurate.

## 18. Logging and Monitoring: Distinguishing "Right Push, Wrong Transaction"

| Event | Appropriate Audit Data | Avoid Logging |
|---|---|---|
| Create request | Request ID, protected account/tenant ID, session, purpose, timestamps | Plaintext secret challenges |
| Schedule/send push | Request ID, authenticator reference, channel, delivery status | Excess sensitive content in push payload |
| Receive response | Request ID, verified source/credential, decision, timestamp | Private keys, auth codes, session tokens |
| Binding mismatch | Request ID and mismatch type (session/device/tenant/context) | Full transaction data or secrets |
| Deny/expire/cancel | Before/after state, generic reason | Details aiding guessing or victim profiling |
| Atomic completion | Request ID, event ID, consumed state, target session | Raw access/refresh tokens |
| Execute transaction | Transaction ID/version, state, and result | Sensitive data unnecessary for investigation |
| User reports Not Me | Reference, containment action, handler | Unauthorized personal content |

### Useful Metrics

- **Rate of responses arriving after request expiration:** reveals latency and UX issues.
- **Duplicate or out-of-order callback counts:** reflects system behavior and idempotency handling.
- **Mismatch counts** across request, session, authenticator, tenant, or transaction digest.
- **Push requests per account per time window:** warns of MFA fatigue.
- **Rate of user denials or "Not me" reports:** investigative signal, not automatic fraud proof.
- **Requests completed more than once:** must equal **0** per challenge/approval.
- **Revocation latency** after authenticator, session, or transaction cancellation.

Audit logs are themselves sensitive data. Enforce access policies, retention, time synchronization, and tamper protection.

## 19. Acceptance Test Suite (Negative Tests)

Run only on authorized test accounts and systems. Never send harassing pushes or spoof real accounts.

| Test Case | Required Outcome |
|---|---|
| Valid response for R1 in session S1 | Only S1 completes per policy |
| Response for R1 sent where R2 is awaited | **Rejected**, does not complete R2 |
| Same account, two parallel tabs R1/R2 | Each approval applies only to its own request |
| Response from authenticator K2 when R1 accepts only K1 | Rejected |
| K1 revoked prior to response | Rejected even though request was validly issued |
| Valid response yet wrong tenant/client | Rejected |
| Browser submits `approved=true` directly | Grants no privileges |
| Push provider reports "delivered" without verified response | Remains pending |
| Request already expired | Rejects all late responses |
| Request already cancelled | Never resurrected |
| User already denied | Subsequent approved callback never flips decision |
| Repeat same callback Approved(R1) | Mints no extra sessions/transactions |
| Two verifiers receive Approved(R1) concurrently | **At most one** completion path succeeds |
| R1 pending while user switches login account | Grants no session to the other account |
| Transaction X edited to Y before response | Does not execute Y using X's approval |
| Authenticator replaced while R1 pending | Old device no longer accepted if revoked |
| Excessive push sends | Throttled/alerted per policy |
| Valid OOB challenge lacking channel/device authentication | Rejected |
| No secret transfer, Yes-button only in flow requiring NIST OOB | Not counted as completing that OOB requirement |
| Business task receives outcome twice | Does not execute transaction twice |
| State store connection error during verification | Never assumes success when unverifiable |
| Request/callback logs | Leak no challenges, OTPs, keys, or tokens |

**Core acceptance criterion:** no push response ever completes the **wrong session or wrong transaction**, even under concurrent requests, delayed callbacks, network drops, duplicate messages, or multi-node failures.

## 20. Pre-Production Design Checklist

- [ ] Every request has a distinct `request_id` stored on the backend with account, tenant, session, and purpose.
- [ ] Authenticators are identified and authenticated reliably; never solely by device name or push token.
- [ ] Responses prove the exact **challenge/request**, not merely "this user approved."
- [ ] NIST-compliant OOB transfers a secret between two channels; never rely on approve-only.
- [ ] Login requests and transaction requests are **distinct purposes**.
- [ ] Transaction content is frozen and matched prior to execution.
- [ ] Request state transitions once atomically, with expiration and cancellation policy.
- [ ] Late/duplicate/out-of-order responses never alter another request's outcome.
- [ ] Polling/callbacks are authenticated and bound to client/request.
- [ ] Never issue sessions merely on notification `delivered` or client-asserted outcomes.
- [ ] Push bombing throttled and anomalous patterns detected.
- [ ] "Not me" reporting path exists, triggering locks/reauthentication and incident response.
- [ ] Device/factor changes managed separately, never trusting arbitrary endpoints on the account.
- [ ] Sessions, tokens, and API credentials handled in incident response, not solely push state.
- [ ] Tested concurrent/multi-node races, duplicate callbacks, cancellations, timeouts, and transaction mismatches.
- [ ] Logs support correlation without containing authentication secrets.

## 21. Scenario Exercises

### Exercise 1 — Same Account, Two Sessions

Someone has S1 on a computer and S2 on another phone. R1 and R2 issue together. An attacker replays a valid callback for R2.

**Task:** list every field the verifier must check so R2's callback cannot complete S1. Why is storing `mfa_ok=true` on the user profile flawed?

### Exercise 2 — Cutting Corners with "Latest Request"

A dev team proposes storing one latest request ID per account and applying incoming responses to that ID.

**Task:** explain the bug when R1 arrives late after R2, and design separate request IDs/states instead.

### Exercise 3 — Transaction Changes Beneficiary

R3 requests approving changing recipient to P1. While waiting, content is altered to P2.

**Task:** distinguish request binding from transaction binding; design controls preventing R3 from approving P2.

### Exercise 4 — Two Simultaneous Callbacks

Two workers receive Approved(R4) at the same moment and both see state pending.

**Task:** describe atomic state transition, idempotency handling, and test criteria proving privileges are never granted twice.

### Exercise 5 — Push Bombing and User Participation

Account A gets flooded with pushes at midnight. UI offers only Approve/Deny.

**Task:** propose notification caps, primary-to-secondary challenge transfer, "Not me" reporting, and explain why this still does not become phishing-resistant on its own.

### Exercise 6 — Result Arrives After Closing Session

R5 belongs to a closed tab; callback arrives while new page R6 is pending.

**Task:** identify which state must reject R5 and why this callback must never complete R6.

### Exercise 7 — Callback from Federated System

IdP sends a callback to RP. RP receives `auth_req_id` and a token result.

**Task:** specify obligations for authenticating sender, matching issued request, tenant/client, token claims, and expiry. Why is trusting HTTP 200 and well-formed `auth_req_id` insufficient?

## 22. Short Review Questions

1. What risks do asynchronous push responses create compared to synchronous auth?
2. Why does "push sent" not equal "MFA succeeded"?
3. Why should approval state not be stored solely by account ID?
4. How do `request_id` and `primary_session_ref` differ in role?
5. Why must two requests for the same account not share outcomes?
6. When must `tenant_id` also be bound to the request?
7. Is a valid response from K2 acceptable if R1 permits only K1?
8. How must business action changes after issuing a push be handled?
9. Why does using "latest request" cause ordering bugs?
10. What does `context_digest` accomplish for sensitive transactions?
11. Why must an already-used callback cause no further side effects?
12. What must happen to responses arriving after request expiration/cancellation?
13. Why is the push provider not the verifier?
14. What does NIST require instead of merely tapping Approve out-of-band?
15. Does request binding automatically make OOB phishing-resistant?
16. What do `poll/ping/push` describe in CIBA?
17. Why must callback endpoints be protected and sender-authenticated?
18. Why cannot a client simply flip `approved` to receive a session?
19. Does one valid response approve all subsequent transactions?
20. What is the core criterion of concurrency testing?

**Suggested answers:** (1) late/duplicate/out-of-order outcomes; (2) delivery transport only; (3) fails to separate sessions; (4) request identifier vs. initiating session; (5) each request has separate challenge and state; (6) when multiple orgs/trust boundaries exist; (7) no, unless initial policy allowed K2; (8) cancel/require fresh auth; (9) old callbacks can arrive after newer requests; (10) binds content snapshot; (11) anti-replay/idempotency; (12) reject; (13) does not verify authenticator itself; (14) actively transferring secret/challenge between two channels; (15) no; (16) backchannel result delivery modes; (17) prevent forged callbacks and wrong client; (18) clients have no authority to decide auth outcomes; (19) no; (20) one approval cannot succeed two sessions or two actions.

## 23. Summary

Asynchronous push MFA must be engineered as an **authentication transaction with its own identity and lifecycle**, not a "user clicked agree" event.

- **Right source:** response comes from a bound authenticator over an authenticated channel.
- **Right target:** account, tenant, request, and initiating session match.
- **Right task:** purpose and transaction snapshot remain unchanged.
- **Right time:** request still pending, unexpired, uncanceled, unused.
- **Right count:** atomic state transition and idempotent handling of duplicate callbacks without multiplying sessions/actions.
- **Right assurance:** challenge-transfer OOB and anti-blind-approval; sensitive resources add phishing resistance, session protection, and recovery.

**The litmus test:** When R2 is approved, **only R2** may advance. No other tab, other account, edited transaction, late callback, or revoked device may **piggyback** on that approval.

## References

- [NIST SP 800-63B-4 – Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): two channels, challenge transfer, time limits, rate limiting, anti-replay, and anti-MFA-fatigue.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): push fatigue, multi-step auth, protective methods, and phishing relay risks.
- [OpenID Connect CIBA Core 1.0](https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html): `auth_req_id`, backchannel auth, `poll/ping/push`, result binding, and polling limits.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): transaction content binding, displaying details to users, and preventing post-auth mutation.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): sessions, cookies, termination, and preventing session hijacking.
