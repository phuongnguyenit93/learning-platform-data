# Unicode hostnames — internationalized domain names and security boundaries

> **Chapter:** URLs and Encoding  
> **Objective:** Understand Unicode hostnames (IDNs), distinguish U-labels and A-labels, the roles of IDNA and Punycode, how browsers normalize hostnames when parsing URLs, and domain spoofing risks using lookalike characters. Apply these principles when comparing origins, handling redirects, cookies, TLS, and hostname allowlists.

## 1. Why can hostnames contain Unicode?

Traditional domain names are written using unaccented Latin letters, digits, and ASCII hyphens, such as `shop.example.com`. However, the Internet serves users across many languages, creating a need to enter and view domain names in native scripts:

- `https://bücher.example` — contains the letter `ü`.
- `https://例え.example` — contains Japanese characters.
- `https://пример.example` — contains Cyrillic characters.

These internationalized domain names are called **Internationalized Domain Names (IDNs)**. Browsers must convert and validate hostnames so they work with the DNS system, which transports domain names in ASCII form.

Supporting Unicode helps users remember and access domains in their native languages. However, many characters from different scripts look nearly identical. Attackers can exploit this to create lookalike brand websites, tricking users into entering passwords or making payments.

Therefore, Unicode hostnames are both an **encoding and URL normalization** issue and an **identity verification and anti-spoofing** issue.

## 2. IDN, U-label, and A-label

An IDN hostname can be represented in two forms:

- **U-label:** the human-readable Unicode form, e.g., `bücher`.
- **A-label:** the corresponding ASCII-Compatible Encoding (ACE) form, e.g., `xn--bcher-kva`.

For the example domain:

| Form | Hostname |
| --- | --- |
| Unicode / U-label | `bücher.example` |
| ASCII / A-label | `xn--bcher-kva.example` |

The `xn--` prefix identifies an A-label under IDNA. The remainder is the result of encoding the Unicode label with Punycode per IDNA rules.

**DNS does not need to transmit raw Unicode labels.** When processing a valid IDN, applications convert each Unicode label into an ASCII A-label for use in the corresponding protocols and domain operations. Users may enter a U-label; browsers may display Unicode or Punycode depending on their security policies.

U-label and A-label are two representations of the same valid domain label. They are not two separate websites merely because their character strings differ.

## 3. What Punycode is — and what it is not

**Punycode** is an encoding algorithm used to represent Unicode strings as ASCII strings. IDNA uses Punycode to produce A-labels for internationalized domain labels.

Example:

```text
U-label: bücher
A-label: xn--bcher-kva
```

Punycode allows IDN labels to traverse ASCII-only infrastructure. It is **not secret encryption**, has no key, and does not hide content. Anyone can decode an A-label back to its corresponding Unicode form using an appropriate library.

Punycode is also **not an anti-phishing filter**. It merely converts representation; a hostname with visually deceptive characters can still encode into a valid A-label. Whether a label is IDNA-valid and whether a website is trustworthy are two completely different questions.

JavaScript example using the standard library:

```js
const input = "bücher";
const encoded = new URL("https://" + input + ".example").hostname;

console.log(encoded); // xn--bcher-kva.example
```

In this example, the `URL` API parses the hostname and converts it using the platform's URL algorithm. Do not manually split strings and call a raw Punycode function in place of full IDNA validation rules.

## 4. IDNA, IDNA2008, and UTS #46

**IDNA (Internationalized Domain Names in Applications)** defines how applications process Unicode domain labels for use in DNS and Internet protocols.

Distinguish the following standards/documents:

| Standard / document | Role |
| --- | --- |
| **IDNA2008** | Defines rules for valid characters, contextual checks, and bidi rules for internationalized domains |
| **Unicode UTS #46** | Provides a Unicode compatibility processing mechanism so applications can normalize/map user input before applying IDNA rules |
| **WHATWG URL Standard** | Defines how browsers parse URLs and convert hostnames to ASCII, based on domain-to-ASCII and corresponding IDNA processing |

