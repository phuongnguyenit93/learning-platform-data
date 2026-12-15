# SMTP command injection: preventing data from becoming commands in mail-sending sessions

## Learning Objectives

After this lesson, learners can:

1. Describe how **SMTP** exchanges `EHLO`, `MAIL FROM`, `RCPT TO`, and `DATA` commands and why **CRLF** forms the syntactic boundary of command lines.
2. Distinguish **SMTP command injection**, **email header injection**, **MIME/body injection**, **SMTP smuggling**, **log forging**, and **CSV formula injection**; identifying the true sink instead of lumping everything together as "email injection."
3. Recognize anti-patterns where applications concatenate untrusted data into SMTP command lines, email headers, or raw message payloads.
4. Use **dedicated SMTP/MIME libraries**, typed field data, and controlled envelope recipients, **never hand-building SMTP wire formats with strings**.
5. Explain the difference between **envelope sender/recipient** and **From, To, Cc, Bcc, Reply-To, Subject** fields inside email content.
6. Design **recipient authorization**, sender identities, destination lists, templates, attachments, and sending policies for multi-tenant applications.
7. Apply CR/LF/control-character checks in the right places, handle Unicode/SMTPUTF8, canonicalization, length bounds, recipient caps, and provider errors.
8. Understand the roles and limits of **STARTTLS, SMTP AUTH, SPF, DKIM, DMARC, and anti-relay policies**: they do not replace code/data separation.
9. Write unit and integration tests using an **authorized fake SMTP server** to prove input cannot introduce extra commands, unintended recipients, or unexpected headers.
10. Build checklists tracing data from API → queue → template/MIME → SMTP library → relay → log/CSV export, including indirect sources and resource limits.

## 1. What is SMTP command injection?

**SMTP** (*Simple Mail Transfer Protocol*) is the protocol used to transfer email between mail systems and for clients to submit messages to a mail submission service. The protocol relies on **commands and responses with specific syntax**. In a typical SMTP session, the client identifies itself, specifies the envelope sender, designates recipients, and transmits message content.

**SMTP command injection** occurs when **untrusted data**—such as recipient address strings, sender names, configuration parameters, or imported content—is concatenated directly into **SMTP command source**. Delimiters or syntax inside the data can be interpreted as **new SMTP commands or parameters**, exceeding application intent.

Example of valid intent:

```text
Send a confirmation email to a verified contact:
  recipient = alice@example.test
  sender = notice@app.example.test
  subject = "Đơn hàng của bạn"
  body = "Đơn hàng đã được tạo."
```

The intent is **never** to give HTTP clients authority to construct:

```text
MAIL FROM:<...>
RCPT TO:<...>
DATA
...
```

Contents of an HTTP request, database record, or webhook must remain **business values**. They must never dictate the order, count, or content of **SMTP commands** sent over the connection.

> Lesson principle: **Never turn input into SMTP command text.** Use structured mail APIs, control envelopes on the server, and let standard libraries handle framing, escaping, MIME, and protocol details.

## 2. SMTP sessions: which commands have structure?

Below is an **illustrative session** using `example.test` addresses, not instructions for connecting to a live system:

```text
S: 220 mail.example.test ESMTP
C: EHLO app.example.test
S: 250-mail.example.test
S: 250 SIZE 10485760
C: MAIL FROM:<notice@app.example.test>
S: 250 Sender OK
C: RCPT TO:<alice@example.test>
S: 250 Recipient OK
C: DATA
S: 354 End data with <CRLF>.<CRLF>
C: From: Notice <notice@app.example.test>
C: To: alice@example.test
C: Subject: Thông báo
C:
C: Nội dung thông điệp.
C: .
S: 250 Queued
C: QUIT
S: 221 Bye
```

The `C:` and `S:` prefixes only clarify client/server roles; they **are not part of the lines on the wire**. In traditional SMTP, command and response lines are terminated by **CRLF**. Data following `DATA` uses its own framing and ends with a line containing a single dot per protocol rules.

Core parts:

| Component | Role | Should HTTP users write directly? |
| --- | --- | --- |
| `EHLO` | Client greets and negotiates ESMTP extensions | No; determined by SMTP library/config |
| `MAIL FROM:<address>` | **Envelope sender** for transport and bounces | No; chosen from authorized sender identity |
| `RCPT TO:<address>` | **Envelope recipient** receiving the message | No; selected from verified/authorized destination list |
| `DATA` | Begins transmitting message content | No; managed by the library |
| SMTP message headers | `From`, `To`, `Subject`, `Date`, ... | Use typed MIME/header APIs |
| Message body | Text/HTML/attachment content | Data, not command source |
| `QUIT` | Closes the session cleanly | Managed by the library |

**Two layers must stay separate:** the SMTP **envelope** for transport is distinct from the **email message headers** users normally see. An attacker able to alter `Subject` cannot automatically alter `RCPT TO`; that happens only if the app has another boundary bug or the mail service intentionally maps that field unsafely.

## 3. CRLF establishes command line boundaries in SMTP

In text-based SMTP exchanges:

- **CR** is byte `0x0D`, commonly written in code strings as `\r`.
- **LF** is byte `0x0A`, commonly written as `\n`.
- **CRLF** is the pair `\r\n`, terminating command lines or data lines per SMTP rules.

A syntactically valid command line:

```text
RCPT TO:<alice@example.test>\r\n
```

In this example, `\r\n` denotes the **delimiter bytes**, not literal `\` and `r` characters on the wire.

Risk arises when an application does:

```python
# UNSAFE: manually building wire commands from raw strings.
recipient = request_json["recipient"]
smtp_socket.sendall(
    ("RCPT TO:<" + recipient + ">\r\n").encode("utf-8")
)
```

If `recipient` can contain CRLF and trailing content, the server can interpret **multiple command lines** instead of one address. That is the flaw of **placing data into a command-syntax position**.

In HTTP response headers, CRLF can lead to **HTTP response splitting**. In SMTP, the sink is the **SMTP protocol**. Even with the same newline characters, mechanisms, privileges, and controls must be evaluated per protocol.

## 4. Anti-pattern: using a recipient field to write raw commands

Suppose a feature only supports sending to one recipient, yet the backend builds the command itself:

```python
# WRONG example, solely for identifying the injection sink.
def unsafe_rcpt_command(email_from_client: str) -> bytes:
    return ("RCPT TO:<" + email_from_client + ">\r\n").encode("utf-8")
