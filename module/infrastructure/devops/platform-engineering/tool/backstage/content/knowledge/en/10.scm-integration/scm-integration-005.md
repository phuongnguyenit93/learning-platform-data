# Managing private hosts, API endpoints, and certificates for internal SCM services in Backstage

## 1. Objectives and context

Many organizations operate GitHub Enterprise, self-managed GitLab, or Bitbucket Data Center inside a corporate network. These servers may use internal DNS, custom ports or context paths, API endpoints that differ from public SaaS offerings, and TLS certificates signed by an internal CA. For Backstage to read repositories, import into the Software Catalog, or create repositories from Software Templates, the backend must resolve the right host, call the right endpoint, and trust the server's certificate chain.

This lesson belongs to the **SCM Integration** chapter of the `DEVOPS_BACKSTAGE` module and guides you through declaring private hosts, API endpoints, authentication details, and internal CAs. The focus is the connection flow from the Backstage backend to the SCM; plugins may share an integration configuration while each plugin can still require its own permissions and endpoints.

After this lesson, you can:

1. Distinguish `host`, `baseUrl`, `apiBaseUrl`, and `rawBaseUrl`.
2. Configure GitHub Enterprise, self-managed GitLab, and Bitbucket Server/Data Center.
3. Understand the role of `integrations` and `connections` configuration in the new backend system.
4. Provision tokens/credentials following least privilege and distinguish SCM credentials from user sign-in details.
5. Configure Node.js to trust internal CAs using `NODE_EXTRA_CA_CERTS`.
6. Verify DNS, API endpoints, certificates, and access permissions to isolate connectivity errors.

## 2. Understanding addresses in a self-hosted SCM

### 2.1. Four concepts not to conflate

| Property | Meaning | Example |
| --- | --- | --- |
| `host` | The SCM host, used to identify repository URLs and match the corresponding integration config | `git.example.corp` |
| `baseUrl` | Root URL of the web service/instance when supported by the integration | `https://gitlab.example.corp` |
| `apiBaseUrl` | Root URL of the REST API | `https://gitlab.example.corp/api/v4` |
| `rawBaseUrl` | Endpoint used to fetch raw file contents from repositories, applicable to GitHub integrations | `https://ghe.example.corp/raw` |

`host` normally contains only the hostname; do not include `https://` or paths in this field. For backend connections using host-based lookup strategies, Backstage parses the URL provided by a plugin and performs an exact host match. If a repository URL points to another host, the connection may not be selected even if the API endpoint is valid.

`baseUrl`, `apiBaseUrl`, and `rawBaseUrl` should use the `https://` scheme in production environments. `apiBaseUrl` must point to the exact product and API version; never assume every SCM uses `/api/v3` or `/api/v4`.

### 2.2. Endpoint examples

| Service | Web/repository URL | Common API endpoint |
| --- | --- | --- |
| GitHub Enterprise Server | `https://ghe.example.corp/acme/payment-api` | `https://ghe.example.corp/api/v3` |
| GitLab Self-Managed | `https://gitlab.example.corp/platform/payment-api` | `https://gitlab.example.corp/api/v4` |
| Bitbucket Server/Data Center | `https://bitbucket.example.corp/projects/PLAT/repos/payment-api` | `https://bitbucket.example.corp/rest/api/1.0` |

The paths above are common examples. If a reverse proxy mounts the application under a context path such as `/bitbucket`, use the actual URL reachable by users and the backend—for example, `https://bitbucket.example.corp/bitbucket/rest/api/1.0`. Do not append the context path to `host`.

### 2.3. Ensuring the backend sees the right host

The Backstage backend must be able to resolve DNS and reach the SCM over the network. Verify the following:

- DNS inside the Backstage container/VM resolves the internal hostname accurately.
- Firewalls and proxies allow the backend to reach the SCM's HTTPS port.
- URLs in `catalog-info.yaml`, `RepoUrlPicker`, integration configs, and `host` use the same canonical hostname.
- If a load balancer or reverse proxy is present, it forwards API paths, headers, and TLS properly.
- Do not mix internal hostnames with public aliases if the two names are treated as separate hosts in configuration.

A developer workstation reaching the Git server does not prove the Backstage production container can reach it. Always verify from the exact backend runtime environment.

## 3. Configuring SCMs in app-config.yaml

### 3.1. GitHub Enterprise

The GitHub integration supports `github.com` and GitHub Enterprise. For Enterprise hosts, explicitly declare the v3 API and raw content endpoints:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

- `host` matches the hostname in repository URLs, e.g. `https://ghe.example.corp/acme/payment-api`.
- `apiBaseUrl` points to GitHub Enterprise's REST API v3.
- `rawBaseUrl` points to the endpoint serving raw file contents.
- `token` is the backend credential used when calling the SCM; its value comes from an environment variable.

For GitHub Enterprise, the API typically lives at `https://<host>/api/v3` or `https://api.<host>` depending on deployment. Confirm the actual API URL of your instance. `apiBaseUrl` and `rawBaseUrl` omit trailing `/` in Backstage documentation examples.

If using a GitHub App, configure the `apps` list instead of a static token where supported by the integration and plugins. Private keys, client secrets, and App details must be supplied from a secret manager or environment variables; never commit credential files to Git.

### 3.2. GitLab Self-Managed

The GitLab integration lets you declare a private host, instance web URL, and API v4:

```yaml
integrations:
  gitlab:
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_TOKEN}
```

`baseUrl` is the root URL of the GitLab instance; `apiBaseUrl` is the REST API. If GitLab is published under a context path, verify the external URL configuration and actual API endpoint before declaring them.

Current GitLab integration documentation specifies required token scopes depending on operations; for workflows that both read and write repositories, the token may need `api`, `read_repository`, and `write_repository`. Grant only scopes actually needed by your Backstage features. If only importing metadata from repositories, verify whether a read-only token suffices.

### 3.3. Bitbucket Server or Data Center

Bitbucket Server/Data Center uses the `bitbucketServer` key under `integrations`:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.corp
      apiBaseUrl: https://bitbucket.example.corp/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

If the instance uses the `/bitbucket` context path, the endpoint might be:

```yaml
apiBaseUrl: https://bitbucket.example.corp/bitbucket/rest/api/1.0
```

The Bitbucket Server integration also supports Basic Auth via `username` and `password` in applicable configurations. Prefer tokens or centrally managed authentication mechanisms. Do not use Bitbucket Cloud configurations for Bitbucket Server/Data Center, as they are different service types and endpoints.

### 3.4. Declaring multiple SCM hosts

Multiple servers of the same type can be declared in a single list. Example:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_CLOUD_TOKEN}
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_INTERNAL_TOKEN}
```

When multiple hosts exist, the repository URL determines which configuration the integration selects. Do not declare two entries with duplicate hosts under the same integration type unless a supported disambiguation mechanism exists; doing so can cause ambiguity when selecting credentials.

## 4. integrations and connections: using the right mechanism

### 4.1. `integrations`

`integrations` is the standard SCM configuration at the root of `app-config.yaml`. Integration libraries and features such as Catalog location processing, Catalog Import, or Scaffolder can consume host and credential details here.

GitHub Enterprise example:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

### 4.2. `connections` in the new backend system

Backstage provides a Connections service so backend plugins/modules can obtain endpoints and credentials by service type, host, and plugin scope. Example:

```yaml
connections:
  - type: github
    title: Company GitHub Enterprise
    host: ghe.example.corp
    apiBaseUrl: https://ghe.example.corp/api/v3
    rawBaseUrl: https://ghe.example.corp/raw
    auth:
      - method: token
        token: ${GHE_TOKEN}