IDNA2008 does not simply turn arbitrary Unicode characters into Latin letters. It includes conditions on valid code points, contextual rules (*ContextJ/ContextO*), and bidirectional script rules (*bidirectional rules*). Not every arbitrary Unicode label automatically becomes a valid hostname.

UTS #46 provides mapping steps to support user input and compatibility with different Unicode spellings. For example, certain uppercase/lowercase characters, equivalent characters, or Unicode dots can be normalized according to rules. Transitional and nontransitional modes can yield different results for certain special characters.

Modern browsers generally follow the web platform's URL parsing algorithm, which includes converting hostnames to ASCII via IDNA-compatible processing. Server libraries, runtimes, and DNS tools may use different versions or modes.

**Implementation principle:** do not build a custom IDNA implementation with regex, lowercasing, or standalone Punycode. Use maintained URL parsers and IDNA/PSL libraries, and align policies across frontend, backend, reverse proxy, and access control systems.

## 5. Unicode normalization and hostname delimiters

Unicode allows certain characters to be represented by multiple code point sequences. For example, an accented letter can sometimes be represented by:

- A precomposed code point (*precomposed*).
- A base letter plus a combining mark (*combining mark*).

Therefore, hostname processing requires Unicode normalization per IDNA rules, typically involving **Normalization Form C (NFC)**. Do not assume that two visually identical strings will always be accepted or always convert to the same A-label.

Certain Unicode dot characters can also be treated as label separators during mapping, such as:

| Character | Code point | Typical role in mapping |
| --- | --- | --- |
| `.` | U+002E | ASCII full stop |
| `。` | U+3002 | Ideographic full stop |
| `．` | U+FF0E | Fullwidth full stop |
| `｡` | U+FF61 | Halfwidth ideographic full stop |

When processed under the corresponding compatibility rules, these delimiters can be mapped to ASCII dots. This is one reason not to compare hostnames using raw Unicode strings entered by users.

Additionally, IDNA has rules restricting control characters, invalid characters, misplaced combining characters, and bidirectional script cases. **Normalization does not erase every Unicode difference**, nor does it eliminate visually similar characters.

## 6. How browsers normalize hostnames when parsing URLs

When a browser processes a URL, it does not simply grab the text after `https://`. It parses URL syntax, identifying scheme, authority, hostname, port, path, and other components.

Example:

```js
const url = new URL("https://bücher.example/account");

console.log(url.hostname);
// "xn--bcher-kva.example"

console.log(url.origin);
// "https://xn--bcher-kva.example"
```

With the same hostname written as an A-label:

```js
const unicodeURL = new URL("https://bücher.example/profile");
const asciiURL = new URL("https://xn--bcher-kva.example/settings");

console.log(unicodeURL.hostname === asciiURL.hostname); // true
console.log(unicodeURL.origin === asciiURL.origin);     // true
```

Different paths do not change the origin. The standard origin still consists of **scheme + normalized hostname + port**. Default ports are normalized per scheme; hostnames are case-insensitive and IDNs are converted to their corresponding ASCII representations.

This matters when:

- Comparing origins in an allowlist.
- Validating redirect destinations.
- Checking message sources in `postMessage`.
- Setting cookies and determining cookie-receiving hosts.
- Matching hostnames in TLS and HTTP.

**Note:** `new URL()` checks syntax and normalizes URLs; it does not determine whether a hostname belongs to a legitimate brand or has phishing intent. A syntactically valid IDN URL can still be phishing.

## 7. Homograph attacks: domains that look alike but use different characters

A **homograph attack** is a spoofing technique relying on characters that look identical or nearly identical. For instance, the Latin letter `a` and the Cyrillic letter `а` are two distinct code points even though they can look virtually identical in a given font.

A spoofed hostname can replace one or more characters in a brand name with characters from another script. Users look at the address bar and believe they are visiting a familiar website.

Common risk patterns:

1. **Mixed-script:** mixing characters from multiple scripts within the same label, such as Latin and Cyrillic.
2. **Whole-script confusable:** using nearly an entire different script to produce a visual appearance similar to a legitimate domain.
3. **Combining mark abuse:** using combining marks or diacritics to alter visual appearance.
4. **Punctuation confusion:** leveraging dots or separator characters that look similar in certain contexts.
5. **Bidi confusion:** exploiting right-to-left display behavior to mislead users about character ordering or extensions.

Unicode maintains confusables data (*confusables*) and security guidelines such as **Unicode Technical Standard #39 (UTS #39)**. However, confusable detection cannot rely solely on comparing two code point sequences: font, language, locale, and user context all play a role.

Some browsers choose to display the A-label/Punycode instead of Unicode when they detect suspicious signals in a hostname. Display rules vary by browser, version, and context. **Do not assume every browser displays Unicode or warns about every homograph.**

## 8. Punycode does not replace identity verification

Distinguish these four questions:

| Question | Mechanism that answers it |
| --- | --- |
| Can a Unicode hostname be converted to its corresponding ASCII form? | IDNA / Punycode |
| Is the URL valid and what is the normalized origin? | Platform-standard URL parser |
| Is the connection encrypted and does the certificate match the hostname? | TLS and certificate verification |
| Does the website truly belong to the brand the user expects? | Organizational identity, trusted distribution channels, phishing checks, and business context |

TLS verifies that the certificate matches the accessed hostname according to the browser's trust chain. That protects the connection to **that hostname**, but does not prove the hostname is the official website of a brand. An attacker can register a lookalike domain and obtain a valid TLS certificate for that spoofed domain itself.

Therefore, an HTTPS/padlock icon is not sufficient to conclude a website is safe. Users and applications must check exact hostnames, link sources, provider identity, and other anti-phishing signals.

## 9. URL parser and safe origin comparison

Do not validate hostnames by searching for a substring inside a URL:

```js
// Unsafe: can accept spoofed hosts or URLs containing the string in the path.
if (input.includes("example.com")) {
  allowNavigation(input);
}
```

A URL may contain username/password, a different hostname, a different port, or a path containing `example.com`. Parse the URL first, then compare the **exact origin**:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://xn--bcher-kva.example",
]);