```

Test data with synthetic addresses might look like:

```text
alice@example.test>\r\nNOOP\r\nRCPT TO:<bob@example.test
```

When concatenated into the command above, the stream splits into:

```text
RCPT TO:<alice@example.test>
NOOP
RCPT TO:<bob@example.test>
```

Here `NOOP` is a harmless SMTP command used to observe **unexpected command lines appearing**; the trailing portion illustrates the risk of adding another recipient. Whether the server accepts the recipient still depends on session state, address checks, relay policy, and sender permissions. Do not conclude from seeing this string alone that mail was delivered to the extra recipient.

**The security lesson is not about a "magic payload":** if a client can cause a raw SMTP serializer to emit **commands the business logic never authorized**, the data/syntax boundary is broken.

The true fix is **removing raw command string concatenation** and using an SMTP/MIME client API with a separate recipient list. Stripping `\r` or `\n` from strings while still driving a raw SMTP socket is weak: it misses address syntax, command parameters, protocol state, and recipient authorization.

## 5. SMTP command injection differs from email header injection

Both bugs are frequently called "email injection," yet they occur at **two different layers**.

### SMTP command injection

Untrusted data enters **SMTP session commands** such as `MAIL FROM`, `RCPT TO`, or custom SMTP commands/parameters. Bugs can alter command count, ordering, envelope sender/recipients, or transactions.

### Email header injection

Untrusted data enters **email content headers** such as `Subject`, `From`, `Reply-To`, or `To`. If the app concatenates strings to build the message, newlines can end the current header and start a new one.

Anti-pattern example:

```python
# UNSAFE: manually building raw RFC 5322 message headers.
message = (
    "From: notice@app.example.test\r\n"
    "To: alice@example.test\r\n"
    "Subject: " + user_subject + "\r\n"
    "\r\n"
    + user_body
)
```

If `user_subject` contains CRLF, downstream header parsers may read multiple headers instead of one `Subject`. That is **header injection** inside **message content**, not necessarily SMTP command injection in `RCPT TO`.

### Message body/content injection

Text or HTML content can carry **phishing, HTML injection in email clients, malicious links**, or parser risks. Yet ordinary newlines inside an email body **are not injection**; the library must keep content as data inside `DATA` and handle MIME/dot-stuffing properly.

| Source | Unsafe sink | Flaw class | Primary defense |
| --- | --- | --- | --- |
| `recipient` | Raw `RCPT TO:<...>` string | SMTP command injection | SMTP library + controlled envelope recipients |
| `sender` | Raw `MAIL FROM:<...>` string | SMTP command injection / sender misuse | Sender identity registry, library |
| `subject` | Raw `Subject: ...\r\n` string | Email header injection | Typed header/MIME API, reject control chars |
| `replyTo` | Raw `Reply-To: ...` string | Header injection | Address parser + authorized sender policy |
| `body` | Raw SMTP `DATA` assembly | DATA termination/framing if done wrong | MIME API + library dot-stuffing |
| `html` | Raw HTML fragment in mail | HTML/content injection, phishing | Template/HTML sanitizer/URL policy per use case |
| SMTP transaction log | Concatenated CRLF log strings | Log forging | Structured logging, control-char handling |
| CSV export of events | User-sourced CSV cell becomes formula | CSV formula injection | Spreadsheet-aware cell handling |

**Defenses are not interchangeable.** HTML escaping does not stop SMTP commands; SMTP AUTH does not stop mail header injection; CSV quoting does not constrain recipient permissions.

## 6. Dataflow: from HTTP API to mail server

A notification workflow typically spans multiple layers:

```mermaid
flowchart TD
    A["HTTP / webhook / queue / database"] --> B["Auth + schema + idempotency"]
    B --> C["Select recipient, sender per authorization"]
    C --> D["Render trusted template + typed data"]
    D --> E["MIME/EmailMessage API"]
    E --> F["SMTP client library"]
    F --> G["Submission server / mail relay"]
    G --> H["Recipient mail server"]
    C --> I["Structured audit event"]
    I --> J["Log / dashboard / CSV export"]
```

Checkpoints at **each stage**:

1. **HTTP:** Which notifications is the caller allowed to send, and to whom?
2. **Message queue:** Can payloads be tampered with, retried, or replayed? Does it preserve verified recipient IDs?
3. **Database:** Who can update email addresses or sender aliases? Was permission verified?
4. **Template:** Is content app-controlled, or can users edit raw headers/MIME?
5. **MIME construction:** Are fields set via API, or by concatenating `Subject:` and `To:`?
6. **SMTP client:** Does the library emit `MAIL FROM`/`RCPT TO`/`DATA` itself?
7. **Relay:** Are authentication, recipient domain restrictions, STARTTLS, and relay policies properly configured?
8. **Logging/export:** Could sender or customer names forge logs or become spreadsheet formulas?
9. **Authorization:** Could one tenant trick the service into sending mail under another tenant's identity?

This is **context-aware injection prevention**: at each sink, the language and safe API differ.

## 7. Primary rule: never hand-build SMTP wire format

Anti-patterns to eliminate:

```python
# None of these should be used with untrusted input.
sock.sendall(("MAIL FROM:<" + sender + ">\r\n").encode())
sock.sendall(("RCPT TO:<" + recipient + ">\r\n").encode())
sock.sendall(("Subject: " + subject + "\r\n").encode())
sock.sendall((body + "\r\n.\r\n").encode())
```

Manipulating sockets directly forces the application to implement:

- SMTP session state and command/response sequencing.
- CRLF line framing, line-length limits, and encoding.
- Envelope address parsing, ESMTP extensions, and SMTPUTF8.
- `DATA` termination, dot transparency, and line-ending normalization.
- MIME header folding/encoding, multipart boundaries, and attachments.
- TLS, AUTH, connection pooling, timeouts, and retries.
- Temporary vs. permanent errors per SMTP status codes.
- Differences between clients and mail transfer agents.
- Keeping headers, bodies, and envelope recipients separate.
- Pipelining behavior and SMTP relays.

**Use a maintained protocol/MIME library.** Separate business code deciding **who receives what** from the SMTP implementation deciding **what wire bytes look like**.

Remember too: a mail library may format commands safely without **knowing whether a recipient belongs to the authorized tenant**. That remains the application's responsibility.

## 8. Envelope sender/recipient vs. headers seen by readers

In a single email, you may see:

```text
SMTP envelope:
  MAIL FROM:<bounce@app.example.test>
  RCPT TO:<alice@example.test>

Message headers:
  From: Support <support@app.example.test>
  To: Alice <alice@example.test>
  Reply-To: help@app.example.test
  Subject: Hướng dẫn đơn hàng
```

The **envelope** governs where mail servers route the message and deliver certain status notifications. **Headers** sit inside the message for display and mail rules.

Key points:

- `RCPT TO` is the SMTP-layer recipient list. It **does not automatically match** the display string in `To` or `Cc`.
- `Bcc` can influence envelope recipients in a mail API while the `Bcc` header is typically omitted from messages sent to recipients. Behavior depends on library and flow; test it.
- `MAIL FROM` (envelope sender) may differ from the `From` header, such as for bounce handling.
- `Reply-To` directs where readers send replies; it **does not control SMTP `RCPT TO`** when the original message is sent.
- A client library may infer envelope recipients from `To/Cc/Bcc` if the caller omits explicit envelope settings; thus inputs in those headers can indirectly affect **actual recipients** through the API.
- Authorizing only display headers is wrong. Verify **the address list the SMTP library actually transmits**.

**Principle:** business services should construct **one authorized, verified recipient list** and pass it explicitly to the mail API, rather than accepting `toRaw`, `ccRaw`, `bccRaw` strings from clients.

## 9. Recipient authorization: from contact ID to verified address

A notification API typically **does not need free-form email addresses**. Instead of:

```json
{
  "recipientEmail": "somebody@anywhere.example",
  "subject": "Đã cập nhật",
  "body": "..."
}
```

accept a recipient identifier scoped to the account:

```json
{
  "recipientContactId": "contact_107",
  "templateId": "order-status",
  "orderId": "ord_204"
}
```

The service then:

1. Authenticates the caller and determines the tenant from trusted authentication context.
2. Authorizes the caller to **send notifications** for that order/contact.
3. Reads `contact_107` via a **tenant-scoped** query; never assume any ID in the database is authorized.
4. Uses the email address already checked for syntax, ownership/consent per business rules, and contact status.
5. Selects the sender identity from a registry the tenant is permitted to use.
6. Renders only approved templates with an authorized DTO.
7. Constructs **envelope recipients** as a structured list; asserts no out-of-list recipients appear.
8. Enforces recipient count, message size, and rate quotas.
9. Sends via an updated SMTP library and audits the outcome.

If a product offers an **"invite by new email"** feature, free-form addresses may be required, yet must enforce dedicated policies for invitation types, verification, abuse controls, recipient caps, and feature permissions. Never let a high-privilege mail service act as an application open relay.

## 10. Python: `EmailMessage` and `smtplib` instead of raw SMTP strings

Python provides `email.message.EmailMessage` for MIME construction and `smtplib` to talk to SMTP servers. Illustrative code:

```python
import re
import ssl
import smtplib
from email.message import EmailMessage

