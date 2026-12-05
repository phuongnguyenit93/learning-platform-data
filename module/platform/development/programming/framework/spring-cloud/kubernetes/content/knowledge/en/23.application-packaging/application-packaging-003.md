# Running a container with a non-root user

## Objectives and scope

In the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through packaging and deploying a Spring application using a Linux user with a UID other than `0`. The desired outcome is that the application still reads configuration, receives traffic, and serves health probes, while write permissions and OS privileges are clearly restricted.

After this lesson, you can:

- Choose a UID/GID and set the image's default user.
- Combine a Dockerfile with `securityContext` in Kubernetes.
- Prepare read permissions for the JAR, ConfigMap, Secret, and temporary write space for the JVM.
- Distinguish file permission errors from RBAC errors when DiscoveryClient or config readers call the Kubernetes API.
- Verify the actual process privileges and troubleshoot errors without reverting the application to root.

The examples target **Linux containers**, even when running Docker Desktop on Windows. They assume an application compatible with Java 21, an existing executable JAR, and Spring Boot Actuator. The Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions must belong to the project's compatible version set; this lesson does not require upgrading versions.

## 1. Why does a Spring application need its own user?

An HTTP service typically needs to read application code, open a port, and write temporary data. Those tasks do not require the process to have UID `0`. When a process is exploited, the process privileges determine which resources the attacker's code can use.

Containers have isolation mechanisms, but still share the kernel of the Linux environment running them. Therefore, running as root inside a container increases the privileges available within the container and can worsen the impact of mount misconfigurations or vulnerabilities. Running non-root is one layer of privilege reduction, which should accompany capability, volume, and API permission limits.

Distinguish between two choices:

- **Non-root application:** the Java process inside the container runs with a UID other than `0`.
- **Rootless Docker:** the daemon and containers operate using a mechanism that does not require root on the host.

A machine using Docker in the standard way can still run non-root applications. Conversely, do not infer Java's UID solely from how the daemon is installed.

The lesson's target example:

~~~text
Java process: UID 10001, GID 10001
/app/application.jar: read-only needed
/etc/app-config/: read-only needed
/run/secrets/app/: read-only needed
/tmp/: temporary data writes allowed
Kubernetes API: accessed only if an active feature genuinely requires it
~~~

This is the permission design for the sample application, not a mandatory list for every system.

## 2. Three identity layers to keep separate

| Layer | Example | Permissions determined |
| --- | --- | --- |
| Linux user inside container | UID `10001`, GID `10001` | Process permissions on Linux files and resources |
| Kubernetes ServiceAccount | `nonroot-demo` in namespace `nonroot-lab` | Identity used to authenticate with the Kubernetes API |
| Application business user | Logged-in customer | Permissions on business APIs and data |

Changing `runAsUser` does not grant permission to read a ConfigMap via the Kubernetes API. Granting a Role to a ServiceAccount likewise does not allow Java to read a Linux file that the current UID/GID lacks permission to read.

