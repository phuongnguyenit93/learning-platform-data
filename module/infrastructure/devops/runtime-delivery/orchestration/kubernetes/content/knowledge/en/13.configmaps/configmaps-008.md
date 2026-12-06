# Linking Configuration Changes to Rollouts and Validating Application Configuration Schemas

A Deployment running an API references a ConfigMap containing operating mode, HTTP port, and feature flags. An operator changes the config from **mode=stable** to **mode=canary** and runs **kubectl apply** successfully, yet the application still runs in stable mode. Another time, data in the ConfigMap is valid YAML yet the application fails to start because the **port** field contains the string **"8080"** instead of the integer **8080**.

These two phenomena have different causes:

1. **Updating a ConfigMap does not automatically trigger a Deployment rollout.** In particular, environment variables of a running container do not change automatically when ConfigMap data changes.
2. **The API server validates ConfigMaps against Kubernetes' schema, without knowing the application's own configuration schema.** A JSON string with the wrong field types will still be accepted inside **ConfigMap.data**.

This lesson belongs to the **ConfigMap** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, connecting hands-on Pod, Deployment, and Service deployment with networking, storage, scheduling, RBAC, autoscaling, and safe operations under **desired state**. The goal is linking **validated configuration → identified release → rollout or reload → behavioral verification**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how ConfigMap stores configuration, how it differs from Secrets, and why data inside ConfigMaps requires a separate application schema.
- Distinguish how ConfigMaps enter containers via **env**, **envFrom**, volumes, projected volumes, and **subPath**.
- Explain why changing **ConfigMap.data** does not automatically create a new ReplicaSet or restart Pods.
- Link configuration changes to rollouts via **kubectl rollout restart**, Pod template checksum annotations, version/hash-named ConfigMaps, Helm, or Kustomize.
- Validate syntax, schema, compatibility, and behavior separately; avoid treating server dry-run as application config testing.
- Design a Job that validates a **candidate config** before updating the ConfigMap actively used by the application.
- Observe Pod UID, rollout revisions, readiness, EndpointSlice, logs, and metrics to verify the change actually took effect.
- Design synchronized rollback across image and config, avoiding GitOps drift and unsafe release of sensitive configuration.

## 2. What Is a ConfigMap and What Are Its Fundamental Limits?

**ConfigMap** is a Kubernetes object used to store **non-sensitive configuration data**, decoupled from container images. Values in **data** are strings; the **binaryData** field accepts binary data base64-encoded in manifests.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings
  namespace: staging
data:
  APP_MODE: "stable"
  RETRY_LIMIT: "3"
  app.json: |
    {
      "mode": "stable",
      "port": 8080,
      "feature_enabled": false
    }
~~~

Points to remember:

- **ConfigMap.data** is a **string → string** map. **RETRY_LIMIT: "3"** remains a string until parsed by the application.
- The **app.json** value is **a string containing JSON**. Kubernetes does not validate JSON keys or business rules.
- ConfigMaps are **namespaced**; Pod ConfigMap references must normally reside in the **same namespace**.
- ConfigMaps have a data limit of roughly **1 MiB**. Never use them as a file store or for large data.
- Never store passwords, tokens, API keys, or private keys in a ConfigMap; use Secrets and appropriate secrets management.
- Updating a ConfigMap modifies an API object, which does not mean the application process receives or applies the new values.

If an application uses multiple ConfigMaps, determine **whether their versions must stay synchronized**. Updating two separate objects is not a single atomic transaction at the Kubernetes layer.

## 3. Two Configuration Consumption Paths: Env and File Volumes

~~~mermaid
flowchart TD
    A["ConfigMap on Kubernetes API server"] --> B{"How does Pod consume it?"}
    B -->|env / envFrom| C["Env snapshot at container initialization"]
    B -->|ConfigMap / projected volume| D["Kubelet updates file content over time"]
    C --> E["Only new containers/Pods receive new values"]
    D --> F["App must re-read and reload"]
    E --> G["Readiness + metrics + behavioral verification"]
    F --> G
~~~

Two separate checks are needed:

1. **Has the live ConfigMap updated?** Run **kubectl get configmap ... -o yaml**.
2. **Is the running application using the new configuration?** Inspect container env, internal files, logged config version, or application endpoint.

### 3.1. Environment Variables: Snapshot at Initialization

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: api-settings
        key: APP_MODE
~~~

Or:

~~~yaml
envFrom:
  - configMapRef:
      name: api-settings
~~~

Env values are populated when the container starts. When the ConfigMap changes from **APP_MODE=stable** to **APP_MODE=canary**, running processes **do not automatically see the new env**. New containers created after the ConfigMap changes receive the value current at initialization; however, never rely on random crash restarts as a release mechanism.

