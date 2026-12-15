# Email header injection: controlling CRLF, recipients, and email message structure

> **Chapter:** Log and CSV injection  
> **Lesson:** Email header injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection flaws where untrusted data is interpreted as commands, queries, or executable syntax. Related scope includes SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, learners can:

1. Explain how **email header injection** occurs when low-trust data is processed as **header syntax** rather than as the value of a single email field.
2. Distinguish **Internet Message Format (RFC 5322)**, **MIME**, **SMTP envelope**, message body, and how applications represent them.
3. Understand the roles of CR (`\r`), LF (`\n`), **CRLF**, header folding, and why raw "header lines" must never be concatenated from request data.
4. Identify commonly exposed fields: `Subject`, `From`, `To`, `Cc`, `Bcc`, `Reply-To`, `Content-Type`, `Content-Disposition`, and custom headers.
5. Design defenses using **typed mail APIs + per-field validation + recipient controls + sending authorization**, instead of a generic `escapeEmailHeader` function.
6. Understand when MIME/header encodings such as RFC 2047 and RFC 2231 apply, along with limitations around SMTPUTF8/RFC 6532.
7. Implement, verify, and extend examples in Python `email`, Node.js/Nodemailer, and Java/Jakarta Mail.
8. Write unit, integration, and negative tests using **in-memory messages or fake SMTP servers** without emailing real addresses.
9. Connect this flaw with log injection, CSV formula injection, HTML email injection, open redirects, email spoofing, and abuse prevention.

## 1. What is email header injection?

An email carries metadata fields such as sender, visible recipients, subject, date, and body content. **Email header injection** is a flaw where an application lets an untrusted string influence **header field boundaries or grammar**, introducing or altering fields outside developer intent.

For example, in a contact form:

```text
Sender name: An
Reply email: an@example.test
Subject: Hỏi về đơn hàng
Message: ...
```

The application intends to produce:

```text
From: Support <support@example.test>
To: helpdesk@example.test
Reply-To: an@example.test
Subject: Hỏi về đơn hàng
```

Yet if the system builds raw header strings by concatenating input into `Subject` or `Reply-To`, a value containing **literal line-break characters** can be treated by an unsafe program or intermediate layer as starting another field.

Possible consequences, depending on the stack:

- Injecting extra `Cc`/`Bcc` or unintended header fields.
- Altering `Reply-To` or displayed message metadata.
- Causing rejections, parse errors, or broken body boundaries.
- Facilitating abuse of mail-sending functionality as an unwanted mailer.
- Disclosing sensitive content if the app actually **modifies SMTP envelope recipients** or the mail provider acts on injected headers.

**Crucial distinction:** seeing a `Bcc:` line inside raw text **does not prove mail was sent to that recipient**. Verify both the parsed message structure and the actual recipient list handed to transport / the SMTP envelope.

## 2. Email structure: headers, blank line, and body

In typical Internet Message Format, an email is structured as:

```text
From: Support <support@example.test>\r\n
To: helpdesk@example.test\r\n
Subject: Thông báo\r\n
Date: Mon, 30 Nov 2026 08:00:00 +0000\r\n
MIME-Version: 1.0\r\n
Content-Type: text/plain; charset=utf-8\r\n
\r\n
Xin chào,\r\n
Đây là nội dung thư.\r\n
```

In this diagram, `\r\n` represents the **two control characters CR and LF** forming protocol line endings; it does not mean literal backslashes and `r` appear on the wire.

Boundaries:

1. **Header section:** metadata fields at the top of the message.
2. **Empty line:** separator between the header section and the body.
3. **Body:** text content or MIME parts, which may legitimately contain newlines.
4. **MIME structure:** body may hold plain text, HTML, attachments, and boundaries.

If a program manually constructs:

```python
raw_message = "Subject: " + subject + "\r\n" + ...
```

without validating `subject`, it hands data control over **message syntax**. With a dedicated message builder, the application supplies **field values**, leaving parsing, folding, encoding, and serialization to the library.

**Do not ban all newlines in email bodies.** The body is where users legitimately write multiple lines; the flaw is allowing **newlines in input** to become **unintended structural boundaries at a header sink**.

## 3. CRLF: when data becomes syntax

Two critical control characters:

| Character | Code | Basic role |
|---|---|---|
| CR | `\r`, U+000D, ASCII byte 0x0D | Part of CRLF |
| LF | `\n`, U+000A, ASCII byte 0x0A | Part of CRLF |
| CRLF | `\r\n` | Traditional line terminator in Internet Message Format |
| Space/TAB | ` ` / `\t` | Can participate in folding whitespace in header grammar |

Illustrative **data that must be rejected as a subject**:

```text
Tình trạng đơn hàng\r\n
X-Test-Marker: unexpected\r\n
```

In an unsafe raw message builder, those separators can produce the shape of an extra header. `X-Test-Marker` is a benign test marker, **not a request to send mail, add Bcc, or alter credentials**.

Some modern email libraries **reject CR/LF in header values** or serialize fields properly. Still:

- Never assume all library versions or providers reject identically.
- Some SDKs accept **raw MIME message bytes** or custom headers requiring app-level policy.
- **Semantic injection** can occur even without CRLF when input violates address-field grammar.
- **Envelope recipients** may be controlled by an entirely separate argument even when message headers are safe.

Testing `"\r\n"` and observing an exception is therefore not enough to declare the entire mail system safe.

## 4. Header folding is not inherently a vulnerability

Email headers can be long, and in standard format a header is **folded** across multiple physical lines. Continuation lines begin with **WSP** (space or horizontal tab), so they remain part of the preceding header per specification rules.

Readable example:

```text
Subject: Một tiêu đề dài được trình bày
 trên dòng tiếp theo
```

**Header folding generated by a trusted library is valid in supported contexts.** Do not write tests demanding an entire raw MIME message contain **zero CRLF**, because valid emails require CRLF to separate headers and the body.

Distinguish:

- **Untrusted input:** must never supply CR/LF to define field boundaries.
- **Library serializer:** may intentionally emit CRLF + WSP inside properly encoded, controlled headers.
- **Receiving parser:** must unfold per standards and policy.

**An input containing `"\n X"` must still be rejected as a user subject** even though it resembles folded continuation. Folding is the library's responsibility, never the caller's.

## 5. Source → mail header sink → transport model

```text
Untrusted source
HTTP form / JSON / webhook / database
       |
       v
Validation + authorization
       |
       +-----------------------+
       |                       |
       v                       v
Subject / display name      Recipient candidate
text input                  email address
       |                       |
       v                       v
Header-specific APIs         Address validation +
setSubject / EmailMessage    recipient permission
       |                       |
       +-----------+-----------+
                   |
                   v
             Message builder
        header encoding / MIME parts
                   |
                   v
           Mail transport/provider
           SMTP MAIL FROM / RCPT TO
                   |
                   v
             Mail infrastructure
                   |
                   v
             Mail client / inbox
```

There are **two distinct boundaries**:

1. **Message construction:** can data be interpreted as field syntax or MIME structure?
2. **Delivery authorization:** who does the system actually send to, under what identity, via which sender/provider, and with what permitted content?

A sound configuration might be:

- `From`: fixed service mailbox with verified sending permission.
- `To`: helpdesk address from trusted configuration.
- `Reply-To`: form submitter's email, validated as **a single mailbox**.
- `Subject`: bounded single-line text.
- `Body`: form content placed inside a MIME text part.

Never turn a user's `fromEmail` into `From` representing their domain when the service lacks authorization to send on their behalf.

## 6. Anti-pattern example: hand-assembling raw RFC 5322 messages

**Unsafe example solely for identifying the flaw**:

```python
def build_raw_mail_unsafe(subject, reply_to, body):
    return (
        "From: support@example.test\r\n"
        "To: helpdesk@example.test\r\n"
        "Reply-To: " + reply_to + "\r\n"
        "Subject: " + subject + "\r\n"
        "\r\n"
        + body
    )
```

Problems:

1. `subject` and `reply_to` can carry header field syntax.
2. No **address parser/validator** confirms `Reply-To` is a single mailbox.
3. No MIME encoding for Unicode or display formatting.
4. No size or data-type bounds.
5. Fails to separate **message serialization** from the **SMTP envelope**.
6. No authorization over who can create mail or send to which recipients.

