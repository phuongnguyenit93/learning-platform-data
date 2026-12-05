# data-key and Organizing Multi-Document Configuration

Spring Cloud Consul Config uses Consul Key/Value (KV) as a centralized configuration source. Instead of reading a YAML file directly from Git, the Config Client queries keys by prefix, application context, and profile. When YAML or Properties format is selected, each context is typically stored as document content in a dedicated KV entry. The final key name holding that document is controlled by the property <code>spring.cloud.consul.config.data-key</code>.

<code>data-key</code> is not the application name, profile, or prefix of the entire repository. It is the KV entry name containing the document content inside a context. The default is typically <code>data</code>. If you want to split configuration into multiple independent documents, choose an appropriate organization approach: use multiple application/profile contexts, use the FILES format to store multiple separate files, or use KEY_VALUE to store each property as a KV entry.

This lesson explains KV structure, the meaning of <code>data-key</code>, how to organize shared and service-specific documents, differences among formats, precedence order, safe updates, and how to diagnose cases where the client fails to load the expected document.

After this lesson, you will be able to:

- Explain the relationship among prefix, default context, application name, profile, and data-key.
- Construct valid KV paths for YAML or Properties documents.
- Change data-key and determine the corresponding Consul paths.
- Choose among YAML, PROPERTIES, FILES, and KEY_VALUE.
- Organize shared, profile-specific, application-specific, and environment-specific configuration.
- Understand how contexts are merged and verify the winning source in the Spring Environment.
- Update multiple documents safely, apply Consul ACLs, and verify versioning.
- Diagnose cases where KV contains data but the Config Client does not receive the expected configuration.

## 1. Consul KV Is a Key/Value Tree, Not a Regular File Directory

Consul KV stores each value under a key. The <code>/</code> character in keys helps organize data hierarchically, but KV itself is not a filesystem. Example:

~~~text
config/
  application/
    data
  orders-service/
    data
  inventory-service/
    data
~~~

The full keys in this example are:

~~~text
config/application/data
config/orders-service/data
config/inventory-service/data
~~~

With the YAML format, the value of the key <code>config/orders-service/data</code> can be the entire contents of a YAML document:

~~~yaml
orders:
  timeout: 3s
  retry:
    max-attempts: 3
    backoff: 200ms
~~~

The Config Client does not read a file from the path <code>config/orders-service/data</code> like a filesystem. It queries Consul KV, fetches the value of that key, and passes the content through the parser corresponding to the configured format.

Distinguish three concepts:

| Concept | Example | Role |
|---|---|---|
| Prefix | <code>config</code> | Root of the KV tree for configuration |
| Context | <code>orders-service</code> or <code>application,prod</code> | Configuration scope: shared, per-app, or per-profile |
| Data key | <code>data</code> | KV entry containing the context's YAML/Properties content |

Confusing <code>data-key</code> with prefix causes the client to query the wrong keys. Confusing context with data-key can result in data being stored in Consul but never found by the Config Client.

## 2. Roles of Prefix, Context, and Profile

Spring Cloud Consul Config constructs the contexts to read from several properties:

| Property | Common default | Meaning |
|---|---|---|
| <code>spring.cloud.consul.config.prefix</code> | <code>config</code> | Root prefix in KV |
| <code>spring.cloud.consul.config.default-context</code> | <code>application</code> | Shared configuration context |
| <code>spring.cloud.consul.config.name</code> | <code>spring.application.name</code> | Application context name |
| <code>spring.cloud.consul.config.profile-separator</code> | <code>,</code> | Character joining context and profile |
| <code>spring.cloud.consul.config.data-key</code> | <code>data</code> | KV entry name holding the document |
| <code>spring.cloud.consul.config.format</code> | <code>KEY_VALUE</code> | How KV data is interpreted |

Application example:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  cloud:
    consul:
      host: consul.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
        name: orders-service
        profile-separator: ","
        format: YAML
        data-key: data
~~~

With this example, the contexts typically queried include:

- <code>config/application</code>: shared default configuration.
- <code>config/application,prod</code>: shared configuration for the prod profile.
- <code>config/orders-service</code>: default configuration specific to orders-service.
- <code>config/orders-service,prod</code>: orders-service-specific configuration for the prod profile.

