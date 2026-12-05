# Time Units and Configuring Expiration via Application Properties

## 1. Why Are Time Units a Data Correctness Issue?

A configuration mistake can cause a document to expire after **900 milliseconds** instead of **900 seconds**, or cause a verification code to be extended by another five minutes every time a user retries. With Spring Data Couchbase, these bugs easily appear when mixing annotation seconds, Spring Boot `Duration` values, Couchbase Java SDK expiry options, and server-side `maxTTL`.

This lesson belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module focuses on building a Couchbase data access layer via document mapping, repositories, `CouchbaseTemplate`, and SQL++; while covering buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

After this lesson, you will be able to:

1. Distinguish **seconds** in `@Document(expiry = ...)` from duration syntax in `application.yml`.
2. Bind `30s`, `15m`, `2h`, or `PT15M` into `java.time.Duration`.
3. Organize application properties for TTL, validate units, and reject invalid values.
4. Pass bound values into the Couchbase SDK or Spring Data mapper according to supported versions.
5. Distinguish relative TTL from absolute deadlines, and TTL reset from preserve expiry.
6. Verify effective expiry when a bucket/collection has `maxTTL` and write regression tests.

Examples use compatible Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x. Expression APIs and expiry value types must be verified against the Javadoc of the **version in use**.

## 2. Four Ways to Express Expiration That Should Not Be Equated

| Representation | Where Used | Interpretation |
| --- | --- | --- |
| `@Document(expiry = 900)` | Spring Data Couchbase annotation | Typically **900 seconds**, i.e., 15 minutes |
| `app.couchbase.expiration.cart: 30m` | App-defined YAML bound to `Duration` | 30 minutes |
| `Duration.ofMinutes(30)` | Java SDK `expiry(Duration)` | 30 minutes relative to mutation time |
| `Instant.parse("2026-12-01T00:00:00Z")` | Java SDK `expiry(Instant)` | Absolute UTC timestamp |

`Duration` is the length of a time span, not a point in time. `Instant` is a UTC timestamp, not a number of minutes from now. `@Document(expiry)` is entity metadata, unlike `spring.couchbase.env.timeouts.kv`, which only bounds the **wait time for a KV operation**.

### 2.1. Units in Spring Boot `Duration`

| Value | When Bound to `Duration` | Pitfall |
| --- | --- | --- |
| `500ms` | 500 milliseconds | Document expiry should not rely on millisecond precision |
| `30s` | 30 seconds | Readable, suited for tests or short TTLs |
| `15m` | 15 minutes | Suitable for idle sessions |
| `2h` | 2 hours | Suitable for caches/carts if policy dictates |
| `1d` | 24 hours | Differs from "end of calendar day" in a timezone |
| `PT15M` | 15 minutes (ISO-8601 duration) | Must distinguish `M` as minutes in the time part |
| `900` | Defaults to **900 ms** for `Duration` in Boot | Never use bare numbers when you mean 900 seconds |

Write units explicitly. If an API expects **whole integer seconds**, `900s` and `15m` are semantically equivalent, but the integer `900` in an annotation does not imply that a bare property value `900` also means seconds.

### 2.2. Timezones and "One Calendar Day"

`Duration.ofDays(1)` is 24 hours. It does not automatically mean "until 00:00 tomorrow Hanoi time" or "until the end of the promotion day." When business rules have calendar-day boundaries, use `LocalDate` with `ZoneId` to construct an `Instant`. In systems with DST, a calendar day can even be 23 or 25 hours long.

## 3. Start from Business Policy, Not from YAML

An e-commerce system has the keyspace:

~~~text
Bucket commerce
├── Scope catalog
│   └── Collection products
└── Scope checkout
    ├── Collection carts
    ├── Collection sessions
    └── Collection otp_codes
~~~

