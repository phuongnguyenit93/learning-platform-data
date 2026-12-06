# Kubeconfig Structure: cluster, user, context, and default namespace

Imagine a DevOps engineer using the same laptop to check an application across two Kubernetes clusters: **staging** for testing and **production** serving customers. The command `kubectl get pods` is very short, but it is only useful when we can answer these questions:

- Which **API server** is `kubectl` sending the request to?
- Which **identity and authentication credentials** does that request use?
- If `-n` is omitted, which **namespace** is the command operating in?
- Does switching from staging to production change access permissions and operational scope?

**Kubeconfig** is the client-side configuration that answers those questions. It pairs cluster connection details, user authentication credentials, and context selection so `kubectl` knows where to send Kubernetes API requests and under which identity. Understanding kubeconfig structure is a crucial step in the **kubectl and kubeconfig** chapter, before deploying Deployments, Services, inspecting networking, storage, scheduling, RBAC, autoscaling, monitoring, and troubleshooting workloads based on the desired-state principle.

> **Key takeaway:** `cluster` describes the **connection target**; `user` describes **how to authenticate**; `context` binds a cluster, user, and namespace together; `current-context` specifies the context selected by default for sessions using that kubeconfig.

## 1. What kubeconfig is and is not

Kubeconfig is typically a YAML file with `apiVersion: v1` and `kind: Config`. `kubectl`, along with tools built on Kubernetes client libraries, can use this configuration to connect to and authenticate with an API server.

A configuration can contain **multiple** clusters, users, and contexts. This allows using a single toolset to work across multiple environments without changing server URLs, certificates, and namespaces in every command.

Kubeconfig is **not**:

- A Pod, Deployment, or Service object created inside a cluster with `kubectl apply`.
- A database storing RBAC permissions: permissions are determined from the authenticated identity and policies on the API server side.
- A configuration backup of the entire control plane.
- Proof that the connection to the cluster is currently active: commands like `kubectl config get-contexts` may only read local configuration.

Usually kubeconfig resides at `~/.kube/config`. This is a conventional path, not mandatory: you can choose another file via `--kubeconfig` or the `KUBECONFIG` environment variable.

### 1.1. Path of a kubectl command

~~~mermaid
flowchart TD
    A["kubectl get pods"] --> B["Load kubeconfig and command flags"]
    B --> C["Select current-context<br/>or --context"]
    C --> D["context.cluster → API server config"]
    C --> E["context.user → authentication credentials"]
    C --> F["context.namespace → default namespace"]
    D --> G["Send HTTPS request to kube-apiserver"]
    E --> G
    F --> G
    G --> H["API server authenticates<br/>and checks RBAC"]
    H --> I["Return result or error code"]
~~~

In the diagram, command-line flags can override default selections. For **cluster-scoped** resources such as Node or Namespace, the namespace parameter does not determine the scope of that resource.

## 2. Four concepts to distinguish

| Component | Location in kubeconfig | Question resolved | Example |
| --- | --- | --- | --- |
| **Cluster** | `clusters` list | Which API server to connect to and how to trust its TLS certificate? | `staging-cluster` |
| **User** | `users` list | Which certificate, token, or plugin does the client use to authenticate? | `staging-operator` |
| **Context** | `contexts` list | Which cluster pairs with which user and default namespace? | `staging-shop` |
| **Current context** | `current-context` field | Which context is selected by default when `--context` is absent? | `staging-shop` |

**Namespace** is not an independent object list in kubeconfig; it is an optional value at `contexts[].context.namespace`. Actual namespaces exist on the cluster side and are managed by the API server; writing a namespace name into kubeconfig **does not automatically create the namespace**.

The names of cluster, user, and context on the left of `name` entries are **aliases in the client configuration**. For example, `user: staging-operator` is not necessarily a `User` object in Kubernetes: Kubernetes does not have a standard `User` API kind that you create with a simple manifest. The actual identity the API server receives depends on certificates, tokens, OIDC, auth plugins, or other authentication mechanisms.

### 2.1. The "three arrows" mental model

~~~text
current-context: staging-shop
                    |
                    v
contexts[name=staging-shop]
    |                  |                   |
    v                  v                   v
