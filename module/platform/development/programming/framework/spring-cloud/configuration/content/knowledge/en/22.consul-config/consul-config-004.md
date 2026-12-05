# Discrete KV Entries vs. YAML or Properties Blobs

Consul KV can store configuration in two common ways when integrating with Spring Cloud Consul Config: storing each property as an individual key/value pair, or storing an entire YAML/PROPERTIES document in a single KV entry. Both approaches use Consul as the backing store, but they differ in key organization, editing workflow, update scope, and change reviewability.

With **KEY_VALUE**, each property has its own key in Consul. With **YAML** or **PROPERTIES**, a single key holds the entire contents of a configuration document for a context. Choosing the right format keeps configuration maintainable, prevents unintended overwrites, and clarifies how the Spring Cloud Config Client resolves applications, profiles, and final values.

## 1. Consul KV in Spring Cloud Consul Config

Spring Cloud Consul Config allows a Spring Boot application to read configuration from the Consul Key/Value store. Values are organized under prefixes/contexts to separate shared configuration, application-specific configuration, and profile-specific configuration.

Commonly used locator properties:

| Property | Role |
|---|---|
| `spring.cloud.consul.host` | Hostname or address of the Consul agent/server. |
| `spring.cloud.consul.port` | Consul HTTP API port, typically `8500` in default setups. |
| `spring.cloud.consul.config.enabled` | Enables/disables Consul Config integration. |
| `spring.cloud.consul.config.prefix` | Root prefix of the configuration area, typically `config` by default. |
| `spring.cloud.consul.config.default-context` | Shared context, typically `application` by default. |
| `spring.cloud.consul.config.profile-separator` | Character separating context name and profile, typically a comma by default. |
| `spring.cloud.consul.config.format` | How data is interpreted: `KEY_VALUE`, `YAML`, `PROPERTIES`, or `FILES`. |
| `spring.cloud.consul.config.data-key` | Name of the key containing document contents in block formats, typically `data` by default. |

Client configuration example:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "consul:"
  cloud:
    consul:
      host: consul.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
        profile-separator: ","
        format: KEY_VALUE
```

The example uses the Config Data API. Older applications may use the bootstrap context depending on the Spring Cloud Consul version; do not mix both configuration loading mechanisms without verifying the ordering and behavior of the release train in use.

## 2. Organizing Contexts by Application and Profile

Suppose the client has:

```yaml
spring:
  application:
    name: orders-service
```

and is running with the `prod` profile. With prefix `config`, default context `application`, and profile separator `,`, common contexts include:

```text
config/application
config/application,prod
config/orders-service
config/orders-service,prod
```

Meaning:

- `config/application`: shared default configuration.
- `config/application,prod`: shared configuration for the `prod` profile.
- `config/orders-service`: default configuration specific to `orders-service`.
- `config/orders-service,prod`: configuration specific to `orders-service` in the `prod` profile.

Spring Cloud Consul Config reads matching contexts and adds them to the Environment as property sources. The exact precedence order should be verified for your version and context configuration; do not rely solely on the display order in the Consul UI. When duplicate keys exist, inspect the client's Environment/PropertySources to determine the winning source.

## 3. KEY_VALUE Format: Each Property Is a KV Entry

With `format: KEY_VALUE`, each property is stored as a separate key/value pair under the context. Example `orders-service,prod` context:

```text
config/
└── orders-service,prod/
    ├── app.payment.endpoint = https://payments.internal
    ├── app.payment.timeout = 3s
    ├── app.retry.max-attempts = 4
    └── logging.level.root = INFO
