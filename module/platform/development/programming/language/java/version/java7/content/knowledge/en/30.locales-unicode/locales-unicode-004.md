# Java Locale: Reading Language, Script, Region, and Extensions

## 1. Lesson Objectives

When a system receives a language preference from a user, HTTP header, configuration, or database, a single code like **zh**, **en**, or **vi** is sometimes not enough. The application also needs to identify the **script**, **region**, and **extensions** related to calendar formatting, numbering systems, or private information.

Java provides **java.util.Locale** to represent these components. For example:

~~~text
zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo
│  │    │  │                 │         │
│  │    │  │                 │         └─ private-use value: demo
│  │    │  └─────────────────┴─ Unicode "u" extension:
│  │    │                      ca=chinese, nu=hanidec
│  │    └─ region: TW
│  └─ script: Hant
└─ language: zh
~~~

The general form of a **BCP 47 language tag** is commonly illustrated as **language[-script][-region][-variant...][-extension...][-private-use]**. Not every tag includes all components. For example, **vi** has only language; **sr-Latn** has language and script; **es-419** has language and a numeric region code; **en-US-u-nu-latn** adds a Unicode extension.

Objectives after this lesson:

- Distinguish **language**, **script**, **region**, **variant**, and **extension**.
- Know how to read **getLanguage()**, **getScript()**, **getCountry()**, **getVariant()**, and **toLanguageTag()**.
- Know how to read **getExtensionKeys()**, **getExtension(char)**, and the Unicode locale methods **getUnicodeLocaleKeys/Type/Attributes**.
- Create/parse a Locale properly using **Locale.forLanguageTag(...)** or **Locale.Builder**.
- Handle missing components, invalid tags, differences between standard codes and display names, and real formatting systems.
- Avoid confusing Locale with **character encodings**, transliteration, Unicode normalization, or language detection from text.

**Scope note:** The APIs presented here remain Java's current mechanisms. The complete program examples use **JDK 17+**, without using legacy constructors or outdated i18n patterns as new choices.

## 2. BCP 47: Each Part of a Tag Has Its Own Meaning

**BCP 47** is the standard specification for language tags in HTTP, multilingual content, and Java Locale. The separator is a **hyphen (-)**, not an underscore.

| Component | Typical form | Examples | Meaning |
| --- | --- | --- | --- |
| **language** | Language code, usually ISO 639 | **vi**, **en**, **sr**, **zh** | Language |
| **script** | 4-letter ISO 15924 code | **Latn**, **Cyrl**, **Hant**, **Hans** | Writing system used; not a charset |
| **region** | ISO 3166 alpha-2 or 3-digit UN M.49 | **VN**, **US**, **TW**, **419** | Territory/geographical region |
| **variant** | Valid variant subtag per BCP 47 | **rozaj**, **1996** | Recognized variant, when present |
| **extension** | Singleton followed by subtags | **u-ca-buddhist**, **t-...** | Extended information |
| **private-use** | Starts with **x** | **x-myapp** | Private data, no guaranteed universal meaning |

Real-world examples:

- **vi-VN**: Vietnamese, Vietnam region, no explicit script.
- **sr-Cyrl-RS**: Serbian, Cyrillic script, Serbia region.
- **sr-Latn-RS**: Serbian, Latin script, Serbia region. Differs in script despite the same language and region.
- **zh-Hant-TW**: Chinese, Traditional Han script, Taiwan region.
- **zh-Hans-CN**: Chinese, Simplified Han script, China region.
- **es-419**: Spanish, region 419 per UN M.49 (Latin America and the Caribbean), **not** a 2-letter country code.
- **en-US-u-nu-latn**: US English with a Unicode extension requesting the **latn** numbering system.

Common casing convention when emitting tags: **language** lowercase, **script** title case (first letter uppercase), **region** uppercase, extensions lowercase. When using **Locale.forLanguageTag()** and **toLanguageTag()**, Java may normalize casing, ordering, or aliases per Locale rules. Do not rely on the raw input string for identity after parsing; read back the components and **toLanguageTag()**.

