# Passkey browser flow: registering and signing in with WebAuthn

Passkeys allow users to register a cryptographic credential with a website and use that credential to sign in without typing a password. In the browser, the application calls the Web Authentication API (WebAuthn) via `navigator.credentials.create()` to register or `navigator.credentials.get()` to authenticate. The browser coordinates with a device authenticator or security key; the private key is never returned to JavaScript. The server stores the public key and verifies the signature on every login.

Passkeys provide phishing resistance because credentials are bound to a relying party (RP ID) and the browser checks the page's origin. A phishing page on a different domain cannot ask an authenticator to produce a valid assertion for the real website's RP. To realize this benefit, the server must still verify the challenge, origin, RP ID hash, credential ID, user presence/verification, and signature according to the WebAuthn ceremony.

This lesson belongs to the **Authentication browser** chapter, on the topic **Passkey browser flow**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, clickjacking with CSP, Trusted Types, security headers, and verifying actual behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain passkeys, WebAuthn, authenticators, and relying parties.
2. Distinguish credential registration from assertion-based authentication.
3. Describe the roles of challenge, origin, RP ID, and credential ID.
4. Implement browser flows using `navigator.credentials.create()` and `navigator.credentials.get()`.
5. Convert WebAuthn binary data to JSON/base64url for exchanging with the server.
6. Verify registration responses and authentication assertions on the server.
7. Distinguish User Presence (UP) from User Verification (UV).
8. Understand discoverable credentials, conditional UI, and synced passkeys across devices.
9. Evaluate attestation, sign counters, and their limitations.
10. Protect flows against CSRF, origin confusion, unintended iframes, and weak account recovery.
11. Inspect passkey browser flows using DevTools and lab devices.

## 2. What are passkeys and WebAuthn?

A passkey is a login credential based on public-key cryptography, typically managed by an operating system, password manager, or security key. WebAuthn is the standard web API for websites to create and use public-key credentials. WebAuthn is part of the FIDO2 ecosystem, working alongside CTAP when the browser communicates with an external authenticator.

During registration, the authenticator generates a key pair for a relying party:

- **Private key:** kept inside the authenticator or passkey management system; the website never receives the private key.
- **Public key:** returned in the registration response for the server to store.
- **Credential ID:** credential identifier used by the browser/authenticator in subsequent authentications.
- **RP ID:** domain scope to which the credential is bound.

During login, the authenticator uses the private key to sign fresh authentication data. The server verifies the signature using the stored public key. Each login has a new challenge so old assertions cannot be replayed to create a valid new login.

### Passkeys are not bearer tokens

A passkey is not a secret string that the client sends back to the server. The browser does not export the private key for the application to save in `localStorage`. The application receives a response containing the credential ID, client data, authenticator data, and signature; the server verifies these values.

After WebAuthn authentication succeeds, the application still needs to create a session or token according to its architecture. A passkey proves control of a credential; it does not by itself authorize the user to access every feature.

### Passkeys and passwords

| Characteristic | Password | Passkey/WebAuthn |
| --- | --- | --- |
| Data sent on login | Password or protocol-derived value | Assertion signed by private key |
| Website binding | Relies on user recognizing domain and TLS | Browser/authenticator binds credential to RP ID/origin |
| Phishing | Can be typed into a fake website | Credential cannot be arbitrarily used for another RP ID |
| Server stores | Password hash/salt | Public key, credential ID, and metadata |
| Recovery | Password reset or recovery flow | Another passkey, synced device, or verified recovery |

Passkeys strongly reduce credential-harvesting phishing risks, yet do not eliminate XSS, device malware, email/recovery takeover, or post-login session theft.

## 3. Components in the browser flow

| Component | Role |
| --- | --- |
| Relying Party (RP) | Website/service requesting passkey registration or authentication. |
| RP ID | Domain identifier binding the credential, usually the website's hostname or a valid parent domain. |
| Origin | Scheme, host, and port of the document invoking WebAuthn. |
| Browser | Checks secure context, origin, RP ID, and mediates the WebAuthn API. |
| Authenticator | Creates/holds private keys and performs user presence/verification actions. |
| User agent platform | May provide platform authenticators and passkey selection UI. |
| Server | Generates challenges, stores credential public keys, and verifies responses. |

### Origin and RP ID differ

An origin consists of scheme, host, and port:

```text
https://login.example.test:443
```

An RP ID is only a domain identifier, for example:

```text
example.test
```

An RP ID contains no scheme, port, or path. It must match the domain of the origin invoking WebAuthn per WebAuthn and public suffix rules. A page at `login.example.test` can use RP ID `example.test` if that domain is valid; a page at `attacker.test` cannot choose `example.test` as its RP ID.

The origin is checked strictly by the server, including scheme, host, and port. Never check only hostname while ignoring scheme/port.

### Secure context

WebAuthn requires a secure context. Production must use HTTPS. `localhost` is treated by browsers as potentially trustworthy for development in supported scenarios; never use plain HTTP over public networks.

## 4. The two main ceremonies

WebAuthn has two distinct ceremonies:

| Ceremony | Browser API | Result |
| --- | --- | --- |
| Registration / create | `navigator.credentials.create()` | Creates a new credential and returns an attestation response. |
| Authentication / get | `navigator.credentials.get()` | Uses an existing credential to produce a signed assertion. |

Each ceremony starts from the server with a random, short-lived, single-use challenge. The server stores ceremony state, links it to the session/user/transaction, and verifies the response sent back by the browser.

### Challenge

A challenge is random data generated by the server, typically at least 16 bytes and practically often 32 bytes from a CSPRNG. Challenges prevent replay and tie the response to the current registration/login attempt.

The server needs to:

- Generate a fresh challenge for each ceremony.
- Store the challenge along with the session/transaction and ceremony type.
- Set a short lifetime.
- Accept it exactly once.
- Compare the returned value byte-for-byte rather than uncanonicalized strings.
- Delete/mark it consumed upon successful processing or expiration.

Never accept a client-generated challenge as a trusted source. The browser merely forwards the server-issued challenge to the authenticator.

## 5. Passkey registration flow

The user needs to be logged in or have completed a sufficiently trusted verification step before adding a credential to an account. Registering a new passkey is a significant security change; the server must protect the endpoint with session authentication, CSRF controls, and user confirmation per policy.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as RP Server
    participant A as Authenticator
    U->>B: Select Add passkey
    B->>S: POST /webauthn/register/options
    S->>S: Verify session, CSRF, generate challenge
    S-->>B: PublicKeyCredentialCreationOptions
    B->>A: navigator.credentials.create()
    A->>U: User verification / consent
    U->>A: Confirm via PIN/biometric/security key
    A-->>B: Credential + attestation response
    B->>S: POST /webauthn/register/verify
    S->>S: Verify challenge, origin, RP ID, attestation
    S->>S: Store credential ID + public key
    S-->>B: Registration successful
```

### 5.1. Server generates creation options

The server creates options per WebAuthn:

```json
{
  "challenge": "BASE64URL_SERVER_CHALLENGE",
  "rp": {
    "id": "example.test",
    "name": "Example"
  },
  "user": {
    "id": "OPAQUE_STABLE_USER_ID",
    "name": "user@example.test",
    "displayName": "Example User"
  },
  "pubKeyCredParams": [
    { "type": "public-key", "alg": -7 },
    { "type": "public-key", "alg": -257 }
  ],
  "timeout": 60000,
  "attestation": "none",
  "authenticatorSelection": {
    "residentKey": "preferred",
    "userVerification": "required"
  },
  "excludeCredentials": []
}
```

This is illustrative JSON. Algorithm IDs must be chosen according to supported libraries and server policy. ES256 (-7) and RS256 (-257) are common examples; do not accept algorithms outside the allowlist.

### 5.2. Field meanings

| Field | Meaning |
| --- | --- |
| `challenge` | Nonce generated by the server for the ceremony. |
| `rp.id` | Desired RP ID. |
| `rp.name` | Display name for the authenticator/user. |
| `user.id` | User handle as bytes, stable and should not directly contain PII. |
| `user.name` | Account name that may be shown to the user. |
| `user.displayName` | Friendly display name for the account. |
| `pubKeyCredParams` | List of public-key credential algorithms accepted by the server. |
| `timeout` | Duration the browser waits for the action, only a hint to the user agent. |
| `attestation` | Level of attestation information requested by the server. |
| `authenticatorSelection` | Requirements for authenticator type, resident key, and user verification. |
| `excludeCredentials` | Existing credential IDs to avoid duplicate registration per policy. |

`user.id` is an opaque user handle created by the RP, not a username/email. WebAuthn requires the user handle to be 1 to 64 bytes long; keep the value stable and avoid embedding direct PII.

### 5.3. Resident key and discoverable credentials

A discoverable credential (formerly often called a resident credential) lets the authenticator locate credentials by RP ID without the browser first sending a list of credential IDs. This is the foundation for username-less sign-in and passkey conditional UI.

`residentKey` values:

- `discouraged`: does not require a discoverable credential.
- `preferred`: preferred if the authenticator supports it.
- `required`: requires the authenticator to create a discoverable credential.

For modern passkey flows, `preferred` or `required` is typically suitable depending on login requirements. If the application needs username-less sign-in, design server-side user handle/credential mapping and choose `required` when wanting to guarantee discoverable credentials.

### 5.4. User verification

`userVerification` has the following values:

- `required`: the authenticator must perform user verification.
- `preferred`: requested if possible, though it may be skipped.
- `discouraged`: user verification is not prioritized.

If the application needs assurance of user verification via PIN/biometric or local verification method, use `required` and the server must verify the UV flag in authenticator data.

### 5.5. Attestation

`attestation` controls the level of information the authenticator provides about device origin/characteristics:

- `none`: does not request identifying attestation; suitable as the default for many websites because it minimizes device data collection.
- `indirect`/`direct`: forms of attestation that can provide evidence about the authenticator per policy.
- `enterprise`: used only in managed enterprise environments with proper requirements and support.

Do not request attestation simply to "make passkeys more secure". Attestation can increase device identifiability and impact privacy; the server must verify trust chains/metadata if actually used.

### 5.6. excludeCredentials

The server can send a list of already-registered credential IDs so the browser/authenticator avoids creating duplicate credentials on the corresponding authenticator. This is a UX and credential-management convenience, not a substitute for duplicate checks in the server database.

## 6. Calling navigator.credentials.create() in the browser

The server typically returns options as JSON where byte fields are base64url-encoded. The browser API expects those corresponding fields as `ArrayBuffer`/`BufferSource`.

### Converting base64url to bytes

```js
function base64urlToBytes(value) {
  const base64 = value
    .replace(/-/g, '+')
    .replace(/_/g, '/')
    .padEnd(Math.ceil(value.length / 4) * 4, '=');

  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);

  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }

  return bytes;
}