With **envFrom**, only keys valid under environment variable naming rules are injected into the container. Invalid keys can be skipped with an Event emitted. If a required key or ConfigMap is missing, container initialization can fail. Never set **optional: true** on keys the application truly requires to operate.

### 3.2. ConfigMap Volume: Content Updates Do Not Equal Application Reload

~~~yaml
volumes:
  - name: config
    configMap:
      name: api-settings
containers:
  - name: api
    image: example.invalid/api:1.0.0
    volumeMounts:
      - name: config
        mountPath: /etc/app-config
        readOnly: true
~~~

Kubelet can update projected files after a ConfigMap changes, yet **not instantaneously**. Latency depends on kubelet's sync period and cache/watch mechanisms.

Even after **/etc/app-config/app.json** updates, an app that reads the file once at startup keeps using the old version in memory. The application must support reload itself, re-read on request, or undergo a controlled restart.

If using a file watcher, understand that projected volumes typically swap data via symlink/atomic writer structures. Watching an old file's inode directly can miss updates; reload designs must be tested on the actual runtime.

### 3.3. subPath: Does Not Receive Automatic Updates

~~~yaml
volumeMounts:
  - name: config
    mountPath: /etc/app/app.json
    subPath: app.json
~~~

When mounting a ConfigMap via **subPath**, the container **does not receive automatic updates** like a full-directory mount does. Never design hot reload around `subPath`. Projected volumes must likewise be evaluated by data source semantics and mount mode rather than assuming every file updates immediately.

### 3.4. Choosing Restart vs. Hot Reload

| Mechanism | Advantages | Risks to Control |
| --- | --- | --- |
| Env + rollout | Every new Pod gets a clear snapshot, easy to tie to revision | Must trigger rollout; old/new Pods may temporarily use different configs |
| File volume + hot reload | Can change config without creating new Pods | Kubelet latency, watchers, schema, atomic reload, replica sync |
| File volume + restart | Simple application, reads file at startup | Still must trigger restart at the right time |
| Version/hash-named ConfigMap | Easy rollback and ties config to Pod revision | Must manage creation order, retain old versions, and clean up |

**Hot reload is not inherently safer than rollout.** For configurations with cross-field constraints or major behavioral shifts, a readiness-gated rollout can be easier to audit and roll back.

## 4. Why Does Editing Only a ConfigMap Not Trigger a Deployment Rollout?

The Deployment controller creates a new ReplicaSet revision when **Deployment.spec.template** changes. ConfigMap is an independent object: if the Deployment continues referencing the same name **api-settings**, modifying ConfigMap data does not make the Pod template different.

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: api
          envFrom:
            - configMapRef:
                name: api-settings
~~~

If ConfigMap data changes while **name stays api-settings**:

- ConfigMap **resourceVersion** changes.
- Deployment **spec.template** stays identical.
- No new ReplicaSet revision is created by default.
- Running Pods are not automatically replaced.
- Env vars of running processes generally keep old values.

~~~mermaid
flowchart LR
    C["ConfigMap api-settings: data A -> B"] -. "Reference unchanged" .-> T["Deployment Pod template"]
    T --> R["No new revision generated automatically"]
    X["Change checksum annotation or ConfigMap name"] --> N["Pod template changes"]
    N --> Y["Deployment rollout -> new Pods"]
~~~

**kubectl rollout status** can report the Deployment completed its old rollout even while the app still uses previous config data. That is not proof the new config was loaded.

## 5. Ways to Link Configuration and Rollout

### 5.1. Manual Rollout Restart

After configuration is validated and updated:

~~~bash
kubectl -n production rollout restart deployment/api
kubectl -n production rollout status deployment/api --timeout=180s
~~~

**kubectl rollout restart** updates an annotation on the **Pod template**, triggering a rollout that creates new Pods per the Deployment strategy. New Pods read the active ConfigMap when initializing.

Pros: simple, easy for small changes.

Cons: relies on manual operational action; does not bind an immutable config snapshot to a revision; GitOps/Helm can overwrite manual annotations; config might change mid-rollout, causing new Pods to pick up differing snapshots.

### 5.2. Checksum in Pod Template Annotation

A pipeline can compute a checksum from rendered configuration contents and place it at:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-value-computed-from-config"
~~~

This is an **illustrative value**, not a real hash. When the checksum changes, the Pod template changes and the Deployment rolls out. Placing the annotation only on **Deployment.metadata** without changing **spec.template** will not roll out Pods.

Example **Helm template** snippet:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum | quote }}
~~~

