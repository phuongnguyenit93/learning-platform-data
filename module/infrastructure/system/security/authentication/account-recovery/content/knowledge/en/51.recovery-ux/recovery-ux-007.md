# Recovery completion guidance

## 1. Why is post-recovery guidance needed?

Recovery completion guidance is the guidance that helps users understand the outcome of the account recovery flow and know their next actions. A screen with a green checkmark and the word “Success” usually fails to answer key questions: what changed, what steps remain, and whether a lost device can still access the account.

Recovery can involve passwords, MFA, passkeys, or authentication devices. These operations have different scopes. Resetting a password does not by itself prove that all old passkeys have been revoked; enrolling new MFA also does not by itself prove all old sign-in sessions have ended.

The completion section needs to answer four questions:

- Which change has the system confirmed?
- How can the user access the account from this point forward?
- To what extent have old sessions and methods been handled?
- If this was not the user's own action, what do they need to do?

Guidance must be based on server results. A completion page can present the outcome, but the page itself does not create sign-in privileges or account administration privileges.

## 2. Determining the exact moment to say “completed”

Distinguish completing one step from completing the entire journey.

| Actual state | Appropriate wording | What cannot yet be claimed |
| --- | --- | --- |
| Request accepted | “Your request has been received.” | Identity has been verified |
| One piece of evidence accepted | “You can proceed to the next step.” | Full access has been restored |
| New password saved | “Password has been reset.” | MFA, passkeys, and all old sessions have been revoked |
| New method registered successfully | “New authentication method has been set up.” | Old device has had its data wiped |
| Mandatory conditions of the flow met | “Recovery completed”, with specific scope | All risks related to the account have disappeared |

If policy requires registering a new method before finishing MFA recovery, that step must be presented as a mandatory part of the flow. Do not report completion and only afterward reveal that the user still does not meet sign-in requirements.

Some tasks may continue in the background, such as sending notifications. This does not necessarily invalidate a confirmed change. However, the UI needs to distinguish completed work from work still in progress, especially when the remainder directly affects access security.

A lost response after submission is not enough to conclude success or failure. If the outcome has not been confirmed, display an undetermined state and provide an appropriate reconciliation path; do not render a success screen merely because the user clicked the final button.

## 3. Layout of an understandable completion screen

A useful structure includes four parts, in the order users need to know:

1. **Primary result:** state the confirmed change.
2. **Impact on access:** state which methods can be used next and how old sessions were handled.
3. **Primary action:** one button leading to the next step.
4. **Help and protection reinforcement:** path to handle unrecognized actions, along with follow-up steps when appropriate.

Example for a password reset flow that revokes other sign-in sessions:

```text
Password has been reset

Please sign in with your new password.
Other sign-in sessions have been revoked.

[Go to sign-in page]

Did you not make this change?
Open the account protection guide and contact official support.
```

Only use the sentence about session revocation when the server has confirmed that exact scope. If there is no confirmation data, do not add reassuring sentences without basis.

The primary action should be specific, such as “Go to sign-in page”, “Set up new method”, or “View security settings”. A button labeled only “Continue” can leave users unsure whether they are about to sign in, move to another step, or exit the workflow.

Do not place too many equal-weight choices on the final screen. Additional tasks like reviewing devices or updating backup channels can be guided after signing in, unless they are mandatory conditions of the recovery policy.

## 4. Guidance by type of change

Messages need to reflect the exact scope of the operation rather than using one generic sentence for every case.

### 4.1. Password reset

Clearly state that the new password is active and the user needs to sign in through the normal flow. Do not display the password again on the confirmation page or send the password in notifications.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends notifying about the password reset, not sending passwords in email, and letting the user sign in via the normal mechanism instead of automatically signing them in after the reset step.

If the product also requires MFA at sign-in, guidance must reflect that. A user who lost both password and MFA may not have finished the entire journey just by setting a new password.

### 4.2. MFA recovery

State whether the new method has been set up or whether the user still needs to register it. If the method on a lost device was revoked, describe the revocation scope on the service side.

Example when the corresponding conditions are confirmed:

```text
New authentication method has been set up.
The method linked to the reported-lost phone is no longer
accepted to sign in to this service.

[Go to sign-in page]
```

Do not phrase it as though the system deleted apps or data on the lost phone if it only changed the account's authentication state.

### 4.3. Passkey or device recovery

Distinguish newly registered passkeys from revoked old passkeys. Service-side revocation does not mean deleting the passkey copy stored on the device or in the user's sync service.

If there is still a step to register a new passkey, the UI needs to help the user complete that step using the permitted context and authorization. Do not send them to a page reserved for a full login session when the current recovery session does not yet have corresponding privileges.

## 5. Explaining sessions and the next access path

Users often assume changing a password automatically signs out all devices. The system needs to state accurately what was done instead of relying on that assumption.

It can distinguish:

| Context type | Role | What needs clarification upon completion |
| --- | --- | --- |
| Recovery session | Perform permitted recovery steps | Whether ended or only retains limited result-viewing rights |
| Current sign-in session | Access application after authentication | Whether still usable or requires signing in again |
| Other sign-in sessions | Access from other browsers or apps | Within what scope they were revoked |
| Linked service sessions | Access via other systems | Whether affected or needing separate handling |

