# Tracing Properties Overridden Across Multiple Sources

## Objectives and Deliverables of the Hands-On Lab

A value was modified in a ConfigMap, yet the application still returns the old value. The cause could be an environment variable overriding it, the application reading a different source, the Pod not having reloaded configuration, or a bean still holding the value received at initialization. Looking at the ConfigMap content alone cannot distinguish these cases.

In this hands-on exercise for the **SPRING_CLOUD_KUBERNETES** module, you will build a small application to trace **a single non-sensitive key: `demo.message`**. The outputs to observe include:

- Effective value in the Spring `Environment`.
- Winning source and sources that contain the same key but are shadowed.
- Property origin if the source supports it.
- Value in `@ConfigurationProperties` and value injected at bean creation time.
- Pod and active profiles associated with the observation.

The lab uses Spring Cloud Kubernetes to read ConfigMaps and a Secret containing a mock marker value. DiscoveryClient, LoadBalancer, and Configuration Watcher are omitted from the baseline execution path because they are unnecessary for explaining override precedence. The final section shows how to distinguish precedence issues from refresh issues when a system uses a watcher.

## 1. Model to Verify

### 1.1. Precedence Order Across Source Groups

Within the scope of a typical application in this lab, the predicted order from highest to lowest is:

~~~text
Command-line argument
        ↓
SPRING_APPLICATION_JSON
        ↓
Java system property
        ↓
Process environment variable
        ↓
Config Data, including imported Kubernetes sources
        ↓
Remaining default values
~~~

This is the subset of ordering relevant to the lab, not the exhaustive Spring Boot source list. Sources in tests, servlet containers, Devtools, or bootstrap can alter the context. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Representations used for the same key:

| Source | Representation |
| --- | --- |
| Application YAML | `demo.message: from-jar` or equivalent YAML structure |
| ConfigMap/Secret PropertySource | `demo.message` after the source is processed |
| Environment variable | `DEMO_MESSAGE=from-env` |
| Java system property | `-Ddemo.message=from-jvm`, before `-jar` |
| JSON configuration | `{"demo":{"message":"from-json"}}` |
| Spring Boot command-line | `--demo.message=from-cli`, after the JAR name |

Kubernetes does not directly determine the ordering above. Kubernetes delivers files, environment variables, or API resources to the application; Spring decides how to turn them into PropertySources and select values.

### 1.2. Ordering Within the Kubernetes Group

In the Spring Cloud Kubernetes 3.3 documentation:

- ConfigMaps in the sources list are processed in order; a later source can override a matching key from an earlier source.
- When both ConfigMap and Secret PropertySources are enabled with overlapping keys, ConfigMap has higher precedence than Secret.

See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html) and [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html).

Do not deduce that "Secret always wins because it contains sensitive data." Data sensitivity and configuration precedence are two separate properties.

In this lab, the full prediction for the marker is:

~~~text
from-cli
  > from-json
  > from-jvm
  > from-env
  > from-cm-override
  > from-cm-base
  > from-secret
  > from-jar
~~~

The `>` symbol denotes precedence within the selected configuration, not the chronological order in which resources were created. When using a different version set or loading mechanism, re-verify against runtime sources.

## 2. Preparing the Environment and Project Structure

You need JDK 21, Maven, Docker, kubectl, and a lab cluster. The examples below use kind and PowerShell; the cluster named `property-lab` has context `kind-property-lab`.

If this lab cluster does not exist yet, create it:

~~~powershell
kind create cluster --name property-lab
~~~

If the cluster already exists, use it. For cluster creation and image loading procedures, refer to [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/).

Create a project with the structure:

~~~text
property-lab/
  pom.xml
  Dockerfile
  src/main/java/example/propertylab/PropertyLabApplication.java
  src/main/java/example/propertylab/DemoProperties.java
  src/main/java/example/propertylab/PropertyProbe.java
  src/main/resources/application.yaml
  k8s-resources.yaml
  deployment.yaml
~~~

