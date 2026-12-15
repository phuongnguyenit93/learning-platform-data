# Deploying themes and post-upgrade verification

## 1. Themes are a release component of the authentication system

A Keycloak theme comprises templates, messages, and browser assets. It can alter how users sign in, complete MFA, recover accounts, or read action emails.

Therefore, theme deployment requires versioning, test evidence, and a rollback path. Copying a CSS file onto one node and seeing the initial page look right does not prove the release is complete.

Two distinct changes must be managed:

| Change | Content |
| --- | --- |
| Artifact distribution | Delivering exact theme files to request-serving instances |
| Theme selection | Configuring the realm or component to use the right theme name and type |

An artifact sitting on the server is not automatically used by a realm. Conversely, realm configuration pointing to a theme name absent from some nodes causes intermittent errors.

This lesson covers theme releasing and post-upgrade compatibility verification for Keycloak, independent of application frameworks.

## 2. Document the compatibility contract

Every theme release should record the exact conditions under which it was tested:

```text
Theme name and version
Theme types: login, email, or other supported types
Tested Keycloak version
Parent and inherited resources
Overridden templates or fragments
Supported locales
External resources or services, if any
Packaging and distribution method
```

Parent names such as `keycloak` or `keycloak.v2` must match the theme type and distribution. Never assume parents, CSS selectors, or template variables stay stable across all versions.

Login, email, Account Console, and Admin Console have different structures and customization models across generations. Testing a login theme does not prove another theme type is compatible.

Pin a clearly identified base image or distribution version. An artifact built against an unpinned version is difficult to reproduce when bugs surface.

## 3. Two common asset distribution methods

### Theme directory

Illustrative structure:

```text
<KEYCLOAK_HOME>/themes/acme-r12/
  login/
    theme.properties
    resources/
      css/
        brand.css
      img/
        logo.svg
    messages/
      messages_vi.properties
```

Directories can be baked into an image or distributed via a versioned mount with appropriate permissions. Exact paths depend on the distribution and deployment model.

### Theme resource archive

Keycloak also supports packaging themes as a supported archive. A common structure looks like:

```text
META-INF/
  keycloak-themes.json
theme/
  acme-r12/
    login/
      theme.properties
      resources/
      messages/
```

Example metadata for an artifact providing only a login theme:

```json
{
  "themes": [
    {
      "name": "acme-r12",
      "types": ["login"]
    }
  ]
}
```

Archives using this mechanism are typically distributed as resource `.jar` files; this does not require writing Java application code. Follow your version's packaging structure and place the artifact in the supported providers location.

For servers running from optimized images, run the distribution's build or preparation step when adding provider artifacts. Do not assume copying into a running container is always enough for the server to discover and use it properly.

Choose a distribution method suited to your operations workflow while keeping the same principles: identifiable, reproducible artifacts consistent across all nodes.

## 4. Validate artifacts before deployment

A release check should verify:

- Theme names, types, and metadata match the file structure.
- The parent exists in the target Keycloak version.
- Referenced files actually exist with matching letter casing.
- Message bundles have proper encoding and placeholders.
- Style or script lists do not unintentionally drop required base assets.
- No client secrets, tokens, private keys, environment config files, or sensitive test data exist inside the artifact.
- Overridden templates have tracked origins and diffs.
- Read and write permissions match the Keycloak runtime process.

Theme assets delivered to browsers are not secret stores. At the same time, server-processed templates are trusted deployment code; never accept arbitrary templates from customers and treat them like harmless images or CSS.

Store checksums or artifact identifiers in release notes to verify running files against tested ones. Do not rely solely on filenames if the same name can be overwritten repeatedly.

## 5. Prefer immutable images or artifacts

Editing directly inside running containers produces irreproducible state:

```text
Node A has a manual edit
Node B has the old artifact
A newly scaled node boots from the image without the edit
```

Instead, build releases with themes baked into the image or pull from a versioned artifact source. After deployment, you can verify which instance runs which artifact.

A directory mount does not automatically make contents immutable. If a mounted source is edited in place, nodes may read at different times or hold divergent caches. Control versioning, write permissions, and update strategies.

Never let an application process or public upload endpoint arbitrarily modify production themes. Theme changes should go through a controlled release pipeline.

## 6. Two-phase rollout on clusters

A workable sequence:

```mermaid
flowchart LR
    BUILD[Build artifact and test] --> DIST[Distribute to all required nodes]
    DIST --> CHECK[Confirm theme name and assets available]
    CHECK --> SELECT[Select theme on staging or canary realm]
    SELECT --> SMOKE[Test real flows]
    SMOKE --> ROLLOUT[Apply to target scope]
    ROLLOUT --> WATCH[Monitor and keep rollback path]
```

