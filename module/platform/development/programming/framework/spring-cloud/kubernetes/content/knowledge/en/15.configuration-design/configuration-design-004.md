# Distinguishing Business Configuration from Access Secrets

## Goals and Context

In the **Configuration Design** chapter of the **SPRING_CLOUD_KUBERNETES** module, separating data by purpose and sensitivity helps teams choose the right storage location, edit permissions, and delivery path into a Spring application. A service may use DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, or Configuration Watcher, without needing to enable all of those features just to manage configuration.

After this lesson, you will be able to:

- Classify business parameters, operational parameters, and authentication credentials based on the impact of exposure or tampering.
- Design ConfigMaps and Secrets with scopes small enough for each application and each environment.
- Deliver configuration into Spring without packaging credentials inside source code or container images.
- Distinguish configuration updates, application refreshes, and credential rotation.
- Select RBAC permissions, observability signals, and release processes suited to both kinds of changes.

The running example is `order-service`. The service needs a free-shipping threshold, an item-count limit, a database address, and a token for calling a payment partner. All of these are application inputs, yet they do not share the same owner or lifecycle.

## 1. Two Questions That Must Be Answered Separately

**Business configuration** adjusts the policy the application enforces: how many items an order may include, which orders qualify for free shipping, or which feature applies to a customer segment. Changing this category alters product behavior, typically without modifying algorithms.

**Access secrets** are data used to prove identity or exercise a privilege: database passwords, API tokens, OAuth client secrets, certificate private keys, or signing keys. Anyone holding that value can perform actions within the granted scope.

Do not turn these two concepts into two mutually exclusive labels. Ask separately:

1. **What does this value serve?** Business logic, operations, or authentication?
2. **How must this value be protected?** Can it be public, internal-only, or strictly secret?

An upcoming pricing rule is business configuration, yet it may still need to be kept confidential. An operational URL is normally not an authentication credential, but a URL containing a password or a signed access token must be protected as a secret. Field names, string lengths, and change frequency do not determine sensitivity.

| Value | Purpose | Classification and Suggested Handling |
| --- | --- | --- |
| `order.checkout.max-items = 50` | Order limit | Business configuration; can live in a ConfigMap if content confidentiality is not needed |
| `order.checkout.free-shipping-threshold = 500000` | Free-shipping policy | Business configuration; requires approval for revenue impact |
| `partner.base-url = https://payments.example.com` | Connection address | Operational configuration; evaluate how internal the address is |
| `spring.datasource.url = jdbc:postgresql://orders-db:5432/orders` | Data connection | Operational configuration if no credentials are embedded |
| `spring.datasource.password` | Database login | Access secret; use a Secret or secret management system |
| `partner.api-token` | Partner API calls | Access secret; requires permission scoping and a revocation process |
| TLS private key or JWT signing key | Identity proof or data signing | Cryptographic secret; restrict storage locations and readers |
| Pre-signed, time-limited download URL | Grants resource access | Access secret while valid, even though it is just a URL |
| Unpublished internal price list | Business adjustment | Confidential business content; do not put in a ConfigMap merely because it is not a password |
| Individual customer profiles or transactions | Generated business data | Store in an appropriate datastore; do not turn ConfigMap or Secret into a database |

For data that is not an access credential yet still requires confidentiality, a Secret may suit small amounts of configuration supplied to a Pod; larger needs may require a configuration store or datastore with access controls. Choosing a resource type does not replace the classification step.

## 2. Confidentiality and Integrity Have Different Consequences

Leaking a password creates an unauthorized access risk. Changing the free-shipping threshold from `500000` to `0` can cause financial loss without leaking any password. Therefore, "non-secret" does not mean anyone is allowed to edit it.

In this example design, there are three responsibilities:

| Responsibility | Business Configuration | Access Secrets |
| --- | --- | --- |
| Decide the value | Product policy owner | Issuing system owner or identity management team |
| Approve changes | Owner accountable for behavior and business impact | Owner accountable for permission scope, lifetime, and revocation |
| Deploy and verify | Authorized pipeline or operator | Team or controller authorized to inject secrets into the environment |

The development team needs to know property names, data types, and handling when values are missing. They do not by default need to know production secret values. Someone inspecting promotional configuration also does not by default need permission to edit database Secrets.

A configuration contract should explicitly specify: key name, unit, required vs. defaulted, owner, source, validation constraints, and how changes take effect. For secrets, also document the issuer, permission scope, expiration, and who performs revocation. Do not record actual secret values in this contract.

## 3. Which Parts of the Problem Do ConfigMap and Secret Solve?

