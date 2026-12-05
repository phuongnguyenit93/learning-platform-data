# Verifying TLS and Protecting kubeconfig

## Objectives and Scope

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains how a Spring application verifies the identity of the Kubernetes API server and how to protect cluster access credentials. DiscoveryClient, reading ConfigMaps/Secrets, watching resources, and Configuration Watcher all require a reliable connection when accessing the API; a weak TLS configuration can leak credentials or cause the application to trust data from the wrong server.

After this lesson, you will be able to:

- Distinguish server certificate verification, client authentication, and RBAC authorization.
- Read TLS, credential, and context fields in kubeconfig without leaking secrets.
- Configure the proper CA source for the type of Kubernetes client in use.
- Test both valid connections and the rejection of invalid CAs or hostnames.
- Protect kubeconfig on developer machines, in CI, and when deploying Spring Boot into Pods.
- Troubleshoot TLS errors and credential leaks according to their root cause.

Prerequisites: HTTPS, Kubernetes ServiceAccount, namespaces, and Spring Boot configuration. The Spring Cloud Kubernetes examples use **3.3.3 with Fabric8** as a concrete reference baseline; do not assume the same properties are handled identically by every client type or version. Your project's actual version must follow the compatible Spring Cloud BOM.

Paths, domain names, and identity names in this lesson are illustrative data. This lesson contains no real tokens, private keys, or kubeconfigs. When practicing, use only test clusters and credentials issued for that purpose.

## 1. Three Independent Verification Layers

Suppose the `orders` application calls the Kubernetes API to find endpoints for `inventory`. Before discovery results are meaningful, three questions must be answered:

| Layer | Question | Related Artifacts | Common Errors |
| --- | --- | --- | --- |
| TLS server verification | Are we connecting to the right trusted API server? | CA, certificate chain, DNS/IP names, validity period | Unknown CA, hostname mismatch, expired certificate |
| Client authentication | Who does the API server identify the caller as? | ServiceAccount token, client certificate, or credential plugin | Invalid token, expired credential |
| Authorization | Is that identity permitted to perform this operation? | Role, ClusterRole, bindings, and active policies | Not permitted to `list` or `watch` resource |

TLS can authenticate the client via a certificate during the handshake; bearer tokens are typically sent at the HTTP layer after TLS is established. Thus, these are three distinct responsibilities even though some steps happen on the same connection.

```mermaid
sequenceDiagram
    participant S as Spring Kubernetes client
    participant K as Kubernetes API server
    S->>K: Connect to configured endpoint
    K-->>S: Server certificate and certificate chain
    S->>S: Verify CA, validity period, and server identity
    Note over S,K: If server verification fails, terminate connection
    S->>K: API request with appropriate credentials
    K->>K: Authenticate identity and check permissions
    K-->>S: Result or authentication/authorization error
```

Do not fix a CA error by adding a RoleBinding. Do not fix a missing `watch` permission error by importing another CA. HTTP `401` usually points to authentication, while `403` usually points to authorization; read the error message, identity, and responding component carefully because proxies or anonymous access modes can make that simple conclusion insufficient.

Reasoning example: `orders` can read a ConfigMap but cannot watch Services. If both operations go through the same API endpoint and the same client, check the permissions for each resource/verb before changing TLS settings.

## 2. TLS Must Verify Both the Trust Chain and Identity

### 2.1. Trusting a CA Does Not Mean Trusting Every Hostname

A proper HTTPS connection must verify the certificate chain up to an appropriate trust anchor, the validity period, and certificate constraints, while matching the server identity against the name expected by the client. For DNS/IP, matching is based on the corresponding identifier type in Subject Alternative Name; do not rely on a Common Name that merely looks right. Refer to [RFC 9525 on Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525.html).

Self-constructed example:

- The configured endpoint is `https://api.dev.example.internal:6443`.
- The certificate contains DNS SAN `api.dev.example.internal` and is signed by the dev environment's CA.
- The client has the right dev CA and hostname verification enabled: the connection has a valid basis to pass server verification.
- If you arbitrarily change the endpoint to `https://10.20.30.40:6443`, the certificate also needs the corresponding IP SAN, or a TLS server name configuration mandated by the platform and supported by the client. The old DNS SAN does not automatically validate the IP.

Do not switch the URL to an arbitrary address and disable hostname verification just to "get connected." Use the official endpoint or fix the certificate/routing according to the cluster's design.

