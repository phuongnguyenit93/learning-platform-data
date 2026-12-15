# Domain impersonation

**Domain impersonation** is the use of a domain name, website, email, or network endpoint that resembles a legitimate organization in order to deceive users, browsers, or automated systems into believing they are communicating with the real service. Attackers may register a lookalike domain, create misleading subdomains, use visually similar Unicode characters, spoof email display names, or hijack an abandoned subdomain. The goal is typically to steal passwords, OTPs, session cookies, recovery codes, or payment details, or to trick victims into granting OAuth permissions to a malicious application.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, federation, and account recovery. Domain impersonation is a direct threat to these flows: users may enter credentials on a fake page, approve an MFA push, submit recovery codes, or sign in through a spoofed IdP.

Core principle: **a familiar-looking URL or the presence of HTTPS does not prove that a website belongs to the brand it imitates**. It is essential to identify the true hostname, understand the boundary between domain and subdomain, verify identity sources, use phishing-resistant authenticators, and govern domains/DNS/email on the organizational side.

## 1. What is Domain Impersonation?

Domain impersonation occurs when an attacker creates or controls a domain name similar enough to a legitimate domain to deceive users or systems. Fake websites may copy logos, colors, login text, MFA workflows, and support pages. Emails may use the brand's display name while sending from a different domain.

Common objectives include:
- Harvesting usernames/passwords via a fake login page.
- Capturing OTPs, recovery codes, or verification codes immediately after the victim enters them.
- Tricking users into approving an MFA push they did not initiate.
- Stealing session cookies or tokens via an intermediary proxy page.
- Spoofing an OAuth consent screen to request broad scopes.
- Distributing malware or files disguised as corporate documents.
- Collecting HR, customer, partner, or vendor information.
- Tricking users into changing payment details or transferring funds.

### 1.1. Distinguishing Related Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Domain impersonation** | Using a lookalike domain/endpoint to impersonate an organization or service. | Registering a domain closely resembling the company login portal. |
| **Typosquatting** | Registering domains prone to typing mistakes. | Replacing one character, adding/removing a hyphen or letter. |
| **Homograph attack** | Using characters that look identical or similar to other characters, often from different Unicode scripts. | Cyrillic letters looking like Latin letters in a domain name. |
| **Subdomain deception** | Placing the brand name in the subdomain portion so readers mistake the actual registrable domain. | `login.brand.example.attacker.example`. |
| **DNS hijacking** | Compromising DNS or altering records to redirect a legitimate domain to attacker infrastructure. | Compromising a registrar account and changing nameservers. |
| **Subdomain takeover** | Claiming a legitimate subdomain pointing to a deleted or abandoned cloud/SaaS resource. | A CNAME record still exists while the target resource is no longer controlled by the domain owner. |
| **Compromised legitimate site** | A real website/domain is breached and used to serve malicious content. | A legitimate support page injected with a fake form. |

These techniques can be combined. For example, an attacker may register a lookalike domain and use phishing emails to direct victims there, or take over an abandoned legitimate subdomain to leverage the reputation of the organization's domain.

## 2. Reading URL and Hostname Structure Correctly

To recognize domain impersonation, one must first understand how URLs are parsed. In a standard URL, the hostname follows the scheme and any optional userinfo, and ends before the port, path, query, or fragment.

General structure:

    scheme://userinfo@hostname:port/path?query#fragment

Illustrative example:

    https://alice:secret@login.example.org:8443/sign-in?next=/home#form

In the example above:
- Scheme is `https`.
- Userinfo is `alice:secret`.
- Hostname is `login.example.org`.
- Port is `8443`.
- Path is `/sign-in`.
- Query is `next=/home`.
- Fragment is `form`.

A brand name appearing in the path or query does not change the hostname. Users must identify the actual hostname to which the browser connects.

### 2.1. Misleading URLs

The following examples use documentation-reserved domains:

| URL | Actual hostname | Remarks |
| --- | --- | --- |
| https://login.example.org.attacker.example/ | login.example.org.attacker.example | The registrable domain lies under `attacker.example`; the string `example.org` is only part of the subdomain. |
| https://example.org.attacker.example/ | example.org.attacker.example | Does not belong to `example.org`. |
| https://attacker.example/login?next=https://example.org | attacker.example | The real domain is `attacker.example`; the legitimate domain only appears in the query. |
| https://example.org@attacker.example/ | attacker.example | The part before `@` is userinfo, not the hostname. |
| https://example.org/login | example.org | Hostname is `example.org`; the path does not change the domain. |

Never evaluate a URL by searching for a brand string anywhere in it. Checking whether a string contains `example.org` is flawed because an attacker's domain can embed that string in the subdomain, userinfo, or path.

### 2.2. Registrable Domain and Subdomains

For the hostname `login.accounts.example.org`:
- `org` is the public suffix in this simple example.
- `example.org` is the registrable domain.
- `accounts.example.org` and `login.accounts.example.org` are subdomains.

In practice, determining the registrable domain requires relying on the Public Suffix List (PSL), because multi-level suffixes and policy-specific suffixes exist. Do not simply take the last two labels as the registrable domain for all countries and domain types.

A check like `host.endsWith("example.org")` is also wrong: it could accept `notexample.org`. When matching hostnames, parse with a standard URL parser, canonicalize according to consistent rules, and compare either the exact host or a `.example.org` label boundary against an intentional allowlist. For redirect URIs and issuers, exact matching per protocol configuration is typically required.

## 3. Common Domain Spoofing Techniques

### 3.1. Typosquatting and Character Substitution

Attackers register domains with one or a few minor alterations:
- Omitting or repeating a character.
- Substituting letters with visually similar digits.
- Swapping two adjacent characters.
- Adding words such as `login`, `secure`, `support`, or `verify`.
- Changing the TLD or adding hyphens.

Users skimming quickly on small screens may not notice the difference. An email may display the exact brand name while linking to a lookalike domain.

### 3.2. Homograph and IDN

Internationalized Domain Names (IDNs) allow Unicode characters. Certain characters from different scripts appear visually identical—for instance, the lowercase Cyrillic `а` looks nearly identical to the Latin `a`. Attackers can mix characters from multiple scripts to craft domains difficult to distinguish visually.

IDNA converts Unicode domain names into an ASCII-compatible encoding called an A-label, typically prefixed with `xn--`. The displayed Unicode form is called a U-label. Browsers may display Unicode or Punycode depending on safety policies, scripts, and confusable detection capabilities.

Not every IDN is malicious; many legitimate organizations need localized domain names. Evaluate:
- Whether the script matches the language and brand.
- Whether scripts are unnecessarily mixed.
- What the actual A-label/Punycode is.
- Whether the domain is officially published by the organization.
- How browsers and email clients render the domain.

Do not write custom IDN converters or Unicode comparators for security controls when a well-maintained, standards-compliant IDNA/UTS #46 library can be used.

### 3.3. Subdomain Deception

Attackers can place the brand name at the beginning of the hostname:

    https://login.example.org.attacker.example/

Users see `login.example.org` and stop reading before the real domain. Yet the full hostname belongs to `attacker.example`.

Subdomains are managed or delegated by the owner of the parent domain. A brand string in a subdomain does not prove ownership by that brand. Read the full hostname down to the registrable domain, and rely on browser UI or trusted URL inspection tools.

### 3.4. Brand Names in Path, Query, and Userinfo

A URL can contain a brand name in parts that do not determine the host:

    https://attacker.example/brand/login
    https://attacker.example/?return=https://example.org
    https://example.org@attacker.example/

Brand names in the path/query are merely URL data. Userinfo before `@` can obscure the true hostname. Do not use URLs containing userinfo in login links or user instructions; systems should reject or carefully handle such URLs in sensitive flows.

### 3.5. Different TLDs and Long Domains

Attackers may use a different TLD, add many labels, or choose a long domain to obscure the registrable domain. A multi-label hostname like `login.account.verify.example.attacker.example` still belongs to `attacker.example`.

A new TLD is not automatically suspicious, and a short domain is not automatically trustworthy. Always compare against the organization's official domain list rather than relying on intuition about domain extensions.

