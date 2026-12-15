# CSS, static resources, and UI caching

A Keycloak UI change passes through several steps: files are packaged, the server locates the right theme, HTML references the resources, the browser fetches CSS, and CSS styles the elements. Caching can appear at multiple points in this chain. Therefore, seeing an old UI is not enough to conclude the browser is holding stale cache.

This lesson covers organizing CSS and static resources, preserving inheritance, separating cache layers, and diagnosing by evidence. Examples use a hypothetical theme `minhhoa` for a shared identity system, independent of any integrating application's language or framework.

## 1. Understand the path from a CSS file to the UI

The path of a change can be visualized as follows:

```mermaid
flowchart LR
    A[Deployed theme package] --> B[Keycloak selects theme and generates HTML]
    B --> C[HTML references CSS, images, fonts]
    C --> D[Proxy or CDN if present]
    D --> E[Browser and local cache]
    E --> F[Parse CSS and compute styles]
```

Each step has distinct failure modes:

| Symptom | Question to check first |
| --- | --- |
| No request made for the new file | Does HTML reference that file? Are the theme and type right? |
| Request returns 404 | Does the resource exist at the exact path, on the right node, and in the right package? |
| Request succeeds but returns HTML | Is a redirect, error page, or proxy rule intercepting the path? |
| Correct new CSS received, yet page unchanged | Does the selector match, and does the declaration win in the cascade? |
| Old CSS received on some loads | Do caches or deployed versions differ across nodes? |
| Page updates, yet background image stays old | Are CSS and images versioned separately? |

Thinking this way avoids repeating an undirected cycle like clearing caches, restarting, and tweaking CSS again. Identify which step is wrong before choosing a fix.

## 2. Place resources in the right theme type

An illustrative structure:

```text
themes/
└── minhhoa/
    └── login/
        ├── theme.properties
        └── resources/
            ├── css/
            │   └── brand-r17.css
            ├── img/
            │   └── background-r17.webp
            └── fonts/
                └── brand-regular.woff2
```

In this layout, `minhhoa` is the theme name, `login` is the theme type, and `resources` holds that type's assets. Actual files must correspond to references in CSS; a directory tree only shows organization and does not create images or fonts.

A package can provide multiple theme types. Do not assume assets placed under login automatically appear in account or email. Determine each consumer, inheritance setup, or appropriate common-resource mechanism.

Keycloak's guide specifies placing stylesheets in `<THEME TYPE>/resources/css`, images in `resources/img`, and declaring the stylesheet list via the `styles` property. Entries in the list are space-separated. [Keycloak: Working with themes](https://www.keycloak.org/ui-customization/themes#_add_a_stylesheet_to_a_theme)

Name files to distinguish custom assets from parent assets. If adding branding, a name like `brand-r17.css` is easier to track than naming it `styles.css` and unintentionally replacing the parent file at the same path. Replacement can be intentional, but it must be recognized and documented.

Also preserve exact casing in filenames and paths. A project created on a case-insensitive filesystem may only surface mismatches after moving to another deployment environment.

## 3. Preserve CSS inheritance and ordering intentionally

Declaring `styles` in a child theme does not automatically append a file to all parent stylesheets. When defining a new list, retain the needed parent stylesheets and place custom files in the right order.

The example below applies to an environment with the `keycloak.v2` parent login theme and matching resource layout:

```properties
# themes/minhhoa/login/theme.properties
parent=keycloak.v2
styles=css/styles.css css/brand-r17.css
```

