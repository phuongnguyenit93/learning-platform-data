# Declaring Resources, Configuration, and Secrets with Least-Privilege Scope

In Kubernetes, an application typically requires three groups of declarations to run safely and predictably: resource boundaries the workload is allowed to consume, configuration that varies by environment, and sensitive secrets the application needs at runtime. These groups have different lifecycles and access permissions. Scoping them properly prevents a single container from consuming unbounded resources, avoids baking configuration into images, and prevents accidental exposure of credentials.

This hands-on exercise deploys a test workload in its own dedicated namespace. You will declare a `ResourceQuota` and `LimitRange` to bound resources, use a `ConfigMap` for regular configuration, create a `Secret` from a local file kept out of Git, and attach a `ServiceAccount` that does not automatically receive an API token. The Deployment receives only the configuration keys it needs and mounts only the Secret it uses.

## Objectives

After this exercise, you will be able to:

- Create a namespace and cap its total resources using `ResourceQuota`.
- Set requests, limits, and default values for containers using `LimitRange` and the `resources` field.
- Separate non-sensitive configuration from container images using `ConfigMap`.
- Create a `Secret` from a local source, avoiding committing secret values in manifests or source repositories.
- Grant a Pod only the exact configuration and Secret it needs; disable automatic API token mounting when the workload does not call the Kubernetes API.
- Verify configuration, permissions, and resource usage after deployment.

## Context and Prerequisites

You are tasked with deploying a test service with two replicas in the `config-lab` namespace. The application needs to know its runtime mode and log level, and read a test token from a file. The application does not need to call the Kubernetes API.

Prepare a Kubernetes cluster where you can create Namespaces, Deployments, ConfigMaps, Secrets, ResourceQuotas, LimitRanges, and ServiceAccounts. Your workstation needs `kubectl` configured with the appropriate context. Verify connectivity before starting:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version --client
```

The commands below specify namespaces explicitly to avoid accidentally operating on the default namespace. If your cluster enforces custom security policies or quotas, adjust the limits to fit the capacity allocated for your lab environment.

## Step 1: Create a Dedicated Namespace

A Namespace creates an administrative boundary for namespaced resources. This exercise places all workloads, configurations, and Secrets inside `config-lab`:

```bash
kubectl create namespace config-lab
kubectl get namespace config-lab
```

If the namespace already exists from an earlier attempt, you may continue after confirming it is your test environment. Do not delete or reuse a namespace that contains other workloads.

## Step 2: Create a Secret from a Local File

The token is only used to test the mounting mechanism in this exercise. Do not use passwords, tokens, or active keys from any real system. Create a `secret.env` file in your working directory and add this filename to `.gitignore` before creating the Secret.

On Windows PowerShell:

```powershell
Set-Content -Path .\secret.env -Value 'API_TOKEN=lab-token-thu-nghiem' -Encoding Ascii -NoNewline
Add-Content -Path .gitignore -Value 'secret.env'
kubectl create secret generic app-credentials --from-env-file=.\secret.env -n config-lab --dry-run=client -o yaml | kubectl apply -f -
```

On Bash or POSIX-compatible shells:

```bash
umask 077
printf '%s\n' 'API_TOKEN=lab-token-thu-nghiem' > secret.env
printf '\nsecret.env\n' >> .gitignore
kubectl create secret generic app-credentials --from-env-file=./secret.env -n config-lab --dry-run=client -o yaml | kubectl apply -f -
```

The `--dry-run=client -o yaml` flags generate a resource representation from the local file and pipe it directly to `kubectl apply`. This approach can be rerun whenever the Secret needs updating. Do not redirect the YAML output into a committed file, do not print the Secret value to the terminal, and do not push `secret.env` to version control. After completing the exercise, delete the local file if it is no longer needed.

Verify the Secret exists without reading its value:

```bash
kubectl get secret app-credentials -n config-lab
```

Kubernetes represents data in the `data` field using Base64. Base64 is only an encoding representation, not security encryption. In real environments, restrict Secret read permissions, enable encryption at rest for data stored in etcd according to cluster configuration, protect backups, and consider integrating a dedicated secret management system. Never place plaintext Secret values directly in committed manifests.

## Step 3: Declare Resources, ConfigMap, and Workload

Create `app-config.yaml` with the following contents. The file contains only non-sensitive configuration and workload definitions; the Secret was created separately in the previous step.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: config-lab-quota
  namespace: config-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "1"
    requests.memory: 1Gi
    limits.cpu: "2"
    limits.memory: 2Gi
    configmaps: "10"
    secrets: "10"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: config-lab-limits
  namespace: config-lab
spec:
  limits:
    - type: Container
      default:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      max:
        cpu: "1"
        memory: 1Gi
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime
  namespace: config-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-demo
  namespace: config-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: config-demo
  template:
    metadata:
      labels:
        app: config-demo
    spec:
      serviceAccountName: app-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: busybox:1.36.1
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c"]
          args:
            - |
              set -e
              test -n "$APP_MODE"
              test -s /var/run/app-secrets/api-token
              echo "Configuration loaded; secret file is present."
              sleep 3600
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_MODE
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: LOG_LEVEL
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          volumeMounts:
            - name: app-credentials
              mountPath: /var/run/app-secrets
              readOnly: true
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-credentials
          secret:
            secretName: app-credentials
            defaultMode: 0440
            items:
              - key: API_TOKEN
                path: api-token
```