When the format is YAML and <code>data-key</code> is <code>data</code>, the KV entry holding the document is placed under each context:

~~~text
config/application/data
config/application,prod/data
config/orders-service/data
config/orders-service,prod/data
~~~

This is an example structure based on the configuration values above. If you change the prefix, default context, application name, or profile separator, update the KV paths accordingly.

## 3. What Is data-key and When Should You Change It?

<code>spring.cloud.consul.config.data-key</code> specifies the final key name holding YAML or Properties content in each context. The default value is typically <code>data</code>.

Configuration example:

~~~yaml
spring:
  cloud:
    consul:
      config:
        format: YAML
        data-key: settings
~~~

Then, instead of reading:

~~~text
config/orders-service/data
~~~

the client reads:

~~~text
config/orders-service/settings
~~~

The value of the key <code>config/orders-service/settings</code> is YAML content:

~~~yaml
orders:
  timeout: 3s
  retry:
    max-attempts: 3
~~~

### data-key Does Not Change the Context

If you change <code>data</code> to <code>settings</code>, the client still uses the configured prefix, application, and profile. Only the KV entry name containing the document changes.

| Component | Before | After |
|---|---|---|
| Prefix | <code>config</code> | <code>config</code> |
| Context | <code>orders-service,prod</code> | <code>orders-service,prod</code> |
| Data key | <code>data</code> | <code>settings</code> |
| KV entry | <code>config/orders-service,prod/data</code> | <code>config/orders-service,prod/settings</code> |

Changing data-key on the client without migrating data to the new key will cause the client to miss the document. During migration, synchronize the client configuration change and KV paths; do not delete old keys until instances have switched to the new key and been verified.

### data-key Is Not a List of Filenames

This property represents a single KV entry name per context. It does not automatically discover all files in a context and is not a mechanism for naming multiple YAML files. If you need multiple independent files, see the FILES format in a later section.

## 4. Storing YAML Documents in Consul KV

When selecting <code>format: YAML</code>, each context can contain one YAML document in the key identified by data-key.

Example creating the shared key:

~~~bash
consul kv put config/application/data @application.yml
~~~

Contents of <code>application.yml</code>:

~~~yaml
platform:
  company-name: Example
  default-timeout: 2s

logging:
  level:
    root: INFO
~~~

Creating a dedicated key for orders-service:

~~~bash
consul kv put config/orders-service/data @orders-service.yml
~~~

Contents:

~~~yaml
orders:
  reservation:
    timeout: 3s
    max-attempts: 3
~~~

Creating a dedicated key for the production profile:

~~~bash
consul kv put config/orders-service,prod/data @orders-service-prod.yml
~~~

Contents:

~~~yaml
orders:
  reservation:
    timeout: 1s
    max-attempts: 2
~~~

In these examples, <code>@filename</code> is Consul CLI syntax to read file contents as the value. The source file is just a way to prepare the document; Consul stores the content as the value of a KV key.

You can read it back:

~~~bash
consul kv get config/orders-service,prod/data
~~~

The output is the YAML content currently stored in the KV entry. If you need to inspect metadata, use the corresponding Consul command or API to check <code>CreateIndex</code>, <code>ModifyIndex</code>, and <code>Flags</code> when present.

## 5. Sending YAML Documents via the Consul HTTP API

The Consul KV HTTP API accepts the value in the request body. Example:

~~~bash
curl --request PUT \
  --header "X-Consul-Token: $CONSUL_HTTP_TOKEN" \
  --data-binary "@orders-service.yml" \
  "https://consul.internal/v1/kv/config/orders-service/data"
~~~

The API typically returns a boolean indicating whether the write was accepted. Use <code>--data-binary</code> to send the exact file contents, preserving newlines and characters from the source file.

To read a key:

~~~bash
curl \
  --header "X-Consul-Token: $CONSUL_HTTP_TOKEN" \
  "https://consul.internal/v1/kv/config/orders-service/data"
~~~

The GET API returns metadata and a Base64-encoded value in the <code>Value</code> field of the JSON response. The Consul CLI usually decodes and displays the value more conveniently.

