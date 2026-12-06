# Preventing SSRF and Out-of-Scope Content Reads via Input Data

## 1. Objectives and Context

Backstage regularly needs to read content from Git providers, Catalog locations, TechDocs, external APIs, or files inside a Scaffolder workspace. These operations are typically executed on the backend using the privileges of a service account or integration token. If URLs or paths originate from user data without control, the backend can be abused to reach internal resources or read files outside the intended scope.

Two categories of risk must be distinguished:

- **Server-Side Request Forgery (SSRF):** a user controls requests sent by the Backstage backend, causing it to reach disallowed hosts, ports, or IP addresses.
- **Out-of-scope content read:** a user causes a plugin to read files, repositories, object storage, or URLs that they have no direct permission to access, and that content is then placed into the Catalog, task outputs, or API responses.

Both risks can occur together. For example, a Catalog descriptor uses `$text` pointing to a user-controlled URL; `UrlReaderService` reads that URL using Backstage's integration credential. Another example is a custom Scaffolder action concatenating a user-entered path onto a workspace path and reading the file.

In the DEVOPS_BACKSTAGE developer portal, the Software Catalog and ownership metadata combine with Software Templates, TechDocs, and DevOps integrations to deliver a self-service experience. Because these components read repositories, docs, and APIs through backend integrations, the content each flow is permitted to retrieve must be clearly bounded.

This lesson belongs to the **Security** chapter of the `DEVOPS_BACKSTAGE` module, focusing on trust boundaries among input data, URL readers, filesystems, credentials, and backend networking. After this lesson, you will be able to:

1. Identify input flows capable of causing the backend to read URLs or files.
2. Restrict permitted hosts, paths, protocols, and ports.
3. Prevent redirect bypasses, DNS rebinding, and internal address access.
4. Restrict Catalog placeholders and Scaffolder fetches to trusted sources.
5. Use `resolveSafeChildPath` when performing filesystem operations with input-derived paths.
6. Protect proxies, custom actions, integration credentials, and data read permissions.
7. Write tests for SSRF, path traversal, and out-of-scope repository access.

## 2. Understanding Trust Boundaries and Data Paths

### 2.1. The Backend Often Reaches More Resources Than Users

The Backstage backend typically has network access to PostgreSQL, the Kubernetes API, cloud metadata, Git providers, object storage, internal APIs, and credentials configured for integrations. An internal user might not have direct access to those resources, yet could ask Backstage to perform reads on their behalf.

Notable input sources:

- Catalog `Location` URLs and `catalog-info.yaml`.
- `$text`, `$json`, and `$yaml` placeholders in Catalog descriptors.
- URLs for `fetch:plain`, `fetch:template`, and custom Scaffolder actions.
- Repository host, owner, repo, and path from forms.
- Webhook, image, OpenAPI definition, or documentation URLs declared by users.
- `targetPath`, filename, or paths used in custom actions.
- Proxy routes, query parameters, or headers if the backend permits dynamic target selection.

### 2.2. Typical SSRF Flow

```mermaid
flowchart TD
    U["User / Catalog input / Template parameter"]
    V["Backend receives URL or host"]
    R["URL reader / HTTP client / proxy"]
    N["Backstage network"]
    I["Internal service, metadata endpoint, or host outside allowlist"]
    D["Response returned to task, Catalog, or API"]
    U --> V --> R --> N --> I
    I --> D
```

The backend becomes a proxy for input-controlled requests. If destinations are unrestricted, requests can touch internal endpoints or read data using backend credentials.

### 2.3. Out-of-Workspace File Read Flow

```mermaid
flowchart TD
    U["Input filename / targetPath"]
    J["Build path via path.join or string concatenation"]
    F["Backend filesystem"]
    S["Secret file outside workspace"]
    O["Content placed into output or response"]
    U --> J --> F --> S --> O
```

If input can escape the permitted root directory, a custom action can read or write files elsewhere. `path.join` and string concatenation only construct paths; they do not prove the path stays inside the workspace.

### 2.4. Backstage Does Not Sandbox Plugins by Default

