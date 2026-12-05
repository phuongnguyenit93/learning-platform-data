# Choosing ConfigMap, Secret, or Both

In the **Config Data Loading** chapter of **SPRING_CLOUD_KUBERNETES**, choosing a configuration source is a decision about data, access permissions, and startup behavior. An application may retrieve operational parameters from a ConfigMap, credentials from a Secret, or combine both sources to build a complete Spring Environment.

This lesson helps you pick a source per property, choose how data enters Spring, and define conditions under which the application is allowed to run. These choices also affect DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher: enabling an extra feature can introduce additional Kubernetes API access needs, yet that does not mean every application needs permission to read Secrets via the API.

## 1. Separate Three Decisions Before Writing Configuration

There are three distinct questions to answer:

| Decision | Question to resolve | Example |
| --- | --- | --- |
| Data classification | Does this value need to be kept secret? | Timeout is an operational parameter; database password is a secret |
| Kubernetes object selection | Which ConfigMap or Secret owns the value? | `checkout-public` or `checkout-private` |
| Loading mechanism selection | Does Spring receive the value via the Kubernetes API, mounted files, or environment variables? | Spring Cloud Kubernetes Config Data or Spring Boot `configtree:` |

ConfigMaps and Secrets are two Kubernetes storage object types. They do not automatically appear in Spring Environment merely by sharing a namespace with the Pod. The application needs an explicitly configured loading mechanism.

For instance, creating a Secret without importing it via the API, mounting it as files, or declaring environment variables still leaves the application without the password. Conversely, an application can read a Secret from files mounted by Kubernetes without needing to call the Kubernetes API itself to fetch the Secret.

## 2. When to Choose a ConfigMap?

A ConfigMap suits non-secret configuration that can vary across environments or deployments:

- Public internal service addresses, if internal policy permits exposing that information.
- Timeouts, retry counts, and connection limits.
- Feature flags containing no credentials.
- Currency, display formats, and environment-specific defaults.
- Behavior configuration for DiscoveryClient or LoadBalancer when the application actually uses those features.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-public
  namespace: shop
data:
  checkout.payment-base-url: "http://payment-service"
  checkout.request-timeout: "2s"
  checkout.currency: "VND"
  spring.datasource.url: "jdbc:postgresql://orders-db:5432/orders"
```

The database address in the example contains no username or password. If a URL contains a password, a token in the query string, or infrastructure details your organization considers sensitive, reclassify that value.

### What a ConfigMap Does Not Solve

A ConfigMap is not a secret store. Putting a password in a key named `password`, naming the object `private-config`, or hiding the value inside an `application.yml` file does not change this fundamental nature.

A ConfigMap is also not a database for continuously changing business data. Shopping carts, payment states, and transaction history need business-appropriate storage and should not become application Config Data.

## 3. When to Choose a Secret?

A Secret suits values where access by people and workloads must be restricted:

- Database passwords.
- External service API tokens.
- Private keys, certificates bundled with private keys, and authentication credentials.
- A connection string containing credentials.

Illustrative example using `stringData`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-private
  namespace: shop
type: Opaque
stringData:
  spring.datasource.username: "REPLACE_WITH_RUNTIME_USERNAME"
  spring.datasource.password: "REPLACE_WITH_RUNTIME_PASSWORD"
```

The values above are placeholders for documentation only. Never commit real credentials into learning repositories or shared manifests. In real deployments, use your environment's secret provisioning workflow to create or sync Secrets.

### Secret Does Not Mean End-to-End Encryption

A Secret's `data` field represents values in base64; base64 is an encoding format, not protection against anyone authorized to read it. `stringData` lets you pass plain strings when creating or updating the object, without making the value more secure.

Protecting Secrets also depends on:

- RBAC and which identities are permitted to retrieve the object.
- Cluster encryption-at-rest configuration.
- Access permissions to Pods, containers, volumes, and diagnostic tools.
- How the application writes logs, exposes config info, and generates dumps.
- Provisioning, revocation, and credential rotation processes.

A Secret loaded into an application remains sensitive data. Do not log the entire Environment or Secret contents to verify loading.

## 4. Source Selection Matrix

