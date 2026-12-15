# Configuring Language, Theme, and Display Information

Language and UI are what users see when systems redirect them to Keycloak. A clear login page helps users recognize which service they are signing into, understand MFA or email verification steps, and handle errors properly. These choices must be managed alongside realm configuration, rather than tweaking one screen and assuming every other surface is synchronized.

This lesson explains how to organize locales, themes, and display names within a realm. It focuses on a shared identity experience across multiple applications, independent of client language or framework.

## 1. Distinguishing Technical Identifiers from Display Information

A realm may carry the technical name `workforce` while displaying `Employee Portal` to users. A client may have Client ID `expense-web` while its display name is `Expense Management`.

| Attribute | Example | Primary Impact |
|---|---|---|
| Realm name | `workforce` | Endpoint URLs, issuer, and realm identifier |
| Realm display name | `Employee Portal` | Content used by the theme for display |
| Client ID | `expense-web` | Client identifier in protocol and configuration |
| Client name | `Expense Management` | Friendly label on surfaces that display it |
| Locale | `vi` or `en` | Message language per support and locale selection |
| Theme | Deployed UI bundle | Pages, styles, assets, and messages of corresponding surfaces |

Changing the display name does not change the issuer. Conversely, changing the realm name can affect URLs and applications configured to trust the old issuer.

For example:

```text
Realm name:
workforce

Display name:
Employee Portal

Issuer:
https://identity.example.com/realms/workforce
```

Do not change a realm name to an accented string just to make a page title look nicer. Use the display field for display purposes and keep technical identifiers stable per governance plan.

## 2. Identifying Surfaces That Need Synchronization

A Keycloak experience spans multiple surfaces:

- Login pages and authentication flow steps.
- Registration or profile completion pages.
- Actions such as password change, MFA setup, and email verification.
- The user's Account Console.
- Emails sent by the realm.
- The Admin Console for administration, if customization is needed and supported by the version.

Not all surfaces use the same asset bundle or offer the same customization capabilities. Available theme types, theme names, and extension mechanisms must be verified against the deployed version.

A change to the Login Theme should not be assumed to change the Account Console or all emails. Likewise, switching the selected realm in the Admin Console does not mean all parts of the admin UI pull themes from that target realm; verify actual surfaces and contexts.

### 2.1. Explicitly Scoping a UI Change

For example, a request to "switch to Vietnamese" should be clarified into concrete outcomes:

```text
Login page is in Vietnamese
Key error messages are in Vietnamese
Required actions are translated
Verification emails have appropriate subjects and bodies
Account Console has the desired language if in scope
Business clients continue managing their own application UI language per design
```

Keycloak does not automatically translate a business application's UI simply because the realm changed its default language.

## 3. Preparing a Locale Policy

Before enabling internationalization, decide:

1. Which languages the organization supports.
2. Default language when no matching preference exists.
3. Whether users may choose their language.
4. Which surfaces already have adequate translations.
5. Who is responsible for updating translations during upgrades.

A lab plan might be:

| Item | Choice |
|---|---|
| Realm | `workforce-lab` |
| Supported languages | Vietnamese and English when themes have complete assets |
| Default language | Vietnamese if corresponding translations are ready |
| Login theme | Theme selected and verified in lab version |
| Email theme | Email bundle verified with matching terminology |
| Consistent terminology | Log in, log out, account, verification code, email verification |

Do not just add a language code to settings and expect content to translate itself. Configured locales must have corresponding message bundles or a proper translation extension mechanism.

If your Keycloak release or theme does not yet provide Vietnamese, deploy controlled translations before announcing it as a fully supported language.

## 4. Enabling Internationalization in a Realm

In the Admin Console:

1. Select the right application realm.
2. Open the realm's localization or internationalization settings.
3. Enable internationalization if needed.
4. Select the list of supported locales.
5. Select a default locale within the appropriate list.
6. Save configuration and open a fresh login to test.

Tab names may be `Localization`, `Internationalization`, or grouped with theme settings depending on version. What must be verified is the realm's supported locales list and default locale, not just a single checked toggle.

A subset of realm attributes can express intent like this:

```json
{
  "internationalizationEnabled": true,
  "supportedLocales": ["vi", "en"],
  "defaultLocale": "vi"
}
```

This is an illustrative configuration snippet, not a full payload to overwrite a realm. Use `vi` only when Vietnamese resources for required surfaces are provided and verified.

### 4.1. Locale Can Come from Multiple Sources

Keycloak may consider language selection sources such as:

- User selection in the UI.
- Supported locale parameter in the request.
- Language attribute or preference stored on the user.
- Cookie associated with locale selection.
- `ui_locales` in the OIDC request.
- Browser `Accept-Language` header.
- Realm default language.

Precedence order and fallback behavior must be confirmed against the version and locale selector mechanism in use. Do not conclude the default locale configuration is broken simply because an existing user still sees a previously selected language.

A valid test compares a fresh browser profile with a profile that previously chose a language, while inspecting the actual request sent by the client.

### 4.2. `vi` and Regional Variants Are Not Automatically Equivalent Everywhere