function bytesToBase64url(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';

  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }

  return btoa(binary)
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/g, '');
}
```

In real applications, use a vetted WebAuthn client/server library to handle encoding, extensions, and browser versions. The helpers above illustrate byte conversion; test with long data and Unicode.

### Converting creation options

```js
function prepareCreationOptions(options) {
  return {
    ...options,
    challenge: base64urlToBytes(options.challenge),
    user: {
      ...options.user,
      id: base64urlToBytes(options.user.id)
    },
    excludeCredentials: (options.excludeCredentials || []).map(
      (credential) => ({
        ...credential,
        id: base64urlToBytes(credential.id)
      })
    )
  };
}
```

### Calling the browser API and sending the response

```js
async function registerPasskey() {
  const optionsResponse = await fetch(
    '/webauthn/register/options',
    {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': getCsrfToken()
      },
      body: JSON.stringify({})
    }
  );

  if (!optionsResponse.ok) {
    throw new Error('Could not start passkey registration.');
  }

  const options = await optionsResponse.json();
  const publicKey = prepareCreationOptions(options);

  const credential = await navigator.credentials.create({
    publicKey
  });

  if (!credential) {
    throw new Error('No credential received.');
  }

  const response = credential.response;
  const payload = {
    id: credential.id,
    rawId: bytesToBase64url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bytesToBase64url(response.clientDataJSON),
      attestationObject: bytesToBase64url(response.attestationObject),
      transports: response.getTransports?.() || []
    },
    clientExtensionResults: credential.getClientExtensionResults()
  };

  const verifyResponse = await fetch(
    '/webauthn/register/verify',
    {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': getCsrfToken()
      },
      body: JSON.stringify(payload)
    }
  );

  if (!verifyResponse.ok) {
    throw new Error('Server rejected passkey.');
  }

  return verifyResponse.json();
}
```

`getCsrfToken()` is an illustrative function retrieving the CSRF token per the application's mechanism. Do not hardcode tokens, skip CSRF checks, or log responses containing credentials.

### What does the browser handle?

When calling `create()`:

1. The browser checks the secure context and whether the RP ID fits the origin.
2. The browser displays an authenticator selection UI if needed.
3. The authenticator requests user presence/verification per policy.
4. The authenticator generates the credential key pair.
5. The browser receives the public credential response.
6. JavaScript receives the credential object without receiving the private key.

If the user cancels, the browser may reject the Promise with `NotAllowedError`. Do not treat every error as a server authentication failure.

## 7. Registration response and server verification

The registration response contains:

- `rawId`/credential ID.
- `clientDataJSON`.
- `attestationObject`.
- `transports` if provided by the browser.
- Client extension results.

The server must parse and verify the response using a vetted WebAuthn server library. Do not write custom CBOR/COSE parsers in production without specialized expertise and appropriate tests.

### 7.1. Checking clientDataJSON

The server decodes `clientDataJSON` and verifies:

- `type` is `webauthn.create`.
- `challenge` matches the stored challenge for the registration transaction.
- `origin` matches the exact origin allowlist.
- `crossOrigin`/`topOrigin` per policy if the ceremony runs inside a cross-origin iframe.
- The challenge is unexpired and unused.

Origin checks must include scheme, host, and port per configuration. Never use `contains()`, `endsWith()`, or substring matching to validate domains.

### 7.2. Checking authenticator data and RP ID

Authenticator data contains the RP ID hash and flags. The server verifies:

- `rpIdHash` equals SHA-256 of the configured RP ID.
- User Presence (UP) flag must be set in the registration ceremony.
- User Verification (UV) flag if required by policy.
- Attested credential data is present in the registration response.
- Credential ID in attested credential data matches `rawId`/credential ID of the response.
- The COSE public key parses validly and uses an allowlisted algorithm.

### 7.3. Checking attestation

If the attestation policy is `none`, the server handles it per corresponding format/verification rules and does not infer device identity. If `direct`/`enterprise` attestation is required, the server must verify the attestation statement, certificate chain, metadata, and trust policy.

Do not treat an AAGUID or attestation statement as a trusted device identity unless verified against an appropriate metadata source. Do not store unnecessary extra device data.

### 7.4. Storing the credential

After all checks succeed, store:

| Field | Purpose |
| --- | --- |
| `credential_id` | Credential identifier; must be unique per RP. |
| `public_key` | Parsed and verified public key/COSE key. |
| `user_id` | Account owning the credential. |
| `user_handle` | Opaque user handle per WebAuthn. |
| `sign_count` | Initial signature counter. |
| `transports` | Transport hints if supplied. |
| `backup_eligible` | BE flag if present. |
| `backup_state` | BS flag if present. |
| `created_at` / `last_used_at` | Lifecycle management. |
| `label` | User-assigned device name, not proof of trust. |

Store the credential only after every registration check passes. Do not arbitrarily log raw attestation responses or sensitive data.

## 8. Passkey sign-in flow

During sign-in, the server generates a new challenge and sends request options. The browser selects a matching credential, the authenticator signs the data, and the server verifies the signature and creates a session.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as RP Server
    participant A as Authenticator
    U->>B: Choose Sign in with passkey
    B->>S: POST /webauthn/login/options
    S->>S: Generate challenge, store transaction
    S-->>B: PublicKeyCredentialRequestOptions
    B->>A: navigator.credentials.get()
    A->>U: User presence / verification
    U->>A: Confirm
    A-->>B: Signed assertion
    B->>S: POST /webauthn/login/verify
    S->>S: Verify challenge, origin, RP ID, flags, signature
    S->>S: Create new session
    S-->>B: Login successful
```