**Note:** **script** in a language tag is not equivalent to encoding. **Hant** is the Traditional Han script, not **UTF-8** or **UTF-16**. Nor does the tag **zh-Hant-TW** **prove** that a given piece of text contains only characters from one script.

## 3. Reading the Four Core Components of Locale

Current getters return code strings, not translated display names:

| API | Result | When the component is undeclared |
| --- | --- | --- |
| **getLanguage()** | Language code, usually lowercase: **zh** | **""** |
| **getScript()** | ISO 15924 code: **Hant** | **""** |
| **getCountry()** | **region** code (historical API name): **TW**, **419** | **""** |
| **getVariant()** | Variant, e.g. **rozaj** | **""** |
| **toLanguageTag()** | BCP 47 string, such as **zh-Hant-TW** | For the root locale without language, the tag may use **und** |
| **toString()** | Java Locale debug string, often with **_** and **#** | Do not use as a BCP 47 exchange format |

The most important point when reading **region**: Java names the API **getCountry()**, yet by specification the value is **country/region**, which can be a **UN M.49** numeric code rather than necessarily a country. For the tag **es-419**, **getCountry()** returns **"419"**.

Short example (illustrative snippet inside a method):

~~~java
Locale locale = Locale.forLanguageTag("sr-Latn-RS");

String language = locale.getLanguage(); // "sr"
String script = locale.getScript();     // "Latn"
String region = locale.getCountry();    // "RS"
String variant = locale.getVariant();   // ""
String tag = locale.toLanguageTag();    // "sr-Latn-RS"
~~~

Requires importing **java.util.Locale**. Empty components are **not null**, so use **isEmpty()** when branching:

~~~java
if (locale.getScript().isEmpty()) {
    // The user did not declare a script: do not assume Latn.
}
~~~

**Do not infer a missing region as the server's current region**. For instance, a Locale with only **en** does not prove the user is in the US or the UK. When the application needs a default region, define a policy from business requirements; do not blindly grab **Locale.getDefault()** to "fill in the blanks."

### Codes vs. Display Names

The **getLanguage/getScript/getCountry** methods serve programmatic analysis. The **getDisplayLanguage(Locale)**, **getDisplayScript(Locale)**, and **getDisplayCountry(Locale)** methods serve the UI:

~~~java
Locale locale = Locale.forLanguageTag("zh-Hant-TW");
String regionCode = locale.getCountry();              // "TW"
String visibleName = locale.getDisplayCountry(
        Locale.forLanguageTag("en"));
~~~

**visibleName** returns a displayable name in English according to JDK locale data. **Do not hard-code a fixed stdout** for display names because CLDR/JDK and locale data can be updated. For transferring data between systems, use **toLanguageTag()** instead of display values or **Locale.toString()**.

## 4. What Is an Extension? How Do **u**, **t**, and **x** Differ?

An **Extension** is supplemental information beyond language, script, region, and variant. Java lets you retrieve parsed extensions via **getExtensionKeys()** and **getExtension(char)**.

Example tag:

~~~text
zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo
~~~

contains two extension singletons:

- **u**: **Unicode locale extension**, containing options such as **ca** (calendar) and **nu** (numbering system).
- **x**: **private-use**. The value **demo** is application-defined; it cannot be treated as an international standard.
- **t**: extension for **transformed content** in the BCP 47 ecosystem. If present, read it through the general extension API; do not confuse it with Unicode **u**.

API:

~~~java
Locale locale = Locale.forLanguageTag(
        "zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo");

Set<Character> keys = locale.getExtensionKeys();
// Contains two keys 'u' and 'x' (Set iteration order is not guaranteed).

String unicodePart = locale.getExtension('u');
// "ca-chinese-nu-hanidec"

String privatePart = locale.getExtension('x');
// "demo"

String missing = locale.getExtension('a');
// null if extension 'a' is absent.