Do not put real tokens into repositories, documentation, or CI logs. In production environments, use HTTPS, Consul ACLs, and least-privilege service identities.

## 6. Organizing Shared, Profile, and Application Configuration

A maintainable structure splits by scope from broad to narrow:

~~~text
config/
  application/
    data
  application,dev/
    data
  application,prod/
    data
  orders-service/
    data
  orders-service,dev/
    data
  orders-service,prod/
    data
  inventory-service/
    data
  inventory-service,prod/
    data
~~~

Each <code>data</code> entry is an independent YAML document.

### Shared Configuration

<code>config/application/data</code> can hold defaults shared across multiple services:

~~~yaml
platform:
  connect-timeout: 500ms
  request-timeout: 3s

logging:
  level:
    root: INFO
~~~

Do not place secrets specific to one application in the shared context. All clients with read access to the shared context can receive those properties.

### Environment-Specific Shared Configuration

<code>config/application,prod/data</code> contains shared values for the production profile:

~~~yaml
platform:
  request-timeout: 2s

logging:
  level:
    root: WARN
~~~

### Application-Specific Configuration

<code>config/orders-service/data</code> contains configuration specific to orders-service:

~~~yaml
orders:
  reservation:
    max-attempts: 4
    timeout: 3s
~~~

### Application- and Profile-Specific Configuration

<code>config/orders-service,prod/data</code> contains overrides specific to orders in production:

~~~yaml
orders:
  reservation:
    max-attempts: 2
    timeout: 1s
~~~

Organizing configuration this way reduces duplicating entire configurations across environments. Shared contexts hold defaults, while narrower contexts declare only the properties that need to be overridden.

## 7. Precedence Order and Verifying Final Values

Spring Cloud Consul Config combines contexts into multiple property sources. In the common default layout, shared configuration has lower precedence than application-specific configuration; profile-specific contexts can override corresponding non-profile values.

With the example above, the order from lowest to highest is commonly understood as:

1. <code>config/application</code>
2. <code>config/application,prod</code>
3. <code>config/orders-service</code>
4. <code>config/orders-service,prod</code>

For <code>orders.reservation.timeout</code>, the final value in the example is <code>1s</code>; <code>max-attempts</code> is <code>2</code>. If a key appears only in the shared context, the application still receives that value without repeating it in its own context.

Do not rely solely on the list above to draw conclusions about runtime behavior. Actual property source ordering also depends on the Spring Cloud Consul version, active profiles, loading mechanism, and other Spring Boot sources such as environment variables, system properties, or command-line arguments. Inspect the client's Environment and values bound to beans when verification is needed.

### Overridden Property Example

Suppose:

| Context | <code>orders.reservation.timeout</code> |
|---|---:|
| <code>application</code> | <code>3s</code> |
| <code>application,prod</code> | <code>2s</code> |
| <code>orders-service</code> | <code>4s</code> |
| <code>orders-service,prod</code> | <code>1s</code> |

If property sources are applied in the precedence order above, production orders-service uses <code>1s</code>. A higher-precedence environment variable or startup flag can still override this value on the client side.

## 8. YAML, PROPERTIES, FILES, and KEY_VALUE Formats

<code>data-key</code> only applies to formats that store a document's content in a single KV entry. Choose the format based on how your team wants to govern data.

| Format | Storage layout | Role of data-key |
|---|---|---|
| <code>YAML</code> | One YAML document in one KV entry per context | Used to select the key holding the document |
| <code>PROPERTIES</code> | One Java Properties document in one KV entry per context | Used to select the key holding the document |
| <code>FILES</code> | Multiple separate files stored as KV entries under the context | Does not use data-key in the YAML/PROPERTIES way |
| <code>KEY_VALUE</code> | Each property stored as one KV entry | Does not need a document data-key |

Format names and parser details depend on the Spring Cloud Consul version. Use the values supported by your project's version.

### YAML: One Document per Context

Example:

~~~yaml
spring:
  cloud:
    consul:
      config:
        format: YAML
        data-key: data
~~~

The KV entry <code>config/orders-service/data</code> contains the entire YAML. This works well when you want to group related properties in one document and review changes as a unit.

