# Matching Strings with contains, startsWith, endsWith, and matches

In Java unit tests using Mockito, you do not always want to match a `String` parameter by its **entire exact content**. For instance, an order-confirmation email service might include a transaction ID, vary line breaks, or add recipient details. If the test contract only requires the email **to include the order ID** or **to end with the confirmed status**, checking the exact full string can make tests brittle whenever wording changes.

Mockito provides string-specific argument matchers: `contains(...)`, `startsWith(...)`, `endsWith(...)`, and `matches(...)`. They can be used when **stubbing** a dependency's response or when **verifying** an invocation. Picking the right matcher lets tests check what matters without locking down characters outside the contract.

> Lesson focus: matchers are used **inside mock invocations**, not as assertion helpers for `String`. If you only want to check a string returned by a real method, use ordinary JUnit assertions such as `assertEquals(...)`, `assertTrue(text.contains(...))`, or `assertTrue(text.matches(...))`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish matching by **substring**, **prefix**, **suffix**, and **regular expression**.
2. Use `contains`, `startsWith`, `endsWith`, and `matches` in `verify(...)` and `when(...).thenReturn(...)`.
3. Explain why `matches("INV-\\d{4}")` checks **the entire string**, not an arbitrary substring.
4. Write regex patterns properly inside **Java string literals**, especially `\\d`, the dot `.`, and the pipe `|`.
5. Combine matchers with `eq(...)` when a mock method has multiple arguments and avoid `InvalidUseOfMatchersException`.
6. Recognize how these matchers handle `null`, case sensitivity, whitespace, and regexes with dynamic content.
7. Choose matchers **strict enough to catch business bugs** without being so strict that tests break on formatting changes.

## 2. Quick Comparison of the Four Matchers

The following matchers reside in `org.mockito.ArgumentMatchers`:

| Matcher | Condition on `String actual` | Matching Example | **Non-Matching** Example |
| --- | --- | --- | --- |
| `contains("ORDER-")` | `actual` contains the **literal** substring anywhere | `"Code: ORDER-42"` | `"Code: ORD-42"` |
| `startsWith("ORDER-")` | `actual` starts with the literal prefix | `"ORDER-42 created"` | `"Code ORDER-42"` |
| `endsWith(".csv")` | `actual` ends with the literal suffix | `"orders.csv"` | `"orders.csv.tmp"` |
| `matches("ORDER-\\d{2}")` | `actual` **matches the entire** regular expression | `"ORDER-42"` | `"Code: ORDER-42"` |

`contains`, `startsWith`, and `endsWith` **do not interpret regex characters**. For example, `contains("a.b")` searches for those exact three characters `a`, `.`, `b`; the dot here **does not** mean "any character."

`matches` accepts a **regex**, where `.`, `*`, `+`, `[ ]`, `( )`, and `|` carry special meaning. In the Java source snippets here, `"ORDER-\\d{2}"` is a Java string literal; the regex received by `matches` is `ORDER-\d{2}`.

**None of the four matchers match `null`.** This helps when `null` should be treated as invalid data, though it is a pitfall if the test actually needs to allow or verify `null`.

## 3. Where Do Argument Matchers Fit in a Test's Lifecycle?

Suppose the real service calls a port:

```java
interface OutboundMessagePort {
    void send(String recipient, String body);
}
```

In the test, `OutboundMessagePort` is a mock, while the service is the real object. Mockito records calls to `send(...)`; during verification, the matcher decides whether the actual argument satisfies the condition.

```mermaid
flowchart TD
    A["Test creates OutboundMessagePort mock"] --> B["Runs real service"]
    B --> C["Service calls port.send(recipient, body)"]
    C --> D["Mockito records call and actual arguments"]
    D --> E["verify(port).send(eq(...), contains/startsWith/endsWith/matches(...))"]
    E --> F{"Arguments satisfy matchers?"}
    F -- "Yes" --> G["Verification succeeds"]
    F -- "No" --> H["Mockito reports verification failure"]
```

In stubbing, the mechanism is similar, though **the purpose differs**:

```java
when(repository.findByKey(startsWith("PROMO-")))
        .thenReturn(Optional.of(value));
```

The snippet above is illustrative code with `repository` and `value` declared elsewhere. Mockito uses the matcher to decide **when** a stub applies; it **does not** turn `startsWith(...)` into a real string passed to the repository.