## 4. HTTPS and Certificates Do Not Prove Brand Identity

HTTPS encrypts the connection between the browser and the hostname, while authenticating that the endpoint holds the private key corresponding to a valid certificate along a trust chain. It does not inherently verify that the domain owner is the bank, university, vendor, or brand the website imitates.

An attacker can obtain a valid certificate for their own lookalike domain. The browser shows the secure connection icon because the connection to that domain is protected; the fake page can still harvest credentials.

### 4.1. What Does a Certificate Prove?

Depending on certificate type and CA validation processes:
- Domain Validation (DV) primarily verifies control over the domain via CA-accepted methods.
- Organization Validation (OV) and Extended Validation (EV) may verify additional organizational details per CA procedures, though modern browsers generally no longer display EV as a prominent brand indicator.
- A certificate does not prove page content, operator intent, or legitimacy of business activities.

Do not teach users that seeing the padlock alone means a site is safe. HTTPS is a necessary condition for transport protection, not proof that a site is not phishing.

### 4.2. HSTS and Protection Limits

HSTS instructs the browser to use HTTPS when accessing a domain with the policy applied. It helps defend against downgrade attacks and certain SSL stripping techniques on the legitimate domain. HSTS for `example.org` does not protect users when they visit `example-login.attacker.example`.

Organizations must enable HTTPS and HSTS on domains they own and configure certificates/renewals properly, while continuing to monitor for spoofed domains and protect login flows.

## 5. Domain Impersonation in Email and Messaging

Email phishing commonly combines display names, From addresses, Reply-To headers, links, and pressure tactics. Recipients may see "IT Support" or an executive's name in their inbox without inspecting the sending domain.

### 5.1. Display Name Is Not Sender Identity

The display name can be chosen freely by the sender. A message may display "Security Team" while the sending address belongs to an unrelated domain. Users must check the full email address and domain, especially when the message asks to sign in, change recovery options, send codes, or make payments.

`Reply-To` can also differ from `From`. If an email requests sensitive information in a reply, check both headers and verify via an independent channel.

### 5.2. SPF, DKIM, and DMARC

Email authentication mechanisms help verify sending sources by domain:

- **SPF:** publishes servers authorized to send mail for the corresponding envelope sender/HELO domain.
- **DKIM:** cryptographically signs selected headers and body content with a key tied to the signing domain.
- **DMARC:** checks alignment between the domain in the visible `From` field and the domain authenticated by SPF or DKIM; policies can instruct how to handle unaligned messages.

DMARC helps reduce direct spoofing of the organization's domain in email, but does not stop attackers from registering their own lookalike domains. Mail from `security-example.attacker.example` can pass SPF/DKIM/DMARC for the attacker's own domain while impersonating the brand in message content.

DMARC also does not prove email content is safe, does not eliminate emails sent from compromised legitimate accounts, and does not protect links after a user clicks them. Organizations should deploy SPF/DKIM/DMARC in phases, audit legitimate senders, and monitor reports before enforcing broad `reject` policies.

### 5.3. Protecting the Organization's Email Domains

- Maintain accurate SPF records, avoiding multiple SPF records or exceeding DNS lookup limits.
- Sign outbound mail with DKIM for all legitimate sending systems and manage selector rotation.
- Deploy DMARC, verify alignment, resolve unidentified legitimate sources, and progressively tighten policy.
- Protect registrar, DNS, mail gateway, and admin console accounts with phishing-resistant MFA.
- Monitor lookalike domains and executive/staff display-name spoofing.
- Train staff on independent verification procedures for payments, credentials, and sensitive data changes.

## 6. Domain Impersonation in Login and Federation Flows

Fake login pages can replicate the real interface so closely that users cannot tell them apart. Once a user enters a password, OTP, or recovery code, the attacker can immediately use that data.

### 6.1. Password and MFA Relay

Some phishing sites operate as reverse proxies between the user and the real service. The user enters their password and OTP on the fake page; the proxy forwards the credentials to the real service and captures the returned session cookies/tokens. Thus, code-based MFA can be relayed in real time.

