# Passing Parameters or Environment Variables with Clear Trust Boundaries

A Config Management Plugin (CMP) extends how Argo CD generates manifests from declared sources. A plugin may need to know the target deployment environment, feature group, or configuration choices. These values commonly flow through an Application's `spec.source.plugin.env` and `spec.source.plugin.parameters`.

The key is distinguishing **selectable configuration data** from **control over the rendering process**. Someone permitted to change a configuration parameter should not thereby gain the ability to choose the executable command, read arbitrary files inside the sidecar, or use another team's credentials.

This lesson focuses on CMPs running as repo-server sidecars. The examples use an illustrative plugin that generates a ConfigMap containing no secrets. This input contract is designed for the lesson, not a built-in Argo CD plugin. Always cross-check documentation for your exact deployed version when implementing.

## 1. Objectives

After this lesson, you will be able to:

- Choose between environment variables and structured parameters.
- Explain the meaning of `ARGOCD_ENV_`, `ARGOCD_APP_PARAMETERS`, and `PARAM_`.
- Identify who can modify each input source and what permissions the plugin holds.
- Design data types, defaults, allowlists, and failure behavior.
- Pass inputs as data, avoiding turning them into shell code or arbitrary flags.
- Verify an input contract without printing credentials.

You should be familiar with Applications, repo-server, manifest generation, Kubernetes Secrets, and how Argo CD compares desired state against the cluster.

## 2. Identify where variables actually take effect

Three moments are easily confused:

| Moment | Example | Where does the value take effect? |
|---|---|---|
| Sidecar startup | Environment variables in the repo-server Pod | The plugin process |
| Manifest generation | `plugin.env` or `plugin.parameters` on the Application | That Application source's render run |
| Workload startup | `spec.template.spec.containers[].env` in a generated Deployment | Application containers on the target cluster |

Setting `LOG_LEVEL` in `plugin.env` does not automatically create a `LOG_LEVEL` variable in the application Pod. The plugin must explicitly generate the corresponding field in the manifest for the workload to receive that configuration. Conversely, an application Deployment's `env` does not automatically become environment variables of the CMP.

In GitOps, changing render inputs also changes desired state. Editing an Application directly when it is managed by an ApplicationSet or another Application can be overwritten. Always update the owning configuration source.

## 3. Draw trust boundaries before adding parameters

A plugin can receive data from multiple parties:

| Source | Who controls it? | How to treat it |
|---|---|---|
| Plugin image and renderer program | Team building and releasing the tool | Code authorized to run in the delivery environment |
| `plugin.yaml` and sidecar volumes | Argo CD installation administrators | Plugin operational policy |
| Application and ApplicationSet templates | Those with permission to edit them or their managing repo | Inputs requiring validation |
| Files in the application repo | Those with write access to the repo and referenced dependencies | Inputs requiring validation |
| Build metadata | Argo CD and relevant Application config | Render context; not standalone proof of identity |
| Secrets mounted into the sidecar | Credential provisioning systems | Sensitive privileges usable by the plugin |

Even the Application name or repo URL can originate from user-editable configuration. A variable starting with `ARGOCD_APP_` does not turn all of its contents into business-approved data.

~~~mermaid
flowchart LR
    A[Application editor] --> B[env and parameters]
    C[Git editor] --> D[Source files]
    E[Platform admin] --> F[Image and plugin policy]
    B --> G[Validate input contract]
    D --> G
    F --> G
    G --> H[Fixed renderer program]
    H --> I[Manifests]
    I --> J[Kubernetes reconcile and sync]
~~~

Plugin privileges amplify the impact of misinterpreting inputs. If a sidecar holds decryption keys or permission to call internal services, a parameter choosing an arbitrary URL, path, or command can become a way to exercise those privileges unexpectedly.

Therefore, the design question should be: "Which values is this person allowed to choose?" rather than "How can we forward all user variables into the tool for convenience?".

## 4. CMP input channels

### 4.1. Sidecar environment variables

