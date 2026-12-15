# ResourceBundle: Bundle Formats and Candidate Locale Lists

## Objectives

**java.util.ResourceBundle** helps Java applications retrieve text and localized resources for a specific **Locale**. When calling **ResourceBundle.getBundle(...)**, Java does not simply look for a single file named after the locale: it determines **candidate locales**, tries **bundle formats**, selects an available bundle, and builds a **parent chain** to look up missing keys.

After this lesson, you can:

1. Distinguish **base bundle name**, **requested Locale**, **candidate Locale**, **actual loaded Locale**, **format**, **fallback Locale**, and **parent-key lookup**.
2. Explain the default formats **java.class** and **java.properties**, their precedence order, and when to use **ResourceBundle.Control.FORMAT_DEFAULT**, **FORMAT_PROPERTIES**, and **FORMAT_CLASS**.
3. Understand the naming convention **Messages_vi_VN.properties** from the language tag **vi-VN**, along with the root bundle **Messages.properties**.
4. Use **ResourceBundle.Control.getCandidateLocales(...)** to obtain the candidate order for **vi-VN** and locales with scripts such as **zh-Hant-TW**, instead of manually concatenating suffixes.
5. Distinguish fallback when **a bundle is missing**, fallback via **Locale.getDefault()**, and lookup via **parent bundles** when a key is missing.
6. Understand why **getNoFallbackControl(...)** prevents trying the default locale yet **does not exclude root and parent bundles**.
7. Work with **UTF-8 .properties** files containing Vietnamese text on modern JDKs, as well as packaging resources into the classpath.
8. Compile and run Java 17+ examples verifying candidate lists, formats, root/parent fallback, `MissingResourceException`, and class-before-properties precedence.
9. Recognize caching, named modules, encoding, packaging, key coverage, and wrong-bundle selection pitfalls.

**Knowledge scope:** Examples are based on currently supported APIs in **java.base**, using **JDK 17+**; successfully run on **OpenJDK 24.0.2** with **--release 17**. Legacy resource rules or obsolete encoding workarounds are not presented as requirements of modern Java.

## 1. How Does ResourceBundle Select Resources?

An application uses the base name **demo.i18n.Messages** and has these files:

~~~text
demo/i18n/
├── Messages.properties
├── Messages_vi.properties
└── Messages_vi_VN.properties
~~~

If the user chooses Vietnamese in Viet Nam:

~~~java
// Illustrative snippet; requires importing java.util.Locale and ResourceBundle.
Locale locale = Locale.forLanguageTag("vi-VN");
ResourceBundle messages =
        ResourceBundle.getBundle("demo.i18n.Messages", locale);
~~~

ResourceBundle must resolve several distinct steps:

~~~text
getBundle("demo.i18n.Messages", vi-VN)
                  │
                  ▼
       Candidate locales
            vi-VN → vi → root
                  │
                  ▼
        Formats for each candidate
          java.class → java.properties
                  │
                  ▼
        Select matching available bundle
                  │
                  ▼
      Attach available parent bundles
                  │
                  ▼
         getString("some.key")
          ├── in specific bundle
          ├── if missing, in parent
          └── if absent, MissingResourceException
~~~

**A candidate locale does not guarantee that the corresponding bundle exists**. **bundle.getLocale()** reflects the actual locale of the loaded bundle, not necessarily the requested locale.

## 2. Resource Names and Locale Components

### 2.1. Base Name Is Not a Full File Path

When a file is located at **demo/i18n/Messages_vi_VN.properties**, the base name is:

~~~text
demo.i18n.Messages
~~~

Do not pass **demo/i18n/Messages**, **demo.i18n.Messages.properties**, or the **_vi_VN** suffix as the base name of a standard convention resource family.

In build tools, files are typically placed at:

~~~text
src/main/resources/demo/i18n/Messages.properties
src/main/resources/demo/i18n/Messages_vi.properties
src/main/resources/demo/i18n/Messages_vi_VN.properties
~~~

