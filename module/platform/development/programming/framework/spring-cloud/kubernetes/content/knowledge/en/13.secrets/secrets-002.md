# Distinguishing Base64 Encoding from Cryptographic Encryption

## Scope and Objectives

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, the first thing to understand is: **a Base64-encoded value is not protected by cryptographic encryption**. Anyone holding a Base64 string can recover the original data without needing a secret key.

This lesson distinguishes encoding from encryption, explains the meaning of `data` and `stringData`, and connects these concepts to how a Spring application receives Secrets. The running scenario is a `partner-demo` application that needs an API key obtained from the `partner-credentials` Secret in the `learning` namespace.

All credentials appearing in the examples are dummy data for learning purposes. The exercise does not require reading or displaying real Secret values, nor does it require adding `DiscoveryClient`, Spring Cloud LoadBalancer, or Configuration Watcher to demonstrate Base64 representation.

## 1. Two Different Meanings Often Conflated

In common usage (such as in Vietnamese, where both are called “mã hóa”), a single term is often used for both concepts, easily causing readers to misunderstand the level of protection:

| Concept | Purpose | Requires a secret key to reverse? | Example |
| --- | --- | --- | --- |
| Encoding, here Base64 | Represent a byte sequence using characters convenient for storage or transport | No | Representing byte fields in JSON/YAML |
| Encryption (cryptographic) | Transform plaintext into ciphertext to protect confidentiality according to cryptographic design | Requires appropriate decryption key material | Encrypting data at rest or encrypting within a TLS channel |

