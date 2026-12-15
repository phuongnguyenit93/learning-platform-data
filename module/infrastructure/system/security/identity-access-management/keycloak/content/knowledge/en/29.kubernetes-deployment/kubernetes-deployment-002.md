# Deploying with Manifests or the Keycloak Operator

Kubernetes can keep Keycloak Pods running, create Services, and perform rollouts. Turning those Pods into an operable identity platform still requires decisions on database, hostname, TLS, secrets, clustering, health, and version upgrades. Two common approaches exist: managing Kubernetes resources directly via manifests, or delegating part of the deployment lifecycle to the Keycloak Operator.

Within the **Kubernetes Deployment** chapter, this lesson explains how to choose, prepare, and validate both approaches. The scope covers deploying Keycloak as a centralized identity management system in general, independent of Java or Spring.

## 1. Objectives and Example Scope

After this lesson, learners can:

- Distinguish directly managed workload manifests from Custom Resources reconciled by an Operator.
- Identify dependencies required by both approaches.
- Structure Secrets, TLS, database, and probes without embedding credentials in shared YAML.
- Read a sample Deployment/Service and a sample Keycloak CR.
- Verify readiness, clustering, endpoints, and login flows after deployment.
- Avoid having multiple controllers simultaneously own the same deployment.

The templates are deployment skeletons with prerequisites, not replacements for a full production design. Image references, hostnames, and endpoints must be replaced with approved values; verify schemas against the exact Kubernetes, Keycloak, and Operator versions in use.

The two approaches below are mutually exclusive alternatives for a single deployment. Do not apply both concurrently to create two server groups sharing data outside a designed and verified architecture.

## 2. Who Is Responsible for Which Parts?

| Item | Direct Manifests | Keycloak Operator |
|---|---|---|
| Workload, Service, probes | Deployment team declares and maintains | Operator generates and manages per CR/version |
| Server configuration | Env, ConfigMap, files, Secrets, and command | CR fields, additional options, and Secret references |
| Resource reconciliation | Deployment/StatefulSet controller and GitOps if used | Adds the Operator's reconciliation loop |
| Database | Provided by deployment team | Still provided by deployment team or external service |
| Custom image | Deployment team builds and tests | Still must be built/tested per Operator custom image contract |
| Ingress/TLS | Structured per controller | Declarative support available, still depends on ingress controller and TLS mode |
| Update strategy | Team evaluates compatibility and orchestrates | Built-in support mechanisms, but does not bypass compatibility requirements |
| Realm/client/user | Chosen identity administration tooling | Only per CR/features supported by version; do not assume full resource management |
| Backup/restore, SLOs | Operational responsibility | Operational responsibility remains |

