# Source Maps: Understanding Built-to-Source Code Mapping During Debugging

A source map is a data file describing how positions in built JavaScript or CSS code correspond to positions in the original source files. Thanks to source maps, DevTools can display more readable code, set breakpoints against original source code, and map stack traces back to the lines written in the project.

In web applications, source maps are also a security consideration. If a map is published publicly and contains source content, visitors can inspect most of the source code before the bundler minified or transpiled it. A source map does not execute code by itself and does not replace any browser protection mechanism; the primary risk is typically information disclosure that the production build did not intend to expose publicly.

This lesson places source maps within the browser build and debugging workflow, explains the Source Map v3 structure, how DevTools loads maps, common map generation modes, how to manage maps in production, and verification procedures to prevent accidentally publishing internal source code.

## Learning Objectives

After this lesson, you can:

- Explain why bundlers, transpilers, and minifiers create the need for source maps.
- Describe how DevTools uses source maps to display source code, breakpoints, and stack traces.
- Identify the `sourceMappingURL` directive in JavaScript and CSS.
- Read the key fields in a JSON source map.
- Distinguish external, inline, hidden, and no-sources source maps.
- Understand how source maps can expose source code, directory structure, and deployment information.
- Distinguish hiding the path to a map from controlling access permissions to the map.
- Configure builds and release pipelines to keep source maps in appropriate locations.
- Inspect bundles, map URLs, CDNs, and production artifacts.
- Troubleshoot issues where DevTools fails to load or accurately map source maps.

## 1. Why Are Source Maps Needed?

Application source code typically goes through several steps before the browser executes it:

1. Developers write JavaScript, TypeScript, JSX, or CSS code.
2. Build tools may transpile newer syntax to compatible syntax, strip types, bundle modules, and optimize code.
3. Minifiers shorten variable names, remove whitespace, and transform expressions.
4. The browser downloads the generated bundles and executes them.

For example, the original code may be readable:

~~~javascript
export function calculateTotal(items) {
  return items.reduce((sum, item) => {
    return sum + item.price * item.quantity;
  }, 0);
}
~~~

After minification, the snippet may become:

~~~javascript
function n(e){return e.reduce((n,t)=>n+t.price*t.quantity,0)}
~~~

When an error occurs in the bundle, the stack trace may point to a very long line or obscure function names. Developers have to trace backward from the transformed code to find the original code.

Source maps provide a mapping between positions in the bundle and positions in the source. When DevTools receives a bundle along with its corresponding map, it can present error locations in files and lines close to the code developers wrote.

~~~mermaid
flowchart TD
    A["Source code: TypeScript, JSX, CSS"] --> B["Transpile and bundle"]
    B --> C["Minify / optimize"]
    C --> D["Production bundle"]
    B --> E["Mapping information"]
    C --> E
    E --> F["Source map"]
    D --> G["Browser executes bundle"]
    D --> H["DevTools reads bundle"]
    F --> H
    H --> I["Display position in source"]
~~~

Source maps serve debugging and code observability. The browser still executes the downloaded bundle; the source map does not replace the bundle with the original source code.

### 1.1 A Source Map Is Not an Executable Copy of the Application

A source map is data describing positional relationships. It is not a runtime, not a module loader, and does not make the browser re-execute TypeScript or JSX.

If you delete the source map while keeping the bundle intact, the application usually continues running as before. Developers may lose the ability to view original source code and stack traces may become harder to read, but the bundle's execution logic does not change on its own.

### 1.2 Source Maps Are Not Source Code Protection

Minification makes code harder to read but does not encrypt source code. Users can still download the bundle and analyze it. If a public source map contains the `sourcesContent` field, reviewing the original source code becomes much more convenient.

Do not treat minification, obfuscation, or omitting source maps as ways to keep API keys, passwords, or sensitive algorithms secret. All data sent to the browser must be considered analyzable by users.

## 2. How Does DevTools Use Source Maps?

A typical workflow involves three components:

- The JavaScript or CSS bundle downloaded by the browser.
- A directive or metadata indicating the source map's location.
- The map file describing the mapping back to original sources.

For JavaScript, the bundle typically ends with a comment such as:

~~~javascript
//# sourceMappingURL=app.8f31c2.js.map
~~~

For CSS, the directive typically sits inside a comment:

~~~css
/*# sourceMappingURL=app.8f31c2.css.map */
~~~