Number matching and transaction context help reduce MFA fatigue, but do not turn OTP into a phishing-resistant mechanism. Passkeys/WebAuthn bind authentication to the RP ID/origin; credentials created for the real domain cannot be used as valid passkeys on a lookalike origin.

### 6.2. Passkeys and Origin Binding

In WebAuthn, the browser checks the origin and RP ID per protocol rules. The authenticator signs data bound to the challenge and RP context. A site at `attacker.example` cannot simply ask a passkey registered for `example.org` to sign as if it were on the legitimate domain.

This is why passkeys and FIDO2 security keys are considered strong phishing-resistant methods. However, they do not protect against all scenarios:
- The real domain or real server is compromised.
- The user's endpoint is controlled by malware.
- The user is tricked into approving a legitimate but unintended action.
- Weak recovery processes allow bypassing the authenticator.
- The application mishandles origins, redirects, or sessions post-authentication.

### 6.3. OIDC, Redirect URIs, and IdP Impersonation

In OIDC, the client redirects the browser to the configured issuer/authorization endpoint. If users are sent to a fake IdP or the client accepts loosely validated issuers/redirect URIs, attackers can capture credentials or cause identity confusion.

Clients must:
- Configure trusted issuers from managed sources; never select an issuer solely from unverified callback parameters.
- Verify exact issuer, ID Token signature, audience, and expiration.
- Register and strictly match redirect URIs; avoid wildcards and open redirects.
- Use Authorization Code Flow with PKCE; validate `state` and `nonce` per flow/policy.
- Review app identity and scopes on consent screens.
- Never automatically link accounts solely because email claims from an IdP match.

### 6.4. OAuth Consent Phishing

Attackers can register an application with a name and logo resembling an internal tool and request scopes to read mailboxes, files, or profiles. The user signs into the legitimate IdP, yet grants permissions to a malicious client.

This is not necessarily login domain impersonation; the domain/issuer may be completely legitimate, while the client identity and consent request are deceptive. Check publisher/client ID, scopes, resources, offline access permissions, and admin consent workflows; provide a page to inspect and revoke grants.

## 7. Indicators of Domain Impersonation

No single indicator is always conclusive. Combine multiple observations:
- The domain does not match the published list of official domains.
- Misspellings, character substitutions, added words, or differing TLDs.
- Unusually long hostnames with the brand name only in the subdomain.
- Domains using IDN or mixed-script characters inappropriately.
- Links containing userinfo before `@` or redirecting through multiple domains.
- Emails creating urgency, demanding secrets, OTPs, recovery codes, or urgent sign-ins.
- Pages prompting for re-login right after the user already signed into another service.
- Consent prompts requesting broad permissions disproportionate to functionality.
- Newly issued certificates for lookalike or newly registered domains.
- Websites with copied content but mismatched contacts, policies, or organizational details.

### 7.1. Safe Inspection Procedure

When suspicious:
1. Do not enter credentials, OTPs, recovery codes, or payment details.
2. Do not proceed via links in emails/SMS/QR codes.
3. Open the application via a saved bookmark or manually enter an official domain verified from an independent source.
4. Inspect the actual hostname in the address bar; on mobile, expand URL details instead of relying solely on a truncated preview.
5. If it is a work request, confirm through a pre-established internal contact channel.
6. Report the email/link to the security team via the official channel.
7. Do not download files or install profiles/certificates from suspicious sites.

Hovering over links helps preview URLs on desktop, but is unreliable on mobile. Link previews can also be truncated or displayed incompletely.

## 8. User- and Browser-Level Defenses

### 8.1. Using Password Managers and Passkeys

Password managers typically bind credentials to stored origins/domains; they generally will not autofill the real domain's password onto a lookalike domain. If a password manager does not suggest credentials as usual, stop and inspect the hostname rather than copying and pasting the password onto an unfamiliar page.

Prefer phishing-resistant passkeys or security keys where supported. Do not accept unexpected MFA prompts; if a push arrives without you initiating a sign-in, deny and report it.

### 8.2. Using Bookmarks or Known Paths