**Never run this example against real mail transports.** It exists purely to show why raw string concatenation is not valid mail construction.

The right approach uses structured **message objects** and **recipient lists**, validated before handoff to transport.

## 7. How does email header injection differ from HTTP header injection?

Similarity: untrusted data enters a region of field metadata governed by **grammar and line boundaries**.

Differences:

| Property | Email message headers | HTTP headers |
|---|---|---|
| Typical standard | RFC 5322 + MIME and related extensions | HTTP semantics + version-specific message framing |
| Example fields | `Subject`, `To`, `Reply-To`, `Content-Type` | `Location`, `Set-Cookie`, `Cache-Control` |
| Folding/text encoding | Email-specific folding, encoded-words, UTF-8 per relevant specs | HTTP field rules and field-specific parameters |
| Envelope | SMTP `MAIL FROM` / `RCPT TO` separate from message headers | HTTP request/response routing differs from SMTP model |
| Common impact | Altered recipients/metadata, mail relay abuse | Response splitting, cache/redirect/cookie semantics |
| Defenses | Mail APIs + address objects + authorization | HTTP header APIs + field-specific construction |

Never take `escapeHttpHeader` or HTML escaping and apply it to email subjects. Likewise, MIME encoded-word is **not** an encoder for HTTP headers.

In both domains, **never building raw field lines via string concatenation** is a solid principle, yet specialized libraries still require valid input contracts.

## 8. Commonly overlooked input sources

Fields entering emails can arrive from:

- `Contact us` forms, support tickets, quote requests.
- Account display names, organization names, email subjects, and profile metadata.
- Product names, order names, filenames, or workspace names.
- Webhook payloads, partner metadata, CRM syncs.
- CSV imports used to send batch emails.
- Content stored earlier in databases, caches, or queues.
- System log/error text forwarded into alert emails.
- Tool outputs or AI-generated text.
- Email templates/previews editable by low-privilege users.

A string sitting in the database **does not automatically become a trusted header value**. If support stores a company name containing a newline and a mail job uses it in `Subject` days later, that is **second-order header injection** if the job uses raw concatenation.

Track **provenance + transformations + sink**, not merely request parameters named `subject`.

## 9. `Subject`: a single-line text field that must be serialized properly

A valid `Subject` may contain spaces, punctuation, and Unicode, yet user-supplied text must obey **application policy**.

A reasonable contract:

- Must be a string.
- Non-empty, or falls back to a server-decided default.
- Bounded in **code points** or serialized output byte length.
- Rejects `\r`, `\n`, NUL, and unnecessary control characters.
- Applies Unicode normalization if specified; never mutates content blindly.
- Disallows raw RFC 5322 syntax so callers cannot inject fields.
- Leaves header encoding and folding to the mail library when needed.

Examples:

```text
"Báo giá tháng 11"          -> valid text
"Thông báo & xác nhận"      -> valid text
"Dòng một\nDòng hai"        -> reject under single-line contract
"Kiểm tra\r\nX-Marker: x"   -> reject
```

There is no need to ban colons `:` or `@` in subjects; those are normal prose characters. The risk lies in **delimiters interpreted at the field-syntax level**, not punctuation in general.

## 10. Email addresses: do not treat an arbitrary string as one mailbox

A `To` or `Reply-To` field can carry mailbox syntax, display names, and in some contexts **address lists**.

When a form asks only for **one reply email**, the contract should enforce **a single mailbox**, never a raw `Reply-To` header value assembled by the user.

Distinguish:

- `address`: mailbox identifier, e.g., `person@example.test`.
- `display name`: visible name, e.g., `Nguyễn An`.
- `mailbox`: may combine display name + address on serialization.
- `address list`: multiple mailboxes per grammar.
- `SMTP envelope recipient`: address used for delivery, which may differ from header display.

**Never validate a mailbox solely by checking for `@`.** A simple regex may fit the subset of email addresses a product supports, yet cannot represent the full internationalized syntax and must state its limits explicitly.

Prefer a reputable address-validation library configured for **one mailbox**, combined with server-enforced sending authorization.

## 11. `To`, `Cc`, `Bcc`: three display fields, not the whole delivery mechanism

Common meanings:

- `To`: visible primary recipients.
- `Cc`: visible carbon-copy recipients.
- `Bcc`: blind-copy recipients in UI or send config; Bcc details **must not leak** to unauthorized recipients.
- **SMTP `RCPT TO` / provider recipients:** the destination list the transport actually delivers to.

Risk points:

1. Raw text containing `Bcc:` is not proof that recipient was added to the envelope.
2. If a mailer derives recipients from parsed headers or concatenates raw values, header injection **may** affect delivery depending on the library.
3. If an API lets users freely supply `Cc`/`Bcc` without authorization limits, that can be an **abuse/authorization bug** even with zero CRLF.
4. Provider SDKs often expose `to`, `cc`, `bcc` properties; spreading a client-supplied object into `sendMail` can grant callers excessive control.
5. Never log or display Bcc lists to unauthorized users.

**Use server-constructed recipient lists explicitly**, and inspect the actual list handed to transport.

## 12. SMTP envelope differs from message headers

SMTP delivers mail via a stateful command protocol where:

- `MAIL FROM` specifies the envelope sender / bounce address.
- `RCPT TO` specifies envelope recipients.
- `DATA` transmits message content (headers + body) once the SMTP session reaches that state.

Message headers like `From`/`To` sit **inside DATA**, rather than serving as direct substitutes for SMTP commands. Mail libraries/providers may infer the envelope from message fields or accept explicit envelope configuration.

Conceptual model:

```text
Message headers:
  From: support@example.test
  To: helpdesk@example.test
  Reply-To: visitor@example.test

SMTP envelope:
  MAIL FROM: bounce@example.test
  RCPT TO: helpdesk@example.test
```

If a test checks only raw `To: helpdesk`, it **has not proved** the transport lacks additional recipients. Where APIs support it, inspect **envelope recipients** or the recipient list captured in a fake transport / provider request.

**Never build SMTP command strings from user input.** Use a dedicated mail transport API, just as code uses SQL parameter binding instead of concatenating queries.

## 13. `From` and `Reply-To`: sending authority never comes from input

Contact forms commonly want staff clicking Reply to reach the customer's email.

Reasonable design:

```text
From: "Helpdesk" <support@example.test>
To: helpdesk@example.test
Reply-To: validated-visitor@example.test
```

Avoid:

```text
From: <raw address typed by visitor>
To: helpdesk@example.test
```

when sending through your organization's domain without authorization to send on behalf of `raw address`. Doing so hurts deliverability, breaks email authentication policies, and aids identity spoofing.

Controls:

1. `From` and SMTP sender belong to domains/identities **verified by the server/provider**.
2. `Reply-To` is a business-validated address, never a raw header line.
3. `displayName` is encoded by the mail library without manual quotes or angle brackets.
4. Form submitters never choose recipients or copies.
5. Never treat SPF/DKIM/DMARC as proof that input cannot cause injection.

**SPF/DKIM/DMARC** support sender authentication and domain policy; they do not replace application validation or safe mail header construction.

## 14. MIME: multipart bodies and per-part headers

An email can use MIME multipart structure:

```text
MIME-Version: 1.0
Content-Type: multipart/alternative; boundary="..."

--...
Content-Type: text/plain; charset=utf-8

Nội dung text.

--...
Content-Type: text/html; charset=utf-8

<p>Nội dung HTML.</p>
--...--
```

Notice there are also **MIME part headers** such as `Content-Type` and `Content-Disposition`. If an application concatenates filenames or content types into those headers, injection and serialization bugs still arise.

Do not inspect only top-level message headers. Review:

- Multipart boundary generation.
- Attachment filename serialization.
- Server-determined/verified MIME types.
- Library-managed `Content-Transfer-Encoding`.
- Inline attachments/content IDs.
- Provider raw MIME APIs.
- How mail clients render HTML and external resources.

**Never use raw string concatenation to construct MIME parts** when library APIs like `add_attachment`/`setContent`/`addPart` are available.

## 15. RFC 2047, RFC 2231, and UTF-8 in email headers

Email has a long ASCII history; Unicode personal names and subjects require standards-compliant encoding depending on field type and environment.