The Backstage threat model treats builders and operators as highly trusted groups; installed backend plugins run on the host and can access configuration, secrets, and resources available to the process. Internal users must still be treated as partially untrusted input sources regarding confidentiality and integrity.

Therefore, review plugins and custom actions as privileged server-side code. Do not assume a plugin is isolated simply because it lives in a separate package or has its own module name.

## 3. URL Reader and Catalog: Controlling Content Sources

### 3.1. UrlReaderService Operates in a Service Context

`UrlReaderService` is used by the Catalog and other plugins to read content from URLs or source control integrations. The backend reads content using configured integration privileges, such as a GitHub App or service account token.

Key point to remember: `UrlReaderService` operates in a service context and does not automatically integrate with the Backstage Permission Framework on a per-user basis. A user can cause the Catalog to read content from a repository they lack permission to read if the backend integration has that access and the source is allowed.

Example:

- A user registers `catalog-info.yaml` in a repository.
- The descriptor contains `$text` pointing to another file in the repository or an absolute URL.
- The Catalog placeholder processor invokes `UrlReaderService` to download the file.
- The backend uses integration credentials to read the content.
- The content is resolved and may appear in the processed entity.

If organizational policy requires users to read only documents they have direct permission for, implement delegated user credentials or disable/replace resolvers capable of reading on the user's behalf. Host allowlists do not replace repository permission checks.

### 3.2. `$text`, `$json`, and `$yaml` Are Content Read Points

Catalog descriptors support:

- `$text`: reads file contents and embeds them as a string.
- `$json`: reads a file and parses JSON.
- `$yaml`: reads a file and parses YAML.

The source can be an absolute URL supported by an integration or a relative path resolved against the directory containing `catalog-info.yaml`. Thus, a descriptor does not hold only metadata; it can also instruct the backend to fetch additional content.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: https://github.com/acme/payments-api/blob/main/openapi.yaml
```

Only allow descriptors from organization-trusted repositories and branches. If the Catalog accepts descriptors from user-editable sources, review placeholder usage and absolute URLs carefully.

### 3.3. Restricting `backend.reading.allow`

`backend.reading.allow` is the allowlist of hosts from which the backend is allowed to read content. Keep this list minimal and add only required sources. Paths can also be restricted:

```yaml
backend:
  reading:
    allow:
      - host: github.com
        paths:
          - /acme/platform-catalog/
      - host: gitlab.acme.example
        paths:
          - /platform/
      - host: docs.acme.example
        paths:
          - /public-api/
