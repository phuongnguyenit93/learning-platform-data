# Cookies as an Untrusted Data Source in Injection Prevention

## 1. What Are Cookies and Why Must They Be Treated as Untrusted Input?

**Cookies** are name–value pairs stored by a browser and typically sent along with HTTP requests matching the cookie's scope. A server usually issues cookies via the `Set-Cookie` header; on subsequent requests, the browser sends back the names and values via the `Cookie` header.

Illustrative example:

```http
HTTP/1.1 200 OK
Set-Cookie: productSort=newest; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

```http
GET /api/products HTTP/1.1
Host: shop.example
Cookie: productSort=newest; __Host-session=opaque-session-id
```

In a request's `Cookie` header, attributes such as `Secure`, `HttpOnly`, `SameSite`, `Path`, or `Domain` **are absent**; they belong in `Set-Cookie`, which the browser uses to decide how to store and send cookies. The server only receives names and values (along with request context), so it cannot rely on a value appearing in the `Cookie` header to conclude it was created by the server or remains unmodified.

Users can alter cookies using developer tools, browser extensions, proxies, or by sending an arbitrary HTTP request. Cookies without `HttpOnly` can also be accessed by JavaScript running on the page via `document.cookie`. Additionally, sibling-subdomain cookies, stale cookies, or duplicate cookie names can cause differing interpretations across components.

Therefore, within the scope of injection prevention, **every value read from a cookie must be treated as client-controlled data until properly validated and handled**. Strings originating from cookies can cause SQL/NoSQL injection, OS command injection, LDAP/XPath injection, template injection, XSS, or prompt injection if an application interprets them as syntax in target systems.

### Learning Objectives

- Trace the path of a cookie value across trust boundaries from the HTTP client to the backend.
- Distinguish the effects of cookie protection attributes from integrity verification, session authentication, authorization, and injection prevention.
- Safely handle cookies carrying UI preferences or business parameters before using them in queries, commands, and HTML output.
- Design tests for modified, duplicate-named, wrong-type, expired cookies, or cookies containing injection-like payloads.

## 2. Trust Boundary: From the `Cookie` Header to the Point of Execution

```mermaid
flowchart LR
    A["Browser / HTTP client"] -->|"Cookie: name=value"| B["HTTP server / cookie parser"]
    B --> C["Validate structure, type, and limits"]
    C --> D["Session authentication and authorization"]
    D --> E["Business logic"]
    E --> F["DB / shell / HTML / template / LLM"]
    B -.->|"Avoid passing data straight into syntax"| F
