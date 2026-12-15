# Right to left recovery layout: right-to-left account recovery layout

An account recovery flow may be used in Arabic, Hebrew, or another language whose primary writing direction is right-to-left. On the same screen, users may still encounter email addresses, verification codes, phone numbers, or device names written left-to-right.

**Right to left recovery layout** is the practice of organizing the recovery interface according to the appropriate reading direction while handling mixed-direction text segments accurately. It is not the act of flipping the entire screen like a mirror image.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, layouts must help users choose the right method, read instructions accurately, and enter valid evidence when a password, MFA, passkey, or device is lost. Changing presentation must not alter token permissions, recovery lifetimes, or verification requirements.

## 1. Distinguish writing direction, alignment, and data order

Three concepts are frequently confused:

| Concept | Example | What it determines |
| --- | --- | --- |
| Base direction | `dir="rtl"` | How the browser handles directionality of content within that scope |
| Text alignment | `text-align: start` | Content aligns to the start edge of the line in context |
| Logical order | Code string `012345` and DOM element order | Data values, reading sequence, and interaction order |

Right-aligning an Arabic form is not enough to set writing direction. Conversely, setting `dir="rtl"` does not mean reversing a code value into `543210`.

Strings in memory and visual rendering order are two different things. Browsers process bidirectional text based on base direction and character properties. Applications should never call string-reversal functions to "support RTL".

A proper recovery UI must preserve:

- Technical values of codes, tokens, and transaction identifiers.
- The sequence of verification steps required by the server.
- The meaning of continue, back, and try-another-method actions.
- Keyboard and assistive-technology navigation order.

## 2. Set direction at the proper scope

### 2.1. Declare language and direction separately

Example of an Arabic page:

```html
<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>استعادة الحساب</title>
</head>
<body>
  <main>
    <h1>استعادة الحساب</h1>
  </main>
</body>
</html>
```

The title in the example means "Account recovery". `lang="ar"` describes language; `dir="rtl"` sets base direction. Neither attribute replaces the other.

