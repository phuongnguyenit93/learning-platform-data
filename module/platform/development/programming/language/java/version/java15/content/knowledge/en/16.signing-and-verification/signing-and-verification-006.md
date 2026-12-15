# Charset, Text Normalization, and Message Representation When Signing/Verifying in Java

A digital signature is **not computed over "words as seen by the human eye,"** but over the **exact byte sequence** passed to the signing algorithm. Consequently, two text strings that look identical on screen can still produce different bytes; JSON containing the same data with reordered properties can still cause signature verification to fail. When using digital signatures in Java, **charset, Unicode normalization, line-ending characters, and message serialization rules** are part of the security protocol, not arbitrary presentation details.

In Java 15, **EdDSA** (including Ed25519 and Ed448) was added to the JDK via **JEP 339**. The data representation principles below continue to apply to **Java 15 and modern Java** alongside the JCA `java.security.Signature` API. The complete example uses Java 17+ and the Ed25519 algorithm.

**Core rule:** the signer and the verifier must agree on the *exact byte sequence being signed*. If the protocol specifies normalizing data before signing, **both sides must apply the exact same predefined transformation**. If the protocol signs the **original bytes as transmitted**, the verifier must use the exact original bytes, **without modifying the content**.

## 1. Three Layers: Text, Encoding, and Signed Bytes

For a user-entered message, the flow may look like:

```text
Business content (e.g., name, amount, transaction ID)
                |
                v
Message representation per protocol rules
  - field ordering
  - delimiters, escaping, and data types
  - Unicode normalization if specified by the contract
  - line endings, whitespace, and date/number formatting
                |
                v
Character encoding via an explicit charset (e.g., UTF-8)
                |
                v
EXACT byte[] ------------------------+
                |                    |
                v                    v
       Signature.update(bytes)   Transmit/store signed bytes
                |
                v
              sign()
                |
                v
        digital signature byte[]

Verifier: reconstruct/obtain exact byte[] per protocol
               + trusted public key
               + signature byte[]
                  |
          initVerify -> update -> verify
```

Three easily confused terms:

- **`String`**: Unicode text in Java with logical UTF-16 code units; not by itself a wire transmission format.
- **Charset**: rule for mapping between characters and bytes, such as UTF-8, UTF-16LE, or ISO-8859-1.
- **Message representation / serialization**: rule deciding which text or data structure, with which delimiters and ordering, gets converted into bytes for signing.

The input to `Signature.update(...)` is **bytes**; it does not choose a charset, normalize Unicode, sort JSON, or interpret text content automatically.

## 2. Charset: Do Not Let the System Guess

Example of signing a Vietnamese sentence:

```java
import java.nio.charset.StandardCharsets;

String message = "Đã nhận đơn hàng";
byte[] signedBytes = message.getBytes(StandardCharsets.UTF_8);
```

`StandardCharsets.UTF_8` provides an explicit UTF-8 charset guaranteed to be supported by Java. During verification, the recipient must use **that exact UTF-8 byte sequence**, or reconstruct it identically per the protocol contract.

**Avoid writing:**

```java
byte[] signedBytes = message.getBytes();
```

The zero-argument overload uses the JVM environment's **default charset**. On Java 15/17, the default may depend on OS/configuration; since Java 18, JEP 400 standardized UTF-8 as the default in normal cases, yet compatibility modes still exist. **Never rely on the default charset for a signature protocol**, even if the current deployment environment returns UTF-8.

Nor substitute:

```java
byte[] otherBytes = message.getBytes(StandardCharsets.UTF_16LE);
```

Although both start from the same `String`, UTF-8 and UTF-16LE produce **different byte sequences**. A signature over UTF-8 will not verify against the UTF-16LE version. If a protocol selects UTF-16LE it can be used, but **both sides must choose the same one**, including byte order and BOM handling.

### Important Differences

| Factor | Why Does It Affect the Signature? | Good Practice |
| --- | --- | --- |
| UTF-8 vs. UTF-16LE | Bytes differ even for identical text | Specify charset in the specification |
| Presence/absence of UTF-8 BOM (`EF BB BF`) | The BOM is three real bytes if inside the signed payload | State explicitly whether the payload has a BOM; never add/strip arbitrarily |
| Unrepresentable character encoding | Can cause replacement characters or errors | For integrity-critical data, reject malformed input |
| Default `getBytes()` | Result can depend on environment/configuration | Use `getBytes(StandardCharsets.UTF_8)` |
| Decoding bytes to `String` then re-encoding | Can alter bytes on wrong decoding, malformed input, or text transformation | Keep original bytes if the protocol signs raw bytes |

