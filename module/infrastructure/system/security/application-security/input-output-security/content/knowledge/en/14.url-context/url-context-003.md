# Allowlist Scheme, Host, and Port When Accepting URLs

A syntactically valid URL is not necessarily a URL that the application is allowed to access. If a feature accepts a URL from a user to redirect, load images, call a webhook, or fetch content from another server, the application must explicitly specify the allowed protocols, hostnames, and ports. Checking only whether the URL starts with `https://` or contains a familiar domain name is insufficient.

In untrusted data control, URLs must be parsed and canonicalized before applying an allowlist. The policy must compare components normalized by the parser, then verify access permissions and the actual connection target. For server-side fetches, DNS, IP addresses, redirects, and outbound network paths must also be controlled to prevent SSRF.

## 1. A URL Is a Structured Target

An absolute URL typically takes the form:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

| Component | Meaning | Control to enforce |
|---|---|---|
| Scheme | Protocol or access method such as `https`, `http`, `ftp`, `file` | Allowlist protocols per feature; typically only `https:` when accessing external web services |
| Host | Target domain name or IP address | Match canonicalized hostname against an exact allowlist |
| Port | Service port | Allow only required ports; do not accept every port merely because the scheme is HTTPS |
| Userinfo | Credentials embedded before the `@` sign | Usually reject to avoid confusion and credential leakage |
| Path/query | Resource or parameters on the selected host | Validate against endpoint contract if the feature restricts paths or parameters |

Policies typically need to check the triad of scheme, host, and port. This triad forms the origin in the web model. Two URLs with the same hostname but different schemes or ports can reach different services and be subject to different security policies.

For example, `https://api.example.com/` and `http://api.example.com/` differ in scheme; `https://api.example.com:8443/` differs from the default port. If the application only allows calling a public API over HTTPS on port 443, a matching hostname alone is not enough.

## 2. Parse First, Validate Afterward

Do not use regex or prefix matching on a raw URL to decide the destination. URL strings have many representations and delimiters carry specific meanings. Use the platform's standard URL parser, then inspect the `protocol`, `hostname`, `port`, `username`, and `password` properties separated by the parser.

Unsafe example:

~~~js
if (input.startsWith('https://trusted.example.com')) {
  fetch(input);
}
~~~

This check can accept hosts like `trusted.example.com.attacker.invalid`, or URLs with userinfo that mislead readers about the host. It also fails to handle hostname normalization, ports, or unusual URL forms.

Parse absolute URLs with `new URL(input)` and reject parse errors. If the feature allows relative URLs, resolve them using a fixed base URL configured by the application; do not use the `Host` header or a user-controlled base URL as the trusted root. After resolving, still verify the final origin.

## 3. Scheme Allowlist

The scheme determines how the URL consumer will handle the target. Do not allow every scheme recognized by the parser.

For general web access features, the allowlist typically contains only `https:`. Add `http:` only when there is a clear business need and the corresponding transport risks are accepted. Reject schemes outside the contract, especially schemes that can read local files, launch applications, or trigger special browser behaviors.

Certain schemes require specific consideration:

- `javascript:` can execute code when used in certain browser navigation sinks.
- `data:` can contain embedded content and has semantics depending on where it is used.
- `file:` can point to local files on the machine performing the operation.
- `ftp:` and other schemes can trigger handlers or protocols outside the feature's scope.

Do not rely on a string having a lowercase `https://` prefix. URL parsers normalize schemes, so compare the parsed property such as `url.protocol === 'https:'`. Do not manually decode or modify the scheme before parsing in ways that differ from the actual parser.

## 4. Exact Hostname Allowlist

Hostnames must be compared on DNS boundaries, not arbitrary substrings. An exact host allowlist might contain `api.example.com` and `files.example.com`. If only a single host is allowed, compare by equality after canonicalization.

Do not use:

~~~js
url.hostname.endsWith('example.com')
~~~

