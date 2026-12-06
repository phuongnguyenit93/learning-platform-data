# Connecting a Public or Private Git Repository

Argo CD needs to read a Git repository to fetch the desired configuration of an application. Public repositories usually do not require credentials; private repositories need an identity granted read access. In both cases, Argo CD must still be able to connect to the Git server and verify the right server before fetching content.

This lesson walks through connecting Git over HTTPS or SSH, checking access from the Argo CD side, and attaching that source to an Application. The verification goal is that Argo CD can read and generate manifests from the chosen source; syncing workloads to Kubernetes is the next step.

## 1. A Successful Connection Consists of Multiple Independent Layers

The basic flow:

```text
You use CLI/UI -> Argo CD API
Argo CD repo-server -> Git server -> content at revision/path
Application controller -> reconciles against the target cluster
```

The repo-server holds the working copy/cache of the source and generates manifests according to the Application configuration. Being able to clone the repository on your laptop does not prove the repo-server can access it: your laptop may use a different VPN, SSH agent, Git credential helper, or trust store. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

When preparing a source, distinguish these layers:

| Check layer | Question |
| --- | --- |
| Address and network | Is the clone URL right, and do DNS/routing/proxy allow Argo CD to reach the Git server? |
| Server trust | Is the HTTPS certificate or SSH host key right and trusted? |
| Authentication | Is the token, SSH private key, or other mechanism valid? |
| Repository read access | Does that identity have permission to read the right repository and dependent content? |
| Argo CD policy | Does the AppProject allow the Application to use this source? |
| Revision/path/render | Does the ref exist, is the directory right, and can manifests be generated? |

Do not fix every error by editing credentials. For example, a timeout can occur even before authentication; a render error can happen after Git has already been read successfully.

## 2. Preparing the URL and Access Scope

### 2.1. Use the Clone URL, Not the Web Page URL

Common forms:

```text
https://git.example.com/platform/gitops-demo.git
git@git.example.com:platform/gitops-demo.git
ssh://git@git.example.com:2222/platform/gitops-demo.git
```

The `git.example.com` URLs are examples that must be replaced. Do not use a file-viewer page URL like `/blob/main/...` or a commit-comparison URL as `repoURL`. Directory and revision are declared separately in the Application.

For Git servers that require the `.git` suffix, use the full clone URL to avoid redirects. Some systems, typically GitLab, return a redirect when this suffix is missing and Argo CD does not follow that redirect. SSH on a non-default port requires the `ssh://...:port/...` form; the scp-like `git@host:path` form does not express a port that way. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### 2.2. Prepare an Identity Dedicated to Reading

For a private repository, use a token or deploy key granted appropriate read permissions, with an owner and a revocation/rotation procedure. Do not use Git write permissions solely so Argo CD can read manifests. Any need for another tool to update Git is a separate flow requiring its own permissions.

You also need an Argo CD account with permission to manage repositories within the assigned scope. Repository administration permissions in Argo CD are different from Git read permissions granted by the Git provider. When working in a shared team environment, use the assigned lab repository and project instead of expanding instance-wide permissions yourself.

Do not place tokens in URLs like `https://user:token@host/...`, in Application YAML, or in Git contents. Users with permission to read Application configurations should not thereby be able to see source credentials.

## 3. Connecting a Public Repository over HTTPS

Assume the CLI is already logged into the right Argo CD server. You can register the official example repository:

```bash
argocd repo add https://github.com/argoproj/argocd-example-apps.git --type git
argocd repo list
```

Do not pass a username/password for a public source if there is no other authentication requirement. `--type git` clarifies the source type; this is not a Helm repository even though a Git repository may contain Helm charts. Syntax and options for adding sources are in [argocd repo add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_add/).

An Application can reference a public Git repository without separate credential configuration. Explicit registration in the lab lets you inspect and verify source details. If the repository is already in the instance, inspect the existing configuration instead of adding it again with an overwrite option.

Refresh the connection check:

```bash
argocd repo get https://github.com/argoproj/argocd-example-apps.git --refresh hard
```

Read the status along with the message. A passing connection only says Argo CD could access the source at check time; it does not yet confirm a specific application directory or that manifests are valid. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