This is the environment supplied by the Pod configuration. It may hold tool paths, operational settings, or Secret references. Only designated administrators should alter this layer.

Do not place sensitive policy in a variable that the plugin lets Application editors override through custom mapping logic. For instance, if `CMP_ALLOWED_TARGETS` is an administrative policy, do not add logic saying "if `ARGOCD_ENV_CMP_ALLOWED_TARGETS` is set, use it instead".

Separate operational variable names from Application input channel names. Prefixes intended for plugin inputs should not be used to hold shared sidecar credentials.

### 4.2. Build variables

Argo CD supplies context variables such as `ARGOCD_APP_NAME`, `ARGOCD_APP_REVISION`, `ARGOCD_APP_SOURCE_PATH`, and `KUBE_VERSION`. `ARGOCD_APP_REVISION` is the resolved revision, distinct from a requested value like a branch name in config. See [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/).

Use these variables for observability metadata or checked compatibility selection. Do not use the Application name or namespace from build variables as the sole basis for granting read access to a tenant's secrets.

### 4.3. Application variables and the `ARGOCD_ENV_` prefix

Input example:

~~~yaml
spec:
  source:
    plugin:
      env:
        - name: RENDER_PROFILE
          value: standard
        - name: RELEASE_NOTE
          value: "revision-$ARGOCD_APP_REVISION"
~~~

