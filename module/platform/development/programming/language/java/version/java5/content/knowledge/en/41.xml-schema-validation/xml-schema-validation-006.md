# ErrorHandler: Warnings, Errors, and Fatal Errors

## 1. Why is ErrorHandler needed when validating XML?

When validating an XML document with XML Schema (XSD), the application needs to know whether the document is valid and why a document was rejected. Receiving only a generic exception is often insufficient for displaying errors, logging exact locations, or aggregating multiple errors in a single validation pass.

JAXP uses the `org.xml.sax.ErrorHandler` interface to receive three diagnostic levels:

- **Warning**: warning; the processor can continue and the document is not necessarily structurally invalid or schema-invalid.
- **Error**: recoverable error; for example, an element or value violates an XSD constraint. The processor can continue if the handler does not request stopping.
- **Fatal error**: critical error; usually a violation of XML well-formedness making the document untrustworthy for further processing.

These three levels have different meanings. The application needs to establish a clear policy: whether warnings are accepted, whether schema errors must all be collected, and whether fatal errors must stop immediately.

In Java, `ErrorHandler` is a SAX API that existed before Java 5. The standard XSD workflow with `SchemaFactory`, `Schema`, and `Validator` was introduced into JAXP in Java 5 and is still used in modern Java.

After this lesson, you will be able to:

- Implement `ErrorHandler` and distinguish `warning()`, `error()`, and `fatalError()`.
- Extract line, column, and XML source location from `SAXParseException`.
- Attach handlers to `SchemaFactory` when compiling XSD and `Validator` when validating XML.
- Choose a policy of collecting multiple errors or failing immediately on error.
- Distinguish well-formed XML from schema-valid XML.
- Return clear validation results instead of relying only on whether an exception occurred.

## 2. The ErrorHandler contract

`ErrorHandler` has three methods:

```java
public interface ErrorHandler {
    void warning(SAXParseException exception) throws SAXException;
    void error(SAXParseException exception) throws SAXException;
    void fatalError(SAXParseException exception) throws SAXException;
}
```

Each callback receives a `SAXParseException`, containing the message and location information of the issue. The handler can record, display, convert into an application error, or throw an exception to request stopping.

| Callback | Meaning | Commonly used policy |
| --- | --- | --- |
| `warning()` | Notable condition that is not yet an error at the parser's reporting level | Record; decide whether to warn the user |
| `error()` | Recoverable error, usually a validity constraint violation | Record and continue to collect more, or throw exception to fail-fast |
| `fatalError()` | Error making the document no longer trustworthy for further processing | Record and throw exception to stop |

The callback names are not three interchangeable levels. The XML parser decides the event type according to XML and validation rules; the handler decides how the application reacts.

## 3. Distinguishing warning, error, and fatalError

### 3.1. Warning

`warning()` reports a notable situation that does not necessarily make the document invalid. For example, an implementation may warn about a non-standard condition or information that could affect processing.

A warning does not automatically mean the XML violates the XSD. Applications usually record warnings and still allow validation to succeed, unless business policy requires warnings to be handled as well.

### 3.2. Error — recoverable error

`error()` is usually called when a document violates a validity constraint yet the parser or validator can still continue. In XSD validation, common examples are:

- Missing required element.
- Element value does not match the declared data type.
- Attribute has a value outside the allowed enumeration.
- Element appears in the wrong order according to the content model.
- Occurrence count does not satisfy `minOccurs` or `maxOccurs`.

If the handler only records the error and returns, the validator can continue and report more errors. Therefore, `validate()` can complete without throwing an exception even though the handler received one or more `error()` events. The application must inspect the error list after validation ends.

### 3.3. Fatal error — critical error

`fatalError()` reports a critical error under XML rules, usually related to a non-well-formed document, such as:

- Mismatched opening and closing tags.
- Invalid nesting structure.
- Duplicate attribute declared on the same element.
- Document has unparseable XML syntax.

