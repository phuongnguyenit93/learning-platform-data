# Creating ConfigMap and Secret Fixtures for Testing

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, test data needs to be easy to recreate, easy to distinguish across versions, and clear enough to show which values the application is using. This lesson builds a set of ConfigMap and Secret fixtures for a Spring application, verifies the data in Kubernetes, and injects them into a Pod.

This dataset can be reused when testing configuration updates, Configuration Watcher, or resource authorization. `DiscoveryClient` and Spring Cloud LoadBalancer are not prerequisites for loading configuration; enable each Spring Cloud Kubernetes feature only as needed by the test.

## 1. Expected Outcomes

After this lesson, you will be able to:

- Choose appropriate data for ConfigMaps and Secrets, and name resources and keys consistently.
- Create fixtures using a UTF-8 manifest or generate manifests with `kubectl`.
- Distinguish `Secret.stringData` from `Secret.data` and catch trailing-newline mistakes.
- Mount data into a Spring Boot application using `configtree:` without granting the application API permissions.
- Demonstrate the difference between updating a resource, updating mounted files, and updating values held by a bean.
- Induce missing-resource, missing-key, and invalid-type errors, then restore the baseline fixture set.

A fixture is a known, reproducible input dataset for each run. In this lesson, **all tokens are dummy strings** that cannot connect to any real service.

## 2. Designing the Dataset Before Creating Resources

Use a dedicated namespace for this lesson:

| Component | Lab value | Purpose |
| --- | --- | --- |
| Namespace | `sck-data-lab` | Isolate test data |
| ConfigMap | `catalog-settings` | Store non-sensitive configuration |
| Secret | `catalog-credentials` | Store dummy token and version marker |
| Deployment | `catalog-config-probe` | Read and report configuration state |
| Shared label | `app.kubernetes.io/part-of: sck-data-lab` | Query lab resources together |

Application data contract:

| Spring property | Source | Initial value | Meaning |
| --- | --- | --- | --- |
| `demo.message` | ConfigMap | `Hello from ConfigMap — Tiếng Việt` | Test Unicode string handling |
| `demo.limit` | ConfigMap | `"10"` | Test string-to-integer conversion |
| `demo.enabled` | ConfigMap | `"true"` | Test boolean conversion |
| `demo.config.revision` | ConfigMap | `config-v1` | Configuration version marker |
| `demo.partner.url` | ConfigMap | `http://partner-mock:8080` | Dummy URL; the sample app does not call it |
| `demo.partner.token` | Secret | `local-only-token-v1` | Dummy data simulating credentials |
| `demo.secret.revision` | Secret | `secret-v1` | Version marker, not a secret |

`demo.secret.revision` lets you observe data loading without returning the token over HTTP. This marker only proves the marker was loaded; it does not replace authentication testing against a partner.

ConfigMaps and Secrets are namespaced resources. When referenced via volumes or `valueFrom` in a Pod, the resource must reside in the same namespace as the Pod. Both resource types can share the same name, though this lesson uses distinct names for clarity.

## 3. Understanding ConfigMap and Secret Structure

### ConfigMap

`data` maps keys to UTF-8 strings. Therefore, numbers and booleans at the Kubernetes data layer must be quoted:

~~~yaml
data:
  demo.limit: "10"
  demo.enabled: "true"
~~~

Spring converts the strings to the target types when reading properties. Writing `demo.limit: 10` unquoted in `data` produces a YAML number rather than a string and can be rejected by Kubernetes.

Keys may contain letters, digits, `-`, `_`, and `.`. The dots in `demo.partner.url` are part of the key name; ConfigMap does not treat them as nested Java objects. ConfigMaps have a 1 MiB size limit and are meant for small configuration payloads. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### Secret

For `Opaque` Secrets, there are two ways to supply data:

| Field | Content in manifest | When to use |
| --- | --- | --- |
| `stringData` | Plain strings | Writing readable dummy fixtures |
| `data` | Base64-encoded strings | Data already base64-encoded by a tool |

The API converts `stringData` into `data`; reading the resource back and no longer seeing `stringData` is normal behavior. If a key appears in both fields, `stringData` takes precedence. The lab uses one field per manifest to avoid ambiguity.

