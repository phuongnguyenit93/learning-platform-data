# Choosing minimal customization instead of copying the entire UI

## 1. UI customization is creating a maintainable delta

A team wants the Keycloak login page to match their brand's logo, colors, and copy. The quick initial approach is copying the entire default theme and editing it directly. From the moment of copying, however, the team takes on maintenance responsibility for templates and behaviors they did not intend to change.

When Keycloak upgrades, the upstream theme may add accessibility metadata, support new authentication methods, or change how errors are displayed. An old copy does not automatically receive those updates in the overridden files.

A better goal is maintaining a small, clearly justified customization delta:

```text
Effective UI
    = supported parent theme
    + truly needed brand and content changes
```

Minimal customization does not mean the UI must look bare-bones. It means every overridden file addresses a specific requirement and carries a well-understood testing cost.

This lesson focuses primarily on the login theme. Account Console, Admin Console, email, and other theme types have different structures, technologies, and support levels across versions; do not mechanically apply login template guidance to them.

## 2. Choose the lowest change layer that satisfies the requirement

Before creating templates, classify the requirement:

| Requirement | Layer to consider first |
| --- | --- |
| Change the realm display name | Supported realm configuration |
| Change copy or translations | Message bundles and localization configuration |
| Change colors, spacing, typography | CSS and customization capabilities of the parent theme |
| Add or replace brand assets | Static resources and supported display slots |
| Change part of the layout not expressible via the layers above | A small template or extension point |
| Change authentication behavior, MFA, or permissions | Appropriate authentication configuration or logic, not just the theme |

For example, changing the “Sign in” label does not require copying the entire `login.ftl`. Changing an authentication flow cannot be solved by hiding a button on the page either.

Following this order prevents a minor copy change from dragging along maintenance responsibility for the entire login page.

## 3. Understand the theme inheritance mechanism

A custom theme can declare a parent. Resources or templates that are not overridden are resolved through the theme system's inheritance and import mechanisms.

Example of a minimal structure:

```text
acme/
  login/
    theme.properties
    resources/
      css/
        brand.css
    messages/
      messages_vi.properties
```

There are no `.ftl` files in the example yet because the initial requirement only involves simple copy and styling.

The parent theme must exist in the deployed Keycloak version. Names such as `keycloak` or `keycloak.v2` must be chosen based on the theme type, version, and actual capabilities; do not assume one parent name is valid for every environment.

Nor should you assume the parent appears as an obvious directory inside your custom source tree. It may be provided within the distribution's packaged resources. When you need to inspect original configurations or templates, use the exact artifact of the deployed version.

Inheritance keeps non-overridden parts pulling from the parent. However, it does not automatically line-merge an overridden template: if the child provides a file with the same name under the resolution rules, the child owns that file's contents.

## 4. Be careful with list-valued properties

A common mistake is declaring custom CSS and accidentally dropping the parent's stylesheet list.

Suppose the parent inspected on a specific version has:

```properties
styles=css/styles.css
```

A child for that parent may need to keep the base stylesheet and add its own file:

```properties
parent=keycloak.v2
styles=css/styles.css css/brand.css
```

The example above is only valid when the actual parent and style list match the stated conditions. Do not copy the `css/styles.css` path to a parent that uses different paths.

Do not assume that declaring:

```properties
styles=css/brand.css
```

always means “automatically append to all parent styles.” The property may replace the inherited value rather than accumulating as the author expects.

Similarly, understand the distinct meanings of `parent`, `import`, common resources, and the properties read by templates. Do not add an arbitrary import just to make a path error disappear without knowing what it provides.

A theme looking completely broken after adding one CSS file may be caused by losing base styles, not by missing dozens of new CSS rules.

## 5. Start with message bundles for copy

Example of a minimal `messages_vi.properties` file:

```properties
doLogIn=Đăng nhập
usernameOrEmail=Email hoặc tên đăng nhập
```

Keys must exist and be used in the parent for that version. If the template does not read a key, adding an invented key name will not automatically produce new UI content.

Only include the strings that need changing. Do not copy the entire message bundle if most original translations remain suitable. Non-overridden entries can continue using the configured fallback mechanism.

When editing messages with placeholders, preserve the meaning and parameter count. Do not delete `{0}` or change formatting without testing the actual output.

Realm language settings and locale selection must also be right. Having a Vietnamese file does not by itself prove users can choose or receive that locale as intended.

Do not alter error messages in a way that accidentally reveals whether an account exists if login policy uses generic messages. Translations must preserve the security meaning of the message, not just its surface phrasing.