Base64 changes how data is written; it does not decide who is allowed to understand the content. RFC 4648 defines it as a character-alphabet data representation; this mechanism has no secret key. [Base64 specification in RFC 4648](https://www.rfc-editor.org/rfc/rfc4648.html).

In contrast, encryption uses a cryptographic algorithm and key to transform plaintext into ciphertext. Protection effectiveness also depends on algorithm choice, mode of use, key management, and access control. Simply calling a function named “encrypt” does not automatically give you a secure Secret management system. [NIST definition of encryption](https://csrc.nist.gov/glossary/term/encryption).

The two flows can be visualized as follows:

```text
Encoding:
original bytes -> Base64Encode -> base64 string -> Base64Decode -> original bytes

Encryption followed by ciphertext representation:
plaintext -> Encrypt with key -> ciphertext bytes
          -> Base64Encode -> ciphertext string storable in text
```

In the second flow, after `Base64Decode`, the result is still ciphertext. An appropriate cryptographic decryption mechanism is required to obtain the plaintext. Looking at the shape of a Base64 string cannot tell you whether it contains encoded plaintext or encoded ciphertext.

### What Base64 Does Not Provide

Base64 does not provide confidentiality, does not prove the sender's identity, and does not guarantee that data has not been modified. Anyone able to modify the string can replace it with the Base64 representation of different data. Validating that a string is syntactically valid only confirms that the format can be decoded.

Cryptographic encryption also does not automatically solve all authentication and integrity concerns in every mode of use. You need mechanisms designed for the target security properties; do not substitute an authorization layer or origin check by simply making a string harder to read.

## 2. Direct Observation with Dummy Data

The dummy string `demo-password` has the Base64 representation:

```text
demo-password
      |
      v
ZGVtby1wYXNzd29yZA==
```

In PowerShell, you can demonstrate the conversion directly in memory:

```powershell
$demoPlaintext = 'demo-password'
$demoBytes = [System.Text.Encoding]::UTF8.GetBytes($demoPlaintext)
$demoBase64 = [Convert]::ToBase64String($demoBytes)

$demoDecodedBytes = [Convert]::FromBase64String($demoBase64)
$demoDecodedText = [System.Text.Encoding]::UTF8.GetString($demoDecodedBytes)

[pscustomobject]@{
    Base64 = $demoBase64
    Decoded = $demoDecodedText
    RoundTripMatches = ($demoDecodedText -ceq $demoPlaintext)
}
```

The corresponding output:

```text
Base64           : ZGVtby1wYXNzd29yZA==
Decoded          : demo-password
RoundTripMatches : True
```

There is no decryption key input step. The only requirement for recovery is having the Base64 string and a format-compliant decoder.

The snippet uses UTF-8 to turn text into bytes before encoding, then uses the same encoding to reconstruct the text. For binary data, the decoded result is bytes; those bytes do not have to be a valid UTF-8 string.

When generating data from command-line tools, be careful that a trailing newline may become part of the input bytes. The Base64 of `demo-password` and the Base64 of `demo-password` with an added newline are two different strings. If a credential fails because of a newline, that is an input data error, not an extra security layer.

Nor do you increase a credential's strength by encoding it twice. Anyone with the data can still decode it twice; all that changes is the number of conversion steps and the chance the application uses the wrong value.

## 3. Meaning of `data` and `stringData` in a Kubernetes Secret

### Using `data`: Preparing Base64 Representation

Manifest using the exact dummy string from section 2:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: partner-credentials
  namespace: learning
type: Opaque
data:
  partner.api-key: ZGVtby1wYXNzd29yZA==
```

`data` in the JSON/YAML Secret representation holds Base64 strings for byte values. The `Opaque` type indicates this is a Secret with user-defined data; that type name does not mean the data has passed through an encryption algorithm.

The key name `partner.api-key` is a data entry name, not a cryptographic key for decrypting the value on the right.

### Using `stringData`: Providing String Input Directly

Alternative manifest for the same data:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: partner-credentials
  namespace: learning
type: Opaque
stringData:
  partner.api-key: "demo-password"
```

`stringData` is convenient when creating or updating a Secret using plain text. Kubernetes merges these values into `data`; if the same key name appears in both fields, the value from `stringData` takes precedence. Switching from `stringData` to `data` adds no cryptographic protection. [Kubernetes Secret data rules](https://kubernetes.io/docs/concepts/configuration/secret/#constraints-on-secret-names-and-data).

The two manifests above are two ways of providing the same credential bytes, not two layers to apply in sequence. Do not pre-encode and then pass the encoded string into `stringData` if the application expects the original credential.

When read back via the API, data typically appears in the `data` field with Base64 representation. That does not prove ciphertext is stored at the storage layer. Conversely, the API returning Base64 also does not prove encryption at rest is disabled: the API is a logical interface, not a verbatim copy of bytes stored in etcd.

### How Is a Secret Useful if Base64 Is Not Secure?

Secret is a dedicated resource type for sensitive data, with specific ways to reference it in workloads, permission scoping, and the ability to integrate with cluster protection policies. Secret's value lies in how the system manages and delivers data, not in forcing readers to perform one extra decode operation.

Putting sensitive information into a Secret rather than a ConfigMap is a semantic and governance choice. It still must be paired with access control, storage protection, transport protection, and proper in-application usage.

## 4. Where Does Base64 Sit in the Secret Lifecycle?

```mermaid
flowchart TD
    A[Credential source and deployment tooling] -->|Protected transport channel| B[Kubernetes API server]
    B --> C[Storage with cluster encryption at rest policy]
    B -->|Authenticated and authorized request| D[Kubernetes client or kubelet]
    D --> E[Value the application is permitted to use]
    E --> F[Beans and business clients in Spring]
```

The Base64 representation of `data` does not replace the protection layers in the diagram. Each location where data appears must be examined:

| Location | Does Base64 protect it on its own? | Protection Layer to Consider |
| --- | --- | --- |
| Manifests, Git repos, CI/CD artifacts | No | Access permissions and Secret management approach in the deployment pipeline |
| Transport path to the API server | No | TLS, certificate validation, and endpoint identity |
| Control plane storage data | No | Encryption at rest, key management, and storage access permissions |
| API requests reading Secrets | No | Authentication and RBAC |
| Files or environment variables in containers | No | Data delivery scope and process/container access permissions |
| Application logs, responses, traces, or dumps | No | Limiting output data and access permissions to observability systems |

TLS protects data on the corresponding transport channel; an authorized endpoint component still receives usable data. Encryption at rest protects at the configured storage layer; it does not revoke the logical read permission of a subject authorized by the API.

### Encryption at Rest Must Be Verified Separately

Kubernetes documents that Secrets are unencrypted by default in the underlying etcd storage unless corresponding protection is configured. Do not use this to assume every specific cluster has the same configuration: managed environments may have their own mechanisms enabled. [Default Secret storage characteristics](https://kubernetes.io/docs/concepts/configuration/secret/).

To confirm that a cluster protects Secrets at rest, an administrator must check the encryption configuration applied to the resource, the provider used for writes, key policies, and the migration status of existing data. The `identity` provider offers no encryption; merely seeing an encryption flag configured does not prove all old records have been converted. [Encryption at rest in Kubernetes](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).

With KMS or envelope encryption mechanisms, you still need to determine who is permitted to use the key, recovery capabilities, and key rotation procedures. Do not place the decryption key next to the ciphertext and assume using a strong algorithm has solved key management.

This lesson does not require changing control plane configuration or directly reading etcd data. The goal is to know what kind of evidence relates to encryption, rather than looking at a Base64 string and jumping to conclusions.

## 5. Authorization Determines Who Can Obtain Usable Data

A user or ServiceAccount permitted to read a Secret via the API can retrieve the data and recover the original bytes. Encrypted storage does not block this authorized request; the API server handles storage decryption before serving the read interface.

The `list` permission on Secrets also does not merely return a list of names. It can return the contents of Secrets within the permitted scope, so its impact must be assessed similarly to reading the data. The ability to create or modify workloads to attach a Secret also creates an indirect access path. [Authorization and scoping Secret usage](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Some typical scenarios:

| Scenario | Appropriate Conclusion |
| --- | --- |
| A Secret YAML containing `data` is shared externally | Recipients can decode it; handle as exposed sensitive data |
| A subject has API permission to read Secrets | Encryption at rest does not replace restricting this permission |
| Storage is encrypted but the decryption key is also obtained | Protection must be reassessed based on the scope of compromised keys and data |
| A container is compromised and its own credentials are read | Base64 or storage encryption does not protect against data being taken at time of use |
| Logs merely replace a credential with its Base64 string | Logs still contain easily recoverable data |

Protection layers are not mutually exclusive. Storage encryption helps with storage-related access paths; RBAC helps with API requests; application controls limit what data can be written out after being delivered to the application.

## 6. What Value Does Spring Receive from a Secret?

A Spring application typically needs the credential in usable form to send to a partner system. You must know which layer has already converted the `data` representation into bytes or strings, avoiding decoding it a second time.

| Delivery Path | What the Application Typically Receives | Should you Base64-decode the Secret again? |
| --- | --- | --- |
| Secret mounted as files | Byte contents of the data entry | No, unless the original credential itself was designed as Base64 |
| `secretKeyRef` providing environment variables | Value Kubernetes supplies to the variable | Not just because the source is a Secret |
| Spring Cloud Kubernetes Secrets PropertySource | Properties already processed by the Secret data layer | Not just because the JSON/YAML API represents `data` as Base64 |
| Manually calling HTTP to fetch raw Secret JSON | Encoded strings inside the `data` field | Representation decoding must happen at this exact boundary |

The word “typically” here distinguishes the original credential from formats dictated by the partner system. If a partner requires a token with a specific structure, the application must still follow that structure; do not strip a layer simply because a string looks like Base64.

### Example Choosing Volume and `configtree`

Suppose the Spring Boot application already has configuration reading enabled and the Secret from section 3 exists. Relevant section in the Pod template:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: YOUR_REGISTRY/partner-demo:demo
      env:
        - name: SPRING_CONFIG_IMPORT
          value: "configtree:/etc/partner-secrets/"
      volumeMounts:
        - name: partner-secrets
          mountPath: /etc/partner-secrets
          readOnly: true
  volumes:
    - name: partner-secrets
      secret:
        secretName: partner-credentials
        optional: false
        items:
          - key: partner.api-key
            path: partner.api-key
```

The snippet above is a Pod spec fragment to embed into a Deployment in the same `learning` namespace, not a complete manifest. The image must be replaced with the actual application image. The content of `/etc/partner-secrets/partner.api-key` in this lesson is the dummy string `demo-password`, not `ZGVtby1wYXNzd29yZA==`.

`configtree:` maps the file name to the property name and the file contents to the property value. Java reads the `partner.api-key` property; no Kubernetes config starter is needed just to read this file tree. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtrees).

Volume provisioning is performed by Kubernetes infrastructure, which is different from Secret read requests sent by Java using a Kubernetes client. Java does not need API read permission on Secrets just to read mounted files. In this file-reading-only example, the ServiceAccount token is not automatically mounted; if the workload also needs to call another API, evaluate identity and permissions according to that need.

### A Component Holding Credentials Without Logging Them

Minimal example in an application with component scanning:

```java
package com.example.partner;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class PartnerCredentials {

    private final String apiKey;

    public PartnerCredentials(Environment environment) {
        String configuredKey = environment.getRequiredProperty("partner.api-key");
        if (configuredKey.isBlank()) {
            throw new IllegalStateException("partner.api-key must not be blank");
        }
        this.apiKey = configuredKey;
    }

    public String apiKey() {
        return apiKey;
    }

    @Override
    public String toString() {
        return "PartnerCredentials{apiKey=[REDACTED]}";
    }
}
```

The business client calls `apiKey()` to perform authorized work. Do not return this object from endpoints, do not log the accessor value, and do not turn `toString()` into a way to display credentials.

Overriding `toString()` only reduces one data leak path; it does not encrypt the field in memory, does not prevent debuggers from reading the field, and does not control every serializer. If using a `record` or code-generating tools, inspect which methods could expose sensitive data.

### When Choosing Spring Cloud Kubernetes Secrets PropertySource

If the application genuinely needs to read Secrets via the API, it must have the right starter and version configuration, explicitly enable API reading, and then be granted appropriate permissions. The 3.3 branch documentation describes `spring.cloud.kubernetes.secrets.enable-api` as disabled by default and provides options to sanitize Secret data for certain Actuator endpoints. These are access/display controls, not an encryption algorithm for credentials. [Spring Cloud Kubernetes Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

The `env` and `configprops` endpoints have Actuator's own sanitization mechanisms. Exposure and access must be configured appropriately; having one endpoint mask data does not guarantee custom logs or custom endpoints are also masked. [Spring Boot Endpoints and Sanitization](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

## 7. Verifying Without Exposing Real Credentials

For the Base64 demonstration in section 2, using dummy data and observing both directions is enough to show that encoding requires no key.

For real Secrets in an authorized administrative environment, verification checks should tie to the behavior to be confirmed:

| What to Confirm | Appropriate Evidence | What It Does Not Prove |
| --- | --- | --- |
| Resource exists and has the right type | Name, namespace, type | That the credential is valid or encrypted at rest |
| Application has the required property | Presence check and validation without values | That the credential is accepted by the partner |
| Credential is still usable | An authorized authentication operation with the partner | That all log and dump paths are safe |
| API permissions are restricted | Policies and permission checks for exact identity/scope | That storage has encryption |
| Storage data is protected | Provider configuration, key management, and data migration evidence | That the API cannot return data to an authorized subject |

Example command displaying only the name and type of the sample Secret:

```powershell
kubectl get secret partner-credentials -n learning -o custom-columns=NAME:.metadata.name,TYPE:.type
```

There is no need to run `kubectl get secret -o yaml` and paste the value into an online decoding tool just to verify a Secret exists. For real data, even the Base64 input string pasted into a tool is data that needs protection.

Avoid writing credentials, Base64 strings, or hashes not designed for verification into logs. An ad-hoc fingerprint of a credential can create an additional path for comparison or guessing values; diagnostic indicators should reflect usage status rather than publishing a transformation of the secret.

Pod health/readiness helps orchestrate operations according to configured health groups. By default, it does not prove encryption at rest is enabled, that a Secret has not been leaked, or that credentials are still valid with the partner system.

## 8. Misconceptions to Fix Right from Design

| Statement | Correct Understanding |
| --- | --- |
| “I can’t read the password, so it’s securely encrypted” | String appearance does not prove confidentiality; Base64 is reversible without a key. |
| “Secret type Opaque automatically selects an encryption algorithm” | Opaque is a user-defined data type, not an algorithm name. |
| “Changing `stringData` to `data` is safe enough to commit” | Both still represent the same information; you need a Secret management approach for the deployment pipeline. |
| “With encryption at rest enabled, granting `list` on Secrets is fine” | The API serves logical data to authorized subjects; `list` permission still exposes contents. |
| “Since TLS is used, the copy stored in Git is also protected” | TLS protects the corresponding transport channel, not a copy residing outside that channel. |
| “The application needs to decode again because the data came from a Secret” | Identify the boundary where representation was converted; volumes and PropertySource usually already deliver usable values. |
| “Hashing a credential is a way to encrypt it for reading back later” | A hash is not decryptable encryption; it does not replace a credential needed for external authentication. |
| “Deleting the line in the latest commit revokes the secret” | Copies or history may still exist; you must handle the credential as compromised. |

Hashing is useful in appropriate one-way verification designs, but an application that must send an API key to a partner typically needs that API key itself. Turning the credential into a hash unsupported by the partner alters the authentication protocol rather than protecting the existing workflow.

## 9. Updating Secrets and Rotating Credentials

Changing the Base64 string of the same original bytes does not create a new credential. Similarly, rotating the storage encryption key does not automatically change the API key at the partner system. Distinguish:

- Encryption key rotation: replacing the key material protecting encrypted data according to the storage mechanism.
- Credential rotation: issuing a new credential at the authentication system, switching the application to use it, and revoking the old credential according to procedure.

After updating a Secret, volume files may update after a delay, but a Java component holding `apiKey` from startup still keeps the old value. Environment variables of a running container also do not update automatically when the Secret changes. Choose a restart or a verified dynamic update mechanism; do not treat updating the Kubernetes object as having completed credential rollover across all running clients. [How Secrets are delivered and updated in a Pod](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

If a credential has been shared in Base64 form, the incident response scope must match sharing plaintext. Converting a string to another representation does not revoke usage rights of the old credential. Remediation must cover where copies went, re-issuance/revocation, and the possibility that processes are still using the old value.

When working with Secrets, what must be established is which bytes are being represented, which layer performs encryption, where keys are managed, and which identities are authorized to receive usable data. Base64 answers the question of representation; the remaining protection layers determine how sensitive data is protected in a Spring deployment on Kubernetes.
