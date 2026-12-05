# Reading ConfigMaps from Volumes Instead of Calling the Kubernetes API

In the **ConfigMap** chapter of **SPRING_CLOUD_KUBERNETES**, an application does not necessarily need a Kubernetes client solely to receive configuration. Kubernetes can fetch the ConfigMap, project the data into a Pod volume, and then Spring Boot reads those files using its Config Data mechanism.

This approach fits when you want the application to consume configuration as files, minimize Kubernetes API access requirements, and manage changes through deployment workflows. If the application also uses DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher, evaluate each feature's requirements separately; reading ConfigMaps from a volume does not automatically eliminate all other API calls.

## 1. Where does the data path differ?

### Reading directly via API

```text
Application process
    -> Kubernetes client
    -> Kubernetes API
    -> ConfigMap
    -> Spring Environment
```

The application must have the library, connection details, and permissions for the API operations actually performed.

### Reading from a volume

```text
ConfigMap in the Pod's namespace
    -> Kubernetes prepares the volume
    -> Files inside the container
    -> Spring Boot Config Data
    -> Spring Environment
```

The Java process opens files just like ordinary external configuration files. It does not need `get`, `list`, or `watch` permissions on ConfigMaps via the Kubernetes API simply to read mounted files.

This does not mean Kubernetes skips using APIs at the infrastructure layer. Kubernetes remains responsible for retrieving data and provisioning the volume; the application delegates source retrieval responsibility to the platform.

## 2. Choose the data representation before writing the import

There are two common representations:

| Form in ConfigMap | Result in volume | How Spring Boot reads it |
| --- | --- | --- |
| One key holds an entire `application.yaml` or `application.properties` | One structured configuration file | Import file with `file:` |
| Each key is a single property | Multiple files, each holding one value | Import directory with `configtree:` |

Example of the first form:

```text
/etc/checkout/application.yaml
    content is a YAML document
```

Example of the second form:

```text
/etc/checkout-kv/checkout.request-timeout
    content is "2s"

/etc/checkout-kv/checkout.currency
    content is "VND"
```

Do not swap the two import styles without changing the data organization. A complete YAML file does not automatically turn into individual properties merely by placing it in a directory imported with `configtree:`.

The examples below use Spring Boot's Config Data mechanism, available since Spring Boot 2.4. Projects must select Spring Boot and Spring Cloud versions compatible with any Spring Cloud Kubernetes features still in use.

## 3. Option A: mounting a complete YAML file

Suppose `checkout-service` needs three non-secret properties:

- Payment service address.
- Timeout for payment calls.
- A configuration version marker for observing rollouts.

### Step 1: create the ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-file-config
  namespace: shop
data:
  application.yaml: |
    checkout:
      payment-base-url: "http://payment-service"
      request-timeout: "2s"
      config-version: "v1"
```

There are two YAML layers:

1. The outer YAML defines the ConfigMap object.
2. The string following `application.yaml: |` is the file content that Spring Boot will parse.

Kubernetes does not parse this string content according to Spring's property model. An accepted ConfigMap does not prove the inner document has valid syntax or valid semantics for the application.

The `application.yaml` key will be mapped as the filename when mounted. The ConfigMap name is `checkout-file-config`, referenced in the Pod manifest; there is no automatic ConfigMap selection by `spring.application.name` in this volume-reading path.

### Step 2: mount the file into the container

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-service
  template:
    metadata:
      labels:
        app: checkout-service
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: example.invalid/checkout-service:training
          volumeMounts:
            - name: application-config
              mountPath: /etc/checkout
              readOnly: true
      volumes:
        - name: application-config
          configMap:
            name: checkout-file-config
            items:
              - key: application.yaml
                path: application.yaml
```

The image in the example is a documentation placeholder and should be replaced with your application image during practice.

This Pod template is designed for an application that does not call the Kubernetes API. Therefore, it does not mount a ServiceAccount token automatically. If discovery or another API integration is still needed, adjust identity and permission settings accordingly.