function validateDestination(input) {
  const url = new URL(input);

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }

  if (url.username || url.password) {
    throw new Error("Userinfo is not allowed in URL");
  }

  if (!allowedOrigins.has(url.origin)) {
    throw new Error("Origin is not in the allowlist");
  }

  return url;
}
```

This example illustrates a fixed allowlist. In a real system, determine whether relative URLs are permitted, validate ports, handle redirects by tracking the final destination, and enforce the same policy on the server. Do not automatically permit every subdomain merely because they share the same registrable domain.

If business logic permits a set of subdomains, parse the normalized hostname and check exact label boundaries. However, an **explicit origin allowlist** is usually easier to audit. A subdomain could be assigned to another tenant, point to compromised infrastructure, or serve user-controlled content.

## 10. IDNs and web application security layers

Unicode hostnames affect multiple mechanisms:

| Component | Impact of IDN | Handling approach |
| --- | --- | --- |
| **Origin / SOP** | U-labels are normalized to ASCII hostnames during URL parsing; equivalent spellings can share an origin | Use URL parser and compare normalized origins |
| **CORS** | The `Origin` header carries the browser-serialized origin; the server must match strictly | Normalize allowlists with an appropriate library; do not reflect arbitrarily |
| **Cookie** | Cookie hosts/domains can contain IDNs and follow domain matching rules | Use host-only cookies where suitable; avoid overly broad `Domain`; respect public suffixes |
| **TLS** | IDN hostnames must be represented appropriately during lookup and certificate validation | Use standard TLS stacks; do not manually decode/compare display names |
| **Redirect** | Unicode URLs can normalize to an ASCII host different from what a user imagines | Parse URL, check destination scheme and origin, inspect the full redirect chain |
| **CSP / frame policy** | Host sources in policies must match hostnames per URL/CSP syntax | Use explicit sources; inspect actual response headers |
| **Phishing** | Homograph characters can spoof brands in links and UI | Display/verify hostnames clearly, check context, and warn users |

### Origin and Host headers

When a browser sends a request, the `Origin` header (where applicable) represents the initiator's origin in normalized form. HTTP/1.1 uses `Host` to indicate the target authority; HTTP/2 and HTTP/3 use `:authority` in pseudo-headers.

Reverse proxies and backend applications must agree on how hostnames are parsed, normalized, and validated. Avoid situations where one layer checks the U-label while another checks the A-label or processes Unicode differently, causing two layers to treat the request as targeting two different hosts.

Do not trust `Host` or `X-Forwarded-Host` headers merely because a request appears to come from a browser. Proxies should only accept forwarded headers from trusted proxies, and servers must validate the target hostname against an allowed list.

## 11. Handling Unicode hostnames in backend systems

An application accepting URLs from users, tenant configurations, or OAuth callbacks needs a consistent policy:

1. **Parse URLs with standard libraries.** Do not use regex to split scheme/host/port and do not manually percent-decode hostnames.
2. **Normalize IDNs using a chosen mode.** Use a maintained IDNA/UTS #46 library, understanding transitional/nontransitional behavior and input errors.
3. **Compare canonical hostnames.** When making access decisions, compare the normalized origin against an allowlist; do not compare displayed Unicode strings.
4. **Reject ambiguous or invalid inputs.** Do not silently fix a malformed hostname and use it as a security identity unless explicitly specified by business policy.
5. **Synchronize across layers.** Frontend, backend, proxy, cache, logging systems, and SSRF filters must understand hostnames consistently.
6. **Preserve evidence for investigation.** You can safely store the raw input URL for auditing while recording the parsed canonical host; avoid logging sensitive data in queries or userinfo.

### Redirects and SSRF checks

Unicode hostnames also appear in redirect URLs or URLs supplied by users for server-side resource fetching. If the backend only checks the initial string, an IDN variant or subsequent redirect can route the request to an unexpected host.

For server-side URL fetching, in addition to IDNA, validate:

- Allowed schemes, typically HTTPS only if suitable for business logic.
- Target origin/hostname after canonicalization and **after each redirect**.
- DNS resolution results and actual IP addresses, including loopback, private, link-local, and sensitive ranges.
- DNS changes/rebinding between validation time and connection time.
- Ports, proxies, credentials in URLs, and egress policies.

IDNA solves hostname representation; it is not an SSRF prevention mechanism and does not verify that a destination IP is safe.

## 12. Hands-on: observing Unicode and A-labels in DevTools

This experiment uses the `.example` documentation domain. The URL parser can analyze hostnames even if the domain is unregistered or does not resolve in DNS, allowing normalization testing without contacting an external website.

### Step 1 — Open Console

Run:

```js
const samples = [
  "https://bücher.example/path",
  "https://xn--bcher-kva.example/another-path",
];

const parsed = samples.map((value) => {
  const url = new URL(value);
  return {
    input: value,
    hostname: url.hostname,
    origin: url.origin,
    pathname: url.pathname,
  };
});

console.table(parsed);
```

**Expected:** the two URLs have the same canonical hostname and origin, even though the paths and input representations differ.

### Step 2 — Compare origins

```js
const [unicode, ascii] = [
  new URL("https://bücher.example/one"),
  new URL("https://xn--bcher-kva.example/two"),
];

console.log(unicode.hostname === ascii.hostname);
console.log(unicode.origin === ascii.origin);
```

Both comparisons are expected to return `true`. Try changing the scheme to `http` or the port to `8443` to see the origin change. Changing the path does not change the origin.

### Step 3 — Observe invalid inputs and delimiter characters

```js
const inputs = [
  "https://example.com/",
  "https://example。com/",
  "https://example．com/",
];

