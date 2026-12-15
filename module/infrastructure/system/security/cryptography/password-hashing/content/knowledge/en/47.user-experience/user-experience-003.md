# Password Manager Compatibility

A password manager is an application or browser feature that helps users generate, store, and autofill credentials. When a website is well compatible, users can adopt long, random, and unique passwords for every account without memorizing or retyping them manually. This directly supports the module's goal: protecting sign-in flows and verifying passwords securely.

A website does not need access to the user's password vault. The password manager fills values into the form; the browser transmits credentials over HTTPS; the server verifies the password against the stored password hash. The on-device password vault and the server-side password hash are two separate storage layers, each with its own security responsibilities.

## How Do Password Managers Recognize Forms?

Password managers typically combine multiple signals to recognize a form: `form` structure, input types, visible labels, `name` and `id` attributes, field order, page domain, and `autocomplete` values. Not every manager infers forms identically. Clear semantic HTML helps browsers and diverse tools recognize forms more reliably.

Use standard form elements:

- Account fields use `type="text"` or `type="email"`; attach `autocomplete="username"`, even when users sign in with an email address.
- Sign-in password fields use `type="password"` and `autocomplete="current-password"`.
- Password creation, change, or reset fields use `type="password"` and `autocomplete="new-password"`.
- Every field needs a visible label associated with it using `label for` and `id`.
- Use stable `name` attributes when submitting data to the server; do not randomize field names on every render without a business reason.

Sign-in form example:

```html
<form action="/login" method="post">
  <label for="login-username">Email or username</label>
  <input
    id="login-username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="login-password">Password</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Sign in</button>
</form>
```

Account creation form example:

```html
<form action="/register" method="post">
  <label for="register-email">Email</label>
  <input
    id="register-email"
    name="email"
    type="email"
    autocomplete="username"
    required
  >

  <label for="register-password">Create password</label>
  <input
    id="register-password"
    name="password"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Create account</button>
</form>
```

`autocomplete` values describe the purpose of a field, not a command forcing the browser to autofill. `username` can represent an email, phone number, or account name used by the system to identify the user. If the form has a one-time verification code, you can use `autocomplete="one-time-code"` for that code field; do not attach this token to a password field.

## Keep Registration, Sign-In, and Password Change Flows Consistent

During registration, `new-password` tells the manager that this is a new password. Many tools can suggest generating a random password and prompt the user to save credentials after form submission. Do not break this behavior by swapping out input elements right before submission or clearing values in ways that disrupt form recognition.

During sign-in, use `current-password`. When sign-in fails, preserve the field structure and identifiers so the user can retry or choose another credential. Keeping the username filled can reduce friction; never put passwords into error messages, URLs, logs, or analytics data.

On a password-change screen, attach `current-password` to the current password and `new-password` to the new password. If there is a confirmation field, it should also clearly describe confirming the new password and be handled consistently with the new password field. Some managers fill both fields; the server must still verify that the two values match before updating.

On a password reset screen after the user verifies via a reset link or code, the new password field still uses `new-password`. Do not force users to invent a password manually when a manager can generate and store a strong one.

If sign-in is split across multiple pages, provide the right signals on each page: the account entry page uses `username`, and the password entry page uses `current-password`. Keep labels, `name`, and `id` clear and stable. If authentication happens on a different domain or identity provider, test saving and autofill behavior on the actual domain; managers may treat each origin as a separate website.

## Implementations That Commonly Break Autofill

Several UI techniques can prevent managers from recognizing fields or saving credentials:

- Do not block pasting via keyboard events, do not disable context menus, and do not force character-by-character typing. Pasting a password from a manager is a valid action.
- Do not set `autocomplete="off"` on sign-in forms or password fields to block saving and autofill. Describe the data type properly using the appropriate token.
- Do not use `div` elements styled to look like inputs. Use standard `input` elements with `type="password"` and accessible labels.
- Do not create dummy or hidden password fields to trick managers. This can cause tools to fill the wrong field.
- Do not replace the entire `input` element whenever UI state changes. Keep the element and its identifying attributes stable throughout the interaction.
- Do not inject hidden password fields or duplicate fields with the same role unnecessarily. In multi-step flows, render only the fields relevant to the current step.
- Do not require users to disable their password manager, install a custom extension, or enter passwords in an unusual order.
- Do not send passwords via query strings or URLs. Sign-in forms must submit via `POST` over HTTPS.