When the chart renders a different ConfigMap, the checksum usually changes. Ensure the hash is computed from the config source **actually used by the app**, renders deterministically without noise from ordering or unrelated fields, and never exposes Secret contents in annotations.

**metadata.resourceVersion is not a content checksum** to store in Git: it serves API concurrency/watching, not durable config identity.

### 5.3. Version- or Hash-Named ConfigMaps

~~~text
api-settings-v1 -> Deployment revision A
api-settings-v2 -> Deployment revision B
~~~

Pod template references the new version:

~~~yaml
env:
  - name: APP_CONFIG_JSON
    valueFrom:
      configMapKeyRef:
        name: api-settings-v2
        key: APP_CONFIG_JSON
~~~

Changing the referenced name changes the Pod template and triggers a rollout. Keep ConfigMap v1 long enough for old Pods/rollbacks; never delete before confirming no workloads still reference it.

You can use **immutable: true**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings-v2
  namespace: staging
immutable: true
data:
  APP_MODE: "canary"
~~~

Immutable ConfigMaps disallow later updates to **data/binaryData** or toggling back to mutable. If new values are needed, create a new name; never delete and recreate with the same name while Pods use it without evaluating the consequences.

### 5.4. Kustomize configMapGenerator

Example:

~~~yaml
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    files:
      - APP_CONFIG_JSON=app.json
~~~

This is **kustomization.yaml**; **deployment.yaml** originally references **api-settings**. Kustomize generates the ConfigMap with a hash suffix and rewrites supported Kubernetes references. When **app.json** changes, the generated name changes, the Pod template changes, and applying the new manifest triggers a rollout:

~~~bash
kubectl kustomize ./app
kubectl apply -k ./app
~~~

If **disableNameSuffixHash: true** is set, changing data no longer changes the ConfigMap name; another rollout trigger must be used. Inspect rendered output, apply ordering, and old ConfigMap cleanup.

## 6. Kubernetes Schema Is Not the Application Configuration Schema

The API server validates the ConfigMap object: metadata, data/binaryData fields, size, and Kubernetes constraints. It **does not know** that your application requires:

- **mode** to be only **stable** or **canary**.
- **port** to be integer **8080** matching HTTP/Service configuration.
- **feature_enabled** to be a JSON boolean.
- No missing keys or extra unexpected keys outside the contract.
- Two fields to be mutually compatible or compatible with the application version.

The following example is **valid for the API server** yet invalid for the application:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings
  namespace: staging
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":"8080","feature_enabled":"true"}
~~~

The values **"8080"** and **"true"** inside JSON are strings, not integer/boolean.

### 6.1. A JSON Schema for the Application

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["mode", "port", "feature_enabled"],
  "additionalProperties": false,
  "properties": {
    "mode": {
      "type": "string",
      "enum": ["stable", "canary"]
    },
    "port": {
      "type": "integer",
      "const": 8080
    },
    "feature_enabled": {
      "type": "boolean"
    }
  }
}
~~~

Meaning: object has all three required keys and no extra keys; `mode` is in the allowed set; `port` is integer 8080; `feature_enabled` is boolean. This is an **application** schema, not a Kubernetes CRD OpenAPI schema.

### 6.2. Different Validation Layers

| Step | What Errors Does It Catch? | What Does It NOT Guarantee? |
| --- | --- | --- |
| YAML/JSON syntax | Parseable structure | Business fields having proper types |
| Kubernetes API schema / admission | Object accepted by API | JSON string inside ConfigMap is valid for app |
| JSON Schema / validator | Keys, types, enums, bounds, basic cross-field constraints | External dependencies and runtime performance |
| Validation Job | Candidate config runs with app's validator/image | Every production environment behaves like test |
| Integration/smoke test | App actually starts and serves basic requests | All production traffic scenarios |
| Canary/rollout monitoring | Readiness, error rate, latency, metrics | Zero remaining risk |

**kubectl apply --dry-run=server** validates the request on the API server. It **does not automatically run the application's parser/schema validator**. A dedicated validation step is required.

### 6.3. Handling Schema Changes Between Two Images

A ConfigMap valid for image v2 may be invalid for image v1. For example, adding a new field when the old schema specifies **additionalProperties: false** causes the old app to reject it.

The release workflow must consider:

1. During a rolling update, can Pod v1 and v2 coexist?
2. Does schema v1 accept the new keys?
3. If rolling back the image, will the current config work with the old image?
4. If a feature flag mutates external data, is rollback still safe?
5. Does the preflight validator use the **exact same schema/version** as the image being released?

A good practice is packaging the validator or schema version inside the image and testing appropriate config + image combinations.

## 7. When to Validate and How Applications Handle Errors