### PROPERTIES: One key=value Document

Example:

~~~yaml
spring:
  cloud:
    consul:
      config:
        format: PROPERTIES
        data-key: application.properties
~~~

The KV entry <code>config/orders-service/application.properties</code> can contain:

~~~properties
orders.reservation.timeout=3s
orders.reservation.max-attempts=3
logging.level.root=INFO
~~~

Here, the data-key name is changed to <code>application.properties</code>, so the KV path ends with that name.

### FILES: Multiple Independent Documents

When you want to split configuration into multiple smaller files, FILES is usually better suited than cramming everything into a single YAML document.

Illustrative structure:

~~~text
config/
  orders-service/
    application.yml
    reservation.yml
    integrations.yml
    logging.properties
  orders-service,prod/
    application.yml
    reservation.yml
~~~

Each file is stored under a KV key corresponding to the filename. The client reads supported files in the context and parses them according to their extensions. Verify the exact path conventions, extensions, and parser behavior of your version before migrating data.

Advantages:

- Group configuration by domain or owning team.
- Review and update a small document without rewriting the entire configuration.
- Reduce conflicts when multiple teams manage configuration together.
- Apply write permissions per prefix/file if policies are designed accordingly.

Disadvantages:

- Multiple KV entries must be updated together when a change spans multiple files.
- Duplicate keys across files can make property source ordering harder to reason about.
- Requires clear filename and ownership conventions.

### KEY_VALUE: Each Property Is an Entry

Example:

~~~text
config/orders-service/orders.reservation.timeout = 3s
config/orders-service/orders.reservation.max-attempts = 3
config/orders-service/logging.level.root = INFO
~~~

This suits a small number of simple properties that need individual edits or automation updates. However, as the number of keys grows, the KV tree can become hard to review as a cohesive change. It requires naming conventions, namespacing, and checks for stale keys.

## 9. When to Use One data-key vs. Splitting into Multiple Files

You can follow these guidelines:

| Need | Organizational approach to consider |
|---|---|
| Small service configuration changing together | One YAML document with data-key |
| Shared and profile-specific configuration | Multiple contexts, one document per context |
| Multiple teams owning independent configuration domains | FILES with domain-based filenames |
| Automation updating only a few scalar properties | KEY_VALUE |
| Want to keep familiar YAML/Properties files | FILES or a single YAML/PROPERTIES document |
| Want to separate read permissions per application | Dedicated prefixes/contexts and Consul ACLs |

Do not split just because you can create many KV keys. If properties must change together to preserve invariants, store and release them as a unit or use a synchronized update workflow.

Conversely, an oversized document containing configuration from many domains makes reviews difficult and forces a single team to hold write access to every property. Split by change lifecycle, ownership, and dependencies.

## 10. Multi-Document YAML and Consul Profiles

Spring Boot has a multi-document YAML syntax separated by <code>---</code>. However, do not assume Spring Boot's profile activation mechanism inside an <code>application.yml</code> file behaves identically when the content is stored as a Consul KV value and loaded by Spring Cloud Consul's parser.

With Consul Config, the explicit way to separate configuration by profile is to use separate contexts generated via <code>profile-separator</code>:

~~~text
config/application/data
config/application,dev/data
config/application,prod/data
config/orders-service/data
config/orders-service,dev/data
config/orders-service,prod/data
~~~

Each key holds the document for its exact context. This lets operators see the profile directly in the KV path without depending on whether the parser supports embedded profile directives inside YAML.

If a project wants to use multiple YAML documents inside a single KV value, verify the exact parser and Spring Cloud Consul version with integration tests. Do not mix two profile mechanisms without a clear convention.

## 11. Separating Environments with Prefixes and ACLs

You can isolate the KV tree by environment using distinct prefixes:

~~~yaml
spring:
  cloud:
    consul:
      config:
        prefix: config/prod
~~~

Then shared contexts can reside under:

~~~text
config/prod/application/data
config/prod/orders-service/data
config/prod/orders-service,prod/data
~~~

Another approach is using Consul namespaces or clusters/partitions depending on available features and edition. Choose an isolation strategy so each service identity can read only the configuration scope it needs.

