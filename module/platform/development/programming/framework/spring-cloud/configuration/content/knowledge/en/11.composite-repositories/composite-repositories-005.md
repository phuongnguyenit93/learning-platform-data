# Scope of Application, Profile, and Label Across Backends

A composite repository allows a single Spring Cloud Config Server to read configuration from multiple backends and merge the results into one `Environment` returned to the client. A configuration request is still identified by three selectors: **application**, **profile**, and **label**. When using composite, these three values are forwarded to each member `EnvironmentRepository`; each backend uses them in the manner appropriate for its storage type.

The key principle to grasp is that composite does not automatically create an independent application/profile/label set for each backend. In a standard composite setup, a single client request is dispatched to member repositories with the same selector tuple. Backends may map those selectors to filenames, directories, Git branches, or resource versions according to their own rules. If backends interpret selectors inconsistently, results may miss sources, fail during retrieval, or yield unpredictable values.

## 1. Composite Repository Receives One Request and Calls Multiple Backends

Clients call Config Server using an endpoint of the form:

```text
/{application}/{profile}/{label}
```

Example:

```text
http://localhost:8888/orders-service/prod/release-2026.11
```

This request carries three selectors:

- `application = orders-service`
- `profile = prod`
- `label = release-2026.11`

The composite repository passes these selectors to each member repository. Each repository looks up matching data and returns an `Environment` or property sources for composite to aggregate. Config Server combines the sources according to the configured precedence order and returns a unified response.

```mermaid
flowchart TD
    C[Client: orders-service / prod / release-2026.11] --> S[Config Server]
    S --> CR[Composite EnvironmentRepository]
    CR --> G[Git repository: shared]
    CR --> N[Native repository: application files]
    CR --> T[Git repository: team config]
    G --> P[Combine PropertySources]
    N --> P
    T --> P
    P --> E[Environment response]
    E --> C
```

Each backend receives the same application, profile, and label, while how each backend locates data depends on its implementation and individual configuration.

## 2. Scope of Application

`application` identifies the application the client needs configuration for. The value typically comes from `spring.application.name`, such as `orders-service`, `inventory-service`, or `billing-api`.

In composite, the same application is passed to all member repositories. Each backend can use that name differently:

| Backend | How Application Is Typically Mapped |
|---|---|
| Git | Filenames such as `orders-service.yml`, `orders-service-prod.yml`; can be combined with `search-paths` and `{application}`. |
| Native | Filenames on the filesystem/classpath or the `{application}` placeholder in `search-locations`. |
| Path-based backends such as Vault | The application name segment can participate in building paths or keys per backend convention. |

For example, two Git repositories can both hold configuration for `orders-service`, while serving two different scopes:

```text
shared-config/
└── orders-service.yml

team-config/
└── orders-service.yml
```

The `shared-config` repository can contain shared properties managed by the platform; `team-config` holds configuration managed by the orders team. Both still receive application `orders-service`. Having the same filename causes no file-level conflict because they live in two separate repositories; key collisions are resolved by property source order when composite merges them.

If a backend uses a different application name than the client, an explicit mapping convention or a custom implementation is required. Standard composite does not infer that `orders-service` in repository A corresponds to `order-api` in repository B.

## 3. Scope of Profile

`profile` describes the configuration group the client is requesting, usually environments such as `dev`, `test`, `staging`, or `prod`. Composite passes the same profile or list of requested profiles to the member backends.

Each backend interprets profiles according to its storage mechanism:

- Git looks for profile-suffixed files, such as `application-prod.yml` and `orders-service-prod.yml`.
- Native looks up resources by filename or directories built from the `{profile}` placeholder in `search-locations`.
- Path-based backends can incorporate the profile into secret paths or names according to their own rules.

Example of a Git repository:

```text
shared-config/
├── application.yml
└── application-prod.yml
```

And a Native repository:

```text
/etc/config-server/team-config/
└── orders-service/
    ├── orders-service.yml
    └── orders-service-prod.yml
```

When a client requests `orders-service/prod`, the Git backend can pull shared configuration for profile `prod`, while the Native backend pulls the application's dedicated file for profile `prod`. Both backends handle the same profile without needing identical directory layouts.

### Multiple Profiles