**Before merge:** parse configuration, run schema validator, verify required keys, types, bounds, compatibility, and key tests.

**Before promote:** create a uniquely identified **candidate** configuration, run a validation Job or tests using the target application image. Promote only on pass.

**At container startup:** validate once more before reporting Ready. For mandatory config errors, the application should **fail fast** rather than running in an undefined state.

**During hot reload:** parse and validate the entire new version **before** replacing active configuration. On error, retain the last known good version, emit metric/log/alert, and never apply half a config.

### 7.1. Fail Fast Differs from Dependency Restart Loops

A permanently invalid configuration will not fix itself via container restarts. If an image fails fast due to invalid schema, the Pod enters CrashLoopBackOff; this is a signal to fix the **config or image**, not to increase liveness `failureThreshold` indefinitely.

At the same time, avoid making **livenessProbe** depend directly on external databases or services just to verify configuration. Liveness targets internal failures solvable by restarting; readiness targets ability to serve traffic. Validly parsed config hitting a temporary dependency outage is a different case needing retry/backoff, circuit breakers, and intentional readiness decisions.

## 8. Lab: Candidate Configuration and Validation Job

This lab creates **ConfigMap app-settings**, **ConfigMap validation code**, **Deployment API**, and **Service**. A Job uses the **same validator** as the app to validate a candidate before modifying live serving data. The lab uses only the Python standard library, needing no image builds.

**Prerequisites:** test cluster, configured kubectl, permissions to create Namespace/ConfigMap/Deployment/Service/Job, nodes able to pull **python:3.12-alpine**. The lab includes one Job designed to fail intentionally; do not run on production.

### 8.1. Verify Context and Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace config-lab
kubectl auth can-i create configmaps -n config-lab
kubectl auth can-i create deployments -n config-lab
kubectl auth can-i create jobs -n config-lab
kubectl auth can-i create services -n config-lab
~~~

If the namespace already exists, verify it is dedicated to this exercise; if lacking Namespace creation permissions, use an assigned lab namespace and update all **metadata.namespace** fields and **-n** flags.

### 8.2. Create demo.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  APP_CONFIG_JSON: |
    {"mode":"stable","port":8080,"feature_enabled":false}
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-code
  namespace: config-lab
data:
  validator.py: |
    import json
    import os
    import sys
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    def validate():
        raw = os.environ.get("APP_CONFIG_JSON")
        if raw is None:
            raise ValueError("APP_CONFIG_JSON is missing")
        try:
            settings = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(settings, dict):
            raise ValueError("configuration must be an object")
        required = {"mode", "port", "feature_enabled"}
        if set(settings) != required:
            raise ValueError("missing or unknown keys")
        if type(settings["mode"]) is not str:
            raise ValueError("mode must be a string")
        if settings["mode"] not in ("stable", "canary"):
            raise ValueError("unsupported mode")
        if type(settings["port"]) is not int or settings["port"] != 8080:
            raise ValueError("port must be integer 8080")
        if type(settings["feature_enabled"]) is not bool:
            raise ValueError("feature_enabled must be boolean")
        return settings

    def main():
        try:
            settings = validate()
        except ValueError as exc:
            print("CONFIG_INVALID:", exc, file=sys.stderr, flush=True)
            sys.exit(42)
        print("CONFIG_VALID:", json.dumps(settings), flush=True)
        if "--check" in sys.argv:
            return

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path in ("/livez", "/readyz"):
                    status, body = 200, b"ok\n"
                elif self.path == "/":
                    status = 200
                    body = json.dumps(settings).encode("utf-8")
                else:
                    status, body = 404, b"not found\n"
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        ThreadingHTTPServer(("0.0.0.0", settings["port"]), Handler).serve_forever()

    if __name__ == "__main__":
        main()
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-demo
  namespace: config-lab
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: app-config-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: app-config-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-u", "/opt/demo/validator.py"]
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: APP_CONFIG_JSON
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_CONFIG_JSON
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: code
              mountPath: /opt/demo
              readOnly: true
      volumes:
        - name: code
          configMap:
            name: app-config-code
---
apiVersion: v1
kind: Service
metadata:
  name: app-demo
  namespace: config-lab
spec:
  selector:
    app.kubernetes.io/name: app-config-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
~~~

**Lab design notes:**

- **app-settings** holds initial JSON configuration in stable mode.
- **app-config-code** holds **validator.py** shared by the API and validation Job. In production systems, package validators in versioned images rather than using ConfigMaps to distribute executable code.
- Deployment receives **APP_CONFIG_JSON via configMapKeyRef**, so the app uses an env snapshot.
- If JSON fails schema validation, the program prints **CONFIG_INVALID**, exits **42**, and does not start the HTTP server.
- If valid, the program serves loaded settings at **/**, with **/livez** and **/readyz** for probes.
- Requires no hostPath, privileged mode, or Kubernetes API permissions inside the Pod. Minimal resources and restricted security context suit the lab.