Use matchers **only inside stubbing or verification**. Matcher methods register matching conditions with Mockito and return a dummy value to satisfy Java syntax—not a `boolean` to call directly inside an `if`.

## 4. Running Example: Checking Order Notification Content

### 4.1. Production Code

The following service takes a messaging port via its constructor. For simplicity, the message body is formatted as a single line. In unit tests, we want to run the real service logic **without sending real emails or SMS**.

```java
interface OutboundMessagePort {
    void send(String recipient, String body);
}

final class OrderConfirmationService {
    private final OutboundMessagePort messages;

    OrderConfirmationService(OutboundMessagePort messages) {
        this.messages = java.util.Objects.requireNonNull(messages);
    }

    void confirm(String email, String orderId, long totalVnd) {
        if (email == null || email.isBlank()
                || orderId == null || orderId.isBlank()
                || totalVnd <= 0) {
            throw new IllegalArgumentException("Invalid order details");
        }

        String body = "Order confirmed " + orderId
                + " | Amount: " + totalVnd + " VND"
                + " | Status: CONFIRMED";

        messages.send(email, body);
    }
}
```

With the call:

```java
service.confirm("lan@example.test", "O-123", 250_000L);
```

the service asks the port to send the body:

```text
Order confirmed O-123 | Amount: 250000 VND | Status: CONFIRMED
```

Note: `example.test` is a test address; the code does not connect to a real email server. Mockito checks **the call to the port**, not whether an email was delivered over the network.

### 4.2. JUnit 5 and Mockito Tests with the Four Matchers

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.endsWith;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.matches;
import static org.mockito.ArgumentMatchers.startsWith;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class OrderConfirmationServiceTest {
    @Mock
    OutboundMessagePort messages;

    OrderConfirmationService service;

    @BeforeEach
    void setUp() {
        service = new OrderConfirmationService(messages);
    }

    @Test
    void messageContainsExpectedAmount() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                contains("Amount: 250000 VND")
        );
    }

    @Test
    void messageStartsWithOrderId() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                startsWith("Order confirmed O-123")
        );
    }

    @Test
    void messageEndsWithStatus() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                endsWith("| Status: CONFIRMED")
        );
    }

    @Test
    void messageFollowsRequiredFormat() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                matches(
                    "Order confirmed O-\\d{3} \\| Amount: \\d+ VND"
                    + " \\| Status: CONFIRMED"
                )
        );
    }

    @Test
    void invalidDetailsDoNotSend() {
        assertThrows(IllegalArgumentException.class,
                () -> service.confirm("lan@example.test", "", 250_000L));

        verifyNoInteractions(messages);
    }
}
```

**How to read these tests:**

- `contains(...)` protects that the message includes the right amount; other parts do not have to match identically.
- `startsWith(...)` protects the message prefix, such as a convention requiring the order ID at the start.
- `endsWith(...)` protects the confirmation status suffix.
- `matches(...)` protects **the entire structure**, including order ID format, amount, and delimiters.
- `eq("lan@example.test")` protects the recipient and ensures **all parameters** of `send(...)` use matchers in the same call.
- The invalid-data test needs no stubbing; it checks that no side effect occurs.

To illustrate the mechanics, four tests demonstrate the same behavior at four matching granularities. **In a real project, you do not need to keep four redundant tests**: choose one or a few conditions representing important business contracts, avoiding duplication and unnecessary wording checks.

## 5. contains: A Substring Must Appear

`contains(String substring)` is used when you want to verify a string includes a **literal** piece of text anywhere inside it.

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

This condition still matches if the message is:

```text
Dear customer, your order O-123 has been recorded.
```

However, it **does not prove the position** of `O-123` nor the overall format. For example, `"Error: O-123 cancelled"` also contains `O-123`.

When choosing `contains`, ask:

1. Is merely appearing sufficient for the business requirement?
2. Could it appear in **the wrong context** within the text?
3. Should status, recipient, or event type also be checked?

If the contract requires **the order ID right at the beginning**, `startsWith` expresses the intent better. If the entire structure matters, `matches` or assertions on a structured payload object may fit better.

`contains` is case-sensitive: `contains("PAID")` does not match `"paid"`. Nor does it automatically trim spaces or normalize Unicode.

## 6. startsWith: Checking Only the Beginning

`startsWith(String prefix)` verifies the actual string begins with a specific prefix:

```java
verify(messages).send(
        eq("lan@example.test"),
        startsWith("Order confirmed O-123")
);
```

This matcher fits when the contract requires a stable message header while allowing later details to vary:

```text
Order confirmed O-123 | Amount: 250000 VND | ...
```

**Watch out for overly short prefixes:** `startsWith("O")` can match unrelated messages. Conversely, an overly long prefix covering greetings or volatile formatting makes tests hard to maintain. Pick a **business-meaningful prefix**, such as a transaction type or specific order ID.

Another use case is stubbing by identifier prefix:

```java
interface LookupPort {
    java.util.Optional<String> load(String key);
}

