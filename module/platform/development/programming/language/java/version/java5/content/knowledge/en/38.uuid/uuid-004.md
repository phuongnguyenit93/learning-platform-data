# Converting with fromString and toString

## 1. Context and objectives

A `UUID` (Universally Unique Identifier) is a 128-bit identifier commonly used for record keys, correlation IDs, resource IDs, and identifiers exchanged across systems. Java has provided the immutable `java.util.UUID` class since Java 5, in which:

- `UUID.fromString(String)` parses a string representation of a UUID into a UUID object.
- `UUID.toString()` converts a UUID into the standard string form for storage, logging, or transmission over an API.

These two methods form a common conversion pair: receive a UUID from external data, check the format contract, parse into a UUID type for processing, and then format back when outputting data.

It is important to distinguish string syntax from UUID semantics. The standard string has 32 hexadecimal digits and 4 hyphens, whereas version and variant are bits inside the 128 bits. Successful parsing alone does not prove the UUID belongs to the version the application expects.

After this lesson, you can:

- Understand the standard UUID string structure and its relationship to the 128 bits.
- Use `fromString` to parse and `toString` to format.
- Verify round-trip conversion and compare UUIDs using `equals`.
- Normalize letter casing when converting strings into UUIDs.
- Build strict validation for external input.
- Distinguish UUID format from version/variant.
- Exchange UUIDs consistently across databases, JSON, URLs, and logs.

## 2. Standard UUID string form

The common text representation has 5 hexadecimal groups following the pattern:

~~~text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
|------| |--| |--| |--| |----------|
   8      4    4    4       12
~~~

Example:

~~~text
f81d4fae-7dec-11d0-a765-00a0c91e6bf6
~~~

Characteristics:

- A UUID contains 128 bits.
- The standard string form has 36 characters: 32 hexadecimal digits and 4 hyphens.
- The groups have lengths of 8-4-4-4-12 respectively.
- Hexadecimal characters can be written in lowercase or uppercase on input.
- Hyphens are located at indices 8, 13, 18, and 23 when zero-indexed.

Each hexadecimal digit represents 4 bits. Since there are 32 hex digits, the total is 128 bits. The four hyphens only aid human readability and carry no additional data.

The characters M and N in the diagram illustrate the regions holding the version and variant bits according to the UUID layout; they are still hex digits in an actual string.

## 3. UUID.fromString: parsing a string into a UUID

Signature:

~~~java
public static UUID fromString(String name)
~~~

Example:

~~~java
import java.util.UUID;

String text = "f81d4fae-7dec-11d0-a765-00a0c91e6bf6";
UUID id = UUID.fromString(text);

System.out.println(id);
~~~

`fromString` is a static method of `UUID`. It takes a string representation and returns a UUID object. A UUID is immutable, so parsing does not produce an object whose bit fields can be modified afterward.

If the string does not match the UUID format required by the API, the method throws `IllegalArgumentException`. For potentially null input, check for null in the application's validation layer before calling so that a consistent input error message is returned.

Do not use `fromString` to generate a new UUID. This method only parses an existing identifier; if a random UUID needs to be generated, the dedicated API is `UUID.randomUUID()`.

## 4. UUID.toString: converting a UUID into a string

Signature inherited from `Object` and overridden by `UUID`:

~~~java
public String toString()
~~~

Example:

~~~java
UUID id = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");

String text = id.toString();
System.out.println(text);
~~~

`toString` returns the UUID text form in 8-4-4-4-12 groups. Java's standard representation uses lowercase hexadecimal digits. It does not add prefixes such as `urn:uuid:`, curly braces, or application-specific prefixes.

Do not confuse `UUID.toString()` with the default `Object.toString()`. The output of UUID is an identifier representation that can be parsed back using `UUID.fromString`.

## 5. Round-trip: parse then format back

An important check is converting a string to a UUID and then converting it back to a string:

~~~java
String originalText =
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6";

UUID parsed = UUID.fromString(originalText);
String formatted = parsed.toString();
UUID parsedAgain = UUID.fromString(formatted);

System.out.println(parsed.equals(parsedAgain)); // true
System.out.println(formatted);
~~~

Round-trip must ensure the UUID value does not change. When comparing identifiers, use `UUID.equals` instead of relying on the original string spelling.

If the input uses uppercase letters, `toString` still produces the object's standard representation, typically lowercase:

~~~java
String upper =
        "F81D4FAE-7DEC-11D0-A765-00A0C91E6BF6";

UUID id = UUID.fromString(upper);
String canonical = id.toString();

System.out.println(canonical);
~~~

Two strings with different casing can represent the same UUID. Directly comparing two strings with `String.equals` is case-sensitive; parsing into UUID and comparing with `UUID.equals` compares the identifier value.

## 6. Validating canonical format before parsing

`UUID.fromString` is designed to parse UUID representations. For public APIs, user input, or protocols with a contract requiring strictly the 36-character canonical form, explicitly validate that structure before parsing.

Separate validation keeps the input contract independent of how a runtime handles non-canonical string variants. It also lets the application reject whitespace, missing hyphens, wrong hex group lengths, or non-ASCII characters.

Java 5-compatible validator example:

~~~java
public static boolean isCanonicalUuidText(String value) {
    if (value == null || value.length() != 36) {
        return false;
    }

    for (int i = 0; i < value.length(); i++) {
        char ch = value.charAt(i);

        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (ch != '-') {
                return false;
            }
        } else {
            boolean digit = ch >= '0' && ch <= '9';
            boolean lowerHex = ch >= 'a' && ch <= 'f';
            boolean upperHex = ch >= 'A' && ch <= 'F';

            if (!digit && !lowerHex && !upperHex) {
                return false;
            }
        }
    }

    return true;
}
~~~

The validator only checks canonical syntax: exactly 36 characters, hyphens at the exact positions, and ASCII hexadecimal digits in all remaining positions. It does not confirm the UUID's version, variant, ownership, or origin.

You can combine the validator with the parser:

~~~java
public static UUID parseCanonicalUuid(String value) {
    if (!isCanonicalUuidText(value)) {
        throw new IllegalArgumentException(
                "UUID must use the canonical 36-character form");
    }

    return UUID.fromString(value);
}
~~~

If the contract allows leading/trailing whitespace on input, clearly specify whether to trim or not. Do not automatically trim every input if whitespace must be treated as invalid data; validation should reflect the protocol accurately.

### 6.1. Canonical syntax does not imply a specific UUID version

The validator above accepts any 128-bit pattern with valid syntax. If the application only accepts a specific UUID group, you must check further after parsing using `version()` or `variant()` per the contract.

Do not assume every UUID is version 4. UUIDs have multiple versions and variants; `fromString` converts a bit representation into an object, not a business policy validator.

## 7. Handling invalid input

Cases that should be checked:

| Input | Issue |
| --- | --- |
| `null` | No string to parse. |
| Empty string | No UUID representation. |
| Missing a group | Does not match canonical structure. |
| Hyphens in wrong positions | Does not match canonical structure. |
| Contains non-hex characters | Not valid hexadecimal digits. |
| Contains leading/trailing whitespace | Not canonical form if the contract disallows it. |
| Has `urn:uuid:` prefix | Not a plain UUID string in the 36-character form. |
| Has curly braces | Not the 36-character canonical form. |

Example handling at the system boundary:

~~~java
public static UUID readUuid(String input) {
    if (!isCanonicalUuidText(input)) {
        throw new IllegalArgumentException("Invalid UUID input");
    }

    try {
        return UUID.fromString(input);
    } catch (IllegalArgumentException e) {
        throw new IllegalArgumentException(
                "UUID text cannot be parsed", e);
    }
}
~~~

The validator already filters out common syntax errors; still keep exception handling around the parser so the application boundary does not depend on the assumption that every input is valid. In real code, there is no need to catch and re-wrap if the calling layer already has a clear exception-handling policy; avoid catching too broadly and losing root-cause information.

## 8. UUIDs in APIs, databases, and logs

### 8.1. APIs and JSON

In JSON, UUIDs are usually transmitted as strings:

~~~json
{
  "id": "f81d4fae-7dec-11d0-a765-00a0c91e6bf6"
}
~~~

At the request-receiving layer:

1. Read the string field according to the schema.
2. Check for null and canonical structure if required by the contract.
3. Parse using `UUID.fromString`.
4. Use the UUID object in the domain/service.
5. When serializing, output `uuid.toString()`.

Do not parse a UUID from a locale-formatted string; UUIDs only use ASCII hexadecimal digits and hyphens in a defined structure.

### 8.2. Databases

Depending on the database management system, it can be stored as a native UUID type or a fixed-length character string. When storing strings, standardize letter casing and canonical format; when reading, parse into a UUID at the persistence or mapper boundary.

