# Effects of Whitespace, Property Order, and Serialization

## 1. Why Does JSON Serialization Affect JWT?

JWTs typically carry headers and claims as JSON. Before being placed into JWS or JWE Compact, a JSON object is converted into JSON text (*serialization*), then into UTF-8 bytes, and further processed under the JOSE format.

The key point to understand is that **a JWS signature is bound to a specific byte sequence**, not to the abstract meaning of a JSON object. Therefore, two JSON texts can represent the same data after parsing while still having different bytes. When bytes differ, the Base64url segment and JWS Signing Input also differ; a signature generated for one representation cannot be verified against the other representation.

Example:

~~~json
{"sub":"customer-42","scope":"orders:read"}
~~~

and:

~~~json
{
  "sub": "customer-42",
  "scope": "orders:read"
}
~~~

Both texts can be parsed into the same object. However, they have different whitespace and newlines, so their UTF-8 bytes differ. If each text is used to create a JWS, the payload segments and signatures will differ.

This lesson focuses on three factors that commonly alter serialization:

- **Whitespace and formatting:** spaces, tabs, newlines, and indentation.
- **Property order:** the order of name/value pairs in a JSON object.
- **Value representation:** character escaping, Unicode, numbers, and serializer options.

These factors can also affect JWE because plaintext JSON is encrypted from specific bytes. Even if the parsed content has the same meaning, the ciphertext can still differ.

## 2. From Object to Bytes: Where Does Serialization Sit?

An in-memory object does not inherently have a unique byte format. The library or issuing component must serialize the object into JSON text. Serializer options determine how that text is represented.

~~~mermaid
flowchart TD
    A["JSON object in application"] --> B["JSON serializer"]
    B --> C["Specific JSON text"]
    C --> D["UTF-8 bytes"]
    D --> E["Base64url segment (JWS)"]
    E --> F["Signing Input"]
    F --> G["Signature/MAC"]
    D --> H["Plaintext bytes (JWE)"]
    H --> I["Authenticated encryption"]
~~~

| Stage | Output | What can change |
| --- | --- | --- |
| In-memory object | Property and value structure | Internal storage order, numeric types, string types |
| Serialization | JSON text | Property order, whitespace, escaping, number formatting |
| UTF-8 encoding | Byte sequence | Bytes depend strictly on the JSON text |
| Base64url | Text segment | Changes if input bytes change |
| JWS Signing Input | ASCII of header segment, dot, and payload segment | Changes if either segment changes |
| JWE encryption | Ciphertext and authentication tag | Depends on plaintext bytes, CEK, IV, AAD, and algorithm |

Therefore, when analyzing a token, distinguish between:

- **Data values:** the object the application wants to represent.
- **JSON text:** how the serializer writes that object.
- **Original bytes:** the UTF-8 output of the JSON text.
- **Cryptographic data:** Signing Input of JWS or plaintext/AAD of JWE.

Original bytes cannot be deduced solely from a parsed object without knowing how that object was serialized.

## 3. Whitespace: Does Not Change Structure, But Changes Bytes

JSON permits whitespace at syntactically allowed positions. Common characters include spaces, tabs, carriage returns, and line feeds. They make text easier to read but are not necessarily part of the data value.

For example, the following three writings can represent the same object:

~~~json
{"sub":"u-42","active":true}
~~~

~~~json
{ "sub" : "u-42", "active" : true }
~~~

~~~json
{
  "sub": "u-42",
  "active": true
}
~~~

If all three are parsed, the application can receive the same property-value pairs. However, their UTF-8 bytes differ:

- The first has no whitespace outside strings.
- The second has spaces around colons and commas.
- The third has newlines and indentation.

With JWS, this change alters the payload JSON bytes, payload Base64url segment, and Signing Input. The old signature no longer matches the new Signing Input.

### Whitespace Inside Strings Is Data

Not all whitespace can be stripped. Whitespace **inside a string value** is part of the value:

~~~json
{"name":"An Nguyen"}
~~~

~~~json
{"name":"An  Nguyen"}
~~~

The two `name` values differ because the second string has two spaces between the two words. A serializer must never arbitrarily collapse whitespace inside strings.

### When Can Whitespace Be Removed?

A serializer can produce compact JSON by removing unnecessary whitespace **outside strings**, provided syntax and values remain intact. This is a formatting choice when issuing a token. The recipient must not strip whitespace from a received token and then verify the old signature.

## 4. Property Order in a JSON Object

Under the JSON data model, an object is a collection of name/value pairs; property order carries no data meaning in the way an ordered array does. However, JSON text still has to write properties in a concrete order.

Example:

~~~json
{"iss":"https://identity.example","sub":"u-42","aud":"orders-api"}
~~~