After a fatal error, the application must treat the document as unusable. The parser may stop immediately or stop providing further events. The handler typically records and rethrows `SAXParseException` to stop the process.

### 3.4. Well-formed and valid are two different conditions

A document needs to be well-formed before it can be validated against an XSD. After that, it must also satisfy the schema rules:

| Scenario | Typical result |
| --- | --- |
| Syntactically correct XML, matches XSD | No error/fatal error; may have warnings |
| Syntactically correct XML, violates XSD | One or more `error()` calls |
| Syntactically invalid XML | `fatalError()` and validation usually stops |
| Syntactically invalid or uncompilable XSD | Error occurs when creating `Schema`, not a validity error of the input XML document |

Do not confuse schema compilation errors with instance document validation errors. These are two different stages and may need two separate handlers or diagnostic sets.

## 4. Location information in SAXParseException

`SAXParseException` provides important information:

| Method | Meaning |
| --- | --- |
| `getMessage()` | Error description |
| `getPublicId()` | Public identifier of the source, if any |
| `getSystemId()` | System identifier or source URI, if any |
| `getLineNumber()` | Line number |
| `getColumnNumber()` | Column position |
| `getException()` | Underlying exception, if any |

Line and column help pinpoint where to fix in the XML file. However, system ID may be `null` if the source does not provide an identifier; line/column may also be unavailable with certain sources or providers.

Message formatting example:

```java
private String format(SAXParseException e) {
    String source = e.getSystemId();
    if (source == null) {
        source = "(unknown source)";
    }

    return source
            + ":" + e.getLineNumber()
            + ":" + e.getColumnNumber()
            + " " + e.getMessage();
}
```

Do not log only `getMessage()` if the application needs users to locate the error. At the same time, avoid logging sensitive XML content or full payloads unnecessarily.

## 5. Implementing ErrorHandler to collect diagnostics

A handler can keep separate lists of warnings, errors, and fatal errors:

```java
import java.util.ArrayList;
import java.util.List;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;

public class CollectingErrorHandler implements ErrorHandler {
    private final List<SAXParseException> warnings =
            new ArrayList<SAXParseException>();
    private final List<SAXParseException> errors =
            new ArrayList<SAXParseException>();
    private final List<SAXParseException> fatalErrors =
            new ArrayList<SAXParseException>();

    public void warning(SAXParseException exception)
            throws SAXException {
        warnings.add(exception);
    }

    public void error(SAXParseException exception)
            throws SAXException {
        errors.add(exception);
    }

    public void fatalError(SAXParseException exception)
            throws SAXException {
        fatalErrors.add(exception);
        throw exception;
    }

    public boolean hasValidationErrors() {
        return !errors.isEmpty() || !fatalErrors.isEmpty();
    }

    public List<SAXParseException> getWarnings() {
        return warnings;
    }

    public List<SAXParseException> getErrors() {
        return errors;
    }

    public List<SAXParseException> getFatalErrors() {
        return fatalErrors;
    }
}
```

In the example:

- Warnings are recorded and do not stop validation.
- Errors are recorded and the handler allows the validator to continue if possible.
- Fatal errors are recorded and then rethrown to stop.

This is the **collect-and-reject** policy: collect recoverable errors, yet ultimately reject the document if the error list is non-empty.

In production applications, copies or unmodifiable lists can be returned instead of letting callers directly mutate internal lists. The handler in the example is created for a single validation pass; do not share stateful instances across concurrent requests.

## 6. Attaching ErrorHandler when compiling XSD

`SchemaFactory` compiles XSD documents into a `Schema`. If the schema has syntax or structural errors, errors appear at this stage:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

CollectingErrorHandler schemaHandler =
        new CollectingErrorHandler();
schemaFactory.setErrorHandler(schemaHandler);

Schema schema = schemaFactory.newSchema(
        new StreamSource("catalog.xsd"));

