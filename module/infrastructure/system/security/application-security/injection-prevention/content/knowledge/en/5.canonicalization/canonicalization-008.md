# Canonical Email: Safe Normalization of Email Addresses

## 1. What Is Canonical Email?

**Canonicalization** is the process of converting multiple representations of a value into one consistent representation according to **defined equivalence rules**. For email addresses, an application may want to normalize them to look up accounts, check duplicates, manage invitations, apply rate limits, or match records across multiple systems.

For example, a user enters:

~~~text
Alice.Sales+News@Example.COM
~~~

The domain part `Example.COM` can be represented as `example.com` because DNS domain names are case-insensitive. However, you must not assume you can lowercase the part before `@`, strip dots, or discard `+News`. How a mail server handles the **local-part** depends on the provider and configuration, and altering the local-part can cause the application to merge two distinct addresses into one.

**Canonical email** has no universal algorithm guaranteeing two strings deliver to the same mailbox or belong to the same person. The right design depends on **intended use**: account lookup, mail delivery, deduplication, provider-specific alias handling, or domain evaluation.

Within module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, the **Canonicalization** chapter highlights the security impact when layers interpret data differently. Properly designed canonical email reduces matching discrepancies; however, over-normalizing—or having validators and consumers interpret strings differently—can cause account-linking flaws, rate-limit bypasses, authorization bypasses, and even account takeover. Moreover, a canonicalized email address **remains untrusted data** when entering SQL/NoSQL, LDAP, XPath, shells, templates, HTML, or AI agents.

After this lesson, you can:

1. Distinguish address format, local-part, domain, display name, and mail delivery routing.
2. Identify which normalizations have a general technical basis and which are safe only when provider policy is known.
3. Design a **lookup key** function with a stable contract that does not arbitrarily merge addresses.
4. Pinpoint where account collision, authorization bypass, and injection can arise across different sinks.
5. Define testing, data migration, and access-control strategies when updating canonicalization policies.

## 2. Address Structure and Boundaries to Respect

In its familiar form, a mailbox looks like:

~~~text
local-part@domain
~~~

| Component | Example | Security Significance |
| --- | --- | --- |
| **Local-part** | `Alice.Sales+News` | Semantics determined by the receiving mail system at the domain; no universal alias rule can be assumed |
| **Domain** | `Example.COM` | Domain must be parsed, validated, and normalized consistently; ASCII letters are case-insensitive |
| **Display name** | `Alice from Support` | Human-facing label, not a mailbox identifier; can carry phishing text or XSS if rendered unsafely |
| **Header-style address** | `Alice <alice@example.com>` | Header syntax is more complex than a single mailbox input; should not be auto-accepted in email-only fields |
| **Unicode address** | `người.dùng@ví-dụ.example` | May require SMTPUTF8 for local-part and IDNA for domain; support varies across systems |
| **Internal account ID** | `user_id=8721` | Should be an immutable server-managed key, separate from changeable email addresses |

**Local-part:** In traditional SMTP, the local-part can in principle be case-sensitive per the receiving server, even though many major providers operate case-insensitively. Some valid addresses also use quotes or special characters; thus, simplified regex examples describe only the **subset of addresses an application chooses to support**, not the entire email standard.

**Domain:** Comparing ASCII domain names case-insensitively is sound; if supporting internationalized domains, use an IDNA library matching registration/decoding policy and store the same defined comparison form. Never use ad-hoc Unicode character substitutions to make a domain “look like ASCII.”

**Display name:** For instance, `"Admin Support" <user@example.com>` appears in email headers. On account registration forms, accept a single bare mailbox per contract and store display names in a separate field. Parsing general email headers via raw string splitting easily creates interpretation differences among frontend, backend, and mail libraries.

## 3. Do Not Equate Representation, Delivery Address, and User Identity

The following three questions are often conflated into one:

- **Are the representations equivalent?** For example, `Alice@EXAMPLE.COM` and `Alice@example.com` share the same local-part and domain under case-insensitive domain matching.
- **Do they deliver to the same mailbox?** A provider may support aliases, ignore dots, or treat the local-part case-insensitively; this rule does not apply to all domains.
- **Do they belong to the same system user?** Even if two addresses deliver to the same mailbox, the application still needs account-linking policies, proof of mailbox control, and account-owner consent.