**Do not confuse byte count with String length:** `String.length()` counts UTF-16 code units; it does not tell you UTF-8 byte count, code point count, or "visible character" count. Never slice `byte[]` using `message.length()` when passing into `update(...)`.

## 3. Unicode Normalization: NFC, NFD, and Other Forms

An accented character can have multiple canonically equivalent Unicode representations:

- **NFC** (*Normalization Form C*): typically uses the **composed** form, e.g., `é` as code point `U+00E9`.
- **NFD** (*Normalization Form D*): the **decomposed** form, e.g., `e` (`U+0065`) + combining acute accent `U+0301`.

The two strings usually render identically visually, yet their UTF-8 bytes **differ**:

```java
String composed = "\u00E9";
String decomposed = "e\u0301";
System.out.println(composed.equals(decomposed)); // false
```

Java provides a standard modern API:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);
System.out.println(composed.equals(normalized)); // true
```

**NFC/NFD is not applied automatically by JCA.** If the signer signs an NFC string while the verifier passes NFD directly into `Signature.update(...)`, verification fails even though a reader thinks both strings are identical.

### When Should You Normalize?

There are **two valid protocol styles**, which must not be mixed arbitrarily:

**Style A — Sign original bytes:** send the exact payload bytes that were signed. The verifier must preserve and verify **those exact bytes**, without calling `Normalizer.normalize(...)`, trimming, or modifying line endings.

**Style B — Sign an agreed canonical representation:** both signer and verifier transform a message object into the **exact same canonical representation**, for example explicitly converting text fields to NFC, LF line separators, UTF-8 without BOM, and fixed field order; then sign the resulting bytes. The contract must be agreed upon and tested across all systems.

In Style B, normalization must be specified **before implementation**; never "fix" an invalid signature by trying NFC, NFD, trim, stripping BOM, or swapping charsets until verification succeeds. "Trying all variants" blurs the boundary of what data was actually signed.

Besides NFC and NFD, there are **NFKC/NFKD** (*compatibility normalization*). These forms can collapse meaningful distinctions between compatibility characters; **do not switch to NFKC when the protocol only specifies NFC**. For identifiers, passwords, legal names, transaction codes, or data needing exact preservation, define an explicit policy instead of normalizing everything.

## 4. Line Endings and Whitespace Are Data Bytes

Example of the same statement with line endings:

```java
String lf = "order=123\n";
String crlf = "order=123\r\n";
```

- LF: one `\n` character, byte `0A` in UTF-8.
- CRLF: two `\r\n` characters, bytes `0D 0A` in UTF-8.

Both strings may look nearly identical in an editor, yet they do not share the same bytes. The following changes also affect bytes:

- Converting LF to CRLF when transferring files between Windows and other environments.
- Removing a trailing newline at EOF or adding one at the end of a message.
- Adding trailing spaces, tabs, or non-breaking space `U+00A0`.
- Calling `.strip()`, `.trim()`, `.stripIndent()`, `.indent()`, or `.lines()` and rejoining.
- Using `System.lineSeparator()` to construct payloads across two operating systems.
- Converting text blocks into strings and altering indentation/line-terminator rules.

**For data to be signed, a single whitespace character can change the signature.**

Text blocks are a convenient syntax introduced in Java 15 (now a standard feature), but **they do not preserve literal bytes from the source file verbatim**: Java processes incidental indentation and line terminators of text blocks according to language semantics. If using a text block to build a payload to sign, check the **exact resulting string** and convert to bytes with an explicit charset.

Do not normalize CRLF to LF on the verifier side alone when the signer actually signed raw CRLF bytes.

## 5. Structured Data Formats: JSON, XML, Forms, and Headers

**Logically equivalent content does not mean equal byte representation.** For example:

```json
{"name":"Lan","count":1}
```

and:

```json
{"count":1,"name":"Lan"}
```

may both represent a JSON object with the same fields/values, yet their UTF-8 byte sequences differ. A signature created on the first JSON **will not verify** if the recipient re-serializes it into the second JSON before checking.

Common sources of variation:

- **JSON property order**, whitespace outside strings, line endings, and indentation.
- **JSON string escaping**: a character can appear literally or via a Unicode escape, making **JSON bytes** differ even though parsed values are equivalent.
- **Number representation**: `1`, `1.0`, and `1e0` may be treated similarly by an application yet are distinct byte sequences.
- **Unicode normalization**, if one side applies it and the other does not.
- **Header/field ordering**, URL/query-string encoding, or percent-encoding style.
- **XML namespaces, attribute order, and whitespace**, depending on the parser/serializer.
- **Date/time formats, timezones, decimal separators, locales, and digit counts** when building text messages.

### Two Correct Designs

**Design 1 — Sign the raw payload directly:** if the protocol specifies signing raw HTTP body bytes, the system must capture, store, transmit, and verify the **exact signed body bytes**, without parsing JSON and regenerating an "equivalent version."

**Design 2 — Sign a canonical serialization:** select an explicit canonicalization specification and version. For JSON, there is **RFC 8785 — JSON Canonicalization Scheme (JCS)**, which specifies detailed handling for numbers, strings, property sorting, and UTF-8 encoding. **Sorting keys manually is not enough to become JCS**; full rules must be followed, including I-JSON constraints, invalid Unicode handling, and primitive serialization.

**Important RFC 8785 detail:** JCS **does not perform Unicode normalization**; Unicode data inside JSON strings must be preserved untouched. Therefore, **do not claim to follow JCS while secretly adding NFC to all strings** unless the protocol defines a separate preprocessing layer like that. Canonicalization rules must be a single unified contract with cross-language tests.

When using a signature format standard such as **JWS**, follow that standard's signing-input rules; do not arbitrarily apply the signature to the decoded body or a freshly re-serialized JSON when the standard does not specify doing so.

## 6. Runnable Java 17+ Example: Seeing Mismatches in Ed25519 Verification

The following program generates an Ed25519 key pair and tests signatures across multiple representations of the same content. Part of the message is defined as **NFC + LF + UTF-8** per the *example protocol*, to demonstrate:

1. NFC and NFD strings are not equal at the `String.equals` and UTF-8 byte levels.
2. Passing raw NFD into `verify` fails against the NFC signature.
3. Normalizing NFD to NFC **per the example contract** makes both sides produce identical bytes.
4. Replacing LF with CRLF or UTF-8 with UTF-16LE invalidates the signature.
5. Reordering JSON fields invalidates a signature over **raw JSON bytes**.
6. A string containing an unpaired surrogate is rejected by a **strict UTF-8 encoder**, avoiding silent data replacement.

**The program illustrates a contract chosen by the example, not a recommendation that every signature protocol must normalize to NFC.** For raw bytes, sign and verify raw bytes according to the designed protocol.

Save the file `SignedTextRepresentationDemo.java` in UTF-8:

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.text.Normalizer;
import java.util.Arrays;

public class SignedTextRepresentationDemo {
    private static byte[] sign(PrivateKey key, byte[] message)
            throws Exception {
        Signature signature = Signature.getInstance("Ed25519");
        signature.initSign(key);
        signature.update(message);
        return signature.sign();
    }

    private static boolean verify(PublicKey key, byte[] message, byte[] signed)
            throws Exception {
        Signature signature = Signature.getInstance("Ed25519");
        signature.initVerify(key);
        signature.update(message);
        return signature.verify(signed);
    }

    public static void main(String[] args) throws Exception {
        String nfc = "Caf\u00e9";
        String nfd = "Cafe\u0301";

        // Demo contract: NFC, LF line ending, UTF-8 encoding.
        String canonicalText = Normalizer.normalize(
                nfc, Normalizer.Form.NFC) + "\n";
        byte[] message = canonicalText.getBytes(StandardCharsets.UTF_8);

        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        byte[] signed = sign(pair.getPrivate(), message);

        System.out.println("textEquals=" + nfc.equals(nfd));
        System.out.println("nfcEquals=" + Normalizer.normalize(
                nfc, Normalizer.Form.NFC).equals(
                Normalizer.normalize(nfd, Normalizer.Form.NFC)));
        System.out.println("sameUtf8Bytes=" + Arrays.equals(
                nfc.getBytes(StandardCharsets.UTF_8),
                nfd.getBytes(StandardCharsets.UTF_8)));

        System.out.println("original=" +
                verify(pair.getPublic(), message, signed));
        System.out.println("rawNfd=" + verify(pair.getPublic(),
                (nfd + "\n").getBytes(StandardCharsets.UTF_8), signed));
        System.out.println("normalizedNfd=" + verify(pair.getPublic(),
                (Normalizer.normalize(nfd, Normalizer.Form.NFC) + "\n")
                        .getBytes(StandardCharsets.UTF_8), signed));
        System.out.println("crlf=" + verify(pair.getPublic(),
                (nfc + "\r\n").getBytes(StandardCharsets.UTF_8), signed));
        System.out.println("utf16le=" + verify(pair.getPublic(),
                (nfc + "\n").getBytes(StandardCharsets.UTF_16LE), signed));
        System.out.println("signatureBytes=" + signed.length);

        // Here JSON is signed over RAW UTF-8; JCS is not used.
        String jsonA = "{\"name\":\"Lan\",\"count\":1}";
        String jsonB = "{\"count\":1,\"name\":\"Lan\"}";
        byte[] jsonSignature = sign(pair.getPrivate(),
                jsonA.getBytes(StandardCharsets.UTF_8));
        System.out.println("jsonOriginal=" + verify(pair.getPublic(),
                jsonA.getBytes(StandardCharsets.UTF_8), jsonSignature));
        System.out.println("jsonReordered=" + verify(pair.getPublic(),
                jsonB.getBytes(StandardCharsets.UTF_8), jsonSignature));

        // Strict encoder rejects an unpaired UTF-16 surrogate.
        String malformed = new String(new char[]{(char) 0xD800});
        try {
            StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(malformed));
            System.out.println("malformedRejected=false");
        } catch (CharacterCodingException e) {
            System.out.println("malformedRejected=true");
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 SignedTextRepresentationDemo.java
java SignedTextRepresentationDemo
```