### 8.1. Server generates request options

Username-first example:

```json
{
  "challenge": "BASE64URL_LOGIN_CHALLENGE",
  "rpId": "example.test",
  "timeout": 60000,
  "userVerification": "required",
  "allowCredentials": [
    {
      "type": "public-key",
      "id": "BASE64URL_CREDENTIAL_ID",
      "transports": ["internal", "hybrid"]
    }
  ]
}
```

If the user has entered a username, the server can fetch credential IDs belonging to that account and include them in `allowCredentials`. If using a discoverable credential/username-less flow, `allowCredentials` can be omitted so the authenticator locates credentials by RP ID.

### 8.2. allowCredentials

`allowCredentials` restricts the credentials accepted during that authentication attempt. An empty or omitted list can enable a discoverable credential flow, depending on API options and browser.

Never accept a client-sent credential ID and trust it as user identity. The server must confirm the credential ID exists in the database and belongs to the appropriate account/grant.

### 8.3. Calling navigator.credentials.get()

The browser converts the base64url challenge to bytes and converts credential IDs if present:

```js
function prepareRequestOptions(options) {
  return {
    ...options,
    challenge: base64urlToBytes(options.challenge),
    allowCredentials: (options.allowCredentials || []).map(
      (credential) => ({
        ...credential,
        id: base64urlToBytes(credential.id)
      })
    )
  };
}
```

Calling the API:

```js
async function authenticateWithPasskey(options) {
  const credential = await navigator.credentials.get({
    publicKey: prepareRequestOptions(options)
  });

  if (!credential) {
    throw new Error('No assertion received.');
  }

  return serializeAssertion(credential);
}

function serializeAssertion(credential) {
  const response = credential.response;
  return {
    id: credential.id,
    rawId: bytesToBase64url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bytesToBase64url(response.clientDataJSON),
      authenticatorData: bytesToBase64url(response.authenticatorData),
      signature: bytesToBase64url(response.signature),
      userHandle: response.userHandle
        ? bytesToBase64url(response.userHandle)
        : null
    },
    clientExtensionResults: credential.getClientExtensionResults()
  };
}
```

The application sends this payload to the verify endpoint with appropriate session/CSRF protection. The server never trusts a user ID added to the payload by the client.

Example submitting the assertion to the server:

```js
async function submitAssertion(assertion) {
  const response = await fetch('/webauthn/login/verify', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': getCsrfToken()
    },
    body: JSON.stringify(assertion)
  });

  if (!response.ok) {
    throw new Error('Server could not verify passkey.');
  }

  return response.json();
}

async function loginWithPasskey() {
  const optionsResponse = await fetch('/webauthn/login/options', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': getCsrfToken()
    },
    body: JSON.stringify({})
  });

  if (!optionsResponse.ok) {
    throw new Error('Could not start passkey sign-in.');
  }

  const options = await optionsResponse.json();
  const assertion = await authenticateWithPasskey(options);
  return submitAssertion(assertion);
}
```

## 9. Server-side verification of authentication assertions

The assertion response contains credential ID, `clientDataJSON`, `authenticatorData`, `signature`, and an optionally null `userHandle`. The server verifies it using the public key saved at registration.

### 9.1. Verifying challenge and client data

The server checks:

1. `clientDataJSON.type` equals `webauthn.get`.
2. `challenge` matches the pending login transaction.
3. The challenge is unexpired and unused.
4. `origin` matches the exact allowlist.
5. `crossOrigin`/`topOrigin` follow policy if a cross-origin iframe is involved.

A registration challenge must never be used for login; a challenge from one login must never be reused for another.

### 9.2. Verifying the credential

- The credential ID in the response exists in the database.
- The credential belongs to the identified user or a valid `userHandle` mapping.
- The credential is not revoked/disabled.
- The RP ID hash in `authenticatorData` matches the RP ID.
- The UP flag is set.
- The UV flag is set if required by policy.

### 9.3. Verifying the signature

The authenticator signs data constructed from:

```text
authenticatorData || SHA-256(clientDataJSON)
```

The server verifies the signature using the stored/allowlisted public key and algorithm. Never verify a signature using a key supplied by the client inside the assertion itself; the public key must come from a verified registration.

