# Anti-phishing user guidance in account recovery

When losing a password, phone, MFA, or passkey, users often need to regain access immediately. A message saying "we are helping you recover" is therefore more easily trusted than an ordinary sign-in notification. Attackers can exploit a real recovery request itself to ask for codes, redirect users to fake pages, or trick them into enrolling an authentication method for someone else.

In account recovery design, anti-phishing guidance needs to help users decide three things: **who they are communicating with, what change they are authorizing, and how to stop**. A generic warning to "be careful" fails to answer those questions.

This lesson focuses on the content and placement of guidance within the recovery journey. The UI examples, domains, and workflows below are illustrative design proposals; they must be adapted to the service's actual policies.

## 1. Recognizing the goal of the scam

Phishing during account recovery does not only aim to capture passwords. The target may be a login session, backup codes, a recovery link, or permission to modify authentication factors.

| Spoofing scenario | What the attacker wants to get or make the user do | What guidance must clarify |
| --- | --- | --- |
| "Read me the code so I can cancel the unauthorized recovery request" | Relay an authentication-capable code into the call | Verification codes are not meant for support staff |
| "Open this link to verify you are the account owner" | Lead the user onto a credential-harvesting page | There must be a way to independently open the service from a known entry point |
| "Scan this QR code to fix the MFA error" | Get the user to participate in an unintended login, grant, or configuration action | Users must know which flow the QR code belongs to and what the final action permits |
| "Add a backup key provided by support" | Attach an authentication method under someone else's control | Users only register methods they personally control |
| "Tap approve to stop the authentication prompts" | Turn fatigue into an approval | Reject unintended requests and open a separate reporting path |
| "Send a screenshot of the recovery page so we can check" | Obtain codes, links, or QR codes visible in the image | Support evidence must redact secrets and use a verified submission channel |

The fact that a caller knows the user's name, request number, or when the phone was lost is merely contextual information. Such details may already be exposed; they do not prove the caller has authority.

## 2. A workflow users can execute immediately

Behavior can be unified into four steps: **stop suspicious interaction → open the service independently → review the exact operation → continue only when clear**.

### Step 1: Stop suspicious interaction

Do not read codes, forward links, share screens, or approve requests under urgency. Users can end the call and close the suspicious page without needing to be certain it is a scam.

Guidance text should explicitly give permission to stop:

> You can close this page and reopen the service yourself. If you need to continue recovery, start from the Help section in the app or the official address you already know.

This message is only appropriate if the product actually provides a clear return or restart path. Do not promise that an in-progress operation will always be saved.

### Step 2: Open the service independently

Prefer the pre-installed app, a verified bookmark, or typing the official address manually. If contacting support is needed, get the contact information from that entry point.

