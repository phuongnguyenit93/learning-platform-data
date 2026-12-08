# Punycode

**Punycode** is an encoding scheme that translates domain name labels containing Unicode characters into a DNS-compatible ASCII form, allowing Internationalized Domain Names (**IDNs**) to be represented and resolved within the traditional Domain Name System. For example, the Unicode domain `bücher.de` has the ASCII-compatible form `xn--bcher-kva.de`.

Punycode helps represent domain names, but it **does not encrypt secrets, does not verify ownership, and does not prove a website is trustworthy**. Attackers can register domains containing Unicode characters that look like real brands (*homograph attacks*). Therefore, applications must parse and normalize hostnames using trusted URL/IDNA libraries, compare domain names in their canonical form, and enforce access policies on the server side.

This lesson belongs to the **URLs and Encoding** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). The content connects URL handling with origin boundaries, cookies, and web applications, while highlighting domain spoofing risks that can lead to phishing, XSS, CSRF, or redirecting users to malicious websites.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why DNS requires representing internationalized domain names using ASCII-compatible encoding.
2. Distinguish **Unicode domain (U-label)**, **ASCII-compatible domain (A-label)**, Punycode, and URL percent-encoding.
3. Read the `xn--...` form and explain the meaning of the `xn--` prefix.
4. Understand the relationship between Punycode, IDNA, Unicode normalization, URL parsers, DNS, and browser origins.
5. Identify homographs, mixed-script labels, invisible characters, and hostname comparison bugs.
6. Write allowlist hostname checks using standard URL/IDNA APIs rather than relying on the visual appearance of a domain name.
7. Use Node.js to convert between U-labels and A-labels, and inspect the hostname and origin that a URL parser actually uses.

## 2. Why do domain names need Punycode?

Traditional DNS was designed around domain labels using a limited ASCII character set. Meanwhile, domain names users want to remember can contain characters from many writing systems: German has `ü`, French has accented letters, Vietnamese has diacritics, Japanese has Kanji/Kana, and Arabic has right-to-left script.

For example, a user might enter:

```text
bücher.de
```

To be compatible with DNS infrastructure, the label `bücher` is converted into:

```text
xn--bcher-kva.de
```

The two forms represent the same valid IDN after processing according to IDNA rules. Browsers may display the Unicode form or the ASCII form depending on security policies, language, and browser version. DNS uses the corresponding ASCII-compatible representation when querying.

### Conversion flow

```mermaid
flowchart TD
    A["User enters Unicode URL<br/>https://bücher.de/"] --> B["URL parser splits components"]
    B --> C["Process hostname per IDNA"]
    C --> D["Convert Unicode label to A-label<br/>xn--bcher-kva.de"]
    D --> E["Create canonical hostname for URL/origin"]
    E --> F["DNS resolves domain name"]
    F --> G["Connect to server and verify TLS"]
    G --> H["Browser applies SOP/CSP/cookie policy"]
```

Punycode is only one part of the process. Determining whether a Unicode label is valid as a domain name belongs to **IDNA** rules and the URL parser's domain processing pipeline. Not every arbitrary Unicode string converts into a valid hostname.

## 3. Distinguishing U-label, A-label, IDN, and Punycode

| Term | Meaning | Example |
| --- | --- | --- |
| **IDN** | Internationalized Domain Name, which may contain non-ASCII labels | `bücher.de` |
| **U-label** | Domain label in Unicode form meeting IDNA rules | `bücher` |
| **A-label** | ASCII-compatible representation of a valid U-label | `xn--bcher-kva` |
| **Punycode** | Bootstring encoding algorithm used to represent Unicode code points in an ASCII string | Data portion after the `xn--` prefix |
| **IDNA** | Standard/rule set for processing Unicode domain labels, including validity checks and form conversion | Processing `bücher.de` into an ASCII-compatible hostname |

### 3.1. What does the `xn--` prefix mean?

`xn--` is the **ACE (ASCII Compatible Encoding)** prefix used in IDN A-labels. It signals that the following label is a Punycode representation under IDNA rules, not an arbitrary string merely starting with those characters.

Example:

```text
U-label: bücher
A-label: xn--bcher-kva


Full U-label: bücher.de
Full A-label: xn--bcher-kva.de
```

