# Loading Local Images into a Test Cluster

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, a typical test cycle consists of: editing a Spring application, building a container image, delivering the image to the node, deploying a Pod, and verifying the result. This lesson walks through executing that cycle using **kind** or **minikube** with a small Spring Boot application.

The goal is to know where images live, load the right image into the right cluster, and prove the Pod is running the expected build. This forms the foundation for practicing `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher: if the application cannot start from the intended image yet, subsequent integration tests lack a reliable baseline.

## 1. Objectives and Practice Scope

After this lesson, you will be able to:

- Explain why `docker image ls` shows an image while the Pod still reports a missing image.
- Build a Spring Boot image with an explicit name and tag, then load it into kind or minikube.
- Choose an `imagePullPolicy` suited for an image that only exists on the test machine.
- Read rollout status, image reference, image ID, and the application's build marker.
- Repeat the workflow with a new version, troubleshoot common errors, and recognize when to switch to a registry.

The lab focuses on image distribution. The sample application only uses Web and Actuator; features that call the Kubernetes API will be added when practicing Spring Cloud Kubernetes integration. As a result, every error symptom in the lab can be mapped to a specific step: build, load, container creation, or application startup.

## 2. Images on the Development Machine vs. Images on the Node

A container image consists of filesystem layers along with metadata to run the application. A registry distributes images; a node uses a container runtime to create containers from images.

With a local cluster running in containers or VMs, there are multiple places where images are stored:

| Location | Example | How to inspect |
| --- | --- | --- |
| Docker daemon that the CLI connects to | Docker Desktop on the developer's machine | `docker context show`, `docker image ls` |
| Runtime of a Kubernetes node | containerd inside a kind node | Inspect images using the node's runtime tool |
| Registry | Team's development registry | Check repository, tag, and digest on the registry |

An image appearing in the first location does not prove that the node's runtime has that image. `kubeconfig` context names are also independent of Docker contexts.

~~~mermaid
flowchart LR
    S["Spring Boot source code"] --> B["Build image on dev machine"]
    B --> H["Docker daemon image store"]
    H --> L["kind load / minikube image load"]
    L --> N1["Image in node 1 runtime"]
    L --> N2["Image in node 2 runtime, if any"]
    N1 --> P1["Pod scheduled onto node 1"]
    N2 --> P2["Pod scheduled onto node 2"]
~~~

The diagram illustrates the target state when using multiple nodes: every node that can receive a Pod needs access to the image. Images do not belong to a Kubernetes namespace; namespaces separate resources such as Deployments and Services, whereas container creation depends on the selected node's runtime.

## 3. Environment Preparation and Conventions

Prerequisites:

- JDK and Maven Wrapper matching the Spring Boot project you are studying.
- A working Maven Spring Boot project with Spring Web, Actuator, and `spring-boot-maven-plugin`.
- Docker daemon running Linux containers.
- `kubectl` and one of two tools: `kind` or `minikube`.
- Network access to download dependencies, builder/run images, or node images if they are not cached yet.

Keep the compatible set of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions selected by your project. Loading images does not require upgrading dependencies.

The commands below use **PowerShell**, executed from the application project directory. On Linux/macOS, replace `.\mvnw.cmd` with `./mvnw` and use your shell's variable syntax.

Set shared variables:

~~~powershell
$clusterName = "sck-dev"
$namespace = "sck-local"
$imageV1 = "docker.io/library/catalog-api:dev-001"
~~~

`docker.io/library/catalog-api:dev-001` is the image reference used consistently in this lab. This name does not mean the image has been pushed to Docker Hub. With the load workflow and an appropriate pull policy, the application runs from the image loaded onto the node.

Check Docker before building:

~~~powershell
docker context show
docker info
~~~

If the Docker CLI points to a different daemon than the one you intend to use for building and loading, resolve that difference first. In particular, a terminal where `minikube docker-env` was run may be pointing to Docker inside minikube. See [the guide on pushing images to minikube](https://minikube.sigs.k8s.io/docs/handbook/pushing/).

### Choose One Cluster

**Branch A — kind:**

~~~powershell
kind create cluster --name $clusterName
$kubeContext = "kind-$clusterName"
~~~

If the cluster already exists, keep it and just assign `$kubeContext`. You can list existing clusters with `kind get clusters`.

**Branch B — minikube:**

~~~powershell
minikube start -p $clusterName --driver=docker
$kubeContext = $clusterName
~~~

If using another configured driver, keep your environment's driver. The main examples assume a single-node cluster; multi-node considerations are covered near the end of this lesson.

After choosing **one branch**, verify the exact target:

~~~powershell
kubectl --context $kubeContext cluster-info
kubectl --context $kubeContext get nodes -o wide
kubectl --context $kubeContext get nodes -o "custom-columns=NAME:.metadata.name,OS:.status.nodeInfo.operatingSystem,ARCH:.status.nodeInfo.architecture"
~~~

Record the node's OS and architecture. The image must have a variant capable of running on that platform, such as `linux/amd64` or `linux/arm64`.

## 4. Adding a Build Marker in the Application

A neat tag is not enough to identify the code actually running. Use a small endpoint returning a value **compiled into the application** along with the Pod name.

Example main class, placed in the project's package:

~~~java
package com.example.catalog;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class CatalogApplication {

    private static final String BUILD_MARKER = "dev-001";

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @GetMapping("/build")
    public Map<String, String> build() {
        String pod = System.getenv().getOrDefault("POD_NAME", "local-process");
        return Map.of("build", BUILD_MARKER, "pod", pod);
    }
}
~~~

If the project already has a `@SpringBootApplication` class, keep it and place the endpoint in a component-scanned controller. Do not create an extra main class that introduces ambiguity during packaging.

Sample configuration in the application's `application.yml`:

~~~yaml
spring:
  application:
    name: catalog-api

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
~~~

The lab assumes the application serves `/build` and health endpoints on port 8080 without authentication. If the project has Spring Security or a separate management port, adjust endpoints/probes to match your actual configuration.

Actuator provides health groups for liveness and readiness; the configuration above enables probes explicitly. See [Actuator endpoints documentation](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 5. Building the Spring Boot Image on the Development Machine

With the Spring Boot Maven Plugin, you can build an OCI image using Cloud Native Buildpacks without needing a Dockerfile for this lab:

~~~powershell
.\mvnw.cmd clean spring-boot:build-image "-Dspring-boot.build-image.imageName=$imageV1" "-Dspring-boot.build-image.publish=false"
if ($LASTEXITCODE -ne 0) { throw "Image build failed; stopping before load step." }
~~~

The `build-image` goal runs the lifecycle needed to package the application and requires access to the Docker daemon. The `publish=false` parameter keeps the output in the Docker daemon instead of publishing the image to a registry. Builder and run images may still need to be downloaded over the network during the build. Refer to [Spring Boot: Packaging OCI Images](https://docs.spring.io/spring-boot/maven-plugin/build-image.html).

Inspect the resulting image:

~~~powershell
docker image inspect $imageV1 --format '{{.Id}} {{.Os}}/{{.Architecture}}'
if ($LASTEXITCODE -ne 0) { throw "Image not found in the current Docker daemon." }
~~~

Record the image name, tag, and platform. In this lab, `dev-001` represents a single build; the next edit will use `dev-002`.

If the project already has a Dockerfile, you can use the project's build process instead of Buildpacks. With Buildx and a builder that does not automatically export to the Docker image store, use `--load` for a single-platform result:

~~~powershell
docker buildx build --load --platform linux/amd64 -t $imageV1 .
~~~

This command assumes the current directory already contains a valid Dockerfile and the node is `linux/amd64`; change the platform based on your node check results. `--load` places the result in the Docker daemon, not into the Kubernetes node yet. See [Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/).

## 6. Loading the Image into the Chosen Cluster

Only run the branch corresponding to the cluster you are using.

### 6.1. With kind

~~~powershell
kind load docker-image $imageV1 --name $clusterName
if ($LASTEXITCODE -ne 0) { throw "Loading image into kind failed." }
~~~

The `--name` parameter must match the created cluster. Which context `kubectl` points to does not replace this parameter.

In the lab's kind environment using the Docker provider, you can inspect images inside each node:

~~~powershell
$kindNodes = kind get nodes --name $clusterName
foreach ($nodeName in $kindNodes) {
    Write-Output "Node: $nodeName"
    docker exec $nodeName crictl images
}
~~~

Look for the `catalog-api` repository with tag `dev-001`. Runtime name normalization may cause the display to differ slightly; still verify both the repository and tag.

Load operations, archive loading, and `crictl` inspection are described in [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster).

### 6.2. With minikube

~~~powershell
minikube -p $clusterName image load $imageV1 --daemon
if ($LASTEXITCODE -ne 0) { throw "Loading image into minikube failed." }

minikube -p $clusterName image ls
~~~

`-p` selects the right profile. `--daemon` explicitly pulls the image from the Docker daemon. Verify `catalog-api:dev-001` appears in the list before deploying.

Minikube also has `image build` to build inside the cluster environment; this lab chooses building on the dev machine and loading so both cluster types follow the same workflow. See [minikube image reference](https://minikube.sigs.k8s.io/docs/commands/image/).

## 7. Choosing imagePullPolicy for the Lab

The pull policy controls how images are retrieved when a container starts:

| Policy | When image is already on node | When not present | Use in lab |
| --- | --- | --- | --- |
| `Never` | Uses the image on the node | Container creation fails | Ideal for verifying image loading |
| `IfNotPresent` | Uses the image on the node | Attempts to pull from registry | Use when a fallback pull is acceptable |
| `Always` | Still contacts registry to resolve the image reference | Attempts to pull | Requires an accessible registry |

`Always` can reuse cached layers after resolving the image; it does not mean re-downloading every layer.

The lab sets **`Never` explicitly** so forgetting to load becomes immediately obvious. Kubernetes defaults usually pick `Always` for `:latest` or untagged images, and `IfNotPresent` for other tags. Once defaulted, the policy does not automatically change just because you edit the tag later. Details are in [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/#image-pull-policy).

## 8. Deploying the Application from the Loaded Image

Save the sample manifest as `k8s-local.yml` in your practice project:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-local
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sck-local
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: catalog-api
          image: docker.io/library/catalog-api:dev-001
          imagePullPolicy: Never
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 60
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
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: sck-local
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Key choices in the example:

- `image` matches the built and loaded name verbatim.
- `POD_NAME` comes from Pod metadata to help identify which instance responded.
- The startup probe gives the application startup time before liveness/readiness take effect.
- Readiness checks ability to receive traffic; liveness checks process health.
- Resources are a starting point for a small app and should be adjusted based on measured demand.
- `automountServiceAccountToken: false` suits a sample app that does not call the Kubernetes API yet. When adding integration clients that authenticate in-cluster, configure the ServiceAccount, token, and RBAC accordingly.

Apply and wait for rollout:

~~~powershell
kubectl --context $kubeContext apply -f .\k8s-local.yml
if ($LASTEXITCODE -ne 0) { throw "Applying manifest failed." }

kubectl --context $kubeContext -n $namespace rollout status deployment/catalog-api --timeout=300s
kubectl --context $kubeContext -n $namespace get pods -l app=catalog-api -o wide
~~~

A successful run requires the Deployment rollout to finish and the Pod to reach `1/1 Ready`. `Running` alone does not prove readiness has been achieved.

`rollout status` tracks the deployment progress; on timeout, inspect Pod status and Events to find the cause. See [kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/).

## 9. Verifying the Image and Code Actually Running

### 9.1. Inspecting Each Pod

Extract container details from Kubernetes output:

~~~powershell
$podList = kubectl --context $kubeContext -n $namespace get pods -l app=catalog-api -o json | ConvertFrom-Json

foreach ($pod in $podList.items) {
    $container = $pod.status.containerStatuses |
        Where-Object { $_.name -eq "catalog-api" }

    [pscustomobject]@{
        Pod = $pod.metadata.name
        Node = $pod.spec.nodeName
        RequestedImage = $pod.spec.containers[0].image
        RuntimeImageID = $container.imageID
        Ready = $container.ready
        Restarts = $container.restartCount
    }
}
~~~

Read these fields together:

| Signal | What it helps confirm |
| --- | --- |
| `RequestedImage` | Which repository/tag the PodSpec requested |
| `Node` | Which node must have the image |
| `RuntimeImageID` | The image identifier reported by the runtime for the container |
| `Ready` and `Restarts` | Whether the container is ready and whether it is restarting |
| `/build` endpoint | Which build marker the running application code returns |

`RuntimeImageID` can vary in format depending on the runtime. Do not assume it must equal the `.Id` string from `docker image inspect`: the two tools may display different identifier types. Save the values for cross-referencing during investigations.

### 9.2. Calling the Endpoint from the Development Machine

Open a terminal and keep the following command running:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward service/catalog-api 8080:80
~~~

In a second PowerShell terminal:

~~~powershell
Invoke-RestMethod http://localhost:8080/build
Invoke-RestMethod http://localhost:8080/actuator/health/readiness
~~~

Expected output from `/build` contains `build = dev-001` and the Pod name. Health readiness returns status `UP`.

Port-forwarding through a Service selects one Pod to forward to. It lets you access the lab, but this check does not verify ClusterIP routing, internal DNS, or Spring Cloud LoadBalancer algorithms. When the Pod is replaced, you may need to stop and restart `port-forward`. Refer to [kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

## 10. Repeating with a New Build

Suppose you change `BUILD_MARKER` in Java code to `dev-002`. Follow the exact sequence: **build → load → update Deployment image → wait for rollout → call the app again**.

### Step 1 — Build with a New Tag

~~~powershell
$imageV2 = "docker.io/library/catalog-api:dev-002"

.\mvnw.cmd clean spring-boot:build-image "-Dspring-boot.build-image.imageName=$imageV2" "-Dspring-boot.build-image.publish=false"
if ($LASTEXITCODE -ne 0) { throw "Building dev-002 failed." }

docker image inspect $imageV2
~~~

### Step 2 — Load into the Active Cluster

For kind:

~~~powershell
kind load docker-image $imageV2 --name $clusterName
if ($LASTEXITCODE -ne 0) { throw "Loading dev-002 into kind failed." }
~~~

Or for minikube:

~~~powershell
minikube -p $clusterName image load $imageV2 --daemon
if ($LASTEXITCODE -ne 0) { throw "Loading dev-002 into minikube failed." }
~~~

### Step 3 — Update the Deployment to Use the New Tag

~~~powershell
kubectl --context $kubeContext -n $namespace set image deployment/catalog-api "catalog-api=$imageV2"
kubectl --context $kubeContext -n $namespace rollout status deployment/catalog-api --timeout=300s
kubectl --context $kubeContext -n $namespace get pods -l app=catalog-api -o wide
~~~

At the same time, update `image` in `k8s-local.yml` to `docker.io/library/catalog-api:dev-002` so your managed file reflects the intended version. If you keep the old manifest and reapply it, you will instruct Kubernetes to revert to `dev-001`.

Changing the image in the Pod template causes the Deployment to trigger a rollout. Merely building or loading an image does not replace running Pods. If you keep the same tag, applying an unchanged manifest also does not trigger a new rollout. Pod template update mechanics are described in [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

### Step 4 — Confirm the New Build

Restart `port-forward` if needed, then call `/build`. The result must be `dev-002`. Inspect both the Pod list and image IDs after the rollout rather than drawing conclusions solely from a successful build message.

In a multi-replica lab, verify the status of every Pod belonging to the Deployment. A single HTTP call only reveals the version of the instance that answered that request.

### When You Must Reuse a Tag

You can overwrite a tag during build, reload it into nodes, and run `rollout restart`. However, this makes identifying the running version harder and can leave an old image running if a node was not updated. Use a new tag for each test build; a tagging convention is only valuable if you actually avoid overwriting old tags.

If you need to roll back to the previous revision:

~~~powershell
kubectl --context $kubeContext -n $namespace rollout undo deployment/catalog-api
kubectl --context $kubeContext -n $namespace rollout status deployment/catalog-api --timeout=300s
~~~

With policy `Never`, rollback only works if the previous revision's image still exists on the required nodes. Sync your manifest afterward once you decide which version to keep.

## 11. Loading via Archive When Moving Images Between Environments

If the image was built on a different daemon or needs to be transferred to another test machine, save the image as an archive:

~~~powershell
docker image save --output .\catalog-api-dev-001.tar $imageV1
~~~

Then choose one loading method:

~~~powershell
kind load image-archive .\catalog-api-dev-001.tar --name $clusterName
~~~

Or:

~~~powershell
minikube -p $clusterName image load .\catalog-api-dev-001.tar
~~~

`docker image save` saves an image for reloading, including layers and related image metadata. `docker export` exports a container's filesystem and is not a substitute for saving an image in this workflow. See [docker image save](https://docs.docker.com/reference/cli/docker/image/save/).

Even when using an archive, you still must match the platform, tag, and pull policy. Loading the application image does not guarantee the entire lab works offline: node images, Maven dependencies, builder images, sidecars, or images for other components may still require network access.

## 12. Step-by-Step Troubleshooting

Start with status and Events:

~~~powershell
kubectl --context $kubeContext -n $namespace get pods -l app=catalog-api -o wide
kubectl --context $kubeContext -n $namespace describe pods -l app=catalog-api
kubectl --context $kubeContext -n $namespace get events --sort-by=.metadata.creationTimestamp
~~~

| Symptom | What to check | Lab remediation |
| --- | --- | --- |
| `ErrImageNeverPull` | Node runtime does not have an image with the exact name/tag | Reload into the right cluster, check the Pod's assigned node |
| `ErrImagePull` or `ImagePullBackOff` | Manifest allows/requires pulling, but the image cannot be fetched | Read Events; check reference, policy, registry, and auth if actually using a registry |
| Load reports image not found | The Docker daemon used by the loader does not have the image | Check Docker context, inspect image; transfer via archive if needed |
| Image loaded, but Pod is in another cluster | `kubectl` context does not match the loader's cluster/profile | Compare `$kubeContext`, `--name`, and `-p` |
| `exec format error` | Image may have the wrong architecture or an invalid executable | Match image platform with node; check entrypoint |
| `CrashLoopBackOff` | Container was created, but the process keeps exiting | Read logs; check config/JVM/dependencies |
| Pod `Running` but not Ready | Probe is not receiving an expected response | Check path, port, auth, and startup time |
| Rollout keeps both old Pods and failing new Pods | New revision has not met conditions to fully replace the old one | Investigate the new Pod; do not treat old Pods still serving as a successful rollout |
| `/build` still returns `dev-001` | Pod template wasn't updated, wrong Pod called, or build lacked new code | Check requested image, marker in code, rollout, and `port-forward` |

Once the container has started, check logs:

~~~powershell
kubectl --context $kubeContext -n $namespace logs deployment/catalog-api --tail=100
~~~

This command reads logs from one selected Pod in the Deployment. When investigating multiple replicas, get the specific Pod name from `get pods` and run `logs` for that Pod; add `--previous` if you need logs from the container's previous run.

If the container is still waiting on the image, application logs may not exist yet. In that case, Events and the node's image store are the primary evidence to inspect first.

Distinguish image distribution errors from Spring Cloud Kubernetes integration errors: a `403 Forbidden` error when the application calls the API requires checking ServiceAccount/RBAC; empty discovery results require checking namespaces, labels, and discovered resources. Reloading the image will not fix those configuration issues.

## 13. Multiple Nodes and Limitations of Local Loading

With multiple nodes, one successful run does not prove the image is present everywhere. Inspect images on every node eligible to run Pods, then cross-check the `NODE` column of actual Pods.

For kind, use the node list and the `crictl` loop shown earlier. For minikube, check the loading behavior of your version and profile; if building directly with `minikube image build`, pay attention to the `--all` flag when you need to build on all nodes. Do not use `docker image ls` on the development machine as a substitute for these checks.

If you recreate the cluster or add nodes, treat application images as needing to be reloaded and re-verified. Local image data can be lost when nodes are deleted or garbage-collected by the runtime.

| Need | Suitable distribution approach |
| --- | --- |
| Individual quick test on a personal cluster | Build then load with the cluster tool |
| Sharing a test build between two machines | Save/load archive, noting tag and platform |
| Dev team sharing images frequently | A registry reachable by all nodes |
| CI or environments with changing nodes | Publish images, manage release identifiers and credentials |

A registry hosted on `localhost` of the development machine needs appropriate network configuration for nodes to reach it; `localhost` inside a node refers only to that node itself. When moving to a registry, design the access address, security, and pull policy for the new environment.

## 14. Applying This to Spring Cloud Kubernetes Labs

Once the image loop is stable, keep the same build–load–rollout workflow for applications with additional integrations:

- **DiscoveryClient and Spring Cloud LoadBalancer:** verify Pods are running the right build before inspecting instance lists and routing.
- **ConfigMap and Secret:** separate code changes requiring an image rebuild from external configuration changes; how configuration updates work depends on how the application loads them.
- **Configuration Watcher:** track the application image and watcher image separately if the watcher is deployed; each workload has its own image distribution requirement.
- **RBAC:** grant permissions according to features actually used. Pulling images is handled by node/runtime infrastructure, whereas the application's permission to read Kubernetes resources is configured separately.
- **Pod health:** continue monitoring startup, readiness, liveness, and logs after adding integrations.

Do not bake `kubeconfig` or real Secrets into images for lab convenience. Use external configuration and authentication mechanisms appropriate to the lab. For workloads needing the Kubernetes API, adjust the sample manifest's ServiceAccount and `automountServiceAccountToken` settings to match the designed permissions.

## 15. Self-Verification Practice

Execute sequentially and record brief evidence for each step:

1. Build `dev-001`, load it into your chosen cluster, roll out successfully, and get `dev-001` from `/build`.
2. Use a new tag that has not been built/loaded with policy `Never`; observe Events to recognize the missing-image error.
3. Build and load that tag, wait for or trigger redeployment, and confirm the Pod starts.
4. Change the marker to `dev-002`, build/load `dev-002`, update the Deployment image, and confirm the new response.
5. Explain why merely building/loading without changing the Pod template does not update the running process.
6. If using multiple nodes, record each Pod's node name and check images on the relevant nodes.

You are done when you can point to all of the following: **the built image reference, the cluster that received the image, the node running the Pod, the Ready status, and the marker returned by the application**.

Once finished practicing, you can delete the lab resources using the manifest, provided the `sck-local` namespace contains only resources for this lesson:

~~~powershell
kubectl --context $kubeContext delete -f .\k8s-local.yml
~~~

Because the manifest includes the Namespace, this operation also deletes resources inside that namespace. Clusters and node images have separate lifecycles; deleting workloads does not remove images from the runtime.