cluster:            user:              namespace:
staging-cluster     staging-operator   shop-staging
    |                  |                   |
    v                  v                   v
API server + TLS    credentials        default scope
~~~

**A context is only a mapping.** It does not create a cluster, does not create an account, and does not grant permissions. You can create multiple contexts using the **same cluster** with different users or namespaces; conversely, you can use the same user alias across multiple contexts if the authentication mechanism is compatible.

## 3. Reading a complete kubeconfig file

This is an **illustrative example** with fictitious hostnames and certificate paths. It uses two authentication methods so learners can clearly see the difference; **it cannot connect to a real cluster unless configured with valid details**.

~~~yaml
apiVersion: v1
kind: Config
preferences: {}

clusters:
  - name: staging-cluster
    cluster:
      server: https://api.staging.example.invalid:6443
      certificate-authority: /path/to/staging-ca.crt
  - name: production-cluster
    cluster:
      server: https://api.production.example.invalid:6443
      certificate-authority: /path/to/production-ca.crt

users:
  - name: staging-operator
    user:
      client-certificate: /path/to/staging-client.crt
      client-key: /path/to/staging-client.key
  - name: production-operator
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: /path/to/trusted-auth-plugin
        interactiveMode: Never
        provideClusterInfo: false

contexts:
  - name: staging-shop
    context:
      cluster: staging-cluster
      user: staging-operator
      namespace: shop-staging
  - name: production-shop
    context:
      cluster: production-cluster
      user: production-operator
      namespace: shop-production

current-context: staging-shop
~~~

Based on the example above, when running:

~~~bash
kubectl get pods
~~~

`kubectl` looks up `current-context: staging-shop`, retrieves cluster alias `staging-cluster`, uses `staging-operator` to authenticate, and if the command operates on namespaced resources, uses `shop-staging` by default. The API server can still deny the request if the account is not allowed to `list pods` or if the namespace does not exist.

### 3.1. How to read the cluster field

~~~yaml
- name: staging-cluster
  cluster:
    server: https://api.staging.example.invalid:6443
    certificate-authority: /path/to/staging-ca.crt
~~~

- `name`: alias used by contexts to reference this cluster. It can differ from the cluster name in a cloud service.
- `server`: URL of the Kubernetes API server, usually HTTPS, possibly behind a load balancer or managed endpoint.
- `certificate-authority`: path to the CA certificate the client uses to verify the API server's certificate.
- `certificate-authority-data`: an alternative option containing base64-encoded CA data directly inside kubeconfig; it still represents certificate data, not a password.
- `tls-server-name`: may appear when specifying the TLS name used to verify the server certificate in special cases.

The CA certificate helps the client know it is talking to a trusted API server. **Do not enable `insecure-skip-tls-verify: true` to bypass certificate errors** in normal operations: doing so skips critical TLS verification. Fix the CA, endpoint, or server name properly.

When certificate/key values use file paths, kubeconfig can reference relative paths relative to the kubeconfig file's location. If you move the configuration to another machine without bringing the corresponding certificate/key files, authentication or TLS verification will fail.

### 3.2. How to read the user field

~~~yaml
- name: staging-operator
  user:
    client-certificate: /path/to/staging-client.crt
    client-key: /path/to/staging-client.key
~~~

`client-certificate` and `client-key` provide the client's certificate and private key. The API server verifies the authenticated identity according to the corresponding PKI/authentication configuration, then applies authorization policies.

Other configuration forms you may encounter:

| Mechanism | Common fields | Practical notes |
| --- | --- | --- |
| Client certificate | `client-certificate`, `client-key` or embedded `*-data` | Keep the **private key** secret; certificates have an expiration |
| Bearer token | `token` or other token-issuing mechanisms | Tokens can expire or be revoked; do not put them in logs or repositories |
| External exec plugin | `user.exec.command`, `args`, `env` | Plugin is invoked to fetch dynamic credentials; use only trusted plugins |
| Integrated cloud/OIDC mechanisms | Usually via `exec` or provider login tools | Flow and credential lifetime depend on the provider |