In Keycloak 26.4.7 source, `keycloak.v2` uses the `css/styles.css` stylesheet; the example above retains it before the additional file. This example is tied to a specific source version to illustrate the concept, not a claim that the parent name and CSS filename apply to all versions. [keycloak.v2 login theme configuration at 26.4.7](https://raw.githubusercontent.com/keycloak/keycloak/26.4.7/themes/src/main/resources/theme/keycloak.v2/login/theme.properties)

When changing parent themes or upgrading, review those dependencies. Copying a CSS list from a guide written for another theme can break layouts, drop fonts, or alter application order.

A simple additive file might contain:

```css
/* brand-r17.css: illustrative theme-specific declarations */
body {
  font-family: system-ui, sans-serif;
  background-image: url("../img/background-r17.webp");
}

:focus-visible {
  outline: 3px solid #005a9c;
  outline-offset: 3px;
}
```

This example only demonstrates syntax and relative path relationships. Inspect actual rendering to see whether another element covers the background image, whether controls inherit the font, and whether the focus outline has enough contrast against active backgrounds.

Placing a custom file after parent files handles some cases, but does not guarantee every rule wins. The cascade also considers importance, layers, and specificity; source order only resolves ties when earlier criteria match. Inspect computed styles in browser dev tools before raising specificity or adding `!important`. [W3C: CSS Cascading and Inheritance](https://www.w3.org/TR/css-cascade-5/#cascade-sort)

Do not edit bundled distribution themes directly just for quick tests. If changes live outside a versioned custom package, comparing and reproducing them later becomes harder—especially when nodes diverge.

## 4. Distinguish paths in CSS, web pages, and emails

In an external stylesheet, relative URLs for images or fonts resolve relative to that stylesheet's URL. With the layout above, `../img/background-r17.webp` moves from `css` to the sibling `img` directory.

That is why you should check final resource URLs in the Network tab rather than reading paths only in source. A CSS file can load cleanly while still referencing a broken image path. Likewise, relocating CSS without updating relative URLs breaks dependent assets.

In Keycloak web templates, resource variables build context-appropriate paths. For emails, absolute URLs are required because mail clients lack a web page's base path context. Official guidance illustrates email images using `url.resourcesUrl` or `url.resourcesCommonUrl`. [Keycloak theme image resources guide](https://github.com/keycloak/keycloak/blob/main/docs/guides/ui-customization/themes.adoc)

Example in an appropriate email template:

```html
<img src="${url.resourcesUrl}/img/logo.png" alt="Service name">
```

This is a server-processed template expression, not static HTML to copy verbatim into an arbitrary mailer.

Avoid hardcoding resource URLs copied from a single visit. Parts of the URL can depend on deployment paths, theme types, or versioning mechanisms. Copying from the Network tab helps diagnostics, but does not produce a stable source reference.

For external fonts, images, and scripts, account for load failures and browser policy restrictions. A request blocked by CSP will not be fixed by clearing cache. Adding external origins just to mirror homepage effects also increases login-page dependencies.

## 5. Separate caching layers

“UI cache” is not a single store. An architecture may have the following layers; proxies or CDNs exist only if your environment actually uses them.

| Layer | What may be retained | When to suspect it |
| --- | --- | --- |
| Keycloak theme cache | Loaded or resolved theme metadata | Theme config changed, yet generated pages do not reflect it |
| Keycloak template cache | Templates used during rendering | Page structure changed in source, yet returned HTML stays the same |
| Server compressed-asset cache | Pre-compressed assets served to clients | Source and served bytes mismatch after package swap |
| Proxy or CDN cache | HTTP responses per configured rules | An intermediate layer keeps serving an old version |
| Browser cache | Downloaded or revalidated assets | One machine sees different content from another hitting the same server path |

This is a diagnostic map, not a claim that all caches share identical mechanics or lifecycles. Check your active Keycloak version and infrastructure for actual configuration details.

Also distinguish theme cache from session, user, or business-data caches. A stale logo is never a reason to purge everyone's login sessions. Choose remediation scoped precisely to the verified faulty component.

A hard reload can check browser cache, but cannot replace deploying the right package on the server. Restarting one node also does not force browsers or intermediary layers to forget previously received CSS.

## 6. Read HTTP caching via headers and response codes

When diagnosing, inspect both response bodies and headers. Several HTTP concepts must be distinguished:

| Directive | General meaning |
| --- | --- |
| `max-age` | Duration a response is considered fresh under cache rules |
| `no-cache` | Allows storage, but requires revalidation before reuse per rules |
| `no-store` | Instructs caches not to store the response |
| `private` | Restricts storage to private caches; not a ban on all caching |

The name `no-cache` is easily misread as “do not store.” Specific rules belong to HTTP caching standards. [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)

Conditional requests can use `ETag` or modification timestamps to verify freshness. On receiving `304 Not Modified`, the browser may reuse cached bytes; this is not a response carrying full new CSS. Inspect conditional requests and active bytes rather than treating `304` as a failed load. [RFC 9110: Conditional Requests and 304](https://www.rfc-editor.org/rfc/rfc9110.html#name-304-not-modified)

The example below illustrates static asset headers from a hypothetical system, not a guarantee of Keycloak's default headers:

```http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=3600
ETag: "brand-r17-a1b2"
```

If content at the same URL changes while cached responses remain fresh, some clients may continue using cached copies without asking the server. Therefore, URL design and cache policy must be designed together.

The `immutable` directive signals an asset will not change during its freshness lifetime. It fits when the system genuinely enforces that promise, typically alongside versioned paths or content hashes. Attaching `immutable` while overwriting bytes at the same URL breaks the release strategy's assumptions. [RFC 8246: HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246.html)

Do not apply a blanket public caching rule across the entire identity server merely to load CSS faster. Transactional HTML pages and account-data responses must be evaluated separately; static-asset performance is no reason to overlook other responses' sensitivity.

## 7. Use development configuration for its intended purpose

During local theme development, related caches can be disabled temporarily to see edits quickly. Keycloak documentation publishes `static-max-age`, `cache-themes`, and `cache-templates` options under the theme group. Verify exact syntax against your installed version. [Red Hat build of Keycloak 26.6 theme guide](https://docs.redhat.com/en/documentation/red_hat_build_of_keycloak/26.6/html/ui_customization_guide/themes-)

Example on Windows, run from the installation directory in a prepared dev environment:

```powershell
.\bin\kc.bat start-dev --spi-theme--static-max-age=-1 --spi-theme--cache-themes=false --spi-theme--cache-templates=false
```

This illustrative command is not executed in this lesson. It is not a complete production configuration and does not replace other environment parameters.

The three options serve different purposes: preventing static assets from being treated as fresh, disabling theme caching, and disabling template caching for editing convenience. Do not assume disabling template cache alone forces browsers to reload all CSS.

When finishing development, remove editing overrides and apply production-appropriate cache settings. Record effective values in deployment records rather than relying on memory of which flags started the server last time.

During testing, DevTools' Disable cache option can help isolate one layer. However, it only assists diagnostics during the active session and does not prove real users will see the new version under normal caching policies.

## 8. Release assets with explicit versioning

Suppose release R17 updates both CSS and the background image. An illustrative layout is:

```text
R16: brand-r16.css  -> background-r16.webp
R17: brand-r17.css  -> background-r17.webp
```

R17's HTML must reference R17 CSS, and R17 CSS must reference the corresponding image. Renaming only the CSS while reusing the same URL for a modified image can leave updated pages showing the old image.

A build pipeline can generate content-hashed filenames, such as `brand.a1b2c3.css`. The hash must be generated by the build process and match actual references; manually typing a hash-like string provides no immutability guarantee.

In supported versions, the `contentHashPattern` property describes paths carrying content hashes. It does not automatically rename files or rewrite all references. When using it, verify its semantics and support in your target server version. [Theme properties in Keycloak documentation](https://www.keycloak.org/ui-customization/themes#_theme_properties)

In a multi-node cluster, matching theme names alone is insufficient. Every node capable of handling requests needs the same package version and compatible assets. A classic failure sequence:

1. Node A generates HTML referencing `brand-r17.css`.
2. The follow-up CSS request lands on node B.
3. Node B still holds R16 and returns `404` for the R17 file.

Browser cache is not the root cause of this chain. Fix deployment consistency or design an appropriate asset distribution strategy. Sticky sessions may mask symptoms, but do not prove packages across the cluster match.

Release planning must also account for open pages and already-sent emails. Do not delete old assets immediately upon changing configuration if active content may still reference them. When rolling back, revert both the package and corresponding configuration selections.

## 9. Diagnose stale UI in a short sequence

Use an unmistakably identifiable change, such as a CSS filename and a controlled declaration. Then follow this sequence:

**Step 1: confirm exact context.** Record the realm, theme type, entry application, and serving node or package version if observable. Account screens and login screens do not share every setting. Also inspect client-level overrides if your environment sets login themes per client.

**Step 2: inspect HTML and network requests.** Look for the expected CSS file in the request list. If no reference appears, inspect theme selection and stylesheet lists before troubleshooting image caches.

**Step 3: verify the actual response.** Check URL, status code, `Content-Type`, and body. A `200` returning an HTML error page is not a valid stylesheet. On `404`, verify filename, casing, path, and package version.

**Step 4: compare served bytes against the deployed package.** Use checksums or version markers in your pipeline rather than file timestamps alone. If new bytes reached the browser, investigate CSS; if old bytes arrived, isolate the layer serving them.

**Step 5: inspect computed styles.** Check the target element, matching rules, overridden declarations, and final values. The file may be current while selectors target old markup, another rule wins, or an image sits on a different layer.

**Step 6: isolate cache with evidence.** Compare normal loads against diagnostic loads with browser cache disabled; inspect intermediate layers if present; compare responses across nodes using sanctioned operational mechanisms. Apply remediation at the layer where evidence points.

**Step 7: retest under normal conditions.** Remove diagnostic flags and walk through the real journey. The goal is that users receive the right release without special browser workarounds.

When saving HAR files, screenshots, or reports, redact cookies, tokens, form inputs, and URLs containing sensitive transaction data. CSS diagnostics rarely require exposing such details.

## 10. Handle server-side caches with clear scope

Keycloak documentation mentions the `data/tmp/kc-gzip-cache` directory for compressed resource caching and clearing it in certain theme redeployment scenarios. This refers to a specific cache, not an instruction to delete the server's entire data directory. [Keycloak: Creating a theme](https://www.keycloak.org/ui-customization/themes#_creating_a_theme)

If operating on this cache, operational procedures must verify the exact install directory, node, and safe timing. Never run recursive deletes on guessed paths, and do not blindly add cache-wiping to every UI troubleshooting attempt without confirming relevance.

In multi-node clusters, distinguish “cleared on node A” from “no old assets remain anywhere in the system.” Intermediaries and browsers still have independent lifecycles. Document which component was touched and what evidence proves the root cause was resolved.

After remediation, observe both assets and functionality: do pages load all CSS, images, and fonts; do error states and MFA remain usable; do consoles have required assets? Cache optimization only matters when the interface still works properly.

## 11. Exercise and completion criteria

Suppose a deployment team updates `brand.css` at the same path across two nodes. A developer sees the new color with Disable cache enabled, while some users still see the old color. Meanwhile, some loads return `404` for a new background image.

Form separate hypotheses for each symptom instead of blaming everything on “browser cache.” Inspect CSS headers and bytes, package versions per node, the image URL inside CSS, and request routing across nodes. Seeing the new color on one machine with Disable cache does not explain missing-image errors on another node.

A complete analysis should include:

| Deliverable | Required content |
| --- | --- |
| Resource map | Which CSS HTML references, and which images/fonts CSS references |
| HTTP evidence | Status codes, relevant headers, and content identifiers with secrets redacted |
| Deployment map | Which package each node runs and whether all assets exist |
| Remediation | Targets the exact faulty layer and explains observed symptoms |
| Post-fix checks | Normal loads, multi-node consistency, auth flows, and rollback readiness |

Learners complete this lesson when they can separate three questions: was the resource requested, did the response carry the right version, and did CSS rules actually apply? With that clarity, caching can improve performance while UI releases remain reproducible, diagnosable, and recoverable.