When DevTools opens a bundle and source maps are supported, the tool looks for this directive, resolves the map URL relative to the loaded resource's location, and reads the mapping data. DevTools can display the mapped sources in the Sources area and use the map to interpret stack traces or breakpoints.

Map loading behavior and access restrictions may vary by browser, DevTools version, server configuration, and how the build tool outputs artifacts. Test on target browsers rather than assuming a specific CORS or CSP header always has the exact same effect across all tools.

### 2.1 Bundle and Map Must Belong to the Same Build

Suppose the browser downloads bundle version A, but the source map URL returns map version B. DevTools may display wrong lines, misalign breakpoints, or map stack traces to a different piece of code.

To prevent this issue:

- Include a content hash or version in both bundle and map filenames.
- Generate the bundle and map in the same build run.
- Release them as an artifact set sharing the same release identifier.
- Do not overwrite an old release's map with a new release's map.
- When uploading maps to an error tracking service, attach the exact release, commit, or build identifier.

### 2.2 Relative URLs and sourceRoot

The `sourceMappingURL` value can often be a relative path. That path is resolved based on the URL of the resource containing the directive. For example, if the bundle is at:

~~~text
https://static.example.test/assets/app.js
~~~

and the comment points to:

~~~text
app.js.map
~~~

then the tool looks for the corresponding map in the `assets` directory according to URL resolution rules.

The `sourceRoot` field in the map can prepend a prefix to paths listed in `sources`. If `sourceRoot` or `sources` contains internal paths such as developer machine directories, workspace names, or repository structure, they can leak information about the build environment.

Do not guess path fixes when a map fails to load. Check the final URL in the Network panel, the HTTP response, and the actual artifact directory layout.

### 2.3 A Failed Map Load Does Not Necessarily Break the Application

Common scenarios:

- The bundle loads successfully, but the map returns 404.
- The map is blocked or unreachable from the DevTools environment.
- The map URL is wrong because deployment changed directories.
- The map is invalid or does not match the bundle.
- The map lacks `sourcesContent` and original sources cannot be fetched either.
- DevTools has JavaScript or CSS source maps disabled.

In many cases, the application still executes the bundle normally. The issue primarily affects the debugging experience.

## 3. Source Map Structure

Source Map v3 is commonly represented as a JSON object. Simplified example:

~~~json
{
  "version": 3,
  "file": "app.min.js",
  "sourceRoot": "",
  "sources": [
    "src/main.js",
    "src/format.js"
  ],
  "sourcesContent": [
    "export function start() { formatMessage(); }",
    "export function formatMessage() { return 'ready'; }"
  ],
  "names": [
    "start",
    "formatMessage"
  ],
  "mappings": "AAAA,SAASA,KAAK,CAAC"
}
~~~

The `mappings` value in this example is purely illustrative, not a complete map usable for a real bundle.

| Field | Meaning |
|---|---|
| `version` | Source map format version; modern maps commonly use value 3 |
| `file` | Generated filename, typically a bundle or stylesheet |
| `sourceRoot` | Optional prefix used when resolving source paths |
| `sources` | List of original source paths or identifiers |
| `sourcesContent` | Corresponding source contents, if the build tool embeds content |
| `names` | List of identifier names that may be used in mappings |
| `mappings` | Encoded mapping segments between generated and original positions |

### 3.1 sources

`sources` lists the source files associated with the bundle. Paths may be relative, may combine with `sourceRoot`, and are not necessarily absolute filesystem paths.

Even without source content, this list can reveal:

- Internal module or package names.
- Repository directory structure.
- Names of unreleased features.
- Filenames containing authentication or business logic.
- Information about frameworks and build tools.

This is metadata that can be useful to someone analyzing the application. Sensitivity depends on project naming and structure.

### 3.2 sourcesContent

`sourcesContent` is an array containing the source content corresponding to each entry in `sources`. Some build tools embed source code into the map so DevTools does not need to fetch the original source files separately.

If this field is present in a public map, anyone downloading the map can read the source directly in the JSON response. This is typically the part that significantly increases source code exposure.

If `sourcesContent` is absent or an element is `null`, DevTools may not display source content from the map. Depending on environment and URLs, tools may need to fetch sources separately; thus omitting `sourcesContent` alone does not guarantee sources are inaccessible.

### 3.3 mappings

`mappings` stores positional mapping segments between generated code and original code. Data typically uses Base64 VLQ to encode delta values, reducing map size.