**Exec plugins are executable code:** a kubeconfig received from an untrusted source may contain `users[].user.exec.command`, causing the client tool to run a program on your machine. Therefore, inspect kubeconfig contents before use, only run plugins provided by trusted organizations or vendors, and protect your development environment.

The name `production-operator` in `users[].name` **does not by itself prove** that the authenticated identity carries that name. You can verify the identity determined by the API server using commands like `kubectl auth whoami` on supported cluster/client versions, or through appropriate authentication info and audit logs.

### 3.3. How to read the context field

~~~yaml
- name: staging-shop
  context:
    cluster: staging-cluster
    user: staging-operator
    namespace: shop-staging
~~~

A context is a **three-way binding**. `cluster` and `user` must reference corresponding aliases in kubeconfig; `namespace` is optional.

If you remove only the `namespace: shop-staging` line in the context, commands using namespaced resources will default to the namespace named **`default`**, unless overridden on the command line. This does not delete the `shop-staging` namespace and does not move data between namespaces.

Avoid overly ambiguous context names like `dev` when multiple organizations or regions exist. Clear naming conventions, such as `company-staging-eu-team-a`, help reduce the risk of operating on the wrong environment. Recognizable names are only a supporting safeguard; operators must still verify the context before major changes.

### 3.4. How to read current-context

~~~yaml
current-context: staging-shop
~~~

This is the **default selected context name**. If you run `kubectl config use-context production-shop`, this value is updated to `production-shop` in the saved configuration. It does not directly modify the `server`, `user`, or `namespace` of either context.

If `current-context` is empty or references a context name not present in the loaded configuration, API commands lack sufficient information to select a valid context. This error is distinct from `403 Forbidden` caused by RBAC after connecting.

## 4. Where does the default namespace live?

A namespace is a resource organization scope inside **a single cluster**. For example, two namespaces `shop-staging` and `shop-production` can both contain a Deployment named `web` without a namespace-level naming conflict. Not all resource types are namespaced; Node, Namespace, PersistentVolume, and StorageClass are examples of **cluster-scoped** resources.

Kubeconfig specifies the **context's default namespace**; `kubectl` uses it when a command requires a namespace and the operator has not specified one explicitly.

### 4.1. Namespace precedence order

For a command operating on **namespaced resources**:

1. `-n NAMESPACE_NAME` or `--namespace=NAMESPACE_NAME` on the **current command** has the highest priority.
2. If no namespace flag is provided, `contexts[].context.namespace` of the selected context is used.
3. If the context does not have a `namespace` field, the namespace named `default` is used by default.

Example with context `staging-shop` selected and namespace `shop-staging`:

| Command | Pod lookup scope | Modifies kubeconfig? |
| --- | --- | --- |
| `kubectl get pods` | `shop-staging` | No |
| `kubectl -n shop-production get pods` | `shop-production` in the **current cluster** | No |
| `kubectl --namespace=default get pods` | `default` in the current cluster | No |
| `kubectl get pods -A` | Namespaces the identity can list in the current cluster | No |
| `kubectl get nodes` | Nodes of the current cluster; Nodes do not belong to a namespace | No |

Note that `-A`/`--all-namespaces` requests viewing resources across multiple namespaces, requiring corresponding permissions; it does not create a new context. When using `-A`, do not simultaneously request a specific namespace.

### 4.2. The namespace name in context is not an access permit

For example, changing the context's namespace from `shop-staging` to `kube-system` only makes some commands query `kube-system` by default. The API server still enforces RBAC. If the identity is not permitted to read Secrets in `kube-system`, the request will be denied even though kubeconfig points to that namespace.

Another distinction: **the namespace in kubeconfig does not change the DNS namespace of running Pods**. The DNS search suffix inside a Pod is determined by the Pod's network/DNS configuration and the namespace where the Pod was created, not by the context on the workstation running `kubectl`.

## 5. Identifying which kubeconfig kubectl is loading

Before analyzing the context, you need to know **which file is being loaded**. By standard usage:

| Specification method | Meaning |
| --- | --- |
| `kubectl --kubeconfig=/path/to/config.yaml ...` | Uses the exact file specified for that command |
| `KUBECONFIG` environment variable | Loads a list of files using the OS separator syntax and merges them per kubeconfig rules |
| Neither of the above | Uses the default path `~/.kube/config` |