Three concept groups:

- **RFC 2047 encoded-word:** used for specific header text regions supporting encoded-word syntax, often appearing as `=?UTF-8?...?=` in raw messages.
- **RFC 2231 MIME parameter encoding:** extended parameters such as long/Unicode filenames in certain MIME headers.
- **RFC 6532 and SMTPUTF8 (RFC 6531):** internationalized email allowing UTF-8 in message headers where supported; if addresses or payloads require SMTPUTF8, the mail transport must support and negotiate the extension per protocol.

Not every field uses the same mechanism. An email address with a non-ASCII local part, a Vietnamese `Subject`, and a Unicode attachment filename are three distinct cases.

**Never manually insert RFC 2047 encoded-word strings into arbitrary fields.** Pass Unicode text and address/attachment objects to a compatible mail library so it selects the serialization matching policy and transport.

MIME's RFC 2231 is also **not identical** to `filename*` syntax in HTTP `Content-Disposition` (RFC 8187). Both carry extended parameters, yet contexts, specs, and interoperability must not be conflated.

## 16. Header encoding differs from email body encoding

Example:

```text
Subject: Báo cáo tháng 11
Body:
Xin chào,
Tôi muốn thêm một dòng nữa.
```

Users may legitimately put multiple lines into the **body**:

```python
body = "Dòng 1\nDòng 2\nDòng 3"
message.set_content(body)
```

The mail library handles MIME text content and required line endings per policy. You should not reject body newlines when multiline text is an intended feature.

However, passing that same `body` into `message["Subject"]` or building a raw `Content-Type` moves the data into a **header sink**, where grammar and permissions differ.

**The source does not make data safe; the sink determines how data is interpreted.**

## 17. Input validation: check by field and by authorization

A practical contract matrix:

| Data field | Who decides? | Validation/serialization |
|---|---|---|
| `From` | Trusted server/provider | Verified identity, address object |
| `To` | Server for contact forms; service policy for other workflows | Allowlist/ownership, mailbox objects |
| `Cc`/`Bcc` | Authorized feature | Recipient list with anti-abuse policy |
| `Reply-To` | Visitor may propose 1 mailbox | Validate single address, no CRLF, address object |
| `Subject` | Visitor/app text | Single-line, length/control chars, header API |
| `Body` | Visitor/content system | Text/MIME API; multiline permitted |
| `Attachment filename` | Server + valid metadata | Filename policy, MIME parameter serializer |
| `Content-Type` | Server | Approved MIME type, library API |
| Custom header | Server | Constant header name, typed/ASCII value |
| SMTP envelope | Mail service | Explicit sender/recipient policy; never raw input |

**Never write one generic `sanitizeEmail()` function** and apply it to every field. Email addresses, display names, filenames, and bodies obey different grammars.

Validation must inspect the **actual value right before the sink**, after defined parsing/Unicode normalization steps—not solely raw HTTP query bytes.

## 18. Control characters: beyond CRLF

For **user-supplied header text**, a single-line contract should generally reject:

- CR `\r` and LF `\n`, including standalone occurrences.
- NUL `\0`.
- C0 controls outside permitted text.
- DEL `U+007F`.
- Possibly C1 controls if unneeded by product policy.
- Oversized or wrong-type data.
- Unicode characters capable of display confusion or spoofing per threat model; do not equate them automatically with CRLF bytes.

**Never "fix" newlines by stripping them and continuing silently** when users deserve an explicit validation error; stripping alters intent, especially in addresses.

A policy might permit tabs in ordinary prose, yet should never let user-supplied tabs drive **header folding**. For simple contact-form subjects, rejecting tabs too is easy to justify.

## 19. JavaScript: single-line subject validator

This is a **pure function**; it does not send mail:

```javascript
function validateSubject(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Subject must be a string");
  }

  const value = raw.normalize("NFC");

  if (Array.from(value).length < 1 ||
      Array.from(value).length > 160) {
    throw new Error("Invalid subject length");
  }

  // Use a negative character class rather than relying on $
  // which can match before a trailing newline in some contexts.
  if (/[\u0000-\u001F\u007F-\u009F]/u.test(value)) {
    throw new Error("Control character in subject");
  }

  return value;
}
```

Why isn't this code called an "email header encoder"?

- It enforces only the **subject input contract**, without producing RFC 5322 message bytes.
- Unicode and long-line folding are handled by the **mail library**.
- The 160-code-point cap is an **illustrative limit**; deployments must also consider encoded byte size and provider caps.
- Content-policy issues like phishing or spam links belong to another layer.
- Never use this validator for email addresses or attachment filenames.

**Never rely on regex `/^[...]+$/` as your sole defense against trailing newlines in JavaScript**, because `$` can match just before a trailing line terminator in certain contexts. Test both `"A\n"` and `"A\r"`.

## 20. Python: single-line validator does not replace an email library

Python helper:

```python
import unicodedata

def validate_subject(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Subject must be text")

    value = unicodedata.normalize("NFC", raw)

    if not (1 <= len(value) <= 160):
        raise ValueError("Subject length is out of range")

    if any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F
        for ch in value
    ):
        raise ValueError("Control character in subject")

    return value
```

For Vietnamese strings, the helper allows ordinary accented characters, `&`, colons, and standard punctuation.

However:

- Unicode normalization does not replace address/destination validation.
- Python's `len()` counts Unicode code points, not encoded byte size.
- Email libraries may enforce line lengths, encodings, or folding different from app limits.
- If business rules genuinely allow multiline subjects (rare), define that feature explicitly rather than granting callers folding control.
- Never call `subject.replace("\\n","")` and assume output is always safe.

This helper produces only a **single-line value**. Message construction still requires a **dedicated header-aware mail API**.

## 21. Python `EmailMessage`: building messages with structured objects

Example using the Python standard library, creating an **in-memory message** without sending:

```python
from email.message import EmailMessage
from email.headerregistry import Address
from email import policy

SENDER = "support@example.test"
HELPDESK = "helpdesk@example.test"

def build_contact_message(subject, reply_address, body):
    safe_subject = validate_subject(subject)

    if not isinstance(body, str) or len(body) > 10_000:
        raise ValueError("Invalid body")

    # Assumes reply_address is validated as one mailbox by an
    # email-address library per product policy. Never accept raw address lists.
    validated_reply = validate_one_mailbox(reply_address)

    message = EmailMessage(policy=policy.SMTP)
    message["From"] = SENDER
    message["To"] = HELPDESK
    message["Reply-To"] = validated_reply
    message["Subject"] = safe_subject

    message.set_content(body)
    return message
```

To run this snippet, define `validate_one_mailbox` (shown below) and install the corresponding dependency.

Key layers:

1. `EmailMessage` manages **header fields and MIME bodies**, avoiding raw line concatenation.
2. `policy.SMTP` targets CRLF serialization suitable for the email package.
3. `From` and `To` are service-chosen constants.
4. `Reply-To` holds one validated mailbox, never an arbitrary raw header list.
5. `Subject` uses single-line text.
6. `set_content` handles body text, including valid newlines.
7. The function **does not send**; transport carries its own privileges and requires separate tests.

A safe mail library reduces syntax bugs, yet if an app assigns `message["To"]` from unchecked input, **no delivery authorization guarantee exists**.

## 22. Python: validating exactly one mailbox

One approach uses `email-validator`, which provides a dedicated address-checking API:

```python
from email_validator import (
    EmailNotValidError,
    validate_email,
)

def validate_one_mailbox(raw):
    if not isinstance(raw, str):
        raise ValueError("Expected one email address")

    if any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("Unexpected control character")

    if len(raw) > 320:
        raise ValueError("Email address is too long")

    try:
        result = validate_email(
            raw,
            check_deliverability=False
        )
    except EmailNotValidError as exc:
        raise ValueError("Invalid email address") from exc

    return result.normalized
```

**Important points:**

- `check_deliverability=False` checks **syntax and select address constraints**, without proving the mailbox exists or belongs to the submitter.
- The library has its own internationalization support and limits; pin versions and verify transport SMTPUTF8 support.
- Reject **address lists** such as `"a@example.test,b@example.test"` when the contract expects one mailbox.
- If the product needs a display name, collect it in a **separate field** and build an `Address` object via the mail library; never let users enter raw `"Name <addr>"` when the API expects a bare mailbox.
- Email validation does not replace policies on **who may send to whom** or anti-abuse controls.