| Situation | Recommended source | Rationale and conditions |
| --- | --- | --- |
| Only timeouts, non-secret URLs, feature flags | ConfigMap | No need to read Secrets arises |
| Only tokens; other parameters live in the application | Secret | No need to create a ConfigMap just to complete a pair |
| Both operational parameters and credentials | ConfigMap + Secret | Separates lifecycles, admin permissions, and sensitivity |
| A connection string containing both host and password | Secret, or split into separate properties | Prevents part of a secret from leaking into a ConfigMap |
| Application needs only a few fixed defaults | Configuration packaged in the application | No requirement to add Kubernetes sources |
| External secrets management platform already exists | Follow the platform's integration mechanism | Avoid duplicating secrets across places unnecessarily |

Do not decide based solely on key names. `client-id` might be a public identifier in one system, yet treated as sensitive in another. Evaluate the meaning of the value and actual policy.

Also do not decide based on key count: a single password still needs protection, whereas dozens of non-secret parameters can still live in a ConfigMap.

## 5. When Combining Both, Split by Property Ownership

For the `checkout-service` order payment service, you can split responsibilities as follows:

| Property | Owning source | Required at startup? |
| --- | --- | --- |
| `checkout.payment-base-url` | ConfigMap `checkout-public` | Yes if payment functionality is always enabled |
| `checkout.request-timeout` | ConfigMap `checkout-public` | Yes, or has an approved default |
| `checkout.currency` | ConfigMap `checkout-public` | Depends on business rules |
| `spring.datasource.url` | ConfigMap `checkout-public` | Yes for apps that always use the database |
| `spring.datasource.username` | Secret `checkout-private` | Yes |
| `spring.datasource.password` | Secret `checkout-private` | Yes |

The most maintainable rule is **one primary owning source per property**. Do not put the same `spring.datasource.password` in ConfigMap, Secret, and environment variables and expect one source to "win on its own."

A property may have an application default overridden per environment, but that override must be intentional. For required secrets, never use a fallback password just to make the application start up successfully.

### Split by Environment

Namespaces limit the lookup and access scope of objects. For example, namespaces `shop-dev` and `shop-prod` can both have a ConfigMap named `checkout-public`, containing different values.

Never configure a production application to read a development namespace to "temporarily borrow" a password or URL. When identifying a source, consider the triplet:

```text
object kind + namespace + object name
```

In this lesson's example, those are `ConfigMap/shop/checkout-public` and `Secret/shop/checkout-private`.

## 6. Choose the Loading Method: Kubernetes API, Files, or Environment Variables?

Choosing ConfigMap or Secret does not by itself decide whether the application needs a Kubernetes client.

| Mechanism | Who fetches data from Kubernetes? | How Spring receives values | Application process permissions |
| --- | --- | --- | --- |
| Spring Cloud Kubernetes via API | Kubernetes client inside the application | Config Data and corresponding PropertySources | Needs RBAC for the APIs actually called |
| Volume + `configtree:` | Kubernetes manages and mounts the volume | Spring Boot reads files; filenames become property names | Needs no API ConfigMap/Secret read permissions just to read these files |
| `env` or `envFrom` | Kubernetes injects values into the container environment | Spring Boot reads environment variables | Needs no API ConfigMap/Secret read permissions just for using env vars |

If the application still uses DiscoveryClient or another feature that calls the Kubernetes API, it may still need a ServiceAccount token and RBAC for that feature. Permission to discover Services does not equate to permission to read Secrets.

### Option A: Spring Cloud Kubernetes Loading via API

This fits when the application intentionally uses Spring Cloud Kubernetes Config Data and you want to declare API sources explicitly.

Example configuration following Spring Cloud Kubernetes' Config Data model:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: shop
        sources:
          - name: checkout-public
      secrets:
        enabled: true
        enable-api: true
        namespace: shop
        sources:
          - name: checkout-private