LookupPort lookup = org.mockito.Mockito.mock(LookupPort.class);

when(lookup.load(startsWith("order:")))
        .thenReturn(java.util.Optional.of("ORDER_DATA"));
```

Here `when(...)` requires a static import from `Mockito`. Only calls whose key starts with `"order:"` match this stub; `"user:123"` uses the mock's default answer unless another stub exists. This illustrates the matcher in **stubbing**; a business unit test should still verify the service passes the exact key if the key is part of the contract.

## 7. endsWith: Checking Only the Ending

`endsWith(String suffix)` verifies the end of a string:

```java
verify(messages).send(
        eq("lan@example.test"),
        endsWith("Status: CONFIRMED")
);
```

Another practical use is verifying a filename extension suffix:

```java
interface UploadPort {
    void upload(String path, byte[] content);
}

UploadPort uploads = org.mockito.Mockito.mock(UploadPort.class);
// Assume production code just called uploads.upload(...).
verify(uploads).upload(endsWith(".csv"), any(byte[].class));
```

This snippet illustrates `verify` syntax with `UploadPort`; it requires static imports for `verify` and `any`, and an **actual upload call during Act** for the test to pass.

`endsWith(".csv")` matches `"reports.csv"` but not `"reports.csv.tmp"`. It does not verify path safety, valid CSV contents, or actual file persistence. Those are separate contracts needing separate tests.

## 8. matches: Full-String Regex Matching

`matches(String regex)` uses Java regular expressions. Unlike `contains`, regexes can express length, character classes, alternation, and multi-part structure.

Suppose an order code must be `O-` followed by exactly three digits:

```java
matches("O-\\d{3}")
```

Matches:

```text
O-123
```

Does not match:

```text
Code O-123
O-1234
O-ABC
```

Crucial point: `matches` requires the regex to **match the entire string**, just like Java's `Pattern.matches(regex, actual)` or `actual.matches(regex)`. It **does not** search for a regex match inside a substring like `Matcher.find()`.

To check whether a string contains a regex-shaped segment, wrap both sides with `.*`:

```java
matches(".*O-\\d{3}.*")
```

However, if the requirement is simply the presence of a **fixed** substring `"O-123"`, prefer `contains("O-123")` because it is simpler and less error-prone.

### Common Regexes in Tests

| Regex Written as Java String | Meaning | Sample Matching String |
| --- | --- | --- |
| `"ORD-\\d{4}"` | `ORD-` and exactly 4 digits | `"ORD-0042"` |
| `"USER-[A-Z]{2}-\\d+"` | 2 uppercase letters and at least one digit | `"USER-VN-12"` |
| `"INV-\\d{4}\\.pdf"` | Invoice filename; `.` is a literal dot | `"INV-2026.pdf"` |
| `"A\\+B"` | Fixed string containing a plus sign `+` | `"A+B"` |
| `"(?i)paid"` | Case-insensitive match for `paid` | `"PAID"` or `"Paid"` |
| `"\\d{1,3}"` | From 1 to 3 digits | `"42"` |

These patterns only illustrate regexes; **they do not replace application validators for email, URL, paths, or monetary amounts**. If a regex is an important contract shared by production and tests, consider a dedicated value type or validator rather than duplicating regexes everywhere and assuming tests validate the validator itself.

## 9. Two Escaping Layers: Regex and Java String

A very common mistake is writing:

```java
// Wrong: Java rejects \d as an escape sequence in a string literal.
matches("O-\d{3}")
```

In Java source code, use **two backslashes** to pass a single backslash into the regex:

```java
// Right: the regex received is O-\d{3}.
matches("O-\\d{3}")
```

For characters with special regex meaning, escape at **both the regex layer and the Java String layer**:

```java
// Literal dot, not "any single character".
matches("invoice-\\d+\\.pdf")