A label starting with `xn--` must still pass IDNA validity checks. Do not manually strip the prefix and treat the remainder as safe data; nor should you assume every `xn--...` string round-trips into a valid U-label.

### 3.2. Punycode is not encryption

Punycode is a reversible representation encoding within the scope of valid labels. It uses no secret key, provides no tamper protection, and conceals no information. Anyone can convert a valid A-label back into a U-label.

Therefore:

- Do not use Punycode to encode passwords, tokens, or sensitive data.
- Do not use the `xn--` prefix to conclude a website is dangerous or safe.
- Do not treat an A-label domain as proof that the owner is affiliated with the brand it resembles.
- Do not implement Punycode or IDNA algorithms yourself for access control checks in typical applications.

## 4. How Punycode differs from percent-encoding

A URL has multiple components:

```text
https://user:pass@bücher.de:443/search?q=cà+phê#results
\________/ \________/ \_______/ \_/ \____________/ \_____/
  scheme      userinfo    host    port     path/query   fragment
```

**IDNA/Punycode applies to hostnames** (domain labels). **Percent-encoding** represents bytes in the path, query, or other URL components according to the corresponding URL rules. The two mechanisms solve two different problems.

| Data | Relevant mechanism | Example |
| --- | --- | --- |
| Unicode domain name | IDNA and A-label/Punycode | `bücher.de` → `xn--bcher-kva.de` |
| Spaces in path | Percent-encoding | `/my files` → `/my%20files` |
| Unicode characters in query | URL encoding via UTF-8 and percent-encoding | `?q=cà phê` can be serialized with percent-encoded UTF-8 bytes |
| Fragment | URL fragment serialization rules | `#mục-lục` is serialized appropriately by the URL parser |

Do not run `encodeURIComponent()` on an entire URL. If you encode the whole string, delimiters like `:`, `/`, `?`, and `#` turn into data and break the URL structure. Parse the URL with standard APIs, then manipulate the appropriate component.

Example:

```js
const url = new URL('https://bücher.de/search?q=cà phê');

console.log(url.hostname); // xn--bcher-kva.de
console.log(url.pathname); // /search
console.log(url.search);   // query serialized by the URL parser
console.log(url.origin);   // https://xn--bcher-kva.de
```

The key point is that **the hostname is converted per IDNA**, while the path/query is serialized per URL rules. Never apply a Punycode decoder to the path or query.

## 5. IDNA: the rules behind Punycode

**Internationalized Domain Names in Applications (IDNA)** is the rule set enabling applications to handle internationalized domain names. Punycode is the representation algorithm; IDNA specifies which Unicode labels are accepted, how they are converted, how they are validated, and how Unicode/ASCII forms are handled.

### 5.1. IDNA2008 and UTS #46

Two common terms:

- **IDNA2008** (RFC 5890–5895): defines terminology, processing rules, validation, and conversion for internationalized domain names.
- **Unicode IDNA Compatibility Processing (UTS #46)**: provides a compatibility process so applications handle Unicode input in a more user-friendly way, including mapping certain characters before applying IDNA checks.

Libraries and platforms can differ in Unicode version, mappings, and strict/non-transitional modes. Browsers following the URL Standard use a domain-to-ASCII process based on UTS #46. Node.js provides `domainToASCII()` and `domainToUnicode()` in the `node:url` module; results depend on the deployed runtime/ICU version.

**Consequence:** do not assume that two visually similar Unicode strings will always be processed identically by every system. For security workflows, use the exact same canonicalization pipeline wherever URLs are parsed, allowlists checked, data stored, and connections made.

### 5.2. Normalization and mapping

Unicode can represent visually similar characters using multiple code point sequences. For example, the letter `ü` can be represented as:

- Composed form: `ü` – U+00FC.
- Decomposed form: `u` + combining diaeresis – U+0075 U+0308.

An IDNA pipeline performs appropriate normalization/mapping to determine valid labels. However, applications should not normalize hostnames using custom rules and then compare them against values already processed by the browser under different rules.

Certain Unicode dots can also be treated as label separators during compatibility processing. Therefore, do not manually split hostnames on `.` in raw Unicode strings before canonicalizing with a URL/IDNA parser.

### 5.3. Valid label checks

IDNA includes rules for character classes, combining marks, disallowed characters, hyphens, special contexts, and the right-to-left script algorithm (Bidi). A label containing disallowed characters or violating rules may be rejected during conversion.

DNS limits also apply: a DNS label is limited in length by octets (maximum 63 octets); the entire domain name has DNS-format length limits. Punycode can make the ASCII label longer than the displayed Unicode label. Therefore, being "convertible" does not mean the domain meets all deployment conditions or is registered.

## 6. How browsers, DNS, TLS, and origins use domain names

When a user enters `https://bücher.de/account`, the key steps can be described as follows:

1. **URL parser** splits scheme, hostname, port, path, query, and fragment.
2. **Domain-to-ASCII / IDNA processing** normalizes the Unicode hostname into a valid ASCII-compatible form.
3. The browser constructs the canonical URL and determines the origin based on scheme, normalized hostname, and port.
4. **DNS** resolves the domain name, normally using the A-label representation for IDN labels.
5. **TLS** verifies that the certificate matches the accessed hostname; for IDNs, the DNS name in the certificate typically uses the A-label under relevant rules.
6. When the response arrives, the browser continues enforcing SOP, CORS, cookie policy, CSP, and other security policies.

### 6.1. Does Punycode affect the origin?

Yes. Hostname is part of the origin. A Unicode URL and its corresponding A-label URL after IDNA processing represent the same hostname:

```js
const a = new URL('https://bücher.de/profile');
const b = new URL('https://xn--bcher-kva.de/profile');

console.log(a.hostname); // xn--bcher-kva.de
console.log(b.hostname); // xn--bcher-kva.de
console.log(a.origin === b.origin); // true
```

Conversely, a Unicode hostname that **looks like** another domain but has different code points will have a different A-label and be a different origin. For example, the Cyrillic string `раураl.com` might remind a reader of `paypal.com`, but it is not the `paypal.com` hostname. Inspect character codes and canonical hostname values rather than relying on naked-eye appearance.

### 6.2. TLS protects the connection, not the brand

A phishing website can hold a valid TLS certificate for its own Unicode domain name. In that case, the browser verifies an encrypted connection to the exact hostname entered, but this **does not prove** the hostname belongs to the bank, vendor, or brand the user imagines.

TLS verifies hostname identity against a certificate and trust chain; users and applications still need to verify whether the hostname matches the intended service.

## 7. Security risks: Homographs and Unicode confusables

A **homograph attack** exploits characters with similar shapes to create a hostname that looks like a legitimate domain. Characters can come from Latin, Cyrillic, Greek, or other scripts.

Example:

```text
Real domain:         paypal.com
Confusing string:    раураl.com
                     ^^^^^
                     Leading letters can be Cyrillic,
                     trailing letter is Latin.
```

The two strings can look nearly identical in some fonts. However, the code points and A-labels differ. Attackers can use such domains in emails, ads, QR codes, shortened links, or fake login pages.

### 7.1. Character patterns to watch for

| Pattern | Risk | How to check |
| --- | --- | --- |
| **Mixed-script** | Mixing characters from multiple scripts in the same label to mimic a brand's appearance | Check the script of each code point; IDN registration policies |
| **Confusables** | Different code points with similar shapes, e.g., Latin `a` and Cyrillic `а` | Use Unicode confusables data/UTS #39 to flag signals; do not treat mapping as identity |
| **Combining marks** | Combining marks can create hard-to-spot appearances or unusual sequences | Inspect code points, check normalization and IDNA rules |
| **Bidi controls / RTL** | Text display direction can mislead readers about hostname ordering | Enforce IDNA Bidi rules; inspect code points and control display |
| **Invisible / format characters** | Can make two strings look alike while holding different data | Display escaped/code-point forms in inspection tools |
| **Dot equivalents** | Unicode separators can be mapped during IDNA processing | Canonicalize the full hostname before splitting labels or comparing |

### 7.2. Browsers may display Unicode or Punycode

Browsers typically have IDN display policies to reduce phishing. Depending on browser, version, language, and script set, the address bar may:

- Display the Unicode U-label if the label satisfies display policy.
- Display the `xn--...` A-label when suspicious script combinations or confusable characters are detected.
- Apply additional rules based on UI language or character sets.

**Do not rely on address bar rendering as an application security mechanism.** Rules differ across browsers and can change. Applications must verify the canonical URL hostname and display domains in a controlled manner during sensitive flows.

### 7.3. IDNs are not automatically malicious

Internationalized domain names are useful and used legitimately worldwide. A domain with an `xn--` A-label is not sufficient evidence of phishing. Likewise, an ASCII-only hostname can still be a spoofed domain like `paypa1.com`.

Assessment must be based on the actual hostname, owner, link context, certificate, history, and application policy. Unicode confusables are a **risk signal**, not absolute proof.

## 8. Common implementation mistakes when checking hostnames

### 8.1. Comparing raw Unicode strings

```js
// Avoid: directly comparing unparsed URL data.
if (inputHost === 'bücher.de') {
  allowAccess();
}
```

The string could be in composed/decomposed form, contain Unicode separators, mixed casing, or other representations. Browsers/HTTP clients may canonicalize differently from a manual comparison.

### 8.2. Suffix checks without label boundaries

```js
// Unsafe: attacker-example.com also ends with example.com.
if (hostname.endsWith('example.com')) {
  allowAccess();
}
```

If the policy permits the root domain and subdomains, compare **label boundaries**:

```js
function isDomainOrSubdomain(hostname, allowedDomain) {
  return hostname === allowedDomain ||
    hostname.endsWith('.' + allowedDomain);
}
```

This function only compares already-canonicalized hostnames; it does not handle URLs, IDNA, ports, protocols, or SSRF on its own. Perform those steps before calling it.

### 8.3. Calling `decodeURIComponent()` or a Punycode decoder on the whole URL

Percent-encoding and IDNA address different components. Decoding an entire URL before parsing can turn data into structural delimiters, producing a URL interpretation different from the browser's. Do not decode repeatedly in loops; a value `%252F` can become `%2F` and then `/` if decoded multiple times, creating discrepancies between proxy and application layers.

### 8.4. Using the display hostname instead of the canonical hostname

Do not use the display string returned by `domainToUnicode()` as an identifier key or for allowlist verification. U-labels are built for human readability; confusable characters can still trick human eyes. Use the canonical ASCII form for policy comparisons, while optionally showing a controlled Unicode form in the UI.

## 9. Hands-on: converting IDNs and checking hostnames with Node.js

This exercise uses **Node.js 18 or later**, with no external packages required. The goal is to observe the URL parser converting Unicode hostnames to A-labels and checking a hostname against an allowlist after canonicalization.

### 9.1. Create `idn-demo.mjs`

```js
import { domainToASCII, domainToUnicode } from 'node:url';

const names = [
  'bücher.de',
  'xn--bcher-kva.de',
  'bu\u0308cher.de', // u + combining diaeresis
  'раураl.com',      // confusable Cyrillic and Latin characters
];

for (const name of names) {
  const ascii = domainToASCII(name);
  const unicode = ascii ? domainToUnicode(ascii) : '';
  console.log({ input: name, ascii, unicode });
}

const parsed = new URL('https://bücher.de/account?lang=vi');
console.log('hostname:', parsed.hostname);
console.log('origin:', parsed.origin);
console.log('path:', parsed.pathname);
console.log('query:', parsed.search);
```

Run:

```bash
node idn-demo.mjs
```

Observe:

- `bücher.de` converts to `xn--bcher-kva.de`.
- The A-label converts back to Unicode via `domainToUnicode()`.
- Composed/decomposed strings are handled according to the implementation's mapping/normalization.
- `раураl.com` converts to a different A-label from `paypal.com`; do not rely on visual appearance.
- `URL.hostname` and `URL.origin` show that the browser-compatible parser uses the canonical ASCII hostname.

If a hostname is invalid under the runtime's processing rules, `domainToASCII()` can return an empty string. Node.js/ICU versions and IDNA pipelines can affect edge-case characters; record the runtime version when testing.

### 9.2. Domain allowlist check

Next, create `allowlist-demo.mjs`:

```js
import { domainToASCII } from 'node:url';

const allowedDomain = 'example.com';

function isAllowedUrl(input) {
  try {
    const url = new URL(input);

    // Accept only HTTPS and disallow userinfo that can spoof hostnames.
    if (url.protocol !== 'https:' || url.username || url.password) {
      return false;
    }

    // URL is parsed; normalize hostname per IDNA before comparing.
    const hostname = domainToASCII(url.hostname);
    if (!hostname) return false;

    // Allow exact domain or dot-bounded subdomain.
    return hostname === allowedDomain ||
      hostname.endsWith('.' + allowedDomain);
  } catch {
    return false;
  }
}

const samples = [
  'https://example.com/account',
  'https://api.example.com/v1',
  'https://attacker-example.com/',
  'https://example.com.attacker.net/',
  'http://example.com/',
  'https://user@example.com/',
];

for (const value of samples) {
  console.log(isAllowedUrl(value), value);
}
```

Run:

```bash
node allowlist-demo.mjs
```

Expected output: the root domain and valid subdomains are accepted; `attacker-example.com`, `example.com.attacker.net`, HTTP, and URLs with userinfo are rejected.

**Limitations of this example:** this demonstrates an application hostname allowlist, not a complete SSRF check. If the server connects to user-supplied URLs, add scheme/port allowlists, forbid private/link-local/reserved IPs per policy, resolve DNS and inspect actual IP addresses, re-validate after redirects, handle DNS rebinding, and enforce proxy/network controls. Never simply check the hostname and then allow the server to fetch arbitrary URLs.

### 9.3. Inspect code points of suspicious strings

When two hostnames look alike, print code points to find differing characters:

```js
function inspectCodePoints(value) {
  return Array.from(value, (character) => ({
    character,
    codePoint: 'U+' + character.codePointAt(0)
      .toString(16)
      .toUpperCase()
      .padStart(4, '0'),
  }));
}

console.table(inspectCodePoints('раураl.com'));
console.table(inspectCodePoints('paypal.com'));
```

Compare the `codePoint` column: visually similar characters can belong to completely different Unicode blocks. This is a useful technique when investigating phishing URLs, inspecting domain data in logs, or building input warnings.

## 10. Defense principles when handling IDNs in web applications

1. **Use a standard URL parser:** parse the full URL with the runtime's standard API (such as `new URL()`), not simple regex hostname extraction.
2. **Canonicalize consistently:** use the same IDNA/URL parser pipeline across validation, storage, request generation, and allowlist matching.
3. **Compare canonical ASCII forms:** use the canonical A-label/hostname for access decisions; never compare the Unicode form seen by users.
4. **Enforce clear policy constraints:** validate scheme, hostname, port, userinfo, and redirects; root domain/subdomains must be matched on label boundaries.
5. **Detect homograph signals:** evaluate Unicode scripts, mixed-scripts, and confusables per UTS #39; do not blindly ban all legitimate IDNs.
6. **Display in a controlled manner:** in payment/login confirmation flows, show users the canonical domain or a safely vetted Unicode display; do not rely solely on the browser address bar.
7. **Protect authentication and sessions:** TLS, host-only cookies where suitable, `Secure`, `HttpOnly`, `SameSite`, CSRF tokens, and server-side authorization.
8. **Do not trust client URLs:** backends calling user-supplied URLs must implement SSRF defenses, DNS rebinding protection, redirect abuse prevention, and internal network blocks.
9. **Log both forms when needed:** store the canonical hostname for matching and optionally store the raw input for investigation; ensure logs escape control characters and prevent log injection.
10. **Test cross-platform:** verify behavior against the actual browsers, runtimes, proxies, CDNs, DNS resolvers, and IDNA libraries used by the system.

### How does Punycode relate to browser security controls?

| Mechanism | Relationship with IDN/Punycode |
| --- | --- |
| **SOP / origin** | Canonical hostname is part of the origin; equivalent IDN and A-label can yield the same origin after parsing, whereas a homograph is a different origin |
| **CORS** | The `Origin` header holds the serialized scheme/host/port; the server must compare against a canonical origin allowlist rather than arbitrary Unicode strings |
| **Cookie** | Cookie domains are handled by the browser according to host/domain and cookie rules; do not use display strings to determine cookie scope |
| **CSRF** | Spoofed domains can lead users to send requests to real or fake sites; SameSite does not verify a hostname's brand |
| **XSS** | URLs and navigation data must not enter dangerous HTML/DOM sinks; a valid Unicode domain does not make input trustworthy |
| **CSP / Trusted Types** | Restrict script sources and DOM sinks; do not detect all homograph domains or verify domain ownership |
| **TLS / HSTS** | Protect the connection to a specific hostname; do not prove the domain is affiliated with the user's expected brand |

## 11. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| “Punycode is encryption to protect domains.” | Punycode is merely a reversible ASCII-compatible representation—neither secret nor authenticating. |
| “Domains with `xn--` are definitely malicious.” | Legitimate IDNs also use `xn--` A-labels; evaluate the hostname and context. |
| “A Unicode domain looking like a brand is the same domain.” | Glyph shape does not determine hostname; code points and A-labels can differ. |
| “Valid TLS proves the website belongs to the brand.” | TLS verifies the hostname per certificate; phishing domains can also obtain valid certificates. |
| “Percent-encoding and Punycode are the same.” | Percent-encoding applies to URL components per URL rules; Punycode applies to IDN domain labels. |
| “Lowercasing the hostname is enough.” | Requires URL parsing and IDNA canonicalization, label checks, scheme/port checks, and domain policy. |
| “Converting Unicode to ASCII proves it is safe.” | The A-label is only a representation; allowlists, permissions, and homograph signals still need checking. |
| “Browsers always show Punycode when spoofed characters exist.” | Display policies vary by browser, version, language, and script. |

## 12. Self-assessment questions

**Question 1.** Are `bücher.de` and `xn--bcher-kva.de` two different websites?

**Suggested answer:** They are the corresponding U-label and A-label of the same valid IDN. After the URL parser applies IDNA processing, the canonical hostname is identical.

**Question 2.** Is Punycode a secret encryption algorithm or digital signature?

**Suggested answer:** No. Punycode is an algorithm for representing Unicode in ASCII; it has no secret key, guarantees no integrity, and does not authenticate ownership.

**Question 3.** Why can `раураl.com` enable phishing even when the browser uses HTTPS?

**Suggested answer:** The string contains Cyrillic characters that look nearly identical to Latin letters. TLS can protect the connection to that exact hostname, but does not prove the hostname belongs to PayPal or the brand the user assumes.

**Question 4.** Why should you not use `hostname.endsWith('example.com')` to verify a domain?

**Suggested answer:** `attacker-example.com` also has the suffix `example.com`. You must compare exact matches or suffixes with a `.example.com` label boundary after canonicalization.

**Question 5.** Does Punycode apply to the query `?q=cà phê`?

**Suggested answer:** No. Punycode applies to hostname labels; queries are serialized by the URL parser using appropriate percent-encoding rules.

**Question 6.** An IDN domain has been converted to a valid A-label. Can allowlist checks be skipped?

**Suggested answer:** No. IDNA only normalizes/validates the domain representation; access control still requires hostname, scheme, and port policies, authentication, and authorization.

## References

- RFC 3492 — [Punycode: A Bootstring encoding of Unicode for Internationalized Domain Names in Applications (IDNA)](https://www.rfc-editor.org/rfc/rfc3492).
- RFC 5890 — [IDNA: Definitions and Document Framework](https://www.rfc-editor.org/rfc/rfc5890); RFC 5891 — [IDNA: Protocol](https://www.rfc-editor.org/rfc/rfc5891).
- Unicode — [UTS #46: Unicode IDNA Compatibility Processing](https://unicode.org/reports/tr46/) and [UTS #39: Unicode Security Mechanisms](https://unicode.org/reports/tr39/).
- WHATWG — [URL Standard: Host parsing / domain to ASCII](https://url.spec.whatwg.org/).
- Node.js — [URL API: domainToASCII() and domainToUnicode()](https://nodejs.org/api/url.html).
- OWASP — [Phishing](https://owasp.org/www-community/attacks/Phishing) and [Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).
