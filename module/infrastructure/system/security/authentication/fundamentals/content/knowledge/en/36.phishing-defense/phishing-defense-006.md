# User awareness

> **Chapter:** Phishing defense  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Help users recognize, verify, and report attempts to steal credentials or hijack sessions; build habits of verifying sensitive requests via trusted channels and coordinating with the organization's technical controls.

## 1. What is User Awareness?

**User awareness** is the ability to recognize situations that may be phishing or social engineering, know how to verify before acting, and report promptly when suspicious indicators arise. In authentication security, the goal is to help users protect their passwords, passkeys, MFA codes, recovery codes, sessions, and access rights.

Phishing is the act of impersonating a trusted person, organization, or service to cause victims to disclose information, approve a request, or perform an action benefiting an attacker. It can appear via email, SMS, phone calls, social media, QR codes, fake websites, malicious OAuth apps, or requests from an impersonated colleague.

For example, an employee receives an email resembling a notice from IT asking them to sign in again to avoid account lockout. The link in the email leads to a page with the company portal's logo and UI. The user enters their password and MFA code, and the attacker uses those details to sign into the real system. If the user knows to open the company portal via a saved bookmark or known address instead of following an unexpected link, this risk drops substantially.

User awareness is one defense layer within the system. It cannot replace phishing-resistant passkeys, MFA, domain/origin checks, session protection, email filtering, transaction verification, and incident response processes. Even a careful person can be deceived by sophisticated content or time pressure; organizations must design systems so human mistakes do not immediately result in account takeover.

### Learning Outcomes

After this lesson, learners can:

- Recognize common signs of modern phishing and social engineering.
- Verify login requests, credential changes, MFA prompts, and payments through independent channels.
- Understand why one must never share OTPs, recovery codes, or approve uninitiated MFA prompts.
- Use password managers and passkeys properly to reduce phishing risk.
- Report suspicious emails, SMS messages, phone calls, QR codes, and OAuth consents.
- Take immediate first steps if they have clicked a link, entered credentials, or approved by mistake.
- Build an awareness program with hands-on practice, metrics, and user support.

## 2. What Does Phishing Target?

Attackers typically pursue one of the following outcomes:

- **Credential theft:** stealing passwords, OTPs, recovery codes, or private keys.
- **Session theft:** stealing cookies or tokens to use an already signed-in session.
- **MFA abuse:** tricking users into approving pushes, entering codes, or enrolling new factors.
- **Account recovery abuse:** hijacking recovery email/phone or deceiving support staff into resetting credentials.
- **OAuth consent abuse:** causing users to grant permissions to malicious apps.
- **Payment or data fraud:** tricking victims into wiring funds, changing payout accounts, or downloading data.
- **Malware delivery:** luring victims to open files, install apps, or execute malicious code.

Not every phishing attempt asks users to enter a password. A phone call may ask to install remote support software; a QR code may lead to a fake login page; an OAuth prompt may request permission to read emails or access files. Therefore, awareness must cover actions and granted permissions, not just email text.

## 3. Common Phishing Forms

| Form | Approach | Signs to inspect |
|---|---|---|
| **Email phishing** | Impersonates IT, banks, delivery services, or colleagues | Sender domain, links, attachments, unusual requests |
| **Spear phishing** | Personalized to the victim's role, project, or relationships | Accurate details paired with requests to bypass process |
| **Business email compromise (BEC)** | Impersonates executives/partners to request money or data transfers | Changed payout accounts, secrecy demands, bypassing approvals |
| **Smishing** | Deception via SMS or messaging apps | Shortened links, fake delivery/account alerts, code requests |
| **Vishing** | Phone calls impersonating IT, banks, or authorities | High pressure, requests to read OTPs, install tools, or share screens |
| **QR phishing (quishing)** | Uses QR codes on emails, posters, invoices, or documents | Destination domain hidden beforehand, unexpected login pages |
| **OAuth consent phishing** | Tricks users into granting app permissions | Mismatched publisher name, domain, permissions, and purpose |
| **MFA fatigue** | Floods push requests until user taps Approve | Uninitiated or repeatedly appearing prompts |
| **Clone phishing** | Copies a real message and replaces links/attachments | Familiar content with altered targets or files |
| **Fake support** | Impersonates support staff via chat/call/pop-up | Requests for remote access, passwords, codes, or recovery codes |

