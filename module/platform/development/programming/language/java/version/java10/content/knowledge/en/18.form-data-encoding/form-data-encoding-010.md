# Testing Vietnamese Characters, Separators, and Empty Data When Encoding Forms

**Topic:** Form data encoding — Java 10 and later.

When sending data with Vietnamese diacritics, characters like `+`, `&`, `=`, `?`, `#`, `/`, `%`, or fields with empty values, incorrect encoding can cause the server to misread a **value as multiple parameters**, lose diacritics, turn plus signs into spaces, or fail to distinguish an **empty field** from an **entirely absent field**. This lesson provides runnable Java test cases following the exact `application/x-www-form-urlencoded` format.

Since **Java 10**, you can use `java.net.URLEncoder.encode(String, Charset)` and `java.net.URLDecoder.decode(String, Charset)`. Specify `StandardCharsets.UTF_8` for consistent results compatible with most modern protocols. These overloads **remain current APIs**, not deprecated features. The five complete Java programs below were compiled with `javac --release 10` and run to verify stdout.

## 1. Form encoding differs from encoding a complete URL

`URLEncoder` produces **a single form key or value component** according to `application/x-www-form-urlencoded` rules. It is **not** a general-purpose method for encoding an entire URL path, an entire query string, or a full URL.

For example, if you want to send the data pair:

~~~text
Field name: name
Value:      Hà Nội & Đà Nẵng
~~~

then you need to encode the **value** in UTF-8, keeping `=` to join key–value and `&` to join **fields** at the form-building layer:

~~~java
String value = URLEncoder.encode("Hà Nội & Đà Nẵng", StandardCharsets.UTF_8);
String body = "name=" + value;
~~~

This is a **code snippet placed inside a method**, with imports for `URLEncoder` and `StandardCharsets`. The `&` **inside the data** must be encoded as `%26`, not kept raw like a separator between two fields.

Three layers must be distinguished:

| Layer | Example | Responsibility |
| --- | --- | --- |
| Application data | `"a&b"`, `"Hà Nội"` | Holds original content in proper Unicode |
| Encoded component | `"a%26b"`, `"H%C3%A0+N%E1%BB%99i"` | `URLEncoder.encode(value, UTF_8)` |
| Form body | `"name=H%C3%A0+N%E1%BB%99i&tag=a%26b"` | Joins **individually encoded** pairs with `=` and `&` |

For a form-encoded HTTP POST, the body is typically sent with `Content-Type: application/x-www-form-urlencoded; charset=UTF-8`, and after building the String body it can be converted to bytes via `body.getBytes(StandardCharsets.UTF_8)`. Depending on the framework, the HTTP client layer may auto-encode parameters; **do not encode again** if the client already does so.

## 2. Core rules of `URLEncoder.encode(..., UTF_8)`

Rules from current Java Javadoc:

- Unaccented Latin letters `a–z`, `A–Z`, and digits `0–9` are preserved.
- Four characters `.`, `-`, `*`, `_` are preserved.
- **Space U+0020** becomes a plus sign `+`.
- Other characters must be converted to bytes using the selected charset (here UTF-8), then each byte is represented as `%HH` with two hexadecimal digits.
- A `+` sign that is **original data** must become `%2B` so it is not misread as a space.
- `&` becomes `%26`, `=` becomes `%3D`, `?` becomes `%3F`, `#` becomes `%23`, `/` becomes `%2F`, `%` becomes `%25`.
- **Empty string `""` encodes to an empty string**, not `null`, `+`, or `%00`.
- `~` is often kept unchanged in some other URL percent-encoding schemes, yet **Java's `URLEncoder` converts `~` to `%7E`**. Do not use a URI path's safe character set to guess form-encoding results.

Symmetric decoding rule of `URLDecoder`: `+` becomes a space and `%HH` is read as a byte; multi-part bytes of the same escape sequence are decoded using the provided `Charset`.

### Table of important test vectors