**Expected output, verified on JDK 24 (with Ed25519 provider):**

```text
textEquals=false
nfcEquals=true
sameUtf8Bytes=false
original=true
rawNfd=false
normalizedNfd=true
crlf=false
utf16le=false
signatureBytes=64
jsonOriginal=true
jsonReordered=false
malformedRejected=true
```

`signatureBytes=64` is the Ed25519 signature length per RFC 8032. The random key pair changes on every run, yet these logical outcomes do not depend on the private key value on a JDK that supports Ed25519 and conforms to the specification.

### Why Is `normalizedNfd=true`?

The signer supplied `canonicalText` formed from NFC + `"\n"` + UTF-8. When verifying, the recipient **also applies that exact same transformation** to the NFD text, so the final bytes match the signed bytes. It is not that Ed25519 automatically ignores Unicode differences.

### Why Is `jsonReordered=false`?

The two JSON strings in the demo do not share the same bytes, and they are signed **on their raw representation**. If both sides agree to apply **exact RFC 8785** (or another specified canonical format) before signing, the results can match per canonicalization rules. No JCS implementation is included in the program because a full canonicalizer would be needed; do not mistake `jsonB` as automatically canonicalized.

## 7. Malformed Encoding: Avoid Silent Character Replacement

In Java, a `String` can hold **unpaired UTF-16 surrogates**. A byte sequence arriving from the network can also contain invalid UTF-8. These cases need attention during signature verification, especially when one side **decodes and then re-encodes** data.