Example ACL policy allowing orders-service to read only its own prefix:

~~~hcl
key_prefix "config/prod/orders-service/" {
  policy = "read"
}
~~~

If the application needs to read the shared context, grant additional read permission for the exact shared prefix. Do not grant write permission to a runtime Config Client just because it needs to read configuration.

A configuration release pipeline can hold separate write permissions scoped to the prefixes the pipeline manages. Separate application read tokens from automation write tokens.

Consul KV does not automatically turn a value into a secret simply because the key sits under a prefix named <code>secrets</code>. Use ACLs to restrict access, TLS to protect transport, and a secret manager such as Vault for sensitive data requiring rotation, auditing, or leases. Never put plaintext passwords/tokens into shared contexts.

## 12. Updating Multiple Documents Safely

A change may require updating multiple contexts or multiple files. If a client reads data at the exact moment KV entries are being written sequentially, it may observe a mix of old and new versions.

Example requiring simultaneous updates:

- <code>config/application/data</code>: default timeout.
- <code>config/orders-service/data</code>: retry policy.
- <code>config/orders-service,prod/data</code>: production override.

Consul KV provides index and compare-and-set (CAS) mechanisms per key. Consul also has a transaction API for a group of KV operations within transaction limits. Do not assume multiple independent <code>consul kv put</code> commands form an atomic transaction.

A safe release workflow:

1. Prepare all candidate documents in a repository or release workspace.
2. Parse YAML/Properties and validate schemas.
3. Test the configuration with the exact application version.
4. Verify cross-context invariants.
5. Write candidates to a staging prefix or dedicated namespace.
6. Have a test client read all candidates and verify final values.
7. If multi-key atomic updates are needed, use the Consul transaction API within supported limits; otherwise promote in batches with a version marker.
8. Monitor client refreshes and roll back if any instance enters an inconsistent state.

If values must transition together, combine them into one document/entry or use a version marker that the application accepts only when all parts share the same version. Do not assume a series of individual <code>consul kv put</code> commands acts as a KV-wide transaction.

### Compare-and-Set for a Single Key

The Consul KV HTTP API supports CAS via the key's <code>ModifyIndex</code>. When writing, pass the expected index via the <code>cas</code> parameter:

~~~bash
curl --request PUT \
  --header "X-Consul-Token: $CONSUL_HTTP_TOKEN" \
  --data-binary "@orders-service.yml" \
  "https://consul.internal/v1/kv/config/orders-service/data?cas=12345"
~~~

For example, <code>12345</code> is a previously read ModifyIndex. If the key changed since that read, CAS rejects the write against the stale index. This prevents overwriting newer changes, though it only guards that single key operation; it does not create a transaction across multiple keys.

## 13. Changing data-key or Format Without Breaking Clients

Switching from <code>data</code> to <code>settings</code> or changing format from YAML to FILES is a storage protocol change between the Config Client and Consul KV.

Follow this sequence:

1. Identify all clients currently using the existing prefix, context, format, and data-key.
2. Prepare data in the new structure alongside the old structure.
3. Verify using a canary client configured with the new settings.
4. Confirm application, profile, and bound values are complete.
5. Migrate clients in batches or via a controlled rollout.
6. Monitor lookup, parsing, and refresh errors.
7. Delete old keys only when no client needs them anymore and a recovery backup exists.

Do not change data-key on a subset of instances and immediately delete the old keys. Replicas running different configuration versions may read different keys at the same time.

If the format is YAML, <code>data-key</code> is used to locate the document. If switching to FILES, you must create KV entries following file naming conventions and configure the new format; simply changing <code>data-key</code> does not split one document into multiple files.

## 14. Verifying That the Client Loaded the Right Document

When a client does not receive the expected configuration, check in order:

1. <code>spring.application.name</code> and <code>spring.cloud.consul.config.name</code>.
2. Active profiles and <code>spring.cloud.consul.config.profile-separator</code>.
3. Prefix and default context.
4. Format and data-key.
5. Full KV path of each context.
6. Whether the ACL token has read permission on the right prefixes.
7. Whether the value content parses cleanly under the selected format.
8. Property sources and final values in the Spring Environment.
9. Whether other client-side sources like environment variables or command-line arguments override it.

