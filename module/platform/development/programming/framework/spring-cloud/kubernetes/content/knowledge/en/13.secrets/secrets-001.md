# Secret and the Boundaries for Protecting Sensitive Information

In the **Secret** chapter of **SPRING_CLOUD_KUBERNETES**, Secret should be understood as a mechanism for controlled distribution of sensitive data. It helps separate passwords, tokens, and private keys from regular configuration, but it does not automatically protect data from every user, workload, or operational tool.

A system is only protected when Kubernetes permissions, how data is delivered to the Spring application, logging, and credential lifecycles are all designed properly. Enabling Secret in Spring Cloud Kubernetes does not replace RBAC; mounting a Secret into a volume also does not prevent a process that has read it from leaking the value.

This lesson establishes those responsibility boundaries so you can choose the right loading mechanism, enable only the Kubernetes features you need, and check application health without exposing secrets.

## 1. What Problem Does Secret Solve?

A Secret is a namespaced Kubernetes object used to hold data that requires access control, such as:

- Database account passwords.
- API tokens for payment or email providers.
- Private keys used for TLS or data signing.
- Credentials for registries or other systems, depending on the Secret type.

An application can receive Secret data via a volume, environment variables, or the Kubernetes API. This choice affects the permissions that must be granted, the places where the data appears, and how updates are handled when secrets are rotated.

Secret provides a dedicated object and interface for applying policies. It is not a guarantee that values are encrypted everywhere or that only the primary application can read them.

### Classification Based on Content

| Value | Typically Appropriate Source | Notes |
| --- | --- | --- |
| Timeouts, connection limits, non-sensitive feature flags | ConfigMap or packaged configuration | Secret permissions are not needed just to use these parameters |
| Service URLs without credentials | ConfigMap, if policy allows | URLs can still contain infrastructure details that need restriction |
| URLs with passwords or tokens in the query string | Secret or split out the secret part | Do not treat the entire URL as public just because the key is named `url` |
| Passwords and access tokens | Secret or an appropriate secret management system | Issuance, expiration, and revocation also need to be managed |
| Private keys | Secret or an appropriate key management mechanism | Do not confuse with certificates or public keys |
| Sensitive customer business data | Access-controlled business data store | Secret is not a database for all sensitive data |

A key's name does not determine its sensitivity level. A key named `config` can still contain a password; an object named `public-settings` can still be misused to store tokens.

## 2. Base64 Is Not a Security Boundary

An illustrative Secret example:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-credentials
  namespace: shop
type: Opaque
stringData:
  payment.api-token: "REPLACE_WITH_TRAINING_TOKEN"
```

The value is a placeholder for reading the example, not a token used in deployment. Do not replace it with real credentials and commit the manifest to a repository.

The two data fields serve different roles:

| Field | Input Representation | Security Meaning |
| --- | --- | --- |
| `data` | Base64-encoded values | Anyone who can read the value can decode this representation |
| `stringData` | Plaintext strings convenient when creating or updating | Does not make data more secret; manifests and transport still need protection |

Kubernetes converts string data submitted via `stringData` into the Secret's data format. Neither approach turns a manifest containing real values into a safe document to share.

`type: Opaque` describes the generic Secret data type; it is not a choice of encryption algorithm.

Distinguish between:

- **Base64**: a reversible data representation.
- **Encryption in transit**: protects the transport channel according to the mechanism and configuration in use.
- **Encryption at rest**: protects data stored in the storage layer according to cluster configuration.
- **Access control**: determines which identities are allowed to retrieve or use the value.

Encryption at rest does not block an identity that has already been permitted by the API to read the Secret. On a legitimate read, the recipient must be given a usable value.

Do not infer encryption-at-rest status merely from an object having `kind: Secret`. You need to know the actual cluster configuration, how encryption keys are protected, and the associated backups.

## 3. Identify the Boundaries a Secret Crosses

A common path:

```text
Credential issuance system
    -> deployment or synchronization pipeline
    -> Kubernetes Secret
    -> Kubernetes API or volume or container environment
    -> Spring process
    -> client calling the target resource