```

The template above expresses the intent to read exactly one ConfigMap and one Secret. It assumes the project chose compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes starter versions supporting `kubernetes:` in Config Data. Cross-check properties against your active version; do not mix bootstrap configuration from one library generation with Config Data from another.

Points to distinguish:

- `spring.config.import` triggers the corresponding import mechanism; declaring only ConfigMap names does not substitute for this step.
- `config.enabled` controls ConfigMap configuration support.
- `secrets.enabled` and `secrets.enable-api` serve different roles: enabling Secrets support does not automatically permit reading Secrets via the API.
- RBAC must still allow the operations the client executes. An application configuration flag does not grant Kubernetes permissions.
- Do not use an overly broad Secret list when the application needs only one specific source.

If choosing **ConfigMap only**, remove the unused Secret source declaration and disable API-based Secrets according to your version's configuration. If choosing **Secret only**, disable unnecessary ConfigMap sources and declare the Secret source to read. Do not leave stray configuration that causes the application to inadvertently look up extra sources by default name.

With this model, changing import config, source names, or namespace alters how the application builds Environment. Generally, place source-location settings in startup configuration or deployment manifests; do not put the info needed to find a single Secret inside that Secret itself.

### Option B: Mount Both Sources and Use `configtree:`

If the application only needs to receive data as files, you can mount the ConfigMap and Secret and use Spring Boot's Config Data. You do not need to enable Spring Cloud Kubernetes' Secret API reading for this purpose.

With the two objects above, the relevant Deployment section can be written as:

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
      containers:
        - name: app
          image: example.invalid/checkout-service:training
          volumeMounts:
            - name: public-config
              mountPath: /etc/app-config
              readOnly: true
            - name: private-config
              mountPath: /etc/app-secret
              readOnly: true
      volumes:
        - name: public-config
          configMap:
            name: checkout-public
        - name: private-config
          secret:
            secretName: checkout-private
```

The image address is a placeholder for the lesson; replace it with your application's image before deploying. Both source objects must reside in the same `shop` namespace as the Pod to be referenced as volumes this way.

Configuration inside the application:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import:
      - "configtree:/etc/app-config/"
      - "configtree:/etc/app-secret/"
```

With a ConfigMap key `checkout.request-timeout`, Kubernetes creates a file of the same name under `/etc/app-config/`. `configtree:` maps the filename to the property name and file contents to the value. Similarly, `/etc/app-secret/spring.datasource.password` provides `spring.datasource.password`.

This pattern uses **one key per property**, rather than putting an entire YAML document into a file and expecting `configtree:` to parse it like `application.yml`. If choosing to store a complete YAML file, use Spring Boot's YAML file import mechanism and manage structure accordingly.

In this file-mount option, do not simultaneously keep `spring.config.import: "kubernetes:"` to re-read those exact same sources unless there is a clear need. Double loading adds extra access paths and makes explaining a value's origin harder.

### Option C: Inject Selected Values via Environment Variables

For a few properties, you can map explicitly:

```yaml
env:
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-private
        key: spring.datasource.password