`stringData` is not suited to all server-side apply workflows; the lab's `apply` commands use standard client-side mode. See [Managing Secrets using Configuration Files](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-config-file/).

Base64 is a data encoding, not security encryption. Secret protection also depends on authorization, storage encryption, and how the application handles values. Accordingly, this fixture set contains only dummy tokens, even when manifests are stored alongside practice docs.

## 4. Creating the Fixture Set with a Manifest

You need a running test cluster and reachable `kubectl`. The examples use PowerShell.

Select the context matching your environment; `kind-sck-dev` below is an example:

~~~powershell
$kubeContext = "kind-sck-dev"
$namespace = "sck-data-lab"

kubectl config get-contexts
kubectl --context $kubeContext cluster-info
kubectl --context $kubeContext get nodes
~~~

Save the following as UTF-8 in `fixtures.yaml` inside your practice directory:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-data-lab
  labels:
    app.kubernetes.io/part-of: sck-data-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: sck-data-lab
  labels:
    app.kubernetes.io/part-of: sck-data-lab
data:
  demo.message: "Hello from ConfigMap — Tiếng Việt"
  demo.limit: "10"
  demo.enabled: "true"
  demo.config.revision: "config-v1"
  demo.partner.url: "http://partner-mock:8080"
---
apiVersion: v1
kind: Secret
metadata:
  name: catalog-credentials
  namespace: sck-data-lab
  labels:
    app.kubernetes.io/part-of: sck-data-lab
type: Opaque
stringData:
  demo.partner.token: "local-only-token-v1"
  demo.secret.revision: "secret-v1"
~~~

Validate syntax and apply:

~~~powershell
kubectl --context $kubeContext apply --dry-run=client -f .\fixtures.yaml
if ($LASTEXITCODE -ne 0) { throw "Invalid fixture manifest." }

kubectl --context $kubeContext apply -f .\fixtures.yaml
if ($LASTEXITCODE -ne 0) { throw "Failed to create fixtures." }
~~~

A dry run validates structure but does not prove the workload can read the data. Applying multiple documents is also not an atomic transaction: inspect both the ConfigMap and the Secret afterward.

Keep `fixtures.yaml` as your baseline source. After any destructive test, reapply this manifest to reset the lab to the expected state.

## 5. Reading Data Back and Verifying Exact Bytes

First, list the resources:

~~~powershell
kubectl --context $kubeContext -n $namespace get configmap,secret -l app.kubernetes.io/part-of=sck-data-lab
~~~

Read the ConfigMap and inspect each key value:

~~~powershell
$configText = kubectl --context $kubeContext -n $namespace get configmap catalog-settings -o json
if ($LASTEXITCODE -ne 0) { throw "Failed to read ConfigMap." }

$config = ($configText -join [Environment]::NewLine) | ConvertFrom-Json

[pscustomobject]@{
    Name = $config.metadata.name
    Namespace = $config.metadata.namespace
    Message = $config.data.'demo.message'
    Limit = $config.data.'demo.limit'
    Enabled = $config.data.'demo.enabled'
    Revision = $config.data.'demo.config.revision'
}
~~~

The quotes in `$config.data.'demo.message'` are crucial: they access a key containing dots rather than a chain of nested objects.

For the Secret, store the response in a variable and display only the key names and comparison result:

~~~powershell
$secretText = kubectl --context $kubeContext -n $namespace get secret catalog-credentials -o json
if ($LASTEXITCODE -ne 0) { throw "Failed to read Secret." }

$secret = ($secretText -join [Environment]::NewLine) | ConvertFrom-Json
$encodedToken = $secret.data.'demo.partner.token'
$decodedToken = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encodedToken))

[pscustomobject]@{
    Name = $secret.metadata.name
    Namespace = $secret.metadata.namespace
    Type = $secret.type
    Keys = ($secret.data.PSObject.Properties.Name -join ", ")
    TokenMatchesFixture = ($decodedToken -ceq "local-only-token-v1")
}

Remove-Variable decodedToken, encodedToken, secret, secretText
~~~

