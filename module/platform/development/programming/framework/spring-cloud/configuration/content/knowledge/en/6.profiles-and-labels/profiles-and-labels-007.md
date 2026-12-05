# Multiple Labels: Fallback Behavior and Version Support

In Spring Cloud Config, `profile` and `label` specify two distinct dimensions of configuration. Profile selects the configuration group by runtime context such as `dev`, `staging`, or `prod`; label selects the version of the configuration source, typically a branch, tag, or commit in Git. When an application needs to evaluate multiple configuration versions, Config Client can accept a comma-separated list of labels.

Importantly, a multi-label list behaves in two different ways depending on the version and configuration. The legacy default tries each label until one succeeds. Starting with Spring Cloud Config 4.2.0, you can configure the client to send the entire list in a single request so Config Server returns property sources for all labels. These two approaches have different semantics when a key appears in multiple labels, so you must understand the behavior clearly before enabling the new mode.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish profile from label and identify each value's role in a Config Server request.
- Explain how Config Client processes a label list under legacy compatibility mode.
- Use `spring.cloud.config.send-all-labels` available since Spring Cloud Config 4.2.0 to request multiple labels in a single request.
- Identify version compatibility requirements between Config Client and Config Server when sending all labels.
- Understand precedence order when multiple labels supply the same key and inspect the merged result.
- Configure server behavior when one label fails, detect stale deleted branches in local clones, and design safe fallback strategies.

## 2. Profile and Label Are Two Separate Dimensions

Config Server receives requests in the form:

```text
/{application}/{profile}/{label}
```

- **Application** is usually taken from `spring.application.name`, e.g., `order-service`.
- **Profile** is usually taken from Spring Boot's active profiles, e.g., `prod`.
- **Label** is the version of the configuration repository, e.g., branch `main`, tag `release-2026.11`, or a commit ID.

For example, the request:

```text
GET /order-service/prod/release-2026.11
```

means retrieving configuration for `order-service`, profile `prod`, at label `release-2026.11`.

Profile determines the environment configuration group the application needs. Label determines the version of the configuration file set being read. Switching the profile from `dev` to `prod` does not equate to switching Git branches; switching the label from `main` to a tag does not automatically change the profile either.

With a Git backend, a label can be a branch, tag, or commit ID. Branches suit development because contents change with new commits; tags or commit IDs suit deployments requiring exact configuration reproducibility. If a branch name contains `/`, direct URL calls must use the special `(_)` form per Config Server rules—for example, `feature/orders` is represented as `feature(_)orders`.

## 3. Single Label: Selecting Exactly One Configuration Version

If the client sends only one label, Config Server reads configuration at that version. Example Config Client configuration:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026.11
```

The client requests configuration for `order-service` under its active profiles and label `release-2026.11`. This is straightforward to govern when each environment is pinned to an approved tag or commit.

If the client omits a label, Config Server uses the server's configured default label, such as `spring.cloud.config.server.git.default-label` for the Git backend. The default label is the value used when a request does not specify a label; it is not automatically appended as a fallback item to every label list.

## 4. Multiple Labels Under Legacy Compatibility Behavior

A client can declare a comma-separated list of labels:

```yaml
spring:
  cloud:
    config:
      label: "feature-orders,develop"
```

Prior to Spring Cloud Config 4.2.0, Config Client tried each label via separate requests to Config Server. The client stopped as soon as the first label successfully returned configuration. Only if `feature-orders` failed did the client try `develop`.

This is **label fallback** behavior:

1. Try `feature-orders`.
2. If fetching configuration from that label fails, try `develop`.
3. Once one label succeeds, stop and use the configuration from that label.

The two labels are not merged in this mode. If the `feature-orders` branch exists and Config Server returns configuration successfully, the client does not continue fetching `develop` just because some key is missing from the first branch. This mechanism falls back at the label selection level, not by searching for missing keys in subsequent branches.

For example, a development team wants to use a feature branch when it is available, while still falling back to `develop` before that feature branch is created. The list `feature-orders,develop` fits that intent when the client runs in sequential fallback mode.

## 5. Sending All Labels in One Request Since Version 4.2.0

Starting with Spring Cloud Config 4.2.0, Config Client introduces the property:

```yaml
spring:
  cloud:
    config:
      label: "develop,feature-orders"
      send-all-labels: true