Before switching a realm's theme selection, ensure all instances that can receive traffic hold the required assets. Realm configuration is typically shared data, whereas theme files can be node-local.

If you update one node and switch the realm immediately, load-balanced requests may succeed or fail depending on which node serves them.

A versioned theme name like `acme-r12` separates new assets from old ones. Keep the previous version during transition windows if open pages, caches, or rollback paths still depend on it.

Rolling out themes smoothly does not imply every server version supports mixed-version rolling upgrades. Running mixed Keycloak versions depends on product upgrade support, schemas, and procedures.

## 7. Select the theme by type and read back configuration

A realm can have separate selections for login and email per supported capabilities. Selecting a login theme does not change the email theme or other interfaces automatically.

Updates can use the Admin Console or Admin REST API per your version's contract. Configuration fields may include names like `loginTheme` and `emailTheme` in the corresponding representation.

When automating:

1. Verify the target realm and environment.
2. Read the current selection and save details needed for rollback.
3. Modify only the fields you intend to manage.
4. Read the configuration back to confirm the saved name.
5. Start a fresh authentication transaction to verify the effective theme.

Do not submit an unchecked full-realm representation just to update one theme field. Updates must preserve out-of-scope configuration per endpoint semantics.

A page resembling the default theme could be fallback, caching, or an ineffective selection; never conclude deployment succeeded merely because the page opens.

## 8. Caching has multiple layers

| Layer | Data that may be cached |
| --- | --- |
| Keycloak | Themes, templates, and assets per configuration |
| Reverse proxy or CDN | Static asset responses |
| Browser | CSS, JavaScript, fonts, images, and cacheable responses |

Clearing cache at one layer does not automatically purge other layers. “Clear cache and retry” must specify which cache and scope.

In development, tune caches using version-appropriate flags to speed up edit loops. In production, align cache policies with asset versioning; never carry dev debug or cache-disable flags into operational defaults.

When using content-hashed filenames or versioned rolling theme mechanisms, confirm templates and configurations reference the updated assets. Renaming a file without updating references does not solve caching.

Do not append random query strings to every URL as a substitute for release management. Track which assets changed and which versions must still be retained.

## 9. Resource URLs, proxies, and Content Security Policy

Reference assets using mechanisms provided by the theme engine and parent rather than hardcoding internal resource paths observed on one node.

For instance, a login template may reference assets via provided resource variables:

```ftl
${url.resourcesPath}/css/brand.css
```

Use proper template context and escaping. In `theme.properties`, style properties follow their own resolution rules; do not mix syntaxes across the two.

Test behind the real public address and reverse proxy:

- Scheme and hostname never point to internal addresses.
- Path prefixes are handled accurately.
- CSS, scripts, fonts, and images return proper content and MIME types.
- No mixed content warnings occur.
- Content Security Policy does not block required dependencies.
- CORS or CDN rules, if present, are properly scoped.

Do not broaden Content Security Policy widely to mask an improperly designed script. On login pages, external dependencies also affect privacy and availability of the authentication flow.

## 10. Check template compatibility after upgrades

Keycloak upgrades can change parents, template variables, markup, CSS classes, scripts, or introduce new screens. Unmodified files inherit from the new parent automatically, whereas overridden files require individual review.

Comparison workflow:

```text
Old parent
    + retained custom delta
    compared against
New parent
```

For each overridden file, determine:

- Which customizations are still required?
- What contracts, fields, or conditions changed upstream?
- Can the override be dropped to return to inheritance?
- Are old scripts or selectors now incompatible?
- Are there new accessibility attributes or authentication methods to preserve?

Do not merely check whether a page renders without exceptions. An outdated template may still render while omitting fields or conditions needed by an uncommon flow.

Keep dynamic form actions, transaction data, and components needed by authentication methods intact. Never quick-fix by deleting conditions or hidden fields without understanding their role.

## 11. Server and theme verification matrix

Build a compatibility matrix:

| Server | Theme | Purpose |
| --- | --- | --- |
| Current version | Current theme | Pre-change baseline |
| Target version | Candidate theme | Release target to validate |
| Target version | Fallback theme | Verify theme rollback path if planned |
| Coexisting versions serving traffic, if supported | Matching artifacts | Validate real transition window |

An old theme is not automatically compatible with a new server simply because the parent name still exists. If rollback involves switching back to an old theme, that old theme must be tested on the running server.

Theme rollback and server rollback are separate concerns. Switching themes does not normally require restoring the database; reverting a server after schema changes must follow supported upgrade and recovery plans.

