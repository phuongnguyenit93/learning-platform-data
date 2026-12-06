# Evaluating SOPS or Vault Through the Appropriate Integration Mechanism

SOPS and Vault solve different parts of the secrets problem. SOPS encrypts data inside files so they can be stored alongside configuration history. Vault provides a secrets management service, authentication, policies, and lifecycle mechanisms suited to different secrets engines.

In systems using Argo CD, the critical decision is **where secrets are decrypted or fetched, under which identity, and which components plaintext passes through**. Simply saying "use SOPS" or "use Vault" does not answer those questions.

This lesson presents integration architectures, evaluation criteria, and a small experiment for each approach. The examples use only lab data and illustrative addresses; they are not a complete Vault, operator, or plugin installation.

## 1. Define requirements before choosing a tool

Start with a concrete application, such as `catalog` needing database credentials.

| Question | Why does it affect the choice? |
|---|---|
| Static secret or dynamically issued credential? | Storage, re-issuance, and expiration differ |
| Need to rotate secrets without changing Git? | Determines where values live and the refresh mechanism |
| Who is permitted to read plaintext? | Defines identities and trust boundaries |
| May Argo CD access the real value? | Decides between render-time decryption vs. target-cluster delivery |
| Does the app read env vars or files? | Determines how reloads happen after rotation |
| How fast must access be revocable? | Affects tokens, leases, and ciphertext history |
| How many clusters and teams share it? | Affects permission isolation and operations |
| How must workloads behave if the backend loses connectivity? | Determines caching, TTL, and restart ability |
| Within what timeframe must recovery succeed? | Requires key, backup, and bootstrap plans |

Do not use a static password that never changes to prove an architecture handles short-TTL dynamic credentials well. Tests must represent real needs.

## 2. Distinguish four places data can appear

~~~text
Git
  → Argo CD render step
  → Kubernetes API/etcd
  → application process or filesystem
~~~

A solution can protect data in Git while still producing plaintext in the other three places.

For example:

- SOPS protects values inside encrypted files.
- A decryption plugin can produce manifests containing real values.
- A Kubernetes Secret stores data for workload consumption.
- The application ultimately must read the credential in a usable form.

