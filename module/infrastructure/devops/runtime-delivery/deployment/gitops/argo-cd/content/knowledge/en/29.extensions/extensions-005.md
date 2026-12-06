# Managing Credentials and Preventing Plugins from Accessing Out-of-Scope Repositories

A Config Management Plugin may need to read dependencies outside the source repository. Solving that with an org-wide shared token, mounting an entire SSH home directory, or letting apps choose arbitrary URLs can turn render privileges into read access to unrelated repositories.

This lesson designs credential scope for CMP, separates `repo-server` credential sharing from dedicated dependency credentials, and combines input validation, SCM permissions, network trust, and positive/negative verification. The goal is for the plugin to have only the capabilities needed for approved sources, with evidence that credential values are never exposed.

## 1. Repository scope must be enforced across multiple layers

| Layer | What it controls | What not to infer |
| --- | --- | --- |
| AppProject `sourceRepos` | Sources an Application is allowed to declare | Every Git URL invoked by plugins/Helm/Kustomize is checked against the same list |
| SCM credentials | Repositories/actions an identity is actually granted | A read-only token only reads the current app's repository |
| Plugin code/config | Dependency IDs, URL/refs, and renderer behavior | Marker discovery or plugin name is a security sandbox |
| TLS/SSH trust | Exact server/host key being connected to | Correct host means every repo on that host is permitted |
| NetworkPolicy/proxy/firewall | Egress to endpoints/protocols | A TCP 443 policy knows the repository path inside HTTPS |
| Filesystem/process | Secrets/credentials/sockets accessible to the process | A co-located Pod sidecar isolates all capabilities from repo-server by default |

Out-of-scope repositories can include another team's private repo, an unapproved public repo, or an endpoint used to receive exfiltrated data from the plugin. "Having no token to read that repo" does not stop a plugin from fetching public dependencies; "only reaching the Git host" does not restrict repository paths on the same host.

Define a concrete contract: which app/project, which source, which dependencies, which refs/contents, which credentials, which read/write actions, and where data enters manifests. Then place appropriate guardrails at each layer.

## 2. Separate source reader, dependency reader, and writer

```mermaid
flowchart LR
    A[Allowed Application source] --> R[repo-server clones with source reader]
    R --> W[Workspace passed to CMP]
    W --> P[Managed plugin]
    P --> G[Validated dependency mapping]
    G --> D[Permitted dependency repo]
    C[Dependency credential read-only to exact repo] --> D
    P -. not granted .-> X[Git write credentials or other teams' repos]
    P --> M[Verified manifest output]
```

Git sources already fetched by repo-server usually do not need to be re-cloned by the plugin. If rendering only requires local files already delivered to the workspace, set `provideGitCreds: false`, do not mount dependency credentials, and omit the ASKPASS socket.

When extra repositories are genuinely needed, prefer narrowing identities by repository and action, separate from image-updater or CI writers. Never hand push/merge/admin tokens to a dependency-reading plugin. Even "read-only" tokens can expose source code or sensitive configs if they cover too many repositories.

Identities that should generally remain independent:

| Identity | Illustrative need |
| --- | --- |
| Argo CD source reader | Clone declared config repo A |
| CMP dependency reader | Read approved repo B for rendering |
| Update/promotion bot | Open branches/PRs in config repo via separate workflows |
| Change approvers | Review/merge under branch policy |
| Kubernetes deploy identity | Apply output to allowed namespaces/kinds |

A GitHub deploy key is an example of a credential scoped to a single repository and optionally read-only; GitHub Apps/tokens likewise require proper scopes and installation/repository selection. Each SCM models permissions differently, so verify effective privileges rather than relying solely on token type names. See [GitHub deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys).

## 3. Understand `provideGitCreds` and ASKPASS accurately

### 3.1. Clone credentials are not shared by default

`ConfigManagementPlugin` provides the option:

```yaml
spec:
  provideGitCreds: false
```

