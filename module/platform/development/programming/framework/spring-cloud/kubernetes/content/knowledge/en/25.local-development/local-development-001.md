# Choosing kind, minikube, or an Equivalent Kubernetes Environment

## 1. Purpose of Choosing an Environment

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, the Kubernetes environment is where you verify how a Spring application uses Services, ConfigMaps, Secrets, and ServiceAccount identities. An application that runs from your IDE does not prove that it can read the Kubernetes API, discover the right instances, or receive configuration inside a Pod.

After this lesson, you should be able to:

- Choose kind, minikube, or an equivalent environment based on your testing goals.
- Create an isolated cluster, confirm the context, and load the application image into the right cluster.
- Deploy a Spring application and access it from both the development machine and inside the cluster.
- Distinguish Kubernetes platform testing from testing Spring Cloud Kubernetes features.
- Know what evidence is still missing before concluding that DiscoveryClient, configuration, or refresh mechanisms work.

If you are just starting out and already have Docker running Linux containers, **kind is a sensible default choice for this lab**. Choose **minikube** when you need profile-based cluster management, driver selection, or local convenience utilities. Another cluster is still suitable if it passes the functional checks at the end of this lesson; the tool name is not the sole deciding criterion.

This is a recommendation for a specific learning scenario. Limited machine resources, company policies, CPU architecture, and networking test needs may lead to a different choice.

## 2. Understanding the Components You Are Choosing

### 2.1. Cluster Provisioning Tools Are Not Spring Libraries

| Component | Responsibility | Examples |
| --- | --- | --- |
| Cluster provisioning and management tool | Creates nodes, control plane, and access configuration | kind, minikube |
| Local node runtime platform | Provides containers or VMs for nodes | Docker, minikube VM drivers |
| Container runtime inside a node | Runs Pod containers | containerd or configured runtime |
| Kubernetes | Orchestrates Pods, Services, configuration, and API authorization | Deployment, ServiceAccount, Role |
| Spring Cloud Kubernetes | Integrates Spring applications with Kubernetes resources | DiscoveryClient, PropertySource, LoadBalancer, Configuration Watcher |
| kubectl | Sends administrative requests to the API server | apply, logs, describe, auth can-i |

For example, minikube using the Docker driver does not mean every image built with Docker on your development machine automatically appears in the node's image store. Similarly, kind using containers as nodes does not turn every Pod into a container that can be managed directly by Docker on the host.

