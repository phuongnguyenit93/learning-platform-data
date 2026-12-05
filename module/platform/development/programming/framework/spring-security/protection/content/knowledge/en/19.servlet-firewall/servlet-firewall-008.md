# Header Name, Header Value, and Character Constraints

## 1. Why does the firewall need to inspect HTTP header names and values?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we examine Spring Security's HTTP defense boundaries: `HttpFirewall`, `SecurityFilterChain` selection, authentication, authorization, CSRF, CORS, security headers, CSP, HSTS, and session protection. Those mechanisms address different concerns yet share a common requirement: **the request processed by the application must be interpreted consistently and reliably**.

HTTP headers carry many kinds of data:

```http
GET /api/orders/42 HTTP/1.1
Host: app.example.test
Accept: application/json
Origin: https://ui.example.test
Authorization: Bearer example-access-token
X-Request-Id: 7f3a91
```

Header names such as `Host`, `Origin`, `Authorization`, or `X-Request-Id` follow their own syntax; header values may contain spaces, delimiters, parameters, tokens, or format-specific strings. If a header name or value contains **control characters**, **undefined Unicode characters**, or content incompatible with parsers/logging, HTTP layers can interpret them differently.

Spring Security Servlet's `StrictHttpFirewall` provides two important configuration hooks:

- `setAllowedHeaderNames(Predicate<String>)`: determines which **header names** are accepted.
- `setAllowedHeaderValues(Predicate<String>)`: determines which **header values** are accepted.

In many modern Spring Security releases, the default predicates reject control characters and unassigned Unicode characters; some versions make an exception for **horizontal tab in header values**. This adds a request inspection layer after the Servlet HTTP parser, yet **does not replace the HTTP parser, business validation, trusted proxy management, or authorization**.

One crucial detail: **header name/value checks in `StrictHttpFirewall` may run lazily when `FirewalledRequest` reads or iterates headers**, rather than scanning every header during `getFirewalledRequest(...)`. Therefore, never conclude a request has all valid headers merely because the firewall created the wrapper without throwing.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **HTTP header field names** from **field values** under HTTP semantics.
2. Explain `StrictHttpFirewall`'s default predicates and the limits of Java `String`-based inspection.
3. Understand when `getHeader`, `getHeaders`, and `getHeaderNames` can trigger `RequestRejectedException`.
4. Distinguish HTTP name token characters, spaces, HTAB, CR, LF, Unicode code points, and control characters.
5. Configure `setAllowedHeaderNames`/`setAllowedHeaderValues` intentionally while preserving existing safety rules.
6. Avoid equating *valid characters* with a *trustworthy header value*; recognize risks from `Host`, `Origin`, `Forwarded`, `Authorization`, and `Cookie`.
7. Write unit tests, MockMvc tests, and verifications through an HTTP server/proxy.
8. Diagnose requests rejected at the Servlet container, firewall, CORS, authentication, or application validation.
9. Distinguish Servlet APIs from the firewall on Reactive/WebFlux.

## 2. Header field names and field values do not share the same grammar

An ordinary HTTP/1.1 header line has the conceptual form:

```text
field-name ":" OWS field-value OWS
```

`OWS` is *optional whitespace* in HTTP grammar. The **name** identifies the header field, whereas the **value** carries data governed by that field's own syntax.

Examples:

```http
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
If-None-Match: "abc123"
X-Request-Id: rq-2026-0042
```

### 2.1. A header name is a token, not arbitrary Unicode

Under HTTP Semantics (RFC 9110), **field names** follow `token` syntax using a defined ASCII character set. Typical permitted punctuation includes:

```text
! # $ % & ' * + - . ^ _ ` | ~
```

along with letters `A-Z`, `a-z` and digits `0-9`. In the snippet above, the backtick (U+0060) belongs to `tchar`; it is an HTTP field-name character, not a Markdown delimiter.

Common names:

```text
Host
Content-Type
X-Request-Id
If-None-Match
Sec-Fetch-Site
X_Custom_Header
```

Names containing spaces, literal colons, CR, or LF **do not belong to standard field-name syntax**. For example, `X Request Id` is not a valid HTTP field name per RFC.

However, **proxies may impose extra policies**: for instance, a proxy under certain settings will not forward headers containing underscores even though underscore is valid in `token`. Thus "valid HTTP grammar" and "accepted by all infrastructure" remain two separate questions.

### 2.2. Header values may contain spaces and delimiters

`Content-Type: application/json; charset=utf-8` contains `;`, `=`, `/`, and spaces in its **value**; this is normal structure. A global rule banning `;` in all header values would break many legitimate headers, even if the original goal was only checking a custom header.

Examples:

| Header | Illustrative value | Meaning |
| --- | --- | --- |
| `Accept` | `application/json, text/plain;q=0.9` | Media range list, commas, semicolons. |
| `Content-Type` | `application/json; charset=utf-8` | Media type and parameters. |
| `Authorization` | `Bearer eyJ...` | Scheme and credentials token. |
| `Cookie` | `sid=abc; theme=dark` | Multiple cookie pairs. |
| `Origin` | `https://ui.example.test` | Caller origin in CORS. |
| `If-None-Match` | `"etag-42"` | Entity tag for conditional requests. |
| `User-Agent` | `ExampleClient/2.0 (demo)` | Client product information. |
| `X-Request-Id` | `req-4ca9` | System-defined correlation identifier. |

Because **value** grammar varies per field, `StrictHttpFirewall` serves only as a **baseline check of acceptable characters**; the application must still parse and validate each field for its purpose.

### 2.3. Header names are case-insensitive

Under HTTP semantics, `Content-Type` and `content-type` refer to the exact same field name. Never write a header-name allowlist using case-sensitive matching and accidentally block legitimate clients.

For example, if a custom header check looks for `X-Client-Mode`:

```java
// Illustrates matching one header by name, not a firewall policy.
boolean isClientModeHeader =
    "X-Client-Mode".equalsIgnoreCase(headerName);
```

Never enforce a rule accepting only exact casing `X-Client-Mode` in a global firewall policy when HTTP/2 requires header field names on the wire to be lowercase.

## 3. Parser boundary: the Servlet app does not see raw wire bytes

`StrictHttpFirewall` processes `HttpServletRequest` **after** an HTTP server and Servlet container have already parsed the request.

```mermaid
flowchart TD
    A["Client sends HTTP/1.1 or HTTP/2"] --> B["CDN / gateway / reverse proxy"]
    B --> C["Tomcat, Jetty, or Undertow HTTP parser"]
    C --> D{"Request valid at parser layer?"}
    D -->|No| R["HTTP error from proxy/container"]
    D -->|Yes| E["HttpServletRequest"]
    E --> F["DelegatingFilterProxy"]
    F --> G["FilterChainProxy"]
    G --> H["StrictHttpFirewall: method/path/host; wraps request"]
    H --> I["Select SecurityFilterChain"]
    I --> J["Filters/handlers read headers via FirewalledRequest"]
    J --> K["Header name/value predicate may run on read"]
    K --> L["Controller / service"]
    R --> M["Client observes response"]
    L --> M
```

There are three distinct boundaries:

1. **On-wire HTTP bytes/frames:** syntax, header compression, request framing, header block size, and protocol limits.
2. **Servlet API:** `getHeader`/`getHeaders`/`getHeaderNames` return `String` or `Enumeration<String>` after the parser/connector.
3. **Spring Security firewall wrapper:** adds policy over the request representation exposed by Servlet.

A request containing invalid characters may receive `400` from NGINX or Tomcat **before Java receives it**. Conversely, a `MockHttpServletRequest` can hold abnormal header names/values that a real HTTP server would never let through.

### 3.1. How do HTTP/2 and HTTP/3 differ?

HTTP/2 and HTTP/3 use different framing and header field representations than HTTP/1.1. In HTTP/2, field names on the wire must be lowercase; pseudo-headers such as `:method`, `:path`, and `:authority` carry special control metadata.

**Never add pseudo-headers like `:method` to Servlet's `setAllowedHeaderNames` treating them as ordinary application header fields.** The HTTP server handles pseudo-headers at the protocol layer and exposes the corresponding `HttpServletRequest`.

Constraints like HTTP/2 header-list size, compression handling, pseudo-header ordering, or framing attacks cannot be solved solely by two Java `Predicate<String>` instances.

### 3.2. Layers may normalize or reject headers differently

A gateway may strip a header, normalize names, merge multiple values, or inject forwarded headers before forwarding upstream. Therefore testing must confirm **the headers that actually reach the backend**, not just what the client thought it sent.

Some HTTP libraries also reject CR/LF in values at request-build time. Never try to bypass client libraries with malformed requests outside an authorized test environment.

## 4. How does `StrictHttpFirewall` check headers?

`StrictHttpFirewall` is a Spring Security Servlet `HttpFirewall` implementation. It is typically invoked by `FilterChainProxy` **before selecting `SecurityFilterChain`** to inspect method, URL, and host and produce a `FirewalledRequest`.

However, **header name/value** checks have a distinct behavior: `FirewalledRequest` overrides header-reading operations and applies predicates when the data is accessed.

### 4.1. Core APIs

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

firewall.setAllowedHeaderNames(namePredicate);
firewall.setAllowedHeaderValues(valuePredicate);
```

The parameters are `Predicate<String>`. Each predicate decides whether a `String` is allowed:

- `test(value) == true`: accepted by the predicate.
- `test(value) == false`: firewall can throw `RequestRejectedException` when the header is accessed through the wrapper.
- Returning `true` does not prove a header's syntax/semantics are valid; it only satisfies **that predicate**.

**Do not confuse with `setAllowedParameterNames` and `setAllowedParameterValues`**: those two APIs govern request parameters, not HTTP headers.

### 4.2. Lazy inspection on read: a detail many docs miss

In modern Spring Security versions, `StrictHttpFirewall` exhibits corresponding behavior:

| Operation on `FirewalledRequest` | Type of check |
| --- | --- |
| `getHeader("X-Id")` | Checks the **requested name**, then checks the **returned value** if present. |
| `getHeaders("X-Id")` | Checks name; each value is checked **as the Enumeration yields elements**. |
| `getHeaderNames()` | Names are checked **as the Enumeration yields each element**. |
| `getIntHeader(name)` / `getDateHeader(name)` | Checks name; Servlet API converts value per its semantics. |
| `getFirewalledRequest(request)` | Checks method/path/host and returns wrapper; **do not assume all headers were scanned**. |

Conceptual example:

```java
FirewalledRequest safe =
    firewall.getFirewalledRequest(originalRequest);

// The following read operations can trigger header checks:
String requestId = safe.getHeader("X-Request-Id");

Enumeration<String> allNames = safe.getHeaderNames();
while (allNames.hasMoreElements()) {
    String name = allNames.nextElement();
    // Name was checked when returned by the corresponding wrapper.
}
```

Exact details can vary across versions. Remember that **a request carrying a bad header that the application never reads is not necessarily rejected by `StrictHttpFirewall` simply because the wrapper was created**. Additionally, many invalid headers are blocked earlier by the parser.

### 4.3. Multiple values with the same name

`getHeader("X-Test")` normally returns the first value, whereas `getHeaders("X-Test")` iterates all values. When the same header name appears multiple times, checking only the first value does not prove remaining values were validated by the same code path.

Example:

```text
X-Demo: first
X-Demo: second
```

Some HTTP headers allow folding multiple values into a list; others have special rules like `Set-Cookie` on **responses**. Never merge `Authorization`, `Content-Length`, or `Host` arbitrarily. Framing/authority fields must be handled by the HTTP server per protocol rules.

### 4.4. Security chain matchers may read headers before controllers

If a `RequestMatcher` inspects `Origin`, `User-Agent`, or a custom header, reading that header via the wrapper can trigger `RequestRejectedException` **during chain selection**, before `AuthorizationFilter`.

In another scenario, a header is only read by `@RequestHeader` in a controller after authorization, so rejection occurs later. Two requests with the same invalid header can take different paths depending on whether code reads that header.

This is why you must **test the actual code path**, not just confirm `getFirewalledRequest(...)` returns an object.

## 5. Default: assigned Unicode characters and non-control

According to Spring Security Reference/Javadoc for `StrictHttpFirewall`, the default constraints for **header names** and **header values** reject unassigned characters and ISO control characters.

In modern sources, defaults are expressed via predicates using Unicode classes such as `\p{IsAssigned}` and `\p{IsControl}`. Some versions allow **HTAB** (U+0009) in header **values** while disallowing it in header **names**, matching the fact that HTTP field values may contain contextual horizontal whitespace.

Distinguish three layers of rules:

1. **HTTP field-name grammar** (RFC 9110): name is an ASCII token using the `tchar` set.
2. **Servlet container parser**: checks HTTP syntax at the server layer.
3. **`StrictHttpFirewall` predicates**: Java `String` filter after the parser.

**Do not claim the firewall's default predicate is a complete RFC 9110 parser.** It can allow an "assigned, non-control" Unicode code point even if that header name violates ASCII token grammar, if the parser did not block it first. Conversely, the HTTP parser can reject wire bytes the firewall never sees.

### 5.1. Character groups to understand

| Character/group | In header name | In header value | Notes |
| --- | --- | --- | --- |
| ASCII letters and digits | Valid in `token` | Valid per field syntax | Most common group. |
| `-` and `_` | Part of `tchar` | Can appear | Proxies may enforce separate policies on underscores. |
| `:` | Invalid in ordinary field names | Can appear in URLs/times/schemes | HTTP/2 pseudo-headers are a separate protocol construct, not app field names. |
| Space `SP` | Not in header name token | Often valid in field values per field syntax | Avoid unnecessary surrounding whitespace. |
| Tab `HTAB` | Not in header name token | Accepted in values in some implementations/policies | Do not insert tabs arbitrarily into data. |
| `CR` (U+000D), `LF` (U+000A) | Invalid | Disallowed in normal field values | Related to header splitting/obs-fold and parser ambiguity. |
| NUL U+0000, ESC U+001B | Invalid | Must be rejected | Control characters. |
| Unassigned Unicode | Not in RFC field-name token | Default firewall typically rejects | Java `String` and code point semantics. |
| Assigned non-ASCII Unicode | Not in RFC field-name token | Acceptance depends on parser/encoding and field-specific syntax | Do not assume `IsAssigned` implies valid on-wire. |

### 5.2. Case-insensitive names, case-sensitive values when required by protocol

Field names are case-insensitive; **field values have no single universal comparison rule**. For example, bearer tokens, ETags, and resource identifiers can be case-sensitive, whereas some other protocol tokens have their own rules.

Therefore, never lowercase **all header values** for comparison or logging, especially `Authorization` and HMAC signatures.

### 5.3. Do not use Unicode normalization as an ad-hoc header fix

A header name containing a lookalike `A` or similar separator should not be "fixed" with Unicode normalization before evaluating security rules. Header field names are ASCII tokens; applications should use **clearly defined canonical names** and let the parser/firewall reject out-of-contract representations.

For business values containing Unicode, validate inside a field-specific parser rather than "replacing unknown characters with question marks" and trusting the mutated data.

## 6. CR, LF, and header injection: an important boundary

`CR` is carriage return (U+000D), `LF` is line feed (U+000A). In traditional HTTP/1.x, `CRLF` is the line delimiter. If a component lets these control sequences enter unsafe header construction or handling, **header injection**, **response splitting**, or log ambiguity can result.

Illustrative string *inside a Java String*, not a valid request to send across the Internet:

```java
String unsafeValue = "request-42\r\nX-Injected: yes";
```

In a mock Servlet request, that value can be placed directly into a header to test `StrictHttpFirewall`. On the wire, many HTTP clients, reverse proxies, and Servlet containers reject it before Spring Security runs.

### 6.1. Header names containing CR/LF

```java
String invalidName = "X-Request-Id\nFake-Header";
```

Such a name violates HTTP token grammar and the firewall's default predicate. Constructing a `MockHttpServletRequest` with this name and iterating `getHeaderNames()` on `FirewalledRequest` proves rejection in Java. Yet a real HTTP server will almost certainly never construct an `HttpServletRequest` for such a header field name.

### 6.2. Header values containing CR/LF

```java
String invalidValue = "trace-42\r\nInjected: yes";
```

`StrictHttpFirewall` typically rejects these control chars when the header value is read through the wrapper. Never check only `getFirewalledRequest(...)` and conclude the value was rejected; tests must **actually call `getHeader(...)` or iterate `getHeaders(...)`**.

### 6.3. OBS-FOLD and HTTP parsers

Modern HTTP rules discourage/disallow legacy `obs-fold` line folding in inappropriate contexts. Server layers may reject or handle it differently by protocol/version. Spring Security is not the primary HTTP parser responsible for parsing on-wire CRLF.

Proper defense is **standards-compliant parsers + firewall predicates + never reflecting untrusted data recklessly into response headers**. Do not treat a Java predicate as stopping every form of HTTP request smuggling or response splitting.

### 6.4. Why not disable checking with `value -> true`?

Some legacy applications want to "accept everything for compatibility":

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// ANTI-PATTERN if intended solely to silence all header errors:
// firewall.setAllowedHeaderNames(name -> true);
// firewall.setAllowedHeaderValues(value -> true);
```