boolean withExtensions = locale.hasExtensions(); // true
Locale base = locale.stripExtensions();
// base.toLanguageTag(): "zh-Hant-TW"
~~~

This is an illustrative snippet inside a method, requiring imports of **java.util.Locale** and **java.util.Set**. **getExtension(char)** returns the **value** after the singleton, without the leading **u-** or **x-**. It returns **null** when the requested key is absent; the singleton parameter must be a valid alphanumeric character. **getExtensionKeys()** returns an unmodifiable set; do not rely on its order when printing or processing.

**stripExtensions()** returns a Locale with all extensions removed, keeping the base language/script/region/variant components. It does not modify the original Locale because Locale is an *immutable* object.

**What not to assume:** The **x-myapp** extension is not automatically understood by every library. Retaining an extension in a Locale does not guarantee that every formatting API has specific handling for that extension.

## 5. Unicode Locale Extension **u**: Attributes, Keywords, and Types

The **u** extension is defined in the **Unicode Locale Identifier / UTS #35** ecosystem. It has two groups of information:

1. **Attributes**: standalone Unicode labels without a key-type pair, e.g. **emoji**.
2. **Keywords**: **key → type** pairs, e.g. **ca → chinese**, **nu → hanidec**.

From the tag **zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo**:

| u component | Reading API | Result |
| --- | --- | --- |
| Full u extension | **getExtension('u')** | **"ca-chinese-nu-hanidec"** |
| List of keyword keys | **getUnicodeLocaleKeys()** | Set containing **ca**, **nu** |
| Calendar type | **getUnicodeLocaleType("ca")** | **"chinese"** |
| Numbering type | **getUnicodeLocaleType("nu")** | **"hanidec"** |
| Absent key | **getUnicodeLocaleType("hc")** | **null** |
| Attributes | **getUnicodeLocaleAttributes()** | Empty set if no attributes |

Common meanings:

- **ca**: calendar system identifier, such as **gregory**, **buddhist**, **japanese**, **chinese**.
- **nu**: numbering system identifier, such as **latn**, **thai**, **arab**, **hanidec**.
- **hc**: hour cycle convention when declared.
- **co**: collation/sorting option, if supported by a corresponding comparator.

These keys and types are **identifier strings**, not Calendar, NumberFormat, or Collator objects. The mere fact that **getUnicodeLocaleType("ca")** returns **"chinese"** only proves the tag carried that preference; it **does not** guarantee that every formatter in the runtime fully supports that calendar type or automatically applies it as expected. When using a formatter, verify actual service/provider support and business requirements.

### Distinguishing Three States of a Keyword Type

**getUnicodeLocaleType(key)** can return:

- **null**: the key is absent.
- **""** (empty string): the key is present in extension **u** without a specific type.
- A non-empty string such as **"latn"** or **"buddhist"**: the key has a type.

Therefore, checking only for null is **not enough**:

~~~java
String numbers = locale.getUnicodeLocaleType("nu");
if (numbers == null) {
    // Keyword nu is absent.
} else if (numbers.isEmpty()) {
    // nu is present without a specific type.
} else {
    // nu is present with a specific type, e.g. "latn".
}
~~~

This is an illustrative snippet assuming an existing **locale** variable. The key must be **two valid alphanumeric characters**; a malformed key string can cause **IllegalArgumentException**, while **null** causes **NullPointerException**. Do not pass long key names like **"calendar"** to this API: the standard uses **"ca"**.

**getUnicodeLocaleAttributes()** only reads Unicode **u** attributes; it does not return **private-use x**. **getUnicodeLocaleKeys()** does not list singletons of all extensions, only **Unicode keyword keys**. To list **u/x/t** singletons, use **getExtensionKeys()**.

### Set Ordering

Do not depend on the iteration order of **getUnicodeLocaleKeys()**, **getUnicodeLocaleAttributes()**, or **getExtensionKeys()** when writing tests or printing results. Use **TreeSet** in the example program to produce stable output:

~~~java
System.out.println(new TreeSet<>(locale.getUnicodeLocaleKeys()));
// [ca, nu]
~~~

This is an illustrative snippet requiring **java.util.TreeSet**. Do not confuse tag ordering with assumed Set structure ordering.

## 6. Parsing Tags with forLanguageTag or Checking Strictly with Builder

### Locale.forLanguageTag: Suitable for Reading BCP 47 Tags

~~~java
Locale locale = Locale.forLanguageTag("en-US-u-nu-latn");
~~~

**Locale.forLanguageTag(String)** parses a tag and creates a Locale. This method **is not a strict validator**: when it encounters an ill-formed subtag, it may discard the invalid portion and everything after it instead of throwing an exception for the whole input. It can also normalize aliases and casing. If an application needs to reject invalid input, do not conclude "because forLanguageTag returned a Locale, the input was completely valid."

### Locale.Builder: Suitable When Strict BCP 47 Syntax Checking Is Needed

~~~java
Locale locale = new Locale.Builder()
        .setLanguage("sr")
        .setScript("Latn")
        .setRegion("RS")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();
~~~

**Builder** checks component syntax against BCP 47 rules, normalizes casing, and throws **IllformedLocaleException** if the string is ill-formed. When the input is a complete tag, use:

~~~java
try {
    Locale checked = new Locale.Builder()
            .setLanguageTag("en_US") // Invalid BCP 47: uses "_".
            .build();
} catch (java.util.IllformedLocaleException invalid) {
    System.out.println("Invalid BCP 47 tag");
}
~~~

These are illustrative snippets used inside a method body. The tag **en_US** is not valid BCP 47; the proper form is **en-US**. **Builder.setLanguageTag** is stricter than **Locale.forLanguageTag** on malformed tags.

You can use **setExtension(char, String)** to assign a general extension, and **setUnicodeLocaleKeyword(String, String)** or **addUnicodeLocaleAttribute(String)** to configure the Unicode **u** group. These methods check *syntax*; they do not mean every key/type code is *semantically* accepted by all formatters.

**Practical rules:**

1. Application input is a BCP 47 language tag → parse with **forLanguageTag**, read the components, and consider validation policies.
2. Public API needs to reject malformed tags → use **new Locale.Builder().setLanguageTag(value).build()** and catch **IllformedLocaleException**.
3. You have separate language/script/region fields → use **Locale.Builder** to combine them rather than concatenating strings arbitrarily and hoping the tag is valid.
4. Storing/exchanging Locale via JSON, DB, HTTP → prefer **toLanguageTag()**, not **Locale.toString()** with underscores.
5. If different systems process aliases and locale data together, test important tags on the actual JDKs; valid syntax does not guarantee all application data has corresponding translations.

**Version compatibility:** Some newer Java versions include the **Locale.of(...)** factory, but the JDK 17+ learning code here uses **forLanguageTag** and **Builder**, which remain current and support scripts and extensions. **Locale.of(...)** is not a JDK 17 API, so it is not used in JDK 17 runnable examples.

## 7. Runnable Java 17+ Program and Verified Stdout

This program reads a tag containing language, script, region, **Unicode u**, and **private x**; it also constructs a Locale with Builder, reads a Unicode attribute, and verifies that Builder rejects an ill-formed tag.

Save as **LocalePartsDemo.java**:

~~~java
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.TreeSet;

public class LocalePartsDemo {
    private static void describe(Locale locale) {
        System.out.println("tag=" + locale.toLanguageTag());
        System.out.println("language=" + locale.getLanguage());
        System.out.println("script=" + locale.getScript());
        System.out.println("region=" + locale.getCountry());
        System.out.println("variant=" + locale.getVariant());
        System.out.println("extensionKeys="
                + new TreeSet<>(locale.getExtensionKeys()));
        System.out.println("unicodeKeys="
                + new TreeSet<>(locale.getUnicodeLocaleKeys()));
        System.out.println("calendar="
                + locale.getUnicodeLocaleType("ca"));
        System.out.println("numbers="
                + locale.getUnicodeLocaleType("nu"));
        System.out.println("unicodeExtension="
                + locale.getExtension('u'));
        System.out.println("privateUse="
                + locale.getExtension('x'));
        System.out.println("missingKey="
                + locale.getUnicodeLocaleType("hc"));
        System.out.println("baseTag="
                + locale.stripExtensions().toLanguageTag());
    }

