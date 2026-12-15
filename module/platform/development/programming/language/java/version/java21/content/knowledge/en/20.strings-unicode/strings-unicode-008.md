# Character.isEmoji and Related Emoji Properties

Java 21 adds `Character.isEmoji()` and methods for checking Unicode emoji properties. They allow determining which emoji properties a **Unicode code point** has—such as whether it is an emoji in general, has default emoji presentation, is a skin-tone modifier, or can participate as a component of an emoji sequence.

These methods inspect the properties of individual code points. They do not render emojis, do not check whether a font or platform has a corresponding glyph, and do not validate an entire emoji sequence such as a country flag, keycap, or sequence joined by a Zero Width Joiner (ZWJ). When processing a `String`, iterate by code point rather than assuming every `char` is a complete Unicode character.

## 1. Emoji methods in Java 21's `Character`

Java 21 provides five static methods taking an `int codePoint` parameter:

| Method | Meaning |
| --- | --- |
| `Character.isEmoji(int codePoint)` | Returns `true` if the code point has the Unicode `Emoji` property. |
| `Character.isEmojiPresentation(int codePoint)` | Returns `true` if the code point has the `Emoji_Presentation` property, meaning it defaults to emoji-style presentation. |
| `Character.isEmojiModifier(int codePoint)` | Returns `true` if the code point is an emoji modifier, typically used for skin tones. |
| `Character.isEmojiModifierBase(int codePoint)` | Returns `true` if the code point is an emoji base that can combine with an emoji modifier. |
| `Character.isEmojiComponent(int codePoint)` | Returns `true` if the code point has the `Emoji_Component` property, meaning it is a component used in certain emoji sequences. |

These methods were added in Java 21 and rely on the Unicode data supported by that Java version. The API takes `int` because a Unicode code point can lie outside the BMP and require more than one UTF-16 `char` unit to represent.

Example checking several code points:

```java
int grinningFace = 0x1F600;
int digitOne = 0x0031;
int thumbsUp = 0x1F44D;
int mediumSkinTone = 0x1F3FD;

System.out.println(Character.isEmoji(grinningFace));             // true
System.out.println(Character.isEmojiPresentation(grinningFace)); // true

System.out.println(Character.isEmoji(digitOne));                 // true
System.out.println(Character.isEmojiPresentation(digitOne));     // false

System.out.println(Character.isEmojiModifierBase(thumbsUp));     // true
System.out.println(Character.isEmojiModifier(mediumSkinTone));    // true
System.out.println(Character.isEmojiComponent(mediumSkinTone));   // true
```

The digit `1` example shows that `Emoji` and `Emoji_Presentation` are two distinct properties. A digit can serve as the leading component of a keycap emoji, so it has the `Emoji` property, yet by default it is displayed as text rather than with emoji presentation.

## 2. Distinguishing Emoji and Emoji Presentation

`Emoji` indicates that a code point is considered an emoji by Unicode or can be used within an emoji sequence. This property does not guarantee the character will always render as an emoji graphic.

`Emoji_Presentation` indicates that a code point defaults to emoji-style display. Some characters have the `Emoji` property yet default to text-style display. In text content, Variation Selector-16 (`U+FE0F`) is commonly used to request emoji-style presentation; Variation Selector-15 (`U+FE0E`) requests text-style presentation where supported.

Example with the copyright character:

```java
int copyright = 0x00A9;

System.out.println(Character.isEmoji(copyright));             // true
System.out.println(Character.isEmojiPresentation(copyright)); // false

String textStyle = "\u00A9\uFE0E";
String emojiStyle = "\u00A9\uFE0F";

System.out.println(textStyle);
System.out.println(emojiStyle);
```

`Character.isEmojiPresentation(0x00A9)` only checks the default property of the code point `©`. This method does not take an entire string, so it does not evaluate the effect of `U+FE0E` or `U+FE0F` in a string. Actual appearance also depends on the font, operating system, browser, and rendering environment.

Do not use `isEmoji()` as the sole condition to decide whether a character must be rendered with a color font. If you need the Unicode default, also check `isEmojiPresentation()`. If you need to handle string content containing variation selectors, read and process the full sequence of code points according to Unicode rules.

## 3. Emoji modifiers and modifier bases

Emoji modifiers are code points used to represent skin tones. Unicode defines these modifiers in the range `U+1F3FB` to `U+1F3FF`. They generally do not stand alone as complete emojis, but combine with a suitable emoji modifier base.