You can use the Consul CLI to inspect:

~~~bash
consul kv get config/application/data
consul kv get config/orders-service/data
consul kv get config/orders-service,prod/data
~~~

If the CLI can read a key but the client does not receive its values, check the exact path the client queries, the format, data-key, and Config Client logs. Being able to read a key does not prove it belongs to an active context.

### Common Errors

| Symptom | Possible cause | What to check |
|---|---|---|
| KV has data but client sees nothing | Wrong prefix, context, profile, or application name | Compare against the paths the client queries |
| YAML is not parsed | Format not set to YAML or syntax error in value | Check <code>spring.cloud.consul.config.format</code> and content |
| Client cannot find document | Client data-key differs from stored key name | Compare leaf keys in KV |
| Configuration disappears after changing data-key | New keys not yet created under the new data-key | Check new KV paths before rollout |
| Property overridden unexpectedly | Same key exists in multiple contexts or runtime sources | Check PropertySource order and origin |
| Some instances have different values | Different active profiles, prefixes, tokens, or refresh times | Compare configuration and KV index per instance |
| FILES loads only partially | Incorrect filename, extension, or context structure | Check the version's FILES conventions |
| Consul returns 403 | ACL token lacks read permission | Check client policy and token |
| Consul is unreachable | Wrong DNS, TLS, address, or datacenter | Check connectivity and Consul client configuration |

## 15. Tracking Changes and Recovery

Spring Cloud Consul Config can watch KV changes to refresh configuration via the watch mechanism if enabled. Watch behavior, wait intervals, and refresh mechanics depend on version and configuration. A KV change does not guarantee every application bean updated successfully.

When tracking a change rollout, record:

- Contexts and KV keys changed.
- ModifyIndex or version metadata of keys.
- Applications, profiles, and instances that loaded them.
- Timestamps of change detection and refresh.
- Parse, binding, and validation results.
- Readiness status and business errors after refresh.

For rollback, save the previous content and index/version before updating. If a candidate causes errors, restore the verified value, then confirm clients reread it and refresh-capable beans receive the expected values. If runtime consistency cannot be proven, perform a rolling restart against a known good configuration version.

Consul KV has index metadata, but it does not provide Git branches or labels the way the Spring Cloud Config Git backend does. If you need branch/tag management, pull request reviews, and configuration history as source code, use Git as the authoring source and sync into Consul, or use a backend suited to versioning requirements. Do not treat <code>ModifyIndex</code> as a Git label.

## 16. Checklist for Organizing data-key and Multiple Documents

- [ ] Prefix, default context, application name, and profile separator are defined.
- [ ] Appropriate format selected: YAML, PROPERTIES, FILES, or KEY_VALUE.
- [ ] If using YAML/PROPERTIES, data-key matches the leaf KV entry exactly.
- [ ] Understood that data-key is not a prefix, application name, or file list.
- [ ] Shared, profile, and application configurations are separated into clear contexts.
- [ ] Do not assume Spring Boot's multi-document YAML behaves the same as Consul Config parsing.
- [ ] If using FILES, verified paths, filenames, and extensions with the project's version.
- [ ] Key collision rules and precedence verified in the client.
- [ ] Consul ACLs grant read access only to applications and write access only to required pipelines.
- [ ] Secrets stored with an appropriate mechanism, without relying on prefix names to treat KV as a secret store.
- [ ] Multi-key updates have candidate, verification, and rollback plans.
- [ ] CAS used when needed to avoid overwriting a modified key.
- [ ] data-key/format changes rolled out compatibly without deleting old keys prematurely.
- [ ] Property sources and final values verified on the client.
- [ ] Logs/metrics capture context, index, and refresh results without leaking secrets.

<code>data-key</code> is the KV entry name holding a YAML or Properties document within each context; it does not determine the application, profile, or prefix. To organize multi-document configuration, divide contexts by shared/profile/application scope, choose FILES when multiple independent files are needed, and choose KEY_VALUE when managing individual properties. Combining clear path conventions, precedence verification, least-privilege ACLs, and controlled rollouts enables Config Clients to load the right documents from Consul and avoid inconsistent configuration states.