### 8.3. Validate and Deploy Baseline

~~~bash
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
kubectl -n config-lab get pods -l 'app.kubernetes.io/name=app-config-demo' -o wide
~~~

Record the Pod UID:

~~~bash
kubectl -n config-lab get pods \
  -l 'app.kubernetes.io/name=app-config-demo' \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{"\n"}{end}'
~~~

Read configuration **from the application**, not just the ConfigMap:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'
~~~

Expected JSON: **mode=stable**, **port=8080**, **feature_enabled=false**. If the Pod is not Ready, check **describe pod**, Events, and logs before continuing.

### 8.4. Create a Schema-Invalid Candidate Without Affecting the Live App

Save **candidate.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-candidate
  namespace: config-lab
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":"8080","feature_enabled":true}
---
apiVersion: batch/v1
kind: Job
metadata:
  name: app-config-check-v2
  namespace: config-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: check
          image: python:3.12-alpine
          command: ["python", "-u", "/opt/demo/validator.py", "--check"]
          env:
            - name: APP_CONFIG_JSON
              valueFrom:
                configMapKeyRef:
                  name: app-settings-candidate
                  key: APP_CONFIG_JSON
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 128Mi
          volumeMounts:
            - name: code
              mountPath: /opt/demo
              readOnly: true
      volumes:
        - name: code
          configMap:
            name: app-config-code
~~~

**port** is string **"8080"**, intentionally violating the integer requirement.

~~~bash
kubectl apply --dry-run=server -f candidate.yaml
kubectl apply -f candidate.yaml
kubectl -n config-lab wait --for=condition=failed \
  job/app-config-check-v2 --timeout=120s
kubectl -n config-lab logs job/app-config-check-v2
kubectl -n config-lab describe job app-config-check-v2
~~~

Expected: server dry-run accepts the object, yet the **validation Job reports CONFIG_INVALID**, exits with code 42, and enters Failed. If the Job fails to create a Pod due to quota or image pull, inspect Events so infrastructure errors are not misattributed to schema errors.

Crucially: **ConfigMap app-settings and live API Pod remain stable**. The invalid candidate was caught in isolation and never reached the serving workload.

### 8.5. Fix the Candidate and Run a New Validation

In **candidate.yaml**, fix the data to:

~~~yaml
data:
  APP_CONFIG_JSON: |
    {"mode":"canary","port":8080,"feature_enabled":true}
~~~

The previously Failed Job does not re-run automatically when the candidate ConfigMap changes. In the lab environment, delete **only the Job you created** and re-apply:

~~~bash
kubectl -n config-lab delete job app-config-check-v2 --wait=true
kubectl apply --dry-run=server -f candidate.yaml
kubectl apply -f candidate.yaml
kubectl -n config-lab wait --for=condition=complete \
  job/app-config-check-v2 --timeout=120s
kubectl -n config-lab logs job/app-config-check-v2
~~~

Expected: **CONFIG_VALID**, Job **Complete**. In production pipelines, create a uniquely named Job per candidate/revision to preserve audit history instead of deleting old check Jobs.

### 8.6. Promote ConfigMap, Proving the Application Still Uses Old Env

Once the candidate passes, update **APP_CONFIG_JSON** of **ConfigMap app-settings in demo.yaml** from stable to the exact validated canary JSON. Do not edit the Deployment Pod template:

~~~json
{"mode":"canary","port":8080,"feature_enabled":true}
~~~

Review and update:

~~~bash
kubectl diff -f demo.yaml
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab get configmap app-settings \
  -o jsonpath='{.data.APP_CONFIG_JSON}{"\n"}'
~~~

**kubectl diff** may return exit code 1 when expected diffs exist; distinguish that from real errors.

Query the running API:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'
~~~

Expected result: **still stable**, because the old container's env is a snapshot. **Pod UID and Deployment Pod template** do not change when only the ConfigMap updates.

In critical production environments, consider **versioned ConfigMaps** so you do not directly mutate data potentially consumed by multiple Pods/consumers.

### 8.7. Roll Out the Deployment So the App Picks Up Canary

~~~bash
kubectl -n config-lab rollout restart deployment/app-demo
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
kubectl -n config-lab get pods -l 'app.kubernetes.io/name=app-config-demo' -o wide
~~~

Verify the application after rollout:

~~~bash
kubectl -n config-lab exec deployment/app-demo -c api -- \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode())'