| Original data | Result of `URLEncoder.encode(input, UTF_8)` | Test objective |
| --- | --- | --- |
| `Tiếng Việt` | `Ti%E1%BA%BFng+Vi%E1%BB%87t` | Vietnamese diacritics, UTF-8 Unicode, space |
| `Hà Nội` | `H%C3%A0+N%E1%BB%99i` | Grave/dot-below accents, space |
| `A🚀B` | `A%F0%9F%9A%80B` | Non-BMP Unicode: 4 UTF-8 bytes |
| `a b` | `a+b` | Space → `+` |
| `a+b` | `a%2Bb` | Literal plus → `%2B` |
| `a+b&c=d?e#f/g%h` | `a%2Bb%26c%3Dd%3Fe%23f%2Fg%25h` | Data with multiple separator characters |
| `AZaz09-._*` | `AZaz09-._*` | Preserved character set |
| `~` | `%7E` | Differs from some URI encoding mechanisms |
| Empty string `""` | Empty string `""` | Does not generate a sentinel |
| `?` | `%3F` | Query opener when inside data |
| `#` | `%23` | Fragment separator when inside data |

The values in the table are **golden test vectors**: exact output must match strictly, rather than merely checking that a program can decode back to the initial data.

## 3. Runnable program 1 — Vietnamese diacritics and non-BMP Unicode