```

With host-lookup connections, `host` must match the host parsed from the repository URL; do not include the scheme or path. Multiple connections of the same type can be declared if each entry has a distinct host. The Connections service is currently marked **experimental** in Backstage documentation, so its schema may change across versions.

`integrations` and `connections` serve different APIs/consumers. Do not assume declaring one automatically configures the other. Verify whether your plugin uses traditional SCM integration APIs or the Connections service before choosing a configuration. Avoid duplicating both blocks out of habit when plugins do not require both, as that increases the number of credentials and config sources to maintain.

### 4.3. Scoping credentials by plugin

The Connections service supports multiple authentication entries and can restrict entries to specific plugins. This is useful when Catalog only needs read permissions while Scaffolder needs repository creation permissions:

```yaml
connections:
  - type: github
    host: ghe.example.corp
    auth:
      - method: token
        title: Catalog read token
        token: ${GHE_CATALOG_TOKEN}
        match:
          plugins:
            - catalog
      - method: token
        title: Scaffolder publish token
        token: ${GHE_SCAFFOLDER_TOKEN}
        match:
          plugins:
            - scaffolder
```

This example applies to the Connections service; scoping capabilities depend on plugin consumers and the Backstage version. If a plugin does not support Connections or plugin scoping, configure credentials using the integration mechanism that plugin requires.

## 5. Distinguishing SCM credentials from user sign-in

Entries in `integrations` or `connections` are typically credentials for the **Backstage backend** to read repositories, query APIs, or publish source code. OAuth/SAML/identity provider configs in `auth.providers` are for **users signing into the portal**. These two purposes are distinct:

| Configuration | Used for | Example |
| --- | --- | --- |
| `integrations.github` | Backend accessing GitHub/GitHub Enterprise | PAT or GitHub App |
| `integrations.gitlab` | Backend accessing GitLab | Access token |
| `integrations.bitbucketServer` | Backend accessing Bitbucket Server | Personal access token or Basic Auth |
| `auth.providers.github` | Users signing into Backstage via GitHub OAuth | Client ID, client secret, callback |
| `auth.providers.gitlab` | Users signing into Backstage via GitLab OAuth | Client ID, client secret, callback URL |

A token capable of reading repositories does not mean it is an OAuth client for login. Conversely, a user-login OAuth client does not automatically grant the Catalog permission to read all repositories. Configure each separately by use case.

## 6. Choosing access permissions and storing credentials

### 6.1. Least privilege by task

Before creating tokens, list the features needed:

| Backstage task | Permissions to check |
| --- | --- |
| Read `catalog-info.yaml` from private repository | Corresponding repository read permission |
| Sync Users/Groups from organization | Organization/group and user profile read permissions |
| Catalog Import or create pull requests | Repository read permission and write permissions required by the import workflow |
| Scaffolder creates repositories | Repository creation, source write, and workflow permissions if templates generate CI workflows |
| Send webhooks or handle events | Webhook configuration permissions and appropriate secret verification |

Exact scopes and permissions depend on the SCM, token type, GitHub App installation, GitLab roles, and organization settings. Do not grant organization-wide admin privileges just to make an import or publish step work.

### 6.2. Storing secrets outside source control

In `app-config.yaml`, reference only variable names:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

When running the backend, provide `GHE_TOKEN` from a secret manager or runtime environment. Never put real tokens in `app-config.yaml`, `catalog-info.yaml`, Software Templates, TechDocs, logs, or responses sent to the frontend.

On individual developer machines, `app-config.local.yaml` can be used if it is git-ignored and machine access is protected. For staging/production, prefer a secret manager, workload identity, or credential injection managed by your deployment platform.

### 6.3. Rotating tokens

When replacing a token:

1. Issue a new token with minimum scopes.
2. Update the secret in the secret manager or runtime environment.
3. Restart/redeploy the backend if configuration is read at startup.
4. Verify repository reading and publishing under the new permissions.
5. Revoke the old token after confirming the new flow works.

Do not delete the old token before verifying that all processes or workers using it have transitioned to the new credential.

## 7. Managing TLS certificates for internal services

### 7.1. Why is an internal CA needed?

Internal SCMs often use certificates signed by an enterprise private CA. Browsers on laptops may already trust this CA, whereas Node.js running inside a Backstage container does not yet have it. In that case, HTTPS requests from the backend fail with certificate verification errors even when URLs and tokens are correct.

The browser's trust store and the Node process's trust store are separate environments. Installing a CA on a laptop does not automatically install it in the backend container; conversely, `NODE_EXTRA_CA_CERTS` on the backend does not install the CA in users' browsers. If users open the SCM directly or an OAuth flow redirects to the SCM, their browsers must still trust that host's certificate.

Backstage runs on Node.js. A standard way to add trusted CAs for a Node process is the `NODE_EXTRA_CA_CERTS` environment variable pointing to a PEM file containing one or more CA certificates:

```text
-----BEGIN CERTIFICATE-----
... corporate root CA ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... corporate intermediate CA ...
-----END CERTIFICATE-----
```

Use an organization-managed internal CA issuing server certificates with accurate hostnames. Avoid relying on manually generated self-signed leaf certificates in production.

### 7.2. Configuring NODE_EXTRA_CA_CERTS

Linux:

```bash
export NODE_EXTRA_CA_CERTS=/run/secrets/company-ca-bundle.pem
yarn start
```

macOS:

```bash
export NODE_EXTRA_CA_CERTS=/etc/company/certs/company-ca-bundle.pem
yarn start
```

PowerShell:

```powershell
$env:NODE_EXTRA_CA_CERTS = 'C:\company\certs\company-ca-bundle.pem'
yarn start
```

In containers or Kubernetes, mount the CA bundle read-only and set `NODE_EXTRA_CA_CERTS` in the backend container environment. The path must exist inside the container, not just on the host machine.

Node.js reads `NODE_EXTRA_CA_CERTS` **when the process starts up**. If you change the variable or update the CA file, restart the Backstage process. The file must contain valid PEM data; Node may emit a warning if the file does not exist or cannot be parsed.

`NODE_EXTRA_CA_CERTS` extends Node's default CA list. If an HTTP/TLS client explicitly configures a custom `ca` option, the default CA list and extra certificates might not be used for that connection; when a plugin instantiates its own HTTPS agent, check that plugin's own TLS settings.

### 7.3. Inspecting server certificates

A valid server certificate must:

- Be within its validity period.
- Have a Subject Alternative Name (SAN) matching the hostname Backstage calls.
- Be signed by a CA trusted by Node.
- Have the server send full intermediate certificates so clients can build the trust chain.
- Use TLS algorithms and versions supported by the runtime.

You can test from a machine with OpenSSL:

```bash
openssl s_client \
  -connect ghe.example.corp:443 \
  -servername ghe.example.corp \
  -CAfile /run/secrets/company-ca-bundle.pem \
  -verify_return_error