Example on a Unix shell:

~~~bash
echo "$KUBECONFIG"
ls -l ~/.kube/config
kubectl config current-context
kubectl config get-contexts
~~~

On PowerShell, check the environment variable with:

~~~powershell
$env:KUBECONFIG
kubectl config current-context
kubectl config get-contexts
~~~

You do not need to print the entire kubeconfig containing credentials to check the context.

### 5.1. When KUBECONFIG contains multiple files

On Linux/macOS, the file list in `KUBECONFIG` is usually separated by a **colon** (`:`), whereas on Windows it is separated by a **semicolon** (`;`).

~~~bash
# Illustrative example on Linux/macOS
export KUBECONFIG="$HOME/.kube/staging.yaml:$HOME/.kube/production.yaml"
kubectl config get-contexts
~~~

~~~powershell
# Illustrative example on Windows PowerShell
$env:KUBECONFIG = 'C:\Users\Alice\.kube\staging.yaml;C:\Users\Alice\.kube\production.yaml'
kubectl config get-contexts
~~~

When merging multiple kubeconfigs, the configuration uses the **first value encountered for duplicate keys** in file order (detailed rules also apply to maps, contexts, and selected values). Do not expect later files to "completely overwrite" earlier files' information. If two files both define a `staging` context pointing to different clusters, unexpected results can occur.

**Best practice:** name clusters/users/contexts distinctly by environment and inspect the merged result with `kubectl config get-contexts` and `kubectl config view`. When modifying configuration, always identify which source file will be written to, especially when `KUBECONFIG` points to multiple files.

## 6. Safe configuration inspection commands

### 6.1. Listing contexts and reading the active context

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
~~~

Example `get-contexts` table:

~~~text
CURRENT   NAME              CLUSTER              AUTHINFO              NAMESPACE
*         staging-shop      staging-cluster      staging-operator      shop-staging
          production-shop   production-cluster   production-operator   shop-production
~~~

Columns:

- `CURRENT` has an `*` before the currently selected context.
- `NAME` is the context alias.
- `CLUSTER` and `AUTHINFO` are the aliases referenced by the context.
- `NAMESPACE` is the default namespace if declared; an empty column usually means fallback to `default`.

`kubectl config view --minify` displays the portion of the configuration relevant to the selected context, useful when checking the endpoint and config bindings. This command still **reads local kubeconfig**; it does not confirm whether the API server is responding.

### 6.2. Extracting a specific value with JSONPath

~~~bash
kubectl config view --minify -o jsonpath='{.current-context}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.cluster}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.user}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
~~~

With `--minify`, only configuration related to the current context is kept, so the corresponding elements appear at the first position of their lists. If `namespace` is not declared, the JSONPath command reading `namespace` may return an **empty string**; in that case, the effective namespace for regular namespaced commands is `default`.

When you need to view the whole configuration, use:

~~~bash
kubectl config view
~~~

**Warning on sensitive data:** avoid putting `kubectl config view --raw` or `--flatten` output containing authentication data into tickets, terminal logs, screenshots, or Git repositories. Depending on command flags and source data, these outputs can expose tokens, private keys, or embedded certificate data. Restrict access, treat them as secrets, and redact sensitive details before sharing.

## 7. Switching context and namespace intentionally

### 7.1. Switching the default context

~~~bash
kubectl config get-contexts
kubectl config use-context staging-shop
kubectl config current-context
~~~

`use-context` changes the `current-context` value saved in kubeconfig. Subsequent `kubectl` commands without `--context` will use the new context. If you are working across multiple clusters in multiple terminals simultaneously, this is why you must verify the context before resource-modifying operations.

For a one-off command, use `--context` instead of changing the default:

~~~bash
kubectl --context=production-shop get namespaces
kubectl --context=staging-shop get deployments -n shop-staging
~~~

These two commands **do not modify `current-context`**. They only select the context for each execution. `kubectl --context=production-shop -n shop-staging get deployments` means querying the `shop-staging` namespace **on `production-cluster`** in the example; the `-n` flag does not switch the cluster. This is an easy operational mistake to make if you confuse namespace with environment.

### 7.2. Changing the default namespace of the current context