Save the full file **`VietnameseFormEncodingDemo.java`**:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class VietnameseFormEncodingDemo {
    public static void main(String[] args) {
        String vietnamese = "Ti\u1EBFng Vi\u1EC7t";
        String encoded = URLEncoder.encode(vietnamese, StandardCharsets.UTF_8);

        System.out.println("encoded=" + encoded);
        System.out.println("matches=" +
                encoded.equals("Ti%E1%BA%BFng+Vi%E1%BB%87t"));
        System.out.println("roundtrip=" +
                vietnamese.equals(
                        URLDecoder.decode(encoded, StandardCharsets.UTF_8)));

        String phrase = "H\u00E0 N\u1ED9i";
        String encodedPhrase = URLEncoder.encode(phrase, StandardCharsets.UTF_8);
        System.out.println("city=" + encodedPhrase);
        System.out.println("city-roundtrip=" +
                phrase.equals(
                        URLDecoder.decode(encodedPhrase, StandardCharsets.UTF_8)));

        String emoji = "A\uD83D\uDE80B";
        String encodedEmoji = URLEncoder.encode(emoji, StandardCharsets.UTF_8);
        System.out.println("emoji=" + encodedEmoji);
        System.out.println("emoji-roundtrip=" +
                emoji.equals(
                        URLDecoder.decode(encodedEmoji, StandardCharsets.UTF_8)));
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 VietnameseFormEncodingDemo.java
java VietnameseFormEncodingDemo
~~~

**Exact stdout:**

~~~text
encoded=Ti%E1%BA%BFng+Vi%E1%BB%87t
matches=true
roundtrip=true
city=H%C3%A0+N%E1%BB%99i
city-roundtrip=true
emoji=A%F0%9F%9A%80B
emoji-roundtrip=true
~~~

Explanation:

1. Java source uses Unicode escapes for accented letters and emoji so compilation does not depend on how the terminal displays Vietnamese. Runtime values are `"Tiếng Việt"`, `"Hà Nội"`, and `"A🚀B"`.
2. Letter `ế` of `"Tiếng"` converts to UTF-8 `E1 BA BF`, so it is encoded as `%E1%BA%BF`; `ệ` in `"Việt"` becomes `%E1%BB%87`. The space between the two words becomes `+`.
3. `à` becomes `%C3%A0`; `ộ` becomes `%E1%BB%99`.
4. Emoji `🚀` has code point U+1F680, UTF-8 bytes `F0 9F 9A 80`; hence `%F0%9F%9A%80`.
5. The `roundtrip=true` comparisons confirm decoding with the **same UTF-8** recovers the original Unicode strings. Using both golden strings and roundtrips helps catch wrong charsets or wrong percent formatting.
6. Do not use `String.length()` to predict byte count: an accented letter or emoji can take multiple UTF-8 bytes.

**Limits of roundtrip:** `decode(encode(text, UTF_8), UTF_8)` holds when the input is a valid Unicode string for the encoding process in use. Java data with invalid surrogates or a charset unable to represent characters may undergo replacement per encoder policy. Therefore roundtrip is a necessary check, yet does not replace golden vector tests and data validation.

## 4. Runnable program 2 — Separators, plus signs, and empty strings

Save the file **`FormSeparatorsDemo.java`**:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormSeparatorsDemo {
    static String encode(String input) {
        return URLEncoder.encode(input, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        String input = "a+b&c=d?e#f/g%h";
        System.out.println("separators=" + encode(input));
        System.out.println("roundtrip=" +
                input.equals(URLDecoder.decode(
                        encode(input), StandardCharsets.UTF_8)));

        System.out.println("space=" + encode("a b"));
        System.out.println("literal-plus=" + encode("a+b"));
        System.out.println("safe=" + encode("AZaz09-._*"));
        System.out.println("tilde=" + encode("~"));
        System.out.println("empty=" + encode("").isEmpty());
        System.out.println("question=" + encode("?"));
        System.out.println("hash=" + encode("#"));
    }
}
~~~

Run:

~~~bash
javac --release 10 FormSeparatorsDemo.java
java FormSeparatorsDemo
~~~

**Exact stdout:**

~~~text
separators=a%2Bb%26c%3Dd%3Fe%23f%2Fg%25h
roundtrip=true
space=a+b
literal-plus=a%2Bb
safe=AZaz09-._*
tilde=%7E
empty=true
question=%3F
hash=%23
~~~

Core points:

- If the value is `"a+b"`, its form representation must be `a%2Bb`, because the decoder reads `a+b` as `"a b"`. This "lost plus sign" bug is very common in testing.
- `&` inside a value is encoded as `%26` so it does not become a field separator; `=` inside a value becomes `%3D` so it is not treated as a key–value boundary.
- `?`/`#` are crucial to URLs, yet inside a **form field** they must also be encoded if part of data content; `/` and `%` likewise.
- `encode("")` returns an empty string. This method **does not decide** whether a field is sent: that decision belongs to the form-building layer.
- The character set `AZaz09-._*` and `~` serve as a small test to accurately distinguish `URLEncoder` semantics from other URI encoders.

## 5. Building a form body: encode key and value **separately**

A form can contain multiple key–value pairs:

~~~text
tên  = Nguyễn An
tag  = a&b
tag  = (empty string)
note = a+b = 100%
empty = (empty string)
~~~

Requirements:

- The key `"tên"` also has Unicode, so the **key must be encoded**, not only the value.
- `"Nguyễn An"` has accents and a space; `"a&b"` has a separator; `"a+b = 100%"` has plus, equals, spaces, percent.
- The name `"tag"` appears **twice**, representing two entries with the same name. **Do not convert arbitrarily to `Map<String,String>`** if preserving multiple values for one field name is required.
- `tag=` and `empty=` are two pairs with **actual empty values sent**, distinct from a field absent from the body.
- `=` joins an encoded key with an encoded value; `&` only joins complete pairs. Both signs are added **after** encoding each component.

How to join a collection of form pairs:

~~~java
String body = fields.stream()
        .map(e -> URLEncoder.encode(e.getKey(), StandardCharsets.UTF_8)
                + "="
                + URLEncoder.encode(e.getValue(), StandardCharsets.UTF_8))
        .collect(Collectors.joining("&"));
~~~

This is an **illustrative snippet inside a method**; `fields` is a `List<Map.Entry<String,String>>` in the desired order containing no null keys/values. It keeps duplicate-name pairs because a list allows repeated elements.

**Do not write:**

~~~java
String wrong = URLEncoder.encode(
        "name=An&tag=a+b", StandardCharsets.UTF_8);
~~~

If the goal is a body with two key/value pairs, the statement above is **wrong** because it encodes both `=` and `&` separators into `%3D`/`%26`. The right way is to encode each key/value and manually join `name=An&tag=a%2Bb`.

## 6. Runnable program 3 — Vietnamese text, repeated field names, and empty values

Save the file **`FormFieldsDemo.java`**:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.AbstractMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class FormFieldsDemo {
    static String encode(String s) {
        return URLEncoder.encode(s, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        List<Map.Entry<String, String>> fields = List.of(
                Map.entry("t\u00EAn", "Nguy\u1EC5n An"),
                Map.entry("tag", "a&b"),
                Map.entry("tag", ""),
                Map.entry("note", "a+b = 100%"),
                Map.entry("empty", "")
        );

        String body = fields.stream()
                .map(e -> encode(e.getKey()) + "=" + encode(e.getValue()))
                .collect(Collectors.joining("&"));

        System.out.println("body=" + body);
        System.out.println("bytes=" +
                body.getBytes(StandardCharsets.UTF_8).length);

        String[] parts = body.split("&", -1);
        boolean matches = parts.length == fields.size();
        int empty = 0;
        int tags = 0;

        for (int i = 0; i < parts.length; i++) {
            int separator = parts[i].indexOf('=');
            if (separator < 0) {
                matches = false;
                continue;
            }
            String key = URLDecoder.decode(
                    parts[i].substring(0, separator), StandardCharsets.UTF_8);
            String value = URLDecoder.decode(
                    parts[i].substring(separator + 1), StandardCharsets.UTF_8);

            matches &= key.equals(fields.get(i).getKey())
                    && value.equals(fields.get(i).getValue());
            if (value.isEmpty()) {
                empty++;
            }
            if (key.equals("tag")) {
                tags++;
            }
        }

        System.out.println("roundtrip-all=" + matches);
        System.out.println("tag-fields=" + tags);
        System.out.println("empty-values=" + empty);
        System.out.println("empty-present=" + body.contains("&empty="));
    }
}
~~~

Run:

~~~bash
javac --release 10 FormFieldsDemo.java
java FormFieldsDemo
~~~

**Exact stdout:**

~~~text
body=t%C3%AAn=Nguy%E1%BB%85n+An&tag=a%26b&tag=&note=a%2Bb+%3D+100%25&empty=
bytes=70
roundtrip-all=true
tag-fields=2
empty-values=2
empty-present=true
~~~

The program uses `List.of(Map.entry(...), ...)` available since Java 9, so it compiles/runs with `--release 10`. These entries do not accept null keys/values; **the empty string `""` is completely valid**.

Why `bytes=70`? The entire body after form-encoding contains only printable ASCII characters, so `getBytes(UTF_8).length` equals the number of ASCII characters in the body itself. This is the byte count of the **encoded body**, not the byte count of the unencoded raw strings.

### Meaning of the checks

- `roundtrip-all=true`: decoding **each pair split at proper boundaries** restores Vietnamese text, `&` inside values, literal `+` signs, and empty values.
- `tag-fields=2`: duplicate names are preserved, without dropping the second field.
- `empty-values=2`: `tag=` and `empty=` are both actual empty values.
- `empty-present=true`: the body contains the `empty=` pair, distinct from omitting that field completely.
- Do not rely on a regular `Map` to test repeated field counts, because a Map holds only one mapping per key.
- In the example, pair order is preserved because `fields` is a `List` streamed sequentially. If using a map that does not guarantee iteration order, do not write tests expecting a specific body order without actively controlling it.

## 7. Empty, absent field, whitespace-only, and `"null"` value

Do not conflate the following states:

| Business state | Representation example | Meaning to test |
| --- | --- | --- |
| **Absent field** | Body has no `note` pair at all | Caller did not send that parameter |
| **Field with empty value** | `note=` | Sent parameter `note` with an empty string |
| **Field with key only, no `=`** | `note` | Some parsers treat as empty value, but do not assume uniform behavior across all servers |
| **Value with one space** | `note=+` | After `URLDecoder`, value is `" "`, **not** `""` |
| **Value is literal plus** | `note=%2B` | After decoding, value is `"+"` |
| **Value is literal string `null`** | `note=null` | After decoding, value is string `"null"`, **not Java `null`** |
| **Value is NUL char U+0000** | `note=%00` | Is a control character inside the decoded string, **not synonymous with Java null** |
| **Empty key** | `=value` | Field with an empty name, depending on whether the server contract accepts it |
| **Completely empty body** | `""` | No key/value pairs represented |

`URLEncoder.encode("")` does not add `=` automatically. The **body-assembling layer** is responsible for writing `key=` if representing an empty field. Whether "empty value differs from absent parameter" belongs to the target API, not to be inferred from a string-encoding method.

If a field's input is `null` in Java, define an explicit policy: **omit field**, **convert to empty string**, or **reject data**. `URLEncoder.encode((String) null, UTF_8)` throws `NullPointerException`; it does not treat null as empty by default.

### Why can `String.split` also easily lose information?

In a simple parser used for **testing** a body:

~~~java
String[] pairs = body.split("&", -1);
~~~

Use `-1` to keep trailing empty elements if the body structure contains them. When splitting a single `key=value` pair, take only the **first `=` position**; properly encoded values will not contain literal `=`, yet taking the first position remains a clear parser habit.

For real HTTP applications, prefer a proven framework form parser and adhere to size limits, duplicate key policies, charsets, and error rules. Manual parser examples in this lesson only serve to **demonstrate encoding/decoding of deterministic test cases**.

## 8. Decode **after splitting pairs**, not the whole body first

An important mistake: decoding the whole body first and then splitting on `&`. When doing that, `%26` inside a value turns into `&` and **is mistaken for a field separator**.

Example form body:

~~~text
note=a%26b%3Dc&space=a+b&plus=a%2Bb&empty=
~~~

Right way: first split on raw `&` signs of the form, then for each pair, locate the raw `=` sign and decode **key and value separately**.

~~~text
note  -> a&b=c
space -> a b
plus  -> a+b
empty -> "" (empty string)
~~~

If you decode the whole body first, you end up with a string like `note=a&b=c&...`, unable to distinguish data `&` from separator `&`.

**Strictly avoid decoding twice by default.** For example, a value containing the literal string `"%26"` encodes to `%2526`. Decoding **once** yields `"%26"`, preserving the original data; decoding a second time yields `"&"` and alters the meaning. If a system has multiple encode/decode layers, clearly designate which layer owns the single decoding step to prevent bugs and discrepancies across proxies, gateways, and servers.

### Runnable program 4 — Distinguishing plus characters and separators

Save **`ComponentDecodingDemo.java`**:

~~~java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class ComponentDecodingDemo {
    public static void main(String[] args) {
        String body = "note=a%26b%3Dc&space=a+b&plus=a%2Bb&empty=";

        String[] parts = body.split("&", -1);
        for (String part : parts) {
            int equal = part.indexOf('=');
            String key = URLDecoder.decode(
                    part.substring(0, equal), StandardCharsets.UTF_8);
            String value = URLDecoder.decode(
                    part.substring(equal + 1), StandardCharsets.UTF_8);
            System.out.println(key + "=[" + value + "]");
        }

        String wronglyDecoded =
                URLDecoder.decode(body, StandardCharsets.UTF_8);
        System.out.println("whole-decode-before-split=" + wronglyDecoded);

        System.out.println("raw-plus=" +
                URLDecoder.decode("a+b", StandardCharsets.UTF_8));
        System.out.println("escaped-plus=" +
                URLDecoder.decode("a%2Bb", StandardCharsets.UTF_8));

        try {
            URLDecoder.decode("bad%GG", StandardCharsets.UTF_8);
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid-percent=" +
                    expected.getClass().getSimpleName());
        }

        System.out.println("empty-decode=" +
                URLDecoder.decode("", StandardCharsets.UTF_8).isEmpty());
    }
}
~~~

Commands:

~~~bash
javac --release 10 ComponentDecodingDemo.java
java ComponentDecodingDemo
~~~

**Exact stdout:**

~~~text
note=[a&b=c]
space=[a b]
plus=[a+b]
empty=[]
whole-decode-before-split=note=a&b=c&space=a b&plus=a+b&empty=
raw-plus=a b
escaped-plus=a+b
invalid-percent=IllegalArgumentException
empty-decode=true
~~~

Meaning:

- `note=[a&b=c]` confirms `&` and `=` belonging to the value are restored accurately when decoding components after splitting.
- `space=[a b]` and `plus=[a+b]` show `+` represents a space, while `%2B` represents a literal plus sign.
- `empty=[]` shows an `empty=` pair still exists with an empty value.
- `whole-decode-before-split` proves why decoding the whole body at the wrong time breaks parser boundaries.
- `URLDecoder.decode("bad%GG", UTF_8)` in the example throws `IllegalArgumentException` due to invalid escape syntax; syntactically valid `%HH` data producing invalid UTF-8 bytes is a separate issue where the decoder may substitute characters per Charset policy.

`URLDecoder` serves **form-encoding**; do not use it arbitrarily to "decode an entire URL" because `+` in other URI components does not necessarily share space semantics.

## 9. Unicode can look identical yet have different bytes

An advanced test case with Vietnamese and accented languages is **Unicode normalization**. For example, the letter `é` can be represented in two ways:

- **Precomposed form:** `é` = U+00E9.
- **Decomposed form:** `e` = U+0065 and combining acute accent U+0301.

Readers may view both strings as identical, yet the code points differ. `URLEncoder.encode(text, UTF_8)` **encodes the content supplied**, rather than automatically normalizing both into a single Unicode form:

~~~text
café      -> caf%C3%A9
cafe + ◌́ -> cafe%CC%81
~~~

Therefore, if the system requires search, deduplication, signing, or identifier comparison based on one normalization form, **choose the policy at the data layer**, such as `Normalizer.Form.NFC`, and then encode the normalized value. Do not arbitrarily normalize all data before sending if the protocol requires preserving exact original bytes/strings.

### Runnable program 5 — Null and Unicode normalization

Save **`FormValidationDemo.java`**:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class FormValidationDemo {
    static void check(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=accepted");
        } catch (RuntimeException expected) {
            System.out.println(name + "=" +
                    expected.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        check("null-text", () ->
                URLEncoder.encode((String) null, StandardCharsets.UTF_8));
        check("null-charset", () ->
                URLEncoder.encode("text", (Charset) null));
        check("decode-null-text", () ->
                URLDecoder.decode((String) null, StandardCharsets.UTF_8));
        check("decode-null-charset", () ->
                URLDecoder.decode("text", (Charset) null));

        String composed = "caf\u00E9";
        String decomposed = "cafe\u0301";
        String a = URLEncoder.encode(composed, StandardCharsets.UTF_8);
        String b = URLEncoder.encode(decomposed, StandardCharsets.UTF_8);

        System.out.println("composed=" + a);
        System.out.println("decomposed=" + b);
        System.out.println("same-encoding=" + a.equals(b));

        String normalized =
                Normalizer.normalize(decomposed, Normalizer.Form.NFC);
        System.out.println("normalized-equal=" +
                composed.equals(normalized));
        System.out.println("normalized-encoding-equal=" +
                a.equals(URLEncoder.encode(
                        normalized, StandardCharsets.UTF_8)));
    }
}
~~~

Run:

~~~bash
javac --release 10 FormValidationDemo.java
java FormValidationDemo
~~~

Stdout:

~~~text
null-text=NullPointerException
null-charset=NullPointerException
decode-null-text=NullPointerException
decode-null-charset=NullPointerException
composed=caf%C3%A9
decomposed=cafe%CC%81
same-encoding=false
normalized-equal=true
normalized-encoding-equal=true
~~~

The program confirms:

1. The `Charset`-accepting versions of `URLEncoder.encode` and `URLDecoder.decode` do not accept a null input `String` or null `Charset`; they throw `NullPointerException`. This error is **completely different** from a valid empty string `""`.
2. Two ways of writing `café` with different code points are encoded into two different percent strings.
3. `Normalizer.normalize(..., NFC)` intentionally normalizes data; afterward the two strings in the example become equal and yield identical form-encoding output.
4. Normalization must be decided per business contract. `URLEncoder` does not automatically normalize Unicode data to "fix" inconsistent input.

If the input contains **invalid UTF-16 surrogates** or characters unrepresentable in the specified charset, the encoder may use replacement characters/bytes. When strict data preservation is required, apply input validation and appropriate encoding policies; do not infer that an `encode/decode` cycle will recover any arbitrary Java string.

## 10. Which test cases should you choose for real forms?

### Group A — Internationalization and Vietnamese

Test at least these cases:

- Accented letters in **keys** and **values**: `tên`, `Nguyễn An`, `Tiếng Việt`, `Hà Nội`.
- Different diacritic combinations: `à`, `ế`, `ộ`, `ễ`, `ư`, `đ`; ensure code points and UTF-8 are accurate.
- Non-BMP characters such as emoji `🚀` when the domain allows them; ensure multi-byte sequences are not truncated or randomly replaced.
- Precomposed and combining Unicode forms if the system requires normalization. Normalize only when specified by the contract.
- ASCII-only strings as a baseline, to separate Unicode bugs from delimiter bugs.

**Do not test only `"hello"`**: ASCII usually fails to uncover wrong charsets or wrong codepoints.

### Group B — Separators and strings with special characters

- Spaces between words: `"a b"` → `a+b`.
- Literal plus signs: `"a+b"` → `a%2Bb`.
- `&` and `=` appearing inside values: must preserve data after proper decoding.
- `?`, `#`, `/`, `%`: encode when acting as form data; do not use URI path rules to skip them.
- `~` and `*` characters to recognize the exact `URLEncoder` rule set.
- Strings already containing `"%20"` or `"%26"` as **literal text**: encode `%` as `%25` and decode **exactly once**.

### Group C — Empty and missing data

- Value is `""`: `encode("")` returns `""`.
- A field with an empty value is included in the body as `key=`; do not omit silently.
- Field **not present**: differs from a field with an empty value; the server may apply different defaults.
- Value with only one space: form-encoded `+`, decodes to `" "`, distinct from `""`.
- Value is `"+"`: form-encoded `%2B`, decodes to `"+"`.
- Two fields with the same key, one having data and one empty: preserve both if the API needs repeated parameters.
- `null` in the application: handle explicitly as omit/empty/error; do not pass straight to `URLEncoder.encode`.

### Group D — Errors and end-to-end consistency

- Test invalid percent escapes, such as `%GG` or trailing `%`; `URLDecoder` may throw `IllegalArgumentException`.
- Verify the system **does not decode the whole body before splitting**.
- Verify **no double-encoding or double-decoding** between the application layer and HTTP client/server frameworks.
- Verify Content-Type/charset on the receiving side is UTF-8 compatible.
- Verify server/framework limits on form size, field count, and duplicate key policies.
- Verify every layer shares the same definition of "empty vs missing", not just the encoder.
- Do not infer that encoding suffices for application security: the server must still validate data, limit inputs, and escape output per context when rendering.

### Test pattern using golden vectors and roundtrip

If using JUnit in a project, a unit test can compare the encoded result against a **fixed expected string** and add a roundtrip assertion:

~~~java
String input = "Hà Nội";
String encoded = URLEncoder.encode(input, StandardCharsets.UTF_8);

// Example inside a test function (depends on JUnit/framework):
assertEquals("H%C3%A0+N%E1%BB%99i", encoded);
assertEquals(input, URLDecoder.decode(encoded, StandardCharsets.UTF_8));
~~~

This is an **illustrative test snippet**, not a standalone pure Java program; `assertEquals` requires importing from the test library used by the project. All complete programs in this lesson use the Java standard library and run without dependencies.

**Why are both assertion styles needed?** Roundtrip can **still pass** if both encoder and decoder follow the same externally wrong rule; golden vectors verify **format compatibility**. Conversely, golden tests on just a few strings do not cover all Unicode; roundtrip helps check value recovery.

## 11. When NOT to use `URLEncoder`?

### Do not encode an entire URL

~~~java
// WRONG when url is a complete URL:
String result = URLEncoder.encode(url, StandardCharsets.UTF_8);
~~~

This is an **illustrative code snippet inside a method**, where `url` is a hypothetical string. This approach will also encode `:`, `/`, `?`, `&`, and `=`, breaking URL structure. For URIs, use an appropriate URI/HTTP client API and encode the exact **components** per its contract.

### Do not use form-encoding in place of path encoding

Form-encoded spaces become `+`, whereas a URI path segment does not by default interpret `+` as a space. `URLEncoder` is documented specifically for `application/x-www-form-urlencoded`; do not use it indiscriminately as a substitute for path segments or filenames in URL paths.

### Do not apply to file/binary uploads

For files, images, or binary content, do not turn `byte[]` into a `String` and call `URLEncoder`. File-upload forms usually use `multipart/form-data` and dedicated upload APIs; if an API accepts base64 or another representation string, that is a separate data contract.

### Do not trust form-encoding as validation or comprehensive escaping

Component encoding distinguishes **data characters from format separators**, yet does not replace input validation. A value after decoding can still contain `<`, `>`, quotes, SQL strings, or values outside business bounds. Handle SQL via parameterized queries, render HTML with context-appropriate escaping, and apply validation per target API.

## 12. Common bugs and fixes

| Common bug | Consequence | Fix |
| --- | --- | --- |
| Using environment default encoding | Vietnamese text can produce different outputs across systems | `URLEncoder.encode(value, StandardCharsets.UTF_8)` |
| Joining body first then encoding all | Form `=`/`&` also get encoded, losing structure | Encode each key and value separately, then join |
| Keeping `+` raw inside values | Decoder reads `+` as a space | Encode literal plus signs as `%2B` |
| Not encoding `&` inside values | Parser sees an erroneous extra field | Let `URLEncoder` turn it into `%26` |
| Not encoding `=` inside values | Parser can misread key–value | Encode full value and then join raw `=` |
| Passing `null` directly to `encode` | Throws `NullPointerException` | Decide explicitly: omit, empty, or reject |
| Thinking `encode("")` produces `key=` | `encode("")` returns only an empty string | The form-assembling layer must add `key=` |
| Using `Map<String,String>` for repeated parameters | Drops earlier occurrences of the same key | Use a list of pairs or multi-value map |
| Decoding entire body before splitting `&` | `%26` in value turns into delimiter | Split raw first, decode each component |
| Decoding twice | `%2526` can become `&`, changing meaning | Designate one layer to own decoding |
| Using URI path rules to guess `~`/`+` | Results do not match form-encoding | Test against `URLEncoder` Javadoc |
| Testing only ASCII | Fails to catch wrong UTF-8/Unicode | Add Vietnamese, combining marks, emojis |
| Testing only roundtrip | Both sides wrong in the same way still roundtrip | Add fixed expected golden vectors |
| Assuming Java `null` and `""` are identical | Business bugs, NPE, or dropped fields | Test each state separately |
| Ignoring Unicode normalization when domain needs it | Two identical-looking strings have different keys/bytes | Normalize intentionally before encoding |
| Using form decoder on an intact URL | `+` can be misinterpreted; breaks URI structure | Use decoding API matching component type |

## 13. Self-check exercises

1. What does `URLEncoder.encode("a b", UTF_8)` return? How does it differ from `URLEncoder.encode("a+b", UTF_8)`?
2. Why must the value `"a&b"` encode the `&` sign? If not, what risk arises when the server splits parameters?
3. Does `URLEncoder.encode("", UTF_8)` produce `%00` or `+`?
4. How does a body with `note=` differ from a body without `note`?
5. If `body` has value `a%26b%3Dc`, should you split pairs first or decode first?
6. Two field names `tag` appear in one form: does `Map<String,String>` store both?
7. Why does Vietnamese text need UTF-8 golden tests instead of testing only ASCII?
8. What does `URLEncoder.encode("~", UTF_8)` return? How is `*` handled?
9. Why do `URLDecoder.decode("a+b", UTF_8)` and `URLDecoder.decode("a%2Bb", UTF_8)` differ?
10. When a Java string is `null`, what happens if you call the `encode(String, Charset)` overload?
11. Can two `café` strings in composed and decomposed forms produce the same percent string without normalizing?
12. Why shouldn't you call `URLEncoder.encode` on a full URL?

**Answers:**

1. `a+b` and `a%2Bb`; space differs from a literal plus sign.
2. `&` is a field pair separator at the form layer; it must become `%26` inside data so it does not create a fake field.
3. No. An empty string remains empty; the body-assembling layer decides to write `key=`.
4. `note=` is a present field with an empty value; omitting `note` is an absent field, which the server may handle differently.
5. Split raw body on `&`, locate `=` of each pair, then decode key/value separately.
6. Not guaranteed; a regular Map has only one mapping per key. Use a list of pairs or a multi-value structure.
7. ASCII can yield identical output across many encodings; Vietnamese helps catch UTF-8 and byte percent-encoding bugs.
8. `%7E`; `*` is preserved unchanged.
9. Raw `+` becomes a space; `%2B` becomes a literal plus sign.
10. `NullPointerException`; handle null according to the domain contract.
11. They can differ; to unify them, intentionally normalize using a form such as NFC.
12. Because it also encodes structural `:`, `/`, `?`, `&`, `=`; use it only for appropriate form components.

## 14. Official Java documentation applicable today

- **Oracle Javadoc — `URLEncoder` Java SE 10, noting `encode(String, Charset)` since Java 10:** https://docs.oracle.com/javase/10/docs/api/java/net/URLEncoder.html
- **Oracle Javadoc — `URLDecoder` Java SE 10, noting `decode(String, Charset)` since Java 10:** https://docs.oracle.com/javase/10/docs/api/java/net/URLDecoder.html
- **Oracle Javadoc — `URLEncoder` Java SE 26, form-encoding rules, UTF-8, null, and replacement:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLEncoder.html
- **Oracle Javadoc — `URLDecoder` Java SE 26, plus sign, percent escapes, and decoding errors:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLDecoder.html
- **Oracle Javadoc — `StandardCharsets`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html
- **Oracle Javadoc — `Normalizer`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html

**Conclusion:** Test form encoding with **Vietnamese golden vectors**, **properly encoded separators**, and **empty fields still present**. With Java 10+, choose `URLEncoder.encode(value, StandardCharsets.UTF_8)` and `URLDecoder.decode(value, StandardCharsets.UTF_8)` for **each form component**. When assembling a body, use `=` and `&` only as delimiters after encoding keys/values separately. Clearly distinguish `null`, empty strings, whitespace-only values, and absent fields; do not guess charsets, do not double-decode, and do not use the form encoder to encode an entire URL.