```

Keys can be written using the Consul CLI:

```bash
consul kv put config/orders-service,prod/app.payment.endpoint https://payments.internal
consul kv put config/orders-service,prod/app.payment.timeout 3s
consul kv put config/orders-service,prod/app.retry.max-attempts 4
consul kv put config/orders-service,prod/logging.level.root INFO
```

In this example, the path after the context is the property name and the value is the property's content. Keep key conventions consistent, especially regarding dots, hyphens, and nested property names. How key paths map to property names depends on Spring Cloud Consul Config; inspect the Environment API when using keys containing `/` or hierarchical structures.

### Advantages of KEY_VALUE

- Individual properties can be updated without rewriting the entire configuration document.
- Easy to manage permissions per prefix/key if ACLs are designed appropriately.
- Well suited for small, independent, or frequently updated property sets.
- Easy to inspect individual key values in the Consul UI and manipulate them via CLI/API.

### Limitations of KEY_VALUE

- The number of KV entries grows with the number of properties.
- Nested configuration structures must be represented using a dedicated key convention.
- A multi-key change may be observed at different moments if written one key at a time.
- Harder to review a large change as a complete document without a separate export/versioning workflow.

## 4. YAML Format: Storing the Entire Document in One Key

With `format: YAML`, Spring Cloud Consul Config reads YAML content from a single KV entry within the context. The key name containing the document is configured via `data-key`, which typically defaults to `data`.

Client configuration example:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "consul:"
  cloud:
    consul:
      config:
        prefix: config
        default-context: application
        format: YAML
        data-key: data
```

Consul KV can be organized as follows:

```text
config/
└── orders-service,prod/
    └── data = "app:\n  payment:\n    timeout: 3s\n..."
```

The value of the `config/orders-service,prod/data` key is the full document:

```yaml
app:
  payment:
    endpoint: https://payments.internal
    timeout: 3s
  retry:
    max-attempts: 4

logging:
  level:
    root: INFO
```

Content can be written from a file using the Consul CLI:

```bash
consul kv put config/orders-service,prod/data @orders-service-prod.yml
```

Or using the HTTP API with the YAML content as the body:

```bash
curl --request PUT \
  --data-binary @orders-service-prod.yml \
  http://localhost:8500/v1/kv/config/orders-service,prod/data
```

With a YAML block, nested structure is preserved and easy to read like a familiar `application.yml` file. Updating the `data` key replaces the entire document in that context; therefore, if you only modify one property, you must submit the full document so other properties are not accidentally deleted.

## 5. PROPERTIES Format: Storing the Entire Properties Content in One Key

`PROPERTIES` also stores a document in a single KV entry, but with Java properties syntax:

```properties
app.payment.endpoint=https://payments.internal
app.payment.timeout=3s
app.retry.max-attempts=4
logging.level.root=INFO
```

Configuration example:

```yaml
spring:
  cloud:
    consul:
      config:
        format: PROPERTIES
        data-key: data
```

Consul context:

```text
config/orders-service,prod/data = "app.payment.endpoint=https://payments.internal\napp.payment.timeout=3s\n..."
```

You can write a properties file via:

```bash
consul kv put config/orders-service,prod/data @orders-service-prod.properties
```

A properties block works well when the team already uses `.properties` syntax, prefers a flat structure, or needs compatibility with existing file-management workflows. YAML is usually easier to read when configuration has many nested objects; properties are often clearer for flat keys.

## 6. Comparing Discrete KV and YAML/PROPERTIES Blocks

| Criterion | Discrete KEY_VALUE | YAML block | PROPERTIES block |
|---|---|---|---|
| Storage unit | One entry per property. | One entry for the entire YAML document. | One entry for the entire properties document. |
| Structure | Individual key/values, typically using property names as keys. | Supports nested structure. | Flat structure using full property names. |
| Editing one property | Write the corresponding entry. | Read/edit/rewrite the entire block. | Read/edit/rewrite the entire block. |
| Updating multiple properties | Multiple operations unless using transactions. | A single write replaces the entire document. | A single write replaces the entire document. |
| Review | Individual keys are easy to view; multi-key changes must be grouped for review. | Full-document diff is clear if files are stored in Git. | Full-document diff is clear if files are stored in Git. |
| Best suited for | Independent properties, updated individually. | Structured configuration with many grouped properties. | Flat configuration or systems standardized on `.properties`. |
| Risk | Per-key updates can create intermediate states. | Overwriting the block can drop keys if using an outdated copy. | Similar to YAML block; avoid overwriting the whole block with a stale version. |

