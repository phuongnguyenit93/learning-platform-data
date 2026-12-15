# Testing Locale, XML, and JDBC with Out-of-Contract Data (Java 17+)

## 1. Goal: Enforcing Data Contracts Across Multiple Boundaries

A Java system may simultaneously ingest a **locale tag** from a request, **XML** from an external partner, and business records persisted via **JDBC**. Failures do not stem solely from syntax errors: inputs may be **syntactically valid yet outside the set supported by the application**, or slip past parsing and mutate database state unexpectedly.

This practice tests three interconnected boundaries:

1. **Locale (BCP 47):** tags must be syntactically well-formed and belong to the allowed locale list, never falling back silently to the JVM default locale.
2. **XML (JAXP/DOM):** documents must be well-formed, match business structure, forbid external DTDs/entities, and reject out-of-range quantities.
3. **JDBC:** business fields must meet validation rules; SQL must use parameterized queries; database constraints must guard writes bypassing the app; and transactions must roll back when any item in a batch fails.

> **"Out-of-contract data"** here means inputs **violating declared input rules**, even when syntactically valid on their own. Every boundary must yield a clear outcome—accept and process, reject cleanly, or fail configuration—never silently altering invalid input to pretend it is valid.

**Connection to Java 9:** Java 9 includes the standard Java SE APIs needed here, including `Locale.Builder`, JAXP, JDBC, and the module system. This lab selects **Java 17+**, **JUnit Jupiter 6**, and **H2 2.5** as a modern stack; test libraries are external dependencies, **not bundled in the JDK**. Avoid removed Java APIs or unsafe default parser settings.

## 2. Defining the Contract Before Writing Tests

Suppose an endpoint ingests an order carrying three values:

```text
languageTag = "vi-VN"
xml         = "<order qty=\"3\"/>"
sku         = "BOOK_17"
```

The application processes boundaries in order **locale → XML → JDBC**, governed by this sample contract:

| Boundary | Accepted Input | Out-of-Contract Input to Reject |
| --- | --- | --- |
| Locale | Either `vi-VN` or `en-US` (case-insensitive BCP 47 tag normalized by parser) | `null`, blank, `en_US`, syntactically valid `xx-ZZ` outside supported list, overlong tags |
| XML | Single root `<order qty="N"/>`, no namespace, no other attributes, integer `N` in `1..1000` | Malformed XML, wrong root, child elements, zero/negative/out-of-range quantity, XML with `DOCTYPE` or external entities |
| JDBC | `sku` matching `[A-Z0-9_-]{1,20}`, quantity in `[1,1000]` | Invalid SKU/quantity, `NOT NULL`/`UNIQUE`/`CHECK` violations; SQL injection must never alter query syntax |
| Batch | All records in a transaction must be valid before `commit` | If any record fails, `rollback` the whole batch leaving zero partial writes |

Numbers and locales in this table are **sample domain rules for this exercise**, not built-in limits of Java, XML, or JDBC. In real projects, align rules with your API specifications, schemas, data regulations, and organizational policies rather than copying a sample allowlist verbatim.

### Four verification layers

- **Unit/contract tests:** verify parsing, validation, normalization, and error signaling in application code.
- **Security negative tests:** inject hostile payloads like XXE and SQL injection, verifying they are rejected or treated strictly as literal data.
- **Integration tests:** use a real JDBC driver and test database to verify constraints, transactions, rollbacks, and end-to-end ingestion.
- **Environment/compatibility tests:** verify against your production DB engine/driver, supported JDKs, OS locale/encoding, and deployment JAXP provider. H2 is one integration-testing step, not proof of compatibility with PostgreSQL, MySQL, or Oracle.

## 3. Testing Locales: BCP 47 Syntax vs. "Supported"

### 3.1. Parse strictly when enforcing a contract

