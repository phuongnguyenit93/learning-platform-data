# Localized messages and locale selection

A login screen may already have labels translated into Vietnamese while error messages still appear in English. Another user selects Vietnamese in the application, gets redirected to Keycloak, and sees English again. These two symptoms must be diagnosed along two distinct paths: **which message is loaded** and **which locale is selected**.

Good localization helps users understand security actions accurately: signing in, verifying an email, entering an authentication code, resetting a password, or consenting to access. After this lesson, you will be able to organize message bundles, determine which source controls language selection, and build a verification plan for a multilingual Keycloak experience.

## 1. Separate UI language from user data and security policies

In this lesson, `locale` refers to the language context used to present the UI. Simple examples are `vi` and `en`. Deployments may also need to distinguish regional or script variants; in those cases, language codes must be aligned across applications, realm configuration, and themes.

Keep these three concerns managed separately:

| Scope | Examples | Appropriate handling |
|---|---|---|
| UI text | “Mật khẩu” label, “Đăng nhập” button | Message bundles and localization configuration |
| User data | Full name, email address, organization name | Preserve accurate data, encoding, and input validation rules |
| Security rules | MFA enforcement, access permissions, session lifetimes | Authentication flows, policies, and authorization checks |

Changing the language must never change authorization conditions. Users with a Vietnamese interface and users with an English interface must be subject to the same MFA policy if they belong to the same scope. A locale also does not prove a user's nationality, geographic location, or organization.

For example, an application may display “Tiếp tục” instead of “Continue” based on UI preference. The API still verifies identity and permissions from the token and business data. Never use language selection as a condition for granting access to a tenant's data.

## 2. Understand the four layers that produce the final output

When a page displays the wrong language, identify the layer where the mismatch occurs before editing translations.

| Layer | Question to answer | Example mismatch |
|---|---|---|
| Supported capability | Do the realm and active themes support the desired locale? | Translations exist, but the realm has not enabled language selection |
| Locale selection | Which locale is the current request resolving to? | The user profile prioritizes English |
| Message lookup | For that locale, where does the key get its value? | A realm override still holds old text |
| Presentation | In which component and context is the value rendered? | The template hardcodes English or the font lacks Vietnamese diacritics |

These layers form a diagnostic path:

```text
Sign-in request + user/browser state
                 |
                 v
           Selected locale
                 |
                 v
     Screen's theme and message key
                 |
                 v
       Effective message value
                 |
                 v
            Rendered text
```

This diagram is an analytical model, not a description of version-specific internals. It helps avoid editing a translation file when the real issue is locale selection, or clearing cookies when the real issue is an untranslated key.

## 3. Prepare realm configuration and supported scope

In the Admin Console, open the target realm, go to **Realm settings → Localization**, enable **Internationalization**, and select the supported languages and an appropriate default locale. This setting is per realm; another realm on the same server may have a different language set. Control names and locations may vary slightly across versions. [Keycloak guide on enabling internationalization](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_internationalization).

Before configuring, the deployment team should align on a target matrix like the following:

| Item | Illustrative target |
|---|---|
| Primary users | Vietnamese users and an English-speaking support team |
| Published locales | `vi`, `en` |
| Default locale | `vi` |
| Acceptable fallback language | English for some untranslated messages, with a tracking list |
| Touchpoints requiring consistency | Login, account actions, recovery emails |
| Translation ownership | Product team approves copy; IAM team manages releases |

“Supports Vietnamese” must be translated into a verifiable scope. If only the password entry screen is translated, the forgot-password journey and MFA instructions may still cause difficulties for users.

Also verify which theme is actually selected for each interface type. If a client has a custom login theme configured in your environment, inspect that case as well. Checking only the realm's default theme is insufficient to explain every screen if different entry paths use different themes.

## 4. Organize message bundles with only the needed overrides