    public static void main(String[] args) {
        Locale parsed = Locale.forLanguageTag(
                "zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo");
        describe(parsed);

        Locale built = new Locale.Builder()
                .setLanguage("sr")
                .setScript("Latn")
                .setRegion("RS")
                .addUnicodeLocaleAttribute("emoji")
                .setUnicodeLocaleKeyword("nu", "latn")
                .build();
        System.out.println("built=" + built.toLanguageTag());
        System.out.println("attributes="
                + new TreeSet<>(built.getUnicodeLocaleAttributes()));

        try {
            new Locale.Builder().setLanguageTag("en_US");
            System.out.println("invalidTag=accepted");
        } catch (IllformedLocaleException expected) {
            System.out.println("invalidTag=rejected");
        }
    }
}
~~~

Run on **JDK 17+** from a terminal:

~~~bash
javac LocalePartsDemo.java
java LocalePartsDemo
~~~

**Exact stdout of the example:**

~~~text
tag=zh-Hant-TW-u-ca-chinese-nu-hanidec-x-demo
language=zh
script=Hant
region=TW
variant=
extensionKeys=[u, x]
unicodeKeys=[ca, nu]
calendar=chinese
numbers=hanidec
unicodeExtension=ca-chinese-nu-hanidec
privateUse=demo
missingKey=null
baseTag=zh-Hant-TW
built=sr-Latn-RS-u-emoji-nu-latn
attributes=[emoji]
invalidTag=rejected
~~~

**The code was compiled with javac and executed with java on JDK 24**; the verification output matches the entire stdout above. It uses only APIs available in JDK 17 and above; no external dependencies are required.

### Reading Each Group of Results

- **language=zh, script=Hant, region=TW**: from a BCP 47 tag, the three getters return the three distinct codes. **variant=** is empty because the tag has no variant.
- **extensionKeys=[u, x]**: Java identifies two singletons. The output is ordered because the program explicitly uses **TreeSet**.
- **unicodeKeys=[ca, nu]**: the Unicode **u** group has two keyword keys; **calendar=chinese** and **numbers=hanidec** are the declared values.
- **unicodeExtension=ca-chinese-nu-hanidec**: the API returns the value part of the **u** singleton, without the leading **u-**.
- **privateUse=demo**: the **x** extension is read separately and is not in the Unicode keyword map.
- **missingKey=null**: the Unicode keyword **hc** is absent, rather than an empty string.
- **baseTag=zh-Hant-TW**: **stripExtensions()** removes both **u** and **x** without losing language/script/region.
- **built=sr-Latn-RS-u-emoji-nu-latn**: Builder lets you construct a Locale from individual fields, Unicode attribute **emoji**, and keyword **nu=latn**.
- **invalidTag=rejected**: Builder catches the **en_US** error, helping verify that input has valid BCP 47 syntax instead of silently accepting a "fixed" value.

If you change the input to **vi-VN**, **getScript()** will be empty; that does not mean the text data uses no script, only that **the tag did not declare a script**. Do not assign a default script by guesswork.

## 8. Applying This to Multilingual Systems

### Problem A: Reading Preferences into Configuration Storage Fields

From **sr-Latn-RS-u-nu-latn**, you can extract the codes into a DTO:

~~~java
// Illustrative snippet inside a method; Locale has been imported.
Locale locale = Locale.forLanguageTag("sr-Latn-RS-u-nu-latn");