### 2.2. Server CA Differs from Client Certificate

| Component | Role | Protection Needed |
| --- | --- | --- |
| CA certificate/bundle | Helps the client verify the API server | Protect integrity and provisioning source |
| Server certificate | Server presents its identity | Manage chain, SANs, and expiration |
| Client certificate | Can help the API server authenticate the client | Manage identity and expiration |
| Client private key | Proves right to use the client certificate | Keep secret, restrict read and copy access |
| Bearer token | Authenticates by token possession | Keep secret and control lifecycle |

A CA certificate is usually not a secret, yet anyone able to tamper with the CA trusted by the application can alter its trust boundary. Do not download a certificate from the suspect endpoint itself and trust it immediately without verifying it against a trusted administrative source.

The CA used to verify the **server** certificate and the CA accepted by the API server to authenticate **client** certificates may be two different CAs. Do not treat matching file names as proof that they serve the same role.

### 2.3. Configurations That Do Not Substitute for One Another

- `https://` indicates the chosen protocol; it does not prove the client has all certificate checks enabled.
- Enabling TLS on the Spring Boot web port via `server.ssl.*` does not automatically configure trust for an outbound Kubernetes client.
- Discovery metadata marking an instance as HTTPS does not automatically build a trust store for business HTTP clients.
- Service mesh mTLS protects hops within the mesh as configured; the hop from the application to the Kubernetes API must be evaluated separately.

Example: `orders` serves HTTPS to users, yet the Kubernetes client in the same JVM still uses the wrong CA configuration. The fact that a browser can open `orders` does not validate that client's API call path.

## 3. What Is Inside a kubeconfig?

A kubeconfig combines cluster information, authentication methods, and contexts. `current-context` selects a set of references; the namespace in a context is only a default namespace, not an authorization boundary. Field specifications are documented in [kubeconfig v1](https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/).

Example referencing external files, intended only for a dev environment with issued client certificates:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: shop-dev
    cluster:
      server: https://api.dev.example.internal:6443
      certificate-authority: ./pki/dev-server-ca.pem
      insecure-skip-tls-verify: false
users:
  - name: orders-reader-dev
    user:
      client-certificate: ./credentials/orders-reader.crt
      client-key: ./credentials/orders-reader.key
contexts:
  - name: orders-dev
    context:
      cluster: shop-dev
      user: orders-reader-dev
      namespace: shop
current-context: orders-dev
```

The name `orders-reader-dev` is a configuration entry name; it does not automatically create a Kubernetes user or grant permissions. The identity recognized by the API server depends on the actual credential. Client certificates must be accepted by the issuing system; the illustrative files above cannot be self-created simply by saving YAML.

In kubectl's handling of kubeconfig, relative paths are resolved relative to the kubeconfig file's location. For Java libraries, check whether the file-loading API preserves the original location to resolve paths. When packaging the runtime environment, verify actual paths rather than testing only from a convenient working directory.

### 3.1. Fields That Require Careful Inspection

| Field or Field Group | What Must Be Verified? |
| --- | --- |
| `server` | Correct cluster, protocol, endpoint, and port |
| `certificate-authority` / `certificate-authority-data` | Correct CA source; embedded data may override file path |
| `insecure-skip-tls-verify` | Verification bypass is not enabled |
| `tls-server-name` | If present, the name must be the platform-designated identity |
| `client-key`, `client-key-data`, `token`, `tokenFile` | Where credentials live, who can read them, and when they expire |
| `exec` / `auth-provider` | Credential retrieval mechanism, invoked program, and installation source |
| `proxy-url` | Which proxy the connection goes through, and whether credentials appear in the URL |
| `contexts`, `current-context` | Whether production or an admin identity is accidentally selected |

`certificate-authority-data` and `client-key-data` are typically encoded in Base64 in kubeconfig YAML. Base64 is a representation encoding for data transport/storage and provides no confidentiality like keyed encryption. Moving a private key into a `*-data` field does not make it safe to commit.

### 3.2. kubeconfig Can Also Specify Programs to Execute

A credential plugin via `users[].user.exec` can execute a program to obtain credentials. Therefore, a kubeconfig is not merely a list of addresses. Kubernetes requires using only trusted sources and warns that a maliciously crafted kubeconfig can lead to code execution or file disclosure; see [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/).

When receiving a new file, inspect it in a trusted editor before running commands/APIs that might trigger the authentication mechanism. Check `command`, `args`, `env`, binary paths, relevant working directories, and how plugins are updated. Even a valid command name resolved from an uncontrolled directory in `PATH` still warrants review.

Do not paste a full kubeconfig into a support ticket so someone else can "try helping." You can share an authorized endpoint, client type, sanitized error message, CA source, and TLS check flags without sharing credentials.

## 4. Explicitly Select the Configuration Source Before Diagnosing

On a developer machine, kubectl may use `--kubeconfig`, the `KUBECONFIG` variable, or the default file. A `KUBECONFIG` list uses `;` on Windows and `:` on Linux/macOS; kubectl's merge rules are not a universal guarantee across all Java libraries.

To give a kubectl test an explicit target after inspecting files and plugins, specify the path and context explicitly:

```powershell
$devKubeconfig = 'C:/Users/learner/.kube/orders-dev.yaml'
$devContext = 'orders-dev'