Keycloak uses `messages_<LOCALE>.properties` files per theme type; child themes inherit messages from their parent theme. Therefore, you can override only the keys you need to change rather than copying entire bundles. Every added language must be declared in the `locales` property; official guidance requires reviewing `login`, `account`, and `email` types consistently. [Theme localization structure](https://www.keycloak.org/ui-customization/localization).

The example below illustrates file placement for a custom theme named `portal`. This is a reference structure, not a complete theme package:

```text
themes/
└── portal/
    ├── login/
    │   ├── theme.properties
    │   └── messages/
    │       ├── messages_en.properties
    │       └── messages_vi.properties
    ├── account/
    │   ├── theme.properties
    │   └── messages/
    │       └── messages_vi.properties
    └── email/
        ├── theme.properties
        └── messages/
            └── messages_vi.properties
```

In the corresponding `theme.properties`, configure the language list while preserving parent properties and resources appropriate for the theme type being deployed:

```properties
locales=en,vi
```

Do not replace an entire existing `theme.properties` with a single example line. Login themes, account pages, and emails have different resource needs; selecting the parent theme must match the specific server version and interface type.

Example partial content of `login/messages/messages_vi.properties`:

```properties
usernameOrEmail=Tên đăng nhập hoặc email
password=Mật khẩu
```

The two keys above are example labels in a login theme; they do not create a new screen on their own. To translate another message, identify the exact key used by the actual screen on the deployed version. Putting a guessed key name into the bundle will not make templates discover it.

The display name of a language in the selector can also be defined using keys matching the pattern `locale_vi`, for example:

```properties
locale_vi=Tiếng Việt
```

Per Keycloak documentation, selector labels are added to the English bundle of the relevant themes. Missing keys can result in English fallback text. [Guide on adding languages and selector labels](https://www.keycloak.org/ui-customization/localization).

Using intentionally minimal translations reduces upgrade burden. For example, if the team only wants to change how “username” is phrased, keep only the relevant overrides. Copying hundreds of lines from an older version can retain outdated messages even when the parent theme has improved.

## 5. Preserve UTF-8 encoding and message contracts

Theme properties files now use UTF-8 as the default encoding. Some older guides used a `# encoding: UTF-8` comment line; that comment mechanism has been removed, so you must save the file in the proper encoding rather than relying on the comment. [Keycloak upgrade note on encoding](https://www.keycloak.org/docs/latest/upgrading/index.html#_language_files_for_themes_default_to_utf_8_encoding).

For Vietnamese, verify strings with heavy diacritics such as “Xác nhận địa chỉ thư điện tử” as well as characters appearing in proper names. A file opening cleanly in a writer's editor does not prove the final packaged artifact retains the encoding. Verify rendered text after deployment through the actual theme distribution pipeline.

Messages also carry a parameter contract. For instance, `{0}` or `{1}` are placeholders populated by the caller; they are not arbitrary text that can be removed during translation. [Message bundle parameters](https://www.keycloak.org/docs/26.0.8/server_development/index.html#_themes).

Suppose an organization's custom template is designed to invoke the `portal.recoveryHint` key, passing the support address as `{0}`. The custom bundle might contain:

```properties
# Key used by the organization's custom template
portal.recoveryHint=If you need help, contact {0}.
```

This key is an organizational example, not a built-in Keycloak key. Translations must preserve `{0}` so the caller can populate the data. If a translation drops the parameter or changes it to `{email}`, the text may lose information or display the literal placeholder.

A translation workflow should give writers sufficient context:

| Detail | Example |
|---|---|
| Key | `portal.recoveryHint` |
| Where it appears | Support section after the recovery step |
| Parameter meaning | `{0}` is the system-provided support address |
| Content type | Plain text |
| Requirements to preserve | Placeholder, actionable message, no added HTML |

Do not insert HTML tags into every message for bold text or line breaks. A single key may be used across multiple rendering contexts. Introducing markup into translations must be designed into the rendering component with proper context-aware output handling. Dynamic data like display names also does not become trusted HTML simply by being interpolated into a translated string.

## 6. Understand Keycloak's locale selection precedence

Under the default logic described in Keycloak documentation, the system picks the first available source in the order below. Supported locales must still be configured appropriately.

| Priority | Source |
|---:|---|
| 1 | Direct user selection in the locale selector |
| 2 | Preferred locale in the user profile once the user is known |
| 3 | Hint from the client, such as `ui_locales` |
| 4 | Locale remembered via browser cookie |
| 5 | `Accept-Language` header |
| 6 | Realm default locale |
| 7 | English fallback |

Upon authentication, Keycloak updates the locale cookie; an active selection on the login page can also be saved to the user's profile at this time. [Keycloak locale selection rules](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_user_locale_selection).

Several operational scenarios can be deduced from this order:

**Scenario A: the application requests Vietnamese, but the user's profile is set to English.** Once Keycloak identifies the user and sees a valid profile locale, the profile source takes precedence over the client hint. This behavior alone is not enough to conclude the application sent the wrong parameter. Observe the user state at the step being displayed.

**Scenario B: a new user on a browser previously used by someone else.** Before the current identity is known, leftover cookies may affect the language. When testing “first-time access,” separate a clean browser context from merely having signed out. Signing out of a session and clearing all browser preferences are two operations with different purposes.

**Scenario C: setting the default locale to Vietnamese, yet a test machine still shows English.** The default locale sits near the bottom of the precedence list. Signals above it can still dictate the UI. Changing the realm default is not a way to force all existing requests into one language.

**Scenario D: different languages appear before and after user identification.** Record when Keycloak learns the user's identity, the client hint, and the profile locale. A higher-priority source becoming available can explain the switch. Reproduce the exact flow rather than opening the login page directly in a new tab.

If an environment uses a custom locale selector provider, the default table is insufficient to describe the system. Operations must document the customized rules and verify them against the actual configuration; this lesson does not require developing a provider.

## 7. Pass language hints from the application using `ui_locales`

In OpenID Connect, `ui_locales` is an optional authorization request parameter: a space-separated list of BCP 47 language tags in order of preference. For example, `vi en` expresses a preference for Vietnamese followed by English. This is a UI preference; the identity provider should not return an error simply because the requested locales are unsupported. [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

If the application's OIDC library supports a locale option, use that option to construct the request. When inspecting URLs, the encoded value may look like:

```text
ui_locales=vi%20en
```

This is an illustrative parameter only, not a complete authorization request. Components protecting the login flow must still be properly handled by the OIDC library and configuration.

You can establish the following integration contract for a service portal:

1. The application maps its own UI language selection to the realm's supported locales.
2. Initiating login sends an appropriate preference list.
3. The application accepts that Keycloak also applies user choices and other precedence sources.
4. After login, the application uses its own localization mechanism to render business pages.

A hint on the authorization request does not automatically synchronize the application's entire translation store. Nor does it guarantee the user's profile has been updated. If a product wants a consistent language preference across multiple applications, you must explicitly design where that preference is stored and how it updates, while still handling unauthenticated users.

Do not confuse `ui_locales` with the language of claims or with access rights. Translating the “Organization” label does not alter the organization value in the token. Language hints also do not automatically propagate to every external identity provider, especially when partner protocols and capabilities differ.

## 8. Use realm overrides intentionally

Realm overrides replace key values per language at the realm scope, even when a theme already provides translations. Keycloak provides an **Effective message bundles** screen to look up values by theme, language, and theme type. Documentation advises careful consideration before using realm overrides as the primary localization method. [Realm overrides and effective message bundles](https://www.keycloak.org/ui-customization/localization).

Choose where to place copy based on the scope of change:

| Organizational need | Design approach |
|---|---|
| Product translation set released with the theme | Manage in the theme with version history |
| One realm has specific terminology needing broad application | Consider a realm override with a documented owner |
| A new custom screen has dedicated copy | Define keys and wording in the theme, then add translations |
| A message displays an unexpected value | Check the effective value before editing multiple places |

For example, a new theme updated email labels, but the realm still holds an override from an older deployment. Redeploying the same theme multiple times will not remove that override. Helpful diagnostic evidence is the tuple **active theme – selected locale – inspected key**, along with the effective value and corresponding override entry.

In operations, treat overrides as change-managed configuration. Document the reason, responsible owner, and how to revert. If realms are managed through an automated pipeline, ensure emergency Console edits are not silently overwritten during the next configuration sync.

Never put URLs containing tokens, test account details, or sensitive data into general copy. Localized messages may appear to more users than anticipated.

## 9. Preserve security meaning when translating

Translations directly affect user decisions. A button that misdescribes an action can lead users to approve the wrong operation or misunderstand a verification step.

Examples requiring contextual review:

| Copy or component | What to verify |
|---|---|
| “Remember me” | Accurately reflects the session behavior of the active option |
| OTP entry instructions | Clarifies where to get the code, avoiding confusion with recovery codes |
| Recovery email | Distinguishes between request received and password changed |
| Consent prompt | Clearly states the application and types of information requested |
| Remove authentication method button | States the exact consequence; avoid vague labels like “Done” |

Do not make error messages more detailed than intended by policy just to sound helpful. For example, if a flow intentionally returns a generic response during password recovery, the translation must not assert whether an account exists or not. Likewise, do not translate a failure error into phrasing that sounds as if the operation succeeded.

For dynamic information, distinguish between what users must read and what they may copy. Email addresses, codes, and domain names must remain exact. Do not “localize” hostnames, alter characters in URLs, or insert spaces into machine-readable data.

A short glossary keeps screens consistent: “sign in,” “sign out,” “verify,” “authentication code,” “recovery code,” “security key.” However, do not force every key to use the same word if the context differs. Reviewers should inspect the full screen and preceding step, not just a two-column translation spreadsheet.

## 10. Verify by state and journey

A verification plan must cover both locale selection and loading the right messages. Taking a screenshot of the login page on one familiar account misses most state variations.

The table below is a suggested test plan for a realm supporting `vi` and `en`; expected outcomes must be checked against the specific configuration and flow:

| Test case | Setup | Evidence to observe |
|---|---|---|
| Clean access | No known profile, cookie, or client hint | Effect of `Accept-Language` and default locale |
| Application hint | Send `ui_locales=vi en` | Actual locale on the rendered screen |
| Profile preference | Test user has saved a locale different from client hint | Outcome once identity is recognized |
| Active selection | Switch via selector on login page and complete flow | Subsequent UI and behavior on next visit |
| Shared browser | Leftover locale from a previous test user | Behavior before and after identifying the new user |
| Unsupported locale | Send a locale outside the published set | Fallback behavior and ability to continue sign-in |
| Missing key | Test theme intentionally omits a known key | Fallback copy, not just page locale |
| Active realm override | Set a controlled test key | Effective value and text on the exact screen |
| Account page load | Use Account Console within supported scope | Consistency across account management steps |
| Recovery and verification | Use a test mailbox, no real data | Email copy, links, and return step to Keycloak |

Beyond the happy path, test states that trigger distinct messages: invalid credentials, expired sessions, unusable links, required actions, MFA guidance, and consent screens if enabled.

UI testing also requires realistic rendering conditions:

- Longer Vietnamese text still fits inside buttons, labels, and alert boxes.
- Vietnamese diacritics do not break in externally loaded fonts or emails.
- When zoomed in or on narrow screens, users can still see critical actions.
- The language selector is keyboard-operable and language names are recognizable.
- Page language attributes match so screen readers pronounce text correctly.

If adding a right-to-left language, create a dedicated layout test track. Passing with Vietnamese does not prove the theme handles all text directions.

## 11. Diagnose issues using evidence

A support ticket should record the environment and version, realm, client or login entry path, theme type, expected locale, observed locale, and point in the flow. For session data, record only what is necessary; avoid pasting authorization codes, session cookies, or tokens into bug reports.

| Symptom | Where to check first |
|---|---|
| No Vietnamese option available | Internationalization, published locales, actually selected theme |
| Entire page uses an unexpected language | Locale selection sources and user identification state |
| Only a few labels are in English | Missing keys, keys changed across versions, fallback values |
| File edited but text unchanged | Deployed theme version, realm overrides, relevant caches |
| Only emails have the wrong language | Email theme, bundle, and context of the email-sending action |
| External IdP text remains different | Scope of control and localization support of that IdP |
| Garbled characters or broken diacritics | Encoding from source to release package and actual fonts |
| Only browser-native prompts differ in language | Browser-generated components and browser language settings |

In particular, do not confuse “all nodes received the same theme package” with “all cache layers share the same state.” During investigation, check the actual deployed release on serving nodes, Keycloak's cache state, and static resources in the browser or distribution layer. Cache invalidation or refresh procedures must follow environment documentation and processes rather than turning development flags into production defaults.

If only one screen fails, reproduce it via the exact path that produced that screen. Opening a similar URL directly may create a different authentication state, leading to wrong conclusions about locale selection.

## 12. Release and change management for translations

A localization release should list supported locales, covered touchpoints, the compatible Keycloak version, and known translation gaps. Versioning themes helps operators know which copy set is running when user feedback arrives.

An adoption workflow can include:

1. Review changes by key, parameter meaning, and impact on security actions.
2. Package the theme using the same pipeline used for deployment environments.
3. Test in staging against the locale states in the table above.
4. Record any accompanying realm overrides or intentional override removals.
5. Deploy consistently, monitor feedback, and keep the previous release for rollback.

When upgrading Keycloak, compare custom keys against the actual UI of the target version. A translation still sitting in a file does not mean the new screen still uses it. Conversely, new authentication steps may introduce new messages requiring translation even if the password screen stayed the same.

Not every punctuation fix needs to be a massive project, but maintain the ability to answer three questions: who changed the content, where does it apply, and which version can we roll back to. This is especially helpful for recovery emails, authentication method instructions, and consent pages.

## 13. Applied exercise

Design a solution for a service portal supporting Vietnamese and English, with sign-in, account management, and password recovery. The product team wants Vietnamese as the default while respecting explicit user selection.

Prepare the following deliverables:

1. A table of locales, screen scopes, and translation owners.
2. A partial message bundle containing two keys actually used and one custom parameterized key for a hypothetical template; clearly state which key is custom.
3. A description of how the application sends `ui_locales` and why it is not treated as a forced language command.
4. An analysis of a case where the user profile prefers `en`, the application hints `vi`, and then the user explicitly selects `vi`.
5. An investigation plan when a new theme is deployed but one label retains old text due to a realm override.

An acceptable solution distinguishes **selected locale**, **effective key value**, and **where text is actually rendered**. For each symptom, include verifiable facts rather than assuming every bug resides in the translation file.