String language = locale.getLanguage();       // "sr"
String script = locale.getScript();           // "Latn"
String region = locale.getCountry();          // "RS"
String numbers = locale.getUnicodeLocaleType("nu"); // "latn"
~~~

Storing **toLanguageTag()** alongside the normalized Locale is usually simpler than storing four separate strings and dropping variants or extensions. If the schema requires separate columns, name the column **region** rather than assuming country is always a nation; check empty strings and nulls properly per the API.

### Problem B: Choosing Content Language Differently from Number Formatting

A user might want **content in English** while formatting numbers using **nu-thai**. A language tag can carry both, yet the application must distinguish:

- **Language/script/region** helps choose the translation or locale suited for the content.
- A **Unicode extension key** is an additional *preference*, not necessarily supported by every formatting library.
- A template translated into a particular language does not automatically change the calendar or numbering system.

Therefore, code should query **getUnicodeLocaleType("nu")** and test the actual formatter; never "translate" **nu=thai** as "the user speaks Thai." It is a **numbering preference**, not a language code.

### Problem C: Getting Display Names for Selection Lists

If you need to display "Vietnamese", "Serbian (Latin)", or "Chinese (Traditional)" in an English UI, use the **getDisplayLanguage/getDisplayScript/getDisplayCountry** APIs with an explicit display Locale. Do not render raw codes like **Hant/TW** as user-friendly names without conversion.

However, UI text can vary with runtime localization data, so stable tests should compare **codes/tags**, without necessarily asserting exact wording of display names across all JDK/CLDR versions.

### Problem D: HTTP Accept-Language

The **Accept-Language** header typically contains a **list** with quality weights, such as:

~~~text
vi-VN, en-US;q=0.8, en;q=0.6
~~~

**Do not pass this entire header to Locale.forLanguageTag()**: it is not a single language tag. Java provides **Locale.LanguageRange.parse(...)**, **Locale.filter(...)**, and **Locale.lookup(...)** to interpret the priority list and select from application-supported locales:

~~~java
// Illustrative snippet; requires java.util.Locale and java.util.List.
var ranges = Locale.LanguageRange.parse(
        "vi-VN, en-US;q=0.8, en;q=0.6");
var supported = java.util.List.of(
        Locale.forLanguageTag("en-US"),
        Locale.forLanguageTag("vi-VN"));
Locale chosen = Locale.lookup(ranges, supported);
~~~

With the example list, the application can choose an appropriate Locale per RFC 4647. You must define a fallback if **chosen** is null; list only genuinely supported languages rather than treating **getAvailableLocales()** as the list of translations present in the product.

## 9. Locale Is Not Unicode Normalization or Character Encoding

Since the knowledge group is **Locale and Unicode**, clearly distinguish these scopes:

| Concept | What question does it answer? | Example API |
| --- | --- | --- |
| **Locale** | Which language/script/region/variant/extension is requested? | Locale.getLanguage/getScript/getCountry |
| **Charset/encoding** | How are bytes encoded/decoded to characters? | StandardCharsets.UTF_8 |
| **Unicode normalization** | Should two equivalent character strings be normalized to NFC/NFD? | java.text.Normalizer |
| **Unicode case mapping** | Which rules govern upper/lower case conversion? | String.toLowerCase(Locale) |
| **Collation/sorting** | Which language's alphabetical order compares strings? | Collator.getInstance(Locale) |
| **Number/date formatting** | How to format per a specific locale and provider? | NumberFormat, DateTimeFormatter |

For example, two strings can look like the same letter **é**, yet one is encoded as a precomposed code point while the other is **e + combining acute accent**. **Locale.forLanguageTag("fr-FR")** does not normalize the two strings; if business logic requires normalization, use **Normalizer.normalize(text, Normalizer.Form.NFC)** with an appropriate storage/comparison policy.

Conversely, a **script code** like **Cyrl** cannot substitute for UTF-8 or UTF-16 when reading bytes from a file. Reading a Locale does not prove the input encoding is valid and does not analyze every script present in the text.