`Locale.forLanguageTag(String)` is convenient for parsing BCP 47 tags, yet **is lenient**: invalid subtags and anything trailing them may be silently dropped. Whenever inputs **must obey exact syntax**, use:

```java
Locale locale = new Locale.Builder()
    .setLanguageTag(languageTag)
    .build();
```

`Locale.Builder.setLanguageTag` validates syntax and throws `IllformedLocaleException` on malformed tags. Check blank/`null` separately since the builder treats an empty string as a reset; also remember that **syntactic validity never proves an application supports that locale**.

Examples:

| Tag | Syntax | Two-Locale Policy in Lab | Expected Outcome |
| --- | --- | --- | --- |
| `vi-VN` | Valid | Yes | Accepted |
| `en-us` | Valid, canonicalized to `en-US` | Yes | Accepted |
| `en_US` | Violates required BCP 47 hyphen syntax | No | `IllformedLocaleException` |
| `xx-ZZ` | Syntactically valid | No | `IllegalArgumentException` from allowlist |
| `""`, `null` | Violates contract | No | Controlled `IllegalArgumentException` |

**Never test "Locale.VIETNAM is always available" by asserting against a hardcoded `Locale.getAvailableLocales()` snapshot.** CLDR data, JDK releases, and locale providers evolve over time. For number/date formatting, pass an explicit `Locale` to `NumberFormat` or `DateTimeFormatter` and assert meaningful invariants rather than assuming identical separators across every CLDR version.

### 3.2. Avoid JVM-wide default locales in parallel tests

`Locale.setDefault(...)` mutates process-wide state, causing tests running concurrently to interfere with one another. Always pass `Locale` explicitly into formatters and services. When testing default-locale behavior is unavoidable, save and restore it inside `try/finally` and isolate those tests from parallel execution so **tests never depend on CI machine regional settings**.

## 4. Testing XML: Separating Syntax, Schema, and Parser Safety

Well-formed XML can still violate a contract:

```xml
<order qty="0"/>
```

This XML is well-formed, yet `qty=0` violates `1..1000`. Conversely, an unclosed tag is not well-formed. Worse, XML containing `DOCTYPE`/external entities can enable **XXE, local file disclosure, SSRF, or denial of service** if the parser isn't hardened.

### 4.1. Fail-closed DOM configuration

With modern JAXP, this practice enables all of the following together:

```java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
f.setNamespaceAware(true);
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);
```

Most settings above are standard JAXP APIs, while `disallow-doctype-decl` depends on parser support and is recommended by modern JDK JAXP guidance. **If a provider rejects a security feature or attribute, fail immediately at setup** rather than catching and falling back to an insecure parser. `FEATURE_SECURE_PROCESSING` enforces resource limits, yet **is not a complete XXE defense alone**, and `setExpandEntityReferences(false)` does not replace disabling external resource access or prohibiting DTDs.

**Size-limit note:** this demo caps `String` length before parsing; for XML arriving over HTTP or files, **cap byte length before buffering into memory**, alongside timeouts and nesting/entity limits. Never allow unbounded payloads merely because they are well-formed XML.

### 4.2. XML test matrix

| Case | Sample Input | Outcome |
| --- | --- | --- |
| Happy path | `<order qty="3"/>` | Parses quantity `3` |
| Missing required attribute | `<order/>` | Rejected |
| Out-of-range value | `<order qty="0"/>`, `<order qty="1001"/>` | Rejected |
| Wrong type | `<order qty="abc"/>` | Rejected |
| Unexpected attribute | `<order qty="2" discount="5"/>` | Rejected under strict contract |
| Unexpected child element | `<order qty="2"><extra/></order>` | Rejected |
| Wrong root/namespace | `<request qty="2"/>`, root with namespace | Rejected |
| Malformed XML | `<order qty="1">` unclosed tag | Throws `SAXException` |
| DOCTYPE / XXE | `<!DOCTYPE order [... ENTITY ...]>` | Throws `SAXException` **before accessing external resources** |
| Null/blank/oversized | `null`, `""`, overlong string | Rejected at input boundary |

