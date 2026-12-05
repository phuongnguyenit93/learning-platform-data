# Rotating Passwords, Tokens, and Certificates

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, credential rotation is the process of changing the authentication data actively used by a system. Modifying a Secret object completes only one segment of that process.

A Spring application may have already read a password into a connection pool, retained a token inside an HTTP client, or built an `SSLContext` from a certificate and private key pair. These objects do not necessarily change immediately when a Secret is updated.

This lesson explains how to coordinate the credential issuer, Kubernetes, the application, and the target system. The main example uses `payments-service` in the `payments` namespace. All illustrative values are dummy data; commands are practice guidelines, not outputs from a live cluster.

## 1. Which Layers Must a Rotation Pass Through?

The path can be modeled as follows:

```mermaid
flowchart LR
    A["Issuing system creates new credential"] --> B["Kubernetes Secret receives data"]
    B --> C["Pod receives via API, volume, or environment variable"]
    C --> D["Spring loads configuration"]
    D --> E["Pool, client, or TLS connector uses new version"]
    E --> F["Target system accepts new version"]
    F --> G["Revoke old version per plan"]
```

Each arrow needs its own mechanism and evidence. For example:

- The Secret has new data, yet the running container keeps old environment variables.
- A file in a volume changed, yet the application only read the file once at startup.
- `Environment` changed, yet the HTTP client still holds a previously constructed authorization header.
- A pool still succeeds on queries over previously authenticated connections, while new connections use the wrong password.
- Certificate files changed, yet a TLS connector still serves the old certificate.

Therefore, “Secret updated,” “Pod is Ready,” and “new credential is used successfully” are three statements that must be verified separately.

### Distinguishing Data Versions from Kubernetes Object Versions

Labels like `v2` or a non-secret release identifier can be used to track a transition. `metadata.resourceVersion` serves Kubernetes versioning and synchronization mechanisms; do not use it as a business credential sequence number or proof that a client is using new data.

A version label on a Pod also indicates only the Pod's intended configuration. It does not replace an actual authentication test.

## 2. Passwords, Tokens, and Certificates Have Different Lifecycles

| Data Type | Where Validity Is Decided | Application Component Usually Holding State | What Must Be Verified |
| --- | --- | --- | --- |
| Database password | Database or account management system | `DataSource`, connection pool | A new connection can log in with the new account |
| API token | API provider | HTTP client, interceptor, cache | New requests are accepted using the new token |
| OAuth access/refresh token | Authorization server and resource server | OAuth client, token store | Re-issuance, expiration, and revocation follow the protocol |
| Certificate and private key | CA and TLS verifying peers | TLS connector, `SSLContext`, TLS client | New handshakes use the right certificate and trust chain |

Kubernetes Secrets store and distribute data. They do not automatically change passwords in a database, issue API keys, renew certificates, or revoke tokens at a provider.

For example, changing `old-password` to `new-password` in a Secret before the database accepts the new password will cause subsequent logins to fail.

Also distinguish business tokens from the ServiceAccount token used to call the Kubernetes API. Rotating a payment token does not mean changing the Pod's Kubernetes identity token.

## 3. Choosing How to Deliver the New Version to the Application

| Secret Delivery Path | What Happens When the Secret Changes | What the Application Must Do |
| --- | --- | --- |
| `env` or `envFrom` | Environment variables of a running container do not update automatically | Recreate container/Pod per plan |
| Regular Secret volume | Kubernetes updates files with eventual consistency | Re-read files and update consuming components |
| Secret mounted via `subPath` | Does not receive automatic Secret updates through that mount | Redesign mount or recreate Pod |
| Spring Cloud Kubernetes reading API at startup | Loaded values do not automatically become a continuous watch mechanism | Supported reload or restart |
| Configuration Watcher | Can emit refresh notifications when properly configured | Receive notifications, reload source, and update eligible clients/beans |