```java
int wavingHand = 0x1F44B;
int mediumSkinTone = 0x1F3FD;

System.out.println(Character.isEmojiModifierBase(wavingHand)); // true
System.out.println(Character.isEmojiModifier(mediumSkinTone)); // true
```

Example string of a waving hand with a medium skin tone:

```java
String handWithSkinTone = "\uD83D\uDC4B\uD83C\uDFFD";
System.out.println(handWithSkinTone);
```

This string consists of two code points: the base emoji `U+1F44B` and the modifier `U+1F3FD`. In Java, `String.length()` returns the number of UTF-16 units, not the number of code points or the number of emoji characters perceived by the user.

`isEmojiModifierBase()` only indicates that a code point has the modifier base property. It does not confirm that an arbitrary string consisting of a base and modifier is a valid sequence in every context. Validating sequences requires applying Unicode emoji sequence rules.

## 4. Emoji Component and its role in sequences

`Emoji_Component` is a property for code points used as components in certain emoji sequences. Common examples include emoji modifiers, regional indicators, the keycap combining mark, variation selectors, and ZWJ. A component may not form an independent emoji graphic when standing alone.

```java
int skinTone = 0x1F3FD;
int zeroWidthJoiner = 0x200D;
int variationSelector16 = 0xFE0F;
int keycapMark = 0x20E3;

System.out.println(Character.isEmojiComponent(skinTone));             // true
System.out.println(Character.isEmojiComponent(zeroWidthJoiner));      // true
System.out.println(Character.isEmojiComponent(variationSelector16));  // true
System.out.println(Character.isEmojiComponent(keycapMark));          // true
```

Do not equate `Emoji_Component` with `Emoji`. Some code points are technical components of sequences rather than standalone emojis. Therefore, when building filters, counters, or input rules, clarify whether the goal is to find code points with the `Emoji` property, find sequence components, or recognize complete emoji sequences.

## 5. Iterating over strings by Unicode code point

Java represents `String` using UTF-16. A code point in the BMP typically occupies one `char`; a code point outside the BMP is encoded using a surrogate pair of two `char`s. Common emojis lie outside the BMP, so many emojis have `String.length() == 2` even though they are a single code point.

Do not iterate over emojis with `charAt()` or `chars()` and pass each `char` into `Character.isEmoji()`. Doing so splits a surrogate pair into two separate values and loses the original code point.

Use `String.codePoints()` to iterate properly by code point:

```java
String face = "\uD83D\uDE00"; // U+1F600

System.out.println(face.length());                  // 2 UTF-16 units
System.out.println(face.codePointCount(0, face.length())); // 1 code point

face.codePoints().forEach(codePoint -> {
    System.out.printf(
            "U+%04X: emoji=%s, presentation=%s%n",
            codePoint,
            Character.isEmoji(codePoint),
            Character.isEmojiPresentation(codePoint)
    );
});
```

If you need to process using an index loop, use `codePointAt()` and advance the index by `Character.charCount(codePoint)`:

```java
String value = "A\uD83D\uDE00B";

for (int index = 0; index < value.length();) {
    int codePoint = value.codePointAt(index);
    System.out.printf("U+%04X%n", codePoint);
    index += Character.charCount(codePoint);
}
```

`codePoints()` and `codePointAt()` handle surrogate pairs properly. They do not merge multiple code points into a grapheme cluster or emoji sequence. These are two different levels: code points are Unicode code units, whereas a grapheme cluster is close to a character perceived by a human reader.

## 6. A displayed emoji can consist of multiple code points

An emoji sequence can contain multiple code points yet be displayed by fonts and platforms as a single icon. Common forms include:

| Sequence form | Typical components | Example |
| --- | --- | --- |
| Emoji with variation selector | Base emoji + `U+FE0F` | `©️` |
| Emoji with skin tone | Modifier base + emoji modifier | `👍🏽` |
| ZWJ sequence | Emoji + `U+200D` + another emoji | `👩🏽‍💻` |
| Country flag | Two regional indicators | `🇻🇳` |
| Keycap | Digit or `#`/`*`, variation selector depending on form, `U+20E3` | `1️⃣` |

You can iterate over the code points of a ZWJ sequence to inspect each component:

```java
String technologist = "\uD83D\uDC69\uD83C\uDFFD\u200D\uD83D\uDCBB";

technologist.codePoints().forEach(codePoint -> {
    System.out.printf(
            "U+%04X emoji=%s component=%s modifierBase=%s modifier=%s%n",
            codePoint,
            Character.isEmoji(codePoint),
            Character.isEmojiComponent(codePoint),
            Character.isEmojiModifierBase(codePoint),
            Character.isEmojiModifier(codePoint)
    );
});
```