~~~bash
kubectl config current-context
kubectl config set-context --current --namespace=shop-staging
kubectl config get-contexts
~~~

`config set-context --current --namespace=...` updates the namespace field of the **currently selected context in kubeconfig**. This command does not create the namespace, does not change identity, and does not modify running Pods.

If you only need a temporary check in another namespace, prefer:

~~~bash
kubectl -n shop-production get pods
~~~

Using `-n` avoids leaving behind a default change that causes surprises in the next command.

### 7.3. Creating a new context with the same cluster and user

Assuming `staging-cluster` and `staging-operator` already exist in kubeconfig, we can create a dedicated context for the `shop-qa` namespace:

~~~bash
kubectl config set-context staging-shop-qa \
  --cluster=staging-cluster \
  --user=staging-operator \
  --namespace=shop-qa
kubectl config get-contexts
~~~

This is a Unix shell syntax example; in PowerShell you can write the same command on **one line**:

~~~powershell
kubectl config set-context staging-shop-qa --cluster=staging-cluster --user=staging-operator --namespace=shop-qa
~~~

The command only modifies client configuration; it does not create the `shop-qa` namespace and does not grant permissions to `staging-operator`. Only use this context to call the API once the namespace and access permissions have been prepared.

### 7.4. Focused checks before write commands

Before commands that can modify the cluster such as `apply`, `delete`, `scale`, or `rollout restart`, confirm:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
kubectl get namespace shop-staging
kubectl auth can-i create deployments -n shop-staging
~~~

`kubectl get namespace` and `kubectl auth can-i` are commands that **call the API server**, so they may fail due to network, certificates, credentials, or RBAC; this makes them useful verification checks before deployment. Remember that `can-i` only evaluates permissions based on the described request attributes and information, and does not guarantee that all admission webhooks or other policies will allow the actual operation.

## 8. Standalone practice lab: inspect and edit a sample kubeconfig

Objective: observe the cluster–user–context–namespace relationship and change the context **in a separate test file** so it does not affect your active configuration. This section only requires the `kubectl` tool; **no real cluster is needed** to run the `kubectl config` commands below.

### 8.1. Create the test kubeconfig file

Create a file `kubeconfig-lab.yaml` with the following content:

~~~yaml
apiVersion: v1
kind: Config
preferences: {}
clusters:
  - name: lab-east
    cluster:
      server: https://east.example.invalid:6443
  - name: lab-west
    cluster:
      server: https://west.example.invalid:6443
users:
  - name: lab-reader
    user:
      token: DUMMY-NOT-A-REAL-TOKEN
contexts:
  - name: lab-east-dev
    context:
      cluster: lab-east
      user: lab-reader
      namespace: dev
  - name: lab-east-qa
    context:
      cluster: lab-east
      user: lab-reader
      namespace: qa
  - name: lab-west-dev
    context:
      cluster: lab-west
      user: lab-reader
      namespace: dev
current-context: lab-east-dev
~~~

The `example.invalid` addresses and token are **dummy data** for reading the structure, not usable endpoints or credentials. This lab intentionally omits CA configuration because no API connection is made; when using a real cluster, you must configure proper TLS trust. Do not run `kubectl get pods` against this file expecting a real connection. `users[].user.token` is used in the example for easy recognition; production environments should use secure authentication workflows and proper token lifecycles.

### 8.2. Inspect the three contexts

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
kubectl --kubeconfig=./kubeconfig-lab.yaml config view --minify
~~~

Expected observations:

1. There are three contexts: `lab-east-dev`, `lab-east-qa`, `lab-west-dev`.
2. The `*` mark is on `lab-east-dev`.
3. `lab-east-dev` and `lab-east-qa` use the **same** cluster/user but different namespaces.
4. `lab-east-dev` and `lab-west-dev` have the **same** namespace named `dev` but are **two different clusters**.

### 8.3. Switch context and change namespace in the lab file

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config use-context lab-west-dev
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
kubectl --kubeconfig=./kubeconfig-lab.yaml config set-context --current --namespace=qa
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts
~~~

You should observe:

- `current-context` changes to `lab-west-dev`.
- After `set-context --current --namespace=qa`, context `lab-west-dev` has default namespace `qa`.
- The alias remains `lab-west-dev`: **a context name does not have to accurately reflect its current namespace**. This is why clear naming and reviewing configuration after changes are important.
- Contexts `lab-east-dev` and `lab-east-qa` keep their bindings unchanged if not modified.

### 8.4. Distinguish saved context from per-command override

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts lab-east-qa
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
~~~

The first command reads information for a specific context, while the second shows `current-context` **saved in the file**. These `kubectl config` commands do not call the API and do not simulate overriding with `--context` in an API call.

In an environment with a real cluster and read permissions, the override syntax could be (replace `staging-shop` and the namespace with verified values from a real kubeconfig):

~~~bash
kubectl --context=staging-shop -n shop-staging get pods
kubectl config current-context
~~~

The first command selects the context and namespace **only for that API call**; the second still prints the `current-context` value saved in the active kubeconfig. For the offline lab, stop at the `config get-contexts` inspection step: do not try connecting to the fake API and interpret a connection error as a kubeconfig structure error.

**There is no need** to use `delete-context` commands or delete your real kubeconfig for this exercise. Afterward, `kubeconfig-lab.yaml` contains dummy data and can be kept for reference or deleted with local file management tools when no longer needed.

## 9. Differences between kubeconfig, authentication, and RBAC errors

A failed `kubectl get pods` command can have many causes at different layers. Before fixing it, determine **at which step the error occurs**:

~~~mermaid
flowchart TD
    A["kubectl calls API"] --> B{"Able to read kubeconfig<br/>and select context?"}
    B -->|No| C["Check file, alias, current-context"]
    B -->|Yes| D{"HTTPS connection to<br/>API server?"}
    D -->|No| E["server URL, DNS, firewall, proxy, TLS CA"]
    D -->|Yes| F{"Authentication valid?"}
    F -->|No - 401| G["expired token/cert, exec plugin, IAM/OIDC"]
    F -->|Yes| H{"RBAC allowed?"}
    H -->|No - 403| I["Role/ClusterRole, binding, namespace"]
    H -->|Yes| J["Query resource and namespace"]
~~~

| Common symptom | Possible meaning | First check |
| --- | --- | --- |
| `current-context is not set` or context does not exist | No valid context selected | `kubectl config get-contexts` and `current-context` |
| `no configuration has been provided` | No usable configuration loaded | `--kubeconfig`, `KUBECONFIG`, `~/.kube/config` |
| `connection refused`, `i/o timeout` | Endpoint unreachable or API server not responding | `clusters[].cluster.server`, network/VPN, firewall, API server status |
| `x509: certificate signed by unknown authority` | API server TLS certificate chain not trusted | CA, endpoint, and server certificate; do not disable TLS verification |
| `Unauthorized` or HTTP `401` | Credentials missing, invalid, or expired | Token, client cert, exec login, clock sync |
| `Forbidden` or HTTP `403` | Identity was recognized, but request is not permitted; possibly authorizer/policy | `kubectl auth can-i`, bindings, namespace, audit |
| `namespaces "X" not found` or Pod not visible | Wrong namespace or resource name; sometimes querying wrong cluster | Context, namespace, `kubectl get ns`, `-n` |
| Auth plugin error | `exec` command missing or did not return valid credential | Binary name/path, plugin version, login, and execute permissions |

Note that HTTP codes and messages can be wrapped inside client or proxy errors; read the full message and identify where it originated. On IAM/cloud-provider managed clusters, some authentication errors may appear as provider-specific messages.

### 9.1. Workflow to isolate a failing get pods command

1. **Read local configuration:** `kubectl config current-context`, `get-contexts`, `view --minify`. Confirm cluster alias, server, user alias, and namespace.
2. **Check API connectivity:** `kubectl --request-timeout=10s cluster-info` or an appropriate read command. If there is a DNS/TLS/timeout error, do not speculate about RBAC yet.
3. **Check authentication:** if HTTP 401 or an auth plugin fails, verify the login mechanism and token/certificate expiration following the provided procedure.
4. **Check permissions:** `kubectl auth can-i list pods -n NAMESPACE_NAME`, while ensuring the right context is used. A `no` result usually requires RBAC/IAM handling by an authorized administrator.
5. **Check resource and namespace:** `kubectl -n NAMESPACE_NAME get pods`, `kubectl get namespace NAMESPACE_NAME`. A nonexistent namespace is different from an empty namespace.