To provide a pinned demonstration set, the POM uses Spring Boot `3.5.3` and Spring Cloud BOM `2025.0.3`. This BOM manages Spring Cloud Kubernetes `3.3.3`; see [BOM at tag 2025.0.3](https://github.com/spring-cloud/spring-cloud-release/blob/v2025.0.3/spring-cloud-dependencies/pom.xml). Record the resolved versions if you run the lab with another set.

### 2.1. Declaring Dependencies

Contents of `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.3</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>property-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>2025.0.3</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The lab does not add a bootstrap starter. For the target branch, Kubernetes sources are loaded using `spring.config.import`; do not load the same sources simultaneously via bootstrap. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### 2.2. Declaring Application and Configuration Bean

`PropertyLabApplication.java`:

~~~java
package example.propertylab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(DemoProperties.class)
public class PropertyLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(PropertyLabApplication.class, args);
    }
}
~~~

`DemoProperties.java`:

~~~java
package example.propertylab;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "demo")
public class DemoProperties {

    private String message = "from-bean-default";

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }
}
~~~

The initial value `from-bean-default` belongs to the bean. It does not create a PropertySource in the Environment; it is only used if binding provides no other value.

## 3. Creating a Marker-Only Observation Endpoint

### 3.1. Inspecting Environment, Bean, and Overlapping Sources

`PropertyProbe.java`:

~~~java
package example.propertylab;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.origin.Origin;
import org.springframework.boot.origin.OriginLookup;
import org.springframework.core.env.CompositePropertySource;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PropertyProbe {

    private static final String KEY = "demo.message";

    private final ConfigurableEnvironment environment;
    private final DemoProperties properties;
    private final String injectedAtConstruction;

    public PropertyProbe(
            ConfigurableEnvironment environment,
            DemoProperties properties,
            @Value("${demo.message:from-value-default}")
            String injectedAtConstruction) {
        this.environment = environment;
        this.properties = properties;
        this.injectedAtConstruction = injectedAtConstruction;
    }

    @GetMapping("/lab/property")
    public Snapshot inspect() {
        List<Candidate> candidates = new ArrayList<>();

        for (PropertySource<?> source : environment.getPropertySources()) {
            // Composite adapter; skip so underlying sources are not double-counted.
            if (!"configurationProperties".equals(source.getName())) {
                collect(source, candidates);
            }
        }

        String pod = System.getenv("HOSTNAME");
        return new Snapshot(
                KEY,
                environment.getProperty(KEY, "<absent>"),
                properties.getMessage(),
                injectedAtConstruction,
                pod == null ? "local" : pod,
                Arrays.asList(environment.getActiveProfiles()),
                List.copyOf(candidates));
    }

    private void collect(PropertySource<?> source, List<Candidate> candidates) {
        if (source instanceof CompositePropertySource composite) {
            for (PropertySource<?> nested : composite.getPropertySources()) {
                collect(nested, candidates);
            }
            return;
        }

        Object value = source.getProperty(KEY);
        if (value != null) {
            Origin origin = OriginLookup.getOrigin(source, KEY);
            candidates.add(new Candidate(
                    candidates.size() + 1,
                    source.getName(),
                    String.valueOf(value),
                    origin == null ? "<not-provided>" : origin.toString()));
        }
    }

    public record Snapshot(
            String key,
            String environment,
            String bound,
            String injectedAtConstruction,
            String pod,
            List<String> activeProfiles,
            List<Candidate> candidates) {
    }

    public record Candidate(
            int priority,
            String source,
            String value,
            String origin) {
    }
}
~~~

The probe fixes the key to `demo.message` and does not accept arbitrary property names. Only use marker strings in the lab; never change the key to a password or token for testing.

Sources are traversed in the Environment's lookup order. `priority` in the response is the ordinal index of candidates containing the key, not an internal Spring priority code. See [MutablePropertySources](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/env/MutablePropertySources.html).

Origin is optional metadata provided by a source, such as resource name and line/column, or omitted. Do not assume a source was not loaded merely because origin is absent. See [OriginLookup](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/origin/OriginLookup.html).

This is an observer for a simple scalar key. It does not replace Spring Boot's full Binder, nor does it simulate every list/map case or multi-level placeholder resolution.

### 3.2. Source and Actuator Configuration

`src/main/resources/application.yaml`:

~~~yaml
spring:
  application:
    name: property-lab
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      client:
        namespace: property-lab
      config:
        enabled: true
        enable-api: true
        namespace: property-lab
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        sources:
          - name: lab-base
          - name: lab-override
      secrets:
        enabled: true
        enable-api: true
        namespace: property-lab
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        sources:
          - name: lab-secret
      discovery:
        enabled: false
      reload:
        enabled: false

demo:
  message: from-jar

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,env,configprops
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      probes:
        enabled: true
  health:
    kubernetes:
      enabled: false
~~~

Intentional choices:

- Namespace is set explicitly to avoid reading same-named resources elsewhere.
- Profile-specific sources are disabled during the baseline run so no profile-suffixed ConfigMaps are implicitly searched.
- No key prefixes are added; all sources genuinely compete on the same `demo.message` key.
- In-app reload is disabled; ConfigMap changes do not automatically become new values in the JVM.
- The Kubernetes health contributor is disabled so the lab only requires read permissions for config sources; application probes remain enabled.
- Management port is 9090; accessed via port-forward to the lab Pod.

Secrets via the Kubernetes API must be explicitly enabled and require appropriate RBAC permissions; this is not the default for API-based Secret reading. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

Actuator `env` and `configprops` keep `show-values: never`. Masked values do not mean a source does not exist. Marker values are read through the dedicated probe endpoint. See [Actuator sanitization](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.sanitization).

## 4. Creating Data and RBAC in the Lab Namespace

Contents of `k8s-resources.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: property-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: property-lab
  namespace: property-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: property-lab-config-reader
  namespace: property-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: property-lab-config-reader
  namespace: property-lab
subjects:
  - kind: ServiceAccount
    name: property-lab
    namespace: property-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: property-lab-config-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-base
  namespace: property-lab
data:
  application.yaml: |-
    demo:
      message: from-cm-base
    lab:
      loaded-from-base: true
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-override
  namespace: property-lab
data:
  application.yaml: |-
    demo:
      message: from-cm-override
    lab:
      loaded-from-override: true
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-secret
  namespace: property-lab
type: Opaque
stringData:
  demo.message: from-secret
~~~

The Secret above contains only a mock marker. A dedicated lab namespace is used because `list` permission on Secrets allows reading Secret data across the namespace. Do not reuse this permission set verbatim in namespaces containing real credentials.

The application only reads initial sources and has no watch mechanism in the baseline run, so the sample does not grant `watch`. Other features may require different verbs or resources; do not broaden permissions just to silence an unrelated error.

Apply:

~~~powershell
$contextName = "kind-property-lab"
$ns = "property-lab"

kubectl --context=$contextName apply -f k8s-resources.yaml
~~~

Check the ServiceAccount if the operator account has impersonate permissions:

~~~powershell
$saSubject = "system:serviceaccount:$($ns):property-lab"

kubectl --context=$contextName auth can-i get configmaps -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i list configmaps -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i get secrets -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i list secrets -n $ns --as=$saSubject
~~~

If impersonation is denied, you cannot conclude the application's ServiceAccount lacks permissions. In all cases, application startup logs are the definitive evidence that the runtime read path succeeded.

## 5. Building the Image and Deploying the Baseline Run

### 5.1. Dockerfile

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/property-lab-0.0.1-SNAPSHOT.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build and load the image into kind:

~~~powershell
mvn package -DskipTests
docker build -t property-lab:1 .
kind load docker-image property-lab:1 --name property-lab
~~~

`JAVA_TOOL_OPTIONS` is processed by the JVM at startup; container `args` are appended after ENTRYPOINT. This makes it easy to distinguish `-Ddemo.message` from `--demo.message` in later rounds.

If using another cluster, push the image to a registry or runtime accessible to the cluster and update the image field accordingly.

### 5.2. Deployment

Contents of `deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: property-lab
  namespace: property-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: property-lab
  template:
    metadata:
      labels:
        app: property-lab
    spec:
      serviceAccountName: property-lab
      containers:
        - name: app
          image: property-lab:1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env: []
          args: []
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
~~~

There is no need to create a Service or Ingress for this lab. Use port-forward to read the exact target Pod.

~~~powershell
kubectl --context=$contextName apply -f deployment.yaml
kubectl --context=$contextName rollout status deployment/property-lab -n $ns --timeout=180s
kubectl --context=$contextName get pods -n $ns -l app=property-lab
~~~

If the rollout fails, read logs and events before investigating override precedence:

~~~powershell
kubectl --context=$contextName logs deployment/property-lab -n $ns -c app --tail=150
~~~

Resolve source-loading or RBAC failures before recording that a source "lost." A source being absent due to a read failure is different from being present but shadowed by another source.

## 6. Recording the First Observation

### 6.1. Selecting the Right Pod and Opening port-forward

In the port-forward terminal, set context and namespace as above, then pick a running Pod that is not being deleted:

~~~powershell
$podJson = kubectl --context=$contextName get pods -n $ns -l app=property-lab -o json
if ($LASTEXITCODE -ne 0) {
    throw "Unable to read Pod list"
}

$podName = (($podJson | ConvertFrom-Json).items |
    Where-Object {
        $_.status.phase -eq "Running" -and
        $null -eq $_.metadata.deletionTimestamp
    } |
    Sort-Object { $_.metadata.creationTimestamp } -Descending |
    Select-Object -First 1).metadata.name

if ([string]::IsNullOrWhiteSpace($podName)) {
    throw "No suitable Pod available to inspect yet"
}

kubectl --context=$contextName port-forward "pod/$podName" -n $ns 18080:8080 19090:9090
~~~

In another terminal:

~~~powershell
$probe = Invoke-RestMethod "http://127.0.0.1:18080/lab/property"
$probe | Select-Object key, environment, bound, injectedAtConstruction, pod, activeProfiles
$probe.candidates | Format-Table priority, source, value, origin -AutoSize
~~~

Expected baseline output:

~~~text
environment              = from-cm-override
bound                    = from-cm-override
injectedAtConstruction   = from-cm-override

Candidate order for demo.message:
  from-cm-override
  from-cm-base
  from-secret
  from-jar
~~~

Specific source names and origins can vary by implementation. Do not write checks that depend on the exact full source-name string when you only need to verify the source and value.

### 6.2. Cross-Checking with Actuator

~~~powershell
$envView = Invoke-RestMethod "http://127.0.0.1:19090/actuator/env/demo.message"
$envView.property | Format-List
$envView.activeProfiles
$envView.propertySources | Select-Object name, property
~~~

The single-property endpoint returns the winning source and PropertySources in priority order; origin is shown if available. See [Actuator Environment API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/env.html).

Values may show as `******` due to sanitization. Keep masking enabled; use `/lab/property` to compare markers.

You can query `/actuator/configprops` to verify the presence of the `demo` prefix bean and the binding metadata provided by the endpoint. The bean value is already exposed via `bound` in the lab, so there is no need to enable full configuration value display.

Do not use the first source in the overall Environment alone to infer the winner. That source might not contain the key under inspection; look up candidates by the exact key.

## 7. Progressively Adding Override Layers

Each round below edits **only the env/args section of the same container in deployment.yaml**, leaving the remaining fields intact. Use the manifest as the unified control source across rounds.

After editing, run:

~~~powershell
kubectl --context=$contextName apply -f deployment.yaml
kubectl --context=$contextName rollout status deployment/property-lab -n $ns --timeout=180s
~~~

When a new Pod replaces the old Pod, the old port-forward may close. Stop the old session with Ctrl+C if needed, select the new Pod, and reopen port-forward as in Section 6 before reading results.

### 7.1. Round E: Environment Variable

~~~yaml
env:
  - name: DEMO_MESSAGE
    value: from-env
args: []
~~~

Expect all three value fields to show `from-env` after the fresh startup. The ConfigMap and Secret markers still appear in the candidate list below.

This proves lower-precedence sources were not deleted; they simply do not supply the effective value for this key.

### 7.2. Round J: Adding Java System Property

~~~yaml
env:
  - name: DEMO_MESSAGE
    value: from-env
  - name: JAVA_TOOL_OPTIONS
    value: "-Ddemo.message=from-jvm"
args: []
~~~

Expect the winner to be `from-jvm`; system properties have higher precedence than environment variables.

`JAVA_TOOL_OPTIONS` contains only the lab marker. Never put real credentials into startup commands or logs to test precedence.

### 7.3. Round G: Adding SPRING_APPLICATION_JSON

~~~yaml
env:
  - name: DEMO_MESSAGE
    value: from-env
  - name: JAVA_TOOL_OPTIONS
    value: "-Ddemo.message=from-jvm"
  - name: SPRING_APPLICATION_JSON
    value: '{"demo":{"message":"from-json"}}'
args: []
~~~

Expect the winner to be `from-json`. Embed JSON in YAML like this to avoid dealing with multi-layer PowerShell and native-command escaping.

Do not confuse `SPRING_APPLICATION_JSON` with a normal environment variable read only at the systemEnvironment position: Spring Boot extracts its JSON content into a separate configuration source with its own precedence slot.

### 7.4. Round C: Adding Command-Line Argument

~~~yaml
env:
  - name: DEMO_MESSAGE
    value: from-env
  - name: JAVA_TOOL_OPTIONS
    value: "-Ddemo.message=from-jvm"
  - name: SPRING_APPLICATION_JSON
    value: '{"demo":{"message":"from-json"}}'
args:
  - "--demo.message=from-cli"
~~~

Expect the winner to be `from-cli`. At this stage, the marker list should explain:

~~~text
from-cli → from-json → from-jvm → from-env
         → from-cm-override → from-cm-base → from-secret → from-jar
~~~

If the value does not match expectations, first verify the actual container args/env, which Pod is being accessed, and whether the configuration belongs to the right rollout. Do not reorder ConfigMap sources to fix a command-line override.

## 8. Removing Layers One by One and Observing Fallbacks

### 8.1. Removing in Reverse Order

Starting from Round C, execute these separate rounds:

| Round | Manifest Change | Expected Winner |
| --- | --- | --- |
| R1 | Remove `--demo.message` from args, keep the three env entries | `from-json` |
| R2 | Remove `SPRING_APPLICATION_JSON` entry | `from-jvm` |
| R3 | Remove `JAVA_TOOL_OPTIONS` entry | `from-env` |
| R4 | Remove `DEMO_MESSAGE` entry, revert to `env: []` | `from-cm-override` |

After each round: apply, wait for rollout, re-select the Pod, reopen port-forward, and record the result.

The goal is not merely to see the value change. You must show that the next candidate in line became the winner while the remaining sources stayed in order.

### 8.2. Removing the Marker from the Override ConfigMap

In `k8s-resources.yaml`, edit only the `application.yaml` section of `lab-override` to:

~~~yaml
data:
  application.yaml: |-
    lab:
      loaded-from-override: true
~~~

Keep the resource and all other resources in the file intact. Then run:

~~~powershell
kubectl --context=$contextName apply -f k8s-resources.yaml
kubectl --context=$contextName rollout restart deployment/property-lab -n $ns
kubectl --context=$contextName rollout status deployment/property-lab -n $ns --timeout=180s
~~~

After reconnecting to the new Pod, expect the winner to be `from-cm-base`.

The override source is still loaded, but no longer contains this key. Its absence from the `candidates` list does not prove the source disappeared; the list only includes sources defining `demo.message`. You can separately check the `lab.loaded-from-override` marker via appropriate internal observation if needed.

### 8.3. Removing the Marker from the Base ConfigMap

Edit the data of `lab-base` to:

~~~yaml
data:
  application.yaml: |-
    lab:
      loaded-from-base: true
~~~

Apply the resources, restart the Deployment, wait for rollout, and observe again. Without env/JVM/JSON/CLI layers, the expected winner is `from-secret`.

This round proves the Secret was loaded all along but shadowed by the ConfigMaps, rather than inferring it merely because the Secret resource exists on the cluster.

### 8.4. Disabling the Secret Source to Reveal the Value from the JAR

Keep both ConfigMaps without `demo.message` as above. In the Deployment, use:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
    value: "false"
args: []
~~~

Apply and wait for rollout. Expect the winner to be `from-jar`; the Secret source no longer participates under this round's startup configuration.

Restore both ConfigMaps and the env/args section back to the baseline run after completing the sequence. Never delete a real Secret as a way to discover fallback sources in a production system.

## 9. Distinguishing Overrides from Unreloaded Configuration

### 9.1. Modifying a ConfigMap Without Restarting the JVM

Return to the baseline run. Change the marker in `lab-override` to `from-cm-override-v2` and apply only `k8s-resources.yaml`, without restarting the Deployment.

Query `/lab/property` on the same running Pod again. Because the lab disabled reload and did not deploy Configuration Watcher, the JVM has no reason to reload PropertySources on its own. Still seeing `from-cm-override` matches this design.

After running a rollout restart and connecting to the new Pod, expect to see `from-cm-override-v2`.

| Observation Layer | Question |
| --- | --- |
| Resource on API server | Has the ConfigMap stored the new value? |
| Environment in JVM | Has the PropertySource been reloaded? |
| Business bean | Has the bean rebound/refreshed or been recreated? |
| Accessed replica | Is this the right Pod/revision to inspect? |

### 9.2. When the System Uses Configuration Watcher

In a system that has a watcher, also check which sources are watched, emitted events, refresh requests, and how the application applies updates. Do not assume every bean must update simply because the resource changed.

The `environment`, `bound`, and `injectedAtConstruction` fields help pinpoint differences. However, the controller in this lab is not annotated with `@RefreshScope`; constructor-injected values are not re-read on each request. Rebind/refresh behavior must be verified against the mechanism actually enabled.

If the Environment has loaded the new marker while `DEMO_MESSAGE` still supplies a higher-precedence value, even a proper refresh will not make the ConfigMap the winner. Resolve the overriding source rather than triggering endless refreshes.

### 9.3. envFrom Is a Separate Delivery Path

If the same ConfigMap is injected into the Pod using `envFrom` or `env.valueFrom`, those values enter the process environment. By contrast, in this lab the source is read via the Kubernetes API as a Config Data PropertySource.

The same Kubernetes resource can appear via both paths at two different precedence levels. In that case, reordering `config.sources` will not change the precedence of already-injected environment variables.

Environment variables populated from a ConfigMap do not update automatically inside a running process when the ConfigMap changes; the Pod must be recreated to receive new values through that path. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 10. Variants to Test Diagnostic Skills

### 10.1. An Empty String Differs from an Absent Key

From a configuration with no CLI/JSON/JVM overrides, try:

~~~yaml
env:
  - name: DEMO_MESSAGE
    value: ""
args: []
~~~

An empty string is a present value. Expect Environment and the bean to receive the empty string rather than falling through to the ConfigMap or `@Value` default.

When writing reports, explicitly display `""` instead of leaving a blank cell to avoid confusion with an unobserved or absent property.

### 10.2. JSON null Is Not a Way to Delete Lower-Precedence Values

In a round that has the Java system property `from-jvm`, change the JSON to:

~~~yaml
- name: SPRING_APPLICATION_JSON
  value: '{"demo":{"message":null}}'
~~~

`null` in a JSON source does not mask values in lower-precedence sources under Spring Boot's mechanism; expect `from-jvm` to take effect again. This is an important distinction to check when a JSON generator uses `null` to represent "unset."

Do not treat `null` as a universal property-deletion rule across all source types.

### 10.3. Prefixes Change Key Names

After removing all process-level override layers, try configuring the override source with:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - name: lab-base
          - name: lab-override
            explicit-prefix: override
~~~

The override source now provides the key `override.demo.message` instead of competing directly with `demo.message`. This changes the key's namespace rather than lowering its precedence.

Because this variant edits packaged configuration, you must build an image with a new tag, load the image, and update the Deployment; editing files on your workstation does not alter the running JAR.

### 10.4. Profiles Introduce Additional Sources to Trace

The baseline run disables `include-profile-specific-sources`. If re-enabled with an active profile, profile-specific Kubernetes sources or additional configuration documents inside the JAR may join the lookup.

When results differ from predictions, record `activeProfiles` and actual source names. Check profile-specific sources per [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html) rather than looking only for the base ConfigMap name.

### 10.5. Multiple Replicas May Hold Different Snapshots

Try scaling `replicas` to two, then inspect each Pod using port-forward on different local ports. Always record the `pod` field in the response.

During a rollout, two Pods may run different images, env vars, or startup source snapshots. Calling through a load-balanced Service can make values appear to flip randomly even though each individual Pod is consistent.

Do not classify that as a precedence conflict before ruling out replica and configuration-load-time differences.

## 11. Runbook When Actual Values Do Not Match Predictions

| Symptom | What to Check First | Decisive Evidence |
| --- | --- | --- |
| No ConfigMap candidate | Import path, RBAC permissions, name/namespace, and key | Source-loading logs, source name, marker data |
| Candidate exists but does not win | Higher sources for the same key | Ordered candidate list |
| ConfigMap changed but JVM keeps old value | Whether reload/refresh is enabled and running | Compare resource, Environment, and Pod |
| Environment updated but bean holds old value | Bean lifecycle, rebind/refresh, and cache | Compare the three value fields in the probe |
| Winning value comes from systemEnvironment | Direct env, envFrom, or valueFrom | Pod template and runtime sources |
| Only some requests see a different value | Multiple replicas or incomplete rollout | Pod, image, and observation timestamp |
| Actuator shows asterisks | Sanitization | Source/origin and marker probe endpoint |
| Empty string beats all lower sources | Key exists with an empty string value | JSON response showing `""` |
| Value differs between local and Pod | Profiles, bootstrap, env vars, or external JAR sources | Runtime source list in each environment |

Investigation flow:

~~~mermaid
flowchart TD
    A[Value does not match prediction] --> B[Identify canonical key and Pod]
    B --> C[Read Environment value]
    C --> D[List sources containing the same key]
    D --> E{Does desired source have the key?}
    E -->|No| F[Check source loading, namespace, permissions, and key name]
    E -->|Yes, but shadowed| G[Identify the higher-priority source]
    E -->|Yes, and winning| H[Check bean lifecycle, refresh, and business cache]
~~~

Never start by deleting environment variables or Secrets on a real workload. First prove which source supplies the effective value and why that source exists.

## 12. Handover Evidence and Completion Criteria

For each round, save a non-sensitive record:

| Field | Content |
| --- | --- |
| Test round | Baseline, E, J, G, C, or R1–R4 |
| Version matrix | Resolved Boot, Cloud BOM, and Kubernetes client |
| Workload | Namespace, Deployment, Pod, image/tag or digest |
| Timing | After rollout, after resource apply, or before refresh |
| Key | `demo.message` |
| Values | Environment, bound, injectedAtConstruction |
| Winner | Actual source name and origin if available |
| Shadowed sources | Remaining candidates in order |
| Conclusion | Override, not yet reloaded, not yet bound/refreshed, or different replica |

The hands-on exercise is complete when you:

1. Predict and explain the winner in the ConfigMap/Secret/JAR chain.
2. Prove the ordering of env, system property, JSON, and command-line in separate rounds.
3. Peel back each layer and observe the corresponding fallback source.
4. Distinguish an unloaded source from a present but shadowed source.
5. Distinguish resource updates, Environment updates, and bean updates.
6. Target the right Pod, keep sensitive values masked, and avoid opening arbitrary dump endpoints.
7. Explain how to scope sources, apply prefixes, or remove redundant overrides in real systems.

After the lab, you can delete the resources created from the manifests if you no longer need them:

~~~powershell
kubectl --context=$contextName delete -f deployment.yaml
kubectl --context=$contextName delete -f k8s-resources.yaml
~~~

The second manifest defines the `property-lab` Namespace, so deleting it also removes the namespace and all resources inside it. Only run this when the namespace is dedicated to the lab and holds no other work to preserve.
