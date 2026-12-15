# Combining Multiple Extensions in the Same `Locale` (Java 10+)

## 1. Overview and Objectives

`java.util.Locale` specifies more than just `language` and `region`. Under the **IETF BCP 47** language tag standard, a Locale can also carry **extensions** — additional segments describing specific preferences for calendar, numbering system, currency, week rules, preferred region conventions, and time zone.

For example, an application wants to keep English language and United States base region while requesting:
- Gregorian calendar;
- Latin digits;
- Euro currency;
- Monday as the first day of the week;
- Regional defaults from the United Kingdom;
- Time zone corresponding to New York.

These preferences can be recorded **simultaneously in the same Locale**, such as:

~~~text
en-US-u-ca-gregory-cu-eur-fw-mon-nu-latn-rg-gbzzzz-tz-usnyc
~~~

This is **one BCP 47 tag**, not six separate Locales. After this lesson, you will be able to:
1. Understand why a single **Unicode locale extension `u`** can hold multiple **key–type** pairs.
2. Distinguish multiple keywords inside `u` from multiple extension singletons such as `u` and `x`.
3. Use `Locale.Builder`, `Locale.forLanguageTag`, and `toLanguageTag` to create, read, and update properly.
4. Avoid accidentally dropping existing keywords when adding a new preference.
5. Understand the limitation: **a Locale storing a preference does not mean every formatting API supports that preference**.
6. Write and verify standalone, compilable Java 17+ code.

### Version Milestones to Distinguish

**Java 10** introduced **JEP 314 — Additional Unicode Language-Tag Extensions**: expanding support in relevant JDK classes for `cu` (currency), `fw` (first day of week), `rg` (region override), and `tz` (time zone). Earlier releases already supported preferences such as `ca` (calendar) and `nu` (numbering).

`Locale.Builder`, BCP 47 tags, `Locale.forLanguageTag`, and the extension mechanism themselves **were not first added in Java 10**; they existed since Java 7. The examples and rules in this lesson remain applicable in modern Java. The complete program uses **JDK 17+** and requires no preview features.

## 2. BCP 47 Structure and Two Levels of Extensions

A language tag can comprise:

~~~text
language[-Script][-REGION][-variants...][-extensions...]
~~~

Example:

~~~text
en-US-u-ca-gregory-nu-latn
~~~

| Component | Meaning |
| --- | --- |
| `en` | Language: English |
| `US` | Region: United States |
| `u` | Singleton indicating the **Unicode locale extension** |
| `ca-gregory` | Unicode keyword: Gregorian calendar |
| `nu-latn` | Unicode keyword: Latin numbering system |

**Important point:** `ca` and `nu` are **two keywords inside the same `u` extension**. Do not try to create two `u` extensions by writing a tag like `en-US-u-ca-gregory-u-nu-latn`. Repeating a singleton like that is not a valid way to combine keywords.

In addition to the Unicode extension `u`, a tag can contain **other extension singletons**. For example:

~~~text
en-US-u-ca-gregory-nu-latn-x-training
~~~

- `u` contains two keywords `ca` and `nu`.
- `x` is the **private use** singleton, with value `training`.
- The `x-training` part is structurally independent of Unicode keywords.
- Private use only carries meaning by agreement between participating parties. Java **does not automatically change calendar, currency, or time zone** just because `x-training` is present.
- BCP 47 tags normally place private use `x` at the end.

Therefore, when speaking of "combining multiple extensions," distinguish:
- **Combining multiple keys/types inside one `u`**, such as `ca`, `nu`, `cu`, `fw`, `rg`, `tz`.
- **Combining multiple singleton extensions in one Locale**, such as having both `u` and `x`.

A single Locale can carry both levels without manual string concatenation.

## 3. Common Unicode Locale Keywords