```

A key distinction is that **a cookie is merely a transport mechanism for values**. A `productSort=newest` cookie does not become an allowed sort option until the server verifies it belongs to the permitted set of values. A `session=...` cookie does not represent an authenticated user until the session mechanism verifies the token/ID, validity, integrity, and associates it with a valid session state.

Cookies can be influenced in many ways:

| Source/scenario | Example | Risk |
| --- | --- | --- |
| Client-side modification | Changing `productSort=newest` to an SQL string | Unsafe string concatenation into `ORDER BY`. |
| URL-encoded values | `productSort=price%20DESC` | Parser decodes it; backend uses the decoded value as syntax. |
| Cookies containing JSON | `filters={...}` or an encoded JSON string | Decoded into an object and passed directly into a NoSQL query. |
| Duplicate cookie names | `role=user; role=admin` | Gateway and application pick different values; broken access control. |
| Cookies set by a subdomain | Cookie with `Domain` allowing delivery to parent domain | Cookie tossing/shadowing on name, path, or scope collisions. |
| Stale or forged cookies | Invalid `session` | Trusting invalid identity, role, or session state. |
| Reflected cookies | `displayName=<...>` | Reflected/stored XSS if inserted directly into HTML. |

Not every example in the table is injection; they demonstrate that **data origin and integrity** is one problem, while **how data is used at the sink** is the next problem. Boundary validation eliminates values violating the contract; safety controls at the sink prevent remaining values from turning into commands or execution syntax.

## 3. In Which Contexts Do Cookies Cause Injection?

| Sink | Common anti-pattern | Appropriate defense |
| --- | --- | --- |
| SQL | Concatenating `req.cookies.sort` into `ORDER BY`, concatenating cookie `tenantId` into `WHERE`. | Bind values via parameterized queries; use mapping/allowlist for identifiers, columns, and sort directions. |
| NoSQL | Parsing cookie JSON and passing it verbatim into `find()` or `$where`. | Strict schema, extract only specific fields, construct filters manually from validated data. |
| OS command | Using cookie `format`/`filename` to build a shell command. | Avoid shell, use dedicated APIs and argument arrays; allowlist formats and filenames. |
| LDAP/XPath | Concatenating cookie `group` or `filter` into search expressions. | Safe API/parameterization if supported; escape per target syntax and constrain query structure. |
| HTML/DOM | Displaying cookie `nickname` via `innerHTML` or unescaped templates. | Context-aware output encoding; `textContent` or auto-escaping templates when rendering text. |
| Template engine | Using cookie content as the template source code itself. | Render only server-managed templates, pass cookies as validated data. |
| LLM/prompt | Concatenating cookie `persona` into privileged instructions or letting it steer tools. | Treat as low-trust data; separate roles/instructions, restrict tool permissions, verify actions. |

### Bad Example: Cookie Controlling SQL

```ts
// UNSAFE — shown only to recognize the vulnerability.
const sort = req.cookies.productSort ?? "created_at DESC";
const sql = `SELECT id, name, price FROM products ORDER BY ${sort}`;
const result = await pool.query(sql);
```

Suppose the caller sends `productSort=price%20DESC` and middleware decodes it into `price DESC`: the cookie value is injected straight into the `ORDER BY` structure. An attacker can alter the SQL expression depending on driver and query capabilities. The flaw lies in **syntax interpolation**; checking whether the string contains quotes or the `SELECT` keyword is a brittle defense.

### Bad Example: Reflecting a Cookie into HTML

```ts
// UNSAFE — client-sourced value enters HTML directly.
res.type("html").send(`<p>Hello ${req.cookies.nickname}</p>`);
```

A `nickname` containing HTML tags can be interpreted by the browser as markup or executable code. This requires **context-appropriate HTML encoding** or the template engine's escaping features. If inserting only text in the DOM, use `element.textContent = nickname`, never `innerHTML`.

## 4. Distinguishing Cookie Attributes from Injection Prevention Mechanisms

| Control | Primary effect | Limitations to understand |
| --- | --- | --- |
| `Secure` | Browser only sends cookie over secure connections per browser rules. | Does not guarantee the value fits a schema or is safe for SQL/HTML. |
| `HttpOnly` | Prevents page JavaScript from reading the cookie via `document.cookie`. | Does not stop HTTP clients from crafting cookies; XSS can still make authenticated requests in many scenarios. |
| `SameSite=Lax/Strict` | Restricts sending cookies on certain cross-site requests; helps reduce CSRF. | Does not prevent injection or replace CSRF controls where needed. |
| `Path` and `Domain` | Controls browser scope for sending cookies. | Not backend authorization; must account for duplicate names and subdomains. |
| `__Secure-`, `__Host-` | Conditional prefixes enforced by browsers to constrain cookie setting. | Increases origin trustworthiness in browsers but does not stop HTTP client spoofing or injection. |
| Signed cookies (MAC/signature) | Detects value tampering when verified with a secure server-side secret key. | Must be verified before use; validly signed data can still carry dangerous values at sinks. |
| Encrypted cookies | Hides content from the client when properly decrypted and authenticated. | Confidentiality does not replace data validation, authorization, or sink handling. |
| Server-side session | Stores roles and session state on the server; client holds only an unguessable ID. | Must validate ID, session expiration/revocation, and resource permissions. |

For sensitive session cookies, a common configuration is `Secure; HttpOnly; SameSite=Lax` or `Strict` depending on login flows; consider `__Host-` prefixed cookies (requiring `Secure`, `Path=/`, and no `Domain` attribute). `SameSite=None` used in appropriate cross-site flows generally requires `Secure`. These settings protect cookie lifecycle and transport, while injection resistance must still reside in **validation and safe handling at the sink**.

Specifically for session IDs: use unguessable server-generated values, rotate IDs upon login or privilege elevation, and check expiration and session state server-side. Do not infer permissions from unprotected, unverified cookies like `role=admin` or `userId=123`. Even after session authentication, still check permissions on each specific resource.

## 5. Safe Processing Pipeline When an API Receives Cookies

1. **Parse and limit:** Use a maintained cookie parser, set header/request size limits; handle malformed values cleanly. Define rules for duplicate cookie names, even when proxies, gateways, and applications parse differently; for security-sensitive cookies, reject ambiguity rather than relying on order.
2. **Controlled decoding:** Know whether middleware automatically performs percent-decoding or JSON cookie decoding. Validate on the final value after necessary decoding; avoid arbitrary repeated decoding or treating encoding as sanitization.
3. **Contract validation:** For preference cookies, verify string type, length limits, and allowed enums or structures. Never deserialize an object and use the whole object as a database condition.
4. **Session verification:** For authentication cookies, use appropriate verification middleware/methods, check signatures or the session store, expiration, and revocation status. From the verified result, derive identity and permissions from an authoritative server source.
5. **Protect sinks:** Bind SQL parameters, map query structures, avoid shell, use output encoding for HTML, and apply context-specific defenses for LDAP/XPath/templates/LLMs.
6. **Impact reduction:** Use least privilege for DB and service accounts, enforce resource-level authorization, timeouts, rate limits; log errors and anomaly indicators without recording raw session tokens or secrets.

For UI-only preference cookies, an application may **ignore an invalid cookie and fall back to a default**. For APIs with strict contracts, it may return `400`. Define consistent behavior; invalid, expired, or tampered session cookies specifically must be treated as invalid sessions, never silently elevating privileges.

## 6. TypeScript Example: Using a Sort Cookie Without SQL Injection

The following illustration takes an optional cookie provided by an HTTP parser, validates it with Zod, and selects only server-defined `ORDER BY` clauses. Example using PostgreSQL via `pg`:

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();
const sortCookieSchema = z.enum(["newest", "price_asc", "price_desc"])
  .default("newest");

const orderBySql = {
  newest: "created_at DESC",
  price_asc: "price ASC",
  price_desc: "price DESC",
} as const;

export async function listProducts(
  rawSortCookie: unknown,
  accountIdFromVerifiedSession: string,
) {
  const parsed = sortCookieSchema.safeParse(rawSortCookie);
  if (!parsed.success) {
    return { status: 400 as const, error: "Invalid productSort cookie" };
  }

  const sql = `SELECT id, name, price, created_at
               FROM products
               WHERE account_id = $1
               ORDER BY ${orderBySql[parsed.data]}
               LIMIT $2`;
  const result = await pool.query(sql, [accountIdFromVerifiedSession, 20]);

  return { status: 200 as const, products: result.rows };
}
```