Expected result: `TokenMatchesFixture = True`. This decoding snippet is intended for dummy lab tokens. With real data, avoid printing full Secrets, logging tokens, or putting decoded values into reports.

A common mistake is a trailing newline in the token. For example, `"local-only-token-v1"` and the same string plus `LF` are two different values. When creating a Secret from a file, exact file bytes are used; with YAML block scalars, `|` and `|-` handle trailing newlines differently. See [Managing Secrets using kubectl](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kubectl/).

## 6. Preparing a Spring Application to Observe Data

Use a Maven Spring Boot project with Spring Web, Maven Wrapper, and `spring-boot-maven-plugin`. Keep the version set aligned with the module you are studying. The sample app does not need Spring Cloud Kubernetes Config to read files mounted by Kubernetes.

Example main class, placed in an appropriate package:

~~~java
package com.example.configlab;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class ConfigProbeApplication {

    private final String message;
    private final int limit;
    private final boolean enabled;
    private final String configRevision;
    private final String secretRevision;
    private final String partnerUrl;
    private final boolean tokenConfigured;

    public ConfigProbeApplication(Environment environment) {
        this.message = environment.getRequiredProperty("demo.message");
        this.limit = environment.getRequiredProperty("demo.limit", Integer.class);
        this.enabled = environment.getRequiredProperty("demo.enabled", Boolean.class);
        this.configRevision =
                environment.getRequiredProperty("demo.config.revision");
        this.secretRevision =
                environment.getRequiredProperty("demo.secret.revision");
        this.partnerUrl = environment.getRequiredProperty("demo.partner.url");

        String token = environment.getRequiredProperty("demo.partner.token");
        if (token.isBlank()) {
            throw new IllegalStateException("Missing test token");
        }
        if (limit < 1) {
            throw new IllegalStateException("demo.limit must be greater than 0");
        }
        this.tokenConfigured = true;
    }

    public static void main(String[] args) {
        SpringApplication.run(ConfigProbeApplication.class, args);
    }

    @GetMapping("/lab/config")
    public Map<String, Object> config() {
        return Map.of(
                "message", message,
                "limit", limit,
                "enabled", enabled,
                "configRevision", configRevision,
                "secretRevision", secretRevision,
                "partnerUrl", partnerUrl,
                "tokenConfigured", tokenConfigured,
                "pod", System.getenv().getOrDefault("POD_NAME", "local-process"));
    }
}
~~~

If the project already has a main class, keep it and place the endpoint in a component-scanned controller. The example uses the constructor to snapshot values when the bean is initialized; this is intentional to support the update test below.

The endpoint returns only non-sensitive values, markers, and whether a token is configured. It does not return the token, call `partner-mock`, or prove the token is accepted by an external service.

Do not define fallback `demo.*` values in configuration packaged inside this lab app. Thanks to `getRequiredProperty` and type validation, missing or malformed fixtures are caught clearly at startup.

Build the sample image:

~~~powershell
$image = "docker.io/library/catalog-config-probe:dev-001"

.\mvnw.cmd clean spring-boot:build-image "-Dspring-boot.build-image.imageName=$image" "-Dspring-boot.build-image.publish=false"
if ($LASTEXITCODE -ne 0) { throw "Image build failed." }
~~~

For kind with cluster name `sck-dev`:

~~~powershell
kind load docker-image $image --name sck-dev
~~~

Or for minikube, use your exact profile:

~~~powershell
minikube -p sck-dev image load $image --daemon
~~~