kubectl -n config-lab get endpointslices \
  -l 'kubernetes.io/service-name=app-demo' -o yaml
~~~

Expected: API returns **mode=canary** and **feature_enabled=true**, the new Pod has a **new UID**, and EndpointSlice reflects the Ready Pod properly. If rollout fails, read logs, container exit codes, Events, and Deployment conditions instead of just repeating rollout restarts.

### 8.8. Rollback and Lab Cleanup

To return to stable, revert **demo.yaml** back to stable JSON, re-validate if needed, apply the ConfigMap, and run rollout restart:

~~~bash
kubectl apply --dry-run=server -f demo.yaml
kubectl apply -f demo.yaml
kubectl -n config-lab rollout restart deployment/app-demo
kubectl -n config-lab rollout status deployment/app-demo --timeout=180s
~~~

Deployment's **kubectl rollout undo** **does not restore mutable ConfigMap data** that was modified: ReplicaSet revisions store only the Pod template, not snapshots of old `ConfigMap.data`. That is why versioned/hash-named configs are valuable for rollbacks.

Clean up only the lab resources:

~~~bash
kubectl -n config-lab delete job app-config-check-v2 --ignore-not-found
kubectl -n config-lab delete service app-demo --ignore-not-found
kubectl -n config-lab delete deployment app-demo --ignore-not-found
kubectl -n config-lab delete configmap app-settings --ignore-not-found
kubectl -n config-lab delete configmap app-settings-candidate --ignore-not-found
kubectl -n config-lab delete configmap app-config-code --ignore-not-found
~~~

Only delete the namespace if you created it yourself and are sure it contains no resources from others.

## 9. What Does a Validation Job Still Miss?

A validation Job tests the candidate using the **same validator** as the Deployment, yet cannot guarantee:

- External dependencies like databases/brokers/identity services are available.
- Production runtime/architecture/node security policies match the lab.
- A new feature flag won't trigger business-logic errors under real traffic.
- Old and new replicas can safely coexist against the current DB schema.
- The promoted config is **byte-for-byte identical to the validated config**.
- Settings reload synchronously across multiple Pods in the app.

A reliable workflow ties a hash/artifact ID across the candidate, test, and promoted artifact. If data is edited after a passing test, re-validate. For production, prefer **the application image itself providing a config-check command** or a matching-version schema package, avoiding letting an old release's validator approve a new release.

## 10. Safe Hot Reload Workflow

When choosing file volumes and the app supports reload, the workflow should be:

1. Read the entire new configuration version.
2. Parse syntax and check **required fields, types, enums, bounds, cross-field constraints**.
3. Verify compatibility and required resources per policy.
4. Build a **new configuration object in memory**; never mutate live fields one by one before full validation passes.
5. Swap in the new configuration via an **atomic/thread-safe** mechanism.
6. Record metrics/logs for reload outcome, config version/hash, and any errors without logging secrets.
7. On failure, keep the last valid version and alert rather than running in a half-old/half-new state.

Different Pods may observe file updates at different times. If all replicas must switch state together synchronously, pure hot reload is usually insufficient; design rollouts, compatibility, or a version-transition protocol.

## 11. GitOps, Helm, Rollbacks, and Config-Only Releases

A configuration change is a **behavioral release** even when the image does not change. It can expand connection pools, enable DB writes, or alter timeouts and routing.

~~~mermaid
flowchart TD
    A["PR config / schema / app version"] --> B["Validate syntax + schema + compatibility"]
    B --> C{"PASS?"}
    C -->|No| X["Block release"]
    C -->|Yes| D["Candidate Job / integration test"]
    D --> E{"Test PASS?"}
    E -->|No| X
    E -->|Yes| F["Create version/hash ConfigMap or checksum"]
    F --> G["Update Deployment Pod template"]
    G --> H["RollingUpdate, readiness, SLO"]
    H --> I{"Meets requirements?"}
    I -->|Yes| J["Complete; retain/clean up old config per policy"]
    I -->|No| K["Roll back both config and image when needed"]
~~~

Practices:

- Edit **Git/chart values/kustomization** as the desired-state source, rather than relying entirely on direct patches.
- Render manifests and inspect **kubectl diff** before applying.
- Ensure any newly named ConfigMap **exists before** new Pods requiring it.
- For high-risk config-only releases, use canary rollouts and observe metrics just like binary releases.
- Record image digest, config hash, Git commit, and test results for reproducibility.
- If rollback is needed, ensure config v1 still exists and remains compatible with image v1.
- Retain old versioned ConfigMaps during the rollback window; clean up deliberately once zero references remain.