In an HTTP handler, `rawSortCookie` can be read from `req.cookies?.productSort` after running the cookie parser; **do not** take `accountIdFromVerifiedSession` from a client-supplied `accountId` cookie. The account parameter must come from trusted server-side session authentication middleware and authorization checks.

Why is this approach safer?

- `unknown` forces runtime validation. `undefined` defaults to `newest`; objects, numbers, or out-of-enum strings are rejected.
- The three `ORDER BY` snippets are fixed developer-defined strings. No raw cookie is injected into SQL, and no attempt is made to bind a column name as an SQL value.
- `accountIdFromVerifiedSession` is bound with `$1`, and `LIMIT` is bound with `$2`.
- Filtering by the verified account reduces the risk of out-of-scope data access; depending on the data model, the application still needs finer-grained authorization checks.

If an API needs to accept cookie values containing special characters such as quotes, **parameterization** ensures they are treated as data values rather than SQL syntax. Conversely, for fields representing column names or sort directions, **allowlist/mapping** is the right choice. Validation and parameterization complement each other; neither fully replaces the other.

## 7. Testing Matrix for Cookies as an Untrusted Data Source

| Case | Input/condition | Expected behavior |
| --- | --- | --- |
| Valid sort cookie | `productSort=price_asc` | Uses only server-defined `ORDER BY price ASC`. |
| Missing cookie | No `productSort` | Uses default `newest`. |
| Encoded SQL syntax | `productSort=price%20DESC%3B...` | Rejected after parser decoding; SQL structure unchanged. |
| Wrong-type cookie when parser supports JSON | Value decodes to array or object | Rejected by schema; arbitrary objects never passed into SQL/NoSQL filters. |
| Overly long or malformed cookie | Oversized header; invalid percent-encoding | Handled per parser/gateway error policy, no crash or stack trace leak. |
| Duplicate cookie names | Two `productSort` or `session` values in the same request | Consistent policy; ambiguity rejected for sensitive cookies. |
| Tampered/expired session cookie | Unverified `session` | Grants no identity/permissions from that cookie. |
| Cookie carrying HTML | `nickname` containing markup | Escaped when reflected on page and rendered as text. |
| Self-asserted privilege cookie | `role=admin` or `accountId=other` | Does not alter role/account determined by verified session. |
| Cookie reused at a new sink | Store `nickname` then pass to HTML/template | Still encoded or handled safely per the new sink; prevents stored XSS/injection. |