### Phishing Can Use Real Information

Attackers may know manager names, project names, vendors, or partial work schedules from social media, company websites, or leaked data. An email referencing an actual meeting does not prove the sender is a colleague. Always verify sensitive requests through a known channel independent of the received message.

## 4. Recognizing Suspicious Signs

No single sign proves phishing with certainty. Combine context, sender, content, destination, and requested action.

### Sender and Channel Signs

- A domain closely resembling the real domain with extra, missing, or substituted characters.
- A display name matching a colleague paired with an inappropriate sending address.
- A reply-to address differing from the sender without clear reason.
- Unexpected messages from new phone numbers or social media accounts.
- Phone calls asking to verify identity by reading a one-time code.
- A familiar contact suddenly requesting a money transfer or sensitive data.

### Content and Pressure Signs

- Threats of account lockout, fines, or loss of access unless acting immediately.
- Demands for secrecy, not calling back managers, or bypassing procedures.
- Unexpected promises of rewards, refunds, or benefits.
- Generic excuses demanding passwords, OTPs, or recovery codes.
- Unusual phrasing, wrong signatures, or mismatched details.
- Requests outside business hours or in urgent situations without confirmation.

Spelling errors can be a clue, yet flawlessly written emails can still be phishing. AI-generated content can have perfect grammar, mimic a colleague's tone, and personalize heavily. Never judge trustworthiness by writing quality alone.

### Link and Login Page Signs

- Domain does not match the official domain.
- Shortened links or redirects across multiple unclear websites.
- Page requests re-authentication even though the user did not initiate a login flow.
- Page demands password, OTP, and recovery code together in an unusual form.
- Browser displays certificate or insecure connection warnings.
- URL contains lookalike characters, misleading subdomains, or hard-to-distinguish internationalized domain names.

The padlock/HTTPS icon only indicates an encrypted connection to the currently open domain; it does not prove that domain belongs to the real organization. A phishing page can also use valid HTTPS.

## 5. Verifying Login Requests and URLs

When receiving a notice asking to sign in, start the flow yourself from the official app or address published by the organization.

### Verification Habits

1. Do not open login links from unexpected messages unless necessary.
2. Open saved bookmarks, installed apps, or type the known official address yourself.
3. Inspect the exact hostname before entering credentials.
4. Pay attention to the real domain at the end of the hostname; a brand name inside a subdomain does not make that domain an official website.
5. When in doubt, ask IT/security via previously saved directories or internal channels.
6. Do not proceed if the browser shows certificate warnings or unexpected redirects.

For example, if the official domain is `login.example.com`, then `login.example.com.attacker.test` belongs to `attacker.test`, not `example.com`. Similarly, `example-login.test` is not an official domain simply because it contains the word `example`.

### On Mobile Phones

Small screens can truncate hostnames and make them hard to inspect. Never rely on logos, colors, or displayed app names. Open apps installed from official stores or navigate to websites via trusted bookmarks.

### Never Rely Solely on Links from Ads or Search Results

Search results, advertisements, posts, and QR codes can lead to counterfeit websites. For sensitive actions, use addresses provided by the organization through previously verified channels.

## 6. Protecting Passwords with a Password Manager

Password managers help generate and store long, unique passwords for each service. They also assist with domain verification: many password managers autofill only when the domain matches stored records.

### Habits to Adopt

- Use a unique password for every service.
- Generate long, random passwords with a password manager.
- Protect the password manager with a strong master password and MFA/passkey if supported.
- Install extensions/apps only from official sources.
- Inspect the domain whenever the password manager refuses to autofill.
- Never copy passwords into chat, email, tickets, or shared documents.
- Never share vaults or master passwords.
- Maintain a protected recovery option for the password manager.

### Autofill Is a Signal, Not a Verdict

If a password manager does not autofill, the domain may not match, the login page may have changed, or the app may use different input fields. Never blindly paste a password into a suspicious page just to finish a task. Check the domain and open the service from an official bookmark.