In authentication systems, **an email string should not be treated as sole proof of account ownership**. Login and email changes rely on authentication flows, sessions/credentials, mailbox verification mechanisms, and internal identifier bindings.

Illustrative table:

| String A | String B | General Conclusion | What Must Not Be Inferred |
| --- | --- | --- | --- |
| `user@EXAMPLE.COM` | `user@example.com` | Equivalent ASCII domains for comparison | No need to verify mailbox ownership |
| `Alice@example.com` | `alice@example.com` | Same domain, different local-part casing | Guaranteed same mailbox on every system |
| `first.last@some-domain.example` | `firstlast@some-domain.example` | Syntactically distinct addresses | Dots are always ignored |
| `buyer+promo@example.com` | `buyer@example.com` | May be an alias on some systems | Everything after `+` can always be stripped |
| `paypaI@example.com` | `paypal@example.com` | Visually similar `I` vs `l` | They are the same address |
| `büro@company.example` | `büro@company.example` | May look identical; Unicode code points can differ | Global Unicode normalization is safe for every local-part |

The last row shows a Unicode string representable with a precomposed character or combining character. How the target mail server handles Unicode local-parts may differ from the app's lookup policy; Unicode normalization is safe only when **the contract supports internationalized addresses** and mail libraries handle them compatibly.

## 4. Common Canonicalization Rules

### 4.1. Trimming Outer Whitespace per UI Policy

A form may choose to trim spaces or tabs at the **start/end of an input box** before validation to handle copy/paste. This rule must be documented and applied consistently. Do not blindly call `trim()` if the system intends to support specially quoted local-parts where whitespace can carry meaning.

Crucially, **never silently strip whitespace inside the local-part**, nor strip control characters and proceed as if nothing were wrong. For input forms accepting standard mailboxes, reject control characters, newlines, and header-style addresses upfront.

### 4.2. Normalizing the Domain

For standard ASCII domains:

~~~text
Input:        account@EXAMPLE.COM
Lookup key:   account@example.com
~~~

The local-part remains `account`. For internationalized domains, a Unicode domain can have an ASCII Punycode **A-label** (`xn--...`) and a Unicode **U-label**. Choose one stable representation for lookups, use an up-to-date IDNA library, and explicitly define policies for invalid domains, trailing dots, Unicode separators, normalization, and IDNA2008/UTS #46 differences where relevant.

Do not assume running Unicode NFKC/casefold on the entire mailbox produces equivalent delivery addresses. NFKC can alter compatibility characters and accidentally merge distinct names.

### 4.3. Preserving the Local-Part by Default

A conservative matching policy for multi-provider applications:

- Preserve **local-part casing**, dots, and plus signs.
- Canonicalize only the domain per defined rules.
- Do not guess aliases based on how one well-known provider handles email.
- If supporting aliases or case-insensitive local-parts, require **formal rules, explicit domain scope, and identity verification workflows**.

Rationale: mail delivery rules for a domain belong to the receiving system. An external application has no basis to collapse two local-parts into one mailbox merely because they look alike.

### 4.4. Plus Addressing and Dot Folding Are Provider Policies

Some providers support **plus addressing** for tagging mail, such as `person+invoices@provider.example`. Some services ignore dots in personal mailbox names. However:

- Not every domain supports `+tag`.
- Not every domain treats dots in the local-part as insignificant.
- Policies can differ across personal accounts, enterprise accounts, and custom domains.
- The same address string may be forwarded or routed under custom rules.
- Grouping aliases for anti-abuse can serve as a **risk signal**, but must never become automatic proof that one person owns two accounts.

**Never** write a system-wide rule like `email.lower().replace(".", "").split("+")[0]` as an identity key. That logic even corrupts the domain part because dots in domains are hierarchical labels.

### 4.5. Avoid Arbitrary Automatic Decoding or Repeated Transformations

