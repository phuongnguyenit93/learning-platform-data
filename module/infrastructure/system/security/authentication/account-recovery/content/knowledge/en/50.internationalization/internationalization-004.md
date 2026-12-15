# Localized phone formatting in account recovery flows

## 1. Goal: keep phone numbers recognizable while preserving the recovery destination

In an account recovery flow, phone numbers may appear when entering an identifier, selecting a code delivery channel, confirming contact details, or handling a lost MFA device. Users usually remember numbers in the formatting conventions of the issuing region, whereas the delivery system needs a consistent destination.

**Localized phone formatting** is the practice of accepting and presenting phone numbers according to their numbering-region context while localizing labels, instructions, and messages. The goal is to help users understand which number they are using without altering the destination number.

For example, a user may be viewing a Vietnamese interface while their recovery number was issued in the United States. Switching the UI language to Vietnamese does not allow the application to prepend `+84`, regroup digits like a Vietnamese number, or reinterpret the stored number.

In this article, three concerns must be separated: **number input**, **normalization for processing**, and **formatting for display**. Deciding which numbers are eligible for account recovery is a separate server-side security constraint.

## 2. Locale, numbering region, and calling code are not the same data

| Concept | Role | Example |
| --- | --- | --- |
| UI locale | Selects language and message phrasing | `vi-VN`, `en-US` |
| Region for parsing national numbers | Provides context when a number lacks an international calling code | `VN`, `US`, `GB` |
| International calling code | Leading component of an international number | `+84`, `+1`, `+44` |
| Country of residence or IP address | User's environmental context | User traveling abroad |
| Verified contact identifier | Selects the contact record permitted in the transaction | Server-managed internal ID |

Do not infer a phone number's region solely from language or IP address. A person may use a foreign number, travel abroad, or use an interface in a language different from where the number was issued. A single calling code can also be shared by multiple regions, such as `+1`.

Region names in a selector should be translated, while technical values stay stable. For instance, the label might be "United States (+1)" while the submitted value is `US`; never use translated label strings as business keys.