A Kubernetes Secret does not create a security boundary simply because it says "Secret." Base64 data is not confidential encryption; API permissions, encryption at rest, and workload access still need control. See [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

During evaluation, map the data flow and mark every place plaintext exists. That forms the basis for deciding which read permissions, logs, caches, and backups need protection.

## 3. What part of the job does SOPS fit?

[SOPS](https://getsops.io/docs/) is a tool for handling encrypted files in formats like YAML/JSON with key sources such as `age` or KMS.

A typical flow:

~~~mermaid
flowchart LR
    A[Authorized secret author] --> B[SOPS encrypts]
    B --> C[Ciphertext in Git]
    C --> D[Component with decrypt permission]
    E[age key or KMS identity] --> D
    D --> F[Secret or application input]
~~~

SOPS typically fits when:

- Secret values are relatively static.
- Teams want to review structure and config versions via Git.
- There is a reliable way to distribute decryption permissions.
- Changing values via commits is an intended part of the workflow.
- Operating a separate secret service does not yet match needs.

However, an encrypted file is not automatically understood by Kubernetes or decrypted by Argo CD. There must be an integration mechanism performing the decryption step.

### 3.1. Ciphertext in Git still needs permission management

Repository read permission and decryption permission are two different permissions. Someone with ciphertext but no key cannot read the values yet, though metadata can still expose app names, key names, or environment layout.

Conversely, someone with historical ciphertext and an old decryption key can still read old data. Removing a recipient from the current file does not eliminate all historical copies.

Evaluating permission revocation must account for previously fetched copies, not just the repository `HEAD`.

### 3.2. age and KMS create different operational models

With `age`, you must protect the private key and its recovery plan. With KMS, you need identities, policies, and connectivity to the decryption service when the integrating component needs the key.

Thus "SOPS does not need Vault" does not mean every SOPS setup operates completely offline. If KMS is used, the KMS backend and identity remain dependencies of the decryption step.

Do not store private keys beside ciphertext in the same repository readable by the same group of people and call that separation of duties.

## 4. What part of the job does Vault fit?

Vault provides a service to store or issue secrets per secrets engine while controlling identities and access policies.

Needs that can lead to Vault:

- Centralized secret management across multiple systems.
- Authorization by path, role, and identity.
- Issuing short-lived dynamic credentials.
- Renewal or re-issuance over a lifecycle.
- Audit data for access activity.
- Values needing to change independently of Git.

Not all secrets in Vault share the same lifecycle. KV stores static values differently from an engine issuing dynamic credentials.

[Vault lease documentation](https://developer.hashicorp.com/vault/docs/concepts/lease) distinguishes dynamic secret leases from KV. You cannot put a password into KV and assume it is dynamically issued, auto-renewed, and auto-revoked at the database.

### 4.1. Vault does not automatically distribute secrets into workloads

An integration path is still needed:

~~~text
Vault → render plugin
Vault → operator creating Kubernetes Secrets
Vault → agent/CSI delivering data into workload
Vault → application calling API directly
~~~

Each path has its own identity, cache, and update mechanism. A healthy Vault server does not prove a Pod has received a new credential.

### 4.2. Vault is a service that must be operated

Evaluation covers availability, storage, backups, TLS, audit, seal/unseal or auto-unseal, auth methods, and recovery plans.

A `dev` server in a lab is insufficient proof of meeting production requirements. You may use a managed service or self-host depending on organizational context; record clearly who owns this part.

## 5. Choose the integration mechanism before comparing pros and cons

| Mechanism | What does Git contain? | Primary plaintext processing site | Who needs backend read/decrypt permissions? |
|---|---|---|---|
| SOPS at render step | Ciphertext and decryption config | Render environment, then target cluster | Plugin/render component |
| Vault via Argo CD Vault Plugin | Placeholders or references | Render environment, then target cluster | Plugin |
| Vault via operator in target cluster | CR referencing secret | Operator, Kubernetes Secret, workload | Operator or delegated identity |
| Vault Agent/CSI or direct app API calls | Config/references | Pod or runtime component | Appropriate workload/agent/driver |

These are architectures, not an absolute ranking table. SOPS can also be decrypted outside Argo CD if the organization has a proven controller or workflow for that purpose.

[Argo CD secret management documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/) recommends handling secrets in the target cluster rather than injecting values during manifest generation. One reason is that post-generation manifests may be cached in Redis and pass through `repo-server`.

That establishes a clear selection criterion: if the requirement is to reduce plaintext traversing the delivery control plane, evaluate operator/runtime integration before choosing a render-time plugin.

However, "not injecting plaintext during render" does not automatically prove no Argo CD component can read Secrets. Broad Kubernetes permissions, resource caches, and cluster admin permissions still require separate review.

## 6. Approach A: SOPS decrypted during the render step

One integration method uses tools like KSOPS with Kustomize or an appropriate Config Management Plugin to decrypt.

[KSOPS](https://github.com/viaduct-ai/kustomize-sops) is one example integrating SOPS with Kustomize. It is an add-on component, not a built-in SOPS decryption capability of every Argo CD install.

Data flow:

~~~text
Git ciphertext
  → repo-server/CMP receives source
  → tool with decrypt permission
  → manifest stream containing Secret
  → Argo CD compares and syncs
  → Kubernetes Secret
~~~

### 6.1. Conditions to verify

- Argo CD version and supported plugin mechanism.
- Compatible SOPS, Kustomize, and plugin versions.
- KMS identity or private key scoped strictly as needed.
- How the plugin receives files and renders the complete application.
- Where temporary plaintext, logs, and error output are stored.
- Protection of `repo-server`, Redis, and internal access paths.
- Permissions of anyone able to modify sources fed to the plugin.

Someone modifying the repository can influence inputs processed by a component with decrypt permissions. If the plugin also runs scripts from the repository or holds broad credentials, the trust boundary is wider than reading a single ciphertext file.

### 6.2. A CMP sidecar is not an arbitrary CR to apply

Modern Argo CD configures plugins inside sidecars per its sidecar mechanism. The `ConfigManagementPlugin` manifest in docs is a convention-based config, not a CRD to arbitrarily `apply` to the cluster.

[CMP documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/) describes entrypoints, config files, container permissions, and isolating temporary directories. Follow the active release rather than copying legacy `argocd-cm` plugin examples.

Do not open plugin execution broadly to every repository just so one app can decrypt. Use pinned tool images, managed wrappers, and explicit source scopes.

### 6.3. Decryption errors must be render errors

A proper integration must not turn KMS errors or missing `age` keys into a successful empty manifest set.

In pipeline chains, ensure shells propagate errors, check exit codes, and verify required output. Argo CD warns that a CMP producing empty output can lead to resource removal when prune conditions permit.

Do not wrap decryption commands with `|| true` or print a Secret with empty values just to "let sync continue." When secret data cannot be obtained, fail at the right layer.

## 7. Testing SOPS with lab data, without deploying to a cluster

The test goal is to prove:

~~~text
ciphertext can be created
+ authorized identity can decrypt
+ unauthorized identity is denied
+ no need to print plaintext to logs
~~~

Bash example on a lab machine with `age-keygen` and SOPS matching the chosen syntax. [SOPS v3.11.0](https://github.com/getsops/sops/blob/v3.11.0/README.rst) documentation describes selective encryption with `encrypted-regex`.

### 7.1. Creating lab data and a dedicated key

~~~bash
umask 077
LAB_ROOT="$(mktemp -d)"
mkdir -p "$LAB_ROOT/keys" "$LAB_ROOT/secrets"

age-keygen -o "$LAB_ROOT/keys/age.txt"
AGE_RECIPIENT="$(age-keygen -y "$LAB_ROOT/keys/age.txt")"

cat > "$LAB_ROOT/input-secret.yaml" <<'YAML'
apiVersion: v1
kind: Secret
metadata:
  name: catalog-demo
  namespace: catalog-lab
type: Opaque
stringData:
  password: demo-only-not-a-real-password
YAML

sops encrypt \
  --age "$AGE_RECIPIENT" \
  --encrypted-regex '^(data|stringData)$' \
  "$LAB_ROOT/input-secret.yaml" \
  > "$LAB_ROOT/secrets/catalog-demo.enc.yaml"
~~~

The data above is fake. The lab directory still holds the input file and private key; only the encrypted file is a candidate for the repository. Do not put the entire `LAB_ROOT` into Git or CI artifacts.

Metadata fields outside the regex remain readable. That is intentional in this example and must align with organizational metadata-protection requirements.

### 7.2. Testing decryption without printing values

~~~bash
export SOPS_AGE_KEY_FILE="$LAB_ROOT/keys/age.txt"

sops decrypt "$LAB_ROOT/secrets/catalog-demo.enc.yaml" > /dev/null
~~~

A successful exit code is evidence for this specific decryption test; it does not yet prove the Argo CD integration is correct.

Run negative tests in a separate environment without the private key, KMS credentials, or fallback decryption sources. Unsetting a single variable might not remove keys stored in other default locations.

### 7.3. Distinguishing types of rotation

- Updating recipients changes who can decrypt the file according to configuration.
- Rotating the data key changes the file's data encryption key.
- Changing the password on the target system is a separate operation.

A re-encryption does not automatically change the database password. Conversely, changing the database password without updating ciphertext leaves the deployment source holding an old value.

Commands like `sops updatekeys` and `sops rotate` must be used with specific intent, along with checking history and recoverability. Do not treat them as a button to "revoke all leaked copies."

## 8. Approach B: Vault via Argo CD Vault Plugin

Argo CD Vault Plugin reads placeholders/references and replaces them with data from the configured backend.

Typical flow:

~~~text
Git containing template
  → plugin authenticates to Vault
  → reads secret
  → substitutes placeholder
  → outputs manifest
  → Argo CD syncs
~~~

Illustrative template for reading:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: catalog
  annotations:
    avp.kubernetes.io/path: kv/data/apps/catalog
type: Opaque
stringData:
  password: <password>
~~~

`<password>` is a placeholder for the plugin mechanism in the example, not a real value. Verify path, KV version, and matching plugin configuration. Do not apply an unprocessed template directly and expect Kubernetes to call Vault on its own.

[How it Works documentation](https://argocd-vault-plugin.readthedocs.io/en/stable/howitworks/) describes placeholder substitution and error handling. Variable substitution can apply outside Secrets too, so control output to avoid accidentally putting sensitive data into ConfigMaps or annotations.

### 8.1. Vault is used, yet plaintext still passes through render

Using Vault as a backend does not automatically keep plaintext out of Redis, `repo-server`, or plugin output. This data path has trust points close to render-time SOPS, even though source secret management differs.

If choosing this approach, accept and protect those components in the security design rather than evaluating only the Vault server.

### 8.2. Vault value changes do not necessarily change Git

If a template references the "current value," the exact same Git commit can render different data at two different times.

The [plugin usage documentation](https://argocd-vault-plugin.readthedocs.io/en/stable/usage/#refreshing-values-from-secrets-managers) describes hard refresh to fetch new values without code changes. Do not assume all refresh loops, caches, and backend events automatically trigger identical new renders.

Decide explicitly whether to use fixed versions or latest values and how rotations are delivered to applications.

### 8.3. Grant permissions by path, not generic names

A token permitted to read all of `kv/data/*` can allow a template change to access more data than intended.

Bind plugin identities per application or managed scope, while also controlling who may edit references. Do not use a Vault root token as an Argo CD render credential.

## 9. Approach C: Vault via an operator in the target cluster

In this approach, Git holds reference declarations; Argo CD applies CRs. The operator reads Vault and creates/updates Kubernetes Secrets.

~~~mermaid
flowchart LR
    A[Git containing SecretStore and ExternalSecret] --> B[Argo CD applies CR]
    B --> C[Operator in target cluster]
    D[Vault] --> C
    C --> E[Kubernetes Secret]
    E --> F[Application]
~~~

You can evaluate External Secrets Operator or Vault Secrets Operator per requirements.

- [External Secrets Operator with Vault](https://external-secrets.io/latest/provider/hashicorp-vault/) provides a way to fetch data from Vault via operator CRs.
- [Vault Secrets Operator](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/vso) provides CRs and sync mechanisms tailored to Vault.

Do not assume the two operators share identical APIs, refresh behavior, lease renewal, or rollout controls. Pick and verify one specific mechanism.

### 9.1. Advantages of separating from render

Argo CD can apply reference configs without holding credentials to fetch values from Vault during manifest generation. Secret refresh can occur independently of application releases.

Still, there is an additional controller and authentication path to operate. The output Kubernetes Secret remains subject to API read permissions, backups, encryption at rest, and workload access.

### 9.2. Do not let two controllers write to the same Secret

If Argo CD manages a Secret directly, do not let another operator also manage data in that same Secret without transferring ownership.

A clean design:

~~~text
Argo CD manages reference CRs.
Operator manages output Secrets.
Application only consumes Secrets.
~~~

Argo CD showing `Synced` for an `ExternalSecret` does not prove the operator has fetched the data. Inspect CR status, the output Secret, and the application's credential usage results.

## 10. Example: External Secrets Operator reading Vault KV v2

The example uses `external-secrets.io/v1` per current docs. Clusters with older CRDs must use the served API or upgrade on schedule; do not just change the version string to silence errors.

Assumptions:

- Vault at an HTTPS endpoint with a valid trust chain.
- KV v2 mount named `kv`.
- Lab data at path `apps/catalog` with property `password`.
- Vault Kubernetes auth configured for the cluster.
- Role `catalog-reader` bound to the right ServiceAccount, namespace, and audience.
- ESO has permission to use the chosen authentication mechanism.
- Namespace `catalog` already exists.

### 10.1. Dedicated identity for reading secrets

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-secrets
  namespace: catalog
~~~

This identity does not automatically gain Vault read rights simply by existing in Kubernetes. Vault role, policy, and auth config must align.

An illustrative Vault KV v2 policy:

~~~hcl
path "kv/data/apps/catalog" {
  capabilities = ["read"]
}
~~~

This is a specific path-read policy; it does not cover creating auth roles or operating Vault. KV v2 API paths contain `data`; provider path parameters are not necessarily written the same way.

### 10.2. SecretStore

~~~yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: catalog-vault
  namespace: catalog
spec:
  provider:
    vault:
      server: https://vault.example.com
      path: kv
      version: v2
      auth:
        kubernetes:
          mountPath: kubernetes
          role: catalog-reader
          serviceAccountRef:
            name: catalog-secrets
            audiences:
              - vault
~~~

The endpoint is a placeholder. Audience must match the Vault role and version capabilities. [Vault Kubernetes auth docs](https://developer.hashicorp.com/vault/docs/auth/kubernetes) describe binding ServiceAccounts, namespaces, and authentication parameters.

Do not create an overly broad `ClusterRole` for all workloads just to fix an auth error. First determine which identity issues tokens, which identity performs `TokenReview`, and what permission is actually missing.

### 10.3. ExternalSecret

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: catalog-db
  namespace: catalog
spec:
  refreshPolicy: Periodic
  refreshInterval: 5m
  secretStoreRef:
    name: catalog-vault
    kind: SecretStore
  target:
    name: catalog-db
    creationPolicy: Owner
  data:
    - secretKey: password
      remoteRef:
        key: apps/catalog
        property: password
~~~

Here `path: kv` selects the mount; `remoteRef.key` is the key inside the mount per provider conventions. Do not blindly prepend `kv/data` to every path field without reading how the provider handles it.

`refreshInterval: 5m` is an illustrative parameter for static KV. It is not a full lease-renewal configuration for every dynamic secrets engine.

Per the [ExternalSecret API](https://external-secrets.io/latest/api/externalsecret/), refresh policies and target policies have specific meanings. With `creationPolicy: Owner`, understand output Secret ownership and the impact when an `ExternalSecret` is deleted/pruned.

### 10.4. Verifying without printing the password

~~~bash
kubectl -n catalog get secretstore catalog-vault

kubectl -n catalog get externalsecret catalog-db

kubectl -n catalog wait \
  --for=condition=Ready \
  externalsecret/catalog-db \
  --timeout=120s

kubectl -n catalog get secret catalog-db \
  -o go-template='{{if index .data "password"}}password key present{{else}}password key missing or empty{{end}}{{"\n"}}'
~~~

Operator `Ready` must be combined with the application authenticating successfully with the new credential. Do not dump the entire Secret or password to logs to prove it "synced."

## 11. Approach D: Vault Agent, CSI, or direct application reads

If the requirement is to avoid creating Kubernetes Secrets containing data, evaluate a suitable runtime path rather than syncing into Secrets.

[Vault Agent Injector](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/injector) can add an agent to a Pod and render data into a shared memory volume for containers to read as files.

Things to check:

- Can the application read files and reload when files change?
- Can the agent authenticate and renew/re-issue credentials?
- Do new Pods depend on Vault being available?
- How are startup, readiness, and token errors represented?
- Are files copied into logs, images, or other disks?
- Does the chosen CSI mechanism have an option that also syncs into a Kubernetes Secret?

Do not assume "using CSI" always means no Kubernetes Secret exists; configuration and driver determine behavior.

Applications calling Vault directly can actively manage lifecycles, but this adds responsibility to application code. Check whether the development team can implement and test that part.

## 12. Identities, policies, and multi-team setups

All architectures must answer the same question: can a Git change by Team A cause the integration component to fetch Team B's secrets?

With SOPS:

- Do keys or KMS policies separate environments/teams?
- Can someone authorized to run the plugin feed in other ciphertext?
- Are decryption credentials broader than the sources allowed to render?

With Vault:

- Are roles bound to specific ServiceAccounts and namespaces?
- Do policies constrain paths and capabilities appropriately?
- Can someone editing a `SecretStore`/reference select a broader identity?
- Are Kubernetes namespaces and Vault namespaces being confused?

With operators, a namespaced `SecretStore` does not guarantee remote paths are isolated if the backend identity still holds overly broad read rights. [ESO security guide](https://external-secrets.io/latest/guides/security-best-practices/) is the reference for reviewing tenant and controller permissions.

Beyond Secret read permissions, review workload creation permissions in the namespace: someone able to create Pods using an identity or mounting Secrets must be evaluated under the actual privilege model.

## 13. Rotation must reach the process using the data

A complete rotation chain:

~~~text
Backend rotates credential
  → integration fetches new value
  → file or Kubernetes Secret changes
  → application process uses new value
  → old credential is revoked as planned
~~~

Missing the process step is a common mistake.

- A running process's environment does not change automatically when a Secret changes.
- Volumes can update per Kubernetes mechanics, but the application still must read/reload appropriately.
- `subPath` mounts or separate copies have update limitations to account for.
- Database credentials in connection pools can persist longer than the source file.

Do not take a Secret with a new `resourceVersion` as proof every request uses the new credential.

With dynamic secrets, the integration must handle leases, renewability, expiration times, and re-issuance. [Vault Secrets Operator docs on Vault sources](https://developer.hashicorp.com/vault/docs/deploy/kubernetes/vso/sources/vault) distinguish static secrets from leased credentials; enable only features supported by your installed version.

Choose TTL alongside refresh intervals, rollout latency, and reload capability. Setting a very short TTL while an app reads environment variables only at startup can create a system that continuously uses expired credentials.

## 14. Git rollback does not mean secret rollback

With SOPS, reverting to an earlier commit can bring back old ciphertext. Yet the external password may already have been changed or revoked.

With a Vault reference pointing to "latest," reverting to the same old Git template can still fetch Vault's current value. With a reference pinning a KV version, that version must still exist and remain valid at the target system.

[Vault KV v2 documentation](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2) describes versioning of KV data. Do not infer from a KV record version that the credential can still log into the database.

A recovery runbook should record:

~~~text
Application revision:
desired secret reference/version:
credential source:
is the old credential still valid:
who can re-issue:
how to reload the application:
runtime conditions:
~~~

For dynamic credentials, recovery often means issuing a new valid credential rather than trying to revive a revoked lease.

## 15. Availability, bootstrap, and recovery

| Scenario | SOPS per chosen decryption method | Vault per chosen integration |
|---|---|---|
| Key backend unreachable | Local `age` differs from online KMS | May fail to fetch/renew secrets |
| Workload cluster lost | Needs ciphertext and decrypt permissions to recreate | Needs CRs, operator/runtime integration, and Vault auth |
| Argo CD control plane lost | Needs plugin/identity rebuilt if decrypted at render | Depends on operator vs. plugin path |
| Key or backend data lost | Git alone is insufficient | Git manifests alone are insufficient |
| Existing Secrets still in cluster | Can keep working if still valid | Can keep working if still valid; TTL is a separate factor |

Bootstrap design must avoid circular dependencies with no starting point—for example, a component needing Vault to fetch credentials while Vault only starts using that very credential.

Keep recovery plans for keys, auth config, backend storage, and bootstrap identities under separate administrative governance. Do not put root tokens or full unseal material in the same repository for "easy recovery."

Test cold starts: rebuild a lab environment from Git and permitted bootstrap elements. A system that works only because old tokens or Secrets already existed in the cluster has not proven recoverability.

## 16. Auditing and checking without spreading plaintext

Evaluate the ability to answer:

- Which identity decrypted or read the secret?
- Which secret/path did it access, and when?
- Did the operation succeed or get denied?
- Which application received the value?
- Who changed policies, recipients, or references?

Git records file or reference changes; it does not automatically log every runtime secret read. Vault/KMS maintain separate audit logs as configured. [Vault audit documentation](https://developer.hashicorp.com/vault/docs/audit) describes the components to operate for this path.

Observation practices should rely on metadata, conditions, and functional results. Avoid:

- Printing plaintext to compare in CI.
- Storing decrypted manifests as common artifacts.
- Capturing full environment variables or Secrets.
- Enabling shell tracing around credential-fetching commands.
- Putting secrets in resource names, URLs, or annotations for debugging convenience.

Hashing also does not make all values safe to publish, especially low-entropy inputs. Collect only necessary evidence and protect where evidence is stored.

## 17. Decision matrix for a concrete application

| Criterion | SOPS with suitable decryption | Vault with suitable integration |
|---|---|---|
| Static values tightly coupled to commits | Often suitable | Can use pins/references, requires design |
| Dynamic credential issuance | Not the role of file encryption | Suitable with supported engines and consumers |
| Few online services to operate | Potentially simpler with `age` | Requires Vault or equivalent service |
| Avoid plaintext through Argo CD render | Must decrypt outside render if choosing SOPS | Prefer suitable operator/runtime integration |
| Rotate values independently of Git | Needs workflow beyond fixed ciphertext | Fits designed backends and refresh |
| Centralized access auditing | Depends on key source and decryption path | Can use Vault audit when configured |
| Recovery | Needs files, keys/identities, and tools | Needs backend, auth, and integration components |
| Multiple teams | Must isolate decryption rights and sources | Must isolate roles/paths and reference rights |

Do not sum scores to override a mandatory requirement. If requirements forbid plaintext passing through render, a render-time option does not become acceptable just because it has fewer components.

SOPS and Vault can also coexist for different secret classes. For instance, a team uses encrypted files for certain separately managed bootstrap configs and Vault for runtime credentials. Each class still needs a clear authority and runbook.

## 18. Evaluation tests and migration plan

A meaningful test includes both success and failure cases:

| Test | Expected evidence |
|---|---|
| Read/decrypt with right identity | Required output or `Ready` status, no value leaked |
| Wrong identity | Denied at the appropriate policy layer |
| Team A requests Team B's path/key | No cross-boundary access |
| Backend temporarily unreachable | Error/cache behavior matches requirements |
| Secret rotates | Process actually uses new value |
| Old credential revoked | Consumer no longer relies on it outside design |
| Git rollback | Does not put system into using invalid credentials |
| Delete/prune CR or Secret source | Lifecycle impact understood beforehand |
| Environment rebuild | Bootstrap and recovery meet targets |

When migrating from direct Secrets to an operator, consider creating a new Secret with a distinct name, verifying data, and switching consumers in a controlled manner. Avoid letting Argo CD prune the old Secret while workloads still use it.

Do not let two controllers write to the same Secret during a "gradual migration" without ownership rules. For target policies like `Owner`/`Orphan`/`Merge`, read the operator version's documentation and test deletion impact before applying to critical secrets.

A final decision record should include:

~~~text
Secret requirements:
Selected option and topology:
Where plaintext appears:
Identities and permission scope:
Config source/tool versions:
Refresh, TTL, and reload:
Ownership and deletion policy:
Audit:
Bootstrap and recovery:
Tests executed:
Unproven limitations:
~~~

A good choice is one whose data path, access rights, and lifecycle you can explain clearly. SOPS clarifies managing ciphertext in Git; Vault provides a secret management and issuance service. The integration mechanism decides how they fit into the Argo CD flow, and verification decides whether that architecture meets your application's needs.