| Key | Example Type | Purpose | Context |
| --- | --- | --- | --- |
| `ca` | `gregory`, `japanese` | Calendar system | Supported before Java 10 in relevant APIs |
| `nu` | `latn`, `thai`, `arab` | Numbering system | Supported before Java 10 |
| `cu` | `eur`, `usd`, `jpy` | Preferred currency | JEP 314 / Java 10 |
| `fw` | `mon`, `sun` | First day of week | JEP 314 / Java 10 |
| `rg` | `gbzzzz`, `uszzzz` | Region override for locale data | JEP 314 / Java 10 |
| `tz` | `usnyc` | Unicode time-zone code | JEP 314 / Java 10 |

The examples are **common meaningful types**, not an exhaustive list of registered values.

**Avoid semantic misconceptions:**
- `cu-eur` can direct supporting APIs to EUR currency, yet **does not convert exchange rates** between USD and EUR.
- `fw-mon` chooses Monday as the first day of week for supporting calendar/week APIs, rather than changing actual dates.
- `rg-gbzzzz` is a regional hint for locale data; it **does not modify `getCountry()`** on the base Locale.
- `tz-usnyc` is a Unicode time-zone code; it is **not** the `America/New_York` zone name and does not alter the JVM's `ZoneId.systemDefault()`.
- `nu-latn` requests Latin digits, with no guarantee that every formatter or provider understands every type.

**Current relevance:** the keywords expanded in Java 10 continue to be supported by modern JDKs at the appropriate API points. When moving between runtimes, verify the consuming classes and available locale data rather than assuming uniformity.

## 4. Creating a Locale with Multiple Keywords via `Locale.Builder`

`Locale.Builder` provides **`setUnicodeLocaleKeyword(String key, String type)`**. Calling it multiple times with **different keys** places those keys/types into the same Unicode locale extension.

~~~java
import java.util.Locale;

Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("nu", "latn")
        .setUnicodeLocaleKeyword("ca", "gregory")
        .setUnicodeLocaleKeyword("cu", "eur")
        .setUnicodeLocaleKeyword("fw", "mon")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .setUnicodeLocaleKeyword("tz", "usnyc")
        .build();
~~~

This is an **illustrative snippet inside a method**, not a standalone Java file. Section 8 contains the complete program.

Rules:
1. `setLanguage("en")` and `setRegion("US")` set the base fields.
2. `setUnicodeLocaleKeyword` with **different keys** preserves previously added keys.
3. Calling again with **the same key** **replaces the type** for that key.
4. `build()` creates a `Locale` instance shareable as a value, unaffected by subsequent mutations on the builder.
5. When calling `toLanguageTag()`, Unicode keywords are canonicalized regardless of setter call order.

Example:

~~~java
Locale locale = new Locale.Builder()
        .setLanguageTag("en-US")
        .setUnicodeLocaleKeyword("nu", "thai")
        .setUnicodeLocaleKeyword("ca", "gregory")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();

System.out.println(locale.toLanguageTag());
// en-US-u-ca-gregory-nu-latn
~~~

Because `nu` was assigned a second time, the final type is `latn`; `ca-gregory` remains intact.

### Display Order After Canonicalization

The two blocks below produce equivalent Locales:

~~~java
Locale a = new Locale.Builder()
        .setLanguageTag("en-US")
        .setUnicodeLocaleKeyword("nu", "latn")
        .setUnicodeLocaleKeyword("ca", "gregory")
        .build();

Locale b = new Locale.Builder()
        .setLanguageTag("en-US")
        .setUnicodeLocaleKeyword("ca", "gregory")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();

System.out.println(a.equals(b)); // true
System.out.println(a.toLanguageTag());
// en-US-u-ca-gregory-nu-latn
~~~

The `ca` then `nu` order results from key canonicalization, not which setter was called first.

## 5. Reading Back Extensions

A Locale both represents settings and lets you query individual details:

~~~java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-gregory-cu-eur-fw-mon-nu-latn");