**Well-formed XML ≠ schema-valid XML ≠ safe XML.** When products use XSDs, add `SchemaFactory`/`Validator` validation configured with external-access restrictions and vetted catalogs/resolvers. This demo performs minimal structural checks for clarity and **does not pretend to be a full XSD validator**.

## 5. Testing JDBC: Both Service and Database Protect Data

Do not test only that `INSERT` succeeds. Verify three defense layers:

1. **Pre-JDBC validation:** reject domain-invalid data (malformed `sku`, invalid `qty`) before issuing SQL.
2. **`PreparedStatement`:** bind values via `?` and `setString`/`setInt` so user input **never becomes SQL syntax**.
3. **Database constraints:** `PRIMARY KEY`/`UNIQUE`/`NOT NULL`/`CHECK` catch writes bypassing the service layer, races, and application bugs.

### 5.1. Testing SQL injection accurately

**Wrong** (concatenating values into SQL):

```java
String sql = "SELECT qty FROM orders WHERE sku = '" + userSku + "'";
```

**Right** (parameterized binding):

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT qty FROM orders WHERE sku = ?")) {
    ps.setString(1, userSku);
    try (ResultSet rs = ps.executeQuery()) {
        // Process rows
    }
}
```

A string like `A1' OR '1'='1` must be treated as a **literal parameter value**. Querying it must never return row `A1`'s quantity merely because the string contains SQL operators. Remember also that `PreparedStatement` does **not** parameterize **table names, column names, `ORDER BY` clauses, or dynamically built SQL keywords**: structural parts must come from allowlists and fixed SQL templates.

### 5.2. Transaction tests must inspect state after failure

When a batch contains multiple records and the second violates a contract, tests must prove:

- The first row **was not persisted** once the transaction rolled back.
- No partial data remains after the exception.
- `setAutoCommit(false)` ran before the batch; `rollback()` ran on failure; and `commit()` runs only when all steps succeed.
- Tests are isolated from leftover rows written by earlier tests.

Our demo uses **in-memory H2** via its JDBC driver for fast feedback on SQL binding, schema constraints, and transactions. To validate dialect-specific behavior, run an additional suite against your production DB engine, version, and driver (e.g., via managed test containers).

## 6. Java 17+ Test Project Using Maven, JUnit Jupiter, and H2

Complete project layout (**3 files**):

```text
contract-tests/
├── pom.xml
└── src/
    ├── main/java/demo/BoundaryContracts.java
    └── test/java/demo/BoundaryContractsTest.java
```

Prerequisites: **JDK 17+**, **Maven 3.9+**, and access to a trusted artifact repository. Versions are pinned for reproducibility: **JUnit Jupiter 6.1.3** (requires Java 17+), **H2 2.5.252**, **Maven Compiler Plugin 3.16.0**, and **Surefire 3.6.1**. In real projects, align versions with your organization's dependency policy and re-run tests; avoid non-reproducible `LATEST`/`RELEASE` versions.

**`pom.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>contract-tests</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>6.1.3</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.5.252</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

H2 is scoped to `test` because **`BoundaryContracts` relies strictly on standard `java.sql` interfaces**: main sources never import `org.h2.*`. H2's driver loads via JDBC service discovery on the test classpath, matching production code that swaps in another JDBC driver.

## 7. Application Code: `src/main/java/demo/BoundaryContracts.java`

This is a **complete library class** without a `main()` method; the JUnit tests below call its methods directly. Compiling main sources requires neither JUnit nor H2.