ConfigMaps are meant for data that does not need confidentiality; the resource provides no content encryption/confidentiality mechanism. Therefore, put in a ConfigMap only information that anyone permitted to read that ConfigMap is genuinely allowed to know. See the definition at [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Secret is a dedicated resource type for sensitive data. The `data` field uses Base64, while `stringData` lets you input unencoded strings. Neither makes a manifest safe for public exposure. Base64 is a data encoding, not security encryption; under Kubernetes defaults, Secrets are not automatically encrypted at rest in etcd. You must verify encryption-at-rest configuration in your actual cluster. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Separating the two objects enables distinct permissions and workflows, while still requiring control over every place data can appear:

- Source code, images, Docker build arguments, and CI configuration.
- Manifests prior to apply, pipeline artifacts, and backups.
- Kubernetes API, container filesystem, or container environment.
- Logs, traces, error messages, heap dumps, and admin UIs.

Do not commit production Secrets as `data` or `stringData`. Even a private repository has readers, clones, and history. If an active secret has been exposed, the top priority is revocation or rotation; merely deleting lines in a new commit does not invalidate a value that was already copied.

## 4. Minimal Design for `order-service`

Choose the following starter design:

- Checkout policy and non-secret connection info live in `order-policy-v1`.
- Database account and partner token live in `order-credentials-v1`.
- The Pod mounts the two sources into two separate directories.
- Spring Boot reads the YAML file and secret file tree via Config Data at startup.
- Changes are applied by releasing new configuration versions and rolling deployments.

```mermaid
flowchart LR
    P[Approved policy] --> C[ConfigMap order-policy-v1]
    I[Credential issuer] --> S[Secret order-credentials-v1]
    C --> F[Mounted application.yaml file]
    S --> T[Mounted property files]
    F --> B[Spring Boot Config Data]
    T --> B
    B --> A[order-service]
```

This is a configuration integration example assuming the Spring application already includes order functionality, drivers, and connection components. The Java snippets use `jakarta.validation`, matching modern Spring Boot applications with the validation starter. The `training-order` namespace already exists; the image in the manifest is an illustrative address and must be replaced with your built image. This lesson does not assume a specific Spring Cloud release train: when adding Spring Cloud Kubernetes starters, select versions compatible with the Spring Boot version in use.

### 4.1. ConfigMap Containing Policy and Non-Secret Connection Info

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-policy-v1
  namespace: training-order
immutable: true
data:
  application.yaml: |
    order:
      checkout:
        policy-version: "checkout-2026-11-a"
        max-items: 50
        free-shipping-threshold: 500000
    partner:
      base-url: https://payments.example.com
    spring:
      datasource:
        url: jdbc:postgresql://orders-db:5432/orders
```

In the example, `free-shipping-threshold` uses VND and item count means total product units in an order. Document those conventions explicitly in the configuration contract so nobody interprets it as number of line items.

`policy-version` is a team-managed business identifier; it is not Kubernetes's `resourceVersion`. Use it to verify which policy version is actively served. `immutable: true` prevents in-place edits to this ConfigMap's data; when changing values, create a new object rather than expecting in-place updates.

Do not add `spring.datasource.password` or `partner.api-token` to the file above. Also do not embed `user:password@host` or token-bearing parameters in URLs.

### 4.2. Secret with an Explicit Key Contract

The service needs a Secret with three keys:

| Key in Secret | Filename After Mount | Spring Property |
| --- | --- | --- |
| `db-username` | `spring.datasource.username` | `spring.datasource.username` |
| `db-password` | `spring.datasource.password` | `spring.datasource.password` |
| `partner-api-token` | `partner.api-token` | `partner.api-token` |

In a practice lab, an authorized user can create the Secret from files prepared in a private directory outside the repository. The following command only names paths and does not embed secret values in arguments:

```powershell
kubectl -n training-order create secret generic order-credentials-v1 --from-file=db-username=./private/db-username.txt --from-file=db-password=./private/db-password.txt --from-file=partner-api-token=./private/partner-api-token.txt
```

Here `./private` is the practitioner's secure working directory, not a suggestion to add a secrets folder to the project. The files must contain the exact supplied values without unintended trailing newlines or extra characters. The database account and token must also already be active in the target systems; creating a Kubernetes Secret does not provision accounts in PostgreSQL or at the partner.

In production, prefer an organization-controlled secret delivery path, such as a permission-scoped pipeline or a secret management system integrated with the cluster. Clarify whether a sync solution materializes a Kubernetes Secret copy or injects secrets directly via volume, because the two approaches differ in storage scope and permissions.

### 4.3. Spring Reads Both Sources Without Secret Defaults

Place the following startup configuration in the application's `application.yaml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import:
      - "file:/etc/order/config/application.yaml"
      - "configtree:/etc/order/secrets/"

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

With `configtree:`, each file supplies one property: the `partner.api-token` file supplies the value for the property of the same name. There is no `optional:` in the sample because the sources are mandatory. Still, a directory's existence does not prove every value is valid; required keys and blank values still must be validated. The import mechanism, precedence, and validation are described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

This example only needs Spring Boot Config Data to read volumes. There is no need to enable API-based ConfigMap/Secret PropertySources, DiscoveryClient, or Spring Cloud LoadBalancer solely for that requirement. If the application already includes a Spring Cloud Kubernetes starter, check which features are enabled to avoid loading the same key group from unexpected extra sources.

### 4.4. Deployment Mounts Only the Needed Keys

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-runtime
  namespace: training-order
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: training-order
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: order-service
    spec:
      serviceAccountName: order-runtime
      automountServiceAccountToken: false
      containers:
        - name: order-service
          image: registry.example.com/training/order-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: policy
              mountPath: /etc/order/config
              readOnly: true
            - name: credentials
              mountPath: /etc/order/secrets
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
      volumes:
        - name: policy
          configMap:
            name: order-policy-v1
            items:
              - key: application.yaml
                path: application.yaml
        - name: credentials
          secret:
            secretName: order-credentials-v1
            items:
              - key: db-username
                path: spring.datasource.username
              - key: db-password
                path: spring.datasource.password
              - key: partner-api-token
                path: partner.api-token
```

The sample assumes the container does not need to call the Kubernetes API; kubelet provisions volumes per the Pod specification. Therefore, there is no need to grant API Secret read permissions to `order-runtime` just to read mounted files. Setting `automountServiceAccountToken: false` aligns with this assumption; if you add DiscoveryClient calling the API with the Pod identity, redesign token mounting and RBAC for that capability.

`items` explicitly lists the keys supplied to the container. For mandatory keys in the sample, a missing Secret or missing key causes volume preparation to fail; that is a deployment error, not a reason for the application to fall back to a default password. When applying additional UID/GID and file-permission rules to the container, verify that the Java process can still read the provisioned files.

The probes here serve the application lifecycle. Default readiness does not confirm that database login or the partner token is still valid. If you want dependency checks, design bounded checks that do not impose heavy load or leak information. Do not use external service outages as a reason to mass-restart Pods via liveness probes.

## 5. Constraining Values at the Application Boundary

Separating storage locations alone does not prevent wrong types or wrong units. Use `@ConfigurationProperties` to group policy settings and validate them at startup.

```java
import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "order.checkout")
public record CheckoutProperties(
        @NotBlank String policyVersion,
        @Min(1) @Max(500) int maxItems,
        @NotNull @DecimalMin("0.00") BigDecimal freeShippingThreshold) {
}
```

Register the property group in the application—for example, by adding `@ConfigurationPropertiesScan` to the `@SpringBootApplication` class and placing the record within the scanned package scope. You need the `spring-boot-starter-validation` dependency to run the constraints in the example.

Similarly, property groups holding authentication credentials must validate that values are neither missing nor blank. When reporting errors, state only the key name or error category—never include the value. Avoid defaults like `${partner.api-token:demo}` in production configuration, as the application could start up with a wrong value that looks valid.

Java records auto-generate `toString()`, so the example includes only non-secret policy fields. For types holding passwords or tokens, avoid printing the whole object; if using Lombok or a type with auto-generated `toString()`, exclude secret fields from its output. Never log the entire Spring `Environment` just to "check whether it loaded properly."

### One Key Needs One Authoritative Source

In the example, `spring.datasource.password` should come solely from the secret file tree. If an environment variable `SPRING_DATASOURCE_PASSWORD` is also present, the environment variable can override the Config Data value according to Spring Boot's precedence order. As a result, updating the Secret leaves the application still using another value.

Therefore, the configuration contract should name the authoritative source for each key and forbid unnecessary duplicates across ConfigMaps, environment variables, JVM arguments, or command-line arguments. Do not rely on assuming "Secrets always outrank ConfigMaps": Kubernetes resource kind does not automatically dictate Spring's `PropertySource` order.

## 6. RBAC Permissions Must Follow How the Application Receives Data

There are two delivery paths to distinguish:

| Delivery Path | Component Calling Kubernetes API | Application Permissions |
| --- | --- | --- |
| Mounted into Pod, Spring reads files | Kubernetes components preparing volumes | No API read permission needed solely for reading these files |
| Application uses ConfigMap/Secret PropertySource via API | Client inside the application | Needs permissions matching the client's actual operations |
| Configuration Watcher watches objects | Watcher's ServiceAccount | Design dedicated permissions for Watcher; do not copy them wholesale to the application |

Spring Cloud Kubernetes provides a Secrets PropertySource mechanism; reading Secrets via the API is not enabled by default in the reference documentation. If choosing the API path, check the client, source names, namespace, and required permissions for the chosen version. Do not enable the API path just because a Secret exists in the namespace. See [Spring Cloud Kubernetes Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

An easily overlooked point is that `list` and `watch` on Secrets can expose contents, not just names. Permission to create Pods or modify workloads can also create an access path to a Secret by mounting it into a container. Therefore, anyone permitted to deploy workloads must be evaluated alongside anyone permitted to read Secrets directly. Guidance on encryption at rest, least privilege, and delivery paths is at [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

When API access is required, prefer scoping by namespace and only the needed resource set. `resourceNames` can restrict names for compatible operations, though it is not automatically compatible with every client using `list/watch`; an application's label selector also does not act as an RBAC boundary. Never grant `cluster-admin`, `edit`, or read access to all Secrets just to quickly silence a `Forbidden` error.

## 7. Configuration Updates and Secret Rotation Are Two Different Workflows

### 7.1. Updating Business Policy

Suppose you raise the free-shipping threshold from `500000` to `600000` VND:

1. The business owner approves the impact and rollout timing.
2. Create `order-policy-v2` with a new `policy-version` and validated values.
3. Update the Pod template to reference `order-policy-v2`; keep the Secret unchanged if credentials have not changed.
4. Monitor the rollout and verify boundary behavior: below threshold, at threshold, above threshold.
5. Verify the policy version across Pods before concluding the release.

During a rolling deployment, old and new Pods may serve requests concurrently under different policies. If a purchase flow must preserve the terms quoted to a customer, attach the policy version to the quote or order and retain the corresponding processing rules. Updating a ConfigMap does not create an atomic transaction across all Pods or all requests.

Policy rollback may mean pointing the Deployment back to the previous ConfigMap. Even then, rollback decisions must account for already-created orders, committed prices, and business effects that have occurred.

### 7.2. Rotating Authentication Credentials

Suppose you need to replace the token for calling the partner:

1. Issue new credentials at the partner with appropriate permissions and expiration.
2. If the partner supports multiple active credentials concurrently, keep both old and new values valid during a transition window.
3. Provision a new Secret, such as `order-credentials-v2`, keeping other keys aligned with the contract.
4. Update the reference in the Pod template so new Pods start and initialize clients with the new value.
5. Verify authentication using a side-effect-free call or an agreed verification check; watch for `401`, `403`, and database login errors.
6. Once all instances and background jobs have switched over, revoke the old value at the issuer and dispose of old copies per retention policy.

If the target system accepts only one password at a time, do not promise zero-downtime rotation merely by swapping the Secret. You may need a second account, a maintenance window, or a transition mechanism supported by that system.

A connection pool or HTTP client can retain values read at initialization. A new file, a new Spring property, and a client actually using the new value are three distinct states that must be verified separately. Do not declare success simply because the Kubernetes API accepted the update.

After the old credential is revoked, rolling the Deployment back to the old Secret can cause an outage. You need a rollback plan using credentials that remain valid, rather than treating secret rollback the same as rolling back a business threshold.

## 8. When Is Configuration Watcher Actually Needed?

The sample design uses versioned object names and rolling deployments. The ConfigMap is also set to immutable, so there are no in-place content edits to watch. This is sufficient if applying configuration via a release rollout is acceptable.

Another variant keeps stable names, uses mutable objects, and implements a refresh mechanism. When choosing that variant, distinguish:

| Delivery Method | When the Resource Changes | What the Application Still Must Do |
| --- | --- | --- |
| Environment variables from ConfigMap or Secret | Values in a running process do not update automatically | Create a new Pod or process to pick up values |
| Standard volume | Contents may update after propagation latency | Re-read, reload, or restart according to design |
| Volume mount using `subPath` | Does not receive automatic ConfigMap/Secret updates | Redeploy or change mount style |
| Client reading via Kubernetes API | Can receive watch events | Handle events and apply values to consuming components |

Volume update behavior and the `subPath` exception are described in [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Configuration Watcher can broadcast refresh notifications over HTTP or Spring Cloud Bus. With HTTP, you must control access to the refresh endpoint; with volumes, you must account for file update propagation delay. A refresh event does not guarantee that every bean, client, pool, and in-flight request transitions safely. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Choose this mechanism only after identifying which property group can change at runtime, how beans receive new values, the watch scope, and verification conditions. Do not expose `/actuator/refresh` to the Internet for testing convenience, and do not enable watching all Secrets cluster-wide merely to update a single checkout policy.

DiscoveryClient and Spring Cloud LoadBalancer serve service discovery and target instance selection. They do not encrypt ConfigMaps, replace RBAC, or rotate tokens automatically. Select features based on actual application requirements rather than enabling everything matching the module name.

## 9. Observing and Checking Without Printing Secrets

A useful startup log line might record:

```text
service=order-service policyVersion=checkout-2026-11-a credentialsConfigured=true
```

This line only confirms configuration was present according to the application's checks; it does not prove the credentials are accepted by target systems. You may log a team-defined secret release version identifier, but never log tokens, passwords, signed URLs, or configuration dumps. Do not use a hash of a secret as a metric label or default check: it creates correlation trails and can assist guessing low-entropy values.

The commands below support lab verification in an authorized environment:

```powershell
kubectl -n training-order get configmap order-policy-v1
kubectl -n training-order get secret order-credentials-v1
kubectl -n training-order get pods -l app=order-service
kubectl -n training-order rollout status deployment/order-service
kubectl auth can-i get secret/order-credentials-v1 -n training-order --as=system:serviceaccount:training-order:order-runtime
kubectl auth can-i list secrets -n training-order --as=system:serviceaccount:training-order:order-runtime
```

Default table output of `get secret` serves only to check presence and metadata; do not add `-o yaml` or `-o json` to dump contents into diagnostic output. The `--as` flag requires impersonation permissions for the caller; an error due to missing impersonation permission is not a valid check of the application's permissions.

With the mount-based design and no API read grants in the example, both `can-i` checks should answer `no`, unless another RoleBinding grants permissions. Even then, a `no` result does not prove data is safe from anyone with `exec`, workload-editing, or node-administration privileges.

### Error Symptoms and Investigation Paths

| Symptom | Hypothesis to Check First | Appropriate Evidence Gathering |
| --- | --- | --- |
| Pod fails to prepare volume | Wrong Secret name, wrong namespace, or missing key in `items` | Inspect Pod status and events within permitted access |
| Application reports missing property | Wrong import, wrong filename, or configuration not bound | Check key contract and mount config; do not print secret file contents |
| Secret changed but auth errors persist | Client holds old value, Pod not replaced, or issuer permissions incorrect | Check release version and run controlled authentication verification |
| Config edited but behavior unchanged | Environment variable override, Pod still on old version, or bean not refreshed | Inspect non-secret property origins and policy version on each instance |
| Readiness green but partner returns `401` | Probe does not verify partner authentication | Test functionality separately; do not infer from process health |

## 10. Short Practice Exercise

Run this in a practice namespace using accounts and tokens dedicated to that environment. Do not include active values in submissions, screenshots, or logs.

1. Build a classification table for eight `order-service` inputs, stating both purpose and impact if leaked or altered. Include at least one business value needing confidentiality and one URL capable of carrying access privileges.
2. Provision a Secret matching the three-key contract; apply the sample ConfigMap and Deployment after replacing the image. Verify the Pods start and the application reports the right policy version.
3. Create a new policy version with a `600000` VND threshold, update the reference, and observe the transition window when Pods run two versions. Test orders totaling `599999`, `600000`, and `600001` VND per the agreed rules.
4. Prepare new credentials at the target system, provision a new Secret version, deploy it, and verify functionality before revoking the old value. Record the conditions allowing revocation without recording the values.
5. Propose how to handle a partner that does not allow two tokens to coexist. State the possible downtime window and how to recover to a state that still authenticates.

The exercise succeeds when a reader can determine where each key comes from, who may edit it, which version is running, what evidence proves the new value is in use, and how to recover from a faulty release. There is no need to add Watcher solely for the exercise if rolling deployment already satisfies the requirements.

## 11. Principles to Remember

- Classify by both purpose and sensitivity; business content can still be confidential information.
- ConfigMaps hold only data determined not to require confidentiality; changes still require correctness controls.
- Secrets establish a separate management boundary, but Base64 does not provide security encryption.
- Each key needs one authoritative source; do not maintain duplicate token copies across multiple PropertySources.
- API read permissions, volume mount access, and workload deployment permissions are separate access paths that must be reviewed individually.
- Updating a resource, updating mounted files, and applying values inside a client are distinct steps.
- Secret rotation finishes only after verifying the new value is in use and revoking the old value at the issuer.
- Add Spring Cloud Kubernetes features only when they solve a clearly defined requirement and have a verification method.
