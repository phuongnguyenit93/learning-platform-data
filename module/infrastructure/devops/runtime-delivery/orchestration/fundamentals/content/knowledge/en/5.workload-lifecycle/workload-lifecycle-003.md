# Configuring Networking, Storage, and Configuration Before Process Execution

## Why do workloads need preparation before startup?

A container can only run an application properly when external prerequisites are ready: the process must receive the right configuration, have access to required data, reach dependent services, and have sufficient resources to operate. In Kubernetes, these prerequisites are declared alongside the Pod and related resources.

Launching a workload involves more than pulling an image and running a startup command. Before the main container executes, the system must schedule the Pod onto a node, prepare the sandbox and networking, attach and mount volumes, provide configuration and Secrets, and run any init containers. Only after the required steps complete does the application container start.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this topic helps learners understand how to prepare networking, storage, and configuration so workloads run consistently across the cluster. Examples use Kubernetes to illustrate how to declare resources, coordinate initialization order, and verify dependencies before the application serves requests.

## Groups of prerequisites to prepare

Prerequisites before process execution can be grouped into three main categories:

- **Networking:** the Pod needs network connectivity, service name resolution, and reachability to endpoints the application depends on.
- **Storage:** the application needs temporary directories, mounted configuration, or persistent data provided through volumes.
- **Configuration and credentials:** the application needs to know its listening port, runtime mode, service addresses, secret keys, or login credentials.

These groups are closely linked. For example, an application needs a database password from a Secret, needs DNS resolution for the database Service, and needs a volume to write files or data. If any prerequisite is not ready, the application may fail to start or run without being able to serve requests.

~~~mermaid
flowchart TD
    Submit[Manifest submitted to API server] --> Schedule[Scheduler selects node]
    Schedule --> Prepare[Node prepares Pod sandbox]
    Prepare --> Network[CNI configures Pod networking]
    Network --> Storage[Volumes attached / mounted]
    Storage --> Config[ConfigMaps, Secrets, and env vars provided]
    Config --> Init[Init containers run sequentially]
    Init --> Main[Application container starts]
    Main --> Ready[Readiness probe confirms readiness]
    Ready --> Traffic[Pod can receive traffic via Service]
~~~

This is a conceptual model of the primary prerequisites. Exact ordering among some operations depends on volume types, runtime, network plugins, and cluster configuration. The core idea is that the application container should only start once its mandatory dependencies are prepared.

## Pod networking: the foundation for communication

### A Pod has a shared network stack

Kubernetes uses a networking model in which each Pod has its own IP address within the cluster's Pod network. Containers within the same Pod share a network namespace, so they share the same IP address and port space. They can communicate with each other over **localhost**. Because they share the port space, two containers in the same Pod cannot bind to the same IP address and port simultaneously.

Different Pods generally communicate via Pod IP addresses, though these IPs can change when Pods are recreated. Applications therefore should not hardcode another Pod's IP as a long-term service address. A Service provides a stable address and selects target Pods via a label selector. Cluster DNS lets applications call a Service by name instead of tracking individual Pod IPs.

### CNI prepares network connectivity

Container Network Interface (CNI) is the plugin interface used by the runtime or container manager to configure Pod network connectivity. The network plugin is responsible for attaching the Pod to the cluster network and provisioning settings such as interfaces, IP addresses, and routes. Depending on the implementation, the plugin may also support NetworkPolicy, inter-node routing, traffic encryption, or network observability.

When diagnosing startup networking issues, distinguish between layers:

- Pod not created or not assigned a node: check scheduling status and events.
- Pod sandbox cannot be created: check kubelet, container runtime, and CNI plugin logs.
- Pod has an IP but cannot reach a service: check routes, DNS, Service, EndpointSlice, NetworkPolicy, and firewalls.
- Pod can reach some endpoints but not others: check network policies, ports, protocols, and paths between nodes.

CNI does not decide which services an application should call. It provides baseline network connectivity for the Pod; service discovery and routing to target Pods are typically handled by Services, DNS, and other networking components.

### Service discovery and network dependencies

Suppose the `catalog` application needs to connect to a database. Instead of placing a database Pod's IP in configuration, the application should use a Service name such as **database** in the same namespace or a fully qualified DNS name such as **database.data.svc.cluster.local** if the service resides in another namespace.

A Service selects target Pods via a label selector and provides a stable address. An EndpointSlice stores the list of endpoints associated with the Service. When a database Pod is not yet ready, its endpoint may be excluded from the set of traffic-serving endpoints. This helps clients avoid sending requests to unready Pods, though it does not guarantee every query will succeed immediately after the Service is created.