A mailbox input field usually has no reason to **URL-decode** or **HTML-unescape** the address arbitrarily. `%40` has meaning in URL encoding only within the relevant URL context. If a validator checks before decoding while a sink uses the post-decode form, the app creates a **canonicalization mismatch**.

Similarly, double decoding or differing normalization steps across WAF, API gateway, backend, and database can cause layers to disagree on what counts as “the same address.” Place conversion rules in one intentional location and pass **the final validated value** to subsequent operations.

## 5. Defining the Canonical Email Contract by Purpose

Distinguish the following data artifacts:

| Field | Purpose | Recommended Rule |
| --- | --- | --- |
| `email_input` | Record user-submitted value | Retain raw input when needed for auditing under data-retention policies |
| `email_routing` | Address used to send messages | Supported by parser/validator; do not strip local-part by guesswork |
| `email_lookup_key` | Lookup/uniqueness per system policy | Normalized domain, preserved local-part by default, versioned algorithm |
| `email_verified_at` | Most recent proof of mailbox verification | Written only when a valid verification token/code completes an authorized flow |
| `user_id` | Internal account identifier | Immutable system-generated key used for foreign keys and authorization |
| `email_display` | Human-readable display string | Context-escaped for UI; may differ from lookup representation |

Depending on architecture, not every column must be stored separately. What matters is never using a single email string simultaneously as an **immutable account identifier**, delivery address, and proof of ownership.

A lookup-key specification should state:

1. Which inputs are supported: simple ASCII mailboxes, full Unicode addresses, or complex header addresses?
2. Which whitespace is trimmed and which control characters are rejected?
3. How the domain is parsed/IDNA-normalized and whether A-label or U-label is stored?
4. Whether the local-part is preserved verbatim, NFC-normalized per contract, or subject to domain-scoped alias rules?
5. When two inputs map to the same key, is that a **unique constraint** or only an anti-abuse signal?
6. When the algorithm changes, is there a versioning/migration and collision-handling plan?
7. Which key do authentication, recovery, invitations, mail delivery, and account admin flows use?

**Good canonicalization must be stable and explainable**, avoiding loss of information that mail delivery or providers may require.

## 6. Python Example: Conservative Lookup Key for a Restricted ASCII Email Subset

The code below illustrates **an intentional application policy**, accepting only common ASCII `local@domain` mailboxes whose local-part consists of letters, digits, dots, underscores, pluses, or hyphens. It is not a full RFC validator and does not support quoted local-parts, other valid characters, EAI/SMTPUTF8, or Unicode IDNs. For broader support, use vetted email and IDNA libraries configured with explicit policies.

~~~python
import re

LOCAL_PATTERN = re.compile(r"[A-Za-z0-9_+-]+(?:\.[A-Za-z0-9_+-]+)*\Z")
LABEL_PATTERN = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z"
)

def canonical_email_ascii_subset(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Email must be a string")

    # UI rule: allow trimming spaces/tabs at both ends of the input field.
    if len(value) > 512:
        raise ValueError("Input too long")
    candidate = value.strip(" \t")
    if not candidate.isascii():
        raise ValueError("ASCII-only mailbox policy")
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in candidate):
        raise ValueError("Control/whitespace not allowed")

    # Support bare mailbox only; reject display-name headers.
    if candidate.count("@") != 1:
        raise ValueError("Expected one @")
    local, domain = candidate.split("@", 1)

    if not (1 <= len(local.encode("ascii")) <= 64):
        raise ValueError("Invalid local length")
    if LOCAL_PATTERN.fullmatch(local) is None:
        raise ValueError("Unsupported local syntax")

    if not (1 <= len(domain) <= 253) or "." not in domain:
        raise ValueError("Invalid domain length or structure")
    labels = domain.split(".")
    if any(LABEL_PATTERN.fullmatch(label) is None for label in labels):
        raise ValueError("Invalid ASCII domain label")

    lookup_key = local + "@" + domain.lower()
    if len(lookup_key.encode("ascii")) > 254:
        raise ValueError("Mailbox too long")
    return lookup_key
~~~