The convenience APIs:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);
```

are **two separate patterns** (they cannot be placed sequentially in the same scope due to duplicate variable names if copied verbatim). On malformed data, those convenience APIs **may replace invalid input with default replacement characters/bytes**. This makes the new bytes no longer match the original payload. If the goal is **exact byte preservation**, prefer avoiding decode/re-encode before verification.

When the contract requires valid Unicode text and must **reject malformed input**, use `CharsetDecoder`/`CharsetEncoder` with `CodingErrorAction.REPORT`.

Strict **decoding** pattern (illustrative snippet, requiring `byte[] raw`):

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String decoded = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(raw))
        .toString();
```

Strict **encoding** pattern (illustrative snippet, requiring `String text`):

```java
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoded = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(text));
```

Both snippets can throw `CharacterCodingException` and must be caught or declared when placed in a method. Notably, valid UTF-8 can **legitimately** contain the replacement character `U+FFFD`; never treat **every** `U+FFFD` as proof of malformed data without knowing the original bytes. Malformed-input detection must occur **at decode/encode time**, not by guessing characters afterward.

## 8. Representing Numbers, Timestamps, and Locales

If a message is constructed from business data, non-plain-text values must also have **unambiguous** formatting.

**Numbers:** `String.format("%f", amount)` can reflect the default locale; decimals may render with periods or commas depending on language settings. If designing a protocol yourself, specify number representation, decimal separator, digit count, rounding, and avoid relying on the default locale.

