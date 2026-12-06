# Authenticating Git with HTTPS Tokens, SSH Keys, or GitHub Apps When Supported

## Lesson Objectives

After this lesson, you can choose an appropriate Git authentication method for Argo CD, understand the credential fields in a repository Secret, separate authentication from server identity verification, and diagnose source access errors without confusing them with Kubernetes deployment permissions.

This lesson belongs to the **Deployment Sources** chapter of the `DEVOPS_ARGO_CD` module. GitOps requires Argo CD to read configuration sources in a controlled way; user credentials on a laptop do not automatically become the repo-server's credentials.

## 1. Where Does Git Authentication Sit in the Deployment Flow?

```mermaid
flowchart LR
    APP[Application: repoURL, revision, path] --> ARGO[Argo CD fetches and renders source]
    CREDS[Managed credential for repository] --> ARGO
    TRUST[TLS trust or SSH host key] --> ARGO
    ARGO --> GIT[Git server]
    GIT --> MAN[Desired manifests]
    MAN --> SYNC[Kubernetes reconciliation and sync flow]
```

There are at least three separate questions:

| Question | Handling layer |
| --- | --- |
| Can it reach the Git server? | DNS, network, proxy, and endpoint |
| Does the server have the expected trusted identity? | TLS certificate or SSH host key |
| Is Argo CD allowed to read the repository? | Credential, permissions, and Git provider policy |

After fetching the source successfully, the AppProject and Kubernetes permissions must still allow deployment. A Git read token does not grant permission to create a Deployment; broad Kubernetes permissions likewise cannot fix an expired Git token.

Argo CD supports HTTPS and SSH Git credentials, as well as GitHub Apps for eligible GitHub sources. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 2. Choosing a Method by Source Type and Management Responsibility

| Method | Primary credential | Suitable when | Operational considerations |
| --- | --- | --- | --- |
| HTTPS token | Provider-specific username and access token | Infrastructure allows HTTPS and has an appropriate token issuance mechanism | Repository/permission scope, expiration, and token owner |
| SSH key | Private key of an identity/deploy key | Git provider supports SSH and the key model fits | Public key at provider, private key, and known hosts |
| GitHub App | App ID, installation, and App private key | GitHub.com or supported GitHub Enterprise with the App installed | App permissions, installed repo set, and key/token lifecycle |

When Argo CD only reads configuration, start with read access to the required repositories. Other tools that write back to Git, such as an image update flow, have different permission needs; do not grant write access to every connection merely because they all participate in GitOps.

GitHub distinguishes a PAT tied to its creator from a GitHub App for long-lived/organizational integrations. Fine-grained PATs can restrict repositories and permissions, though this depends on provider support and organizational policy. [Managing PATs on GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).

No single method automatically fits every provider. A GitHub App is not a universal credential for every Git server simply because a repository uses HTTPS.

## 3. How Does Argo CD Store Repository Credentials Declaratively?

A repository can be configured using a Secret in the namespace managing Argo CD. The following label tells Argo CD the configuration type:

```yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: repository
```