A public repository can still fail due to DNS, proxy, certificates, service rate limits, or lack of Internet egress. Do not immediately add a token when you see a connection error; read the message to identify which layer is failing.

## 4. Connecting a Private Repository over HTTPS

### 4.1. Choosing Username/Token per Git Provider

With many Git services, an access token is used in the password field of the HTTPS connection; the username and token permissions must follow the provider's rules. Do not assume one token works across every organization or every repository. Check repository scope, read permissions, expiration, and organization requirements such as SSO authorization if applicable.

The CLI can prompt for a password when you supply a username without passing `--password`. For example, with a lab username `git-reader` accepted by the provider:

```bash
argocd repo add https://git.example.com/platform/gitops-demo.git --type git --username git-reader
```

Enter the token at the password prompt in the interactive terminal session. Do not type the token into the URL or paste a real token into command examples. The prompt behavior is shown in the CLI source code. For other versions, check the corresponding help/usage; the UI also provides fields for entering credentials. [Repository CLI password prompt](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/cmd/argocd/commands/repo.go)

After adding, check the exact URL:

```bash
argocd repo get https://git.example.com/platform/gitops-demo.git --refresh hard
```

If the provider returns “repository not found”, the repository may be wrong or the identity may not be allowed to know the repository exists. Check the URL and the permissions of the exact identity Argo CD is using, not just the account logged into your browser.

### 4.2. An Internal CA Is Different from an Access Token

For HTTPS Git using an internal CA, obtain the trusted CA/certificate via your admin team's channel and add it for the Git server hostname:

```bash
argocd cert add-tls git.example.com --from ./git-ca.pem
```

The PEM file here is server/CA trust data, not a private key and not a token. The servername argument is the hostname, not the full URL with the repository path. The command has options to update an existing certificate; inspect the existing configuration before replacing it. [argocd cert add-tls](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-tls/)

Do not use skipping certificate verification as a default configuration to bypass trust errors. If the hostname does not match the certificate or the certificate has expired, fix the actual cause; adding a CA does not automatically fix every TLS error.

Also distinguish the CLI `--insecure` flag when calling the Argo CD API from the server-side Git HTTPS verification configuration. They belong to two different hops. HTTPS using a client certificate for authentication is yet another mechanism, not equivalent to adding a trusted CA.

## 5. Connecting a Private Repository over SSH

### 5.1. Distinguishing Three Types of Keys

| Component | Where used | Purpose |
| --- | --- | --- |
| Read identity's public key | Added to a deploy key/account at the Git provider | Lets the Git server recognize the authorized identity |
| Corresponding private key | Argo CD credentials configuration | Proves identity during SSH connection |
| Git server's public host key | Argo CD known hosts list | Helps Argo CD verify the right Git server |

Adding a deploy key at the Git provider does not make Argo CD trust the host. Conversely, adding a host key does not grant repository read access. Both parts must be prepared independently.

Use a key dedicated to this flow, grant repository read access at the Git provider, and store the private key in an appropriate credentials management mechanism. Do not paste the public key into the private key field; likewise, do not treat an SSH agent on your laptop as proof that the repo-server has the key.

### 5.2. Preparing Verified Known Hosts

Obtain the host key or fingerprint from the Git provider's documentation/trusted channel or your admin team. If collecting keys over the network with `ssh-keyscan`, the collected output must be cross-checked before trusting; scanning itself does not verify host identity.

Once you have a `git-known-hosts` file in valid OpenSSH format with the right host/port:

```bash
argocd cert add-ssh --batch --from ./git-known-hosts
argocd cert list --cert-type ssh
```

The import command uses known_hosts data; with the CLI/UI, unhashed hostname input is what the documentation recommends. If using a custom SSH port, the entry must match how the actual host/port is identified. [argocd cert add-ssh](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-ssh/)

When a host key changes, verify that it is a legitimate change before updating trust. Do not remove host key verification just because you hit a “known hosts” error.

### 5.3. Supplying the Private Key for the Connection

Assuming `./keys/argocd-repo-key` is an authorized lab private key file, readable on the machine running the CLI, and in a format/mechanism supported by the installed version:

```bash
argocd repo add git@git.example.com:platform/gitops-demo.git --type git --ssh-private-key-path ./keys/argocd-repo-key
```