Kubernetes provides a ServiceAccount identity and can automatically mount credentials into the Pod. Auto-mounting can be disabled with `automountServiceAccountToken: false` when the application does not call the Kubernetes API. Refer to [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

In this module, the distinction above applies directly:

- DiscoveryClient using the Kubernetes API must have an appropriate identity and RBAC.
- Spring Cloud LoadBalancer does not require Java to run as root; API permissions depend on how the instance list is fetched.
- Reading ConfigMap/Secret via the API differs from reading files mounted by Kubernetes.
- Configuration Watcher is a separate workload if deployed separately; consider the UID, volumes, and RBAC of that workload itself.

## 3. Designing the image with a fixed UID/GID

### 3.1. Named users and numeric users

Linux checks permissions by UID/GID. The name `app` mainly helps humans read configs and helps some libraries look up account info.

Using `USER 10001:10001` as the default makes the image clearly express UID and GID. Docker allows overriding the user at runtime, so image settings need to be paired with deployment policies. The semantics of `USER` are described in the [Dockerfile reference](https://docs.docker.com/reference/dockerfile/#user).

UID `10001` is only an illustrative choice. If the platform allocates a UID range or mandates a different UID, design file permissions according to that policy. Do not assume every cluster accepts this fixed UID.

### 3.2. Sample Dockerfile

Assume the project's build step produced an executable JAR at `target/application.jar`. If using Gradle, change `APP_JAR` to the exact artifact path, such as `build/libs/application.jar`. Do not use wildcards that might match both regular JARs and executable JARs.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jre-jammy

USER 0

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home --home-dir /nonexistent \
       --shell /usr/sbin/nologin app \
    && mkdir -p /app \
    && chmod 0755 /app

WORKDIR /app

ARG APP_JAR=target/application.jar
COPY --chown=0:0 --chmod=0444 ${APP_JAR} /app/application.jar

USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-Djava.io.tmpdir=/tmp", "-jar", "/app/application.jar"]
~~~

`groupadd` and `useradd` here are for the Ubuntu variant of the base image. If choosing Alpine, distroless, or another base image, use the corresponding user-creation mechanism; do not copy OS commands verbatim across all images.

In the example, root is used during the **build phase** to prepare the account and files. The Java process at runtime gets `USER 10001:10001`. With multi-stage builds, inspect the final stage separately because the build stage's user does not automatically become the user of an independent runtime stage.

The JAR is owned by `root:root` with mode `0444` because Java only needs to read it. Directory `/app` has mode `0755` so the process can traverse into it and read files. The application does not need to own or modify its own code. `EXPOSE` only documents the expected port; it does not open a port on the host.

The base image tag in this lesson keeps the example readable and can change over time. For releases, use a verified digest in your project's workflow and maintain a base image update schedule.

### 3.3. Testing locally with Docker first

The commands below are hands-on steps for the learner, run in the directory containing the Dockerfile and prepared artifact:

~~~powershell
docker build --build-arg APP_JAR=target/application.jar -t nonroot-demo:nonroot .
docker image inspect nonroot-demo:nonroot --format '{{.Config.User}}'
~~~

The expected output of the inspect command is:

~~~text
10001:10001
~~~

Run the application in one terminal:

~~~powershell
docker run --rm --name nonroot-demo --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true -p 127.0.0.1:8080:8080 -e MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED=true nonroot-demo:nonroot
~~~

In another terminal:

~~~powershell
docker exec nonroot-demo id
docker exec nonroot-demo touch /tmp/nonroot-check
docker exec nonroot-demo rm /tmp/nonroot-check
docker exec nonroot-demo touch /app/should-fail
~~~

UID/GID must be `10001`. Writing in `/tmp` must succeed, while writing to `/app` must fail. With `--read-only`, the error in `/app` may be `Read-only file system`. Do not use a write failure as the sole proof of non-root: a root process can also fail due to a read-only mount.

Checking both identity and write permissions helps detect two different mistakes. User override syntax and runtime options are covered in [Docker: Running containers](https://docs.docker.com/engine/containers/run/).

## 4. Translating permission requirements to Kubernetes

The image provides defaults; the manifest states the deployment contract. For the sample Pod, configuration is split as follows:

| Setting | Location in example | Intent |
| --- | --- | --- |
| `runAsNonRoot: true` | Pod | Require container to run as a non-root user |
| `runAsUser: 10001` | Pod | Select specific UID |
| `runAsGroup: 10001` | Pod | Select primary GID |
| `fsGroup: 10001` | Pod | Supply group for accessing supported volumes |
| `seccompProfile: RuntimeDefault` | Pod | Use the runtime's default seccomp profile |
| `allowPrivilegeEscalation: false` | Container | Prevent child processes from gaining extra privileges via privilege escalation |
| `capabilities.drop: [ALL]` | Container | Drop Linux capabilities unneeded by the sample app |
| `readOnlyRootFilesystem: true` | Container | Block writes to the container's root filesystem |

`runAsNonRoot` does not automatically create an account or pick a UID. Overlapping fields at the container level can override Pod-level settings. `fsGroup` takes effect depending on volume type and storage driver; it does not change permissions on the JAR baked into the image. See the [security context guide](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

When an image declares only a username, kubelet may be unable to verify whether that user is non-root without an explicit UID. Using numeric UIDs in both the image and the lesson's manifest avoids this ambiguity.

The Restricted Pod Security policy checks many requirements beyond UID. Init containers, sidecars, and ephemeral containers must all be considered, not just the Java container. `readOnlyRootFilesystem` is a helpful additional layer but is not a mandatory condition of Restricted. Refer to [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

## 5. Complete hands-on manifest

### 5.1. Sample application prerequisites

The JAR used for the example must include a web server and Spring Boot Actuator. If Spring Security is present, allow kubelet to access the exact probe endpoints used below according to the application's security design.

This exercise chooses **file-based configuration and service connectivity via DNS when needed**, so it does not require libraries calling the Kubernetes API. Do not add or enable DiscoveryClient, API-based config readers, or watcher in the JAR just to practice non-root. If the project already has those components, select a profile disabling them per the documentation of the version in use, or switch to the ServiceAccount/RBAC option in section 7.

Save the following content as a manifest in the practice environment. The Secret contains a dummy password for illustration only; never put real credentials into documentation or Git.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: nonroot-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: nonroot-demo
  namespace: nonroot-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: nonroot-demo-config
  namespace: nonroot-lab
data:
  application.yaml: |
    spring:
      application:
        name: nonroot-demo
      config:
        import: "configtree:/run/secrets/app/"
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
          show-details: never
    demo:
      message: "Application is running as a non-root user"
---
apiVersion: v1
kind: Secret
metadata:
  name: nonroot-demo-secret
  namespace: nonroot-lab
type: Opaque
stringData:
  demo.password: "lab-only-change-me"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nonroot-demo
  namespace: nonroot-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: nonroot-demo
  template:
    metadata:
      labels:
        app: nonroot-demo
    spec:
      serviceAccountName: nonroot-demo
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: nonroot-demo:nonroot
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/app-config/"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
              ephemeral-storage: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
              ephemeral-storage: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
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
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: config
              mountPath: /etc/app-config
              readOnly: true
            - name: credentials
              mountPath: /run/secrets/app
              readOnly: true
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
        - name: config
          configMap:
            name: nonroot-demo-config
            defaultMode: 0444
        - name: credentials
          secret:
            secretName: nonroot-demo-secret
            defaultMode: 0440
---
apiVersion: v1
kind: Service
metadata:
  name: nonroot-demo
  namespace: nonroot-lab
spec:
  selector:
    app: nonroot-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

In the lab, the cluster must be able to find the `nonroot-demo:nonroot` image: load the image onto the node using your local cluster's mechanism or push it to a registry and update the `image` field. Building with Docker on the host does not guarantee the image automatically appears in every cluster.

In release environments, replace the lab tag with a specific registry name and digest. CPU, RAM, storage, and probe timing numbers are illustrative values and should be tuned using actual application data.

### 5.2. Startup flow explanation

1. The runtime launches Java with UID/GID `10001` per the manifest.
2. Spring Boot reads `application.yaml` in `/etc/app-config/` via `SPRING_CONFIG_ADDITIONAL_LOCATION`.
3. The `configtree:` config maps the Secret filename `demo.password` to a property of the same name. Business logic uses this value only when matching binding or code reads that property.
4. The JVM and libraries can write temporary data to the `/tmp` volume.
5. Probes reach port `8080`; the Service exposes port `80` and forwards to the application port.

No step requires Java to write to `/app`, modify `/etc`, or call the Kubernetes API to read mounted configuration.

Port `8080` avoids depending on Linux low-port binding permissions. Permission to bind ports below `1024` also depends on capabilities and sysctls; do not treat succeeding or failing to bind a low port as the sole test for root.

Spring Boot supports dedicated health groups for liveness/readiness. In this design, HTTP checks are performed by kubelet, so `curl` does not need to be installed in the image. Do not mechanically tie transient failures of an external dependency into liveness, because restarting every Pod can worsen an outage. Refer to [Kubernetes probes in Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 6. Write permissions, volumes, and configuration

### 6.1. A read-only root filesystem still needs writable areas

`readOnlyRootFilesystem` does not make every volume read-only. The exercise intentionally keeps `/tmp` writable and mounts ConfigMap/Secret in read-only mode.

List the paths the application actually uses:

| Need | Appropriate handling |
| --- | --- |
| Temporary files of servlet container or libraries | Place in `/tmp` or a separate temporary volume |
| Standard operational logs | Write to stdout/stderr |
| Uploaded files that must survive Pod replacement | Use object storage or persistent volume per design |
| Heap dumps, JFR, disk caches | Provide a dedicated volume with size limits and access permissions |
| Java Preferences or libraries needing a home directory | Configure a valid home/cache path if used by the app |
| Dynamically updated certificates | Use an appropriate truststore provisioning mechanism; do not modify system truststore at runtime |

The Dockerfile uses home `/nonexistent` to avoid creating unnecessary directories. If a library must write under `user.home`, provide a purposeful path rather than granting write permission to the whole filesystem.

`emptyDir` is temporary storage tied to the Pod lifecycle: it can survive container restarts within the same Pod, but does not retain data when the Pod is replaced. If choosing `medium: Memory`, data consumes RAM and must be counted in the memory budget. The sample uses the default medium. See [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/).

### 6.2. fsGroup is not a container-wide chown

A volume mount can obscure a directory prepared inside the image. Thus, a `chown /data` command at build time does not guarantee a PVC mounted at `/data` will have those same permissions.

For real storage, you need to know the volume type, the driver's group support, and existing permissions. `fsGroupChangePolicy` can help with supported volumes but has no effect on every volume type; do not add it expecting to optimize `emptyDir`, ConfigMap, or Secret.

If encountering `Permission denied`, check UID, GID, supplementary groups, owner, and mode of the mounted path. Do not pick `chmod -R 777` or a root init container as a default fix.

### 6.3. ConfigMap and Secret must be readable by the real identity

The example Secret asks for mode `0440`, combined with `fsGroup` so the application reads via group permission in supported volume environments. Check actual permissions after mounting; do not merely infer from declared values. When expressing mode in JSON, use the corresponding decimal number because JSON does not support YAML-style octal notation.

Do not print Secret contents to verify permissions. Check only readability or metadata. The mount directory must have execute/traverse permission, not just read permission on the file itself.

Kubernetes can update mounted Secret data via its sync mechanism, but mounts using `subPath` do not receive automatic updates. Changed data on the filesystem also does not mean running Spring beans automatically reload. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In this lesson, ConfigMap and Secret are mounted as whole directories. To test a new configuration simply, you can update the resource and roll out the Deployment again. If in-place application updates are needed, design a refresh/reload mechanism compatible with your Spring Cloud Kubernetes version and project bean lifecycles.

## 7. When the application needs to call the Kubernetes API

Non-root still works with DiscoveryClient and API-based config readers. What changes is needing a ServiceAccount with a token and proper RBAC, while Java's UID stays the same.

For Spring Cloud Kubernetes, required permissions depend on the starter, features, and API resources accessed by the version in use. A ConfigMap reader has no reason to automatically receive Secret read permissions; discovery also does not by default require access to every resource. The [Spring Cloud Kubernetes Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html) documentation describes the relationship between client, ServiceAccount, and resource permissions.

The following example is a **separate option** for an application that only reads/watches ConfigMaps via the API in the lab namespace:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: nonroot-api-demo
  namespace: nonroot-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: nonroot-config-reader
  namespace: nonroot-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: nonroot-config-reader
  namespace: nonroot-lab
subjects:
  - kind: ServiceAccount
    name: nonroot-api-demo
    namespace: nonroot-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: nonroot-config-reader
~~~

If switching the Deployment to this option, you need to change **both fields** under `spec.template.spec`:

~~~yaml
serviceAccountName: nonroot-api-demo
automountServiceAccountToken: true
~~~

The `false` setting at the Pod level in the initial manifest takes precedence over the ServiceAccount setting. Simply creating a RoleBinding while forgetting to flip the Pod-level flag will not supply a token to the client.

Spring Cloud Kubernetes configuration must be changed accordingly to the API-reading mode; the Role above does not automatically enable a starter or a config source. The `list/watch` permissions in the example apply to ConfigMaps in the namespace and are not the minimal template for every version or read mode. Check how the client performs requests before narrowing down to individual resource names.

If enabling discovery, separately evaluate permissions for Service, Endpoint, or EndpointSlice and the resources the client actually uses. EndpointSlice belongs to the `discovery.k8s.io` API group; do not put it into ConfigMap's empty group. If deploying Configuration Watcher separately, grant permissions to the watcher's ServiceAccount, while also securing the refresh endpoint or restart flow the watcher uses.

Using only Kubernetes Service DNS and volume-based configuration can be sufficient for a simple service. The decision to use Spring Cloud Kubernetes should come from concrete needs for discovery, load balancing, or configuration updates.

## 8. Cluster verification

Assuming the manifest is saved at `nonroot-demo.yaml` and the image has been prepared for the cluster:

~~~powershell
kubectl apply -f nonroot-demo.yaml
kubectl rollout status deployment/nonroot-demo -n nonroot-lab --timeout=180s
kubectl get pods -n nonroot-lab -l app=nonroot-demo
kubectl logs -n nonroot-lab deployment/nonroot-demo
~~~

Read the logs to confirm the web server starts with no permission errors. Then check inside the container:

~~~powershell
kubectl exec -n nonroot-lab deployment/nonroot-demo -- id
kubectl exec -n nonroot-lab deployment/nonroot-demo -- cat /proc/1/status
kubectl exec -n nonroot-lab deployment/nonroot-demo -- touch /tmp/nonroot-check
kubectl exec -n nonroot-lab deployment/nonroot-demo -- rm /tmp/nonroot-check
kubectl exec -n nonroot-lab deployment/nonroot-demo -- touch /app/should-fail
kubectl exec -n nonroot-lab deployment/nonroot-demo -- ls -ln /etc/app-config/application.yaml /run/secrets/app/demo.password
kubectl exec -n nonroot-lab deployment/nonroot-demo -- sh -c 'test -r /run/secrets/app/demo.password && echo readable'
~~~

Compare the observations:

- `id` displays UID/GID `10001`.
- UID values for PID `1` in `/proc/1/status` are not `0`; `NoNewPrivs` is `1` and `CapEff` is `0` with the sample config.
- Creating/deleting a test file in `/tmp` succeeds.
- Writing to `/app` fails.
- The Secret is readable without printing its contents to the terminal.

The Dockerfile uses exec form for `ENTRYPOINT` so Java is directly PID `1`. With images using another launcher or wrapper, identify Java's exact PID before drawing conclusions from `/proc/1/status`.

Commands `id`, `sh`, `ls`, and `cat` depend on tools present in the image. With distroless, use diagnostic mechanisms permitted by the platform and ensure you inspect the application's actual process/volumes. Do not infer Java's UID from an ephemeral debug container that has its own identity.

Test probes via port-forward in one terminal:

~~~powershell
kubectl port-forward -n nonroot-lab service/nonroot-demo 8080:80
~~~

In another terminal:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8080/actuator/health/liveness
Invoke-RestMethod http://127.0.0.1:8080/actuator/health/readiness
~~~

The expected result is status `UP` once the application is ready.

To test RBAC for the API option, an operator with impersonation privileges can run:

~~~powershell
kubectl auth can-i list configmaps -n nonroot-lab --as=system:serviceaccount:nonroot-lab:nonroot-api-demo
kubectl auth can-i get secrets -n nonroot-lab --as=system:serviceaccount:nonroot-lab:nonroot-api-demo
~~~

With the RoleBinding from section 7 and no extra permissions from other bindings, the first command returns `yes` and the second returns `no`. These two commands verify API authorization; they do not prove the token was mounted or that Java successfully read the token.

## 9. Diagnosing errors at the right permission layer

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `CreateContainerConfigError` related to non-root | Image declares root or an unverifiable username | Read Pod events; declare a valid numeric UID and check final stage |
| Java cannot read JAR | File mode or directory execute/traverse permissions | Add needed read/traverse permissions at build time |
| `Permission denied` on volume path | Mismatched UID/GID, mode, or storage driver | Check actual metadata and volume policies |
| `Read-only file system` | App is writing outside allowed areas | Redirect write path to an appropriate volume |
| Cannot create temp directory | Wrong `java.io.tmpdir` or `/tmp` permissions | Check mount and size budget |
| Kubernetes API returns `403 Forbidden` | Identity authenticated but lacks permission for request | Inspect resource, API group, namespace, verb, and RoleBinding |
| Client lacks credentials or gets `401` | Token not provided, unreadable, or invalid | Check client config, token path, and automount flag |
| `ImagePullBackOff` | Image missing on node or registry unreachable | Prepare image/pull secret; do not change UID |
| Probe returns `404` or `401/403` | Wrong URL, missing Actuator, or HTTP security rules | Fix endpoint and probe access policy |
| Admission rejects Pod | Violates security policy or UID range | Read admission reason and adjust manifest to platform |

To see why container creation failed, get the exact Pod name from `kubectl get pods` and run `kubectl describe pod`. For containers that start and exit, also inspect `kubectl logs --previous` for that Pod/container if a prior run exists.

A `403` error is not fixed with `USER root`. A write error on a read-only root filesystem is likewise not solved by granting `cluster-admin`. Every permission change must match the actual operation needed.

## 10. Self-check exercise

1. Build the image and verify `Config.User` has a numeric UID/GID.
2. Run the image with a read-only root filesystem; confirm the application starts and temporary space works.
3. Deploy the Kubernetes manifest, confirm Java's UID, Secret readability, and probe status.
4. In the lab manifest, try removing the `/tmp` mount while keeping the root filesystem read-only. Observe the error path if the app needs temp files; an app that does not write temp files may still run. Restore the mount after testing.
5. Update `demo.message` in the ConfigMap, run `kubectl rollout restart deployment/nonroot-demo -n nonroot-lab`, and check that the new Pod still runs non-root.
6. Explain why the volume-reading approach does not need a ConfigMap-reading Role on the app's ServiceAccount, whereas the API-calling approach in section 7 requires RBAC.
7. List the resources and permissions to re-evaluate if adding DiscoveryClient or Configuration Watcher.

You complete the lesson when you have evidence of **Java's identity, filesystem write scope, config readability, and health probes**. At the same time, you must be able to explain why or why not to grant a Kubernetes API token to the application. This is the foundation for selecting only the Spring Cloud Kubernetes features needed for deployment.