### 9.4. Sign counter

Authenticator data includes `signCount`. The counter can help detect cloned credentials in certain authenticators:

- If the counter increases, it can signal normal activity.
- If the new counter does not increase or decreases for an authenticator expected to maintain a reliable monotonic counter, this may signal an anomaly.
- Some authenticators/synced passkeys may always return 0 or not provide a reliable monotonic counter.

Therefore, do not hard-fail every assertion solely because `signCount` is 0 or did not increment. Evaluate based on credential type, history, and risk policy; use it as a detection signal rather than sole proof.

### 9.5. User handle

`userHandle` can be null if the server already knows the user via username/`allowCredentials`. In a discoverable flow, `userHandle` helps identify the account. The server must match it against the stored opaque user handle and never treat a client-supplied value as an arbitrary user ID.

### 9.6. Create the session only after verification succeeds

Once the assertion is valid:

- Consume the challenge.
- Update `last_used_at` and required metadata.
- Enforce account status, risk policy, and authorization.
- Create a new session or rotate the session ID to prevent session fixation.
- Set appropriate `Secure`, `HttpOnly`, `SameSite` session cookies.
- Return a response containing no private keys or authenticator secrets.

Do not create a session merely because the browser returned a credential object; server verification is mandatory.

## 10. Conditional UI and username-less sign-in

Conditional UI allows the browser to suggest passkeys directly inside the username field's autofill experience, rather than forcing users to click a separate button first. This is one way to implement a discoverable credential flow.

HTML:

```html
<form id="login-form">
  <label for="username">Username</label>
  <input
    id="username"
    name="username"
    autocomplete="username webauthn">
  <button type="submit">Continue</button>
</form>
```

JavaScript launching conditional get when supported by the browser:

```js
async function startConditionalPasskeyLogin() {
  if (!window.PublicKeyCredential ||
      !navigator.credentials) {
    return;
  }

  const supported =
    await PublicKeyCredential.isConditionalMediationAvailable?.();

  if (!supported) return;

  const optionsResponse = await fetch(
    '/webauthn/login/options',
    {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': getCsrfToken()
      },
      body: JSON.stringify({ mode: 'conditional' })
    }
  );

  if (!optionsResponse.ok) return;

  const options = await optionsResponse.json();
  const credential = await navigator.credentials.get({
    publicKey: prepareRequestOptions(options),
    mediation: 'conditional'
  });

  if (!credential) return;

  const assertion = serializeAssertion(credential);
  await submitAssertion(assertion);
}
```

`prepareRequestOptions()`, `serializeAssertion()`, and `submitAssertion()` are the helpers illustrated earlier. Conditional mediation can wait until the user picks a credential or cancels; the application needs to handle cancellation and avoid unmanaged Promises.

### Fallback

If the browser does not support conditional UI:

- Show a "Sign in with passkey" button.
- A username-first flow with `allowCredentials` can be used.
- Offer alternative login options per policy.

Do not silently downgrade to a weaker method without notice or bypassing risk policies.

## 11. User Presence and User Verification

Authenticator data contains important flags:

| Flag | Meaning |
| --- | --- |
| UP (User Present) | User presence/interaction occurred per authenticator. |
| UV (User Verified) | The authenticator verified the user via its local method. |
| BE (Backup Eligible) | Credential is eligible for backup/sync per WebAuthn semantics. |
| BS (Backup State) | Credential is currently in a backed-up state per WebAuthn semantics. |

UP and UV are different. Tapping a security key can satisfy user presence without necessarily proving local PIN/biometric verification occurred. If policy requires user verification, the server must request `userVerification=required` and check the UV flag.

### Is a passkey always MFA?

Avoid labeling something MFA based solely on using a passkey. WebAuthn can perform user verification via PIN, biometrics, or another local method, yet the assurance level depends on the authenticator, configuration, and policy. A passkey with appropriate UV can satisfy strong user authentication requirements; MFA/assurance classification must follow organizational standards and risk policies.

Biometric templates or local PINs are never sent to the website. The authenticator only returns verification results via flags and protocol signatures.

## 12. Synced passkeys and device-bound passkeys

Passkeys can be stored on a device's platform authenticator or synced across an ecosystem/password manager. Some security keys keep credentials bound to the device.

| Type | Characteristics | Notes |
| --- | --- | --- |
| Platform authenticator | Built into phone/laptop/OS | Can use device biometrics or PIN. |
| Roaming authenticator | USB/NFC/Bluetooth security key | User plugs in or taps the key. |
| Synced passkey | Synced via account/provider across devices | Requires managing the provider's sync account and recovery. |
| Device-bound credential | Credential not synced in the usual way | May suit policies requiring a specific device; recovery experience differs. |

Backup Eligible/Backup State flags help the RP understand whether a credential can be backed up and is currently backed up per WebAuthn semantics. Do not use these flags to infer cloud provider names or the identity of the person syncing.

### Managing multiple passkeys

Allow users to register multiple passkeys:

- Personal phone.
- Laptop.
- Backup security key.
- Synced passkeys across supported ecosystems.

Each credential needs a recognizable label, creation date, and last-used timestamp. User-entered labels serve UX only and are not authentication metadata.