SENDER = "notice@app.example.test"
CONTROL = re.compile(r"[\x00-\x1f\x7f]")

def require_subject(value: str) -> str:
    if not isinstance(value, str) or not (1 <= len(value) <= 180):
        raise ValueError("Invalid subject type/length")
    if CONTROL.search(value):
        raise ValueError("Subject contains control characters")
    return value

def require_text_body(value: str) -> str:
    if not isinstance(value, str) or len(value.encode("utf-8")) > 100_000:
        raise ValueError("Invalid or oversized body")
    return value

def build_notice(recipient_email: str, subject: str, body: str):
    # recipient_email must come from a verified, authorized directory.
    msg = EmailMessage()
    msg["From"] = SENDER
    msg["To"] = recipient_email
    msg["Subject"] = require_subject(subject)
    msg.set_content(require_text_body(body), charset="utf-8")
    return msg

def submit_notice(message: EmailMessage, recipient_email: str):
    # SMTP_HOST/SMTP_USER/SMTP_PASSWORD come from trusted config/secrets.
    # Never take SMTP host, credentials, or recipients from raw requests.
    with smtplib.SMTP(SMTP_HOST, 587, timeout=10) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(
            message,
            from_addr=SENDER,
            to_addrs=[recipient_email],
        )
```

This is a **mail-adapter design example**, not a standalone runnable module: `SMTP_HOST`, `SMTP_USER`, and `SMTP_PASSWORD` come from trusted configuration/secret management, and the caller must perform **recipient authorization and address validation** before calling `build_notice`/`submit_notice`.

**API protections:**

- `EmailMessage` manages headers/MIME instead of concatenating raw `Subject: ...\r\n`.
- `set_content` designates **body as data**, with the library handling encoding/MIME.
- `send_message` uses `smtplib`'s SMTP protocol implementation so callers never write `MAIL FROM`, `RCPT TO`, or `DATA`.
- `from_addr` and `to_addrs` specify envelope sender/recipients explicitly rather than relying solely on the `To` header.
- `require_subject` proactively rejects control characters under a **header-value contract**, while normal newlines in the body remain allowed.
- STARTTLS and SMTP AUTH provide transport security and authentication **independent** of injection.

**Limitation:** Never assume passing an arbitrary string into `EmailMessage["To"]` validates syntax, permissions, verification, or policy. Use an email address parser and verify data origin, or better yet pull emails from a verified contact registry.

### Why not call `smtplib.sendmail()` with a hand-assembled message?

Some codebases do:

```python
# INSUFFICIENT: headers and body are still assembled from raw input.
raw_message = "Subject: " + subject + "\r\n\r\n" + body
smtp.sendmail(sender, recipient, raw_message)
```

Using `sendmail` handles part of the SMTP envelope, yet **does not fix email header injection** if `raw_message` was built unsafely from data. Combine a **MIME construction API** with the SMTP library.

## 11. Node.js: Nodemailer with authorized envelope data

In Node.js, an adapter should use a typed mail library instead of `net.Socket.write` and concatenated SMTP lines:

```javascript
import nodemailer from "nodemailer";

const transport = nodemailer.createTransport({
  host: process.env.SMTP_HOST,   // Deployment config, never from request.
  port: 587,
  secure: false,
  requireTLS: true,
  auth: {
    user: process.env.SMTP_USER,
    pass: process.env.SMTP_PASSWORD,
  },
});

const SENDER = "notice@app.example.test";

function requireSubject(input) {
  if (typeof input !== "string" ||
      input.length < 1 || input.length > 180 ||
      /[\x00-\x1F\x7F]/.test(input)) {
    throw new TypeError("Invalid subject");
  }
  return input;
}

async function sendAuthorizedNotice(principal, contactId, subject, body) {
  const contact = await findAuthorizedVerifiedContact(principal, contactId);
  if (!contact) throw new Error("Contact unauthorized or unverified");

  await transport.sendMail({
    from: { name: "Thông báo", address: SENDER },
    to: [{ address: contact.email }],
    subject: requireSubject(subject),
    text: validateTextBody(body),
    envelope: {
      from: SENDER,
      to: [contact.email],
    },
  });
}
```

Here `findAuthorizedVerifiedContact` and `validateTextBody` are **business functions to implement**, not built-ins of Nodemailer. The example highlights the boundary: recipients come from an authorized source, sender is fixed, subject/body go into mail-library fields, and the envelope is declared explicitly.

**Never let client data control transport settings** such as `host`, `port`, `auth`, `tls`, or arbitrary plugins/options. If an API accepts free-form recipient emails for a valid use case, add validation, verification, and rate limiting.

For any library, verify how your **exact version** handles Unicode, header folding, CRLF, and envelopes; no library replaces **recipient authorization**.

## 12. Java: Jakarta Mail using `MimeMessage` instead of text protocols

In Java, the same principle applies: pass data through **MIME field APIs** and let the library drive the SMTP session.

```java
import jakarta.mail.Message;
import jakarta.mail.Session;
import jakarta.mail.Transport;
import jakarta.mail.internet.InternetAddress;
import jakarta.mail.internet.MimeMessage;
import java.nio.charset.StandardCharsets;

public final class MailAdapter {
    private static final String SENDER = "notice@app.example.test";

    public static void submit(
        Session session,
        String verifiedRecipient,
        String validatedSubject,
        String validatedBody
    ) throws Exception {
        // verifiedRecipient must be verified and authorized prior to calling.
        MimeMessage msg = new MimeMessage(session);
        msg.setFrom(new InternetAddress(SENDER));
        msg.setRecipients(
            Message.RecipientType.TO,
            new InternetAddress[] { new InternetAddress(verifiedRecipient, true) }
        );
        msg.setSubject(validatedSubject, StandardCharsets.UTF_8.name());
        msg.setText(validatedBody, StandardCharsets.UTF_8.name());

        // Transport is the SMTP adapter; never concatenate RCPT/MAIL/DATA strings.
        Transport.send(msg);
    }
}
```

This **illustrative code** assumes an appropriate version of Jakarta Mail/SMTP provider; `Session` is built from trusted server config with TLS/Auth/timeout policies. Never pass arbitrary recipients, raw headers, or arbitrary SMTP properties from HTTP requests.

Upper layers must still ensure:

- Subject is validated as single-line within allowed length without CR/LF/control chars.
- Body size is bounded and not used as raw script/template source when rendered.
- Recipient ID/verified email is authorized for the exact tenant.
- Sender identity is authorized in the mail system and domain.
- Errors are classified for safe retries without infinite sending loops.
- When an explicit envelope differing from header recipients is needed, use reviewed API/provider configuration rather than adding fake headers to alter `RCPT TO`.

`InternetAddress(..., true)` performs partial syntax checking, which **does not replace ownership checks, consent, or policy-driven email normalization**.

## 13. `Subject` and text headers: reject control characters on input

Header fields such as `Subject`, `From` display names, `Reply-To`, and custom headers must not accept **raw line breaks** from clients.

Small validator:

```python
import re

HEADER_CTL = re.compile(r"[\x00-\x1f\x7f]")