kubectl --kubeconfig $devKubeconfig --context $devContext config current-context
kubectl --kubeconfig $devKubeconfig --context $devContext config view --minify -o 'jsonpath={.clusters[0].cluster.server}'
```

These two commands inspect configuration; they do not prove a handshake with the API server succeeded. Print endpoints only in environments where sharing internal addresses is permitted. For untrusted files, perform static inspection first as noted earlier.

Do not use `kubectl config view --raw` in logs, terminal recordings, or reports. Depending on configuration, this operation can expose sensitive data. The `--flatten` option can also inline referenced files into the output, creating another copy of credentials to protect. Cross-reference [kubectl config view](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/kubectl_config_view/).

For a Spring application, determine separately which source the **Java process** uses. An IDE may inherit different environment variables than a terminal; a container does not share the host's paths. `kubectl` succeeding with one context does not prove the JVM uses the same cluster, CA, and credentials.

Diagnostic information may be recorded using an allowlist: client type, version, profile, endpoint stripped of user/password info, namespace, and verification flags. Do not dump the entire configuration object or full environment.

## 5. Configuring TLS by Kubernetes Client Type

### 5.1. Fabric8 in Spring Cloud Kubernetes 3.3.3

At this baseline, auto-configuration takes Fabric8's base configuration and applies explicitly declared Spring values such as master URL, CA, and `trustCerts`. You can reference [Fabric8AutoConfiguration 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-autoconfig/src/main/java/org/springframework/cloud/kubernetes/fabric8/Fabric8AutoConfiguration.java).

Example TLS configuration snippet for an application running out-of-cluster in a dev environment:

```yaml
spring:
  cloud:
    kubernetes:
      client:
        master-url: https://api.dev.example.internal:6443
        namespace: shop
        ca-cert-file: C:/Users/learner/.kube/pki/dev-server-ca.pem
        trust-certs: false
```

This is only the endpoint/trust portion, not a complete configuration to enable all Spring Cloud Kubernetes features or supply credentials. The client must be created through the auto-configuration under review; if the application declares a custom `Config`/client bean, inspect that bean creation path.

Properties are published in [Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html). If the underlying config source still contains `ca-cert-data`, do not assume merely changing `ca-cert-file` selected the right CA; determine the effective value and eliminate conflicts in the appropriate config source.

Fabric8 has two flag groups to distinguish: trusting all certificates and disabling hostname verification. According to [Fabric8's official configuration](https://github.com/fabric8io/kubernetes-client#configuring-the-client), the corresponding variables are `KUBERNETES_TRUST_CERTIFICATES` and `KUBERNETES_DISABLE_HOSTNAME_VERIFICATION`; neither must enable verification bypass. Cross-check against the actual Fabric8 version selected by your BOM.

```yaml
# Illustrative env snippet in a Deployment using the corresponding Fabric8 client
env:
  - name: KUBERNETES_TRUST_CERTIFICATES
    value: "false"
  - name: KUBERNETES_DISABLE_HOSTNAME_VERIFICATION
    value: "false"
