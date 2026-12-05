# Wrong Application Name, Profile, Label, or Configuration File Location

When Config Client does not receive the expected configuration, the cause usually lies in one of four inputs: application name, profile, label, or file location in the repository. These values determine which context Config Server looks up and which revision it reads. If even one value is wrong, the server may return an empty Environment, return configuration for another application, or fail to find the file even though the Git repository is still accessible normally.

A reliable diagnostic approach is to inspect the request directly against Config Server first, then compare the metadata and **propertySources** in the response, and only then inspect Config Client. Avoid changing the file name, profile, and label all at once, as doing so obscures the original root cause.

## Learning Objectives

After this lesson, you will be able to:

- Read the Config Server Environment API endpoint properly.
- Distinguish between application name, profile, and label.
- Locate configuration files based on naming conventions and search paths.
- Inspect shared configuration, application-specific configuration, and profile-specific configuration.
- Use **propertySources** and **version** to identify the file/revision actually loaded.
- Classify 404 errors, empty Environments, wrong profiles, and wrong labels.
- Build a diagnostic runbook without exposing secrets.

## 1. The Four Inputs That Decide What Config Server Looks Up

A Config Server request typically has the form:

```text
GET /{application}/{profile}[/{label}]
```

| Component | Meaning | Example |
|---|---|---|
| **application** | Name of the application requesting configuration | **catalog-service** |
| **profile** | Profile or list of profiles to apply | **prod**, **prod,metrics** |
| **label** | Branch, tag, or commit selected on a supported backend | **config-release-2026.11** |
| File/search path | Location where Config Server searches for files in the repository | **catalog-service-prod.yml**, **config/catalog/** |

Full request example:

```bash
curl -i "https://config.internal.example/catalog-service/prod/config-release-2026.11"
```

The request above asks for configuration for application **catalog-service**, profile **prod**, at label **config-release-2026.11**. If any of the first three components in the request is wrong, file lookup may not yield the desired result.

File path is the next step: even if application/profile/label are right, a file will still not be loaded if it lies outside the search path or does not follow the name the backend is looking for.

## 2. Identify the Application Name the Client Actually Sends

Normally, Config Client takes the application name from **spring.application.name**:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:https://config.internal.example"
```

This name is used to build the request to Config Server. Application-specific configuration file names must match the application name according to the backend's convention, for example **catalog-service.yml** or **catalog-service-prod.yml**.

Config Client can also configure **spring.cloud.config.name** to specify a different context name. When this property is set, inspect the final value used by the client rather than looking only at **spring.application.name**.

Example intentionally using a different context name:

```yaml
spring:
  application:
    name: catalog-api
  cloud:
    config:
      name: catalog-service
```

In this case, the request may look up configuration under **catalog-service**. If the repository only has **catalog-api.yml**, that file may not be selected.

Things to check:

- Is **spring.application.name** set on the right application?
- Is an environment variable or command-line argument overriding the application name?
- Is **spring.cloud.config.name** configured?
- Does the name in the request URL match the file/context name in Git?
- Are there differences in hyphens, underscores, or letter case?

On a Linux filesystem, file names are case-sensitive. **Catalog-Service.yml** and **catalog-service.yml** can be two different names.

## 3. Check the Sent Profile

Config Client usually uses the active profile to request configuration. Example:

```yaml
spring:
  application:
    name: catalog-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
```

The client can explicitly configure the requested profile via **spring.cloud.config.profile**. If this property is set, verify whether it matches the profile you think the application is running with.

Common sources of confusion:

- Local machine is running **dev** while the deployment manifest enables **prod**.
- Profile is set via the **SPRING_PROFILES_ACTIVE** environment variable.
- Multiple profiles are active, such as **prod,metrics**.
- **spring.cloud.config.profile** overrides the intended profile.
- A profile is activated via a profile group or another deployment setting.

You can check the actual profile in startup logs or in the Environment response metadata. Do not infer the profile solely from a namespace name or deployment name.

### Multiple Profiles

Example request with two profiles:

```bash
curl -i "https://config.internal.example/catalog-service/prod,metrics"
```

Config Server aggregates sources for the requested profiles. Profile-specific files can all contribute properties. Inspect the **profiles** field in the response and the order of **propertySources** to see which profiles the server processed.

Do not arbitrarily add profiles to the URL just to “try until it works.” Each profile can change endpoints, credentials, or feature flags; only request the profiles the deployment actually intends to use.

## 4. Check the Label: Branch, Tag, or Commit

The label determines which backend revision Config Server uses. With a Git backend, the label is usually a branch, tag, or commit ID that Git can resolve.

Config Client can pin a label:

```yaml
spring:
  cloud:
    config:
      label: config-release-2026.11
```

If no label is set, Config Server uses the backend's default label. The default value can vary by configuration and version, so do not assume it is always **main** or **master**.

Label diagnostics:

1. Check **spring.cloud.config.label** on the client.
2. Check the label in the Environment API URL.
3. Confirm the branch/tag/commit exists on the remote repository.
4. Confirm Config Server has permission to fetch that ref.
5. Compare the **label** and **version** fields in the Environment response.
6. Check whether all Config Server replicas are on the same revision.

You can verify tags/branches on the Git side:

```bash
git ls-remote --heads --tags https://git.example.internal/platform/config-repo.git
```

If using a commit SHA, make sure the commit is still fetchable from the remote and has not been pruned from history accessible to the server. For production releases, a protected tag or a commit SHA recorded in a release manifest makes configuration easier to reproduce than a moving branch.

### Labels Containing Slashes

Branch names can contain slashes, such as **release/2026.11**. When using a label as a path segment, URL encoding and reverse proxy path decoding must be handled properly. If a proxy strips or decodes slashes before the request reaches Config Server, the server may receive the wrong label. Using simple tag names without slashes is usually easier to operate.

## 5. Configuration File Naming Conventions in a Git Backend

With the default Git backend, Config Server looks up configuration files by application and profile. A simple repository might have this structure:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── catalog-service.yml
├── catalog-service-prod.yml
├── inventory-service.yml
└── inventory-service-prod.yml
```

Meaning:

| File | Scope |
|---|---|
| **application.yml** | Shared configuration for all applications/profiles. |
| **application-prod.yml** | Shared configuration for the **prod** profile. |
| **catalog-service.yml** | Default configuration for Catalog. |
| **catalog-service-prod.yml** | Catalog configuration for the **prod** profile. |
| **inventory-service.yml** | Default configuration for Inventory. |
| **inventory-service-prod.yml** | Inventory configuration for the **prod** profile. |

For example, a request to **/catalog-service/prod** can aggregate the corresponding shared and application-specific files. You do not need to create every file for every application; only create files when there are properties to define.

