# Verifying Domain-to-App Links

## Lesson Objectives

After this lesson, learners will be able to explain the mechanism for verifying the link between a mobile application and an HTTPS domain; distinguish Android App Links, iOS Universal Links, and OAuth redirect URIs; inspect Digital Asset Links and Apple App Site Association files; identify which package, signing certificate, application identifier, and host values must match; and securely handle OAuth 2.0/OIDC callbacks on mobile devices.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or Spring Security.

## Why Do Mobile Apps Need Domain-Link Verification?

Mobile applications often need to open an HTTPS path inside the app rather than always opening the browser. For example, a user taps `https://login.example.com/mobile/callback` or a link to content inside the app. The operating system needs grounds to know which paths that domain allows a specific application to handle.

**Domain association** is the mechanism by which a domain owner publishes its relationship with an application. The app declares that it wants to handle links for a host; the host server serves an association file; the operating system checks that file against the installed application's identity. Once verification succeeds, the OS can open matching URLs directly inside the app.

Two common mechanisms are:

- **Android App Links:** Android verifies the link between a website and an app via Digital Asset Links, typically published at `/.well-known/assetlinks.json`.
- **iOS Universal Links:** iOS verifies the link between a website and an app via Apple App Site Association (AASA), typically published at `/.well-known/apple-app-site-association` and paired with the Associated Domains entitlement in the app.

Domain association lets the OS distinguish an app authorized by the website to handle links from another app arbitrarily declaring the same URL. This is especially useful for OAuth redirects using HTTPS URLs on mobile devices, though it does not replace OAuth/OIDC protocol checks.

## Distinguishing Domain Association, Deep Links, and OAuth Redirect URIs

These concepts are related but solve different problems:

| Concept | Question answered | Example |
|---|---|---|
| Deep link | Which URL opens a screen or feature inside the app? | `https://links.example.com/orders/123`. |
| Domain association | Does the domain confirm a specific app is allowed to handle its URLs? | Website publishes AASA or `assetlinks.json`. |
| OAuth redirect URI | To which client address is the authorization server allowed to return the authorization response? | `https://login.example.com/mobile/callback`. |
| `state` | Does the callback belong to a login transaction initiated by the app? | Random value bound to the authorization request. |
| PKCE | Is the authorization code being exchanged by the client holding the matching verifier? | `code_challenge` and `code_verifier`. |
| OIDC `nonce` | Is the ID token bound to the corresponding authentication request? | Nonce value checked inside the ID token. |

Domain association proves the website–app relationship at the platform level. OAuth redirect URI registration binds the callback address at the authorization server. `state`, PKCE, and `nonce` protect the login transaction. A secure implementation requires these layers to work together in their proper roles.

Never conclude that a callback is valid merely because the OS opened the app. The app must still check `state`, process the authorization response for the right transaction, exchange the code using PKCE, and verify the ID token when using OIDC.

## Trust Model of Domain Association

The general workflow consists of four components:

1. **Application:** declares the host it wants to handle and its application identity, such as package name/certificate on Android or application identifier on iOS.
2. **Domain:** serves the association file over HTTPS at a well-known location.
3. **Operating system:** fetches and validates the file, matching the application identity against the installed app.
4. **Application upon receiving a URL:** checks host, scheme, path, and parameters before routing internally or processing the callback.

```mermaid
sequenceDiagram
    participant App as Mobile App
    participant OS as Operating System
    participant Web as Domain Server
    participant User as User
    App->>OS: Declare host to associate
    OS->>Web: GET association file over HTTPS
    Web-->>OS: assetlinks.json or AASA
    OS->>OS: Match host and app identity
    OS-->>App: Record link verification status
    User->>OS: Open HTTPS URL belonging to host
    OS->>OS: Select verified app or browser
    OS-->>App: Deliver URL to app if appropriate
    App->>App: Validate URL and transaction before processing
```

Association files are typically public data. They do not contain client secrets, private keys, access tokens, or refresh tokens. Security derives from the domain server being controlled, valid TLS, accurate association contents, and the OS verifying the application's identity.