Password managers do not protect against every scam. Attackers can trick users into saving a new entry, installing malicious extensions, or stealing sessions post-login. Devices, browsers, and sessions still need protection.

## 7. Passkeys and Phishing-Resistant Authentication

Passkeys rely on public-key cryptography and WebAuthn/FIDO. In web flows, the authenticator generates a signature bound to the challenge and RP ID/origin context. A fake site on another domain cannot simply use a passkey registered for the real domain the way it can harvest typed passwords.

### What Users Should Remember

- Prefer passkeys or security keys for accounts that support them.
- Create passkeys only while on the official website/app.
- Check the service name and context before confirming on the authenticator.
- Never approve registering a passkey or security key you did not initiate.
- Store backup methods and recovery codes securely per guidance.
- Report immediately upon receiving notice of a new credential you did not register.

### Which Risks Do Passkeys Reduce?

Passkeys prevent typing passwords into fake websites because authentication binds to the RP ID/origin. They also reduce credential stuffing risk because no shared password exists across services.

Passkeys do not prevent all attacks. Attackers can still trick users into granting OAuth permissions, compromise devices, hijack post-login sessions, abuse recovery flows, or deceive users into confirming another operation. Awareness must still cover permissions, sessions, and sensitive actions.

## 8. MFA Fatigue and Unexpected Approval Prompts

In MFA fatigue, an attacker already has the password or a way to trigger login and sends repeated push requests. The user may tap Approve just to make the alerts stop.

### When Receiving an Uninitiated Push

1. Select Deny/Reject.
2. Never accept just because prompts repeat or someone calls asking you to.
3. Report to IT/security via official channels.
4. If possible, change your password from a clean device and revoke sessions per guidance.
5. Inspect newly added MFA/passkey methods.

Never read OTPs or recovery codes to any caller claiming to be IT, a bank, or security. Legitimate support staff never require users to send secret codes to prove identity.

### Number Matching and Context

Some MFA systems display a number to enter or location/app details for users to cross-check. Verify the prompt matches the action you just initiated. Number matching reduces accidental taps, yet you should still never approve if you did not start a sign-in.

## 9. Phishing via OAuth Consent

OAuth consent phishing tricks users into granting permissions to third-party applications. The app may request to read emails, view files, access calendars, or retain persistent access.

Before selecting Accept/Allow:

- Check the application name and publisher.
- Check the domain of the consent page.
- Read the list of permissions/scopes.
- Ask why the application needs each permission.
- Do not grant broad permissions merely to view one document or join a meeting.
- If you do not recognize the app or publisher, cancel and ask IT/security.

### If Permissions Were Granted by Mistake

Do not just change your password and assume all access is gone. Report it, ask the organization to review the consent/grant, revoke the suspicious app's permissions, audit activity logs, and revoke related sessions/tokens according to platform capabilities.

## 10. QR Phishing, Attachments, and Malware

### QR Codes

QR codes conceal destination addresses until decoded by a camera or app. Do not scan unexpected QR codes in emails, invoices, posters, or unknown documents. If scanned:

- Inspect the hostname before opening.
- Do not enter credentials if the domain is unverified.
- Do not install profiles, apps, or certificates merely because a page asks.
- Do not grant camera, accessibility, or device management permissions without clear justification.

### Files and Documents

- Do not enable macros or active content merely because a document asks.
- Do not run scripts/commands sent via email or chat.
- Do not install remote support software per instructions from an unverified caller.
- Report suspicious files using the organization's tool; do not forward them broadly to colleagues.

If the organization provides a sandbox or phishing report button, use that workflow. Users do not need to open files themselves to check if they are malicious.

## 11. Deepfakes and AI-Enabled Impersonation

Attackers can use synthesized voices, fake videos, profile pictures, and public data to impersonate executives, IT staff, vendors, or relatives. A call with familiar video or voice is not sufficient proof to approve transactions or change credentials.

### Verify Sensitive Requests via an Independent Channel