File names must match the application name and profile. Common mistakes:

- Using **catalog.yml** when the application name is **catalog-service**.
- Naming it **catalog-service-production.yml** when the client requests the **prod** profile.
- Using the wrong file extension, such as **.yaml.txt**.
- Placing the file in a directory outside the search path.
- Committing the file to a different branch than the label the client is requesting.
- Having the file locally without pushing it to the remote.

## 6. Understand File Precedence and PropertySource Ordering

Config Server returns an Environment containing a list of **propertySources**. Each source usually has a name indicating the file or context that contributed the properties. This list matters when the same key is declared in multiple files.

Example:

```yaml
# application.yml
catalog:
  search:
    timeout: 5s
```

```yaml
# catalog-service-prod.yml
catalog:
  search:
    timeout: 2s
```

When requesting **catalog-service** and **prod**, the application/profile-specific source usually has higher precedence than the shared source. The effective value may be **2s**.

In the Environment response, look at the first element of **propertySources** first; sources are listed in order of precedence. Exact names and ordering depend on the backend and how sources are aggregated, so inspect the actual response instead of relying only on file names.

Abbreviated response example:

```json
{
  "name": "catalog-service",
  "profiles": ["prod"],
  "label": "config-release-2026.11",
  "version": "4f2c9a7d8e6b1c0a",
  "propertySources": [
    {
      "name": "https://git.example/config-repo/catalog-service-prod.yml",
      "source": {
        "catalog.search.timeout": "2s"
      }
    },
    {
      "name": "https://git.example/config-repo/application.yml",
      "source": {
        "catalog.search.timeout": "5s"
      }
    }
  ]
}
```

When inspecting the actual response, do not copy the entire **source** into tickets or logs if it contains passwords, tokens, or sensitive data. Only record property names and non-sensitive values needed for comparison.

## 7. Check Git Backend `search-paths`

If files live in subdirectories, Config Server needs to search the right subdirectories. The **spring.cloud.config.server.git.search-paths** property lets you declare one or more paths relative to the repository root.

Repository example:

```text
config-repo/
├── shared/
│   └── application.yml
└── services/
    ├── catalog/
    │   ├── catalog-service.yml
    │   └── catalog-service-prod.yml
    └── inventory/
        ├── inventory-service.yml
        └── inventory-service-prod.yml
```

Search paths configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          search-paths:
            - shared
            - services/catalog
            - services/inventory