Never treat an unrehearsed rollback procedure as proof that a change can be reverted safely.

## 12. Functional testing across supported flows

| Group | Cases to cover |
| --- | --- |
| Login | Success, wrong credentials, account disallowed by policy |
| MFA | OTP, passkeys, WebAuthn, or active methods |
| Required actions | Password update, email verification, configured profile updates |
| IdP federation | Selector buttons, redirects, callbacks, and upstream errors |
| Organizations if used | Identification step, context selection, and insufficient membership errors |
| Sessions | Expiration, back button, restarting, and logout |
| Languages | Vietnamese, fallback locale, placeholders, and special characters |
| Accessibility | Labels, focus, keyboard navigation, error messages, and screen readers |
| Devices | Small screens, zoom, and supported display modes |

Visual diff screenshots help verify layout but do not replace interactive testing. Complete real steps and confirm form submissions succeed rather than only fetching URLs and inspecting HTML.

When changing email themes, separately test HTML and plain-text bodies, action links, public hostnames, locales, and blocked-image rendering. Keep links containing sensitive data out of unprotected test logs or artifacts.

## 13. Post-deployment smoke tests

A short smoke suite should confirm:

1. The realm selects the expected theme name and type.
2. Requests via public URLs fetch required assets.
3. No related template or script errors appear in server logs or browsers.
4. Sign-in with a test account completes.
5. An error state renders clearly with a valid path forward.
6. A key MFA step or required action works.
7. Core localization and keyboard focus remain intact.
8. Nodes actually serve the same tested build.

For changes impacting `master` or administrative sign-in paths, verify an alternative admin and recovery path beforehand. A broken login theme can block operators from signing in even while the server runs normally.

Do not apply ad-hoc manual patches on one node during verification and leave nodes out of sync. If fixes are needed, build a new artifact and re-run the appropriate checks.

## 14. Diagnosing common failures

| Symptom | Where to check |
| --- | --- |
| Theme missing from selector | Name, type, archive structure, distribution path, and server build/prep step |
| Page falls back to base look or differs from expectations | Realm selection, fallback, parent, and caches |
| Assets return `404` | Path, letter casing, missing packaged files, and public URL |
| CSS loads but baseline layout breaks | Stylesheet list replaced inherited values or targeted wrong parent |
| Works intermittently | Divergent artifacts across nodes, caches, or routing |
| Template variable errors after upgrade | Stale overridden template incompatible with new context |
| First page works, yet OTP or reset breaks | Testing missed shared fragments or downstream templates |
| Broken Vietnamese diacritics or raw keys shown | Encoding, message bundles, locale, and placeholders |
| Browser blocks scripts | CSP, asset origin, or unsuitable dependency |
| Sign-in fails to complete despite clean visuals | Form action, fields, scripts, or transaction data altered incorrectly |

Investigate using specific requests, serving node, artifact version, and relevant logs. Never record tokens, passwords, OTPs, assertions, or full callback URLs in bug reports.

Do not treat disabling CSP, skipping checks, or hiding error notices as fixes for an incompatible theme.

## 15. Scope-based rollback

Define rollback triggers beforehand: inability to complete sign-in, a critical MFA method failing, rising template errors, or unusable required controls.

A theme rollback path might follow:

```text
Halt rollout expansion
Identify prior artifact and theme selection
Switch realm back to a theme tested on the current server
Address scoped cache layers per plan
Re-run smoke tests
Monitor behavior and record results
```

Retain prior artifacts long enough per plan so rollback paths stay viable and open pages do not lose assets.

If the failure originates from a new server release or schema changes, switching themes alone may not suffice. Follow prepared server and data recovery procedures rather than assuming simply restarting an old image will work.

After rolling back, fix the defective build in source and the release pipeline. Never leave a manual hotfix as an unversioned operational state.

## 16. Minimal release record

A useful record includes:

| Field | Purpose |
| --- | --- |
| Theme name, artifact, and checksum | Identify exact running contents |
| Tested Keycloak and parent versions | Capture compatibility contract |
| Target realm and theme types | Bound change scope |
| Pre- and post-release test results | Evidenced functional and UI validation |
| Cache and transition strategy | Explain multi-node rollout behavior |
| Fallback version and rollback triggers | Clear action plan if failures occur |
| Owner | Ongoing maintenance across future upgrades |

Theme deployment is complete when artifacts are consistent, selections match, and critical authentication flows are verified over real access paths. Versioned pipelines, controlled inheritance, and post-upgrade verification keep brand styling aligned with identity system reliability.