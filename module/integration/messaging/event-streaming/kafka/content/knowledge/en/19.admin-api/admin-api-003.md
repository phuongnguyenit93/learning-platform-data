# Reading and Modifying Configurations with `incrementalAlterConfigs`

## Kafka Configuration Administration via the Java Admin API

Kafka provides `AdminClient` so applications can administer a cluster without running CLI commands manually. With the Admin API, applications can read topic or broker configurations, modify configurations when needed, inspect results, and automate operational workflows.

An administrative configuration workflow typically involves two steps:

1. Use `describeConfigs()` to read the current configuration of a `ConfigResource`.
2. Use `incrementalAlterConfigs()` to apply one or more intentional changes.

`incrementalAlterConfigs()` supports `SET`, `DELETE`, `APPEND`, and `SUBTRACT` operations. Importantly, this API only modifies the specified keys; other configurations on the resource remain unchanged. This reduces risk when automating topic/broker management in KAFKA systems.

## 1. AdminClient and ConfigResource

### 1.1 Creating AdminClient

`AdminClient` is the Kafka administrative client. It connects to the cluster via `bootstrap.servers`, retrieves required metadata, and sends administrative requests to the appropriate broker.

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");

try (AdminClient admin = AdminClient.create(props)) {
    // Perform administrative operations here.
}
```

In production, also configure SASL/TLS, truststore/keystore, timeouts, and cluster security properties. Do not embed usernames/passwords or private keys directly in source code; use a secret manager or an appropriate credential provisioning mechanism.

`AdminClient` supports asynchronous calls and is thread-safe. Administrative methods typically return a result object containing `KafkaFuture` instances; the application decides whether to wait with `get()`, combine multiple futures, or handle them via callbacks. Always close the client when done to release network connections and threads.

### 1.2 ConfigResource identifies the target object

`ConfigResource` identifies the resource type and resource name. Common types include:

| Resource type | Resource name | Example |
|---|---|---|
| `TOPIC` | Topic name | `orders` |
| `BROKER` | Broker ID as a string | `1` |
| `BROKER_LOGGER` | Broker ID | `1` |

Example creating a resource for a topic:

```java
ConfigResource topic = new ConfigResource(
        ConfigResource.Type.TOPIC,
        "orders"
);
```

When operating on broker configs, you must identify the right configuration scope: dynamic configs applied to a single broker, default configs for brokers, or logger configs. How the resource is represented and which permissions are required depend on the config type and Kafka version; do not use a topic `ConfigResource` for broker configurations.

## 2. Reading configurations with `describeConfigs()`

### 2.1 Retrieving current topic configurations

`describeConfigs()` returns the configuration of a resource. For a topic, the result includes config entries exposed by the broker, such as `cleanup.policy`, `retention.ms`, and `min.insync.replicas`.

```java
ConfigResource resource = new ConfigResource(
        ConfigResource.Type.TOPIC,
        "orders"
);

DescribeConfigsResult result = admin.describeConfigs(List.of(resource));
Config config = result.all().get().get(resource);