CMP receives names like `ARGOCD_ENV_RENDER_PROFILE` and `ARGOCD_ENV_RELEASE_NOTE`. Argo CD prefixes Application-supplied variables so they cannot directly replace sensitive variables such as `PATH`. Documentation also describes context interpolation into values; the example above uses the build revision. See [Using environment variables in your plugin](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#using-environment-variables-in-your-plugin).

This prefix does not sanitize value contents, does not encrypt secrets, and does not grant user permissions. If a plugin strips the prefix and re-`export`s all variables, the plugin itself breaks the separation between data sources.

Application `env` uses `name`/`value` pairs, not the full Kubernetes container `EnvVar` structure. Do not put `valueFrom.secretKeyRef` into `spec.source.plugin.env` expecting it to work like Pod env. The API structure is defined in [Application types](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

### 4.4. Structured parameters

Parameters support three value forms:

~~~yaml
spec:
  source:
    plugin:
      parameters:
        - name: environment
          string: dev
        - name: features
          array:
            - metrics
        - name: settings
          map:
            log-level: info
            cache-enabled: "true"
~~~

The plugin receives the JSON list in `ARGOCD_APP_PARAMETERS` and `PARAM_...` variables. Mapping examples:

| Input | Corresponding convenience variable |
|---|---|
| `environment: dev` | `PARAM_ENVIRONMENT=dev` |
| First element of `features` | `PARAM_FEATURES_0=metrics` |
| `settings.log-level` | `PARAM_SETTINGS_LOG_LEVEL=info` |

Names are uppercased and non-alphanumeric/underscore characters are replaced with underscores. Consequently, distinct names such as `log-level` and `log_level` can map to the same variable name. Never design a contract relying on guessing which value wins in a collision. Read the JSON instead to preserve original names and check structure, duplicates, and value types. See the conversion function in [ApplicationSourcePluginParameters](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

### 4.5. UI-announced parameters vs parameters actually sent

A plugin can announce a static or dynamic parameter list for the UI. That list helps users know what to enter; it does not replace validation inside the renderer program. Announced default values are not automatically sent inside `ARGOCD_APP_PARAMETERS` when an Application omits the parameter. The plugin must apply the corresponding default itself. The [CMP documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#write-the-plugin-configuration-file) describes this distinction.

UI `required` hints or display types are not an authorization boundary. Users can create Applications via Git or API, bypassing that form. Dynamic parameter announcement commands also process repo data inside the plugin environment, so they must be designed like render code: never execute scripts taken from the repo just to discover parameter options.

## 5. Choose a channel and define the contract

A solid contract specifies source, type, domain of allowed values, defaults, affected permissions, and error reporting.

| Need | Recommended channel | Example rule |
|---|---|---|
| Business config choice | `plugin.parameters` | `environment` accepts only `dev` or `staging` |
| List of choices | Array parameter | Cap element count, reject duplicates |
| Small config group | Map parameter | Accept only defined keys |
| Compatibility with env-based tools | `plugin.env` | Read only declared names |
| Operational plugin limits | Image or sidecar config | Application users cannot relax them |
| Credentials | Dedicated secret provisioning | Never place secret values in Application |
| Commands, arbitrary URLs, or freeform flag strings | Redesign as finite choices | Map each choice to fixed behavior |

Recommended general rules:

1. Each parameter has exactly one value kind.
2. Reject unknown names and duplicate names rather than silently ignoring them.
3. Distinguish omitted parameters from empty values.
4. Reject values exceeding length, element count, or allowed ranges.
5. Do not let two channels control the same setting without a clear precedence rule.
6. Input errors fail the render; never output an empty manifest with a success exit code.
7. Error messages state the violated rule code rather than printing the entire input.
8. Identical valid inputs with the same tool and source must produce deterministic output.

For example, omitted `features` might default to `["metrics"]`, while `features: []` intentionally disables all optional features. Using an "if empty, use default" check for both would cause the plugin to violate the Application's intent.

## 6. Complete input contract example

Suppose the platform team installed a CMP sidecar and wants to let application teams create a test ConfigMap in namespace `cmp-demo`. The plugin needs no network access, reads no Secrets, and runs no scripts from the repo.

The example's contract:

| Input | Type | Valid values | When omitted |
|---|---|---|---|
| Parameter `environment` | string | `dev`, `staging` | `dev` |
| Parameter `features` | array | Non-duplicate subset of `metrics`, `debug-page` | `["metrics"]` |
| Parameter `settings` | map | `log-level`: `debug/info/warn`; `cache-enabled`: string `true/false` | Fill each key's default |
| Env `RENDER_PROFILE` | string | `standard`, `preview` | `standard` |

Here `preview` is merely an example config label, **not an Argo CD dry-run mode**. If the manifest is synced, the ConfigMap is still created normally.

JSON size limits and the destination namespace are fixed policies inside the program released by the platform team. Application editors cannot change those limits via parameters. The example accepts only env `RENDER_PROFILE`; `RELEASE_NOTE` from the earlier mapping illustration is not part of this contract.

### 6.1. Plugin configuration

The following file resides at `/home/argocd/cmp-server/config/plugin.yaml` inside the sidecar. `ConfigManagementPlugin` here is a config file per CMP conventions, not a Custom Resource to apply to Kubernetes.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: guarded-config
spec:
  version: v1
  generate:
    command:
      - /usr/local/bin/node
    args:
      - /opt/cmp/render.mjs

  discover:
    fileName: "./cmp-demo.marker"

  parameters:
    static:
      - name: environment
        title: Configuration environment
        string: dev
        collectionType: string

      - name: features
        title: Optional features
        array:
          - metrics
        collectionType: array

      - name: settings
        title: Supported settings
        map:
          log-level: info
          cache-enabled: "true"
        collectionType: map

  preserveFileMode: false
  provideGitCreds: false
~~~

The image must actually contain the Node binary at the specified path and `render.mjs` packaged by the platform team. Application repo authors cannot replace that file. Invoking by absolute path avoids accidentally picking up a same-named program in the repo directory.

The marker file is for discovery, not proof that the repo is trusted. Anyone with repo write access can create the marker. Authorization for choosing repos, Applications, plugins, and deployment targets must be enforced at their respective governance layers.

The plugin name in the Application below is `guarded-config-v1`, composed from this configuration's name and version. When changing plugin versions, update plugin selection configs per the release plan.

### 6.2. Renderer program

Save the program in the image at `/opt/cmp/render.mjs`. It has no dependencies beyond the Node runtime and spawns no child commands.

~~~javascript
class InputError extends Error {}

function reject(code) {
  throw new InputError(code);
}

function isObject(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validateAndRender() {
  const raw = process.env.ARGOCD_APP_PARAMETERS ?? "[]";

  // Plugin policy; never take limits from the Application.
  if (Buffer.byteLength(raw, "utf8") > 8192) {
    reject("CMP_PARAMETERS_TOO_LARGE");
  }

  let params;
  try {
    params = JSON.parse(raw);
  } catch {
    reject("CMP_PARAMETERS_INVALID_JSON");
  }

  // Omitted parameters may be represented as null or [].
  if (params === null) {
    params = [];
  }
  if (!Array.isArray(params) || params.length > 3) {
    reject("CMP_PARAMETERS_INVALID_LIST");
  }

  const expectedKinds = new Map([
    ["environment", "string"],
    ["features", "array"],
    ["settings", "map"]
  ]);
  const byName = new Map();

  for (const param of params) {
    if (!isObject(param)) {
      reject("CMP_PARAMETER_INVALID_OBJECT");
    }

    const fields = Object.keys(param);
    if (fields.some(
      (key) => !["name", "string", "array", "map"].includes(key)
    )) {
      reject("CMP_PARAMETER_UNKNOWN_FIELD");
    }

    if (typeof param.name !== "string" ||
        !expectedKinds.has(param.name)) {
      reject("CMP_PARAMETER_UNKNOWN_NAME");
    }
    if (byName.has(param.name)) {
      reject("CMP_PARAMETER_DUPLICATE_NAME");
    }

    const kinds = ["string", "array", "map"].filter(
      (key) => Object.hasOwn(param, key)
    );
    if (kinds.length !== 1 ||
        kinds[0] !== expectedKinds.get(param.name)) {
      reject("CMP_PARAMETER_WRONG_KIND");
    }

    byName.set(param.name, param);
  }

  const environment = byName.has("environment")
    ? byName.get("environment").string
    : "dev";

  if (!["dev", "staging"].includes(environment)) {
    reject("CMP_ENVIRONMENT_NOT_ALLOWED");
  }

  const features = byName.has("features")
    ? byName.get("features").array
    : ["metrics"];

  if (!Array.isArray(features) ||
      features.length > 2 ||
      features.some(
        (value) => !["metrics", "debug-page"].includes(value)
      ) ||
      new Set(features).size !== features.length) {
    reject("CMP_FEATURES_NOT_ALLOWED");
  }

  const settingsInput = byName.has("settings")
    ? byName.get("settings").map
    : {};

  if (!isObject(settingsInput)) {
    reject("CMP_SETTINGS_INVALID_MAP");
  }

  const settings = {
    "log-level": "info",
    "cache-enabled": "true"
  };
  const allowedSettings = new Map([
    ["log-level", ["debug", "info", "warn"]],
    ["cache-enabled", ["true", "false"]]
  ]);

  for (const [key, value] of Object.entries(settingsInput)) {
    if (!allowedSettings.has(key) ||
        !allowedSettings.get(key).includes(value)) {
      reject("CMP_SETTING_NOT_ALLOWED");
    }
    settings[key] = value;
  }

  const appEnvNames = Object.keys(process.env).filter(
    (name) => name.startsWith("ARGOCD_ENV_")
  );
  if (appEnvNames.some(
    (name) => name !== "ARGOCD_ENV_RENDER_PROFILE"
  )) {
    reject("CMP_APPLICATION_ENV_UNKNOWN");
  }

  const profile =
    process.env.ARGOCD_ENV_RENDER_PROFILE ?? "standard";

  if (!["standard", "preview"].includes(profile)) {
    reject("CMP_RENDER_PROFILE_NOT_ALLOWED");
  }

  const appName = process.env.ARGOCD_APP_NAME ?? "local-test";
  if (appName.length > 253) {
    reject("CMP_APP_NAME_TOO_LONG");
  }

  // Use appName only as observability metadata, never for authorization.
  // features is defined as a set of selections, so normalize ordering.
  return {
    apiVersion: "v1",
    kind: "ConfigMap",
    metadata: {
      name: "guarded-settings",
      namespace: "cmp-demo",
      labels: {
        "app.kubernetes.io/name": "guarded-config",
        "example.com/render-profile": profile
      },
      annotations: {
        "example.com/source-application": appName
      }
    },
    data: {
      environment,
      features: JSON.stringify([...features].sort()),
      "log-level": settings["log-level"],
      "cache-enabled": settings["cache-enabled"]
    }
  };
}

try {
  const manifest = validateAndRender();

  // Only emit output after every validation step passes.
  process.stdout.write(JSON.stringify(manifest) + "\n");
} catch (error) {
  const code = error instanceof InputError
    ? error.message
    : "CMP_RENDER_FAILED";

  // Do not print raw inputs, environment, or stack traces.
  process.stderr.write(code + "\n");
  process.exitCode = 1;
}
~~~

Notable design choices:

- `Map` preserves original parameter names and detects duplicate names; the program does not rely on normalized `PARAM_` variables.
- Uses presence checks to distinguish an empty array from a missing field.
- Booleans are accepted as strings per contract rather than relying on "truthy" coercion.
- Target namespace and allowed resource kind are fixed choices of the example.
- JSON is produced via a serializer rather than concatenating YAML strings from user values.
- No manifest output is written before all checks finish.
- JSON parse errors are not printed verbatim because parser messages may include part of the input data.

This program demonstrates narrowing input selection authority. It does not replace Kubernetes RBAC, AppProject, or admission policies. If a user can switch to a broader-privileged plugin or modify the sidecar image, they have crossed a different boundary that must be governed.

### 6.3. Application using the plugin

Prerequisites before practicing:

- The example repo has been created and Argo CD is allowed to read it.
- Directory `examples/guarded-config` contains `cmp-demo.marker`.
- Plugin `guarded-config-v1` is running in the sidecar.
- AppProject `cmp-demo` allows the required repo, cluster, namespace, and ConfigMap.
- Namespace `cmp-demo` already exists.
- This is a test environment where syncing is performed manually.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guarded-config-demo
  namespace: argocd
spec:
  project: cmp-demo
  source:
    repoURL: https://git.example.com/platform/cmp-demo.git
    targetRevision: main
    path: examples/guarded-config
    plugin:
      name: guarded-config-v1
      env:
        - name: RENDER_PROFILE
          value: standard
      parameters:
        - name: environment
          string: staging
        - name: features
          array:
            - metrics
        - name: settings
          map:
            log-level: warn
            cache-enabled: "false"
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-demo
~~~

The repo URL is an illustrative address to replace with a real test source. In release designs, revision selection and plugin image must be managed to reproduce results; do not treat tracking the same branch name as guaranteeing unchanged contents.

Expected output is a ConfigMap with `environment: staging`, `metrics` feature, `log-level: warn`, and `cache-enabled: "false"`. No Deployment is generated in this example, so no workload environment variables are created automatically.

## 7. When a plugin needs to invoke another tool

The example above avoids spawning commands altogether. For real plugins using Helm, Kustomize, or another renderer, keep the binary and invocation structure defined by the platform team.

| How inputs are passed | Risk to understand |
|---|---|
| `eval` on strings containing Application values | Turns data into code re-parsed by the shell |
| `sh -c "$ARGOCD_ENV_COMMAND"` | Lets input choose the executed program |
| Open-ended `EXTRA_ARGS` string without a contract | Can inject options changing files, plugins, endpoints, or tool behavior |
| `argv` array with validated values | Preserves argument boundaries; still must check the meaning of each flag |
| JSON/YAML files generated by a serializer per narrow schema | Avoids assembling syntax from arbitrary strings; still requires field and value bounds |

In Node, `execFile` or `spawn` can run binaries with an argument array without a shell; see [Child process](https://nodejs.org/api/child_process.html). When using them, keep `shell: false`, fix the executable, bound execution time, and check exit codes. Enabling a shell or passing command strings to an interpreter alters that boundary.

Distinguish two bugs:

**Re-interpretation as shell code.** For example, `eval` or passing data into the body of a new `sh -c` command can turn data into code.

**Unintended argument interpretation.** An unquoted variable expansion can undergo word splitting or globbing; the tool receives extra flags or wrong paths. Not every semicolon inside a variable value is automatically executed by a shell after a single normal expansion. Solutions should therefore rest on actual mechanics, not merely stripping a few "dangerous" characters.

Even without a shell, a syntactically valid argument can be functionally dangerous. Allowing users to choose arbitrary `values-file` paths outside permitted areas, plugin loading configurations, or destination URLs can still exercise the renderer's privileges beyond intended scope. `argv` arrays protect argument splitting; allowlists protect the selected behavior.

## 8. Paths, endpoints, and resources are privileged data

A parameter needs no shell syntax to cross a trust boundary.

### 8.1. File paths

Instead of accepting an arbitrary `values-file`, accept `environment: staging` and map it inside trusted code to a predefined file. If repo-provided files must be supported:

- Define the allowed root directory.
- Reject absolute paths or path forms outside the contract.
- Resolve real paths accounting for symlinks and verify they remain inside the allowed area.
- Read only supported file types and sizes.
- Consider file changes between check and open if the environment allows concurrent writes.

Do not merely check if a string starts with a directory prefix. Paths can change meaning after normalization or via symlinks. Also do not treat a `.yaml` extension as proof a file is safe.

### 8.2. URLs and network access

An arbitrary `endpoint` field could let the plugin call addresses outside expected scope using the sidecar's network access or credentials. It is better to accept a finite service name and map it to an administrator-controlled endpoint.

If business needs truly require URLs, the contract must govern scheme, host, port, redirects, DNS, and how credentials attach. Checking "starts with https" alone does not establish who controls the destination. Network restrictions help reduce blast radius but do not replace destination validation inside the application.

### 8.3. Namespace, project, and resource names

These fields can control deployment targets or applied policies. Do not let users change them like presentation parameters if that choice has not been delegated.

If an ApplicationSet pulls parameters from repos or pull requests, generator outputs must still be treated as data from those sources. Automated generation does not turn a value into governance policy. Keep permission-deciding fields under appropriate control and review permissions to edit ApplicationSet sources.

## 9. Credentials and plugin isolation level

Never put tokens, passwords, or private keys into `plugin.env` or `plugin.parameters`. They reside in Application configuration and can appear in Git, APIs, observability tools, or change history. The `ARGOCD_ENV_` prefix does not protect confidentiality.

If a CMP truly needs credentials, provision them through a platform-managed mechanism scoped to minimum identity and access. Clearly specify which plugins, repos, and tenants may use that privilege. Never use a user-supplied `tenant` field to select a corresponding tenant's Secret.

The [Argo CD secret management documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/) recommends creating secrets on the target cluster when appropriate, while warning that secrets injected into manifests at render time may reside in plaintext caches. Moving credentials into sidecar env alone does not resolve leaks through output, logs, or process privileges.

Keep these limitations in mind:

| Mechanism | Effect to understand | Limitation |
|---|---|---|
| Dedicated env on sidecar container | Separates that process's configuration | Does not automatically isolate/prevent sharing all repo-server Pod resources |
| Dedicated volume mounts | Restricts files mounted into the container | Must verify all mounts and effective permissions |
| `provideGitCreds: false` | Does not actively enable that Git credential sharing mechanism | Does not revoke credentials provided through other paths |
| `preserveFileMode: false` | Does not preserve executable bits from the repo via that mechanism | An interpreter can still read a script if the plugin explicitly invokes it |
| Running as non-root | Reduces OS privileges | Does not remove granted network access or credentials |
| One sidecar serving many Applications | Shares a common tool runtime environment | Does not automatically create separate security domains per tenant |

Sidecar layout must follow your version's guidance. In modern CMP models, documentation requires separating the plugin's `/tmp` volume from repo-server; see [Register the plugin sidecar](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#register-the-plugin-sidecar). This is a mitigation layer, not a guarantee of complete isolation across applications.

Keep privilege sharing low by default. When additional privileges must be enabled, document the need, who can feed data into the plugin, and how limits are verified. If tenants have distinct trust levels and require strong credentials, consider separating execution environments rather than relying entirely on environment variable prefixes.

## 10. Output, errors, and repeatability

A plugin has two output channels with distinct purposes:

- **stdout**: properly formatted manifests for the render run.
- **stderr**: diagnostics stripped of sensitive data.

Never use `printenv`, `env`, `set -x`, or print full `ARGOCD_APP_PARAMETERS` for diagnostics in environments with real data. Error messages can also propagate to the UI or logs. The example in this lesson outputs only error codes such as `CMP_PARAMETER_UNKNOWN_NAME`.

Errors must return a non-zero exit code. Never convert failures into empty success using `|| true` or pipelines that drop the primary tool's exit code. Empty manifests can interact with prune policies and resource lifecycles; fail at the generation step when it is an error.

Keep outputs stable:

- Do not embed current timestamps or random numbers in manifests unless designed as an intentional requirement.
- Do not fetch mutable external configuration outside Git without versioning and cache controls.
- Pin image versions, tools, and render policies via release workflows.
- Keep UI-announced defaults aligned with runtime defaults.
- When changing schemas, plan compatibility or migrate to a new plugin version.

A change inside a plugin can alter outputs for many Applications even when application repos have not changed. Consequently, the CMP image and configuration are also delivery inputs that must be controlled.

## 11. Practice in a test environment

### 11.1. Testing the renderer outside the cluster

The Bash commands below are for a Linux test environment with `env` and Node runtime at the expected path. `render.mjs` must be the version you packaged, never fetched from an untrusted repo. Never use real credentials in tests.

A valid input:

~~~bash
env -i \
  PATH=/usr/local/bin:/usr/bin:/bin \
  ARGOCD_APP_NAME=guarded-config-demo \
  ARGOCD_ENV_RENDER_PROFILE=standard \
  ARGOCD_APP_PARAMETERS='[{"name":"environment","string":"staging"},{"name":"features","array":["metrics"]},{"name":"settings","map":{"log-level":"warn","cache-enabled":"false"}}]' \
  /usr/local/bin/node /opt/cmp/render.mjs
~~~

Output must be exactly one ConfigMap JSON object, with no log lines before or after. Check namespace and data values against the contract.

Testing a disallowed environment value:

~~~bash
env -i \
  PATH=/usr/local/bin:/usr/bin:/bin \
  ARGOCD_APP_NAME=guarded-config-demo \
  ARGOCD_APP_PARAMETERS='[{"name":"environment","string":"production"}]' \
  /usr/local/bin/node /opt/cmp/render.mjs
~~~

Expected result: non-zero exit code, `CMP_ENVIRONMENT_NOT_ALLOWED` on stderr, and no manifest on stdout. Do not edit the validator to accept this value just to make a test pass; expanding allowed value domains must be a reviewed policy change.

Additional test matrix:

| Test case | Expectation |
|---|---|
| No parameters, no profile | Uses announced defaults |
| `features` is an empty array | Keeps empty array, does not inject `metrics` |
| `features` is a string | Rejected for wrong type |
| `features` has duplicate items | Rejected |
| Two entries both named `environment` | Rejected |
| Unknown parameter such as `command` | Rejected |
| `settings` contains an undeclared key | Rejected |
| `cache-enabled` is string `"false"` | Preserved accurately as disabled |
| `RENDER_PROFILE` declared as empty string | Rejected rather than silently defaulting |
| `ARGOCD_ENV_PATH` present | Rejected under this example's env contract |
| Invalid or oversized JSON | Rejected without printing input data |
| Re-run with identical valid inputs | Identical output |

These tests verify the illustrative renderer's contract. They do not yet test sidecar installation, discovery, Application permissions, or cluster syncing.

### 11.2. Verifying CMP integration

In a test installation, verify layer by layer:

1. The sidecar starts and reads the intended config file.
2. The binary and program exist at the fixed paths.
3. The Application selects the right plugin name and discovery marker matches.
4. Values arrive via the right channels: `ARGOCD_ENV_RENDER_PROFILE` and JSON parameters.
5. Generated manifests have the right kind, name, and namespace.
6. Invalid inputs cause generation to fail.
7. Only after inspecting the output, sync manually within canary scope.
8. Inspect the live ConfigMap and Application state.

Example inspecting only selected non-secret fields of the illustrative ConfigMap:

~~~bash
kubectl --context cmp-lab -n cmp-demo get configmap guarded-settings \
  -o 'custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,ENVIRONMENT:.data.environment,LOG_LEVEL:.data.log-level'
~~~

Switch the context to match your verified test environment. The command prints only selected fields, though the caller's permissions remain API object-read permissions; it does not create a permission restricted only to those columns.

During development, changing a mounted plugin config file may require restarting the Pod depending on installation method. Afterward verify the right version and request a fresh render, handling caching per CMP guidance. Do not simply re-sync repeatedly while stale render results are still being served.

If using Hard Refresh to request re-evaluation, remember detecting changes can trigger syncs on auto-sync Applications. This lab keeps sync manual so learners inspect output before applying.

## 12. Symptom-based troubleshooting

| Symptom | Cause to check | Scoped remediation |
|---|---|---|
| Variable `FOO` missing inside plugin | Application variables are prefixed | Read `ARGOCD_ENV_FOO` properly |
| UI shows default yet renderer receives nothing in JSON | Only parameters explicitly set on the Application are sent | Apply defaults in renderer code |
| Two parameters appear to overwrite each other | Collision after `PARAM_` normalization or duplicate inputs | Read JSON and reject duplicate names |
| `"false"` turns a feature on | Coercing string via truthiness | Parse against the allowed value set |
| Failure occurs only with spaces | Data split into multiple arguments | Use `argv` arrays and type validation |
| New config has no effect | Wrong owning source, plugin not reloaded, or cache | Verify version, effective config, and a fresh render |
| Render succeeds yet resources are missing | Failure masked by pipeline or wrapper | Preserve exit codes; reject unintended empty outputs |
| Token appears in logs | Environment dump or error printing raw input | Revoke token per incident workflow and fix logging path |
| Valid Application uses wrong privilege scope | Input used to choose credentials or arbitrary targets | Narrow the contract and inspect authorization layers |

When fixing bugs, preserve designed boundaries. Never enable root privileges, share all credentials, or remove validators just to turn a clear failure into a passing render.

## 13. Self-check questions

**1. Can an `ARGOCD_ENV_TARGET` value be trusted simply because Argo CD added the prefix?**

No. The prefix separates Application-supplied variables; contents remain controlled by whoever can edit the Application. The plugin must validate the value and never use it to grant permissions.

**2. Why read `ARGOCD_APP_PARAMETERS` instead of only reading `PARAM_` variables?**

JSON preserves original names and structure. Distinct names can normalize to the same env name; reading JSON also allows detecting duplicate names in the list and validating value types.

**3. Is setting defaults in parameter announcements sufficient?**

No. Announcements describe the UI. The renderer must enforce the same defaults itself when the Application omits parameters.

**4. Are `argv` arrays and disabling a shell enough to allow arbitrary path values?**

No. Argument boundaries are preserved, yet tools can still read unintended files, call endpoints, or apply out-of-scope options. You must validate semantics and allowed locations.

**5. Why avoid calling `./render.sh` from a repo if the plugin holds shared credentials?**

Doing so gives repo editors the ability to alter executable code in an environment holding credentials. That is far stronger authority than selecting a few configuration parameters.

**6. Do CMP env values automatically appear in the application Pod?**

No. They serve the rendering step. Workloads only receive environment settings explicitly written into manifests or workload provisioning mechanisms.

**7. When adding a new parameter, what must be updated?**

Update the contract, validator, defaults, UI announcements, output mapping, test matrix, and versioning/compatibility plan. Also assess whether the new option opens any additional read, write, or execution privileges.