Language and region codes must match theme resource bundles consistently. For example, a setup providing only `vi` should not be assumed to contain every variant a client might send.

Test fallback when a browser sends an unsupported option. The desired outcome is a valid policy-compliant language, not an error page or missing message keys.

## 5. Clients Can Hint Language Preferences

An OIDC client can send `ui_locales` to express language preference. For example, the relevant parameter segment may be:

```text
ui_locales=vi en
```

This is only part of an authorization request; a real request still needs parameters and checks for the chosen flow, such as client, redirect URI, state, and PKCE where applicable.

`ui_locales` is a hint processed according to system capabilities and configuration. It does not allow a client to request a nonexistent translation or bypass the supported locales list.

Some deployments also use locale selection parameters like `kc_locale` on supported paths. Use it within Keycloak's intended context; do not append it to every callback URL assuming it has the same effect.

### 5.1. Application Language vs. Keycloak Language

An application may let users pick English while Keycloak defaults to Vietnamese. To minimize jarring switches, integration teams should align how the application hints locale and how user choices are persisted.

Locale is not authorization evidence. A request with `ui_locales=vi` does not prove the caller belongs to a particular tenant, country, or organization.

## 6. Choosing Themes by Surface Type

In the realm's theme settings, select available themes for needed surfaces. Common categories include login, account, email, and admin UI per version capabilities.

| Category | What to Check |
|---|---|
| Login | Login, errors, registration, MFA, required actions, and related redirects |
| Account | Account profile, account security, and provided user experience |
| Email | Subject, body, links, HTML and plain-text versions if provided |
| Admin | Supportability, scope of applicability, and upgrade compatibility |

A theme named in configuration is not guaranteed to exist on every node. When clustered, resources must be deployed uniformly so a request hitting a different node does not cause missing UI or missing translations.

### 6.1. Start from a Supported Theme

For initial setup, choose a built-in distribution theme and observe the full flow before adding customizations. This establishes a baseline if style, script, or message errors appear later.

If using a custom theme:

- Version it and assign an owner.
- Add or override only what is necessary.
- Test against the target Keycloak version.
- Distribute the exact same asset build to all nodes.
- Maintain a rollback path to a known-working theme when needed.

Do not copy a theme directory from an old version to a new version and treat the first page loading as proof of full compatibility.

## 7. Organizing Translation Messages

Keycloak themes can use message bundles to represent text per locale. File names, keys, and loading mechanisms must match the theme and version in use.

An example of Vietnamese content for common login UI keys:

```properties
doLogIn=Đăng nhập
usernameOrEmail=Tên đăng nhập hoặc email
doForgotPassword=Quên mật khẩu?
```

Keys must match actual templates or resources. Adding an unused key in the theme will not alter the UI.

### 7.1. Preserve Meaningful Placeholders

A message may contain placeholders to insert realm names, durations, or other values. Translations must preserve placeholders and formatting rules.

Conceptual example:

```text
Source template: An action must be completed within {0} minutes
Translation must keep {0} so the system inserts the actual duration
```

Do not replace a placeholder with a hardcoded number just because it had that value during the first test. If time policy changes, hardcoded text becomes misleading.

### 7.2. Terminology Must Be Consistent Across Steps

If the login page calls it "verification code", the email calls it "passcode", and the MFA page calls it "one-time code", users may not know if they mean the same thing.

Choose clear terms for each concept:

- Account password.
- One-time code from an authenticator device or app.
- Recovery codes if supported.
- Email verification link.
- Login session.

Do not collapse all credential types into one generic word just to shorten sentences. Clear wording reduces user errors and support tickets.

### 7.3. Do Not Make Error Messages Overly Verbose

Depending on flow policy, messages may intentionally avoid confirming whether an account exists. When translating or customizing, preserve the appropriate disclosure level.

Do not rewrite a generic error into "this email already exists and is locked" if the original flow does not permit disclosing that information to unauthenticated callers.

## 8. Setting Display Names and Brand Identity Content

A login page should help users recognize the authentication context. Elements may include:

- Organization or service name.
- Clear realm display name if appropriate.
- Logo authorized by the organization.
- A brief description of the login portal's purpose.
- Accurate support link.
- Legal or privacy notices required by the system.

Display names must accurately reflect the service. Do not use branding or promises that mislead users about which organization is requesting credentials.

### 8.1. Plain Text Display Name vs. HTML Display Name

Keycloak may provide both a plain text display name field and an HTML display field depending on theme capabilities. Prefer plain text when only setting a name.

If using HTML:

- Restrict editing to responsible personnel.
- Limit markup to verified needs.
- Never insert untrusted input into display HTML.
- Verify theme escaping behavior and related protection policies.

Do not weaken browser policies or allow arbitrary scripts just to place a logo or style a heading. Theme assets are a trusted part of pages collecting credentials.

### 8.2. Client Names and Consent Screens

If the system uses consent screens or application listing surfaces, client names need to be meaningful to users. `expense-web-prod-02` may be useful for operations, but is not always suitable as a user-facing service name.