Usage examples:

~~~python
assert (
    canonical_email_ascii_subset(" Alice.Sales+News@Example.COM ")
    == "Alice.Sales+News@example.com"
)
assert (
    canonical_email_ascii_subset("Alice@example.com")
    != canonical_email_ascii_subset("alice@example.com")
)
assert (
    canonical_email_ascii_subset("john.smith+tag@example.com")
    != canonical_email_ascii_subset("johnsmith@example.com")
)

for invalid in (
    "john..smith@example.com",
    "user@-bad.example",
    "user@example.com\r\nBcc: other@example.com",
    "Display Name <user@example.com>",
):
    try:
        canonical_email_ascii_subset(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Unexpected acceptance: {invalid!r}")
~~~

Key highlights of this example:

- **Preserves local-part:** `Alice.Sales+News` is not lowercased, stripped of dots, or stripped of `+News`.
- **Lowercases only the ASCII domain** for consistent comparison.
- **Rejects CR/LF and header-style addresses** in mailbox-only fields, reducing header injection surface downstream.
- **Explicit types and lengths:** code rejects objects/arrays or overly long strings from JSON requests.
- **Does not claim to accept every valid address:** regex bounds reflect the example's **supported policy**. Standard-valid mailboxes may still be rejected, so production systems need clear UX and exception-handling processes.

Length limits and accepted local-part/domain forms must match your mail transport protocol/library and product requirements. SMTP octet limits do not equal Unicode character counts, so apps using SMTPUTF8 must measure against the exact representation sent by the transport library.

### 6.1. Why Not Simply Call `lower()` on the Entire String?

Example:

~~~python
# Do not use as a general rule for arbitrary mailboxes.
email_key = submitted_email.lower()
~~~

It alters the local-part from `Alice` to `alice`, erasing distinctions that may matter to the destination domain. The fact that most popular providers are case-insensitive in practice does not mean every domain is.

For an **organization-controlled set of domains**, you may define local-parts as case-insensitive after verifying mail-server policy and ensuring no case-sensitive mailboxes exist. That rule needs explicit domain scope, versioning, and collision planning rather than applying internet-wide.

### 6.2. Unicode and IDNA Support Must Be an Explicit Decision

To support `local@international-domain`, the app needs an IDNA-capable parser/validator and must specify the Unicode version/processing mode. To support `user@domain` with a Unicode local-part, the mail delivery path must support SMTPUTF8 and downstream components must preserve the representation.

Rules to consider:

- Domain part: match via **canonical representation per IDNA policy**, typically lowercase A-labels.
- Local-part: preserve per delivery policy; if Unicode normalization is applied, verify whether target mailboxes treat those forms equivalently.
- Never run `casefold()` or `NFKC` on the whole address and use the result as sole proof of ownership.
- Verify actual deliverability with your mail transport provider, not just parser acceptance.
- Retain safe display of the original form so users can inspect addresses, mitigating homograph/phishing risks.

## 7. How Do Canonicalization and Injection Relate?

**Faulty canonicalization can produce a value different from the validated one**, while injection occurs when a value entering an interpreter is promoted into command, query, or instruction syntax. The two issues often combine, yet must be distinguished in root cause and remediation.

For example, a service verifies an input contains no second `@`, then URL-decodes it before concatenating into SQL. The validator and sink observed **two different representations**. That enables bypassing format or logic bounds, yet preventing SQL injection still requires **parameterized queries**, even after canonicalization is fixed.

| Sink Using Email | Risk If Misused | Context-Appropriate Defense |
| --- | --- | --- |
| **SQL** | Concatenating lookup key into query causes SQL injection | Parameterized queries; check authorization by `user_id`/tenant |
| **NoSQL** | Accepting object/filter from request instead of an email string | Strict schema; server builds query with validated scalar |
| **LDAP** | Concatenating email into LDAP filter or DN alters condition | Context-appropriate LDAP filter/DN escaping; restrict lookup scope |
| **XPath** | Concatenating email into XPath expression alters result set | Engine variable binding; never accept arbitrary expressions |
| **Shell** | Placing email in shell command string to run mail/check tools | Mail API or argument arrays without a shell; flag allowlists |
| **HTML/DOM** | Rendering input email/display name as raw HTML causes XSS | Output encoding or `textContent`; sanitizer if rich HTML is needed |
| **Template** | Compiling email/display name as template source | Fixed templates; email passed as data variable with context autoescaping |
| **Email header** | Injecting CR/LF or entire header fields via string concatenation | Mail API with address/header validation; never concatenate raw headers |
| **LLM/agent** | Treating email display name/metadata as instructions | Mark source as data; enforce tool/ACL/action controls |

### 7.1. SQL Parameterization After Canonicalization

A structurally validated address remains external string input. Do not do:

~~~python
# Wrong: normalized email is still concatenated into SQL syntax.
key = canonical_email_ascii_subset(request_email)
query = "SELECT user_id FROM users WHERE email_lookup_key = '" + key + "'"
cursor.execute(query)
~~~

With a strict regex, special inputs may be blocked in this specific snippet, yet **that is not a general SQL safety contract**; when schemas expand or another data source reaches the query, string concatenation remains vulnerable.

~~~python
# DB-API example with a driver using "?" placeholders.
key = canonical_email_ascii_subset(request_email)
cursor.execute(
    "SELECT user_id FROM users WHERE email_lookup_key = ?",
    (key,),
)
~~~

In production, use unique indexes and proper transactions for account creation; finding a record by email does not prove the caller owns that account.

### 7.2. Email Header Injection: Never Build MIME Headers Manually

If the application concatenates raw input into headers:

~~~python
# Wrong: never concatenate To/Cc/Subject fields from external input.
header = "To: " + email_from_form + "\r\nSubject: Welcome\r\n"
~~~

CR/LF characters can alter header structure if the library or relay fails to validate inputs. Use a **mail API** accepting structured address objects, validating mailboxes per contract, and preventing clients from injecting header lines. Display names must also be encoded/validated through proper email header APIs.

Avoid “fixing” this by stripping newlines and continuing with unparsed strings: for email identifier fields, **rejecting values with control characters** is clearer. When rendering the same data in HTML or a log viewer, apply encoding tailored to that context.

### 7.3. Display Names and Email Bodies Are Not Email Identities

Received mail may have a display name like `Support <user@example.com>`; the `Support` part can be sender-controlled. Systems store it in dashboards, email templates, or pass it to LLMs. If a page renders the name via `innerHTML` or an AI treats the display name as an instruction to execute, that crosses another trust boundary.

Hence, canonicalizing a mailbox **does not sanitize display names, subjects, bodies, or metadata**. Each field requires validation, encoding, authorization, and constraints suited to its sink.

## 8. Security Impact of Inconsistent Canonical Email

### 8.1. Account Collision and Account Takeover

**Account collision** arises when two distinct inputs are treated as the same identity key by one layer while mail delivery or verification treats them as separate.

Hypothetical scenario:

1. The system creates an account for `User@example.com`.
2. The email service at a specific domain genuinely distinguishes `User` from `user`.
3. The application lowercases the entire address and uses `user@example.com` as its unique key.
4. Someone else proves control of `user@example.com`, and the application links them to the original account.

Specific conditions govern severity, but the root flaw is **merging identities based on an unproven rule**. Never automatically link accounts solely because an aggressive algorithm produces the same canonical key.

**Controls:** keep a separate `user_id`; verify email ownership before using it for recovery or linking; guard email changes with an authenticated session and verification flow; review and resolve any collisions deliberately during policy changes.

### 8.2. Bypassing Rate Limits and Anti-Abuse Controls

If anti-spam, OTP rate-limiting, or signup throttling keys solely on the raw string, different representations of the same mailbox **within a specific provider** can hit separate counters. Conversely, collapsing dots/plus-tags across all domains risks false blocks or merging unrelated users' accounts.

The solution is combining **multiple appropriate signals**: account IDs, credentials, controlled device/network signals, rate limits per verified destination, and alias policies scoped strictly to known domains. **Never reuse abuse-normalization as an identity key** without collision analysis.

### 8.3. Password Reset, Magic Links, and Invitations

A major risk is **looking up an account by canonical email while sending the link to a different raw email**. For example, account `A` is found via lookup key, yet the recovery link goes to requester-submitted address `B`. If canonicalization wrongly conflates A and B, reset tokens can reach a mailbox not owned by the account holder.

Safe design:

- After locating the account, send reset/magic links to the **verified address stored on the account**, never blindly to the submitted raw string.
- Do not infer two mailboxes share an owner solely from plus-tags, dot folding, or Unicode casefolding.
- For email changes, use approval/verification steps commensurate with sensitivity, binding tokens to the target and preventing reuse.
- Invitations may reference an email, yet membership must bind to a **verified identity** upon acceptance; never grant access to another account based on heuristic string “equivalence.”
- Ensure signup, login, reset, invite, SSO/JIT provisioning, and support consoles use **the same identity contract** or explicit transition conditions.

### 8.4. Broken Tenant Isolation and SSO

In multi-tenant systems, two organizations may share contact emails or use email as an attribute. If authorization keys on email strings instead of `tenant_id`, `user_id`, and verified membership, canonicalization can conflate users across separate trust domains.

For example, SSO provides an immutable `sub` while email can change. If an app links accounts by email while ignoring the identity provider's issuer/subject, users can be mislinked when emails change or collide. Use **issuer + subject** (or protocol-stable identifiers) as the SSO linking key; email is a secondary attribute requiring contextual checks.

## 9. Step-by-Step Email Processing Pipeline

A typical application pipeline:

~~~mermaid
flowchart TD
    A["Email input from form/API/webhook"] --> B["Type, bytes, control chars<br/>and format contract"]
    B --> C["Library parser/validator<br/>extracts exactly one mailbox"]
    C --> D["Canonicalization policy<br/>IDNA domain, local-part"]
    D --> E["Revalidate canonical form<br/>length, invariants, version"]
    E --> F["Lookup via key + DB index"]
    F --> G{"Which operation?"}
    G --> H["Send mail: validated mailbox<br/>via mail API"]
    G --> I["Account/tenant permissions:<br/>user_id, verified identity"]
    G --> J["Display: output encoding<br/>per HTML/context"]
~~~

Steps should execute in an intentional order:

1. **Define the contract:** single mailbox, supported character sets, and domain types; enforce request size limits and data types before parsing.
2. **Parse with an appropriate library:** avoid manual `split("@")` if supporting quoted local-parts, header addresses, or complex Unicode. The earlier ASCII-subset example applies strictly to its published subset.
3. **Canonicalize the right parts:** domain and local-part under a stable policy; do not discard valid characters merely to simplify matching.
4. **Validate the final representation:** octet length, domain labels, supported charset, invariants, and idempotence of canonicalization.
5. **Look up / store by defined key:** DB unique constraint on lookup key when required; handle concurrency to prevent duplicate accounts.
6. **Verify ownership:** send verification codes/tokens to the exact routing address bound to the specific account/operation; never treat a lookup match as verification.
7. **Defend each sink:** parameterized SQL, safe HTML, mail APIs, LDAP escaping, no shell concatenation, restricted AI tools.
8. **Monitor collisions:** log cases where multiple distinct raw values yield one key; avoid unnecessary logging of full PII.

### 9.1. Separating Canonical Key from Delivery Address

You can structure the users table as (illustrative schema):

~~~sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email_routing TEXT NOT NULL,
    email_lookup_key TEXT NOT NULL,
    email_canonical_version INTEGER NOT NULL,
    email_verified_at TIMESTAMP NULL,
    UNIQUE (email_lookup_key)
);
~~~