```

`-servername` sends SNI with the exact hostname; `-CAfile` specifies the CA bundle used for verification. If the command cannot verify the chain, fix the CA, intermediate certificates, SAN, and reverse proxy configuration before investigating tokens.

### 7.4. Testing with Node.js itself

`curl` and browsers may use a different trust store than Node.js. To test closely against the Backstage runtime, execute a request with Node after supplying the CA:

```bash
NODE_EXTRA_CA_CERTS=/run/secrets/company-ca-bundle.pem \
node -e "fetch('https://ghe.example.corp/api/v3').then(r => console.log(r.status)).catch(e => { console.error(e); process.exitCode = 1; })"
```

HTTP `401` or `403` can still prove DNS/TLS/API reached the server while credentials or permissions are invalid. `200` indicates the endpoint answered that request successfully; it does not replace thorough verification of Catalog or Scaffolder permissions.

### 7.5. Never disable TLS verification to fix errors

Never use `NODE_TLS_REJECT_UNAUTHORIZED=0` in production. This variable disables certificate verification for TLS requests in the Node process, leaving the backend vulnerable to server spoofing or man-in-the-middle attacks. Install the CA properly, fix the certificate chain or hostname, and keep TLS verification enabled.

### 7.6. Distinguishing CA trust and mutual TLS

`NODE_EXTRA_CA_CERTS` makes Node **trust the server's certificate**. It does not automatically send a client certificate/private key for mutual TLS (mTLS).

If an internal SCM requires mTLS, the plugin or HTTP client must support configuring a client certificate and private key/dedicated HTTPS agent. Check the schema and API of the plugin in use; do not arbitrarily add `clientCert`, `clientKey`, or `tls.ca` to `integrations` if the integration schema does not define those fields. Client private keys must be mounted/supplied from a secret manager with restricted read permissions.

## 8. End-to-end connectivity check procedure

When an SCM host fails to work, check in order to isolate networking, endpoint, TLS, and authentication failures:

1. **Host:** confirm repository URLs use the exact hostname declared in `host`.
2. **DNS:** run `nslookup ghe.example.corp` or `Resolve-DnsName ghe.example.corp` from the backend environment.
3. **Network:** confirm the backend can reach the SCM's HTTPS port; check firewalls, proxies, and routes.
4. **Certificate:** verify SAN, validity period, chain, and CA bundle.
5. **Node trust:** run a Node test command with `NODE_EXTRA_CA_CERTS` set prior to process startup.
6. **API endpoint:** call the exact `apiBaseUrl` or `rawBaseUrl`; inspect redirects and context paths.
7. **Authentication:** confirm the token exists, is unexpired, and has suitable scopes.
8. **Plugin consumer:** check whether Catalog, Scaffolder, or another plugin is using `integrations`/`connections` and which credential entry is selected.
9. **Restart:** restart the backend after modifying configs or environment variables.

Quick check examples:

```bash
curl -I https://ghe.example.corp/api/v3
curl -I https://gitlab.example.corp/api/v4
curl -I https://bitbucket.example.corp/rest/api/1.0
```

`curl -I` inspects the HTTP response but may return `401`, `403`, `405`, or a redirect depending on the API. Use it to check reachability and TLS, then verify permissions with an authenticated request using the token. If `curl` succeeds while Node fails, compare trust stores across both runtimes and verify the CA is passed to the actual Backstage process.

## 9. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Host not recognized | `host` does not match repository URL or includes scheme/path | Declare exact hostname and check source URLs |
| API returns `404` | Incorrect `apiBaseUrl`, API version, or context path | Verify the SCM's actual REST endpoint |
| GitHub Enterprise clones/loads repo but cannot read raw files | `rawBaseUrl` missing or misconfigured | Declare the raw endpoint matching the instance |
| GitLab API returns `401` | Token missing, expired, or wrong host | Check `GITLAB_TOKEN` and credentials |
| GitLab API returns `403` | Token lacks scope/role or blocked by org policy | Grant minimum permissions appropriate for the task |
| Bitbucket API returns `404` at `/rest/api/1.0` | Instance deployed under context path or different URL | Check base URL and reverse proxy |
| `UNABLE_TO_VERIFY_LEAF_SIGNATURE` | Missing intermediate CA or incomplete server chain | Configure server to send full chain and supply proper CA |
| `SELF_SIGNED_CERT_IN_CHAIN` | Internal CA not yet trusted by Node | Supply CA bundle via `NODE_EXTRA_CA_CERTS` |
| `ERR_TLS_CERT_ALTNAME_INVALID` | Certificate SAN does not match target hostname | Use canonical hostname or reissue certificate with matching SAN |
| Certificate expired | Server or intermediate certificate expired | Renew and redeploy the certificate chain |
| OpenSSL succeeds but Node fails | Node lacks CA, variable set after process started, or client overrides CA | Set variable before start, restart backend, and check TLS agent |
| `curl` succeeds but plugin fails | `curl` and Node use different trust stores, or plugin calls a different endpoint | Test with Node and confirm actual endpoint |
| Catalog reads successfully but Scaffolder publish fails | Credential is read-only or action targets an unconfigured host | Provision dedicated publish credentials and verify picker hosts |

## 10. Deployment example for DEVOPS_BACKSTAGE

Suppose an organization runs GitHub Enterprise at `ghe.example.corp`, GitLab at `gitlab.example.corp`, and Bitbucket Data Center at `bitbucket.example.corp`. All servers use certificates signed by an enterprise CA.

**Shared configuration** in `app-config.yaml`:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
  gitlab:
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_TOKEN}
  bitbucketServer:
    - host: bitbucket.example.corp
      apiBaseUrl: https://bitbucket.example.corp/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

**The backend runtime environment** supplies the token variables from a secret manager, mounts the CA bundle at `/run/secrets/company-ca-bundle.pem`, and sets `NODE_EXTRA_CA_CERTS` prior to process startup. Never store tokens or private keys in repositories.

In a Software Template, `RepoUrlPicker` needs to permit the hosts supported by the organization, for example:

```yaml
ui:field: RepoUrlPicker
ui:options:
  allowedHosts:
    - ghe.example.corp
    - gitlab.example.corp
    - bitbucket.example.corp
