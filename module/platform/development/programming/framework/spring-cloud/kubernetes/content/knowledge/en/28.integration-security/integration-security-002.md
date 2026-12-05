# Restricting Automatic ServiceAccount Token Mounting When Unneeded

## 1. Context: Running in Kubernetes Does Not Automatically Mean Calling the Kubernetes API

A Spring Boot application can handle HTTP traffic, call databases, read configuration from volumes, and call a Service via DNS without authenticating to the Kubernetes API itself. If the application still receives a mounted ServiceAccount token, the process carries an extra credential even though its business logic never uses it.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Integration Security** chapter. The goal is to decide which components actually need a token when using DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, and Pod health checks.

After this lesson, you will be able to:

- Distinguish ServiceAccount identity, token, RBAC permissions, and API connectivity.
- Disable automatic token mounting in the right places in ServiceAccount and Pod templates.
- Keep the application working via DNS and mounted configuration when the API is not needed.
- Provision short-lived tokens deliberately for exception cases.
- Verify the actual Pod, access permissions, and functional flows after changes.

The deployment principle is: **only supply credentials to processes with a clear usage requirement**. This complements least-privilege RBAC authorization.

## 2. ServiceAccount, Token, RBAC, and Network Are Four Separate Concerns

Consider a Pod using the ServiceAccount catalog-app:

~~~text
Pod
  |
  +-- serviceAccountName: catalog-app
  |      Identity assigned to the Pod
  |
  +-- mounted token, if present
  |      Credential that the process can use
  |
  +-- RoleBinding / ClusterRoleBinding
  |      Permissions granted to the identity and associated groups
  |
  +-- network path to the Kubernetes API
         Ability to reach the API server
~~~

These four layers must be checked independently:

| Component | What Question Does It Answer? | What Does It Not Guarantee by Itself? |
| --- | --- | --- |
| serviceAccountName | Which ServiceAccount is the Pod bound to? | Does not prove a token exists in the filesystem |
| Token | Which credential can the client present? | Does not automatically grant permission to read resources |
| RBAC | Which actions is the identity allowed to perform? | Does not prove the client has a token or can connect |
| Network and TLS | Can the client reach and verify the server? | Does not replace authentication or authorization |

Setting automountServiceAccountToken to false does not delete the ServiceAccount, does not modify RoleBindings, and does not revoke other credentials. A client could still be configured via kubeconfig or a token provided by another mechanism.

What this reduces is Kubernetes automatically placing default credentials into the container when unnecessary. If code inside the container is compromised or accidentally reads files, having no token present removes a credential source that could be misused.

## 3. What Does Kubernetes Mount Automatically?