**Never use metadata.resourceVersion as a configuration identifier** across environments: it is an API concurrency/watch token.

## 12. Verifying Rollouts and Effective Configuration State

~~~bash
kubectl config current-context
kubectl -n production get configmap api-settings -o yaml
kubectl -n production get deployment api -o yaml
kubectl -n production rollout history deployment/api
kubectl -n production rollout status deployment/api --timeout=180s
kubectl -n production get pods -l app=api --show-labels -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=api' -o yaml
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Cross-check:

- New/old **Pod UID**, ReplicaSet revision, and ownerReferences.
- Which **ConfigMap version/name or checksum** the Pod template references.
- Whether Pod **Ready/Available** and EndpointSlice **conditions.ready** look healthy.
- The config version/hash reported as actually loaded by the app, without logging secrets.
- Business smoke tests reflecting the new config, not merely HTTP 200 liveness.
- Error rates, latency, saturation, business metrics, and rollback triggers.

With multiple replicas, old and new Pods coexist during a rolling update. Never read env from one Pod and conclude the whole Deployment is synchronized before rollout finishes.

## 13. Security and ConfigMap Modification Permissions

ConfigMap is **not a Secret**. Storing tokens/passwords in ConfigMaps or printing full configs to logs is a risk. For sensitive data, use Secrets and secrets management mechanisms, paired with RBAC, encryption at rest, and policy-driven rotation.

Also control **ConfigMap update/patch** permissions, because anyone permitted to edit configuration can alter application behavior upon Pod restart or hot reload. If a ConfigMap contains **executable scripts** like in the lab, ConfigMap edit access can equate to replacing code inside the container.

Never grant cluster-wide RBAC **get/list/watch/update** on configmaps when a task only needs read access to a few resources in one namespace. Automated rollout/reload tooling must have tight scope and auditing.

## 14. Diagnosing Common Errors

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| ConfigMap changed yet app env stays old | Env snapshot at container initialization | Rollout/restart after validation |
| Mounted ConfigMap file updates slowly | Kubelet sync/cache projection | Inspect file, wait for propagation, logs |
| `subPath` mount does not update | `subPath` does not receive auto-updates | Change mount style or roll out |
| File changed yet app uses old version | App did not reload or watcher missed update | Check reload mechanism, events, rollback |
| Valid API YAML yet app crashes | Invalid JSON schema/data types | Validation Job, logs, exit code |
| CreateContainerConfigError | Missing ConfigMap/key or wrong namespace | Describe Pod, configMapRef, key |
| CrashLoopBackOff after config rollout | Fail-fast, runtime error, dependency, or memory | `logs --previous`, lastState, Events |
| Rollout does not Complete | New Pod not Ready due to config/port/resources | `rollout status`, Deployment conditions, EndpointSlice |
| `rollout undo` still uses wrong config | Mutable ConfigMap not snapshotted by ReplicaSet | Revert config or use old version name |
| GitOps reverts restart annotation | Manual edit outside desired-state source | Move checksum/version into Git source |
| Kustomize fails to roll out after config change | `disableNameSuffixHash` or un-rewritten reference | Inspect `kubectl kustomize` render |
| Helm rolls out continuously when data unchanged | Non-deterministic hash input/rendering | Canonicalize content and templates |
| New Pods fail to be created | New versioned ConfigMap missing or pruned early | Check apply order and retention |
| Some Pods stable, others canary | Rolling update or asynchronous reload | Compare UIDs, replicas, versions/hashes |
| Validation Job PASS yet prod app fails | Validator out of sync with image/schema or dependency failure | Compare config hash, image, smoke tests |
| Immutable ConfigMap cannot be edited | `immutable=true` | Create newly named object, update Pod template |
| 403 Forbidden | RBAC/Admission policy | `kubectl auth can-i`, policy, and namespace |
| 409 Conflict | Concurrent update/SSA ownership | Read `managedFields`/`resourceVersion`, coordinate managers |

### 14.1. A Short Verification Sequence

~~~bash
kubectl config current-context
kubectl -n production get configmap api-settings -o yaml
kubectl -n production get deployment api -o yaml
kubectl -n production get pods -l app=api -o wide
kubectl -n production describe deployment api
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

If a Pod crashes:

~~~bash
kubectl -n production describe pod <pod-name>
kubectl -n production logs <pod-name> -c api --previous
~~~

**--previous** only returns logs if a previous container instance existed. Never raise liveness thresholds or grant broad RBAC to mask application schema errors. Distinguish API validation failures from runtime config failures.

## 15. Production Configuration Release Checklist