System.out.println(locale.getLanguage());              // en
System.out.println(locale.getCountry());               // US
System.out.println(locale.getUnicodeLocaleType("ca")); // gregory
System.out.println(locale.getUnicodeLocaleType("cu")); // eur
System.out.println(locale.getUnicodeLocaleType("fw")); // mon
System.out.println(locale.getUnicodeLocaleType("nu")); // latn
System.out.println(locale.getUnicodeLocaleType("tz")); // null
~~~

**Meaning of getters:**
- `getLanguage()`, `getCountry()` query the base fields.
- `getUnicodeLocaleType(key)` returns the **type of a Unicode keyword**.
- If the keyword is absent, `getUnicodeLocaleType(key)` returns **`null`**.
- `getUnicodeLocaleKeys()` returns the set of present **Unicode keys**.
- `getExtension(Locale.UNICODE_LOCALE_EXTENSION)` returns the **entire value of extension `u`**, without the `u-` prefix.
- `getExtensionKeys()` returns the set of **singleton extension keys** like `u` and `x`, not Unicode keys like `ca` or `nu`.
- `getUnicodeLocaleAttributes()` returns Unicode attributes if any, distinct from keys/types.

Example:

~~~java
System.out.println(locale.getExtension(
        Locale.UNICODE_LOCALE_EXTENSION));
// ca-gregory-cu-eur-fw-mon-nu-latn

System.out.println(
        new java.util.TreeSet<>(locale.getUnicodeLocaleKeys()));
// [ca, cu, fw, nu]
~~~

`TreeSet` is used to print deterministically in alphabetical order. **Do not rely on the iteration order of the `Set` returned by `getUnicodeLocaleKeys()`**.

### Reading the Complete Language Tag

~~~java
String languageTag = locale.toLanguageTag();
System.out.println(languageTag);
// en-US-u-ca-gregory-cu-eur-fw-mon-nu-latn
~~~

When exchanging configuration per BCP 47, `toLanguageTag()` is generally more appropriate than `toString()`: `Locale.toString()` follows Java's own convention and should not be treated as a standard BCP 47 interchange format across systems.

## 6. Combining a Unicode Extension with a Private-Use Extension

Use `setExtension(char key, String value)` to set a singleton extension:

~~~java
Locale combined = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("cu", "eur")
        .setUnicodeLocaleKeyword("fw", "mon")
        .setExtension(Locale.PRIVATE_USE_EXTENSION, "training")
        .build();

System.out.println(combined.toLanguageTag());
// en-US-u-cu-eur-fw-mon-x-training

System.out.println(combined.getExtension(
        Locale.UNICODE_LOCALE_EXTENSION));
// cu-eur-fw-mon

System.out.println(combined.getExtension(
        Locale.PRIVATE_USE_EXTENSION));
// training
~~~

Here `u` and `x` coexist. `Locale.PRIVATE_USE_EXTENSION` is the singleton constant `'x'`; `Locale.UNICODE_LOCALE_EXTENSION` is `'u'`.

Design considerations:
- `u` is for standardized Unicode locale keywords/attributes.
- `x` is for private-use subtags agreed upon by participating parties.
- Never place secrets or sensitive user data inside `x` treating a Locale tag as a confidential container.
- The presence of `x-training` **does not automatically alter** `Currency`, `Calendar`, or `NumberFormat`.

## 7. Important Warning: Setters Have Different Scopes

This is where many programs accidentally **lose previously configured keywords**.

### `setUnicodeLocaleKeyword`: Add, Update, or Remove One Key

~~~java
Locale updated = new Locale.Builder()
        .setLocale(original)
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();
~~~

`setLocale(original)` loads the existing Locale configuration; the next setter updates only the `nu` Unicode key. Other keywords are preserved. If the type is `null`, the corresponding key is **removed**.

### `setExtension('u',...)`: Replaces the Entire Contents of Extension `u`

~~~java
Locale replaced = new Locale.Builder()
        .setLocale(original)
        .setExtension(Locale.UNICODE_LOCALE_EXTENSION, "nu-thai")
        .build();