- Call back using a number stored in the internal directory, never a number just supplied by the caller.
- Use dual approval workflows for wire transfers or payout detail changes.
- Confirm bank account changes with vendors through pre-known channels.
- Require tickets or approvals in official systems.
- Use internal verification phrases/codewords if established and securely managed by the organization.

Never rely on easily searchable personal details such as birthdates, pet names, or schools to verify a caller.

## 12. Golden Rules for Sensitive Requests

Before entering credentials, approving MFA, granting permissions, or transferring money, ask yourself:

1. **Did I initiate this action?** If not, stop and reject the prompt.
2. **Am I certain this channel is official?** If not, open your saved channel directly.
3. **Are the request and scope appropriate for the purpose?** Viewing one document does not require reading the entire mailbox.
4. **Is there pressure or a demand for secrecy?** Pressure is a reason to verify further.
5. **Are any changes irreversible?** Money transfers, admin grants, and recovery changes require independent verification.

~~~mermaid
flowchart TD
    A["Receive login / permission / transfer request"] --> B{"Did I initiate this?"}
    B -->|"No"| C["Deny / stop action"]
    C --> D["Report via official channel"]
    B -->|"Yes"| E{"Are channel and domain verified?"}
    E -->|"No"| F["Open app or call saved number directly"]
    F --> G{"Independent verification succeeded?"}
    E -->|"Yes"| H["Inspect scope and action"]
    G -->|"No"| D
    G -->|"Yes"| H
    H --> I{"Are permissions/action appropriate?"}
    I -->|"No"| D
    I -->|"Yes"| J["Proceed per standard workflow"]
~~~

## 13. If You Already Clicked a Link or Entered Information

Never delay reporting out of fear of blame. Rapid response often lets the organization revoke sessions and limit damage.

### Clicked Link Only, No Data Entered

- Close the page if anything looks unusual.
- Do not download or run anything from the page.
- Report the message and URL per procedure.
- If a file was downloaded or an app installed, inform IT/security explicitly.

### Entered Password

- Report immediately via official IT/security channels.
- From a clean device and official website, change the affected password; never reuse that password on other services.
- Request revocation of sessions, refresh tokens, and suspicious sessions.
- Inspect newly added MFA/passkey/recovery methods.
- If the same password was used elsewhere, change those passwords too.

### Entered OTP or Approved MFA

- Report immediately and specify whether a code was entered or a push was approved.
- Ask security to inspect sign-ins, sessions, and credential changes.
- Revoke suspicious sessions/tokens and reset authentication factors if policy requires.
- Do not wait until seeing unauthorized transactions to report.

### Granted OAuth Permissions

- Report the application and the granted permissions.
- Ask administrators to inspect and revoke suspicious consents/grants.
- Review activity logs, mailbox rules, forwarding, and connected apps where applicable.
- Changing your password does not automatically revoke all OAuth grants.

### Transferred Money or Sent Data

- Contact finance/the bank immediately via official saved numbers to request blocking or recalling the transaction if still possible.
- Report to security/legal/privacy per organizational policy.
- Record timestamps, recipients, channels, and sent content; preserve all evidence.

### Device May Be Infected with Malware

Stop using that device for sensitive logins and contact IT/security for isolation/inspection guidance. Never install cleanup tools from links supplied by strangers. Use another trusted device for credential changes per organizational guidance.

## 14. Reporting Phishing Properly

A helpful report enables security teams to block domains, senders, attachments, or campaigns before more people are affected.

Provide:

- The original message via the Report Phishing button or designated workflow.
- Time received and delivery channel.
- Displayed link or domain if safely copyable.
- Whether attachments were opened/downloaded.
- Whether passwords, OTPs, recovery codes, or permissions were submitted.
- Whether MFA was approved, apps installed, or money transferred.
- Affected devices and accounts as needed.

Do not forward phishing emails as regular emails if doing so strips headers or triggers links/files. Use the official reporting tool to preserve evidence. Do not publicly post screenshots containing emails, phone numbers, tokens, or personal data.

### Early Reporting Without Fear of Punishment

Organizations should encourage good-faith reporting, even when users already clicked a link or entered credentials. If users fear blame, they may hide incidents and delay containment. A culture of early reporting is a practical security control.