| Data Type | Policy | Recommended Representation |
| --- | --- | --- |
| Product | Does not auto-expire | No document TTL, check `maxTTL` |
| Cart | 30 minutes after valid edits | `Duration`, intentionally extended |
| Session | 15-minute idle, max 8 hours from creation | Two `Duration`s and the earlier deadline |
| OTP | 5 minutes from issuance, no extension on wrong input | Fixed deadline or preserve expiry |
| Campaign | Expires 00:00 UTC Dec 1, 2026 | `Instant` |

The same "5 minutes" value behaves differently depending on whether it **extends** or **does not extend**—that decides how the document is written. The right unit is only a necessary condition; business logic must define when TTL is reset.

## 4. Declaring Application Properties in `application.yml`

Example:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:commerce}"

app:
  couchbase:
    expiration:
      cart: "${CART_TTL:30m}"
      otp: "${OTP_TTL:5m}"
      session-idle: "${SESSION_IDLE_TTL:15m}"
      session-absolute: "${SESSION_ABSOLUTE_TTL:8h}"
~~~

Distinguish the property consumers:

- `spring.couchbase.*`: SDK configuration group supported by Spring Boot.
- `spring.data.couchbase.bucket-name`: default bucket for Spring Data.
- `app.couchbase.expiration.*`: **application-defined properties**, which have no effect on documents unless Java code binds and uses them.

Environment variable names such as `CART_TTL`, `OTP_TTL`, etc. are project conventions. They are not special Couchbase options. Credentials must be supplied via runtime secrets; never commit passwords into source control.

**Note:** do not invent a key like `spring.data.couchbase.ttl: 15m` and assume Boot will apply expiry to every repository. A property outside the configuration API or unused by code will be ignored.

## 5. Binding to `Duration` with `@ConfigurationProperties`

Use a record so TTL controls have a single entry point:

~~~java
package com.example.checkout.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.couchbase.expiration")
public record ExpirationProperties(
        Duration cart,
        Duration otp,
        Duration sessionIdle,
        Duration sessionAbsolute
) {
    public ExpirationProperties {
        requirePositive("cart", cart);
        requirePositive("otp", otp);
        requirePositive("sessionIdle", sessionIdle);
        requirePositive("sessionAbsolute", sessionAbsolute);
    }

    private static void requirePositive(String name, Duration value) {
        if (value == null || value.isZero() || value.isNegative()) {
            throw new IllegalArgumentException(
                    "Invalid expiration: " + name
            );
        }
    }
}
~~~

Meaning:

1. Spring Boot converts `"30m"` into `Duration.ofMinutes(30)`.
2. `session-idle` binds to `sessionIdle` via relaxed binding rules.
3. The constructor rejects missing, zero, or negative values because all four TTLs here are **strictly positive**.
4. The record does not connect to Couchbase; it only holds the validated policy.

Enable scanning:

~~~java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
~~~

If you do not use `@ConfigurationPropertiesScan`, you can declare `@EnableConfigurationProperties(ExpirationProperties.class)` on an appropriate configuration class. Do not register it twice.

**Do not confuse `@ConfigurationPropertiesScan` with entity scanning or repository scanning.** It only discovers application-defined configuration property classes.

### 5.1. Should `0s` Be Allowed?

For OTPs, `0s` is normally a misconfiguration and should **fail fast**. For caches where "0 means no automatic expiration," zero may be acceptable, but it must be governed by a dedicated policy rather than applying the exact same validation to every entity.

`Duration.ZERO` in Java and an expiry value of 0 in Couchbase also do not necessarily guarantee a document lives forever: bucket/collection `maxTTL` can still cap its lifetime.

## 6. Passing Properties into SDK Mutations

Example of writing a cart via the Couchbase Java SDK, using Spring Data's client factory instead of creating a new cluster:

~~~java
package com.example.checkout.service;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import com.example.checkout.config.ExpirationProperties;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;
import org.springframework.stereotype.Service;

@Service
public class CartWriter {

    private final Collection carts;
    private final ExpirationProperties expiration;

    public CartWriter(
            CouchbaseClientFactory factory,
            ExpirationProperties expiration) {
        this.carts = factory.getBucket()
                .scope("checkout")
                .collection("carts");
        this.expiration = expiration;
    }

