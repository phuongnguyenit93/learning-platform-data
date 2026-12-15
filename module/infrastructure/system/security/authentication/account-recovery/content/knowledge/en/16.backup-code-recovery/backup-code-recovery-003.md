# Secure backup code display

The backup code display screen gives users secrets that can be used when they lose their authentication method. If codes are captured, written to logs, or shown to an insufficiently authorized session, an attacker can gain an account recovery path without compromising the primary authentication device.

Within the **Backup Code Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on delivering backup codes to the right person, helping them save the codes, and handling display-flow errors. The context is recovery upon losing a password, MFA, passkey, or authentication device; which actions a code suffices for remains governed by the account's verification policy.

## 1. Distinguishing code display from code use

A backup code is a pre-issued secret kept by the user for emergencies. It differs from an OTP just sent via SMS or email for a short-lived challenge. Do not mechanically apply a few-minute OTP expiration to every issued backup code set.

Four events must be distinguished:

| Event | Meaning |
| --- | --- |
| Issuing a code set | The server generates the secrets and the data needed to verify them |
| Displaying codes | The user gains access to plaintext values to copy, download, or print |
| Confirming saved | The user declares they kept a copy; the server cannot know for sure whether the copy is safe |
| Using a code | A code is verified and consumed to satisfy a recovery proof |

Clicking "Show codes," "Copy," or "I have saved these" must not mark codes as used. Conversely, clicking a save confirmation button must not be treated as new identity verification proof.