def single_line_header_text(value: str, max_length: int = 180) -> str:
    if not isinstance(value, str):
        raise TypeError("Header text must be a string")
    if not (1 <= len(value) <= max_length):
        raise ValueError("Header text out of bounds")
    if HEADER_CTL.search(value):
        raise ValueError("Header text contains control character")
    return value
```

**Note:** This regex is a **validator for one narrow text field**, not a sanitizer for all email addresses, headers, MIME, or SMTP commands. It intentionally rejects tabs and control characters in application-generated subjects, even though certain header/protocol specs define folding whitespace rules.

When a subject contains Vietnamese or other non-ASCII text, MIME libraries may need to encode/fold per standards. **Never "convert Unicode to ASCII" by stripping characters** or concatenating encoded-word headers manually; use dedicated APIs.

### Why not merely strip newline characters?

```python
# DO NOT treat this as a complete fix for email injection.
cleaned = raw_subject.replace("\r", "").replace("\n", "")
```

Rather than silently mutating strings and sending anyway, **rejecting** out-of-contract input surfaces client bugs and avoids masking intent or downstream decode/normalize quirks. Even after stripping CR/LF from `Subject`, an application remains vulnerable if it constructs `RCPT TO` from another field.

For rich-text editors, allow multiline bodies; **never apply `single_line_header_text` to the entire email body**.

## 14. Email addresses have specific syntax, not arbitrary string substitution

An email address includes a **local part**, **domain**, certain standard quoted forms, and differences in SMTPUTF8/IDN support. Display names inside `To` headers also obey different rules from **SMTP envelope addresses**.

Therefore:

- Never accept `"Name <email>"` and pass the raw string straight into `RCPT TO:<...>`.
- Never treat finding `@` as sufficient address validation.
- Never use a simple email regex as an "SMTP command parser."
- Never decode percent-encoding repeatedly and concatenate into commands.
- Never splice display names, comments, or encoded-words into the envelope.
- Never use a request-supplied `from` as a high-privilege sender identity when the tenant does not own the sender domain.
- Never rely on character checks to prove recipient consent or relationship with the caller.

Prefer **contact ID → verified email record → library parser/serializer**. If the product supports Unicode addresses, verify exact SMTPUTF8 capability across submission servers and involved MTAs, and define explicit fallback/rejection behavior.

### Two distinct normalization concepts

**Boundary normalization** may include Unicode normalization, IDNA for domains, or library-managed canonical representation. However, email local parts can be case-sensitive depending on the destination system; never blindly apply URL/domain normalization rules to local parts.

**Validation** ensures an address matches the syntax contract. **Verification** confirms the recipient owns or authorized the address. **Authorization** checks whether the caller may send this message type to that recipient. All three layers are **distinct**.

## 15. MIME bodies, newlines, and dot-stuffing

After `DATA`, SMTP uses framing to mark the end of message content. Traditionally, a line containing only a period `.` is the **end-of-data marker**. To transmit a data line **starting with a period**, clients perform **dot-stuffing**: prepending a period to the line, while the server applies transparency rules.

Example content a user intends to send:

```text
Xin chào.
.Đây là dòng bắt đầu bằng dấu chấm.
Kết thúc.
```

That is **valid body data**. Applications must not "ban periods" just because SMTP assigns special meaning to a dot in framing.

Instead, let the **SMTP/MIME library**:

- Normalize line endings per protocol when needed.
- Perform dot transparency during `DATA`.
- Generate boundaries for multipart messages.
- Encode `text/plain` or `text/html` content properly.
- Encode attachments with appropriate MIME transfer encodings.
- Handle protocol responses and extensions cleanly.

If hand-coded:

```python
# RISKY: manually assembling DATA framing from user body.
socket.sendall((body + "\r\n.\r\n").encode("utf-8"))
```

not only can the message terminate prematurely, the app also misses dot-stuffing, line encoding, Unicode handling, MIME, and line-length bounds. Never use this pattern as a mail sender.

### Newlines in the body vs. newlines in headers

A `Subject` containing newlines is invalid under the app's input contract. A `body` containing many newlines is a **normal requirement**; it simply belongs **inside the MIME body** with library-managed framing.

**Never use "remove all CRLF" as a blanket fix** across an entire message: you break legitimate content while potentially leaving injection open in recipients or headers.

## 16. SMTP smuggling and differences across relay tiers

**SMTP smuggling** refers to a class of issues involving **how different SMTP clients, relays, and servers interpret message boundaries or DATA termination inconsistently**, often tied to inconsistent handling of line endings/terminators. It is **related to, but distinct from**, the application anti-pattern of concatenating raw `RCPT TO`.

Simplified model:

```mermaid
flowchart LR
    A["Application SMTP client"] --> B["Submission MTA"]
    B --> C["Relay / gateway"]
    C --> D["Recipient MTA"]
    E["Divergent DATA/CRLF parsing"] --> B
    E --> C
```

Key takeaways:

1. An app using an SMTP library prevents **raw command injection at the application tier**, while intermediate relays still need **safe parsers and implementations**.
2. If two MTAs disagree on what constitutes a **message boundary**, a single byte stream can be interpreted differently after relaying.
3. **Dot-stuffing** and strict `CRLF.<CRLF>` handling per protocol are critical. However, an application sender should not try to fix this by arbitrarily rewriting message bytes.
4. Patching mail software and configuring **strict SMTP protocol parsing/normalization** belong to mail infrastructure.
5. Security testing must use **fake SMTP servers and isolated lab MTAs**, never sending probe strings to unauthorized external mail servers.
6. Assess individual relay hops, SMTP extensions, and real behavior rather than claiming every SMTP system shares identical flaws.

**Lesson scope:** the data → SMTP commands boundary at the application layer and related transport controls. Inter-MTA smuggling mechanics are a separate topic and do not replace **never concatenating raw protocol commands**.

## 17. ESMTP extensions and `PIPELINING`: libraries must manage state

ESMTP extends SMTP with capabilities advertised after `EHLO`, such as:

- `SIZE`: server maximum message size.
- `PIPELINING`: allows clients to batch certain commands without waiting for each response per extension rules.
- `STARTTLS`: upgrades the connection to TLS when supported and required by policy.
- `AUTH`: authenticates clients to the submission server.
- `SMTPUTF8`: supports non-ASCII addresses and headers per the extension.
- `8BITMIME`: supports transmitting certain 8-bit content per spec.
- `CHUNKING/BDAT`: an alternative to `DATA` for sending message content when supported.

**The injection boundary does not disappear with `PIPELINING`.** Command separators and session state remain **protocol grammar**. Letting input dictate command text becomes even harder to reason about when clients batch commands and match responses sequentially.

With `BDAT`, framing relies on explicit chunk byte sizes rather than DATA dot termination; never apply one string-concatenation or "SMTP escape" across both modes. Use a client library compliant with the negotiated extensions.

With `SMTPUTF8`, never assume all relays support it or that raw Unicode can be dropped into command lines freely. The mail library must decide header/address encoding and how to behave if the server does not advertise the extension.

## 18. STARTTLS, AUTH, and anti-relay policies do not cure injection

A secure mail-sending system also needs:

- **TLS/STARTTLS or implicit TLS** per deployment policy, verifying certificates and hostnames.
- **SMTP AUTH** or an appropriate service-to-relay authentication mechanism.
- Secrets stored in a **secret manager**, never hardcoded or logged.
- Relays accepting mail only from authorized identities, restricting sender/recipient domains and volume.
- Outbound network egress restricted to configured SMTP submission hosts.
- Logging and monitoring for abuse rejections, bounces/spam, and reputation.
- SPF/DKIM/DMARC and sender domain alignment for email authentication and reputation.

Yet these layers **do not replace code/data separation**.

| Mechanism | Primarily protects | What it does not prevent by itself |
| --- | --- | --- |
| STARTTLS/TLS | Transit security to the SMTP peer | Application building commands from malicious input |
| SMTP AUTH | Authenticates mail sender/client to relay | App caller sending to unauthorized recipients |
| Relay policy | Bounds mail account sending behavior | Header injection inside permitted mail |
| SPF/DKIM/DMARC | Domain authentication/reputation in mail flows | Dangerous content sent by the app itself |
| MIME API | Message/header/body syntax | Authorization, consent, business abuse |
| SMTP library | Protocol command framing and state | Wrongly selected recipient/sender |
| Rate limits | Bounds message count and frequency | A single message leaking sensitive data |

**TLS protects the wire, not the business intent of the commands transmitted over it.**

## 19. Sender identity, `Reply-To`, and domain alignment

Multi-tenant apps may send mail on behalf of multiple brands/domains. Allowing tenant A to customize a "From name" or "Reply-To" does not grant tenant A permission to:

- Use `admin@tenant-b.example.test` as `From`.
- Choose an envelope sender belonging to another organization's domain.
- Bypass domain verification or sender policies.
- Set custom headers that hijack bounce/reply routing.
- Override system-wide SMTP credentials or relay hosts.
- Control `Bcc` or recipient lists outside authorized recipients.

Use a **sender registry**:

```text
senderIdentityId -> verified domain/account
                 -> allowed tenant(s)
                 -> approved From display/address
                 -> envelope bounce address policy
                 -> allowed Reply-To pattern
