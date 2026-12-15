# JSON, XML, HTML, and the Boundary Between Strings and Parsers in Java 15+

> **Context:** This lesson belongs to the **Text Processing Applications** module for Java 15. Text blocks make writing multi-line JSON, XML, and HTML cleaner; however, they still produce only a `String` value. When a program needs to understand structure, validate syntax, extract data, or generate compliant output, it must use a **format-specific parser/serializer**. The knowledge and APIs in this lesson still apply to modern Java.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the boundary between **Java syntax**, a **`String` value**, and **JSON/XML/HTML syntax**.
2. Explain why a text block **is not a parser**, nor does it guarantee that the text inside is valid.
3. Use appropriate JSON, XML, and HTML parsers to turn text into an accessible data structure.
4. Use a serializer or DOM API to build documents from dynamic data instead of arbitrary string concatenation.
5. Distinguish Java-level escapes, JSON escapes, XML entities, and HTML entities.
6. Recognize pitfalls involving XML external entities (XXE), untrusted HTML (XSS), type/range validation, and parse error handling.

## 1. Three Layers You Must Distinguish

Picture the processing pipeline:

~~~text
Java source code (literal / text block)
          |
          v
Java compiler: processes syntax, indentation, escapes
          |
          v
java.lang.String value
          |
          |  Pass to appropriate parser
          v
JSON tree / XML DOM / HTML DOM
          |
          |  Access nodes, validate data, run business logic
          v
Java values / domain model structures
          |
          |  Serializer / DOM writer / template engine
          v
Output JSON / XML / HTML
~~~

**Layer 1 — Java:** The compiler only requires the literal to have valid Java syntax. The `"""` delimiter is multi-line notation for a `String`, standardized in Java 15. The Java compiler handles newlines, indentation, and text block escape sequences.

**Layer 2 — String:** After compilation, Java holds a **sequence of characters**: `{`, `"`, `<`, `&`, spaces, newlines, and so on. A `String` has no flag saying "JSON-validated" or "safe to render as HTML."

**Layer 3 — Data Format:** A JSON parser checks tokens and builds objects/arrays/scalars; an XML parser checks the XML document and builds a tree/nodes or emits events; an HTML parser applies HTML parsing rules and often recovers from non-standard syntax. Each parser has its own rules and cannot be substituted for another.

### Mini Example: Java Accepts Invalid JSON Text

**File `StringIsNotParser.java` (standalone, Java 17+):**