For sensitive services such as email, banking, HR, cloud consoles, and IAM:
- Access via verified bookmarks or official apps.
- Do not use login links in unexpected emails.
- Verify the domain initially and after redirects.
- Do not trust logos, colors, display names, or page text.
- Do not install root certificates, browser extensions, or device profiles requested by unverified emails.

### 8.3. Browser and Endpoint Protection

Browsers can warn about malicious domains via Safe Browsing/reputation services, though lists may lag behind newly registered domains. Endpoint protection, DNS filtering, and secure web gateways add detection layers, without replacing domain verification and safe behavior.

Organizations must keep browsers/OS updated, enable phishing protection, govern extensions, restrict installation of unverified apps, and monitor devices capable of reading clipboard/session data.

## 9. Organizational Defenses: Protecting Official Domains

Official domains are security assets. Organizations must inventory all domains, subdomains, registrars, DNS providers, certificates, mail senders, and owners.

### 9.1. Protecting Registrars and DNS

- Enable phishing-resistant MFA on registrar/DNS admin accounts.
- Use dedicated administrative accounts, least privilege, and approval workflows for nameserver/registrant changes.
- Enable registrar/domain locks or registry locks where appropriate.
- Use DNSSEC to protect DNS data authenticity/integrity as supported.
- Configure CAA records to restrict which CAs can issue certificates for the domain.
- Monitor changes to NS, MX, TXT, CNAME, and email authentication records.
- Protect DNS provider API tokens and rotate them if exposure is suspected.
- Establish domain recovery procedures and out-of-band registrar contacts.

DNSSEC helps defend against certain DNS data spoofing along resolution paths; it does not prevent attackers from registering a different lookalike domain. CAA restricts certificate issuance for the organization's own domains; it does not validate brands on an attacker's domain.

### 9.2. Subdomain Governance and Preventing Subdomain Takeover

Maintain an inventory of subdomains and DNS records. When decommissioning cloud services, delete or update associated CNAME/A/AAAA records. Periodically audit records pointing to SaaS/cloud resources that are no longer claimed.

For each subdomain:
- Assign an owner, purpose, and environment.
- Grant DNS permissions only to those who need them.
- Verify target resources still belong to the organization.
- Delete records upon decommissioning.
- Monitor certificates and active services serving each hostname.
- Avoid overly broad wildcard DNS/certificates unless required.

Subdomain takeover typically hijacks a hostname belonging to a real domain via a dangling DNS record; it differs from an attacker registering an independent lookalike domain.

### 9.3. Monitoring for Spoofed Domains

Combine:
- Domain registration/RDAP monitoring.
- Certificate Transparency log monitoring.
- Passive DNS and DNS change monitoring.
- Typosquat, homoglyph, and brand keyword detection.
- Monitoring for cloned websites, favicons, logos, and login pages.
- Reports from employees, customers, and vendors.
- Threat intelligence and brand protection services.

Not every new domain containing a brand name is phishing; there may be legitimate partners or campaigns. Establish a triage process to verify ownership and evidence before requesting takedowns.

## 10. Email and Application-Level Defenses

### 10.1. Email Authentication

Deploy SPF, DKIM, and DMARC with an accurate sender inventory. Monitor reports to identify unconfigured mailers. After an observation phase and resolving legitimate sources, apply appropriate policies to reduce direct spoofing of the organization's domains.

Additionally:
- Display external email warning banners where appropriate.
- Detect display-name impersonation targeting executives/IT/helpdesk.
- Enable link scanning and attachment sandboxing.
- Disable or restrict unnecessary macros/executables.
- Protect mailboxes with passkeys/security keys and conditional access.
- Maintain independent verification workflows for payments, bank account changes, and credential resets.

### 10.2. Web Applications

- Serve login pages only on official domains over HTTPS.
- Enforce HSTS on owned domains.
- Never pass credentials in query strings or uncontrolled redirects.
- Use Secure, HttpOnly, and appropriate SameSite session cookies along with session rotation.
- Constrain redirect URIs, issuers, and audiences.
- Apply CSP and XSS defenses to reduce the risk of real pages being abused.
- Avoid open redirects that can turn a trusted domain into a phishing pivot.
- Clearly display client/publisher and scopes on consent screens.
- Never ask users to send OTPs, passwords, or recovery codes over chat/email.