That expression can accept `notexample.com`. If the policy allows both the root domain and subdomains, check the dot boundary:

~~~js
function isAllowedSubdomain(host, rootDomain) {
  return host === rootDomain || host.endsWith(`.${rootDomain}`);
}
~~~

Only use wildcard subdomains when the feature truly requires them. You must determine whether the root domain is allowed, whether all subdomain levels are allowed, and whether a subdomain could be controlled by another tenant. If a subdomain can be taken over or pointed to external infrastructure, a broad wildcard can defeat the allowlist.

### Canonicalize Hostnames Before Comparison

Hostnames can appear with uppercase/lowercase letters, Unicode, or a trailing dot denoting a fully qualified domain name. Modern runtime WHATWG URL parsers typically normalize hostnames and convert Unicode domains to IDNA/Punycode-compatible ASCII form. Compare the form returned by the parser against an allowlist canonicalized under the same rules.

One policy may choose to reject hostnames with a trailing dot to avoid multiple representations; another may normalize by stripping exactly one trailing dot before comparison. What matters is that proxies, applications, DNS resolvers, and HTTP client components share the same interpretation. Do not manually strip characters or decode hostnames using regex.

Do not forget IP address forms. If the feature only accepts approved domain names, reject IP literals. If IPs are needed, use a specific address allowlist and normalize IPv4/IPv6 using a trusted networking library. Do not compare IPs using custom string checks because of multiple notations and IPv4-mapped IPv6 addresses.

### Userinfo and Confusing Hostnames

Reject `username:password@host` if the feature does not need credentials in the URL. For example, `https://trusted.example.com@attacker.invalid/` has userinfo before `@`; the actual hostname is `attacker.invalid`.

Also avoid checking hostnames by searching for the string `trusted.example.com` anywhere in the URL. Extract `url.hostname` from the parser and match the entire hostname. Rejecting URLs containing username/password reduces confusion and prevents logging credentials.

## 5. Port and Origin Allowlists

The port determines the target service on the host. HTTPS does not mean every port is trustworthy. A server may run an admin dashboard, database gateway, or internal service on a non-standard port.

For each host, define the set of permitted ports. For example, a public API might only use HTTPS port 443; an internal service might use 8443 per specific configuration. Do not allow the entire port range just to avoid configuration errors.

The WHATWG URL parser may normalize default ports to an empty string. For example, `https://api.example.com:443` typically has `url.port === ''` and `url.origin` as `https://api.example.com`. Therefore, when checking ports, compute the effective port based on the scheme instead of treating `url.port === ''` as missing or port 0.

One way to check is mapping default ports:

~~~js
function effectivePort(url) {
  if (url.port !== '') return Number(url.port);
  if (url.protocol === 'https:') return 443;
  if (url.protocol === 'http:') return 80;
  return null;
}
~~~

If the policy is origin-based, compare the parsed origin against a preconfigured list of origins. An origin encompasses scheme, hostname, and effective port. For more flexible policies, use per-host configuration to specify permitted ports; avoid a global port allowlist that inadvertently allows one host to be accessed over a port meant for another host.

## 6. URL Validation Example in Node.js

The following example allows only two specific HTTPS hostnames, each with its own port list. The example assumes the feature does not accept IP literals, URL userinfo, or relative URLs:

~~~js
import { isIP } from 'node:net';

const allowedPortsByHost = new Map([
  ['api.example.com', new Set([443])],
  ['files.example.com', new Set([443, 8443])],
]);

