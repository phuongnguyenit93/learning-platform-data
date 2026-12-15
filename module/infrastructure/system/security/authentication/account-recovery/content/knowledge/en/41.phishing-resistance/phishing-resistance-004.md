# Trusted origin display

In an account recovery flow, users may need to reset a password, replace MFA, or register a passkey on a new device. They often perform these actions right after losing an authentication method, while anxious and prone to following urgent instructions. If the interface does not help them recognize which service they are interacting with, a fake site can copy the entire look of the genuine recovery page.

**Trusted origin display** is helping users recognize the source requesting an action, based on information with a clear trust boundary. The goal is for users to understand "who am I communicating with, for which account, and to do what" before providing evidence or approving a change to authentication methods.

Displaying the origin is a decision-support layer. Recovery authorization must still be enforced by the server using transaction state and valid evidence.

## 1. What is an origin?

For standard HTTPS URLs, an origin is defined by the tuple of **scheme, hostname, and effective port**. The path, query, and fragment do not belong to the origin. This is the origin model described in the [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/browsers.html#concept-origin).

Suppose the service uses the official origin:

~~~text
https://accounts.example:443
~~~

The default HTTPS port can be omitted when presented as `https://accounts.example`. Both paths `/recover/start` and `/recover/confirm` on the same origin still belong to the same origin. Conversely, `https://accounts.example:8443` is a different origin.

The hostnames below use example domains for illustration; they are not real deployment addresses.

| Component | Example | Meaning during recovery |
| --- | --- | --- |
| Origin | `https://accounts.example` | The web source serving the page |
| Hostname | `accounts.example` | The server host name in the URL |
| Path | `/recover/confirm` | The function within that source |
| Brand name | "Example Accounts" | A label that can be copied |
| Account name | `a***@mail.example` | Account context once permitted to be displayed |
| Action | "Replace MFA method" | What the user is about to approve |

Do not collapse these components into a vague label like "Verified by Example". That label does not tell who verified what and can mislead users into thinking a logo confirms the page's address.

## 2. Distinguishing browser chrome from page content

A page can draw its own address bar, padlock icon, "secure" badge, or text saying "this is the official website." An attacker can draw those elements too.

In this design, three sources of information must be distinguished:

| Display source | Trust boundary | How to use |
| --- | --- | --- |
| Real browser address bar and page info | Managed by the browser | Used to identify the opened address |
| Authentication dialogs managed by the browser or OS | Depends on the platform mechanism in use | Provides context during platform-mediated authentication steps |
| Logos, URLs, and notices inside the page | Supplied by the web page | Explains the operation; does not prove the page is authentic |

Information about an HTTPS connection helps evaluate the connection to the opened hostname. A fake page with HTTPS can still serve phishing content on its own hostname. Therefore, the message "it has HTTPS so it's trustworthy" is incomplete guidance.

Putting a `window.location.origin` line onto the page does not solve this problem either: a fake page can replace that text with any address. JavaScript can assist UX on the real page, but must never become the sole evidence for server security decisions.

## 3. Addresses that easily cause confusion

For the official origin `https://accounts.example`, how to read the following URLs must be made clear:

| Illustrative URL | Actual hostname | Source of confusion |
| --- | --- | --- |
| `https://accounts.example.attacker.example/recover` | `accounts.example.attacker.example` | The service name appears at the beginning of another source's hostname |
| `https://accounts.example@attacker.example/recover` | `attacker.example` | The string before `@` is userinfo |
| `https://attacker.example/accounts.example/recover` | `attacker.example` | The service name only appears in the path |
| `https://attacker.example/#https://accounts.example` | `attacker.example` | The real address is hidden by fragment content |
| `https://accounts.example:8443/recover` | `accounts.example`, port `8443` | Same hostname, different origin |

Internationalized domain names can also contain visually lookalike characters. The UI should avoid truncating the hostname portion that determines source identity, using text-directionality characters to reverse display order, or automatically turning an unfamiliar hostname into a trusted brand name.

Handling of internationalized domain names should follow consistent system and platform policies. Do not write a naive character-substitution function and treat every name that "looks similar" as the same origin.

## 4. Obtaining the official origin from an administered source

The origin used to construct recovery links must come from controlled configuration. Do not let the requester decide the address that the system will put into an email or notification.

For example, if the server builds a reset URL from the `Host` header carried by the request, a request with a spoofed hostname can cause the service's legitimate email to contain a link to an attacker-controlled site. OWASP recommends building reset URLs from a fixed address or a list of trusted domains, using HTTPS, and limiting token leakage via referrer. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

An illustrative configuration approach:

~~~text
Recovery policy:
  Public origin: https://accounts.example
  Start path: /recover/start
  Continue path: /recover/continue
  Completion path: /recover/complete
~~~

In this approach:

- The backend constructs URLs from the origin and fixed paths in the policy.
- User-supplied parameters cannot alter the scheme, hostname, or port.
- `Forwarded` and `X-Forwarded-Host` headers are processed only within a configured proxy model; they are not trusted by default.
- Origins for development, testing, and production environments are separated.
- Post-recovery return links use fixed destinations or an approved destination set, avoiding turning the real site into a bounce point to a fake site.

The origin text displayed on the page should come from the same policy used to build links. This reduces discrepancies on the real system; it does not prevent another website from copying that text.

## 5. Designing recovery screens with clear context

Screens must help users recognize the service and action, while directing them to the source information actually managed by the browser.

Example interface once the recovery transaction has been verified sufficiently to display account context:

~~~text
Example Account Recovery

Official address: https://accounts.example
Check this address in your browser's address bar.

Account: a***@mail.example
You are performing: replace lost MFA method.

[Continue]  [Stop recovery]

If you do not recognize this operation, close this page and open the service
from your saved address or the official app.
~~~

This is explanatory content inside the page, not a replacement address bar.

Several helpful design choices:

- Place the hostname prominently before sensitive actions, at a readable size on mobile.
- Allow viewing the full address if space is tight; do not show only the beginning followed by an ellipsis.
- Use real text so accessibility tools can read it.
- Present the origin and the action with separate labels.
- Describe accurately what is about to happen, such as "register new passkey" or "replace MFA", instead of a contextless "verify" button.
- Display account information only according to current authorization and transaction state; avoid disclosing whether an email has an account on the public starting step.

Device names, usernames, and passkey labels can be user-entered data. When rendering them on the page, display them as plain text, enforce reasonable length limits, and never let them act as system notices. A device name like "Verified by Security Team" is not proof of a trusted device.

## 6. Tying origin display to every step of the transaction

Showing the right address on the first page is not enough if subsequent steps transfer the user to another source without explanation.

The illustrative flow below is a design proposal for a recovery service; it is not a mandatory process for every product:

~~~mermaid
flowchart TD
    A["Open official starting point"] --> B["Create recovery transaction"]
    B --> C["Receive link or evidence"]
    C --> D["Open page on configured origin"]
    D --> E["Server checks state and evidence"]
    E --> F["Display account, action, and origin"]
    F --> G["User confirms change"]
    G --> H["Server applies recovery policy"]
    H --> I["Notify result and sign-in instructions"]
~~~

The steps carry different meanings:

**Starting point:** the user can independently open a known address or official app. The public page explains how recovery works without exposing account data.

**Link intake:** the link goes to the configured origin. Loading the page via GET must not automatically execute account changes, because email security scanners or link previewers can also open the URL.

**Action review:** once valid context exists, the system displays the appropriately masked account and intended change. Content must come from the server-side transaction; do not merely trust browser-sent parameters like `action=replace-mfa`.

**Confirmation:** the backend verifies transaction permissions, evidence, and state before making changes. An "I checked the address" button only records the user's choice; it does not replace those checks.

**Completion:** the page states the applied change and how to sign in next. Post-recovery session permissions must still follow system policy; a "recovery successful" label does not automatically grant full privileges.

## 7. When passkeys or WebAuthn are involved

WebAuthn has mechanisms that bind credentials to an RP ID and verify origin context during the authentication protocol. RP ID is not synonymous with the entire origin: it does not include scheme or port. The backend still needs to verify the allowed origin, challenge, and validation fields of the response. A brand name sent by the application cannot replace those checks. Refer to [Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/).

During recovery, one must ask: **who was authorized to initiate registering a new passkey?** A passkey registered on the real origin can still belong to an attacker's device if a weak recovery transaction granted that person registration permission.

Therefore, this lesson's illustrative design separates two decisions:

1. Does the current transaction have sufficient authorization to add or replace an authentication method?
2. Is the registration ceremony occurring in the right context accepted by the service?

Both must satisfy policy. The screen should clearly state that the user is adding a new passkey for the account, rather than simply prompting them to touch the device without explaining the purpose.

Do not assume every browser's dialog displays the full scheme, hostname, and port in the exact same way. Application UI must supplement action context without impersonating platform UI.

If the user has lost all passkeys, displaying the origin does not create substitute proof of ownership. The service must use a recovery approach suited to the risk and designed policy.

## 8. Domain transitions, multi-tenancy, and mobile apps

### Multi-tenancy

A service may support multiple organizations or custom domains. Do not take `tenant` and `returnUrl` from the request and automatically allow arbitrary origins.

A controlled design maps a backend-identified tenant to an origin approved in configuration. Adding domains requires a dedicated administrative workflow. Do not use broad wildcards to quickly cover all subdomains, as subdomains may belong to systems with differing security postures.

The interface needs to distinguish the organization name from the address handling recovery. A correct organization name does not prove the current URL is correct.

### Transitioning through an identity provider

If the flow must redirect to another authentication provider, explain beforehand and state the expected source. Upon return, the backend must still verify the associated transaction and accepted outcome.

Do not automatically expand the origin list just because an intermediary page displayed the service's logo. Each source has a specific role and must be configured accordingly.

### Mobile devices

Webviews that hide the address or windows with custom UI can make it hard for users to identify the opened source. For sensitive recovery steps, choose an appropriate browser surface or platform mechanism while providing a clear way to inspect the address.

For app-opening links, displaying the app name is not enough. Use platform-verified app-to-website linking mechanisms according to the product's design. Do not assume every handler of a URL is the official app.

## 9. Handling mismatch signals

When a request is detected coming through an unsupported source, the system should halt that step and provide a way to restart from the official entry point. Do not automatically forward tokens to a new origin to "fix" the path.

The message could be:

~~~text
Cannot continue recovery in the current context.

Please close this page, open the service from your saved address,
and restart Account Recovery.
~~~

The notice does not need to repeat the token, full email, or all transaction details.

Several behaviors to avoid in design:

- Showing a warning and still letting the MFA replacement proceed via an "ignore" button.
- Treating the `Origin` header as sole proof of caller identity; non-browser clients can forge requests.
- Automatically invalidating all valid recovery requests just because one request arrived from a strange origin; that behavior can create a denial-of-service vector.
- Asking users to read tokens or backup codes to support staff just to "confirm the right page."
- Logging full URLs containing tokens into logs, analytics tools, or screenshots sent to support.

Events such as entry point type, applied origin policy, internal transaction ID, and categorized rejection reason can be logged. Operational data should suffice for investigation without turning logs into a store of recovery secrets.

## 10. Applied example: replacing MFA after losing a phone

Lan loses the phone containing her authenticator app. A fake email instructs her to open the "verification portal", which shows the right logo and the text `https://accounts.example` drawn on the page.

If Lan relies solely on text inside the body, she could hand over recovery evidence to another source. In this lesson's design, prior guidance helps her open the service via a saved address and check the real address bar.

Upon entering the official flow, the page shows the masked account and the action "replace lost MFA method". If Lan is asked to register a passkey on a device she does not recognize, action context helps her stop instead of mistaking it for a harmless check.

On the server side, MFA replacement is only permitted when the transaction has sufficient evidence and authorization under policy. After the change, the system applies session rules and sends appropriate notifications. Clear origin display helps Lan recognize the source of interaction; server-side state and checks determine whether the operation is allowed to happen.

The design takeaway is keeping a clear link between **the opened source, the relevant account, and the action about to be performed**. Readable domains, trustworthy browser surfaces, and transaction checks must work together within the same recovery flow.