Applications still need to handle cases where a dependent service is not ready, connections are refused, requests time out, or the database restarts temporarily. A single successful connection check during initialization does not guarantee connectivity will remain available. Applications need bounded retries, backoff, timeouts, and proper connection re-establishment.

### Network policies

In multi-team clusters, you should not assume every Pod needs to talk to every other Pod by default. `NetworkPolicy` can restrict ingress and egress by namespace, Pod labels, IP addresses, or ports. Enforcement of `NetworkPolicy` depends on a network plugin that supports policy enforcement.

For example, the following policy allows Pods labeled **app: catalog** to receive traffic only from Pods labeled **app: frontend** in the same namespace on TCP port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

When applying policies, verify other legitimate flows such as health checks, metrics, DNS access, and connections to dependent services. An overly restrictive policy can allow a Pod to start successfully while preventing it from functioning.

## Storage: preparing data for the Pod lifecycle

### Data lifecycle and container lifecycle

The filesystem written inside a container's writable layer is tied to the container's lifecycle. If the container is deleted and recreated, data written to this layer can be lost. Pods can also be replaced or moved across nodes. Therefore, data that must outlive the container must be placed on a volume with an appropriate lifecycle and storage mechanism.

Kubernetes provides several volume types:

- **emptyDir** creates a temporary directory when the Pod is assigned to a node. Data persists for the Pod's lifecycle and is deleted when the Pod is removed from the node. Containers in the same Pod can mount this volume to share files.
- **configMap** and **secret** inject configuration or sensitive data into a Pod as volumes.
- **persistentVolumeClaim (PVC)** requests persistent storage provisioned through a PersistentVolume.
- Other volume types integrate data from specific sources or storage systems.

For instance, an application can use `emptyDir` to share temporary files between an init container and the main container, while using a PVC for data that must persist across Pod recreations.

### PersistentVolume, PersistentVolumeClaim, and StorageClass

A **PersistentVolume (PV)** represents a storage resource provisioned in the cluster. A **PersistentVolumeClaim (PVC)** is a workload's request for storage, including capacity and access requirements. A **StorageClass** describes a class of storage and can connect to a provisioner to dynamically allocate a PV when a PVC is created.

Common provisioning flow:

1. The application team creates a PVC with the required capacity and access mode.
2. The PVC is bound to a matching existing PV, or a provisioner creates a new PV according to the StorageClass.
3. When a Pod uses the PVC, kubelet and storage components coordinate to mount the volume on the node.
4. The container sees the data at the declared mount path.

~~~mermaid
flowchart LR
    App[Workload / Pod] --> Claim[PersistentVolumeClaim]
    Claim --> Class[StorageClass]
    Class --> Provisioner[CSI provisioner]
    Provisioner --> PV[PersistentVolume]
    PV --> Backend[(Storage backend)]
    PV --> Mount[Volume mount in Pod]
~~~

A `StorageClass` enables platform teams to offer multiple storage tiers, such as performance-optimized, cost-optimized, or backup-enabled classes. StorageClass names and actual capabilities depend on the cluster infrastructure.

### Access modes and storage characteristics

A PVC can declare access modes such as:

- **ReadWriteOnce (RWO):** the volume can be mounted read-write by a single node at a time as defined by the volume type.
- **ReadOnlyMany (ROX):** the volume can be mounted read-only by multiple nodes.
- **ReadWriteMany (RWX):** the volume can be mounted read-write by multiple nodes.
- **ReadWriteOncePod (RWOP):** restricts the volume to being mounted read-write by a single Pod at a time, where supported.

Access modes describe how a volume is mounted and its usage constraints. They do not guarantee safe concurrent application writes, do not replace data locking mechanisms, and are not equivalent to replication or backups. Support for each mode depends on the CSI driver and storage backend.

When choosing storage, identify:

- Capacity and data growth rate.
- Required read/write latency and IOPS.
- Number of nodes or Pods needing simultaneous access to the same data.
- Volume expansion capabilities and how out-of-space conditions are handled.
- Reclaim policy when the PVC is deleted, such as `Retain` or `Delete`.
- Backup, restore, and data consistency verification procedures.

Do not treat a PVC as a backup. A PVC can retain data when a Pod is replaced, but if the backend fails, data is deleted, or the application writes corrupt data, separate backups and recovery procedures are still necessary.

## Configuring applications with ConfigMap and Secret

### ConfigMap for non-sensitive configuration