Disabling predicates like this removes the firewall's ability to block names/values containing control characters that it sees. That is a broad change requiring a very specific threat model; **never use it as a production default**.

Even when parsers usually block CRLF, mock tests, filter wrappers, or legacy apps can construct/forward headers unexpectedly. Preserving defense in depth is better.

## 7. Defaults are not a business allowlist for `Host` or `Origin`

A header value having **allowed characters** does not mean it is **trusted**. Understand several headers with specific security implications.

### 7.1. `Host` and trusted hostnames

A client can send:

```http
Host: attacker.example
```

The string `attacker.example` contains only ordinary characters; it passes the default **header value** predicate. Yet the application might only serve `app.example.test` and must never use an arbitrary `Host` to build redirects, absolute URLs, callbacks, or password-reset links.

Spring Security `StrictHttpFirewall` provides **`setAllowedHostnames(Predicate<String>)`** to enforce hostname rules, while still requiring trusted host/proxy configuration at ingress and server.

Example:

```java
import java.util.Locale;
import java.util.Set;
import org.springframework.security.web.firewall.StrictHttpFirewall;

StrictHttpFirewall firewall = new StrictHttpFirewall();

Set<String> approvedHosts = Set.of(
    "app.example.test", "localhost");

firewall.setAllowedHostnames(host ->
    host != null
        && approvedHosts.contains(
            host.toLowerCase(Locale.ROOT)));
```

This is an **illustrative sample**. In production, consider how `getServerName()` reflects Host, trusted forwarding, internal upstream hostnames, IDN, ports, and environment-specific aliases. Do not assume this single predicate replaces the entire host-header trust boundary.

### 7.2. `Origin` and CORS

`Origin: https://evil.example` has valid character syntax, yet the application's CORS policy may **disallow** that origin.

- `StrictHttpFirewall` predicates check **characters** in header values per policy.
- CORS configuration checks the **cross-origin source** and requested headers/methods.
- Authentication/authorization checks **identity and permissions**.

Never fix a CORS failure with `setAllowedHeaderValues(value -> true)`; the two decisions are completely separate.

### 7.3. `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto`

Forwarded headers can describe client scheme/host/remote IP from a proxy. Yet if any Internet client can supply them and the application trusts them, redirects, `Secure` cookies, HSTS, callback URLs, or audits can be subverted.

Example:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
```

Both values have valid characters. **That does not prove they came from a trusted proxy.** Configure ingress to strip or overwrite client-supplied forwarded headers, and enable forwarded-header processing only within an explicit trust boundary.

### 7.4. `Authorization` and `Cookie`

`Authorization` and `Cookie` typically hold sensitive data. The firewall's default predicates do not validate JWTs, signatures, session IDs, cookie expiration, or credential validity.

For bearer tokens, Spring Security authentication providers/filters handle token semantics at the appropriate steps. For session cookies, session management, CSRF, and cookie attributes (`Secure`, `HttpOnly`, `SameSite`) carry separate duties.

**Never log raw `Authorization` or `Cookie`** when debugging a firewall-rejected request; especially never dump the entire header map just to inspect characters.

## 8. Request headers and response security headers go in opposite directions

This lesson covers **header names/values in incoming HTTP requests** from clients. Meanwhile:

- `Content-Security-Policy` (CSP)
- `Strict-Transport-Security` (HSTS)
- `X-Content-Type-Options`
- `X-Frame-Options`
- `Referrer-Policy`
- `Access-Control-Allow-Origin`

are **response headers** typically emitted to browsers by Spring Security, MVC, or a reverse proxy.

`StrictHttpFirewall#setAllowedHeaderValues` **is not an API for setting CSP/HSTS**. When an application adds CSP, it uses response header writers/`headers(...)` or an appropriate response layer, not input predicates.

Similarly, a request carrying CRLF in a header may be rejected very early, so the error response **bypasses `HeaderWriterFilter`**. Error responses lacking CSP/HSTS do not prove the firewall malfunctioned. If the organization requires baseline security headers on all public error responses, identify which layer emits the response and configure policy there.

## 9. Configuring `setAllowedHeaderNames`: widening or tightening must be deliberate