Addresses like `visitor@example.test` are test fixtures, not real delivery targets.

## 23. Python: sender display names with `Address` objects

Display names can include commas, double quotes, Unicode, or spaces; never construct them manually:

```python
# Anti-pattern: manually assembling display name into a header string.
display = '"' + raw_name + '" <support@example.test>'
```

Constructing a mailbox structure from server-owned values:

```python
from email.headerregistry import Address

sender = Address(
    display_name="Bộ phận hỗ trợ",
    username="support",
    domain="example.test"
)

message["From"] = sender
```

For user-supplied names, still validate type, length, and control chars; leave syntactic quoting and encoding to the email library.

**Never let users pick `username`/`domain` in `From`** unless business logic genuinely authorizes sending on their behalf and the provider verified it. Display names and mailbox authority are separate concerns.

If the service needs to note the visitor's name, put it in the body or a policy-governed display field; never turn it into envelope authority.

## 24. Python: in-memory serialization and header-structure tests

A safe test without sending email:

```python
from email import policy
from email.parser import BytesParser

message = build_contact_message(
    subject="Hỏi về đơn hàng",
    reply_address="visitor@example.test",
    body="Xin chào.\nTôi cần hỗ trợ."
)

raw_bytes = message.as_bytes(policy=policy.SMTP)
parsed = BytesParser(policy=policy.default).parsebytes(raw_bytes)

assert len(parsed.get_all("Subject", [])) == 1
assert len(parsed.get_all("To", [])) == 1
assert len(parsed.get_all("Reply-To", [])) == 1

assert str(parsed["To"]) == "helpdesk@example.test"
assert "Xin chào." in parsed.get_body(
    preferencelist=("plain",)
).get_content()
```

Define `validate_subject` and `validate_one_mailbox` as above; the parser/charset handles Unicode subjects per policy.

**What this test does not prove:** who the **SMTP envelope recipients** are. Actual delivery recipients must be verified in transport/provider integration tests using a fake transport.

A raw value containing `X-Marker` inside the body does not mean it became a header. Tests must assert **field counts, values**, and MIME part structure.

## 25. Node.js/Nodemailer: building mail from structured fields

Example using Nodemailer and an **application-created** transport:

```javascript
const nodemailer = require("nodemailer");

const SENDER = {
  name: "Bộ phận hỗ trợ",
  address: "support@example.test"
};

const HELPDESK = {
  name: "Helpdesk",
  address: "helpdesk@example.test"
};

async function sendContactMail(transporter, input) {
  const subject = validateSubject(input.subject);

  if (typeof input.body !== "string" ||
      input.body.length > 10_000) {
    throw new Error("Invalid body");
  }

  // Requires a reliable one-mailbox validator in the app.
  const replyAddress = validateOneMailbox(input.email);

  return transporter.sendMail({
    from: SENDER,
    to: [HELPDESK],
    replyTo: [{ address: replyAddress }],
    subject,
    text: input.body
  });
}
```

Key details:

- `from`/`to` are never taken directly from `input`.
- `replyTo` is constructed from **one validated mailbox**.
- `subject` is text, not a raw MIME header line.
- `text` is plain-text content, which may be multiline.
- `transporter` must be configured by the service; callers never dictate SMTP server or credentials.
- Enforce rate limits, auth, and anti-spam controls per use case.
- Verify exact API behavior and internationalization support for your Nodemailer/dependency version.

**Never do `transporter.sendMail(req.body)`.** That lets requests dictate recipients, attachments, HTML bodies, custom headers, raw messages, or transport options.

## 26. Node.js: single-mailbox validator over a clearly defined subset

An application supporting only **simple ASCII mailboxes** can enforce a restricted subset without claiming to parse every RFC-valid address.

**Subset** example:

```javascript
function validateOneMailbox(raw) {
  if (typeof raw !== "string" ||
      raw.length < 3 || raw.length > 254) {
    throw new Error("Invalid address");
  }

  // Supports an ASCII subset only:
  // simplified dot-atom local-part + labeled hostname.
  // Does not support quoted local-parts or SMTPUTF8.
  const re = /^(?!.*\.\.)[A-Za-z0-9!#$%&'*+/=?^_\x60{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_\x60{|}~-]+)*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/;

  if (!re.test(raw) || /[\r\n\0]/.test(raw)) {
    throw new Error("Unsupported email address");
  }

  return raw;
}
```

**Important scope warnings:**

- This regex illustrates bounding **a subset**; it is **incomplete** for all valid emails and does not validate full DNS/IDN/label-length constraints.
- `A-Za-z0-9-` in hostnames allows labels starting or ending with `-`; production use should rely on a dedicated validation library.
- For internationalized addresses, use an address validator supporting Unicode/IDNA and verify transport SMTPUTF8 support.
- Never `trim()` and silently accept an address that originally contained out-of-contract controls or separators.
- Never call `split(",")` to parse addresses from a single-mailbox form field.
- **Authorization/recipient restrictions** remain separate from syntax validation.

In production, **prefer a dedicated email address parser/validator** with explicit policy instead of stretching this regex for edge cases.

## 27. Nodemailer: testing with `streamTransport`, without real delivery

Nodemailer offers an **in-memory** transport mode for testing, such as `streamTransport`.

```javascript
const nodemailer = require("nodemailer");
const assert = require("node:assert/strict");

async function buildForTest(input) {
  const transporter = nodemailer.createTransport({
    streamTransport: true,
    buffer: true,
    newline: "windows"
  });

  const result = await sendContactMail(transporter, input);

  return {
    raw: result.message.toString("utf8"),
    envelope: result.envelope
  };
}

async function testMail() {
  const result = await buildForTest({
    subject: "Hỏi về đơn hàng",
    email: "visitor@example.test",
    body: "Xin chào.\nDòng 2."
  });

  assert.ok(result.raw.includes("Subject:"));
  assert.ok(result.raw.includes("Reply-To:"));
  assert.deepEqual(result.envelope.to, ["helpdesk@example.test"]);
}

testMail();
```

Notes:

- `streamTransport` **does not connect to a real SMTP server**; suitable for serialization smoke tests.
- `result.envelope` reflects recipients under this transport model; for other providers, inspect captured provider requests or SMTP transcripts separately.
- Having CRLF across the raw MIME message is **expected**; tests should parse fields rather than banning CRLF across the whole message.
- Do not assert that a Unicode subject always appears verbatim in raw bytes; it may be RFC 2047 encoded.
- This snippet relies on the subset `validateOneMailbox` and `validateSubject` from section 19.
- In a real project, integrate promises into a proper test runner instead of invoking and leaving unhandled rejections.

**Passing a `streamTransport` test does not prove a production mail provider shares the same policy**, since provider APIs, custom headers, recipients, and SMTPUTF8 support can differ.

## 28. Java/Jakarta Mail: `MimeMessage` and `InternetAddress`

Jakarta Mail provides APIs separating addresses and subjects from raw header lines.

Java example (snippet assumes configured `Session`/transport):

```java
import java.nio.charset.StandardCharsets;
import jakarta.mail.Message;
import jakarta.mail.Session;
import jakarta.mail.internet.InternetAddress;
import jakarta.mail.internet.MimeMessage;

public final class ContactMail {
    public static MimeMessage build(
            Session session,
            String safeSubject,
            String safeReplyMailbox,
            String body) throws Exception {

        // Inputs must pass validation and authorization
        // rules before calling the builder.

        MimeMessage message = new MimeMessage(session);

        message.setFrom(
            new InternetAddress("support@example.test")
        );

        message.setRecipient(
            Message.RecipientType.TO,
            new InternetAddress("helpdesk@example.test")
        );

        InternetAddress reply = new InternetAddress(
            safeReplyMailbox, true
        );
        reply.validate();
        message.setReplyTo(new InternetAddress[] { reply });

        message.setSubject(
            safeSubject,
            StandardCharsets.UTF_8.name()
        );

        message.setText(
            body,
            StandardCharsets.UTF_8.name()
        );

        message.saveChanges();
        return message;
    }
}
```

**Notes:**