```java
package demo;

import java.io.StringReader;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Locale;
import java.util.Set;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class BoundaryContracts {
    private static final Set<String> SUPPORTED_LANGUAGES =
        Set.of("vi-VN", "en-US");

    private BoundaryContracts() {}

    // Contract: valid BCP 47 syntax, non-blank,
    // and one of the two locales permitted by the product.
    public static Locale requireLocale(String languageTag) {
        if (languageTag == null || languageTag.isBlank()
                || languageTag.length() > 64) {
            throw new IllegalArgumentException(
                "Missing or overlong locale");
        }
        Locale locale = new Locale.Builder()
            .setLanguageTag(languageTag)
            .build();

        if (!SUPPORTED_LANGUAGES.contains(locale.toLanguageTag())) {
            throw new IllegalArgumentException(
                "Unsupported locale: " + languageTag);
        }
        return locale;
    }

    // Minimal XML contract: <order qty="N"/> with 1 <= N <= 1000.
    // Rejects DTDs, namespaces, child elements, and extra attributes.
    public static int quantityFromXml(String xml) throws Exception {
        if (xml == null || xml.isBlank() || xml.length() > 4096) {
            throw new IllegalArgumentException(
                "Blank or overlong XML");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException error)
                    throws SAXException {
                throw error;
            }

            @Override
            public void fatalError(SAXParseException error)
                    throws SAXException {
                throw error;
            }
        });

        Document document = builder.parse(
            new InputSource(new StringReader(xml)));
        Element order = document.getDocumentElement();

        if (order == null
                || !"order".equals(order.getTagName())
                || order.getNamespaceURI() != null
                || !order.hasAttribute("qty")
                || order.getAttributes().getLength() != 1
                || order.hasChildNodes()) {
            throw new IllegalArgumentException(
                "XML does not match order structure");
        }

        int quantity;
        try {
            quantity = Integer.parseInt(order.getAttribute("qty"));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "qty is not an integer", ex);
        }
        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException(
                "qty outside [1,1000]");
        }
        return quantity;
    }

    public static void createSchema(Connection connection)
            throws SQLException {
        try (Statement statement = connection.createStatement()) {
            statement.executeUpdate("""
                CREATE TABLE orders (
                    sku VARCHAR(20) NOT NULL UNIQUE,
                    qty INTEGER NOT NULL CHECK (qty BETWEEN 1 AND 1000)
                )
                """);
        }
    }

    public static void insertOrder(Connection connection,
                                   String sku,
                                   int quantity) throws SQLException {
        if (sku == null || !sku.matches("[A-Z0-9_-]{1,20}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException("Invalid qty");
        }

        try (PreparedStatement statement =
                connection.prepareStatement(
                    "INSERT INTO orders (sku, qty) VALUES (?, ?)")) {
            statement.setString(1, sku);
            statement.setInt(2, quantity);
            statement.executeUpdate();
        }
    }

    public static Integer findQuantity(Connection connection, String sku)
            throws SQLException {
        try (PreparedStatement statement =
                connection.prepareStatement(
                    "SELECT qty FROM orders WHERE sku = ?")) {
            statement.setString(1, sku);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getInt(1) : null;
            }
        }
    }

    public static int countOrders(Connection connection)
            throws SQLException {
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(
                 "SELECT COUNT(*) FROM orders")) {
            rows.next();
            return rows.getInt(1);
        }
    }

    // Single integrated path: locale -> XML -> JDBC.
    public static void ingest(Connection connection,
                              String languageTag,
                              String xml,
                              String sku) throws Exception {
        requireLocale(languageTag);
        int quantity = quantityFromXml(xml);
        insertOrder(connection, sku, quantity);
    }
}
```

### Why is this design independently testable?

- `requireLocale` never reads `Locale.getDefault()`, keeping tests OS-independent.
- `quantityFromXml` configures parser defenses **before parsing**, allocating a fresh `DocumentBuilder` per call to avoid unsafe cross-thread sharing.
- `insertOrder` uses `PreparedStatement`, while the schema enforces constraints if validation is ever bypassed.
- `ingest` composes the boundaries while leaving `commit`/`rollback` to **the caller's transaction boundary**, making batch tests straightforward.
- H2 appears only on the test classpath; production code works with any standard JDBC `Connection`.
- For network-sourced XML, enforce byte limits before reading into a `String`, plus depth and time limits; this sample demonstrates a small single-record contract.