The Operator does not automatically provision a production database. Keycloak documentation requires preparing the database, hostname, and certificates prior to creating the deployment. [Keycloak Operator — Basic deployment](https://www.keycloak.org/operator/basic-deployment).

### When to Choose Manifests?

Manifests fit when the team already has a deployment platform and controls probes, configuration, updates, and observability, or has workload requirements outside the Operator's scope. In return, the team must maintain more details and track changes across Keycloak releases.

### When to Choose the Operator?

The Operator fits when wanting a declarative Keycloak-oriented API and a specialized reconciliation loop. The team must accept the supported configuration scope, manage CRDs/RBAC, and understand the impact when the Operator changes or updates itself.

Helm, Kustomize, or GitOps can package either direct manifests or CRs. They are not a session model or a new Keycloak distribution; distinguish packaging tools from the controller that actually owns the workload.

## 3. Preparing Common Dependencies

| Dependency | Conditions to Verify |
|---|---|
| Namespace and RBAC | Correct environment, proper groups authorized to create workloads/CRs and read Secrets |
| Database | Supported engine/version, durable storage, backups, accounts, and appropriate connectivity |
| Hostname | Stable public URL, DNS, and issuer matching design |
| TLS | Certificate/key, CA trust, and renewal plan |
| Image | Approved version/digest, correct features and providers |
| Network | Valid paths for DNS, database, cluster transport, ingress, and management |
| Resources | CPU/RAM, replica count, and cluster-wide connection budget |
| Observability | Protected probes, logs, metrics, and scrape sources |
| Initial admin privileges | Bootstrap/recovery lifecycle and security procedure |

A database is not durable merely because it runs in a Pod. If self-hosting a database on Kubernetes, design storage, replication, backups, and recovery according to the engine. A database on `emptyDir` is suitable only for disposable test data.

Do not use `start-dev` as a production configuration. Choose production startup and appropriate hardening options; adding more replicas does not compensate for an ephemeral database or incorrect hostname/TLS.

## 4. Preparing an Optimized Image and Environment Configuration

The examples in this lesson assume a custom image pre-built for PostgreSQL, with health and metrics enabled, plus required providers/themes. After building, runtime executes `start --optimized`.

Keycloak recommends performing the optimized build step during image creation. Build options must match the artifact and must not contain environment credentials. [Keycloak — Running in a container](https://www.keycloak.org/server/containers).

Illustrative image identifier:

```text
registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
```

Placeholders inside `<...>` must be replaced before applying. Do not use this string verbatim as a valid image reference. Tested artifacts should be promoted across environments by the same digest, with runtime config/secrets supplied separately.

### Input Secrets for the Manifest Sample

Assume namespace `identity` already has:

| Secret | Keys | Purpose |
|---|---|---|
| `keycloak-database` | `username`, `password` | Database credentials |
| `keycloak-server-tls` | `tls.crt`, `tls.key` | Keycloak-side TLS |
| `keycloak-bootstrap` | `username`, `password` | Temporary admin credentials for bootstrap when needed |

Secrets are created via the organization's secret provisioning workflow. This lesson does not include real values or their Base64 encodings in YAML. Secret references do not replace RBAC or Pod access controls; anyone authorized to run code with the Secret can read its values.

## 5. Option A: Self-Managed Deployment and Service

The template below creates two replicas using an external database and HTTPS at Keycloak. The Service exposes only the service port inside the cluster; the management port is reserved for probes and a dedicated monitoring path.

The template chooses `Recreate` to avoid running mixed versions concurrently by default during image updates. This incurs downtime during workload replacement; if rolling updates are desired, confirm Keycloak supports the version transition and design drain/readiness accordingly.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: keycloak
  namespace: identity
spec:
  replicas: 2
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: keycloak
  template:
    metadata:
      labels:
        app: keycloak
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: keycloak
          image: registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
          args: ["start", "--optimized"]
          ports:
            - name: https
              containerPort: 8443
            - name: management
              containerPort: 9000
          env:
            - name: KC_HOSTNAME
              value: https://sso.example.net
            - name: KC_DB_URL_HOST
              value: database.internal.example.net
            - name: KC_DB_URL_DATABASE
              value: keycloak
            - name: KC_DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: keycloak-database
                  key: username
            - name: KC_DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: keycloak-database
                  key: password
            - name: KC_HTTPS_CERTIFICATE_FILE
              value: /run/keycloak-tls/tls.crt
            - name: KC_HTTPS_CERTIFICATE_KEY_FILE
              value: /run/keycloak-tls/tls.key
            - name: KC_HTTP_MANAGEMENT_RELATIVE_PATH
              value: /
            - name: KC_BOOTSTRAP_ADMIN_USERNAME
              valueFrom:
                secretKeyRef:
                  name: keycloak-bootstrap
                  key: username
            - name: KC_BOOTSTRAP_ADMIN_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: keycloak-bootstrap
                  key: password
          volumeMounts:
            - name: server-tls
              mountPath: /run/keycloak-tls
              readOnly: true
          startupProbe:
            httpGet:
              path: /health/started
              port: management
              scheme: HTTPS
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /health/ready
              port: management
              scheme: HTTPS
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: management
              scheme: HTTPS
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: server-tls
          secret:
            secretName: keycloak-server-tls
---
apiVersion: v1
kind: Service
metadata:
  name: keycloak
  namespace: identity
spec:
  type: ClusterIP
  selector:
    app: keycloak
  ports:
    - name: https
      port: 443
      targetPort: https
```

### Conditions for the Sample

- The image is already built with the assumed database vendor and health/metrics enabled; do not merely re-tag and run `--optimized` on a different artifact.
- Database and Secrets already exist, and DNS/routing work.
- Certificate and key are readable by the image user; the certificate matches names clients must verify.
- Management inherits HTTPS in this sample configuration without requiring client certificates from native probes.
- CPU/RAM values, probes, and shutdown timing are illustrative and must be tested against real load and startup times.

Bootstrap variables only initialize a temporary admin per Keycloak's mechanism; they do not reset an existing admin's password on every restart. Once safer administrative access is established, handle the temporary account and remove unneeded provisioning sources per runbook. [Keycloak — Bootstrap and recovery](https://www.keycloak.org/server/bootstrap-admin-recovery).

The template does not yet create public ingress, network policies, topology spread, or backup procedures. It provides a workload skeleton to build upon, not a sign-off for production readiness.

## 6. Understanding Probes and Data State in the Sample

Startup, readiness, and liveness serve distinct purposes. Readiness decides whether an instance receives new requests; liveness informs process replacement decisions; startup protects the initialization phase according to version behavior.

Do not point all probes at `/health` or treat an open TCP port as proof that initialization has completed. Health/metrics must be built into the artifact and use the correct scheme, port, and path.

Kubelet HTTP probes with `scheme: HTTPS` skip server certificate verification. A passing probe does not prove CA/hostname validity for browsers, ingress, or other collectors; TLS must be tested separately. [Kubernetes — HTTP probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#http-probes).

### A PVC Is Not Needed Just to Keep Keycloak Pods Alive Across Restarts

Primary durable data is stored according to the chosen database/session architecture; do not keep a development database on a Pod filesystem and expect a Deployment to make it safe. Caches and transient state still have specific behavior when nodes stop.

If providers or custom features must write files, define exact directories, lifecycles, and storage mechanisms. Do not use a PVC as a substitute for database backups or identity system replication.

## 7. Option B: Installing the Operator and Creating a Keycloak CR

The Operator adds a controller and CRDs to accept declarative Keycloak specifications. Install the approved CRD and controller version before creating CRs; the API server does not understand `kind: Keycloak` just from YAML.

Current installation docs cover single-namespace and cluster-wide scopes depending on release. Choose the needed watch scope and RBAC, pin the installation resource release, and review permissions prior to deployment. [Keycloak Operator — Installation](https://www.keycloak.org/operator/installation).

An installation flow should look like:

```text
Select compatible release
    → verify CRD/RBAC and watch namespace
    → install Operator per release instructions
    → wait for controller readiness
    → prepare Secrets/database/TLS
    → create Keycloak CR
    → monitor status and generated resources
```

Do not pull unpinned development-branch manifests into production just because they are newer examples. CRDs and the Operator must match each other and stored CRs.

### Sample Keycloak CR

This sample uses the same dependencies as Option A, disabling auto-generated ingress so the deployment team manages entry points separately. It assumes an optimized custom image compatible with the selected Operator.

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: keycloak
  namespace: identity
spec:
  instances: 2
  image: registry.example.net/identity/keycloak:<approved-build>@sha256:<verified-digest>
  db:
    vendor: postgres
    host: database.internal.example.net
    database: keycloak
    usernameSecret:
      name: keycloak-database
      key: username
    passwordSecret:
      name: keycloak-database
      key: password
  http:
    tlsSecret: keycloak-server-tls
  hostname:
    hostname: https://sso.example.net
  ingress:
    enabled: false
  resources:
    requests:
      cpu: "500m"
      memory: "1Gi"
    limits:
      cpu: "2"
      memory: "2Gi"
```

`v2beta1` and the fields must be verified against the installed CRDs. Because this sample disables ingress auto-generation, it does not expose an endpoint to users outside the cluster yet. Services and workloads generated by the Operator must be looked up from names/status of the active release rather than assuming every label or structure is fixed.

## 8. Reconciliation and Operator Permission Boundaries

Once a CR exists, the Operator reads desired state and creates/updates required resources. Modifying child workloads directly may cause reconciliation to revert them back to the CR specification.

```text
Approved config source
    → Keycloak CR
        → Operator reconcile
            → workload / Service / related config
```

Therefore, with the Operator approach, edit the CR or supported input configurations. Do not have GitOps simultaneously manage the entire Operator-owned StatefulSet with a separate definition.

Official CR fields and `additionalOptions` are the designed configuration paths. `spec.env` or `unsupported.podTemplate` are not equivalent to a stable API for every change; Operator logic may not observe or fully support them. [Keycloak Operator — Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

### Anyone Allowed to Edit CRs Must Be Treated as High-Privilege

Someone who can change the image, Pod template, or Secret references can cause the workload to read different credentials or run different code. Permission to create/modify CRs is not merely changing a harmless configuration line.

Restrict who can edit CRs, read Secrets, and control controller identities. When using a cluster-wide Operator, assess broader RBAC scope and isolation across namespaces/tenants.

Do not delete CRDs as a routine "uninstall and reinstall Operator" step. Deleting a CRD can delete all custom resources of that kind and trigger resource lifecycle consequences; manage upgrades/uninstalls per the release runbook.

## 9. Public Hostname, Ingress, and TLS Mode

Both options require an appropriate public path if users are outside the cluster. No single Ingress YAML works identically across all controllers and TLS modes.

| TLS Mode | Configuration Considerations |
|---|---|
| Passthrough | TLS terminates at Keycloak; TCP proxy does not inject inner HTTP headers |
| Re-encrypt | Ingress terminates TLS and opens HTTPS to Keycloak, verifying backend identity properly |
| Edge termination | Ingress speaks HTTP to backend; Keycloak enables HTTP and the network segment is intentionally protected |

With an HTTP proxy terminating TLS, configure `Forwarded` or `X-Forwarded-*` with the exact header family, have the proxy overwrite client-supplied values, and restrict trusted proxy sources. Do not enable proxy header parsing for TLS passthrough just to obtain client IPs.

In the Operator, proxy and ingress fields must align with the CRD, controller, and topology. The Operator does not replace checking whether ingress actually performs rewrites, TLS, or admin path restrictions as designed. [Keycloak — Reverse proxy](https://www.keycloak.org/server/reverseproxy).

The public hostname must match certificates and URLs generated by Keycloak. When changing hostname/prefix, verify discovery, issuer, callbacks, and static assets—not just the landing page.

### Management Is Not a Public Path

Keep health/metrics within protected networks. Do not add port `9000` to a public Ingress or LoadBalancer Service simply for convenience. Probes and collectors require dedicated authorized paths. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

## 10. High Availability Also Requires Proper Clustering and Infrastructure

Two replicas reduce single-process dependency, but are not enough to declare HA. Verify:

- Nodes in the same deployment discover and form a cluster properly under the chosen mode.
- Durable data resides on a database with proper HA and backup architecture.
- Pods are distributed across failure domains; not lost together when one physical node stops.
- Sufficient CPU/RAM and database connection budget remain during node loss or rollout.
- Load balancers respect readiness and have proper fallback behavior.
- Cache/session modes have tested recovery behavior.

In the current embedded model, discovery can use the database per supported stacks. Inter-node transport is still required; opening only database access does not prove cluster nodes can communicate. Verify ports, bind/advertise addresses, TLS, and network policies against your version's caching docs. [Keycloak — Distributed caches](https://www.keycloak.org/server/caching).

Do not assume Deployment or StatefulSet alone determines session state guarantees. Workload kinds offer different Kubernetes properties; persistence and consistency still depend on Keycloak, database, and cache configuration.

## 11. Realm Import and Post-Bootstrap Configuration Management

Deploying the server does not configure clients, roles, groups, or authentication flows for applications. A separate realm administration pipeline with an authoritative source is needed.

With startup import, existing realms are typically skipped. For `KeycloakRealmImport`, Operator documentation notes it is a mechanism to create new realms—it does not update/delete existing realms and does not sync direct changes made in Keycloak back to the CR. [Keycloak Operator — Realm import](https://www.keycloak.org/operator/realm-import).

Do not modify an import file and restart expecting every running client to be reconciled. Choose Admin API, configuration-as-code tools, or CR kinds actually supported by your version for ongoing updates.

Do not commit raw realm exports containing credentials or personal data into repositories. When using placeholders/Secrets for imports, govern permissions to create/edit jobs/CRs and where values resolve; an artifact without initial secrets may still produce plaintext later.

## 12. Applying and Verifying Layer by Layer

Before applying in the chosen environment, verify context, namespace, and prerequisites. Server-side dry run and diff can be run on manifests/CRs containing no sensitive values:

```bash
kubectl config current-context
kubectl get namespace identity
kubectl apply --server-side --dry-run=server -f keycloak.yaml
kubectl diff -f keycloak.yaml
```

These illustrative commands assume the file is prepared. For CRs, compatible CRDs and controller must exist first. Dry run validates API/schema and certain admission rules; it does not prove database, TLS, probes, or login flows work.

After applying the chosen option, inspect with the appropriate commands:

```bash
# Direct manifest approach
kubectl rollout status deployment/keycloak -n identity
kubectl get pods -n identity -l app=keycloak
kubectl get service keycloak -n identity

# Operator approach
kubectl get keycloak keycloak -n identity
kubectl describe keycloak keycloak -n identity
```

Do not run both command sets as if the same resources always exist. With the Operator, check conditions/status/events to see what the controller is waiting on, then inspect actual child workloads.

### Functional Checks After Readiness

1. Discovery returns the correct public issuer, authorization/token endpoints, and JWKS URL.
2. TLS is validated properly by browsers/apps without skipping verification.
3. Login, code exchange, refresh, and logout work on a test client.
4. Required MFA/broker/SAML/LDAP integrations are tested against actual configuration.
5. Tokens contain expected claims/permissions and target APIs accept the expected audience.
6. Health/metrics are reachable only from authorized sources.
7. Remove one Pod in a test environment and observe routing and session/failover behavior.

A `Running` Pod only indicates the container is running; a `Ready` Pod also does not replace these end-to-end checks.

## 13. Updates and Recovery Must Be Designed from the Start

Direct manifests give the deployment team full control over update strategy, but also assign responsibility for assessing version compatibility and database migrations. Kubernetes `RollingUpdate` does not guarantee two Keycloak versions may share the same data during transition.

The Operator provides strategies such as `Auto` in supported versions to evaluate rolling vs. recreate updates. Understand conditions, controller status, graceful shutdown, and readiness rather than forcing rolling updates for every change. [Keycloak Operator — Rolling updates](https://www.keycloak.org/operator/rolling-updates).

Before changes that may affect schema, have a database backup, prior artifacts/configs, and a tested recovery plan. Reverting the image to an older tag does not automatically roll back migrated schemas.

Also track Secret/certificate updates: process environment variables do not change automatically when a Secret is updated, while mounted files and reload mechanisms follow their own rules. The Operator may trigger rollouts for references it manages; verify against your exact version and do not assume every custom source is watched.

## 14. Quick Troubleshooting

| Symptom | What to Check |
|---|---|
| `ImagePullBackOff` | Image/digest, registry DNS, permissions, and image pull credentials |
| `CreateContainerConfigError` | Whether Secret/ConfigMap/key exists in the correct namespace |
| Crash with `--optimized` | Whether artifact build options, providers, and runtime config align |
| Database connection failure | DNS, routing, TLS, credentials, engine, and pool budget |
| Probe `404` or wrong scheme | Whether health was built in, and management port/path/TLS settings |
| Probe passes but browser fails TLS | Native HTTPS probes do not verify certificates like browsers |
| Login page loads but redirect/issuer wrong | Hostname, TLS mode, prefix, and forwarded headers |
| Two Pods not forming a cluster | Discovery, transport, bind address, certificates, and network policy |
| Manual workload edits keep reverting | Operator or GitOps owns that resource |
| CR not processed | CRD, Operator health, watch namespace, RBAC, and conditions |
| Edited realm import but realm unchanged | Confusing bootstrap/import with ongoing reconciliation |

Logs must aid diagnosis without containing tokens, cookies, passwords, or full Secrets. Prefer error codes, resource names, conditions, and necessary connection details within approved data classification.

## 15. Selection and Deployment Completion Criteria

Before considering a deployment operationally ready, the team must know:

- Whether manifests or Operator is the primary control source, and who has change permissions.
- Versions/digests of the image, CRDs, and Operator if applicable.
- Verified database, Secrets, TLS, DNS, and network dependencies.
- Probes, resources, and clustering suited to the workload and fault-tolerance goals.
- Public/admin/management endpoints exposed within their proper scopes.
- Bootstrap and realm administration workflows that do not leak credentials.
- Tested procedures for updates, backups, and recovery.
- Login/token/authorization outcomes verified via real application paths.

Direct manifests provide granular control; the Operator provides a specialized API and reconciliation loop. Both require the same sound data, network, and security design. The right choice is the one the team can maintain consistently, validate upon change, and recover during incidents.