For many applications, **keeping the default** is sufficient. When a stricter policy for header names is needed, **compose** with the existing constraint instead of replacing it with an "always true" predicate.

### 9.1. Example tightening header names to RFC `token`

The snippet below illustrates a stricter predicate: accepting only header names matching ASCII `token`, while keeping `StrictHttpFirewall`'s default predicate if the version provides the corresponding public constant.

```java
import java.util.regex.Pattern;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class HeaderNameFirewallConfig {

    // RFC 9110 tchar: ! # $ % & ' * + - . ^ _ ` | ~, letters and digits.
    private static final Pattern FIELD_NAME_TOKEN = Pattern.compile(
        "[!#$%&'*+.^_`|~0-9A-Za-z-]+");

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            firewall.setAllowedHeaderNames(
                StrictHttpFirewall.ALLOWED_HEADER_NAMES.and(
                    name -> FIELD_NAME_TOKEN.matcher(name).matches()));

            web.httpFirewall(firewall);
        };
    }
}
```

After resolving any Markdown syntax, the backtick inside the regex is a literal character in `tchar`. This is a **constraint-tightening pattern**, not something every application must add. Container HTTP parsers usually already enforce field-name rules; tightening at the firewall only adds an in-Java safeguard.

**Version note:** `StrictHttpFirewall.ALLOWED_HEADER_NAMES` is a public predicate in modern releases; check the Javadoc for your exact Spring Security version before copying. If your version lacks this constant, keep the default rather than assuming an API that does not exist.

### 9.2. Do not write an allowlist containing only headers you know

Incorrect example:

```java
// RISK: can reject Host, Accept, Cookie, Authorization,
// CORS preflight headers, tracing headers, or HTTP-client-added headers.
firewall.setAllowedHeaderNames(
    name -> "X-My-Header".equalsIgnoreCase(name));
```

The predicate applies at the **firewall level to all read headers**, not solely application-designed headers. An allowlist containing only `X-My-Header` can break legitimate requests from browsers, load balancers, and monitoring.

If you only want to restrict **values of a custom header**, parse and validate that field separately in the controller, business filter, or service.

### 9.3. HTTP field names across protocols

In HTTP/2, field names on the wire must be lowercase, while `Servlet` abstracts the request after parsing. Requiring "only uppercase X-..." in `setAllowedHeaderNames` can reject valid HTTP/2 browsers. A safe field-name predicate should **not impose casing restrictions** contrary to HTTP semantics.

## 10. `setAllowedHeaderValues`: global value predicates have limits

`setAllowedHeaderValues(Predicate<String>)` receives only the **value**, without the corresponding header name. Thus it fits rules **common to all header values** (e.g., no control characters), not rules like "`X-Client-Mode` may only be `summary` or `full`".

### 10.1. Why not match values against a narrow list?

Anti-pattern:

```java
// DO NOT use: applies to every header, from Authorization to Accept.
firewall.setAllowedHeaderValues(
    value -> "summary".equals(value) || "full".equals(value));
```

It will reject `Accept: application/json`, `Content-Type: application/json`, `Authorization: Bearer ...`, and countless normal values as soon as they are read.

### 10.2. When tightening globally, preserve the default predicate

An example to use only when the organization has a **genuine global policy** and has verified compatibility:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

firewall.setAllowedHeaderValues(
    StrictHttpFirewall.ALLOWED_HEADER_VALUES.and(
        value -> value.length() <= 16_384));
```

This is a **value length limit measured in Java characters**, not wire HTTP bytes. It can affect authorization tokens, cookies, and large business headers. In most systems, byte **header size/count** limits belong at the gateway/HTTP server with proper budgets and error handling.

Do not ship this by default without a requirement and regression tests. More importantly, verify `ALLOWED_HEADER_VALUES` exists in your version before using it.

### 10.3. Header-specific rules like `X-Client-Mode` belong at the application layer

```java
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class ModeController {

    private static final Set<String> ALLOWED =
        Set.of("summary", "full");

    @GetMapping("/api/view")
    String view(
            @RequestHeader(name = "X-Client-Mode", required = false)
            String mode) {

        String selected = (mode == null) ? "summary" : mode;

        if (!ALLOWED.contains(selected)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid X-Client-Mode");
        }

        return selected;
    }
}
```

This is far cleaner than setting `summary/full` as allowed values **for every header**. It still needs authentication/authorization and input validation fitting the route. If the controller accepts duplicate `X-Client-Mode` values, define how they are handled; never assume taking only the first value is safe.

### 10.4. Header values span many grammars

`Accept` uses media ranges, `If-Match` uses entity tags, `Authorization` uses authentication schemes, and `Cookie` uses cookie grammar. No single global predicate can replace all these parsers. The firewall checks only **general character acceptability**.

## 11. A complete configuration keeping the default firewall

In a Spring Security Servlet application, often no custom firewall is needed. If infrastructure requires restricting header names to ASCII tokens, you can use `WebSecurityCustomizer` as in section 9 while leaving URL/method/host checks at defaults.

Separate security chain example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HeaderDemoSecurityConfig {

    @Bean
    SecurityFilterChain headerDemoChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        // Do not disable CSRF, CORS, or default security headers
        // just to let an abnormal header through.
        return http.build();
    }
}
```

In production, inspect CORS, sessions, authentication mechanisms, CSRF protection, and response headers against the service threat model. Examples are pedagogical and must not blindly replace existing security chains.

### 11.1. Why not add a filter inside the chain and call it HttpFirewall?

`HttpSecurity.addFilterBefore(...)` inserts a security filter into **an already selected chain**. `HttpFirewall` is used by `FilterChainProxy` **before chain selection**. Hence a custom filter inside a chain cannot replace firewall request checking.

If an application wants to validate a **specific business header** before handlers run, a business filter/controller validator may fit; yet understand its position and scope **differ** from `StrictHttpFirewall`.

### 11.2. Do not relax Unicode/control characters just to keep a broken old client happy

If a client sends a header value containing NUL or CR/LF, the right fix is usually **fixing client encoding/protocol** rather than writing a predicate accepting all characters. If a field needs multi-line data, use a request body with a proper content type and schema instead of stuffing raw newlines into headers.

## 12. JUnit unit tests: starting with a valid request and header

Unit tests calling `StrictHttpFirewall` directly isolate firewall behavior from the Servlet container. The following examples use Spring Security Servlet 6.x+, Spring Test, and JUnit 5.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;

class HeaderFirewallUnitTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest request() {
        var request = new MockHttpServletRequest("GET", "/api/view");
        request.setServletPath("/api/view");
        return request;
    }

    @Test
    void acceptsSimpleHeaderNameAndValue() {
        var request = request();
        request.addHeader("X-Request-Id", "req-42");

        FirewalledRequest safe =
            firewall.getFirewalledRequest(request);

        assertEquals("req-42", safe.getHeader("X-Request-Id"));
        safe.reset();
    }
}
```

Use the constructor with an explicit `GET` method because an empty mock method can be rejected by the firewall before checking headers. This test proves a normal header is read safely **on a test-constructed request object**, not that an HTTP server parsed a wire request that way.

### 12.1. Testing CR/LF values requires reading the header