```

At each arrow, you must know who is allowed access and whether data is copied elsewhere.

| Boundary | Subjects to Consider | Risks to Control |
| --- | --- | --- |
| Issuance | Administrators, pipelines, secret management systems | Over-privileged tokens, no expiration, or inability to revoke |
| Storage in Kubernetes | API identities, cluster admins, backup systems | Reading beyond need, accessing backups or protection keys |
| Injection into Pod | Pod creators, volume configuration, container access | Unauthorized workloads still have a path to receive the secret |
| In-application use | Application code, libraries, diagnostic tools | Logs, exceptions, dumps, or endpoints leaking values |
| Calling external services | Client and target system | Leakage via URLs, logged headers, transport channels, or abused accounts |
| End of lifecycle | Rotation and revocation procedures | Old values remain usable even after the Secret is replaced or deleted |

A Secret with strict RBAC that is still printed to logs crosses the application boundary. A Secret encrypted at rest but readable by every workload still has an overly broad access scope.

## 4. Who Can Read a Secret via the Kubernetes API?

RBAC must consider the resource, verbs, and namespace scope.

- `get` allows retrieving an object according to the corresponding request.
- `list` on Secrets can return the contents of multiple Secrets within the permitted scope, not just a list of names.
- `watch` can receive events accompanied by object data according to the corresponding permissions and requests.
- Read permissions across multiple namespaces or cluster-wide expand the blast radius.

Do not grant `list` on all Secrets just to check whether a specific token exists.

A narrow policy for a client that only needs to retrieve one Secret by name can be expressed as:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-read-credential
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["checkout-credentials"]
    verbs: ["get"]
```

A Role has no effect on a ServiceAccount unless attached via a RoleBinding. For example, with the `checkout-service` ServiceAccount already created:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-read-credential
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout-service
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-read-credential
```

This pattern describes `get` permission for a single name; it does not guarantee that every Kubernetes client or watch mechanism will run with only that permission. A library version may use `list` to discover sources or require other operations.

If the client needs `list` or `watch`, you must check how calls are made and the corresponding resource scoping conditions. Do not assume `resourceNames` automatically filters every list call. Before expanding permissions, consider configuring a specific source or choosing a different data delivery path.

Namespaces help organize resource scope, but they do not create a solid boundary by themselves if an identity has already been granted broad permissions across multiple namespaces.

## 5. Lacking Permission to `get` Secret Is Not Enough to Conclude Secrets Cannot Be Obtained

You must also consider permissions that allow delivering data to a user-controlled workload.

For example, someone with permission to create Pods in a namespace can create a workload referencing a Secret if admission policies and other constraints do not prevent it. Kubernetes can provide a Secret to a Pod without requiring the application process's ServiceAccount to have `get` permission on Secrets via the API.

Access paths to consider include:

- Creating or modifying a workload to mount a Secret.
- Adding a container or replacing an image to read data supplied to the Pod.
- Using exec access inside a container holding the secret.
- Accessing nodes or infrastructure components capable of reaching workload data.
- Reading logs, dumps, or monitoring data that the application has exposed.

Therefore, a Secret protection policy must combine RBAC, workload policies, operational permissions, and infrastructure boundaries. Do not use a single `get secrets` permission check as complete proof that a secret cannot be read.

Modify permissions on Secrets also deserve attention: someone who does not need to read the current value but can replace it can still alter authentication targets, cause disruptions, or affect application behavior. Both confidentiality and integrity must be protected.

## 6. Choosing How to Deliver Secrets to Spring

| Loading Path | Does the application directly call the API to fetch the Secret? | Points to Protect |
| --- | --- | --- |
| Spring Cloud Kubernetes via API | Yes | Client identity, RBAC, source scope, in-process data |
| Secret volume + Spring Boot file reading | Not just for reading mounted files | Volume references, containers receiving mounts, file permissions, in-process data |
| Environment variables from Secret | Not just for receiving environment variables | Process environment, diagnostic tools, in-process data |

No option keeps secrets completely hidden from the application code itself once it is authorized to use the value. When a process is compromised, secrets that the process can read must be considered exposed.

### Option A: Reading via Spring Cloud Kubernetes

An example showing the intent to load a single Secret source via the API:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        name: checkout-credentials
        namespace: shop
```