~~~

This call **replaces all existing Unicode locale keywords/attributes** with `nu-thai`. If `ca-gregory`, `cu-eur`, and `fw-mon` were previously set, they are **erased from `u`**. Other singleton extensions such as `x` are not deleted just because `u` was replaced.

### `setLanguageTag` and `setLocale`: Reset the Builder

~~~java
Locale.Builder builder = new Locale.Builder()
        .setUnicodeLocaleKeyword("nu", "thai");

builder.setLanguageTag("en-US");
// The previously set nu=thai keyword is lost.
~~~

`setLanguageTag(tag)` **resets the builder to the entire provided tag**, rather than only adding language and region. `setLocale(locale)` likewise resets the builder to the passed Locale. When updating, load the base first, then modify individual keys.

### `clearExtensions` Differs from `clear`

| Method | Effect |
| --- | --- |
| `setUnicodeLocaleKeyword("cu","eur")` | Sets type of `cu`, keeps other keys |
| `setUnicodeLocaleKeyword("cu",null)` | Removes `cu` only |
| `setExtension('u',"nu-thai")` | Replaces the entire Unicode extension |
| `setExtension('x',"training")` | Sets the private-use extension |
| `setExtension('x',null)` | Removes the `x` extension only |
| `clearExtensions()` | Removes all extensions, **preserving language/script/region/variant** |
| `clear()` | Resets the entire builder to an empty state |
| `setLocale(base)` | Resets the builder to all components of `base` |
| `setLanguageTag(tag)` | Resets the builder to the entire tag |

**Practical rule:** to change **one** Unicode locale keyword, prefer `setUnicodeLocaleKeyword`. Only use `setExtension('u',...)` when you genuinely want to reconfigure **that entire extension**.

## 8. Standalone Java 17+ Program with Verified Output

Create the file **CombinedLocaleExtensionsDemo.java**:

~~~java
import java.util.Currency;
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.TreeSet;
import java.time.temporal.WeekFields;

public class CombinedLocaleExtensionsDemo {
    public static void main(String[] args) {
        Locale combined = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("nu", "latn")
                .setUnicodeLocaleKeyword("ca", "gregory")
                .setUnicodeLocaleKeyword("cu", "eur")
                .setUnicodeLocaleKeyword("fw", "mon")
                .setUnicodeLocaleKeyword("rg", "gbzzzz")
                .setUnicodeLocaleKeyword("tz", "usnyc")
                .setExtension(Locale.PRIVATE_USE_EXTENSION, "training")
                .build();

        System.out.println("tag = " + combined.toLanguageTag());
        System.out.println("language = " + combined.getLanguage());
        System.out.println("region = " + combined.getCountry());
        System.out.println("u = " + combined.getExtension(
                Locale.UNICODE_LOCALE_EXTENSION));
        System.out.println("x = " + combined.getExtension(
                Locale.PRIVATE_USE_EXTENSION));
        System.out.println("keys = "
                + new TreeSet<>(combined.getUnicodeLocaleKeys()));
        System.out.println("ca = " + combined.getUnicodeLocaleType("ca"));
        System.out.println("nu = " + combined.getUnicodeLocaleType("nu"));
        System.out.println("cu = " + combined.getUnicodeLocaleType("cu"));
        System.out.println("fw = " + combined.getUnicodeLocaleType("fw"));
        System.out.println("rg = " + combined.getUnicodeLocaleType("rg"));
        System.out.println("tz = " + combined.getUnicodeLocaleType("tz"));

        System.out.println("currency = "
                + Currency.getInstance(combined).getCurrencyCode());
        System.out.println("first day = "
                + WeekFields.of(combined).getFirstDayOfWeek());

        Locale roundTrip =
                Locale.forLanguageTag(combined.toLanguageTag());
        System.out.println("round-trip equals = "
                + combined.equals(roundTrip));

        Locale changed = new Locale.Builder()
                .setLocale(combined)
                .setUnicodeLocaleKeyword("nu", "arab")
                .build();
        System.out.println("original nu = "
                + combined.getUnicodeLocaleType("nu"));
        System.out.println("changed nu = "
                + changed.getUnicodeLocaleType("nu"));
        System.out.println("changed cu = "
                + changed.getUnicodeLocaleType("cu"));

        Locale replaced = new Locale.Builder()
                .setLocale(combined)
                .setExtension(Locale.UNICODE_LOCALE_EXTENSION, "nu-thai")
                .build();
        System.out.println("replaced keys = "
                + new TreeSet<>(replaced.getUnicodeLocaleKeys()));
        System.out.println("replaced x = "
                + replaced.getExtension(Locale.PRIVATE_USE_EXTENSION));

        Locale removed = new Locale.Builder()
                .setLocale(combined)
                .setUnicodeLocaleKeyword("fw", null)
                .build();
        System.out.println("removed fw = "
                + removed.getUnicodeLocaleType("fw"));

        Locale plain = new Locale.Builder()
                .setLocale(combined)
                .clearExtensions()
                .build();
        System.out.println("plain tag = " + plain.toLanguageTag());
        System.out.println("plain extensions empty = "
                + plain.getExtensionKeys().isEmpty());

        try {
            new Locale.Builder()
                    .setUnicodeLocaleKeyword("abc", "latn");
        } catch (IllformedLocaleException ex) {
            System.out.println("invalid unicode key = rejected");
        }
    }
}
~~~