if (schemaHandler.hasValidationErrors()) {
    throw new IllegalArgumentException(
            "The XML Schema contains errors");
}
```

The handler here receives diagnostics during schema reading/compilation. If the schema cannot compile, `newSchema()` may throw `SAXException` or a related exception; recording callbacks does not replace exception handling.

Do not use the schema error list to conclude that an XML instance is wrong. Keep schema diagnostics separate from diagnostics of each input document.

## 7. Attaching ErrorHandler when validating an XML document

After obtaining a `Schema`, create a `Validator` and register a separate handler for the document to validate:

```java
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Validator;
import java.io.IOException;
import org.xml.sax.SAXException;

Validator validator = schema.newValidator();
CollectingErrorHandler documentHandler =
        new CollectingErrorHandler();

validator.setErrorHandler(documentHandler);

boolean validationInterrupted = false;
try {
    validator.validate(new StreamSource("catalog.xml"));
} catch (SAXException e) {
    validationInterrupted = true;
    System.err.println("Validation stopped: " + e.getMessage());
} catch (IOException e) {
    validationInterrupted = true;
    System.err.println("Could not read XML: " + e.getMessage());
}

if (!documentHandler.getFatalErrors().isEmpty()) {
    System.out.println("Document could not be validated");
} else if (!documentHandler.getErrors().isEmpty()) {
    System.out.println("Document is invalid");
} else if (validationInterrupted) {
    System.out.println("Document could not be validated");
} else {
    System.out.println("Document is valid");
}
```

The example illustrates control flow. In real applications, classify exceptions and preserve diagnostics so callers can return appropriate results. Do not treat `validate()` finishing normally as the sole proof that the document is valid, because the handler may have recorded `error()` without throwing an exception.

`Validator.validate()` can also throw `IOException` when the source cannot be read. An I/O error is not a warning/error/fatalError of the XML content; it must be handled separately from parse errors and validation errors.

## 8. Collect-and-reject and fail-fast policies

There are two common ways to handle the `error()` callback:

| Policy | Implementation | Pros | Trade-off |
| --- | --- | --- | --- |
| Collect-and-reject | Record error then return | Can report multiple errors in one pass | Parser/validator must continue processing; document still must be rejected at the end |
| Fail-fast | Record then throw `SAXParseException` | Stops early, reduces work once data is known invalid | User only receives partial diagnostics |

If choosing collect-and-reject, the handler can be written as:

```java
public void error(SAXParseException exception)
        throws SAXException {
    errors.add(exception);
    // Không throw: cho phép validator tiếp tục nếu có thể.
}
```

If choosing fail-fast:

```java
public void error(SAXParseException exception)
        throws SAXException {
    errors.add(exception);
    throw exception;
}
```

For `fatalError()`, stop because the document is not well-formed and cannot be trusted for further evaluation. Regardless of policy, the final result must reflect all recorded errors and thrown exceptions.

## 9. Message classification example

A shared formatting method can be written for all three levels:

```java
private void printDiagnostic(
        String severity, SAXParseException exception) {
    String systemId = exception.getSystemId();
    if (systemId == null) {
        systemId = "(unknown source)";
    }

    System.out.println(
            severity
            + " " + systemId
            + ":" + exception.getLineNumber()
            + ":" + exception.getColumnNumber()
            + " " + exception.getMessage());
}

public void warning(SAXParseException exception)
        throws SAXException {
    printDiagnostic("WARNING", exception);
}

public void error(SAXParseException exception)
        throws SAXException {
    printDiagnostic("ERROR", exception);
}