```

The example above illustrates host and path policy; verify wildcard/path syntax with your running Backstage version. Prefer exact hostnames over broad wildcards spanning all subdomains of a domain.

Configuration principles:

- Never add `localhost`, loopback, private networks, cloud metadata endpoints, or internal admin hosts to the allowlist just "for convenience."
- Do not allow an entire Git provider domain if only a specific organization/repository is needed.
- Use `paths` when only one area on a host is required.
- Audit the allowlist when adding new integrations or opening Catalog imports to users.
- Review custom `UrlReader` implementations with the same standards.

The host/path allowlist restricts where URL Reader can read. It does not determine which user has permission to read a specific repository. When per-user authorization is required, apply corresponding credential/authorization mechanisms or restrict resolvers.

### 3.4. Redirects Can Shift the Destination

An initial URL may be in the allowlist yet return an HTTP redirect to another host or path. If the HTTP client automatically follows redirects without revalidating the new destination, the initial allowlist can be bypassed.

Backstage had an SSRF advisory in `FetchUrlReader`:

- Published 21-01-2026: `GHSA-q2x5-4xjx-c6p9`.
- Affected ranges: below `0.12.2`; `0.13.0` to before `0.13.2`; and `0.14.0` to before `0.14.1`.
- Patched versions listed by the advisory include `0.12.2`, `0.13.2`, `0.14.1`, and `0.15.0`.
- Root cause: the reader automatically followed redirects from allowlisted hosts to internal or sensitive URLs outside the allowlist.

Upgrade along a compatible Backstage release train and verify resolved dependencies in the lockfile. Do not bump a single package's direct version alone if doing so skews the Backstage dependency matrix.

Since Backstage v1.47.0, `coreServices.urlReader` checks redirect chains against `backend.reading.allow`. If a system requires redirecting to another host, that destination host must also be explicitly allowed. For custom HTTP clients, validate every redirect hop manually or disable automatic redirects.

### 3.5. Allowlists Must Pair with Network Egress Policies

Do not rely solely on application configuration. Network policies/firewalls should block the backend from reaching:

- Loopback and host-local addresses.
- Private IPv4 ranges and IPv6 unique-local ranges.
- Link-local and cloud instance metadata.
- Control planes, Kubernetes API, or databases if plugins do not need to call them directly.
- Ports unused by integration flows.

Apply deny-by-default for outbound traffic, then open only exact destinations Backstage requires. If a URL reader has a vulnerability or an allowlist is overly broad, network egress still limits the impact.

## 4. URL Validation and SSRF Prevention

### 4.1. Do Not Accept Arbitrary URLs When Selecting a Repository

If the business requirement is simply selecting a repository, accept structured fields such as provider, organization, repository, and path. Let the backend construct the URL from configured integrations. Avoid accepting an arbitrary URL string and calling `fetch()` directly.

Good input example:

```json
{
  "provider": "github",
  "owner": "acme",
  "repo": "payments-api",
  "path": "catalog-info.yaml"
}
```

The backend maps `provider` to a configured integration, validates `owner`/`repo`/`path`, and uses the appropriate reader. Do not let users submit arbitrary `targetUrl` values when the feature does not genuinely require them.

### 4.2. Parse URLs Using a Standard Parser and Exact Allowlists

When a feature must accept a URL, parse it with `URL` rather than validating the whole URL via regex. Example custom action accepting only specific GitHub repositories:

```ts
import { isIP } from 'node:net';
import { InputError } from '@backstage/errors';

const allowedHosts = new Set(['github.com']);
const allowedOwners = new Set(['acme']);
const allowedRepos = new Set(['payments-api']);