    public void saveCart(String userId, int itemCount) {
        carts.upsert(
                "cart::" + userId,
                JsonObject.create()
                        .put("userId", userId)
                        .put("itemCount", itemCount),
                UpsertOptions.upsertOptions()
                        .expiry(expiration.cart())
        );
    }
}
~~~

`UpsertOptions.expiry(Duration)` specifies the relative TTL for **this mutation**. Assuming `cart = 30m` and no shorter `maxTTL` applies, the expected deadline is calculated from write time. When `saveCart` runs again, the relative TTL may be reset.

This example assumes bucket `commerce`, scope `checkout`, and collection `carts` already exist. Obtaining a handle does not create resources on the server. You also do not need to call `Cluster.connect()` or `disconnect()` per request.

**Limitation of using the SDK directly:** JSON operations do not automatically apply `@Document`, `@Version`, or Spring Data converters. If both a repository and the SDK modify the same document, you must align mapping, CAS, and expiry policies.

## 7. `@Document(expiry = ...)` Accepts Seconds, Not Arbitrary `Duration`

An entity with a static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 900) // 900 seconds = 15 minutes
public class LoginSessionDocument {

    @Id
    private String id;
    private String userId;

    protected LoginSessionDocument() {
    }

    public LoginSessionDocument(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
}
~~~

In supported Spring Data Couchbase versions, `expiry = 900` specifies seconds in the class metadata. This is a **compile-time** value.

You can use a constant:

~~~java
public final class ExpiryConstants {
    public static final int SESSION_SECONDS = 15 * 60;