A ConfigMap stores non-sensitive configuration data, such as environment names, log levels, listening ports, or dependent Service names. ConfigMaps can be passed into containers via environment variables, command arguments, or volume mounts.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: shop
data:
  APP_MODE: production
  HTTP_PORT: "8080"
  DATABASE_HOST: database.data.svc.cluster.local
  LOG_LEVEL: info
~~~

Do not store passwords, tokens, private keys, or sensitive data in a ConfigMap. A ConfigMap is not a secrets store.

### Secret for credentials

A Secret stores sensitive data such as passwords, tokens, or certificates. Secrets can be exposed to containers via environment variables or volumes. Read permissions for Secrets must be restricted with RBAC; data in etcd must be protected with encryption at rest and proper governance controls.

Example illustrating a Secret using `stringData`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: shop
type: Opaque
stringData:
  username: catalog_app
  password: replace-with-value-from-secret-manager
~~~

The password value in the example is only a placeholder. In real environments, never commit real passwords to Git or public documentation; inject Secrets into the cluster through an organization-approved secrets management workflow. The **data** field of a Secret uses Base64 to represent values, but Base64 is not security encryption.

### How configuration delivery affects updates

There is a difference between configuration injected as environment variables and configuration mounted as a volume:

- Environment variable values are captured when the container starts. When a ConfigMap or Secret changes, running processes do not automatically pick up new values. Pods must be restarted or rolled out to reload them.
- Volume mounts from a ConfigMap or Secret can be updated after a delay when kubelet syncs the data. The application must still re-read the file or reload configuration to use the new values.
- Mounting a single item using **subPath** does not receive automatic updates from a ConfigMap or Secret through standard volume update mechanisms.
- Applications that do not support configuration reloading require a controlled rollout process when values change.

Therefore, when updating production configuration, determine how the application reloads configuration, the compatibility between old and new versions, and how to roll back if a change introduces errors.

## Init containers: preparing prerequisites before the main container

An init container runs before application containers in the same Pod. Init containers run sequentially: the next init container starts only after the previous one completes successfully. If an init container fails, kubelet can retry it according to the Pod's restart policy.

Init containers are suited for preparation tasks that can finish before the application starts, such as:

- Verifying that required configuration files are mounted.
- Creating directories or setting permissions on shared volumes.
- Fetching an initial data file into a temporary volume.
- Running controlled schema preparation or migration steps, provided the deployment process ensures no conflict with other application versions.
- Waiting for a dependent condition before starting the application, with appropriate timeouts and retry limits.

Example of an init container checking that configuration files and Secrets exist before the `catalog` container starts:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-check
  namespace: shop
spec:
  initContainers:
    - name: validate-inputs
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /etc/catalog/APP_MODE
          test -s /run/catalog-secret/username
          test -s /run/catalog-secret/password
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /run/catalog-secret
          readOnly: true
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:v2.1.0
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /run/catalog-secret
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
    - name: db-credentials
      secret:
        secretName: catalog-db
~~~

This example focuses on input validation. In a real application, the main container must know how to read the mounted files or pass them into its runtime configuration. Do not assume that simply mounting a Secret makes the application automatically use the password.

Init containers can share volumes with the main container, but they have their own image filesystem. To pass files generated during preparation, use a shared volume such as `emptyDir` or a PVC. Do not use an init container to wait for a service indefinitely; if a dependency is unavailable, use timeouts, bounded retries, and error messages clear enough for operators to diagnose.

## Coordinating networking, storage, and configuration in a workload

Consider the `catalog` application consisting of an API, a database, and a volume holding files generated by the application. For the API Pod to run properly, prepare:

1. A ConfigMap providing the runtime mode, HTTP port, and database Service name.
2. A Secret providing database credentials.
3. A PVC providing persistent storage if the application needs to keep files across the Pod lifecycle.
4. CNI configuring Pod network connectivity; DNS and Services to locate the database.
5. An init container checking required configuration files and Secrets.
6. The main container starting, opening its port, and connecting to the database.
7. A readiness probe verifying that the application is ready to accept traffic.

The following manifest example illustrates how a Deployment uses configuration, Secrets, and a PVC. Image names, StorageClass, health check paths, and resources must be adjusted for the actual application and infrastructure.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      initContainers:
        - name: validate-config
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              test -s /etc/catalog/APP_MODE
              test -s /run/catalog-secret/password
          volumeMounts:
            - name: config
              mountPath: /etc/catalog
              readOnly: true
            - name: credentials
              mountPath: /run/catalog-secret
              readOnly: true
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_HOST
              valueFrom:
                configMapKeyRef:
                  name: catalog-config
                  key: DATABASE_HOST
            - name: DATABASE_PASSWORD_FILE
              value: /run/catalog-secret/password
          volumeMounts:
            - name: config
              mountPath: /etc/catalog
              readOnly: true
            - name: credentials
              mountPath: /run/catalog-secret
              readOnly: true
            - name: catalog-data
              mountPath: /var/lib/catalog
          readinessProbe:
            httpGet:
              path: /ready
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
      volumes:
        - name: config
          configMap:
            name: catalog-config
        - name: credentials
          secret:
            secretName: catalog-db
        - name: catalog-data
          persistentVolumeClaim:
            claimName: catalog-data
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