The example assumes a compatible set of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes starter versions that support Config Data with `kubernetes:`. You must check profile-specific source options or additional version options to determine the full set of objects the client will read.

Three conditions are not substitutes for each other:

1. Libraries and imports must allow loading the source.
2. Feature configuration must allow reading Secrets via the API.
3. The actual identity must be permitted by RBAC to perform the required operations.

`enable-api: true` does not automatically grant a Role. Conversely, having a Role to read Secrets does not automatically make values appear in the Environment unless the loading mechanism is configured.

If an application only needs to read one specific Secret, do not broaden it to selecting all Secrets in the namespace for convenience. If the API is not needed for reading Secrets, consider the volume path instead of retaining extra permissions and clients just for this purpose.

### Option B: Mounting as Files and Using configtree

With the Secret illustrated above, a Pod can be created:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-secret-demo
  namespace: shop
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/checkout-service:training
      volumeMounts:
        - name: payment-credential
          mountPath: /run/app-secrets
          readOnly: true
  volumes:
    - name: payment-credential
      secret:
        secretName: checkout-credentials
        items:
          - key: payment.api-token
            path: payment.api-token
```

The image is a placeholder for this lesson. This example assumes the application does not need to call the Kubernetes API using a mounted ServiceAccount token.

Kubernetes exposes the selected key as a file:

```text
/run/app-secrets/payment.api-token
```

Spring Boot startup configuration:

```yaml
spring:
  config:
    import: "configtree:/run/app-secrets/"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
```

Here, Spring Boot reads the file tree; Spring Cloud Kubernetes Secret reading does not need to be enabled to do that. If the project does not include the corresponding Kubernetes libraries, only the import for reading files is needed.

Disabling the Spring Cloud Kubernetes Secret feature does not delete files that Kubernetes has mounted and does not prevent Spring Boot from reading them through its own mechanism.

`items` brings only the required key into the example's volume. Do not mount the entire set of credentials into a container that only needs a single token.

If the application still needs `DiscoveryClient` or another feature that calls the API, the corresponding identity and permissions must be reconfigured. Reading Secrets from a volume does not grant discovery permissions, nor does it require granting Secret API read permissions to the discovery client.

### Option C: Environment Variables

Example mapping a single key:

```yaml
env:
  - name: PAYMENT_APITOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-credentials
        key: payment.api-token
```

The name `PAYMENT_APITOKEN` represents `payment.api-token` according to Spring Boot's property-to-environment-variable relaxed binding rules: replace dots with underscores, remove hyphens, and convert to uppercase.

Do not place real values in the manifest's `value` field instead of `secretKeyRef`. Also do not print all environment variables when troubleshooting.

Environment variables of a running container do not update automatically when a Secret changes. If using this approach, you must have a strategy to recreate containers to pick up new values.

## 7. Maintaining Protection Boundaries After Binding

Once data enters the Spring Environment, it is still a secret. Successful binding does not change its sensitivity level.

Example properties class for Java 17, Spring Boot 3, and Bean Validation:

```java
package com.example.checkout;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payment")
public class PaymentCredentials {

    @NotBlank
    private String apiToken;

    public String getApiToken() {
        return apiToken;
    }