Using JDK 17+ and commands:

~~~bash
javac --release 17 CombinedLocaleExtensionsDemo.java
java CombinedLocaleExtensionsDemo
~~~

**Verified output with Java and `--release 17`:**

~~~text
tag = en-US-u-ca-gregory-cu-eur-fw-mon-nu-latn-rg-gbzzzz-tz-usnyc-x-training
language = en
region = US
u = ca-gregory-cu-eur-fw-mon-nu-latn-rg-gbzzzz-tz-usnyc
x = training
keys = [ca, cu, fw, nu, rg, tz]
ca = gregory
nu = latn
cu = eur
fw = mon
rg = gbzzzz
tz = usnyc
currency = EUR
first day = MONDAY
round-trip equals = true
original nu = latn
changed nu = arab
changed cu = eur
replaced keys = [nu]
replaced x = training
removed fw = null
plain tag = en-US
plain extensions empty = true
invalid unicode key = rejected
~~~

### How to Read Notable Outputs

- **`tag`:** even though setters called `nu` before `ca`, `toLanguageTag` sorts keys by canonicalization rules, and `x-training` follows `u`.
- **`u` and `x`:** `getExtension` returns the extension value **without** the `u-` or `x-` singleton prefix.
- **`keys`:** the program inserts the key set into a `TreeSet` to print in a deterministic order.
- **`region`:** stays `US`, even with `rg-gbzzzz`. Region override does not alter the base field.
- **`currency`:** `Currency.getInstance` applies the `cu-eur` preference and returns `EUR`.
- **`first day`:** `WeekFields.of` applies `fw-mon`, returning `MONDAY`.
- **`round-trip equals`:** the BCP 47 tag parses back into an equal Locale object.
- **`changed`:** changing `nu` from `latn` to `arab` keeps `cu-eur` and leaves the original Locale untouched.
- **`replaced`:** replacing the entire `u` extension with `nu-thai` drops `ca`, `cu`, `fw`, `rg`, and `tz` from `u`, while `x-training` stays.
- **`removed`:** deleting only key `fw` causes `getUnicodeLocaleType("fw")` to return `null`.
- **`plain`:** `clearExtensions()` strips only extensions; `en-US` remains.
- **Invalid key:** `abc` has three characters, whereas a Unicode locale key must have two; Builder rejects it with `IllformedLocaleException`.