Do not edit `mappings` manually. Even a small change can shift line numbers, columns, symbol names, or sources. Let the build tool regenerate the map from the matching bundle and sources.

### 3.4 Indexed Source Maps

Some build workflows may use indexed source maps, where mapping parts are organized into sections and offsets. This form is useful when concatenating multiple output parts. When processing maps with custom tools, use a parser that supports the exact map format rather than assuming every file has only a single simple `mappings` field.

## 4. Ways of Publishing Source Maps

You must distinguish where a map is generated, where it is stored, and who can download it.

### 4.1 External Source Map

The map is generated as a separate file, typically with a `.map` extension:

~~~text
assets/
  app.8f31c2.js
  app.8f31c2.js.map
~~~

The bundle may include a `sourceMappingURL` comment pointing to the map file. This approach is easy to inspect and fits many development workflows.

If both the bundle and the map are placed in a public directory, users can access the map by URL if the server allows it. Never assume the `.map` extension causes servers to protect the file automatically.

### 4.2 Inline Source Map

An inline map is embedded inside the bundle using a data URL. Illustrative directive:

~~~javascript
//# sourceMappingURL=data:application/json;base64,eyJ2ZXJzaW9uIjoz...
~~~

The advantage is needing no separate request to fetch the map. The disadvantage is a larger bundle and the map content traveling alongside the published resource. If the map includes `sourcesContent`, the original source is also inside the downloadable bundle.

Inline source maps are usually suited for development environments or certain testing workflows. Evaluate carefully before using them in production.

### 4.3 Hidden Source Map

Some tools have a mode that generates map files without adding the `sourceMappingURL` comment to the bundle. For example, webpack has the `hidden-source-map` setting and Vite has `build.sourcemap` set to `hidden`.

This allows pipelines to generate maps for upload to error-tracking systems without the bundle advertising a directive to the map. However, `hidden` only describes how output is generated. If `.map` files remain in a public directory or on a CDN that allows downloads, users can access them if they know or guess the URL.

Therefore, hidden source maps are only meaningful when the deployment step also excludes maps from public areas and stores them in a separate access-controlled system.

### 4.4 No-Sources Source Map

Some tools support generating maps without embedding source content, such as webpack `nosources-source-map`.

This mode can reduce direct content exposure via `sourcesContent`, though metadata can still disclose filenames, paths, and module structure. If source URLs are independently accessible, content may still be fetched another way.

Do not treat no-sources as an absolute security guarantee. Inspect the exact published map and access controls on related sources.

### 4.5 Comparing Modes

| Mode | Where Is the Map? | Can It Expose Source? | What to Check |
|---|---|---|---|
| External | Separate `.map` file | Yes, if map has `sourcesContent` or sources are fetchable | Access control on map URL |
| Inline | Embedded in bundle | Yes, if map contains source | Public bundle contents |
| Hidden | Separate file, usually without reference comment | Yes, if file remains public | Deploy rules and CDN |
| No-sources | Separate file, omits embedded source content | Reduces direct exposure, still reveals metadata | `sources`, `sourceRoot`, and source URLs |
| No map generated | No map | No exposure via map | Bundle itself can still be analyzed |

## 5. Source Maps and Web Application Security Boundaries

Within browser security, it is important to understand how source maps affect client-side code confidentiality and which other mechanisms they do not affect.

### 5.1 Source Code Disclosure Risk

If a source map is publicly accessible and contains `sourcesContent`, outsiders can reconstruct the contents of many source files. They can gain clearer insight into:

- How the frontend calls APIs and structures requests.
- Route names, feature flags, and functionality not yet shown in the UI.
- How the client handles tokens or session data.
- Permission checks written on the client side.
- Module names, libraries, and dependency versions.
- Comments, debug information, and development environment paths.

Client-side code can already be analyzed from the bundle. Source maps make that process faster and clearer. This is an information disclosure and reconnaissance-amplification risk, and does not automatically mean an attacker has access to server data.

### 5.2 Source Maps Do Not Replace Authorization

An application must never rely on users not knowing API names, routes, or function names to protect resources.

The server must authenticate callers and check permissions on every resource, action, and tenant. Hiding source maps does not fix an endpoint missing authorization. Conversely, a public source map should not expose data that the server already protects properly.

### 5.3 Do Not Put Secrets in Frontend Code

Do not place the following values in source code that will be bundled for the browser:

- Private API keys or server-to-server secrets.
- Database passwords or signing keys.
- Long-lived administrative tokens.
- Internal service credentials.
- Encryption keys that must remain secret on the server.

If a secret ended up in a published bundle or `sourcesContent`, removing the map from the CDN is not enough. The secret must be treated as compromised and handled according to incident response procedures, including revocation or rotation where appropriate.

### 5.4 Internal Paths and Environment Information

Paths such as developer drive letters, OS usernames, workspace names, internal hostnames, or project names can appear in `sources` and `sourceRoot` if the build tool writes them into the map.

This information can help attackers infer technologies, code organization, and build environments. Use relative paths or appropriate path mapping configurations; inspect actual maps before release.

### 5.5 CORS, CSP, and MIME Are Not Controls for Keeping Public Maps Private

CORS primarily controls whether JavaScript from another origin can read a response under the same-origin and CORS model. It does not turn a public URL into a secret resource. Users can fetch the URL with HTTP tools or other environments if the server permits it.

CSP helps control certain resource sources and document behaviors. CSP does not replace authentication and authorization where source maps are stored. Nor should differences in how DevTools loads maps across browsers be relied upon as a security boundary.

Accurate `Content-Type` and `X-Content-Type-Options: nosniff` are good configurations for web resources, but they do not stop users from reading a JSON map they are already allowed to download.

To keep maps private, store them in an authenticated artifact repository or error monitoring service, then grant access only to pipelines and people who need to debug.

### 5.6 Source Maps Do Not Create XSS on Their Own

A valid source map is mapping data. Having a map file does not turn its contents into JavaScript executed in the page.

However, disclosed source can help testers spot DOM sinks, untrusted data flows, or HTML processing logic. If an XSS weakness is found in the original code, that weakness must be evaluated and fixed using output encoding, safe DOM APIs, CSP, or Trusted Types as appropriate.

Exposing a source map should not be described as an XSS vulnerability without a specific code execution path.

## 6. Configuring Source Maps in the Build Pipeline

Source map policy should be decided per environment and operational goal. Development environments usually need full maps for fast debugging. Production may need maps for stack trace symbolication without wanting to publish maps publicly.

### 6.1 Webpack

Webpack provides several options through the `devtool` configuration. Production example generating hidden source maps:

~~~javascript
module.exports = {
  mode: "production",
  devtool: "hidden-source-map",
  output: {
    filename: "assets/[name].[contenthash].js"
  }
};
~~~

In this pipeline, ensure `.map` files are uploaded to an error tracking service or private artifact store, while the public deploy step pushes only allowed bundles and assets to the CDN.

Some common options:

| `devtool` Value | Characteristics to Understand |
|---|---|
| `source-map` | Generates a separate map and references it from the bundle |
| `hidden-source-map` | Generates a separate map without adding the reference comment |
| `nosources-source-map` | Does not embed source content into the map |
| `inline-source-map` | Embeds the map inside the bundle |
| `eval-source-map` | Usually aimed at development experience; should not be chosen for production just for build speed |

Mode names describe map generation behavior, not server access-control policies.

### 6.2 Vite

Vite supports `build.sourcemap` with boolean values or `inline`/`hidden` modes depending on version and build config.

Example:

~~~javascript
import { defineConfig } from "vite";

export default defineConfig({
  build: {
    sourcemap: "hidden"
  }
});
~~~

The `hidden` setting can still produce `.map` files in the output directory. The deploy pipeline must filter or move maps to private storage. Always verify behavior against the Vite version in use and inspect the actual build output directory.

### 6.3 Separating Public and Private Artifacts

A pipeline can organize outputs as follows:

~~~text
build/
  public/
    assets/
      app.8f31c2.js
      app.8f31c2.css
  private/
    sourcemaps/
      app.8f31c2.js.map
      app.8f31c2.css.map
~~~

Bundles go to the CDN or web server. Maps are uploaded to the error tracking service with the matching release identifier.

This is a logical organization example; build tools may emit output into a single directory. What matters is that the deploy step clearly classifies artifacts before publishing.

### 6.4 Controlling the Deploy Step

The pipeline should include checks:

1. Define map policies for development, staging, and production.
2. Build bundles and maps from the same commit.
3. Check whether maps contain `sourcesContent`.
4. Upload maps to private storage if symbolication is needed.
5. Copy only public artifacts into the deploy directory.
6. Verify the public directory contains no `.map` files outside an allowlist.
7. Check production bundles for unexpected `sourceMappingURL` comments.
8. Check old map URLs on the CDN and caches after release.
9. Attach release identifiers so the error system selects the right map.
10. Keep release logs for artifact traceability.

Do not rely solely on filenames or trailing bundle comments. A map can still be publicly accessible at a guessable URL even if the bundle does not point to it.

## 7. Inspecting Source Maps with DevTools

Perform this in a lab application or environment you are authorized to test.

### 7.1 Check That DevTools Has Source Maps Enabled

Open DevTools, go to Settings, and look under Sources or Preferences for JavaScript source maps and CSS source maps. Setting names may vary by browser and version.

Then:

1. Open the application page.
2. Go to Network and reload the page.
3. Select a JavaScript bundle or stylesheet.
4. Inspect the response and `sourceMappingURL` comment if present.
5. Observe the map request in Network.
6. Open Sources and locate the mapped source.

If DevTools does not display original sources, verify that the map was generated, the URL is correct, and the map response is valid.

### 7.2 Diagnosing Mapping Errors

When DevTools reports a source map error:

- Check the final map URL requested by the browser.
- Check the HTTP status such as 200, 403, or 404.
- Verify the body is valid source map JSON.
- Confirm `version` and field structure.
- Verify the map matches the loaded bundle.
- Inspect `sourceRoot` and paths in `sources`.
- Check whether source is embedded in `sourcesContent` or must be fetched separately.
- Check the Console for parse errors or network errors.

Do not edit map contents to hide errors. Regenerate from the matching build or fix the URL and release pipeline.

### 7.3 Checking Breakpoints and Stack Traces

Set a breakpoint in the original source displayed by DevTools, perform the action that triggers that code path, and confirm the debugger pauses at the expected location.

To verify stack traces, trigger a controlled error in the lab. Compare the locations with maps enabled versus disabled. Mapped positions should point to the source file and line matching the current release.

If stack traces point to the wrong source, check for a version mismatch between the bundle and map before suspecting the debugger.

## 8. Checking for Source Map Exposure in Production

This section applies to domains, CDNs, and applications under your management.

### 8.1 Checking Comments in Bundles

Download the production bundle and look for `sourceMappingURL`. Example:

~~~bash
curl -fsS https://static.example.test/assets/app.js -o app.js
grep -n "sourceMappingURL" app.js
~~~

If a comment exists, record the map URL resolved relative to the bundle URL. If no comment exists, continue checking artifact directories, deploy manifests, and CDNs because maps may still exist without being referenced.

### 8.2 Checking Known Map URLs

If you know a map URL from build artifacts or comments:

~~~bash
curl -I https://static.example.test/assets/app.js.map
~~~

Evaluate status and headers. If you need to confirm the body in a lab:

~~~bash
curl -fsS https://static.example.test/assets/app.js.map -o app.js.map
~~~

Do not feed production maps containing internal code into public sharing tools for analysis. If manual inspection is necessary, use machines and storage approved by the organization.

### 8.3 Checking Map Contents

In a secure environment, check:

- Whether `sourcesContent` contains source code.
- Whether `sources` has internal paths or sensitive module names.
- Whether `sourceRoot` contains absolute paths or internal hostnames.
- Whether there are comments, internal endpoints, or unreleased feature names.
- Whether the map belongs to the right release.
- Whether the map is accessible without authentication.

Do not just search for "password" or "token" strings and conclude it is safe if none are found. Source code and metadata can still disclose logic, architecture, or operational details.

### 8.4 Checking All Distribution Origins

A map may be served from:

- The application web server.
- A CDN.
- A public object storage bucket.
- Static hosting.
- A publicly configured artifact registry.
- An error monitoring service with overly broad sharing permissions.

Check actual storage locations and previous releases. Deleting a map from a new build directory does not automatically remove cached copies or copies still sitting in another bucket.

## 9. Handling Unintentionally Exposed Maps

If a production map contains internal content and is publicly accessible:

1. Confirm the URL, release, and scope of exposed content.
2. Remove public access or remove the map from public areas.
3. Purge CDN caches and check related replicas or object storage.
4. Check access logs if retained to determine access scope.
5. Search for secrets or credentials accidentally present in source; revoke and rotate per procedure if found.
6. Fix the pipeline so maps are stored privately.
7. Rebuild and redeploy artifacts under the new policy.
8. Recheck old URLs, new URLs, and previous releases.
9. Document root cause and add automated checks to prevent recurrence.