```

When sending mail, select the sender via an authorized `senderIdentityId`. Never accept raw `MAIL FROM` or `From:` strings from requests.

For `Reply-To`, if business needs require an external address, enforce a dedicated verification/allowlist workflow. **Email syntax validity does not prove the user is authorized to use that address.**

## 20. HTML email and templates: a different interpretation layer outside SMTP

Notification emails can be rendered from HTML templates, e.g.:

```html
<p>Xin chào {{ customer_name }}</p>
<p>Đơn hàng của bạn đã được tạo.</p>
```

Here:

- Template source must be app-managed or approved.
- `customer_name` is **data**; pass it via context rather than splicing into template source.
- HTML output encoding/sanitization protects the **HTML/URL context**, not SMTP commands.
- MIME libraries use a `text/html` part for HTML content; never shove raw HTML into `Subject` or `RCPT TO`.
- Links in emails need URL/asset-ownership policies, especially for sensitive actions.
- Mail clients render HTML/CSS differently from browsers. Never assume web-safe output is automatically safe in email, PDFs, or reports.

**Downstream risk:** passing `customer_name` raw into HTML causes HTML injection in email; passing it raw into `Subject` causes header injection; passing it raw into SMTP commands causes command injection. Same data, three different sinks requiring three distinct defenses.

## 21. Attachments, filenames, and MIME boundaries

Applications may send PDF invoices, CSV exports, or other attachments. To SMTP command injection, attachments are normally **message data**, yet if code builds MIME with string concatenation, filenames, content types, or boundaries can corrupt message structure.

Avoid:

```python
# UNSAFE: concatenating headers and MIME boundaries from input.
raw_part = (
    "Content-Disposition: attachment; filename=\"" +
    untrusted_filename + "\"\r\n\r\n" + attachment_body
)
```

Prefer:

- Using dedicated MIME APIs such as `add_attachment` or equivalents.
- Treating filenames as **length- and character-bounded metadata** per app policy.
- Never using client filenames as filesystem paths outside permitted directories.
- Limiting file size, attachment count, content types, and total message size.
- Checking attachment read authorization before sending, especially for tenant invoices/documents.
- Never trusting client-declared `Content-Type` or extensions alone.
- Never attaching raw stack traces, tokens, or logs without authorization.
- When exporting CSV attachments, apply **CSV formula injection defense** while generating spreadsheet-facing content.

A validly MIME-encoded attachment can still leak unauthorized data; injection prevention and data authorization are independent layers.

## 22. How do log and CSV injection connect to mail-sending flows?

This chapter sits in **Log and CSV injection** because mail systems routinely log events and export them to reports. Request data can flow across **chained sinks**:

```mermaid
flowchart TD
    A["User display name / subject / recipient metadata"] --> B["Mail API"]
    A --> C["Audit logger"]
    C --> D["Log aggregation"]
    D --> E["CSV export"]
    E --> F["Spreadsheet app"]
    B --> G["SMTP relay"]
```

### Log forging

If the app builds logs via concatenation:

```python
# AVOID:
logger.info("mail sent: recipient=" + untrusted_recipient)
```

and the log backend writes text lines, CR/LF in input can make readers or parsers see multiple events. Use **structured logging**, escape/serialize control characters, and avoid logging raw message contents. Depending on the logging backend, structured APIs still require verifying the output encoder and log viewer.

Example:

```python
logger.info(
    "mail_submission",
    extra={
        "event": "mail.submit",
        "recipient_count": len(authorized_recipients),
        "template_id": template_id,
        "outcome": "accepted_for_delivery",
    },
)
```

Do not log secrets, full recipient lists, message bodies, or tokens unnecessarily. When specific recipient lookup is required, store controlled metadata in dedicated audit storage with proper ACLs and retention.

### CSV formula injection

When audit events are exported to CSV for opening in spreadsheets, a **cell** beginning with formula-meaning characters such as `=`, `+`, `-`, `@` (plus whitespace/normalization variants depending on spreadsheet software) can be **interpreted as a formula**.

CSV quoting preserves only column/row boundaries; it **does not make every cell safe text across Excel/LibreOffice/Sheets**. Enforce a spreadsheet- and workflow-appropriate encoding/escaping policy, use real cell types in XLSX when exporting, and test in target programs.

**Connection:** input accepted as an email body **is not automatically safe log or CSV data**. Each stage has its **own grammar and sink**.

## 23. Sender, recipient, and subject can pass through multiple normalization layers

A request traversing reverse proxies, frameworks, databases, and SMTP adapters can be decoded/normalized multiple times.

Example with a percent-encoded newline:

```text
Raw HTTP query:           %0d%0a
After framework decode:   CRLF
If code re-encodes:       %0d%0a (URL-string form)
After another decode:     CRLF
```

Risk arises when the app validates **a representation other than the actual value** passed to the sink after a later decode step.

Rules:

1. Define the **canonical API contract**; avoid arbitrary repeated decoding.
2. Validate the **actual value handed to the mail adapter**, not just raw query text.
3. Reject command fragments or MIME fragments inside fields named `recipient` or `subject`.
4. Never call HTML escaping "SMTP escaping."
5. Do not convert header newlines into whitespace and send anyway when the contract requires single-line—prefer rejecting.
6. For text bodies, newlines are library-managed data; do not ban them arbitrarily.
7. When recipients come from a DB, trace provenance and re-verify at use time.
8. Pin/update SMTP libraries and test current versions to avoid parser mismatches.

**There is no single `escapeInjection()` that protects HTTP, SMTP, MIME, logs, and CSV.**

## 24. SMTP command injection via queues or databases: second-order

A field can pass storage completely normally:

```text
Step 1:
  User submits recipient or email alias.
  Backend uses parameterized SQL to store it.
  -> No SQL injection on INSERT.

Step 2:
  Background worker reads email alias from DB.
  Worker builds raw "RCPT TO:<" + alias + ">\r\n".
  -> Value becomes SMTP command syntax at send time.