## Android App Links and Digital Asset Links

### The `assetlinks.json` File

Android App Links use Digital Asset Links to associate a website with an Android app. For host `links.example.com`, the file is typically served at:

```text
https://links.example.com/.well-known/assetlinks.json
```

Example content:

```json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.mobile",
      "sha256_cert_fingerprints": [
        "12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF"
      ]
    }
  }
]
```

These values are illustrative placeholders. The file must contain the package name and SHA-256 fingerprint of the certificate actually signing the release application. The `delegate_permission/common.handle_all_urls` relation indicates the website authorizes the app to handle matching URLs on the host.

### Declaring the Host in the Android App

The app declares an intent filter for HTTPS URLs and enables automatic verification. Conceptual configuration example:

```xml
<intent-filter android:autoVerify="true">
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data
        android:scheme="https"
        android:host="links.example.com"
        android:pathPrefix="/mobile/" />
</intent-filter>
```

The host in the intent filter must match the host published by the website. Paths should be scoped as needed, such as `/mobile/` or `/oauth/callback`, rather than letting the app handle all paths unnecessarily.

### Verifying Package Name and Signing Certificate

Three pieces of information must align:

- `package_name` in `assetlinks.json` must match the application ID/package of the installed app build on the device.
- `sha256_cert_fingerprints` must match the certificate signing the APK distributed to users.
- The host in the intent filter must exactly match the host serving the association file.

If the app is distributed via Google Play App Signing, the certificate signing the APK downloaded by users may differ from the upload certificate the development team uses to upload builds to Play Console. Obtain the fingerprint of the actual app signing certificate for the release build. If multiple certificates are valid due to signing workflows or rotation, declare only the fingerprints that are genuinely needed and still trusted.

Do not place debug fingerprints into production configuration just to make debug builds pass verification. Separate domain/test configurations can be used for development environments. If the certificate changes, update the association file and check distribution/caching before releasing the new build.

## iOS Universal Links and Apple App Site Association

### The AASA File

iOS Universal Links use Apple App Site Association so a website can declare which apps are permitted to handle URLs. For host `links.example.com`, the file is typically served at:

```text
https://links.example.com/.well-known/apple-app-site-association
```

The file has no `.json` extension. The server must serve JSON content over HTTPS, must not require authentication, and should avoid redirecting to another host or path. Example:

```json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "ABCDE12345.com.example.mobile"
        ],
        "components": [
          {
            "/": "/mobile/*",
            "comment": "Mobile content links"
          },
          {
            "/": "/oauth/callback",
            "comment": "Mobile login callback"
          }
        ]
      }
    ]
  }
}
```

`ABCDE12345` is an illustrative application identifier prefix (often matching the Team ID in modern setups); use the exact prefix bound to the app and its provisioning/signing configuration. The `com.example.mobile` portion must match the bundle identifier. Never copy placeholders into production.

Some legacy AASA configurations use `appID` and `paths` fields; the `appIDs` and `components` structure is the modern format. Use a structure supported by the OS and consistent with the app configuration.

### Associated Domains Entitlement

The iOS app declares the Associated Domains entitlement, for example:

```text
applinks:links.example.com
```

The host must match where the AASA file is served. If the app needs multiple hosts, each host must be declared and have an appropriate association. Do not assume declaring `example.com` automatically verifies all subdomains such as `login.example.com` or `links.example.com`.

### Matching the Application Identifier

Values in the AASA file must match the actual app:

- The application identifier prefix must match the prefix in the signing/provisioning profile.
- The bundle identifier must match the app's bundle ID.
- The host in Associated Domains must match the host serving the AASA.
- Paths/components should allow only URLs the app actually handles.

If the Team ID, prefix, bundle ID, or host mismatches, the OS may fail to verify the link. Never use AASA to declare secrets; anyone accessing the well-known URL can read its contents.

## Verifying Association Files on the Server

You can check the endpoints using a browser or HTTP tools. Example:

```bash
curl -i https://links.example.com/.well-known/assetlinks.json
curl -i https://links.example.com/.well-known/apple-app-site-association
```

When checking, confirm:

1. The endpoint returns HTTP `200` with the correct content, not an HTML error page or login page.
2. The TLS certificate is valid, the hostname matches, and the certificate chain is trusted.
3. There are no unexpected redirects; especially avoid redirects to another host or authentication prompts.
4. The body is valid JSON matching the platform schema.
5. `Content-Type` is appropriate for JSON; for AASA, configuring `application/json` is common practice.
6. CDNs, WAFs, reverse proxies, and caches do not serve stale versions or different contents across regions.
7. The file contains no unexpected packages, fingerprints, application identifiers, or paths.

Do not test the endpoint by sending client secrets, access tokens, or login cookies. Association files are public resources requiring no credentials.

## Checking Verification Status on the Device

HTTP 200 and valid JSON only prove the file can be downloaded; they do not prove the OS accepted the link for the installed app. Verify both sides:

**On Android:**

- Check that the manifest declares `https`, the host, and `android:autoVerify="true"` properly.
- Verify the package name and signing certificate fingerprint of the actual installed build.
- Check domain verification status with the OS tool appropriate for the Android version, such as `pm get-app-links` on supported devices.
- Try opening the URL from another app or browser and confirm the right app is selected.
- Check user settings for opening supported links; users can alter link-opening preferences on some Android versions.

**On iOS:**

- Confirm the Associated Domains entitlement is present in the release-signed build.
- Verify the AASA has the right application identifier and paths/components.
- Install the properly signed app and test opening the Universal Link from another app, Mail, or Messages.
- Inspect system logs and Universal Links diagnostic tools when needed; note that the OS may cache association results.
- Test on a real device with a distribution build, not solely on simulator configs or debug builds.

If a link opens in the browser instead of the app, inspect host, path, association file, signing identity, entitlement/manifest, verification state, and cache in order. Never try to fix it by opening up all paths or adding every certificate without identifying the root cause.

## Subdomains and Multiple Environments

Domain association is bound to a specific host. If the app uses these hosts:

```text
login.example.com
links.example.com
staging.example.net
```

check the association for each host declared by the app. Having a valid file on the root domain does not implicitly verify all subdomains.

Keep clearly separated:

- Production hosts and production signing identities.
- Staging/test hosts and test environment signing identities.
- Hosts serving public content and hosts receiving OAuth callbacks.

Do not let a staging domain permit a debug app build to handle production callbacks. Do not share overly broad association configurations across apps with different trust boundaries.

## Domain Association in Mobile OAuth 2.0/OIDC

For native apps, OAuth 2.0 recommends using an external user-agent for authorization requests, usually the system browser or an OS-managed browser session. Do not collect user passwords inside an app-controlled embedded WebView.

A typical flow:

1. The app generates `state`, OIDC `nonce` if using OIDC, and PKCE `code_verifier`.
2. The app opens the authorization endpoint in an external user-agent using the Authorization Code Flow and `code_challenge`.
3. The authorization server authenticates the user and redirects to the registered HTTPS redirect URI.
4. The OS uses verified App Links/Universal Links to route the callback to the legitimate app if configuration and device state permit.
5. The app checks `state`, extracts the authorization code, and sends the code with `code_verifier` to the token endpoint.
6. If using OIDC, the app verifies the ID token, including signature, issuer, audience, expiration, and `nonce`.
7. Only then does the app establish the local login session.

Example redirect URI:

```text
https://login.example.com/mobile/callback
```

For the flow to be secure, all of the following are required together:

- The authorization server registers the client's exact redirect URI.
- The domain `login.example.com` publishes an association for the legitimate mobile app.
- The app handles callbacks only on the defined host/path.
- `state` is verified to defend against forged callbacks/CSRF.
- PKCE is used to bind the authorization code to the app-initiated transaction.
- OIDC `nonce` is verified in the ID token when a `nonce` was sent.

Domain association does not replace the redirect URI allowlist at the authorization server. A registered redirect URI also does not replace association verification on the device.