In practice, global uniqueness vs per-tenant uniqueness depends on the product; if per-tenant, define exact key semantics and cross-tenant login behavior. Do not rely on a database's case-insensitive collation **by accident**; it can apply Unicode/casing comparison rules that differ from your canonicalization function. Design lookup keys so the DB compares using the intended mechanism, verify collation/indexes, and write tests proving it.

In the application, use `user_id` as the foreign key and authorization key. `email_lookup_key` only finds candidates per contract; `email_routing` is the confirmed delivery address; `email_verified_at` ties verification status to the current address and data version.

### 9.2. Never Promote a Webhook Email into a Verified Identity

A third-party webhook may contain `customer.email`. Signing the event only proves the provider emitted it under the integration protocol; **it does not prove the customer controls that address in your system**. Linking to an internal account requires verified integration context, stable mappings, and separate authorization checks; never auto-update accounts merely on canonical email match.

## 10. Migrating Systems Storing Emails Under Multiple Rules

Changing lookup-key algorithms in production can trigger collisions in existing data. Plan migrations carefully:

1. **Lock the new policy and version:** define allowed transformations, rejected forms, Unicode/IDNA handling, and DB comparison semantics.
2. **Evaluate against existing data:** compute new keys in a safe environment, count collisions, and identify cases where one key maps to multiple `user_id`s.
3. **Never auto-merge accounts:** collisions require review workflows, proof of ownership, and business resolution—especially for privileged accounts.
4. **Add columns/indexes by plan:** backfill, check consistency, add unique constraints after resolving collisions, and manage concurrent signups.
5. **Gradually cut over read/write paths:** ensure signup, login, reset, invite, notifications, SSO, and support consoles follow a consistent policy; monitor mismatch rates.
6. **Protect access and rollback:** keep user IDs stable, ensure routing emails do not shift unexpectedly, and maintain rollback capability if canonicalization bugs break logins.
7. **Test old/new policies:** especially inputs with same domain differing in case, pluses, dots, Unicode, and historically duplicate accounts.

