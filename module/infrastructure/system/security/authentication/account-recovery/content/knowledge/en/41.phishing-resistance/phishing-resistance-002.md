# Lookalike domain defense in account recovery

## 1. Lookalike domains can move users outside the trust boundary

When forgetting a password or losing an MFA device, users usually need to regain access quickly. An email carrying a message like "Complete recovery now" can draw their attention to the logo, colors, and buttons rather than the page address.

An attacker does not necessarily need to compromise the real domain. They can use a different domain that looks nearly identical, build a similar interface, and ask the user to provide:

- A new password or current password.
- An OTP or recovery code.
- The entire recovery link just received.
- Confirmation on a still-trusted device.
- An authentication factor change that the user does not fully understand.

In this lesson, `accounts.example.test` is an **illustrative** official domain, not the deployment domain of a real service. All URLs, tokens, and transaction codes below are dummy data.

Defense needs to happen in multiple places: how the service generates links, how the UI presents the destination, authentication protocols, support workflows, and the ability to detect abusive domains. Responsibility cannot be placed entirely on users to spot every unusual character.

## 2. Forms of confusing domain names

Suppose the illustrative recovery address is:

```text
https://accounts.example.test/recovery
```

| Confusing form | Illustrative example | Point to recognize |
| --- | --- | --- |
| Replacing with lookalike characters | `accounts.examp1e.test` | The letter `l` in `example` is replaced with the digit `1` |
| Adding or changing separators | `accounts-example.test` | This is not the `accounts` subdomain of `example.test` |
| Putting the trusted name at the beginning | `accounts.example.test.signin.test` | The host lies under `signin.test` |
| Putting the trusted name in the path | `untrusted.test/accounts.example.test/recovery` | The host is still `untrusted.test` |
| Putting the trusted name in userinfo | `https://accounts.example.test@untrusted.test/recovery` | The host after `@` is `untrusted.test` |
| Using visually similar Unicode characters | `accounts.exаmple.test` | The letter `а` in the `exаmple` label in this example is Cyrillic |
| Changing the domain suffix | `accounts.example.support` | Not the host `accounts.example.test` |

Do not teach the rule "the last two labels are always the registered domain" for every domain. Public suffixes have varying structures; backend parsing requires appropriate libraries and data. For examples under `.test`, the goal is to clearly illustrate hosts and label boundaries.

Another subdomain under the organization's own managed domain is also not automatically a permitted recovery destination. Community services, user-generated content, or abandoned subdomains may have a different trust level than the account service.

## 3. Unicode, IDN, and Punycode: visual similarity does not mean the same identity

Internationalized domain names are a legitimate need. Not every domain containing non-ASCII characters or Punycode representation is phishing.

Risk arises when two different strings look similar in a given font or rendering style. Unicode UTS #39 describes mechanisms for confusable detection and types of confusion across characters or scripts. Those mechanisms help find candidates for review; they do not prove two domains have the same owner. [Source: Unicode UTS #39 — Confusable Detection](https://www.unicode.org/reports/tr39/#Confusable_Detection).

In implementation:

- Use consistent IDNA handling and host normalization across configuration, parsers, and policies.
- Grant permissions only to genuinely approved hosts or origins.
- Confusable skeletons or edit distance may be used to detect suspicious candidates.
- Do not use "looks like the official domain" as a condition for allowing redirects, sending tokens, or authenticating.

Two domains with the same skeleton must still be treated as distinct network identities. Do not strip diacritics, replace lookalike characters, or remove hyphens and then compare strings to decide whether a destination is trustworthy.

Browsers may display Unicode or ASCII forms depending on context and policy. Product interfaces should not rely on the assumption that the browser always exposes every difference to the user.

## 4. HTTPS and logos do not confirm the right service

A lookalike website can have functioning HTTPS. An encrypted connection to the opened host does not turn that host into the domain of the service the user intends to visit.

Similarly, the following cues are insufficient to establish trust:

- Logos, favicons, and colors matching the real site.
- A heading reading "Account Recovery Center".
- Security badges or seals drawn by the page itself.
- Email sender display names.
- A support reference code or personal information the attacker already knows.

Even a correct domain does not guarantee all content is safe if the application suffers from XSS or an abused redirect endpoint. Domain defense must go hand in hand with application protection and token lifecycle controls.

Users can be given a short explanation: "Only continue on the account domain published by the service; the secure connection icon does not replace verifying the right site."

## 5. Generating recovery URLs from trusted configuration

A dangerous mistake is using the host from the request as the source for building links:

```text
baseUrl = "https://" + request.headers["Host"]
recoveryUrl = baseUrl + "/recovery?token=" + token
```