Key details of the volume:

- The ConfigMap and Pod are in the same `shop` namespace.
- `configMap.name` selects the Kubernetes object to mount.
- `items[].key` selects the data key.
- `items[].path` sets the relative path inside the volume.
- `mountPath` sets the directory where the volume appears inside the container.
- `readOnly: true` expresses that the application only reads configuration data.

After mounting, the application sees:

```text
/etc/checkout/application.yaml
```

The manifest does not use `subPath`; this distinction matters when the source is updated.

### Step 3: import the file with Spring Boot

In the application's startup configuration, such as `application.yml` packaged inside the image:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "file:/etc/checkout/application.yaml"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
```

The import path must match the path inside the container, not a path on the developer workstation.

The flags under `spring.cloud.kubernetes` cover the case where the application still has those libraries on the classpath while this sample does not need those features. If using only Spring Boot to read files without Spring Cloud Kubernetes, there is no need to add a Kubernetes starter just to perform this import.

In this option, do not also keep `spring.config.import: "kubernetes:"` to load that same ConfigMap again via the API. Without another reason, two loading paths only bloat configuration and create hard-to-explain override potential.

Do not place the import instruction solely inside the file that has not yet been located. Spring needs to learn about `/etc/checkout/application.yaml` from a source already available before reading that file.

## 4. Option B: each key becomes a property file

If configuration is managed as key-value pairs, `configtree:` can be used.

### ConfigMap with individual properties

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-key-config
  namespace: shop
data:
  checkout.payment-base-url: "http://payment-service"
  checkout.request-timeout: "2s"
  checkout.config-version: "v1"
```

Replace the corresponding mount and volume source sections in the Pod with:

```yaml
volumeMounts:
  - name: application-config
    mountPath: /etc/checkout-kv
    readOnly: true
```

```yaml
volumes:
  - name: application-config
    configMap:
      name: checkout-key-config
```

These are replacement configuration fragments at their respective positions in the Deployment, not two standalone manifests. In this example, the ConfigMap keys are mounted as files in the directory:

```text
/etc/checkout-kv/
    checkout.payment-base-url
    checkout.request-timeout
    checkout.config-version
```

Import the directory:

```yaml
spring:
  config:
    import: "configtree:/etc/checkout-kv/"
```

Keep the options disabling unused API features as in the previous option. Do not keep Option A's file import if you have switched completely to Option B.

With `configtree:`, the filename becomes the property name, and the file content becomes the value. A file `checkout.request-timeout` containing `2s` supplies the property `checkout.request-timeout=2s`.

### Errors from choosing the wrong import style

| Actual data | Wrong import style | Likely outcome |
| --- | --- | --- |
| Single `application.yaml` file containing many properties | Import directory with `configtree:` | Nested properties inside YAML are not parsed as expected |
| Multiple files, each holding one value | Import a single-value file as a YAML document | Expected property structure is missing |
| File located at `/etc/checkout/application.yaml` | Import `/config/application.yaml` | File not found at declared path |

Start from how Kubernetes creates the files, then choose the matching Spring Boot reader.

## 5. Binding still works like other Spring configuration sources

After reading the files, the data enters the Spring Environment. Application beans do not need to know whether values came from a volume or an API source.

Example configuration object with Java 17, Spring Boot 3, and Bean Validation:

```java
package com.example.checkout;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
        @NotNull URI paymentBaseUrl,
        @NotNull Duration requestTimeout,
        @NotBlank String configVersion) {
}
```

Register it via `@ConfigurationPropertiesScan` on the application class or an equivalent property registration mechanism. The project needs an appropriate validation library to enforce the declared constraints.

The constraints above catch missing values, yet do not guarantee all business conditions. For example:

- A timeout of `0s` may be type-valid yet unsuitable for your client.
- A syntactically valid URI does not prove the target Service exists.
- An address pointing to the wrong environment can bind successfully.

Therefore, type checking, business constraints, and resource usability are separate steps.

