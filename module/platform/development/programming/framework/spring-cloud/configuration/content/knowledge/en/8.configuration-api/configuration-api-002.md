# Reading propertySources, profiles, label, version, and state in the Response

When calling Config Server, the HTTP response provides more than configuration values. The `Environment` object also describes the queried application, the applied profiles, the Git label, and version information for the configuration source. The `propertySources` list indicates which file or source contributed each property and their precedence order. Reading these fields helps confirm the client is fetching the right configuration, locate the source of a value, and investigate why a key is overridden.

## 1. Calling the API and Receiving the Environment Object

The main Config Server endpoint has the form:

```text
GET /{application}/{profile}/{label}
```

Example querying production configuration of `billing-api` at Git label `release-2026`:

```bash
curl -i "http://localhost:8888/billing-api/prod/release-2026"
```

The server returns an `Environment` object in JSON format. The condensed structure typically has the following fields:

```json
{
  "name": "billing-api",
  "profiles": ["prod"],
  "label": "release-2026",
  "version": "a1b2c3d4e5f6...",
  "state": null,
  "propertySources": [
    {
      "name": ".../billing-api-prod.yml",
      "source": {
        "acme.billing.connect-timeout": "4s",
        "acme.billing.retry.max-attempts": 5
      }
    },
    {
      "name": ".../billing-api.yml",
      "source": {
        "acme.billing.connect-timeout": "2s",
        "acme.billing.retry.max-attempts": 3
      }
    },
    {
      "name": ".../application.yml",
      "source": {
        "acme.billing.currency": "VND"
      }
    }
  ]
}
```

This is an illustrative example; actual source names, value types, and metadata depend on the repository, backend, and Spring Cloud Config version. Not every backend provides `version` or `state`.

## 2. Meaning of the Metadata Fields

| Field | Meaning | How to Use When Inspecting |
| --- | --- | --- |
| `name` | Application name processed by the server | Confirm the client is querying the right service |
| `profiles` | List of profiles applied to the request | Confirm the environment and profile order |
| `label` | Configuration label requested or resolved by the server | Confirm the branch, tag, or revision used by the server |
| `version` | Version information of the configuration source; with Git, typically the commit ID | Record the revision for traceability and reproduction |
| `state` | Status metadata provided by the repository/backend | Treat as an additional indicator if supported by the backend; do not assume it is the commit ID |
| `propertySources` | List of configuration sources along with the properties each source provides | Identify the origin and precedence order of each key |

`name`, `profiles`, and `label` help verify the query tuple. `version` and `state` provide information about backend state. These metadata fields do not replace checking the final bound values in the Config Client.

### Profiles

`profiles` is an array because the client can request multiple profiles, such as `prod,cloud`. This value indicates the profiles involved in the response. Profile order can affect the outcome when multiple profiles define the same key. When investigating, compare the `profiles` array in the response with `spring.profiles.active` and `spring.cloud.config.profile` on the client.

### Label

`label` identifies the revision used to locate configuration files in a versioned backend, typically a Git branch, tag, or commit. If the client does not send a label, Config Server may use the default label configured on the server. Therefore, read the returned value rather than relying on assumptions about the default. If the label is not as expected, check `spring.cloud.config.label` on the client and `spring.cloud.config.server.git.default-label` on the server.

### Version and state

With a Git backend, `version` typically contains the commit hash that Config Server read. Store this value alongside deployment metadata to pinpoint the exact configuration revision. If `version` is `null`, the backend may not provide version information or the server could not obtain version metadata in a way supported by that backend.

`state` is an optional metadata field that a repository implementation may use to provide status information. Its value may be `null`, empty, or carry backend-specific meaning. Do not infer that `state` always equals a branch, tag, or commit SHA. When relying on this field in automation, verify the semantics of the specific backend and deployed version; if there is no explicit contract, treat it purely as observed metadata.

## 3. Reading propertySources and Precedence Order

`propertySources` is an array of configuration sources. Each element typically contains:

- `name`: the name or location of the source, usually helping identify the file in Git or another configuration source.
- `source`: a map of keys and values provided by that source.

The sources in the Config Server response are ordered by precedence: an earlier source has higher priority than a later one. In the example above, `billing-api-prod.yml` is evaluated before `billing-api.yml`, followed by `application.yml`. If all three files declare `acme.billing.connect-timeout`, the value from the highest-precedence source will be selected in the merged result.

Example files in Git:

```yaml
# application.yml
acme:
  billing:
    connect-timeout: 1s
    currency: VND
```

```yaml
# billing-api.yml
acme:
  billing:
    connect-timeout: 2s
```

```yaml
# billing-api-prod.yml
acme:
  billing:
    connect-timeout: 4s
```

For the query `/billing-api/prod/release-2026`, the `connect-timeout` value from the profile-specific file can override the values in the application file and the shared file. The `currency` property is declared only in `application.yml`, so it is still provided from the shared source.

This ordering explains how the sources returned by Config Server are merged. When the Config Client loads the response into Spring `Environment`, local sources, environment variables, system properties, or command-line arguments may still have higher precedence depending on the loading mechanism and version. Therefore, do not deduce the application's final value from a single Git file; check both the response and the client environment.