If the host or forwarded header is manipulated by the caller, the genuine service may send an email containing a real token that points to the attacker's host. In that case, the email does not even need to be spoofed to lead the victim away.

OWASP recommends not relying on arbitrary Host values when creating reset URLs; use a configured address or validate against a trusted domain allowlist. [Source: OWASP Forgot Password — URL Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

Illustrative pseudocode:

```text
createRecoveryLink(account, purpose):
    tenant = get tenant from identified account data
    origin = trustedConfiguration.recoveryOriginFor(tenant)

    require origin uses HTTPS
    require origin belongs to approved origin set for tenant

    token = issue random token bound to purpose and transaction
    url = construct URL using standard URL builder
    set origin from configuration
    set fixed path "/recovery/entry"
    append token using proper query encoding

    return url
```

Do not take `recoveryOrigin`, `callbackDomain`, or `returnTo` from the request body and treat them as configuration. If custom domains are supported, there must be a domain-control verification process, clear tenant mapping, and a revocation lifecycle when the domain no longer belongs to the tenant.

TLS termination or a reverse proxy can cause the backend to see an internal host. Handle this via proxy configuration and trusted public origin settings, not by blindly trusting every `X-Forwarded-Host` present.

## 6. Keeping a consistent recovery destination in messages

The more unrelated domains a service uses for email, help, click tracking, and sign-in, the harder it is for users to build a habit of recognizing the right destination.

Message design should prioritize:

- One clearly published recovery or account-entry address.
- Link labels reflecting the operation, without hiding the destination behind urgent phrasing.
- A text line explicitly stating the host to open.
- A path to reach recovery from a known app or bookmark.
- A notice stating not to send secret codes or links to support staff.

Example content:

```text
You requested account recovery.

Continue on the account domain:
accounts.example.test

If you are unsure about this email, open the app or account page
the way you normally do and select Account Recovery.

Do not send the code or the full recovery link to others.
```

This is a message template, not cryptographic proof of the email's origin. A fake page can copy the template verbatim. Its value lies in keeping expectations consistent and providing a path independent of the suspicious link.

Do not advise users to search for the brand name and click the first result. Search results or advertisements can also lead to impersonators. Known entry points such as bookmarks, the official app, or a pre-established address have clearer trust boundaries.

### Avoiding obscuring the destination with unnecessary intermediaries

Shortened URLs and click-tracking domains can make the destination hard to recognize. For links carrying a recovery token, the intermediary may also receive the full secret URL.

If the mail platform supports link tracking, configure it explicitly for recovery emails and avoid wrapping tokens through unnecessary services. Do not place tokens in support URLs, attribution parameters, or QR codes sent to third parties.

The recipient's security scanning systems may still rewrite or inspect links. Do not ask users to disable email protection; the service must ensure automated opens do not perform account changes.

## 7. Email authentication reduces sender spoofing but does not eliminate lookalike domains

SPF, DKIM, and DMARC support email authentication, where DMARC checks alignment between the domain in the From header and the domain authenticated by the respective mechanism. Google describes these methods in its sender guidelines. [Source: Google — Email sender guidelines](https://support.google.com/mail/answer/81126?hl=en).

From the fact that an email passes authentication for **a domain**, one cannot deduce that the domain belongs to the brand the recipient has in mind. Someone controlling a lookalike domain can configure authentication for that domain itself.

Therefore:

- Configure authentication for the service's legitimate sending domains.
- Keep the sender name and the relationship between the sending domain and the recovery domain easy to understand.
- Do not treat the display name or an email badge as the sole mechanism.
- Do not treat a DMARC pass as confirmation that every link in the email belongs to the service.

The sending domain and the recovery page host do not have to be identical. For example, `security@example.test` can legitimately send links to `accounts.example.test` under a valid configuration. What is needed is a relationship controlled and published by the service, not a simplistic string-comparison rule in the user interface.

## 8. Do not let open redirects legitimize a fake domain

A link starting on the real domain can still end up elsewhere:

```text
https://accounts.example.test/continue?next=https://untrusted.test/recovery
```

Users see the valid beginning in the email, but after opening it they are taken to a fake page. If the token is appended to `next`, the application itself can even transfer recovery authority to that destination.

For recovery flows:

- Select the next-step destination from an approved set of routes or origins.
- Do not append tokens or sessions to a return URL.
- Do not allow an allowed same-origin destination to perform an arbitrary external redirect.
- Do not use brand-substring matching, domain similarity, or matching skeletons to grant permission.
- Keep external support pages separate from secret-receiving endpoints.

A small mapping such as `SIGN_IN -> /sign-in` is easier to control than an arbitrary URL sent by the request. The backend must still verify that the user has sufficient permissions for the next step.

For an official domain migration, a dedicated plan covering notifications, configuration, ownership of the old domain, and transaction handoff is needed. Do not apply an arbitrary token-carrying redirect to the new domain just to "keep all old links working."

## 9. Passkeys create bindings that visual inspection cannot

A strong phishing-resistant mechanism needs to reduce reliance on users spotting fake domains. NIST describes phishing resistance as the ability of a protocol to prevent valid authentication secrets or outputs from being disclosed to a fake verifier without relying on user vigilance. Manually entered OTP codes are not considered phishing-resistant because they can be relayed. [Source: NIST SP 800-63B — Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing).

WebAuthn binds credentials to an RP ID and origin data. During verification, the relying party must check the challenge, expected origin, `rpIdHash`, and other validation conditions. A lookalike domain outside the permitted scope cannot use the official service's credentials merely by mimicking the interface. [Source: W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

However, the recovery path must also be protected:

- If a suitable passkey or trusted device remains, it can be used as evidence according to policy.
- If all factors are lost, a dedicated recovery workflow appropriate to the risk is required.
- Do not automatically fall back to OTP or drop verification requirements just because a page reports "passkey not working."
- Do not add lookalike domains to the WebAuthn origin list just to make sign-in succeed.
- Do not choose a broader RP ID scope than needed and then implicitly trust every application on related subdomains.

If an email token is still enough to remove all factors and create a new credential, attackers can target that path even if normal sign-in uses passkeys. Protecting the sign-in protocol does not automatically give the recovery path the same level of phishing resistance.

## 10. One-time tokens can still be relayed in real time

A fake page can ask the user to paste a recovery code or the full link they just received. The attacker forwards that data to the real service before it expires.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Lookalike Page
    participant R as Real Service
    P-->>U: Ask to paste recovery code or link
    U->>P: Newly received secret
    P->>R: Submit secret within validity window
    Note over R: Single-use does not identify who is submitting
    R-->>P: Proceed only if transaction conditions are met
```

One-time tokens prevent reuse after proper consumption. They do not guarantee the legitimate user will be the first to use them. Short lifetimes also do not block very fast relaying.

The design can reduce impact by:

- Restricting tokens to specific purposes and transactions.
- Using a limited recovery session instead of granting immediate full sign-in.
- Requiring additional appropriate evidence before high-risk actions.
- Notifying of changes via registered channels and maintaining detection/response mechanisms.
- Controlling post-recovery sessions and credentials based on incident status.

Distinguish genuine transaction binding from weak signals like IP or User-Agent. Do not treat two requests from the same IP as the same person, or the browser that first opens a link as a trusted device. Misleading bindings can also prevent a user who lost a device from legitimately recovering their account.

## 11. Detecting suspicious domains and preserving evidence safely

A defensive activity can look for newly registered domains or public pages showing signs of brand similarity. Criteria such as edit distance, confusable characters, recovery keywords, certificates, and copied content help prioritize review.

However, "similar to the brand name" is not enough to confirm phishing activity. It must be combined with evidence of how the domain is used and actual context.

An illustrative processing flow:

```text
Domain candidate
    -> analyze structure and similarity level
    -> inspect safe public evidence
    -> assess relevance to impersonation campaign
    -> alert, report, or handle per organizational process
```

Do not paste an active recovery link into a public URL scanning service to "check it for me." Doing so can hand the token over to a new party. Use URLs with secrets stripped, redacted screenshots, and appropriate incident IDs.

If a user reports having given a code to a fake page, prioritize assessing the exposed permissions and revoking active tokens or transactions within the impact scope. If there are signs of unauthorized changes, handle credentials, sessions, and notifications per the incident process. Do not wait for the fake domain to be taken down before revoking permissions that may currently be abused.

## 12. Support workflows must not become a bypass

Support staff need consistent guidance wording:

```text
Do not send us passwords, OTPs, recovery codes, or full links.
Open the app/account page through the entry point you already know.
You may provide the support request code for cross-checking.
```

Someone calling and claiming to be support must not ask to "switch to a new recovery domain" or disable MFA to verify identity. When there is a genuine domain change, users need to be able to confirm it through an already trusted channel rather than solely through the very message requesting the change.

If a user loses all authentication factors, guidance on the right domain still needs to be paired with a process to prove account ownership. The right logo, right domain, and a chat with support are not enough to substitute for the evidence required by policy.

Lookalike domain defense is effective when the service only generates links to controlled destinations, keeps email and navigation behavior consistent, uses protocol binding where possible, and prevents recovery from becoming a downgrade path for strong authentication measures.