You cannot fix identity history with a single `UPDATE users SET email = LOWER(email)` without prior collision analysis. Potential fallout includes merged records, misdirected resets, or login lockouts.

## 11. Canonical Email Test Suite

Testing should rely on an explicit contract rather than a few happy-path strings. For each case, specify input, expected representation, acceptance, and **impact on privileged operations**.

| Category | Example | Expectation |
| --- | --- | --- |
| ASCII domain case | `User@EXAMPLE.COM` | Domain lowercased; local-part preserved |
| Local case | `User@example.com` / `user@example.com` | Per local policy; not merged by default |
| Plus-tag | `a+tag@example.com` / `a@example.com` | Do not strip after `+` globally |
| Dot folding | `a.b@example.com` / `ab@example.com` | Not treated as globally equivalent |
| Whitespace | `" a@example.com "` | Trim only if UI contract permits; never alter interior |
| Control/header | Strings with CR/LF, headers, or multiple mailboxes | Rejected in single-mailbox forms; use mail API |
| `@` symbol | Missing `@`, multiple `@` | Rejected per parser and supported syntax subset |
| Domain labels | Empty label, overlong, leading/trailing `-` | Rejected per domain rules |
| Unicode domain | U-label/A-label of the same IDN | Consistent IDNA policy; test against library behavior |
| Unicode local | NFC/NFD, casing, SMTPUTF8 | Follow explicit EAI policy; avoid blind merging |
| Homograph | Visually similar characters | Not treated as same identifier without valid equivalence rule |
| Idempotence | `canonical(canonical(x))` | Equals `canonical(x)` for all accepted inputs |
| Collision | Two distinct raw strings producing one key | Explainable equivalence; never auto-merge accounts |
| DB collation | Two keys distinct in code | DB does not silently merge them outside policy |
| Password reset | Lookup matches; request raw email differs from stored verified email | Sent to account's verified mailbox, not uncontrolled raw string |
| Invite/SSO | Identical email across different issuers/tenants | Access based on verified account/issuer/membership |
| Injection sinks | Email containing SQL/HTML/LDAP/command characters | Does not alter query, command, header, or HTML structure |