## 4. Multiple Profiles and Multiple Sources

A client can request multiple profiles:

```yaml
spring:
  profiles:
    active: prod,cloud
```

Config Server will locate sources matching the application and that set of profiles. If two profiles declare the same key, the profile order and the property source order in the response help explain which value was chosen. Do not guess the order from file names; read the actual `propertySources` array returned by the server.

For example, the repository might contain:

```text
application.yml
application-prod.yml
application-cloud.yml
billing-api.yml
billing-api-prod.yml
billing-api-cloud.yml
```

A response may include more property sources when the client requests multiple profiles. Each source can supply a subset of properties; not every file necessarily defines the same key. When duplicate keys exist, the source's position in the list is an important clue for determining the winning value at the Config Server layer.

## 5. Inspecting the Response with Command-Line Tools

You can use `curl` to fetch the full JSON:

```bash
curl -s "http://localhost:8888/billing-api/prod/release-2026"
```

If `jq` is available, filter the metadata first:

```bash
curl -s "http://localhost:8888/billing-api/prod/release-2026" \
  | jq '{name, profiles, label, version, state}'
```

List the name and keys of each property source:

```bash
curl -s "http://localhost:8888/billing-api/prod/release-2026" \
  | jq '.propertySources[] | {name, keys: (.source | keys)}'
```

Find the sources declaring a specific key:

```bash
curl -s "http://localhost:8888/billing-api/prod/release-2026" \
  | jq '.propertySources[] | select(.source["acme.billing.connect-timeout"] != null)'
```

These commands help determine which source defines a key and what value each source provides. Avoid pasting full responses containing secrets into tickets, shared logs, or recorded terminals. If the response contains sensitive data, extract only the necessary metadata and key names, and mask values before sharing.

## 6. Comparing Responses Across Two Deployments

When an application receives different configuration than before, save the metadata from both responses and compare:

| Field | Sign to Watch For |
| --- | --- |
| `name` | Did the application name change due to deployment configuration? |
| `profiles` | Are there new profiles, missing profiles, or a changed order? |
| `label` | Did the client switch from a branch to a tag or another commit? |
| `version` | Did the Git commit change between the two configuration fetches? |
| `state` | Did the backend provide a different state marker? |
| `propertySources` | Are there new files, missing files, new keys, or a changed source order? |

If `version` changed, the Git content read by the server may have changed. If `version` did not change but `profiles` differs, the selected set of files can differ even with the same Git revision. If the metadata matches yet the application still uses a different value, check other property sources on the client side and bean refresh state.

## 7. Diagnosing Issues Field by Field

| Symptom in Response or Application | Check Next |
| --- | --- |
| Incorrect `name` | `spring.application.name` and `spring.cloud.config.name` |
| Incorrect `profiles` | `spring.profiles.active`, `spring.cloud.config.profile`, and how profiles are activated per environment |
| Unexpected `label` | `spring.cloud.config.label`, the server default label, and whether the label exists in the repository |
| `version` is `null` or unchanged | Whether the backend supports version metadata, and whether Git fetch/clone updated to the right revision |
| `state` is empty or unexpected | Check the documentation for the specific `EnvironmentRepository`/backend; do not interpret using Git rules if the backend does not guarantee it |
| Missing property source | File name, profile, search paths, label, read permissions, and repository state |
| Wrong value for duplicate key | Order of `propertySources` and higher-precedence sources on the Config Client |

Start with the Config Server response. If the metadata and property sources are already correct, proceed to check how the Config Client loads the response, the `Environment` order, and bound `@ConfigurationProperties` beans. This layered approach helps separate source query errors from application-level override or value conversion issues.

## 8. Recording Metadata and Protecting Data

For every deployment, record `name`, `profiles`, `label`, `version`, and the timestamp when the client loaded configuration. These fields link an application instance to the exact configuration set and Git revision used. You may also record `state` if the backend provides it and the team has confirmed its meaning.

`propertySources` can contain internal endpoints, usernames, keys, or sensitive data. Restrict access to the Config Server, use TLS and authentication, protect logs, and do not expose Actuator or configuration endpoints to unauthorized users. When sharing investigation findings, retain only source names and necessary keys; mask or remove secret values.

## 9. Workflow for Reading a Response

When inspecting a configuration request, follow this sequence:

1. Call the `/{application}/{profile}/{label}` endpoint and check the HTTP status.
2. Read `name`, `profiles`, and `label` to confirm the server processed the right query tuple.
3. Record `version` and `state` if provided by the backend; with Git, use `version` to trace the commit when available.
4. Traverse `propertySources` from start to finish, checking `name`, keys, and precedence order.
5. For overridden keys, identify the first source providing that key.
6. If the value inside the application differs from the response, inspect client-side property sources, relaxed binding, conversion, and refresh.
7. Mask sensitive data before storing or sharing inspection results.

Reading metadata alongside the `propertySources` list lets the team know which configuration Config Server returned, where it came from, and from which revision. Combined with inspecting the `Environment` on the Config Client, configuration troubleshooting becomes clear and repeatable.