~~~json
{"aud":"orders-api","iss":"https://identity.example","sub":"u-42"}
~~~

After parsing, both objects can carry the same properties and values. However, the JSON strings and UTF-8 bytes differ. Therefore, if a JWS is created from both writings, the payload segments and signatures will differ.

### Array Order Differs from Object Order

JSON arrays are ordered. The following two arrays are **not structurally equivalent**:

~~~json
{"roles":["reader","auditor"]}
~~~

~~~json
{"roles":["auditor","reader"]}
~~~

If an application assigns meaning by element position, changing array order can change business semantics, not just bytes.

### Do Not Rely on Implicit Property Order

Languages, runtimes, and JSON libraries may preserve or sort properties according to their own rules. Some serializers preserve insertion order; some use map-type ordering; some may change order after the object is constructed or transformed.

If multiple systems issue tokens and require deterministic byte serialization, explicitly specify property order or use a canonicalization standard supported by all parties. Do not assume every serializer outputs the exact same order.

## 5. Character Escaping and String Formatting

JSON has multiple ways to represent certain string values. Representations may differ in bytes while yielding the same value after parsing.

For instance, a forward slash can be written directly or escaped:

~~~json
{"path":"/orders/42"}
~~~

~~~json
{"path":"\/orders\/42"}
~~~

Both can parse into the same string value `/orders/42`, but the JSON texts differ.

Control characters can also have multiple escape forms:

~~~json
{"message":"line one\nline two"}
~~~

~~~json
{"message":"line one\u000aline two"}
~~~

After parsing, both strings can contain the same line feed character. However, the input JSON bytes differ.

Common cases:

| Value to represent | Possible JSON writing | Impact |
| --- | --- | --- |
| Forward slash `/` | `/` or `\/` | Same value after parsing, different bytes |
| Newline | `\n` or `\u000a` | Same control character, different bytes |
| Double quote in string | `\"` | Must be escaped to avoid terminating the string |
| Backslash | `\\` | Must escape the backslash itself |
| Unicode character | Direct UTF-8 character or `\uXXXX` | Can have same Unicode value but different bytes |

Serializers can be configured on how to escape `/`, non-ASCII characters, HTML-sensitive characters, or control characters. Changing serializer configuration can alter JSON bytes even if the input object does not change.

## 6. Unicode Normalization and Visually Identical Strings

A more subtle issue is that two strings can look nearly identical while containing different Unicode code point sequences.

For example, the character `é` can be represented by:

- Precomposed character `U+00E9`.
- Letter `e` `U+0065` combined with acute accent `U+0301`.

Both can render nearly identically, yet their code point sequences and UTF-8 bytes differ. JSON/JWT does not automatically apply Unicode NFC or NFD normalization.

This matters for identifier claims such as `sub`, `username`, `email`, or organization names. If an application treats both Unicode forms as the same identifier while one system normalizes and another does not, discrepancies can arise in lookups, authorization, or data comparisons.

Handling principles:

1. Explicitly specify whether to normalize Unicode for each business field.
2. If needed, normalize data at input time or before issuing tokens under a single policy.
3. Do not normalize segments of a received JWT before verifying the signature.
4. Do not rely on identical visual appearance to conclude two strings have identical bytes or code point values.

Unicode normalization is an application data-layer decision; it is not an automatic step in JWS.

## 7. Number Formatting and JSON Data Types

JSON has a single Number type, yet a numeric value can have multiple valid text representations:

~~~json
{"amount":1}
~~~

~~~json
{"amount":1.0}
~~~

~~~json
{"amount":1e0}
~~~

These representations may be understood by an application as the same mathematical value, but the JSON text and bytes differ. When used in JWS, they produce different payload segments and Signing Inputs.

Numbers must also be distinguished from strings:

~~~json
{"exp":1893456300}
~~~

~~~json
{"exp":"1893456300"}
~~~

These two payloads are not equivalent in data type. The `exp` claim must be represented as the NumericDate type specified by JWT; a string containing digits cannot substitute for a Number.

Some systems also have numeric precision limits. Large integer values can be rounded when passing through runtimes that represent Numbers with finite precision. For large identifiers, consider using String by application convention instead of Number.

### NumericDate Requires Consistent Serialization

The `exp`, `nbf`, and `iat` claims are NumericDates, representing seconds since the Unix epoch. Issuing systems should consistently generate numeric values, avoiding toggling between seconds and milliseconds or between Number and String.

Do not alter an `exp` value merely to make JSON more readable. Actually changing the timestamp changes both the meaning and the payload bytes.

## 8. Duplicate Property Names and Parser Differences

JSON objects should have unique property names. The following example has two properties with the same name:

~~~json
{
  "sub": "customer-42",
  "sub": "administrator"
}
~~~

Parsers may handle duplicate names differently: keeping the first value, keeping the last value, or rejecting. If one component checks one value while another component uses the other value, the system can interpret the same token in two ways.

This is an **inconsistent data interpretation** issue, even when the JWS signature is valid. The signature only protects bytes; it does not force every parser to share the same duplicate-name handling policy.

For JWT, use a parser with deterministic behavior and reject duplicate claim names or JOSE parameters per appropriate policy. RFC 8259 recommends names within an object should be unique; JOSE specifications also have explicit rules regarding duplicate parameter names.

## 9. Impact on JWS: Serialization Creates the Signing Input

The JWS Compact process can be summarized as:

~~~text
headerJSON  -> UTF8 -> Base64url -> headerSegment
claimsJSON  -> UTF8 -> Base64url -> payloadSegment

signingInput = ASCII(headerSegment + "." + payloadSegment)

signature = SIGN(signingInput, key, algorithm)

token = headerSegment + "." + payloadSegment + "." + BASE64URL(signature)
~~~

Any serialization change in the protected header can also change the header segment. Any serialization change in claims can also change the payload segment.

For example, the same claims object serialized by two serializers yields two payload segments:

~~~text
Serializer A:
{"sub":"u-42","scope":"read"}

Serializer B:
{ "sub": "u-42", "scope": "read" }
~~~

Because the JSON bytes differ, the payload segments differ. The Signing Inputs of the two tokens differ, so a signature generated for Serializer A cannot be used to verify a token whose payload segment was replaced using Serializer B.

### The Recipient Must Verify Original Segments

When receiving a JWS Compact:

- Split the three segments and preserve the original strings.
- Build the Signing Input from the verbatim `headerSegment`, ASCII dot, and `payloadSegment`.
- Verify the signature using an allowed algorithm and trusted key.
- Only after verification succeeds should you parse claims to validate meaning and policy.

Do not decode JSON and re-serialize it to construct the Signing Input. Do not reorder properties, strip whitespace, normalize Unicode, or alter number formatting before verifying.

## 10. Impact on JWE: Plaintext Bytes Also Depend on Serialization

With JWE Compact, the JWT Claims Set is serialized to JSON text and UTF-8 encoded into plaintext bytes. These bytes are fed into the content encryption algorithm together with CEK, IV, and AAD.

~~~text
claimsObject
    |
    v
JSON serialization
    |
    v
UTF-8 plaintext bytes
    |
    v
Authenticated encryption (CEK, IV, AAD)
    |
    +--> ciphertext
    +--> authentication tag
~~~

If the serializer alters whitespace, property order, or escaping, the plaintext bytes change; ciphertext and authentication tag therefore also change.

In addition to serialization, JWE uses authenticated encryption algorithms that normally include an IV/nonce. When generating a new token, a new IV can produce different ciphertext even when plaintext and CEK are identical. Thus, do not compare two JWE Compacts by expecting identical token strings.

The JWE Protected Header is also Base64url-encoded and participates in AAD. Changing how the header is serialized alters the header segment/AAD; the recipient must authenticate against the exact original segment.

## 11. Canonicalization: When Is a Standard Representation Needed?

**Canonicalization** is the process of converting data into a standard representation according to deterministic rules. The goal is for identical input data to produce identical byte sequences when all participating parties follow the same rules.

One option for JSON is **JSON Canonicalization Scheme (JCS), RFC 8785**. JCS defines how to serialize JSON deterministically, including property ordering and number representation, so systems can produce identical canonical bytes from the same JSON data conforming to the standard's constraints.

JCS has several characteristics worth knowing:

- Sorts property names in UTF-16 code unit order per JCS rules.
- Uses number serialization rules compatible with ECMAScript.
- Does not automatically normalize Unicode into NFC/NFD.
- Requires data to comply with I-JSON constraints; duplicate property names are not accepted.
- Not all arbitrary numeric values or non-JSON data types can be converted without losing compatibility.

### Is JCS Mandatory for JWT/JWS?

**No.** Standard JWS Compact signs the Signing Input constructed from the received Base64url-encoded segments. The JWS specification does not require recipients to canonicalize JSON prior to verification.

An application protocol can specify using JCS to construct content prior to signing, but in that case all issuers and recipients must agree on the exact application rules. Never arbitrarily canonicalize a received JWT and attempt to verify it with the old signature.

Two cases must be distinguished:

- **Creating a new token:** an agreed-upon serializer or canonicalization may be applied before generating the JWS.
- **Verifying a received token:** always use the verbatim Compact segments to build the Signing Input per JWS.

## 12. How to Keep Serialization Stable When Issuing Tokens