## 8. Test Code: `src/test/java/demo/BoundaryContractsTest.java`

Uses modern **JUnit Jupiter** assertions, creates a **fresh H2 database per test** (unnamed `jdbc:h2:mem:` gives each connection a private in-memory database), and closes `Connection`/`Statement`/`ResultSet` with `try-with-resources`.

```java
package demo;

import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.IllformedLocaleException;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

public class BoundaryContractsTest {
    private static Connection database() throws SQLException {
        Connection connection =
            DriverManager.getConnection("jdbc:h2:mem:", "sa", "");
        BoundaryContracts.createSchema(connection);
        return connection;
    }

    @Test
    void localeAcceptsCanonicalSupportedTag() {
        Locale selected = BoundaryContracts.requireLocale("vi-vn");
        assertEquals("vi-VN", selected.toLanguageTag());
    }

    @Test
    void localeRejectsIllFormedTag() {
        assertThrows(IllformedLocaleException.class,
            () -> BoundaryContracts.requireLocale("en_US"));
    }

    @Test
    void localeRejectsUnsupportedTag() {
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.requireLocale("xx-ZZ"));
    }

    @Test
    void localeRejectsBlankTag() {
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.requireLocale(""));
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.requireLocale(null));
    }

    @Test
    void xmlAcceptsMinimalOrder() throws Exception {
        assertEquals(3, BoundaryContracts.quantityFromXml(
            "<order qty=\"3\"/>"));
    }

    @Test
    void xmlRejectsDoctypeBeforeEntityResolution() {
        String xxe = """
            <!DOCTYPE order [
              <!ENTITY leak SYSTEM "file:///etc/passwd">
            ]>
            <order qty="1">&leak;</order>
            """;
        assertThrows(SAXException.class,
            () -> BoundaryContracts.quantityFromXml(xxe));
    }

    @Test
    void xmlRejectsMalformedDocument() {
        assertThrows(SAXException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"1\">"));
    }

    @Test
    void xmlRejectsWrongShapeAndQuantity() {
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"0\"/>"));
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"1001\"/>"));
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"abc\"/>"));
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"2\" extra=\"x\"/>"));
        assertThrows(IllegalArgumentException.class,
            () -> BoundaryContracts.quantityFromXml(
                "<order qty=\"2\"><extra/></order>"));
    }

    @Test
    void jdbcValidInsertAndRead() throws Exception {
        try (Connection connection = database()) {
            BoundaryContracts.insertOrder(connection, "SKU_1", 7);
            assertEquals(Integer.valueOf(7),
                BoundaryContracts.findQuantity(connection, "SKU_1"));
            assertEquals(1, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void jdbcRejectsContractViolationsBeforeSql() throws Exception {
        try (Connection connection = database()) {
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.insertOrder(
                    connection, "../SKU", 2));
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.insertOrder(
                    connection, "GOOD", 0));
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.insertOrder(
                    connection, null, 2));
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void jdbcConstraintRejectsDirectInvalidWrite() throws Exception {
        try (Connection connection = database();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "INSERT INTO orders (sku, qty) VALUES (?, ?)")) {
            statement.setString(1, "VALID");
            statement.setInt(2, 0); // Bypass validation to test CHECK constraint.
            assertThrows(SQLException.class,
                () -> statement.executeUpdate());
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void jdbcSearchTreatsInjectionAsData() throws Exception {
        try (Connection connection = database()) {
            BoundaryContracts.insertOrder(connection, "A1", 4);
            assertNull(BoundaryContracts.findQuantity(
                connection, "A1' OR '1'='1"));
            assertEquals(Integer.valueOf(4),
                BoundaryContracts.findQuantity(connection, "A1"));
            assertEquals(1, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void jdbcRollbackRestoresEmptyState() throws Exception {
        try (Connection connection = database()) {
            connection.setAutoCommit(false);
            BoundaryContracts.insertOrder(connection, "ROLLBACK", 5);
            assertEquals(1, BoundaryContracts.countOrders(connection));
            connection.rollback();
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void integrationAcceptsAllContracts() throws Exception {
        try (Connection connection = database()) {
            BoundaryContracts.ingest(
                connection, "en-US", "<order qty=\"9\"/>", "BOOK_17");
            assertEquals(Integer.valueOf(9),
                BoundaryContracts.findQuantity(connection, "BOOK_17"));
        }
    }

    @Test
    void integrationRejectsInvalidLocaleWithoutWrite() throws Exception {
        try (Connection connection = database()) {
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.ingest(
                    connection, "xx-ZZ", "<order qty=\"9\"/>",
                    "BOOK_17"));
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void integrationRejectsXmlWithoutWrite() throws Exception {
        try (Connection connection = database()) {
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.ingest(
                    connection, "vi-VN", "<order qty=\"0\"/>",
                    "BOOK_17"));
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }

    @Test
    void batchRollbackWhenSecondItemInvalid() throws Exception {
        try (Connection connection = database()) {
            connection.setAutoCommit(false);
            BoundaryContracts.ingest(
                connection, "vi-VN", "<order qty=\"2\"/>", "FIRST");
            assertThrows(IllegalArgumentException.class,
                () -> BoundaryContracts.ingest(
                    connection, "vi-VN", "<order qty=\"0\"/>",
                    "SECOND"));

            connection.rollback();
            assertEquals(0, BoundaryContracts.countOrders(connection));
        }
    }
}
```