Config Data loading occurs before ordinary application beans are constructed. Do not call the Kubernetes API in a constructor to "fill in" properties already imported from a volume.

### Values from files may not be final values

An environment variable such as `CHECKOUT_REQUESTTIMEOUT`, following Spring Boot's rules for mapping property names to environment variables, can supply `checkout.request-timeout`. Configuration sources with higher precedence can override values from files.

When a file says `2s` but the bean receives a different value, check effective configuration layers before concluding the volume mount failed.

In practice exercises, avoid setting the same property in multiple sources if the goal is solely to verify file reading.

## 6. Access permissions: reduce API permissions while still protecting files and Pods

Reading volumes does not require the application to have a Role to read ConfigMaps via the API for that purpose. However, other permission boundaries still apply:

| Subject or resource | What to govern |
| --- | --- |
| Person or pipeline creating the ConfigMap | Has permission to change application configuration |
| Principal allowed to create/edit Pods | Can alter mount sources or workloads being run |
| Containers in the Pod | Mount data only into containers that actually need it |
| Principal with access to the container | Can read files according to OS permissions and available tools |
| Java process | Needs read permission on the configuration path |
| Other API features of the application | Still require their own identity and RBAC |

`readOnly: true` prevents the application from using the mount as a writable area for ordinary data. It does not prevent Kubernetes from updating volume contents from the platform side.

Do not use the mounted configuration directory to write logs, cache, or temporary files. Writing a file inside the container is also not a mechanism for updating the ConfigMap object back in Kubernetes.

### When DiscoveryClient is still needed

If an application reads configuration via volumes yet uses DiscoveryClient to call the Kubernetes API:

1. Keep the file-reading mechanism for ConfigMaps.
2. Enable only the discovery feature needed.
3. Provide API identity for the client appropriate to the environment.
4. Grant RBAC only for the resources and operations discovery actually needs.
5. Do not grant extra Secret or ConfigMap API read permissions simply because the application has a Kubernetes client.

In this case, do not copy `automountServiceAccountToken: false` verbatim from the non-API sample if the client relies on the mounted token to authenticate. Review the entire authentication setup rather than only a single file-reading feature.

### Sensitive data still belongs in Secrets

ConfigMaps are unsuitable for storing passwords, tokens, or private keys. Switching to volumes does not turn a ConfigMap into a secret store.

If both ConfigMaps and Secrets are needed, you can mount them in separate directories and import them via appropriate file mechanisms. In doing so, manage file permissions, Pod access, logging, and secret rotation lifecycles; do not look solely at application RBAC.

## 7. An updated file does not mean beans change automatically

Standard ConfigMap volumes can be updated by Kubernetes when the source object changes. Delivery is not necessarily instantaneous; it depends on Kubernetes synchronization and caching mechanisms.

There are at least four states to observe:

```text
ConfigMap has new value
    -> file in volume has new value
    -> Spring has re-read the source
    -> bean uses new value
```

Do not skip the intermediate steps.

| Event | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| ConfigMap updated successfully | Kubernetes object changed | Every Pod's files have changed |
| File inside container changed | That container's volume received new data | Environment has been reloaded |
| Environment updated by a separate mechanism | Corresponding lookups can see new values | All fields and already-created objects changed |
| Client recreated or successfully reconfigured | That component can use the new configuration | All Pods and other components completed the switch |

Spring Boot processes `spring.config.import` during the Config Data loading phase. An external file changing does not automatically trigger re-reading all configuration and recreating every bean.

For example, an HTTP client that received a `2s` timeout at initialization can continue using `2s` even after the file reads `5s`. Similarly, an immutable properties object already constructed does not mutate its internal fields on its own.

If the application opens and holds its own file-reading stream, you must also consider file-handle behavior when Kubernetes replaces volume data. Do not assume an old handle always reflects the path's new content. With Config Data, the safe mental model is to treat the startup load as producing the configuration for that instance, unless an explicit update mechanism has been designed.