In this example, the init container confirms that required files exist. The main container receives the database host from a ConfigMap, reads the password from a Secret file, and writes data to the PVC. The Service provides a stable name for API clients. The readiness probe should succeed only when the application can genuinely serve requests according to chosen criteria.

The example uses one replica and the **Recreate** strategy to illustrate a `ReadWriteOnce` volume, avoiding creating a new Pod while the Deployment's old Pod is still running during an update. If scaling up replicas, you cannot assume multiple Pods across multiple nodes can safely mount and write to that volume simultaneously. Choose an appropriate storage backend and access mode, or design the application with its own data model. For applications requiring rolling updates and multiple replicas accessing shared data, select the right storage architecture and controller instead of merely increasing replicas on an RWO PVC.

## Preparation sequence and checkpoints

When a Pod fails to start, checking layer by layer helps identify which preparation step failed:

| Stage | What to confirm | Indicators or tools |
| --- | --- | --- |
| Scheduling | Is there a node meeting requests and constraints? | Pod Pending, `FailedScheduling` event |
| Pod sandbox and network | Did the runtime create the sandbox and CNI configure networking? | Pod events, kubelet and CNI logs |
| Volume | Is the PVC bound and can the volume attach/mount? | PVC Pending, `FailedMount` event, CSI status |
| Configuration and Secret | Are resource names, keys, and read permissions valid? | `CreateContainerConfigError`, mount errors, Pod description |
| Init container | Did preparation tasks complete? | `Init:Error`, `Init:CrashLoopBackOff`, init container logs |
| Main container | Are image, command, resources, and dependencies valid? | `ImagePullBackOff`, `CrashLoopBackOff`, application logs |
| Readiness | Is the application passing health checks? | Pod Running but not Ready, probe failures |

Common commands:

~~~bash
kubectl get pod -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Check PVC and bind status
kubectl get pvc -n shop
kubectl describe pvc catalog-data -n shop

# View init container logs
kubectl logs <pod-name> -n shop -c validate-config

# View application container logs
kubectl logs <pod-name> -n shop -c catalog

# Check Service and endpoints
kubectl get service,endpointslices -n shop
~~~

Common scenarios:

- **FailedScheduling:** the Pod has not been assigned a node; inspect requests, node selectors, affinity, taints, and available resources.
- **FailedMount:** the volume cannot be mounted; inspect PVC, PV, StorageClass, CSI driver, access modes, and events.
- **CreateContainerConfigError:** a referenced ConfigMap, Secret, or key may be missing; verify names and namespaces.
- **Init:CrashLoopBackOff:** the init container is repeatedly failing; inspect its logs and verify the conditions it checks.
- **Pod Running but 0/1 Ready:** the process may be running, but the readiness probe has not succeeded; check the health endpoint, port, configuration, and dependencies.
- **Application cannot resolve database name:** check DNS, Service name, namespace, EndpointSlice, and network policies.

Status provides only the initial signal. Combine events, logs, resource state, and metrics to find the root cause.

## Principles to maintain when preparing workloads

- Store non-sensitive configuration in ConfigMaps and credentials in Secrets; restrict read access to Secrets.
- Place temporary data in `emptyDir` and data needing persistence on persistent storage with appropriate policies.
- Use Services and DNS instead of fixed Pod IP addresses; design applications to tolerate transient connection disruptions.
- Choose StorageClass, access mode, capacity, and reclaim policy based on data requirements.
- Use init containers for preparation steps with clear termination conditions; configure timeouts and diagnosable error handling.
- Verify NetworkPolicies along with required flows such as DNS, health checks, and connections to dependent services.
- Use readiness probes so Pods only enter service when the application is genuinely ready.
- Test both normal startup paths and failure scenarios such as missing configuration, lost connectivity, unbound PVCs, and slow-starting dependencies.

A workload operates reliably only when its processes have the required configuration, data, and connectivity. Kubernetes provides objects and mechanisms to prepare those conditions before the main container runs. Understanding the roles of CNI, Services, volumes, ConfigMaps, Secrets, and init containers helps operators build startup workflows that are predictable, testable, and recoverable on failure.