```

The UI allowed-hosts list only restricts form input selection. It does not configure backend integrations, supply credentials, open firewalls, or make certificates trusted. Both the backend and templates must be configured.

During rollout, the platform team should independently test each flow: Catalog reading `catalog-info.yaml`, Catalog Import registering entities, Scaffolder creating repositories, and required Git operations. A successful read flow does not prove the token holds write permissions.

## 11. Practice exercise

An enterprise deploys self-managed GitLab at `gitlab.intra.example`, mounted under context path `/git`, with certificates issued by an internal CA. Backstage runs in Kubernetes.

1. Determine the appropriate `host`, `baseUrl`, and `apiBaseUrl` for GitLab.
2. Write an `integrations.gitlab` configuration using a token fetched from a secret manager.
3. Describe how to mount the CA bundle into the backend Pod and set `NODE_EXTRA_CA_CERTS`.
4. Explain why changing `NODE_EXTRA_CA_CERTS` inside an already-running process does not make Node reload the CA.
5. Propose troubleshooting steps if `curl` succeeds while requests from Backstage still fail with TLS errors.
6. Distinguish the token used by the Catalog to read repositories from the OAuth client used for user portal login.
7. Explain why `allowedHosts` in `RepoUrlPicker` does not replace backend integration configuration.

**Completion criteria:** hosts and endpoints are configured accurately, tokens are provisioned outside source control, Node trusts the internal CA while keeping TLS verification enabled, and learners can classify failures by DNS, network, endpoint, certificate, or authentication.

## Official reference documentation

- [Backstage – Integrations overview](https://backstage.io/docs/integrations/)
- [Backstage – GitHub Locations / GitHub Enterprise](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – GitLab Locations / Self-Managed GitLab](https://backstage.io/docs/integrations/gitlab/locations/)
- [Backstage – Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/)
- [Backstage – Configure and manage Connections](https://backstage.io/docs/backend-system/core-services/connections/configuring-connections/)
- [Backstage – GitHub Connections](https://backstage.io/docs/backend-system/core-services/connections/types/github/)
- [Backstage – GitLab Connections](https://backstage.io/docs/backend-system/core-services/connections/types/gitlab/)
- [Node.js – NODE_EXTRA_CA_CERTS](https://nodejs.org/api/cli.html#node_extra_ca_certsfile)
- [Node.js – TLS/SSL](https://nodejs.org/api/tls.html)