CSP, HSTS, and cookie flags protect real domains/applications from certain web risks; they do not automatically block lookalike domains elsewhere.

## 11. Safe Domain Validation in Code

Applications may need to validate callback URLs, redirects, share links, or permitted domains. Never use ad-hoc string comparisons.

### 11.1. Common Mistakes

Do not:
- Check if a URL contains a trusted domain substring.
- Use custom regex instead of a standard URL parser.
- Compare suffixes without checking label boundaries.
- Accept overly broad redirect wildcards.
- Trust hostnames from client-supplied headers.
- Compare raw Unicode without IDNA normalization.
- Allow unexpected userinfo or schemes.
- Validate a URL before a redirect without validating the final redirect target.

### 11.2. Allowlist Principles

A safe validation typically includes:
1. Parse using a standard URL library.
2. Accept only permitted schemes, typically HTTPS.
3. Reject userinfo unless a clear use case exists.
4. Canonicalize hostnames according to a uniform IDNA policy.
5. Match exact hostnames or subdomain boundaries against an explicit allowlist.
6. Validate port if the application restricts ports.
7. Validate path/query per the redirect contract.
8. Handle redirect chains and prevent open endpoints from forwarding to arbitrary hosts.
9. Use the Public Suffix List when deriving registrable domains.
10. Log reason codes without storing query strings containing tokens/secrets.

Illustrative pseudocode for a host allowlist:

    validateRedirect(candidate):
        url = parseWithStandardUrlLibrary(candidate)
        require url.scheme == "https"
        require url.username == ""
        require url.password == ""

        host = canonicalizeIdnaHostname(url.hostname)
        require host is valid

        require host in EXACT_ALLOWED_HOSTS
            or host is an explicitly permitted subdomain
               with a label boundary

        require url.port is permitted
        require pathMatchesRegisteredRedirect(url.path)
        return accepted

This is pseudocode only. In OAuth/OIDC, redirect URIs usually must exactly match a registered URI per specification/provider policy; do not replace that with a generic domain allowlist. Application-tier domain checks do not replace validation at the authorization server.

### 11.3. Handling Redirect Chains

An initial URL may belong to a legitimate domain yet redirect to an attacker domain via an open redirect or user-controlled parameter. For login, payment, or document download flows, validate the final destination and restrict redirect targets. Never allow an endpoint on a trusted domain to accept an arbitrary URL and redirect the browser there.

## 12. Incident Response When a Spoofed Domain Is Detected

When domain impersonation is detected, address both affected users and the spoofed domain infrastructure. Simply requesting website takedown may be insufficient if credentials/sessions have already been stolen.

### 12.1. Safe Evidence Collection

Record:
- Full domain/URL and observation timestamps.
- Email headers, sender, Reply-To, and message ID if applicable.
- Screenshots or content captures following safe procedures.
- DNS resolution, registrar/hosting, and certificate metadata.
- Recipient accounts/groups and how many clicked or entered data.
- Indicators of affected credentials, sessions, OAuth grants, or devices.

Do not open malicious domains on regular work machines. Use an isolated analysis environment per security team procedures; never enter real credentials.

### 12.2. Containment for Users and Accounts

If a user has entered a password or OTP:
- Change the password via the official domain/app and check for reuse on other services.
- Revoke suspected exposed sessions, refresh tokens, and OAuth grants.
- Check for newly added authenticators/recovery methods.
- Revoke API keys or certificates if potentially exposed.
- Inspect mailbox forwarding rules, app consents, and login history.
- Protect the account with passkeys/security keys if supported.
- Handle infected endpoints per incident response procedures.

If an attacker captured a session cookie, changing the password alone may be insufficient; associated sessions and tokens must be revoked.

### 12.3. Takedown and Protecting the Real Domain