Neither format is universally better. Choose based on how the team updates and reviews configuration, the number of properties, the coupling between keys, and the need for atomic updates.

## 7. Consistency When Updating Multiple Values

Suppose a release needs to change both the endpoint and timeout simultaneously:

```text
app.payment.endpoint
app.payment.timeout
```

With KEY_VALUE, if two entries are written via two separate commands, clients or watchers may observe an intermediate state: the new endpoint with the old timeout, or vice versa. If two properties must change together, you need an atomic write mechanism supported by Consul and used properly by the client/integration version, or a document block so both change in one KV write.

With a YAML/PROPERTIES block, the entire document resides in one KV entry. A single PUT replaces that entry's value, so properties in the block are updated in a single storage operation. However, this does not make changes across multiple distinct contexts a single transaction; if synchronized updates between `application` and `orders-service` are required, a clear rollout and verification process is still necessary.

Consul supports a transaction API for certain KV operations, though transactions have limits on operation counts and conditions. If you use it, verify your Consul version and API client capabilities and design error handling for rejected transactions. Do not assume separate CLI commands are automatically grouped into a transaction.

## 8. Applications, Profiles, and Multiple Contexts with Each Format

Both KEY_VALUE and block formats use application/profile contexts. The difference lies only in how content is stored inside each context.

Example with `orders-service` and profile `prod`:

**KEY_VALUE**

```text
config/application/app.region = ap-southeast-1
config/application,prod/logging.level.root = INFO
config/orders-service/app.retry.max-attempts = 3
config/orders-service,prod/app.payment.timeout = 3s
```

**YAML block**

```text
config/application/data = <shared YAML>
config/application,prod/data = <shared YAML for prod>
config/orders-service/data = <orders-specific YAML>
config/orders-service,prod/data = <orders-prod-specific YAML>
```

In both cases, the client requests the application and profile according to Spring Boot configuration. Default and profile-specific contexts are read according to Spring Cloud Consul Config rules. If multiple contexts contain the same property, check the property source order and final value on the client side.

When using multiple profiles, `profile-separator` determines how profile contexts are formed. If you change the separator, update the Consul layout in lockstep; otherwise, clients may fail to find contexts even though the KV entries still exist.

## 9. Configuring Watch and Applying Changes

Spring Cloud Consul Config provides a watch mechanism to detect changes in contexts. Example:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
        reload:
          enabled: true
          strategy: REFRESH
```

Watch/reload options and default values may vary across Spring Cloud Consul versions. Check the reference documentation for the release train you are using. Watch detecting a change does not automatically mean every bean or infrastructure component updates itself; the reload strategy must be enabled/configured appropriately and beans must support refresh.

With KEY_VALUE, modifying an entry can trigger a watch event for the corresponding context. With YAML/PROPERTIES, modifying the `data` content is likewise a KV change in the context. If the application does not automatically apply the change, a refresh endpoint, Spring Cloud Bus, or a restart may be required depending on architecture and property type.

Remember the distinction:

- **Watch:** detects that Consul KV has changed.
- **Reload/refresh:** asks Spring to reload or update configuration.
- **Restart:** recreates the application context and resources initialized only at startup.

## 10. Access Control and Data Protection

Consul KV is a configuration key/value store and should not be assumed by default to protect every stored value like a dedicated secret manager. Enable Consul ACLs, restrict tokens by prefix/application, and use TLS for connections between applications and Consul.

Example prefix-based ACL policy:

```hcl
key_prefix "config/orders-service/" {
  policy = "read"
}