## 8. Why avoid subPath if you need file updates?

`subPath` mounts are commonly used to place a single file into an existing directory:

```yaml
volumeMounts:
  - name: application-config
    mountPath: /etc/checkout/application.yaml
    subPath: application.yaml
    readOnly: true
```

This is a different mounting style from mounting an entire directory as in the main example. For a ConfigMap mounted using `subPath`, the container does not receive automatic source updates the way standard ConfigMap volumes do.

There are two independent reasons new configuration is not yet used:

1. `subPath` prevents the mounted file from receiving automatic updates.
2. Even when the file receives updates, Spring still needs a mechanism to re-read and apply the values.

Switching from `subPath` to a directory mount only solves the first layer. It does not automatically create a refresh mechanism for Spring.

### Directory mounts also have caveats

Mounting a volume onto an existing directory inside the image hides files underneath that location from the container's view at the mount point. Therefore, pick a dedicated directory like `/etc/checkout`, and do not mount indiscriminately over directories holding JARs or other application assets.

If you want to select only a few keys, use `items` to control which files enter the volume rather than relying solely on directory names.

Do not directly modify the symlinks and internal structure Kubernetes uses to present the volume. The application should read mounted paths through the file interface, while source changes happen through ConfigMap management workflows.

## 9. Choosing a mechanism to apply changes

### Choice 1: controlled rollout

This is the straightforward choice when the application does not require hot updates:

1. Prepare the new configuration.
2. Validate syntax and required properties.
3. Update the ConfigMap or create a ConfigMap with a new versioned name.
4. Trigger a rollout through the deployment pipeline.
5. Confirm new instances read the right version.
6. Route full traffic only once readiness meets requirements.
7. Retain proper rollback capability before cleaning up the old source.

Updating ConfigMap content alone does not alter the Deployment's Pod template and does not automatically trigger a rollout.

For clearer version boundaries, you can create `checkout-file-config-v2` and update `volumes[].configMap.name` in the Pod template. Newly created instances will reference the new source.

Another approach is having the deployment tool update an annotation in the Pod template based on configuration content. Annotations do not compute checksums automatically; the deployment tool must actually update them.

If using immutable ConfigMaps, changing content requires a new resource per Kubernetes rules. Versioned names and immutability should be designed alongside rollback procedures.

### Choice 2: intentionally designed hot updates

If changing a timeout or parameter while the application is running is mandatory, you must have an answer for every step:

- Who detects changes to files or source objects?
- Who reloads the data into the application?
- Which properties are rebound or recreated?
- Which clients support changing without a restart?
- How are invalid values handled and rolled back?
- How are in-flight requests protected?

Configuration Watcher can participate in reacting to changes if deployed and configured appropriately. It is not an automatic consequence of mounting a volume, and it does not guarantee every bean or connection pool supports refresh.

Do not enable multiple watching mechanisms simultaneously just because they all mention "reload." Know which mechanism detects changes, which applies them, and which permissions are used. When requirements only call for reading configuration at startup, there is no need to add a Watcher to replace an already accepted rollout.

## 10. Mandatory sources vs. optional sources

In Option A, the ConfigMap, the `application.yaml` key, and the imported file are all treated as mandatory.

There are multiple failure layers:

| Scenario | Stage where it can be detected |
| --- | --- |
| Referenced mandatory ConfigMap does not exist | Kubernetes prepares the volume; container may not start yet |
| ConfigMap exists, but key listed in `items` is missing | Volume preparation when the key is not marked optional |
| Volume mounted at a different path than import | Spring Boot cannot find the resource to load |
| Inner YAML has syntax errors | Spring Boot parses Config Data |
| Required property is missing | Application binding or validation |
| Value is type-valid yet unusable | Creating or using dependent components |

Missing files can be allowed with:

```yaml
spring:
  config:
    import: "optional:file:/etc/checkout/application.yaml"
```

However, `optional:` here only affects resource lookup by the import mechanism. It does not automatically make the Kubernetes volume optional, nor does it turn mandatory properties into optional ones.