function validateExternalUrl(input) {
  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error('Invalid absolute URL');
  }

  if (url.protocol !== 'https:') {
    throw new Error('URL scheme is not allowed');
  }

  if (url.username !== '' || url.password !== '') {
    throw new Error('URL userinfo is not allowed');
  }

  const host = url.hostname.toLowerCase();
  const ipLiteral = host.replace(/^\[|\]$/g, '');
  if (isIP(ipLiteral) !== 0) {
    throw new Error('IP literal is not allowed');
  }

  // This policy rejects trailing dots; host config uses ASCII/IDNA form.
  if (host.endsWith('.')) {
    throw new Error('Trailing-dot hostname is not allowed');
  }

  const allowedPorts = allowedPortsByHost.get(host);
  if (!allowedPorts) {
    throw new Error('Hostname is not allowed');
  }

  const port = url.port === '' ? 443 : Number(url.port);
  if (!allowedPorts.has(port)) {
    throw new Error('Port is not allowed');
  }

  return url;
}
~~~

This code illustrates syntactic validation and origin allowlisting at the URL level. It does not by itself prove the IP the server will connect to is safe, does not prevent DNS rebinding, and does not handle redirects. Do not use this function alone as a complete anti-SSRF solution.

If the application requires subdomains, replace equality with a dot-boundary suffix check and test `example.com`, `a.example.com`, `a.b.example.com`, `notexample.com`, and `example.com.attacker.invalid`. If hosts can be tenant-created, consider allowlisting specific hosts rather than wildcards.

## 7. URL Redirects: Validating Every Target

Open redirect occurs when an application accepts a user-controlled redirect URL or path and sends the browser to a disallowed destination. This can be abused in phishing links, login flows, or token issuance processes.

If redirecting within the same application is sufficient, the simplest approach is to accept a relative path against a route allowlist or resolve against a fixed base URL and verify the origin remains the application's origin. Do not accept arbitrary absolute URLs.

If redirecting to certain partner websites is required, parse the URL and check scheme, host, and port using the same allowlist policy before returning `Location`. Do not check only prefixes or domains by substring. After validation, use the parsed/normalized URL as the redirect value.

Every subsequent redirect from the target service must also be checked if the application automatically follows redirects server-side. Do not allow an approved host to redirect to an internal address or another off-allowlist host.

## 8. Server-Side Fetch and SSRF: An Allowed Hostname Is Not Enough

Server-side request forgery (SSRF) occurs when an attacker tricks a server into sending a request to a destination they do not have direct permission to access. Even a hostname on an allowlist can pose a risk if its DNS resolves to an internal address, or if DNS records change between check time and connection time.

When a server performs a fetch, additional control layers are required:

1. Allow only schemes and hostnames on the allowlist; verify ports per target service.
2. Resolve DNS using a trusted resolver and inspect all returned A/AAAA addresses.
3. Reject loopback, private, link-local, unspecified, multicast, and disallowed reserved ranges; use a maintained IP classification library rather than a hand-rolled incomplete list.
4. If the feature only accesses the public Internet, also reject approved hostnames that resolve to internal or special-use IPs.
5. Connect to a verified IP address (pin the DNS result) while still verifying the TLS certificate and SNI against the original hostname.
6. Disable automatic redirect following or re-validate scheme, host, port, and DNS/IP on every hop; limit hop counts and detect loops.
7. Place egress firewall or proxy policies to block internal networks and metadata endpoints at the network layer.

Do not resolve the hostname merely to check it and then let the HTTP client resolve it again. Attackers can exploit DNS rebinding: the check sees a public IP, while the subsequent connection gets an internal IP. Use the verified DNS result for the actual connection or enforce equivalent network controls.

If using an outbound proxy, verify where the proxy resolves hostnames and where IP policies are enforced. Application-level checks can become ineffective if the proxy re-resolves or follows redirects automatically without applying the same allowlist.

### Pseudocode for Server-Side Fetch

~~~text
parse URL
validate scheme + exact host + allowed port
reject userinfo and unsupported IP literals
resolve all A/AAAA records
reject any address outside the permitted IP policy
connect using a vetted/pinned address and verify TLS for original host
disable automatic redirects
for each redirect:
    resolve relative Location against current URL
    repeat URL and DNS/IP validation
stop after a small configured hop limit
~~~

For an approved internal service, do not broaden the allowlist to the entire private range. Allow the exact hostname, port, and IP/subnet of that service, while restricting routes and service account permissions.