key_prefix "config/orders-service,prod/" {
  policy = "read"
}
```

This is an illustrative example; policy syntax and prefix layout must be verified against your Consul version and actual directory layout. Separate runtime read tokens from configuration write tokens. Only release pipelines or operators should be granted write permission.

For sensitive data such as database passwords, API tokens, or private keys, prefer Vault or a dedicated secret manager. If sensitive values are still stored in Consul, evaluate ACLs, TLS, encryption at rest, auditing, and backup scope per organizational policy; never commit plaintext secrets to repositories or configuration files.

## 11. Choosing a Format by Scenario

| Scenario | Typically suitable choice | Reason |
|---|---|---|
| A few independent configuration flags updated individually | KEY_VALUE | Change individual keys without rewriting an entire block. |
| Many nested, related properties in a single release | YAML | Readable structure and atomic replacement within one KV entry. |
| Team familiar with Java properties | PROPERTIES | Flat syntax, compatible with existing workflows. |
| Clear commit-level diff/review needed | YAML/PROPERTIES files in Git or an artifact management pipeline | Consul KV alone does not provide a full Git review workflow. |
| High-sensitivity secrets | Vault/secret manager | Dedicated secret policies, leases, rotation, and auditing. |

A system can use different formats across different contexts or applications, but standardize within each team so operators do not have to guess whether a context stores discrete keys or a `data` block.

## 12. Verification and Troubleshooting

When a client does not receive the expected value, check from Consul KV up to the Spring Environment:

1. Confirm the client's actual `spring.application.name` and active profiles.
2. Confirm the prefix, default-context, and profile separator.
3. Confirm the client's `format` matches the stored data layout.
4. For KEY_VALUE, inspect each key and value under the context.
5. For YAML/PROPERTIES, verify the `data-key` exists and the block content is valid.
6. Confirm the Consul ACL token has read permission on the corresponding prefixes.
7. Verify watch/reload is enabled and whether the client receives updates.
8. Check property source order if the same key appears in multiple contexts.

You can read a KV entry via CLI:

```bash
consul kv get config/orders-service,prod/app.payment.timeout
```

Or fetch the raw value via the HTTP API:

```bash
curl "http://localhost:8500/v1/kv/config/orders-service,prod/data?raw"
```

Common errors:

| Symptom | Causes to check |
|---|---|
| Client finds no configuration | Wrong prefix, application name, profile, or profile separator. |
| KEY_VALUE works but YAML cannot be read | Mismatched `format` or missing `data-key`. |
| YAML parse error | Syntax, encoding, or indentation error in the block content. |
| Only some properties are missing | Wrong key name, key path does not map as expected, or property is in another context. |
| Writing one property wipes out other properties | Overwrote the entire block with a document missing other keys. |
| Client observes intermediate state | Multiple KEY_VALUE entries written separately and watch fired between writes. |
| Consul returns 403 | ACL token lacks read permission on the prefix. |
| KV changed but bean did not update | Watch/reload not enabled, bean is not refreshable, or property requires restart. |

## 13. Summary

- Spring Cloud Consul Config can store configuration as discrete KEY_VALUE entries or as YAML/PROPERTIES documents in a single KV entry.
- KEY_VALUE suits independent properties; each property is updated via its own key.
- YAML/PROPERTIES blocks group multiple properties into a single `data` key (or custom `data-key`); updating a block requires rewriting the full document.
- `prefix`, `default-context`, `profile-separator`, `format`, and `data-key` govern how the client finds and interprets data.
- Multiple application/profile contexts can hold the same property; verify `PropertySource` order on the client rather than guessing.
- Updating multiple individual keys can create intermediate states; use a block or verified Consul transactions when consistency is required.
- Watch detects changes, reload/refresh applies configuration, and restart is required for startup-only properties.
- Protect Consul with ACLs and TLS; use Vault or a secret manager for sensitive data.