// Literal pipe, not regex alternation.
matches("PAID\\|CONFIRMED")
```

Compare:

```java
contains("invoice-42.pdf")      // Everything is literal characters.
matches("invoice-\\d+\\.pdf") // Invoice number varies, .pdf suffix is fixed.
```

For literals with special characters coming from input data, `Pattern.quote(...)` prevents treating them as regex syntax:

```java
String extension = ".csv";
String regex = ".*" + java.util.regex.Pattern.quote(extension);

verify(uploads).upload(matches(regex), any(byte[].class));
```

Yet if the goal is **only checking the file extension**, `endsWith(".csv")` is much clearer. Use regexes when the pattern genuinely has variable parts to describe.

## 10. Crucial Rule: Use Matchers for All Arguments

When combining argument matchers in a mock invocation, **every argument of that invocation must be supplied via a matcher**.

Wrong example:

```java
// Wrong: argument 1 is a plain String, argument 2 is a matcher.
verify(messages).send("lan@example.test", contains("O-123"));
```

Mockito can throw `InvalidUseOfMatchersException` because the number of registered matchers does not equal the number of parameters in the call.

Fix using `eq(...)`:

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

The same principle applies to stubbing:

```java
interface TemplatePort {
    String render(String templateCode, String locale);
}

TemplatePort templates = org.mockito.Mockito.mock(TemplatePort.class);

when(templates.render(startsWith("ORDER-"), eq("vi-VN")))
        .thenReturn("Vietnamese template");
```

If you want to match **all** arguments exactly, you do not need any matchers:

```java
when(templates.render("ORDER-CONFIRMED", "vi-VN"))
        .thenReturn("Vietnamese template");
```

Conversely, once you use a matcher for `templateCode`, use `eq("vi-VN")` for `locale`. `eq(...)` checks via equality; for `String`, that essentially compares content. It does not require passing two objects with the same reference.

### Matchers Are Not Data to Store in Variables

Do not write:

```java
// Misuse: a matcher does not return a meaningful String value.
String desired = contains("O-123");
verify(messages).send(eq("lan@example.test"), desired);
```

`contains(...)` registers a matcher with Mockito and returns a dummy value to satisfy Java syntax. Call matchers **directly inside** `when(...)` or `verify(...)`. If you want to reuse a complex condition, write a helper returning `ArgumentMatcher<String>` for `argThat(...)`, or a clearly named assertion/verification helper.

## 11. Null, Empty Strings, and Case Sensitivity

### 11.1. Null Does Not Match

Specialized string matchers do not accept an actual `null` argument:

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

If the service sends `body == null`, `contains(...)` will not match. When the contract permits or requires `null`, use the appropriate matcher, for example:

```java
verify(messages).send(eq("lan@example.test"), isNull());
```

This requires a static import of `org.mockito.ArgumentMatchers.isNull`. If you want to accept both `null` and a string satisfying a custom condition, use `argThat(...)` with an explicit `null` check:

```java
verify(messages).send(
        eq("lan@example.test"),
        argThat(body -> body == null || body.startsWith("Order confirmed"))
);
```

Import `argThat`. **Do not** loosen a matcher to accept `null` unless the contract truly permits it; sending an outgoing message with a `null` body is usually a bug the test should catch.

### 11.2. Empty String Is a Special Case

Do not use `contains("")`, `startsWith("")`, or `endsWith("")` to prove valid content. In Java, every non-null string contains, starts with, and ends with the empty string. To test for a **non-empty** string, use:

```java
verify(messages).send(
        eq("lan@example.test"),
        argThat(body -> body != null && !body.isBlank())
);
```

If you specifically want to match an exact empty string, `eq("")` states the intent directly.

### 11.3. Case Sensitivity and Whitespace

`contains`, `startsWith`, and `endsWith` are **case-sensitive** and whitespace-sensitive by default. `matches` is also case-sensitive unless the regex enables the appropriate flag.

```java
matches("(?i)confirmed")  // Matches "CONFIRMED", "confirmed", "Confirmed".
```

If `body` spans multiple lines, note that ordinary `.` in regex **does not match newline characters** unless DOTALL is enabled, e.g., `(?s).*`. If the business check only cares about a fixed snippet inside a multi-line message, `contains(...)` is much simpler than a long format-coupled regex.

Do not automatically `trim()` or lowercase inside a matcher unless the test intentionally permits those variations. Whitespace or casing can itself be a display requirement worth protecting.

## 12. Both Overly Broad and Overly Strict Regexes Cause Problems

For example, `matches(".*")` protects virtually nothing beyond the string being non-null and regex-matchable. Conversely, a regex checking an entire greeting, customer name, spacing, punctuation, and footer can turn tests red over a minor marketing copy edit.

| What the test actually needs | Usually appropriate choice | Avoid |
| --- | --- | --- |
| Body contains a specific order ID | `contains("O-123")` | Overly broad `matches(".*")` |
| Body must begin with transaction identifier | `startsWith("Order confirmed O-123")` | `contains("O-123")` when position matters |
| Filename must end with `.csv` | `endsWith(".csv")` | Complex regex for a fixed suffix |
| Code has exactly three digits | `matches("O-\\d{3}")` | `contains("O-")` which ignores digits |
| Entire display sentence must be exact | `eq(expectedMessage)` or assert returned data | Arbitrary regex losing clarity |
| Complex multi-field business condition | Matcher on DTO/`ArgumentCaptor` or output assertion | Regex against an object's `toString()` |

A regex supplied by users or external data can contain unexpected metacharacters or patterns causing **expensive backtracking**. Do not assemble regexes arbitrarily from untrusted strings; use `Pattern.quote` for literal segments and keep unit-test patterns simple.

## 13. Matchers in Stubbing: Understanding Response Scope

Matchers are not limited to `verify`; they also determine **which calls receive stubbed results**.

```java
import java.util.List;