for (ConfigEntry entry : config.entries()) {
    String value = entry.isSensitive() ? "<redacted>" : entry.value();
    System.out.printf("%s=%s, source=%s, readOnly=%s%n",
            entry.name(), value, entry.source(), entry.isReadOnly());
}
```

The snippet prints only non-sensitive values. Certain sensitive configs may be marked `isSensitive()` by the broker and omit their actual value; do not attempt to read or write secret values into logs.

### 2.2 Understanding configuration sources

A configuration value may come from a topic/broker-specific override or be inherited from defaults. `ConfigEntry.source()` helps identify the source, for example:

- `DYNAMIC_TOPIC_CONFIG`: dynamic configuration set specifically for the topic.
- `DYNAMIC_BROKER_CONFIG`: dynamic configuration set specifically for a broker.
- `DYNAMIC_DEFAULT_BROKER_CONFIG`: dynamic default configuration applied to brokers.
- `STATIC_BROKER_CONFIG`: broker configuration loaded from a static configuration file.
- `DEFAULT_CONFIG`: Kafka default value.

Exact source values and representations may vary across Kafka versions. When you need to explain why a value is in effect, check both the source and the entry's synonyms if your API version provides them. Do not infer that a value is a dedicated override simply because it appears in the configuration list.

### 2.3 Reading a config does not mean every key can be modified

`describeConfigs()` shows the configuration and entry metadata, but does not guarantee that every key can be updated dynamically. Some broker configs are read-only, some require a restart, and some allow dynamic updates per broker or cluster-wide.

Before modifying a broker config, check the configuration documentation for the exact Kafka version to determine its update mode. For topic configs, most operational settings can be updated dynamically, though you still need to review each key's constraints and impact.

## 3. Why use `incrementalAlterConfigs`?

### 3.1 Differences from the legacy `alterConfigs()`

The legacy `alterConfigs()` API replaces a resource's configuration according to the full set of configs submitted. If the application sends only one key while other keys already have overrides, there is a risk of deleting/resetting overrides that were omitted from the request.

`incrementalAlterConfigs()` applies changes per key and operation. Keys not present in the request retain their current values.

Incremental AlterConfigs was introduced in Kafka 2.3. When deploying, confirm that both brokers and the Java client support this API; if an environment runs multiple broker versions, check compatibility against target brokers before rolling out administrative tooling.

| API | Behavior |
|---|---|
| `alterConfigs()` | Replaces resource configuration with the submitted entries; omitted entries may be reset |
| `incrementalAlterConfigs()` | Applies operations to the specified keys; other keys remain unchanged |

When you only want to change `retention.ms` while preserving `cleanup.policy`, `min.insync.replicas`, and other overrides, the incremental API expresses intent much more clearly.

### 3.2 Four main operations

`AlterConfigOp` pairs a `ConfigEntry` with an operation type:

| Operation | Meaning | Use case |
|---|---|---|
| `SET` | Sets a new value for the key | Set `retention.ms=604800000` |
| `DELETE` | Removes the key's override so the resource falls back to inherited/default value | Remove topic override for `retention.ms` |
| `APPEND` | Adds a value to a list-typed configuration | Add `compact` to `cleanup.policy` |
| `SUBTRACT` | Removes a value from a list-typed configuration | Remove `delete` from `cleanup.policy` |

`APPEND` and `SUBTRACT` are intended for list-typed configurations. Do not use them for scalar values such as `retention.ms`. `SET` on a list config replaces the entire list value; `APPEND`/`SUBTRACT` modify the specified elements.

`DELETE` does not mean setting an empty string. It removes the corresponding override so Kafka uses the inherited or default value according to configuration scope.

## 4. Modifying topic configs with `incrementalAlterConfigs`

### 4.1 Creating `SET` operations

Example setting `min.insync.replicas` to 2 and `retention.ms` to 7 days:

```java
ConfigResource topic = new ConfigResource(
        ConfigResource.Type.TOPIC,
        "orders"
);

List<AlterConfigOp> operations = List.of(
        new AlterConfigOp(
                new ConfigEntry("min.insync.replicas", "2"),
                AlterConfigOp.OpType.SET
        ),
        new AlterConfigOp(
                new ConfigEntry("retention.ms", "604800000"),
                AlterConfigOp.OpType.SET
        )
);

Map<ConfigResource, Collection<AlterConfigOp>> changes = Map.of(
        topic, operations
);

AlterConfigsResult result = admin.incrementalAlterConfigs(changes);
result.values().get(topic).get();
```

Config values are passed as strings. The broker validates type and value domain according to the config definition. If a key does not exist or a value is invalid, the corresponding future completes with an error.

### 4.2 Adding an element with `APPEND`

Suppose `cleanup.policy` is currently `delete` and you want to also enable compaction. You can append `compact`:

```java
AlterConfigOp appendCompact = new AlterConfigOp(
        new ConfigEntry("cleanup.policy", "compact"),
        AlterConfigOp.OpType.APPEND
);

admin.incrementalAlterConfigs(Map.of(topic, List.of(appendCompact)))
        .values().get(topic).get();
```

The expected result is a config containing both `delete` and `compact`, i.e., `cleanup.policy=delete,compact`. This is a list modification, not a full replacement with `compact`.

Before appending, read the current configuration to determine whether the element already exists. This is especially important when retrying requests after a timeout or when multiple administrative processes may modify the same key concurrently.

### 4.3 Removing an element with `SUBTRACT`

If you want to remove `delete` while keeping `compact`:

```java
AlterConfigOp subtractDelete = new AlterConfigOp(
        new ConfigEntry("cleanup.policy", "delete"),
        AlterConfigOp.OpType.SUBTRACT
);

admin.incrementalAlterConfigs(Map.of(topic, List.of(subtractDelete)))
        .values().get(topic).get();
```

After the operation, `cleanup.policy` retains `compact`. Check the semantic impact of the policy after the change: a compact-only topic no longer deletes segments by time/size as `delete` does.

### 4.4 Removing an override with `DELETE`

If a topic has its own `retention.ms` override and you want to revert to the inherited value:

```java
AlterConfigOp deleteRetentionOverride = new AlterConfigOp(
        new ConfigEntry("retention.ms", null),
        AlterConfigOp.OpType.DELETE
);