~~~java
public class StringIsNotParser {
    public static void main(String[] args) {
        String looksLikeJson = """
            {"name": "Lan",}
            """;

        System.out.println(looksLikeJson.contains("Lan"));
        System.out.println(looksLikeJson instanceof String);
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 StringIsNotParser.java
java StringIsNotParser
~~~

Output:

~~~text
true
true
~~~

This is valid Java, yet the text `{"name": "Lan",}` has a **trailing comma**, which is not allowed in standard JSON. The two `true` lines only show that it is a `String` and contains the word `Lan`; they **do not prove JSON validity**. Only a parser throwing an error detects malformed JSON syntax.

## 2. Text Blocks Are Convenient for Multi-Line Data, Not a Replacement for Parsers

Consider three string constants:

~~~java
String json = """
    {
      "name": "Lan",
      "active": true
    }
    """;

String xml = """
    <person id="7">
      <name>Lan &amp; Minh</name>
    </person>
    """;

String html = """
    <section>
      <h2>Thông báo</h2>
      <p>Xin chào <strong>Lan</strong></p>
    </section>
    """;
~~~

This is an **illustrative snippet placed inside a Java method**, not a standalone file. All variables have type `String`. Curly braces, XML/HTML tags, JSON keys, and the `&amp;` entity are treated merely as **characters** at the String layer. Only when passed to the corresponding parser can the program identify the `name` node, the `id` attribute, or the `h2` element.

### Key Text Block Rules

- The opening `"""` must be followed by a line terminator in source code; the line terminator immediately following the opening delimiter does not become the first character of the value.
- The compiler normalizes text block line terminators to LF, removes **incidental indentation**, and strips extra trailing whitespace.
- A closing `"""` on its own line generally produces a **trailing LF** in the value; placing the closing delimiter directly at the end of the final content can omit the trailing LF.
- Escapes such as `\n`, `\t`, `\s`, and `\\` are processed by **Java** after whitespace stripping.
- After these steps, the result is an ordinary `String`; JSON/XML/HTML parsers receive this exact string and do not see how the source code was originally formatted.

If whitespace is significant (HTML `<pre>` content, XML mixed content, JSON string values), verify **the post-processed Java value** with tests. Text blocks do not automatically guarantee that internal indentation or newlines match your expectations.

## 3. Two Escape Layers: Java and the Target Format

**Do not confuse Java escapes with JSON/XML/HTML escapes.** A single character may need to pass through multiple layers before becoming the final data.

| Desired Data | Java Layer | Document Layer |
| --- | --- | --- |
| Newline inside a JSON string value | Java must produce a backslash + `n` in the JSON text | The JSON parser reads `\n` and returns a newline in the value |
| A `"` character in a JSON value | A Java `String` can contain a plain double quote | The JSON serializer must escape it when placing it inside a JSON string |
| An `&` character in XML content | Java stores `&` as an ordinary character | The XML serializer outputs `&amp;` in a text node |
| A `<` character in an XML text node | Java stores `<` normally | The XML serializer outputs `&lt;` |
| User text containing `<` in HTML | Java stores the exact input value | The template engine/output encoder must escape according to the **HTML context** |

### Example: Producing JSON That Contains the `\n` Escape

**File `JsonEscapeLayers.java` (standalone, Java 17+):**

~~~java
public class JsonEscapeLayers {
    public static void main(String[] args) {
        String json = """
            {"message": "A\\nB"}
            """;

        System.out.println(json.contains("\\n"));
        System.out.println(json.contains("A\nB"));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 JsonEscapeLayers.java
java JsonEscapeLayers
~~~

Output:

~~~text
true
false
~~~

Explanation: Writing `\\n` in text block source causes Java to produce **two characters**, `\` and `n`, in the JSON text. That is the `\n` escape that a JSON parser can recognize. If you write Java's `\n` inside a JSON string literal, Java turns it into an actual newline **directly inside the JSON quotes**, which usually makes the JSON invalid.

**Rule for dynamic data:** Do not hand-assemble JSON via `"\"message\":\"" + input + "\""` or `formatted(input)`. Quotes, newlines, backslashes, and control characters in `input` can break the format; use a **JSON serializer** to encode the data.

## 4. JSON: Parse into Typed Data, Serialize from Java Data

JSON has structural types **object**, **array**, and values **string**, **number**, **boolean**, **null**. Standard JSON requires:
- Object property names are double-quoted strings.
- Double quotes inside strings must be escaped.
- Comments like `//` or `/* ... */` are not allowed.
- Trailing commas in arrays/objects are not allowed.
- Numbers, booleans, and null have distinct syntax; `"true"` is a string, `true` is a boolean.

The JDK does not provide a built-in general-purpose JSON tree parser in `java.base`. In modern Java applications, you can use a dedicated library such as **Jackson** to parse and serialize JSON. The example below uses **Jackson 3.2.4** (Java 17+), on the active development branch, with package `tools.jackson.*`. Do not mix Jackson 2 imports (`com.fasterxml.jackson.*`) into Jackson 3 examples.

### 4.1. Adding Libraries for the JSON and HTML Examples

For a **simple Gradle Java application**, create `build.gradle` as follows:

~~~groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'tools.jackson.core:jackson-databind:3.2.4'
    implementation 'org.jsoup:jsoup:1.24.1'
}

application {
    mainClass = 'JsonBoundaryDemo'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Place the Java code in `src/main/java/JsonBoundaryDemo.java`. If the project has a Gradle Wrapper, run `./gradlew run` on macOS/Linux or `gradlew.bat run` on Windows; if Gradle is installed globally, use `gradle run`. For the HTML example below, change `mainClass` to `HtmlBoundaryDemo` and run similarly. The two dependencies are specified concretely so the example compiles in a project with Maven Central access.

If an existing application uses another Jackson/jsoup version, follow the project's BOM/dependency management; keep **packages and APIs** consistent with the major version in use.

### 4.2. Complete JSON Example: Parse + Serialize

**File `src/main/java/JsonBoundaryDemo.java`:**

~~~java
import java.util.Map;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

public class JsonBoundaryDemo {
    public static void main(String[] args) {
        JsonMapper mapper = JsonMapper.builder().build();

        String json = """
            {
              "name": "Lan",
              "active": true
            }
            """;

        JsonNode root = mapper.readTree(json);
        System.out.println(root.path("name").asString());
        System.out.println(root.path("active").booleanValue());

        String userInput = "A \"VIP\"\nB";
        String encoded = mapper.writeValueAsString(
            Map.of("message", userInput)
        );

        JsonNode roundTrip = mapper.readTree(encoded);
        System.out.println(
            roundTrip.path("message").asString().equals(userInput)
        );
        System.out.println(encoded.contains("\\n"));
    }
}
~~~

Run via Gradle per Section 4.1. Output:

~~~text
Lan
true
true
true
~~~

`readTree()` turns text into a **`JsonNode` tree**; `path("name").asString()` reads the value. `writeValueAsString()` takes Java data and produces **valid JSON text**, automatically escaping quotes and newlines in `userInput`. Re-parsing and comparing with `equals()` proves the original value is preserved.

**Do not use `asString()`/`asInt()` as your sole schema validation:** such accessors may perform type coercion. If a contract requires mandatory fields, exact types, and value ranges, verify field presence and node types (or deserialize into a validated type/record). Syntactically valid JSON can still violate business requirements.

**Do not use regex/`substring()` for general JSON parsing:** `{`, `,`, or `"` characters can appear inside escaped strings, data can be nested multiple levels deep, and field order is not guaranteed. Choose a parser that understands tokens and structure.

## 5. XML: Structured Parsing and Locking Down External Resource Access

XML has concepts of **element**, **attribute**, **text node**, **namespace**, and **entity reference**. For example, `&amp;` in XML source represents the `&` character in text content after parsing. An XML parser is strict about *well-formed* documents: opening/closing tags must match, attributes must be quoted, and special characters in text must be properly escaped.

Java provides **JAXP** in the `java.xml` module. Still-supported options include:
- **DOM (`DocumentBuilderFactory`):** Builds a `Document` tree for accessing/modifying nodes; suited for moderate-sized data.
- **SAX:** Event-driven parser, convenient when streaming large documents.
- **StAX (`XMLInputFactory`):** Event/pull parser, giving control over parsing flow on demand.
- **Transformer/DOM API:** Creates or outputs XML from a structure, avoiding arbitrary concatenation of `<` and `&` into text.

### 5.1. Why Must an XML Parser Be Configured Safely?

With **untrusted** XML, DTDs and external entities can cause the parser to attempt reading local files, accessing network resources, or exhausting resources. This is the **XML External Entity (XXE)** risk. If the application does not need DTDs, **disallow DOCTYPE** and block external resource access.

- Enable `XMLConstants.FEATURE_SECURE_PROCESSING` to activate JAXP protective limits.
- Disallow `DOCTYPE` with the appropriate feature for the parser in use.
- Set `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` to empty strings to forbid external protocols.
- Do not enable XInclude unless there is a controlled need.
- If a parser/provider does not support a required security setting, **abort processing** rather than ignoring the error and continuing to parse.

### 5.2. Complete XML Example: Safe DOM Parser

**File `XmlBoundaryDemo.java` — requires only JDK 17+, no third-party libraries:**

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public class XmlBoundaryDemo {
    public static void main(String[] args) throws Exception {
        String xml = """
            <order id="7">
              <customer>Lan &amp; Minh</customer>
              <amount currency="USD">15</amount>
            </order>
            """;

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setXIncludeAware(false);

        Document doc = factory.newDocumentBuilder().parse(
                new InputSource(new StringReader(xml))
        );

        System.out.println(doc.getDocumentElement().getTagName());
        System.out.println(doc.getDocumentElement().getAttribute("id"));
        System.out.println(
                doc.getElementsByTagName("customer")
                   .item(0).getTextContent()
        );
        System.out.println(
                doc.getElementsByTagName("amount")
                   .item(0).getTextContent()
        );
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 XmlBoundaryDemo.java
java XmlBoundaryDemo
~~~

Output:

~~~text
order
7
Lan & Minh
15
~~~

`"Lan &amp; Minh"` is inside the **raw XML String**. After passing through the DOM parser, `getTextContent()` returns `"Lan & Minh"`. Parsing also separates `id="7"` from the text content and locates the `customer` element.

The snippet uses the **JDK's default JAXP implementation** via `newDefaultInstance()` so security settings behave more deterministically. When using another XML provider, you must still verify support and enforce protective settings. In real applications, limit input size, node count/depth, and handle exceptions per policy; blocking XXE alone **does not replace** resource limits.

**Creating dynamic XML:** Create a `Document`/`Element`, use `setTextContent(input)` for text nodes or `setAttribute(name, value)` for attributes, and serialize via a securely configured serializer/Transformer. The serializer handles `&`, `<`, and quotes appropriately by context. Manually concatenating `"<name>" + input + "</name>"` easily produces broken XML or alters structure if `input` contains `<` or `&`.

### 5.3. XML Strings and Encoding

For documents read from **bytes**, decoding from UTF-8/UTF-16 must match the encoding declaration and transport protocol. Once a `StringReader` is passed to the parser, the content **is already Java characters**; the parser no longer decodes from a byte stream. Do not alter the encoding declaration without understanding the source data, and do not confuse `String.length()` with the number of bytes on the wire.

## 6. HTML: A Syntax-Recovering Parser, While a Sanitizer Determines Safe Content

HTML and XML **do not use the same set of parsing rules**. An HTML parser can auto-close tags, insert missing `html`/`head`/`body` elements, or repair many non-standard constructs according to HTML parsing rules. An XML parser typically fails with an error when a document is not well-formed.

In Java, **jsoup** is a popular choice for parsing HTML into a DOM:
- `Jsoup.parse(html)` turns a `String` into a `Document`.
- `doc.selectFirst("h2")` queries using a CSS selector.
- `element.text()` extracts **text**, decoding HTML entities appropriately and stripping tag markup from the text output.
- `Jsoup.clean(untrustedHtml, Safelist.basic())` filters an **HTML fragment** against an allow-list (safelist) of tags, attributes, and URL protocols.

**Very important:** `Jsoup.parse()` **only parses** HTML; it does not automatically clean malicious content. When rendering user-supplied HTML, you need **context-appropriate output encoding** or **sanitization with a suitable safelist**. Even after parsing succeeds, the content must still be treated as untrusted.

### Complete HTML Example: Parse + Sanitize

**File `src/main/java/HtmlBoundaryDemo.java` (jsoup 1.24.1):**

~~~java
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.safety.Safelist;

public class HtmlBoundaryDemo {
    public static void main(String[] args) {
        String html = """
            <section>
              <h2>Thông báo</h2>
              <p>Lan &amp; Minh</p>
            </section>
            """;

        Document doc = Jsoup.parse(html);
        System.out.println(doc.selectFirst("h2").text());
        System.out.println(doc.selectFirst("p").text());

        String untrusted =
                "<p>Chào <b>Lan</b></p><script>alert(1)</script>";
        String sanitized = Jsoup.clean(untrusted, Safelist.basic());

        System.out.println(sanitized.contains("<script"));
        System.out.println(
                Jsoup.parseBodyFragment(sanitized)
                     .selectFirst("p").text()
        );
    }
}
~~~

Change `application.mainClass` in `build.gradle` to `'HtmlBoundaryDemo'` and run `./gradlew run` or `gradlew.bat run`. Output:

~~~text
Thông báo
Lan & Minh
false
Chào Lan
~~~

`Jsoup.parse()` turns the HTML into a tree; the `&amp;` entity is read as the `&` character in text. `Jsoup.clean()` removes tags and attributes not in `Safelist.basic()`, including the `script` tag in this case.

**Scope of the sanitizer:** `Safelist.basic()` is intended for **HTML fragments**, not as a full-website validation mechanism. Only expand a safelist when needed and after reviewing tags, URL attributes, protocols, and rendering context. If the content is **plain text**, the simpler approach is usually rendering through a template engine with **HTML escaping** enabled by default, rather than allowing raw HTML.

### 6.1. Reading HTML vs. Outputting HTML to a Page

- **Reading data:** `Jsoup.parse(...)`, DOM traversal, selectors, `text()`.
- **Rendering user data as text:** escape for the HTML text-node context or use frontend APIs such as `textContent`.
- **Rendering an allowed HTML snippet:** sanitize with an appropriate safelist and insert into a location specifically designed to receive HTML.
- **Rendering inside attributes, URLs, JavaScript, or CSS:** each context has its own rules. Simply replacing `<` with `&lt;` or calling an HTML sanitizer does not automatically secure every insertion context.

## 7. Differences in Escaping and Validation

| Aspect | JSON | XML | HTML |
| --- | --- | --- | --- |
| Structure | Object, array, string, number, boolean, null | Element, attribute, text, namespace | HTML DOM with tags, attributes, text |
| Behavior on invalid syntax | Standard parsers usually throw errors | Strict parsers reject non-well-formed documents | Parsers can auto-repair/recover from many errors |
| Text `&amp;` | Just characters inside a JSON string if properly escaped | Entity in XML text; parsed as `&` | HTML entity; extracted as `&` in text |
| Dynamic data | JSON serializer | XML DOM/writer/serializer | Output encoder or sanitized HTML |
| Illustrated Java API | Jackson `JsonMapper` | JAXP `DocumentBuilderFactory` | jsoup `Jsoup.parse` |
| Common risks | Broken escaping via string concatenation; missing type/range checks | External entities/DTD, XInclude, resource exhaustion | XSS from untrusted HTML or wrong rendering context |
| Is "parse succeeded" safe enough? | **No**, still need schema validation and resource limits | **No**, still need external-access policy and data checks | **No**, parsing differs from sanitization |

**Distinguish three concepts:**

1. **Syntax validation:** Can it be parsed according to the grammar? JSON missing quotes or XML with unclosed tags will fail.
2. **Structural/schema validation:** Does it have the required fields, types, namespaces, schema, and constraints? A valid JSON object can still be missing a required field.
3. **Business/security validation:** Are values valid, within reasonable sizes, free from injected output syntax or unintended actions?

The parser handles the basic syntax/structural layer; the remaining layers must be designed and tested independently.

## 8. Choosing the Right Approach in Real Applications

### Case A — Writing Static Samples in Source Code

Use a text block to hold a **fixed JSON/XML/HTML sample controlled by the developer**. Use the corresponding parser or tests to ensure the sample is valid. This is where text blocks shine most: easy multi-line reading and content comparison.

### Case B — Inserting Dynamic Data into Structure

Use a parser/model/serializer: for JSON, build a Java object/record/Map and serialize; for XML, build nodes and output via an XML serializer; for HTML, use a template engine with default escaping or an HTML sanitizer if markup is intentionally accepted. **Do not use `String.formatted()` or string concatenation as an escaper.**

### Case C — Processing External Data

Enforce byte/character, depth, and element count limits before or during parsing; validate structure, types, and values; catch errors to return useful messages without leaking sensitive details; configure XML external-access restrictions; handle HTML according to trust level and rendering context. For large payloads, consider a streaming parser/generator rather than holding the entire tree in memory.

### Case D — Using Parsed Data to Produce New Output

Do not treat `doc.toString()` or `node.text()` as equivalent conversions for every requirement. `text()` returns **text content** and drops structure; a serializer outputs **structured markup**. They serve different purposes and may alter whitespace, entities, or formatting.

## 9. Common Mistakes

1. **"If a Java text block compiles, the JSON/XML/HTML must be valid."** False; the compiler only checks Java syntax. You must parse/validate with the format's tools.
2. **Using `contains()`, `split()`, or regex to parse general JSON/XML/HTML.** Fails with nested data, entities, or escaped characters. Use a parser.
3. **Inserting user data into JSON with `formatted()`.** Can break syntax or alter structure if quotes, backslashes, or newlines are present. Use a serializer.
4. **Confusing Java `\n` with JSON `\n`.** For raw JSON to contain literal `\n`, Java source must produce a backslash + `n`, such as via `\\n`.
5. **Assuming `&amp;` in an XML String is already `&`.** The Java String may still hold `&amp;`; the XML parser decodes entities in text.
6. **Parsing untrusted XML with arbitrary default settings.** Can expose XXE, DTD, or external-resource access. Disable unneeded capabilities and cap resources.
7. **Assuming `Jsoup.parse()` makes HTML safe to render.** Parsing and sanitization are separate tasks. Use an appropriate safelist/output encoding.
8. **Applying XML assumptions to HTML.** HTML parsers have error-recovery and structural rules of their own; general HTML cannot be assumed to be well-formed XML.
9. **Assuming valid parsing equals valid business data.** You still must check required fields, types, value ranges, and domain constraints.
10. **Ignoring trailing newlines and text block indentation.** The Java value passed to a parser may contain unexpected whitespace. Test the actual string and parser behavior.
11. **Relying on a serializer to produce byte-for-byte identical output to the source.** Parsers/serializers may alter indentation, attribute order, entity representation, or formatting style. Compare structurally/semantically when appropriate, and byte-for-byte only when the contract demands it.
12. **Arbitrarily turning external text into HTML without context-appropriate escaping.** Data strings and markup have a security boundary; let the renderer/encoder handle it.

## 10. Self-Check

**Question 1:** A text block containing `{"a": 1,}` compiles in Java. Does that mean it is valid JSON?

**Answer:** No. A text block is a `String`; standard JSON does not allow trailing commas. A JSON parser must inspect and validate the data.

**Question 2:** The input data is `A "VIP"`. What is the safe way to output the JSON field `message`?

**Answer:** Create a Java object/Map containing the raw string and call a JSON serializer (`writeValueAsString`). Do not manually assemble quotes with string concatenation.

**Question 3:** Why does raw XML contain `Lan &amp; Minh` while `getTextContent()` returns `Lan & Minh`?

**Answer:** The XML parser resolves the `&amp;` entity into the `&` character in the text node.

**Question 4:** Can you immediately render a user-entered HTML string after calling `Jsoup.parse()`?

**Answer:** Not automatically. Parsing is not sanitizing; you must assess trust level and apply output encoding or a safelist appropriate for the rendering context.

**Question 5:** When receiving XML from an external source, what should be done with DOCTYPE and external entities if the application does not use them?

**Answer:** Disallow DOCTYPE, block external DTD/schema access, enable secure processing, and abort if a required security setting cannot be applied.

## Key Takeaways

- **Text blocks are syntax for creating a `String`**; they neither parse nor guarantee valid JSON, XML, or HTML.
- **Parsers turn text into structure**; **serializers turn structure into properly formatted text**.
- **Escaping has multiple layers:** Java, JSON, XML, and HTML handle characters differently; never substitute one layer's escaping for another's.
- **Untrusted input requires extra safeguards:** XML must restrict external access; HTML must be encoded or sanitized by context; JSON requires type/limit validation.
- **When dealing with dynamic data, build a data structure and serialize it** rather than using text blocks + string concatenation to assemble syntax by hand.

## Current Reference Documentation

- [Oracle – Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html)
- [Jackson 3 migration guide](https://github.com/FasterXML/jackson/blob/main/jackson3/MIGRATING_TO_JACKSON_3.md)
- [Jackson 3.2.4 JsonNode API](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.2.4/tools.jackson.databind/tools/jackson/databind/JsonNode.html)
- [Java – JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html)
- [OWASP – XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
- [jsoup – Parse HTML](https://jsoup.org/cookbook/input/parse-document-from-string)
- [jsoup – Sanitize untrusted HTML](https://jsoup.org/cookbook/cleaning-html/safelist-sanitizer)