**Test count:** 17 `@Test` methods covering Locale (4), XML (4), JDBC (5), and cross-boundary integration/rollback (4). In `integrationRejectsXmlWithoutWrite`, invalid XML is rejected during domain validation **before any SQL runs**. `jdbcConstraintRejectsDirectInvalidWrite` intentionally bypasses service validation to prove the database defends its schema independently.

## 9. Running the Suite and Reading Results

From the folder containing `pom.xml`:

```bash
mvn -B test
```

**Expected summary on JDK 17+ with Maven and dependencies available:**

```text
Tests run: 17, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

These are the **summary lines to verify** from Maven/Surefire, not the entire stdout (class names, timings, download logs, and formatting vary). Failing because dependencies cannot be fetched or the JVM is older than Java 17 is a **pre-test environment failure**, not a validation bug.

To run a single test class:

```bash
mvn -B -Dtest=BoundaryContractsTest test
```

When a `@Test` fails, Surefire exits non-zero; inspect `target/surefire-reports` for `AssertionFailedError`, `SQLException`, or `SAXException` details. In CI, always use the Maven exit status as the pass/fail gate rather than merely grepping logs for `BUILD SUCCESS`.

### Intentional scope limitations of this example

- H2 is an **integration-test database**, not a semantic clone of production RDBMS engines. SQL dialects, types, isolation levels, and locking must still be tested against the target engine.
- Never mock the database to test a `CHECK` constraint: execute real SQL through a JDBC driver.
- `quantityFromXml` bounds a small string, which does not replace HTTP streaming body limits; enforce byte/resource caps upstream in production.
- The demo tests one record through three sequential boundaries; real services also test authentication, schema evolution, contract versioning, idempotency, and safe retries.
- Using unnamed `jdbc:h2:mem:` gives each connection its own isolated database. Never share a single named in-memory DB across parallel tests without strict isolation/cleanup.
- If CI uses a different JAXP provider or custom configuration, parser-hardening calls like `setFeature` may fail immediately: **that is an essential safety signal**, never disable checks to force tests green.

## 10. Systematic Strategy for Testing Out-of-Contract Data

Strong test suites go beyond a handful of ad-hoc error cases by partitioning inputs into **equivalence classes** and **boundary values**:

| Attribute | Valid | Invalid Near Boundary | Adversarial Invalid |
| --- | --- | --- | --- |
| Locale syntax | `vi-VN`, `en-US` | `""`, `en_US`, overlong tag | Malformed tags with extra separators; non-BCP 47 text |
| Locale policy | Locale on allowlist | Well-formed tag outside allowlist | Tags with unusual extensions altering downstream behavior |
| XML structure | Exact root/attr | Missing attr, extra node/attr, `0`/`1001` | `DOCTYPE`, external entities, recursive expansion |
| XML parser resources | Small document | Deeply nested nodes, oversized input | Billion-laughs, file/URL entity injection |
| JDBC SKU | `BOOK_17` | `null`, lowercase chars, >20 chars | `' OR 1=1 --` passed as parameter |
| JDBC quantity | `1`, `1000` | `0`, `1001`, negative integers | Service bypass attempting to violate `CHECK` |
| Persistence | Full valid transaction commits | Zero rows written on validation failure | Second item fails after first write, forcing full rollback |
| Concurrency | Isolated DB/schema per test | Repeated test runs | Two workers updating same row, racing unique constraints |

