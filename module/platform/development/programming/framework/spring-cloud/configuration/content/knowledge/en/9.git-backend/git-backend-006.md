# search-paths and Placeholders by Application, Profile, or Label

The Spring Cloud Config Server Git backend can read configuration from multiple directories within the same repository. The `search-paths` property declares the directories where the server should look for configuration files. Within these paths, you can use `{application}`, `{profile}`, and `{label}` placeholders to select directories based on the current request.

This organization is helpful when a repository holds many applications, environments, or configuration lines. Rather than placing every file at the root directory, teams can separate by scope and let Config Server locate the right folders based on information sent by clients. You must understand how placeholders are substituted on the Git backend side, how directories are combined, and how to inspect property sources to avoid reading the wrong configuration.

## 1. What problem does search-paths solve?

A small repository might place all configuration files in the root directory:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

As the number of applications and profiles grows, the root directory can become hard to manage. Filenames still indicate application and profile, yet teams want to separate ownership boundaries, shared configuration, and release-specific configuration into distinct directories.

For example, it can be organized as:

```text
config-repo/
├── shared/
│   ├── application.yml
│   └── application-prod.yml
├── applications/
│   ├── orders-service/
│   │   ├── orders-service.yml
│   │   └── orders-service-prod.yml
│   └── payment-service/
│       ├── payment-service.yml
│       └── payment-service-prod.yml
├── profiles/
│   ├── dev/
│   │   └── application-dev.yml
│   └── prod/
│       ├── application-prod.yml
│       └── orders-service-prod.yml
└── snapshots/
    ├── main/
    │   └── application.yml
    └── release-2026.11/
        └── application.yml
```

Config Server needs instructions to search inside these directories. That is the role of `spring.cloud.config.server.git.search-paths`.

`search-paths` is a list of relative paths inside the Git working tree used by the Git backend. Each entry can be a concrete path or a pattern with placeholders and wildcards. The server locates configuration files matching the application/profile within the specified locations and adds them to the Environment returned to the client.

## 2. Static search-paths configuration

If the repository has a set of fixed directories, they can be declared directly:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          search-paths:
            - shared
            - applications
            - profiles
```

The configuration above instructs the Git backend to search for configuration files in `shared`, `applications`, and `profiles`. However, if each application lives in its own subdirectory, declaring only `applications` may not be enough to target those subdirectories. In that case, use placeholders or wildcards to describe deeper structures.

Paths in `search-paths` are resolved relative to the root of the checked-out repository. If you want to continue using files in the root directory, you can add `.` to the search path list. If all configuration has been moved into subdirectories, you do not need to include the root directory.

Declare explicit paths and limit the search scope. An overly broad pattern can cause the server to read files from other applications or produce too many property sources that are hard to reason about.

## 3. `{application}`, `{profile}`, and `{label}` placeholders

The Git backend supports three main placeholders in search paths:

| Placeholder | Substituted value | Request example |
| --- | --- | --- |
| `{application}` | Application name requested by the client | `orders-service` |
| `{profile}` | Profile requested by the client | `prod` |
| `{label}` | Git label requested | `release-2026.11` |

You can declare:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          search-paths:
            - shared
            - "applications/{application}"
            - "profiles/{profile}"
            - "snapshots/{label}"
```

Strings containing curly braces are wrapped in quotes so YAML treats them as scalars. When receiving the request:

```text
/orders-service/prod/release-2026.11
```

The search paths with placeholders expand to:

```text
shared
applications/orders-service
profiles/prod
snapshots/release-2026.11
```

The server searches for configuration files in these locations on the selected Git revision. For example, `{application}` gives each application its own directory; `{profile}` groups files by environment; `{label}` can be used when the repository has an internal directory structure tied to release labels.

Important note: `{label}` in a search path is the label name substituted into a directory path inside the already checked-out revision. The label still determines which branch, tag, or commit the Git backend reads. If label `release-2026.11` is chosen, the server first reads that Git revision, and then search path `snapshots/{label}` points to `snapshots/release-2026.11` inside that same revision. It is not a second Git checkout.

## 4. Combining search-paths with configuration filenames

Placeholders determine which directories to search; filename conventions still rely on application and profile. In the example above, the request has application `orders-service`, profile `prod`, and label `release-2026.11`. Some files the server may find are:

```text
shared/application.yml
shared/application-prod.yml
applications/orders-service/orders-service.yml
applications/orders-service/orders-service-prod.yml
profiles/prod/application-prod.yml
profiles/prod/orders-service-prod.yml
snapshots/release-2026.11/application.yml
```

Each directory can contain shared files or application/profile-specific files. Not every directory is required to contain every file type. If a file does not exist in one search path, the server proceeds to process the remaining sources.

Example contents:

```yaml
# shared/application.yml
platform:
  region: ap-southeast-1
  connect-timeout: 2s
```

```yaml
# applications/orders-service/orders-service.yml
orders:
  retry:
    max-attempts: 2
```

