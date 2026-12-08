# Malicious browser extension incident

A malicious extension incident occurs when a browser extension performs actions beyond the purpose approved by the user or organization, such as scraping page content, stealing login credentials, reading cookies, tracking browsing activity, injecting code into websites, or exfiltrating data to unauthorized servers. An extension may be malicious from the outset, have its publishing pipeline hijacked, or receive an update containing injected malware.

Extensions execute inside the browser environment yet can be granted broader privileges than ordinary web page JavaScript. Depending on permissions, host access, and browser-supported APIs, an extension can read or modify the DOM across multiple websites, observe tabs, send requests, access storage, or interact with privileged browser components. If a malicious extension operates inside a signed-in profile, affected data can include application content, login sessions, tokens, account details, and enterprise data.

Response must identify the extension and its impact scope, halt ongoing activity, preserve evidence, handle potentially exposed sessions and credentials, and restore the browser to a trusted state. Uninstalling an extension does not automatically revoke cookies, tokens, or OAuth grants the extension may have previously captured.

## Scope and indicators

An extension can appear in several forms:

- Installed from an official store yet behaving inconsistently with its description.
- A legitimate extension whose developer account or release pipeline was compromised, subsequently pushing a malicious update.
- Modified post-installation due to compromise of the endpoint or extension directory.
- Installed outside official stores, in developer/unpacked mode, or via enterprise management policies.
- A legitimate extension whose dependency, library, or backend service was compromised and began exfiltrating data elsewhere.

Safety cannot be inferred from name, icon, install count, or presence in an official store alone. Cross-reference ID, version, installation source, permissions, package contents, and network behavior.

Notable indicators include:

| Signal group | Example | What to verify |
|---|---|---|
| Unusual installation | A new extension appears, the user does not recall installing it, or it reinstalls after removal | ID, install source, timestamp, browser policy, and profile sync status |
| Permission changes | An update requests new permissions to read all websites, cookies, history, or tabs | Compare manifest and permissions between prior/current versions |
| Page behavior | Altered content, injected forms, unexpected redirects, or strange popups | Content scripts, script injection, DOM mutations, and affected routes |
| Network behavior | Requests to new domains, exfiltrating page data, or unusual background traffic | Endpoints, timestamps, sanitized payloads, and initiating process |
| Account activity | Unfamiliar logins, new sessions, unexplained tokens, or OAuth grants | Audit logs of identity providers and connected services |
| Browser operation | Browser slowdown, unexpected tabs opening, extension re-enabling after disable | Force-install policies, browser sync, native messaging hosts, and bundled software |

An isolated signal may have a legitimate cause. For example, a password manager extension needs permissions to interact with login forms; an internal support tool may require host access for a corporate portal. Investigation must verify permissions against approved functionality and runtime evidence.

## Severity assessment

Initial classification relies on access capabilities, potentially exfiltrated data, user count, and evidence of malicious activity.

| Level | Reference scenario | Response direction |
|---|---|---|
| Low | Unfamiliar extension with no sensitive permissions or confirmed anomalous behavior | Verify source, permissions, and owner; restrict new installs while evaluating |
| Medium | Extension with broad host access, unexplained permission changes, or telemetry sent to unapproved endpoints | Isolate extension on affected devices, collect evidence, and audit users sharing the extension |
| High | Evidence of reading sensitive page data, stealing cookies/tokens, injecting scripts, or exfiltrating data | Disable widely, revoke sessions/tokens, investigate affected endpoints and accounts |
| Critical | Extension capable of controlling multiple profiles/orgs, stealing admin credentials, or showing signs of deeper endpoint intrusion | Trigger org-level incident response, isolate devices, and coordinate identity, endpoint, network, and legal/privacy teams per policy |

Severity may shift as new evidence emerges. An extension installed on only one machine can still cause severe impact if that user holds administrative privileges, accesses financial systems, or controls production environments.

## Overall response workflow

~~~mermaid
flowchart TD
    A[Detect signal] --> B[Triage and identify extension]
    B --> C[Preserve minimal required evidence]
    C --> D[Isolate extension and device]
    D --> E[Assess affected data, sessions, and accounts]
    E --> F[Revoke permissions and remove persistence]
    F --> G[Restore clean browser/profile]
    G --> H[Monitor and close incident]
    H --> I[Extract lessons and update controls]
~~~

Ordering can be adjusted based on threat severity. If an extension is actively stealing data in real time, prioritize halting activity and revoking at-risk sessions immediately. When circumstances allow, rapidly capture identifying details and volatile evidence before disabling or removing the extension. Do not delay containment solely to assemble a complete forensic dossier.

## Step 1: Identify affected extensions and devices

Record the following for each browser profile:

- User, device, operating system, and browser name.
- Browser version, active profile, and detection timestamp.
- Extension name, extension ID, version, and enabled/disabled status.
- Installation source: web store, developer/unpacked, management policy, or other source.
- Granted API permissions, host permissions, optional permissions, and list of accessible websites.
- Installation time, latest update time, and permission changes shown to the user.
- Extension path or installation package if evidence preservation is needed.
- Observed suspicious domains, IPs, requests, or behaviors.

On Chromium-based browsers, the extension management page typically shows the extension ID and permissions. Open the corresponding management page, such as `chrome://extensions` on Chrome or `edge://extensions` on Edge. For Safari, use the Extensions section in Safari or OS settings. Menu names and detail levels vary by version.

Do not search for extensions solely by display name. IDs are more stable for correlation across devices, policies, and audit logs. However, IDs alone do not prove the current package is genuine: verify version, distribution source, signature, or package hash if supported by organizational tooling.

## Step 2: Preserve evidence

Before deleting data or profiles, preserve details that may vanish when the extension is disabled, updated, or removed. Collect only data necessary for investigation and store it in an access-controlled evidence vault.

Evidence items may include:

1. Screenshots of the extension management page showing name, ID, version, status, and permissions.
2. Extension manifest, especially `permissions`, `host_permissions`, `optional_host_permissions`, `content_scripts`, `background`, `web_accessible_resources`, `externally_connectable`, and `update_url` if present.
3. Copies of the extension package or directory per organizational forensics procedures; compute hashes to verify integrity.
4. Browser version, profile path, install/update timestamps, and applied management policies.
5. Relevant browser/extension logs, console output, network traces, DNS/proxy/firewall logs, and endpoint telemetry.
6. Audit logs from user accounts, SSO, OAuth providers, and services accessed during the suspected window.
7. Timestamps, timezone, collector identity, tools used, and all actions performed.

Never open or re-run a suspected extension in an active user profile. If code analysis is required, conduct it in an isolated sandbox without real credentials and without network access outside controlled bounds. Never upload full profile directories, cookie databases, or user data to broadly accessible tickets or chat channels.

If prolonged collection extends how long the extension remains active, capture minimal quick-grab details and proceed immediately with containment. Document what evidence could not be captured and why.

## Step 3: Isolate the extension and halt activity

Containment must stop the extension from reading further data or communicating with external infrastructure.

### For a personal or test device

- If safe to do so, record the ID, version, permissions, and status before disabling.
- Disable the extension via the browser management page. If the extension is actively stealing data, do so immediately after gathering minimal evidence.
- Disconnect the network or isolate the device per endpoint procedures if signs indicate the extension downloads additional code, communicates with C2 servers, or accompanies malware.
- Do not continue logging into sensitive systems using the affected profile.
- Check whether the extension is reinstalled by browser sync, synced accounts, or management policies.

### For enterprise environments

- Use browser management or endpoint management tools to block the extension ID and prevent reinstallation.
- Audit extension allow/block policies, force-install lists, installation sources, and allowlisted extensions.
- Identify all devices and profiles sharing the same extension ID/version; prioritize users accessing sensitive data.
- Block verified malicious network endpoints at DNS, proxy, or firewall while assessing potential disruption to legitimate services.
- If a native messaging host or companion application is involved, coordinate with the endpoint team to isolate and inspect that component.

Policy names and deployment methods differ across Chrome, Edge, Firefox, Safari, and management tools. Never apply one configuration across all browsers without checking platform documentation. When an extension is force-installed by policy, manually disabling it in a single profile may fail; remediate the policy source at the administrative level.

Do not merely block the C2 domain while leaving the extension running. Extensions can rotate endpoints, abuse legitimate services as relays, or buffer data locally for later exfiltration. Disable the execution source and investigate what data may have already been collected.

## Step 4: Assess the scope of affected data and accounts

Malicious extensions access data according to granted permissions and browser design. Evaluate capability by capability rather than assuming every extension has universal access.

| Capability or permission | Data/risk to evaluate |
|---|---|
| Host access and content scripts | Page content, form inputs, user info, page code, and actions on websites within granted scope |
| `cookies` with matching host access | Website cookies within permission scope; evaluate session hijacking risk |
| `tabs` or tab observation permissions | URLs, titles, and tab states per API capabilities and granted permissions |
| `history` | Browsing history and inferred user activity |
| `storage` | Locally stored or synced extension data, potentially holding tokens or configurations |
| `webRequest` or related network APIs | Request observation or modification depending on API and supported browser version |
| `downloads` | Downloaded files, filenames, and download behavior per granted permissions |
| Native messaging | Ability to communicate with native programs running outside the browser |
| `debugger` or special control permissions | Deeper observation or control capabilities over permitted targets |

Actual access depends on the browser, manifest version, host permissions, user gestures, and specific APIs. Reviewers must read the manifest and inspect code/behavior to determine which permissions the extension exercised.