export function parseRepositoryUrl(input: string): URL {
  let url: URL;

  try {
    if (input !== input.trim()) {
      throw new Error('Unexpected whitespace');
    }
    url = new URL(input);
  } catch {
    throw new InputError('Repository URL is invalid');
  }

  const host = url.hostname.toLowerCase().replace(/\.$/, '');
  const pathParts = url.pathname.split('/').filter(Boolean);

  if (
    url.protocol !== 'https:' ||
    url.username !== '' ||
    url.password !== '' ||
    url.search !== '' ||
    url.hash !== '' ||
    (url.port !== '' && url.port !== '443') ||
    isIP(host) !== 0 ||
    !allowedHosts.has(host)
  ) {
    throw new InputError('Repository URL is not allowed');
  }

  if (
    pathParts.length !== 2 ||
    !allowedOwners.has(pathParts[0].toLowerCase()) ||
    !allowedRepos.has(pathParts[1].toLowerCase())
  ) {
    throw new InputError('Repository owner or name is not allowed');
  }

  return url;
}
```

This layer checks syntax, protocol, host, port, and owner. On its own it does not prevent DNS rebinding, redirects, or upstream path normalization. If the URL is used for network connections, egress policies and connection-time destination checks are still required.

This example accepts only root URLs of allowlisted repositories. If the feature must read a specific file, take `path` in a separate field, restrict directories/file extensions, normalize the path, and verify it resides inside an allowed repository before calling the reader.

### 4.3. Checking Scheme, Port, and URL Authority

Permit only required schemes, typically `https:`. Reject:

- `file:`, `ftp:`, `gopher:`, `data:`, and schemes outside the business contract.
- URLs containing embedded username/password.
- Unapproved ports.
- IP literals if the integration flow only accepts hostnames.
- Hosts not matching the exact allowlist.
- URLs with unnecessary fragments/queries if they could alter upstream handling.

Never use denylists such as "block the string `localhost`" or simplistic regexes. URL parsers normalize IPv4/IPv6, encodings, and authorities differently from manual string checks.

### 4.4. DNS Rebinding and TOCTOU

An allowed hostname can resolve to different IPs over time. If the application resolves DNS once for validation and the HTTP client resolves it again upon connecting, the checked result and actual target address may differ. This is a time-of-check/time-of-use (TOCTOU) issue.

For custom HTTP clients or dynamic URL fetching:

1. Resolve both `A` and `AAAA` records.
2. Check every returned address; reject loopback, private, link-local, multicast, reserved, and disallowed internal addresses.
3. Connect directly to the validated IP address, avoiding a second unvalidated DNS lookup.
4. Preserve the original hostname for the HTTP `Host` header, TLS SNI, and certificate verification.
5. Reapply the policy across redirects, retries, and fallback connections.

Do not implement homegrown DNS/IP security by calling `dns.lookup()` followed by `fetch(hostname)`. That still permits another DNS resolution during connection. Use an outbound proxy/HTTP transport capable of pinning validated addresses, or use a network egress gateway enforcing this policy.

### 4.5. Validating Every Redirect Hop

If redirects are permitted:

- Parse the new target URL.
- Check scheme, hostname, port, and path against the allowlist.
- Never automatically forward `Authorization`, `Cookie`, or integration tokens to another origin.
- Limit maximum redirects and detect loops.
- Revalidate DNS/IP before connecting to each destination.

If redirects are unnecessary, disable redirect following and return an error to the caller. For `coreServices.urlReader`, run a Backstage version with redirect validation and declare every required redirect destination in the allowlist.

### 4.6. Response and Timeout Limits

SSRF is not limited to reading metadata. Attacker-controlled endpoints can also return massive responses or hold connections open to exhaust resources.

- Set connect timeouts and total request timeouts.
- Limit response sizes and file counts when using `readTree`.
- Accept only expected content types.
- Never download unbounded archives.
- Limit concurrent requests and rate per user/task.
- Never log raw responses or secrets.

## 5. Scaffolder: Restricting Fetch Sources and SCM Permissions

### 5.1. RepoUrlPicker Is a UI Control

`RepoUrlPicker` supports `allowedHosts`, `allowedOwners`, and `allowedRepos` to constrain choices in the form:

```yaml
parameters:
  - title: Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
          allowedRepos:
            - payments-api
```

This provides UX control and form validation. Custom actions or backend APIs must still revalidate inputs because requests can be sent directly without going through the UI.

### 5.2. Fetch Only from Trusted Template Sources

Actions such as `fetch:plain`, `fetch:template`, `fetch:plain:file`, and `fetch:template:file` can read content from specified sources. Ensure you:

- Keep template sources in managed repositories/branches.
- Avoid letting users enter arbitrary URLs as action sources.
- Use relative paths like `./template` when reading subdirectories of the current template.
- Never set template base to the filesystem root or an overly broad directory.
- Validate URLs and paths on the backend when custom actions perform fetches.
- Restrict integration hosts in `app-config.yaml`.

`RepoUrlPicker.allowedHosts` does not restrict all URLs that a custom action can fetch. It controls only that picker field.

### 5.3. Use User Credentials When Per-User Permissions Are Needed

Backstage offers the configuration:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

When enabled, supported built-in SCM actions require a token provided by the signed-in user for the corresponding operation. This setting also applies to the documented GitHub/GitLab fetch actions, including `fetch:plain`, `fetch:plain:file`, `fetch:template`, and `fetch:template:file`.

This coverage does not automatically extend to all custom actions or custom SCM readers. Verify whether each action uses a delegated user token or a service credential. If an action uses a token with organization-wide read access, any user allowed to run the action can indirectly read content accessible to that token.

### 5.4. Distinguishing User Credentials and Service Credentials

| Credential | Who owns the permissions? | Risks to control |
| --- | --- | --- |
| User-delegated token | Signed-in user | Scope, expiry, consent, and token handling |
| Integration/service token | Backstage service account | Users leveraging broad backend privileges |
| Static token in config | Operator | Secret leakage, excessive scope, and rotation |

Prefer delegated user credentials when business logic requires preserving each user's access boundaries. When a service credential is needed for automation, scope it to specific repositories/organizations and return only data the user is permitted to see under application policy.

## 6. Path Traversal and Out-of-Workspace File Reads

### 6.1. Never Construct Input-Derived Paths via Concatenation

Unsafe example:

```ts
const filename = ctx.input.filename;
const target = ctx.workspacePath + '/' + filename;
const contents = await fs.readFile(target, 'utf8');
```

Inputs can contain path segments escaping the workspace. Plain `path.join`, `path.resolve`, or string concatenation are not filesystem authorization controls.

### 6.2. Use `resolveSafeChildPath`

Backstage provides `resolveSafeChildPath` in `@backstage/backend-plugin-api`. This function resolves a path from a base and guarantees the result stays within or points to the base path:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

export const readWorkspaceFile = async (
  workspacePath: string,
  filename: string,
) => {
  if (filename.trim() === '') {
    throw new InputError('Filename is required');
  }

  const safePath = resolveSafeChildPath(workspacePath, filename);
  return fs.readFile(safePath, 'utf8');
};
```