Do not assume deleting the `sourceMappingURL` comment is enough. Users may already know the map URL, the URL may be in logs or caches, and the map may be accessible independently.

## 10. Common Implementation Mistakes

### 10.1 Thinking Hidden Source Maps Are Private

Hidden usually only omits the reference comment in the bundle. If the map file is still deployed to a public directory, it can still be downloaded. Actual access controls must be verified.

### 10.2 Thinking No-Sources Guarantees No Information Disclosure

No-sources removes embedded source content, but `sources` and `sourceRoot` can still expose project structure. Original sources might also be fetchable from another URL.

### 10.3 Only Deleting `.map` Files from a Local Directory

CDNs, object storage, old releases, or caches may still hold maps. Check every distribution target and purge old copies per procedure.

### 10.4 Only Removing the `sourceMappingURL` Comment

A comment is not an authentication mechanism. If the map has a known or guessable public URL, it can still be fetched.

### 10.5 Leaving Secrets in Source and Relying on Minification

Any frontend data sent to the browser can be extracted. Secrets must remain on the server and never be bundled into the client.

### 10.6 Using Maps That Do Not Match the Release

A mismatched map causes DevTools to display wrong positions and can mislead incident investigation. Tie maps to a unique release hash or identifier.

### 10.7 Placing Private Maps in Public Directories for Deployment Convenience

If the entire build folder is synced to a CDN, maps can be published unintentionally. Classify artifacts and use an allowlist in the deploy step.

### 10.8 Relying on CORS to Protect Maps

CORS does not replace authentication. If a map URL is public, users can still download it using HTTP tools. Use private storage and access control mechanisms.

### 10.9 Not Checking `sourceRoot` and Source Paths

Maps can contain workstation paths, workspace names, or internal hostnames. Inspect metadata before making anything public.

### 10.10 Thinking Source Maps Create XSS by Themselves

Source maps are mapping data. To conclude XSS, you must identify an untrusted data path reaching an executable sink. Do not equate source exposure with code execution.

## 11. Pre-Release Source Map Review Process

A review workflow applicable to web frontends:

1. Determine why source maps are needed: browser debugging, stack trace symbolication, or both.
2. Select the map mode per environment.
3. Specify which maps may be public and which must be private.
4. Check `sourcesContent` and metadata.
5. Confirm no secrets exist in source or bundles.
6. Tag bundles and maps with the same release identifier.
7. Upload private maps before or alongside release according to pipeline order.
8. Exclude private maps from public directories.
9. Check `sourceMappingURL` comments in published bundles.
10. Test known `.map` URLs with unauthenticated requests.
11. Check CDNs, storage, and artifact registries.
12. Check caches and previous releases.
13. Test symbolicating a release stack trace to confirm private maps work.
14. Store verification results alongside build metadata.

## 12. Hands-On Labs

Perform the following exercises in a local project or lab you control. Do not intentionally publish source maps containing internal code to a public website for testing.

### Lab 1: Observing Basic Source Maps

Create a small JavaScript application with two modules. Build the bundle with source maps in development mode. Open the page in a browser, open DevTools, and observe the original sources in Sources.

Record the bundle URL, map URL, and position of the `sourceMappingURL` comment.

### Lab 2: Comparing with Source Maps Disabled

Disable JavaScript source maps in DevTools or create a build without maps. Trigger a controlled error and compare stack traces between the two runs.

Explain what changes and why the application still executes the bundle.

### Lab 3: Reading JSON Map Structure

Open a `.map` file in a local environment. Identify `version`, `file`, `sources`, `sourcesContent`, `sourceRoot`, `names`, and `mappings`.

Verify whether the element counts in `sources` and `sourcesContent` correspond. Look for paths that could expose workspace or repository structure.

### Lab 4: Comparing External and Inline

Create two lab builds: one using external maps and one using inline maps. Compare bundle size, Network request count, and accessibility of map content.

Do not use inline maps in production just because configuration is simpler.

### Lab 5: Testing Hidden Source Maps

Create a hidden source map build with your build tool. Confirm the bundle has no reference comment under that config and that the map file is still generated.

Then test deploying the map to the public directory of a lab server and check the URL. Results should show that omitting the comment does not prevent access if the server still serves the file.