**Timestamps:** two equivalent instants can be formatted differently by timezone/offset, precision, `Z` suffix, or fractional-second length. The contract must specify the exact format, timezone, and time unit—such as a concrete ISO-8601 form.

**Maps/collections:** `Map.toString()` is not a canonical serialization format. Iteration order can vary by implementation and data; never sign a debug `toString()` string expecting cross-system verification.

**Text blocks and `String.formatted`:** they only format strings per Java language semantics; `String.formatted(...)` does not turn the output into a canonical payload. A specified and tested serialization function is needed.

A good practice is normalizing data **once in a controlled serialization layer**, rather than letting every message producer invent implicit rules.

## 9. Designing a Message Representation Contract

Before publishing a signing/verification API, explicitly document the following details:

| Contract Component | Example Answer to Define |
| --- | --- |
| Which payload is signed? | Raw HTTP body, file bytes, or canonical JSON? |
| Data kind | Pure binary, UTF-8 text, or structured object? |
| Charset | UTF-8 with/without BOM, or another explicit charset |
| Unicode | Preserve verbatim, NFC, NFD, or special rule? |
| Newline | LF, CRLF, no trailing newline, or always present? |
| Whitespace | Preserve verbatim or strip per explicitly written rule? |
| Serialization | Field names, order, escaping, numbers, nulls, arrays, nested data |
| Version | Is there a version to prevent silent changes on upgrades? |
| Algorithm | Ed25519/Ed448 and which parameters? |
| Key identity | From which store/certificate/registry is the trusted public key fetched? |
| Signature encoding | Raw bytes, Base64, base64url, or another protocol format? |
| Domain/context binding | Are command type, version, ID, timestamp/nonce also signed if needed? |
| Replay prevention | Are sequence/nonce numbers and used-tracking mechanisms in place? |

For example, a *custom-designed protocol* signing record-style text content might specify:

```text
version = 1
type = "payment"
charset = UTF-8 without BOM
unicode = NFC for text fields
line-ending = LF
field-order = fixed schema order
number = ASCII decimal with fixed scale
signature-alg = Ed25519
```

This is only **an example contract**, not a complete specification ready to drop straight into production: you must also define escaping and delimiters to avoid ambiguity, null/binary encoding, size limits, exact canonicalization, and test vectors. In real applications, prefer **an already specified standard with maintained libraries** over inventing your own signature format.

### Safe Workflow When Receiving Data

1. Determine the **protocol and version** before processing. Select permitted algorithms/policies; never let untrusted payloads force a downgrade.
2. Capture **original payload bytes** if the contract signs the raw body; avoid losing them during parsing.
3. If the contract signs a canonical representation, parse/validate per explicit rules and **canonicalize with the exact same algorithm** used by the signer.
4. Confirm a **trusted public key**, never unconditionally taking a public key supplied by the entity being verified.
5. Call `Signature.getInstance("Ed25519")`, `initVerify(publicKey)`, `update(exactBytes)`, `verify(signatureBytes)`.
6. Perform sensitive actions only when verification succeeds; distinguish a `false` result from provider/key/encoding errors.
7. If required by business logic, validate **nonce/timestamp/sequence/context** inside the signed data and enforce replay protection.

Do not log private keys or entire sensitive payloads. When debugging mismatches, you can compare **length, diagnostic payload hash/checksum, charset policy, code points, and hex representation of a few non-sensitive bytes** at both ends. Avoid leaking personal data or secrets via logs.

## 10. Common Mistakes