A show/hide password feature can help users. Use a button with an accessible name to toggle the `type` attribute of the existing field between `password` and `text`. Avoid removing and recreating the input element, as replacing the element can disrupt autofill or cause the manager to lose track of the field.

If the application uses JavaScript to handle form submission, keep standard HTML structure and predictable submission behavior. Do not intercept the submit event unless custom handling is genuinely needed; when custom handling is required, ensure values are read from the right fields without alteration and server errors are clearly displayed.

## Preserve the Exact Password Before Hashing

Password managers can generate long, random strings containing spaces or Unicode characters. The system must accept and verify the exact value the user chose. Do not automatically:

- trim leading or trailing whitespace;
- convert uppercase to lowercase;
- strip spaces or special characters;
- substitute Unicode characters;
- truncate strings at an overly low length limit;
- apply different transformation rules between registration and sign-in.

Usernames may require specific normalization rules for account lookup. Never apply those normalization rules to passwords. Passwords are secret data that must be processed consistently from input receipt to hash verification.

Standardize string encoding, typically UTF-8, and input length measurement across frontend, backend, and hashing libraries. Visible character count does not always equal encoded byte count. If the system has a Unicode normalization policy, it must be clearly defined and applied identically when creating hashes, verifying, and upgrading hashes; never silently change behavior for existing accounts.

Set a maximum length generous enough to support manager-generated passwords. Avoid low limits in the `maxlength` attribute or API. Enforce limits on both frontend and backend, and return clear errors if input exceeds the true system limit. Notably, many bcrypt implementations have a 72-byte input limit; library behavior on inputs exceeding that limit varies, such as rejecting or truncating. If using bcrypt, verify the exact library behavior and never silently verify against a truncated string. When longer passwords need to be supported, plan a migration to an appropriate algorithm configuration such as Argon2id following the system's hash upgrade workflow.

Once received, the server must verify the password using dedicated password hashing with a per-account salt and appropriate computational cost, such as Argon2id or a compatible algorithm supported by the system. The password manager does not need to know the algorithm, salt, or hash. The server must not store plaintext passwords, use reversible encryption to recover passwords, or log password values. Upon successful sign-in, the system simply verifies the password and can upgrade the hash according to configured policy.

## Pre-Release Compatibility Testing

Testing must cover the entire credential lifecycle, not merely whether the browser fills a single field. Test across supported desktop and mobile browsers, combining built-in browser password management and popular standalone password managers.

| Flow | What to Verify |
|---|---|
| Registration | Manager recognizes account and new password fields, suggests generating a password, and saves credentials after successful registration. |
| Sign-in | Manager matches the right account to the website and fills username and current password. |
| Multiple accounts | Users can pick the right credential when multiple accounts exist on the same site. |
| Password change | Current password and new password fill the right fields; saved credential updates after a successful change. |
| Password reset | New password is recognized as a credential to save or update. |
| Paste and show password | Users can paste passwords, inspect values when needed, and submit forms via keyboard or standard controls. |
| Long and Unicode passwords | Values pass through intact without truncation, case folding, or undocumented transformations. |
| Multi-step flows | Manager still recognizes the account in step one and the password in the next step. |
| Authentication errors | Error messages are clear; users can retry or switch accounts while the form keeps working. |

During testing, observe every manager action: generating passwords, filling, saving new entries, updating existing records, and switching among multiple accounts. Simply checking "autofill worked once" does not prove that password change or reset flows work properly.

You can use the following checklist during UI reviews:

- [ ] Account field has a clear label and `autocomplete="username"`.
- [ ] Sign-in password field uses `type="password"` and `autocomplete="current-password"`.
- [ ] Password creation, change, and reset fields use `autocomplete="new-password"`.
- [ ] Fields have stable `id`, `name`, and labels.
- [ ] Users are allowed to paste and use password managers.
- [ ] UI does not create dummy fields, block autofill, or clear values unexpectedly.
- [ ] Passwords are sent over HTTPS and never appear in URLs, logs, or telemetry.
- [ ] Backend does not truncate, trim, or alter passwords outside published consistent policy.
- [ ] Input limits match the hashing algorithm and are tested with long passwords.
- [ ] Registration, sign-in, password change, and password reset are tested across supported desktop and mobile browsers.

Password manager compatibility is part of a secure sign-in experience. Standard semantic forms help tools autofill accurately; preserving passwords intact lets the server verify the exact value; salted password hashing with appropriate cost protects credentials if the database is compromised. These three parts must work together so users can adopt strong passwords without unnecessary obstacles.