A phone number written directly inside a suspicious message does not establish an independent verification channel. Search results or ads bearing the brand name also need to be checked before use. The FTC instructs contacting an organization via a phone number or website known to be genuine when suspecting a received message. [FTC phishing guidance](https://consumer.ftc.gov/articles/how-recognize-avoid-phishing-scams).

### Step 3: Review the specific operation

Users need to distinguish between:

- Resetting a password.
- Replacing a lost MFA method.
- Registering a new passkey.
- Changing a recovery email or phone number.
- Allowing a device to sign in.

"Verify account" is overly broad if the next step actually replaces all authentication methods. A request started by the user themselves can still be intercepted; original intent does not validate every prompt that appears afterward.

### Step 4: Continue only when clear

If the screen requests an action different from the goal, the user needs a stop button or support path. For example, if resetting a password suddenly asks to add a passkey for an unrecognized device, the user must stop and check.

## 3. Teaching address checks without turning users into URL experts

Suppose the illustrative service publishes its recovery entry point as:

~~~text
https://accounts.example.com/recovery
~~~

The addresses below are examples only; they contain no real recovery links.

| Displayed string | What to recognize |
| --- | --- |
| accounts.example.com | The published host in the example |
| accounts.example.com.support.example | Different host; a brand-like prefix does not make it an authorized address |
| accounts-example.example | Hyphens and similar letters do not prove it is the same service |
| support.example/accounts.example.com | The service name is in the path, not the host being visited |
| accounts.example.com@support.example | The part after `@` is the host in this URL format |

Do not expect users to guess every domain variation. The design should publish a small number of stable entry points and provide a way to open them independently.

A secure connection icon or HTTPS does not confirm that a website belongs to the expected brand. A fake site can also use HTTPS. Logos, polished layouts, standard phrasing, and familiar sender names are likewise insufficient as proof.

On mobile devices, truncated addresses or in-app browsers can make inspection harder. Guidance needs to show how to view the full address or reopen in a standard browser, while keeping the option to return to the official app. Never force users to click an unfamiliar link just to find out whether it is safe.

## 4. Clearly explaining which secrets must not be shared

"Do not share OTPs" needs to be paired with where valid use occurs. If the official interface asks to enter a newly sent code, users must understand the difference between **entering it into a verified form** and **giving the code to another person**.

| Data | Guidance suited to the recovery flow |
| --- | --- |
| Password | Only enter into a verified sign-in or password-setting interface; do not read to staff |
| OTP or recovery confirmation code | Only enter into the official step currently in progress, matching the described purpose |
| Backup recovery codes | Keep as authentication secrets; do not send the full list over chat or screenshots |
| Link containing a recovery token | Do not forward, paste into tickets, or share online; anyone with the link can use the permissions the token grants |
| QR code containing authenticator setup | Do not send to others; the QR code may contain the code-generation secret |
| Device PIN, security key PIN, or biometric prompt | Only perform at the appropriate device/system prompt; do not read the PIN to callers |
| Support case ID | Can be used to look up a case per policy; knowing a case ID does not prove account ownership |

Not all QR codes have the same effect. A TOTP setup QR code differs from a QR code used in cross-device authentication. The UI must state clearly what the QR code is for; advice like "all QR codes are safe" or "all QR codes steal accounts" does not help users decide.

For the illustrative service, a consistent support commitment should be published:

> Support staff will not ask you to read passwords, verification codes, backup codes, PINs, or send recovery links. If you need to enter a code, enter it directly in the official flow you opened yourself.

This commitment must hold true in practice. One cannot warn "never share codes" while letting staff ask for codes in chat to speed up handling.

## 5. Speaking accurately about MFA and passkeys

Expiring or single-use OTPs can still be phished and used immediately. Users should not interpret "the code only lives for a few minutes" as a reason it is safe to read it to someone else. Similarly, repeated approval prompts are not a reason to accept an unintended request. [OWASP: MFA Attack Patterns and Mitigations](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#mfa-attack-patterns-and-mitigations).

WebAuthn uses public-key credentials scoped to a relying party and checks the origin in the authentication protocol. This is the technical basis of phishing resistance in passkeys; protection does not rely solely on the user spotting the right logo. [WebAuthn Specification](https://www.w3.org/TR/webauthn-3/).

Given that boundary, product guidance should clarify: passkeys do not automatically protect steps outside the WebAuthn protocol. If a passkey replacement flow allows recovery via an easily phishable code, the account can still be compromised through the recovery branch. Agreeing to enroll a method not under one's own control is also a distinct problem from authenticating on a fake domain.

When a user loses a device with a passkey, the interface can present options supported by the service, such as using a still-accessible passkey on another device or a registered backup method. Do not promise that every passkey syncs, every account has a backup, or that it can always be retrieved from the device provider.

## 6. Placing guidance at the exact decision moment

A long help page is useful for reference, but short messages need to appear right before actions that can be exploited.

| Point in the journey | What the user needs to know | Example copy |
| --- | --- | --- |
| Before submitting a request | Whether the request was started from a trusted entry point | "Open Account Recovery yourself. Do not continue following instructions from someone asking you to provide a code." |
| When entering a code | Which step the code authorizes and where to enter it | "This code is for the password reset step shown here. Enter it only here; do not read it over the phone or chat." |
| Before replacing MFA | Which method will change | "You are about to replace your lost authentication method. Stop if this is not a change you requested." |
| Before adding a passkey | Who controls the new device | "Only add a passkey on a device or security key you control." |
| When no verification channel remains | How to find trustworthy support | "Open Help from the official app or website to view alternative verification steps." |
| Upon completion | What to review | "Check your sign-in methods and recovery info. Report any changes you do not recognize." |

The above templates should only be used when they match the permissions each step actually grants. If entering a code only unlocks the next verification step, do not describe it as having completed recovery. If the code allows changing sensitive information, do not hide that effect behind the word "continue."

### Notification template for an unintended request

~~~text
An account recovery request was made.

If you did not make this request:
- Do not send codes or links to anyone.
- Open the official app or website yourself to check security.
- Use "Report a request that wasn't me" if you need assistance.

Do not reply to this notification with passwords, verification codes, or photos of documents.
~~~

Do not claim that a bare recovery request proves the account has been compromised. Nor create artificial pressure such as "read the code immediately or your account will be deleted."

Details such as timestamp, method name, or device can aid verification when displayed in an authorized context. These are only supporting signals; they do not replace authentication. Public screens should not disclose account existence or a full list of authentication factors.

## 7. Keeping support processes consistent with guidance

Someone who loses both their phone and backup email needs a clear support path. If the product only says "trust nobody" without offering a way out, they may turn to untrustworthy "account unlock" services.

Recommended support process for the illustrative service:

1. The user independently opens the support channel from an official entry point.
2. The system describes the verification steps and the data actually needed.
3. Staff guide the user to perform actions within the workflow; they do not collect authentication secrets over the call.
4. If identity evidence must be submitted, use a verified intake area with an explanation of purpose and data handling.
5. If evidence is insufficient, explain the case status and possible next steps; do not lower requirements because a caller applies pressure.

Do not instruct users to send documents through an employee's personal messages. Do not ask users to install remote control software to "help retrieve" recovery codes. Do not treat answering a name, date of birth, or case ID as an absolute guarantee of identity.

In a legitimate support flow, the user must still retain the right to end the call and reopen the case themselves. Support should encourage independent verification behavior rather than treating it as uncooperativeness.

## 8. Guidance for when the user has already interacted with a fake site or impersonator

Messaging needs to be calm and distinguish levels of interaction. Do not require users to prove they have been compromised before allowing them to report.

| What happened | Recommended action to guide |
| --- | --- |
| Only viewed the message or page, entered no data, approved nothing | Stop interacting; open the service independently to check if still unsure; report via official channel |
| Entered password on a suspicious page | Use a trusted device to change the password via the official service; review sessions and account changes; address reused passwords elsewhere if applicable |
| Read an OTP, shared backup codes, or forwarded a recovery link | Report immediately that recovery secrets may be exposed; use request-cancellation/revocation features if available or contact support; do not wait for the code to expire |
| Approved a login or registered an unrecognized method | Check sessions and authentication method list; request revocation of unauthorized access/methods through a verified process |
| Installed remote control tools or suspect device compromise | Terminate the suspicious support session; switch to a trusted device to protect the account; remediate device security before entering further secrets |
| Recovery email channel also shows signs of compromise | Recover and secure the email through its official provider; clearly report email channel risk to the account service |

Clicking a link once does not prove the account is lost. However, one should not guarantee safety simply because the user does not remember what they entered. Guidance should help them describe what they did and find the appropriate next steps.

Changing a password alone may not remove lingering sessions or unauthorized changes. OWASP notes reviewing recovery information, authentication methods, and invalidating sessions along with pending recovery links/codes after successful recovery. [OWASP: Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

In UX design, when a user has only one valid session left, explain the impact before they sign themselves out. Incident-handling features must help the account owner re-establish safe methods and then remove unauthorized access per policy, avoiding turning generic advice into locking oneself out of the account.

When reporting, collect the timestamp, contact channel, actions taken, and a case ID containing no secrets. Do not require pasting raw tokens or screenshots with active codes. If the original message must be collected for investigation, use a secure intake mechanism built for that purpose.

## 9. Guidance must be paired with system-side controls

Users can follow instructions properly and still make mistakes under stress. Phishing resistance in a recovery flow must not rely entirely on them remembering every warning.

OWASP recommends sufficiently random recovery tokens that are securely stored, time-limited, and single-use; request responses should avoid leaking account existence. [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The design pairings below apply defense-in-depth principles to the illustrative service:

| Guidance for users | Supporting design needed |
| --- | --- |
| "Only proceed with the action you requested" | Separate password reset, MFA replacement, and passkey addition purposes; never silently grant extra permissions |
| "You can stop to check" | Provide cancellation actions, pending states, and clear support entry points |
| "Do not send codes via support" | No ticket forms or staff scripts requiring users to provide codes |
| "Report if the change wasn't yours" | Provide a report intake path and handling workflow, not just one-way notifications |
| "Do not approve unfamiliar requests" | Rate-limit requests to prevent attackers from flooding notifications unchecked |
| "Review after recovery" | Provide a place to inspect authentication methods, recovery channels, and manage sessions per access permissions |

A "not me" button in a notification is also an input that can be abused. Design must consider verification and impact scope; do not let any recipient or anyone knowing a case ID permanently lock an account.

A message stating "all sessions have been signed out" must match system behavior. If there are exceptions, delays, or limits, phrase it accurately so users do not mistakenly assume all attacker access has definitely vanished.

## 10. Making guidance usable during an active incident

Someone who lost a device is rarely in a good position to read long documentation. Content must be brief at decision points, with detailed explanations available when they want to see more.

- Use clear wording like "confirmation code", "replace authentication method", and "sign in on a new device".
- Do not rely solely on red color, icons, or hover states to convey warnings.
- Support screen readers and keyboard navigation.
- Display real expiration times clearly; do not create fake countdown timers to pressure users.
- Do not mechanically block pasting codes and force users to transcribe codes from another app.
- Keep terminology consistent across the app, emails, and staff scripts.
- Provide a clear reporting path when the device receiving notifications has been lost.
- Avoid blaming users who gave away codes; prioritize actions that reduce further harm.

If there is a waiting period, clearly explain what the user can do while waiting and where to check case status. An unexplained wait can become an opportunity for an impersonator promising a "quick unlock."

## 11. End-to-end example: losing a phone and receiving a fake support call

Mai loses the phone containing her authenticator app. She independently opens the service app on her computer and starts recovery. A few minutes later, someone calls using her exact name, claiming to be support, and asks her to read the code sent via email to "verify the case."

At that moment, two things can be true at once: Mai has a real recovery request, while the call is fake. Therefore, the guidance "only enter the code if you just requested recovery" is still insufficient.

A clearly designed journey will help Mai:

1. See right next to the code field that the code is only to be entered in the official flow, never read over the phone.
2. End the call without fearing she will lose access to support.
3. Open Help independently to view the case instead of calling back the number provided by the caller.
4. Confirm the current step is only replacing the lost MFA method, not approving a login on an unfamiliar device.
5. Report the call if she already gave the code, so the system can handle the exposed secret and related access.
6. After recovery, review authentication methods, recovery channels, and sessions according to official guidance.

The decisive point does not lie in Mai analyzing every detail of the call. The product provides an easy-to-follow rule, a trusted entry point, and a usable way to stop.

## 12. Preparing before losing access

Anti-phishing guidance should also appear during security setup, while users are still in a position to prepare:

- Save the official entry point and know how to find support from the app.
- Set up backup methods supported by the service; avoid having all methods accessible only from the same device.
- Store backup codes in a way that protects their secrecy and remains accessible if the phone is lost.
- Understand the difference between verification codes, support case IDs, and setup QR codes.
- Know where to inspect sessions, authentication methods, and recovery information.
- Protect the email channel used for recovery with appropriate security options from the provider.

For an account recovery service, good guidance produces actionable behavior in real situations: opening the right channel independently, understanding the permissions being granted, keeping authentication secrets safe, and reporting promptly when suspicious.