public void fatalError(SAXParseException exception)
        throws SAXException {
    printDiagnostic("FATAL", exception);
    throw exception;
}
```

Shared libraries should not simply print to the console. It is better for the handler to collect structured diagnostic data while the UI, API, or logging layer decides how to display it.

## 10. Parsing DOM separately and setting ErrorHandler on the parser

If the application parses XML into a DOM first and validates afterward, the DOM parser and validator are two separate steps:

1. `DocumentBuilder` reads XML and creates the DOM.
2. `Validator` validates the DOM via `DOMSource`.

In this case, to receive well-formedness errors during parsing, `ErrorHandler` must be set on `DocumentBuilder`:

```java
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);

DocumentBuilder builder = dbf.newDocumentBuilder();
CollectingErrorHandler parseHandler =
        new CollectingErrorHandler();
builder.setErrorHandler(parseHandler);

Document document = builder.parse("catalog.xml");

Validator validator = schema.newValidator();
CollectingErrorHandler validationHandler =
        new CollectingErrorHandler();
validator.setErrorHandler(validationHandler);
validator.validate(new DOMSource(document));
```

If `builder.parse()` encounters a fatal error and the handler throws an exception, the DOM is not completely built and the validation step is not run. If parsing completes, the validator can continue checking the DOM against the XSD.

When using `StreamSource` directly with `Validator`, the validator is responsible for reading the source and reporting diagnostics during validation. When using `DOMSource`, parsing errors have already occurred earlier and belong to the DOM parser's handler.

## 11. Distinguishing XSD errors from XML syntax errors

An example of syntactically valid XML that violates the schema:

```xml
<catalog>
    <book>
        <title>Reliable Java Services</title>
        <price>not-a-number</price>
    </book>
</catalog>
```

If the XSD declares `price` as `xs:decimal`, the value `not-a-number` is a validation error. Validator usually reports `error()` and may continue to find other errors.

An example of syntactically invalid XML:

```xml
<catalog>
    <book>
        <title>Reliable Java Services</book>
    </catalog>