    public void setApiToken(String apiToken) {
        this.apiToken = apiToken;
    }
}
```

Register this class via `@ConfigurationPropertiesScan` or an equivalent mechanism and include the appropriate validation library.

The class does not generate a `toString()` containing the token. This is only a safeguard against accidental exposure, not protection against code authorized to call the getter or read memory.

Usage principles:

- Pass the token only to components that need it.
- Do not return the properties object through diagnostic APIs.
- Do not use annotations or tools that auto-generate a `toString()` containing secrets.
- Do not log the token in exceptions, URLs, or validation messages.
- Check request/response logging, especially authentication headers.
- Restrict access to heap dumps, diagnostic records, and management endpoints.

A Java `record` can generate `toString()` from its components; therefore, do not choose a `record` containing a token and then log the entire object as regular configuration.

Value masking in management tools is a supporting layer. Do not assume every custom key is masked properly or that every endpoint already has access control. Test with dummy data and publish only the minimum information needed for operations.

## 8. Repositories, Pipelines, and Backups Are Also Within the Protection Scope

Secrets can be leaked before they are ever created as Kubernetes objects.

Locations to control include:

| Location | Common Leak Scenarios | Risk Mitigation |
| --- | --- | --- |
| Repository | Committing manifests with real `stringData` or real base64 `data` | Store only templates without real values, or use an organization-approved secret management mechanism |
| Pipeline | Printing commands, variables, or secret file contents | Limit data sent to logs, use the platform's secret-passing mechanism |
| Artifact | Packaging passwords inside images or configuration files | Supply data at deployment time using an appropriate mechanism |
| Management tools | Exporting entire Secrets to share for troubleshooting | Share reviewed status, key names, and error codes instead of values |
| Audit and monitoring | Collecting payloads or sensitive fields excessively | Review logging policies and read permissions for operational data |
| Backups | Containing Secret data while being broadly shared | Protect backups and corresponding protection keys, control restoration |

Removing a value from the latest version of a repository does not remove it from history or clones. If a real value has been exposed outside the authorized scope, treat it as a secret-exposure incident and revoke or replace it at the issuing system.

External secret management systems can support issuance, expiration, and access policies. However, if data is additionally synced into Kubernetes Secrets, the copy in Kubernetes still needs protection. Having a centralized management source does not remove responsibility for the copies and processes that have received the data.

## 9. Rotation Must Reach Where the Value Is Actually Used

Distinguish three events:

```text
New credentials are issued
    -> Secret is updated
    -> application actually uses the new credentials