admin.incrementalAlterConfigs(
        Map.of(topic, List.of(deleteRetentionOverride))
).values().get(topic).get();
```

For the `DELETE` operation, the value in `ConfigEntry` is not used as a new setting; `null` indicates no value is being set. Do not use `SET` with an empty string as a substitute for `DELETE`.

## 5. Validating before applying

`AlterConfigsOptions` supports `validateOnly(true)` on compatible API versions. This mode asks the broker to validate the request without persisting changes.

```java
AlterConfigsOptions validateOptions = new AlterConfigsOptions()
        .validateOnly(true)
        .timeoutMs(10_000);

AlterConfigsResult validation = admin.incrementalAlterConfigs(
        changes,
        validateOptions
);

validation.values().get(topic).get();
```

If validation succeeds, you can send the real request with `validateOnly(false)` or default options. Validate-only does not hold a lock or reservation on the configuration; resource state can change between validation and application. Therefore, still handle errors on the real request and read back after updating.

## 6. Modifying multiple resources and handling asynchronous results

### 6.1 A single request can contain multiple resources

The Admin API accepts a map from `ConfigResource` to a collection of operations. For example, you can alter configurations for two topics in the same request:

```java
ConfigResource orders = new ConfigResource(
        ConfigResource.Type.TOPIC, "orders");
ConfigResource payments = new ConfigResource(
        ConfigResource.Type.TOPIC, "payments");

Map<ConfigResource, Collection<AlterConfigOp>> changes = new HashMap<>();
changes.put(orders, List.of(
        new AlterConfigOp(new ConfigEntry("retention.ms", "604800000"),
                AlterConfigOp.OpType.SET)
));
changes.put(payments, List.of(
        new AlterConfigOp(new ConfigEntry("retention.ms", "1209600000"),
                AlterConfigOp.OpType.SET)
));

AlterConfigsResult result = admin.incrementalAlterConfigs(changes);
```

Results are returned per resource. Do not assume a multi-resource request is an atomic transaction: one resource can succeed while another fails.

### 6.2 Checking each future

You can wait on each resource individually to determine its specific outcome:

```java
for (Map.Entry<ConfigResource, KafkaFuture<Void>> entry
        : result.values().entrySet()) {
    ConfigResource resource = entry.getKey();
    try {
        entry.getValue().get();
        System.out.println("Updated: " + resource);
    } catch (ExecutionException exception) {
        Throwable cause = exception.getCause();
        System.err.println("Failed: " + resource + " - " + cause);
    }
}
```

In production, also handle `InterruptedException`, timeouts, and cancellation. When a thread is interrupted, restore the interrupt flag via `Thread.currentThread().interrupt()` before returning control.

### 6.3 Timeout does not mean the update definitely did not happen

If the client times out or loses connectivity while waiting on the future, the broker may already have applied the configuration while the response failed to reach the client. Do not immediately resend `APPEND` or `SUBTRACT` without reading the current state first.

Safe procedure:

1. Record the resource, key, operation, and request correlation ID.
2. Once connectivity stabilizes, call `describeConfigs()` to read the actual state.
3. Compare the current value with the desired state.
4. Send only the missing operations; avoid duplicate appends or accidental element removals.
5. Record the result and source of the change.

`SET` to a fixed value is generally easier to repeat than `APPEND`/`SUBTRACT`, yet verification is still needed because another operator could have modified the configuration concurrently.

## 7. Reading back and verifying after changes

After the future reports success, call `describeConfigs()` to check the effective value:

```java
DescribeConfigsResult described = admin.describeConfigs(List.of(topic));
Config updated = described.all().get().get(topic);