If a plugin needs extra Git repositories, it must have an appropriate credential mechanism or deliberate sharing. `false` does not mean the process holds no credentials: Secret mounts, env vars, SSH agents, cloud identities, or other helpers can still grant access.

### 3.2. Enabling sharing elevates plugin privileges

When `provideGitCreds: true` is supported and configured, the credential repo-server used to clone the source is supplied to the plugin during execution via a Git ASKPASS mechanism. Credentials are retrieved on demand rather than proactively printed to environment variables or output. See [CMP: Provide Git Credentials](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#provide-git-credentials).

This is neither an instruction granting "all Argo CD secrets" nor an automatic ACL restricting every Git operation performed by the plugin. Effective boundaries still depend on the token/key, calling code, URL/protocol, and deployment version.

If the token cloning source A has read access to an entire repository group, sharing that token gives the plugin broader capability than needed merely to render A. Never equate an Application's URL scope with the cryptographic authority of a token.

### 3.3. The shared socket must be governed as an access capability

ASKPASS requires a socket between repo-server and the sidecar. Documentation recommends a dedicated volume for the socket, with `ARGOCD_ASK_PASS_SOCK` configured consistently on both containers when changing the path. Do not share repo-server's and plugin's `/tmp` volume merely for convenience in placing the socket.

Whoever can mount or reach the socket may gain credential-related capabilities in that flow. Mount it only for trusted plugins needing the feature; do not mount it into every sidecar. Verify file mode, UID/GID, Pod template, and supported version; never make the socket world-writable to fix a permissions error.

If sharing is unnecessary, keep `provideGitCreds: false` and omit this socket/helper path. Disabling the flag does not automatically remove Secret mounts or revoke tokens provisioned through other channels.

## 4. Credential templates and URL scopes do not replace SCM ACLs

Argo CD supports credential templates by URL prefix; the longest matching prefix template can be selected for repositories lacking specific credentials per tool rules. Setting overly broad host or organization prefixes can let multiple sources share the same identity. See [Private Repositories: Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Review all of the following:

- Prefix/template matching and specific repository credentials currently configured.
- Which repositories/organizations/installations the token/key can actually read/write in the SCM.
- Which plugins can receive or use that credential.
- Who can edit Applications, Projects, plugin configs, or secret references to change sources or identities.

Putting a full URL inside a Secret configures which credential the tool picks; it does not prove the provider restricted that credential to that single repo. Conversely, even a single-repo token still requires verifying the right TLS/SSH host so authentication material is never sent to an unintended endpoint.

Never embed tokens inside URLs like `https://user:token@host/repo.git`. They can leak into command lines, remote configs, error messages, or logs. Never place `.netrc`, `.git-credentials`, or shared SSH private keys inside the HOME directory of a renderer serving multiple trust domains.

## 5. Prevent out-of-scope URLs and dependencies

### 5.1. Use mapped IDs instead of freeform app-supplied URLs

A narrow contract lets the app pick `common-base`, while platform-managed image/config maps that ID to an approved repository and ref. Repo editors cannot pick scheme, userinfo, host, port, query, or redirect URLs.

```text
dependency ID: common-base
approved repository: https://git-lab.git-deps-lab.svc/team-a/common-base.git
approved ref/content: specific reviewed commit
credential: cmp-common-base-reader, read-only to this repository
allowed material: public/marker.txt of lab fixture
```

This is a lab example, not a built-in CMP field. CMP does not natively provide an `allowedRepositories` field replacing all the mechanisms above. If you write a guard, implement and test it while clearly distinguishing behavioral guards from provider/network boundaries.

### 5.2. If URLs must be accepted, parse and canonicalize properly

Simple substring/prefix matching often misses lookalike hostnames, userinfo, ports, unexpected schemes, path encoding, or URL rewriting. A URL allowlist must use a proper parser and defined normalization rules, rejecting out-of-contract structures rather than coercing ambiguous strings and continuing.

For instance, `https://git.example.com.evil.invalid/...` is not `git.example.com`. `file://`, local paths, SSH/SCP syntax, and Git remote helpers differ from HTTPS. Never pass user-chosen values as Git commands or options without validation.

Git supports protocol policies, credential helpers, and URL rewriting via config. Run tools with controlled environments/configs; never load arbitrary `.gitconfig`, helpers, hooks, or scripts from application sources. Shell quoting alone does not address full URL semantics or Git option parsing.

### 5.3. Indirect dependencies are also in scope

Submodules, Git LFS, Kustomize remote bases, Helm dependencies, and plugin downloads can trigger accesses beyond the initial repository. If unneeded, disable following them automatically. If needed, bring the entire graph into inventory, pin/version/verify, and grant specific permissions.

AppProject allowlists restrict only the initial Application source, not automatically every fetch performed by rendering tools; Argo CD highlights this in [Remote bases and Helm dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

## 6. Trust and transport when provisioning credentials

HTTPS requires valid CAs and hostnames; SSH requires verified `known_hosts`. Never use `SSL_NO_VERIFY` or `StrictHostKeyChecking=no` to work around an out-of-scope repo error. Adding the right CA does not fix expired certificates or wrong SANs; fix the endpoint/certificate itself.

When using Git over HTTPS without redirect needs, disable redirects in client configuration. If a provider requires a canonical URL, use the checked canonical URL to avoid credentials traversing unexpected paths. Limiting protocols and disabling recursive submodules belong in the client contract.

`credential.useHttpPath` helps Git distinguish contexts with paths per helper design, yet does not revoke a token's provider permissions. Any helper storing plaintext credentials on disk or env vars holding tokens still requires separate review. See [Git credentials](https://git-scm.com/docs/gitcredentials) and [Git config](https://git-scm.com/docs/git-config).

SSH agent forwarding lets recipients sign/authenticate through the agent without copying private keys. Never mount an administrator's agent socket into a shared plugin just to "avoid storing keys". With short-lived tokens or workload identities, still verify which Pod/container receives the identity and what permissions exist at the target service.

## 7. Network limits are an additional layer

Standard NetworkPolicies select Pods, not individual CMP containers inside the repo-server Pod. Egress allowed for repo-server can also be used by sidecars since they share a network namespace. Separating `/tmp`/filesystems does not isolate networking.

A TCP policy to a Git host only restricts endpoint and port. It does not inspect HTTPS paths to distinguish `common-base.git` from `private-team-b.git`. If both repos live on the same host, you need SCM ACLs, wrapper policies, or an application-layer-aware proxy by design.

When host/FQDN restrictions are needed, use platform-supported CNIs, proxies, or firewalls, accounting for DNS, TLS, redirects, changing IPs, and source NAT. NetworkPolicies are additive across allow rules; adding a strict policy does not narrow an existing allow-all rule. See [Kubernetes Network Policies](https://kubernetes.org/docs/concepts/services-networking/network-policies/).

If a plugin can be replaced with untrusted code, a wrapper inside the same process/image is not a sandbox against that code. Reduce credential/provider scope, limit egress, and separate renderers/instances by trust domain when security requirements demand it.

## 8. Lab: three repositories and two read-only identities

### 8.1. Lab contract

Use a dedicated Argo CD instance and three canary repositories managed by the lab platform; do not attempt to read other people's real repositories:

| Object | Scope |
| --- | --- |
| Kubernetes / CLI context | `gitops-lab` / `cmp-scope-control` |
| Lab Argo CD namespace | `argocd-cmp-scope-lab` |
| Workload namespace | `cmp-scope-workload` |
| Git host | `https://git-lab.git-deps-lab.svc` |
| Repo A | `/team-a/app-config.git`, contains Application source configuration |
| Repo B | `/team-a/common-base.git`, permitted dependency |
| Repo C | `/team-b/canary.git`, out-of-scope test repo with dummy data |
| Source reader | Argo CD can read A only |
| Dependency reader | CMP can read B only; cannot write B or read A or C |
| Plugin | `scoped-dependency-v1.0` |

A, B, and C reside on the same host to demonstrate that allowing host connectivity does not grant repository path permissions. The Git server already has valid TLS, authentication auditing, reader identities, and canary repos. Credentials belong to the lab with managed rotation/revocation; do not use personal org-wide PATs.

The platform prepares the Argo CD controller/CRDs, CMP runtime image, and SCM permissions. This lesson does not install a Git server or modify shared identities/providers. If you cannot create a token reading only B under your current provider model, choose another verified identity/architecture rather than substituting a broad token and claiming the lab achieved privilege boundaries.

### 8.2. Fixture data

Repo A contains:

```text
apps/scope-demo/
├── .cmp-scope
└── dependency.txt
```

`.cmp-scope` is a regular marker file. `dependency.txt` holds only one dependency ID:

```text
common-base
```

Repo B holds a `public/marker.txt` file containing non-sensitive data, such as:

```text
approved-common-base-v1
```

Repo C has its own harmless canary. Pin a reviewed 40-hex SHA-1 commit of B in the plugin's platform image/config. The lab intentionally uses the SHA-1 object format for example syntax; if your Git host uses another object format, update validation/tests accordingly rather than truncating commit IDs to force a pass.

Never place tokens or private keys in any fixture repo. The plugin fetches only one text blob from B, never checks out or runs scripts from the dependency, never follows submodules/LFS, and pulls no additional remote bases.

## 9. Lab renderer with fixed URL mapping

The scripts below are baked into the platform image at a verified digest, outside repos A/B so applications cannot alter them. Runtime requires `/bin/sh`, Git, `jq`, `cat`, `mktemp`, `mkdir`, `rm`, and `timeout` from the approved toolchain; UID 999 must be able to use the required mounts.

### 9.1. Guard checking source, destination, and dependency ID

`/usr/local/bin/cmp-scope-check`:

```sh
#!/bin/sh
set -eu

if [ "${ARGOCD_APP_SOURCE_REPO_URL:-}" != \
     'https://git-lab.git-deps-lab.svc/team-a/app-config.git' ]; then
    printf '%s\n' 'cmp-scope: source repository is outside the lab contract' >&2
    exit 1
fi
if [ "${ARGOCD_APP_NAMESPACE:-}" != 'cmp-scope-workload' ]; then
    printf '%s\n' 'cmp-scope: unexpected destination namespace' >&2
    exit 1
fi
if [ ! -f .cmp-scope ] || [ ! -f dependency.txt ] || [ -L dependency.txt ]; then
    printf '%s\n' 'cmp-scope: required regular source files are missing' >&2
    exit 1
fi

requested="$(cat dependency.txt)"
case "$requested" in
    common-base) ;;
    *)
        printf '%s\n' 'cmp-scope: dependency ID is not allowed' >&2
        exit 1
        ;;
esac
```

This is a small grammar for a text fixture you control. There is no `eval` and no URL interpolated from file contents; out-of-allowlist IDs are blocked before Git runs with credentials. If expanding the schema, use a size/type-bounded parser and defined normalization rather than adding ad-hoc string slicing.

`ARGOCD_APP_NAMESPACE` is the destination namespace in the build environment. Env variables injected by the Application are prefixed with `ARGOCD_ENV_`; do not allow apps to replace credential, helper, CA, or executable paths selected by the managed script.

### 9.2. Dedicated ASKPASS reading only dependency credential files

The lab does not use repo-server credential sharing. The helper below is a dedicated helper supplied by the platform for the plugin's Git client, reading Secret B at a fixed path:

```sh
#!/bin/sh
set -eu

case "${1:-}" in
    'Username for '*)
        cat /run/cmp-git/username
        ;;
    'Password for '*)
        cat /run/cmp-git/token
        ;;
    *)
        exit 1
        ;;
esac
```

Save inside the image as `/usr/local/bin/cmp-scope-askpass`, executable owned by the managed image. Prompt patterns must be tested against the packaged Git version; when a prompt does not match, the helper fails instead of returning tokens for arbitrary prompts.

Helper stdout is used by Git as credentials during authentication, not manifest stdout. Never run the helper manually in a terminal or log to "test the token", and never enable shell `xtrace`. This helper is not a URL policy; URL/protocol/client configs and provider ACLs outside it enforce those corresponding limits.

### 9.3. Generate fetches the exact repo/ref and reads only the selected blob

`/usr/local/bin/cmp-scope-render`:

```sh
#!/bin/sh
set -eu

/usr/local/bin/cmp-scope-check

approved_url='https://git-lab.git-deps-lab.svc/team-a/common-base.git'
approved_commit='ACTUAL_40_HEX_COMMIT_B'
case "$approved_commit" in
    ''|*[!0-9a-f]*)
        printf '%s\n' 'cmp-scope: the platform must configure a real approved commit' >&2
        exit 1
        ;;
esac
if [ "${#approved_commit}" -ne 40 ]; then
    printf '%s\n' 'cmp-scope: invalid approved commit length' >&2
    exit 1
fi

workdir="$(mktemp -d /tmp/cmp-scope.XXXXXX)"
trap 'rm -rf "$workdir"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$workdir/home"

export HOME="$workdir/home"
export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_TERMINAL_PROMPT=0
export GIT_ASKPASS=/usr/local/bin/cmp-scope-askpass
export GIT_SSL_CAINFO=/run/cmp-trust/ca.crt
unset GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS GIT_DIR GIT_WORK_TREE
unset GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL GIT_CURL_VERBOSE GIT_SSL_NO_VERIFY

git_scoped() {
    timeout 15s git \
        -c credential.helper= \
        -c credential.useHttpPath=true \
        -c http.sslVerify=true \
        -c http.followRedirects=false \
        -c protocol.allow=never \
        -c protocol.https.allow=always \
        -c submodule.recurse=false \
        -c core.hooksPath=/opt/cmp/empty-hooks \
        "$@"
}

git_scoped clone --no-checkout --no-recurse-submodules -- \
    "$approved_url" "$workdir/dependency"
resolved="$(git_scoped -C "$workdir/dependency" \
    rev-parse --verify "$approved_commit^{commit}")"
if [ "$resolved" != "$approved_commit" ]; then
    printf '%s\n' 'cmp-scope: approved commit was not resolved exactly' >&2
    exit 1
fi

blob_size="$(git_scoped -C "$workdir/dependency" \
    cat-file -s "$approved_commit:public/marker.txt")"
if [ "$blob_size" -gt 1024 ]; then
    printf '%s\n' 'cmp-scope: lab marker is larger than allowed' >&2
    exit 1
fi
git_scoped -C "$workdir/dependency" show \
    "$approved_commit:public/marker.txt" > "$workdir/marker.txt"

jq -n --rawfile marker "$workdir/marker.txt" \
    '{apiVersion:"v1",kind:"ConfigMap",metadata:{name:"cmp-scope-result",namespace:"cmp-scope-workload"},data:{"dependency-marker":$marker}}'
```

Substitute the real `approved_commit` when building/releasing the plugin before running. The placeholder guard makes the example fail if the platform has not filled in the ref. If the commit is absent from the clone or the blob does not exist, the script must fail; never fall back to `HEAD`/`main`, as that would consume unapproved content.

Cloning with `--no-checkout` prevents executing dependency contents as a program. `git show` reads the blob at a fixed path, and `jq` serializes the data into a JSON ConfigMap; file contents never become shell commands. Only use the public lab file since the data enters manifests and the cluster.

Specific Git/timeout and config flags must be verified against your packaged runtime. This snippet illustrates a governed client for a narrow fixture, not a sandbox against replaced plugin code. Do not allow apps to inject extra `git -c`, trace/helper env vars, proxies, or URL rewrites outside the image contract.

An empty `credential.helper` avoids default stored/shared helpers; a private `HOME` and disabled system/global configs isolate the lab flow. Provider ACLs remain the true boundary whenever code can read token B; scripts cannot revoke the token's own permissions.

### 9.4. CMP configuration

`plugin.yaml` inside the sidecar:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: scoped-dependency
spec:
  version: v1.0
  discover:
    fileName: .cmp-scope
  init:
    command:
      - /usr/local/bin/cmp-scope-check
  generate:
    command:
      - /usr/local/bin/cmp-scope-render
  preserveFileMode: false
  provideGitCreds: false
```

This is a config file, not a CRD to apply. `init` fails early; `generate` re-runs the contract check so standalone script tests cannot bypass the guard. No Git fetches occur during discovery because discovery runs for multiple evaluations and is not where tokens should be used.

The image must contain an empty `/opt/cmp/empty-hooks` directory created by the platform, executable scripts, `HOME`/config paths compatible with UID 999, and pinned tools. Application sources must not modify the plugin's image, configs, or scripts.

## 10. Provision Secrets to the exact container, not Pod-wide out of habit

The platform creates a separate Opaque Secret `cmp-common-base-reader` in `argocd-cmp-scope-lab` via the secret management system, containing `username` and `token` keys. Do not label it as an Argo CD `repository` secret type merely for convenience: it is a dependency client credential inside the lab, not a repository config for Argo CD to auto-discover.

Place the public CA bundle in ConfigMap `cmp-git-ca`, key `ca.crt`. Confirm token/key B can read only repo B in the SCM, has expiry/rotation appropriate to the credential type, and cannot push, merge, or read C. Check metadata and identity ID via administrative channels; do not print Secret YAML to inspect the token.

Mounts to add to the sidecar already registered via the proper CMP mechanism:

```yaml
spec:
  template:
    spec:
      securityContext:
        fsGroup: 999
      containers:
        - name: scoped-cmp
          image: registry.example.com/platform/scoped-cmp@sha256:ACTUAL_IMAGE_DIGEST
          command:
            - /var/run/argocd/argocd-cmp-server
          env:
            - name: ARGOCD_EXEC_TIMEOUT
              value: 60s
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            runAsGroup: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: [ALL]
          volumeMounts:
            - name: cmp-dependency-reader
              mountPath: /run/cmp-git
              readOnly: true
            - name: cmp-git-trust
              mountPath: /run/cmp-trust
              readOnly: true
            - name: cmp-scope-tmp
              mountPath: /tmp
      volumes:
        - name: cmp-dependency-reader
          secret:
            secretName: cmp-common-base-reader
            defaultMode: 0440
            items:
              - key: username
                path: username
              - key: token
                path: token
        - name: cmp-git-trust
          configMap:
            name: cmp-git-ca
        - name: cmp-scope-tmp
          emptyDir:
            sizeLimit: 256Mi
```

This is a fragment for credentials, trust, and `/tmp` to merge into the platform's complete sidecar configuration. You still need `var-files`/binary, the `plugins` socket, `plugin.yaml` at the right CMP path, resource limits, and release rollout/recovery; do not apply this fragment as a full Deployment.

Mount the Secret only into the container needing it; do not mount it into the `repo-server` container or every sidecar for "consistency". Verify actual volume permissions with UID/GID rather than running `chmod 777`. Do not add the shared ASKPASS socket because the lab uses dedicated credential B and `provideGitCreds: false`.

Any sidecar with read permission on the token file allows code running in that sidecar to read the token; file mounts do not restrict access to only a single Git call. `readOnly` prevents writes via the mount, not reading or exfiltration. Therefore trusted images/scripts, provider ACLs, egress controls, and exec/debug permissions remain mandatory in the threat model.