The example prints **currency code** and **first day of week**, avoiding full formatted strings that depend on locale data or machine configuration.

## 9. One Locale with Many Keywords Does Not Force Every Service to Support Every Keyword

`Locale` holds configuration; the **Locale-consuming API** decides which options are applied.

| API | Potentially Relevant Keywords | Limitations |
| --- | --- | --- |
| `Currency.getInstance(locale)` | `cu`, region data | Selects currency, **does not convert exchange rates** |
| `NumberFormat` | `nu`, locale data | Supported digit styles depend on provider and service |
| `Calendar.getInstance(locale)` | `ca`, `fw`, `rg`, `tz` depending on overload | Does not alter the JVM's default time zone |
| `WeekFields.of(locale)` | `fw`, `rg`, region data | Has its own week precedence rules |
| Localized `DateTimeFormatter` | Calendar/number/time data per API | Not every type is applied automatically |
| `Locale.toLanguageTag()` | All validly represented parts | Does not prove a formatter supports them all |
| `Locale.getUnicodeLocaleType(key)` | Stored value for the key | Does not prove the type is recognized by services |

**Example conflict between `fw` and `rg`:** `rg` can request week rules from an override region. If `fw-mon` is also present, `fw` can take precedence over the first day of week implied by `rg`, per `Calendar`/`WeekFields` contracts.