### Lab 6: Testing No-Sources Source Maps

Generate a map without embedded `sourcesContent`. Inspect `sources`, `sourceRoot`, and source URLs. Note remaining metadata and determine whether sources can be fetched elsewhere.

### Lab 7: Testing the Deploy Pipeline

Create a public directory and a private directory for artifacts. Write a deploy step that copies only allowlisted bundles, CSS, and assets into public; upload maps to private storage.

After deployment, confirm unauthenticated requests to map URLs return inaccessible according to policy. Also verify the debugging system can still symbolicate stack traces using the private map.

### Lab 8: Testing Release Mismatch

Use a bundle from build A with a map from build B in the lab. Observe mapping errors or inaccurate positions. Restore the map matching the release and document how the pipeline prevents this mismatch.

## 13. Self-Check Questions

**1. What problem do source maps solve?**

Source maps map positions in generated code back to positions in original source so DevTools can support debugging, breakpoints, and clearer stack traces.

**2. Does the browser execute the bundle or the mapped source?**

The browser executes the downloaded bundle. Source maps help debugging tools interpret positions in generated code.

**3. What does `sourceMappingURL` do?**

It is a directive in a bundle or stylesheet indicating the location of the corresponding source map.

**4. How do `sources` and `sourcesContent` differ?**

`sources` lists source identifiers or paths; `sourcesContent` can contain the actual content of each source.

**5. Why can public source maps expose source code?**

Maps can embed source content in `sourcesContent` or provide paths for tools to fetch sources. Visitors can read the code much more easily.

**6. Does a hidden source map protect the map file automatically?**

No. Hidden typically omits the reference comment in the bundle. If the map still sits at a public URL, users can still download it.

**7. Does a no-sources source map remove all sensitive information?**

No. Filenames, `sourceRoot`, paths, and mapping metadata can still reveal project structure; sources might also be accessible elsewhere.

**8. Can CORS be used to keep a public map secret?**

No. CORS is not an authentication or authorization mechanism for public resources.

**9. Why must the bundle and map match the same release?**

If they do not match, DevTools can map lines and positions to different code, misleading debugging and incident response.

**10. If a secret is discovered in `sourcesContent`, what must be done?**

Treat the secret as potentially compromised, revoke or rotate it per procedure, remove the map from public locations, purge caches, and fix the pipeline to prevent recurrence.

## 14. Source Map Security Checklist

- [ ] Purpose of generating source maps defined for each environment.
- [ ] Development has suitable maps for debugging.
- [ ] Production has a clear policy for public vs. private maps.
- [ ] Bundles and maps are built from the same commit and release.
- [ ] Private maps are uploaded to an access-controlled artifact store or error tracking service.
- [ ] Private maps are excluded from deployed public directories.
- [ ] Production bundles checked for `sourceMappingURL` comments.
- [ ] Map URLs tested for unauthenticated accessibility.
- [ ] CDNs, object storage, and artifact registries checked.
- [ ] `sourcesContent` inspected.
- [ ] `sources` and `sourceRoot` inspected for internal paths.
- [ ] No secrets in frontend source or bundles.
- [ ] Understood that hidden does not mean private.
- [ ] Understood that no-sources can still reveal metadata.
- [ ] Not relying on CORS, CSP, minification, or filenames to protect maps.
- [ ] Process in place to purge old maps and caches if accidentally published.
- [ ] Verified stack traces can be symbolicated using matching-release maps.
- [ ] Verification evidence recorded for the release.

## Takeaways

Source maps help DevTools map built code back to original source code for debugging. The browser still executes the bundle; maps are developer-tool data. Source maps can disclose source code, module names, and internal paths, especially when `sourcesContent` is embedded. Hidden only omits the reference directive, and no-sources only omits embedded source content; neither replaces access control. For production, bind maps to the exact release, store needed maps privately, exclude them from public artifacts, and test actual URLs after deployment. Never put secrets in frontend code.

## References

- [ECMA-426: Source Map Format](https://tc39.es/ecma426/)
- [MDN: Source maps](https://developer.mozilla.org/en-US/docs/Glossary/Source_map)
- [Chrome DevTools: Understand the code structure with the Sources panel](https://developer.chrome.com/docs/devtools/sources/)
- [webpack: devtool configuration](https://webpack.js.org/configuration/devtool/)
- [Vite: Build options](https://vite.dev/config/build-options.html)
- [OWASP: Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