If a client requests multiple profiles, such as `prod,region-apac`, composite passes that profile list to each backend. Each backend must be able to locate and combine the corresponding documents. Profile order can affect the result, so standardize how multiple profiles are used and verify the `profiles` field alongside the `propertySources` list in the response.

Do not assume every backend supports multiple profiles identically. For backends with custom naming or path rules, inspect how the implementation handles profile lists and the active separator.

## 4. Scope of Label

`label` selects a version or resource scope in the backend. Composite forwards the client-requested label to member repositories; the meaning of `label` depends on the backend type:

| Backend | Common Meaning of Label |
|---|---|
| Git | Branch, tag, or commit used to read the repository. |
| Native | Can use `{label}` in `search-locations` to pick a directory/resource; labels do not create version history automatically. |
| Other backends | May map to a version, a path, or have no Git equivalent; consult the specific implementation's documentation. |

For example, with two Git repositories in the same composite, if a client sends label `release-2026.11`, both repositories must be able to serve that label per their configuration. If one repository only has branch `main` and lacks a matching tag/branch, the request may fail or omit sources depending on backend behavior.

With the Native backend, you can use the label in the path:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo/{application}/{profile}/{label}
```

Then the request `orders-service/prod/release-2026.11` maps to the corresponding directory. However, this is purely a path convention created by configuration; the filesystem does not guarantee that the directory is an immutable or rollback-safe version.

### Label Rules in Composite

In a standard composite setup, the client sends one label for the entire request. Do not assume each repository can receive an independent label simply by declaring multiple backends. The safe approach is standardizing branch/tag names across Git repositories or choosing a release label present in all required sources.

If backends require completely different release cadences or branch names, design an explicit mapping convention, use a custom repository adapter, or split into appropriate endpoints/Config Servers. Avoid relying on differing default labels without verifying the behavior of your Spring Cloud Config version.

## 5. Composite Example with Two Git Backends

Suppose an organization wants to split platform configuration and service-team configuration into two repositories:

```text
shared-config/
├── application.yml
├── application-prod.yml
└── orders-service.yml

team-orders-config/
├── orders-service.yml
└── orders-service-prod.yml
```

Declaring composite in Config Server:

```yaml
spring:
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
            search-paths:
              - .
          - type: git
            uri: https://git.example.com/teams/orders-config.git
            default-label: main
            search-paths:
              - .
```

With a client requesting:

```text
/orders-service/prod/main
```

both Git backends are queried for application `orders-service`, profile `prod`, and label `main`. The first backend supplies platform configuration; the second supplies orders-team configuration.

Order in the composite list matters for precedence. A repository listed earlier has higher precedence than one listed later when keys overlap. Therefore, if organizational policy allows service teams to override platform configuration, arrange the order or structure property sources to match that goal and verify actual output. Do not infer precedence order from repository names.

Git backends should share common labels like `main` or synchronized release tags. If a backend requires a dedicated branch, verify how a shared label request resolves before deploying.

## 6. Composite Example Combining Git and Native

Another model is pulling standard configuration from Git while supplementing environment-specific configuration from the filesystem:

```yaml
spring:
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
          - type: native
            search-locations:
              - file:/etc/config-server/{application}/{profile}