- Report the domain to the registrar, registry, hosting provider, CDN, DNS provider, and email provider.
- Submit abuse reports to browser Safe Browsing/reputation services per procedure.
- Request CA review of certificates if policy violation grounds exist.
- Update blocklists/DNS filtering and notify users.
- Audit the real domain: registrar, nameservers, MX, DNSSEC, CAA, certificates, and IdP redirect URIs.
- If the real domain was hijacked, restore registrar/DNS first, then rotate administrative credentials, certificates/keys, and related sessions/tokens.
- Monitor the fake domain in case it shifts IPs, hosts, or registers new variants.

Takedowns can take time and attackers may migrate infrastructure. Account containment and protection of the real domain must proceed in parallel.

## 13. Threat Model for Domain Impersonation

| Threat | How it occurs | Impact | Controls |
| --- | --- | --- | --- |
| **Typosquatting** | Domain differs by only a few characters. | Users enter credentials on a fake page. | Bookmarks, passkeys, domain monitoring, browser protection. |
| **IDN homograph** | Unicode characters resemble Latin characters. | Hostname confusion and trusting a fake page. | IDNA/Punycode review, browser policy, domain monitoring. |
| **Subdomain deception** | Brand is at the front of the hostname, attacker domain at the end. | Users misread domain ownership. | Reading full hostnames, URL parsers, exact allowlists. |
| **Userinfo deception** | Brand appears before `@`. | Attacker hostname is obscured. | Reject userinfo in sensitive links, standard URL parsing. |
| **Email sender spoofing** | Spoofing From/display name or Reply-To. | Victims click links, send info, or make payments. | SPF/DKIM/DMARC, display-name detection, out-of-band verification. |
| **MFA relay** | Reverse proxy forwards passwords and OTPs. | Attacker obtains a post-MFA session. | Passkeys/FIDO2, transaction binding, session protection. |
| **OAuth consent phishing** | Fake app requests broad scopes on the real IdP. | Grant persists after user leaves the page. | Publisher/client verification, least privilege, admin consent, grant revocation. |
| **DNS hijacking** | Compromising the registrar or DNS provider. | Real domain points to attacker infrastructure. | Registrar MFA/lock, DNSSEC, change alerts, recovery runbook. |
| **Subdomain takeover** | Dangling DNS points to an unclaimed resource. | Attacker serves content under the real domain. | Inventory, DNS cleanup, ownership verification. |
| **Lookalike certificate trust** | Fake domain has a valid TLS certificate. | Users confuse HTTPS with legitimacy. | Education, domain verification, passkeys, brand monitoring. |
| **Open redirect abuse** | Real domain forwards to an attacker URL. | Abuses legitimate domain reputation to deliver phishing. | Redirect allowlists, exact URI matching, chain validation. |

## 14. Practical Scenario: Spoofed Login Portal Email

**Context:** An employee receives an email with the display name "IT Security". The body states the session is about to expire and requires MFA verification. The button in the email points to:

    https://login.example.org.attacker.example/session

The fake page copies the company logo, uses HTTPS, and asks for username, password, and OTP.

**Analysis:**

1. The actual hostname is `login.example.org.attacker.example`; the registrable domain in the example is `attacker.example`.
2. The string `example.org` lies only in the subdomain, proving no ownership by the organization.
3. HTTPS only encrypts the connection to the attacker domain; it does not verify the brand.
4. The OTP can be relayed immediately by a reverse proxy to the real IdP.
5. If the attacker obtains a session cookie or token, they can maintain access after the phishing email ends.

**Proper Response:**

- Do not enter credentials or OTP; close the page and report the email.
- Access the login portal via a saved bookmark/official domain.
- Security team inspects email headers, DNS, registrar, hosting, and certificates of the fake domain.
- If credentials were entered, reset via official channels, revoke sessions/refresh tokens, and audit OAuth grants.
- Review login history, authenticator enrollments, recovery changes, and post-login activity.
- Add the domain to blocklists/reputation feeds and notify affected users based on scope.
- Review DMARC and email controls to reduce spoofing of the organization's own domains.