### Cover all layers without muddying responsibilities

- **Validation** throws `IllegalArgumentException`/`IllformedLocaleException` on bad inputs; test that API boundaries translate these into appropriate client errors (typically 4xx) without leaking internal stack traces.
- **Parsers** throw `SAXException`/`SAXParseException` on malformed or forbidden XML; map client input rejections to client errors, whereas unsupported security features indicate server misconfiguration.
- **JDBC** throws `SQLException` on database rejections or unavailability; avoid assuming identical `SQLState` codes or error wording across vendors.
- **Transactions** must `rollback` on any failure after prior writes. In distributed systems with queues or external calls, JDBC rollback cannot undo external side effects—use outbox patterns, idempotency keys, or compensating workflows.

Prefer assertions checking **structural invariants**: row counts, persisted values read back, exception types, and absence of side effects. Avoid asserting **verbatim exception messages** from JDKs, drivers, or XML parsers, which change across versions and locales.

### Fuzz / property-based testing and fixtures

You can broaden coverage with generators producing locale tags, XML shapes, SKUs, and boundary quantities. Ensure property-based tests record a **reproducible seed**, shrink/report failing cases, and enforce resource limits. Isolate XML fuzzing inside sandboxed environments with strict memory/time caps so malformed inputs cannot disrupt CI runners.

Name test fixtures by expected outcome, e.g., `valid/vi-vn-order.xml`, `invalid/xxe-doctype.xml`, `invalid/quantity-zero.xml`. Never commit XML containing real internal system paths or credentials. For production-like database fixtures, generate synthetic datasets rather than dumping customer data.

## 11. Design Pitfalls to Avoid