For port `2222`, replace the URL with the full SSH form:

```bash
argocd repo add ssh://git@git.example.com:2222/platform/gitops-demo.git --type git --ssh-private-key-path ./keys/argocd-repo-key
```

Choose the URL that matches your environment and run one command—do not add both as two backups of the same source. The key file is used by the CLI to configure credentials in Argo CD; it does not ask the repo-server to look for a file at the same path inside its container. Do not commit this file into a manifest repository.

If the key is passphrase-protected or depends on a local agent/software, verify whether that mechanism is supported by Argo CD in the credential model being used. Do not assume an `ssh` command that succeeds locally can be reproduced inside a non-interactive service.

## 6. Performing the Same Task via the UI

If using the UI instead of the CLI:

1. Open Settings, then the Repositories section of the right Argo CD instance.
2. Choose to connect Git using the appropriate HTTPS or SSH method.
3. Enter the clone URL and project scope if your organization requires project-scoped repositories.
4. For HTTPS, enter the username and token/credentials per the provider. For SSH, provide the private key corresponding to the granted permissions.
5. Configure HTTPS/SSH trust in the Certificates section if required by your environment, then test the connection and save.
6. Review the repository status together with its specific message.

Button names and layout may vary by version. Once configured via one method, use the other method to inspect if needed; do not create competing credential entries without knowing which one is in use.

With a GitHub App or cloud identity mechanism, use the credential type supported by your Argo CD version and the Git provider's workflow. For example, a GitHub App must be installed on the repositories it is allowed to access; a valid App ID and key do not prove the installation has been granted the source you need to read. An organization may choose this mechanism over personal tokens, but the basic lab only needs one provisioned authentication method.

## 7. Managing Repositories and Credentials Declaratively

### 7.1. Repositories Are Represented by Specifically Labeled Secrets

Example declaring a public repository with no credentials:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-example-apps
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/argoproj/argocd-example-apps.git
```

For a private repository, the corresponding credential data can be `username`/`password`, `sshPrivateKey`, or fields for another mechanism. No credential fields belong in an Application's `spec.source`. Repository Secrets and credential templates are described in [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories).

This is an alternative to registering via CLI/UI, not a requirement to create an extra Secret with the same URL after already configuring the source. Choose one clear source of management to avoid duplicate configurations or overwritten updates.

### 7.2. A Secret Does Not Turn Plaintext into Securely Encrypted Data

`stringData` accepts string values and Kubernetes converts them into the Secret representation; base64 data in `data` is not secure encryption. Do not commit real tokens/private keys in Secret YAML merely because its kind is Secret. Use your platform's secret management mechanism, restricted read permissions, and appropriate protection settings. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

When bootstrapping Argo CD, ensure read credentials are supplied from an already available source. If the required Secret resides solely inside the very private repository that is not yet accessible, you create an unbootstrappable circular dependency.

## 8. Shared Credential Templates by URL Prefix

If multiple repositories share the same identity, Argo CD supports credential templates using a Secret labeled `argocd.argoproj.io/secret-type: repo-creds`. The template holds the URL prefix and credentials, while matching repositories may omit repeating separate credentials.

Conceptual example: a template for `https://git.example.com/platform/` is intended for repositories under that prefix. Choose a sufficiently narrow prefix, and review the real URLs and identity permission scope; an overly broad prefix can apply credentials outside the intended repository set.

The template is selected by longest matching prefix. A repository with its own credentials will not automatically drop them to use a template. Therefore, when a template is fixed yet a repository still fails, check which credential source is actually being applied. [Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates)

Templates only help supply credentials; they do not create Git permissions at the provider and do not replace AppProject source rules. That a template exists also does not prove a specific repository can connect; you must test using the repository URL you need.

## 9. Attaching the Git Source to an Application and Checking Render

### 9.1. Matching Project Source Permissions

AppProject has `sourceRepos` to restrict allowed sources. A repository that connects successfully in Settings can still be rejected by the Application's project. A project-scoped repository also requires the Application to use the corresponding project. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Review both the URL and the project: an HTTPS URL and an SSH URL are two distinct reference forms with different credential/trust selection behavior. Switching protocols in `repoURL` requires reviewing both connection config and allowlist rules, not just editing a string.