Do not use arbitrary display strings as comparison keys if data may contain mixed casing. The safe approach is to normalize per contract on write and use a native/UUID type or a consistent canonical representation.

### 8.3. Logs and correlation IDs

UUIDs are often included in logs to correlate events across services. Use `toString` to produce a readable and searchable representation. Do not generate a new UUID when logging the current request's ID; pass the same UUID object or value throughout the processing flow.

## 9. Version and variant: successful parsing is not enough

A UUID has bits describing variant and version. Java provides:

- `version()` returns the version number encoded in the UUID.
- `variant()` returns the variant number describing the UUID layout.

Example:

~~~java
UUID id = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");

System.out.println(id.version());
System.out.println(id.variant());
~~~

The specific values depend on the UUID's bit pattern. If a protocol requires a specific version/variant, check explicitly and reject non-conforming values.

Do not use successful parsing alone to conclude that a UUID was generated by a trustworthy algorithm or source. Valid syntax only proves the string can represent a UUID.

## 10. Comparing UUIDs

Use `equals` to check if two UUIDs have the same value:

~~~java
UUID first = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");
UUID second = UUID.fromString(
        "F81D4FAE-7DEC-11D0-A765-00A0C91E6BF6");

System.out.println(first.equals(second)); // true
~~~

`UUID` also implements `Comparable<UUID>`, so they can be sorted or ordered using `compareTo` when a stable order is needed. That order does not indicate creation time, priority, or business order.

If holding two strings, do not rely solely on `String.equalsIgnoreCase` as the domain model. Parsing to UUID compares by the 128-bit value and avoids formatting dependence.

## 11. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| `fromString` creates a new UUID. | It parses an existing string; `randomUUID` creates a random UUID. |
| `toString` returns an index or byte array. | It returns the canonical text representation of the UUID. |
| A standard UUID has 32 characters. | It has 32 hex digits plus 4 hyphens, totaling 36 characters. |
| Hyphens just need to total four. | They must sit at the exact positions in the canonical form. |
| String comparison is enough for all UUIDs. | Casing can differ; parse and use `UUID.equals` to compare values. |
| Successful parsing means version 4. | Version/variant are separate bits; check per requirements if needed. |
| A valid canonical string proves a trusted source. | Syntax validation does not authenticate ownership or origin. |
| Every input can be auto-trimmed. | Trimming is a protocol policy; do not silently alter invalid data. |
| URN prefixes or braces can be parsed like a plain UUID. | Such forms must be handled per a separate contract before calling the parser. |
| Every log event should call randomUUID for an ID. | Correlation IDs must be propagated across the flow; creating a new one breaks the link. |

## 12. Self-check exercises

**Question 1.** How many characters does a canonical UUID string have?

**Answer:** 36 characters: 32 hexadecimal digits and 4 hyphens.

**Question 2.** What is the role of `UUID.fromString`?

**Answer:** Parses a string-form UUID representation into a `UUID` object.

**Question 3.** What format does `UUID.toString` return?

**Answer:** The standard UUID form in 8-4-4-4-12 groups.

**Question 4.** Why should you parse UUIDs and use `equals` instead of comparing two input strings?

**Answer:** Two strings may differ in casing while representing the same 128 bits; `UUID.equals` compares the identifier value.

**Question 5.** Does a canonical validator need to check for version 4?

**Answer:** No. A syntax validator only checks length, hyphens, and hex; version/variant are separate policy checks.

**Question 6.** Does successful parsing prove the UUID was generated cryptographically randomly?

**Answer:** No. Parsing only converts formats; it does not verify the generation algorithm or origin.

**Question 7.** Should input be trimmed before parsing in every API?

**Answer:** Not by default. Only trim if the API contract permits whitespace; if strict canonical form is required, reject it.

## Key takeaways

`UUID.fromString(String)` parses a UUID string representation into a UUID object; `UUID.toString()` returns the standard text form in 8-4-4-4-12 groups with 32 hex digits and 4 hyphens. Round-trip parse and format must preserve the UUID value; use `equals` to compare objects instead of comparing strings with different casing. For external input requiring strictly canonical form, check 36 characters, hyphen positions, and ASCII hex before parsing. Valid syntax does not imply a specific version/variant or a trustworthy origin.

### References

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html): `fromString`, `toString`, version, variant, equals, and randomUUID.
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562): current UUID format and bit fields.