[W3C structural RTL guidance](https://www.w3.org/International/questions/qa-html-dir.en) explains setting `dir` at the document level and overriding it where needed. Prefer expressing direction in HTML so semantics do not depend solely on CSS.

For applications selecting locales from a controlled catalog, language and direction can be stored alongside display configuration:

```json
{
  "vi": { "language": "vi", "direction": "ltr" },
  "en": { "language": "en", "direction": "ltr" },
  "ar": { "language": "ar", "direction": "rtl" },
  "he": { "language": "he", "direction": "rtl" }
}
```

This table illustrates a specific set of languages. For products with multiple scripts or variants, direction must follow the configured locale and actually supported script rather than guessing from the first characters of the locale name.

Never take an arbitrary `direction` value from a request and interpolate it unchecked into CSS or attributes.

### 2.2. Do not use automatic direction for the entire flow

`dir="auto"` is useful for a text region whose direction is unknown ahead of time, such as a user-assigned device name. It is not a substitute for the known direction of an entire screen.

If page direction shifts just because a username starts with Latin letters, the layout becomes inconsistent. Set page direction from the UI language; isolate dynamic data in dedicated regions.

## 3. Isolate text with different directions

### 3.1. Addresses, device names, and punctuation

Inside an RTL sentence, parentheses, colons, or digits adjacent to LTR content can appear in confusing positions if segments are not isolated.

For data of unknown direction, use `bdi` or an appropriate wrapper:

```html
<p lang="ar" dir="rtl">
  الجهاز:
  <bdi id="device-name" dir="auto"></bdi>
</p>
```

The label means "Device". The application can populate the device name as plain text:

```javascript
const deviceNameNode = document.querySelector("#device-name");
deviceNameNode.textContent = displayDeviceName;
```

`displayDeviceName` is data permitted for display at the current step. Using `textContent` avoids interpreting the name as HTML; using `bdi` handles directional interaction with the surrounding sentence. The two mechanisms solve two separate problems.

[W3C inline bidi guidance](https://www.w3.org/International/articles/inline-bidi-markup/index.en) explains wrapping opposite-direction segments tightly and using `bdi` or `dir="auto"` when data direction is unknown.

For a Latin address in an illustrative example, LTR can be declared explicitly:

```html
<p lang="ar" dir="rtl">
  البريد الإلكتروني:
  <bdi dir="ltr">m***@example.com</bdi>
</p>
```

Do not assume all international email addresses contain only Latin characters. Accepting, verifying, and presenting addresses must match the address scope supported by the product.

Address masking is also a separate security decision. Do not expose masked addresses or device names merely because an RTL UI needs an example. Display account information only when the current step is permitted to disclose it.

### 3.2. Do not use bidi override to fix normal layout

Do not apply `unicode-bidi: bidi-override` or `bdo` across an entire form to force character ordering. That can cause codes and technical information to render differently from how users need to read them.

In HTML, prefer markup for directional scopes. [W3C distinguishes markup and bidi control characters](https://www.w3.org/International/questions/qa-bidi-controls.en), recommending markup wherever markup can express the intent.

Never inject invisible directional control characters into token values solely for visual layout. If a plain-text format requires directional hints, keep that presentation separate from the secret value used for matching.

## 4. Use logical CSS axes

CSS based on physical coordinates often leads to separate RTL overrides:

```css
/* Depends on a physical side of the screen. */
.field-message {
  margin-left: 0.75rem;
  border-left: 0.25rem solid #9f1239;
}
```

It can be expressed relative to flow start and end:

```css
.field-message {
  margin-inline-start: 0.75rem;
  border-inline-start: 0.25rem solid #9f1239;
  padding-inline-start: 0.75rem;
  text-align: start;
}
```

In standard horizontal writing modes, inline-start is on the left for LTR and on the right for RTL. [W3C CSS Logical Properties and Values](https://www.w3.org/TR/css-logical-1/) defines flow-relative values and properties instead of always binding to left or right.

Useful properties for recovery forms include:

| Need | Flow-relative property |
| --- | --- |
| Line start or end margin | `margin-inline-start`, `margin-inline-end` |
| Padding on both inline sides | `padding-inline` |
| Accent border at region start | `border-inline-start` |
| Text alignment by reading direction | `text-align: start` |
| Sizing along the inline axis | `inline-size`, `max-inline-size` |
| Positioning at region end | `inset-inline-end` |

Do not replace every occurrence of "left" or "right" mechanically. Some components have genuine physical semantics. The key is determining whether a position expresses "start/end in reading flow" or literally "left/right of a physical object".

Avoid `transform: scaleX(-1)` on an entire page. That transform flips text, QR codes, brand marks, and symbols that must be recognized accurately.

## 5. Code entry forms in RTL interfaces

The following example illustrates an authorized verification code entry step. The UI uses Arabic, while the six-digit ASCII code field is presented LTR.

```html
<main lang="ar" dir="rtl" class="recovery-card">
  <h1>استعادة الحساب</h1>

  <p id="step-description">
    أدخل رمز التحقق للمتابعة.
  </p>

  <form method="post" action="/recovery/verify">
    <input
      type="hidden"
      name="csrf"
      value="{{ csrfToken }}"
    >

    <div class="field">
      <label for="recovery-code">رمز التحقق</label>
      <p id="code-help">
        أدخل الرمز المكوّن من ستة أرقام.
      </p>

      <input
        id="recovery-code"
        name="code"
        type="text"
        dir="ltr"
        inputmode="numeric"
        autocomplete="one-time-code"
        pattern="[0-9]{6}"
        maxlength="6"
        required
        aria-describedby="code-help code-error"
      >

      <p id="code-error" class="field-message" hidden></p>
    </div>

    <div class="actions">
      <button type="submit">تحقق من الرمز</button>
      <a href="/recovery/methods">استخدام طريقة أخرى</a>
    </div>
  </form>

  <p id="recovery-status" role="status" aria-atomic="true"></p>
</main>
```

The labels respectively convey: account recovery, enter verification code to continue, verification code, instructions to enter six digits, verify code, and use another method.

The HTML snippet is an illustrative skeleton. `{{ csrfToken }}` must be substituted and context-escaped by the real system; the example does not implement CSRF, code issuance, attempt limits, or server-side verification.

```css
.recovery-card {
  box-sizing: border-box;
  inline-size: 100%;
  max-inline-size: 34rem;
  margin-inline: auto;
  padding: 1.5rem;
  text-align: start;
}

.field {
  display: grid;
  gap: 0.5rem;
  margin-block: 1.25rem;
}

.field input {
  box-sizing: border-box;
  min-inline-size: 0;
  inline-size: 100%;
  padding-block: 0.75rem;
  padding-inline: 1rem;
  font: inherit;
}

.field input[dir="ltr"] {
  text-align: start;
}

.field-message {
  margin: 0;
  border-inline-start: 0.25rem solid #9f1239;
  padding-inline-start: 0.75rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem 1rem;
}

.actions button,
.actions a {
  min-block-size: 2.75rem;
  display: inline-flex;
  align-items: center;
  padding-block: 0.5rem;
  padding-inline: 0.875rem;
}

:focus-visible {
  outline: 0.2rem solid #1d4ed8;
  outline-offset: 0.2rem;
}
```

DOM order remains code field, verify button, and try-another-method link. Do not use `row-reverse` or the `order` property merely to flip elements that the container's direction already arranges appropriately.

Using a single code field also avoids coordinating six separate boxes across two reading directions. If a product chooses multi-box entry, pasting full codes, autofill, focus order, and caret placement must be solved as a dedicated interactive component.

### Numeric codes are not arithmetic numbers

`type="text"` preserves leading zeros. `inputmode="numeric"` only hints the keyboard; it does not prove valid input and does not force every device to send the exact character set.

The example uses `[0-9]{6}`, so it accepts only six ASCII digits on the UI side. If a product supports Arabic-Indic or Persian digits, a clear conversion policy consistent with the server is required. Never apply that rule automatically to alphanumeric backup codes or random tokens.

UI attributes do not replace checking code purpose, expiration, attempt counts, or single-use state.

## 6. Interaction sequence, navigation, and icons

### 6.1. Preserve meaningful sequence

A flow might consist of "Identify account → Verify → Recover access". When displayed RTL, the visual progression may run right-to-left, while the step order in data stays unchanged.

An ordered list can be used with the current step marked via `aria-current="step"`. Do not reverse the array of steps while also letting the RTL container reverse the layout a second time.

[W3C WAI on Meaningful Sequence](https://www.w3.org/WAI/WCAG22/Understanding/meaningful-sequence) explains maintaining a programmatically determinable sequence when order affects meaning. For recovery forms, this ensures instructions, inputs, and actions are understood consistently.

Avoid positive `tabindex` values to patch focus order to differ from layout. Order the DOM in the meaningful interaction sequence, then style layout to fit reading direction.

### 6.2. Flip only icons with directional meaning

An arrow indicating "back" may need a different orientation when the UI switches to RTL. Follow the product's navigation conventions and provide clear action labels.

Do not automatically flip:

- Lock, shield, or checkmark icons.
- Logos, avatars, and device illustrations.
- QR codes used for setup or authentication.
- Graphics containing text or identifying details.
- Symbols depicting a physical object with fixed orientation.

Never leave an arrow as the sole explanation of an action. Buttons need labels such as "Back to sign in" or "Use another method" in the UI language.

If an icon is purely decorative, set `aria-hidden="true"` and keep button text as the accessible name source. The accessible name should not read "left arrow" when the real meaning is returning to the previous step.

### 6.3. Narrow screens and virtual keyboards

Translated sentences can be longer than the original. Button rows must allow wrapping; input areas must not be squeezed just because a long link sits beside them.

When a virtual keyboard opens, users must still be able to read error messages and find the continue button. Avoid fixed action bars that obscure the code input or essential instructions.

If a passkey prompt or authenticator app opens from the flow, do not assume the OS UI uses the same language or direction as the page. On-page instructions should state the required action and options when the device is unavailable, rather than relying entirely on where a button sits in an external dialog.

## 7. Error messages and switching languages mid-flow

Error messages belonging to the code field should keep the RTL UI language, while the code value retains its own direction.

When a code is rejected:

1. Display a text message near the field.
2. Associate the message with the field via accessible description.
3. Set invalid state only after an error has been determined.
4. Preserve the character order entered by the user according to data policy.
5. Offer retry or new-code options per server policy.

Do not use right-aligned CSS to turn an untranslated English error into a complete RTL experience. Writing direction and linguistic content must be handled together.

For updates that do not require moving focus, a status region can be used. If actively moving focus to an error summary, avoid simultaneously re-announcing the entire summary across multiple live regions.

When the user switches languages during recovery, the application should keep the current transaction identifier and update direction, labels, and instructions together. Never automatically:

- Issue a new token merely for changing display direction.
- Reset expiration timers or attempt counters.
- Mark a step as verified.
- Redirect code delivery to another address.
- Lower MFA requirements or evidence options.

If the UI must re-render, have a policy to preserve or restore focus sensibly. Never put code or token values into a language-switching URL just to restore display state.

## 8. Security boundaries of bidirectional data

### 8.1. Directional isolation does not verify identity

A device name rendered cleanly with `bdi` can still be a name chosen by someone else. A string that looks like a familiar email does not itself prove the address belongs to the user.

Distinguish:

| Processing layer | Responsibility |
| --- | --- |
| Layout and bidi | Keep content readable in bidirectional contexts |
| Output escaping | Prevent data from being interpreted as unintended markup |
| Input validation | Enforce validity rules for each field type |
| Recovery policy | Decide evidence, permissions, and disclosable information |

Never rely on visual appearance to decide two tokens are equal. Never use a method's display name to identify the method; use a server-controlled technical identifier.

### 8.2. Control characters and secret data

Directional control characters may be invisible unlike ordinary letters. For code fields with a defined alphabet, the server must validate against that alphabet. A non-conforming character must not be accepted merely because the UI did not render it visibly.

Do not apply a "strip all special Unicode characters" rule to all data. Usernames, device names, and natural text have different requirements from tokens. Policies must be per-field and avoid collapsing two distinct identifiers into one value unintentionally.

If error guidance needs to mention an invalid character, never echo the entire secret code into the message. Also never log raw codes or token-bearing URLs to diagnose RTL bugs.

### 8.3. Server-controlled navigation targets

"Continue", "Back", and "Use another method" paths must be determined from transaction state and trusted configuration. Never allow a translation string or method name to supply an arbitrary destination.

Changing layout does not alter allowed origins, recovery session privileges, or single-use state. A late response from an earlier step must also not pull the user back to an expired screen just because the system switched languages.

## 9. A concrete progression

A user selects the Arabic interface to recover their account after losing their phone:

1. The page sets `lang="ar"` and `dir="rtl"`; labels and instructions start from the side matching the reading direction.
2. Once the system permits a recovery method, the screen shows the code-entry step. The code uses ASCII digits, so the input field uses LTR direction, preserving leading zeros.
3. Device names or contact hints permitted for display are placed inside directional isolation wrappers. They do not flip the direction of the whole line or page.
4. The code is rejected. The user receives a message in the UI language, returns to the field, and continues within server-allowed attempts.
5. The user chooses another method. The UI uses clear ordering and labels; the server still decides which methods are eligible.
6. If switched to Vietnamese, the layout shifts back to LTR while the transaction, deadline, and verification level remain unchanged.

In this progression, RTL changes presentation and how the user orients on screen. Secret values and recovery rules keep one unified meaning across every language.