## 15. Building a User Awareness Program

A one-off course or annual reminder email is not enough to sustain habits. Programs should combine short content, practice, event-driven nudges, and accessible support.

### Program Components

- **Onboarding:** teach official domains, MFA, passkeys, password managers, and reporting channels.
- **Microlearning:** short lessons on specific scenarios such as QR phishing or MFA fatigue.
- **Scenario practice:** simulate emails, phone calls, OAuth consent, and payment requests.
- **Just-in-time guidance:** reminders right inside sensitive flows such as adding recovery methods or granting app permissions.
- **Reporting practice:** let users practice using the report button and see post-report feedback.
- **Role-based training:** tailored content for finance, HR, IT/helpdesk, executives, and administrators.
- **Incident feedback:** share lessons after incidents without exposing victim identities.

### Responsible Phishing Simulations

Simulations help evaluate recognition, yet must never be used to shame or punish those fooled. Ensure:

- Organizational approval and appropriate notice.
- Never collect real passwords or real OTPs.
- Never stage scenarios causing panic or disrupting critical work.
- Provide explanations immediately after the simulation.
- Allow users to ask questions and receive support.
- Use aggregated results to improve controls and training.

### Role-Based Design

| Group | Scenarios to practice |
|---|---|
| General staff | Fake login links, QR codes, unexpected MFA pushes |
| Finance/procurement | Bank account changes, fake invoices, urgent wire requests |
| HR | Candidate resumes, payroll, employee data, and manager impersonation |
| IT/helpdesk | MFA resets, adding passkeys, remote support, and caller verification |
| Administrators | OAuth consent, admin privileges, session/token theft, and recovery abuse |
| Executives | BEC, deepfake voice/video, secrecy demands, or bypassing approvals |

## 16. Measuring Effectiveness

Do not measure awareness solely by how many users clicked a simulated email. A strong program measures reporting capability, response speed, and incident impact.

| Metric | What to understand |
|---|---|
| Report rate | Percentage of users reporting simulated/real messages |
| Click rate | Link-open rate; just one signal, not complete awareness |
| Credential submission rate | Rate of entering data on simulated pages; never collect real passwords |
| Time to report | Duration from receipt to report |
| Repeat behavior | Trends over time after training and support |
| MFA prompt rejection/reporting | Whether users deny and report uninitiated prompts |
| OAuth consent review | Whether users inspect publishers/permissions |
| Incident containment time | Time from report to session/credential revocation |
| Near-miss reporting | Number of suspicious events reported before causing harm |

### Careful Interpretation

- A falling click rate does not mean the organization is safe if attackers shift to vishing or OAuth consent.
- A rising report rate can indicate stronger awareness and reporting trust, not more careless users.
- Comparisons across groups must account for job function, exposure, and simulation design.
- Never publish individual rankings or judge competence from a single misclick.
- Combine awareness metrics with technical telemetry such as blocked domains, MFA abuse, session theft, and revocation speed.

## 17. Organizational Responsibilities

Anti-phishing responsibility cannot be shifted entirely onto users. Organizations must reduce attacker success opportunities:

- Prioritize passkeys/WebAuthn or phishing-resistant methods for critical accounts.
- Protect domains, email authentication, and notification systems.
- Filter URLs/files, sandbox attachments, and block malicious domains.
- Use conditional access, rate limits, risk-based authentication, and session protection.
- Restrict OAuth permissions and require admin consent for risky applications.
- Maintain independent verification processes for payments and payout detail changes.
- Protect helpdesk from social engineering through MFA reset/recovery procedures.
- Provide clear, easy-to-use report buttons and responsive handling teams.
- Revoke sessions/tokens/credentials rapidly upon detecting compromise.
- Foster a blameless environment so users report early.

### Designing Systems to Reduce the Impact of Mistakes

Even if a user enters a password on a fake page, phishing-resistant passkeys, phishing-resistant MFA, login limits, anomaly detection, and session binding can prevent attacker takeover. For transactions, dual approval and independent-channel verification contain damage if an account is compromised.

Awareness works best when processes and technology support safe behavior rather than creating pressure that forces users to skip checks.