    private ExpiryConstants() {
    }
}
~~~

~~~java
@Document(expiry = ExpiryConstants.SESSION_SECONDS)
public class AnotherSessionDocument {
    // ...
}
~~~

You cannot replace a numeric annotation attribute with a Spring placeholder string:

~~~java
// WRONG if the expiry attribute requires a compile-time integer:
@Document(expiry = "${app.couchbase.expiration.session-idle}")
public class InvalidSessionDocument {
}
~~~

Java annotations must satisfy type and compile-time constant rules; `@Value` or YAML cannot mutate an `int` inside an already compiled class. If you want a property-configured TTL directly on the annotation, you need an **expression** API supported by your Spring Data version.

## 8. Using Expiry Expressions from Properties: Verify Your Version

Some Spring Data Couchbase versions provide an `expiryExpression` attribute on `@Document`. If your release confirms support for placeholders and the expected value type, you can use this pattern:

~~~yaml
app:
  couchbase:
    expiration:
      session-seconds: 900
~~~

~~~java
import org.springframework.data.couchbase.core.mapping.Document;

// Conditional example: verify Javadoc and mapping behavior of your version.
@Document(
        expiryExpression = "${app.couchbase.expiration.session-seconds}"
)
public class PropertyDrivenSessionDocument {
    // @Id and actual properties.
}
~~~

Why use `session-seconds` instead of `session-idle: 15m`? Because **if the mapper expects the expression result to be a number of seconds**, the string `900` has a clearer type/unit than `15m`. Do not assume the mapper binds expressions to `Duration` the way `@ConfigurationProperties` does.

Before deploying, verify:

1. Does `expiryExpression` exist on the annotation in your actual artifact?
2. Does the mapper resolve `${...}` in this attribute?
3. Must the expression return `int`, `long`, `Duration`, or another type?
4. If both `expiry` and `expiryExpression` are declared, which one takes precedence?
5. Does a repository update reset TTL or preserve expiry?
6. Does the mapping work with the reactive repository/template you are using?

Do not copy syntax from a newer release into an older release without checking.

### 8.1. Inspecting the Real API

Open the Javadoc/IDE view of `org.springframework.data.couchbase.core.mapping.Document` in your resolved dependency. A simple reflection snippet can reveal the **method names** declared on the annotation:

~~~java
import java.util.Arrays;
import org.springframework.data.couchbase.core.mapping.Document;

Arrays.stream(Document.class.getDeclaredMethods())
        .map(method -> method.getName())
        .sorted()
        .forEach(System.out::println);
~~~

Reflection does **not** prove how Spring resolves properties. Once you confirm the API exists, run an integration test against real Couchbase.

### 8.2. Avoiding Two Sources of Truth

The two properties below describe the same session yet can drift out of sync:

~~~yaml
app:
  couchbase:
    expiration:
      session-idle: 15m
      session-seconds: 900
~~~

If a developer changes `session-idle` to `20m` but forgets `session-seconds`, SDK code and the entity mapper will apply different TTLs. Choose one write path with a **single authoritative configuration source**, or add tests asserting the two values stay equivalent.

## 9. When You Must Convert `Duration` to Whole Seconds

Some APIs require an integer instead of `Duration`. If runtime conversion is necessary, do not silently truncate fractions:

~~~java
import java.time.Duration;

static int requireWholePositiveSeconds(Duration ttl) {
    if (ttl == null || ttl.isZero() || ttl.isNegative()) {
        throw new IllegalArgumentException("TTL must be positive");
    }
    if (ttl.getNano() != 0) {
        throw new IllegalArgumentException(
                "TTL must have whole-second precision"
        );
    }
    return Math.toIntExact(ttl.getSeconds());
}
~~~

Risks:

- `Duration.ofMillis(1500).toSeconds()` drops the half second.
- `Math.toIntExact` catches overflow when seconds no longer fit in an `int`.
- `Duration.ofMillis(500)` can be wrongly truncated to 0 if only whole seconds are extracted.
- A low-level API may interpret numeric expiry with different relative/absolute semantics; do not guess from the `int` type alone.

This helper processes a **runtime value**; it does not make the result a compile-time constant for `@Document(expiry = ...)`. When the SDK already accepts `Duration`, you usually do not need to convert it to `int`.

## 10. Relative Expiry and Absolute Deadlines

The YAML value `cart: 30m` expresses "live for 30 more minutes when TTL is applied." However, a campaign ending at 00:00 UTC on December 1, 2026 requires `Instant`:

~~~java
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Instant deadline = Instant.parse("2026-12-01T00:00:00Z");

campaigns.upsert(
        "campaign::winter",
        JsonObject.create().put("name", "Winter"),
        UpsertOptions.upsertOptions().expiry(deadline)
);
~~~

To "expire at the start of December 1 in Vietnam time":

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant localMidnight = LocalDate.of(2026, 12, 1)
        .atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
~~~

These two timestamps are **not the same**: 00:00 Vietnam time occurs seven hours earlier than 00:00 UTC. If a property configures a deadline, use ISO-8601 with an explicit `Z` or offset, such as:

~~~yaml
app:
  campaign:
    winter-end-at: "2026-12-01T00:00:00Z"
~~~

`Duration.ofDays(1)` is not a substitute for a specific calendar date.

## 11. Lifetimes Can Differ Across Environments

For a test profile, you can use shorter TTLs for integration tests. Example YAML with two documents:

~~~yaml
app:
  couchbase:
    expiration:
      cart: 30m
      otp: 5m
      session-idle: 15m
      session-absolute: 8h

---
spring:
  config:
    activate:
      on-profile: test-expiry

app:
  couchbase:
    expiration:
      cart: 30s
      otp: 10s
      session-idle: 20s
      session-absolute: 1m
~~~

Ensure the `test-expiry` profile is **never** enabled in production. Spring Boot has property source precedence rules; to know the final TTL, inspect active profiles, environment variables, and the bound record rather than looking only at the default YAML file.

### 11.1. Changing Config Does Not Change Existing Documents

If the team reduces `cart` from `30m` to `15m`, documents written earlier may still keep their old deadlines. `@ConfigurationProperties` only supplies values for operations applying the policy **after the change takes effect**.

When you need to shorten the TTL of existing documents, design a keyspace migration/`touch` job, control load, and check CAS. Do not blindly touch an entire collection without assessing business impact.

## 12. Server `maxTTL` Can Cap Application Values

Couchbase Server can configure a maximum TTL at the bucket or collection level, depending on version and policy. This is a **server-side configuration**, not an `app.*` property.

| Application Property | Server Policy | Behavior to Verify |
| --- | --- | --- |
| `cart: 30m` | No shorter `maxTTL` | Typically expires after ~30 minutes |
| `cart: 30m` | Collection `maxTTL` 10 minutes | Server may shorten the lifetime |
| No expiry declared | Collection `maxTTL` enabled | Document may still auto-expire |
| `otp: 5m` | Collection `maxTTL` 2 minutes | OTP may expire sooner than required |
| `product: 0s` | Bucket has `maxTTL` | Does not guarantee products won't auto-expire |

~~~mermaid
flowchart LR
    A["YAML TTL = 30m"] --> B["Bound Duration"]
    B --> C["Mutation options"]
    C --> D["Couchbase Server"]
    E["Bucket / Collection maxTTL"] --> D
    D --> F["Actual expiry metadata"]
~~~

Therefore, **having the right bound value does not guarantee the final expiry matches business policy**. Check the server configuration and read document metadata. Precedence/inheritance of `maxTTL` between bucket and collection must be confirmed on the running server version.

## 13. Updates: Reset, Preserve, or Touch?

Suppose a document is written at 10:00 with a 15-minute TTL and updated at 10:10:

~~~text
10:00: create document with 15-minute TTL
10:15: original deadline
10:10: update a field
~~~

There are three outcome groups:

- **Reset:** sets a new 15-minute TTL → deadline shifts near 10:25.
- **Preserve:** retains old expiry → still expires near 10:15.
- **No expiry specified:** result depends on the operation, mapper, and server; do not assume preserve.

SDK preserve example:

~~~java
import com.couchbase.client.java.kv.ReplaceOptions;

sessions.replace(
        sessionId,
        completeUpdatedJson,
        ReplaceOptions.replaceOptions().preserveExpiry(true)
);
~~~

This illustrates the case where `completeUpdatedJson` contains the full document content. `replace` is not a partial update. Preserving expiry does **not** prevent concurrent update conflicts: if there are two writers, add CAS/`@Version` per business requirements.

Intentional extension:

~~~java
carts.touch("cart::u-42", expiration.cart());
~~~

Call `touch` only when business logic permits it, such as **after modifying the cart**. If every cart view calls `touch`, the TTL becomes sliding on every read, deviating from "30 minutes after the latest cart edit."

## 14. Sessions Requiring Both Idle TTL and Hard Deadline

A session may require:

~~~yaml
app:
  couchbase:
    expiration:
      session-idle: 15m
      session-absolute: 8h
~~~

Suppose `issuedAt` = 09:00 and the user is active at 16:50. Idle deadline = 17:05; absolute deadline = 17:00. **The effective expiry must be 17:00.**

Deadline calculation helper:

~~~java
import java.time.Duration;
import java.time.Instant;

static Instant effectiveDeadline(
        Instant issuedAt,
        Instant now,
        Duration idleTtl,
        Duration absoluteLifetime) {

    Instant idleDeadline = now.plus(idleTtl);
    Instant absoluteDeadline = issuedAt.plus(absoluteLifetime);

    return idleDeadline.isBefore(absoluteDeadline)
            ? idleDeadline
            : absoluteDeadline;
}
~~~

If the result is already in the past, the application must reject the session per policy; it must not issue a "new" session by silently resetting `issuedAt`. When applying the session expiry in the SDK, reuse the same computed `Instant` instead of adding a fresh `Duration` on every retry.

## 15. Testing Property Binding Separately Without Couchbase

A unit test can prove `30m` is parsed properly and therefore catch `900` being interpreted as milliseconds right at the configuration layer.

~~~java
import java.time.Duration;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

class ExpirationPropertiesBindingTest {