```java
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertThrows;

// Add to HeaderFirewallUnitTest class:
@Test
void rejectsHeaderValueWithCrLfWhenRead() {
    var request = request();
    request.addHeader("X-Request-Id",
        "req-42\r\nX-Injected: yes");

    FirewalledRequest safe =
        firewall.getFirewalledRequest(request);

    assertThrows(RequestRejectedException.class,
        () -> safe.getHeader("X-Request-Id"));

    safe.reset();
}
```

**Key point:** calling `getFirewalledRequest(...)` may **not throw immediately**. `RequestRejectedException` is verified in the test on **`safe.getHeader(...)`**. This deliberately tests the *lazy* behavior of header predicates.

### 12.2. Testing an invalid header name via Enumeration

```java
@Test
void rejectsHeaderNameWithControlCharacterWhenEnumerated() {
    var request = request();
    request.addHeader("X-Bad\nName", "value");

    FirewalledRequest safe =
        firewall.getFirewalledRequest(request);

    var names = safe.getHeaderNames();

    assertThrows(RequestRejectedException.class, () -> {
        while (names.hasMoreElements()) {
            names.nextElement(); // Name check runs when reading each element.
        }
    });

    safe.reset();
}
```

Spring `MockHttpServletRequest` allows adding an invalid header name for testing; a real HTTP container would likely reject it at the parser. This test should not be used to claim a raw wire header `X-Bad\nName` can reach a controller.

### 12.3. Testing multiple values where one is invalid

```java
@Test
void validatesEachHeaderValueWhenIterating() {
    var request = request();
    request.addHeader("X-Request-Id", "first");
    request.addHeader("X-Request-Id", "second\r\nBad: value");

    FirewalledRequest safe =
        firewall.getFirewalledRequest(request);

    var values = safe.getHeaders("X-Request-Id");

    assertEquals("first", values.nextElement());

    assertThrows(RequestRejectedException.class,
        values::nextElement);

    safe.reset();
}
```

This test illustrates that **checking one value does not mean all values with the same name were checked**, because the enumeration validates as elements are yielded. If client/backend policy restricts duplicate headers, enforce that at the appropriate parser or field-specific validator.

### 12.4. Testing when reading a name with CR/LF directly

```java
@Test
void rejectsInvalidHeaderNameWhenRequested() {
    var request = request();
    request.addHeader("X-Request-Id", "req-42");

    FirewalledRequest safe =
        firewall.getFirewalledRequest(request);

    assertThrows(RequestRejectedException.class,
        () -> safe.getHeader("X-Invalid\r\nName"));

    safe.reset();
}
```

This test checks the **name passed into the read API** rather than a header name received on the wire. While distinct, both demonstrate the wrapper checks the header-name predicate upon access.

### 12.5. Be careful testing NUL/unassigned code points

You can test a Java `String` containing an unassigned Unicode character or control char like `\u0000`. Yet whether that character ever reaches Java from an HTTP parser depends on encoding/server. Unit tests should focus on verifying the version's real predicate without claiming a malformed production URI produces the identical outcome.

In many cases, CR/LF provides a clearer, security-relevant illustration than assembling exotic payloads unrelated to the application.

## 13. Testing custom predicates without disabling defaults

When an organization genuinely needs to restrict field names to ASCII tokens, test both valid headers and non-conforming names.

```java
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.StrictHttpFirewall;
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class HeaderNamePolicyTest {

    private static final Pattern TOKEN =
        Pattern.compile("[!#$%&'*+.^_`|~0-9A-Za-z-]+");

    private StrictHttpFirewall firewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHeaderNames(
            StrictHttpFirewall.ALLOWED_HEADER_NAMES.and(
                name -> TOKEN.matcher(name).matches()));
        return firewall;
    }

    @Test
    void commonAsciiHeaderNameIsAccepted() {
        var request = new MockHttpServletRequest("GET", "/health");
        request.setServletPath("/health");
        request.addHeader("X-Request-Id", "42");

        var safe = firewall().getFirewalledRequest(request);
        assertEquals("42", safe.getHeader("X-Request-Id"));
        safe.reset();
    }

    @Test
    void spaceInFieldNameIsRejectedWhenAccessed() {
        var request = new MockHttpServletRequest("GET", "/health");
        request.setServletPath("/health");
        request.addHeader("X Request Id", "42");

        var safe = firewall().getFirewalledRequest(request);
        assertThrows(RequestRejectedException.class,
            () -> safe.getHeader("X Request Id"));
        safe.reset();
    }
}
```

Note: `X Request Id` already violates HTTP field-name grammar; the test relies on mocks allowing the field to be added to exercise the firewall. On a real HTTP server, the request may be rejected earlier.

### 13.1. Testing header names with underscores

`X_Request_Id` uses underscores, which remain valid `tchar` per RFC. If an organization intentionally bans underscores due to a specific ingress rule, define a consistent policy across both edge and backend rather than unintentionally relaxing or tightening differently between the two layers.

### 13.2. Testing preservation of default header-value predicates

If writing a custom value predicate for all headers, regression tests must verify:

- `Accept: application/json, text/plain;q=0.9` works.
- `Content-Type: application/json; charset=utf-8` works.
- `Authorization: Bearer ...` reaches the authentication filter cleanly.
- `Cookie` with multiple valid pairs still works with parsers/sessions.
- CR/LF and control chars are blocked.
- CORS preflight `Origin`/`Access-Control-Request-Headers` follow policy.

Never test only a custom `X-Client-Mode` and declare a global `setAllowedHeaderValues` policy safe.

## 14. MockMvc: inspecting headers the controller actually reads

A sample MVC app reads the custom header `X-Request-Id` and returns a simple status string:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HeaderProbeController {

    @GetMapping("/demo/header")
    String readHeader(HttpServletRequest request) {
        String value = request.getHeader("X-Request-Id");
        return (value == null) ? "missing" : "received";
    }
}
```

The controller **intentionally reads** the header via `HttpServletRequest` to trigger the relevant code path. It does not reflect the raw value back to the client, avoiding an unnecessary data-reflection example.

Sample security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HeaderProbeSecurityConfig {

    @Bean
    SecurityFilterChain probeChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/demo/header").permitAll()
            .anyRequest().authenticated());
        return http.build();
    }
}
```

This example illustrates header testing, not a complete production configuration.

### 14.1. Integration test for valid headers

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HeaderProbeIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void readsOrdinaryHeaderWithSecurityFilters() throws Exception {
        mvc.perform(get("/demo/header")
                .header("X-Request-Id", "req-42"))
            .andExpect(status().isOk())
            .andExpect(content().string("received"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void missingOptionalHeaderDoesNotBreakRoute() throws Exception {
        mvc.perform(get("/demo/header"))
            .andExpect(status().isOk())
            .andExpect(content().string("missing"));
    }
}
```

The test assumes the app loads `HeaderProbeController` and Spring Security filters into MockMvc. If a real project has additional security configurations/filters, adjust the test context accordingly. In newer Spring Boot versions, `@AutoConfigureMockMvc`'s package may be organized differently; check your dependencies.

### 14.2. Do not hardcode 400 when testing CR/LF headers in MockMvc