```

A new Secret only resolves the distribution layer. The target system decides which credentials are accepted.

| Delivery Method into Application | After Secret Changes | What Needs Clarification |
| --- | --- | --- |
| Environment variables | Running container keeps the received value | Recreate the container to receive new data |
| Regular volume | Kubernetes may update files after a delay | Do Spring and the client re-read and reapply them? |
| Volume via `subPath` | Does not receive automatic updates like a regular volume mount | Is there a rollout to pick up new data? |
| Config Data via API | Startup load does not automatically guarantee subsequent loads | What watching, refresh, or rollout mechanism is configured? |

Configuration Watcher can participate in the change-reaction path, but it does not guarantee that every bean, connection pool, or client library can swap credentials in place.

If the application has no hot-update requirement, a controlled rollout is often an easy option to reason about: new instances load new configuration and recreate components that use the secret.

### A Controllable Rotation Process

When the target system allows a transition window with two credentials:

1. Issue new credentials with least privilege and an appropriate expiration.
2. Put the new value into the distribution source via a protected process.
3. Update the workload or loading mechanism so instances receive the new value.
4. Verify actual authentication behavior, not just that the Secret exists.
5. Confirm that the instances needing transition have completed it.
6. Revoke the old credentials at the target system.
7. Clean up sources and copies no longer needed according to policy.

If the system does not support two simultaneously valid values, you need a transition plan suited to that limitation. Do not assume every token type, account, or key shares the same rotation protocol.

When compromise is suspected, priorities and processing order may differ from a routine rotation. Do not revert to a compromised value just to roll back configuration.

### Deleting a Secret Is Not Revoking Credentials

Deleting a Kubernetes object does not automatically:

- Invalidate a token at the provider.
- Change a password in the database.
- Remove received values from a process's environment or memory.
- Revoke copies already written to logs or artifacts.
- Close already established sessions or connections.

You must revoke at the issuer and verify target-system behavior. Closing or replacing existing connections also depends on the product and protocol in use.

Similarly, immutable ConfigMaps or Secrets help control in-place content modification; immutability does not prevent authorized readers from obtaining the value and does not replace RBAC.

## 10. Observability and Health Checks Without Leaking Secrets

The diagnostic goal is to know whether the system has the required configuration and can use it, not to view the real values.

You can record:

- Source name and namespace if that information is allowed to be disclosed.
- Presence or absence of required keys.
- Deployment version ID or a non-secret credential generation identifier.
- Binding and initialization results with reviewed messages.
- Success or failure of authentication operations at the necessary level of detail.

Do not use passwords, tokens, partial tokens, or secret hashes as default log identifiers. Even those traces can give useful information to unauthorized parties.

Distinguish three errors:

| Error | Meaning | Remediation |
| --- | --- | --- |
| Unable to read source | Data has not reached the application via the intended path | Check references, namespace, delivery mechanism, permissions |
| Value present but binding/validation failed | Data does not satisfy structure or constraints | Check key names, types, required values without exposing the secret |
| Bound successfully but authentication failed | Format is valid but the target system rejects it | Check issuance, expiration, permission scope, rotation |

A non-empty dummy token can still pass `@NotBlank`. Property validation does not prove a token is correct, unexpired, or sufficiently privileged.

Readiness should reflect the service capability the application must guarantee. If credentials for a mandatory feature are unusable, handle readiness according to the system design. If a dependency is optional, a degraded state may be appropriate instead of blocking everything.

Do not fail liveness on every authentication or external dependency error just to trigger continuous restarts. Restarting does not fix a revoked token or wrong permissions.

## 11. Practical Scenario: Payment Token of `checkout-service`

Suppose an application has:

- A ConfigMap containing the provider address and timeout.
- A Secret containing `payment.api-token`.
- A payment client created at startup.
- A `DiscoveryClient` serving another need in the cluster.

A design must state the following boundaries clearly:

1. Does the token travel via volume or API? Do not load it twice without purpose.
2. If using a volume, which container gets the mount and which path is imported?
3. If using the API, which ServiceAccount reads it and which operations does the client perform?
4. Are discovery permissions separated from Secret read permissions?
5. Does the client hold the token at creation time or support changes afterward?
6. Who triggers rollout or refresh?
7. How is it verified that the client uses the new token without logging the value?
8. Who revokes the old token at the provider?

Suppose the Secret has changed, but the client still holds the old token in a field assigned at creation. The Pod may be Running and startup binding may have succeeded, yet new payment requests are rejected once the old token is revoked.

The fix is not printing the entire Secret to compare. You must trace the loading path, client lifecycle, and instance transition process, then apply the supported recreation or reconfiguration mechanism.

## 12. Hands-on Exercise for Identifying Boundaries

Use only dummy data in a learning namespace.

| Experiment | What to Prove |
| --- | --- |
| Create a Secret with `stringData` using a dummy token | String input format is not a mechanism for keeping manifests secret |
| Inspect the `data` representation on dummy data | Base64 is a reversible representation |
| Use a Role reading only a single name with a client needing only `get` | Permissions can be scoped to specific needs |
| Mount a Secret for an application that does not call the API | Reading files does not require the process to have API read permission on Secrets |
| Omit a required token key or leave it blank | Mounting or validation detects it according to the corresponding configuration |
| Use a non-empty dummy token | Validation can pass without proving authentication succeeds |
| Change the Secret while the client already exists | Distributing new data differs from applying it to the client |
| Check logs and error messages using dummy data | Determine whether sensitive values are output unintentionally |

Do not use file access as proof that the permission model is complete. You also need to check who can modify workloads, who can exec into containers, pipeline permissions, and diagnostic data.

## 13. Questions to Finalize Before Deployment

- Which values are truly secrets and who is responsible for issuing them?
- Exactly which keys does each workload need?
- Are secrets delivered via API, volume, or container environment?
- Which identities can read directly or create indirect read paths?
- Have environment encryption configuration, backups, and protection keys been defined?
- Can the application leak values via logs, serialization, endpoints, or dumps?
- When a Secret changes, which clients need to be recreated or reconfigured?
- When an old value is leaked, who has authority to revoke it at the target system?
- Do observability and readiness provide sufficient evidence without exposing secrets?

Secret provides a dedicated place for distributing and applying policies to sensitive data. Protection effectiveness depends on the entire data path, from issuance to revocation, along with the identities and processes allowed to use it. In Spring Cloud Kubernetes, open only the permissions and enable only the features corresponding to the chosen path.