## Why Are HTTPS Claimed Links Better Than Custom URI Schemes?

A custom URI scheme such as `myapp://callback` can be registered by another app on the device. When multiple apps declare the same scheme, the OS or user may pick the wrong app, creating an opportunity to intercept the authorization response.

Claimed HTTPS redirect URIs combined with App Links/Universal Links bind the host to the app authorized by the website. Even so, the app still needs PKCE and `state` because domain association does not prove the current callback request belongs to the right OAuth transaction.

If environmental or provider constraints force using a private-use URI scheme, follow OAuth native app guidance, use PKCE, verify `state`, and do not embed secrets in the app. Avoid predictable schemes or generic schemes likely to conflict with other apps.

## Validating Callbacks Inside the App

After the OS delivers a URL to the app, the app must validate the URL before using any parameters:

- Scheme must be `https` if the registered redirect URI is HTTPS.
- Host must match the configured callback host.
- Path must match the registered callback endpoint.
- Reject URLs containing `userinfo`, lookalike hosts, or unexpected ports or paths.
- Accept only expected OAuth/OIDC parameters; reject or ignore undefined parameters per policy.
- `state` must match an unexpired transaction and be used only once.
- The authorization code must be exchanged only at the right issuer's token endpoint using the transaction's PKCE verifier.
- Never write codes, tokens, or verifiers to logs, analytics, or crash reports.

Never automatically navigate to an arbitrary URL taken from callback parameters like `return_to`, `continue`, or `redirect`. If you need to return to a specific in-app screen, save a validated internal route before starting the authorization flow and restore that route after a valid callback.

## Troubleshooting Common Failure Scenarios

| Symptom | Possible cause | What to check |
|---|---|---|
| URL always opens in the browser | Association unverified, host/path mismatch, or user chose browser opening. | Check the association file, app config, and domain verification status on the device. |
| Android App Links not verified | Wrong package name or fingerprint; endpoint errors/redirects; wrong host in intent filter. | Compare app signing certificate, `assetlinks.json`, manifest, and system output. |
| iOS Universal Links not working | Wrong AASA identifier/path, missing entitlement, or undeclared host. | Check AASA, application identifier, Associated Domains, and system logs. |
| Only debug build works | Association contains only debug certificate, or debug entitlement/identifier differs from release. | Check release-signed build and separate production configuration. |
| Only one subdomain works | Association configured on a different host. | Check each host and its corresponding entitlement/manifest. |
| Callback opens the right app but login fails | `state`, PKCE verifier, redirect URI, or issuer mismatch. | Check transaction state, code exchange, and client configuration. |
| Links worked previously but broke after deployment | CDN/cache or association file changed while OS retains cached result. | Inspect responses across all edges, cache policy, and device verification status. |
| App receives unexpected URLs | Intent filter/components too broad or app does not validate URLs. | Restrict host/path and validate URLs before handling. |

Never fix failures by skipping `state` checks, dropping PKCE, accepting any host, or automatically handling all HTTPS URLs. When association fails, letting the URL open on the web via a safe fallback is preferable to routing a login callback through an unverified app.

## Example Pre-Release Link Verification

An organization releases app `com.example.employee` on Android and `com.example.employee` on iOS. Both use the callback:

```text
https://login.example.com/mobile/callback
```

The release team performs:

1. Registers this exact redirect URI with the authorization server for the mobile client.
2. Publishes `assetlinks.json` on `login.example.com` with the package name and fingerprint of the production Android app signing certificate.
3. Declares the HTTPS intent filter for the exact host and `/mobile/callback` or an appropriate path prefix.
4. Publishes AASA on the same host with the exact application identifier and the `/mobile/callback` component.
5. Adds `applinks:login.example.com` to the Associated Domains entitlement of the release-signed iOS build.
6. Tests both endpoints over HTTPS from external networks, confirming JSON and responses have no redirects or authentication prompts.
7. Installs release builds on real devices, checks verification status, and tests opening the callback URL.
8. Runs the Authorization Code Flow with PKCE; confirms the app checks `state`, exchanges the code with the verifier, and verifies the ID token.
9. Tests URLs with wrong hosts/paths and callbacks with invalid `state`; the app must reject processing the transaction.