When MockMvc receives a test-built header value containing CR/LF, `StrictHttpFirewall` may throw `RequestRejectedException` when the controller reads the value. However:

- Some setups convert the exception into an HTTP status like `400`.
- Some setups throw the exception out to the test harness.
- Other setups miss that code path because the header is handled differently by filters or test builders.

Therefore, if your goal is the **firewall contract**, use the JUnit unit tests in section 12 with `assertThrows`. If your goal is the **final response**, integration tests must verify the actual `RequestRejectedHandler` and Servlet container before asserting status.

### 14.3. What if a header is never read by the controller?

If the controller never reads `X-Request-Id` and no filter/matcher iterates that header, `StrictHttpFirewall` may not evaluate that value via a getter. This is not proof that bad headers are allowed on the wire; the HTTP parser may already enforce rules. However, it shows **you must not rely on the firewall's lazy checks as a business validation strategy for every header**.

If an organization needs a policy scanning every request header prior to business logic, design and test an appropriate dedicated mechanism without sacrificing performance or accidentally logging/materializing sensitive data.

## 15. Should you proactively iterate all headers in a filter?

Sometimes a team wants a Servlet filter to iterate all header names/values to trigger checks upfront. Conceptually:

```java
// PSEUDOCODE, not a complete production filter.
Enumeration<String> names = request.getHeaderNames();

while (names.hasMoreElements()) {
    String name = names.nextElement();
    Enumeration<String> values = request.getHeaders(name);

    while (values.hasMoreElements()) {
        values.nextElement();
    }
}
```

When run on `FirewalledRequest`, getters/Enumerations can trigger predicates. Yet consider:

1. **Filter position:** if placed inside a security chain, it runs only on that selected chain and after matching.
2. **What the parser already did:** a malformed header may never enter the Servlet request.
3. **Avoid wasted work:** scanning every header on every request carries overhead, especially with large headers.
4. **Do not log values:** inspecting does not justify dumping all cookies/tokens into logs.
5. **Avoid conflicting policies:** default predicates, parser limits, and field-specific validators hold distinct duties.
6. **Does not replace routing/authorization:** even if all headers have valid characters, Host/Origin/Authorization still require dedicated policies.
7. **Error handling:** if `RequestRejectedException` occurs after the response is committed, clean error responses may be affected.

In most applications, **keeping the HTTP parser/Servlet container safe, the default firewall intact, and field-specific validation** is far easier to maintain than forcing a full header scan solely for a single check point.

## 16. Length, count, and total byte limits for HTTP headers

Valid characters do not mean a request may carry unlimited headers. Oversized header blocks consume CPU/memory, cause proxy/upstream failures, or get rejected by servers.

Limits typically needing review:

- Total bytes of request headers.
- Length of each header field name/value.
- Total number of header fields.
- Request-line size, URI size, and HTTP/2 header-list size.
- Number/length of cookies and bearer tokens.
- Timeout/stream limits at gateway and backend.

`setAllowedHeaderValues` is a `Predicate<String>`, **not the primary API for configuring on-wire byte limits**. It receives a post-parse Java String; `value.length()` counts UTF-16 code units rather than wire bytes received by the HTTP server.

### 16.1. Enforcing limits at the right layer

| Objective | Usually appropriate layer |
| --- | --- |
| Limit total header bytes and parser buffers | HTTP server / Servlet connector / reverse proxy. |
| Control header count | HTTP parser / ingress policy. |
| Restrict values of a custom application header | Field-specific validator, business controller/filter. |
| Check header name/value characters when read by app | `StrictHttpFirewall` predicates. |
| Limit bearer tokens/JWTs per auth format | Authentication stack and gateway/server budgets. |
| Control Host/forwarded host | Trusted ingress, server config, host allowlist. |
| Prevent log injection from header values | Structured logging + escaping + minimization. |

Never set a threshold `value.length() <= 100` for all HTTP headers just because your correlation ID is at most 100 characters: that can accidentally block legitimate `Authorization` or `Cookie` headers.

## 17. Header ambiguities: duplicates, whitespace, and framing

### 17.1. Duplicate headers

An HTTP request can contain multiple field lines with the same name. HTTP semantics govern folding/repetition differently per header. Never blindly join all fields with commas, especially for fields related to request framing and authentication.

If security logic reads `getHeader("X-Role")` (first value) while a gateway or another application component uses the last value, an inconsistency arises.

**Principle:** never take roles, tenants, or access rights directly from client-supplied custom headers. For ingress-added headers, enforce a trusted proxy policy and block client spoofing.

### 17.2. Leading/trailing whitespace and tabs

HTTP field parsing uses `OWS` rules. Some parsers trim leading/trailing whitespace before Servlet returns a String; some wrappers preserve another representation. When validating security data, **never blindly call `trim()` to "fix" every header assuming two layers agree**.

For example, `Authorization` has its own syntax; tokens/certificates/signatures need standard parsers. A "no control characters" predicate still does not validate spaces, prefixes, token formats, or signatures.

### 17.3. HTTP request smuggling cannot be solved by header predicates alone

Headers like `Content-Length` and `Transfer-Encoding` govern how HTTP/1.x determines **request body boundaries**. If a proxy and backend HTTP parser disagree on framing, request smuggling can happen **before Spring Security ever receives an `HttpServletRequest`**.

Therefore:

- Keep HTTP servers/proxies patched with security updates.
- Avoid incompatible proxy forwarding configurations.
- Enforce parser/header-size limits.
- Never manually parse raw `Content-Length` or `Transfer-Encoding` in a controller to replace the parser.
- Never treat `setAllowedHeaderValues` as a defense against all request smuggling.

`StrictHttpFirewall` is a **post-parser** defense layer, not a replacement for a parser/HTTP gateway.

## 18. CORS, CSRF, CSP, HSTS, and sessions when headers fail

### 18.1. CORS preflight uses multiple request headers

A browser can send:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Those headers' characters may pass the firewall, yet CORS policy must still decide origin/method/headers/credentials. An overly narrow custom predicate can trigger `RequestRejectedException` on preflight; a misconfigured CORS policy can fail even when the firewall accepts the request.

Never add `Access-Control-Allow-Origin: *` to cure a header-value rejection. `Access-Control-Allow-Origin` is a **response header**, distinct from the request's `Origin`.

### 18.2. CSRF with cookie-session POST

A POST using a cookie session can be rejected by `CsrfFilter` if the token is missing, even when `Content-Type` and `Cookie` contain valid characters. This is **CSRF** behavior, not a `StrictHttpFirewall` header character error.

In tests, use `csrf()` from `spring-security-test` to verify both valid-token and missing-token requests per policy. Never disable CSRF to let strange headers pass.

### 18.3. Authentication/Authorization

A bearer token can contain valid characters yet carry a bad signature, be expired, or lack required scopes. Passing the firewall predicate only proves **the string violates no character rule**; `BearerTokenAuthenticationFilter`, authentication providers, and authorization decide the rest.

A client-supplied `X-User-Role: ADMIN` header remains untrusted input. Never use it to elevate privileges without a protected proxy/trust mechanism.

### 18.4. Response security headers and HSTS