interface TagSearch {
    List<String> search(String query);
}

TagSearch search = org.mockito.Mockito.mock(TagSearch.class);

when(search.search(startsWith("sku:")))
        .thenReturn(List.of("BOOK-001"));
```

This example has two outcomes:

```java
// Matches matcher -> receives stubbed result.
List<String> bySku = search.search("sku:BOOK-001");

// Does not match matcher -> uses mock's default answer (usually empty List).
List<String> byTitle = search.search("title:Java");
```

This is a **matcher mechanics illustration**, not a real search-logic test. When writing service tests:

1. Run the **real service**.
2. Stub dependencies only for queries needed by the scenario.
3. Assert business outcomes, rather than merely asserting that the mock returned its configured data.
4. When query content is an important contract, verify the exact query or use a sufficiently strict matcher.

### Matcher Scope and Strict Stubbing

Suppose a test stubs:

```java
when(search.search(startsWith("sku:")))
        .thenReturn(List.of("BOOK-001"));
```

yet the service calls `search("title:Java")`. The stubbing fails to match; depending on strictness and context, Mockito may report an argument mismatch or return a default answer. **Do not immediately "fix" it by switching to `anyString()`**: first determine whether the service is actually supposed to search by the `sku:` prefix. Overly broad matchers let tests pass even when the code sends wrong queries.

## 14. When to Use eq, argThat, or ArgumentCaptor Instead of These Four Matchers?

The four string matchers are a solid choice when the parameter's contract genuinely involves simple character relationships. Other tools are clearer in certain cases:

- **`eq(expected)`:** when the entire string is a protocol value or code that must match identically.
- **`argThat(predicate)`:** when matching logic is more involved, such as non-blank strings containing two distinct fields.
- **`ArgumentCaptor<String>`:** when you want to inspect the actual content and run multiple JUnit assertions with readable failure messages.
- **Structured objects:** if you can pass a `NotificationPayload` containing `orderId`, `amount`, and `status` instead of concatenating a string and parsing it back with regexes, tests are usually much easier to maintain.

Example with `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<String> bodyCaptor = ArgumentCaptor.forClass(String.class);

service.confirm("lan@example.test", "O-123", 250_000L);
verify(messages).send(eq("lan@example.test"), bodyCaptor.capture());