For custom Scaffolder actions, `ctx.workspacePath` is the appropriate base for task workspace files. Never set the base to the filesystem root, a home directory, or a directory containing secrets.

### 6.3. Protect Both Reads and Writes

Use `resolveSafeChildPath` for every filesystem operation whose path is influenced by input:

- `readFile`, `createReadStream`.
- `writeFile`, `outputFile`.
- `copy`, `move`, `remove`.
- Creating directories, extracting archives, and handling file uploads.

Write example:

```ts
const safePath = resolveSafeChildPath(ctx.workspacePath, ctx.input.filename);
await fs.outputFile(safePath, ctx.input.contents);
```

This function confines the path to the base; it does not replace checking file types, business permissions, or content controls. During archive extraction, inspect every entry and symlink so extracted files cannot escape the destination.

### 6.4. Controlling Symlinks and Base Directories

A path that looks inside the workspace can still point elsewhere through a symlink. Ensure you:

- Use a current Backstage version containing fixes for path resolution/symlink handling.
- Prevent untrusted inputs from creating symlinks inside the workspace before actions read files.
- Create an isolated workspace per task and read only data belonging to that task.
- Never use an overly broad base directory.
- Inspect file types and symlinks when extracting or copying directory trees.

Backstage previously patched path traversal issues in `resolveSafeChildPath` and continues to harden symlink handling in Scaffolder. Never roll your own path check using `startsWith(basePath)`; string comparison fails to properly handle separators, case sensitivity, encodings, and symlinks.

## 7. Proxy and Backend Integrations

### 7.1. Proxy Targets Must Come from Trusted Configuration

Backstage proxy routes should point to fixed, operator-configured upstreams. Never build an endpoint like `/proxy?target=<user-url>` and forward requests to that target.

Example:

```yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.acme.example/api/
      credentials: require
      allowedMethods:
        - GET
```

`credentials: require` is the default: callers need Backstage user/service credentials and those credentials are not automatically forwarded to the target. `allowedMethods: ['GET']` makes the endpoint read-only. Configure fixed upstream hosts and restrict paths/headers as needed.

### 7.2. Restricting Forwarded Headers

The proxy forwards only safe request headers by default. If `Authorization` must be forwarded, configure `allowedHeaders` explicitly. Never open forwarding of `Cookie`, `Authorization`, or internal identity headers to out-of-scope hosts.

Avoid:

- `credentials: dangerously-allow-unauthenticated` on endpoints returning internal data.
- `allowedHeaders: ['*']` or forwarding all headers.
- Letting clients override target hosts via headers/queries/bodies.
- Setting `backend.auth.dangerouslyDisableDefaultAuthPolicy: true` without understanding its impact on proxy credentials.

`credentials: dangerously-allow-unauthenticated` removes the Backstage credential requirement at the proxy layer. If `backend.auth.dangerouslyDisableDefaultAuthPolicy` is enabled in the app, the `credentials` setting no longer behaves as expected and the proxy acts as if unauthenticated access is permitted.

### 7.3. When Dynamic Targets Are Required

If business requirements dictate choosing an upstream among several systems:

1. Accept a stable identifier such as `providerId` or `clusterId`, not an arbitrary URL.
2. Look up the identifier in server-side configuration.
3. Verify the caller is authorized to use that upstream.
4. Apply URL allowlists, DNS/IP validation, and egress policies.
5. Never forward credentials across origins.
6. Audit the actor, target ID, and outcome.

## 8. Authorization and Limiting Returned Data

### 8.1. Permission Checks Do Not Automatically Protect UrlReader

The Permission Framework protects operations where plugins integrate permission checks. `UrlReaderService` runs in a service context; allowing a Catalog user to register a Location does not mean they are authorized to read everything the backend integration token can access.

For sensitive data sources:

- Restrict who can register/refresh Locations.
- Review `catalog.location.analyze` permission for Catalog location analysis and appropriate permissions for import flows.
- Disable or replace `$text`/`$json`/`$yaml` resolvers if read access cannot be guaranteed.
- Use delegated user credentials when source-control user permissions must be enforced.
- Limit response fields and never return raw files/tokens to the frontend.

### 8.2. Minimizing Integration Token Privileges

- Create a GitHub App or service account with read access strictly to required repositories.
- Do not use an organization owner token for the Catalog reader.
- Separate read-only credentials from publish/mutation credentials.
- Separate integrations by environment and data sensitivity tier.
- Rotate tokens and monitor for anomalous usage.

### 8.3. Controlling Content Ingested into Catalog/Tasks

Being able to read a file does not mean its entire content belongs in an entity or task output. Before returning data:

- Select only required fields.
- Strip secrets, private keys, tokens, and credentials.
- Cap text/JSON/YAML sizes.
- Omit raw upstream errors containing internal URLs or headers.
- Avoid persisting sensitive content in Scaffolder task logs or audit events.

## 9. Security Testing

### 9.1. SSRF Matrix

| Input/condition | Expected result |
| --- | --- |
| Host in allowlist and valid path | Read via appropriate integration |
| Host outside allowlist | Rejected before sending request |
| Non-HTTPS scheme | Rejected |
| URL with username/password | Rejected |
| Disallowed port | Rejected |
| IP literal or hostname resolving to private IP | Rejected by network/transport policy |
| Allowlisted host redirecting to another host | Redirect blocked or new target revalidated |
| Redirect loop or excessive hops | Request aborted |
| DNS returning both public and private IPs | Rejected if any disallowed address is present |
| Upstream returning oversized response or timing out | Request capped and terminated safely |

### 9.2. Out-of-Scope Read Matrix

| Scenario | Expected result |
| --- | --- |
| Catalog `$text` reads file in permitted repository | Read succeeds |
| `$text` points to non-allowlisted host | Catalog processing rejected |
| User registers descriptor pointing to private repo under broad service token | Policy blocks out-of-scope read or token is narrowed |
| Scaffolder input chooses owner/repo outside allowlist | Backend action rejects |
| Custom action receives `../../...` as filename | `resolveSafeChildPath` rejects |
| Symlink inside workspace points outside base | Read/write outside workspace is blocked |
| User calls proxy with disallowed method | Proxy returns error and does not forward request |
| Proxy request includes unapproved sensitive header | Header is not forwarded |

### 9.3. Testing Custom Actions and Readers

- Unit test URL parsers against malformed URLs, schemes, hosts, ports, and paths.
- Mock HTTP clients to test redirect chains and response limits.
- Mock DNS/egress gateways to verify `A`/`AAAA` handling and private addresses.
- Use temporary workspaces to test path traversal, absolute paths, and symlinks.
- Test inputs modified directly via API, bypassing the UI form.
- Verify logs contain no tokens, `Authorization` headers, or sensitive file content.
- Use sandbox networks/repositories; never send test requests to real cloud metadata or production systems.