```

For request `orders-service/prod/main`:

- The Git backend receives `orders-service`, `prod`, `main` and reads shared configuration by file/profile on that Git label.
- The Native backend receives the same application, profile, and label; `search-locations` maps application/profile to a filesystem directory. In this example, `label` does not appear in the path, so it does not select a distinct Native version.

That means the Git backend can be pinned by branch/tag, while the Native backend reads whatever is currently mounted in the directory. Both sources participate in one Environment, yet their versioning guarantees and rollback capabilities differ. If you need a fully reproducible deployment, version Native snapshots or move that configuration into a versioned backend.

When the same key appears in both Git and Native, composite order determines which source has higher precedence. Inspect the Environment response to verify `propertySources` order and the selected value.

## 7. Selector Matrix by Backend

The following table summarizes how the same request maps across common backend types:

| Selector | Git Backend | Native Backend | Notes in Composite |
|---|---|---|---|
| Application | Filenames and search paths | Filenames, directories, or `{application}` | Same application is passed to every backend. |
| Profile | File suffixes like `-prod` | File suffixes or `{profile}` in path | Same profile/profile list; each backend has its own lookup rules. |
| Label | Branch, tag, commit | `{label}` in path if configured | Single shared request label; no per-backend label by default. |
| Precedence order | Property sources created by Git repository | Property sources from discovered resources | Backend order in composite affects precedence on overlapping keys. |
| Version metadata | Can reflect Git commit | No built-in commit ID | Metadata and rollback depend on the backend. |

For other backends such as Vault or custom repositories, determine clearly how the implementation maps application/profile/label. Do not assume a label is always a Git branch or that every backend shares the same version selection capabilities.

## 8. When Selectors Are Incompatible Across Backends

Common failures arise when one backend cannot handle the same selectors as the rest:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Composite request errors when using a release label | One Git repository lacks the matching branch/tag/commit. | Synchronize labels across repositories or use a shared release convention. |
| Application-specific config is missing | One backend uses a different naming convention or omits `{application}` in search paths. | Check application names and layout for each backend. |
| Only production config is missing | Backend lacks a profile-suffixed file or profile path does not match. | Check the profile sent by the client and matching filenames/paths. |
| Native returns config from an unintended directory | `{label}` or `{profile}` mapped incorrectly, or relative path changed. | Use explicit paths and verify resolved paths after placeholder substitution. |
| Value overridden by another backend | Overlapping keys and unexpected composite order. | Check repository order and `propertySources`. |
| One source updates while the other does not | Backends have different update/versioning lifecycles. | Record per-source versions and manage releases synchronously. |

When errors occur, test the same selector tuple against each backend individually if possible. Comparing application, profile, label, version, and discovered documents helps pinpoint which backend is incompatible.

## 9. Inspecting the Returned Environment

Call Config Server's Environment API with the exact selectors the client uses:

```bash
curl -i http://localhost:8888/orders-service/prod/main
```

In the JSON response, inspect:

- `name`: the application processed by the server.
- `profiles`: the profile or profile list applied.
- `label`: the label selected by the request.
- `version` and `state`: version/state metadata if supplied by the backend.
- `propertySources`: the name of each source and their order.

To investigate an overridden key, search for that key across all property sources and record the backend or source file. Property source names usually contain the path or repository identifier to trace origin.

If you need to know whether a specific backend was queried, combine the Environment response with Config Server logs. A response missing a property source can stem from a missing file, unmatched selectors, an unreachable backend, or how the repository processes data; inspect the root exception before drawing conclusions.

## 10. Selector Design Principles in Composite

To keep composite predictable and operable:

1. **Standardize application names:** use the same service name in clients, config files, and backend paths.
2. **Standardize profiles:** align on `dev`, `test`, `staging`, `prod`; avoid using different names for the same environment across repositories.
3. **Standardize labels:** across multiple Git repositories, create matching branches/tags or a shared release convention. For backends without native labels, document their mapping or limitations clearly.
4. **Keep layouts recognizable:** organize files and directories consistently by application/profile, and use deliberate search paths.
5. **Design precedence order:** decide which backend owns overrides on key collisions, then verify via the Environment response.
6. **Track versions per source:** composite does not automatically give backends a shared commit history. Record each source's version at release time.
7. **Test compatibility:** run representative requests for every critical application/profile/label combination before pushing changes to production.

If each backend needs a completely different set of selectors, revisit composite boundaries. You can split Config Servers by configuration domain or build a custom adapter to map requests under controlled rules. Mapping behavior should be tested and documented to prevent inconsistent results.

## 11. Summary

- A composite repository receives one application/profile/label request and passes the same selectors to each member backend.
- Application identifies the service; profile identifies the configuration group; label selects the version or resource according to backend capability.
- Git typically interprets label as a branch/tag/commit; Native only uses label when search locations are configured to map it to resources.
- Backends may use different file layouts, paths, and lookup rules despite receiving identical selectors.
- A standard composite request does not pass an independent label to each backend; standardize labels or design custom mapping.
- Repository order in composite governs precedence when keys overlap; inspect `propertySources` to confirm.
- Record versions per backend and verify critical application/profile/label combinations so configuration remains traceable and reproducible.