```

Setting `false` in one source does not guarantee a custom HTTP client or a higher-priority source has not altered behavior. Verify by testing rejection of a wrong CA and wrong hostname on the exact execution path being secured.

### 5.2. Kubernetes Java Client

Do not assume Fabric8 YAML maps one-to-one onto Kubernetes Java Client. In Spring Cloud Kubernetes 3.3.3, the `ApiClient` creation path and dedicated helpers can be seen in [KubernetesClientAutoConfiguration](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-autoconfig/src/main/java/org/springframework/cloud/kubernetes/client/KubernetesClientAutoConfiguration.java) and [KubernetesClientUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-autoconfig/src/main/java/org/springframework/cloud/kubernetes/client/KubernetesClientUtils.java).

When a project constructs `ApiClient` itself, review the kubeconfig/in-cluster config source, CA, the `verifyingSsl` flag, and the actual HTTP transport. The library provides SSL verification configuration APIs; a custom bean calling `setVerifyingSsl(false)` can defeat security goals even if Spring configuration looks correct. Refer to [Kubernetes Java Client Config](https://github.com/kubernetes-client/java/blob/master/util/src/main/java/io/kubernetes/client/util/Config.java), then check the version tag used by your project.

Create custom beans only when there is a specific need and you understand the client lifecycle. Avoid copying an example that constructs a trust-all SSLContext or HostnameVerifier just to make errors disappear.

### 5.3. The JVM Trust Store Is Not a Universal Switch for All Transports

A library may use the JVM trust manager or build its own trust manager from the CA in kubeconfig/ServiceAccount. Therefore, importing a CA into `cacerts`, setting `javax.net.ssl.trustStore`, or creating a Spring SSL bundle might not affect the running Kubernetes client. Verify where the transport obtains trust material; see [JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).

Prefer scoping trust changes to the specific client that needs them. Adding a CA to the global trust store of a JVM that calls many services can expand the trust boundary beyond Kubernetes. PEM CA bundles and JKS/PKCS12 trust stores are also different formats; renaming a file extension does not convert the format.

## 6. Inside a Pod: Use the Appropriate Workload Identity

Applications running inside a cluster typically use a workload-specific ServiceAccount and the library's in-cluster configuration. Standard file locations commonly encountered are:

```text
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

The CA is used to verify the server; the token is used for authentication. Do not print token contents to prove the mount succeeded. Ensure the container user's permissions allow reading the required files and verify the client's mechanism for refreshing credentials when tokens rotate.

Example Pod template snippet for an application that **actually needs to call the API**:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-reader
      automountServiceAccountToken: true
```

The ServiceAccount must exist in the Pod's namespace and have RBAC matching its needs. This is a template snippet, not a full Deployment. Do not mount an admin kubeconfig taken from a laptop into a Pod in place of a ServiceAccount.

If the application only uses Kubernetes DNS/Services and mounted configuration without calling the API directly, you can choose `automountServiceAccountToken: false`. In that case, ensure enabled features no longer require API credentials or that another explicitly designed credential mechanism is in place. Automount semantics are described in [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Analyze feature by feature:

| Feature | Access Path to Protect |
| --- | --- |
| Direct DiscoveryClient | Application to Kubernetes API |
| Reading ConfigMap/Secret via API | Application to Kubernetes API, plus permissions on corresponding resources |
| Reading configuration from volume | File delivery path into Pod and file read permissions |
| HTTP DiscoveryClient | Application to Discovery Server; server to Kubernetes API |
| Configuration Watcher | Watcher to API; watcher/bus to refresh-receiving application |
| HTTP client via LoadBalancer | Application to selected instance or Service |

TLS verification on one hop does not automatically protect another hop. For example, a watcher that properly verifies the API server but calls a refresh endpoint over an uncontrolled path still needs proper redesign. Do not forward Kubernetes credentials to downstream services just because downstream was found via discovery.

## 7. Protecting kubeconfig and Associated Credentials

### 7.1. Protect Both the File and Its Parent Directory

If a kubeconfig references an external private key, that key is also within the protection scope. If using a credential plugin, protect the binary, plugin config, and its credential cache. Read-only permissions on a kubeconfig file do not prevent someone with write access to the parent directory from replacing the file.

On Linux/macOS, for directories/files owned by your account, an example of minimal permissions for a dedicated dev kubeconfig:

```sh
chmod 700 "$HOME/.kube"
chmod 600 "$HOME/.kube/orders-dev.yaml"
chmod 600 "$HOME/.kube/credentials/orders-reader.key"
```

The files must exist, ownership must be correct, and subdirectories containing credentials must also be appropriately restricted. Do not apply these commands mechanically to platform-managed volumes or directories needing multi-identity access.

On Windows/NTFS, inspect the DACLs of the exact files and related directories:

```powershell
$devKubeconfig = 'C:/Users/learner/.kube/orders-dev.yaml'
$devPrivateKey = 'C:/Users/learner/.kube/credentials/orders-reader.key'