## 13. Attestation and privacy

Attestation can provide proof of authenticator model or credential provenance. It can also reveal device details and allow tracking users across devices.

### When to use attestation?

- Typical consumer applications: `attestation: none` is generally appropriate.
- Device-managed enterprise environments: there may be an approved enterprise attestation policy.
- Systems with special assurance requirements: must define trust anchors, metadata sources, certificate validation, and how unlisted devices are handled.

Do not turn on direct/enterprise attestation just to "increase security" without defining collected data, privacy basis, and operational requirements.

### AAGUID

AAGUID can help identify authenticator models in some cases, but is not always available or a stable identifier for synced passkeys. Never treat AAGUID as a serial number or unique device identity.

## 14. Browser security: origin, iframe, and Permissions Policy

WebAuthn relies on origin and RP ID boundaries. Misconfigurations can cause websites to invoke the API from unintended contexts or servers to accept responses from wrong origins.

### Exact origin validation

The server should maintain an explicit origin allowlist:

```text
https://login.example.test
https://app.example.test
```

Do not accept:

- Origins merely because the hostname ends with an arbitrary string.
- HTTP scheme when only HTTPS is allowed.
- Unexpected ports not in the allowlist.
- `null` origin unless there is a specific use case and policy.
- Origins sent from client payloads outside the verified `clientDataJSON`.

### Cross-origin iframes

By default, websites should run passkey ceremonies in the RP's own top-level context. If WebAuthn must be called inside a cross-origin iframe, configure Permissions Policy and check the relevant WebAuthn rules.

For example, the parent document can allow specific features:

```html
<iframe
  src="https://login.example.test/passkey-frame"
  allow="publickey-credentials-get; publickey-credentials-create"
  title="Passkey sign-in">
</iframe>
```

The parent response can restrict features via the `Permissions-Policy` header:

```http
Permissions-Policy: publickey-credentials-get=(self "https://login.example.test"), publickey-credentials-create=(self "https://login.example.test")
```

The server must validate `origin` and `crossOrigin`/`topOrigin` fields per supported flows. Never enable broad iframe access for all origins; allowlist only trusted frame origins and top-level origins. Verify the parent's `Permissions-Policy` response header and browser support.

### CSP

CSP does not verify WebAuthn signatures, but reduces the chance of XSS invoking passkey/session flows via malicious scripts. Use `script-src` nonces/hashes, restrict third-party scripts, and configure `connect-src` to required endpoints.

Trusted Types and output encoding mitigate DOM XSS. They complement WebAuthn without replacing challenge/origin/RP ID/signature validation.

## 15. CSRF and credential management

Registering a passkey, deleting a passkey, renaming a label, or setting a default credential are actions that modify account security. If the website uses session cookies, the browser automatically attaches cookies; endpoints require CSRF protection.

Apply:

- CSRF tokens for create/delete/update credential endpoints.
- `Origin`/`Referer` validation per appropriate policy.
- `SameSite` cookies aligned with login/callback flows.
- User re-verification for sensitive actions per risk policy.
- Audit logs when adding/removing passkeys.
- User notifications when a new credential is added.

The WebAuthn challenge prevents ceremony replay; it does not replace CSRF tokens on account management endpoints. In particular, an attacker could try to initiate a new credential registration flow on a victim's session if the endpoint lacks authentication and CSRF controls.

## 16. Sessions after passkey authentication

A passkey verifies the credential; the application still needs to create a secure session. After the server verifies the assertion:

1. Rotate the session ID or create a new session.
2. Bind the session to the verified user.
3. Set appropriate `Secure`, `HttpOnly`, `SameSite` cookies.
4. Limit session idle/absolute lifetimes.
5. Enforce authorization on each request.
6. Record required authentication method/assurance without storing biometric data.