~~~java
Locale locale = new Locale.Builder()
        .setLanguageTag("en-US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .setUnicodeLocaleKeyword("fw", "mon")
        .build();
~~~

The snippet sets both options **simultaneously and explicitly**. It does not change `getCountry()` to `GB`.

**Regarding `tz`:** BCP 47 `tz-usnyc` is a time-zone preference for supporting services. If business calculations require a specific time zone, still specify `ZoneId` explicitly, e.g., `ZoneId.of("America/New_York")`, in time APIs rather than relying on implicit Locale effects.

**Regarding `co` and other keywords:** Java can store a syntactically valid type that a particular `Collator` or provider does not support. Do not assume every `co` is applied by Java 10 or JDK 17; check the support list for your deployment runtime.

## 10. Valid Syntax Does Not Guarantee Feature Availability

`Locale.Builder` checks language tag **syntax**:
- Structurally valid language (e.g., `en`, `vi`, `ja`).
- Properly shaped region code (e.g., `US`, `VN`).
- Two-alphanumeric-character Unicode locale key.
- Type composed of subtags conforming to Unicode locale extension rules.
- Well-formed extension singletons and subtags.
- Malformed shapes throw `IllformedLocaleException`.

However, the builder **does not validate all registered values** and **does not test formatters**:
- Does the type exist in the relevant registry?
- Does the runtime/provider bundle matching locale data?
- Does the API you call actually honor that keyword?
- When unsupported, what is the specific fallback mechanism?

Consequently, a successful `build()` **does not guarantee** formatters render as desired. For mandatory display requirements, test using the exact target API and runtime data.

### Strict Parsing vs. Lenient Parsing

`Locale.forLanguageTag(tag)` may discard syntactically invalid sections per its parsing specification. When you need to explicitly catch malformed BCP 47 input, use:

~~~java
Locale locale = new Locale.Builder()
        .setLanguageTag(userTag)
        .build();
~~~

This snippet requires declaring `String userTag`, and the application should catch or propagate `IllformedLocaleException` per contract.

`setLanguageTag` also **resets the entire builder**, so invoke it before subsequent customizing setters if you want those customizations retained.

### Attributes Differ from Keywords

The Unicode `u` extension can also contain **attributes** that have no key/type pair:

~~~java
Locale locale = new Locale.Builder()
        .setLanguageTag("en-US")
        .addUnicodeLocaleAttribute("foobar")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();

System.out.println(locale.toLanguageTag());
// en-US-u-foobar-nu-latn
~~~

`foobar` is merely a **syntactically valid illustrative attribute**, without claiming the JDK has special behavior for it. `getUnicodeLocaleAttributes()` inspects attributes, and `getUnicodeLocaleKeys()` inspects keyword keys. Attributes appear before keys/types in the canonicalized Unicode extension.

## 11. Designing a System Using Multiple Locale Preferences

An internationalized application might persist the tag:

~~~text
vi-VN-u-cu-eur-fw-mon-nu-latn
~~~

It represents Vietnamese language, Vietnam region, Euro currency for formatting, Monday start of week, and Latin digits. It can be built with:

~~~java
Locale preferences = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .setUnicodeLocaleKeyword("cu", "eur")
        .setUnicodeLocaleKeyword("fw", "mon")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();
~~~

To handle this robustly:
1. **Store and exchange `toLanguageTag()`** instead of concatenating tag fragments ad hoc.
2. **Create a new Locale** when updating, using `new Locale.Builder().setLocale(old)...build()`.
3. **Define a conflict policy when multiple configuration sources set the same key**: one source takes priority, or conflicts are rejected.
4. **Verify support in specific formatters**, rather than inferring support from `Locale` storing the key.
5. **Do not conflate currency preference with FX conversion rules**: a currency code does not adjust monetary amounts.
6. **Do not use `Locale` as physical location data or personal identity**: it is a language/formatting preference, not address verification.
7. **Avoid abusing private-use `x`** to carry complex business state.
8. **Test on actual target JDKs/providers** if UI relies on specific locale formats; CLDR releases or runtime images can differ.

When business options must stay independent of formatters, a Java 17+ model can separate them explicitly:

~~~java
record DisplayConfig(
        Locale locale,
        Currency currency,
        java.time.ZoneId zone) {}
~~~

This is an illustrative type definition: currency and zone are stored as **explicit** selections when needed by business logic, rather than hoping a formatter derives them from `Locale`.

## 12. Common Mistakes

**Mistake 1 — “Each Unicode keyword needs its own `u`.”**  
No. A **single Unicode extension `u`** holds multiple key/type pairs, like `u-ca-gregory-nu-latn-cu-eur`. Use Builder to avoid invalid duplicate singletons.

**Mistake 2 — “Calling `setUnicodeLocaleKeyword` a second time erases the first call.”**  
Not when the keys differ. Only calling with the same key replaces the previous type.

**Mistake 3 — “`setExtension('u',...)` appends to existing keys.”**  
False. It **replaces the entire `u` extension**, potentially wiping out prior keys/attributes.

**Mistake 4 — “`setLanguageTag` sets only the language without touching other options.”**  
False. It resets the builder to the **entire language tag passed**. Load the base first, then edit individual keywords.

**Mistake 5 — “`rg` changes the value of `getCountry()`.”**  
No. `rg` describes a region override for supporting services; the base region field stays unchanged.

**Mistake 6 — “`tz-usnyc` changes the time zone of the entire JVM.”**  
No. `Locale` does not alter `ZoneId.systemDefault()`; time APIs need an explicit zone when business logic requires it.

**Mistake 7 — “`cu-eur` converts USD into EUR.”**  
No. It only selects the currency type; exchange rates and unit conversion are a separate concern.

**Mistake 8 — “If Builder accepts the syntax, every type is supported by every service.”**  
No. Check the runtime, provider, and consuming class.

**Mistake 9 — “`x-training` is a Unicode locale keyword.”**  
No. `x` is a private-use extension, independent of `u`.

**Mistake 10 — “Setter call order must match the printed language tag order.”**  
No. `toLanguageTag()` normalizes keyword ordering.

**Mistake 11 — “You can join two language tags with the `+` operator.”**  
No. BCP 47 has structured singletons, language, region, and keys/types; use a merge policy and Builder.

**Mistake 12 — “All of `Locale.Builder` was newly added in Java 10.”**  
No. Builder/BCP 47 existed since Java 7. Java 10 stands out for expanding support for `cu`, `fw`, `rg`, and `tz`.

**Mistake 13 — “`getUnicodeLocaleKeys()` always iterates in the same order as `toLanguageTag()`.”**  
Do not rely on `Set` iteration order. Use `TreeSet` when deterministic display is needed.

**Mistake 14 — “`clearExtensions()` deletes language and country too.”**  
False. It removes only extensions; `clear()` resets all builder fields.

## 13. Knowledge Self-Check

**1. How many `u` extensions and how many keywords are in `en-US-u-ca-gregory-nu-latn`?**  
One `u` extension with two keywords, `ca` and `nu`.

**2. How do you add `cu-eur` without losing `nu-latn`?**  
Use `new Locale.Builder().setLocale(base).setUnicodeLocaleKeyword("cu","eur").build()`.

**3. Why can `setExtension('u',"nu-thai")` lose `ca` and `cu`?**  
It replaces **the entire `u` Unicode extension**, rather than adding just one key.

**4. Can `u` and `x` appear together in one language tag?**  
Yes. `u` holds Unicode keywords, and `x` holds private-use subtags.

**5. Does `rg-gbzzzz` cause `locale.getCountry()` to return `GB`?**  
No. `getCountry()` reflects the base region; `rg` is an override for supporting services.

**6. Does `fw-mon` force every calendar, week, or date-time API to pick Monday?**  
No. Effects depend on the service. `WeekFields.of(locale)` is an example of an API that supports it appropriately.

**7. Does `tz-usnyc` change `ZoneId.systemDefault()`?**  
No. Locale does not alter the JVM's global time zone.

**8. Does `Locale.Builder` verify that a syntactically valid type is supported by CLDR/providers?**  
No. Builder checks syntax; it does not guarantee every library understands the type's meaning.

**9. How do you remove only the `fw` keyword while preserving `cu` and `nu`?**  
Call `setUnicodeLocaleKeyword("fw", null)` on a builder initialized from the original Locale.

**10. How does `clearExtensions()` differ from `clear()`?**  
The first removes extensions while keeping language/region/script/variant; the second resets the entire builder.

**11. Why does `Locale.toLanguageTag()` not necessarily preserve setter call order?**  
Because Java canonicalizes tag output according to BCP 47 rules.

**12. Which keywords received expanded service support in Java 10?**  
`cu`, `fw`, `rg`, and `tz` via JEP 314.

## 14. Key Takeaways

- You can store **multiple Unicode keywords inside one `u` extension**, while combining with other extension singletons such as `x`.
- **Java 10/JEP 314** expanded JDK support for `cu`, `fw`, `rg`, and `tz`; BCP 47 APIs and `Locale.Builder` existed beforehand.
- **`setUnicodeLocaleKeyword`** is appropriate for adding, updating, or removing **one** key while keeping others.
- **`setExtension('u',...)` replaces the entire Unicode extension**; `setLanguageTag` resets the builder; `clearExtensions` removes all extensions while keeping base fields.
- Use `getUnicodeLocaleType`, `getUnicodeLocaleKeys`, `getExtension`, and `toLanguageTag` to read, inspect, and transmit configuration.
- **Locale stores preferences; formatters apply them conditionally.** Valid syntax is not proof that every service supports the keywords.
- When configurations conflict, use Builder and an explicit precedence policy; never concatenate tags manually as strings.

**Still-applicable references:**
- [Oracle Java SE 17 — Internationalization Enhancements, JEP 314](https://docs.oracle.com/en/java/javase/17/intl/internationalization-enhancements1.html).
- [Oracle Java SE 17 — `Locale`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html).
- [Oracle Java SE 17 — `Locale.Builder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html).
- [Oracle Java SE 17 — `Calendar` and week options](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Calendar.html).
- [Oracle Java SE 17 — `WeekFields.of(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/WeekFields.html).
- [Oracle JDK 17 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk17-suported-locales.html).