Testing must confirm **actual behavior at the target system**: queries still use bind parameters, no other account's data is exposed, HTML does not execute markup from cookies, and invalid session errors are rejected. Test both browser-generated requests and custom HTTP clients because custom clients can send headers a normal UI would not produce.

## 8. Common Misconceptions

- **"Cookies were set by the server, so they are always trustworthy."** Clients can edit them or craft requests directly; even with validly signed cookies, the inner data must still fit the usage context.
- **"Setting `HttpOnly` eliminates injection risk."** This attribute restricts JavaScript access to the cookie in the browser; it does not encode, validate types, or parameterize queries.
- **"With `SameSite`, API protection isn't needed."** `SameSite` primarily governs sending cookies on cross-site requests and does not guarantee access control or SQL/HTML safety.
- **"URL-encoded cookies are clean."** Transport encoding does not replace validation; parsers typically decode before application processing.
- **"Blocking quotes is enough."** Injection spans many sinks and syntaxes; blacklists miss variants and corrupt legitimate data.
- **"Once the session is authenticated, all other cookies can be trusted."** Only the verified session proves identity under the system's mechanism; other cookies remain separate inputs requiring validation.

## 9. Self-Check Questions When Designing Cookie-Using Endpoints

1. Which cookies are session tokens, and which are merely configuration data or user-controlled preferences?
2. How does the system behave if a cookie is modified, duplicated, wrong-type, empty, overly long, or arrives from middleware with differing decoding behavior?
3. Do cookie values flow to SQL, NoSQL, shell, LDAP/XPath, templates, HTML, or LLMs? At each sink, what mechanism prevents interpretation as syntax?
4. Are fields determining identity, role, account/tenant, and access permissions taken from server-verified state?
5. Are cookie values displayed on pages encoded for the exact output context? Are cookies stored and rendered at a later step treated the same way?
6. Do tests cover cases where the caller actively crafts the HTTP `Cookie` header instead of using the UI?

**Core principle:** cookies are a channel bringing data from client to server. Cookie security attributes support transport and session safety; **schema validation, authentication/authorization, and proper handling at each sink** determine whether cookie data causes injection.