## 9. Canonicalization and Parser Differentials

An allowlist is only trustworthy when all layers interpret URLs the same way. Reverse proxies, WAFs, frameworks, URL parsers, DNS resolvers, and HTTP clients can behave differently regarding Unicode hostnames, trailing dots, special IPv4 formats, backslashes, percent encoding, or default ports.

Principles to apply:

- Parse using standard libraries; do not split URLs with regex.
- Compare hostnames after IDNA/canonicalization under a single rule.
- Explicitly define how trailing dots and IP literals are handled.
- Use effective ports after computing default ports.
- Do not decode hostnames/paths multiple times or inconsistently across layers.
- Reject ambiguous, malformed URLs or those with unsupported components.
- Ensure the component making the actual connection uses the exact validated destination.

Canonicalization does not replace validation. A URL parser can turn a string into a valid URL, yet that URL's scheme, host, or port may still be disallowed.

## 10. Common Design Mistakes

| Mistake | Risk | Proper handling |
|---|---|---|
| Checking only that the URL starts with `https://` | No control over actual hostname and port | Parse the URL and validate each component |
| Using `includes('trusted.example')` | Accepts spoofed hostnames or confusing userinfo | Compare full `hostname` against an allowlist |
| Using `endsWith('example.com')` | Can accept `notexample.com` | Use equality or dot-boundary suffix |
| Accepting all ports over HTTPS | Can reach unauthorized services on the host | Allowlist ports per host or origin |
| Assuming URL parser equals safe URL | Valid URLs can still have dangerous scheme/host/port | Run validation and authorization after canonicalization |
| Allowing URL userinfo | Misleads about host, leaks credentials in logs and UI | Reject username/password if unnecessary |
| Checking DNS then letting client re-resolve | DNS rebinding can switch the IP at connection time | Pin verified addresses or enforce egress controls |
| Following redirects automatically | An approved host can forward to an internal target | Disable following or validate every hop |
| Checking only host without checking IP | Host can resolve to loopback/private/link-local | Inspect A/AAAA records and actual destination IPs |

## 11. Implementation and Testing Checklist

- [ ] Determine whether the URL-accepting feature is a client-side redirect or a server-side fetch; the two have different risks.
- [ ] Parse URLs with a standard parser and reject malformed URLs or out-of-contract relative URLs.
- [ ] Allowlist specific schemes; allow only `https:` if required by the feature.
- [ ] Match canonicalized hostnames via equality or DNS-boundary suffix.
- [ ] Define handling for IDNA/Punycode, trailing dots, Unicode hostnames, and IP literals.
- [ ] Reject userinfo if embedded authentication is not required.
- [ ] Allowlist ports per host; handle scheme default ports properly.
- [ ] For redirects, validate the final destination URL and every hop followed by the server.
- [ ] For SSRF, check all A/AAAA records, block special IPs, pin DNS results, and verify TLS by hostname.
- [ ] Configure outbound firewall/proxy policies to restrict internal network and metadata service access.
- [ ] Test `http`, `https`, `javascript`, `data`, `file`, URLs with userinfo, spoofed hosts, subdomains, unusual ports, and default ports.
- [ ] Test Unicode hostnames, Punycode, trailing dots, IPv4/IPv6, IPv4-mapped IPv6, and multi-record DNS responses.
- [ ] Test redirects to other hosts, redirects to internal IPs, changing DNS, and redirect loops.
- [ ] Log allow/deny decisions and parsed origins; do not log credentials or tokens in URLs.

Allowlisting scheme, host, and port must be applied to parsed and canonicalized URLs, with clear policies per feature. For redirects, what matters is the destination the browser receives; for server-side fetches, you must also verify the IP address the server actually connects to and inspect every redirect. Combining component-level allowlists, DNS/IP validation, and network egress controls prevents untrusted URLs from becoming access paths to unintended services.
