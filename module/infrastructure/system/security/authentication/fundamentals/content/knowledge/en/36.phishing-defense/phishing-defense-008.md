# Phishing response

## 1. What is Phishing Response?

**Phishing response** is the process of detecting, assessing, containing, eradicating, and recovering after a user or organization encounters a spoofing campaign aimed at stealing credentials, hijacking sessions, tricking MFA/OAuth approvals, or installing malware. The goal is to stop the attacker from continuing to use captured access, determine the scope of impact, restore control over accounts, and reduce the likelihood of recurrence.

A phishing incident does not occur only when a user types a password onto a fake page. Attackers can steal session cookies, trick users into approving MFA pushes, request OAuth consent for malicious apps, lure users into installing profiles/certificates, or deliver malicious attachments. Each case requires a different handling approach.

Example: an employee receives a spoofed email from the IT department and opens a login page resembling the company portal. They enter their password and TOTP code. The response team must determine which credentials were exposed, block potentially issued sessions and tokens, check for new factors or OAuth grants, locate similar emails sent to colleagues, and verify whether the endpoint was compromised.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, phishing response connects credentials, MFA, passkeys, federation, tokens, sessions, and account recovery. An effective response must address every affected access path rather than merely changing the password and considering the incident closed.

## 2. Distinguishing Phishing Scenarios

Before selecting containment measures, determine what the user did and what the attacker may have obtained:

| Scenario | Potentially exposed assets | Initial handling direction |
| --- | --- | --- |
| Received or opened email only | Target details; possibly tracking pixels or remote content loads. | Report email, inspect message and campaign; do not assume account compromise. |
| Opened link without entering data | Browser metadata, IP, fingerprint; potential exploit trigger on unpatched devices. | Record URL/timestamp, inspect redirects and endpoint telemetry; evaluate device. |
| Entered username/password | Credentials may be captured and immediately tested. | Change password from trusted device, revoke sessions/tokens, audit logins and factors. |
| Entered OTP or approved push | Attacker may relay the login session in real time. | Revoke newly created sessions/tokens, verify factors, audit logins, require safe step-up. |
| Entered recovery code | One or more backup secrets may be exposed. | Consume/revoke remaining codes, restore factors and sessions per policy. |
| Approved OAuth consent | Third-party app may receive API/data access. | Revoke grants, refresh tokens, and app permissions; audit post-consent API activity. |
| Downloaded or ran a file | Device may be infected with malware or remotely controlled. | Isolate endpoint via EDR workflow, preserve evidence, and investigate persistence. |
| Installed certificate/profile or config | Device may trust malicious CA/proxy or have altered auth settings. | Remove configuration after recording, audit trust store, device, and related credentials. |
| Session cookie/token stolen | Attacker can access without knowing password. | Revoke sessions/tokens, inspect device and theft source; changing password alone is insufficient. |

Never judge incident severity solely by the user's statement "I only clicked the link". Cross-check email gateways, browser/EDR, IdP, proxy, DNS, OAuth audit, and application logs over the relevant timeframe.

## 3. Response Principles

A sound response workflow follows core principles:

1. **Act rapidly commensurate with risk:** block abused access before waiting for lengthy investigations to conclude.
2. **Preserve evidence:** retain original emails, headers, URLs, timestamps, IdP logs, and endpoint telemetry per procedure.
3. **Use trusted communication channels:** verify reporters via directories or known numbers, never via details inside suspicious emails.
4. **Contain all access paths:** credentials, sessions, refresh tokens, OAuth grants, authenticators, and devices may be affected simultaneously.
5. **Minimize collateral impact:** revoke specifically affected accounts, tenants, apps, and devices; document exceptions when disrupting services.
6. **Recover from a trusted environment:** change credentials on verified clean devices via appropriately assured recovery workflows.
7. **Check for persistence:** hunt for new factors, mailbox rules, OAuth apps, forwarding, API keys, or rogue sessions planted by the attacker.
8. **Document decisions:** record who did what, when, under which policy, and with what outcome.

Never ask users to send passwords, OTPs, recovery codes, or tokens to support staff to "verify". IT staff do not need those secrets to handle an incident.

## 4. Who Participates in Response?

Organizations must know who holds decision authority and who executes actions:

| Role | Responsibilities |
| --- | --- |
| User/reporter | Report via official channel, supply timestamps and actions taken, stop interacting with the fake site. |
| Service desk | Intake, verify reporter identity, open incident, and route to the right team; never bypass identity-proofing steps. |
| SOC/security operations | Analyze signals, scope impact, coordinate containment, and track attacker activity. |
| IAM/identity team | Revoke sessions, tokens, grants, credentials, and handle account recovery. |
| Endpoint/IT operations | Inspect or isolate devices, remediate malware, and restore configurations. |
| Email/collaboration admin | Locate, quarantine, or purge phishing copies; inspect mailbox rules and OAuth apps. |
| Incident commander | Classify severity, assign owners, decide escalation, and provide status updates. |
| Legal/privacy/compliance | Assess notification obligations, personal data impact, and evidence preservation requirements where applicable. |

For privileged accounts, service accounts, or critical systems, escalate to authorized owners. Never allow a single support agent to unilaterally delete the last factor or disable production accounts outside approved emergency procedures.

## 5. Report Intake and Triage

Upon receiving a phishing report, create an incident record and gather minimum details:

- Reporter, account, tenant, and verified contact method.
- Timestamps for receiving the email, opening links, entering credentials, approving MFA, or running files.
- URL, domain, sender address, subject, message ID, and original email if available.
- Type of data entered: password, OTP, recovery code, personal data, or nothing.
- Whether push, OAuth consent, extensions/profiles/certificates, or file downloads/executions occurred.
- Device, browser, and network used.
- Subsequent anomalies such as unexpected MFA prompts, strange sent emails, or new login alerts.

If possible, ask users to report emails via a Report Phishing button or attach the original email per internal procedures. Avoid regular forwarding if it strips headers or metadata needed for investigation.

### 5.1. Severity Classification

A reference matrix:

| Level | Indicators | Response |
| --- | --- | --- |
| **Informational** | Suspicious email reported with no interaction. | Analyze sample, locate other recipients, and quarantine campaign. |
| **Suspected exposure** | User opened link or entered data with no anomalous login seen yet. | Rapid triage, check logs, consider reset/revoke based on data entered. |
| **Confirmed account compromise** | Unfamiliar login, anomalous session/token, unintended push approval, or added factor. | Immediate containment, revoke sessions/grants, protect account, and investigate persistence. |
| **Endpoint compromise** | File executed, exploit triggered, or malware/remote-control signs. | Isolate endpoint, run device incident response, and rotate credentials from a clean device. |
| **Widespread campaign** | Many recipients, multiple affected accounts, or privileged/sensitive data involved. | Incident commander coordinates, controlled broad containment, and notification obligation assessment. |

This matrix aids prioritization and does not replace the organization's formal incident classification policy.

## 6. Overall Response Workflow

~~~mermaid
flowchart TD
    A["Receive phishing report or alert"] --> B["Triage: who, when, what happened?"]
    B --> C["Preserve email, URL, logs, and endpoint evidence"]
    C --> D{"Were credentials/sessions/tokens or devices exposed?"}
    D -->|Unclear / link click only| E["Investigate telemetry and campaign scope"]
    D -->|Likely| F["Contain: revoke sessions, tokens, grants, factors per risk"]
    E --> G["Identify other recipients and affected accounts"]
    F --> G
    G --> H["Eradicate emails, apps, rules, malware, or persistence"]
    H --> I["Recover from trusted device/channel"]
    I --> J["Enhanced monitoring and safety confirmation"]
    J --> K["Close incident, archive evidence and lessons learned"]
~~~

Phases may run in parallel. If evidence shows an attacker actively using a privileged account, containment must not wait for complete analysis of every email.

## 7. Containment When Passwords Are Exposed

If a user entered their password on a fake site or password theft is suspected:

1. Verify the reporter via a trusted channel.
2. Inspect IdP and application logs to identify logins, devices, IPs, sessions, and actions after exposure.
3. Change the password from a clean device and official website; never use links in suspicious emails.
4. Revoke active sessions and refresh tokens per policy. If self-contained access tokens lack instant revocation, evaluate TTLs, denylists, or session versions.
5. Inspect MFA enrollments, recovery email/phone, passkeys, security keys, and recovery codes; revoke unfamiliar methods.
6. Audit failed/successful logins across applications sharing the same IdP.
7. If the password was reused on other services, instruct the user to change it on those services via official channels.
8. Monitor new logins and alerts post-recovery.

Changing a password without revoking sessions/tokens can leave the attacker actively using pre-existing sessions. Conversely, revoking sessions without changing an exposed password lets the attacker log right back in.