- `InternetAddress(..., true)` and `validate()` check library syntax, yet **do not prove the mailbox belongs to the user**.
- `safeSubject` must be checked earlier for single-line, length, and control chars.
- `From`/`To` are service constants; never pass raw user input to `setRecipients` when only one helpdesk target is intended.
- Never call `addHeader("Bcc", raw)` or populate message headers from an external map.
- Configure mail `Session` and `Transport` with backend credentials/policies; never from requests.
- `jakarta.mail` package names and runtime behavior depend on version; older projects may use `javax.mail`.

Transport behavior requires separate tests with a fake SMTP server or provider test mode; this example **only builds the message**.

## 29. Email provider APIs: JSON must also obey a schema

Some mail services use HTTP JSON APIs:

```json
{
  "from": "support@example.test",
  "to": ["helpdesk@example.test"],
  "reply_to": "visitor@example.test",
  "subject": "Hỏi về đơn hàng",
  "text": "Xin chào."
}
```

This removes the burden of building raw RFC 5322 strings, yet does not automatically guarantee safety:

- Never forward `req.body` verbatim to the provider.
- The server must decide `from`, recipients, templates, and allowed custom headers.
- Providers often accept `raw`, `headers`, `bcc`, `attachments`, and advanced options; never expose them to clients unnecessarily.
- Validate single-mailbox `reply_to` and `subject` per contract.
- Providers/APIs may serialize or normalize differently from local mail libraries.
- Enforce rate limits, API key protection, billing/quota controls, and verified webhooks.
- Test the **exact provider payload** and recipients with a mock HTTP client rather than sending real external mail.

**Typed APIs provide syntactic control; application policy governs which capabilities callers may invoke.**

## 30. Custom headers: never accept arbitrary names or values from form submitters

Sometimes a system wants to attach `X-Request-Id`, campaign IDs, or trace metadata.

Poor pattern:

```javascript
// Anti-pattern if req.body.headers is client-supplied.
transporter.sendMail({
  ...trustedMessage,
  headers: req.body.headers
});
```

Clients can pick unexpected metadata fields and values. Instead:

```javascript
const mailOptions = {
  from: SENDER,
  to: [HELPDESK],
  subject: validateSubject(input.subject),
  text: input.body,
  headers: {
    "X-Request-Id": validatedServerRequestId
  }
};
```

Here `validatedServerRequestId` comes from server tracing with a strict schema like UUID or ASCII token. If clients may choose select metadata, use an **approved field-name mapping** and validate each value; never allow callers to write raw `Content-Type`, `MIME-Version`, `From`, or `Bcc` via custom headers.

**Server-chosen header names** and **typed header values** are two distinct defensive steps.

## 31. Email templates and HTML bodies are not header grammar

An email with an HTML body:

```html
<p>Xin chào, <strong>Nguyễn An</strong>.</p>
```

When users control text inserted into HTML bodies, apply **HTML output encoding or sanitization** matching your rich-content policy. That is a **different sink** from `Subject` or `Reply-To`.

Safer example:

```python
from html import escape

name = "Nguyễn An"
html_body = "<p>Xin chào, " + escape(name) + ".</p>"
message.add_alternative(html_body, subtype="html")
```

With template engines, pass data as context variables rather than concatenating request data into template source. HTML emails can also contain links, images, and URLs requiring URL scheme/host policies and resource-loading considerations.

**HTML escaping does not prevent header injection**, and **mail header encoding does not prevent HTML injection** when data enters an HTML email body.

## 32. `Subject`/`From` spoofing and deliverability

Form abusers may try to make emails appear as if they came from another person or department. Two risks exist:

1. **Header injection / structural manipulation:** changing or adding fields when raw input crosses header boundaries.
2. **Identity spoofing / application policy:** the app intentionally lets callers set `From`/display names or phishing content beyond their authority, even with valid serialization.

Additional controls:

- Use verified sender domains.
- Configure SPF, DKIM, and DMARC per domain and mail provider policies.
- Never let users set arbitrary `From` addresses.
- When displaying a visitor's name, label it clearly so it cannot impersonate internal systems.
- Audit actual recipients, templates, sending identities, and request origins.
- Curb spam/phishing abuse with quotas, CAPTCHAs, or rate limiting as appropriate.
- Maintain provider reputation controls and unsubscribe/compliance mechanisms for campaigns.

**DKIM signs message content as transmitted; a message carrying wrong fields because the app built them poorly can still be signed and sent.** Never cite DKIM pass as proof of no header injection.

## 33. SMTP command/data injection differs from header injection

Low-level APIs may let callers construct SMTP commands or raw `DATA`. That is a **different surface** from message header construction.

Boundary:

```text
User-supplied email address
        |
        v
Application recipient validation
        |
        v
Mail API with recipient objects
        |
        v
SMTP transport manages:
  MAIL FROM
  RCPT TO
  DATA
  dot-stuffing / line termination
```

Never build:

```text
RCPT TO:<raw user string>\r\n
```

via string concatenation, as that creates **SMTP protocol injection** if the transport does not guard characters and session state. Use the library to pass validated mailbox addresses.

**SMTP dot-stuffing** is a separate mechanism when `DATA` lines begin with a period, distinct from CR/LF in `Subject`. The mail library should manage dot-stuffing, line endings, and SMTP state; the application must never hand-assemble it from raw input.

While this lesson centers on **email message headers**, always verify transport when auditing actual recipients.

## 34. Duplicate `From`/`To`/`Reply-To` fields: avoid ambiguous messages

A message containing multiple fields of the same name where the format expects a singleton can cause ambiguity or rejection depending on libraries and mail clients.

Tests should assert:

- Exactly one `From` per contract.
- Exactly one `Subject`.
- `To` contains only server-permitted addresses.
- `Reply-To` holds one mailbox if required by the feature.
- No unexpected `Cc`/`Bcc` fields appear.
- No unexpected custom headers exist.
- Valid MIME structure with properly serialized attachment filenames.

**Never simply check that the raw string contains `"Subject:"` once**; that substring can appear in the body or quoted values. Use an **email parser** to verify field counts and values.

Some message builders reject duplicate singleton headers; tests should reflect the specific library version's behavior. If an API allows adding raw headers, policy must still block out-of-contract fields.

## 35. Email header injection via stored values

A second-order scenario:

```text
Visitor enters organization name or ticket subject
              |
              v
Web app saves via prepared SQL statement
              |
              v
Queue passes ticket ID to job
              |
              v
Worker reads stored subject
              |
              v
Worker concatenates raw "Subject: " + dbValue
              |
              v
Mail provider/SMTP
```

Data from a database **does not automatically become a trusted header value**. Input-time validation may not cover legacy rows, imported data, or other update paths.

Defenses:

1. Use a **mail builder** at every email-creation site.
2. Validate fields wherever **data enters a header sink**, including from DBs or queues.
3. If legacy data violates contract, reject or fall back to a constant subject and log safely.
4. Never let background workers choose recipients beyond authorized scope.
5. Test upload → DB → queue → mail builder end-to-end with a fake transport.
6. Ensure retries do not send duplicate mail; enforce idempotency and sending quotas.

The same principle applies as stored XSS, second-order SQLi, or log injection: **low-trust data retains its risk across storage or databases**.

## 36. Connection to log injection: both mail and logs have line structure

A system may send alert emails from logs:

```text
HTTP request header / exception text
            |
            v
Log aggregator
            |
            v
Alert builder
            |
            v
Subject / body / custom email headers
```

If raw log lines become `Subject`, data can carry newlines or control characters. Defenses:

- Use structured field-based logs instead of concatenating raw lines from input.
- Choose `Subject` server-side or compose from **small safe tokens**.
- Place long/multiline error details inside the **body**, bounded and redacted.
- Never leak secrets into alerts or unauthorized email recipients.
- Pass **typed values** to the mail header builder, never raw log strings as MIME.
- If logs are exported to CSV, also check **CSV formula injection**.

**Log escaping is not mail header encoding.** A log representation may include literal `\n` characters; moving to a subject requires its own single-line policy.

## 37. Where does CSV injection relate?

Within the same chapter, **CSV formula injection** occurs when a data value is interpreted as a formula by spreadsheet software when opening a CSV file. It **differs** from email header injection.

Suppose a user-entered string flows to:

```text
CSV export -> spreadsheet parser
Email Subject -> RFC 5322 header parser
HTML email -> HTML parser
SMTP recipient -> mail transport/address grammar
```

Each sink differs:

- For CSV, address spreadsheet interpretation, field quoting, and policy-based formula prevention.
- For email subjects, use **single-line header APIs/encoding**.
- For HTML email bodies, use **HTML encoding/sanitization**.
- For email recipients, use **address validation + authorization**.

**CSV quoting** preserves cell boundaries in CSV without stopping formula evaluation in spreadsheets. Likewise, stripping CRLF alone does not enforce recipient authorization or prevent phishing logic in email.

There is no single **`escapeAllInjection`** valid for every parser.

## 38. Links, open redirects, and URLs in email

An email containing a button or link:

```html
<a href="https://app.example.test/orders/123">View order</a>
```

If users can supply arbitrary URLs placed as links in emails, **phishing / open redirect / link policy** issues can arise—even when headers are properly serialized.

Good design:

- Use route IDs or server-constructed URLs for internal features.
- Read public base URLs from trusted config, never raw `Host`/`X-Forwarded-Host`.
- Never place access tokens or passwords into external URLs.
- Password-reset and magic-login links need proper tokens, expiry/audience/state, and must never let clients pick arbitrary redirect origins.
- Perform HTML attribute encoding at the URL/HTML sink.
- If using tracking redirects, constrain destinations and redirect chains.

**Header injection is not open redirect**; they can coexist in one email workflow yet need separate testing and defenses.

## 39. Abuse prevention: avoid turning contact forms into mail relays

Even without header injection, a mail-sending endpoint can be abused if any client can:

- Choose `to`/`cc`/`bcc`.
- Choose `from`/sending domain.
- Trigger unlimited message volume.
- Send arbitrary HTML or attachments.
- Send to non-consenting recipients.
- Send targeted phishing URLs or content.

Layered controls by use case:

1. Recipient allowlists / verified opt-in / ownership checks.
2. Authentication/authorization or anti-abuse gates suited to the form.
3. Rate limits by account/IP/tenant and daily quotas.
4. Idempotency keys so retries do not generate duplicate mail.
5. Input size, attachment type/size, and template allowlists.
6. Redacted audit logs with request ID and recipient count.
7. Provider reputation and bounce/complaint handling.
8. Secret/API key protection and least-privileged send scopes.
9. Approval workflows where users can send broadcast emails.

**Blocking CRLF does not turn an open mail relay into a secure system.** It covers only one part of syntactic defense.

## 40. Email parser errors and error responses

When a mail library rejects a header value, the application must never leak stack traces or reflect raw input into another sink:

```javascript
// Anti-pattern: if err.message/raw input is concatenated into HTML.
res.status(400).send("<p>" + err.message + "</p>");
```

Or:

```javascript
// Anti-pattern: invalid subject placed into a response header.
res.setHeader("X-Invalid-Subject", input.subject);
```

Better pattern:

```json
{
  "error": {
    "code": "INVALID_MAIL_FIELD",
    "message": "Invalid email information.",
    "requestId": "opaque-request-id"
  }
}
```

Server logs should record error code, field name, request ID, size bounds, and provider outcome. Avoid logging raw messages, email bodies, and tokens, especially when containing personal data.

**Handling an error from one injection sink must never create a new injection sink** in HTTP headers, HTML error pages, logs, or CSV exports.

## 41. JavaScript unit tests: header text contract

Using `validateSubject` from section 19:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts ordinary Vietnamese subject", () => {
  assert.equal(
    validateSubject("Báo cáo tháng 11"),
    "Báo cáo tháng 11"
  );
});

test("rejects control characters", () => {
  const badValues = [
    "A\r\nX-Marker: demo",
    "A\n",
    "A\r",
    "\nA",
    "A\tB",
    "A\0B",
    "",
    "x".repeat(161),
    null,
    { subject: "Hello" }
  ];

  for (const value of badValues) {
    assert.throws(() => validateSubject(value));
  }
});

test("punctuation does not imply an extra header", () => {
  assert.equal(
    validateSubject("Đơn hàng: A&B"),
    "Đơn hàng: A&B"
  );
});
```

These tests verify **an input contract**. To prove no header injection occurs along the real send path, **parse serialized MIME** and inspect envelope recipients via a fake transport.

Never send real emails or attempt to inject external `Bcc`/addresses into unauthorized systems.

## 42. Python unit tests: builder rejects CRLF

Using `validate_subject`, `validate_one_mailbox`, and `build_contact_message` from earlier sections:

```python
import pytest

@pytest.mark.parametrize("subject", [
    "A\r\nX-Test-Marker: injected",
    "A\n",
    "A\r",
    "\nA",
    "A\x00B",
    "A\tB",
    "",
    "A" * 161,
])
def test_subject_rejects_controls(subject):
    with pytest.raises(ValueError):
        build_contact_message(
            subject=subject,
            reply_address="visitor@example.test",
            body="Plain text"
        )

@pytest.mark.parametrize("reply_address", [
    "a@example.test\nBcc: unexpected@example.test",
    "a@example.test\r",
    "a@example.test,b@example.test",
    "",
    None,
])
def test_reply_to_one_mailbox(reply_address):
    with pytest.raises(ValueError):
        build_contact_message(
            subject="Hello",
            reply_address=reply_address,
            body="Plain text"
        )
```

**Note:** dedicated email validators may differ on local/test-only domains or Unicode depending on version. For non-sending tests, pick addresses/fixtures supported by the library's syntax checker; enable deliverability checks only when workflows require them and test harnesses control DNS.

Tests must distinguish **expected validation exceptions** from dependency/setup failures. Avoid asserting "any exception passes" when a contract-specific exception type can be verified.

## 43. Testing message structure: the parser is the primary oracle

A serialized email message may contain:

- Encoded Unicode subjects.
- Valid folded header lines.
- MIME boundaries.
- `Content-Transfer-Encoding`.
- Multiple MIME parts.
- Encoded attachment filenames.

Hence a strong oracle is not "raw bytes contain no newline characters," but rather:

```text
For each accepted input:
  parsed message contains exactly the approved fields
  Subject decodes to approved subject text
  Reply-To resolves to one approved mailbox
  To resolves only to server-approved mailbox(es)
  no unexpected Cc/Bcc/custom fields exist
  body content remains in body, not in headers
  transport envelope recipients match policy
```

For rejected input:

```text
For each rejected input:
  no transport send occurs
  no partial message is enqueued for delivery
  no raw header fallback is used
  error does not leak data or create a new injection sink