NIST describes saved recovery codes as secrets kept securely by the user for later use, while requiring server-side hashed storage in the corresponding mechanism. This lesson proposes a specific display flow; it does not claim that implementing this screen alone satisfies every recovery requirement of the standard. [NIST SP 800-63B, Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#saved-recovery-codes).

## 2. Explicitly choose between view-once or view-again policies

"Display only once" is often used to avoid retaining plaintext values on the server. This is an architectural and UX choice, not an inherent property of all backup codes.

| Model | Behavior | Consequences to handle |
| --- | --- | --- |
| Show plaintext during issuance turn | After leaving this turn, the server only returns batch metadata; getting plaintext requires issuing a new set | Must explicitly handle lost responses, page reloads, and save confirmation |
| Allow re-viewing via a protected flow | Eligible users can reopen codes still permitted to be shown | Requires an architecture capable of re-providing plaintext and enforcing corresponding access control |

Original codes cannot be recovered from a one-way hash by "decrypting the hash." If a product allows re-viewing, the mechanism that stores or reconstructs secrets and the blast radius if that mechanism is compromised must be evaluated separately. Never guess a service's internal storage design merely from the presence of a re-view button.

GitHub is an example of a product with view, download, print, and copy recovery code features, while generating a new set invalidates prior codes. This example shows the importance of stating the product's actual contract rather than claiming every system shows codes only once. [GitHub Docs: configuring recovery methods](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication-recovery-methods#about-the-recovery-codes-file).

The illustrative design in this lesson chooses to **provide plaintext only during the issuance turn**, with no endpoint to read back original codes later. Users can show, hide, copy, download, or print multiple times while the list remains in memory for the authorized display turn. Those actions do not generate different code sets.

## 3. Preconditions before returning plaintext codes

Security settings pages may display summary metadata, but providing the full set of backup codes is more sensitive than ordinary profile viewing.

Before issuing or displaying codes, the server must verify:

1. The session belongs to the right account and is still valid.
2. The user re-authenticated recently enough for the operation, using a method compliant with account protection policy.
3. The newly verified authorization is scoped to backup code management, not a limited continuation privilege from another recovery flow.
4. The account is not restricted due to an unresolved risk event.
5. State-changing requests have appropriate forgery protection if cookies are used.
6. Issuance authorization and results are bound strictly to the right account, session, and intended operation.

OWASP recommends re-authentication for sensitive features to reduce harm from hijacked sessions or browsers temporarily used by someone else. Applying that principle here prevents an old cookie from turning into permission to read all backup codes. [OWASP: Require Re-authentication for Sensitive Features](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#require-re-authentication-for-sensitive-features).

Do not assume re-entering only a password suffices for every MFA-enabled account. The re-authentication method and level must match recovery-method management. For passwordless passkey accounts, the UI must support re-authentication using a permitted method.

Someone locked out who has not proven account ownership must not open this screen to grab replacement codes. The reissuance path cannot become a bypass around the very process backup codes are meant to protect.

## 4. Screen content and code formatting

The screen must help the user understand three things: when codes are used, how they must be saved, and when the code set takes effect. Do not just place a list of strings next to a "Continue" button.

An illustrative layout might look like:

```text
Save your backup recovery codes

Use these codes when you cannot use your regular authentication method.
Each code can be used successfully only once per recovery policy.
Do not share these codes with others.

Viewing set: <code set label>
Status: Pending save confirmation and activation

Code 1: XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX
Code 2: XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX
...

[Show/hide codes] [Copy] [Download] [Print]

[ ] I have saved this code set somewhere I can access if I lose my device.
[Activate this code set]
```

The `X` characters are illustrative placeholders, not usable codes. In this design, the text "Code 1" and sequence numbers are UI labels, not part of the secret.

A product might, for example, issue eight codes, each containing 128 random bits represented as 32 hex characters split into four groups for readability. This is an illustrative choice of count and format; generation must use a cryptographic random source, never sequence numbers or user identifiers as secrets.

Notable presentation requirements:

- Each line contains only one code, with enough spacing so two codes are not mistaken for one.
- Clear font, without truncating characters on narrow screens or when zooming in.
- Preserve leading `0` digits and every character of the code.
- Copied content must match the displayed code without bullets or sequence numbers.
- Server and UI must agree on which characters are data and which are only group separators.

If code entry is allowed with or without group hyphens, normalization rules must be precisely defined. Do not silently strip arbitrary punctuation, truncate characters, or convert Unicode look-alikes into ASCII. Formatting for readability must not alter the verified secret.

Hiding codes initially can reduce shoulder-surfing, but it does not protect against malicious scripts running on the page if the list has already been downloaded. The server must still enforce authorization before sending plaintext rather than pre-loading it and merely hiding it with CSS.

## 5. Copying, downloading, and printing

Saving actions must result from explicit user actions, operate on the exact set being viewed, and never generate new secrets.

| Action | Required behavior | Limitations to explain |
| --- | --- | --- |
| Copy | Copy a single code or the list with one code per line; indicate success only after copying completes | Clipboard may be synced or accessed by other apps; copying does not prove durable storage |
| Download | Generate content from the currently authorized list; filename contains no secrets or unnecessary sensitive identifiers | Plaintext file may sit in a shared downloads folder or sync elsewhere |
| Print | Printout includes all characters, batch label, and basic instructions; check page breaks and contrast | Shared printers, print queues, and PDF outputs can create extra copies |
| Show or hide | Changes presentation of the current list | Does not revoke copies already copied, downloaded, or photographed |

A "Copied" notice only describes the clipboard action. Never reword it to "Codes safely saved." If downloading is blocked or the user cancels the dialog, the UI must let them choose another saving method instead of automatically marking the codes as saved.

An exported file may include the service name, non-secret batch label, issuance timestamp, and each code on a separate line. Include only enough account info for the user to distinguish accounts; avoid putting full email addresses or unnecessary personal data in a file that might be misplaced.

Do not automatically send the list via email, SMS, or a public download URL. If the app generates the file client-side, data must still originate from the authorized list, and temporary references should be released after use. If downloaded from the server, that endpoint must share the same protections as the code display endpoint, rather than relying solely on a hard-to-guess path.

Storage guidance should advise users to choose a private location accessible if their authentication device is lost. A safely stored printout or an appropriate secret vault may be used. If a vault can only be unlocked using the very device or account being recovered, the fallback option may fail when needed.

Screenshots should not be recommended as a default storage method because images can enter synced galleries, shared albums, or photo viewers. However, a web app cannot guarantee blocking every screenshot, camera, or external copy.

## 6. A controlled issue, view, and activation flow

If a new batch immediately replaces the old batch as soon as the server returns a response, a lost response can leave the user without the new batch while the old batch is already revoked. One design option is separating a **pending** batch from the **active** batch.

In the illustrative design:

- An account has at most one active batch and one pending batch for this workflow.
- The pending batch is displayed for saving, but is not yet accepted for recovery.
- The active batch is replaced only when the user confirms saving and the server successfully activates the new batch.
- Cancelling or expiring a pending batch does not automatically revoke the active batch.
- Initial setup is considered to have active backup codes only after activation completes.

The flow consists of these steps:

1. The user re-authenticates and intentionally chooses to issue a code batch.
2. The server creates a short-lived operation privilege bound to the account, session, purpose, and current security state.
3. A state-changing request creates the pending batch, stores one-way verification data, and returns plaintext values for this display turn.
4. The UI lets the user view and save the codes. The old batch, if any, remains active during the policy window.
5. The user confirms saving and requests activation of the exact batch being viewed.
6. The server rechecks authorization, pending batch expiration, security version, and expected active batch version.
7. In an atomic operation, it activates the new batch and revokes the old one. The response only needs to confirm status, without returning the code list again.
8. The UI announces which batch is now active and advises discarding old copies where appropriate.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Issued and codes returned for display turn
    PENDING --> ACTIVE: Save confirmed, authorization checked, activated
    PENDING --> CANCELLED: Issuance turn cancelled
    PENDING --> EXPIRED: Wait window expired
    ACTIVE --> REVOKED: Replacement batch activated or validly revoked
    CANCELLED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

This diagram describes the state of a batch. The used status of individual codes is separate data: using one code does not automatically mean every code in the batch is used. Policies for replenishing codes after use are also separate business logic, never implicitly bundled into opening the display screen.

For example, an activation timeout might be ten minutes, but that is the limit for the pending issuance flow—not a claim that all activated backup codes expire after ten minutes. The two lifecycles must be explained separately.

If the old batch is suspected compromised, keeping it active until the new batch is confirmed may be inappropriate. In that case, an emergency revocation flow with clear proof and warnings is needed, potentially retaining another strong factor to avoid locking out the account owner. Never promise both immediate revocation of a compromised batch and guaranteed usability until the user finishes saving.

## 7. Page reloads, lost responses, and repeated requests

In a model storing only one-way verification data, the server cannot return the original list once the issuance turn ends. This directly affects how idempotency is handled.

An illustrative contract might include:

```http
POST /security/backup-code-sets
Idempotency-Key: <key-for-issuance-operation>

POST /security/backup-code-sets/{setId}/activate
Idempotency-Key: <key-for-activation-operation>

GET /security/backup-code-sets/status
```

All endpoints are bound to the proper account and appropriate privileges. Referencing `setId` does not replace authorization checks. The status endpoint returns only metadata such as the current active batch, remaining code count, and pending batch status; it never returns plaintext codes or verification values.

In the chosen design, the first response of the issuance operation contains the plaintext list. The idempotency record stores only identifiers and the business outcome, not the entire response containing secrets. When the same operation is retried, the server returns that the batch was created along with a "plaintext values can no longer be provided" status, rather than creating another batch or pretending codes can be read back from hashes.

This idempotency contract must be stated explicitly: batch creation side effects happen once, but the response containing secrets is not replayed indefinitely. If a product wants short-window replay, that is a different model requiring temporarily encrypted secret storage, expiration, and access control; it must not claim to hold only one-way verifiers during that window.

| Incident | Expected behavior in the illustrative model |
| --- | --- |
| Code issuance response lost before user sees it | Pending batch may exist; old batch remains active; query status then cancel or replace pending batch via a valid operation |
| User reloads before activating | Do not auto-issue a new set; do not read back the lost list; explain how to start a new issuance turn |
| User closes page before confirming | Pending batch is validly cancelled or expires; never auto-activate because the page closed |
| Activation response lost | Query metadata or repeat the same activation operation to determine state; do not auto-rotate codes |
| Two tabs try to activate different batches | Verify version and state inside the transaction; do not let an older tab silently overwrite a newer batch |
| Session revoked or major account security event | Invalidate related operation privileges and pending batches per policy; require appropriate re-verification |

When unsure whether a request succeeded, the UI should show a checking state. Never conclude the old batch was revoked or the new batch is active solely because a button was clicked.

## 8. Limiting residual secrets in browsers and infrastructure

Responses containing codes must be protected in transit and kept out of unnecessary storage. Example headers for a JSON response containing the list:

```http
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
```

`Cache-Control: no-store` instructs caches not to store the response. `no-cache` only requires revalidation before reusing stored data, so it does not have the same meaning. Headers also do not erase copies created by the user or components outside HTTP caching mechanisms. [MDN: Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control#no-store).

Protections must apply to every response that actually contains secrets, including HTML if the server embeds codes into the page. CDNs, reverse proxies, and gateways must preserve the policy and never cache or log bodies just because an endpoint returns `200`.

Common places where codes can leak include:

| Location | Design mitigation |
| --- | --- |
| URL, query string, and fragment | Never place codes or sensitive view privileges in shareable paths, history, or referrers |
| `localStorage`, `sessionStorage`, IndexedDB | Never persist plaintext lists to auto-restore after reload in this model |
| Service workers and application data caches | Never cache secret responses or replay them in offline mode |
| Application, proxy, and tracing logs | Strip bodies containing codes, verifier values, operation tokens, and cookies |
| Session replay, heatmaps, support screenshots | Disable capture on sensitive regions; do not rely solely on CSS masking |
| Global state and debug tools | Limit data retention time; avoid placing secrets in state snapshots or logs |
| Error pages and incident reports | Never attach secret responses or dumps of the code list |

Minimize third-party scripts on this screen and prevent framing the page to trick users into actions. Script controls, XSS defenses, and clickjacking defenses complement session controls; they must not be replaced by an "I trust this browser" confirmation box.

When a user leaves the flow, logs out, or their session expires, the UI must drop the plaintext list from visible state and unnecessary references. When navigating back via browser history or restoring a tab, the app must check state before continuing rather than bringing secrets back from stored data.

This behavior must be verified across supported browsers, since HTTP caches, page restoration, and app memory are distinct mechanisms. Clearing a JavaScript variable or unmounting a UI component does not guarantee all copies are safely wiped from memory, screenshots, or user-exported files.

## 9. Accessibility and measured notifications

Codes must be readable and operable via keyboard, screen readers, narrow screens, and zoom modes. Usable presentation reduces the chance of users miscopying or omitting characters.

Specific requirements include:

- Show/hide buttons have clear labels and states; per-row copy buttons indicate which row is selected.
- Do not use color as the sole indicator for pending batches, active batches, or action errors.
- Do not automatically read the entire code list in a screen reader live announcement; let the user intentionally navigate the content.
- Action success messages do not need to repeat the secret—for example, "Second code copied."
- If the workflow is about to expire, warn early enough and explain how to reissue safely; never auto-activate to beat the clock.
- Printouts must retain all codes and necessary instructions without clipping due to on-screen hidden states or page-break rules.

Never force users to enter a real code at a recovery endpoint just to prove they read or saved the list. Doing so can inadvertently consume a code or generate recovery proof outside the intended context. If the product needs a confirmation check, design it separately without recording it as a successful code use.

Warning text should be brief and action-oriented: keep codes private, they may be needed if a device is lost, and the old set will become invalid once the new set is activated. Avoid promising that a download is already protected or that hiding codes revokes existing copies.

## 10. Metadata, support, and security notifications

After leaving the display turn, the management screen in this model may show:

| Information | Can be shown to authorized users? |
| --- | --- |
| Whether an active code set exists | Yes |
| Issuance date, label, or batch version | Yes, subject to privacy policy |
| Count of unused codes | Yes, subject to account authorization |
| Whether a batch is pending confirmation | Yes, in the appropriate context |
| Full plaintext codes issued previously | No, because the model does not re-provide plaintext |
| Hashes, salts, or verification data | No reason to expose to user UI or support tools |

Support staff may view status for troubleshooting according to role permissions, but they should not have a feature to retrieve all of a user's codes. Users should also never be instructed to send screenshots of the list or read valid codes aloud to support staff.

Audit events should record what the server actually knows, such as "created pending batch," "prepared response containing codes," or "activated new batch." The server successfully sending a response does not prove the user saw, downloaded, or safely stored the codes. A client event reporting that copy was clicked is likewise not proof of durable storage.

Security notifications for issuing, activating, or replacing a code batch help detect unusual activity, but must not contain the code list or a link allowing codes to be viewed while bypassing authentication. Viewing codes does not automatically remove MFA, replace a passkey, or grant a broader session.

If a user reports exposing a code set via screen sharing, a printer, or a misplaced file, guide them to the appropriate revocation and replacement flow. Simply hiding the list in the browser does not invalidate an exposed copy.

## 11. Walkthrough and properties to verify

Lan still has a valid primary authentication method and wants to prepare for losing her phone. Her account currently has batch `A`; she requests creating batch `B` under this lesson's pending-activation model.

| Event | Expected state and notification |
| --- | --- |
| Lan opens the management page | Sees metadata only; plaintext code list is not automatically loaded |
| Lan re-authenticates and intentionally issues batch `B` | Server creates pending batch, stores verifiers, and returns plaintext list for this turn |
| Lan clicks copy but the browser denies permission | Reports copy error; `B` is not activated yet, `A` remains valid |
| Lan downloads the file and confirms she saved it | Server checks preconditions then activates `B` and revokes `A` atomically |
| Activation response is lost | UI queries metadata to confirm `B` is active; does not auto-create batch `C` |
| Lan returns to the page later | Sees batch `B` label and remaining code count; cannot read back the list from verifiers |
| An old tab tries to activate another batch | Checks version and authorization before executing; does not unexpectedly overwrite the current batch |

If Lan closes the page before saving and activating `B`, she can continue using `A` according to its valid status. If this is the first time issuing codes, the UI must indicate there is no active backup set yet and guide her to restart when needed. Do not show a generic "setup successful" label merely because a list was generated once.

Scenarios that should be verified during implementation:

| Scenario | Property to preserve |
| --- | --- |
| Ordinary session lacking recent re-authentication calls API directly | Does not receive plaintext codes or activation privilege |
| Continuation privilege from a recovery flow is used to manage all methods | Blocked without corresponding authorization |
| Same issuance request repeated multiple times | Does not create extra batches or store plaintext responses in the idempotency store outside design |
| Response containing the list is lost | Does not automatically revoke the old batch or claim saving succeeded |
| Reload, browser back navigation, or tab restore | Does not replay plaintext list from client-side storage |
| Two tabs issue or activate concurrently | Pending and active batch states remain consistent with version constraints |
| Clicking show, copy, download, print, or save confirmation | Does not mark any code as used |
| Printout or export on narrow screens or zoomed views | No missing characters, misnumbered codes, or merged lines |
| Save confirmation arrives after pending batch expiration | Does not automatically activate an expired batch |
| Logout or session revocation while viewing | Prevents further actions and clears plaintext data from UI per design |
| Log, trace, or session replay collection | Never captures codes, verifiers, cookies, or operation tokens |
| Support staff accesses management tools | Sees only permitted metadata, with no capability to extract plaintext lists |

Tracking activation completion rates, copy or download errors, expired pending batches, and rejected requests helps improve the screen. Observability data only needs metadata and internal references, never code values. Display succeeds when the right user can save the right code batch, understands its validity state, and has a clear recovery path if the process is interrupted.