**Question:** If the fake page has a padlock icon and a valid certificate, can it be trusted? No. A certificate authenticates the connected domain under the TLS trust model; it does not prove that the domain belongs to the impersonated organization.

## 15. Domain Impersonation Prevention Checklist

- [ ] Maintain a list of official domains, subdomains, issuers, redirect URIs, and contact channels.
- [ ] Teach users to identify the real hostname, registrable domain, and subdomain boundaries.
- [ ] Do not evaluate URLs by brand strings appearing in path, query, or userinfo.
- [ ] Use standard URL parsers, uniform IDNA policies, and the Public Suffix List when needed.
- [ ] Validate exact hostnames/redirect URIs; avoid substring matches, wildcards, and open redirects.
- [ ] Explain that HTTPS/certificates do not prove a website belongs to a brand.
- [ ] Prioritize phishing-resistant passkeys/FIDO2; reject unexpected pushes/OTPs.
- [ ] Use password managers and official bookmarks/apps for sensitive services.
- [ ] Deploy SPF, DKIM, and DMARC; verify alignment and legitimate sending sources.
- [ ] Protect registrars, DNS providers, IdP, and mailbox admins with phishing-resistant MFA.
- [ ] Enable registrar locks, DNSSEC, and CAA as appropriate for the architecture.
- [ ] Inventory subdomains, remove dangling DNS records, and check abandoned cloud resources.
- [ ] Monitor RDAP/domain registrations, Certificate Transparency, and passive DNS.
- [ ] Establish triage and takedown processes for fake domains; distinguish lookalikes from legitimate partner domains.
- [ ] When credentials are exposed, revoke sessions/tokens/grants and inspect recovery/authenticator changes.
- [ ] Validate OIDC issuer, signature, audience, state, nonce, PKCE, and redirect URI.
- [ ] Test typosquats, IDN homographs, subdomain deception, userinfo, email spoofing, and OAuth consent phishing.
- [ ] Maintain incident runbooks for both spoofed domains and hijacked official domains/DNS.

## 16. Self-Check Questions

**1. What is domain impersonation?**  
Using a domain or endpoint that resembles a legitimate organization to deceive users/systems about the source and obtain credentials or permissions.

**2. In a URL, which part determines the server the browser connects to?**  
The hostname after URL parsing; path, query, fragment, and userinfo do not determine the target domain.

**3. Why does `example.org.attacker.example` not belong to `example.org`?**  
Because the registrable domain lies under `attacker.example`; `example.org` is merely a subdomain label.

**4. Does HTTPS prove a website belongs to a brand?**  
No. TLS protects the connection and authenticates the domain per the certificate; attackers can also obtain valid certificates for their fake domains.

**5. How does an IDN homograph attack work?**  
The attacker uses Unicode characters that visually resemble characters in the real domain, making it difficult for users to distinguish visually.

**6. Does DMARC block all phishing emails?**  
No. DMARC reduces direct spoofing of the organization's `From` domain; attackers can still use lookalike domains, compromised legitimate accounts, or deceptive content.

**7. Why can code-based OTP/MFA be phished?**  
Attackers can use a reverse proxy to relay passwords and OTPs in real time to capture a session from the real service.

**8. How do passkeys help defend against domain impersonation?**  
WebAuthn binds credentials to the RP ID/origin; passkeys for the real domain cannot be validly used on a lookalike origin.

**9. Does DNSSEC prevent typosquatting?**  
No. DNSSEC protects DNS data authenticity/integrity within signed zones; it does not prevent others from registering similar-looking domains.

**10. If a password was entered on a fake domain, what should be done?**  
Access the service via the official domain, change/reset credentials per procedure, revoke sessions/tokens/grants, check authenticator/recovery changes, and notify the security team.

**Key takeaway:** Domain impersonation exploits the confusion between a visible name and the actual hostname. Parse URLs properly, understand IDN/subdomains/userinfo, never treat HTTPS as proof of brand ownership, protect organizational domains/email/DNS, and prioritize phishing-resistant passkeys. When incidents occur, handle the fake domain, credentials, sessions, tokens, grants, and account recovery simultaneously to sever abused access.