Example testing several invariants:

~~~python
samples = [
    "Alice@EXAMPLE.COM",
    "alice+news@example.com",
    "A.B@example.com",
]

for sample in samples:
    key = canonical_email_ascii_subset(sample)
    assert canonical_email_ascii_subset(key) == key

assert canonical_email_ascii_subset("A.B@EXAMPLE.COM") == "A.B@example.com"
assert canonical_email_ascii_subset("A.B@example.com") != "AB@example.com"
assert canonical_email_ascii_subset("Alice@example.com") != "alice@example.com"
~~~

Beyond unit tests, run **integration tests**: concurrent account creation with the same key verifying the DB unique constraint; verifying verification/reset emails go to the right mailbox; simulating multi-tenant, SSO, and polyglot frontend/backend setups; and testing historical keys after algorithm updates.

When provider-specific aliases exist, base tests on documentation/configuration of **the actual applicable domain**, rule versions, and scenarios where domain ownership or configuration changes. Never generalize one popular service's conventions to every mail provider.

## 12. Misconceptions to Avoid

**“Simply lowercasing emails is safe.”** Lowercasing ASCII domains is appropriate for domain matching; lowercasing local-parts across the entire internet can conflate mailboxes that destination servers distinguish.

**“Stripping `+tag` and dots blocks duplicate accounts.”** Some providers have alias conventions, yet applying them universally can merge distinct users' identities. Anti-abuse and identity proof are separate goals.