### 9.2. Lab Application Solely for Verifying the Source

Assume Argo CD is installed in `argocd`, project `default` allows the source/destination, namespace `gitops-demo` has been provisioned, and the local cluster is managed. Create `source-check-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-check
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

`repoURL` selects the repository; `targetRevision` selects the ref/commit; `path` selects the directory relative to the repository root at that revision. These are three separate parts. The lab uses `HEAD` to read the example source; when version control is needed, choose a ref/SHA per your release workflow. Source structure is described in [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The Application does not enable automated sync. On the cluster context where Argo CD is installed, validate and apply:

```bash
kubectl apply --dry-run=server -f source-check-application.yaml
kubectl apply -f source-check-application.yaml
argocd app get source-check --app-namespace argocd --refresh
argocd app manifests source-check --app-namespace argocd
```

`app manifests` lets you inspect the application manifests generated from the source, helping catch path/renderer issues beyond the connection layer. Output from a real application may contain sensitive data; view it only in authorized environments and do not paste raw contents into public reports. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

With your own private repository, replace `repoURL`, revision, and path with the connected source, check the project, and repeat using an appropriate lab Application. Do not change the URL of a production Application just to test new credentials.

### 9.3. Understanding the Limits of the Result

If the repo connection passes, the Application fetches the right revision, and manifests render, you have verified the source read path required for the lab. That does not yet prove it can sync to the cluster, that Pods will run, or that image pulls will succeed.

Git credentials used by Argo CD are also different from `imagePullSecrets` used by kubelet to pull container images. A readable private repository does not automatically grant the cluster permission to pull images from a private registry.

If the source uses submodules, chart dependencies, or inputs from other repositories, verify those dependencies during an actual render. Access to the main repository does not guarantee all secondary sources are accessible.

## 10. Isolating Connection and Source Errors

| Symptom | What to check |
| --- | --- |
| DNS error, timeout, connection refused | Host/port, DNS, egress, proxy, and routing from Argo CD to Git |
| Redirect or URL returning an HTML page | Clone URL, `.git` suffix, web URL used by mistake |
| HTTPS x509 unknown authority | Trusted CA on the Argo CD side for the right Git hostname |
| Expired certificate or hostname mismatch | Actual certificate/hostname; do not just add a token |
| Authentication required, 401/403 | Method, username, token, expiration, and organization/repository permissions |
| Repository not found | Right path and visibility/access of the configured identity to the repository |
| SSH host key verification failed | Host/port and verified known_hosts |
| Permission denied publickey | Private key, public key added at provider, SSH username, and read access |
| New template not being used | URL prefix and repository-specific credentials |
| Repo passes but Application rejected | `sourceRepos`, project scope, and Application project |
| Cannot find revision/path | Ref exists on remote, content is pushed, path is right at that revision |
| Manifest generation error | Source files, renderer tool, and dependencies; do not conflate with credential errors |

To recheck the source list without relying indefinitely on cached status:

```bash
argocd repo list --refresh hard
```

The command refreshes connection status. With many sources, prefer querying the specific URL under investigation to keep output readable. Do not paste tokens, private keys, or Secret exports into tickets; record the URL without credentials, check timestamp, error type, and the message with secrets stripped. [argocd repo list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_list/)

## 11. Keeping Connections Working After Initial Setup

Document the access method, repository/project scope, credential owner, expiration, and rotation procedure. When replacing a token/key, update it at the authoritative credential source, verify the new connection, and render a representative application before revoking the old one per team procedure.

If a credential template is shared across multiple repositories, check all sources affected by that change. If the Git host rotates its CA/host key, handle trust using verified information; do not mix changing host trust with changing user permissions when they are unrelated.

At the end of the lab, remove lab-specific registrations or credentials only after confirming no other Application depends on them. Removing a source configuration does not automatically delete running workloads and is not an application rollback operation.

You should be able to prove four things after this lesson: which clone URL Argo CD is using; which identity is granted read access; by which mechanism the server is trusted; and which revision/path the Application fetched and what it rendered. This is the foundation for continuing application delivery with GitOps using public or private sources.