CSP controls certain browser behaviors around resource sources, HSTS instructs browsers to prefer HTTPS on matching hostnames, and `nosniff` restricts MIME sniffing. None of those validate request-header names/values before Java.

If a request is rejected by the gateway/HTTP parser, backend header writers may not run. Achieving baseline headers on all public responses requires designing them at the error-emitting layer, avoiding duplication/conflicts between proxy and backend.

## 19. Observing real HTTP on staging

### 19.1. Sending valid requests with curl

```bash
# Use only on environments you own or are authorized to test.
curl -sS -D - -o /dev/null \
  'https://staging.example.test/demo/header' \
  -H 'X-Request-Id: req-42'

# Check Origin/CORS for an authorized case.
curl -sS -D - -o /dev/null -X OPTIONS \
  'https://staging.example.test/api/orders' \
  -H 'Origin: https://ui.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

On Windows PowerShell, use `curl.exe` and `-o NUL` instead of `/dev/null`. `curl -I` sends HEAD rather than GET; never substitute HEAD results for GET if policies depend on method.

### 19.2. Do not try sending malformed CRLF through normal clients to prove the firewall

Many HTTP clients reject CRLF in header values at request-build time; gateways or containers also reject them. **There is no need to work around client validation** just to run a Spring Security header-value unit test.

For firewall tests, use `MockHttpServletRequest` in unit tests; for HTTP parser/proxy testing, use approved infrastructure test suites rather than sending random malformed payloads to production.

### 19.3. Using responses and logs to identify the rejecting layer

| Symptom | Hypothesis | What to verify |
| --- | --- | --- |
| Public `400`, no backend logs | Gateway/HTTP parser rejected early | Logs and request ID at ingress/container. |
| `RequestRejectedException` when reading header | Firewall predicate rejected value/name | Which getter ran, which config is active. |
| Controller not invoked, no rejection log | Rejected by CORS/auth/routing or parser | Filter chain, gateway, and status. |
| Mock unit test rejects yet real HTTP `400` has different body | Test bypasses parser; public error from another layer | Separate contract tests from on-wire results. |
| Browser CORS error | Origin/method/headers/credentials or preflight path | Inspect OPTIONS and CORS responses. |
| `401` with character-valid `Authorization` | Bad/expired token or unsupported scheme | Authentication mechanism. |
| `403` on POST | CSRF or insufficient permissions | Token, role, and resource policy. |
| `431 Request Header Fields Too Large` | Header size/count budget at server/edge | Parser/limits config; do not relax predicates. |
| `502`/`503` | Proxy/upstream error | Did backend receive the request? |
| HSTS/CSP missing only on edge errors | Response bypassed Spring Security header writers | Design response policy at error-emitting layer. |

`431` is an appropriate status when a server deems request header fields too large, yet servers/proxies may choose other statuses or behaviors depending on implementation. Never assume every header-size error returns `431`.

### 19.4. Safe logging for rejected headers

When handling security rejections, log only enough to diagnose: request ID, suitably normalized route, error type, method, and handling layer. If field names must be logged, escape control characters and cap length; never log raw:

- `Authorization` credentials/tokens.
- `Cookie` and session identifiers.
- CSRF tokens.
- `X-Api-Key` values or secrets.
- Header values containing personal information.
- Raw CRLF/control characters capable of log injection.

Never write code like `request.getHeaderNames()` dumping every value into logs just to see which field the firewall rejected.

## 20. Regression matrix when customizing header predicates

| Case | Firewall/default predicate | Downstream check |
| --- | --- | --- |
| `X-Request-Id: req-42` | Characters accepted | Route/correlation ID matches format. |
| `content-type: application/json` | Valid name, valid value | Content-Type parser and handler. |
| `Accept: application/json, text/plain;q=0.9` | Valid commas/semicolons in value | Never impose global ASCII alphanumeric-only value rules. |
| `Authorization: Bearer ...` | Passes character check | Authentication token signature/expiry. |
| `Cookie: sid=abc; theme=dark` | Semicolon in **value**, distinct from URL path semicolons | Session/cookie parser and CSRF. |
| `Origin: https://ui.example.test` | Characters accepted | CORS origin allowlist. |
| `Origin: https://evil.example` | Still valid characters | CORS policy must reject. |
| `X-Request-Id` with CR/LF in mock value | Rejected when read via wrapper | Confirm `RequestRejectedException` in unit test. |
| Header name with LF in mock | Rejected when accessing name | HTTP parser may reject earlier on wire. |
| Header name containing space | Violates RFC token; custom strict token regex rejects | HTTP server may reject earlier. |
| Header name with underscore | Valid per `tchar` | Proxy/config may treat differently. |
| Duplicate `X-Request-Id` values | Each element checked when iterating `getHeaders` | Define application's duplicate policy. |
| Header value with assigned Unicode | May pass default predicate | On-wire encoding/parser + field grammar. |
| Header value with unassigned Unicode | Typically rejected by default predicate on read | Test against version/Java Unicode tables. |
| Very long header | May pass character predicate | Server/proxy header-size budgets. |
| `Host: attacker.example` | Characters may be valid | Trusted hostname/proxy policy. |
| `Forwarded: host=...` from untrusted client | Characters may be valid | Never trust forwarded headers from the Internet. |
| CORS preflight `OPTIONS` | Header names/values may be valid | Allowed origin/method/headers/credentials. |
| `400` response missing security headers | May have failed before header writers | Check response-emitting layer. |

### 20.1. After changing proxy, servlet container, or Spring Security

Re-run tests with accurate details:

- Spring Security `spring-security-web` version.
- Servlet container and HTTP connector version/config.
- Gateway/WAF/CDN header forwarding and size limits.
- HTTP/1.1/2/3 path actually used by clients.
- Allowed header name/value predicates and the bean/customizer actually loaded.
- Whether endpoints read or iterate headers.
- CORS/auth/CSRF/authorization behavior.
- Error handling, response headers, and logging.

An HTTP server change can block a header **before** Spring Security unit tests ever saw it; that is why multi-layer testing is essential.

## 21. Reactive/WebFlux: corresponding APIs, different request model

The **SPRING_SECURITY_HTTP_PROTECTION** service covers both Servlet and Reactive. This lesson focuses on Servlet's `StrictHttpFirewall`; in WebFlux, **never apply this Servlet bean directly to a Reactive HTTP server**.

| Topic | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Security chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Allowed header-name predicate | `setAllowedHeaderNames(Predicate<String>)` | Corresponding API per Reactive firewall/version |
| Allowed header-value predicate | `setAllowedHeaderValues(Predicate<String>)` | Corresponding API per Reactive firewall/version |
| Security matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Header writer | `HeaderWriter` / `HeaderWriterFilter` | `ServerHttpHeadersWriter` / `HttpHeaderWriterWebFilter` |
| Testing | `MockHttpServletRequest`, MockMvc, Servlet server | `MockServerWebExchange`, WebTestClient, Reactive HTTP server |

Modern versions of `StrictServerWebExchangeFirewall` provide similarly named setters for header names/values. However, **processing order and Reactive APIs must not be inferred mechanically from Servlet wrapper behavior**. Verify the implementation/version and test against a real Reactor Netty/Reactive server when issues lie in HTTP protocol parsing.