```

This is **second-order SMTP command injection**: data initially stored as a value becomes **protocol syntax** when consumed later.

Indirect sources:

- Email addresses in contact profiles editable by tenant admins.
- CSV files importing customer lists.
- Lookups from CRMs or partner SaaS platforms.
- Queue messages published by another service.
- Template metadata holding `from`, `replyTo`, `bcc`, or custom headers.
- Campaign configurations stored in databases earlier.
- Mail jobs retried from dead-letter queues.
- Automation/LLM-generated content inserted into headers or recipients.

Never trust a value simply because it **came from an internal system**. What matters is **who had permission to modify it** and **its role at the final sink**.

## 25. Bulk mail: avoid turning the mail service into an open relay

A mail service can have rock-solid SMTP framing yet still be abused for spam or phishing if callers can pick arbitrary recipients.

Risky API example:

```json
{
  "to": ["anyone1@example.test", "anyone2@example.test"],
  "from": "anyone@example.test",
  "subject": "Arbitrary",
  "body": "Arbitrary",
  "count": 100000
}
```

If an endpoint is only supposed to send order receipts, this request shape shouldn't exist. For legitimate bulk mail, build dedicated campaign/consent/deliverability controls.

Control layers:

- Authenticate the calling service or user.
- Enforce `notifications.send` or `campaigns.send` permissions per tenant.
- Recipient lookup/consent/verification and unsubscribe policies where applicable.
- Bound recipients/message, messages/minute, and size/day per principal and tenant.
- Verified sender identities and domain alignment.
- Quotas, billing, and abuse monitoring.
- Idempotency keys on jobs and retries to avoid duplicate sends.
- Access-controlled queues with TTLs, dead-letter handling, and auditing.
- Blocklists/bounce suppression lists are operational data, not replacements for recipient authorization.
- Secret isolation; never let users pick relay hosts or credentials.
- Policy review of content links and attachments.

**Preventing SMTP command injection does not prevent business-logic abuse of a legitimate mail library.**

## 26. Retries, timeouts, and send outcomes: do not over-infer from SMTP status

SMTP responses fall into status code families. In operations, distinguish a mail relay **accepting a message for further processing** from the recipient **actually receiving or reading it**.

For example:

```text
250 Queued/Accepted
```

generally means the mail server **accepted responsibility for processing/forwarding** at that stage; it does not guarantee delivery to the final inbox.

Scenarios:

| Situation | Risk if mishandled | Principle |
| --- | --- | --- |
| Temporary SMTP error | Excessive retries causing duplicates or DoS | Backoff, bounded retries, idempotency |
| Permanent rejection | Infinite retries or trying unauthorized addresses | Fail closed, audit |
| Timeout after `DATA` | Unknown whether relay accepted the message | Duplicate-safe design, message ID/idempotency |
| Partial recipient acceptance | Some RCPTs accepted, others rejected | Track per-recipient outcomes without broadening permissions |
| Library/TLS handshake failure | Silently downgrading unencrypted channels outside policy | Never send cleartext if TLS is required |
| Library header validation error | Retrying with a raw SMTP string | **Never** bypass parser/library |
| Queue redelivery | One job delivers multiple times | Stable job IDs, deduplication |
| Relay changes | Command/response semantics shift at proxy | Integration tests against provider/relay |

Never report "email delivered" merely because `sendMail` or the SMTP relay returned success. Record accurate outcomes such as **accepted for delivery**, **rejected**, or **retry scheduled**.

## 27. Logging, telemetry, and protecting recipient data

Mail pipelines carry personal data and business secrets. Never log by default:

- Full subjects, HTML/text bodies, or attachments.
- Full recipient addresses into general logs.
- Session tokens, password-reset links, or one-time codes.
- SMTP credentials, AUTH exchanges, or TLS keys.
- Raw SMTP transcripts containing addresses or secrets.
- Stack traces exposing internal DNS/hosts and provider credentials.
- Queue payloads in ACL-free metrics systems.

Minimal audit event:

```json
{
  "event": "mail.submit",
  "messageType": "order-receipt",
  "tenantId": "tenant-a",
  "recipientCount": 1,
  "senderIdentityId": "sender-01",
  "outcome": "accepted_for_delivery",
  "correlationId": "mail-job-104"
}
```

These fields must be **server-determined**; never trust client-claimed `tenantId` or `outcome`. Audit records need proper retention and read permissions; when specific recipient lookup is required, store controlled metadata in dedicated storage rather than dumping emails/bodies into shared logs.

Operational metrics to track:

- Rejected recipients/subjects due to format or CTL errors.
- Mail job failure rates by provider/tenant.
- Invalid SMTP responses or protocol parse errors.
- Retry rates, bounces, and spam/abuse reports.
- Anomalous recipient counts or sender identities.
- P95/P99 latency and message sizes.
- Unexpected changes in SMTP library version or relay config.

Do not treat every validation error as "successful injection"; it is a **blocked signal** to classify and investigate in context.

## 28. Test matrix for SMTP command injection and related boundaries

Run inside an **authorized environment** with a fake SMTP server/mail sink. Use the `example.test` domain and synthetic addresses; never use real email lists or production relays for command injection tests.

| Test case | Input or condition | Expected result |
| --- | --- | --- |
| Verified recipient | `alice@example.test` from contact registry | Exactly one `RCPT TO` emitted by library |
| Unauthorized recipient | Contact belonging to another tenant | Service rejects before sending |
| Wrong-type recipient | Object/list/null instead of contact ID | Schema rejects |
| Recipient with CR | String with `\r` if flow accepts addresses | Rejected; no extra SMTP command |
| Recipient with LF | String with `\n` | Rejected |
| Recipient with CRLF | Multiline value | Emits no extra commands |
| Encoded CRLF | `%0d%0a` via HTTP layer | Not decoded into command syntax at sink |
| Double encoded | `%250d%250a` | Not dangerously reinterpreted across layers |
| Command-looking recipient | String containing `NOOP`/`RCPT TO` | Treated as invalid address, not command |
| Excess recipients | Client requests 100 addresses | Blocked by recipient auth/quota |
| Envelope vs. `To` divergence | Intentional test fixtures | Envelope matches allowlist, independent of display header |
| Bcc | Bcc in business flow | Bcc never leaks in headers; envelope accurate |
| Normal subject | Accented Vietnamese text | Header MIME-encoded cleanly |
| Subject with newline | `"Hello\r\n..."` | Rejected or typed API errors; no extra header |
| From display name | Special chars/quotes | Encoded properly by header API; sender domain unchanged |
| Out-of-policy Reply-To | Another tenant's address | Rejected despite valid syntax |
| Multiline body | Text with valid CRLF | Transmitted as body; creates no SMTP commands |
| Body line starting with `.` | Dot-transparency fixture | Content is not terminated early |
| Body containing DATA terminator | Tested against fake SMTP server | Library frames cleanly; no out-of-transaction commands |
| MIME attachment filename | Name with quotes/newlines | Handled by MIME API/validation; no spurious headers |
| HTML body | Template markup + user data | Context-appropriate HTML escaping/sanitization |
| Spoofed sender | User A selects sender B | Authorization rejects |
| SMTP transport config | Client sends arbitrary host/port | Deployment config cannot be overridden |
| Mandatory TLS | Relay lacks STARTTLS per policy | Never falls back to cleartext |
| SMTPUTF8 | Address needs extension absent on server | Library errors or handles per contract |
| PIPELINING | Server advertises extension | Commands/responses handled cleanly by library |
| CHUNKING | Provider uses BDAT mode | Never creates raw DATA markers manually |
| SMTP relay parsing | Lax line endings in lab | Patch/test MTA and align framing |
| Queue replay | Same mail job re-enqueued | Idempotency stops duplicate sends per policy |
| Large body/attachments | Size above threshold | Rejected prior to/at mail adapter |
| SMTP response error | Fake relay returns 4xx/5xx | Retries classified without failing open |
| Log forging | Display name with control chars | Audit log preserves single-event structure |
| CSV formula | User cell resembles spreadsheet formula | Export protected per spreadsheet policy |
| Multi-tenant cache | Tenants A/B share local contact ID | No cross-tenant recipient mixup via cache |
| Upgrade regression | Mail library/MTA version bump | Envelope/header/CRLF tests still pass |

### What should tests observe?

A unit test asserting only that a validator throws an exception is **not enough**. For mail pipelines, verify:

1. Actual **envelope sender** emitted by the mail library.
2. **Recipient set** in SMTP `RCPT TO` (not just the `To` header).
3. Absence of **SMTP commands** beyond those required for the approved transaction.
4. **Subject/From/Reply-To** contents after MIME serialization.
5. Intact body semantics where newlines and dot-leading lines never break framing.
6. Zero Bcc or cross-tenant recipients added indirectly.
7. Zero mail sent when authorization or validation fails.
8. Error/retry/queue behavior never triggers unauthorized duplicate sends.

## 29. Example unit test: header control characters and send authorization

Python test assuming `require_subject` from section 10:

```python
import pytest