## 6. CSS should change appearance while preserving function and accessibility

A simple change might adjust the background and link colors:

```css
body {
  background-color: #f5f7fb;
}

a {
  color: #1d4ed8;
}

a:focus-visible {
  outline: 3px solid #1d4ed8;
  outline-offset: 3px;
}
```

This is an illustrative example; verify selectors, contrast, and interactions with the real parent CSS. There is no single set of selectors guaranteed stable across every theme generation.

If the parent supports appropriate design tokens or CSS custom properties, you can use them instead of overriding many specific selectors. Token names must be taken from the actual version rather than guessed and compensated for with `!important` everywhere.

Changes that easily cause breakages:

| Change | Possible consequence |
| --- | --- |
| Hiding all error elements | Users do not know why an authentication step failed |
| Removing outlines or focus indicators | Keyboard users struggle to tell where focus is |
| Fixing a small height | Long messages, MFA prompts, or required actions get clipped |
| Selectors coupled too deeply to the DOM tree | Easily breaks when the parent changes markup |
| Using CSS to hide a mandatory step or authentication option | Can prevent flow completion; does not alter server-side policy |
| Overlaying decorative elements onto the form | Can block clicks, focus, or accessibility information |

Brand assets like logos need proper rendering. If an image conveys meaning, provide alternative text and a responsive layout; do not place all critical information inside background images.

## 7. Override templates only when truly required

Templates may be needed when adding structure that configuration, messages, and CSS cannot cover—such as a dedicated help region or a meaningful layout adjustment.

Order of evaluation:

1. Does the parent have a supported property or extension point?
2. Is there a small fragment that the parent actually uses?
3. Can you override only the specific template of the screen that needs changing?
4. If a shared template must be replaced, which screens are affected?

Creating a new fragment file does not make the parent automatically invoke it. Extension points must exist in that version's mechanism or be wired into a template that actually executes.

A file such as the shared layout template can affect many screens: login, errors, OTP, password reset, and other steps. Few lines of code do not equate to a small blast radius.

When an `.ftl` override is required, take the exact template from the parent version in use, record its source, and modify only what is necessary. Keep diffs readable so future upgrades show precisely where brand changes live.

Do not copy the entire directory and delete files by feel. Add files one by one only when a requirement is proven to need them.

## 8. Preserve the authentication page's protocol contract

A login template can contain details that are visually unobtrusive yet essential for the authentication flow:

- The action URL generated by Keycloak for the current transaction.
- Field names and required hidden values.
- Conditional rendering per authentication step.
- Error information and session state.
- Data supporting methods such as OTP, WebAuthn, or passkeys depending on deployment capabilities.
- Labels, accessibility links, and focus order.

Do not replace the form action with a fixed URL guessed by a designer. Do not build a custom page that submits passwords to a different endpoint just for a nicer UI.

Do not remove required hidden fields or scripts simply because the page still renders in a simple username/password case. Another flow may depend on that data.

Do not use themes to enforce authorization either. Hiding an option in the UI does not replace server-side permission checks or authentication policies.

A theme is only considered working when supported flows complete properly, not merely when a screenshot of the first page looks on-brand.

## 9. Template content still needs safe handling

When adding dynamic data, preserve escaping rules and the utilities provided by the template engine and parent. Do not broadly disable escaping to render an arbitrary snippet.

Sources to review include display names, messages, realm attributes, help URLs, and data that users can influence.

Even an HTML snippet or URL considered “internal configuration” still requires identifying who has permission to edit it. Do not assume every configuration field is a trusted source for injecting markup or scripts.

Static theme resources are generally delivered to the browser. Never place client secrets, tokens, private keys, or internal data inside CSS, JavaScript, images, or theme configuration files.

Minimize external dependencies on the login page. Third-party fonts, scripts, or analytics can affect availability, Content Security Policy, and the scope of observed data. If required, they must be designed and tested as dependencies of the authentication flow.

Do not loosen Content Security Policy broadly just to make a custom script run without evaluating the need and data sources.

## 10. Do not use JavaScript to patch an overly broad theme design

A warning sign worth revisiting is needing extensive JavaScript to move DOM nodes, rewrite form actions, rename fields, or intercept the parent's submit events.

Such scripts often depend on internal markup and execution order. When the parent changes, the page may break only on one specific authentication method or error message.

Before adding a script, ask:

```text
Can this be solved via configuration or messages?
Can CSS or an explicit extension point be used?
Does this requirement truly belong to the UI or to the authentication flow?
Can every affected screen be tested?
```

If a script is genuinely necessary, keep its scope small, avoid accessing credentials unnecessarily, and avoid side effects on unrelated pages.

Do not load a large UI framework just to change colors or add a help link.

## 11. Manage caching and multi-node deployments

During development, theme/template caching can be adjusted using version-appropriate options to see changes immediately. Settings meant for the development loop should not remain as production defaults.

In real environments:

- Package the theme within a versioned release process.
- Deploy resources consistently across nodes.
- Keep cache policies aligned with asset versioning.
- Verify proxies or CDNs if present.
- Maintain a rollback path to the previous theme if a release fails.

Having one node serve new templates while another serves old assets can cause intermittent failures. Clearing one tester's browser cache does not prove the cluster is consistent.

You can stage the new theme on nodes before selecting it for the realm, then switch the selection via a verified procedure. Retain necessary resources for open pages or sessions still using the old version for an appropriate transition window.

Do not just edit files directly inside a running container and treat that as a release. Changes need source control, versioning, and reproducibility.

## 12. Test across multiple screens and contexts

A test suite must go beyond the initial username/password screen:

| Group | Cases to examine |
| --- | --- |
| Basic login | Success, input errors, generic messages |
| Additional authentication | OTP, WebAuthn, passkeys, or active methods |
| Account lifecycle | Password reset, email verification, configured required actions |
| IdP federation | Selection list, redirects, and upstream errors |
| Sessions | Session expiration, navigating back, error pages |
| Languages | Vietnamese, fallback language, and long strings |
| Devices | Small screens, zoom, responsive layouts |
| Accessibility | Keyboard, focus, labels, reading order, contrast |
| Display modes | Light/dark modes or variants supported by the parent |

For RTL languages if supported, test with real locales and layouts rather than merely flipping a few selectors.

Visual regression screenshots help catch appearance shifts, but interactive testing is still needed. A clean screenshot does not indicate whether the submit button, recovery link, or OTP step works.

Use test data for sensitive scenarios; do not capture real tokens, passwords, or personal information in UI test artifacts.

## 13. Upgrade the parent by reviewing the diff

With a child theme overriding few files, upgrades can focus on:

1. Did the new parent rename resources or selectors currently in use?
2. Did message keys or placeholders change?
3. Did overridden templates change their contract or key markup?
4. Are there new screens or authentication methods to test?
5. Do caching and packaging still behave properly?

For each overridden template, know:

```text
Original template of the previous version
Custom changes applied
Original template of the new version
```

A three-way comparison helps bring required upstream changes into your customization while retaining brand requirements. Do not blindly overwrite everything with new templates and re-apply edits from memory, nor keep old code indefinitely just because the first page still opens.

Document the parent, tested version, list of overridden files, and reason for each file in maintenance documentation. Any template no longer needed should be removed to return to inheritance.

## 14. When is a broad customization justified?

A radically different design may require many templates. In that case, acknowledge that this is a UI branch carrying broader maintenance responsibilities.

Required prerequisites:

- Requirements cannot reasonably be met by a smaller change layer.
- Designated owners and capability to track upstream changes.
- Test suite covering supported flows.
- Update plan for Keycloak upgrades.
- Reviews of accessibility, content, and security interactions.
- Rollback procedure if an authentication step breaks.

Do not choose a full copy simply because it feels faster for swapping a logo the first time. The cost appears during upgrades and in less visible flows.

If a team cannot sustain the corresponding test suite, narrowing the custom design is usually the more practical choice.

## 15. Example roadmap for a small branding request

Requirement: login page with a light background, Acme's link color, Vietnamese labels, and a logo in a supported display slot.

A reasonable roadmap:

```text
Check existing realm settings
    -> select version-appropriate parent
    -> add small brand.css
    -> add only the message keys that need changes
    -> use appropriate logo/resource capabilities
    -> test login flows
    -> add a template only if unmet requirements remain
```

Completion is not measured by the number of files created. It can be achieved with a few small files if the UI meets requirements and flows remain functional.

A minimal customization should demonstrate that base styles are preserved, message fallbacks remain intact, no secrets exist in assets, key screens are usable, and overrides can be reconciled against the parent during upgrades.

Effective theme inheritance keeps responsibilities clear: Keycloak provides the version's behavior and baseline UI; the custom theme owns only intentional changes. The less unnecessary duplication you introduce, the more the team can focus testing and maintenance on what it actually changed.