When processing language-independent technical keywords, such as ASCII identifiers or protocol codes, consider **Locale.ROOT** for case conversion so results do not vary with the machine's default locale:

~~~java
String normalizedKey = input.toLowerCase(Locale.ROOT);
~~~

This is an illustrative snippet requiring an **input** variable. Even so, lowercasing is not equivalent to a full Unicode case-folding algorithm; security-sensitive identifiers require protocol-specific normalization/comparison standards. For user-facing text, appropriate locale-sensitive policies are needed instead.

## 10. Valid Components Do Not Mean Translation Data Is Available

There are several distinct levels of verification:

1. Whether the **tag syntax** is valid — **Locale.Builder** can check this.
2. Whether **language/script/region codes** are meaningful and allowed by application policy — requires checking an allowlist and system requirements.
3. Whether a **resource bundle** has the appropriate translations — you must inspect packaged resources, not merely whether a Locale could be constructed.
4. Whether the **formatter** understands extensions like **ca/nu** — depends on the API/provider and supported calendar or numbering systems.
5. Whether the **user intentionally chose** that preference — do not automatically infer from IP, region name, or script.

A Locale containing **u-ca-chinese** is syntactically valid, yet **is no promise** that DateTimeFormatter or NumberFormat on every JDK/locale will handle every calendar and numbering style as desired. You must test the output of the **formatter the application uses**. A well-structured Unicode type can still be unsupported by a specific service.

**Locale.getDefault()** and the **DISPLAY/FORMAT** categories are JVM-level configurations that can differ between developer machines, CI, and servers. When producing content or data requiring stability, **pass an explicit Locale** to formatters, collators, or display APIs instead of relying on the default.

## 11. Common Mistakes and How to Fix Them

| Misconception / wrong code | Why it is wrong | Correct approach |
| --- | --- | --- |
| Using **getCountry()** assuming it is always an ISO alpha-2 country | Can be a numeric region like **419** | Treat as country/region and keep the standard value |
| Using **getScript()** to determine UTF-8/UTF-16 | Script and encoding are two different concepts | Read charset separately; use StandardCharsets when decoding |
| Merging **zh-Hant** with **zh-Hans** just because of the same language | Different scripts can affect which content is selected | Retain script in the selection key when present |
| Using **Locale.toString()** in HTTP/JSON storage | Java debug string has **_** and **#**, not BCP 47 | Use **toLanguageTag()** |
| Parsing **en_US** as standard BCP 47 | Invalid separator | Use **en-US** and Builder to catch errors |
| Using **forLanguageTag** as an absolute validator | May discard malformed/trailing parts | Use strict Builder and policy checks |
| Calling **getUnicodeLocaleType("calendar")** | Key must be two alphanumeric characters; calendar is **ca** | Call **getUnicodeLocaleType("ca")** |
| Treating **null** and **""** as identical | Missing key differs from key with empty type | Check both states explicitly |
| Using **getExtension('u')** thinking it includes **x** | Each singleton reads one extension | Read **getExtensionKeys** or **getExtension('x')** |
| Treating **getUnicodeLocaleKeys()** as the list of extension singletons | It only returns keys inside **u** | Use **getExtensionKeys()** for u/x/t |
| Assuming **x-private** has uniform meaning across libraries | Private-use is defined per system | Require an explicit application contract |
| Relying on Set order returned by Locale | API does not guarantee desired order | Use TreeSet/sorting when deterministic output is needed |
| Tag **u-nu-thai** proves the user speaks Thai | It is a numbering system keyword, not language | Read getLanguage to know the language |
| Assuming a tag with extensions means formatters support them | Support depends on formatter/provider | Test each formatting type |
| Using server's default Locale to assign region to a regionless tag | Server config does not represent the user | Define an explicit fallback policy |
| Passing raw HTTP Accept-Language to forLanguageTag | Header has multiple tags and q-values | Use Locale.LanguageRange.parse and lookup/filter |
| Building language+script+region strings manually without validation | Can produce invalid tags | Use Locale.Builder |
| Hardcoding translated country names in tests across JDK versions | CLDR data can change | Test codes/tags, control providers if needed |