This is a sequence consisting of a woman, skin-tone modifier, ZWJ, and laptop. The `Character` methods evaluate each code point individually. They do not verify that the entire sequence follows RGI emoji sequence rules, nor do they guarantee the current font has a ligature glyph combining them into one icon.

Example of the Vietnam flag consisting of two regional indicators:

```java
String vietnamFlag = "\uD83C\uDDFB\uD83C\uDDF3";

vietnamFlag.codePoints().forEach(codePoint ->
        System.out.println(Character.isEmoji(codePoint))
);
```

Each regional indicator may carry an emoji property, but a country flag requires a valid pair of indicators. A single regional indicator on its own does not represent a country flag. Similarly, the digit `1` has the `Emoji` property, yet only the complete keycap sequence forms a keycap.

## 7. Counting code points with the emoji property is not counting displayed emojis

You can use a stream to count code points that have the `Emoji` property:

```java
String text = "A😀B👍🏽C";

long emojiCodePointCount = text.codePoints()
        .filter(Character::isEmoji)
        .count();

System.out.println(emojiCodePointCount);
```

The result is the number of code points with the `Emoji` property, not the number of emoji icons a user sees. For `👍🏽`, the base and modifier are two code points but typically render as a single grapheme cluster. For flags, keycaps, or ZWJ sequences, a single icon can likewise consist of multiple code points.

Similarly, filtering out every code point for which `isEmoji()` returns `true` can corrupt a string. For example, deleting only modifiers or regional indicators can leave behind text that is no longer a valid sequence. If the product requirement is to limit displayed characters, truncate strings, or moderate emoji sequences, process by grapheme cluster and Unicode Emoji rules rather than simply counting code points.

## 8. Java 21 Unicode data and version limitations

The character properties used by `Character` are tied to the Unicode version implemented in the JDK. Java 21 is based on Unicode 15.0.0. Consequently, a code point added in a newer Unicode version may not yet be recognized by `Character`'s emoji properties in Java 21, even if other fonts or platforms already render that character.

When upgrading the JDK, Unicode data and property check results may change with the newer Java version. If an application needs consistent behavior across machines running different JDKs, determine the target Unicode version and test the code point/sequence set against product requirements. Do not assume Java 21's `Character` API always recognizes every emoji published by Unicode after Unicode 15.0.

## 9. Common mistakes

| Practice or assumption | Problem | Solution |
| --- | --- | --- |
| Passing each `char` into `Character.isEmoji(int)` for all characters | Code points outside the BMP are split into two surrogates, losing the original code point value. | Iterate using `String.codePoints()` or `codePointAt()`. |
| Thinking `isEmoji()` means default emoji presentation | Some characters like digits have the `Emoji` property but not `Emoji_Presentation`. | Also check `isEmojiPresentation()` and variation selectors in the string when needed. |
| Thinking `isEmojiComponent()` confirms a complete emoji | A component may simply be a ZWJ, variation selector, or modifier. | Parse sequences according to Unicode Emoji rules. |
| Counting `isEmoji()` and calling it the number of visible emojis | A single displayed emoji can consist of multiple code points. | Distinguish code points, grapheme clusters, and emoji sequences. |
| Deleting individual code points with the emoji property | Can leave stray ZWJs, modifiers, or regional indicators behind. | Process entire grapheme clusters/emoji sequences as required. |
| Assuming JDK 21 recognizes all newest emojis | Java 21's Unicode data is tied to Unicode 15.0.0. | Check the JDK's Unicode version and choose an appropriate Java version. |
| Assuming `Character` controls how emojis look on screen | The API only provides Unicode properties; it does not control fonts or renderers. | Test in actual display environments. |

## 10. Official references

- [Java SE 21 API — `Character`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html): `isEmoji`, `isEmojiPresentation`, `isEmojiModifier`, `isEmojiModifierBase`, `isEmojiComponent`, and JDK Unicode version information.
- [Java SE 21 API — `String.codePoints()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#codePoints()): iterating over a string by Unicode code point.
- [Unicode Technical Standard #51 — Unicode Emoji](https://www.unicode.org/reports/tr51/): emoji properties, modifiers, variation selectors, ZWJ, and emoji sequences.
- [Unicode 15.0.0 — Emoji Data](https://www.unicode.org/Public/15.0.0/ucd/emoji/emoji-data.txt): emoji property data used as the basis for Unicode 15.0.