```yaml
# profiles/prod/orders-service-prod.yml
orders:
  retry:
    max-attempts: 4
  http:
    read-timeout: 10s
```

```yaml
# snapshots/release-2026.11/application.yml
platform:
  configuration-release: "2026.11"
```

For a production request of `orders-service`, matching files can contribute different keys to the Environment. Since `orders.retry.max-attempts` is declared in multiple places, inspect the property source order in the response to confirm which value takes effect.

Do not assume that directory order in Git or alphabetical order of filenames dictates precedence. Inspect the `propertySources` list returned by Config Server. When a key is declared repeatedly, the JSON response is the authoritative evidence showing which source comes first and which is overridden.

## 5. Using wildcards in search-paths

Besides placeholders, search paths can use wildcards to match multiple directories. Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          search-paths:
            - "shared"
            - "applications/*"
            - "teams/*/config"
```

Some scenarios where wildcards can be used:

- `applications/*`: searches inside direct subdirectories of `applications`.
- `teams/*/config`: searches inside each team's `config` directory.
- `*/{application}`: searches for an application directory under top-level category directories.

When combining wildcards with placeholders, verify whether the actual pattern matches your Git structure. Wildcards reduce repetitive configuration but can widen the search scope beyond what was intended. If two directories happen to contain the same key, multiple property sources may appear together and yield unpredictable results if precedence is not reviewed.

In repositories with hundreds of applications, broad patterns can force the server to search many locations. Balance flexibility with traceability; prefer a well-defined directory convention, and use wildcards only when the number of directories genuinely needs dynamic expansion.

## 6. Distinguishing search-path placeholders from value placeholders

Two syntaxes look similar but are processed at different stages.

**Search-path placeholders** use single curly braces:

```yaml
search-paths:
  - "applications/{application}"
  - "profiles/{profile}"
```

The Git backend replaces these placeholders with request metadata to determine which directories to search.

**Placeholders in configuration values** typically use `${...}` syntax:

```yaml
orders:
  service-name: ${spring.application.name}
  region: ${PLATFORM_REGION:ap-southeast-1}
```

This is a Spring Property Resolver placeholder. It is resolved when the application uses the Environment, according to available property sources and any default-value syntax. It does not control which Git directories Config Server searches.

Do not write `${application}` instead of `{application}` in `search-paths`; those are two different mechanisms. Conversely, do not use `{profile}` inside a configuration value when the goal is referencing a Spring property.

## 7. Querying and verifying results

After configuring the server, call the Environment endpoint with the appropriate application, profile, and label:

```bash
curl http://localhost:8888/orders-service/prod/release-2026.11
```

The JSON response contains a list of property sources. A shortened example:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "profiles/prod/orders-service-prod.yml",
      "source": {
        "orders.retry.max-attempts": 4,
        "orders.http.read-timeout": "10s"
      }
    },
    {
      "name": "applications/orders-service/orders-service.yml",
      "source": {
        "orders.retry.max-attempts": 2
      }
    },
    {
      "name": "shared/application.yml",
      "source": {
        "platform.region": "ap-southeast-1",
        "platform.connect-timeout": "2s"
      }
    }
  ]
}
```

This is an illustrative response explaining how to observe sources; actual source ordering and names depend on server processing. When verifying, check:

1. Whether `name` matches the application requested by the client.
2. Whether `profiles` includes the expected profile(s).
3. Whether `label` and `version` point to the revision intended for deployment.
4. Whether `propertySources[].name` shows that the expected directories were searched.
5. If a key appears in multiple sources, which source has higher priority according to the response order.

You can request YAML or properties to view the aggregated configuration:

```bash
curl http://localhost:8888/orders-service-prod.yml
curl http://localhost:8888/orders-service-prod.properties
```

The Environment JSON endpoint is more useful for diagnostics because it reveals metadata and individual property sources. YAML/properties endpoints are convenient to read or forward, but usually do not preserve full origin information the way the JSON response does.

If the server fails to return files from an expected directory, verify that `search-paths` bound properly, placeholders were substituted with expected values, the file exists in the requested revision, and the filename matches the application/profile.

## 8. Impact of multiple profiles and labels

When a client sends multiple profiles, such as `prod,observability`, Config Server may need to search files for each profile. Search paths containing `{profile}` should therefore be tested with that exact multi-profile request. Do not assume a profile string always maps to a single directory like `profiles/prod,observability`. Inspect the Environment JSON endpoint to confirm how the server expands profiles and constructs property sources in your running version.

Similarly, a label can be a branch, tag, or commit. If the label is a branch containing slashes, representing the label in the URL must follow Config Server's rules. When the `{label}` placeholder is used in a directory, the label name is placed into the path after the server processes the request. For complex branches or labels with special characters, test the endpoint first and use simple tag names if repository conventions allow.

The label selects the Git revision, whereas the `{label}` placeholder specifies a directory inside that revision. Do not use search paths to replace Git release workflows or simulate branches. To roll back, select a previously approved tag or commit, then confirm the Environment response reflects the desired revision.