Keep the technical Client ID stable and use the name field to present a readable application label. Verify which field the actual surface renders before concluding a change took effect.

## 9. Testing Emails as Part of the Interface

Verification, password update, or action emails are often part of the account flow. Email translations and branding should match the pages those links lead to.

Check:

- Language chosen for the recipient per the mechanism in use.
- Concise subject matching the action.
- Body accurately describing what the link does.
- Link hostname and HTTPS matching the environment.
- Expiration presented accurately per actual policy.
- HTML version readable in supported mail clients.
- Plain-text version meaningful if provided.

Email language may not depend solely on a current request header. When an action is triggered by an administrator or background process, check user locale, configuration, and corresponding fallbacks.

Do not test email translations just by reading message files. Sending a real lab email uncovers formatting, placeholder, or URL issues.

## 10. Accessibility and Multi-Device Rendering

A theme that looks good on a large monitor may be hard to use on a phone or when text is zoomed. Check at least:

- Keyboard navigation and focus indicators.
- Understandable labels for input fields.
- Error messages clearly associated with fields or actions.
- Contrast and readability at large font sizes.
- Layout when translated strings are longer than source strings.
- Small screens and layout directions for supported languages.
- Screen readers within product requirements.

Do not rely on color alone as an error indicator. Do not hide or drop critical functions like authentication method selection just to keep the layout compact.

Theme changes must also preserve the clarity of security actions. A "Continue" button and a "Cancel login" button should not look so similar that users easily misclick.

## 11. Locale and Theme Test Matrix

| Scenario | Expected Result to Confirm |
|---|---|
| Fresh browser profile, no matching language preference | Uses valid realm fallback |
| User selects Vietnamese in the UI | Subsequent steps use locale per designed mechanism |
| Existing user previously chose English | Precedence behaves properly, not mistaken for default bug |
| Client sends `ui_locales` with supported locale | Priority handled per version mechanism and config |
| Client sends unsupported locale | Valid fallback, no blank message keys |
| Wrong login or missing field | Properly translated message without excessive disclosure |
| MFA, password change, email verification | Translations present for all in-scope steps |
| User-initiated and admin-initiated emails | Language and links match context |
| Requests switching across nodes | Theme and messages remain consistent |
| Reload after a theme update | No unintended mix of old and new assets due to cache |
| Keycloak upgrade | Key surfaces and messages continue working |
| Mobile, keyboard, and zoomed text | Actions can be completed and text remains clear |

To test fallback, record the locale sent by the client, browser headers, and prior profile selections. Without controlling these inputs, two runs may use different data without the learner noticing.

## 12. Diagnosing Common Errors

### Changed Default Locale but UI Did Not Change

Check saved user preferences, cookies, client parameters, and other priority sources. Test with a fresh profile to separate default configuration from existing state.

### Only Part of the Page Is Translated

Check whether the locale has a complete bundle for the active theme, whether keys match, and whether fallback to another language occurs. Hardcoded labels in custom templates may bypass the message bundle mechanism.

### One Node Shows the Old UI

Check the actual asset artifact deployed on that node and cache policies. Do not manually patch individual nodes into divergent states; bring them back to the same managed artifact.

### Changed Login Theme but Account Console Did Not Change

Check theme types and corresponding surfaces. The two UIs may use different resource bundles or extension mechanisms.

### Email Language Differs from Login Page

Check the user's locale source and how the email was triggered, as well as whether the email theme contains resources for that locale.

### Display Name Changed but Issuer Did Not

This is expected behavior reflecting the separation between display name and realm name. Do not change the issuer just to match a UI label.

### Theme Breaks After Upgrade

Compare changes in the base theme, templates, assets, and message keys in the target version. Switch to a known-working theme to restore login availability per process, then fix and retest customizations.

## 13. Managing UI Changes as Part of Deployment

Themes and translations should be version-controlled, owned, and properly tested. A script or template change can directly impact pages handling credentials and account actions.

A sound workflow includes:

1. Identify affected surfaces and locales.
2. Update assets in a managed release.
3. Test in an appropriate staging realm or environment.
4. Verify primary flows and error states.
5. Distribute uniformly across nodes.
6. Verify caching and post-deployment behavior.
7. Keep a rollback plan to a working theme build.

Never disable development caches across production just to make a CSS tweak show up faster. Asset publishing and cache invalidation must match version and deployment procedures.

## 14. Completion Criteria

A configuration meets expectations when:

- Realm name, display name, and issuer are clearly distinguished.
- Supported locales and fallbacks align with available resources.
- Login, account, email, and admin surfaces are tested within customization scope.
- Key messages use consistent terminology, preserve placeholders, and avoid over-disclosure.
- Themes work across required devices and interaction modes.
- All nodes serve the exact same managed asset build.
- Verification evidence and rollback steps exist if a change causes issues.

Good language and UI help users accurately recognize the system requesting authentication and the actions they need to take. Combined with stable technical identifiers and clear deployment procedures, visual changes improve user experience while keeping realm and application trust boundaries intact.