    @Test
    void bindsExplicitTimeUnits() {
        var source = new MapConfigurationPropertySource(Map.of(
                "app.couchbase.expiration.cart", "30m",
                "app.couchbase.expiration.otp", "5m",
                "app.couchbase.expiration.session-idle", "15m",
                "app.couchbase.expiration.session-absolute", "8h"
        ));

        ExpirationProperties props = new Binder(source)
                .bind(
                        "app.couchbase.expiration",
                        Bindable.of(ExpirationProperties.class)
                )
                .orElseThrow();

        assertThat(props.cart()).isEqualTo(Duration.ofMinutes(30));
        assertThat(props.otp()).isEqualTo(Duration.ofMinutes(5));
        assertThat(props.sessionIdle()).isEqualTo(Duration.ofMinutes(15));
        assertThat(props.sessionAbsolute()).isEqualTo(Duration.ofHours(8));
    }
}
~~~

Add tests for missing properties, zero, negative, and unparseable strings. If business rules forbid sub-second durations, also validate the nanoseconds component. This is a **configuration unit test**; it does not test Couchbase Server yet.

## 16. Verifying Expiry Metadata with the Couchbase Java SDK

After writing a document, verify what the server applied on the exact collection:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = carts.get(
        "cart::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(deadline ->
        System.out.println("Document expiry: " + deadline)
);
~~~

The `withExpiry(true)` API requests metadata in supported SDK versions. `expiryTime()` has an optional return type; do not assume an empty value means every API treats it as "no TTL." Read the exact Javadoc and compare against server state.

An integration test can:

1. Create an isolated key `ttl-test::UUID`.
2. Write the document with `UpsertOptions.expiry(props.otp())`.
3. Read expiry metadata immediately after writing.
4. Compare the expiry timestamp against the expected window, allowing clock/resolution tolerance.
5. Poll with a deadline to verify after expiry has passed, avoiding assertions at a single boundary millisecond.
6. Repeat after preserve/touch mutations to compare.
7. Test behavior in a collection with a known `maxTTL`.

Logical expiry and physical reclamation do not necessarily happen simultaneously. Tests should not use decreased disk usage as the sole proof of TTL.

## 17. Reactive, Retries, and Deadlines

Reactive SDK example:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import reactor.core.publisher.Mono;

Mono<?> write = carts.reactive().upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 2),
        UpsertOptions.upsertOptions()
                .expiry(expiration.cart())
);
~~~