Do not promise “signed out everywhere” when the scope covers only one application. If a revocation task is still pending, use a message matching that state and provide a pre-designed continuation path. If policy requires revocation to finish before recovery completes, do not skip this condition to jump to a success page.

Single-use recovery tokens must be consumed by the server workflow. Back button, page reload, or reopening the link must not allow re-executing the change. Result confirmation info, if any, must be limited in permissions and lifetime; it must not become a substitute proof for sign-in.

Next access guidance also should not ask the user to provide a secret that was just revoked. After reporting a lost device, forcing them to use that exact device to close the journey can create an uncompletable loop.

## 6. Independent notifications and the “not me” scenario

The completion screen is only seen by the person performing the action. If that person is an attacker, the account owner may never see this screen. Therefore, completion guidance needs to pair with the product's independent notification mechanism.

[NIST SP 800-63B in Digital Identity Guidelines 800-63-4](https://pages.nist.gov/800-63-4/sp800-63b.html) specifies notifications for recovery events and requires clear instructions when the recipient does not recognize the event. This is the basis for designing notifications that help detect unauthorized recovery, within the system's applicable scope.

A helpful notification can contain:

- Service name and type of change that occurred.
- Event timestamp with clear time zone formatting.
- Account information minimized per policy.
- Instructions if the recipient did not perform the change.
- Link or path to official support channels.

Do not send passwords, OTPs, recovery tokens, or backup codes in the notification just to prove the event is real. Also do not assert that the recipient definitely read the notification just because the system queued the send task.

A new address that just appeared in an unverified request does not automatically become a trusted notification destination. Channel selection must follow policy and properly established contact sources.

The “Not me” path needs to be easy to find, but must not turn opening an email into a sensitive undo command. Emails can be scanned automatically or forwarded. Reporting, verifying the reporter, and deciding to restrict access are steps that must be designed clearly; a GET from a link should not automatically change the password or restore a removed method.

Guidance can encourage recipients to open the app or access the service the way they already know to seek help. Support staff do not need to ask users to read back passwords, OTPs, or tokens.

## 7. Helping users avoid getting locked out next time

Once the main outcome is clear, provide a few protection actions tailored to the situation. Avoid placing a long list that makes it hard for users to tell what is mandatory from what can be done later.

Example:

| Situation | Action to guide | What to preserve |
| --- | --- | --- |
| Used a backup code | View how to issue or store replacement backup codes per policy | Do not make users think the used code is still valid |
| Lost authentication device | Register an appropriate backup method | Do not require the lost device |
| Suspected takeover | Review authentication methods, contact channels, and active sessions | Do not treat password change as resolving all unauthorized changes |
| Simply forgot password | Save new password using an appropriate manager | Do not require saving in unprotected plaintext |

If new backup codes are provided, displaying or downloading the codes is a separate secret-handling operation that needs protection. Do not embed codes in completion page URLs or event notification content. Explain safe storage and re-viewing conditions per product policy.

Optional actions can wait until after sign-in. Mandatory steps, such as setting up a qualifying method before re-granting access, must be placed properly in the journey and not considered complete while missing.

## 8. Accessibility and privacy of the result page

[W3C WAI on form notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) emphasizes clear outcome notification; the page title and heading can help users recognize the result after submitting a form.

On the completion screen, you should:

- Have a heading describing the outcome in text, not just green color or an icon.
- For SPAs, update the page title and manage focus when moving to the result step.
- Keep the message visible long enough for users to read and operate by keyboard.
- Use action labels that clearly state the destination.
- Keep consistent meaning across translations and notification channels.

Avoid redirecting too quickly before users finish reading instructions. If there is an automatic transition, there must be a way to understand and control it appropriately; intentional user action is usually more predictable at this step.

The result page does not need to expose the entire account profile. Do not put tokens or passwords into URLs, browser history, or analytics code. Cache and data display policies must fit the sensitivity of the page, especially when the user recovers on a borrowed computer.

If the page can be reopened, the displayed outcome must still rely on current authorization and state. An old page left in history must not re-grant authorization, reopen a used token, or expose secrets whose lifecycle has ended.

## 9. Illustrative scenario

Linh lost the phone containing her MFA method and performs recovery using accepted backup evidence. After verification, the system requires setting up a new method before completion.

When Linh has only passed the evidence step, the UI says “You can set up a new method”. It does not yet show a recovery completion notice.

Once the new method is registered and mandatory conditions are met, the final page describes the exact result: the new method is ready, the method on the reported-lost phone has been revoked in the service, and Linh needs to sign in again. Old sessions are only stated as revoked when server state confirms it.

Linh receives an independent notification with “not me” instructions. The final page provides one clear primary action to go to the sign-in page, while instructions for saving backup methods are placed in an appropriate supplemental area.

If Linh navigates back to the old recovery page, the system does not allow reusing the token to make further changes. If the final response was lost, the UI provides a way to determine the outcome within permitted scope rather than asserting failure and executing again.

Completion guidance helps users understand how far access has been restored and what to do next. That clarity must be paired with trustworthy state, session limits, and independent notifications to reduce account takeover risk.