Do not use a kubeconfig with `cluster-admin` privileges just to "run a quick test" when only `get/list` permissions are needed. Least privilege limits damage if a wrong context is selected or credentials are leaked.

## 10. Managing kubeconfig securely in operations

Kubeconfig is often a **sensitive asset**: it may contain tokens, client keys, certificate data, credential paths, or executable auth plugin commands. Follow these principles:

### 10.1. Protecting authentication data

- Never commit kubeconfig containing credentials to Git, and never post full contents to public chats, issue trackers, or shared documents.
- Restrict file read permissions. On Unix, you can use `chmod 600 ~/.kube/config` for personal files if consistent with system policy; on Windows, manage ACLs appropriately.
- Use short-lived tokens, exec/OIDC/cloud IAM mechanisms, or certificates with proper issuance/revocation workflows when the infrastructure supports them.
- Do not share an admin-privileged kubeconfig for team convenience; use individual identities and role-based RBAC.
- Upon offboarding, device loss, or credential exposure, revoke/rotate the actual credentials; merely deleting the kubeconfig file **does not** invalidate already-issued tokens or certificates.

### 10.2. Carefully inspect kubeconfig from external sources

Before using a new file, check at least:

1. Does `clusters[].cluster.server` point to your organization's proper API server?
2. Does `certificate-authority` or `certificate-authority-data` come from a trusted source?
3. Does `users[].user.exec.command` invoke any unexpected program?
4. Does the file contain tokens or private keys that need protection?
5. Is the default context pointing to production or a cluster different from what you expect?

Do not run `kubectl` with an untrusted kubeconfig before reviewing it: exec plugins can be invoked while initializing the client and fetching credentials.

### 10.3. Rules before modifying workloads

Example operation updating a Deployment that could affect users:

~~~bash
kubectl config current-context
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
kubectl --context=staging-shop -n shop-staging get deployment web
kubectl --context=staging-shop -n shop-staging rollout status deployment/web
~~~

Confirm the context and namespace explicitly in critical operations; before running `apply` or `delete`, review the diff or change plan per your team's process. Choosing the right context is only the initial precondition; you must also check workload status, permissions, and user impact.

## 11. Connection to Pod, Deployment, Service, and upcoming lessons

Kubeconfig selection appears in nearly every Kubernetes operation:

- **Deploying workloads:** `kubectl apply -f deployment.yaml` creates or modifies resources in the **effective cluster and namespace**. Manifests with their own `metadata.namespace` can affect namespace selection, so read the manifest and resolve namespace conflicts explicitly.
- **Observation:** `kubectl get pods` only lists Pods in the selected namespace; you may see "No resources found" even though Pods exist in another namespace.
- **Service and DNS:** A namespaced Service's internal DNS name depends on the namespace where the **Service actually exists**, not the default namespace on your laptop.
- **Scheduling:** Nodes are cluster-scoped; `kubectl get nodes` does not use the context's namespace to filter nodes.
- **Storage:** PVCs are namespaced, whereas PersistentVolumes and StorageClasses are cluster-scoped. The wrong namespace can prevent a Pod from seeing the PVC it needs to mount.
- **RBAC:** permissions can be scoped per namespace or cluster-wide. Switching contexts only changes how the client sends identity/scope; it does not grant permissions.
- **Autoscaling:** HPA is namespaced and targets a scale target within the namespace. Checking the wrong namespace makes the HPA or target Deployment appear to have "disappeared."

### Common pitfall: manifest containing metadata.namespace

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: shop-production
spec:
  # ... spec omitted in example
~~~

This is only an **illustrative YAML snippet**, not a complete Deployment ready to apply. It shows that the resource declares namespace `shop-production`, independent of the context name. When using `kubectl -n` while the manifest specifies a different namespace, command behavior/validation depends on the operation and version; Kubernetes commonly detects namespace conflicts on manifest read/write operations. **Safety rule:** do not expect a flag to silently override a namespace already present in the file; align the namespace in both the manifest and command before deploying.