icacls.exe $devKubeconfig
icacls.exe $devPrivateKey
```

`icacls` displays or modifies DACLs; official documentation is on [Microsoft Learn](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls). Under Security/Advanced for the files and folders, check both inherited and explicitly granted permissions, removing unnecessary read/write access for non-essential groups per machine policy. Retain permissions for the operating account and required system administration principals.

Disabling inheritance alone does not automatically remove all explicitly granted permissions. Setting a file read-only alone does not ensure confidentiality either. ACLs do not stop a process already running under the same authorized account from reading credentials; hence, use narrow-scoped credentials with appropriate lifetimes.

### 7.2. Git, Images, and Artifacts

- Keep real kubeconfigs outside repositories; keep only templates with illustrative values in repos.
- Use proper ignore rules and secret scanning, but do not treat ignore rules as remediation for a credential already committed.
- Do not include kubeconfigs in Docker build contexts unnecessarily. Deleting a file in a later layer does not remove the credential from an earlier layer.
- Do not include kubeconfigs in JAR resources, source maps, project backups, or CI artifacts.
- Inspect terminal transcripts, screenshots, and log bundles before sharing.

A Kubernetes Secret also does not automatically make a kubeconfig safe for everyone: you must control RBAC, storage, and workload access. The [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) documentation explains that Base64 does not ensure confidentiality and access to Secrets must be restricted.

### 7.3. CI and Shared Machines

CI jobs should have dedicated identities and permissions scoped just enough for the job; avoid using a personal kubeconfig with access to multiple clusters. If a temporary file must be created from a secret store, supply it only to the job needing it, lock down ACLs before use, and control logs/artifacts/caches. End-of-job cleanup does not substitute for handling a compromised credential.

Do not pass real tokens in CLI arguments, such as via `--token` in logged commands. CI masking is only a supporting layer; data can change format or appear where filters fail to recognize it.

With RBAC, restrict namespaces, resources, and verbs to the features actually used; bulk Secret reading carries a different impact than Service reading. Refer to [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/). Proper TLS and least privilege complement each other.

## 8. Hands-On Connection Verification Without Exposing Credentials

### 8.1. Preparing the Trust Source

Use a dev API endpoint provided by the admin team, a CA bundle obtained through an authenticated channel, and a kubeconfig containing only a narrowly scoped test identity. The OpenSSL commands below target OpenSSL 3.5 or versions with matching options.

Inspect local CA certificate metadata without reading any private key:

```powershell
openssl x509 -in 'C:/Users/learner/.kube/pki/dev-server-ca.pem' -noout -subject -issuer -dates -fingerprint -sha256
```

Compare the fingerprint against the authenticated administrative source. For multi-certificate bundles, the command above does not replace checking every CA in the bundle. `x509` reads information from a file; it does not yet prove the network endpoint presents the matching certificate. Options are described in [openssl-x509](https://docs.openssl.org/3.5/man1/openssl-x509/).

### 8.2. Testing Server TLS Separately

Do not supply a token or client private key for this server check:

```powershell
openssl s_client -connect api.dev.example.internal:6443 -servername api.dev.example.internal -verify_hostname api.dev.example.internal -verifyCAfile 'C:/Users/learner/.kube/pki/dev-server-ca.pem' -verify_return_error -brief
```

`-servername` sends SNI, and `-verify_hostname` enforces DNS identity checking. `-verifyCAfile` specifies the CA set used for verification; `-verify_return_error` causes the test to abort when verification fails. Without requesting abort on error, `s_client` may continue for diagnostics despite certificate errors. See [openssl-s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/).

After observing the result, close the interactive connection if it remains open. If the endpoint requires a client certificate at the TLS level, an error requesting client credentials may appear; distinguish that error from failure to verify the server certificate.

This result verifies only the network path and OpenSSL's trust settings. It does not verify that the JVM uses the same CA or has valid credentials/RBAC.

### 8.3. Checking kubeconfig and Dev Identity Permissions

After reviewing file/plugin sources, use the exact kubeconfig and context:

```powershell
$devKubeconfig = 'C:/Users/learner/.kube/orders-dev.yaml'
$devContext = 'orders-dev'