Testing must cover the server, app configuration, and on-device behavior. Simply seeing the association file on the web is not enough to conclude the mobile OAuth flow is secure.

## Common Security Mistakes

| Mistake | Risk | Proper design |
|---|---|---|
| Treating domain association as user authentication | A verified link does not prove the person opening the link owns the account. | Still run OIDC authentication and validate the ID token. |
| Treating domain association as a substitute for redirect URI registration | The authorization server could send codes to unauthorized URIs if misconfigured. | Register exact redirect URIs at the authorization server. |
| Skipping PKCE because an HTTPS App Link is used | Authorization codes can still leak via other paths. | Use Authorization Code Flow with PKCE for native apps. |
| Skipping `state` checks because the OS verified the app | Forged callbacks or callbacks from other transactions can still be accepted. | Check `state` per transaction and enforce single use. |
| Using an uncontrolled custom scheme | Another app can register the scheme and intercept callbacks. | Prefer claimed HTTPS App Links/Universal Links. |
| Putting debug certificates in production associations | Debug builds could be authorized by the production website to handle links. | Separate environments and publish only necessary release certificates. |
| Declaring unnecessary paths/hosts | The app can receive URLs outside its intended scope. | Scope hosts and paths to actual functionality. |
| Trusting every URL the app receives | Malicious deep links can trigger unsafe routes or redirects. | Check scheme, host, path, parameters, and transaction state. |
| Allowing arbitrary redirects after callback | Can create open redirects or phishing. | Restore only internal routes validated prior to the flow. |
| Letting the association file be mis-cached | Devices may use stale associations or verify inconsistently. | Control CDN/caching and verify after every change. |

## Domain-to-App Link Verification Checklist

- Is the callback domain controlled by the organization?
- Is the association endpoint served over HTTPS with a valid certificate?
- Does `assetlinks.json` have the right package name and SHA-256 fingerprint of the release signing certificate?
- Does AASA have the right application identifier prefix, bundle ID, and components/paths?
- Does the Android manifest declare the right host/path and `android:autoVerify`?
- Does the iOS build include the Associated Domains entitlement for every required host?
- Does each subdomain have its own proper association?
- Do association files return HTTP 200, valid JSON, no login prompts, and no redirects?
- Do CDNs/WAFs serve the exact same content across all regions?
- Are signing identities and hosts cleanly separated across debug, staging, and production?
- Has verification status been checked on real devices and release builds?
- Is the OAuth redirect URI registered accurately at the authorization server?
- Does the native app use an external user-agent, Authorization Code Flow, and PKCE?
- Does callback handling check host/path, `state`, PKCE, and OIDC `nonce` when applicable?
- Are tokens, codes, verifiers, and secrets excluded from logs/URLs/telemetry?

## Self-Check

1. What problem does domain association solve when an app opens an HTTPS URL?
2. Which file, host path, and app details do Android App Links use?
3. Why must the fingerprint in `assetlinks.json` match the release signing certificate rather than just the upload certificate?
4. How do iOS Universal Links use AASA and the Associated Domains entitlement?
5. Why must every subdomain in use be verified individually?
6. How does domain association differ from OAuth redirect URI registration?
7. Why does a native app still need `state` and PKCE after a callback has been routed to the right app?
8. What checks should be performed when a URL opens in the browser instead of the app?
9. Why should custom URI schemes not be the first choice when claimed HTTPS links can be used?
10. Can an association file contain a client secret or token? Why or why not?

Domain association establishes a verifiable link between a domain and a mobile application. Verify the exact host, association file, and signing identity on each platform; restrict the paths the app accepts; and keep OAuth/OIDC protections intact—exact redirect URIs, `state`, PKCE, and ID token validation. Only when website config, app config, OS verification, and the authorization transaction are all valid should a mobile callback be processed as part of a trusted login session.