for (ConfigEntry entry : updated.entries()) {
    if (Set.of("retention.ms", "min.insync.replicas", "cleanup.policy")
            .contains(entry.name())) {
        System.out.printf("%s=%s (source=%s)%n",
                entry.name(),
                entry.isSensitive() ? "<redacted>" : entry.value(),
                entry.source());
    }
}
```

Verify both the value and the source. For example, after `DELETE`, the value may revert to the broker default; if you only compare the string without inspecting the source, the application might mistakenly assume the override still exists.

For broker configs, some dynamic changes take effect immediately, while others take effect only after a restart or are constrained by update mode. Reading the configuration back confirms that metadata was saved; it does not by itself prove that every runtime component has applied the change. Check update mode documentation and broker metrics/runtime behavior.

## 8. Modifying broker configurations

`incrementalAlterConfigs()` can manage dynamic broker configs if the config allows dynamic updates and the broker supports the corresponding operation. The resource typically uses `ConfigResource.Type.BROKER` with the broker ID.

Example representing a broker resource:

```java
ConfigResource broker = new ConfigResource(
        ConfigResource.Type.BROKER,
        "1"
);
```

You then construct operations and submit them via `incrementalAlterConfigs()` just as with topics. However, you must verify that the specific config has a suitable update mode, whether it can be changed per-broker or cluster-wide, and whether it requires a restart.

Do not use the Admin API to attempt changing read-only static configs or configs that do not support dynamic updates. Those configurations require a controlled config-file/broker-deployment edit and rolling restart workflow.

## 9. Security and ACL permissions

The Admin API is governed by Kafka authorization. Typically:

- Reading resource configurations requires `DESCRIBE_CONFIGS` permission on the corresponding resource.
- Modifying configurations requires `ALTER_CONFIGS` permission on the corresponding resource.
- Connections and authentication also depend on listeners, SASL/TLS, and cluster authorizer configuration.

Actual required permissions depend on the resource type and security configuration. Grant least privilege to administrative services: only the topics/brokers they need to operate on, avoiding superuser credentials in business applications.

Do not write sensitive values, JAAS configs, passwords, or certificate material to logs. When logging operations, log only the resource, key, operation type, and outcome; mask values if the config could contain secrets.

## 10. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `alterConfigs()` to edit one key | May reset other overrides not included in the request | Use `incrementalAlterConfigs()` for partial updates |
| Using `SET` on a list when only adding an element | Replaces the entire list | Use `APPEND` |
| Using `APPEND` on a scalar config | Invalid request | Use `SET` for scalar values |
| Using an empty string instead of `DELETE` | Produces an invalid or unintended value | Use `AlterConfigOp.OpType.DELETE` |
| Retrying `APPEND` after timeout without reading back | May add duplicate elements or apply wrong state | Call `describeConfigs()` and compare before retrying |
| Assuming a multi-resource request is atomic | Partial success, partial failure | Check futures per resource and handle compensation |
| Modifying broker config without checking update mode | Value saved but not applied at runtime or requires restart | Check config documentation and runtime state |
| Missing ACLs | Receives `ClusterAuthorizationException` or `TopicAuthorizationException` | Grant `ALTER_CONFIGS`/`DESCRIBE_CONFIGS` on the proper resource |
| Not reading back after update | Fails to detect unexpected effective configuration | Describe and verify value/source |
| Logging entire configs | May expose sensitive information | Check `isSensitive()` and redact |

## 11. Safe configuration administration workflow

A workflow suitable for internal operational tooling:

1. Verify the cluster, environment, and operator/service identity.
2. Identify the exact `ConfigResource` and verify that the resource exists.
3. Read the current configuration with `describeConfigs()`.
4. Compare current values with target values; skip creating operations if already matching.
5. Check update mode, config type, ACLs, and operational impact.
6. Send a `validateOnly` request if supported by the broker/client and inspect results.
7. Apply operations using `incrementalAlterConfigs()`.
8. Check each future individually; do not assume all resources succeed together.
9. Re-read configurations and verify value/source/runtime behavior.
10. Write an audit event including actor, resource, key, operation, timestamp, and outcome.

For changes affecting retention, replication, or durability—such as `retention.ms`, `cleanup.policy`, and `min.insync.replicas`—evaluate the impact on storage capacity, replay capability, availability, and producer behavior before applying.

## 12. Production checklist

- `AdminClient` uses TLS/SASL and credentials are managed securely.
- Resource type and name are specified accurately.
- Minimum required `DESCRIBE_CONFIGS` and `ALTER_CONFIGS` permissions are configured.
- Current configuration has been read and source/inheritance is understood.
- Correct choice of `SET`, `DELETE`, `APPEND`, or `SUBTRACT`.
- `APPEND`/`SUBTRACT` used only on list-typed configs.
- `validateOnly` used where appropriate, while still checking the real request.
- Futures handled per resource with explicit timeouts.
- On ambiguous timeouts, describe before retrying.
- Config verified after update and broker update mode checked.
- Audit logging in place with sensitive values redacted.
- Rollback plan or inverse operation prepared.

## Conclusion

`describeConfigs()` reads current configurations and resource metadata; `incrementalAlterConfigs()` applies targeted per-key changes via `SET`, `DELETE`, `APPEND`, or `SUBTRACT`. Unlike the legacy full-replacement config API, the incremental API preserves unspecified keys, making it suitable for topic and broker administration tools.

When using the Admin API in KAFKA, identify the right resource, inspect config sources and update modes, match operations to config types, check each future, and read back after modifications. In particular, a timeout does not prove a request was not applied; reconcile state before retrying. Combining least-privilege ACLs, validate-only checks, audit logs, and redaction makes configuration administration automated, observable, and recoverable.