```

If Config Server only searches the repository root, files in **services/catalog** may not be discovered. Compare the search paths against the actual location of the files in the selected commit.

Search paths can also use placeholders such as **{application}**, **{profile}**, or **{label}** depending on the capabilities of the Git backend:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          search-paths:
            - '{application}'
            - '{application}/{profile}'
```

When using placeholders, verify that the expanded path exists in the repository. A path containing a profile name may not exist for another profile; ensure the directory structure and fallback rules are appropriate.

## 8. Check the Native Backend and Filesystem File Locations

If Config Server uses the Native Environment Repository, files are read from the filesystem or classpath instead of Git. Configuration typically looks like:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/opt/config-repo
            - file:/opt/config-repo/{application}
```

Checks:

- Is the **native** profile activated on Config Server?
- Does the absolute path exist inside the container/VM running Config Server?
- Does the user running the process have read permissions on the files?
- Is the volume mounted at the right container path?
- Do placeholders **{application}** or **{profile}** resolve to valid directories?
- Is the file updated in the volume actually the file the process is reading?

Paths on a developer machine do not necessarily exist inside a container. For example, **C:\configs** on Windows is not equivalent to **/opt/config-repo** inside a Linux container.

If using a classpath location, the file must reside in the artifact/classpath according to the build layout. Replacing a file on the host without updating the artifact may not change the configuration source the server reads.

## 9. Use the Environment API to Verify Independently

Before inspecting Config Client, call Config Server directly with the exact application, profile, and label:

```bash
curl -i -H "Accept: application/json" "https://config.internal.example/catalog-service/prod/config-release-2026.11"
```

Inspect these fields:

| Field | What to Verify |
|---|---|
| **name** | Is it the requested application? |
| **profiles** | Are the profiles and profile order right? |
| **label** | Is it the requested label? |
| **version** | Is it the expected revision? |
| **propertySources** | Does it include the expected files/contexts? |
| **propertySources[].name** | Do the sources point to the expected file/path? |

HTTP 200 does not always mean the application file was found. Some Config Server configurations allow returning an empty Environment when no source is found. Check whether **propertySources** is empty and inspect **spring.cloud.config.server.accept-empty** if you need to change empty-result behavior.

If the server returns the expected Environment API response, yet the client still uses old values, move on to inspecting the client request, runtime profile, Config Data import, caches, and refresh lifecycle. Stop moving files around in Git once the server response is already right.

## 10. Check Config Client Configuration

Example Config Client using Config Data import:

```yaml
spring:
  application:
    name: catalog-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: config-release-2026.11