kubectl --kubeconfig $devKubeconfig --context $devContext --request-timeout=10s auth whoami
kubectl --kubeconfig $devKubeconfig --context $devContext --request-timeout=10s auth can-i list services --namespace shop
kubectl --kubeconfig $devKubeconfig --context $devContext --request-timeout=10s auth can-i watch services --namespace shop
kubectl --kubeconfig $devKubeconfig --context $devContext --request-timeout=10s get services --namespace shop -o name
```

Use `auth whoami` when supported by client/server versions; it helps cross-check the identity received by the server without printing tokens for diagnostics. See [kubectl auth whoami](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_whoami/).

`auth can-i` tests authorization for an operation without starting a long-lived watch. `get services -o name` further verifies reading actual resources; the list of Service names is still internal data to be shared only within permitted scope.

Do not use `--as` to assume the application shares the same identity, as that is an impersonation mechanism with separate permission requirements. Do not use `--insecure-skip-tls-verify` in these verification commands.

### 8.4. Testing on the Spring Application Itself

Run the application with the intended starter, profile, and deployment environment. Trigger actual API read operations for the needed features: discovery, API configuration loading, or watcher. Check redacted logs to confirm endpoint, client type, and outcome.

Do not merely hit an endpoint returning cached data and treat it as proof that a new handshake succeeded. For informer/watch, observe initialization and one connection re-establishment per test procedure; an already-open connection can mask problems when loading a new CA.

Criteria for a passing run: the client verifies the server, the API recognizes the right dev identity, authorized operations succeed, and no credentials appear in output. Succeeding at reading a ConfigMap does not prove the watch or Secret loading flow has also been verified.

## 9. Negative Testing: Verifying Invalid Connections Are Rejected

Succeeding with the right CA is not enough to prove the client checks certificates. Test controlled failure cases in the dev environment, changing only one factor at a time.

| Scenario | Expected Result | What Is Verified |
| --- | --- | --- |
| Valid CA, valid name | Passes server check; proceeds to auth/RBAC | Valid configuration works |
| CA does not trust server chain | New connection fails at certificate verification | Not accepting arbitrary certificates |
| Expected name not in SAN | Fails at identity verification | Hostname verification is not disabled |
| Expired/invalid dev credential | Appropriate auth error after or during TLS depending on mechanism | Separates credentials from trust |
| Valid credential but lacking `watch` | Watch request is denied | RBAC is enforced independently |

Example of testing a wrong hostname with OpenSSL while still connecting to the real dev endpoint and keeping SNI unchanged:

```powershell
openssl s_client -connect api.dev.example.internal:6443 -servername api.dev.example.internal -verify_hostname definitely-not-the-api.invalid -verifyCAfile 'C:/Users/learner/.kube/pki/dev-server-ca.pem' -verify_return_error -brief
```

The `.invalid` name here is solely the **value to verify against**; the command does not ask to connect to that name. Expect a hostname error, not success followed by an HTTP response.

To test a wrong CA, replace the verification file with a valid test CA that did not sign the server chain. Ensure no other trust anchor remains that would still trust the chain; an unreadable file only tests a file-read error and does not prove certificate chain checking.

Next, repeat the corresponding conditions on the **Spring application's transport**, using dev configuration or an appropriately managed test TLS endpoint. Open a new connection and verify the operation actually fails. Do not send production credentials to a mock server; use a test identity or an endpoint not requiring credentials to verify TLS.

Do not modify a shared kubeconfig to run negative tests. Use a separate test configuration, keep authorized endpoints/contexts, and restore valid trust sources after testing. These tests verify rejection mechanisms; OpenSSL results do not replace results from the Java client.

## 10. Layered Error Diagnosis

| Symptom | Cause Group to Investigate | Correct Direction to Fix |
| --- | --- | --- |
| `UnknownHostException` or name resolution failure | DNS, wrong endpoint, VPN disconnected | Verify name and resolution path in runtime environment |
| Timeout before handshake | Route, firewall, proxy, NetworkPolicy | Check connectivity to exact host/port |
| `PKIX path building failed`, unknown authority | Wrong CA, missing intermediate, transport reading a different trust source | Verify chain and CA source actually loaded |
| Hostname/SAN mismatch | Wrong URL, SAN lacks expected name/IP | Fix endpoint or issue certificate per design |
| Certificate expired / not yet valid | Expiration, incomplete rotation, or clock skew | Check system time and PKI lifecycle |
| TLS error requesting/rejecting client cert | Client certificate missing or rejected by server | Check mTLS mechanism, client chain, and expiration |
| HTTP `401` | Credential missing, expired, wrong audience/issuer | Inspect credential provisioning without printing tokens |
| HTTP `403` for resource/verb | Wrong identity or RBAC | Cross-check user/group/ServiceAccount and bindings |
| kubectl works but Java fails | Different context, CA, proxy, filesystem, or client | Selectively compare effective configurations |

Scenario example: after switching laptops, `orders` hits `PKIX path building failed`; the team copied the kubeconfig but forgot the `pki` directory. The fix is to obtain the right CA again and correct the path/configuration source. Enabling trust-all might let the app continue running, but removes verification of the API server's identity.

A corporate proxy can alter the observed path or certificate. Add a proxy CA only when that is an approved design for Kubernetes traffic; do not blindly trust every proxy CA or bypass the proxy through unauthorized configuration.

When TLS debugging is needed, use a test environment, limit log duration and scope, and inspect output before sharing. Do not enable broad HTTP headers/body logging indiscriminately; ConfigMaps, Secrets, and auth headers carry different sensitivity levels.

## 11. CA Rotation and Leak Remediation

### 11.1. Rotation Must Be Verified with New Connections

There are three separate lifecycles: server certificate/CA, client credentials, and client/transport objects inside the JVM. Replacing a CA file on disk does not guarantee a running client immediately reloads it. Likewise, Spring refreshing business configuration does not automatically recreate the Kubernetes client's TLS context.

A CA rotation plan must define the trust overlap window if supported by the system, how the new bundle is distributed, how clients reload it, and how new connections are verified. Roll out in waves to observe errors before migrating all workloads. Do not remove the old CA while valid clients have not yet received the new trust material.

For rotating tokens, confirm the library version and token-file reading mechanism support the expected lifecycle. Do not copy a current token into a static configuration string and assume it will keep updating.

### 11.2. If a kubeconfig or Key Has Been Exposed

Respond according to the actual credentials inside the file, not merely by renaming or deleting the kubeconfig from a machine:

1. Identify the clusters, identities, tokens, keys, or plugin caches within the exposure scope.
2. Revoke/replace credentials using mechanisms supported by the authentication system; reduce or remove associated permissions when needed to contain impact.
3. Check everywhere the file passed through: Git history, image layers, artifacts, logs, backups, and recipient machines.
4. Check audit logs across the granted permission scope for anomalous usage.
5. Issue new credentials with narrow permissions, then verify old credentials can no longer perform operations that must be blocked.

Do not assume issuing a new client certificate invalidates the old certificate. Kubernetes X.509 authentication has certificate revocation limitations; coordinate with administrators on permissions, lifetimes, and PKI for your cluster version. Reference [Kubernetes authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#x509-client-certs).

If the credential ever held very high privileges, do not assume deleting one RoleBinding blocked all access paths. Remediation outcomes must be grounded in actual active permissions and authentication mechanisms.

## 12. Completing a Trustworthy Integration Configuration

For `orders`, what must be demonstrable is: the Java process selects the intended dev cluster, uses a CA from a trusted source, rejects invalid certificates/names, sends the intended workload identity, and only reads/watches necessary resources. The kubeconfig and any referenced credentials must stay outside shared artifacts.

Evidence that can be retained includes client version, deployment profile, verified trust source, positive/negative test results, and granted verbs. You do not need to save tokens/private keys to prove a test passed.

Self-check questions:

- Is `server.ssl.enabled=true` enough to protect the Kubernetes client connection? **No; you must inspect the outbound transport and its CA source.**
- Does a kubeconfig having only `namespace: shop` prevent the identity from accessing other namespaces? **No; permissions are governed by policy/RBAC.**
- Can a public CA be edited freely by anyone? **No; the integrity of the trust anchor determines which servers are trusted.**
- Does OpenSSL succeeding prove Java is not using trust-all? **No; you must test rejection on the Java client itself.**
- Does removing a kubeconfig from the latest commit finish remediating an exposed token? **No; you must handle the credential itself and all distributed copies.**
- Do you need to enable every Spring Cloud Kubernetes feature just because an app runs in a Pod? **No; choose features by need, and from there determine the exact connections and credentials to protect.**