## 12. Checklist for Real-World Systems

**When receiving a tag:**

1. Confirm whether the input is **a single BCP 47 tag** or an **Accept-Language list**; choose the corresponding parser.
2. If the input is externally supplied and strictness is required, use **Locale.Builder.setLanguageTag** and handle **IllformedLocaleException**.
3. Read **getLanguage/getScript/getCountry/getVariant**; absent components return **""**, do not infer from the server environment.
4. Check **hasExtensions()**, then use **getExtensionKeys()** if needed; read **u** via Unicode getters and **x** via getExtension('x').
5. Distinguish **null**, empty string, and an actual Unicode keyword type.
6. Store the tag using **toLanguageTag()**; if splitting columns, retain script and extensions so information is not lost.

**When applying a selection:**

1. Select from the set of locales with actually supported content, using a defined fallback.
2. Convert codes to display names via display APIs with an explicit Locale; do not assume fixed display text across all JDKs.
3. Apply numbering/calendar/collation keywords **only when the service actually supports them** and has tests.
4. Distinguish UI selection, formatting, and application data; do not treat a Locale as an automatic solution for encoding or normalization.
5. Verify critical tags on the JDK/CLDR/formatters used in production.

### Self-Check Questions

1. What language, script, and region does **zh-Hant-TW** produce? → **zh**, **Hant**, **TW**.
2. Can **getCountry()** return **419**? → Yes, because it represents country/region, including UN M.49.
3. What is getScript() for **Locale.forLanguageTag("vi")**? → **""**, not a default of **Latn**.
4. What does **getExtension('u')** return on a tag with **u-nu-thai**? → **"nu-thai"**.
5. What does **getUnicodeLocaleType("nu")** return when the tag lacks key **nu**? → **null**.
6. If key **u-nu** is present without a type, does it return null or an empty string? → **""**.
7. Does **getUnicodeLocaleKeys()** include **x**? → No. **x** is an extension singleton read via getExtensionKeys/getExtension.
8. Does **stripExtensions()** remove language and region too? → No; it removes extensions.
9. Is **Locale.toString()** or **toLanguageTag()** appropriate for BCP 47 exchange? → **toLanguageTag()**.
10. Does **Locale.Builder** guarantee that a calendar system is supported by formatters? → No; it validates component syntax of Locale, without guaranteeing all locale data/providers.
11. Is **en_US** a standard BCP 47 language tag? → No; use **en-US**.
12. How should an **Accept-Language header containing q-values** be read? → **Locale.LanguageRange.parse(...)** and filter/lookup mechanisms.
13. Can **Locale.getScript()** replace Unicode Normalizer? → No, those are two different functions.

**Conclusion:** **Locale** stores multiple dimensions of a language choice. Use **getLanguage()** for language, **getScript()** for script, **getCountry()** for region; use **getExtensionKeys/getExtension** and **getUnicodeLocaleAttributes/Keys/Type** for extensions. **Locale.Builder** is suited for strict syntax validation, **toLanguageTag()** is suited for BCP 47 exchange, and the presence of an extension **does not mean** every formatter understands or applies it.

**Maintained Reference Documentation:**

- [Oracle Java SE 27 — Locale](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html): BCP 47, language/script/region, extensions, Unicode attributes and keywords.
- [Oracle Java SE 27 — Locale.Builder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.Builder.html): syntax checking, setLanguageTag, setScript, setRegion, setUnicodeLocaleKeyword.
- [Oracle Java SE 17 — Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): API reference for JDK 17+ examples.
- [IETF BCP 47 — RFC 5646](https://www.rfc-editor.org/rfc/rfc5646): structure of language tags.
- [Unicode CLDR / UTS #35](https://unicode.org/reports/tr35/): Unicode locale extension and keyword/type identifiers.