### Evaluating sessions, tokens, and third-party grants

If the extension could read cookies, page contents, or tokens, assume related sessions are exposed until investigation rules it out:

- Revoke login sessions and refresh tokens across potentially accessed services.
- Rotate passwords or secrets if evidence shows the extension captured them or users entered credentials into injected forms.
- Revoke unrecognized OAuth consents, API keys, personal access tokens, and third-party apps.
- Audit recent logins, unfamiliar devices, MFA changes, recovery method updates, and sensitive actions in audit logs.
- Prioritize performing credential changes from a verified clean device and browser profile.

`HttpOnly` cookies cannot be read via `document.cookie`, yet they should not be treated as complete protection against privileged extensions or compromised endpoints. Extensions can access cookies via permitted APIs; additionally, sessions can be abused through in-browser actions without extracting cookies directly.

Do not merely change the password and close the incident. Refresh tokens, session cookies, OAuth grants, and API keys have independent lifecycles; revoke the exact credential types and verify old tokens no longer work.

## Step 5: Determine root cause and entry vector

Investigation must answer how the extension was installed, what changed prior to detection, and which component executed the malicious behavior.

Investigation paths:

- **Initial installation:** did the user install it voluntarily, get lured via a spoofed page, receive it via policy, or get it bundled with other software?
- **Update hijacking:** did the extension receive a new update right before anomalous behavior began? Did permissions or source code change compared to the approved version?
- **Developer account:** are there signs of suspicious logins, email changes, MFA changes, or release pipeline tampering on the developer side?
- **Dependencies and build:** were third-party libraries, build scripts, package registries, or release pipelines altered?
- **Native components:** did the extension register a native messaging host, install a companion app, or invoke an external process outside the browser?
- **Profile sync:** was the extension synced to other devices or automatically reinstalled after user removal?
- **Network infrastructure:** do endpoints, DNS, certificates, redirects, and exfiltration timings link to a broader campaign?

Compare the manifest and code between the current version and an approved version if available. Watch for unexpected changes in `permissions`, `host_permissions`, content script match patterns, background service workers, `externally_connectable`, `web_accessible_resources`, `update_url`, and network endpoints.

Never assume an extension is benign just because its code is obfuscated or immediately unreadable. Preserve package hashes and sources, then escalate deep analysis to malware/reverse-engineering specialists in an isolated sandbox.

## Step 6: Remove the extension and persistence

Once required evidence is recorded and the installation vector is understood, remove the extension and related components.

1. Uninstall or block the extension via supported management mechanisms.
2. Verify the extension is gone from all other profiles and browsers within incident scope.
3. Audit browser policies, force-install lists, extension sync, and sideloading sources to prevent reappearance.
4. Inspect native messaging hosts, companion apps, helper processes, and bundled components if used by the extension.
5. Check scheduled tasks, startup items, or OS-level persistence if evidence indicates the extension installed native software; hand off to the endpoint team per malware procedures.
6. Verify malicious domains and endpoints are blocked or removed from valid configurations.
7. Retain evidence copies and hashes per archival policies; never leave malicious extension packages inside active installation directories.

Uninstalling an extension does not necessarily wipe Cache Storage, IndexedDB, local storage, or synced extension data. Inspect each data store within browser and application scope. Do not wipe the entire profile before identifying evidence requiring preservation; if deep profile compromise is suspected, create a fresh profile after preserving necessary data.

## Step 7: Recover safe operations

Recovery should start from a clean browser/profile with remediated credentials:

- Update browsers to organization-supported versions and apply security patches.
- Create a fresh profile if the old profile may have been altered or contain untrusted extension data.
- Reinstall extensions only from verified sources and approved allowlists; verify ID, publisher, version, and permissions prior to installation.
- Restore bookmarks or needed data after scanning and verification; avoid restoring full extension state from sync backups that risk reintroducing the extension.
- Sign back in after old sessions/tokens are revoked; verify MFA and recovery options.
- Test critical application flows: login, payments, forms, SSO, file uploads/downloads, and dashboard access.
- Monitor network requests, extension inventory, and audit logs under heightened scrutiny post-recovery.

If browser profiles sync across multiple devices, verify extension status and sync settings on every device. Removing an extension on one machine does not guarantee it has vanished from other profiles.

## Illustrative scenario: utility extension receives malicious update

A group of employees used an extension to format content inside a CRM system. Initially, the extension required permissions only on the CRM. Following an update, it requested access to all websites and began sending URLs and contents of several pages to a new endpoint.

Operations detected the change through extension inventory and proxy logs. The response unfolded as follows:

1. Recorded extension ID, old/new versions, manifest, new permissions, update timestamp, and list of devices holding the extension.
2. Preserved the extension package and hash; collected proxy/DNS logs and developer account audit logs where accessible.
3. Blocked the extension ID via browser management policy, disabled it on personal profiles, and prevented reinstallation.
4. Identified employees who opened CRM, email, finance systems, or admin dashboards while the extension held broad permissions.
5. Revoked sessions and tokens for potentially readable services; audited OAuth grants and anomalous account activity.
6. Analyzed diffs between the two versions in an isolated sandbox, identifying target endpoints and exfiltrated data.
7. Provisioned clean profiles, reinstalled verified versions or replaced with an approved utility.
8. Monitored extension inventory, network endpoints, and audit logs for reappearance or ongoing activity.

In this scenario, installation from an official web store did not rule out supply-chain compromise. Permission changes and post-update network behavior served as independent investigative evidence.

## Incident communication and coordination

Extension incidents frequently span multiple teams. The coordinator must appoint an incident owner, maintain timelines, and establish a single source of truth.

Teams needing coordination may include:

- **Browser/endpoint management:** inventory, policies, disable/block actions, and device checks.
- **Identity and applications:** session/token revocation, audit log reviews, OAuth grant checks, and account activity.
- **Network/SOC:** DNS, proxy, firewall, endpoint analysis, and correlation with broader campaigns.
- **Security engineering:** manifest, permission, extension code, and root cause analysis.
- **Privacy/legal/compliance:** assessing potentially accessed personal or customer data and notification obligations per applicable policies/regulations.
- **Helpdesk/communications:** guiding users not to reinstall the extension, recognize symptoms, and report affected devices.

Internal advisories should specify the extension ID, required actions, browser/profile scope, and reporting channels. Avoid sending payloads, cookies, tokens, or customer data in broad announcements. Never ask users to download and run unapproved tools to "clean" their machines.

## Metrics and incident closure criteria

Track metrics to confirm containment and recovery:

- Number of devices/profiles with the extension detected, disabled/removed, and pending remediation.
- Percentage of extension IDs successfully blocked at the management level.
- Number of times the extension reappeared after disabling or removal.
- Number of sessions/tokens/OAuth grants revoked and services verified.
- Number of accounts showing anomalous logins or behavior during the impact window.
- Whether malicious network endpoints are still being contacted.
- Number of devices requiring fresh profiles or additional endpoint remediation.
- Time from detection to containment, credential revocation, and recovery.

Close the incident only when:

1. The extension and related components are disabled or removed across all identified devices/profiles.
2. Installation policies block reinstallation; install sources and browser sync have been verified.
3. Potentially exposed sessions, tokens, OAuth grants, and secrets have been handled.
4. Relevant accounts and services have had audit logs, anomalous activity, and data impact reviewed.
5. Devices/profiles are verified clean or handed off to dedicated malware remediation workflows.
6. Evidence, decisions, impact scope, and remediation actions are documented.
7. Recurrence prevention controls and monitoring owners are in place.

If unverified devices or unrevoked credentials remain, keep the incident open or formally document residual risk and risk acceptance per organizational governance.

## Malicious extension incident response checklist

- [ ] Identify extension ID, version, publisher, install source, and browser profiles.
- [ ] Record permissions, host permissions, content scripts, and background behavior.
- [ ] Determine install/update timestamps and list of affected devices/profiles.
- [ ] Preserve manifest, extension package, hashes, browser logs, and necessary network evidence.
- [ ] Disable/block the extension and prevent reinstallation via browser policy or endpoint management.
- [ ] Isolate devices if signs indicate malware or ongoing exfiltration.
- [ ] Assess potentially accessed page data, cookies, sessions, tokens, and OAuth grants.
- [ ] Revoke sessions/tokens/secrets from a clean device and inspect account audit logs.
- [ ] Audit extension sync, force-install policies, native messaging hosts, and companion apps.
- [ ] Remove the extension and persistence after preserving evidence.
- [ ] Recover using clean browsers/profiles and verified extensions.
- [ ] Monitor for reappearance, network endpoints, accounts, and post-recovery behavior.
- [ ] Document impact, notification decisions, root cause, and preventive controls.

## Self-check questions

1. Why can an extension from an official web store still become malicious?
2. Which manifest fields help determine an extension's access scope?
3. Why should extension ID, version, manifest, and hash be preserved before removal when circumstances permit?
4. Why is disabling or uninstalling an extension insufficient to address exposed session/token risks?
5. When an extension is force-installed by policy, which layers must be addressed to prevent reinstallation?
6. Why must native messaging hosts and companion apps be checked during some incidents?
7. What conditions must be verified before closing the incident?

A malicious extension incident must be treated as an incident capable of impacting browser sessions and user identities. Accurately identifying the extension, halting activity, preserving evidence, revoking at-risk credentials, and recovering from clean profiles are the core steps. Afterward, update allowlists, permission policies, extension review workflows, and version-change monitoring to reduce recurrence risk.