Run the branch matching your chosen cluster, confirm the load succeeds, and verify the image exists on nodes eligible to schedule the Pod. Building OCI images with the Maven Plugin is documented at [Spring Boot Packaging OCI Images](https://docs.spring.io/spring-boot/maven-plugin/build-image.html).

## 7. Mounting Data and Importing with configtree

With flat keys like `demo.message`, Kubernetes can materialize a file named `demo.message` in a volume. Spring Boot `configtree:` maps the filename to the property key and the file contents to its value.

Data flow in this lab:

~~~mermaid
flowchart LR
    CM["ConfigMap catalog-settings"] --> CV["/etc/lab/config/demo.*"]
    SC["Secret catalog-credentials"] --> SV["/etc/lab/secret/demo.*"]
    CV --> IMP["Spring Boot configtree import"]
    SV --> IMP
    IMP --> ENV["Spring Environment"]
    ENV --> BEAN["Values captured at bean creation"]
    BEAN --> HTTP["GET /lab/config: markers and status"]
~~~

The application does not need to base64-decode Secrets when reading them via a volume: the mounted file already contains usable plaintext bytes. Base64 appears in the API's `Secret.data` representation.

Save the following manifest as `workload.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-config-probe
  namespace: sck-data-lab
  labels:
    app.kubernetes.io/part-of: sck-data-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-config-probe
  template:
    metadata:
      labels:
        app: catalog-config-probe
        app.kubernetes.io/part-of: sck-data-lab
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: docker.io/library/catalog-config-probe:dev-001
          imagePullPolicy: Never
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              value: catalog-config-probe
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/etc/lab/config/,configtree:/etc/lab/secret/"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          volumeMounts:
            - name: settings
              mountPath: /etc/lab/config
              readOnly: true
            - name: credentials
              mountPath: /etc/lab/secret
              readOnly: true
          readinessProbe:
            httpGet:
              path: /lab/config
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
      volumes:
        - name: settings
          configMap:
            name: catalog-settings
            items:
              - key: demo.message
                path: demo.message
              - key: demo.limit
                path: demo.limit
              - key: demo.enabled
                path: demo.enabled
              - key: demo.config.revision
                path: demo.config.revision
              - key: demo.partner.url
                path: demo.partner.url
        - name: credentials
          secret:
            secretName: catalog-credentials
            items:
              - key: demo.partner.token
                path: demo.partner.token
              - key: demo.secret.revision
                path: demo.secret.revision
~~~

Points to keep intact while testing:

- Both `configtree:` paths end with `/`, pointing to the mounted directories.
- Neither `optional:` on the import nor `optional` on the volumes is enabled: the fixtures are required inputs.
- `items` explicitly lists each required key; a typo in a key name surfaces as an observable error.
- Mount the whole directory rather than `subPath` to preserve Kubernetes' volume update mechanism.
- `automountServiceAccountToken: false` suits a file-reading application. Kubelet populates the volumes from the PodSpec; the application process does not call the Kubernetes API.
- `imagePullPolicy: Never` requires the image to have been loaded onto the node beforehand.

Dotted filename conventions and configuration tree imports are explained in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree).

Deploy:

~~~powershell
kubectl --context $kubeContext apply -f .\workload.yaml
if ($LASTEXITCODE -ne 0) { throw "Failed to create workload." }

kubectl --context $kubeContext -n $namespace rollout status deployment/catalog-config-probe --timeout=300s
kubectl --context $kubeContext -n $namespace get pods -l app=catalog-config-probe -o wide
~~~

The lab assumes port 8080 and unauthenticated access to the test endpoint. If your project uses Spring Security, a context path, or a different port, adjust the endpoint and readiness probe accordingly.

## 8. Confirming the Application Received the Fixtures

Keep `port-forward` running in one terminal:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward deployment/catalog-config-probe 8080:8080
~~~

From another terminal:

~~~powershell
Invoke-RestMethod http://localhost:8080/lab/config
~~~

Expected output:

~~~json
{
  "message": "Hello from ConfigMap — Tiếng Việt",
  "limit": 10,
  "enabled": true,
  "configRevision": "config-v1",
  "secretRevision": "secret-v1",
  "partnerUrl": "http://partner-mock:8080",
  "tokenConfigured": true,
  "pod": "catalog-config-probe-..."
}
~~~

Distinguish three pieces of evidence:

1. Reading resources with `kubectl` proves the data exists in the API.
2. Proper volumes and import configuration deliver the data to the Spring `Environment`.
3. The endpoint response proves the responding instance's bean received the corresponding values.

A `configmap/... configured` message does not replace the third step. Conversely, a response from an old Pod does not guarantee it reflects the latest fixture version in the API.

## 9. Testing ConfigMap and Secret Updates

In `fixtures.yaml`, update these values:

| Key | New value |
| --- | --- |
| `demo.message` | `Test configuration version 2` |
| `demo.limit` | `"25"` |
| `demo.config.revision` | `config-v2` |
| `demo.partner.token` | `local-only-token-v2` |
| `demo.secret.revision` | `secret-v2` |

Keep the remaining keys. Reapply:

~~~powershell
kubectl --context $kubeContext apply -f .\fixtures.yaml
if ($LASTEXITCODE -ne 0) { throw "Fixture update failed." }
~~~

Re-read both resources as in Section 5. When comparing the token, change the expected string to `local-only-token-v2`. Only continue once both the ConfigMap and Secret reflect the intended versions.

Call `/lab/config` again **before restarting**. In this sample application, the bean still retains `config-v1` and `secret-v1` because the fields were assigned in the constructor. That does not mean the resource update failed.

Trigger Pod recreation:

~~~powershell
kubectl --context $kubeContext -n $namespace rollout restart deployment/catalog-config-probe
kubectl --context $kubeContext -n $namespace rollout status deployment/catalog-config-probe --timeout=300s
kubectl --context $kubeContext -n $namespace get pods -l app=catalog-config-probe -o wide
~~~

Stop and reopen `port-forward` if it is still attached to the old Pod. Call the endpoint to confirm `limit = 25`, `configRevision = config-v2`, and `secretRevision = secret-v2`.

You do not need to rebuild the image for fixture changes: application code stayed the same while configuration inputs changed.

### Three Distinct Update Points

| Layer | After applying new data |
| --- | --- |
| Resource in API | Holds new data once the update succeeds |
| File in volume | Synced by kubelet asynchronously, with some propagation delay |
| Field bound in bean | Retains old value until recreated or refreshed via a supported mechanism |

Standard ConfigMap and Secret volume mounts can receive updates. `subPath` mounts do not receive those automatic updates. Data injected into environment variables also never updates in a running process. See [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) and [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

This lab sets up neither bean refresh nor Configuration Watcher. Merely adding labels to a resource or having updated files on a volume does not automatically update fields on a controller.

ConfigMaps and Secrets are two independent resources. In systems requiring multi-value atomicity, you can version resource names and update the Pod template to point to the prepared set. This lesson's markers help detect mixed-version datasets, though they do not create an atomic transaction.

## 10. Inducing Errors and Observing the Right Layer

Before each experiment, record the baseline version in use, then change only one factor. After each experiment, restore `fixtures.yaml` and `workload.yaml` to the chosen baseline, reapply, restart, and wait for rollout.

| Scenario | How to induce in lab | Symptom to look for |
| --- | --- | --- |
| Wrong namespace | Point the workload to another namespace without creating matching fixtures | New Pod cannot find the resources to mount |
| Missing Secret | Change `secretName` in a test workload copy to a nonexistent name | Events report mount errors; no app logs yet |
| Missing key | Run `kubectl edit secret catalog-credentials` in the right context/namespace to delete `demo.partner.token` from `data`, then create a new Pod | Mount fails because `items` requires that key |
| Blank token | Set `demo.partner.token: ""` in `stringData`, apply, and restart | Application refuses to start |
| Malformed number | Set `demo.limit: "not-a-number"`, apply, and restart | Type conversion error in Spring |
| Out-of-range number | Set `demo.limit: "0"`, apply, and restart | Constructor validation rejects the value |
| Corrupted Vietnamese / Unicode text | Save the fixture using an incompatible encoding | Value read from API already differs from intended string |
| API has v2, HTTP still shows v1 | Update data without restarting | Bean snapshot still holds old data |

When deleting a key with `kubectl edit`, the full command is:

~~~powershell
kubectl --context $kubeContext -n $namespace edit secret catalog-credentials
~~~

Delete only the target key line under `data` of the dummy Secret. With `stringData` input, merely removing a key from the source manifest should not be taken as proof that the key in `data` on the server was deleted; read the resource back. To recover, reapply the baseline fixture containing all keys.

Gather evidence:

~~~powershell
kubectl --context $kubeContext -n $namespace describe pods -l app=catalog-config-probe
kubectl --context $kubeContext -n $namespace get events --sort-by=.metadata.creationTimestamp
kubectl --context $kubeContext -n $namespace logs deployment/catalog-config-probe --tail=100
~~~

If the container could not be created due to a mount error, read Events first; there may be no application logs yet. If the app started and exited, read logs for that specific Pod, and use `--previous` when you need logs from the prior container run.

An already-running workload may keep holding old data in several scenarios. To verify missing-resource or missing-key behavior at startup, observe a **new Pod** with required references. Do not draw conclusions from an old Pod still responding.

## 11. Alternative Ways to Generate Fixtures with kubectl

Manifests are the baseline source for the main lab. The commands below only **generate previews** without overwriting running resources.

### From Literal Values

~~~powershell
kubectl --context $kubeContext -n $namespace create configmap catalog-preview --from-literal=demo.limit=10 --from-literal=demo.enabled=true --dry-run=client -o yaml
~~~

`--dry-run=client` constructs the object client-side; `-o yaml` displays it in manifest form. Removing dry-run creates a real resource and may report `AlreadyExists` if the name is taken. Refer to [kubectl create configmap](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_configmap/).

### From a Complete Configuration File

If you have a UTF-8 file `application.yaml` containing:

~~~yaml
demo:
  message: "Hello from file"
  limit: 10
  enabled: true
~~~

You can generate a ConfigMap with a single `application.yaml` key:

~~~powershell
kubectl --context $kubeContext -n $namespace create configmap catalog-file-preview --from-file=application.yaml=.\application.yaml --dry-run=client -o yaml
~~~

This is a **single-file** structure, distinct from the flat property keys of the main lab. When mounted at `/etc/lab/config/application.yaml`, Spring Boot can import it using:

~~~properties
spring.config.import=file:/etc/lab/config/application.yaml
~~~

Do not use `configtree:` expecting it to parse an `application.yaml` file into all its nested properties. Configuration trees use filenames as property names; `file:` imports use the format-specific loader. Choose your representation first, then use the matching loader.

### Generating a Dummy Secret from a Literal

To avoid printing the entire Secret manifest to the terminal, capture the output in a variable and inspect only its structure:

~~~powershell
$previewText = kubectl --context $kubeContext -n $namespace create secret generic catalog-secret-preview --from-literal=demo.partner.token=local-only-token-v1 --dry-run=client -o json
if ($LASTEXITCODE -ne 0) { throw "Failed to generate sample Secret." }

$preview = ($previewText -join [Environment]::NewLine) | ConvertFrom-Json

[pscustomobject]@{
    Kind = $preview.kind
    Name = $preview.metadata.name
    Keys = ($preview.data.PSObject.Properties.Name -join ", ")
}

Remove-Variable preview, previewText
~~~

The CLI generates base64-encoded `data` from the literal. `--from-file=key=path` uses file contents instead of a literal; check for trailing newlines in the file. See [kubectl create secret generic](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/).

Literals containing `$` or special characters must be quoted per shell rules. Even without printing output, values passed on the command line may remain in shell history; the literal illustrated here is strictly a dummy token.

## 12. Choosing How the Application Receives Data

Created data can be consumed in several ways:

| Delivery method | Component responsible | Does the app need Kubernetes API permissions? | Update notes |
| --- | --- | --- | --- |
| `configMapKeyRef` / `secretKeyRef` into env | Kubernetes sets env at container creation | Not needed for this operation | Recreate container to pick up new values |
| Volume and Spring Boot `configtree:` | Kubelet mounts, Spring reads config | Not needed for this operation | Updated files do not auto-mutate bound fields |
| Spring Cloud Kubernetes `PropertySource` | Integrated client reads Kubernetes resources | Required when using the API | Configure refresh/restart per feature and version |

Example injecting both values into container env:

~~~yaml
env:
  - name: DEMO_MESSAGE
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: demo.message
  - name: DEMO_PARTNER_TOKEN
    valueFrom:
      secretKeyRef:
        name: catalog-credentials
        key: demo.partner.token
~~~

This is an addition to `containers[].env`, not a standalone workload. Under Spring Boot's property relaxation rules, these env names map to `demo.message` and `demo.partner.token`.

If you add env vars to the main workload while keeping file imports, account for precedence: environment variables can override values from Config Data. Test each approach separately or note overrides explicitly; do not leave an old env var behind and conclude the updated file was ignored.

### When Choosing Spring Cloud Kubernetes PropertySource

With the current fixtures, the application name `catalog-config-probe` differs from both resource names. If switching to API reads, specify the sources explicitly:

| Source-selection property | Lab value |
| --- | --- |
| `spring.cloud.kubernetes.config.name` | `catalog-settings` |
| `spring.cloud.kubernetes.config.namespace` | `sck-data-lab` |
| `spring.cloud.kubernetes.secrets.name` | `catalog-credentials` |
| `spring.cloud.kubernetes.secrets.namespace` | `sck-data-lab` |

In Config Data mode, importing `"kubernetes:"` requires the matching starter on the classpath. How API Secret reading is enabled and what permissions it requires depend on the exact version in use. Declaring a Secret name does not automatically grant permission to read it.

Reading Secrets via the API must be explicitly enabled and authorized; `list` permission on Secrets can expose values across Secrets in the namespace. Refer to [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

Read modes and name/label selection also affect RBAC requirements. When using the API, replace the lab's `automountServiceAccountToken: false` with appropriate authentication, create the ServiceAccount and required Role/RoleBinding, and never treat `kubectl` account success as proof that the Pod's ServiceAccount has permission. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Do not keep multiple import mechanisms enabled expecting the ordering to always be obvious. Spring Cloud Kubernetes Config Data follows Spring Boot's precedence rules; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 13. Reusing Fixtures for Subsequent Integration Lessons

This small dataset provides separate observation points:

- `configRevision` tracks the non-sensitive configuration version.
- `secretRevision` tracks the credential set marker.
- `pod` distinguishes old and new instances across rollouts.
- `tokenConfigured` confirms the token was non-blank at initialization without leaking it.
- Ready state and logs distinguish a Pod that loaded data cleanly from a failing startup process.

When testing Configuration Watcher, identify clearly which resource is watched, the notification mechanism, and how the app responds on notification. The watcher does not automatically make every bean refreshable. A controller holding a snapshot like this example needs an appropriate recreation/refresh mechanism or a restart.

When adding `DiscoveryClient` or Spring Cloud LoadBalancer, keep using markers to confirm the responding instance is running the expected dataset. One HTTP call does not prove all replicas have updated.

Fixtures contain only application data. Never put `kubeconfig` files or real ServiceAccount tokens into this Secret for lab convenience. An identity used to call the Kubernetes API and dummy partner credentials serve two separate purposes.

## 14. Self-Verification and Cleanup

A complete practice run should record:

1. Active context and namespace, both resource names, and the key list matching the contract.
2. The Unicode string read from the ConfigMap matches the original content.
3. The decoded dummy token matches exact bytes with no extra newline.
4. The endpoint returns the right data types, markers, and Pod name without returning the token.
5. Resources reached v2 while the bean snapshot stayed v1 before restart; after rollout, the new Pod returns v2.
6. At least one mount-layer error and one Spring startup error were identified with the right evidence.
7. Baseline fixtures were restored cleanly without rebuilding the image.

To maintain comparable evidence, record expected values, actual results, Pod name, and fixture version. Never include decoded Secret values in reports.

When finished, delete the workload first:

~~~powershell
kubectl --context $kubeContext delete -f .\workload.yaml --ignore-not-found
~~~

If `sck-data-lab` is used exclusively for this lab, delete the fixtures:

~~~powershell
kubectl --context $kubeContext delete -f .\fixtures.yaml --ignore-not-found
~~~

`fixtures.yaml` includes the Namespace, so this final operation deletes any remaining resources inside that namespace. On a shared namespace, delete only the lab's ConfigMaps, Secrets, and workloads rather than deleting the Namespace.

Keep manifests containing dummy data to reproduce tests. A useful fixture set provides clear inputs, verifiable evidence, and a way to return the environment to a known state.