The [kind quick start documentation](https://kind.sigs.k8s.io/docs/user/quick-start/) and [minikube drivers documentation](https://minikube.sigs.k8s.io/docs/drivers/) describe these two ways of structuring the environment.

### 2.2. Two Execution Locations Create Two Different Problems

~~~mermaid
flowchart LR
    IDE["Spring app in IDE"] -->|"kubectl / kubeconfig"| API["Kubernetes API server"]
    IDE -->|"localhost:18080 via port-forward"| PF["Selected Pod"]
    subgraph Cluster["Kubernetes Cluster"]
        API
        PF
        APP["Spring app in Pod"] -->|"ServiceAccount and RBAC"| API
        APP -->|"Service DNS and internal network"| SVC["Another app's Service"]
    end
~~~

In the diagram, an application running in the IDE only calls the API if you explicitly configure a Kubernetes client; `kubectl` is another client that also uses `kubeconfig`. They do not automatically share an identity with the application inside a Pod.

**Running in the IDE** is convenient for debugging and fast code-edit loops. You must handle API access permissions and network routing to target services yourself.

**Running in a Pod** is suitable for verifying namespaces, ServiceAccounts, RBAC, internal DNS, probes, and service-to-service call paths. This is the standard mode for this lab.

A common mistake is when DiscoveryClient running on a laptop returns Pod IP addresses and then the application fails to call those addresses. A successful API query only proves reachability to the API server; it does not prove that the laptop has a route to the Pod CIDR. Switching cluster tools may not solve this root cause.

## 3. Comparing by the Work You Need to Complete

| Criterion | kind | minikube | Equivalent environment |
| --- | --- | --- | --- |
| Best-fit scenario | Lab clusters, frequent recreation, CI scripts | Interactive learning, profile management, need for drivers and local utilities | Reusing an existing cluster or staying close to the team's environment |
| How nodes run | Containers on a supported container platform | Containers or VMs depending on driver | Depends on product and configuration |
| Getting images into the cluster | Load images into a named cluster or use a registry | image load, image build, or registry | Confirm the registry and node image store explicitly |
| HTTP access from host | Start with port-forward; map ports when needed | Start with port-forward; service URL or tunnel available when needed | Verify the provided mechanism |
| Multi-node | Declare nodes in the cluster config | Can create multiple nodes | Check actual support |
| Reproducibility | Good when saving config and pinning versions | Good when recording profile, driver, and versions | Must document platform configuration |
| Caveats | Host images and node images live in two places; LoadBalancer requires an appropriate provider | Network behavior varies by driver and OS | Preinstalled add-ons can mask lab dependencies |

Other common options include Kubernetes built into Docker Desktop or Rancher Desktop, k3d, and a dedicated namespace on a remote development cluster. Verify capabilities on the version you are using instead of assuming every product behaves identically.

For shared clusters, you may only be allowed to operate within a single namespace and may not be permitted to create Roles or use impersonation. Document these limits clearly when evaluating an environment; administrative privileges granted on a personal laptop do not replace a team's operational requirements.

### 3.1. A Practical Decision Tree

1. **Need scripted cluster recreation using the same configuration on personal machines and in CI?** Start with kind.
2. **Need driver selection, profiles, and utilities for learning Kubernetes?** Start with minikube.
3. **Already have a local cluster that satisfies all verification criteria?** Use that cluster to avoid maintaining an extra control plane.
4. **Need to verify behavior specific to a deployment environment?** Use an environment with the matching components, such as a remote development namespace.
5. **Only editing business logic?** Run tests or the application in the IDE first; deploy to the cluster when changes involve Kubernetes integration.

Do not spin up both kind and minikube just to "compare everything." Pick one branch, run the same lab, and record why you chose it.

## 4. Preparation Before Creating the Cluster

### 4.1. Tools and Resources

This lab uses:

- `kubectl`, Docker CLI, and a Docker engine running Linux containers.
- kind **or** minikube; the minikube branch below uses the Docker driver.
- JDK 21 to build the sample application.
- The Spring Boot project's Maven Wrapper.
- Access to download dependencies and images, or corresponding local caches.
- A dedicated lab directory to store the example files in this lesson.

As a starting point, you can allocate around 4 CPUs and 6–8 GiB of RAM to the container/VM platform if your machine allows. This is a trial budget, not a universal minimum configuration. Your IDE, JVM, replica count, and add-on components all share resources; observe actual usage.

Check from your terminal:

~~~powershell
docker version
kubectl version --client
java -version
~~~

Also run the command for your chosen tool:

~~~powershell
kind version
~~~

Or:

~~~powershell
minikube version
~~~

If the Docker CLI displays client info but reports it cannot connect to the daemon, resolve the container platform issue first. Creating a Kubernetes cluster at this point usually only produces secondary errors.

### 4.2. Recording What Is Needed for Reproducibility

Before sharing the lab with someone else, record:

| Information | Purpose |
| --- | --- |
| Operating system, amd64/arm64 architecture | Catch architecture-mismatched images or tools |
| kind/minikube and driver version | Reproduce node creation |
| Kubernetes version and node image | Reproduce APIs, defaults, and compatibility issues |
| Spring Boot version and Spring Cloud BOM if used | Avoid combining incompatible dependencies |
| Cluster context and namespace | Reduce targeting mistakes with kubectl |
| Application image tag or digest | Know exactly which code is running |
| Installed networking components | Know prerequisites for Services, Ingress, or NetworkPolicy to work |

The cluster creation commands below use tool defaults to get started quickly. When putting them into reproducible scripts, pick a Kubernetes version supported by the tool and pin that configuration. For kind, choose a node image from the corresponding release, preferably recording its digest as well; for minikube, record the verified `--kubernetes-version` value.

Do not swap all Spring dependencies just because you switched from kind to minikube. When adding Spring Cloud Kubernetes, match Spring Boot with the release train on the [Spring Cloud project page](https://spring.io/projects/spring-cloud/), and let the BOM manage related versions.

### 4.3. Notes for Windows and WSL

You can run this lab from PowerShell on Windows or from a shell inside WSL, but keep the locations of your Docker CLI, `kubeconfig`, and source code consistent. A `kubeconfig` that works in PowerShell does not automatically guarantee that its certificate paths or API server address will also work inside WSL.

The `kubectl` commands in this lesson are written on single lines for easy use across shells. The `$KubeContext` and `$LabNamespace` variables use PowerShell syntax; if you use Bash, set them according to the corresponding instructions.

## 5. Creating the Cluster: Choose One Branch

### 5.1. Branch A — kind

In your lab directory, create `kind-local.yaml`:

~~~yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
~~~

Create an isolated cluster:

~~~powershell
kind create cluster --name sck-local --config kind-local.yaml --wait 120s
kubectl --context kind-sck-local cluster-info
kubectl --context kind-sck-local get nodes -o wide
~~~

A single node is enough for the first verification step. When you need to test scheduling across nodes, you can recreate the cluster with a configuration that adds a worker:

~~~yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
~~~

Multiple nodes running on the same laptop do not simulate independent hardware failure or availability zones in a real system. They are still useful for clarifying which node holds an image and where a Pod is scheduled.

### 5.2. Branch B — minikube

Create a dedicated profile using the Docker driver:

~~~powershell
minikube start -p sck-local --driver=docker --cpus=4 --memory=6144
minikube status -p sck-local
kubectl --context sck-local cluster-info
kubectl --context sck-local get nodes -o wide
~~~

The memory value here is in MiB. Adjust it according to your machine's budget and the limits allocated to Docker Desktop or the VM.

If you choose a different driver, verify that it is supported on your current operating system and document the decision. Do not use networking results from one driver to infer behavior on another driver.

### 5.3. Pinning the Context for All Subsequent Operations

If you chose kind, set:

~~~powershell
$KubeContext = 'kind-sck-local'
$LabNamespace = 'sck-lab'
~~~

If you chose minikube, set:

~~~powershell
$KubeContext = 'sck-local'
$LabNamespace = 'sck-lab'
~~~

For Bash, use one of the two contexts:

~~~bash
KubeContext=kind-sck-local
LabNamespace=sck-lab
~~~

For minikube in Bash, replace the first line with `KubeContext=sck-local`.

Verify before applying:

~~~powershell
kubectl config get-contexts
kubectl --context $KubeContext get nodes
kubectl --context $KubeContext -n kube-system get pods
~~~

Proceed once the node is `Ready` and system components are stable. This lab passes the context directly into each `kubectl` command rather than relying on the globally selected context. If you open a new terminal, set the two variables again before continuing.

## 6. Preparing a Minimal Spring Application

The purpose of the first application is to verify the build → image → Pod → Service path. It does not need `DiscoveryClient` or permissions to read the Kubernetes API yet. Once this foundation works, you have a baseline for diagnosing Spring Cloud Kubernetes integration.

### 6.1. Creating the Project and Observation Endpoint

Create a Maven project at [Spring Initializr](https://start.spring.io/) with Java 21, a stable Spring Boot version supported by the tool, package `com.example.sckdemo`, artifact `sck-demo`, and two dependencies: **Spring Web** and **Spring Boot Actuator**. Extract it into a `sck-demo` directory.

In the generated main class file, use this content:

~~~java
package com.example.sckdemo;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class SckDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(SckDemoApplication.class, args);
    }

    @RestController
    static class DemoController {

        private final Environment environment;

        DemoController(Environment environment) {
            this.environment = environment;
        }

        @GetMapping("/hello")
        Map<String, String> hello() {
            return Map.of(
                "message", environment.getProperty("demo.message", "Hello from local"),
                "pod", environment.getProperty("HOSTNAME", "ide"),
                "namespace", environment.getProperty("POD_NAMESPACE", "local"),
                "secretConfigured",
                    Boolean.toString(environment.containsProperty("demo.api-key"))
            );
        }
    }
}
~~~

The endpoint only reports whether sensitive configuration exists; it does not return the Secret value.

Create `src/main/resources/application.properties`:

~~~properties
spring.application.name=sck-demo
server.port=8080
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
~~~

Actuator exposes health groups suited for Kubernetes at `/actuator/health/liveness` and `/actuator/health/readiness`. In this example, business HTTP traffic and Actuator share port 8080. See [Spring Boot endpoints and health configuration](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 6.2. Building an Explicitly Identified Image

In the existing `<build>` section of `pom.xml`, add:

~~~xml
<finalName>sck-demo</finalName>
~~~

Keep the Spring Boot Maven Plugin generated by Initializr. Run from the application root directory in PowerShell:

~~~powershell
./mvnw.cmd package
~~~

If using Bash:

~~~bash
./mvnw package
~~~

Create `Dockerfile`:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/sck-demo.jar app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65.0", "-jar", "/app/app.jar"]
~~~

Build:

~~~powershell
docker build -t sck-demo:dev-001 .
~~~

Use a new tag whenever code changes, such as `dev-002`. In the lab, this naming helps identify each build iteration; in a team setting, you can use commit SHAs or digests. If you need to reproduce the base layer identically as well, pin the base image digest in the `Dockerfile`.

## 7. Loading the Image onto the Right Node

Run only the command matching the cluster you created.

For kind:

~~~powershell
kind load docker-image sck-demo:dev-001 --name sck-local
~~~

For minikube:

~~~powershell
minikube image load sck-demo:dev-001 -p sck-local
~~~

For remote clusters, loading an image from your laptop is not a distribution mechanism to remote nodes. You must push to a registry accessible by the nodes, use that registry address in the manifest, and configure pull credentials if needed.

The loading workflow is documented at [kind: loading an image](https://kind.sigs.k8s.io/docs/user/quick-start/) and [minikube: pushing images](https://minikube.sigs.k8s.io/docs/handbook/pushing/).

In the manifest below, `imagePullPolicy: Never` is intentional: the lab must use the exact image you loaded. If the image is missing, an error appears instead of silently pulling a different image. When moving to a registry, switch to a pull policy suited to your release workflow.

Do not use `latest` for this iteration loop. Rebuilding with the same tag, reloading, and restarting a Pod can easily leave ambiguity about which version is actually running; changing tags makes observation much clearer.

## 8. Deploying the Same Manifest Across Both Environments

Create `k8s-local.yaml` in the lab directory:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sck-demo
  namespace: sck-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: sck-demo
  namespace: sck-lab
data:
  DEMO_MESSAGE: "Hello from ConfigMap"
---
apiVersion: v1
kind: Secret
metadata:
  name: sck-demo
  namespace: sck-lab
type: Opaque
stringData:
  DEMO_APIKEY: "local-demo-only"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sck-demo
  namespace: sck-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: sck-demo
  template:
    metadata:
      labels:
        app: sck-demo
    spec:
      serviceAccountName: sck-demo
      automountServiceAccountToken: false
      containers:
        - name: app
          image: sck-demo:dev-001
          imagePullPolicy: Never
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: sck-demo
            - secretRef:
                name: sck-demo
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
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
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: sck-demo
  namespace: sck-lab
spec:
  type: ClusterIP
  selector:
    app: sck-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Here, `DEMO_MESSAGE` maps to `demo.message` and `DEMO_APIKEY` maps to `demo.api-key` in the Spring environment. The value `local-demo-only` is dummy data for lab purposes.

The application receives configuration from environment variables set by Kubernetes when creating the container. **This is not yet a Spring Cloud Kubernetes ConfigMap PropertySource.** The application does not call the API to read ConfigMaps or Secrets, so no Role is needed for those resources yet.

The [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/) distinguishes usage via environment variables, volumes, and the API; each approach has a different update lifecycle.

Apply and wait for rollout:

~~~powershell
kubectl --context $KubeContext apply -f k8s-local.yaml
kubectl --context $KubeContext -n $LabNamespace rollout status deployment/sck-demo --timeout=180s
kubectl --context $KubeContext -n $LabNamespace get pods -l app=sck-demo -o wide
kubectl --context $KubeContext -n $LabNamespace get service sck-demo
kubectl --context $KubeContext -n $LabNamespace get endpointslices -l kubernetes.io/service-name=sck-demo
~~~

Expected result: there is a `Running` and `1/1 Ready` Pod, a Service on port 80, and an EndpointSlice with a matching backend. IP addresses, Pod names, and node names vary between cluster creations.

The **startup probe** gives the JVM time to start up; the **readiness probe** determines whether the Pod is ready to receive traffic through the Service; the **liveness probe** helps detect when a container needs to be restarted. Do not conclude a Pod can serve traffic solely from the `Running` status. See [Kubernetes probe semantics](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

## 9. Verifying Two Separate Access Paths

### 9.1. From the Development Machine: port-forward

Keep one terminal open running:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace port-forward service/sck-demo 18080:80 --address 127.0.0.1
~~~

In another terminal, call it with a browser or PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:18080/hello
Invoke-RestMethod http://127.0.0.1:18080/actuator/health/readiness
~~~

You can use `curl` in Bash or `curl.exe` if installed on Windows:

~~~bash
curl http://127.0.0.1:18080/hello
~~~

The business response looks like:

~~~json
{
  "message": "Hello from ConfigMap",
  "pod": "sck-demo-<pod-suffix>",
  "namespace": "sck-lab",
  "secretConfigured": "true"
}
~~~

Port-forwarding to a Service selects one matching Pod to forward traffic to; it does not test traffic distribution across `ClusterIP`. When the selected Pod is replaced, you may need to run the command again. See [Kubernetes port-forward guide](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/).

Therefore, a successful call to `localhost:18080` does not yet confirm that internal DNS, Ingress, or `DiscoveryClient` works.

### 9.2. From Inside the Cluster: Service DNS

Create a temporary Pod running curl:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace run sck-curl --rm -i --restart=Never --image=curlimages/curl:8.12.1 -- http://sck-demo.sck-lab.svc/hello
~~~

This command requires the node to be able to pull the test image. If you are running an offline lab, prepare the image and matching pull policy beforehand. If the temporary Pod fails to start, inspect its Events before concluding the Service is broken.

This path verifies the Service name, Service port, and network path from a Pod to the backend. The short name `sck-demo` works within the same namespace; `sck-demo.sck-lab.svc` specifies the namespace explicitly and relies on the Pod's DNS search configuration. Do not assume every cluster uses `cluster.local` as its cluster domain. Refer to [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

### 9.3. When Do You Need NodePort, Ingress, or LoadBalancer?

| Need | Mechanism to verify |
| --- | --- |
| Inspect an endpoint from a laptop | Port-forward |
| Services inside the cluster calling each other | ClusterIP and Service DNS |
| Access via hostname, HTTP routing, or TLS | Ingress controller/Gateway matching the design |
| Testing Service type LoadBalancer | A working LoadBalancer provider on the chosen environment |

With kind, if you need NodePort from the host, you can create the cluster with `extraPortMappings` and use a `containerPort` value matching the Service's `nodePort`. This is a node configuration prepared at cluster creation time, not an application property. See [kind port configuration](https://kind.sigs.k8s.io/docs/user/configuration/).

With minikube, `minikube service <service-name> --url -p sck-local -n sck-lab` helps access matching Services, while `minikube tunnel -p sck-local` serves LoadBalancer cases. Direct reachability to node IPs and the need to keep the tunnel process running depend on the driver and OS; see [minikube: accessing apps](https://minikube.sigs.k8s.io/docs/handbook/accessing/).

With kind, you can add Cloud Provider KIND when you actually need Service type LoadBalancer behavior; see [kind LoadBalancer guide](https://kind.sigs.k8s.io/docs/user/loadbalancer/).

**Spring Cloud LoadBalancer** is a component inside the Spring application; **Service type LoadBalancer** is a Kubernetes resource type. Choosing minikube to get a tunnel does not configure Spring Cloud LoadBalancer, and adding the Spring library does not provision an external load balancer outside the cluster.

## 10. From a Working Foundation to Spring Cloud Kubernetes Integration

### 10.1. Enabling Features Based on Evidence Needed

| Application goal | Appropriate starting point | When to add Spring Cloud Kubernetes |
| --- | --- | --- |
| Call a service via a stable name | Kubernetes Service and DNS | Need the `DiscoveryClient` API, instance metadata, or specific client integration |
| Receive configuration at startup | Environment variables or mounted files | Need `PropertySource` fetching ConfigMaps/Secrets via the Kubernetes client |
| Client-side call distribution | Clarify what the Service already handles | Need client-side instance selection strategies via Spring Cloud LoadBalancer |
| Apply configuration changes | Controlled restart/rollout | Need appropriate refresh behavior and a Configuration Watcher deployment |
| Check Pod serving health | Actuator with Kubernetes probes | Add other components only for specific observability needs |

Using Service names is Kubernetes' native discovery mechanism; adding `DiscoveryClient` is not mandatory just to call an internal URL. The [Spring Kubernetes native service discovery documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-kubernetes-native.html) describes calling services by service name.

### 10.2. Verifying RBAC for an Application Using DiscoveryClient

When a subsequent lab actually uses `DiscoveryClient`, choose one Kubernetes client implementation and a compatible BOM. Do not arbitrarily mix Fabric8 starters with Kubernetes Java Client starters.

The example below is an **environment configuration for the DiscoveryClient branch using EndpointSlices**, not a required step for the minimal application above. It assumes the application has been given the appropriate `DiscoveryClient` starter, is configured to discover only the `sck-lab` namespace, and enables:

~~~properties
spring.cloud.kubernetes.discovery.use-endpoint-slices=true
~~~

EndpointSlice options and corresponding permission requirements are described in [Spring Cloud Kubernetes DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html). Confirm they exist in the version you are using.

Create `discovery-rbac.yaml`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-discovery-reader
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sck-discovery-reader
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: sck-demo
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sck-discovery-reader
~~~

Apply only when working on this branch:

~~~powershell
kubectl --context $KubeContext apply -f discovery-rbac.yaml
~~~

Also change `spec.template.spec.automountServiceAccountToken` in the Deployment to `true` and reapply the application manifest. An explicit value on the Pod template allows new Pods to receive a token even though the ServiceAccount initially defaulted to `false`. Confirm the new Pod still uses `serviceAccountName: sck-demo`.

If the implementation uses the `Endpoints` API instead of EndpointSlices, the Role must grant permissions on `endpoints` in the empty API group. Select permissions according to the actual client and configuration rather than adding all resources just to make errors go away. The [Spring Cloud Kubernetes ServiceAccount and permissions guide](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html) helps identify which resource groups to review.

You can test permissions using the ServiceAccount identity:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace auth can-i list services --as=system:serviceaccount:sck-lab:sck-demo
kubectl --context $KubeContext -n $LabNamespace auth can-i watch endpointslices.discovery.k8s.io --as=system:serviceaccount:sck-lab:sck-demo
kubectl --context $KubeContext -n $LabNamespace auth can-i get secrets --as=system:serviceaccount:sck-lab:sck-demo
~~~

With the illustrative Role, expect the first two checks to return `yes` and the Secret check to return `no`, assuming no other binding grants extra permissions. The person running the command needs permission to impersonate that identity. If impersonation is denied, check using a mechanism permitted by your administrator; do not interpret that error as a conclusion about the Pod's own permissions. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Finally, observe the `DiscoveryClient` query results from **inside the Pod itself** and test calling the discovered backend. A `can-i` result only verifies the authorization decision; it does not prove the token, namespace, and runtime connectivity are all correct.

### 10.3. Reading ConfigMaps/Secrets via the API Is a Separate Branch

When choosing ConfigMap `PropertySource`, you need to determine the source name, namespace, reading mode, and the verbs used by that client version. Grant the appropriate permissions to the ServiceAccount instead of relying on your laptop's `kubectl` credentials.

The ConfigMap in this lab currently holds the environment variable key `DEMO_MESSAGE`. When switching to reading via `PropertySource`, redesign the source to match that mechanism's syntax, such as the property key `demo.message` or `application.yaml` content. Do not assume all mechanisms process the same key name identically.

The ConfigMap name can be tied to `spring.application.name` or configured explicitly as a source. Refer to the [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) documentation for your exact version.

Having Kubernetes inject a Secret into a container does not require granting the application API read permissions on Secrets. If you choose the API route, evaluate the permission scope separately and never print Secret values during verification.

## 11. Testing Configuration Changes Without Confusing Them with Refresh

First, return to the minimal application branch using `envFrom`. Update `DEMO_MESSAGE` in `k8s-local.yaml` to:

~~~yaml
DEMO_MESSAGE: "Configuration version two"
~~~

Apply:

~~~powershell
kubectl --context $KubeContext apply -f k8s-local.yaml
~~~

Call `/hello` again. The running Pod still keeps the environment value from when the container was created; changing the ConfigMap does not automatically mutate the existing process's environment.

Trigger a new rollout:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace rollout restart deployment/sck-demo
kubectl --context $KubeContext -n $LabNamespace rollout status deployment/sck-demo --timeout=180s
~~~

If the old `port-forward` disconnected, reopen it and call `/hello`. Expect the new message to appear and the Pod name to have changed.

This test verifies that new configuration is picked up on container startup. It does not prove hot refresh.

If your goal is Configuration Watcher, verify separately that:

- The watcher observes the right namespace and the right chosen configuration source.
- The watcher's identity has the required permissions.
- The watcher can reach the application instances that need refreshing.
- The refresh mechanism and beans are designed to reload configuration.
- The change reached the source the application actually reads from, rather than being shadowed by a higher-priority source.

Configuration Watcher is a separately deployed component; changing mounted files does not automatically force Spring to update every bean. In the HTTP branch, the watcher calls the refresh endpoint on matching instances. Refreshing cannot alter an environment variable already set on the container at creation time. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Do not expose management endpoints publicly just to run a refresh experiment. In team environments, apply authentication and management access paths matching your design.

## 12. Code-Edit Loop and Health Inspection

### 12.1. Editing Code, Building a New Image, Updating the Deployment

After editing the Java code and rebuilding the JAR, build a new image:

~~~powershell
docker build -t sck-demo:dev-002 .
~~~

Load it according to your chosen tool:

~~~powershell
kind load docker-image sck-demo:dev-002 --name sck-local
~~~

Or:

~~~powershell
minikube image load sck-demo:dev-002 -p sck-local
~~~

Change `image` in `k8s-local.yaml` to `sck-demo:dev-002`, reapply, and wait for the rollout. Updating the manifest as well ensures future applies keep the right image instead of only patching live cluster state.

Inspect:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get deployment sck-demo -o wide
kubectl --context $KubeContext -n $LabNamespace get pods -l app=sck-demo -o wide
kubectl --context $KubeContext -n $LabNamespace get pods -l app=sck-demo -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[0].image}{" "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

The tag shows the desired configuration; `imageID` helps identify the image actually used by the runtime. In a multi-node cluster, intermittent failures after a rollout can occur if the image is missing on the node that received the Pod.

### 12.2. Reading Evidence Layer by Layer

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get pods -l app=sck-demo
kubectl --context $KubeContext -n $LabNamespace describe pods -l app=sck-demo
kubectl --context $KubeContext -n $LabNamespace logs deployment/sck-demo --tail=100
kubectl --context $KubeContext -n $LabNamespace get events --sort-by=.metadata.creationTimestamp
~~~

If a container has restarted, get the Pod name from `get pods` and read the previous run's logs with `kubectl logs <pod-name> --previous` using the matching context and namespace.

| Symptom | Question to answer first | Evidence to inspect |
| --- | --- | --- |
| Pod `Pending` | Does a node have enough resources to schedule? | Events, requests, and node status |
| `ErrImageNeverPull` | Was the right image/tag loaded into the right cluster? | Cluster name, image in manifest, assigned node |
| `ImagePullBackOff` | Can the node reach the registry with valid auth? | Pod events, image reference, pull credentials |
| `CrashLoopBackOff` | What error caused the JVM to exit? | Current and previous logs, exit code |
| `OOMKilled` | Is container memory sufficient? | Last State, memory limits, and JVM footprint |
| `Running` but not `Ready` | Wrong probe URL/port or app not ready yet? | Describe, logs, and health response |
| API returns `403 Forbidden` | Which identity and verb is the app using? | ServiceAccount, RoleBinding, namespace, and `auth can-i` |
| IDE cannot reach Pod IP | Does the host have a route to the Pod network? | Caller location and actual network path |
| Service DNS does not resolve | Where was the command run from and in which namespace? | Test Pod, CoreDNS, and Service name |
| Call via Service fails | Are selector, port, and backend correct? | Service, EndpointSlice, and readiness |

If you need to measure CPU/memory with `kubectl top`, first confirm the cluster has a working metrics API. Missing `metrics-server` does not mean the application or cluster is broken.

## 13. What Makes an Environment "Equivalent"?

An equivalent environment for this lesson must provide the behaviors you need to verify, not just an API server that responds to `get nodes`.

| Scope | Minimum evidence |
| --- | --- |
| Workload management | Deployment rolls out and Pod runs the expected image |
| Kubernetes native discovery | Pod can call a backend via Service DNS |
| API client integration if used | Client uses the right ServiceAccount, permissions, and namespace |
| Configuration | Source, effective values, and update mechanism are identifiable |
| Health | Startup, readiness, and liveness are distinguishable |
| Host → cluster networking | A clearly documented access path exists for debugging |
| Reproducibility | Can be rebuilt with documented versions and configuration |

Limits that must be tested in a more representative environment:

- A multi-node cluster on one laptop does not represent real network partitions or independent physical host failures.
- Being able to create a `NetworkPolicy` object does not prove the CNI enforces that policy.
- Cloud provider Ingress controllers, Gateways, CSI drivers, cloud identities, or load balancers can behave very differently from local environments.
- Running with admin privileges on a personal cluster does not prove the application works with least-privilege permissions on a team cluster.
- Testing a single replica does not confirm refresh, discovery, or load distribution across all replicas.

For example, if the requirement is simply reading a ConfigMap in the namespace and calling an internal Service, both kind and minikube can satisfy it once properly configured. If an issue involves the deployment cluster's network policies, choose an environment with the matching enforcement component and test both allowed and blocked traffic.

## 14. Decision Exercise and Completion Criteria

### 14.1. Three Scenarios to Choose From

**Scenario A — Laptop with Docker, needing a lab reproducible in CI.** Choose kind, save the cluster configuration, pin the node image, and use a distinct image tag for each build. Start with one node; add nodes only when a test scenario requires them.

**Scenario B — Want to learn Kubernetes interactively and need driver selection.** Choose minikube, record the profile and driver, use `image load` for the initial loop, and add service URL/tunnel when networking tasks require it.

**Scenario C — Machine with limited resources, team already has a development cluster.** Use a dedicated namespace on that cluster if you have appropriate permissions and a registry. Keep the developer's `kubeconfig` distinct from the workload's `ServiceAccount`; do not assume `kind load` works for a remote cluster.

For whichever option you choose, write down four sentences: what needs to be verified, how the tool satisfies it, what limitations remain, and what evidence you will collect.

### 14.2. Lab Completion Checklist

- [ ] Choose an environment and document the reason along with its limitations.
- [ ] Confirm context, namespace, Kubernetes version, and node architecture.
- [ ] Build an explicitly tagged image and load it into the right cluster.
- [ ] Deployment runs, Pod is Ready, and EndpointSlice has a backend.
- [ ] Call `/hello` via `port-forward` from the host.
- [ ] Call `/hello` via Service DNS from a Pod inside the cluster.
- [ ] Update the ConfigMap, observe the stale environment, then roll out to receive the new value.
- [ ] Never return or log Secret values.
- [ ] Distinguish the results above from the evidence required for `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher.
- [ ] Document how to reproduce and properly clean up lab resources.

Completing this checklist proves the environment is ready for the integration lessons that follow. To conclude that a Spring Cloud Kubernetes feature works, you need a dedicated test for that feature.

## 15. Cleaning Up Within the Right Scope

Close the `port-forward` process with `Ctrl+C`.

If you only want to delete the lesson's resources and keep the cluster:

~~~powershell
kubectl --context $KubeContext delete namespace sck-lab
~~~

When completely finished, delete only the cluster created in this lesson, choosing the matching command:

~~~powershell
kind delete cluster --name sck-local
~~~

Or:

~~~powershell
minikube delete -p sck-local
~~~

The cluster deletion command removes workloads and data inside that lab cluster. For a team cluster, only clean up resources belonging to your assigned namespace according to your team's process; never run local cluster deletion commands as a cleanup step on a shared cluster.