1. Does it contain sensitive data needing migration from ConfigMap to Secret?
2. Is the config schema versioned with the app image and thoroughly checked for keys/types/enums/bounds?
3. Was JSON/YAML inside the ConfigMap parsed **as application data**, not just manifest-validated?
4. Was the candidate validated before modifying live configuration?
5. Is there proof the promoted bytes/hash match the tested candidate?
6. Does the Pod consume config via env, envFrom, volume, or `subPath`?
7. If using env, what triggers the rollout/restart?
8. If using volumes, does the app support atomic reload, invalid-config handling, and latency?
9. Using checksum annotation, hashed/versioned ConfigMap names, or manual trigger?
10. Is the new config compatible with both old and new images during rolling update?
11. Does rollback restore **both config and image**?
12. How long are old ConfigMap versions retained, who cleans them up, and when?
13. Is there sufficient node capacity, requests/limits, maxSurge/maxUnavailable, and readiness for rollout?
14. Have Pod UID, ReplicaSet, EndpointSlice, and new business behavior been verified?
15. Are GitOps/Helm/Kustomize a consistent source of desired state?
16. Do ConfigMap modification permissions and reloader automation have least-privilege RBAC and auditing?
17. Are there metrics/alerts for validation errors, reload failures, CrashLoopBackOff, and availability drops?
18. Were diff, server dry-run, schema validation, integration testing, and canary checks run commensurate with risk?

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Applying a ConfigMap auto-restarts Pods" | ConfigMap changes do not create Deployment revisions |
| "Process env updates automatically with ConfigMap" | Env is normally a snapshot at container initialization |
| "Updated ConfigMap file means app applies it automatically" | App must re-read/reload, and propagation has latency |
| "`subPath` receives file updates normally" | `subPath` does not auto-update ConfigMap contents |
| "ConfigMap valid for Kubernetes means JSON valid for app" | API server does not know business schemas inside `data` |
| "String 8080 and integer 8080 are the same type" | JSON string and integer are two distinct types |
| "Putting checksum on Deployment.metadata triggers rollout" | Must change **spec.template.metadata.annotations** |
| "`rollout undo` restores old ConfigMap.data" | ReplicaSet history does not snapshot mutable ConfigMap data |
| "Server dry-run is an integration test" | It does not run containers or business validation |
| "Passing Validation Job guarantees prod works" | Runtime, dependencies, compatibility, SLOs, and config promotion still matter |
| "ConfigMap is fine for all passwords" | Sensitive data needs Secrets/secrets management |
| "Immutable ConfigMap data can be force-edited" | Must create a newly named ConfigMap or handle lifecycle properly |
| "Hot reload is always better than rollout" | Hot reload brings consistency, watcher, and atomicity risks |

## 17. Self-Check Questions

1. Why does updating **ConfigMap.data** not automatically trigger a Deployment rollout?
2. How does env from **configMapKeyRef** differ from a volume mount regarding when new values take effect?
3. Why is mounting via **subPath** unsuitable if dynamic updates are required?
4. When should you choose rollout restart instead of file hot reload?
5. Where must a checksum annotation reside to cause the Pod template to change?
6. How do hash-named ConfigMaps make auditing/rollback more accurate than mutable ConfigMaps?
7. With **disableNameSuffixHash: true** in Kustomize, what can happen when only `data` changes?
8. How does Kubernetes API validation differ from an application's JSON Schema?
9. Why does JSON **"port":"8080"** pass server dry-run yet get rejected by the validator?
10. In the lab, why create a **candidate ConfigMap** and separate Job instead of editing `app-settings` directly?
11. If a validation Job already Completed yet the candidate is edited afterward, can you reuse the test result?
12. When promoting the canary ConfigMap before rolling out, why does the app still return stable?
13. Why might **kubectl rollout undo** fail to restore the stable JSON?
14. When an app reloads from a volume, how do you avoid applying partial new config before schema checks complete?
15. If Pods are Ready yet behavior hasn't changed, which fields and layers should you inspect and test?
16. Why shouldn't a validator inside a ConfigMap be editable by someone lacking permission to release production code?
17. Why must configuration be tied to image/schema versions during rolling updates?
18. A rollout succeeded yet business error rates climbed. Which verification and rollback steps must be taken?

**Key takeaway:** **Updating a ConfigMap and applying new configuration inside an application are two distinct things.** Kubernetes does not validate business schemas inside `ConfigMap.data` and does not create Deployment revisions when only a ConfigMap changes. **Validate candidates beforehand**, bind changes to the **Pod template** via checksums or versioned/hash-named ConfigMaps (or controlled restarts), and verify **Pod UID, readiness, EndpointSlice, logs, metrics, and application behavior** to confirm a configuration release is truly safe.