```

Spring Boot maps `SPRING_DATASOURCE_PASSWORD` to `spring.datasource.password` according to configuration binding rules.

This approach requires no Kubernetes API import to retrieve that individual value. However, environment variables of a running container do not update automatically when the Secret changes. A new container must be created—usually via rollout—to update values with this mechanism.

For keys containing dots or dashes, explicit `env` mapping avoids relying on environment-variable naming constraints in your Kubernetes runtime. Do not assume every ConfigMap or Secret key works as-is via `envFrom`.

## 7. Least Privilege Depends on How Data Is Retrieved

For API imports, list the actual operations performed by the Kubernetes client before writing a Role:

| Need | Permission scope to consider |
| --- | --- |
| Fetch a named ConfigMap | Read ConfigMaps in the required namespace |
| Fetch a named Secret | Read the exact Secret needed |
| Find sources by label | May require list operations depending on client implementation |
| Watch changes via API | May require `watch`, plus any read permissions the watch mechanism uses |
| Discover Services or Endpoints | Permissions for discovery resources, separate from Secret permissions |

Do not assume that because a source name is fixed, the library definitely calls only `get`. A client or watch mode may perform `list` before selecting an object. Permissions must match the actual call flow of your version and enabled features.

If the client fetches only individual objects by name, you can design a narrow Role with `resourceNames` and the `get` verb. If the client needs `list` or `watch`, evaluate name-scoping limits and operational requirements; do not assume `resourceNames` automatically filters every list call.

In particular, `list` permission on Secrets can return the contents of multiple Secrets within the allowed scope. Do not treat it as a "names-only listing" permission.

With volumes, the application process reads mounted files and therefore does not need an API Secret-reading Role just to use those files. Even so, permissions to create or edit Pods, container access, and volume security settings remain critical parts of the access boundary.

## 8. Combining Two Sources Does Not Create an Atomic Transaction

ConfigMaps and Secrets are two independent objects. They may be updated, distributed, or read at different times.

For example, a new configuration release changes `spring.datasource.url` to another server, while the Secret still contains credentials valid only on the old server. Both sources exist and load successfully, yet the combined configuration set is unusable.

To reduce risk:

1. Identify properties that must change together.
2. Prepare new credentials before switching the application.
3. For changes requiring tight consistency, create version-named sources, such as `checkout-public-v2` and `checkout-private-v2`.
4. Update the Pod template to reference the prepared pair and roll out.
5. Retain rollback capability to the old pair via your deployment process; revoke old secrets once no workload depends on them.

A version suffix in the name only identifies the configuration set; it does not by itself guarantee immutable contents. Control object edits or use Kubernetes immutability features where appropriate.

Do not let Configuration Watcher automatically refresh paired changes if the application lacks a way to handle intermediate states. Certain changes—especially connection details and already-initialized connection pools—fit controlled rollouts better than hot updates.

## 9. Handle Key Collisions and Precedence

There are two distinct precedence layers:

- Ordering among sources produced by the Spring Cloud Kubernetes loader.
- Ordering between Config Data and other Spring Boot configuration sources such as environment variables or command-line arguments.

Do not apply a blanket rule like "Secrets always beat ConfigMaps." The outcome depends on the loading mechanism, import order, how sources are constructed, and other configuration layers.

With the `configtree:` example, if two config trees define the same property, import order affects the final value. In addition, an environment variable for the same property can override Config Data per Spring Boot rules.

Practical handling:

1. Avoid key collisions between `checkout-public` and `checkout-private`.
2. Specify the owning source for each property in deployment documentation.
3. Check whether manifests also set environment variables for the same properties.
4. When an intentional override is needed, verify effective values via a non-secret indicator.
5. If using tools to inspect configuration sources, restrict access and mask sensitive values; do not expose diagnostic endpoints publicly.

For example, changing `checkout.request-timeout` from `2s` to `3s` is a safer check than printing a password to confirm whether a Secret overrides another source.

## 10. Decide When a Missing Source Must Halt the Application

Not every source is mandatory. A ConfigMap controlling an optional feature may be absent if the application has valid defaults. Conversely, a Secret holding a required database password should not be treated as optional.

Verify three layers:

| Inspection layer | Condition to detect | Example |
| --- | --- | --- |
| Source access | Required source cannot be found or read | Wrong namespace, Secret not created, denied by RBAC |
| Binding and validation | Missing key, blank, wrong type, or out of valid range | Missing password, negative timeout, invalid URL |
| Resource usage | Value is well-formed but unusable | Wrong password, expired account, unreachable target |

A source's existence does not guarantee it contains all keys. Successful binding also does not guarantee valid credentials.

With the volume mount in the example, neither the ConfigMap nor the Secret is marked optional. The `configtree:` imports also omit the `optional:` prefix. This is an intentional choice for required sources; required properties must still be validated after reading.

With API imports, configure behavior for missing sources or failed access using options supported by your Spring Cloud Kubernetes version. Do not assume that having `kubernetes:` ensures every missing ConfigMap or Secret halts the application.

Use optional mode only when the application has a clearly designed operating state. For instance, if a secondary email provider's token is missing, the application can disable sending via that specific provider. Never use fake tokens, empty passwords, or silently fall back to another environment's secrets.

## 11. Updating a Source Does Not Mean the Application Uses the New Value

| Data delivery method | What can happen after the source changes | What to confirm in the application |
| --- | --- | --- |
| API Config Data | Environment was built at startup; updating the object does not guarantee a reload | Is a refresh or rollout mechanism configured? |
| ConfigMap/Secret volume | Normal mounted files may be updated by Kubernetes after a delay | Does Spring re-read the files and reconfigure beans? |
| Volume mount using `subPath` | Does not receive automatic source updates the way standard volumes do | Is there a rollout to replace containers? |
| Environment variables | Running containers keep the old values | Have containers been recreated? |

Spring Boot reads `configtree:` during Config Data loading; changing file contents does not automatically make all beans re-read properties.

Configuration Watcher can participate in reacting to changes when properly installed and configured. However, it does not guarantee every bean, connection pool, or third-party component can hot-update. Understand which mechanism actually runs and which properties target components support updating.

When rotating database passwords, check both when the pool opens new connections and how existing connections continue operating. Observing that a Secret file changed is not enough to conclude the application switched to the new credentials.

## 12. Monitor Pod Health According to Its Actual Meaning

A container in `Running` state indicates only that the process exists. It does not prove ConfigMap and Secret formed a usable configuration set.

- **Startup**: grants time for application initialization, including loading configuration and required startup steps.
- **Readiness**: reflects ability to serve traffic per application policy. If a mandatory feature cannot operate due to bad configuration, keep that Pod out of service.
- **Liveness**: reflects a process condition requiring restart. Do not wire every transient external service failure into liveness and trigger restart loops.

A missing Secret at mount time can prevent the container from starting at all. An existing Secret with a wrong password can fail application startup, or fail only when opening connections, depending on how the application initializes resources. Distinguish these two situations when diagnosing.

## 13. Exercise: Choose an Intentional Design

Suppose `checkout-service` has four requirements:

1. Read payment service URL and timeout from the deployment environment.
2. Read database credentials.
3. No requirement to read the Kubernetes API directly just for configuration.
4. Rollouts are acceptable when rotating credentials.

A fitting design is:

- A ConfigMap holding the URLs, timeout, and passwordless database URL.
- A Secret holding username and password per environment policy.
- Mount both sources into separate directories and import via `configtree:`.
- Validate required properties at startup and observe readiness.
- Roll out when rotating credentials; do not enable the Secret API or Configuration Watcher solely for this exercise.

### Tests to Run in a Learning Environment

| Test change | Outcome to observe |
| --- | --- |
| Change timeout to a valid value and roll out | Application uses the new timeout |
| Remove the required Secret before creating the Pod | Container cannot start with the missing volume source |
| Keep the Secret but remove the password key | Validation or dependent initialization step detects missing data |
| Supply a well-formed wrong password | Binding checks may pass, yet real connection fails |
| Add an environment variable overriding timeout | Identify effective value and reason for override |
| Edit the Secret while the Pod keeps running | Do not conclude success until verifying the application actually uses the new value |

Never include Secret values in lab exercise outputs. Record key presence, startup state, connection outcomes, and configuration sources using masked information.

If the requirement changes to "the application must fetch sources directly via the Kubernetes API," switch to the API import option and add corresponding RBAC. If adding only DiscoveryClient, evaluate discovery permissions separately; do not automatically move all Secret reading to the API.

## 14. Common Selection Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Putting an entire config file in ConfigMap despite tokens | Secrets stored in an inappropriate object | Move tokens to a Secret or move secret-bearing parts to an appropriate source |
| Choosing Secret for all parameters | Access permissions and change lifecycles needlessly coupled | Classify each property before choosing its source |
| Creating objects without configuring a loading mechanism | Spring lacks expected values | Declare API import, file mount, or env var mapping |
| Enabling Secret API while forgetting RBAC | Application cannot read the source | Grant the right permissions to the right identity and operations |
| Granting read access to all Secrets as a quick fix | Access scope exceeds need | Check source name, namespace, and client operations before adjusting permissions |
| Using the same key in multiple sources | Hard to predict and explain final values | Assign owning sources and intentional overrides |
| Marking all sources optional | Errors deferred until request handling | Block startup or readiness when mandatory conditions are missing |
| Assuming a changed Secret file refreshed the app | Beans or connection pools keep using stale data | Check reload mechanism or roll out |
| Enabling Watcher despite always rolling out | Extra components and permissions to manage | Enable features only with concrete operational needs |

## 15. Rule of Thumb for Your Problem

Start from your property list and mark which values are secrets. Pick ConfigMap for non-secrets, Secret for secrets, and then decide whether the application receives them via API, files, or environment variables.

Next, lock down the owning source of each key, missing-source handling, and how changes are rolled out. Enable only the Spring Cloud Kubernetes features needed to satisfy those decisions. Once the configuration set loads, still verify whether the application uses it successfully and is ready to serve traffic.