```

Compare the client values against the request you tested directly:

- **spring.application.name** or **spring.cloud.config.name**.
- **spring.profiles.active** or **spring.cloud.config.profile**.
- **spring.cloud.config.label**.
- URL in **spring.config.import** or **spring.cloud.config.uri**.
- Whether **optional:** precedes **configserver:**.

If the import uses **optional:configserver:**, the application can continue starting when Config Server is unreachable. This is useful locally if fallback config exists, but production might start up with missing configuration. When an application needs central configuration to function properly, consider a required import and appropriate fail-fast behavior.

With the legacy bootstrap mechanism, some Config Client properties are placed in **bootstrap.yml** or the bootstrap context. Do not mix legacy configuration with Config Data import without knowing the project's startup mechanism.

## 11. Common Symptoms and Causes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HTTP 404 | Wrong application/profile/label, endpoint, or file not found | Call Environment API with each value explicitly; check backend and search path. |
| HTTP 200 but **propertySources** is empty | No matching file or backend allows an empty Environment | Check file name, label, profile, path, and **accept-empty**. |
| Shared configuration present but application configuration missing | Wrong application name or app-specific file in the wrong location | Compare **name** in response with file names. |
| Default configuration present but **prod** configuration missing | Request profile is not **prod** or profile-specific file is misnamed | Check **profiles** and **\*-prod.yml** naming. |
| Receiving values from a different profile | Active profile overridden or multiple profiles active simultaneously | Check runtime environment and response **profiles**. |
| File exists in Git but is not loaded | File is outside **search-paths** or on the wrong branch/tag | Check path in the selected commit and search path settings. |
| Right file loaded but old value wins | Property key appears in a higher-precedence source | Check **propertySources** order and overriding sources. |
| One Config Server responds accurately while another does not | Replicas differ in revision, search path, or backend config | Compare **version**, **label**, and server configuration. |
| Works locally, fails in container | Different environment variables, profile, or mount paths | Check runtime configuration inside the container. |

## 12. Diagnose Step by Step Without Changing Multiple Things at Once

Follow this sequence to narrow down the scope:

1. **Record the actual request.** Identify host, application, profile, and label.
2. **Call the Environment API directly.** Use the same three parameters and save the response with sensitive values redacted.
3. **Inspect metadata.** Compare **name**, **profiles**, **label**, and **version**.
4. **Inspect sources.** Read **propertySources[].name** to see which files/paths were loaded.
5. **Inspect the Git revision.** Confirm the file exists in the commit/tag checked out by the server.
6. **Inspect search paths.** Match **search-paths** or **search-locations** against the file path.
7. **Inspect precedence.** Look for duplicate keys in higher-precedence sources.
8. **Inspect Config Client.** Verify name, profile, label, URL, and import mechanism.
9. **Compare replicas.** Call each Config Server instance to detect revision drift.
10. **Fix only one cause at a time.** Re-run the exact same request to confirm the outcome before refreshing the client.

This preserves before/after evidence and avoids accidentally breaking working configuration.

## 13. Runbook With a Concrete Example

Suppose **catalog-service** needs the **prod** profile and label **release-2026.11**, but the response does not contain **catalog.search.timeout**.

**Step 1: call the exact request**

```bash
curl -sS "https://config.internal.example/catalog-service/prod/release-2026.11"
```

**Step 2: verify metadata**

- **name** must be **catalog-service**.
- **profiles** must contain **prod**.
- **label** must be **release-2026.11**.
- **version** must match the released commit.

**Step 3: locate the file in the repository**

Check that the corresponding commit contains **catalog-service-prod.yml** or an equivalent profile file inside a directory covered by **search-paths**.

**Step 4: check shared and specific sources**

If **catalog.search.timeout** is in **application.yml** but not in **catalog-service-prod.yml**, the shared value may still be returned. If the key exists in multiple sources, determine which source comes first in **propertySources**.

**Step 5: check the client**

Compare **spring.application.name**, active profile, and **spring.cloud.config.label** of the running process against the request called manually.

**Step 6: confirm after fixing**

Call the same Environment API again. Only after the response contains the right property and new revision should you trigger a client refresh or roll out according to procedure.

## 14. Safe Logs and Diagnostic Information

You can raise log levels for Config Server during investigation:

```yaml
logging:
  level:
    org.springframework.cloud.config.server: DEBUG
    org.springframework.cloud.config.client: DEBUG
```

Enable DEBUG only for as long as needed and review log contents before sharing. Do not enable body logging or dump the entire Environment if it contains secrets.

Useful information to capture:

- Request path including application, profile, and label.
- Config Server instance receiving the request.
- Git commit/version or backend revision.
- **propertySources** names and file paths.
- HTTP status and exception type.
- Backend access timing.

Do not capture:

- Passwords, API tokens, private keys.
- Entire **source** responses that may contain secrets.
- Authorization headers or webhook secrets.
- URLs with embedded userinfo/credentials.

When sending logs to another team, mask internal hosts or identifying details if security policy requires it.

## 15. Pre-Conclusion Checklist

- [ ] Application name in the request matches **spring.application.name** or **spring.cloud.config.name**.
- [ ] Profile in the request matches the runtime profile.
- [ ] Label exists and points to the expected revision.
- [ ] File has the right name and extension.
- [ ] File is present in the Git revision checked out by Config Server.
- [ ] Git **search-paths** or Native **search-locations** cover the directory containing the file.
- [ ] Config Server response has the right **name**, **profiles**, **label**, and **version**.
- [ ] **propertySources** contains the expected sources.
- [ ] Property source ordering does not allow another key to override it.
- [ ] All Config Server replicas return the same revision.
- [ ] Config Client uses the right URL/import and does not skip a required source.
- [ ] Shared logs and responses have secrets redacted.

## 16. Key Takeaways

- Application name selects the application-specific file/context set; profile selects environment/feature configuration; label selects the backend revision.
- **spring.application.name** is usually the application name requested by Config Client; **spring.cloud.config.name** can change the context name.
- Actual profiles should be verified from runtime and the **profiles** field in the response.
- Label can be a branch, tag, or commit; approved tags/revisions should be used for releases.
- **application.yml** is the shared source; application/profile files supplement or override according to PropertySource ordering.
- Git **search-paths** and Native **search-locations** determine where Config Server looks for files.
- HTTP 200 does not guarantee a matching file was found; always inspect **propertySources**.
- **version** helps identify the actual revision, while **label** shows the requested reference.
- When Config Server returns the right response but the client is wrong, shift investigation to Config Client and the refresh lifecycle.
- Change only one input at a time and re-verify the same request to preserve root-cause clarity.

## References

- [Spring Cloud Config – Server Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config – Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot – Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