The build must copy those files to **demo/i18n/** in the output classes/JAR; merely existing in source directories is not enough if the runtime cannot see them.

### 2.2. Locale Tags and File Names Use Different Syntax

**Locale.forLanguageTag("vi-VN")** creates a Locale with **language=vi**, **region=VN**. **Locale.toLanguageTag()** normally prints **vi-VN** per BCP 47. Meanwhile, bundle suffixes follow the ResourceBundle convention using underscores:

~~~text
BCP 47 language tag : vi-VN
Bundle suffix       : _vi_VN
Bundle resource     : Messages_vi_VN.properties
~~~

Some Locales also have a **script** such as **Hant**, or a **variant**. For complex locales, the candidate list is not simply stripping hyphen-separated segments from the end.

### 2.3. What Does Locale.ROOT Mean?

**Locale.ROOT** is the Locale with no language/script/region/variant. The root bundle corresponds to **Messages.properties**. Do not equate root with English: each app decides which default language its root contains.

**Locale.ROOT.toString()** is normally the empty string, while **toLanguageTag()** may be **und**. For readable logs, examples display root as the string **<root>**.

A root bundle serves both as a fallback option when no suitable localization is found and as the **parent of specific bundles**.

## 3. Two Standard Formats of ResourceBundle

ResourceBundle supports two formats by default:

| Format | Input | Common Implementation |
| --- | --- | --- |
| **java.class** | Compiled class matching the bundle name | **ListResourceBundle** or a ResourceBundle subclass |
| **java.properties** | `.properties` text file | **PropertyResourceBundle** |

Predefined format lists:

~~~java
ResourceBundle.Control.FORMAT_DEFAULT
ResourceBundle.Control.FORMAT_PROPERTIES
ResourceBundle.Control.FORMAT_CLASS
~~~

Values:

~~~text
FORMAT_DEFAULT    = [java.class, java.properties]
FORMAT_PROPERTIES = [java.properties]
FORMAT_CLASS      = [java.class]
~~~

**The order in FORMAT_DEFAULT matters**: for the same candidate locale, the loader tries **class before properties**. This is format precedence, not candidate locale order.

For **vi-VN**, when using the default format, the typical sequence of locale/format pairs is:

~~~text
1. Messages_vi_VN.class
2. Messages_vi_VN.properties
3. Messages_vi.class
4. Messages_vi.properties
5. Messages.class
6. Messages.properties
~~~

This sequence illustrates the **logical lookup order**, which may be satisfied from the cache and does not require all six artifacts to exist.

### 3.1. Property-Based Bundle

Example **Messages_vi_VN.properties**:

~~~properties
title=Xin chào Việt Nam
button.ok=Đồng ý
button.cancel=Hủy
~~~

`.properties` files map keys to strings. This approach suits UI messages, CLI output, labels/buttons, and standard localization; translators can work with text resources without editing Java source code.

Key points:

- Each file must have the exact candidate name and reside in the proper package resource path.
- Keys are accessed via **getString("button.ok")**, **containsKey(...)**, **keySet()**, etc.
- **MissingResourceException** occurs if a key is absent from both the selected bundle and its parents.
- Properties files do not natively handle all variable substitution, pluralization, or word-order requirements; when formatting is needed, use an appropriate formatter API such as **MessageFormat** with the right locale.
- Never put secrets/passwords/API tokens in localization files.
- Ensure the build pipeline copies files into the runtime artifact rather than leaving them only in source directories.

### 3.2. Class-Based Bundle

**ListResourceBundle** is the current standard API for declaring key/value pairs in a Java class:

~~~java
// Sample file snippet: demo/i18n/Labels_vi_VN.java
package demo.i18n;

import java.util.ListResourceBundle;

public final class Labels_vi_VN extends ListResourceBundle {
    @Override
    protected Object[][] getContents() {
        return new Object[][] {
                {"title", "title from class"}
        };
    }
}
~~~

When compiled, this creates class **demo.i18n.Labels_vi_VN**. It can be selected for base name **demo.i18n.Labels** and locale **vi-VN**. **ListResourceBundle** holds key/object pairs; values do not have to be Strings, though **getString** requires the value to be of type String.

Class bundles fit certain resources with object values or Java-based configuration. However, **a class bundle is Java code**: do not load it from untrusted sources and avoid placing complex side effects in translation lookups.

### 3.3. What If Both Class and Properties Exist for the Same Locale?

Suppose the artifact contains:

~~~text
Labels_vi_VN.class
Labels_vi_VN.properties
~~~

With **FORMAT_DEFAULT**, the class takes precedence. Thus, editing text in `.properties` while the app keeps reading the old class is a symptom that can occur. With **FORMAT_PROPERTIES**, lookup is restricted to `.properties`.

Avoid having duplicate class and properties bundles for the same family/locale unless you have a clear reason. Beyond format precedence, the **ResourceBundle cache** can also produce surprising results when switching Controls between calls.

## 4. UTF-8 in Modern PropertyResourceBundle

On **Java 9 and later**, **PropertyResourceBundle** uses **UTF-8 by default** when reading properties via an InputStream. Therefore, on JDK 17+, you can write Vietnamese directly in UTF-8:

~~~properties
greeting=Xin chào
country=Việt Nam
prompt=Bạn muốn tiếp tục?
~~~

This is an important point when reading older documentation: it is no longer mandatory to convert all Vietnamese characters to **\\uXXXX** or save files in ISO-8859-1 as in obsolete workflows.

**Contract details to know:**

- If an input stream contains bytes that cannot be decoded as UTF-8, `PropertyResourceBundle` has a mechanism to retry with ISO-8859-1 for legacy data compatibility, unless an encoding is explicitly forced via the relevant system property.
- The system property **java.util.PropertyResourceBundle.encoding** can be set to **UTF-8** or **ISO-8859-1** per the documentation. If forcing UTF-8 is needed, configure it at JVM/class initialization time rather than after `PropertyResourceBundle` has already been used.
- **Properties.load(InputStream)** is a different API with its own charset rules. Do not infer that every `.properties` read across all Java APIs uses UTF-8 like `PropertyResourceBundle`.
- `javac`'s **-encoding UTF-8** only configures how Java source files are read. It **does not automatically transcode** `.properties` files copied to the output.
- Properties files also have escape/backslash syntax, comments, and key/value delimiters; test data containing **=**, **:**, backslashes, leading whitespace, or newlines.
- Keep source properties in UTF-8 without BOM if your build pipeline allows it, and verify results by actually reading from the built artifact.

**Operational focus:** use UTF-8 end to end from editor → repository → build → JAR/classes → runtime, with tests containing real Vietnamese characters. Encoding fallback should never be relied upon to mask improperly saved files.

## 5. Candidate Locales: How Java Searches for Bundles

Key API:

~~~java
// Illustrative snippet; imports ResourceBundle and Locale.
ResourceBundle.Control control =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

List<Locale> candidates = control.getCandidateLocales(
        "demo.i18n.Messages", Locale.forLanguageTag("vi-VN"));
~~~

**getCandidateLocales** computes the ordered list of Locales to try. It does not check which files actually exist. The simple and common result is:

~~~text
vi-VN -> vi -> <root>
~~~

Which corresponds to the suffixes:

~~~text
Messages_vi_VN
Messages_vi
Messages
~~~

### 5.1. Locale with Script: zh-Hant-TW

For **Locale.forLanguageTag("zh-Hant-TW")**, the result observed in the test program is:

~~~text
zh-Hant-TW -> zh-Hant -> zh-TW -> zh -> <root>
~~~

This example shows that **script** and **region** have distinct specificity-reduction steps. The corresponding resource candidates are:

~~~text
Messages_zh_Hant_TW.properties
Messages_zh_Hant.properties
Messages_zh_TW.properties
Messages_zh.properties
Messages.properties
~~~

**Do not manually split language tags** and assume you have reproduced the JDK algorithm. Candidate generation has special cases and variants for language, script, country, and variant; the right way to verify is to call the API itself with the Locales you need to support.

### 5.2. Candidate List Is Not the List of Found Resources

A Locale appearing in the list **does not mean** the corresponding file exists. When **Messages_vi_VN.properties** is missing, the loader can try **Messages_vi.properties** next. If `vi` is also missing, root or a fallback locale may be considered depending on Control.

To find out which bundle was ultimately selected, use:

~~~java
// Illustrative snippet after getBundle returns.
Locale actual = bundle.getLocale();
~~~

Do not treat **requestedLocale** as proof that the app found a bundle at that exact locale.

### 5.3. Do Not Hard-Code the Number of Candidates

A locale with a complex variant or script can produce more than three candidate steps. Some locales have standard exceptions documented by the JDK, so unit tests should call **getCandidateLocales** rather than hard-coding an incorrect order.

When writing a custom **ResourceBundle.Control**, you may alter the candidate list according to your policy, but you must ensure valid ordering, consistency, and no unexpected fallback.

## 6. Three Fallback Mechanisms to Keep Distinct

Many internationalization bugs stem from using the word "fallback" for three different behaviors.

### 6.1. Fallback to a Less Specific Locale

When the requested locale **vi-VN** has no dedicated bundle, the next candidates are **vi** and **root**. If **Messages_vi.properties** exists, it may become the actual selected bundle, with **bundle.getLocale()** equal to **vi**.

This is the **candidate selection** step.

### 6.2. Fallback to the JVM Default Locale

**Locale.getDefault()** is the JVM's default locale. When no bundle matching the requested locale is found, `ResourceBundle` with the default Control may try the **default locale**.

**Important detail:** If target lookup only encounters the **root bundle**, `ResourceBundle` may hold root provisionally and continue searching the default locale; do not claim that root is always returned immediately before all fallback possibilities. Only if no suitable fallback exists is root used as the final choice.

This explains why on a machine defaulting to **en-US**, requesting **fr-CA** when French resources are missing may return the English bundle instead of root, depending on available files and Control.

### 6.3. Parent-Key Lookup After Selecting a Bundle

When bundle **vi-VN** is selected but lacks the key **sharedVi**, Java can look in parent **vi**, then root. **Parent lookup does not change `bundle.getLocale()`**: the selected bundle remains `vi-VN` even if a key is found in a less specific file.

Example:

~~~text
Messages_vi_VN.properties
    title=Xin chào Việt Nam

Messages_vi.properties
    title=Xin chào
    sharedVi=from vi

Messages.properties
    title=Root title
    sharedRoot=from root
~~~

When the selected bundle is `vi-VN`:

| Key | Source | Value |
| --- | --- | --- |
| title | vi-VN | Xin chào Việt Nam |
| sharedVi | vi | from vi |
| sharedRoot | root | from root |

**Selecting a bundle for a specific locale does not mean all keys have been translated in that locale.**

## 7. getControl and getNoFallbackControl

Current factory methods:

~~~java
ResourceBundle.Control standard =
        ResourceBundle.Control.getControl(
                ResourceBundle.Control.FORMAT_DEFAULT);

ResourceBundle.Control propertiesOnly =
        ResourceBundle.Control.getControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle.Control propertiesWithoutDefaultFallback =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);
~~~

Where:

- **getControl(FORMAT_DEFAULT)** keeps both formats (**class then properties**) and Control's default-fallback policy.
- **getControl(FORMAT_PROPERTIES)** searches properties only, while still allowing default-locale fallback.
- **getNoFallbackControl(FORMAT_PROPERTIES)** searches properties only and **getFallbackLocale** returns null, never trying **Locale.getDefault()**.

**"No fallback" here does not mean omitting root**. **Locale.ROOT** remains in the standard candidate list and the root bundle can still be selected. Likewise, parent-key lookup still works for the selected bundle.

If neither candidates nor root has a bundle, **ResourceBundle.getBundle(...)** may throw **MissingResourceException**. If a bundle exists but a key is absent throughout the parent chain, **getString** may also throw the same exception.

## 8. Runnable Java 17+ Program: Candidates + Formats + Keys

The example below consists of **one Java source file** and **three UTF-8 `.properties` files**. It has been tested on OpenJDK 24.0.2 with **--release 17**, covering Vietnamese output, candidate orders, and missing-key behavior.

### 8.1. Initial Structure

~~~text
bundle-demo/
├── src/demo/i18n/BundleFormatsDemo.java
└── resources/demo/i18n/
    ├── Messages.properties
    ├── Messages_vi.properties
    └── Messages_vi_VN.properties
~~~

### 8.2. The Properties Files

**resources/demo/i18n/Messages.properties**

~~~properties
title=Root title
sharedRoot=from root
~~~

**resources/demo/i18n/Messages_vi.properties**

~~~properties
title=Xin chào
sharedVi=from vi
~~~

**resources/demo/i18n/Messages_vi_VN.properties**

~~~properties
title=Xin chào Việt Nam
~~~

Do not copy **sharedVi** or **sharedRoot** into `vi-VN`: the example intentionally omits them to demonstrate parent-bundle lookup.

### 8.3. Complete Java Source

**src/demo/i18n/BundleFormatsDemo.java**

~~~java
package demo.i18n;

import java.util.List;
import java.util.Locale;
import java.util.MissingResourceException;
import java.util.ResourceBundle;
import java.util.stream.Collectors;

public final class BundleFormatsDemo {
    private static final String BASE = "demo.i18n.Messages";
    private static final ResourceBundle.Control PROPERTIES_ONLY =
            ResourceBundle.Control.getNoFallbackControl(
                    ResourceBundle.Control.FORMAT_PROPERTIES);

    private static String label(Locale locale) {
        return Locale.ROOT.equals(locale)
                ? "<root>" : locale.toLanguageTag();
    }

    private static String candidates(Locale locale) {
        List<Locale> locales = PROPERTIES_ONLY.getCandidateLocales(BASE, locale);
        return locales.stream().map(BundleFormatsDemo::label)
                .collect(Collectors.joining(" -> "));
    }

    public static void main(String[] args) {
        Locale viVN = Locale.forLanguageTag("vi-VN");
        System.out.println("formatsDefault="
                + ResourceBundle.Control.FORMAT_DEFAULT);
        System.out.println("formatsProperties="
                + PROPERTIES_ONLY.getFormats(BASE));
        System.out.println("candidatesVi=" + candidates(viVN));
        System.out.println("candidatesZh="
                + candidates(Locale.forLanguageTag("zh-Hant-TW")));

        ResourceBundle vietnamese = ResourceBundle.getBundle(
                BASE, viVN, BundleFormatsDemo.class.getClassLoader(),
                PROPERTIES_ONLY);
        System.out.println("selected=" + label(vietnamese.getLocale()));
        System.out.println("title=" + vietnamese.getString("title"));
        System.out.println("sharedVi=" + vietnamese.getString("sharedVi"));
        System.out.println("sharedRoot=" + vietnamese.getString("sharedRoot"));

        ResourceBundle frenchCanada = ResourceBundle.getBundle(
                BASE, Locale.forLanguageTag("fr-CA"),
                BundleFormatsDemo.class.getClassLoader(), PROPERTIES_ONLY);
        System.out.println("frSelected=" + label(frenchCanada.getLocale()));
        System.out.println("frTitle=" + frenchCanada.getString("title"));
        System.out.println("defaultLocaleFallbackDisabled="
                + (PROPERTIES_ONLY.getFallbackLocale(BASE, viVN) == null));

        try {
            vietnamese.getString("notFound");
        } catch (MissingResourceException expected) {
            System.out.println("missingKey=MissingResourceException");
        }
    }
}
~~~

### 8.4. Build and Run Commands

On Linux/macOS/Bash, run from the **bundle-demo** directory:

~~~bash
mkdir -p build/demo/i18n

javac -encoding UTF-8 --release 17 \
    -d build \
    src/demo/i18n/BundleFormatsDemo.java

cp resources/demo/i18n/Messages*.properties build/demo/i18n/

java -cp build demo.i18n.BundleFormatsDemo
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force build/demo/i18n | Out-Null
javac -encoding UTF-8 --release 17 -d build src/demo/i18n/BundleFormatsDemo.java
Copy-Item resources/demo/i18n/Messages*.properties build/demo/i18n/
java -cp build demo.i18n.BundleFormatsDemo
~~~

**Why is the copy step needed?** `javac` compiles Java sources into classfiles; in manual CLI examples it does not automatically copy **resources/** into the output classes directory. When using Maven/Gradle, the resource-processing step normally handles this, though you must still verify the actual JAR.

### 8.5. Exact Stdout (Verified)

~~~text
formatsDefault=[java.class, java.properties]
formatsProperties=[java.properties]
candidatesVi=vi-VN -> vi -> <root>
candidatesZh=zh-Hant-TW -> zh-Hant -> zh-TW -> zh -> <root>
selected=vi-VN
title=Xin chào Việt Nam
sharedVi=from vi
sharedRoot=from root
frSelected=<root>
frTitle=Root title
defaultLocaleFallbackDisabled=true
missingKey=MissingResourceException
~~~

**These are 12 lines of stdout**, with no dependencies outside the JDK.

Interpretation:

1. The default format list puts class before properties.
2. The program's Control allows properties only.
3. `vi-VN` candidates narrow from specific region down to language and root.
4. A locale with script like `zh-Hant-TW` has a more complex candidate order.
5. Java finds the `vi-VN` bundle, so the selected Locale is `vi-VN`.
6. The `title` key comes from the `vi-VN` resource.
7. Keys `sharedVi` and `sharedRoot` are retrieved through the parent chain.
8. For `fr-CA` with a Control that does not try the JVM default locale, the root resource is selected.
9. Key `notFound` does not exist in the selected bundle or parents, so `getString` throws `MissingResourceException` and the code catches the expected exception.

**QA note:** The test uses literal UTF-8 **Xin chào Việt Nam** in properties, proving that Unicode escapes are not needed on Java 17+ when files are saved with the proper encoding.

## 9. Program Verifying Class Precedence Over Properties

This is an **independent** test using base name **demo.i18n.Labels**. Keep the previous files or create a new project with package **demo.i18n**; the program depends only on two Java files and one properties file.

### 9.1. Class Bundle

**src/demo/i18n/Labels_vi_VN.java**

~~~java
package demo.i18n;

import java.util.ListResourceBundle;

public final class Labels_vi_VN extends ListResourceBundle {
    @Override
    protected Object[][] getContents() {
        return new Object[][] {
                {"title", "title from class"}
        };
    }
}
~~~

### 9.2. Properties Bundle for the Same Locale

**resources/demo/i18n/Labels_vi_VN.properties**

~~~properties
title=title from properties
~~~

### 9.3. Format Precedence Test Code

**src/demo/i18n/FormatPrecedenceDemo.java**

~~~java
package demo.i18n;

import java.util.Locale;
import java.util.ResourceBundle;

public final class FormatPrecedenceDemo {
    public static void main(String[] args) {
        String base = "demo.i18n.Labels";
        Locale locale = Locale.forLanguageTag("vi-VN");
        ClassLoader loader = FormatPrecedenceDemo.class.getClassLoader();

        System.out.println("defaultFormat="
            + ResourceBundle.getBundle(base, locale, loader).getString("title"));

        ResourceBundle.clearCache(loader);
        ResourceBundle.Control onlyProperties =
            ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);
        System.out.println("propertyOnly="
            + ResourceBundle.getBundle(base, locale, loader, onlyProperties)
                .getString("title"));
    }
}
~~~

### 9.4. Build and Output

~~~bash
mkdir -p build/demo/i18n
javac -encoding UTF-8 --release 17 -d build \
    src/demo/i18n/Labels_vi_VN.java \
    src/demo/i18n/FormatPrecedenceDemo.java
cp resources/demo/i18n/Labels_vi_VN.properties build/demo/i18n/
java -cp build demo.i18n.FormatPrecedenceDemo
~~~

**Windows PowerShell:** replace the two multiline commands with a single-line `javac` command and use **Copy-Item** instead of **cp** if needed.

**Exact stdout on OpenJDK 24.0.2:**

~~~text
defaultFormat=title from class
propertyOnly=title from properties
~~~

**Why call `clearCache(loader)`?** The ResourceBundle cache can cause a result already loaded under an older format policy to be returned when you switch Control within the same process. The test clears the cache to isolate the two branches. **Do not call `clearCache` routinely on application request paths**; it affects many bundles sharing the loader and can cause overhead.

## 10. ResourceBundle Cache and Control Consistency

ResourceBundle caches bundles to reduce lookups and I/O. Consequently:

- Editing a `.properties` file in a directory without the process seeing it immediately is expected behavior.
- Switching between **FORMAT_DEFAULT** and **FORMAT_PROPERTIES** for the same base name/loader without managing the cache may return a bundle loaded under the earlier format.
- Control documentation requires **getFormats** and **getCandidateLocales** to stay consistent across **getBundle** calls for the same base bundle; otherwise unexpected results may occur.
- When hot reload is needed, consider an appropriate TTL/reload policy or deployment restart rather than calling **clearCache()** continuously.
- Custom Controls used concurrently must be thread-safe.
- In systems with plugin classloaders, lookups only see resources accessible to the corresponding classloader/module.

**getFormats(...)** is not a translation key table; it describes the allowed bundle representations to load. **getCandidateLocales(...)** does not load bundles; it describes the locale order. Only **getBundle(...)** performs lookup, loading, and parent-chain attachment.

## 11. Named Modules Differ from Classpath Examples

**ResourceBundle.Control** is designed for applications in the **unnamed module/classpath**. The **ResourceBundle.getBundle(..., Control)** overloads throw **UnsupportedOperationException** when called from a **named module** under the modern JDK contract.

The lesson's main example intentionally runs via **java -cp** (unnamed module), so it is allowed to use:

~~~java
ResourceBundle.getBundle(baseName, locale, loader, control);
~~~

When moving to JPMS/named modules, look at overloads accepting **Module**, for example:

~~~java
// Illustrative snippet in a program with a valid module.
ResourceBundle bundle =
        ResourceBundle.getBundle(baseName, requestedLocale, targetModule);
~~~

For providers residing in modules, there is **java.util.spi.ResourceBundleProvider**, **ServiceLoader**, and the corresponding module declarations. Do not mechanically copy a classpath Control example into a named module; you must also account for resource packaging, encapsulation, and module access.

**Both properties and class formats remain supported.** The difference lies in the lookup/loading mechanism and access permissions when an application is modularized, not because ResourceBundle has become an obsolete API.

## 12. Hands-On Verification of Candidates and Key Fallback

### 12.1. When Only the Language Bundle Exists

If you delete **Messages_vi_VN.properties** from a clean output directory while keeping **Messages_vi.properties**, requesting **vi-VN** can select the **vi** bundle. Print:

~~~java
// Illustrative code snippet.
System.out.println(bundle.getLocale().toLanguageTag());
~~~

With this file set and the example's Control, the expected output is **vi**, not `vi-VN`. This is **bundle locale fallback**.

### 12.2. Root Fallback and Default Locale

If only **Messages.properties** remains, requesting `vi-VN` may receive root. However, with the default Control and a JVM default locale that has an available bundle, the loader may try the default locale before deciding to use root.

The test uses **getNoFallbackControl(FORMAT_PROPERTIES)** so no machine unexpectedly tries a default locale. **Do not conclude that this control omits root**: in the `fr-CA` test, root is still returned.

### 12.3. Key Fallback

If the selected `vi-VN` bundle lacks the key **sharedVi**, **getString("sharedVi")** searches through parent `vi`. If missing in `vi` but present in root, the loader can take it from root. **getLocale()** on the selected bundle does not change just because a key came from a parent.

### 12.4. Key Missing Everywhere

**MissingResourceException** when calling **getString** should be handled per app policy: fail-fast in tests/CI, contextual error reporting in dev, or controlled product fallback if business rules permit. Do not silently return an empty string and hide untranslated keys.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Troubleshooting Action |
| --- | --- | --- |
| **MissingResourceException** on `getBundle` | Wrong base name, unpackaged resource, missing candidate/root | Check resource path in artifact, base name, classloader |
| **MissingResourceException** on `getString` | Key missing in selected bundle and parents | Check candidate files and root |
| Edited `.properties` but still seeing old text | Class bundle takes precedence, ResourceBundle cache, or file not copied into JAR | Print formats, check compiled class for same locale, cache, and artifact |
| Java picks the machine's default language | Default-locale fallback is active | Inspect `Locale.getDefault`, `Control.getFallbackLocale`, actual `getLocale` |
| `vi-VN` resolves to `vi` | Missing `vi-VN` bundle or wrong file suffix | Check candidate list and filename `Messages_vi_VN.properties` |
| `Messages_vi-VN.properties` not found | Used BCP 47 hyphen instead of resource naming | Use `Messages_vi_VN.properties` |
| Only root exists and assumed all keys are translated | Root acts as fallback for bundle or keys | Check locale/key coverage explicitly |
| Vietnamese characters display incorrectly | Wrong encoding in resource bytes or unsupported terminal output | Verify UTF-8 content in artifact and resulting Java String |
| Same locale has both `.class` and `.properties` | `FORMAT_DEFAULT` prefers class | Choose a consistent format policy; remove unneeded duplicates |
| `FORMAT_PROPERTIES` has no effect | Result came from earlier cache | Isolate tests or `clearCache` in tests; unify production policy |
| Control overload fails in named module | API does not support Control from named modules | Use module-aware ResourceBundle APIs/providers |
| `keySet` iteration order varies between runs | No contract guaranteeing a desired key order | Sort keys explicitly if deterministic output order is needed |
| Resource exists in `src` but missing at runtime | Resources not copied to classpath/JAR | Fix build pipeline/resource task |
| Different results between CI and laptop | Different `Locale.getDefault`, classloader, artifact, or cache | Pin locale policy/tests and inspect runtime environment |

### Practical Diagnostic Workflow

1. Log **baseName** and **requestedLocale.toLanguageTag()**.
2. Using the active Control, print **getCandidateLocales(...)**.
3. Print **getFormats(baseName)** and check whether class or properties takes precedence.
4. Confirm resources/classes **actually exist in the runtime artifact**.
5. Use **bundle.getLocale()** to see which locale was selected.
6. If a value is wrong, inspect the parent chain and keys; do not check only the selected locale.
7. For unexpected fallback, check **Locale.getDefault()** and `Control.getFallbackLocale(...)`.
8. If content changes without reloading, check cache/TTL and the deployment process.
9. With JPMS, check overloads and resource read permissions in modules.
10. Write a regression test reproducing the exact failing locale + keys + encoding.

## 14. Translation Integrity and Release Readiness

ResourceBundle fallback is helpful because the app can display a message from a parent when a locale-specific file lacks some keys. However, it can mask missing translations if tests only check that the application does not crash.

A localization test suite should define:

- **Officially supported locales** (e.g., `vi-VN`, `en-US`) vs fallback-only locales.
- **Required keys** that must exist in each locale.
- Whether fallback to root is permitted for each group of keys.
- Compatibility of data types, `MessageFormat` placeholders, and formatting across languages.
- Correct encoding for all resource files after packaging.
- Absence of duplicate/typo keys, missing resources, or class bundles shadowing properties files.
- When adding script or variant locales, whether candidate lists reflect requirements.

**`getString(key)` succeeding does not mean the key has a translation in the requested locale**; measuring translation completeness requires checking the concrete resource sources via a dedicated QA process.

## 15. Practice Exercises

1. In the main example, change the requested locale from `vi-VN` to `vi` and print **getLocale()** along with keys from parents.
2. Temporarily remove **Messages_vi_VN.properties** from a **clean build output**. Predict the selected locale and compare with the actual result.
3. Keep root, remove `vi` and `vi-VN`, and request `fr-CA`. Use the no-fallback Control to verify root is selected.
4. Add **Messages_en.properties** and a JVM test with default `en-US`, comparing the default Control with the no-fallback Control to understand default-locale fallback.
5. Print **getCandidateLocales** for `vi-VN`, `en-US`, `zh-Hant-TW`, and a locale with a variant. Explain why scripts can produce candidates that cannot be derived trivially from the tag.
6. Run the second example with both **Labels_vi_VN.class** and **Labels_vi_VN.properties**. Remove the `clearCache` step and observe how a cached bundle can affect the result.
7. Add keys **login=Đăng nhập** and **logout=Đăng xuất** to UTF-8 properties. Read and test them under JDK 17+.
8. Package the resources into a JAR; verify that the path **demo/i18n/Messages_vi_VN.properties** exists inside the artifact.
9. Create a new candidate locale with no file, try retrieving a key only in root and a completely missing key; distinguish bundle fallback from `MissingResourceException`.
10. Design a translation completeness test table for at least two locales, ensuring root fallback is not equated with a complete translation.
11. Convert a test application to a named module and explore `getBundle` overloads taking **Module** instead of `Control`.

## 16. Implementation Checklist

- [ ] Base name contains no locale suffix or `.properties` extension.
- [ ] Resource path matches package structure and is copied to the right location in runtime classpath/JAR.
- [ ] Locale is created via explicit APIs (e.g., `Locale.forLanguageTag`), not ad-hoc string concatenation.
- [ ] Know that requested locale and actual loaded locale are two distinct values.
- [ ] Understand candidate order; test script/variant locales when needed.
- [ ] Choose an explicit class/properties policy; do not create dual-format bundles with the same name unintentionally.
- [ ] Vietnamese properties files are saved in UTF-8 and read properly on supported JDKs.
- [ ] Know that `getNoFallbackControl` does not remove root or the parent chain.
- [ ] Have a root bundle or transparent missing-locale policy.
- [ ] Distinguish missing bundle from missing key and provide proper diagnostics.
- [ ] Do not rely implicitly on JVM default locale in tests requiring determinism.
- [ ] Control caching and reload policy; do not call `clearCache` on every request.
- [ ] Use module-aware APIs when the application is a named module.
- [ ] Never store secrets in resource bundles; load only trusted artifacts.
- [ ] Test source, output/JAR, Vietnamese stdout, required keys, and fallback cases.

## Conclusion

**ResourceBundle.getBundle(...)** coordinates **baseName → candidate locales → format selection → fallback locale → parent chain**. For `vi-VN`, the usual list is **vi-VN → vi → root**; for `zh-Hant-TW`, script/region create additional steps. **FORMAT_DEFAULT** prioritizes class bundles before properties for the same candidate. **FORMAT_PROPERTIES** restricts lookup to text resources; **getNoFallbackControl** only disables default-locale fallback and does not sever root or parent-key lookup.

On Java 17+, properties-based ResourceBundles can use **UTF-8 Vietnamese directly**. Verify resource paths in real artifacts, use **getCandidateLocales/getFormats/getLocale** for diagnostics, and keep cache/locale policies consistent so your application localizes reliably across machines.

**Currently applicable official API references:**

- [ResourceBundle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html)
- [ResourceBundle.Control — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html)
- [PropertyResourceBundle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html)
- [ListResourceBundle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ListResourceBundle.html)
- [Locale — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html)
- [ResourceBundleProvider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html)