In modern Kubernetes, the default mechanism uses time-bound tokens via projected volumes. Kubelet obtains and refreshes the token; you should not assume that every ServiceAccount always comes with a long-lived token Secret. [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

The default volume layout typically includes:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/
    token
    ca.crt
    namespace
~~~

Token is used for authentication; ca.crt helps verify the Kubernetes API; namespace provides the Pod's namespace. These three data sources are combined in the automatically mounted volume. [ServiceAccount volume structure](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

When disabling automount, do not assume ca.crt and namespace remain at that path. If the application only needs to know its namespace, that information can be provided via the Downward API without supplying a token.

A few points to keep in mind:

- Automatic volume names typically start with kube-api-access-, though you should not check only this prefix.
- An explicitly declared projected volume may place a token at a different path.
- An admission webhook or workload identity mechanism may inject its own credential volume.
- A multi-container Pod may have different token needs across containers.

Therefore, "not seeing a file at the familiar path" is only partial evidence; you also need to inspect the post-admission PodSpec.

## 4. When Does a Spring Application Need a Token?

Before changing manifests, list the components that actually call the Kubernetes API:

| Requirement | Does the Application Process Need a Kubernetes Token? | What Must Be Checked |
| --- | --- | --- |
| Handling HTTP, calling a database, processing business logic | Not from these tasks themselves | Do any libraries or custom code call the API? |
| Calling a Service by DNS name and Service port | Not from DNS resolution/Service calls themselves | Is the HTTP client using another discovery path? |
| DiscoveryClient using Fabric8 or Kubernetes Java Client to read the API | Usually needs appropriate credentials | Resources, namespaces, and verbs required |
| DiscoveryClient calling DiscoveryServer over HTTP | Does not necessarily need a Kubernetes token in the app | The discovery server calls the API; the HTTP side has its own auth requirements |
| Spring Cloud LoadBalancer obtaining instances from the Kubernetes API | Depends on the instance-list retrieval path | Do not infer solely from the LoadBalancer name or a single config mode |
| Reading ConfigMap/Secret mounted as files by kubelet | Not from file reading itself | File read permissions and how Spring loads configuration |
| Loading or watching ConfigMap/Secret via API inside the application | Usually needed | get/list/watch permissions depending on implementation |
| Configuration Watcher running separately | Watcher needs permissions for its own work | Does the notification-receiving app re-read the API itself? |
| Kubelet calling application readiness/liveness HTTP probes | Application does not need a token just to receive probes | Does a health contributor make its own API queries? |
| Workload identity for external cloud services | Depends on provider and audience | Is a separate token projection injected? |

Spring Cloud Kubernetes provides both discovery via a Kubernetes client and discovery via an HTTP server. You must identify the exact implementation in use. [DiscoveryClient types](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

For example, a standard HTTP client calling the following address can use Kubernetes' built-in Service mechanism:

~~~text
http://inventory.sck-security-lab.svc:8080
~~~

This name uses the Pod's standard DNS search domains in a typical cluster. With custom DNS, verify the actual resolution behavior. There is no need to list Pods just to call a stable Service address. [Discovery using Service names](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-kubernetes-native.html).

Do not change the discovery path of a system that selects instances by metadata without re-evaluating routing behavior. The decision to remove the token must go hand in hand with removing or offloading the API-calling requirement.

## 5. Placing automountServiceAccountToken in the Right Spot

### 5.1. Default on the ServiceAccount

On a ServiceAccount resource, this field sits at the top level:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
  namespace: sck-security-lab
automountServiceAccountToken: false
~~~

This sets the default not to auto-mount a token for Pods using that ServiceAccount, unless a Pod declares otherwise.

### 5.2. Decision on the Pod

For a Pod, the field sits inside spec:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-example
  namespace: sck-security-lab
spec:
  serviceAccountName: catalog-app
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.com/training/catalog:1.0.0
~~~

The image in these examples is an illustrative address; replace it with the actual application image before deploying.

If both the ServiceAccount and the Pod declare automountServiceAccountToken, the Pod's value takes precedence. [Configuration precedence rules](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

| ServiceAccount Value | Pod Value | Auto-mount Token via Default Mechanism |
| --- | --- | --- |
| Not specified | Not specified | Yes |
| false | Not specified | No |
| true | false | No |
| false | true | Yes |
| false | false | No |

This table describes the standard automount mechanism. Explicitly declared tokens or tokens added by another admission webhook must be inspected separately.

### 5.3. Location in a Deployment

In a Deployment, the field must be placed under spec.template.spec:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: sck-security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      serviceAccountName: catalog-app
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.0.0
~~~

Placing it under metadata or directly under the Deployment's spec is the wrong location. For StatefulSet, DaemonSet, Job, and CronJob, you also need to locate the corresponding Pod template instead of copying the indentation mechanically.

You can set false in both the ServiceAccount and the Pod template to express both the identity's default and the workload's intent. This is not an immutable barrier: anyone with permission to edit the Pod template can still request true or declare another token projection.

## 6. Example Non-API Application: DNS and Volume Configuration

Suppose catalog:

- Receives HTTP on port 8080.
- Reads catalog.message from configuration.
- Calls inventory using a configured DNS URL.
- Does not use direct discovery, API property sources, leader election, or custom Kubernetes clients.

### 6.1. Application Configuration

Prefer including only the dependencies the application needs. If the project uses shared dependencies and still includes Spring Cloud Kubernetes, explicitly configure unused integrations to match the deployed version:

~~~yaml
spring:
  application:
    name: catalog
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
      loadbalancer:
        enabled: false
      leader:
        enabled: false
~~~

The properties above control each respective feature. They do not guarantee that every library or custom piece of code stops calling the API. [Spring Cloud Kubernetes properties appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

If the current configuration has spring.config.import pointing to the Kubernetes API, switch it to the source actually used. Do not keep the API loading path and merely disable fail-fast to mask missing credentials.

### 6.2. Illustrative Manifest Set

The following manifest creates a namespace, ServiceAccount, ConfigMap, and Deployment. Replace the example image with one containing the application configuration above. The inventory Service is assumed to already exist if testing the service-call flow:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-security-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
  namespace: sck-security-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: sck-security-lab
data:
  catalog.message: "Catalog using configuration from volume"
  inventory.base-url: "http://inventory.sck-security-lab.svc:8080"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: sck-security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      serviceAccountName: catalog-app
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/etc/catalog/"
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          volumeMounts:
            - name: catalog-settings
              mountPath: /etc/catalog
              readOnly: true
      volumes:
        - name: catalog-settings
          configMap:
            name: catalog-settings
~~~

Spring Boot configtree turns file names into configuration keys. In this example, the catalog.message file supplies the catalog.message property. Using a required source helps detect a missing configuration directory at startup. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html).

The configuration reading flow is:

~~~text
Kubelet fetches ConfigMap via Kubernetes mechanism
    -> mounts files into /etc/catalog
    -> Spring Boot reads files
    -> process does not need a token to call the API to fetch the ConfigMap
~~~

There is no RoleBinding to read ConfigMaps for catalog-app in this example. When managing a real cluster, you still need to check pre-existing permissions granted to the ServiceAccount or its groups.

POD_NAMESPACE is supplied via the Downward API, so the application knowing its namespace does not require keeping the default token volume.

### 6.3. Secrets and imagePullSecrets

A Secret can be mounted as files following the same idea: kubelet prepares the data for the Pod, and the application reads the files provided to the container. Image pulls also have kubelet use registry credentials via imagePullSecrets. [How Kubernetes uses Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Disabling token automount does not mean deleting the ServiceAccount, removing imagePullSecrets, or granting get secrets to the application. Those are separate credential paths.

Mount only the Secret keys needed into the containers that need them. Lacking an API token does not make passwords in a Secret less sensitive or prevent application code from reading the mounted files.

## 7. If the Kubernetes API Is Needed, Grant Explicit Exceptions

An application using DiscoveryClient directly cannot be turned into a credential-free application merely by setting automount to false. There are two common deployment approaches.

### 7.1. Enabling Automount for a Well-Defined Workload

You can keep false as the default on the ServiceAccount and set true in the Pod template of the workload that needs the API:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-discovery
      automountServiceAccountToken: true
~~~

This is a Deployment snippet. Create a dedicated catalog-discovery ServiceAccount and grant only the permissions needed for discovery. Inspect which containers and init containers actually receive the token volume after admission.

The exception must have a concrete justification, such as "read Services and EndpointSlices in namespace sck-security-lab to select instances." Saying "the app uses Spring Cloud" is not enough to describe the requirement.

### 7.2. Keeping Automount False and Explicitly Mounting a Token

When only one container needs the API, you can declare a projected volume and mount it only into that container. The PodSpec snippet below illustrates placing the token, CA, and namespace at the path clients commonly use:

~~~yaml
spec:
  serviceAccountName: catalog-discovery
  automountServiceAccountToken: false
  containers:
    - name: discovery-consumer
      image: registry.example.com/training/catalog:1.0.0
      volumeMounts:
        - name: api-credentials
          mountPath: /var/run/secrets/kubernetes.io/serviceaccount
          readOnly: true
  volumes:
    - name: api-credentials
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
          - configMap:
              name: kube-root-ca.crt
              items:
                - key: ca.crt
                  path: ca.crt
          - downwardAPI:
              items:
                - path: namespace
                  fieldRef:
                    apiVersion: v1
                    fieldPath: metadata.namespace
~~~

This is a PodSpec snippet to integrate into a template, not a complete Deployment. It assumes the namespace contains the kube-root-ca.crt ConfigMap and the application uses a client that reads this exact path.

Audience is omitted in the example to use the API server's default audience. If the token is intended for another system, specify an audience accepted by that receiving system. expirationSeconds is the requested lifetime; verify against API server policy and client refresh capabilities. [ServiceAccountTokenProjection](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

Projected tokens are rotated by kubelet. The client must pick up the new token; code that reads the token once and caches it permanently in memory may keep sending the old token after expiration. Test across a token rotation cycle, not just the first API call. [ServiceAccount token lifecycle](https://kubernetes.io/docs/concepts/security/service-accounts/).

Do not use subPath to pin a token file that needs to be updated. Do not copy tokens into images, ConfigMaps, or static configuration variables to bypass refresh mechanisms. Projected volumes have specific update rules that clients must respect. [Projected volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/).

If a Pod has containers that do not need a token, omit the corresponding volumeMount from those containers. Containers in the same Pod still share the same ServiceAccount; selective mounting does not create multiple identities or an absolute isolation boundary. When two components need different permissions and trust levels, consider splitting them into separate Pods with separate ServiceAccounts.

### 7.3. RBAC Must Still Be Minimal

Suppose the client has been configured to use Services and EndpointSlices for discovery in one namespace. The Role's rules section can be restricted as follows:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

This is only the rules section; a complete Role and RoleBinding to catalog-discovery in the right namespace are required. If the implementation uses Endpoints or another resource, adjust according to actual functionality. [DiscoveryClient and EndpointSlice permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not add secrets, write permissions, or cluster-wide permissions just to fix a missing-token error. A valid token solves authentication; appropriate permissions solve authorization. These two changes require separate justifications.

## 8. Configuration Watcher and Refresh-Receiving Apps May Have Different Needs

An architecture can divide responsibilities as follows:

~~~text
Configuration Watcher
  Dedicated ServiceAccount, token, and required RBAC
        |
        | Watches ConfigMap/Secret changes
        | Sends refresh notifications
        v
Catalog application
  Configuration mounted into the filesystem
  Does not read Kubernetes API directly
  Can disable token automount
~~~

Configuration Watcher supports notifications via HTTP to actuator refresh or via Spring Cloud Bus. Kubernetes updating a file does not mean Spring automatically updates running configuration objects. [Configuration Watcher mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For the refresh-receiving application to remain tokenless, you must confirm that **the entire reload process** uses only sources that do not call the Kubernetes API. If refresh triggers an API property source that is still present, the token requirement remains.

Verify the flow in order:

1. Has the new data reached the volume?
2. Does the refresh notification reach the right application?
3. Are the relevant property sources and beans actually reloaded/updated?
4. Does any post-refresh execution path call the Kubernetes API on its own?

The refresh endpoint needs appropriate application protection and network paths. A ServiceAccount token intended for the Kubernetes API does not automatically become a Spring Security credential.

Kubelet calling the application's readiness/liveness probes also does not require the application to hold an API token. If a health contributor queries Pods or the API server itself, evaluate that requirement separately from standard probes.

## 9. Post-Deployment Verification

The following commands are hands-on instructions for a test environment. They do not require reading or printing token contents.

### 9.1. Checking Declared Configuration and Actual Pods

Inspect the ServiceAccount and Deployment:

~~~bash
kubectl get serviceaccount catalog-app -n sck-security-lab -o yaml
kubectl get deployment catalog -n sck-security-lab -o yaml
~~~

Then inspect the created Pods:

~~~bash
kubectl get pods -n sck-security-lab -l app=catalog -o 'custom-columns=POD:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken'
kubectl get pods -n sck-security-lab -l app=catalog -o yaml
~~~

Expected results for the non-API example:

- Pod uses catalog-app.
- PodSpec has automountServiceAccountToken: false.
- Container app has no default token volume or other token projection.
- Volume catalog-settings is still mounted properly.
- No webhook injected unexpected credentials.

Inspect volumes, volumeMounts, initContainers, and injected containers as well. A false field in the Deployment alone does not prove the running container has no token.

### 9.2. Checking File Absence

If the test image includes sh and test:

~~~bash
kubectl exec -n sck-security-lab deployment/catalog -c app -- sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token'
~~~

Exit code 0 means the check did not find a file at that path under the current execution conditions. Exec failures, missing shell, or filesystem permission issues must not be interpreted as evidence of success.

Distroless images may not contain a shell; use an inspection method appropriate for the permitted diagnostic environment. Do not install a shell into production images just to perform this exercise.

Combine file check results with the PodSpec. Do not run cat on tokens, enable shell tracing, or log Authorization headers to prove whether a token exists.

### 9.3. Checking Identity Permissions

From an admin machine with appropriate impersonation rights, you can test a sensitive action:

~~~bash
kubectl auth can-i get secrets -n sck-security-lab --as=system:serviceaccount:sck-security-lab:catalog-app --as-group=system:serviceaccounts --as-group=system:serviceaccounts:sck-security-lab --as-group=system:authenticated
~~~

The command simulates the identity along with typical ServiceAccount groups. Results depend on overall cluster policy; if no Secret read permission was granted to the workload, the expected output is no. Errors due to the runner lacking impersonation permission must be treated as a test failure. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

This check answers about **permissions**. It does not use a token inside the container, does not prove the volume was removed, and does not prove the client can reach the API.

Even when there is no token in the application, excess permissions must still be removed if found. An identity that does not need Secret read access should not retain that permission just because the token is not currently mounted.

### 9.4. Checking Application Behavior

Execute the exact flows identified at the beginning of the lesson:

| Flow | Result to Prove |
| --- | --- |
| Startup | Application starts up and loads all required configuration |
| Configuration reading | Values from catalog-settings are used by the application |
| Calling inventory | DNS, port, and business communication work |
| Readiness/liveness | No errors triggered by an unexpected API integration |
| Configuration update, if applicable | New values take effect via the chosen mechanism |
| Log and request observation | No unnecessary Kubernetes API retries |
| Token-requiring exception | Reads intended resources and continues working across token rotation |

A successful application startup is not enough if discovery or reload is only invoked upon a request or event. Test late-triggered functionality as well.

## 10. Rolling Out Changes Without Missing Old Pods

Automatic volume mounting is decided when a Pod is created. Changing the default on a ServiceAccount does not automatically detach volumes already mounted in existing Pods.

A workflow for a specific workload:

1. Identify containers and features currently using the API.
2. Migrate or disable unnecessary API requirements.
3. Update the ServiceAccount and Pod template managed in the deployment system.
4. Create new Pods via a controlled rollout.
5. Verify actual Pods and functional flows.
6. Finalize RBAC permissions based on remaining needs.

Changing a Deployment's Pod template triggers a rollout via the Deployment mechanism. If only the ServiceAccount changed, proactively recreate Pods in the affected scope according to operational procedures.

Do not disable automount on the namespace-wide default ServiceAccount and assume every workload is compatible. For applications needing different defaults, use dedicated ServiceAccounts and roll out scope by scope.

If a feature is found to need the API, make a clear decision to keep it in the application or move it to another component. When keeping it, declare an explicit exception and minimal permissions; avoid enabling tokens broadly just to make error messages disappear.

## 11. Diagnosing Common Errors

| Symptom | Possibilities to Check | Appropriate Fix |
| --- | --- | --- |
| Token not found or in-cluster client creation fails | An API feature is still enabled | Disable unused features or provision a token for the right component |
| Error determining namespace after disabling automount | Code relies on the namespace file in the default volume | Use the Downward API or configure namespace explicitly |
| Certificate verification error | Missing/wrong CA or TLS configuration | Supply the proper CA; keep TLS verification enabled |
| HTTP 401 from API | Token missing, expired, wrong audience, or rejected | Identify token source and refresh mechanism |
| HTTP 403 from API | Subject evaluated by policy lacks sufficient permissions | Inspect identity in response/audit logs and RBAC |
| Timeout or DNS error | Network path, DNS, address, or NetworkPolicy | Check connectivity separately from authentication |
| First API call succeeds, subsequent ones fail | Client may be caching an old token | Check token rotation and client version |
| Pod still has a token despite automount false | Explicit projection, webhook, or injected container | Inspect PodSpec and credential sources |
| App runs but fails to refresh | Refresh path still needs API, or notification/file/bean not updated | Check the entire configuration update chain |

Do not claim every 403 means the ServiceAccount token is valid. A request missing a token can be treated as anonymous and then denied, depending on server configuration. Rely on the actual subject rather than just the status code.

Also do not fix missing-token errors by disabling TLS verification, embedding static tokens, or granting cluster-admin. Each symptom must be resolved at the appropriate configuration, authentication, authorization, or networking layer.

## 12. Exercise Completion Criteria

A workload is considered to have properly restricted automount when all of the following evidence is present:

- Kubernetes API call requirements for each component have been identified.
- Workloads not needing the API have false configured in both Pod template and ServiceAccount as designed.
- Newly created post-admission Pods contain no unexpected tokens in containers where tokens were removed.
- Volume configuration, DNS communication, health checks, and related update flows remain functional.
- Exceptions requiring the API have clearly justified ServiceAccounts, permissions, and token mechanisms.
- No tokens are logged or replaced arbitrarily with long-lived credentials.
- RBAC permissions are verified independently of token presence.

The target outcome is a verifiable decision: which applications do not need a token, which components need one, where the token is mounted, and which permissions allow that feature to function.