Example:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` cookie prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers. Choose `SameSite` based on navigation flows and application requirements.

Never store private keys, authenticator PINs, or biometric data in sessions. Never put raw credential responses in cookies.

## 17. Account recovery and passkey revocation

Passkeys do not eliminate the need for recovery. Users can lose a device, lose access to a sync account, or lose a security key.

### Secure recovery

- Allow multiple backup passkeys to be pre-registered.
- Provide recovery codes or a support process with strong identity verification.
- Do not rely on email alone as the sole factor to replace all passkeys for high-value accounts.
- Include delays/notifications for sensitive credential changes where appropriate.
- Notify users when a new passkey is added or a credential is removed.
- Maintain a workflow to revoke lost credentials.

### Deleting passkeys

The server marks the credential revoked/disabled or deletes the record per retention policy. Never remove credentials only in the UI. After revocation, the server must reject assertions containing that credential ID.

### Credential lifecycle

Each credential should track:

- `Created at`.
- `Last used at`.
- `Label`.
- `Credential ID`.
- Active/revoked status.
- Backup flags metadata if present and needed.

Avoid storing excessive device information. Let users view their credential list, recent activity timestamps, and remove unused credentials.

## 18. Handling browser errors

The WebAuthn API returns a Promise and may reject with different `DOMException` errors:

| Error | Possible cause | UX handling |
| --- | --- | --- |
| `NotAllowedError` | User canceled, timeout, or no matching credential | Show options to retry or use another method. |
| `SecurityError` | Invalid Origin/RP ID or insecure context | Report configuration error; log diagnostics without secrets. |
| `InvalidStateError` | Credential already exists or invalid state during registration | Check `excludeCredentials` and account state. |
| `NotSupportedError` | Browser/authenticator lacks support for options/algorithms | Fall back per policy and check browser support. |
| `AbortError` | Operation aborted by application/browser | Allow user to restart. |
| `UnknownError` | Unclassified authenticator or browser error | Suggest trying another device/browser and log correlation ID. |

Do not display stack traces or credential data to users. Log error type, browser version, and correlation ID at an appropriate level.

### Timeout

`timeout` in options is a hint to the user agent. The browser may adjust the duration. The server must still manage challenge expiration independently; never treat the browser-side timeout as proof a challenge is still valid.

## 19. Lab: passkey browser flow in a lab

Practice on `localhost` or HTTPS staging under your control. Use a lab account, a WebAuthn-capable browser, and a test platform authenticator/security key. Never register personal passkeys on untrusted test systems.

### 19.1. Preparing the lab RP

Setup:

| Component | Illustrative value |
| --- | --- |
| Origin | `https://login.example.test` |
| RP ID | `example.test` |
| Registration options | `POST /webauthn/register/options` |
| Registration verify | `POST /webauthn/register/verify` |
| Login options | `POST /webauthn/login/options` |
| Login verify | `POST /webauthn/login/verify` |

The server generates random challenges, stores session transactions, and configures an exact origin allowlist. Use a vetted WebAuthn server library to parse/verify CBOR, COSE, attestation, and signatures.

### 19.2. Registering a credential

1. Log into the lab account using the initial method.
2. Open Security → Add passkey.
3. Observe options requests in Network.
4. Inspect `rp.id`, `user.id`, `challenge`, `userVerification`, and `attestation`.
5. Call `navigator.credentials.create()`.
6. Confirm on the authenticator.
7. Send the response to `register/verify`.
8. Check that the server stored the credential ID and public key.

Expected: the private key does not appear in responses or the application's browser storage.

### 19.3. Username-first sign-in

1. Enter the lab username.
2. The server returns `allowCredentials` for that account.
3. The browser calls `navigator.credentials.get()`.
4. The authenticator signs the challenge.
5. The server checks credential ID, origin, RP ID, UP/UV, and signature.
6. The server creates a new session.

Try submitting an old challenge to confirm the server rejects replay.

### 19.4. Discoverable/conditional sign-in

1. Create a credential with `residentKey` `preferred`/`required`.
2. Open the login page with `autocomplete="username webauthn"`.
3. Check conditional mediation support.
4. Call `navigator.credentials.get()` with `mediation: "conditional"` and without specifying `allowCredentials`.
5. Select the passkey suggested by the browser.
6. Verify `userHandle`/credential mapping on the server.

### 19.5. Testing wrong origin

Run a lab page on a different origin and try using the same RP ID. The browser must reject it if the RP ID is invalid for the origin. Outside the browser, send a forged response with an origin outside the allowlist to verify the server rejects it.

Do not check hostname alone. Try altering scheme or port to confirm exact origin validation.

### 19.6. Testing challenge replay

1. Save a successful lab assertion.
2. Resend the old payload to the verify endpoint.
3. Verify the server rejects it because the challenge was consumed or expired.
4. Generate a fresh challenge and log in successfully again.

### 19.7. Checking UV and signCount

Test `userVerification: required` and confirm the server checks the UV flag. Observe `signCount` on a test authenticator; do not assume all synced passkeys increment the counter. Test a risk-signal policy on the counter without falsely locking every credential with a counter of 0.

### 19.8. Checking iframe policy

If the application has a cross-origin iframe use case:

1. Set up separate parent and frame origins in the lab.
2. Test without granting Permissions Policy.
3. Test with the required `publickey-credentials-get`/`create` allowlist.
4. Observe browser behavior and `clientData` cross-origin metadata.
5. Confirm the server accepts only configured top-level/frame origins.

If there is no need for an iframe, keep the ceremony on the RP's top-level page.

### 19.9. Checking session and recovery

- After login, check the session cookie has `Secure`/`HttpOnly`/`SameSite`.
- Confirm the session ID rotated.
- Register a second passkey.
- Revoke one credential.
- Attempt an assertion with the revoked credential and verify the server rejects it.
- Inspect audit events and notifications per lab policy.

### 19.10. Evidence to save

| Evidence | What to verify |
| --- | --- |
| Creation options | Challenge, RP ID, user, algorithms, and selection policy are correct. |
| Registration response | Credential ID/public key verified and stored by server. |
| Private key | Does not appear in JavaScript responses/storage. |
| Authentication options | Fresh challenge, RP ID, and `allowCredentials` are correct. |
| Assertion | Signature, origin, RP ID hash, UP/UV are verified. |
| Replay | Used challenge is rejected. |
| Conditional UI | Browser supports passkey suggestions and fallback. |
| Session | Secure cookie and rotated session ID. |
| Revoke | Revoked credential cannot sign in. |
| Iframe | Permissions Policy/origin restricted if the use case exists. |

