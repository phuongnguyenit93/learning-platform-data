# Controlling URL Read Permissions and Allowed Content Sources in Backstage

## 1. Why Must the Backend Restrict Readable Sources?

The Backstage backend frequently fetches content from external systems to process Catalog entities, API documentation, metadata, and files referenced inside descriptors. For example, a `catalog-info.yaml` may reside in a Git repository; an API entity may fetch an OpenAPI definition from a URL; or a `$text`, `$json`, or `$yaml` placeholder may instruct the backend to load content from another source.

This URL-reading capability lets the **Software Catalog** connect many data sources, but also creates a critical security boundary: requests originate from the Backstage server, which may have access to internal networks, cloud services, database proxies, or endpoints containing sensitive information. If untrusted users or data can make the backend fetch arbitrary URLs, the system risks being abused to reach resources users cannot access directly.

In the **DEVOPS_BACKSTAGE** module, the Catalog underpins ownership metadata, Software Templates, TechDocs, and DevOps integrations. The backend must read organization-approved catalog and documentation sources while restricting which network destinations can be reached using the backend's credentials.

Backstage provides the `backend.reading.allow` configuration to declare hosts and paths that the default URL reader is allowed to fetch. This is a **backend read source allowlist**, not a list of entities permitted for ingestion and not a per-user permission check.

## 2. Distinguishing Three Control Layers

When a URL is used in the Catalog, identify which layer governs it:

| Mechanism | Configuration | What It Controls |
| --- | --- | --- |
| URL reader allowlist | `backend.reading.allow` | Hosts/paths the backend may fetch via the generic URL reader |
| Catalog entity rules | `catalog.rules` or `catalog.locations[].rules` | Entity kinds permitted for ingestion from a Catalog source |
| Backstage permission system | Permission policies and plugin permissions | Which users may perform a specific Catalog/API action |

For example, `backend.reading.allow` may allow the backend to read `catalog.example.com/backstage/org.yaml`. Catalog rules decide whether descriptors inside that file can ingest `Group`, `Component`, or `Template` entities into the Catalog. Permission policies decide whether a user can call an API like location analysis or perform protected Catalog actions.

These three mechanisms complement each other. Allowing a host does not mean every entity from that host is valid; allowing an entity kind does not mean the backend may fetch arbitrary URLs; and being signed in does not automatically grant permission for every action.

## 3. Configuring `backend.reading.allow`

The allowlist is declared in the `backend.reading` section of the application configuration used by the backend:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
      - host: '*.docs.example.org'
```

Each entry declares an allowed host. `host` can be a specific hostname or a subdomain wildcard in supported syntax. For example, `*.docs.example.org` is a valid subdomain wildcard; mid-hostname wildcards like `prod.*.example.org` are invalid.

For specific hostnames, add only hosts the backend genuinely needs to read. Avoid overly broad domains or wildcards spanning multiple systems with different trust levels. The allowlist should reflect content sources with clear ownership and purpose, such as an internal catalog store, schema server, or approved documentation domain.

### Restricting Paths with `paths`

You can further restrict allowed paths on a host:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
        paths:
          - /backstage/
      - host: schemas.example.net
        paths:
          - /openapi/
          - /asyncapi/
```

With this configuration, the generic URL reader may only read paths under `/backstage/` on `catalog.example.com`, and `/openapi/` or `/asyncapi/` on `schemas.example.net`. Paths match on segment boundaries: `/openapi/` covers that path and its subpaths, and should not be treated as an arbitrary string prefix matching `/openapi-malicious/`. If `paths` is omitted, any path on the allowed host can be read.

Illustrative examples:

| URL | Result with `host: catalog.example.com`, `paths: ['/backstage/']` |
| --- | --- |
| `https://catalog.example.com/backstage/org.yaml` | Allowed by host/path |
| `https://catalog.example.com/backstage/groups/team.yaml` | Allowed by host/path |
| `https://catalog.example.com/openapi/schema.yaml` | Rejected because path is outside allowlist |
| `https://other.example.com/backstage/org.yaml` | Rejected because host does not match |

Host/path rules only determine whether the URL falls within the configured read scope. Connections can still fail due to DNS, TLS, network egress, authentication, response status, or invalid content.

## 4. Standard Source Integrations vs. Generic URL Reader