```

The `title` tag is not closed properly before `</book>`. This is a well-formedness error; the parser usually reports `fatalError()` and the document cannot be considered a trustworthy DOM.

Do not fix XSD errors by changing how fatal errors are handled. The two issues must be diagnosed and fixed at the right layer.

## 12. Parser security and ErrorHandler are two separate responsibilities

`ErrorHandler` receives error notifications. It does not by itself prevent XML External Entity (XXE), external file access, or loading schemas from the network.

For untrusted XML, the parser and JAXP resource access must be configured according to security policy. On modern JDKs, for example:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory dbf =
        DocumentBuilderFactory.newInstance();
dbf.setNamespaceAware(true);
dbf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
dbf.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

`XMLConstants.FEATURE_SECURE_PROCESSING` belongs to JAXP since Java 5. The `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` properties were added after Java 5 (Java 7). If Java 5 compatibility is required, these two properties cannot be used as built-in APIs; parser features supported by the runtime must be applied and the actual configuration tested.

If a required security setting is not supported by the provider, the application should stop processing instead of silently continuing with a parser that does not meet policy. Recording `fatalError()` does not replace parser hardening.

## 13. Exception handling and validation outcomes

Not every error flows through callbacks in the same way. Situations that can arise:

- `SAXParseException` is passed to `warning()`, `error()`, or `fatalError()`.
- The handler actively throws `SAXException` to request stopping.
- `Validator.validate()` throws `SAXException` when validation cannot continue or when the handler throws an exception.
- `IOException` occurs when the source cannot be read.
- `SchemaFactory.newSchema()` throws an exception when the schema cannot be compiled or loaded.

Results should distinguish at least:

| Status | Meaning |
| --- | --- |
| VALID | No error/fatal error and no exception interrupting validation |
| INVALID | One or more recoverable validation errors exist |
| NOT_VALIDATED | Validation did not complete due to fatal error, I/O, or processing error |

Warnings can be attached to a VALID result to inform the user. If product policy treats warnings as an unacceptable condition, express that as a separate business rule without changing the meaning of SAX callbacks.

## 14. Common mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Treating warnings as errors that make the document invalid | Confusing diagnostic level with business policy | Record warnings separately and decide per application rules |
| Recording `error()` yet reporting valid | Handler did not throw an exception so validation can finish normally | Check error list after `validate()` |
| Ignoring `fatalError()` | Document may not be well-formed | Stop and mark NOT_VALIDATED |
| Catching exceptions only and ignoring callbacks | Can miss multiple recoverable errors | Collect errors in handler and handle exceptions separately |
| Sharing one handler across schemas and all documents | Mixes XSD errors with XML instance errors | Create separate handlers/diagnostic sets for each stage |
| Not recording line/column/systemId | Hard to pinpoint where to fix | Save information from `SAXParseException` |
| Thinking ErrorHandler prevents XXE | Handler only receives diagnostics | Harden parser and restrict external access |
| Letting parser continue after fatal error | DOM/document may be untrustworthy | Rethrow exception in `fatalError()` |
| Treating IOException as a schema error | Confusing source read error with content error | Classify I/O separately |
| Sharing a handler with mutable lists across requests | Can mix results and cause race conditions | Create a separate handler for each validation |
| Enabling Java 7 properties in code that must run on Java 5 | API not yet present in Java 5 | Clearly distinguish runtime versions and configure per support capability |

## 15. Self-check exercises

1. State the signature and role of the three methods in `ErrorHandler`.
2. Distinguish warning, error, and fatal error according to SAX.
3. Why can an XSD error be reported via `error()` without causing `validate()` to throw an exception?
4. Why does a handler typically rethrow the exception in `fatalError()`?
5. List the location information obtainable from `SAXParseException`.
6. Write `CollectingErrorHandler` storing the three diagnostic types separately.
7. Register a handler for `SchemaFactory` when compiling an XSD.
8. Register a handler for `Validator` when validating an XML document.
9. Distinguish XSD compilation errors from input XML validation errors.
10. Compare collect-and-reject and fail-fast.
11. When parsing a DOM beforehand, why is it necessary to set a handler on `DocumentBuilder`?
12. Why does ErrorHandler not replace anti-XXE configuration?
13. Distinguish INVALID from NOT_VALIDATED in application results.
14. Design a validation result containing lists of warnings and errors to return from an API.

## 16. Principles for modern Java

- Register `ErrorHandler` explicitly for `SchemaFactory`, `Validator`, or the corresponding parser.
- Keep warnings, errors, and fatal errors in separate groups.
- Use `SAXParseException` to store message, system ID, line, and column.
- For recoverable errors, choose collect-and-reject or fail-fast based on product needs.
- For fatal errors, treat the document as unusable and stop processing.
- Do not conclude XML is valid merely because `validate()` did not throw an exception; check errors recorded by the handler.
- Separate schema compilation errors, XML parse errors, validation errors, and I/O errors.
- If parsing DOM beforehand, set the handler on `DocumentBuilder`; if validating `StreamSource` directly, set the handler on `Validator`.
- Create a separate handler for each processing pass and do not share mutable state across requests.
- Harden parsers and restrict external resources separately; ErrorHandler is only a diagnostic channel.
- Clearly note version differences: the validation API has existed since Java 5, while common external-access properties were added in Java 7.

## References

- [Java SE 25 API – ErrorHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/xml/sax/ErrorHandler.html) — contract for warning, error, and fatalError.
- [Java SE 25 API – SAXParseException](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/org/xml/sax/SAXParseException.html) — location and source information for parse errors.
- [Java SE 25 API – SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html) — compiling XML Schema and setting ErrorHandler.
- [Java SE 25 API – Validator](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/Validator.html) — validating documents and receiving diagnostics.
- [Java SE 25 API – DocumentBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilder.html) — parsing DOM and configuring ErrorHandler.
- [W3C XML 1.0](https://www.w3.org/TR/xml/) — well-formedness and fatal error definitions.
- [W3C XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/) — schema structure and validity constraints.