Conversely, marking a volume source optional on the Kubernetes side does not make Spring tolerate a missing file if the import still requires that file.

Choose optionality only when the application has well-designed defaults or degraded-mode behavior. Do not mask missing production configuration by silently falling back to an endpoint from another environment.

## 11. Monitoring startup, readiness, and configuration version

A Running container does not prove the configuration is valid. The application may still be initializing, missing a lazy component, or not yet having tried connecting to a mandatory dependency.

You can use `checkout.config-version` as a non-secret marker:

```text
Pod A: config-version=v1
Pod B: config-version=v2
```

This marker helps identify which version instances in a rollout are using. Distinguish the value read directly from the file from the value currently used by beans; name log entries clearly enough not to confuse the two layers.

Readiness should reflect the conditions required for the application to serve traffic under system policy. If a missing mandatory configuration prevents core functionality from working, do not rely solely on whether the Java process is alive.

A startup probe can allow time for startup. Liveness should not fail simply on every transient external service error if restarting does not resolve the root cause.

When two Pods share a ConfigMap currently being updated, they may receive the new file or apply values at different times. Do not treat updating a configuration object as a synchronous transaction across an entire distributed application.

## 12. Practice exercise for the volume-reading path

Perform this in a learning environment with non-secret data. Choose Option A first so there is only one file to observe.

| Test | How to observe | Conclusion to reach |
| --- | --- | --- |
| Start with `config-version=v1` | Inspect bound properties and startup status | File is read into the application |
| Point import path to a nonexistent file | Inspect startup error | Container path must match import |
| Write timeout in invalid format | Inspect type conversion error | Successful mount does not guarantee successful binding |
| Omit mandatory ConfigMap before creating Pod | Inspect volume events and container status | Kubernetes can block before Java even runs |
| Change source to `v2` while Pod is running | Observe file after sync and bean value | New file does not prove the bean updated |
| Roll out after preparing `v2` | Inspect effective config on new instance | New startup loads the new configuration |
| Try mounting with `subPath` then update source | Compare with directory mount | Do not expect automatic updates on `subPath` files |

Then switch to Option B:

1. Create a ConfigMap with individual property keys.
2. Mount it at `/etc/checkout-kv`.
3. Change import to `configtree:/etc/checkout-kv/`.
4. Keep the `CheckoutProperties` object unchanged.
5. Confirm that property-consuming code does not need to know how data was stored.

If you keep `automountServiceAccountToken: false` in a sample with no other API features, reading and binding from the volume still does not require granting the application a Role to read ConfigMaps. That is a trait of the file-reading path; do not generalize it to an application still using API-based discovery.

## 13. Quick triage for common errors

| Symptom | Causes to consider | Resolution |
| --- | --- | --- |
| Pod has not started container | Missing mandatory source or key, volume preparation error | Check references and Pod events |
| Spring reports missing configuration file | Import differs from mount path or filename | Cross-check `mountPath`, `items.path`, and import path |
| File has data, yet properties do not appear | Wrong choice of `file:`/`configtree:` or wrong structure | Choose the reader matching the data form |
| Bean receives a different value from the file | Overriding configuration source present | Check effective values and owning source |
| File does not change after ConfigMap changes | Using `subPath`, immutable source, or sync pending | Check mount style and update mechanism |
| File changed, yet app still uses old values | No reload path or bean holds old state | Roll out or deploy a supported update mechanism |
| Logs still show Kubernetes API errors | Remaining API import or another feature calling API | Identify calling component, disable unused parts, or grant needed permissions |
| Cannot read file due to OS permissions | Process identity and file/directory permissions mismatch | Inspect actual permissions inside the container |

Choose volumes when a file interface meets your deployment requirements. Configure the right mount path, use the right reader, validate mandatory properties, and explicitly decide how changes are applied. With this separation, Spring Cloud Kubernetes only handles the Kubernetes features the application genuinely uses.