Backstage includes integration readers for common source control platforms such as GitHub, GitLab, and Azure DevOps. When the corresponding integration is configured, the reader understands URLs for that platform and uses backend-configured credentials to read private repository content.

Example GitHub integration configuration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` must be supplied from a secret manager or backend runtime environment, with least-privilege read access to required repositories. Never place tokens in URLs, `catalog-info.yaml`, annotations, or frontend configuration.

`backend.reading.allow` is primarily for allowing URLs outside Backstage's known integration points, such as an internal schema domain or private documentation server. When using the generic reader for such sources, declare the corresponding host/path in the allowlist.

Do not add every integrated host to `backend.reading.allow` out of habit. Use the proper integration reader for supported platforms and open the allowlist only for generic sources that genuinely require it. Also, do not assume a URL will automatically be readable just because it is on GitHub/GitLab: the URL must match formats supported by the integration reader, the backend must have access rights, and network connectivity must allow it.

## 5. Where the URL Reader Is Used

The URL reader does not only serve `catalog.locations`. Several other Backstage features may ask the backend to load content from URLs.

### Static Catalog Locations

```yaml
catalog:
  locations:
    - type: url
      target: https://catalog.example.com/backstage/org.yaml
```

The backend reads the YAML file at the URL to find entity descriptors or a `Location` entity listing child targets. The URL must be supported by the corresponding reader and fall within permitted sources.

### Placeholders in Entity Descriptors

Descriptors can reference external content via `$text`, `$json`, or `$yaml`. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: https://schemas.example.net/openapi/payments.yaml
```

Here, the Catalog must fetch the OpenAPI file to substitute the placeholder in the entity. If the URL does not match a configured integration reader or an allowed host/path, the read step fails. Allowlist rules must account for both root URLs and referenced URLs pulled in by descriptors.

### Other Backend Plugins

TechDocs or internal plugins may also use `UrlReaderService` to fetch source content. When evaluating a plugin, determine which integration reader or generic URL reader it uses and which host/path configs apply. Never assume restrictions apply only to the Catalog.

## 6. Distinguishing URL Sources and File Sources

`backend.reading.allow` controls URLs read via the generic URL reader. For `type: file`, the backend reads files from the filesystem; allowing URLs does not govern local file read access.

Example file location in a development environment:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/catalog-info.yaml
```

Relative paths are resolved against the backend's working directory/runtime. Thus, a file present on a developer's machine may not exist in the container. Restrict mounted directories and filesystem read permissions of the backend user, and never let locations point to config files or secrets.

File locations are suited mainly for local development, testing, and sample data. For production data, prefer Git sources or governed content repositories with audit trails, unless the deployment architecture has an explicit reason to use the filesystem.

## 7. Complete Allowlist Example for an Internal Portal

Suppose the portal needs to read metadata from an internal catalog store and OpenAPI definitions from a schema server. Configuration could look like:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
        paths:
          - /backstage/
      - host: schemas.example.net
        paths:
          - /openapi/

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  locations:
    - type: url
      target: https://catalog.example.com/backstage/org-catalog.yaml
```

In this example:

- The generic reader is allowed to read files under `/backstage/` on `catalog.example.com`.
- The generic reader is allowed to read OpenAPI definitions under `/openapi/` on `schemas.example.net`.
- GitHub URLs are handled via the configured integration reader; the token exists only in the backend environment.
- The Catalog location declares one specific source to ingest. The allowlist does not register locations automatically or crawl other repositories.

In production, manage the allowlist like infrastructure configuration: review changes, restrict who can edit it, and deploy via the backend rollout workflow. A broad wildcard can accidentally expose many hosts that operations never intended to trust.

## 8. An Allowlist Is Not Per-User Read Authorization

This is the most important security takeaway of this topic. `UrlReaderService` operates in the **backend's service context**. The reader uses the network reachability and credentials configured for the backend; it does not automatically act on behalf of the end user to check read permissions on the Git provider or content system.

Example: User A lacks access to a private repository. However, the Backstage backend holds a GitHub token authorized to read that repository. If a feature allows User A to trigger placeholder resolution from that private repository, the backend can fetch the content using its own credentials. A URL being in the allowlist does not prove User A is permitted to view that content.

Therefore:

- Never treat `backend.reading.allow` as a permission policy.
- Do not let untrusted users freely supply descriptors or URLs for the backend to read using high-privilege credentials.
- Evaluate features using `$text`, `$json`, `$yaml` placeholders and location analysis APIs; fetched content may exceed a user's direct access rights.
- If this service-context model is unacceptable, consider disabling or replacing the relevant resolver/placeholder processor with one enforcing appropriate authorization checks.
- Issue read-only credentials scoped to only the repositories/organizations the backend must access.

When the permission system is enabled, the Catalog location analysis endpoint requires the `catalog.location.analyze` permission. Grant this permission only to users authorized to inspect those sources. Even then, permission to call the analysis endpoint does not turn `UrlReaderService` into delegated user authorization; both layers must be managed.

## 9. Distinguishing URL Allowlists from Catalog Rules

Catalog rules restrict which **entity kinds** are ingested. According to default settings described in Backstage documentation, the Catalog permits `Component`, `API`, and `Location`; to ingest `Group`, `User`, `System`, `Domain`, or `Template`, appropriate rules must be configured.

Example:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location]

  locations:
    - type: url
      target: https://catalog.example.com/backstage/org.yaml
      rules:
        - allow: [Group, System, Domain]
```

Global rules allow common kinds from locations; location-specific rules additionally allow organizational kinds from `org.yaml`. If `catalog.rules` is declared, the new configuration replaces the defaults, so keep any default kinds the system still needs to ingest.

The two layers operate independently:

| Scenario | Outcome |
| --- | --- |
| Host blocked by `backend.reading.allow` | Backend cannot fetch URL via generic reader, even if Catalog rules allow `Component` |
| Host allowed but kind rejected by Catalog rules | Content can be fetched, but entity is not ingested |
| Both host and kind allowed | Ingestion still must pass parsing, validation, and other processors |
| User lacks permission for protected endpoint | Request is rejected at permission layer, independent of host allowlist |

## 10. SSRF Risks and Defenses

**Server-Side Request Forgery (SSRF)** occurs when an attacker causes the backend to send requests to destinations the backend can reach but the attacker cannot reach directly. The URL reader is a surface requiring control because the backend may sit inside an internal network and hold credentials to external systems.

Defenses:

1. **Minimal allowlist:** declare only genuinely required hosts; add `paths` to narrow URL scopes.
2. **Disallow sensitive endpoints:** never add cloud instance metadata endpoints, localhost, internal addresses, or management endpoints to the allowlist without explicit need and strict controls.
3. **Control redirects:** trust only hosts free of open redirects; verify redirect chains comply with the allowlist per your URL reader version.
4. **Network egress:** use firewalls, proxies, or network policies so the backend cannot reach unnecessary sensitive subnets and services.
5. **Controlled sources:** prefer organization-managed Git hosts/content stores with audit trails and review workflows.
6. **Least-privilege credentials:** the URL reader should never hold org-wide admin tokens if it only needs to read a few repositories.
7. **Monitor and patch dependencies:** keep `@backstage/backend-defaults` and Backstage packages on patched versions.

### Note on URL Reader Redirect Vulnerability

On 2026-01-21, Backstage published advisory GHSA-q2x5-4xjx-c6p9 regarding potential SSRF in `FetchUrlReader`: an allowlisted host with an open redirect could forward requests to internal or sensitive URLs outside the allowlist in affected versions. Published patched versions include `@backstage/backend-defaults` 0.12.2, 0.13.2, 0.14.1, and 0.15.0. These are patched releases corresponding to the version branches listed in the advisory, not a single version comparison across all branches; check your actual dependencies in the lockfile and upgrade to the matching patched release or newer.

Do not rely on the allowlist alone to prevent SSRF. Combine patched versions, trusted hosts, path restrictions, and network egress controls. During Backstage upgrades, inspect release notes for redirect-chain validation and URL reader changes.

## 11. Checklist for Reviewing a URL Before Allowing It

Before adding a host/path to `backend.reading.allow`, answer:

1. **Who owns the host?** Does it belong to the organization or an approved vendor?
2. **What content does the backend need to read?** Just one catalog directory, one schema, or the entire host?
3. **Is there an integration reader?** If so, configure the integration and credentials properly before opening the generic allowlist.
4. **Can paths be restricted?** Allow only `/backstage/` or `/openapi/` instead of the entire host if sufficient.
5. **Does the host redirect?** Check for open redirects and ensure your running URL reader version validates redirects against the allowlist.
6. **Which sensitive networks can the backend reach?** Ensure network policies block metadata endpoints, localhost, or unnecessary internal subnets.
7. **Is the content sensitive?** If the backend reads using its own credentials, users triggering the action might receive data beyond their direct permissions.
8. **Who can modify the allowlist?** Restrict config edit permissions, require review, and keep an audit trail.

Example manual verification for a candidate URL:

| Question | Example Expected Outcome |
| --- | --- |
| Host | `catalog.example.com` owned by platform team |
| Path | `/backstage/` contains only reviewed catalog descriptors |
| Reader | Generic reader or integration reader clearly identified |
| Authentication | Backend credential has read-only access to this source |
| Redirect | No redirects to unapproved hosts/paths |
| Network | Egress policy blocks metadata and management endpoints |
| Owner/review | Platform team is accountable and a reviewer exists |

Only after clarifying these conditions should the host/path be added to deployment configuration.

## 12. Hands-On Practice

Practice in an authorized development or staging environment without using sensitive production resources or metadata endpoints:

1. Create a test host `catalog.example.com` and place a descriptor under `/backstage/`.
2. Configure `backend.reading.allow` with the specific host and path `/backstage/`.
3. Declare a static `catalog.locations` entry pointing to that descriptor file; start the backend and verify the entity is ingested.
4. Attempt to read another path on the same host, such as `/private/secret.yaml`, and confirm the URL reader rejects it per the allowlist.
5. Attempt an unallowed host and confirm it is rejected.
6. If GitHub integration is available, register a private GitHub source with a read-only test token; verify the backend reads it via the integration reader.
7. Test a descriptor with a `$text` placeholder pointing to a URL outside the allowlist to observe the error and identify the URL reader layer causing it.
8. Test Catalog rules with a descriptor whose kind is outside the allowlist; distinguish URL read errors from kind policy errors.
9. Inspect logs and confirm no tokens, Authorization headers, or secret contents are printed.
10. Record the deployed `@backstage/backend-defaults` version and check relevant security advisories.

Result matrix to record:

| Test Case | Expected Result | Notes |
| --- | --- | --- |
| Allowed host/path | URL reader fetches content | ... |
| Allowed host, blocked path | URL reader rejects | ... |
| Unallowed host | URL reader rejects | ... |
| Integration reader with valid credentials | Reads source belonging to integration | ... |
| Entity kind blocked by Catalog rules | Content fetched but entity not ingested | ... |
| Insufficient credential permissions | Source control denies; logs do not leak secrets | ... |

## 13. Checklist and Completion Criteria

Before enabling Backstage URL reading capabilities, confirm:

- [ ] `backend.reading.allow` contains only hosts the backend genuinely needs to read.
- [ ] `paths` is used to narrow URLs when a host serves multiple types of content.
- [ ] Wildcards follow supported syntax only and do not cover unrelated domains.
- [ ] Git sources have appropriate integration readers and backend credentials where needed.
- [ ] Generic URL reader is opened only for sources outside configured integration points.
- [ ] File sources are governed per runtime filesystem and never point to secrets.
- [ ] `catalog.rules` is configured separately to restrict entity kinds; not confused with URL allowlists.
- [ ] Users are granted appropriate permissions for endpoints such as `catalog.location.analyze`.
- [ ] Service-context risks of `UrlReaderService` and placeholder resolvers have been evaluated.
- [ ] Allowed hosts have no dangerous open redirects; redirect chains are validated by a patched version.
- [ ] Network egress blocks instance metadata and unnecessary internal endpoints.
- [ ] Backstage dependencies are cross-checked against security advisories and updated to patched releases.
- [ ] Owners, reviews, and audits exist for all allowlist changes.

Learners complete the topic **Data Ingestion — Controlling URL Read Permissions and Allowed Content Sources** when they can configure hosts/paths in `backend.reading.allow`, distinguish URL readers from Catalog rules and permission policies, test Git/file/placeholder sources, and explain how to mitigate SSRF and service-context credential risks. This is the security foundation required for **DEVOPS_BACKSTAGE** to ingest Catalog metadata, API definitions, and integrated content from trusted sources.

## References

- [Backstage — Descriptor Format: Substitutions in the Descriptor Format](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md#substitutions-in-the-descriptor-format)
- [Backstage — FetchUrlReader API](https://backstage.io/api/next/classes/_backstage_backend-defaults.packages_backend-defaults_src_entrypoints_urlReader.FetchUrlReader.html)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage Security Advisory GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