Kubernetes documents volume update delay and `subPath` limits in [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod). Using Secrets as environment variables is presented in [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Do not pick a number like “wait 10 seconds” and treat it as a guarantee that every Pod has received the new version. Latency and update paths must be measured, observed, and verified for each environment.

### Re-reading Files Is Not Just Opening a Path

A file may have changed while the application still holds the old value in memory. If implementing dynamic reload, determine:

1. Which signal indicates data changed.
2. Where the fresh read obtains the complete required dataset.
3. How to validate new data before activation.
4. How to swap clients/pools without breaking in-flight requests.
5. Behavior when new data is invalid.

Related keys—such as username/password or certificate/private key—must be handled as a compatible set. Do not build a mechanism that could activate a new username with an old password by reading and applying values piecemeal.

## 4. Process with an Overlap Window Between Old and New Versions

For systems allowing two credentials to be valid simultaneously during a window, use the following process:

| Stage | Activity | Gate to Proceed |
| --- | --- | --- |
| Preparation | Inventory all consumers, loading paths, and rollback plan | No overlooked Jobs, consumers, or services outside the main Deployment |
| Issuance | Create new version at target system, keep old temporarily | New version has exact permission scope and is already active |
| Distribution | Put new version into Secret | Exact namespace, name, and keys |
| Transition | Roll out or reload consuming components | Required instances have received new configuration |
| Verification | Make new requests, connections, or handshakes | Evidence exists that the new version works |
| Revocation | Disable old version at the authority deciding validity | No legitimate consumer still needs the old version |
| Cleanup | Remove leftover references, Secrets, and permissions per policy | Do not remove data still needed by operations |

The overlap window must cover distribution, transition, completion of in-flight work, and verification. You can plan a conservative budget:

```text
T_overlap must cover:
  distribution time
  + reload or rollout time
  + time to finish old work/connections that must drain
  + verification time
  + buffer
```

This is a planning framework, not a formula proving a hard time bound. A long-running Job or an overlooked external system can invalidate the plan's assumptions.

### If the Provider Accepts Only One Version

Not every database, API, or identity system supports two concurrent credentials. Without an overlap window, choose a mechanism supported by the target system, such as a second account, second credential, coordinated cutover, or a maintenance window.

Do not promise “zero downtime” solely because Kubernetes has rolling updates.

### If the Old Version Is Compromised

Routine rotation prioritizes controlled transition. When responding to an exposed credential, you may have to revoke the old version earlier and accept disruption to shorten the exposure window.

In that case, the recovery plan must prevent bringing the compromised credential back into use.

## 5. Rotating Database Passwords and Handling Connection Pools

Suppose `billing-service` uses database account `billing_app_v1`. One approach when database and policy allow it is:

1. Create `billing_app_v2` with equivalent business privileges scoped strictly to need.
2. Deliver the new username/password via a new Secret.
3. Transition instances to the new account.
4. Open a new connection and perform an authorized business operation.
5. Wait for or handle old sessions per policy.
6. Disable the old account.

This is an illustrative approach using two accounts. It differs from changing a single account's password in place, which can prevent existing clients from opening additional connections.

### Why Is a Successful Query Not Enough?

A pool can return a connection authenticated before the password change. A query succeeding over that connection does not prove the new password is right.

Distinguish between:

- Existing connections continuing to work.
- The pool being able to open new connections with the new configuration.
- Newly started instances being able to create pools.
- Business privileges of the new account meeting requirements.

Whether changing a password or locking an account immediately terminates open sessions depends on the database. The plan must verify that behavior separately.

### Refreshing Configuration Does Not Guarantee Refreshing `DataSource`

Do not apply `@RefreshScope` as a universal switch for every pool. Spring Cloud Context documentation notes that `HikariDataSource` is among the types not refreshed by the default mechanism; see [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

Without a designed and verified pool-replacement mechanism, a controlled rolling restart usually creates a clearer boundary: new Pods initialize pools with new credentials, and old Pods finish work per termination policy.

The application must still configure appropriate graceful shutdown, transaction, and connection timeouts. Swapping a pool mid-transaction is not simply changing a property in `Environment`.

## 6. Example: Rotating an API Token Using Version-Named Secrets

The following example assumes the API provider allows `token-v1` and `token-v2` to remain valid together during a transition window. These two names are version identifiers, not real token values.

Currently `payments-service` reads the token via `secretKeyRef` from `payments-api-credentials-v1`. We pick a new Secret and rolling update so each new container receives a deterministic dataset.

### Step 1: Issue the New Token at the Provider

Create the new token with exact scope, audience, and expiration per policy. Verify the token is active using an authorized tool; do not put the token value in deployment logs.

If the new token exists only in the Secret and not yet at the provider, the issuance step is incomplete.

### Step 2: Create the New Secret

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-api-credentials-v2
  namespace: payments
type: Opaque
immutable: true
stringData:
  payments.api.token: DEMO_ONLY_NOT_A_REAL_TOKEN_V2
```

The dummy value above only illustrates structure. In real environments, an authorized pipeline or secret management system supplies the data; do not commit real tokens into manifests.

`immutable: true` ensures the next data change requires a new object rather than modifying this object's data. It helps bind one name to one dataset in the example, but does not replace RBAC or revocation at the provider. See [Immutable Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#immutable-secrets).

### Step 3: Update the Reference in the Pod Template

Configuration addition for the existing Deployment:

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      annotations:
        credentials.example/revision: "v2"
    spec:
      containers:
        - name: payments-service
          env:
            - name: PAYMENTS_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: payments-api-credentials-v2
                  key: payments.api.token
```

This is a fragment to merge into an existing manifest, not a complete Deployment. Retain appropriate image, selector, probe, resource, and other Deployment fields.

Changing the Secret reference in the Pod template creates a deployment change. `maxUnavailable: 0` and `maxSurge: 1` express the intent to keep all desired replicas available while adding at most one extra Pod; the cluster must have resources and conditions to let the rollout advance. This mechanism is described in [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

The application must actually consume `PAYMENTS_API_TOKEN` according to its configuration contract. If a higher-precedence value remains or the client reads another property name, new Pods may still fail to use the intended token.

### Step 4: Observe the Rollout and Perform Business Verification

After the Deployment change is applied per environment procedures:

```powershell
kubectl -n payments rollout status deployment/payments-service --timeout=180s
kubectl -n payments get pods -l app=payments-service
```

The `app=payments-service` selector is an assumption of the example; use your actual selector when deploying. The command timeout is an operator wait limit, not a guarantee the rollout will finish within three minutes.

Next, test a new request from the transitioned instances to the target API, preferring a check operation that does not create real transactions. You can use a provider-supplied credential ID for cross-checking without printing the token.

Readiness and rollout results must be paired with authentication evidence. A health endpoint that only checks process liveness does not prove the new token is accepted.

### Step 5: Revoke the Old Token and Clean Up

Revoke `token-v1` only after checking all consumers, including workers, long-running Jobs, and systems outside the main Deployment.

After revocation, verify the new version still works and the old version is rejected using authorized tools. Finally, remove old references and Secrets per retention policy.

Deleting `payments-api-credentials-v1` from Kubernetes does not automatically invalidate `token-v1` at the provider. A token copied outside the cluster can remain valid if it has not been revoked or expired.

If another application reads Secrets via the API using a Role restricted by `resourceNames`, grant permission for the new version name before switching the application and revoke permission for the old name when finished. The `secretKeyRef` path in this example does not require granting Secret API permissions directly to the application process.

## 7. OAuth Tokens Need Protocol Mechanisms, Not Just Swapping Secrets

A short-lived access token usually needs to be re-acquired by an OAuth client via a flow supported by the identity system. If an application receives a static token via a Secret and holds it indefinitely, having a short token lifetime does not automatically create a renewal mechanism.

Distinguish three operations:

| Operation | Meaning |
| --- | --- |
| Issue new token | Authorization server issues a new credential |
| Refresh token or re-acquire via appropriate grant | Client receives the next access token per protocol |
| Revoke token | Request invalidation of a token according to authorization server capabilities |

[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) defines the OAuth token revocation endpoint. Revocation capability and impact on related tokens must be verified with the provider in use.

Do not assume editing or deleting a Secret containing a JWT will make every resource server stop accepting that JWT immediately. Where tokens are validated, verification mechanisms, and revocation policies determine effective validity.

If you need to rotate the `client_secret` used to obtain tokens, that is a separate credential from the access token. Transition OAuth clients to the new client secret first, and only then revoke the old one per provider capabilities.

During transition, authentication errors must be distinguished from scope, audience, clock-skew, or business-permission errors. Retrying a payment transaction must also obey idempotency contracts; do not use infinite retry loops to mask credential errors.

## 8. Certificate Rotation: Key Material and Trust Chains

For TLS, identify where connections terminate:

- If TLS terminates at an Ingress or gateway, that component must receive and reload the certificate.
- If TLS terminates inside the Spring application, the application's web server consumes the key material.
- If the application uses mTLS to call another service, there are also client certificates, private keys, and client-side trust material.

Updating a certificate in one place does not automatically update every other place.

### Renewing Certificates Under the Same CA

When the trusted CA does not change, the process typically centers on the new certificate, matching certificate chain, and corresponding private key.

Verify hostname/SAN, validity period, key usage, key pair match, and deployment target before activation. “The new certificate has a later expiration date” is not enough to conclude it works for the current endpoint.

If the old private key was compromised, merely renewing the certificate while reusing the same key does not resolve the incident. Re-issue with a new key and handle revocation or untrusting per PKI policy.

### Example: Reloading a PEM SSL Bundle in Spring Boot

This configuration example is for the mechanism described in **Spring Boot 4.0** documentation. It does not claim the learner's project runs that version; cross-check against your actual BOM and runtime.

Suppose Secret `payments-tls` has been provisioned by a certificate issuance system with valid `tls.crt` and `tls.key`. Mount the entire directory into the container:

```yaml
spec:
  template:
    spec:
      containers:
        - name: payments-service
          volumeMounts:
            - name: inbound-tls
              mountPath: /etc/payments-tls
              readOnly: true
      volumes:
        - name: inbound-tls
          secret:
            secretName: payments-tls
```

This is a Deployment fragment, not a complete manifest. Do not use `subPath` in this example that needs to receive file updates.

Application configuration:

```yaml
spring:
  ssl:
    bundle:
      pem:
        inbound:
          reload-on-update: true
          keystore:
            certificate: "file:/etc/payments-tls/tls.crt"
            private-key: "file:/etc/payments-tls/tls.key"

server:
  port: 8443
  ssl:
    bundle: inbound
```

The mechanism requires the bundle consumer to support reloading. The 4.0 documentation lists Tomcat and Netty web servers as compatible consumers; see [Reloading SSL bundles](https://docs.spring.io/spring-boot/4.0/reference/features/ssl.html#features.ssl.reloading).

Do not assume an HTTP client that manually builds an `SSLContext` once will automatically update just because the bundle reloaded. For that client, provide a dedicated update mechanism or recreate the process.

The configuration above also does not request or renew certificates automatically. It handles consuming the new files once the issuance system updates them.

### Automated Issuance Still Requires Consumer Reloading

If the environment uses cert-manager, establish the private key policy, renewal timing, and application behavior when the Secret changes. You can explicitly set `spec.privateKey.rotationPolicy: Always` on supported versions to state the intent to rotate keys upon re-issuance; see [Certificate resource](https://cert-manager.io/docs/usage/certificate/#issuance-behavior-rotation-of-the-private-key).

cert-manager writing new data into a Secret does not mean an application that reads only at startup is already serving the new certificate.

### When Migrating to a New CA

Changing CAs requires coordinating trusters and certificate presenters. One overlap sequence is:

1. Distribute a trust bundle containing both the old CA and the new CA to verifying peers.
2. Confirm those peers have loaded the new trust bundle.
3. Switch servers or mTLS clients to certificates issued by the new CA.
4. Perform new handshakes across representative connection paths.
5. Once no legitimate component depends on the old CA, remove the old CA per plan.

The [trust-manager certificate rotation guide](https://cert-manager.io/docs/trust/trust-manager/#cert-manager-integration-intentionally-copying-ca-certificates) explains the need to keep both roots during the transition period.

Never distribute a CA's private key inside a trust bundle. Also never disable TLS verification to bypass errors during a CA transition; doing so removes evidence that the new trust chain works properly.

## 9. Where Does Configuration Watcher Help?

Configuration Watcher can trigger refresh notifications via HTTP or Spring Cloud Bus when properly deployed. According to Spring Cloud Kubernetes 5.1 documentation, watching Secrets must be enabled explicitly and target Secrets need matching labels; see [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

The reload path can be visualized as:

```text
Change event
  -> select the right applications to notify
  -> reload the right sources
  -> update supported beans/clients
  -> authenticate successfully with target system
```

If using file mounts, a refresh notification arriving too early can cause the application to re-read files that have not yet updated. The watcher delay must suit the environment and be paired with evidence that the new version was applied.

Do not treat a successful response from `/actuator/refresh` as proof that credentials across all replicas have switched. Verify how many replicas were notified and check the components consuming the data.

If enabling refresh endpoints, design their access controls and network path. The watcher may need permission to watch Secrets; do not grant broad `list/watch` permissions to every application Pod because of that.

DiscoveryClient and Spring Cloud LoadBalancer serve instance discovery or selection. They do not swap credentials inside pools, clients, or TLS connectors on behalf of the application. Enable only the components needed for your chosen rotation design.

## 10. Recovering When a Transition Fails

Clarify whether “rolling back” means reverting the image, Pod template, Secret, or state at the target system. These states do not necessarily change together.

### Old Version Is Still Safe and Valid

If using version-named Secrets, you can revert the Deployment to reference the old version per deployment procedures, provided:

- The old credential has not been revoked, has not expired, and is not assessed as compromised.
- The old Secret still exists and required access permissions remain appropriate.
- The restored application version is compatible with the old configuration.
- Reverting does not cause data loss or unsafe duplicate transactions.

`kubectl rollout undo` can restore a revision's Pod template, yet it cannot restore token validity at a provider or a password already changed in a database.

### Old Version Has Been Revoked or Compromised

Do not reintroduce the old version just to clear errors. Fix the loading path for the new version or issue a subsequent new version, such as `v3`.

If data was modified in place inside a shared Secret, rolling back to a previous Deployment revision can still read the new data from the same Secret name. This is one reason to decide your versioning strategy upfront.

### Behavior When New Data Is Invalid

For dynamic reloading, define clearly whether to keep the currently active version, reject the new version, or stop serving. Keeping the old version makes sense only when it remains valid and policy permits it.

Monitor reload errors, authentication errors, and remaining lifetime to avoid an application silently holding onto an expiring credential for a long period.

## 11. Completion Evidence and Common Errors

Evidence should show rotation status without containing secret values.

| Check Layer | Appropriate Evidence | What Cannot Be Inferred from That Evidence Alone |
| --- | --- | --- |
| Issuer | New credential/certificate ID and active status | All Pods are already using the new version |
| Kubernetes | Target Secret and Pod template reference the right version | Clients are using the right value |
| Rollout | New replicas ready, old replicas drained per plan | Requests to the target system authenticated successfully |
| Database | New connection using new account runs authorized operation | All old sessions have terminated |
| API token | New request succeeds; cross-check credential ID if supported | Old token has been revoked |
| TLS | New handshake shows right certificate and passes chain/hostname check | Every client or gateway has switched |
| Revocation | Old version rejected at the validity-deciding system | No copies of old data remain in logs or other stores |

For public certificates, serial numbers, validity periods, or fingerprints can aid cross-checking. However, reading certificate file metadata inside a container still does not prove the network endpoint is serving that exact certificate.

Verify handshakes over the actual hostname/SNI and real TLS path. An existing TLS connection or an HTTP connection in a pool might not perform a new handshake during the observed call.

Sample report template for the token example:

```text
Application: payments-service
Expected version: v2
Consumers transitioned: confirmed per inventory list
New request with new credential: PASS
Old credential revoked at provider: PASS
Token value in report: none
```

This is a template of evidence to collect, not results from an executed practice run.

### Classifying Errors to Fix the Right Layer

| Symptom | Layer to Check First |
| --- | --- |
| Secret changed yet app still uses old token | `env`/volume/API path, source precedence, and client cache |
| New file present yet app has not changed | Re-read mechanism, bean/client, and reload errors |
| New Pod fails to start | Missing Secret/key, namespace, API permissions if applicable, startup data |
| Database fails only when opening additional connections | Credential used for new connections and pool configuration |
| Some replicas still fail authentication | Incomplete rollout, overlooked consumer, or refresh did not reach all instances |
| TLS reports untrusted | Trust bundle, presented chain, and CA migration order |
| TLS still serves old certificate | TLS termination point, connector, path through gateway, and new handshake |
| Revoking old version causes errors after some time | Overlooked Job or consumer, long-lived sessions, caches, and un-transitioned credentials |

Never put passwords, tokens, private keys, or entire Secrets into logs to investigate causes. For requests with business side effects, retries must follow that business domain's own policy.

Successful rotation must close the full lifecycle: **issue the new version, distribute it properly, activate it in all required consumers, verify with fresh operations, and revoke the old version at the authority deciding validity**. Kubernetes and Spring Cloud Kubernetes support distribution or notification steps; application design and operational procedures must connect those steps into a verifiable process.