## 10. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Catalog fails to read descriptor | Host/path missing from `backend.reading.allow` | Verify hostname, path, and integration |
| Initial URL allowed but fetch fails after redirect | Redirect destination not allowed | Add trusted target or remove redirect |
| User reads private file without repo access | UrlReader uses service credential | Scope token down, use delegated credentials, or replace resolver |
| `fetch:template` reads wrong source | Incorrect template base URL/path | Use trusted source repository and relative paths |
| Custom action reads files outside workspace | String concatenation or `path.join` used instead of safe child path | Use `resolveSafeChildPath` with a narrow base |
| Safe path still escapes via symlink | Workspace permits input-created symlinks or outdated dependency | Update Backstage and validate symlinks |
| Proxy endpoint callable without login | `dangerously-allow-unauthenticated` or default auth policy disabled | Restore auth policy and set `credentials: require` |
| Proxy forwards `Authorization` to external host | `allowedHeaders` configured too broadly | Allow only required headers and inspect targets |
| URL parser allows unexpected hostnames | Loose regex or suffix matching | Use standard parser and exact allowlists |
| Request still hits private IP despite valid host | DNS rebinding or second DNS lookup | Pin validated IPs and block egress |

## 11. Sample Workflow for DEVOPS_BACKSTAGE

Suppose Backstage needs to ingest Catalog metadata from GitHub, read OpenAPI definitions, run Scaffolder templates, and display CI status:

1. Operator configures `backend.reading.allow` with only required Git hosts and paths.
2. Git integration uses a read-only credential scoped only to required organizations/repositories.
3. Catalog Locations can be registered only from controlled source repositories; all `$text`, `$json`, and `$yaml` placeholders are reviewed.
4. If users are not allowed to read private repositories, do not use a broad service credential to read on their behalf; use delegated credentials or disable the corresponding resolvers.
5. Scaffolder uses `RepoUrlPicker` with `allowedHosts`, `allowedOwners`, `allowedRepos`, while backend/custom actions revalidate inputs.
6. Enable `scaffolder.requireScmUserCredentials` when built-in SCM actions should require user tokens within supported scopes.
7. Custom actions read/write strictly inside `ctx.workspacePath` via `resolveSafeChildPath`.
8. Proxy uses fixed upstreams, `credentials: require`, `GET` method, and minimal headers.
9. Network egress blocks metadata/private ranges and opens only required integration targets.
10. CI runs URL validation, redirect, path traversal, symlink, and permission tests before publishing the backend.

## 12. Hands-On Exercise

A Backstage portal integrates Catalog with GitHub Enterprise, Scaffolder, and an internal CI system. Users can register Catalog Locations, select repositories to create new services, and view build logs.

Design:

1. `backend.reading.allow` permitting only GitHub Enterprise hosts/paths and required public docs.
2. Handling rules for `$text`, `$json`, and `$yaml` to prevent reading repositories beyond user permissions.
3. A URL validator permitting only HTTPS and organization-approved hosts, owners, repos, and paths.
4. An egress policy blocking loopback, private IPs, link-local, and cloud metadata.
5. A redirect policy revalidating every hop and never forwarding credentials across origins.
6. A Scaffolder template using `RepoUrlPicker` with allowed hosts/owners/repositories.
7. A custom action using `resolveSafeChildPath` for filenames and target paths.
8. A CI proxy allowing `GET` only, requiring Backstage credentials, and forwarding only required headers.
9. A test matrix covering SSRF, DNS rebinding, redirects, path traversal, symlinks, and private repository reads.

**Completion criteria:** no code path lets arbitrary input cause the backend to reach hosts outside the allowlist or read files outside the base; redirects/DNS are checked; URL Reader does not grant out-of-policy read capabilities on users' behalf; Scaffolder and proxy use least-privilege credentials; denial cases are tested.

## Official References

- [Backstage – Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage – Catalog Descriptor Format and Substitutions](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – FetchUrlReader API](https://backstage.io/api/next/classes/_backstage_backend-defaults.packages_backend-defaults_src_entrypoints_urlReader.FetchUrlReader.html)
- [Backstage – Security Advisory GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
- [Backstage – Release v1.47.0: Redirect Validation](https://backstage.io/docs/releases/v1.47.0/)
- [Backstage – Adding Software Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage – resolveSafeChildPath API](https://backstage.io/api/next/functions/_backstage_backend-plugin-api.index.resolveSafeChildPath.html)
- [OWASP – SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