@pytest.mark.parametrize("value", [
    "Xin chào\r\nBcc: someone@example.test",
    "Xin chào\nDòng thứ hai",
    "Xin chào\rDòng thứ hai",
    "Xin chào\x00Kiểm thử",
])
def test_subject_rejects_control_chars(value):
    with pytest.raises(ValueError):
        require_subject(value)

def test_subject_accepts_unicode_text():
    assert require_subject("Biên nhận đơn hàng tháng 11") == (
        "Biên nhận đơn hàng tháng 11"
    )
```

This tests **one input contract**, not full proof that the SMTP service lacks command injection. Integration tests against the real library and config are still required.

Example **recipient authorization** test at the service layer (pseudocode):

```text
Given:
  principal tenant=A
  contact_A has email alice@example.test
  contact_B belongs to tenant=B

When:
  sendReceipt(principal A, contact_B, order_B)

Then:
  authorization rejected
  mail adapter NOT invoked
  fake SMTP server observed ZERO RCPT TO
```

If a test checks only HTTP 403 while a job still gets queued, it misses a critical side effect. Verify no mail job or unauthorized SMTP envelope is ever created.

## 30. Integration testing: fake SMTP server and protocol observation

To test injection safely, use a fake SMTP server/sink in an isolated environment. Tests send no real email, yet record the **structured SMTP envelope, message headers, and body** the client attempts to transmit.

```mermaid
flowchart LR
    A["Unit/API test"] --> B["Mail service / queue"]
    B --> C["SMTP library adapter"]
    C --> D["Fake SMTP server in test"]
    D --> E["Assert commands, recipients, data"]
```

Workflow:

1. Start a test SMTP server bound to loopback/test network with zero outbound mail relay.
2. Seed tenants A/B, verified contacts, sender identities, and mock templates.
3. Submit a valid API request; verify only the single permitted recipient and expected headers.
4. Submit CR/LF inputs in client-reachable fields; expect validation failure and **zero unintended transactions**.
5. Submit multiline bodies and dot-leading lines; confirm the fake server receives **complete body data**.
6. Verify callbacks/libraries never interpret body text as raw SMTP commands.
7. Exercise queue redelivery/timeouts to verify idempotency.
8. Verify cross-tenant recipients are rejected before invoking SMTP.
9. Test TLS/AUTH behavior with matching server fixtures where required by security policy.
10. Re-run this suite against the same contract whenever library versions change.

**Never use an Internet-connected test SMTP relay as a protocol "fuzzer"**; testing must stay confined to the test sink and synthetic assets.

### What constitutes a strong PASS?

Not merely "API returned 200" or "`EmailMessage` initialized without error." A strong PASS asserts:

```text
Authorized request:
  exactly 1 intended envelope recipient
  expected sender identity
  expected headers/body
  no additional commands or recipients

Untrusted/invalid request:
  rejected before mail adapter
  0 SMTP transactions
  0 unintended recipients

Transport/body edge cases:
  body framed correctly
  no message truncation or command confusion
  bounded retries and resource usage
```

## 31. Practice scenario: multi-tenant SaaS invoicing mail service

A SaaS platform lets tenants send confirmation emails to customers. Legacy API:

```json
{
  "tenantId": "tenant-b",
  "to": "alice@example.test",
  "from": "billing@tenant-b.example.test",
  "subject": "Thông báo",
  "body": "Đơn hàng đã hoàn tất.",
  "cc": "finance@example.test"
}
```

The backend hand-writes SMTP socket calls and logs:

```python
# UNSAFE: illustrates multiple broken trust boundaries at once.
def send_invoice(request_json, smtp_socket, logger):
    sender = request_json["from"]
    to = request_json["to"]
    cc = request_json.get("cc", "")
    subject = request_json["subject"]
    body = request_json["body"]

    smtp_socket.sendall(("MAIL FROM:<" + sender + ">\r\n").encode())
    smtp_socket.sendall(("RCPT TO:<" + to + ">\r\n").encode())
    if cc:
        smtp_socket.sendall(("RCPT TO:<" + cc + ">\r\n").encode())

    smtp_socket.sendall(b"DATA\r\n")
    smtp_socket.sendall(
        ("From: " + sender + "\r\n"
         "To: " + to + "\r\n"
         "Subject: " + subject + "\r\n\r\n"
         + body + "\r\n.\r\n").encode()
    )
    logger.info("mail sent to " + to)
```

Here the current principal belongs only to **tenant A**, yet `tenantId`, `to`, `cc`, and `from` all come straight from JSON. Subject and body are also stored in the database and re-sent later by a background job.

### 31.1. Identifying the flaws

1. **SMTP command injection:** `sender`, `to`, and `cc` are concatenated into raw `MAIL FROM`/`RCPT TO`.
2. **Header injection:** `sender`, `to`, and `subject` are concatenated into raw message headers.
3. **DATA framing:** raw body is joined with `\r\n.\r\n` without proper MIME or dot-stuffing.
4. **Sender spoofing/authorization:** caller A can pick tenant B's sender identity.
5. **Recipient authorization:** caller sends to arbitrary recipients/CC without checking consent, contacts, or invoice permissions.
6. **Tenant boundary:** `tenantId` in JSON cannot establish that the principal belongs to tenant B.
7. **MIME/Unicode:** lacks header encoding, multipart handling, attachments, and charset policy.
8. **Transport:** raw socket code omits TLS, AUTH, timeouts, SMTP reply handling, and relay rules.
9. **Log forging:** logger concatenates raw `to`; control characters corrupt logs if the output formatter is line-oriented.
10. **Second-order:** safely DB-stored Subject/body do not become trusted header/body sources when read back by a job.
11. **Mail abuse:** lacks rate quotas, idempotency, retry policy, and monitoring.
12. **Data confidentiality:** can send tenant B's invoice to outsiders without owner/recipient verification.

### 31.2. Remediated contract

Replace raw SMTP/recipient fields with business identifiers:

```json
{
  "invoiceId": "inv_204",
  "recipientContactId": "contact_107",
  "templateId": "invoice-receipt",
  "idempotencyKey": "mail_inv_204_v1"
}
```

The server resolves tenant from the **authenticated principal**, then verifies:

- Caller holds `invoices.read` and `notifications.send` on the invoice.
- Invoice belongs to the authenticated tenant.
- Contact is linked to the invoice/tenant with a verified/permitted email.
- Sender identity is chosen from the tenant's registry.
- Template ID belongs to an approved list; recipients never edit raw headers.
- Dynamic values (amounts, names, order codes) pass as **data** in template context.
- Content/attachments are generated from authorized documents.
- One idempotency key never causes duplicate sends outside policy.

### 31.3. Recommended safe flow

```text
POST /invoices/{id}/send-receipt
  -> authenticate principal
  -> authorize invoice + contact + mail action
  -> validate request schema + idempotency
  -> choose approved sender + template
  -> build DTO data (never pass raw DB/HTTP objects)
  -> render approved text/HTML template
  -> EmailMessage / Nodemailer / Jakarta Mail
       headers = structured
       envelope from = approved sender
       envelope to = [authorized contact email]
  -> SMTP library + authenticated TLS relay
  -> audit result, no sensitive raw content in logs
  -> bounded retry / bounce handling