for (const input of inputs) {
  try {
    const url = new URL(input);
    console.log(input, "=>", url.hostname);
  } catch (error) {
    console.log(input, "=> rejected:", error.name);
  }
}
```

These Unicode delimiter characters can be mapped to ASCII dots per the browser's URL/IDNA rules. Cross-check results across target browsers, as parser versions and display policies may vary.

### Step 4 — Inspect homograph display

You do not need to visit an unknown domain to test. You can use known Unicode and A-label data in an offline environment to observe:

- Which ASCII hostname the parser produces.
- Whether Unicode inspection tools recognize mixed-script labels.
- Which browsers display the A-label and which display Unicode.
- Whether warnings vary by locale or version.

Do not rely on a single browser's display behavior as your sole security standard. The server must still canonicalize and validate hostnames per application policy.

## 13. Design scenario: partner login and callbacks

An application allows administrators to configure a callback URL to receive payment results. The system has a frontend at `https://admin.example.com` and an API at `https://api.example.com`.

If a user enters a Unicode URL that looks like a partner's domain, the application should not merely display the Unicode string and store it as the callback target. A safer workflow:

1. Parse the URL with a standard parser; reject invalid URLs and disallowed schemes.
2. Extract the canonicalized `url.origin` and compare it against a verified list of partner origins.
3. If multiple IDN hostnames are permitted, store both the canonical A-label origin and a vetted display label; never use the display label for access decisions.
4. When sending callback requests, re-verify hostname, DNS/IP, and redirects per business requirements; enforce standard TLS.
5. Clearly display the canonical hostname or a vetted presentation so administrators accurately identify the target.
6. Log the canonical origin and check results without logging tokens or secrets in the URL.

**Do not grant permissions based solely on how a domain name looks.** A valid TLS certificate for an IDN only proves that the connection to that hostname is authenticated under PKI; it does not prove that it is the partner your organization intends to integrate with.

## 14. Common misunderstandings

| Misconception | Correct understanding |
| --- | --- |
| “Punycode is encryption to hide hostnames.” | Punycode is a public encoding that can be decoded back. |
| “An A-label starting with `xn--` is definitely safe.” | The prefix only indicates ACE form; an IDN can still use deceptive characters. |
| “Every Unicode hostname is valid.” | IDNA enforces character, context, and bidi rules; parsers may reject inputs. |
| “Unicode strings that look the same are the same hostname.” | Different code points can create different hostnames despite similar glyphs. |
| “Unicode normalization eliminates homographs.” | Normalization resolves equivalent representations, not all confusables. |
| “HTTPS/padlock proves a website belongs to the real brand.” | TLS verifies hostname and connection, not the intent or brand the user expects. |
| “Checking URLs with includes() is sufficient.” | Parse the URL and compare canonical origin/hostname against an allowlist. |
| “Frontend and backend can pick different IDNA rules.” | Canonicalization differences can cause authorization bugs; align and test them. |
| “Punycode also handles SSRF.” | SSRF also requires checking DNS, IPs, redirects, ports, and egress. |

## 15. Self-check questions

1. How do U-labels and A-labels differ? Why does `xn--` appear in an A-label?
2. What representation problem does Punycode solve, and what security problem does it not solve?
3. Why should IDNA2008 and UTS #46 not be treated as the exact same mapping step?
4. Why can a browser URL parser turn `https://bücher.example` into the hostname `xn--bcher-kva.example`?
5. If two Unicode and Punycode URLs share the same canonical origin, do different paths make their origins different?
6. What difference between code points and glyph appearance does a homograph attack exploit?
7. Does a valid TLS certificate for an IDN prove the website belongs to the official brand?
8. Why should allowlists compare parsed origins rather than searching for substrings in the URL?
9. What additional checks beyond IDNA does a backend fetching user-supplied URLs need to prevent SSRF?

**Takeaway:** Unicode hostnames enable the Internet to support multilingual domains, but require a consistent pipeline from **IDNA and Punycode**, through **URL parsing and canonicalization**, to **origin comparison, TLS verification, and anti-spoofing**. An A-label is the ASCII representation of a valid IDN label; it is not a badge of trustworthiness. Use standard parsers and libraries, compare canonical origins, control redirects, and display hostnames carefully—while remembering that hostname validity and website identity are two separate things.