String body = bodyCaptor.getValue();
assertTrue(body.contains("O-123"));
assertTrue(body.endsWith("Status: CONFIRMED"));
```

This snippet requires `import static org.junit.jupiter.api.Assertions.assertTrue;`. If there is only **one** string condition, `contains` or `endsWith` directly inside `verify` is usually shorter. Use a captor when multiple assertions on the same parameter add value or when you need to inspect the sent object in detail.

Remember: **verification does not prove the external system successfully processed the request**. To test real SMTP, HTTP, or message brokers, you need integration/contract tests at the adapter layer.

## 15. Common Errors and How to Fix Them

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Mixing `contains(...)` with a raw String argument in the same call | Wrap the other argument with `eq(...)` or use matchers for all arguments |
| `matches("O-\\d{3}")` does not match `"Code O-123"` | Regex requires **full-string match** by default | Use `contains` for fixed substrings, or `.*...*` for regex substrings |
| `matches("a.b")` matches unexpectedly | `.` in regex means any character | Use `"a\\.b"` in Java or `contains("a.b")` |
| Regex fails to compile in Java | Used `"\d"` instead of `"\\d"` | Two escaping layers: Java string literal `"\\d"` |
| Verify fails when argument is `null` | String matchers do not match `null` | Review the contract; use `isNull` or `argThat` if genuinely needed |
| Verify breaks when wording changes | Matcher checks too many formatting details | Check only the contractual substring/prefix/suffix, or use a structured payload |
| Test stays green even when service passes wrong query | `anyString()` or overly broad regex | Pick a tighter matcher and add negative cases |
| Used matcher outside `when`/`verify` | Matchers return dummy values, not normal predicates | Use `String.contains` or `Pattern` when checking data directly |
| Regex uses pipe `|` with unexpected results | Pipe is regex alternation | Escape the pipe in both regex and Java string; see Section 9 |

Before changing a failing matcher, read the **actual argument Mockito reports**. The test might be catching a real bug such as sending to the wrong recipient, missing an order ID, or wrong status; never loosen a matcher to turn a test green before understanding the difference.

## 16. Practice Exercises

Suppose the system has a port:

```java
interface AuditPort {
    void record(String category, String detail);
}
```

The real service writes an audit record after order creation, formatted roughly as:

```text
order=O-804 | action=CREATED | actor=user-42 | result=SUCCESS
```

Write Mockito unit tests for four independent requirements:

1. **Substring:** detail must contain `"action=CREATED"`.
2. **Prefix:** detail must start with `"order=O-804"`.
3. **Suffix:** detail must end with `"result=SUCCESS"`.
4. **Regex:** detail must follow `order=O-` + exactly three digits + `" | action=CREATED | actor=user-"` + one or more digits + `" | result=SUCCESS"`.

In all tests, `category` must be exact `"ORDER"`. Use `eq("ORDER")` combined with the matcher for `detail`. Do not stub `record(...)` because it is a `void` method on the mock; just verify the interaction that actually occurs.

### Sample Matcher Solutions

```java
verify(audit).record(eq("ORDER"), contains("action=CREATED"));

verify(audit).record(eq("ORDER"), startsWith("order=O-804"));

verify(audit).record(eq("ORDER"), endsWith("result=SUCCESS"));

verify(audit).record(
        eq("ORDER"),
        matches(
            "order=O-\\d{3} \\| action=CREATED"
            + " \\| actor=user-\\d+ \\| result=SUCCESS"
        )
);
```

These lines are **independent hints** and must be placed in tests that actually invoke the service so `audit.record(...)` runs; `audit` is a mock of `AuditPort`. In practice, you can pick fewer matchers if only certain conditions belong to the contract.

Try changing the body to `"order=O-804 | action=FAILED | actor=user-42 | result=SUCCESS"` and predict which matchers still match. Then try changing `category` to `"USER"`: all verify calls using `eq("ORDER")` must fail. This exercise demonstrates **the relative strength/weakness of each matching condition**.

## 17. Key Takeaways

**`contains`, `startsWith`, and `endsWith` match literal characters** by substring, prefix, and suffix respectively. **`matches` evaluates a regex against the entire string**, requiring care with regex syntax and escaping inside Java string literals. None of the four match `null`.

In Mockito, matchers must sit inside **stubbing or verification**, and **all arguments in the same call** must use matchers once any matcher is used; `eq(...)` handles parameters needing exact equality. Choose matchers that express true business requirements, paired with output assertions and just enough side-effect verification—neither loosening conditions to hide bugs nor overspecifying phrasing that can change during refactoring.