Keep in mind:

- Creating a `Mono` does not mean the mutation has executed; a subscriber is required.
- Re-subscribing/retrying can apply a **new relative TTL**, unintentionally extending the deadline.
- Reactor `timeout(Duration.ofSeconds(2))` is a pipeline timeout, not document expiry.
- Cancellation does not guarantee a mutation already sent to the server is rolled back.
- In WebFlux, avoid calling `block()` on an event-loop thread.

On a mutation `AmbiguousTimeoutException`, the client cannot know whether the server wrote the data. Do not blindly retry business actions like issuing OTPs, incrementing inventory, or deducting funds; use idempotency keys, CAS/`@Version`, and outcome reconciliation.

## 18. Practice Scenario

A `checkout-service` has:

~~~text
commerce.checkout.sessions
commerce.checkout.carts
commerce.checkout.otp_codes
commerce.catalog.products
~~~

Requirements:

- OTP: 5 minutes from issuance, not extended after wrong attempts.
- Cart: 30 minutes from the latest cart edit.
- Session: 15-minute idle, 8-hour maximum absolute lifetime.
- Product: does not auto-expire.
- Collection `otp_codes` has a 2-minute `maxTTL`.
- A developer wrote `app.couchbase.expiration.otp: 300` assuming it meant 300 seconds.

**Resolve the following:**