| Mistake | Why It Is Insufficient | Modern Best Practice |
| --- | --- | --- |
| Calling `Locale.forLanguageTag` and trusting any result | Lenient parsing and valid syntax don't imply supported locale | Strict `Locale.Builder` + allowlist |
| Calling `Locale.setDefault` across tests | Mutates global JVM state, causing flaky parallel runs | Pass `Locale` explicitly |
| Enabling only `FEATURE_SECURE_PROCESSING` against XXE | May leave external DTD/entity paths open depending on parser | Disallow DTDs when unneeded, set external access to `""`, fail closed |
| Relying solely on `setExpandEntityReferences(false)` | Controls DOM entity expansion only | Block `DOCTYPE` and external resource fetching |
| Inserting well-formed XML straight into DB | Well-formed XML can still break schema and value bounds | Validate structure and value ranges post-parse |
| Catching all exceptions and defaulting to `qty=0` | Turns bad inputs into seemingly valid records | Reject cleanly without writing state |
| Concatenating `sku` into SQL strings | SQL injection vulnerability | `PreparedStatement` with bound parameters |
| Testing validation only in service layer | Direct writes or races can bypass service validation | Enforce DB constraints + write bypass tests |
| Assuming H2 matches every production RDBMS | SQL dialects, types, and locking differ | Run additional tests on production DB engine |
| Asserting only that invalid input threw an exception | Partial writes may have leaked into DB beforehand | Verify DB state and rollback behavior after failure |
| Sharing an uncleaned test database | Flaky tests due to execution order and leftover rows | Private DB per test with clear transaction/cleanup rules |
| Hardcoding `SAXParseException` message text | Messages vary across parser implementations/versions | Assert exception types and absence of external fetches/side effects |
| Starting new projects with legacy JUnit 4 runners | Misses modern JUnit Jupiter capabilities | JUnit 6 / Jupiter with modern Maven Surefire |
| Running builds with overly broad OS/network permissions | Misconfigured XML/fuzzer/SQL fixtures pose risk | Run CI with least privilege and controlled network egress |

**Do not fake passing security checks:** an `XXE` test does not "pass" if the parser read `/etc/passwd` first and failed later in business validation. Our setup forbids `DOCTYPE` upfront; when a product genuinely requires XML schemas or DTDs, configure vetted catalogs/resolvers for authorized resources and verify in a network-monitored environment that unauthorized external requests never occur.

## 12. Production Readiness Checklist

1. Publish a **versioned input contract**: allowed locales, XML schemas/namespaces, SKU/quantity domains, and rejection semantics.
2. Separate parsing, validation, mapping, and persistence so each boundary is unit-tested while integration paths invoke those exact vetted methods.
3. Validate both locale syntax **and** allowlisted values without relying on CI default locales.
4. Harden XML parsers against DTDs/entities, external access, oversized inputs, and DoS using fail-closed initialization.
5. Parameterize every JDBC query and back service validation with database constraints.
6. Wrap multi-step writes in all-or-nothing transactions and verify zero rows remain after rollback.
7. Run positive, negative, boundary, security, and end-to-end `locale → XML → JDBC` tests.
8. Pin dependencies and run against supported JDKs and JUnit versions across CI upgrade matrices.
9. Maintain an integration suite against the **production DB engine/driver**, network topology, and OS permissions alongside fast H2 smoke suites.
10. Archive test reports, seeds, and reproducers; avoid tests tied to iteration order, wall-clock timing, or vendor-specific error messages.

## 13. Valid Current References

- [Java SE 17 — Locale.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): strict BCP 47 syntax checking vs. lenient `Locale.forLanguageTag`.
- [Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): tags, locale canonicalization, and current APIs.
- [Oracle — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): disabling DTDs, `FEATURE_SECURE_PROCESSING`, and restricting external resource access.
- [Java SE 17 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): attributes, features, and configuration errors.
- [OWASP — XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): hardening principles for DOM/SAX/StAX.
- [Java SE 25 — PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and JDBC execution.
- [Java SE 25 — Connection](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Connection.html): transactions, `setAutoCommit`, `commit`, `rollback`.
- [JUnit 6.1.3 User Guide](https://docs.junit.org/6.1.3/): Jupiter, assertions, test lifecycles, and Maven integration; JUnit 6 requires Java 17+.
- [H2 Database Engine](https://h2database.github.io/): embedded/in-memory JDBC via `com.h2database:h2:2.5.252`.
- [Apache Maven Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit.html): running Jupiter tests with Maven Surefire 3.6+.

**Conclusion:** Combine **`Locale.Builder` + allowlist checks**, **hardened JAXP parsing + structural and range validation**, and **`PreparedStatement` + DB constraints + transactional rollback**, then verify them **along the same integrated ingestion path**. That delivers reproducible input-contract defense rather than testing isolated methods only on clean data.