If a system needs to generate tokens with consistent bytes across issuances under identical conditions, control the serialization pipeline from the start.

Useful practices:

1. **Choose a clear JSON serializer:** standardize library, version, or serialization rules across issuing components.
2. **Configure property order:** if deterministic bytes are required, use an explicit ordering rule; do not depend on incidental map or object iteration order.
3. **Standardize whitespace:** typically use compact JSON to reduce formatting variance.
4. **Standardize escaping:** define how Unicode, slashes, control characters, and special characters are written.
5. **Standardize numeric types:** do not alternate between String and Number; standardize NumericDate generation and large number handling.
6. **Specify Unicode rules:** determine which fields need normalization at the data boundary and enforce the same rule everywhere.
7. **Reject duplicate property names:** prevent differing interpretations across parsers.
8. **Do not alter tokens after signing:** store and transmit the exact issued Compact string verbatim.

If standard-based canonicalization is required, select an appropriate standard and test interoperability across parties before deployment. Do not invent a custom canonical JSON rule without a clear specification.

## 13. Practical Example: Two Systems Serializing the Same Claims

An identity service issues a token for the orders API. Claims object:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456300
}
~~~

System A uses a compact serializer, preserving property order from object creation:

~~~json
{"iss":"https://identity.example","sub":"customer-42","aud":"orders-api","scope":"orders:read","exp":1893456300}
~~~

System B sorts properties alphabetically and adds whitespace:

~~~json
{
  "aud": "orders-api",
  "exp": 1893456300,
  "iss": "https://identity.example",
  "scope": "orders:read",
  "sub": "customer-42"
}
~~~

Even if both payloads contain the exact same claims after parsing, they still have different bytes. JWSs issued from each serialization have distinct payload segments and Signing Inputs. You cannot take the signature from token A and swap its payload segment with token B's payload while expecting the signature to remain valid.

If two systems want a shared canonical representation, they must agree on a serialization rule or standard like JCS before signing. If an API only receives tokens, the API should verify the received token verbatim rather than re-serializing under internal rules.

## 14. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Thinking semantically identical JSON has the same signature | Overlooks byte differences caused by serialization | Verify on the original Signing Input |
| Stripping whitespace before verify | Alters payload segment | Do not modify received tokens |
| Relying on default runtime property order | Tokens issued across components have different bytes | Specify explicit serializer/ordering if needed |
| Stripping whitespace inside string values | Alters business data | Only handle whitespace outside strings per JSON syntax |
| Normalizing Unicode on one side but not the other | Identifier and byte discrepancies | Define normalization at the data layer |
| Swapping Number to String or vice versa | Alters claim type and can break validation | Maintain types per claim specification |
| Not handling duplicate property names | Different parsers may pick different values | Reject duplicate names per policy |
| Self-canonicalizing before verification | Original signature mismatches new data | Verify on original segments; canonicalize only on issuance if required by protocol |
| Expecting JWE to produce the same string on every encryption | Random IV/nonce and ciphertext can differ | Compare plaintext after authenticated decryption when comparing is needed |

## 15. Knowledge Self-Check

1. Why can two JSONs differing only in whitespace produce two different JWS signatures?
2. How can object property order differ while still parsing into the same data?
3. Why must element order in an array not be changed if order carries meaning?
4. How can direct Unicode and `\uXXXX` escapes match in value yet differ in bytes?
5. Why can visually identical Unicode strings still have different code point sequences?
6. How do `1`, `1.0`, and `1e0` differ at the JSON text layer?
7. Why can duplicate property names pose a risk even when the signature is valid?
8. How does JCS solve unstable serialization issues?
9. Why is JCS not a default step when verifying JWS Compact?
10. For what reason can JWE produce different ciphertexts even when plaintext JSON is identical?

**Key takeaway:** Serialization determines JSON text; JSON text determines UTF-8 bytes; bytes determine the Base64url segment and subsequent cryptographic data. Whitespace, property order, escaping, Unicode, and number formatting can all alter bytes even when parsed data carries the same meaning. For JWS, the recipient must verify on original segments; for JWE, plaintext bytes and AAD must be handled properly under authenticated encryption. Canonicalization is only applied when explicitly specified by the protocol.

### Standard References for Further Reading

- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** JSON syntax, objects, arrays, strings, numbers, and Unicode.
- **RFC 7515 — JSON Web Signature (JWS):** Signing Input and how to verify JWS Compact.
- **RFC 7516 — JSON Web Encryption (JWE):** plaintext, protected header, and Additional Authenticated Data.
- **RFC 8785 — JSON Canonicalization Scheme (JCS):** rules for generating canonical JSON representations.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure JWT handling and avoiding inconsistent interpretations.