1. Rewrite `300` as `5m` or `300s` when binding to `Duration`.
2. Build `ExpirationProperties` with validation to prevent missing/negative/zero TTLs.
3. Explain why a 2-minute `maxTTL` causes OTPs to expire before the 5-minute policy.
4. Compare `@Document(expiry = 300)`, version-specific expiry expressions, and SDK `expiry(Duration)`.
5. Design OTP updates to preserve the deadline and avoid extension on retries.
6. Extend carts only on valid cart modification events.
7. Compute session deadlines as `min(now + idleTTL, issuedAt + absoluteLifetime)`.
8. Write a unit test for the binder and an integration test reading expiry metadata.
9. Explain why changing configuration does not automatically adjust previously written documents.

**Guided Answers:** property values must use the right units and actually be wired into code; server policies may cap TTL; fixed deadlines must be preserved across updates/retries; testing at both configuration and server layers catches the full range of bugs.

## 19. Common Mistakes and Fixes

| Symptom | Possible Cause | Solution |
| --- | --- | --- |
| 15-minute TTL becomes sub-second | Binding `900` as milliseconds | Use `900s` or `15m` |
| `@Document(expiry)` ignores YAML changes | Numeric annotation requires a constant | Use version-supported expression or SDK/service |
| `app.*` property has no effect | No code consumes it | Check binder and mutations |
| TTL works locally, fails in staging | Different profile/environment variables | Inspect effective property sources |
| Server TTL is shorter than YAML | Bucket/collection `maxTTL` | Inspect server policy |
| OTP lives longer than 5 minutes | Update/reset/touch or retry | Preserve expiry / use absolute deadline |
| Expiry expression fails to compile | Different API version | Read dependency Javadoc |
| Expression compiles but TTL is wrong | Wrong result type/resolution | Read expiry metadata |
| Cart extends indefinitely | Calling `touch` on every view | Touch only on valid edit events |
| Calendar-day deadline off by hours | Confusing `Duration` with timezone | `LocalDate` + `ZoneId` + `Instant` |
| Reactive write never runs | Publisher not subscribed | Check subscription/errors |
| Document exists in KV but SQL++ misses it | Query/index/consistency | Diagnose Query separately |
| Document expired yet disk hasn't dropped | Physical purge is asynchronous | Check server metrics |

## 20. Pre-Production Checklist

- [ ] Every `Duration` in YAML has an explicit time unit suffix.
- [ ] Seconds in `@Document(expiry)` are not confused with Boot `Duration` defaults.
- [ ] `app.couchbase.expiration.*` is bound and used in write operations.
- [ ] Validation rejects missing, zero, negative, too-small, and too-large TTLs.
- [ ] Each TTL policy has one authoritative configuration source.
- [ ] `expiryExpression` is used only after verifying version/API support.
- [ ] Relative `Duration` and absolute `Instant` are clearly distinguished.
- [ ] Calendar-day/UTC/timezone rules are stated explicitly.
- [ ] Bucket and collection `maxTTL` settings have been checked.
- [ ] Reset, preserve, touch, and retry policies are defined per entity.
- [ ] Hard deadlines are enforced for sliding sessions when required.
- [ ] Unit tests cover binding and integration tests verify expiry metadata.
- [ ] Test profiles cannot be accidentally activated in production.
- [ ] Property changes account for previously written documents.
- [ ] CAS, transaction deadlines, and KV/Query timeouts are not confused with TTL.
- [ ] TTL is not treated as a guarantee of immediate physical erasure from backups/replicas.

## 21. Summary

**Time units are part of the data contract.** `@Document(expiry = 900)` typically means 900 **seconds**, whereas a Spring Boot `Duration` should be written as `15m` or `900s` instead of an ambiguous `900`. `Duration` is a relative length of time; `Instant` is an absolute timestamp.

Properties under `app.couchbase.expiration.*` do not apply TTL automatically: the application must bind, validate, and pass them to the SDK or a mapper expression mechanism **supported by the current Spring Data version**. Effective expiry also depends on `maxTTL` and reset/preserve behavior when documents are updated.

By unifying configuration sources and verifying metadata on Couchbase Server, your system can operate TTL reliably alongside repositories, `CouchbaseTemplate`, SQL++ indexes, CAS, transactions, and reactive APIs without compromising data correctness.