## 18. Practical Scenario: Urgent Request from the "Director"

**Context:** A finance employee receives a video call from someone looking and sounding like the company director. The caller demands a large wire transfer within 20 minutes, claiming the transaction is confidential and skips normal approval procedures. After the call, an email containing recipient bank details arrives.

### How to Handle

1. Do not transfer funds based solely on the call or email.
2. Use the phone number saved in the corporate directory or an internal channel to verify independently.
3. Follow dual-approval workflows and verify bank account changes.
4. Report the call/email to security and finance via official channels.
5. Preserve the email, call timestamp, and transaction details for investigation.

### Why?

Voice and video can be spoofed. Time pressure, demands for secrecy, and bypassing approvals are classic social engineering signs. An independent verification channel makes it hard for the attacker to control both streams simultaneously.

## 19. Exercises and Practical Drills

| Scenario | Expected correct action |
|---|---|
| Email asks to sign in immediately to avoid account lockout | Open official portal yourself; ignore unexpected links |
| URL has brand name in subdomain of unfamiliar domain | Check real hostname; do not enter credentials |
| HTTPS page with company-like logo | Do not treat HTTPS/logo as proof of real domain |
| Delivery SMS asks for a small fee via link | Check via the carrier's official app/website |
| IT phone call asks to read an OTP | Refuse; contact IT via known directory |
| MFA push appears when not signing in | Deny and report |
| QR code on poster leads to sign-in | Verify domain first; open official service yourself |
| OAuth app requests reading entire mailbox | Cancel if unnecessary; ask IT/security |
| Manager requests confidential money transfer | Verify independently and follow approvals |
| Password manager fails to autofill | Stop and inspect domain |
| Entered password on fake page | Report, change from clean device, and request session revocation |
| Granted OAuth permissions by mistake | Report and request inspecting/revoking grant |
| Sent recovery code to caller | Report immediately, revoke/reissue recovery material and related sessions |
| Attachment asks to enable macros | Do not enable; report per procedure |
| User fears punishment for clicking a link | Encourage immediate reporting, support containment |

### Group Exercises

1. Inspect a simulated message and identify the signs to check.
2. Determine a link's real domain without opening the page or entering data.
3. Choose an independent channel to verify a request.
4. Draft a phishing report including timestamp, channel, and actions taken.
5. Propose containment steps if credentials or sessions were exposed.

## 20. User Awareness Checklist

- [ ] Users know the organization's official domains and applications.
- [ ] Users open services via bookmarks/apps rather than trusting unexpected links.
- [ ] Users understand HTTPS does not prove a website is legitimate.
- [ ] Unique passwords are created/stored using a password manager.
- [ ] Passkeys/security keys are prioritized for supported accounts.
- [ ] Users never share OTPs, recovery codes, or passwords with any caller.
- [ ] Uninitiated MFA pushes are always denied and reported.
- [ ] Users inspect publishers and permissions before OAuth consent.
- [ ] QR codes, attachments, and app-install requests are verified for source.
- [ ] Money transfer/payout detail change requests are verified independently.
- [ ] An easy-to-find phishing reporting channel exists with clear feedback.
- [ ] Users know what to do if they clicked a link, entered credentials, or granted permissions.
- [ ] Awareness programs include practical scenarios and role-based content.
- [ ] Phishing simulations never collect real secrets and never shame users.
- [ ] Report rate, time to report, containment, and trends over time are measured.
- [ ] The organization provides technical controls, helpdesk safeguards, and incident workflows supporting users.

## Key Takeaways

Phishing exploits trust, pressure, and habits to capture credentials, hijack sessions, abuse MFA, or trick users into granting permissions. Always initiate logins from official channels, inspect domains and permissions, never share OTPs/recovery codes, reject unexpected MFA prompts, and verify sensitive requests through independent channels.

If deceived, report immediately and state clearly what data or actions occurred so the organization can revoke sessions, credentials, and related permissions. User awareness must pair with phishing-resistant passkeys, session protection, approval workflows, and a blameless culture; the goal is reducing attacker success rates and minimizing damage when mistakes happen.