## 12. Self-assessment exercises

1. In kubeconfig, how do `clusters[].cluster.server`, `users[].user`, and `contexts[].context` differ in responsibility? Why does a context need to reference both a cluster and a user?
2. Context `team-a` points to `cluster-x`, user `readonly`, namespace `dev`. Which cluster and namespace will `kubectl -n qa get pods` query? Does it change the context's namespace?
3. Two contexts `dev-a` and `dev-b` share the same cluster/user but have different namespaces. Can we conclude they are two different clusters? Why or why not?
4. You run `kubectl get pods` and receive "No resources found". List four verification steps covering context, namespace, RBAC, and Pod existence before concluding the cluster is empty.
5. When no namespace is declared in a context, what is the default namespace? Is `kubectl get nodes` restricted by this namespace?
6. A kubeconfig downloaded from the Internet has `user.exec.command` running an unfamiliar binary. How should you handle it, and why is `kubectl config view --raw` unsuitable for pasting into a public channel?
7. Compare `kubectl config use-context production-shop` and `kubectl --context=production-shop get pods` regarding their effect on configuration saved on disk.
8. An engineer sets the default namespace to `kube-system` yet still receives `Forbidden` when querying Secrets. Why does changing the namespace not solve this error?
9. When `KUBECONFIG` points to multiple files with duplicate context names, what must be checked to avoid selecting the wrong cluster?
10. Why must `x509: certificate signed by unknown authority` be diagnosed at the TLS layer rather than by editing a RoleBinding?

### Reference answers

- Question 1: `cluster` is the target and TLS config; `user` is the authentication mechanism; `context` binds target, identity, and namespace.
- Question 2: still `cluster-x`, namespace `qa` for the current command; kubeconfig is not modified.
- Question 3: no; a namespace is a partition inside a single cluster.
- Question 4: `current-context`/`get-contexts`, context's namespace, `can-i` permissions, trying an explicit namespace or `-A` if permitted.
- Question 5: `default`; Node is cluster-scoped.
- Question 6: review the source and exec command, only use trusted plugins; `--raw` can expose credentials.
- Question 7: `use-context` writes `current-context`; `--context` applies only to that invocation.
- Question 8: namespace only selects scope; RBAC still denies an identity lacking permission.
- Question 9: file order and merge rules, context/cluster/user aliases, effective endpoint and `current-context`.
- Question 10: the client cannot verify the API server's certificate; changing a RoleBinding does not fix the CA or TLS name.

## 13. Daily checklist when working with kubectl

| Before operation | Command/check | What to confirm |
| --- | --- | --- |
| Identify context | `kubectl config current-context` | Matches expected environment |
| Identify endpoint | `kubectl config view --minify` | Cluster alias/server is valid and trusted |
| Identify namespace | `kubectl config get-contexts` or use `-n` | Correct application namespace |
| Check connectivity | `kubectl --request-timeout=10s cluster-info` | API server is reachable |
| Check permissions | `kubectl auth can-i VERB RESOURCE -n NAMESPACE` | Identity is permitted to perform the required action |
| Check object | `kubectl -n NAMESPACE get RESOURCE NAME` | Resource exists and state matches expectations |
| Controlled changes | Add explicit `--context` and `-n` for sensitive operations | Reduces wrong cluster/namespace mistakes |

For commands running in automation, **specify kubeconfig/context/namespace explicitly** via pipeline configuration or parameters, store credentials in a secret management system, and verify least-privilege permissions. Do not rely on whatever context happens to remain from an earlier terminal session.

## Summary

Kubeconfig is the connection map for Kubernetes client tools: **`cluster` selects the API target and TLS info; `user` provides the authentication mechanism; `context` pairs cluster, user, and default namespace; `current-context` selects the context used when no override is passed.** For namespaced resources, `-n` takes precedence over the context's namespace, and if a context has no namespace, it defaults to `default`. Context is only client-side configuration; actual identity, RBAC permissions, namespace existence, API server health, and workload status must still be verified against the cluster. Checking the context and namespace before every important change is a small habit that keeps Kubernetes operations accurate and safe.