Fields such as URL, repository type, and credentials live in the Secret data according to the supported schema. [Declarative Setup for repositories](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

In the examples below:

- The illustrative namespace is `argocd`.
- Domains/repositories and IDs are example values.
- `REPLACE_WITH_...` values must be provisioned from your secret management mechanism; the samples are not working credentials yet.
- Do not commit files containing real plaintext tokens or private keys to a configuration repository.

`stringData` makes entering strings easier when creating a Secret, but does not securely encrypt the data. Base64 in the `data` field also does not turn a token into data safe to publish. Use a Secret management mechanism suited to your environment and Kubernetes access controls.

## 4. HTTPS Token: Separating the URL and Authentication Details

The Application source only needs the repository URL:

```yaml
source:
  repoURL: https://github.com/example-org/catalog-deploy.git
  targetRevision: main
  path: environments/dev
```

Credentials can be managed separately:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-git-https
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/catalog-deploy.git
  username: REPLACE_WITH_PROVIDER_USERNAME
  password: REPLACE_WITH_READ_ONLY_TOKEN
```

The name `password` is Argo CD's credential field; the value can be a token as required by the Git provider, not necessarily a web login password.

Preparation steps:

1. Identify the account/identity or token type allowed by the organization.
2. Select the repository and permissions needed to read Git content.
3. Configure expiration, approval, or organization conditions if any.
4. Provision the credential into Argo CD via a managed mechanism.
5. Verify the connection and the Application's ability to generate manifests.

Do not embed a token in a URL like `https://token@...` and save it into an Application. The URL should describe the source; secrets should go through the credential channel.

A valid, unexpired token can still fail to read a repository if the owner loses access, the token is not approved, or the repo scope is wrong. On GitHub, a token does not grant permissions beyond those of its owner. [PAT behavior and permissions](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).

With GitLab or other providers, special usernames and token scopes may differ. Follow the corresponding provider documentation instead of mechanically copying a GitHub username.

## 5. SSH Key: Public Key at the Provider, Private Key at Argo CD

With SSH, the Git server authenticates based on keys. Argo CD needs the private key matching the authorized public key.

```text
Public key  → registered at the Git provider under an identity/deploy key model
Private key → provisioned exclusively to Argo CD via a Secret mechanism
Host key    → Git server identity trusted by Argo CD
```

A client public key and an SSH host key are two different types of keys. The client's public key lets the server authenticate Argo CD; the host key helps the client authenticate the server.

Sample repository Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-git-ssh
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: git@github.com:example-org/catalog-deploy.git
  sshPrivateKey: |
    REPLACE_WITH_SUPPORTED_SSH_PRIVATE_KEY
```

When supplying a real key, preserve exact formatting and line breaks; use an algorithm/format supported by your Argo CD version and Git server. If a key requires decryption or special interaction, verify support before choosing it for automation.

On GitHub, a deploy key attaches a public key directly to a single repository; a read-only model can be used when only fetching configuration. The private key must be managed on the consumer side. [Managing Deploy Keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys).

For servers using a non-standard SSH port, use a URL that specifies the port explicitly, for example:

```text
ssh://git@git.example.com:2222/platform/catalog-deploy.git
```

The scp form `git@host:path` has no slot to express a port like the URL above. Choose a URL that matches the actual connection.

## 6. GitHub App: Permissions by Installation Instead of a Personal Password

Argo CD can use a GitHub App for repositories on GitHub.com or GitHub Enterprise when supported by the configuration. The minimum permission noted in Argo CD documentation for reading Git is `Contents: Read-only`; the App must also be installed with access to the required repositories. [GitHub App Credential](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Components to distinguish:

| Component | Meaning |
| --- | --- |
| App ID | Identifier of the GitHub App |
| Installation ID | Identifier of an App installation on an account/organization |
| App private key | Enables authenticating as the App to obtain the corresponding credential |
| Installation access token | Token used with the permissions and repositories of the installation |

GitHub supports using installation access tokens for Git over HTTP, and those tokens are short-lived. Argo CD integrates the App method to run the proper authentication flow; the App's private key remains a secret that must be managed. [Authentication as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation).

Sample Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-github-app
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/catalog-deploy.git
  githubAppID: "123456"
  githubAppInstallationID: "7890123"
  githubAppPrivateKey: |
    REPLACE_WITH_GITHUB_APP_PRIVATE_KEY
```

The IDs only illustrate the format and cannot be used for real connections. An App key is different from a deploy key's SSH private key; do not swap them merely because both are PEM/key blocks.

With GitHub Enterprise, you may also need the right base API URL, for example the field:

```yaml
githubAppEnterpriseBaseUrl: https://ghe.example.com/api/v3
```

The API address is different from the repository URL. Check version, provider, and proxy/CA settings if enterprise uses internal infrastructure. [Declarative GitHub App fields](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

A successfully created App that has not been installed on the repository or lacks the required permissions still cannot read the source. The App ID, installation, and private key must belong to the same valid configuration.

## 7. TLS Trust and SSH Host Keys Cannot Be Replaced by Credentials

| Protocol | Server identity verified by | What does the client credential solve? |
| --- | --- | --- |
| HTTPS | Certificate and CA/hostname | Repository read permission |
| SSH | Known hosts and host key | Client's right to use the private key to read the repo |

If HTTPS reports an untrusted certificate, swapping to another token will likely not help. If SSH reports an unacceptable host key, regenerating the client key likewise does not address the real issue.

Argo CD provides corresponding trust configurations, such as CA configuration for HTTPS Git and SSH known hosts data. For an internal CA or new host key, obtain the details from a verified source of your organization/provider and update via a managed process.

Do not treat host keys collected from an arbitrary network connection as self-verifying proof. Cross-check the expected identity before trusting it.

Disabling TLS or SSH host key verification may let a connection command pass, but removes assurance of server identity. In operations, fix source trust properly instead of turning diagnostic workarounds into permanent configuration.

## 8. Credential Templates for Multiple Repositories

When multiple repositories share the same credential, you can use a `repo-creds` Secret with a URL prefix instead of copying the secret into every entry:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-org-git-credentials
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/
  username: REPLACE_WITH_PROVIDER_USERNAME
  password: REPLACE_WITH_SCOPED_TOKEN
```

The prefix must match the repository URL. A repository already configured with its own credentials is not automatically overridden by a template; when multiple prefixes match, the more specific match may be chosen. [Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

For instance, an HTTPS template does not automatically match an SSH URL `git@github.com:...`. Before diagnosing a token, check which credential Argo CD is actually selecting based on the URL and existing configuration.

An overly broad prefix can also share the same credential across unintended sources. The credential's scope at the provider still needs proper bounds; a prefix does not grant new Git permissions.

## 9. Verifying Connection and Render Flow

After the credential has been provisioned via your workflow, check the connection in the repository management area of the UI or via CLI:

```bash
argocd repo list
```

When an Application uses that source:

```bash
argocd app get catalog-dev --refresh
argocd app manifests catalog-dev
```

If you also need to refresh the target manifests cache while investigating, you can use a hard refresh intentionally. Refresh is not directly a sync request, though an Application with auto-sync may still proceed to deploy when a change is detected under its policy.

A good verification result needs to prove more than a connection badge:

- Argo CD can read the right repository.
- Revision and path resolve properly.
- Manifests render together with required dependencies.
- The active credential has the expected scope and lifecycle.

Being able to read the main repository does not prove that Git submodules, Kustomize remote bases, or Helm dependencies are accessible too. Secondary sources have their own credential and trust rules and must be checked using the corresponding tools.

You do not need to dump the entire Secret to prove a connection succeeded. Inspect the name, labels, URL, and status without exposing secret values in shared output.

## 10. Diagnosing by Error Layer

| Symptom | Check first |
| --- | --- |
| DNS or timeout | Endpoint and networking from Argo CD, proxy/firewall |
| TLS certificate error | CA, hostname, certificate chain, and trust |
| SSH host key error | Known hosts and verified server identity |
| Authentication required/failed | Method and the credential actually selected |
| Permission denied/repository not found | Repo set and permissions of token/key/installation; provider may mask repo existence |
| GitHub App error | App ID, installation, key, Contents permission, installed repositories, and Enterprise API URL |
| Credential template not applied | Prefix, URL scheme, and existing repository-specific credential |
| Redirect when fetching Git | Clone URL and `.git` suffix when required by provider |
| Repo readable but secondary source render fails | Credentials/trust for submodule, remote base, or dependency |
| Source readable but sync Forbidden | Shift to checking project and Kubernetes permissions |

Some Git hosts, such as GitLab in relevant setups, may require the `.git` suffix; Argo CD does not automatically follow every HTTP redirect on a repository URL. [Notes on repository URLs](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Do not conclude a token is expired solely from a generic error. Record the timestamp, redacted URL, method, and error message to pinpoint the right layer.

## 11. Rotating and Revoking Credentials

A rotation procedure should include:

1. Identify repositories and Applications using the current credential.
2. Issue a new credential with appropriate scope.
3. Update the managed Secret source.
4. Verify connection and source fetch/render using the new configuration.
5. Revoke the old credential after confirming the switchover succeeded.
6. Record the owner, expiration, and next check date per operational procedures.

With PATs, account permission changes can affect integrations. With SSH, manage both the public key at the provider and the private key on the Argo CD side. With GitHub Apps, manage installation/repository access, the private key, and the ability to obtain new tokens.

If the credential is generated by a secrets system or another controller, update it at that source. Editing the Secret directly only for the controller to overwrite it with the old value makes the fix non-durable.

Repository read access can expose sensitive configuration data. At the same time, write access to a repository trusted by Argo CD can impact deployed resources. Both sides of the trust relationship must be managed. [Git repositories and Argo CD security](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/).

## 12. Method Selection and Verification Exercise

A team has three scenarios:

1. A lab repository on a Git provider that only allows HTTPS tokens.
2. An internal repository with SSH where CA/host keys are managed by the infrastructure team.
3. Multiple organizational GitHub repositories wanting integration not tied long-term to an individual's PAT.

For each scenario, propose:

- Which credential is issued and who owns it?
- What form does the source URL take?
- How must server trust be prepared?
- How are repository read permissions and expiration/rotation defined?
- What checks prove the repo-server can read and render the source?

Then explain why “can clone on a laptop” is not enough, why a token/key does not replace CA/known hosts, and why a GitHub App not installed on the right repository still lacks read access.

You have completed the lesson when you can separate **network connectivity, server trust, client identity, and repository permissions**, and configure the right HTTPS/SSH/GitHub App method supported by your environment. This establishes accessible GitOps sources with a clear credential lifecycle.