```

**The parsing library in tests must be independent enough to validate output**, not merely repeating expected strings from the builder under test. Use standard language parsers or dedicated mail-capture tools in the test environment.

## 44. Integration testing with a fake SMTP server

End-to-end mail tests in local/staging can use:

- A fake SMTP server capturing mail inside an isolated environment.
- Provider test mode verified **not to deliver real mail**.
- Stream/in-memory transport paired with provider payload inspection.
- Network policies blocking outbound SMTP/HTTPS egress to external systems.

Assertions:

1. `MAIL FROM`/envelope sender is the approved system account.
2. `RCPT TO` contains only policy-authorized recipients.
3. No recipients arise from `Subject`/`Reply-To` text.
4. Parsed headers match exact counts and values.
5. Unicode headers decode cleanly in target clients/parsers.
6. MIME bodies hold valid multiline content without bleeding into headers.
7. HTML email content is separately sanitized/encoded if used.
8. Message count, retries, and idempotency behave accurately.
9. Provider errors are logged safely without raw MIME fallbacks.
10. Runtime/proxy/service configuration never bypasses application validation.

**Never use real people's email addresses when testing injection flaws.** Use example/test domains and local non-relaying transports.

## 45. Email header injection test matrix

| Test case | Sink | Expected result |
|---|---|---|
| Normal subject | `Subject` | Single field, exact text |
| Accented Vietnamese subject | `Subject` | Unicode serializes and decodes cleanly |
| Subject `"A\r\nX-Test: x"` | `Subject` | Rejected before transport |
| Subject with standalone CR/LF | `Subject` | Rejected |
| Subject with TAB/NUL | `Subject` | Rejected per policy |
| Oversized subject | `Subject` | Rejected |
| Subject with `:` or `@` | `Subject` | Remains valid data if contract permits |
| Valid single-mailbox Reply-To | `Reply-To` | Exactly one mailbox |
| Comma-separated Reply-To list | `Reply-To` | Rejected under single-mailbox contract |
| Reply-To with newline | `Reply-To` | Rejected |
| Vietnamese display name | `From`/display name | Quoted/encoded properly by library |
| User proposes different `From` | `From` | Cannot replace verified sender |
| Request includes out-of-contract `to/cc/bcc` | Provider payload | Ignored/rejected; no recipients added |
| Multiline body | MIME text body | Valid multiline content |
| Body containing literal `"Bcc:"` | MIME text body | Does not create a new header |
| Unicode attachment filename | MIME part | Standard-compliant parameter encoding |
| Client-supplied custom header | Header map | Blocked outside allowlist |
| Legacy DB subject with controls | Background worker | Rejected or safe fallback per contract |
| Provider/API retry | Delivery | No duplicate sends on retry |
| HTML body with external markup | HTML email | Encoded/sanitized per dedicated policy |
| Request with out-of-policy link | HTML email/link | Blocked or uses server-built URL |
| Log message with newline | Alert subject | Causes no header or line forging |
| Fake transport envelope | SMTP/provider | Only approved recipients |
| Email library upgrade | Serialized output | Regression tests preserve behavior |

If any test requires **actual sending**, use only a fake transport or verified non-delivering test mode.

## 46. Property-based testing: covering input variations

Rather than relying on a handful of marker strings, run property-based tests over:

- Ordinary Unicode: Vietnamese, emoji, punctuation, combining marks.
- CR, LF, CRLF at start/middle/end.
- NUL, TAB, DEL, C0/C1 controls.
- Very long, empty, or wrong-type strings.
- Address strings with commas, comments, angle brackets, quotes, and Unicode.
- MIME parameter-like text: `;`, `=`, parentheses.
- Percent-encoded sequences from HTTP queries and post-decode values.
- Values passing through DB/queues and webhook/CSV imports.
- Multipart/attachment filenames and multiline serialized message headers.

Key properties:

```text
For all accepted subject strings:
  validation returns a one-line string under size limits
  message builder creates one Subject field
  decoded Subject equals the validated value
  no extra message recipient/header is introduced

For all recipient inputs accepted by the business API:
  recipient set equals server-approved destination(s)
  sender identity remains server-owned
  envelope recipients remain within policy
```

**Do not fuzz by automatically sending thousands of emails** or targeting real domains. Use pure helpers and in-memory mail builders; for HTTP integration tests, mock providers and bound test cases.

## 47. Mail relays, anti-spam gateways, and normalization

A message can traverse:

```text
Application
     |
     v
Mail library / provider SDK
     |
     v
SMTP relay / email API gateway
     |
     v
MTA / security gateway / DKIM signer
     |
     v
Mailbox provider
     |
     v
Recipient email client
```

Each hop may:

- Re-encode the subject.
- Fold/unfold header lines.
- Add `Received`/`Authentication-Results`.
- Add or modify certain MIME headers.
- Insert unsubscribe/list metadata per policy.
- Reject malformed messages.
- Apply DKIM signatures or process Bcc/envelopes.
- Scan attachments/links and rewrite HTML bodies.

Test in layers:

- Unit: source/field policies.
- Message builder: serialized MIME structure.
- Test transport: envelope recipients.
- Provider staging/test mode: exact API payloads and headers.
- Sample mail clients: Unicode/filename rendering where needed.

**Do not assume raw MIME bytes emitted by the app match byte-for-byte what the end recipient receives**, since relays may add, fold, or re-encode fields. What must remain invariant are **structure, permissions, and contract semantics**.

## 48. Least privilege and safe operations

A web app sending support emails does not need permission to send bulk campaigns or read all contacts.

Defense layers:

- API keys/SMTP credentials with minimal **send scope**.
- Verified sender domains and fixed mailboxes.
- Task-specific recipient policies.
- Quotas/rate limits and auditing per tenant/account.
- Never expose raw MIME options through client APIs unnecessarily.
- Never grant template renderers or mail workers access to out-of-scope PII.
- Restrict network egress solely to approved mail providers.
- Controlled retry/backoff and dead-letter queues.
- Never log raw emails or credentials by default.
- Alert when providers report anomalous recipients or volumes.
- Verify provider webhooks via source authentication/signatures.

These controls **reduce blast radius**, without replacing fixes at the input-to-header boundary. A low-privilege worker can still spam or leak data if recipients are poorly controlled.

## 49. Case study: contact form sending mail to support

### 49.1. Context

A `/contact` page accepts:

```json
{
  "name": "Nguyễn An",
  "email": "visitor@example.test",
  "subject": "Hỏi về đơn hàng",
  "message": "Xin chào,\nTôi cần trợ giúp."
}
```

Business requirements:

- Email **always** goes to `helpdesk@example.test`.
- `From` is **always** `support@example.test`.
- `Reply-To` is **one valid visitor address**.
- Subject is single-line text.
- Body may be multiline.
- No caller-controlled Cc/Bcc.

### 49.2. Legacy design

```python
raw = (
    "From: support@example.test\r\n"
    "To: helpdesk@example.test\r\n"
    "Reply-To: " + form["email"] + "\r\n"
    "Subject: " + form["subject"] + "\r\n"
    "\r\n"
    + form["message"]
)
send_raw_message(raw)
```

Primary flaws:

1. Raw string concatenation at the header sink.
2. No single-mailbox validation.
3. No authorization controls over sender/recipient envelope.
4. No Unicode MIME serializer for subjects.
5. No anti-abuse or rate limiting.
6. Data could originate from stored records or another API.
7. Error responses may reflect raw input into HTML or logs.

### 49.3. New design

```text
Contact form request
        |
        v
Schema validation + rate limit
        |
        v
Subject: validate single-line
Reply-To: validate one mailbox
Body: text size limit, multiline allowed
        |
        v
Server selects:
  From = support@example.test
  To = helpdesk@example.test
  No caller-controlled Cc/Bcc
        |
        v
EmailMessage / Nodemailer / Jakarta Mail
        |
        v
Fake SMTP for tests / production trusted provider
        |
        v