```

When `spring.cloud.config.send-all-labels: true` is enabled, the client sends the entire label list in a single request. Config Server must also be running Spring Cloud Config 4.2.0 or later to understand the list and return a single response containing property sources from all labels.

In this mode, labels are combined into multiple property sources. With Git and SVN backends, later labels take higher precedence than earlier labels when both declare the same key. Therefore, `develop,feature-orders` uses `develop` as the base and allows `feature-orders` to override overlapping keys.

This is **merging multiple configuration sources**, unlike sequential fallback behavior. A key can come from the base label if the override label does not define it; if both define the same key, the value from the higher-precedence label is used.

The `spring.cloud.config.send-all-labels` property defaults to `false`. At its default setting, the client preserves legacy compatibility behavior and works with Config Server versions prior to 4.2.0.

## 6. Client and Server Compatibility Matrix

Sending all labels requires checking both client and server versions:

| Config Client | `send-all-labels` | Config Server | Behavior |
| --- | --- | --- | --- |
| Before 4.2.0 | Property does not exist | Any compatible version | Client tries each label in separate requests; stops at the first successful label |
| 4.2.0 or later | `false` or omitted | Before or from 4.2.0 | Preserves sequential fallback behavior for compatibility |
| 4.2.0 or later | `true` | 4.2.0 or later | Client sends one request; server returns property sources for all labels |
| 4.2.0 or later | `true` | Before 4.2.0 | Incompatible: server may treat the comma-separated string as a single label and not split the list |

Do not enable `send-all-labels` before confirming the server version. When running multiple Config Server instances, ensure all instances serving clients have been upgraded to a supported version before switching clients to send-all-labels mode.

## 7. Label Order Determines Override Values

When using send-all-labels mode, list order matters. With Git and SVN backends, later labels override earlier labels for the same property.

Example:

```yaml
spring:
  cloud:
    config:
      label: "develop,feature-orders"
      send-all-labels: true
```

Suppose both labels contain the `order.retry.max-attempts` key:

```yaml
# In the develop label
order:
  retry:
    max-attempts: 2
```

```yaml
# In the feature-orders label
order:
  retry:
    max-attempts: 4
```

When the server merges the sources, the value `4` from `feature-orders` takes higher precedence than `2` from `develop`. If `feature-orders` omits another key, such as `order.retry.backoff`, that key can still be retrieved from the `develop` source.

Consequently, when migrating from sequential fallback mode to send-all-labels mode, do not merely add `send-all-labels: true`. Review the list ordering and overlapping keys. With the same list `feature-orders,develop`, legacy mode uses `feature-orders` exclusively if it succeeds; the new mode lets `develop` override overlapping keys in `feature-orders`.

## 8. Configuring Server Behavior When One Label Fails

When Config Server receives a request with multiple labels, it must read each label to construct property sources. With Git/SVN backends, if fetching one label fails, the default behavior is for the server to return an error without continuing to the remaining labels.

If you want the server to ignore a failure for one label and continue processing the remaining labels before deciding whether to fail, you can enable the corresponding property on Config Server.

Example with the Git backend:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          continue-on-multiple-label-failure: true
```

The corresponding property for the SVN backend is:

```yaml
spring:
  cloud:
    config:
      server:
        svn:
          continue-on-multiple-label-failure: true
```

This value defaults to `false`. The property is documented in Spring Cloud Config 4.2.x and later for Git/SVN backends; verify the reference documentation for your exact version before using it. Enable it only when your team's policy permits skipping a failed label. If a label required for a release is misspelled or unreachable, failing fast can be safer than silently serving configuration from another label.

When continue mode is enabled, monitor logs and inspect responses to see which labels were actually used. Do not treat a successful request as proof that every label in the list was read cleanly.

## 9. Complete Client and Server Configuration Examples

### Config Client

The example below uses the Config Data API and multi-label merge mode:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: "develop,feature-orders"
      send-all-labels: true
```

The prerequisite for this example to work in merge mode is that both Config Client and Config Server run Spring Cloud Config 4.2.0 or later. Actual versions should be managed via the Spring Cloud BOM compatible with your project's Spring Boot version.

To keep legacy fallback behavior, omit `send-all-labels` or set it to `false`:

```yaml
spring:
  cloud:
    config:
      label: "feature-orders,develop"
      send-all-labels: false
```

### Config Server

Example server configuration using Git:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          continue-on-multiple-label-failure: false
```

`default-label` is the label the server uses when a client does not specify one. `clone-on-start` helps catch repository connection or configuration errors early at server startup. `continue-on-multiple-label-failure` is explicitly set to `false` so the server returns an error if any label in a multi-label request fails to load.

Do not place usernames, passwords, tokens, or private keys in YAML files inside Git. Supply credentials to Config Server via environment variables, a secret manager, or your deployment platform's security mechanism.

## 10. Inspecting Requests and Property Sources

Whenever changing a label list, test Config Server's API directly before starting the full application.

With a single label:

```bash
curl "http://localhost:8888/order-service/prod/develop"
```

With multiple labels:

```bash
curl "http://localhost:8888/order-service/prod/develop,feature-orders"
```

The `Environment` response shows the returned `propertySources` list. Check that:

- The request uses the right application, profile, and labels.
- The response contains the expected property sources.
- Property source names indicate which source came from which label.
- Overlapping keys have effective values matching the precedence order.
- An invalid label fails the request according to the chosen server policy.

Then inspect from the Config Client side via Spring Boot Actuator's `Environment` diagnostic endpoint if enabled and properly secured. Diagnostic endpoints can expose configuration details, so restrict access to authorized personnel and mask sensitive values.

If a branch contains `/`, replace `/` in the label with `(_)` when calling the URL directly, for example:

```text
GET /order-service/prod/feature(_)orders
```

With the `spring.cloud.config.label` property, verify how the client encodes the label and inspect actual outgoing requests using logs or appropriate HTTP observability tools.