### 21.1. Conceptual Reactive example only

```java
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

StrictServerWebExchangeFirewall firewall =
    new StrictServerWebExchangeFirewall();

// Usually no edits needed: keep default constraints.
// If customization is required, consult Reactive Javadoc for your exact version.
```

Do not drop this snippet into a Servlet SecurityFilterChain or assume it automatically takes effect merely by existing as a Java variable. Registering a Reactive firewall must follow your project's WebFlux/Spring Security Reactive configuration mechanism.

### 21.2. WebTestClient tests do not replace the HTTP parser

`WebTestClient` with mock exchanges does not simulate all HTTP/2 framing, gateway normalization, or header block size limits. When testing HTTP parser/ingress infrastructure, use a real Reactive HTTP server alongside the target proxy.

## 22. Practice scenarios with guided answers

### Scenario A — CRLF in header value

A unit test uses `MockHttpServletRequest` with `X-Request-Id: "abc\r\nInjected: yes"`. `getFirewalledRequest` returns the wrapper normally, yet `safe.getHeader("X-Request-Id")` throws an exception.

**Guidance:** header-value validation can execute *lazily* on read. Tests must invoke the appropriate getter. Do not conclude the firewall is broken because wrapper creation did not throw.

### Scenario B — Header never read

A mock request carries an abnormal field value, yet the controller never reads that field and the test only asserts status `200`.

**Guidance:** you cannot conclude the predicate inspected that field. The HTTP parser may filter on the wire; to verify the firewall predicate, write direct unit tests calling getters/enumerations.

### Scenario C — Banning semicolons across all header values

A security team writes a value predicate allowing only letters, digits, and hyphens. Browsers send `Cookie: sid=123; theme=dark` and the frontend breaks repeatedly.

**Guidance:** semicolons are normal in Cookie/Content-Type/Accept values, unlike semicolons in URI paths. Use default predicates alongside per-header parsers/validators.

### Scenario D — Case-sensitive header names

A custom rule allows only exact spelling `X-Client-Mode`; HTTP/2 browsers send `x-client-mode`.

**Guidance:** field names are case-insensitive; never build policies violating HTTP semantics. Use general token regexes or `equalsIgnoreCase` when identifying a specific header.

### Scenario E — Host has valid characters yet is untrusted

A request sends `Host: attacker.example`; the value predicate lets it pass and the app constructs password-reset URLs from Host.

**Guidance:** character validity does not mean a trusted host. Configure host/forwarded trust at ingress, optionally add `setAllowedHostnames`, and never construct security links from an unvalidated Host.

### Scenario F — CORS Origin rejected

`Origin: https://evil.example` passes the firewall yet browsers cannot read the response due to CORS.

**Guidance:** this is CORS policy, not a firewall-value predicate. Never relax CORS just because the header has valid syntax.

### Scenario G — Two X-Request-Id values

A mock request has two values with the same name; the first is valid, the second contains CRLF. `getHeader` returns only one value.

**Guidance:** use `getHeaders` and iterate the enumeration to check every value in tests; define duplicate handling at the application layer if needed.

### Scenario H — Header too large

Client receives `431` because the header block exceeds gateway limits; a `StrictHttpFirewall` test with the same Java String passes the predicate.

**Guidance:** valid characters differ from byte/size budgets. Enforce header limits at the HTTP server/edge; do not try to enforce all size policies with `Predicate<String>`.

### Scenario I — Authorization token has valid characters yet bad signature

`Authorization: Bearer ...` passes the firewall, and the API returns `401`.

**Guidance:** authentication providers/filters govern token signatures, expiry, and schemes; the firewall does not replace authentication.

### Scenario J — Cookie session POST gets 403

HTTP headers have valid characters, yet the POST request still gets `403`.

**Guidance:** check CSRF token, session, and authorization. Do not alter `setAllowedHeaderValues` to fix CSRF.

### Scenario K — Disabling firewall value checks for a legacy client

A client sends NUL characters in a custom header; the team considers using `value -> true`.

**Guidance:** fix the client/protocol or move data to a structured body; never disable global defenses for one faulty client.

### Scenario L — HTTP/2 pseudoheaders

A developer wants to add `:authority` into `setAllowedHeaderNames`.

**Guidance:** pseudoheaders are handled by the HTTP/2 parser at the protocol layer, not as ordinary application request header field names. Check the server's request abstraction and Host/authority trust boundary.

### Scenario M — Proxy adds X-Forwarded-Proto

The gateway sends `X-Forwarded-Proto: https`; the value passes the predicate and the backend immediately trusts the request is HTTPS even though clients can send the same header directly.

**Guidance:** the gateway must strip/overwrite client-supplied forwarded headers; enable forwarded handling only for trusted proxies. Character predicates do not verify header provenance.

### Scenario N — Header name with space in MockMvc

A mock test creates `X Request Id`; the firewall rejects when `getHeader` is called, whereas production returns `400` before Java.

**Guidance:** both behaviors can be right at different layers. Unit tests verify predicates; HTTP parser tests verify on-wire behavior.

## 23. Production checklist

1. **Distinguish header names and values**: names follow HTTP `token` grammar, values follow field-specific syntax.
2. **Keep `StrictHttpFirewall` at defaults** unless there is an approved requirement.
3. **Understand header checks may be lazy on `FirewalledRequest`**; actually test getters/enumerations.
4. **Never treat `getFirewalledRequest(...)` returning a wrapper as proof every header was vetted**.
5. **Never replace header predicates with `name -> true` or `value -> true` to bypass client bugs**.
6. **When tightening, compose with default predicates** and verify the matching API/version.
7. **Never use global `setAllowedHeaderValues` to validate one specific custom header**.
8. **Never apply case-sensitivity to field names**, especially with HTTP/2.
9. **Never blindly ban spaces, semicolons, or commas across all field values**.
10. **Keep CR/LF, NUL, and control-character handling strict** at parser/firewall without reflecting raw data.
11. **Set byte size/header count limits at gateway/HTTP server**, not treating Java `String.length` as wire bytes.
12. **Never trust `Host`/`Forwarded` solely because values have valid characters**; define trusted ingress.
13. **Never equate valid `Origin` with CORS allowed**, or character-valid `Authorization` with authenticated.
14. **Preserve CSRF/session rules** for POST/PUT/PATCH/DELETE per authentication style.
15. **Distinguish request header validation from CSP/HSTS/response header writers**.
16. **Test unit + MockMvc + HTTP server/proxy** at the exact boundaries you need to prove.
17. **Test duplicate headers**, differing values, and how the application reads them.
18. **Log with escaping and scrub secrets**, never storing raw Authorization/Cookies.
19. **Do not expect `StrictHttpFirewall` to stop all request smuggling**, as framing/parsing happens before Java.
20. **Check APIs for the exact Servlet/Reactive stack** and Spring Security version.
21. **When changing the firewall or HTTP parser, run regressions** for CORS, authentication, CSRF, header sizes, and protected routes.
22. **Document policy owner, threat model, test evidence, and rollback plan** for every exception.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Javadoc — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Javadoc — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security Javadoc — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [OWASP — HTTP Response Splitting](https://owasp.org/www-community/attacks/HTTP_Response_Splitting)