| Misconception | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Two strings look alike so the signature must verify | NFC/NFD can produce different bytes | Specify whether to preserve raw bytes or normalize |
| `Signature.update(String)` knows UTF-8 automatically | The `update` API takes bytes/`ByteBuffer`, not `String` | Convert using an explicit charset |
| Calling `getBytes()` works identically on every JDK | Default charset can differ and is an implicit dependency | Use `StandardCharsets.UTF_8` |
| Signer uses LF, recipient converts to CRLF without effect | Newlines are signed bytes | Preserve as-is or normalize per contract before signing |
| Just parse JSON and re-serialize it | Ordering/whitespace/escaping/numbers can alter bytes | Sign raw bytes or standard canonicalization |
| JCS means NFC-normalizing all strings | RFC 8785 does **not** Unicode-normalize string data | Follow RFC 8785 strictly |
| Sorting JSON keys implements JCS | JCS also governs numbers, strings, data types, and encoding | Use a compliant canonicalizer with test vectors |
| Strip BOM/trim until verification passes | Alters verified data and can allow ambiguous acceptance | Never arbitrarily try variants |
| `new String(bytes, UTF_8)` preserves all malformed bytes | Convenience decoder may substitute replacements | Keep raw bytes or use a strict decoder |
| `text.getBytes(UTF_8)` always throws on malformed UTF-16 text | Convenience overload typically uses replacement | Use `CharsetEncoder` + `CodingErrorAction.REPORT` |
| `verify=true` identifies the sender even with a payload-supplied key | Key could belong to an attacker | Authenticate public key origin and identity |
| Signing only payload without context identifier is enough | Signature could be misused in another operation or replayed | Include context/version/nonce when required by protocol |

## 11. Self-Check Exercises

**Exercise 1.** A signs `"Caf\u00e9"` in NFC form with UTF-8. B receives `"Cafe\u0301"` and UTF-8 encodes it as-is. Can we assume `verify=true`?

**Exercise 2.** A signs raw HTTP body `{"id":7,"ok":true}`. B parses JSON and re-serializes to `{"ok":true,"id":7}` before verifying. Why can it fail?

**Exercise 3.** The protocol specifies "UTF-8 without BOM, NFC for `name` field, LF newlines." The serialization layer applied these exact rules before signing. Upon receipt, what should B do?

**Exercise 4.** A system declares it uses **RFC 8785 JCS**. A developer adds a `Normalizer.normalize(value, NFC)` step to every JSON string before signing without any supplemental specification. Does this strictly conform to JCS?

**Exercise 5.** A text file has CRLF and its raw bytes were signed. A file reader automatically converts CRLF to LF while decoding. Can the converted result verify the original signature?

**Exercise 6.** A Java string contains an unpaired high surrogate without a low surrogate. Does calling `getBytes(StandardCharsets.UTF_8)` guarantee an error so the app rejects the data?

**Answers:**

1. No. Composed and decomposed forms have different UTF-8 bytes; only when the contract includes shared normalization and both apply that exact step can they produce the same bytes.
2. Property ordering changed, making the **raw JSON bytes differ**. With raw-body signatures, B must verify the original body bytes; if using canonical JSON, both sides must pick and implement the exact same canonicalization standard.
3. Run the exact canonical-representation builder per contract, validate input data, and UTF-8 encode without BOM; then verify **those exact resulting bytes** with a trusted public key.
4. No. RFC 8785 requires **preserving Unicode string data untouched**, without automatic Unicode normalization. If a protocol defines extra preprocessing, that step must be named and specified separately.
5. No, when the signature covers **raw bytes** containing CRLF. Converting to LF modified the payload.
6. No. The convenience overload may replace malformed input; use a strict `CharsetEncoder` with `REPORT` if the contract requires rejecting invalid UTF-16 input.

## Current References

- [Oracle Java SE 26 — Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): `update(byte[])`, `initVerify(...)`, `verify(...)`, and state contract.
- [Oracle Java SE 26 — String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): `getBytes(Charset)` and malformed-input replacement behavior.
- [Oracle Java SE 26 — Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): Unicode NFC, NFD, NFKC, and NFKD.
- [Oracle Java SE 26 — StandardCharsets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): guaranteed supported charsets, including UTF-8.
- [Oracle Java SE 26 — CharsetEncoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html): configuring `CodingErrorAction.REPORT`.
- [OpenJDK — JEP 339: Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): EdDSA/Ed25519/Ed448 added in Java 15.
- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400): why not to depend on the default charset across Java releases.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): canonical JSON, numbers, strings, property order, UTF-8, and the **no Unicode-normalization** requirement.
- [RFC 8032 — EdDSA](https://www.rfc-editor.org/rfc/rfc8032): Ed25519 and the 64-byte signature format.