```

No step ever accepts raw `MAIL FROM`, `RCPT TO`, or `Subject:...` from the client.

### 31.4. Decisive tests

At a minimum:

- Principal A cannot send tenant B's invoice.
- Clients cannot choose tenant B's sender identity.
- A contact ID unrelated to the invoice/tenant is rejected.
- Subject newlines are rejected or sourced solely from trusted templates processed by MIME APIs.
- Recipients containing SMTP-command-like text never generate extra `RCPT TO`/`NOOP`.
- Bodies with newlines and dot-leading lines deliver intact.
- Fake SMTP server observes **exactly one envelope recipient**.
- Clients cannot sneak in unauthorized `Cc`/`Bcc`.
- Queue retries/idempotency prevent duplicate mail sends.
- Attachments contain no out-of-scope invoice details.
- Event logs and CSV exports cannot be misinterpreted via control characters or formulas.
- TLS/auth failures never fall back to raw SMTP or unapproved relays.

## 32. Code review and context-aware defense checklist

When reviewing any mail-sending feature, verify:

1. Does any code use `socket.write`, `sendall`, raw `MAIL FROM`, `RCPT TO`, `DATA`, `QUIT`, or `\r\n` concatenation to build SMTP commands?
2. Can users control sender/recipient/SMTP command parameters, transport settings, or relay URLs?
3. Are envelope senders/recipients built from an **authorized registry** instead of raw email strings?
4. Are `To/Cc/Bcc` message headers and SMTP envelope recipients checked **as two separate sets**?
5. Do MIME headers like `Subject`, `From`, and `Reply-To` use dedicated APIs rather than raw header line concatenation?
6. Are CR, LF, and control characters rejected in **header text fields** per contract?
7. Are multiline bodies handled as data via MIME APIs without stripping newlines or manually terminating DATA with strings?
8. Are dot-stuffing, DATA termination, BDAT, and ESMTP extensions handled cleanly by a current library?
9. Does email address parsing distinguish mailboxes, display names, Unicode/SMTPUTF8, and validity/verification/authorization?
10. Is the caller authorized to send this email type to **that specific recipient** for **that specific object/tenant**?
11. Are sender identities, domains, and `Reply-To` approved and scoped per tenant?
12. Does the service prevent users from abusing it as an arbitrary open relay?
13. Does the API enforce idempotency, rate limits, recipient quotas, message size limits, and attachment restrictions?
14. Does transport enforce TLS/Auth/host verification per policy, secret management, and network egress controls?
15. Is there any fallback building raw SMTP commands when a library raises a header validation error?
16. Are second-order sources from DBs, CSV imports, queues, third-parties/LLMs, or templates used cleanly?
17. Is context-matched HTML/template/URL encoding applied before embedding values into email bodies?
18. Are attachment paths, filenames, MIME metadata, and data-read permissions protected?
19. Do logs enforce structured formatting, redaction, and CR/LF/log-forging protection?
20. Do CSV exports apply spreadsheet-aware formula handling, not just CSV quoting?
21. Does status tracking distinguish SMTP accepted/queued from delivered, and prevent unintended duplicate retries?
22. Have tests used a **fake SMTP server** to count actual envelope recipients and inspect message contents?
23. Do tests cover cross-tenant access, encoded/decoded CRLF, Unicode, dot-leading lines, no-STARTTLS, bad senders, and post-upgrade regressions?
24. Have SMTP relay/MTA versions and strict line parsing been reviewed to mitigate infrastructure parser mismatches/smuggling?

## 33. Misconceptions to avoid

| Misconception | Why it is wrong | Right approach |
| --- | --- | --- |
| "I HTML-escaped it, so sending email is safe" | SMTP/MIME obey different grammars than HTML | Use SMTP/MIME libraries and dedicated policies |
| "Just strip CRLF from recipients" | Syntax, address parsing, permissions, and framing remain | Typed recipient identities + authorized envelopes |
| "Enabling SMTP AUTH stops users from emailing the wrong person" | AUTH authenticates the service to the relay, not business intent | Object/recipient authorization |
| "TLS stops injection" | TLS encrypts the channel carrying already-built data | Never concatenate raw command strings |
| "`To` header and `RCPT TO` are the same" | Envelope and message headers serve distinct roles | Verify actual SMTP recipients |
| "`Bcc` is just an ordinary header" | Libraries may populate the envelope from Bcc while hiding the header | Authorized recipient list, envelope testing |
| "Newlines in bodies are dangerous so strip them all" | Newlines are normal body content | MIME APIs and library dot-stuffing |
| "An SMTP library alone guarantees security" | Libraries do not know tenant permissions or consent | Authz + quotas + auditing |
| "Prepared SQL makes stored email text trusted" | Mail sinks may interpret data as headers/commands | Validate at use time |
| "Lines starting with a dot must be banned" | SMTP specifies dot transparency | Let the library frame `DATA` properly |
| "`SMTPUTF8` means accepting arbitrary Unicode bytes" | Extension has specific preconditions and syntax | Support per protocol and version |
| "Email accepted means delivered" | Relays only accept for downstream processing | Track queues, bounces, and delivery events |
| "Quoted CSV prevents formula injection" | CSV quoting differs from spreadsheet cell interpretation | Sink-specific export encoding/typing |
| "One email regex is enough" | Fails to check permissions, consent, or edge-case address syntax | Address parser + verification + authorization |
| "CSP protects the SMTP server" | CSP is a browser policy, unrelated to SMTP | Transport and relay controls |
| "HTTP 200 means tests passed" | SMTP side effects can reach unauthorized recipients | Fake SMTP assertions |

## 34. Takeaways

**SMTP command injection is the flaw of placing untrusted data where an SMTP parser expects command syntax.** The core issues are **command framing boundaries (CRLF)** and **authority to designate envelope senders/recipients**. Never build `MAIL FROM`, `RCPT TO`, `DATA`, or MIME headers by concatenating strings; use **typed SMTP/MIME libraries**, sender registries, and authorized recipient lists.

Distinguish four surfaces: **SMTP commands**, **message headers**, **message body/MIME**, and **downstream logs/CSV**. Each has its own parser, impact, and defenses. Newlines in `Subject` should be rejected per contract; newlines in bodies are valid data that the library must frame cleanly. TLS/AUTH and SPF/DKIM/DMARC protect transit and domain identity, without replacing code/data boundary controls or tenant authorization.

A secure mail service verifies **who may send, under what identity, to whom, with what content/attachments, and how often**. Test with a fake SMTP server to prove actual envelope recipients and protocol structure cannot be steered by user input, while also governing log/CSV exports, second-order data, quotas, retries, and mail relay versions. The ultimate objective is keeping data in its proper role as **values**, never becoming SMTP commands or executable syntax at any subsequent processing stage.