Number formatting must follow the relevant numbering plan rather than applying the digit grouping of the UI language being viewed. This distinction is also noted in the [libphonenumber FAQ](https://github.com/google/libphonenumber/blob/master/FAQ.md).

## 3. Separate canonical, displayed, and masked numbers

A useful model uses three representations:

| Form | Purpose | Example |
| --- | --- | --- |
| Canonical number for processing | Comparison and passing to messaging components per system contract | `+12025550123` |
| Full displayed number | Helps users read and verify when permitted to view | `+1 202-555-0123` or `(202) 555-0123` |
| Masked hint | Helps select a contact while limiting disclosure | `+1 ••• ••• 0123` |

The example uses `555-0123`, which falls within the `555-0100` to `555-0199` range reserved by NANPA for fictional, non-working numbers. This is illustrative data, not an OTP destination. See [NANPA — 555 Line Numbers](https://www.nanpa.com/numbering/555-line-numbers).

For E.164 international numbers in geographic numbering plans, the maximum length is 15 digits including the country code. The `+` sign in application strings is not counted as a digit. See [ITU-T E.164, 02/2026 edition](https://www.itu.int/rec/T-REC-E.164-202602-I).

Within the scope of standard recovery phone numbers in this article, a storage contract can use `+` followed by ASCII digits without spaces or grouping punctuation. This is a **string**, not a numeric quantity to add, subtract, or store in an integer column.

Display strings are derived data. Never use them as comparison keys, code delivery destinations, or inputs to overwrite the canonical number. Parentheses, spaces, and hyphens aid readability; they do not create a new contact.

## 4. Designing input fields without forcing one global pattern

If entering a number without an international calling code is permitted, provide an explicit region selector. If the user enters a number starting with `+`, the application must treat it as international and not prepend a calling code from the selector.

```html
<form method="post" action="/account-recovery/phone">
  <label for="phone-region">Phone number region</label>
  <select id="phone-region" name="phoneRegion">
    <option value="">Select region if entering a national number</option>
    <option value="VN">Vietnam (+84)</option>
    <option value="US">United States (+1)</option>
    <option value="GB">United Kingdom (+44)</option>
  </select>

  <label for="recovery-phone">Recovery phone number</label>
  <p id="recovery-phone-hint">
    Select the number's region or enter the full number with + and international calling code.
    You may paste numbers with spaces, parentheses, or hyphens.
  </p>
  <input
    id="recovery-phone"
    name="phoneInput"
    type="tel"
    inputmode="tel"
    autocomplete="tel"
    aria-describedby="recovery-phone-hint"
    maxlength="256"
    required
  >

  <button type="submit">Continue</button>
</form>
```

`type="tel"` supports phone number entry and can bring up an appropriate keyboard on mobile devices; it does not automatically validate international phone rules. See [MDN — input type tel](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/tel).

`autocomplete="tel"` hints autofill for a full phone number. If a design separates the calling code and national number fields, select autocomplete tokens matching each component; `tel-national` does not have the same meaning as `tel`. See [MDN — autocomplete](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete).

The `256` limit in the example is a length budget for formatted input strings, not the E.164 digit length. The server must still enforce its own input limits. Never set `maxlength="15"` on raw input and accidentally block valid `+` signs, spaces, or parentheses used for formatting.

The three region options in the HTML only illustrate structure. Real lists must reflect product-supported regions, be searchable, and include text names; a standalone flag icon is insufficient to explain calling codes or support scope.

## 5. Parsing requires context, not just stripping characters

Two input cases must be distinguished:

1. **With `+` and international calling code:** parse as an international number. The region selector must not silently replace the entered calling code.
2. **Without international calling code:** use the user-selected region. If necessary context is missing, prompt for it instead of guessing from locale.

Do not use a blanket rule like "strip all leading zeros then prepend the calling code". A leading zero can be significant in international numbers themselves, as in Italy. Also do not convert every `00` prefix to `+`, because international dialing prefixes depend on region. See the [libphonenumber FAQ on parsing](https://github.com/google/libphonenumber/blob/master/FAQ.md).

Likewise, do not simply strip all non-digit characters. Doing so removes the `+` sign, can create ambiguity between calling codes and national digits, and can concatenate extension digits onto the delivery destination.

Applications should define an input character policy before invoking the parser:

- Whitespace and grouping punctuation are accepted as formatting.
- If decimal digits from other scripts are supported, map each digit to its corresponding ASCII value under an explicit policy.
- Control characters, multiple numbers in one field, free-form prose, and extension markers must be handled separately or rejected with explanation.
- Never silently drop an unrecognized character to turn it into another number that happens to look valid.

For example, `٢٠٢٥٥٥٠١٢٣` is another way of writing the same digit sequence as `2025550123`; it still requires region context when no calling code is present. Supporting another script does not justify inferring region from digit script.

A parser may behave permissively with text to serve diverse applications. A recovery destination input field needs a narrower contract: the user is entering a single phone number, not a sentence containing a phone number.

## 6. Processing pipeline from input to authorized contact

A clear processing flow can be described as follows:

```text
Input string + selected region when needed
    ↓
Enforce length limit, apply character policy
    ↓
Parse using numbering metadata
    ↓
Validate structure and supported input type
    ↓
Produce canonical number used by the system
    ↓
Match verified contact within recovery context
    ↓
Apply recovery conditions and send rate limits
    ↓
Send to server-authorized contact
```

Questions at each layer must be kept distinct:

| Question | What can be concluded |
| --- | --- |
| Can the string be parsed? | The parser found structure given input and context |
| Does the number match metadata length or pattern? | It aligns to some degree with known numbering plans |
| Does the product support the SMS channel? | Policy and infrastructure allow attempting that channel |
| Does the number belong to an eligible recovery contact? | Requires checking server-side account and contact state |
| Does the actor meet recovery requirements? | Requires verification evidence and transaction risk decision |

A number evaluated as valid by a library does not prove it is currently assigned to a specific user or able to receive messages right now. The [libphonenumber FAQ](https://github.com/google/libphonenumber/blob/master/FAQ.md) explicitly notes this limitation.

Number classification, deliverability, and number control are distinct pieces of information. Never grant permission to change a password, replace MFA, or register a passkey merely because a number normalized successfully.

## 7. Java example: formatting only from an existing canonical number

The following snippet accepts a **canonical number already stored under the system contract** and generates display formatting. It illustrates the formatting layer; accepting arbitrary input and determining recovery permissions belong in earlier layers.

```java
import com.google.i18n.phonenumbers.NumberParseException;
import com.google.i18n.phonenumbers.PhoneNumberUtil;
import com.google.i18n.phonenumbers.PhoneNumberUtil.PhoneNumberFormat;
import com.google.i18n.phonenumbers.Phonenumber.PhoneNumber;

public final class RecoveryPhoneDisplay {
    public enum Style {
        INTERNATIONAL,
        NATIONAL
    }

    private static final PhoneNumberUtil PHONES =
            PhoneNumberUtil.getInstance();

    private RecoveryPhoneDisplay() {
    }

    public static String formatStoredNumber(String e164, Style style)
            throws NumberParseException {
        if (e164 == null || !e164.matches("\\+[1-9][0-9]{1,14}")) {
            throw new IllegalArgumentException("Expected canonical phone");
        }
        if (style == null) {
            throw new IllegalArgumentException("Display style is required");
        }

        PhoneNumber phone = PHONES.parse(e164, "ZZ");
        PhoneNumberFormat format = style == Style.NATIONAL
                ? PhoneNumberFormat.NATIONAL
                : PhoneNumberFormat.INTERNATIONAL;

        return PHONES.format(phone, format);
    }
}
```

The `NATIONAL`, `INTERNATIONAL`, and `E164` modes serve different representations in [libphonenumber's official examples](https://github.com/google/libphonenumber#quick-examples).

The regular expression in the code only guards the canonical string contract's shape. It does not replace numbering metadata or verify control over the number. `ZZ` denotes an unknown region context; the string already includes `+` and the calling code, so there is no need to infer a region from the UI language.

Choosing `NATIONAL` must be an explicit, context-aware presentation decision. If users might confuse regions, prefer showing the calling code or region name. Do not choose national formatting solely because the current locale shares or differs in region suffix with the stored number.

If formatting fails on a legacy record, do not silently modify the canonical number or mark the contact unverified. The system needs a fallback display consistent with viewing permissions and a separate data remediation path. Never log full numbers or exception messages containing raw input into public logs.

## 8. Formatting during and after input

As-you-type formatting can help users read digit groups, but it can also jump the cursor, delete the wrong characters, or break pasting. In recovery flows, input stability is often more important than making every keystroke immediately produce a pretty string.

The input can preserve what the user is editing and display a preview once sufficient context exists. If an as-you-type formatter is used, preserve cursor position, selection ranges, deletion, pasting, and IME composition.

Do not block keystrokes to allow only left-to-right entry. Users must be able to edit a digit in the middle of the string. Do not automatically trigger an OTP request the moment the parser detects what looks like a complete number.

When the user changes the region in the selector, if the input is a national number, its interpretation may change. The UI must show the result and require explicit confirmation before continuing. If the input is an international number with `+`, do not silently rewrite the calling code to match the selector.

When changing only the UI language, preserve the canonical number value and currently selected contact. The label "Số điện thoại" may change to "Phone number"; the code delivery destination must not change with it.

## 9. Masked numbers, accessibility, and right-to-left text

At the recovery channel selection step, users may only need a hint such as "Phone number ending in 0123". How many digits are revealed and whether the calling code is shown must follow that step's information disclosure policy.

Masking must be performed from structured data or the canonical number to build a separate display hint. Never use a rule like "keep the last four characters of the formatted string", because spaces, extensions, or grouping symbols can skew the result.

If two contacts share the same trailing digits, use a stable contact ID to distinguish them. Never treat a masked hint as a unique identifier or sufficient authorization to send codes.

Do not hide the full number only with CSS while leaving it inside `aria-label`, `data-*` attributes, tooltips, or HTML sent to someone without permission to view it. Accessibility labels must follow the exact same masking rules.

For interfaces using right-to-left writing direction, masked number hints can be isolated as left-to-right:

```html
<p dir="rtl">
  <span>رقم الهاتف:</span>
  <bdi dir="ltr">+1 ••• ••• 0123</bdi>
</p>
```

`bdi` ensures the enclosed content is processed separately from surrounding text under the bidirectional algorithm. See [MDN — bdi](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdi).

If screen readers need a clearer description than masked symbols, provide a translated sentence such as "Phone number ending in 0123". That description must not contain the full number. For a full number the user is permitted to copy, the copy action should use well-defined number data and avoid carrying invisible directional characters from the presentation layer.

## 10. Security constraints when using phone numbers for recovery

**Formatting must never change the recipient.** Once the server selects an eligible recovery contact, resending codes must stay bound to that contact and transaction. Never trust a client-side hidden field carrying a new number just because the UI displays similar masked numbers.

A safe design should enforce the following constraints:

- Compare using canonical numbers wherever matching is required, never display strings or trailing digits.
- Bind challenges to the recovery transaction and authorized contact; switching contacts must go through the corresponding policy branch.
- Normalize consistently before applying per-destination rate limits so differences in spaces or parentheses do not create separate buckets.
- Add rate limits by account, transaction, and appropriate abuse signals; a phone-number key alone does not cover every scenario.
- Prevent messages, API payloads, or masked hints from disclosing registered contacts at steps where the requester is not yet permitted to know them.
- Treat number changes, lost SIMs, or loss of number control as recovery scenarios requiring dedicated evaluation rather than merely tweaking a formatter.

Even when someone receives an OTP, recovery authorization must still follow system policy. A phone number can be reassigned to a new owner or change status over time; never treat it as an immutable identity identifier.

Extensions, short codes, and destinations outside standard SMS scope require separate contracts if the product wishes to support them. Never concatenate them into canonical numbers and assume messaging providers will interpret them the same way as the UI.

## 11. Common design mistakes

| Mistake | Consequence in recovery flow | Better design approach |
| --- | --- | --- |
| Using locale to prepend calling codes | Sends to a different number when user changes language | Use existing canonical number or explicitly chosen input region |
| Forcing every number to exactly 10 digits | Rejects users outside assumed domestic patterns | Parse using numbering plans and supported scope |
| Storing numbers as integers | Loses `+` sign and representation semantics | Store canonical strings per clear contract |
| Stripping all leading zeros blindly | Can alter number meaning | Let metadata-backed parser handle region context |
| Using masked string as delivery destination | Fails to uniquely identify contact | Server selects eligible contact record |
| Trusting client-normalized numbers | Client can swap destination | Server validates and binds to transaction |
| Truncating raw input at 15 characters | Drops digits due to grouping characters | Separate input length limits from canonical number limits |
| Showing "this number does not belong to the account" too early | Can aid account contact enumeration | Use messages aligned with step disclosure rules |

Syntax error messages can guide directly: "Select the number's region or enter an international calling code starting with +". Messages concerning account or contact existence must obey anti-enumeration policy; never merge both error categories into one disclosure rule across all steps.

When library metadata updates, that is a change in how data is interpreted or displayed, not proof that the user re-verified the number. Avoid automatically deleting contacts, changing recovery permissions, or bulk-altering stored numbers solely from a changed formatting outcome.

## 12. Applied scenario

A Vietnamese-speaking user has a US recovery phone number and just lost the device holding their MFA app. They open the Vietnamese interface, choose to receive a code on their registered number, and then switch the interface to English to follow support instructions.

In a sound design:

1. Method names and instructions change with language, while the contact ID and canonical number remain unchanged.
2. The UI displays a masked hint sufficient to recognize the contact within allowed disclosure limits.
3. International or national formatting changes only readability and does not regenerate the delivery destination from the new locale.
4. The resend button uses the server-bound transaction and contact rather than reading back from the masked string.
5. If the user no longer controls the number, they switch to another policy-allowed recovery method; the formatter does not let them swap numbers to get a code immediately.

When designing localized phone formatting, clearly define **the context used to interpret input, the canonical number used for processing, and the information permitted to be shown at each step**. Keeping these three parts consistent localizes the experience while safeguarding the account recovery destination.