Key parts of the manifest:

- `ResourceQuota` caps total Pods, total CPU and memory requests/limits, and the number of ConfigMaps and Secrets in the namespace. This is a namespace-level cap, not a limit on an individual container.
- `LimitRange` sets default requests and limits for containers that omit them, and rejects containers exceeding maximum thresholds. The Deployment still explicitly declares its own resources so reviewers can see expected consumption.
- `ConfigMap` holds `APP_MODE` and `LOG_LEVEL`, which are non-sensitive values. The Deployment references individual keys via `configMapKeyRef`, so the container receives only the values it requires.
- `Secret` is mounted only at `/var/run/app-secrets` in read-only mode. `items` projects only the `API_TOKEN` key into the container as the filename `api-token`.
- A dedicated `ServiceAccount` for the workload sets `automountServiceAccountToken: false`. The Pod also declares this attribute to make clear that the application does not need a token to call the Kubernetes API. No RoleBinding is created for this account in this exercise.
- The container runs under a non-root UID/GID, disallows privilege escalation, has no extra Linux capabilities, and uses a read-only root filesystem. `fsGroup` enables the non-root process to read the Secret file with mode `0440` on volumes supporting this mechanism.

Apply the manifest and wait for the Deployment to become ready:

```bash
kubectl apply -f app-config.yaml
kubectl rollout status deployment/config-demo -n config-lab
```

The Secret must exist before Pods start. If you create the Deployment before the Secret, Pods may stay waiting because the volume cannot be mounted; create the Secret afterward and recheck the Pods.

## Step 4: Verify Configuration and Secret Inside the Container

List the created resources:

```bash
kubectl get resourcequota,limitrange,configmap,secret,serviceaccount,deployment,pods -n config-lab
```

Check the configuration variables and presence of the Secret file without printing the token:

```bash
kubectl exec -n config-lab deployment/config-demo -- sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"; test -s /var/run/app-secrets/api-token && echo SECRET_FILE_PRESENT'
```

Expected output includes `APP_MODE=staging`, `LOG_LEVEL=info`, and `SECRET_FILE_PRESENT`. Do not use `cat /var/run/app-secrets/api-token` to verify, because that prints the secret value to the terminal and may leave it in shell history or session recordings.

Check requests, limits, and overall namespace usage:

```bash
kubectl describe resourcequota config-lab-quota -n config-lab
kubectl describe limitrange config-lab-limits -n config-lab
kubectl get pods -n config-lab -o wide
```

With two running replicas, the requests declared in the Deployment sum to `200m` CPU and `128Mi` memory; limits sum to `500m` CPU and `256Mi` memory. Actual figures in the quota also depend on any other resources in the same namespace.

## Step 5: Verify ServiceAccount Permission Scope

The application does not need to read resources from the Kubernetes API, so the `app-runtime` account is not bound to any Role or ClusterRole in this exercise. Verify effective permissions:

```bash
kubectl auth can-i get secrets -n config-lab --as=system:serviceaccount:config-lab:app-runtime
kubectl auth can-i list pods -n config-lab --as=system:serviceaccount:config-lab:app-runtime
```

The expected answer is `no` for both queries. Impersonation commands may require the current operator to have permission to impersonate ServiceAccounts; if the cluster denies impersonation, ask an administrator to run the check or verify the RoleBindings/ClusterRoleBindings applied to the account. Disabling token mounting prevents the container from automatically receiving credentials to call the API; `can-i` verifies the effective RBAC permissions of that identity. These two controls address different parts of the security boundary.

If an application genuinely needs to call the Kubernetes API, create dedicated permissions scoped strictly to the required actions and resources. Prefer a `Role` within a single namespace, granting only `get`, `list`, or `watch` when needed, and restrict `resourceNames` for operations that support name-level scoping. Use `ClusterRole`/`ClusterRoleBinding` only when there is an explicit cluster-wide requirement. Never grant `cluster-admin` to a regular application ServiceAccount.

## Step 6: Test Configuration Changes

Change `LOG_LEVEL` in `app-config.yaml` from `info` to `debug`, then reapply:

```bash
kubectl apply -f app-config.yaml
```

Because `LOG_LEVEL` is injected into the container as an environment variable, running Pods do not automatically pick up the new value. Trigger a rollout restart to recreate containers with the updated environment:

```bash
kubectl rollout restart deployment/config-demo -n config-lab
kubectl rollout status deployment/config-demo -n config-lab
kubectl exec -n config-lab deployment/config-demo -- printenv LOG_LEVEL
```

Expected output is `debug`. After testing, you can change it back to `info` and reapply if you want to keep the manifest in its initial state.

For a Secret mounted as a volume, Kubernetes updates the volume contents after the Secret changes, though the application must re-read the file to pick up the new value. Do not mount a Secret using `subPath` if you rely on automatic volume content updates. If an application reads the Secret only at startup, proactively restart the workload after Secret rotation. Avoid placing Secrets into environment variables unnecessarily, as environment values can appear in certain process diagnostic tools.

## Step 7: Test Resource Boundaries

To observe `LimitRange` rejecting a container that exceeds the maximum limit without simultaneously exceeding the namespace's total quota, create `limit-range-test.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: limit-range-test
  namespace: config-lab
spec:
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 500m
          memory: 32Mi
        limits:
          cpu: 1500m
          memory: 64Mi
```

Apply the test:

```bash
kubectl apply -f limit-range-test.yaml
```

The expected result is rejection because `limits.cpu: 1500m` exceeds `max.cpu: 1` of the LimitRange. The test Pod's request and limit still fit within the namespace's overall quota alongside the two Deployment Pods. If the cluster accepts the Pod because the LimitRange configuration was altered, delete it with `kubectl delete pod limit-range-test -n config-lab`.

Next, create `quota-test.yaml` to test the total CPU quota. This Pod stays within the single-container maximum limit but causes total CPU requests to exceed the quota:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-test
  namespace: config-lab
spec:
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 900m
          memory: 32Mi
        limits:
          cpu: 900m
          memory: 64Mi
```

Apply:

```bash
kubectl apply -f quota-test.yaml
```

The expected result is rejection because total CPU requests would exceed `requests.cpu: "1"` of the ResourceQuota. If the cluster quota was adjusted and the Pod was accepted, delete it using `kubectl delete pod quota-test -n config-lab`. Perform these tests in your dedicated lab namespace; do not modify quotas of shared namespaces or production environments.

## Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Pod reports `secret not found` | Secret has not been created, wrong namespace, or wrong name | Run `kubectl get secret -n config-lab`; create `app-credentials` before rollout |
| Pod reports missing Secret key | Key name in `items` does not match Secret data | Check the `API_TOKEN` key name in source file and manifest; do not print the key value |
| Container cannot read Secret file | File permissions or group do not match the container UID | Check `defaultMode`, `fsGroup`, and volume support; keep mount read-only |
| Pod rejected on creation | Requests/limits exceed LimitRange or ResourceQuota | Read events with `kubectl describe pod`; reduce requests/limits or request an approved quota adjustment |
| Environment configuration still holds old value | ConfigMap changed but container was not recreated | Run `kubectl rollout restart deployment/config-demo -n config-lab` and check again |
| `kubectl auth can-i` fails with impersonation error | Operator lacks permission to impersonate ServiceAccount | Ask an administrator to run the check; do not grant extra permissions to the app just to pass the check |
| Pod fails to pull image | Cluster cannot reach registry or image tag unavailable | Check `kubectl describe pod`, image pull events, and cluster registry policies |

## Completion Criteria

The exercise meets requirements when:

1. Namespace `config-lab` has the ResourceQuota and LimitRange matching the manifest.
2. ConfigMap `app-settings` holds non-sensitive configuration; Secret `app-credentials` is created from a local file excluded from Git.
3. The Deployment has two ready Pods, each with explicit requests/limits and running as a non-root account.
4. The container can read its configuration and verify the presence of the Secret file without printing the token value.
5. The ServiceAccount does not automatically receive an API token and has no permission to read Secrets or list Pods in the namespace.
6. You can explain why a ConfigMap injected as environment variables requires a Pod restart to receive updates, and why Base64 does not protect Secrets.

## Cleanup

After recording your results, delete the lab namespace to remove the Deployment, ConfigMap, Secret, ServiceAccount, and configured bounds:

```bash
kubectl delete namespace config-lab
```

Remove the local Secret file `secret.env` with `Remove-Item .\secret.env` in PowerShell or `rm -f secret.env` in Bash. Keep the `secret.env` entry in `.gitignore` to prevent accidentally committing this file in future exercises.

## Conclusion

Least-privilege declarations mean that each resource exists only in the namespace where it is needed, each container receives only the configuration and secrets it uses, and each workload holds only the resources and API permissions appropriate for its task. `ResourceQuota` and `LimitRange` control consumption; `ConfigMap` separates standard configuration from images; `Secret` manages sensitive data; dedicated ServiceAccounts paired with RBAC restrict cluster access. In real deployments, combine these declarations with encryption at rest for Secrets, credential lifecycle management, quota monitoring, and periodic permission reviews.