If the device may be controlled by malware, do not tell the user to change their password on that same device before inspection. New credentials could be stolen immediately.

## 8. Containment When OTP or MFA Push Is Abused

When a user enters an OTP on a fake page or approves an uninitiated push, the attacker may have completed a real sign-in session via relay.

Actions:

- Identify the timestamp and factor used.
- Revoke sessions/tokens created during the relevant timeframe.
- Inspect IdP authentication logs, sources/devices, clients, and target applications.
- Consider temporarily suspending the factor or requiring re-enrollment if the secret/device is at risk of exposure.
- Inspect unusual push prompts, number matching, fatigue patterns, and consecutive approvals.
- Verify no new factors were enrolled by the attacker after gaining access.
- Instruct users to deny uninitiated prompts and report immediately.

Not every OTP incident requires rotating the secret. If a user only entered a single TOTP code on a fake site without exposing the TOTP seed, the secret may still be safe; however, the relayed session must be revoked and whether the attacker accessed enrollment secrets must be evaluated. If the TOTP secret was exposed, revoke the factor and enroll a new secret.

## 9. Containment When Session Cookies or Tokens Are Stolen

Session theft can occur via phishing proxies, malware, XSS, malicious browser extensions, or compromised devices. Attackers can use cookies/tokens without knowing the password.

Steps:

1. Identify affected session IDs, token families, principals, clients, and resource servers if logs permit.
2. Revoke sessions server-side or increment session versions to invalidate old sessions.
3. Revoke associated refresh token families and authorization grants when at risk.
4. For opaque access tokens, invoke the appropriate revocation/introspection mechanism.
5. For self-contained JWT access tokens, assess practical revocation limits: tokens may remain valid until expiry if resource servers verify only signatures and claims. Use short TTLs, denylists, token versions, or introspection where architecture supports.
6. Audit anomalous API requests, data read/exported, profile changes, credential creation, and admin actions.
7. If the source is a compromised endpoint, isolate the device and remediate root cause before issuing fresh sessions.

Never assume clicking "Log out" in a browser invalidates a stolen cookie. Logout is effective only if server-side sessions or related tokens are revoked and resource servers enforce that state.

## 10. Containment for OAuth Consent Phishing

OAuth consent phishing tricks users into granting permissions to a third-party application. Attackers can obtain access tokens or refresh tokens under the approved grant, accessing emails, files, profiles, or other APIs depending on scopes.

Response:

1. Identify application/client ID, publisher, redirect URI, user, tenant, consent timestamp, and granted scopes.
2. Inspect consent grants and token activity in IdP/resource provider audit logs.
3. Revoke the grant or user consent; block the application per policy if needed.
4. Revoke refresh tokens and related app sessions/credentials per platform capabilities.
5. Assess issued access tokens: tokens may remain active until expiry if resource servers lack revocation/introspection support.
6. Hunt for data reads, downloads, sends, or shares occurring after consent.
7. Inspect app registrations, service principals, delegated permissions, and admin-consented application-level permissions.
8. Identify other users who consented to the same application or publisher/client ID.
9. Notify data owners and assess data-handling obligations if unauthorized access occurred.

Removing an app from a user UI list does not necessarily revoke the grant at the IdP. Confirm consent/token status in the identity system and resource services.

## 11. Containment for Downloading or Running Malicious Files

If the user downloaded a file without running it, record filename, hash, download source, and storage location; escalate to endpoint/security teams per procedure. Never open the file to "inspect it".

If the file ran or execution signs exist:

- Isolate the device from the network via EDR/incident tools; avoid abruptly powering off if doing so destroys needed volatile evidence.
- Record hostname, user, timestamp, process tree, file hashes, network connections, and related alerts.
- Preserve disk/memory evidence per digital forensics guidance.
- Determine which credentials, cookies, tokens, SSH keys, certificates, or secrets may have been accessed from the device.
- Revoke or rotate potentially read secrets, performing operations from a clean device.
- Check persistence such as scheduled tasks, startup items, browser extensions, remote access tools, and proxy configurations.
- Reimage or restore the device per approved procedures; never merely delete the detected file.

Never delete files, wipe browser profiles, or run unapproved cleanup tools before responders collect evidence.

## 12. Hunting and Eradicating the Phishing Campaign

Containing a single account is insufficient if the email remains in other users' inboxes.

Email/security teams should:

1. Use message ID, sender, subject, headers, URLs, attachment hashes, and content features to locate copies.
2. Quarantine or purge messages per procedure; avoid mistakenly deleting legitimate mail from spoofed senders.
3. Check aliases, mailing lists, shared mailboxes, and forwarding routes.
4. Block domains/URLs/hashes at email gateways, DNS, secure web gateways, or EDR as appropriate.
5. Inspect similar domains, redirect chains, and related sending infrastructure.
6. Identify users who clicked, entered credentials, consented, or ran attachments.
7. Alert users via a verified internal channel with recognition signs and reporting instructions.

Blocking an IP or domain must not be done blindly if it is shared legitimate provider infrastructure. Use contextual IOCs, expirations, and false-positive review processes.

## 13. Checking for Persistence After Attacker Access

After compromising an account, attackers often try to retain access even after passwords change. Check for:

- Newly enrolled passkeys, security keys, TOTP factors, or devices.
- Altered recovery email, phone number, and recovery codes.
- Unfamiliar OAuth consents, enterprise applications, service principals, or delegated permissions.
- Mailbox forwarding, inbox rules, delegates, shared mailbox permissions, and app passwords.
- New API keys, personal access tokens, certificates, or client secrets.
- Unrecognized sessions, refresh tokens, and trusted devices.
- Changes to roles, group memberships, conditional access, or security policies.
- Changes to contact details, notification methods, and recovery channels.
- Automation rules, scheduled tasks, browser extensions, or remote access tools on endpoints.

Search a time window starting before the click/credential exposure. The attacker may have accessed the account before the user realized the email was fake.

## 14. Secure Account Recovery

Recover only after addressing root causes and identifying how the attacker may have accessed the account:

1. Verify the user via a trusted channel; if all factors are lost, use approved account recovery/identity proofing.
2. Use a clean device or one confirmed safe.
3. Change passwords if exposed, weak, or reused; never reuse old secrets.
4. Re-enroll passkeys/security keys/TOTP if factors or devices are at risk of exposure.
5. Issue a fresh set of recovery codes and revoke old ones if potentially accessed.
6. Remove unrecognized factors, OAuth grants, sessions, API keys, and credentials.
7. Restore recovery email/phone and verify changes via an independent channel.
8. Apply step-up or waiting periods for sensitive changes if policy requires.
9. Notify users of completed changes and how to report signs of recurrence.
10. Enable heightened monitoring for a period defined by incident policy.

Never automatically unlock an account solely because a new password was set. Account status, factors, sessions, grants, and endpoints must be verified independently.

## 15. Evidence Preservation and Investigation

Evidence must suffice to reconstruct the timeline and determine scope:

| Source | Evidence to retain |
| --- | --- |
| Email gateway | Original email, full headers, message ID, sender, recipient, URLs, and attachment metadata. |
| Browser/proxy/DNS | URLs, redirect chains, access timestamps, domain lookups, and request metadata per policy. |
| Identity provider | Login successes/failures, MFA events, devices, sessions, token issuance, and factor enrollments. |
| OAuth platform | Consent grants, client IDs, scopes, app publishers, token activity, and admin consents. |
| Endpoint/EDR | Process trees, file hashes, network connections, alerts, device timelines, and containment actions. |
| Application/API | Requests, resource accesses, data exports, role changes, and administrative actions. |
| Incident system | Handlers, timestamps, decisions, approvals, action outcomes, and correlation IDs. |

Preserve exact timestamps and timezones; record collection source, collector, and preservation method. Restrict access to evidence and comply with retention/privacy policies. Never put plaintext passwords, OTPs, recovery codes, session cookies, or tokens into incident tickets.

Do not rely solely on screenshots of the phishing site. Email headers, DNS/proxy logs, and IdP events usually pinpoint paths and timing far more accurately.

## 16. Communicating with Users and the Organization

Notifications must be clear and blameless toward users:

- State what occurred at the verified level of certainty.
- Specify immediate actions users must take and official support channels.
- Never request credentials, OTPs, recovery codes, or tokens.
- Instruct users to deny MFA prompts they did not initiate.
- Explain how to report unusual logins, sent emails, or account changes.
- For broad campaigns, share recognition indicators and verified impact scope.

Never send password reset or recovery notices via the suspicious address/URL itself. Use internal portals, phone numbers, or pre-published channels.

## 17. Example: Employee Enters Password and TOTP on a Fake Page