## 9. Organizing a repository for multiple applications

A manageable structure typically separates by responsibility and repeats only what genuinely differs:

```text
config-repo/
├── shared/
│   ├── application.yml
│   └── application-prod.yml
├── applications/
│   ├── orders-service/
│   │   ├── orders-service.yml
│   │   └── orders-service-prod.yml
│   ├── payment-service/
│   │   ├── payment-service.yml
│   │   └── payment-service-prod.yml
│   └── inventory-service/
│       ├── inventory-service.yml
│       └── inventory-service-prod.yml
├── profiles/
│   ├── dev/
│   │   └── application-dev.yml
│   ├── staging/
│   │   └── application-staging.yml
│   └── prod/
│       └── application-prod.yml
└── snapshots/
    ├── main/
    └── release-2026.11/
```

You can start with these search paths:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          search-paths:
            - "shared"
            - "applications/{application}"
            - "profiles/{profile}"
            - "snapshots/{label}"
```

With this structure:

- `shared` holds values common to all applications.
- `applications/{application}` isolates configuration per service.
- `profiles/{profile}` holds environment-specific adjustments.
- `snapshots/{label}` should only be used if the repository truly needs internal directories corresponding to labels.

Using all four path types is not mandatory. If profiles are already fully represented via filename suffixes, you can omit `profiles/{profile}`. If there is no label-tied directory structure, omit `snapshots/{label}`; Git labels still work normally to select the revision. Avoid creating empty directories just to make the configuration look generic.

## 10. Common errors and diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Config Server cannot find application files | Directory name does not match `spring.application.name` or wrong placeholder | Compare request and expanded directories |
| Profile-specific config does not appear | Profile not passed or directory does not match `{profile}` | Check `profiles` in the Environment response |
| Label-specific directory is not read | Request label differs from directory name or Git revision lacks the path | Check `label`, `version`, and Git revision contents |
| File in subdirectory is not found | Path missing from `search-paths` or pattern does not match | Check Git backend configuration and `propertySources` response |
| Value overridden unexpectedly | Multiple search paths supply the same key | Inspect property source order and remove duplicate declarations |
| Config Server still returns stale data | Using a different label/branch or server has not fetched new revision | Check Git ref, fetch policy, and the `version` field |
| Placeholder is not substituted | Syntax error, placed in wrong property, or YAML parsing error | Use `{application}`, `{profile}`, `{label}` properly in search paths |
| Found configuration of another application | Wildcard too broad or shared directory has inappropriate service-specific keys | Narrow patterns and separate file ownership |

Troubleshooting should progress from the request to the repository:

1. Record the application, profile, and label the client actually sent.
2. Check the `spring.cloud.config.server.git.search-paths` configuration loaded by the server.
3. Substitute placeholders with request values to list the expected paths.
4. Confirm those paths exist in the selected Git revision.
5. Call the Environment JSON endpoint and inspect actual property sources.
6. Check duplicate keys and precedence order before editing files.

Do not edit files or add wildcards immediately when a property appears missing. First determine whether Config Server is searching the right directory; only then check filenames, profiles, labels, and precedence.

## 11. Security and search-path governance

Search paths determine which areas of the repository can contribute configuration to a request. If wildcards are too broad or directory conventions are lacking, an application could accidentally pick up keys from another team. Constrain paths by application, profile, and ownership scope; review `search-paths` changes as architectural changes to Config Server.

Operational principles:

- Do not place plaintext secrets in the repository; use a secret manager or encryption with managed keys.
- Restrict Git repository read access and protect backend credentials.
- Protect Config Server endpoints with TLS, authentication, and proper authorization.
- Do not expose Actuator or configuration APIs to public networks without controls.
- Review wildcards to avoid reading configuration belonging to unrelated services.
- Record the deployed label or commit so it can be reproduced and rolled back.
- Verify the JSON response after changing `search-paths` before rolling out to many clients.

Changing `search-paths` can affect many applications simultaneously. Test with a representative application/profile/label, verify all property sources and final values, and only then roll out the new server configuration to clients.

## 12. Usage guidelines

- Use `search-paths` to organize where Config Server looks for files in the Git working tree.
- Use `{application}` to isolate configuration by application name.
- Use `{profile}` to locate directories associated with an environment or profile.
- Use `{label}` when the repository has internal label-mapped directories; remember that the label still selects the Git revision.
- Use bounded wildcards and verify which directories are actually matched.
- Distinguish search-path placeholders `{application}` from Spring value placeholders `${...}`.
- Check the Environment JSON endpoint to confirm property sources, revision, and precedence order.
- Keep only necessary search paths, avoiding unintended expansion of read scope.

When the repository is divided into clear zones and search paths accurately reflect that structure, Config Server can locate configuration for many applications while preserving traceability. Application, profile, and label supply the request context; placeholders translate that context into Git paths; returned property sources show which files participated in building the client's Environment.