## 11. Branches Deleted on Remote That Remain in the Local Clone

Config Server using the Git backend typically maintains a local clone of the repository. If a branch is deleted on the remote, it can remain in Config Server's local clone and keep resolving until the clone is recreated—for instance, on server restart—or until pruning of untracked branches is enabled.

This situation can cause a fallback list to behave unexpectedly. For example, the client sends:

```yaml
spring:
  cloud:
    config:
      label: "deleted-feature,main"
```

The team deleted `deleted-feature` from the remote, yet Config Server still has the old branch in its local clone. The client can end up receiving configuration from the stale branch instead of falling through to `main`.

With the Git backend, you can configure:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          delete-untracked-branches: true
```

This setting instructs Config Server to delete local branches no longer tracked on the remote when syncing the repository. Evaluate the impact on caching policies and multi-instance deployments before enabling it.

## 12. Choosing a Label Strategy per Environment

Do not use the same label strategy across every environment when reproducibility requirements differ.

| Environment | Recommended Strategy | Rationale |
| --- | --- | --- |
| Local developer machine | Personal branch, optionally falling back to `develop` in sequential mode | Allows testing unmerged configuration |
| Integration | `develop` branch or agreed integration label | Teams test changes being integrated together |
| Staging | Release candidate tag or commit | Tests the exact configuration set intended for production |
| Production | Approved immutable tag or commit | Reproducible configuration and accurate rollback |

When using multiple labels for merging, document the base label, override label, and precedence order clearly. When using multiple labels for sequential fallback, document which label is tried first and under what condition the client moves to the next label.

For production, avoid letting a continuously moving branch act as an uncontrolled override source. When recovery is needed, prefer pinning clients to a verified tag or commit, then refreshing or rolling out according to operational procedures.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Both profile and label are environment names | Profile selects the configuration group; label selects the repository version |
| A label list always merges files | Before 4.2.0 or when `send-all-labels=false`, the client tries each label and stops at the first successful one |
| The first label always overrides later labels | In merge mode with Git/SVN, later labels have higher precedence than earlier labels |
| A 4.2+ client can send all labels to any server | The server must also be 4.2.0 or later to handle a list in one request |
| `send-all-labels=true` is the default | The default value is `false` |
| If one label fails, the server automatically skips it | With Git/SVN, the server fails by default; `continue-on-multiple-label-failure` must be configured to continue |
| Deleting a remote branch immediately prevents clients from fetching it | Config Server's local clone may retain the old branch until cleaned up |
| Default label is the final fallback item of every list | `default-label` is used when a request omits a label; it should not be treated as an automatic fallback entry in a list |

## 14. Procedure for Migrating from Sequential Fallback to Multi-Label Merging

When upgrading to Spring Cloud Config 4.2.0 or later and intending to enable `send-all-labels`, follow these steps:

1. Verify that Spring Cloud Config Client and all Config Server instances are on version 4.2.0 or later.
2. Confirm the release train matches the Spring Boot version in use.
3. List every place declaring `spring.cloud.config.label` and determine the current intent of each list.
4. Compare legacy behavior (first successful label) with new behavior (merging property sources of all labels).
5. Audit overlapping keys and arrange labels in the desired precedence order.
6. Decide how to handle a label failure; enable `continue-on-multiple-label-failure` only if skipping failed labels is acceptable.
7. Check for deleted branches lingering in local clones and review the `delete-untracked-branches` policy.
8. Test the multi-label API and verify property sources and final values in `Environment`.
9. Roll out first in a test environment, monitoring logs and configuration loading results.
10. Document the behavior change and label ordering in operational runbooks.

Do not migrate simply by toggling a single property. The same label list can yield different effective configurations when switching from sequential fallback mode to merge mode.

## 15. Multi-Label Operations Checklist

- [ ] Clearly distinguished profile and label in client configuration.
- [ ] Ordered the label list in the exact intended precedence.
- [ ] Confirmed whether sequential fallback or send-all-labels mode is active.
- [ ] If `send-all-labels` is enabled, verified both Config Client and Config Server are 4.2.0 or later.
- [ ] Audited overlapping keys and which source holds higher precedence.
- [ ] Selected the policy for when a label fails.
- [ ] Checked for branches deleted on remote but still present in local clones.
- [ ] Verified the `Environment` response and actual property sources.
- [ ] Pinned immutable labels for environments requiring reproducibility.
- [ ] Updated documentation and rollback procedures when changing label mode.

Multiple labels can serve two distinct needs: falling back when one configuration version is unavailable, or merging multiple configuration layers in precedence order. Choose the mode matching your Spring Cloud Config version, align client and server, and verify actual property sources so applications receive the intended configuration.

## 16. References

- [Spring Cloud Config Client — Requesting Multiple Labels](https://docs.spring.io/spring-cloud-config/reference/client.html#_requesting_multiple_labels)
- [Spring Cloud Config 4.2 — Client Reference](https://docs.spring.io/spring-cloud-config/reference/4.2/client.html)
- [Spring Cloud Config — Version Control Backend Filesystem Use](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/version-control-backend-filesystem-use.html)
- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