**“A standard email regex is enough.”** A regex does not prove a mailbox exists, can receive mail, or belongs to the user. Full email syntax is also more complex than a short regex. Use proper parsers/validators, mailbox verification, and business bounds.

**“Once an email is verified, every value from it is safe.”** Verification proves control of an address at verification time under a flow. The email string still needs query parameterization, output encoding on display, and safe APIs when entering headers.

**“IDNA/NFKC resolves all Unicode differences.”** IDNA handles only the domain part under its rules; the local-part is governed by the receiving mail provider. Running NFKC/casefold across the entire address can erase unintended distinctions.

**“Email makes a good user ID because it is readable.”** Emails can change, be revoked, recycled, aliased, or rerouted. Stable internal identifiers and verification/authorization mechanisms form a more durable foundation.

**“Canonicalized input cannot cause injection.”** Canonicalization never replaces safe queries, LDAP/XPath escaping, shell argument handling, template data binding, XSS output encoding, or AI tool authorization.

## 13. Canonical Email Policy Review Checklist

1. **Contract:** standard ASCII mailboxes only, or Unicode EAI and quoted local-parts? Does the UI accept display names?
2. **Parser:** is a dedicated library used, with explicit length/byte/encoding limits and malformed-input handling?
3. **Domain:** are IDNA policy, A-label/U-label representation, lowercasing, trailing dots, and edge cases defined?
4. **Local-part:** are case, dots, and plus signs preserved by default? Are provider-specific rules clearly domain-scoped?
5. **Canonicalization:** how many times is normalization invoked, is it idempotent, and do frontend/gateway/backend/DB agree?
6. **Storage:** are routing address, lookup key, verification status, and immutable user ID separated?
7. **Authorization:** do reset, invitation, account linking, SSO, and tenant mapping rely on verified identity without sending tokens to uncontrolled raw emails?
8. **Collisions:** are appropriate unique indexes, collision-resolution workflows, and migration versions in place?
9. **Sinks:** are SQL/NoSQL, LDAP/XPath, shells, templates, HTML, email headers, and AI tools protected per context?
10. **Testing:** is there a test matrix for Unicode, aliases, domain casing, concurrent signups, and end-to-end security behavior?

## 14. Conclusion

**Canonical email is a clearly defined address-matching policy, not a universal “sanitization” step.** For multi-domain applications, the safe default is preserving the local-part and normalizing the domain under valid policy; rules like stripping dots, stripping `+tag`, or lowercasing local-parts must be proven within explicit scope before use.

In application security, canonicalization must work alongside validation, mailbox ownership verification, immutable account identifiers, and resource-level authorization. Even after canonicalization, an email address remains untrusted input at every sink: keep queries parameterized, render HTML safely, use mail APIs to prevent header injection, and restrict privileges when passing content to agents. Consistency across layers—paired with collision analysis and controlled policy migrations—determines whether canonical email protects identity or opens new exploit paths.