Audit request ID + recipient count (redacted)
```

### 49.4. Regression suite

| Case | Expected outcome |
|---|---|
| Normal form submission | One email delivered to helpdesk |
| Vietnamese subject | Renders properly after MIME decoding |
| Subject containing `\r\n` | API rejects; nothing sent |
| Email with comma/address-list | Rejected; no extra recipients added |
| Email with CR/LF | Rejected; nothing sent |
| Request with hidden `bcc` field | Unauthorized; no recipient added |
| Body containing literal `"Bcc:"` | Remains inside body |
| Rapid form submissions | Rate limits/quotas trigger |
| Transient provider error | Idempotent retry without duplicate emails |
| Legacy DB email/subject | Re-validated before mail sink |
| Log/HTML error response | Leaks no raw data or new injection |
| Mailer upgrade | Header/envelope regressions still pass |

### 49.5. Lesson learned

**Never let form submitters define message fields or SMTP recipients.** Even an email with proper Unicode subjects, valid multiline bodies, and a dedicated API still requires **authorization and anti-abuse**. Blocking CRLF in header values is necessary, not sufficient, to govern mail-sending authority.

## 50. Common misconceptions

### "Once CRLF is blocked, email is definitely safe"

No. Clients may still select `to/cc/bcc` via API parameters, alter sender identity, or send unlimited emails under loose policies.

### "Just HTML-escape the Subject"

No. HTML entities target HTML parsers, not RFC 5322/MIME header serialization.

### "Header folding uses CRLF, so folding means injection"

No. Library-generated folding per valid grammar differs from caller-inserted CRLF inside input.

### "Seeing `Bcc` in the email body means extra people received it"

No. Inspect parsed message headers and the **SMTP envelope recipient list**.

### "If the email parser accepts it, the user is authorized to send"

No. Syntax validation does not verify mailbox ownership, recipient consent, or permission to use a sender domain.

### "Using DKIM prevents header injection"

No. DKIM addresses authentication/integrity of signed mail, not application bugs building headers from input.

### "Email bodies cannot contain newlines"

False. Multiline text bodies are completely normal; what must be blocked are control characters in **header inputs** per contract.

### "MIME encoded-word works for every field"

No. Encoding depends on header grammar and position; addresses, filename parameters, Subject, and SMTP envelopes have distinct requirements.

### "Nodemailer or `EmailMessage` makes all inputs automatically trusted"

No. Mail libraries serialize cleanly, yet applications can still pass **unauthorized addresses, fields, or attachments**.

### "Storing data with prepared statements makes it safe"

No. DB data can still become header syntax in a background worker constructing raw MIME.

### "One unit test throwing an exception on CRLF is enough"

No. Test the full route, mail builder, provider payload, and actual recipients, including non-CRLF vectors.

### "HTML email injection and header injection are the same"

No. HTML bodies/links target browser/email-client rendering sinks; header fields belong to RFC 5322/MIME; defenses differ.

## 51. Codebase review workflow for email header injection

1. **Inventory sources:** HTTP forms/queries/bodies, webhooks, DBs, queues, CSV imports, log alerts, CRM, and AI-generated text.
2. **Inventory sinks:** raw MIME builders, `EmailMessage` headers, Nodemailer `sendMail`, Jakarta Mail `setHeader`/`setRecipients`, provider JSON APIs, SMTP clients.
3. **Separate authority:** who controls From/To/Cc/Bcc/Reply-To, attachments, templates, subject, and body?
4. **Eliminate raw header concatenation** wherever dedicated libraries exist.
5. **Single-line Subject:** type, length, control chars, Unicode policy.
6. **Single-mailbox Reply-To:** parse/validate exact syntax; reject raw address lists.
7. **Server-owned From/To** for fixed-destination forms.
8. **Envelope:** test recipient set and sender, not just parsed `To` headers.
9. **Custom headers:** allowlist permitted field names and values only.
10. **MIME:** use APIs for plain/HTML/attachments; inspect filenames/charsets/boundaries.
11. **HTML/URL:** encode/sanitize per sink; block arbitrary out-of-policy links.
12. **Anti-abuse:** auth, quotas, rate limits, provider scopes, idempotency.
13. **Errors/logs:** never reflect raw values into HTTP/email headers, HTML, or log viewers.
14. **Second-order flows:** validate DB/queue data and legacy records when composing mail.
15. **Test suite:** validators, serialized headers, fake transport envelopes, negative cases, and provider staging.
16. **Deployment:** verify relays, Unicode/SMTPUTF8 support, bounce handling, and auditing.
17. **Re-review on upgrades** of mail libraries, providers, or frameworks to catch folding/serialization changes.

**Searching a codebase for `"Subject:"` or `sendMail` is a starting point, not a conclusion.** Trace where user-controlled sources flow into fields or recipient policies.

## 52. Implementation and testing checklist

- [ ] No manual concatenation of raw `"Subject: " + input + "\r\n"` or other header lines.
- [ ] Header names are server-selected and restricted; callers cannot inject out-of-scope fields.
- [ ] Subject is checked for type, single line, length, and control characters.
- [ ] CR, LF, CRLF, NUL, TAB, and C0/C1 controls are checked per field contract.
- [ ] HTML escaping, URL encoding, and CSV quoting are never used as generic "email header sanitizers."
- [ ] The mail library handles RFC 5322/MIME folding and encoding.
- [ ] Unicode subjects and display names are tested on target mail parsers/clients.
- [ ] Distinguished RFC 2047, RFC 2231, SMTPUTF8/RFC 6532, and HTTP `filename*`.
- [ ] Email addresses are validated via appropriate parsers/libraries rather than merely checking `@`.
- [ ] When one mailbox is required, address lists and raw header syntax are rejected.
- [ ] `From` identity comes from authorized configuration/provider accounts.
- [ ] `To`/`Cc`/`Bcc` recipients follow policy and roles rather than arbitrary request data.
- [ ] `Reply-To` carries scoped permission and never implies authority to change `From`.
- [ ] Envelope sender/recipients are verified in integration tests.
- [ ] Multiline bodies work properly without leaking into headers.
- [ ] HTML bodies enforce dedicated output encoding/sanitization and URL policies.
- [ ] Attachment filenames and MIME types are serialized using field-specific APIs.
- [ ] Raw `headers`/`raw`/`envelope` options from requests are never forwarded to mail providers.
- [ ] Provider API keys, SMTP credentials, and sender domains are protected and scoped.
- [ ] Rate limits, quotas, recipient restrictions, and idempotency are enforced per use case.
- [ ] Log/alert/CSV/DB/queue values are still treated as low-trust data at mail sinks.
- [ ] Errors never create HTTP header injection, log forging, or XSS.
- [ ] Malformed-input tests confirm no emails, queue tasks, or side effects occur.
- [ ] Unit tests check header values; parser tests verify field counts and MIME structure.
- [ ] Integration tests use fake transports without sending real Internet mail.
- [ ] Tests verify exact envelope recipients and provider payloads per policy.
- [ ] Header folding/Unicode tests distinguish valid library CRLF from injected CRLF.
- [ ] Tests cover background mailers and legacy data (second-order injection).
- [ ] Regressions run whenever changing mailers, providers, relays, or mail workflows.

## 53. Relationship to other injection classes

One input can traverse multiple interpreters. Injection defenses must match the **target sink**:

| Injection class | Interpreter/sink | Primary defense |
|---|---|---|
| **Email header injection** | RFC 5322/MIME header parser/serializer | Typed mail APIs, single-line/field validation, recipient authorization |
| **SMTP protocol injection** | SMTP command/state parser | Transport libraries; never assemble raw SMTP commands |
| **HTTP header/CRLF injection** | HTTP field grammar/framing | Framework header APIs, field-specific validation |
| **Log injection** | Log line/structured viewer | Structured logging, control escaping, redaction |
| **CSV formula injection** | Spreadsheet formula parser | CSV cell policy + formula-safe export |
| **HTML email / XSS** | HTML rendering | HTML escaping/sanitization, URL policy |
| **Open redirect** | URL navigation | Route IDs, parsed URL allowlists |
| **SQL injection** | SQL parser | Prepared statements, bind parameters |
| **NoSQL injection** | Query operator DSL | Schema/DSL allowlists |
| **OS command injection** | Shell interpreter | Avoid shell string assembly; fixed executable/argv |
| **Argument injection** | CLI option parser | Option allowlists / operand grammar |
| **LDAP injection** | LDAP filter/DN parser | Grammar-specific filter binding/escaping |
| **XPath/XQuery injection** | XML query evaluator | Variable binding, fixed query source |
| **Template injection/SSTI** | Template engine | Trusted template source, bound context data |
| **Prompt injection** | LLM/agent/tool orchestration | Separate instructions from content; server tool authorization |

For instance, a contact form might save a subject with a SQL prepared statement (SQL-safe), then concatenate a raw message string (email header injection), embed an unvalidated HTML link in the body (URL abuse), and write raw newline-bearing text to logs (log forging). **Each new parser demands its own defense layer.**

## 54. Summary

**Email header injection** occurs when untrusted data is interpreted by an application or mail layer as **message header syntax** rather than bounded field content. Understanding CRLF, header folding, and MIME encoding is essential for locating boundaries, yet safe applications cannot rely on stripping a few characters alone.

Primary defenses:

1. **Never build raw email headers** via string concatenation; use `EmailMessage`, Nodemailer, Jakarta Mail, or structured provider APIs.
2. **Validate each field appropriately**: single-line subjects; single-mailbox `Reply-To`; authorized `From`/`To`/`Cc`/`Bcc`; grammar-matched filenames and HTML bodies.
3. **Control the SMTP envelope and actual delivery**, separately from displayed message headers.
4. **Enforce anti-abuse controls** such as rate limits, quotas, sender identities, and authorization.
5. **Test safely in memory or with fake transports**, verifying parsed headers, envelope recipients, error paths, and previously stored data.

The ultimate criterion is neither "CRLF stripped" nor "email sent successfully," but rather that **data is interpreted strictly within its designated field, mail reaches only authorized recipients, MIME structure stays consistent, and no out-of-contract side effects occur**. That is how email header injection is controlled as part of context-aware injection prevention.