An employee receives a spoofed email warning of session expiration. They open the link and enter their password and TOTP code. Minutes later, they receive a sign-in notification from an unfamiliar device.

**Response:**

1. Service desk verifies the employee via the directory and creates an incident.
2. SOC collects the original email, URL, data-entry timestamp, and login notification.
3. IAM inspects IdP logs, identifies the session created from the unfamiliar source, and revokes related sessions/refresh tokens.
4. Employee uses a clean device to access the official portal, change their password, and verify factors.
5. IAM inspects new enrollments, recovery contacts, and other sessions; revokes unrecognized items.
6. SOC hunts for emails with the same message ID/URL, quarantines copies, and identifies other interacting recipients.
7. Email/security team audits mailbox activity and OAuth grants for persistence.
8. Endpoint team inspects browser/EDR if signs of file downloads or extensions exist.
9. Employee re-enrolls factors if secrets or devices were exposed, then receives fresh recovery codes.
10. Response team monitors logins, tokens, and API activity; closes the incident only once containment and recovery are confirmed.

**Key point:** TOTP can be relayed in real time. Changing a password without revoking the attacker-created session can leave them with ongoing access.

## 18. Common Response Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only changing the password | Issued sessions/tokens may remain active. | Revoke sessions/refresh tokens and address access tokens per architecture. |
| Only deleting phishing email from reporter's inbox | Remaining copies keep deceiving other users. | Hunt by IOCs tenant-wide and quarantine the campaign. |
| Treating every click as account compromise | Causes disruption and erodes trust in process. | Triage by actions taken, evidence, and risk. |
| Ignoring OAuth consent | Third-party apps retain API/data access. | Revoke grants/tokens and inspect apps/service principals. |
| Not checking new factors | Attacker keeps access after password changes. | Audit enrollments, recovery methods, and authenticators. |
| Not checking mailbox rules/forwarding | Attacker continues reading or forwarding email. | Inspect persistence and mailbox permissions. |
| Using suspected infected device to change password | New credentials may be stolen immediately. | Recover from a verified clean device. |
| Not preserving original emails/logs | Loses ability to reconstruct timeline and scope. | Collect evidence per workflow prior to cleanup. |
| Sending OTPs/recovery codes to IT | Creates extra secret exposure and invites social engineering. | Staff never need to know user secrets. |
| Broad revocation without impact assessment | Can disrupt critical systems and workloads. | Scope by principal/resource with incident approval and recovery plans. |
| Closing incident once user can log in again | Persistence or accessed data remains uninvestigated. | Audit grants, sessions, factors, mailboxes, endpoints, and API activity. |
| Skipping post-recovery monitoring | Attacker may re-login or re-enroll. | Maintain heightened monitoring and confirm safe state. |

## 19. Phishing Response Checklist

When handling a phishing report, verify:

1. Was the reporter verified via a trusted communication channel?
2. Did the user receive the email, open the link, enter password/OTP/recovery code, approve push/OAuth, or run a file?
3. Were the original email, headers, URL, message ID, attachment metadata, and timestamps preserved?
4. Are there unfamiliar logins, new sessions/tokens, MFA events, or unrecognized factor enrollments?
5. Have affected sessions, refresh tokens, OAuth grants, and credentials been revoked per policy?
6. How long do self-contained access tokens remain valid, and do resource servers support revocation/introspection?
7. Were recovery email/phone, recovery codes, passkeys, TOTP, or security keys modified?
8. Are there unfamiliar mailbox rules, forwarding, delegates, OAuth apps, API keys, or service principals?
9. Did the device download/run files, install extensions/profiles/certificates, or trigger EDR alerts?
10. Have phishing copies been hunted and quarantined organization-wide?
11. Were new passwords/factors created from a trusted device and channel?
12. Were account status, sessions, grants, and authorizations re-verified post-recovery?
13. Is evidence stored with proper access controls, provenance, and retention?
14. Have affected users and system owners been notified via official channels?
15. Are heightened monitoring, assigned ownership, and clear incident closure criteria in place?

**Conclusion:** Phishing response must begin by determining how deeply the user interacted, then containing potentially affected credentials, sessions, tokens, OAuth grants, authenticators, and devices. Changing the password is only one part of containment; issued sessions/permissions must be revoked, persistence hunted, evidence preserved, and recovery performed from trusted devices. Close the incident only after scoping impact, verifying all abused access paths are remediated, and establishing post-recovery monitoring.