## 20. Common mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Browser reports `SecurityError` | Insecure HTTP or invalid RP ID | Use HTTPS and an RP ID valid for the origin. |
| Server rejects valid assertion | Challenge/origin/RP ID hash mismatch or bad encoding | Use a WebAuthn library and store transactions accurately. |
| Credential not found | Credential ID not stored or wrong `allowCredentials` | Check registration and user mapping. |
| Username-less login fails | Credential not discoverable or server lacks `userHandle` map | Configure `residentKey` and stable `userHandle`. |
| Old challenge still accepted | Challenge not consumed or expiry not checked | Single-use challenges bound to session with TTL. |
| Origin check passes fake domain | Used `endsWith`/substring | Exact allowlist of scheme + host + port. |
| UV not guaranteed | Only set `preferred` or forgot to check UV flag | Use `required` and verify UV server-side. |
| Counter of 0 gets rejected | Assumed every authenticator increments counters | Treat counter as a risk signal per credential type. |
| Passkey requires excessive attestation | Chose `direct`/`enterprise` without need | Prefer `none` unless an explicit policy requires otherwise. |
| Credential added via CSRF | Register endpoint missing CSRF/re-auth | CSRF tokens, session validation, and user confirmation. |
| Passkey deleted only on frontend | Server still keeps public key active | Revoke credential on server and audit. |
| Conditional UI never appears | Browser unsupported or wrong mediation/options | Feature detect and provide a fallback button. |
| Iframe cannot invoke WebAuthn | Blocked by Permissions Policy or cross-origin rules | Enable feature only for permitted frame/top origins. |

## 21. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Secure context | Do passkeys operate only over appropriate HTTPS/localhost? | Production HTTPS. |
| RP ID | Does RP ID belong to a valid domain for the origin? | Clear and stable configuration. |
| Origin | Does server have an exact scheme/host/port allowlist? | No substring/`endsWith`. |
| Challenge | Are challenges random, TTL-bounded, and single-use? | Server-generated, stored, and consumed. |
| Registration | Are session and CSRF verified before adding a credential? | Account changes protected. |
| User handle | Is `user.id` opaque, stable, and free of PII? | Server-side mapping. |
| Algorithms | Does `pubKeyCredParams` have an allowlist? | Only supported algorithms. |
| User verification | Is UV `required` when assurance demands it? | Server checks UV flag. |
| Attestation | Is attestation genuinely needed? | `none` default unless device policy exists. |
| Registration verify | Does server verify type/challenge/origin/RP hash/credential? | Use a trusted WebAuthn library. |
| Authentication verify | Does server verify credential ownership and signature? | Never trust client payloads. |
| Counter | Are authenticators without counters handled? | Risk policy, avoiding false lockouts. |
| Discoverable | Does username-less flow map `userHandle`? | Credentials and users linked properly. |
| Conditional UI | Are feature detection and fallback present? | UX works across target browsers. |
| Iframe | Is there a genuine cross-origin iframe use case? | Restricted Permissions Policy and origin allowlist. |
| Session | Is session ID rotated and cookie secure? | Appropriate `Secure`, `HttpOnly`, `SameSite`. |
| XSS | Are CSP, Trusted Types, output encoding, and dependency review present? | Reduce script injection/session abuse. |
| CSRF | Do register/delete credentials have CSRF protection? | Cannot silently add/remove passkeys. |
| Recovery | Are backup passkeys and strong recovery available? | Avoid weak fallbacks. |
| Revocation | Can lost credentials be revoked server-side? | Assertions from that credential are rejected. |
| Privacy | Are attestation/device metadata minimized? | Avoid collecting unnecessary info. |
| Logging | Do logs contain raw credential responses or PII? | Redact and limit retention. |
| Testing | Are replay, wrong origin, UV, revoke, and browser matrix tested? | Lab/staging evidence recorded. |

## 22. Self-check questions

1. How do passkeys and WebAuthn relate to each other?
2. Where does the private key reside and what information does the server store?
3. How does an RP ID differ from an origin?
4. Why does WebAuthn require a secure context?
5. How does the registration ceremony differ from the authentication ceremony?
6. How must challenges be generated, stored, and consumed?
7. Why must the server check `clientDataJSON.type`, `challenge`, and `origin`?
8. From what data is `rpIdHash` verified?
9. How do UP and UV differ?
10. Why can `signCount` not be a hard-fail condition for every passkey?
11. How do discoverable credentials support username-less sign-in?
12. Which autocomplete token and mediation does Conditional UI require?
13. When is `attestation: none` more suitable than `direct`/`enterprise`?
14. Why do endpoints adding/removing passkeys still need CSRF protection?
15. Does successful passkey authentication automatically grant permissions for every API?
16. How do BFF/session cookies and passkeys work together?
17. How do you revoke a lost credential?
18. Why do cross-origin iframes require separate Permissions Policy and origin validation?

**Completion criteria:** learners can describe and implement browser registration/authentication ceremonies, convert WebAuthn data, verify challenge/origin/RP ID/flags/signatures on the server, understand discoverable and conditional passkey flows, manage sessions/recovery/revocation, and verify replay and origin boundaries in a lab environment.
