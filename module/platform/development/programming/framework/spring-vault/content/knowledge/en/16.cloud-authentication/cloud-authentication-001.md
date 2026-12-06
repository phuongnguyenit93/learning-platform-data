# AWS IAM and Signed Requests to Prove Identity

> **Chapter:** Cloud Authentication  
> **In the Spring Vault module:** Learn how a Java application uses an AWS workload identity to log in to HashiCorp Vault with an AWS Signature Version 4 (SigV4) signed request, receive a policy-scoped Vault token, and then use `VaultTemplate`/`VaultOperations` to access secrets. This lesson focuses on **AWS IAM authentication**, not on how Vault issues AWS access keys using the AWS secrets engine.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the mechanism of proving identity using a **signed** AWS STS `GetCallerIdentity` request, instead of sending an AWS secret access key directly to Vault.
2. Trace the flow: AWS credential provider → Spring Vault `AwsIamAuthentication` → Vault auth endpoint → AWS STS → Vault token → Vault policy → KV/Transit/PKI.
3. Distinguish between an **AWS IAM role**, a **Vault AWS auth role**, a **Vault ACL policy**, **AWS session credentials**, and a **Vault login token**.
4. Set up a safe test configuration including an AWS workload role, Vault auth mount/role configuration, `X-Vault-AWS-IAM-Server-ID`, and the corresponding Java/Spring Cloud Vault configuration.
5. Read a KV v2 secret after logging in with IAM, and understand the required API paths and capabilities.
6. Diagnose errors related to AWS credentials, incorrect Region/STS endpoint, SigV4 signatures, ARN binding, token TTL, policy 403s, and TLS.
7. Design integration tests and monitoring to reduce replay risks, credential exposure, and overly broad permissions.

## 1. Why Do Spring Applications on AWS Need IAM Auth with Vault?

An `orders-service` running on Amazon ECS, EC2, Lambda, or EKS needs to retrieve a payment API key from HashiCorp Vault. There are two approaches:

- **Weak approach:** copying a Vault root token or a shared token into the image/`application.yml` and letting every instance use it.
- **Better approach:** the application uses the **AWS identity provisioned by the platform** for the workload (such as an ECS task role or an EC2 instance profile role) to prove who it is. Vault verifies this identity and issues a **short-lived Vault token with least-privilege policies**.

AWS IAM auth reduces the need to distribute **an initial static Vault secret** to each instance. It **does not eliminate all secrets**: AWS credentials still exist at runtime or through temporary issuance mechanisms, the Vault token is still a bearer token that must be protected, and the API keys the application reads can still be exposed if logged.

Example desired contract:

| Entity | Hypothetical Example | Role |
|---|---|---|
| AWS account | `123456789012` | Account owning the workload's IAM role |
| AWS IAM role | `arn:aws:iam::123456789012:role/OrdersRuntimeRole` | Identity that `orders-service` uses to sign requests |
| Vault auth mount | `auth/aws` | Where Vault accepts IAM logins |
| Vault AWS auth role | `orders-iam` | Binds the AWS principals allowed to log in |
| Vault ACL policy | `orders-payment-read` | Allows reading only the designated KV key |
| KV v2 mount | `secret/` | Where static secrets are stored |
| Logical KV key | `prod/orders/payment` | Business data path |

**Distinguish the two uses of the word "role":** `OrdersRuntimeRole` is created in **AWS IAM**; `orders-iam` is created in **Vault auth/aws** to map an AWS principal to a set of Vault policies. They do not automatically create each other and do not have to share the same name.

## 2. Three Layers of Identity and Access Control

| Layer | Which credential is used? | Who verifies it? | Where do permissions live? |
|---|---|---|---|
| **AWS identity** | AWS access key ID + secret access key, typically with a temporary session token; the SDK can obtain them from the AWS runtime | AWS STS verifies the signature and returns the caller identity | AWS IAM trust relationships/policies determine which role can be assumed and other AWS permissions |
| **Vault login** | A SigV4-signed `GetCallerIdentity` request, packaged and sent to `auth/aws/login` | Vault uses STS to verify it, then checks against the Vault auth role | `bound_iam_principal_arn` and the role's constraints |
| **Vault secrets access** | The Vault token received after a successful login | The Vault server checks every API request | ACL policies on paths/capabilities, e.g., `read` on `secret/data/...` |

Do not confuse them:

1. **AWS session token** (within temporary AWS credentials) is part of the AWS credential material used to prove signing authority for a request; it is not a Vault token.
2. **Vault token** is issued by Vault after login and sent in `X-Vault-Token` on subsequent API requests; it is not used to call AWS STS like AWS credentials.
3. **Vault policy** does not grant AWS permissions such as `s3:GetObject` or `dynamodb:Query`. Conversely, an IAM role with S3 access is not automatically allowed to read every KV path in Vault.
4. **Spring Security user JWT** (if the service exposes a REST API) is an end-user authentication credential, and is not automatically used as a Vault token or AWS IAM credentials.

### Example of Separation of Responsibilities

A user calls the payment REST endpoint with a JWT → Spring Security checks user permissions → the business service uses `VaultOperations` with the Vault token of **orders-service** → the Vault policy only allows reading the API key → orders-service calls the payment partner. Vault sees the logged-in workload identity; it does not evaluate whether the user owns the order.

## 3. SigV4: Why Does Signing an STS Request Prove Identity?

### 3.1. Concept of a Signed Request

AWS Signature Version 4 generates a signature over multiple components of an HTTP request, including the HTTP method, canonical URI/query, signed headers, payload hash, timestamp, service, and Region. Generating the signature requires access to the **secret access key** corresponding to the AWS credential.

In Vault AWS IAM authentication, the client **prepares but does not send the STS request directly**:

1. Constructs an HTTP request to AWS STS for the `GetCallerIdentity` action.
2. Signs that request using AWS SigV4, typically with temporary credentials issued to the AWS workload role.
3. Packages the signed request's **method, URL, body, and headers** into the login body sent to Vault.
4. Vault validates the request structure/constraints and then **forwards the signed STS request to AWS**.
5. STS verifies the signature and returns the AWS caller identity (Account/Arn/UserId); Vault matches it against the configured role.
6. If matched, Vault issues a token with attached policies/TTL; the client uses that token to call the Vault API.

**The AWS secret access key is not sent directly to Vault during IAM login.** However, the signed request is **proof that can be abused if stolen within its validity window**, so TLS, request contents, logs, and replay protection must still be guarded.

### 3.2. Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Spring Boot workload
    participant A as AWS credential provider
    participant S as Spring Vault AwsIamAuthentication
    participant V as Vault auth/aws
    participant T as AWS STS
    participant K as Vault KV v2 + ACL

    W->>S: Request Vault authentication
    S->>A: Obtain current AWS credentials
    A-->>S: Access key ID + secret key + session token (if any)
    S->>S: Build POST GetCallerIdentity<br/>sign AWS SigV4 + Server-ID
    S->>V: POST /v1/auth/aws/login<br/>role + signed STS request
    V->>T: Forward signed STS request to AWS
    T-->>V: Caller identity: Account, Arn, UserId
    V->>V: Verify IAM principal binding<br/>and Vault role configuration
    alt Valid principal
        V-->>S: Vault token + policies + TTL
        S-->>W: Vault login token
        W->>K: GET /v1/secret/data/prod/orders/payment<br/>X-Vault-Token
        K-->>W: Secret or 403/404 per policy
    else Invalid principal or signature error
        V-->>S: Login rejected
    end
~~~

**A common networking misconception:** the Java client needs connectivity to Vault and to the workload's AWS credential source; in this IAM flow, **the Vault server needs network reachability to AWS STS** because Vault is the party sending the signed request for verification. The client does not need to call STS directly for `GetCallerIdentity` in this authentication flow. If STS is blocked on Vault's network, login will still fail even if the pod can reach Vault.

### 3.3. What Parts Does SigV4 Protect?

| STS Request Component | Purpose |
|---|---|
| HTTP method | Binds the signature to the operation; this IAM flow uses POST |
| STS URL/Host | Binds the signature to the chosen AWS STS endpoint |
| Body action/version | Specifies `Action=GetCallerIdentity&Version=2011-06-15` |
| SigV4 `Authorization` | Contains the credential scope, list of signed headers, and signature; **not** the AWS secret key |
| `X-Amz-Date` | Attaches a timestamp to the signed request |
| `X-Amz-Security-Token` | Present when using AWS temporary session credentials |
| `X-Vault-AWS-IAM-Server-ID` | An additional **signed** header that helps bind the signed request to the intended Vault server |

On the AWS STS side, `GetCallerIdentity` returns information about the caller confirmed by the signature. Vault uses that identity to verify **who signed the request**, rather than merely trusting an ARN string self-declared by the client.

## 4. IAM Login Payload: Four Signed Fields, Not an AWS Password

Vault receives logins at the default endpoint:

~~~text
POST https://vault.internal.example:8200/v1/auth/aws/login
Content-Type: application/json
~~~

Conceptual body:

~~~json
{
  "role": "orders-iam",
  "iam_http_request_method": "POST",
  "iam_request_url": "<BASE64_SIGNED_STS_URL>",
  "iam_request_body": "<BASE64_GET_CALLER_IDENTITY_BODY>",
  "iam_request_headers": "<BASE64_JSON_SIGNED_HEADERS>"
}
~~~

The bracketed strings are **placeholders**, not a payload you can send to log in. The Spring Vault/AWS SDK libraries generate and sign the real data at runtime. When calling the API directly, you must ensure each field reflects **the exact signed request**, because modifying headers or the body after signing invalidates the signature.

| Login Field | Meaning |
|---|---|
| `role` | Name of the Vault auth role used to match the IAM principal and issue policies |
| `iam_http_request_method` | Method of the signed STS request, typically `POST` |
| `iam_request_url` | URL of the STS request, Base64-encoded for packaging |
| `iam_request_body` | Body containing the `GetCallerIdentity` action, Base64-encoded |
| `iam_request_headers` | Headers of the signed request (in the format accepted by the Vault API), including the SigV4 header |

**Base64 is a byte encoding, not security encryption.** If the entire login payload is logged, an attacker can extract a still-valid signed proof; prevent the payload from appearing in application logs, HTTP traces, exception details, or monitoring systems with broad access.

Note: these fields describe **the signed request sent to STS**, not a request to read `secret/data/...`. After logging in, the client sends the **Vault token** in normal Vault API requests; you do not need to sign every KV read with AWS SigV4.

## 5. Preventing Replay with `X-Vault-AWS-IAM-Server-ID`

### 5.1. What Is Replay?

Suppose an attacker copies a signed `GetCallerIdentity` request sent by a legitimate workload to log in. AWS SigV4 validates the timestamp so the request cannot be used indefinitely, but within its **validity window**, a copy could still be re-sent.

If two Vault deployments accept the same AWS principal and do not distinguish which Vault server a signed request is intended for, an attacker could try to **replay a login request captured from a dev environment against prod Vault**. This is one of the threats Vault helps mitigate.

### 5.2. Binding the Signed Request to an Intended Vault Server

The Vault Ops team configures:

~~~bash
# For authorized administrators and environments only.
# The value must match exactly on the client side.
vault write auth/aws/config/client \
  iam_server_id_header_value="vault.internal.example"
~~~

Spring Vault configures `serverId("vault.internal.example")`. The client adds `X-Vault-AWS-IAM-Server-ID` to the signed STS request; the header must be included in **SignedHeaders** verified by AWS. At login, Vault requires the header value to match the configuration above.

Key points to remember:

- This header is **not** a password and **does not replace** TLS or Vault ACL policies.
- It must be included in the **signed** portion, not simply appended as an arbitrary header after signing.
- The server name commonly uses Vault's published DNS name, though the actual requirement is that **the configured value on Vault and on the client must match**.
- Dev/test/prod should use distinct values to limit replay across environments.
- The SigV4 time window, endpoint TLS protection, not logging signed payloads, and least-privilege IAM/Vault roles are complementary layers of defense; no single control is absolute.

~~~mermaid
flowchart TB
    R["Signed STS request<br/>from dev workload"] --> DEV["Dev Vault<br/>Server-ID = vault-dev.example"]
    R -. "Replay to prod" .-> PROD["Prod Vault<br/>Server-ID = vault-prod.example"]
    DEV --> OK["Value matches<br/>and signature is valid"]
    PROD --> NO["Server-ID mismatch<br/>login rejected"]
~~~

Do not use the same server ID across all Vault deployments just to simplify configuration.

## 6. Prerequisites on the AWS Side

### 6.1. Assign an Identity to the Workload, Do Not Hard-Code AWS Keys

The AWS SDK can obtain credentials via an `AwsCredentialsProvider`, usually the SDK's default provider chain. Depending on the platform:

| Runtime Environment | Typical Identity Source | Security Notes |
|---|---|---|
| EC2 | Instance profile attached to an IAM role | Restrict access to instance metadata; operate IMDSv2 per policy |
| ECS/Fargate | ECS task role, container credential endpoint | Distinguish the app's **task role** from the infrastructure's **task execution role** |
| Lambda | Execution role providing temporary credentials | Do not embed static access keys in the deployment package |
| EKS | IRSA (web identity) or EKS Pod Identity depending on cluster | The service account/pod must be bound to the right AWS role; the SDK obtains temporary credentials accordingly |
| Laptop/test | AWS profile/SSO or test assumed role | Use a test account/role; verify the active role and avoid using admin credentials |

With EKS, do not equate **Vault's AWS IAM auth** with **Vault Kubernetes auth**. An EKS pod can log in to Vault using a signed AWS STS request if it has a suitable AWS role; or it can use a Kubernetes ServiceAccount JWT via Vault's `kubernetes` auth method. These are two different authentication paths.

In production, prefer **temporary AWS credentials** issued by the AWS workload identity. `DefaultCredentialsProvider` is convenient, but it can also pick up environment variables, shared profiles, or other sources according to SDK precedence: if an image/pod accidentally contains stronger credentials in a higher-precedence source, the application may sign with an **unintended principal**. Always verify the workload's actual ARN in a test environment rather than inferring it from the role name in code.

### 6.2. Do Not Confuse IAM Permissions with Vault ACLs

AWS IAM policies/trust policies govern which roles can be assumed and which AWS APIs a role can call. Vault role bindings govern **which AWS principals can log in**. Vault ACL policies govern **which Vault paths a token can operate on after login**.

In particular, using `sts:GetCallerIdentity` to verify the caller does not mean the workload needs IAM administrative permissions or permission to read all AWS resources. The organization must control the role's trust relationship, because if an attacker gains the ability to assume the role, they can generate signed requests to log in to Vault within that role binding's scope.

### 6.3. Checking the Principal ARN

When an AWS role is assumed, STS can return an ARN of the form:

~~~text
arn:aws:sts::123456789012:assumed-role/OrdersRuntimeRole/<session-name>
~~~

In Vault configuration, you typically bind using the **canonical IAM role ARN**:

~~~text
arn:aws:iam::123456789012:role/OrdersRuntimeRole
~~~

Vault AWS auth understands role/assumed-role identities through its own resolution mechanism. Do not arbitrarily hard-code a session ARN whose session name changes on every deployment. For roles with custom IAM paths, wildcards, or cross-account setups, verify the exact ARN/unique ID semantics of the deployed Vault version.

## 7. Vault-Side Setup: Auth Mount, Role, Policy, Server-ID

This section shows **sample commands for administrators on an authorized/test Vault**, not something a business application should do at startup. Assume:

- The AWS IAM principal of `orders-service` is `arn:aws:iam::123456789012:role/OrdersRuntimeRole`.
- Vault's public DNS name is `vault.internal.example`.
- The auth mount is `aws`, and the KV v2 mount is `secret`.
- The data to read is KV key `prod/orders/payment`, containing only the `api-key` field.

### 7.1. Enable the Auth Method and Configure Server ID

~~~bash
# Run once by a Vault operator if auth/aws does not yet exist.
vault auth enable -path=aws aws

# Enable binding signed requests to the intended Vault server.
vault write auth/aws/config/client \
  iam_server_id_header_value="vault.internal.example"
~~~

If the auth method is mounted at a different path, such as `aws-prod`, the login endpoint is `auth/aws-prod/login` and Spring Vault must specify `.path("aws-prod")`. Never confuse the **auth mount** path with the **KV secrets engine** path.

### 7.2. Minimal Policy to Read KV v2

Example content of policy file `orders-payment-read.hcl` managed by operations:

~~~hcl
# secret/ is the KV v2 mount; data/ is part of the Vault ACL API path.
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

Apply the policy using the Vault admin tool:

~~~bash
vault policy write orders-payment-read orders-payment-read.hcl
~~~

This example reads only **one key**; it does not grant `list` across all of Vault, does not allow writing/deleting secrets, and does not grant `transit/decrypt` or `sys/*`.

### 7.3. Bind the AWS IAM Principal to a Vault Role

~~~bash
vault write auth/aws/role/orders-iam \
  auth_type=iam \
  bound_iam_principal_arn="arn:aws:iam::123456789012:role/OrdersRuntimeRole" \
  token_policies="orders-payment-read" \
  token_ttl="20m" \
  token_max_ttl="1h"
~~~

Meaning:

| Vault Role Option | Purpose |
|---|---|
| `auth_type=iam` | Accepts IAM signed STS requests, **not** auth type `ec2` |
| `bound_iam_principal_arn` | List of AWS IAM principals allowed to log in with this role |
| `token_policies` | Policies attached to the Vault token after login |
| `token_ttl` | Incremental TTL applied on token issuance/renewal within configured bounds |
| `token_max_ttl` | Maximum lifetime ceiling for the token per configuration |

To avoid granting overly broad permissions, bind **specific ARNs** and avoid wildcards like `arn:aws:iam::123456789012:*` unless there is an evaluated security requirement. Use separate roles for prod/test environments and for workloads with distinct authorization needs.

**Important note on AWS unique IDs:** In Vault versions that support it, `resolve_aws_unique_ids` for IAM roles is typically enabled by default; Vault may need permission/ability to call `iam:GetRole` or `iam:GetUser` **when configuring or updating the role** to map the ARN to a unique ID. This prevents a deleted and recreated role with the same name from automatically inheriting access. If role creation fails because the ID cannot be resolved, fix the permissions/trust or AWS configuration appropriately; **do not arbitrarily disable unique ID verification** to bypass the error.

**Vault network reachability:** Vault must send the signed `GetCallerIdentity` request to the appropriate AWS STS endpoint and receive the response. If Vault runs on a private network, ensure egress/proxy/VPC endpoints or equivalent tested configurations are in place. If additional IAM role metadata checks are enabled, the AWS permissions required on Vault's side depend on the auth method configuration.

## 8. Spring Vault Java: Configuring `AwsIamAuthentication`

### 8.1. Required Components

In a Spring Boot application:

- Spring Vault client, such as the `org.springframework.vault:spring-vault-core` dependency at a compatible version.
- AWS SDK for Java to provide credentials and SigV4 signing. With **Spring Vault 4.1.x**, the Javadoc API of `AwsIamAuthenticationOptions` uses AWS SDK **v2** (`software.amazon.awssdk.auth.credentials.AwsCredentialsProvider`); the relevant dependency is `software.amazon.awssdk:auth` (version-managed with an appropriate BOM).
- An HTTPS Vault endpoint with CA trust, hostname verification, and connect/read timeouts.
- A runtime IAM principal provisioned via EC2/ECS/Lambda/EKS or an appropriate AWS mechanism.
- Auth mount/role and Vault policy already created **on the Vault server**.

**Version note:** Some historical Spring Vault documentation examples use AWS SDK v1 classes such as `BasicAWSCredentials` or `InstanceProfileCredentialsProvider`. Do not mix them into code targeting the Spring Vault 4.1.x Java API, which uses AWS SDK v2. Choose dependencies and APIs matching your project's version.

### 8.2. Configuring Spring Vault for an AWS Role

The example below illustrates Spring Vault 4.1.x and AWS SDK v2. The DNS and role names are fictional:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AwsIamAuthentication;
import org.springframework.vault.authentication.AwsIamAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;

@Configuration
public class AwsIamVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AwsIamAuthenticationOptions options =
            AwsIamAuthenticationOptions.builder()
                .path("aws")                   // Vault auth mount
                .role("orders-iam")             // Vault auth role
                .serverId("vault.internal.example")
                .credentialsProvider(DefaultCredentialsProvider.create())
                .region(Region.AP_SOUTHEAST_1) // Match STS Region
                .endpointUri(URI.create(
                    "https://sts.ap-southeast-1.amazonaws.com/"))
                .build();

        return new AwsIamAuthentication(options, vaultClient());
    }
}
~~~

Values that must align:

- `.path("aws")` corresponds to `auth/aws/login` on Vault, **not** the KV mount `secret`.
- `.role("orders-iam")` is the **Vault AWS auth role** bound to the AWS principal.
- `.serverId("vault.internal.example")` must match Vault's `iam_server_id_header_value` and be signed with the STS request.
- `DefaultCredentialsProvider` obtains AWS credentials via the AWS SDK chain; it does not provision an IAM role by itself. When testing, verify the provider returns the expected principal.
- `.region(...)` is the region used to construct the **SigV4 signature**; `.endpointUri(...)` in the example points to STS in that same Region. The Region, endpoint URI, and Vault-side configuration must be compatible; do not pick randomly or mix a global endpoint with an incompatible Region.
- `vaultClient()` is the HTTP client provided by `AbstractVaultConfiguration` according to your configuration. TLS trust and timeouts must be controlled in your actual client configuration.

**Do not call `clientAuthentication().login()` from a controller on every user request.** Spring Vault's session manager handles token provisioning/renewal/re-login according to configuration and token type. A successful IAM login does not mean every secrets engine is accessible; each request is still subject to Vault policies.

### 8.3. Using `VaultOperations` After IAM Login

Assuming KV v2 mount `secret/` and logical key `prod/orders/payment` containing `api-key`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersPaymentSecretReader {

    private final VaultKeyValueOperations kv;

    public OrdersPaymentSecretReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String requiredPaymentKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Payment secret is unavailable");
        }
        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Payment secret field is missing");
        }
        return key;
    }
}
~~~

Actual path mapping:

~~~text
Java:        kv.get("prod/orders/payment")
HTTP:        GET /v1/secret/data/prod/orders/payment
ACL policy:  secret/data/prod/orders/payment
Capability:  read
~~~

Spring Vault's KV API accepts the **logical key**; the `data/` segment is handled by KV v2. Policy paths do not include `/v1/`. Never log `VaultResponse` or `api-key`, and never return the key to a frontend.

## 9. Spring Cloud Vault: Same AWS IAM Mechanism, Different Configuration Style

If the application mainly needs to **load secrets as properties at startup**, Spring Cloud Vault can configure AWS IAM authentication and Config Data import:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: AWS_IAM
      aws-iam:
        aws-path: aws
        role: orders-iam
        server-name: vault.internal.example
        region: ap-southeast-1
        endpoint-uri: https://sts.ap-southeast-1.amazonaws.com/
      kv:
        enabled: true
        backend: secret
~~~

Requirements:

1. Compatible Spring Cloud Vault and AWS SDK dependencies are present, not just Spring Security.
2. The contexts/mounts that Spring Cloud Vault actually reads are configured; `spring.application.name` and active profiles can affect key paths. This example does not imply it automatically reads `prod/orders/payment` unless the context is configured accordingly.
3. AWS credentials/runtime mechanisms, Vault server ID, ARN bindings, TLS, and policies must still match.
4. `Environment` and beans already bound to secrets may retain old values after rotation; Spring Cloud Vault does not automatically ensure every HTTP client or database pool updates secrets simultaneously.

**Distinguish `spring.cloud.vault.aws-iam.*` from `spring.cloud.vault.aws.*`:** the `aws-iam` group is for **logging in to Vault** using AWS IAM; the AWS **secrets backend** configuration is a separate concern, used when Vault issues AWS credentials. Both mechanisms can coexist in a system, but they do not share the same endpoint or lifecycle.

## 10. AWS IAM Auth and AWS-EC2 Auth Are Not the Same

Within Vault's `aws` auth method, there are two main types:

| Criterion | `auth_type=iam` | `auth_type=ec2` |
|---|---|---|
| Proof | Signed STS `GetCallerIdentity` using AWS SigV4 | EC2 instance identity document and matching AWS signature |
| Primary identity | IAM user or IAM role/assumed role | EC2 instance/AMI and EC2 constraints |
| Environment | EC2, ECS, Lambda, EKS, and other workloads with AWS credentials | EC2 |
| Vault role binding | Typically `bound_iam_principal_arn` | EC2 criteria such as AMI, instance profile, instance ID, etc. depending on the role |
| Replay protection | SigV4 timestamp + signed Server-ID and other safeguards | Nonce/TOFU and instance identity mechanisms |
| Spring Vault class | `AwsIamAuthentication` | `AwsEc2Authentication` |

A Vault role with `auth_type=ec2` cannot be used as an IAM role simply by renaming it. On EC2 you can choose either depending on whether you want to verify the principal or the instance; for Lambda/ECS, IAM auth is typically more suitable when a role identity is present.

AWS IAM authentication does not by itself prove that an application runs on **a single pod or a single machine**: it proves **the ability to sign with the AWS principal's credentials**. If multiple workloads assume the same IAM role, they can all satisfy the Vault role binding. To isolate permissions, assign separate IAM roles and Vault roles, and restrict trust relationships.

## 11. Three Lifetimes That Must Not Be Conflated

~~~mermaid
flowchart LR
    A["AWS temporary credentials<br/>expire per AWS STS/session"] --> B["Sign SigV4 login request<br/>has timestamp"]
    B --> C["Vault login token<br/>TTL per Vault auth role"]
    C --> D["Read KV / call Transit / PKI"]
    D --> E["Engine dynamic secret<br/>has its own lease if issued"]
~~~

| Item with a Lifecycle | Who issues/revokes it? | What happens when it expires? |
|---|---|---|
| **AWS temporary credentials** | AWS runtime/STS per role/trust | Cannot sign a new IAM login if the provider cannot obtain valid credentials |
| **Signed IAM login request** | AWS SDK generates SigV4 at login time | Cannot be used after its validity window; must not be cached as a permanent token |
| **Vault token** | Vault auth/token subsystem per role | Cannot call the Vault API when expired/revoked; needs renewal or re-login when eligible |
| **Static KV secret** | Secret owner/issuer, then stored in KV | The API key can be revoked by the issuer independently of the Vault token TTL |
| **Dynamic database credential** | Database secrets engine per lease | DB username/password may stop being accepted; pools/connections must be replaced |
| **PKI certificate** | Vault PKI/CA per X.509 validity | Must be re-issued and loaded into the TLS context before expiration |

`LifecycleAwareSessionManager` can renew or re-login when the Vault token is eligible according to configuration. If the AWS temporary credentials are no longer supplied by the provider, a **re-login** after TTL expiration will also fail; the application must not expect an old token to remain valid forever. Renewing a Vault token does not renew a database secret lease, and updating a KV version does not revoke an old API key on a third-party service.

## 12. Security: Necessary Boundaries Beyond SigV4

### 12.1. Mutual Least Privilege

- In **AWS**, roles/trust policies must allow only the intended workload to assume the role. Do not share one overly broad AWS role across all applications.
- In **Vault auth/aws**, bind specific `bound_iam_principal_arn` values and assign separate Vault roles/policies per service and environment.
- In **Vault ACLs**, grant `read` on the exact KV path or `update` on the Transit encrypt path—never use `path "*"` just to get past errors.
- In the **application**, never let end users supply an arbitrary Vault path and use the workload's privileges to fetch secrets; enforce Spring Security/ownership checks separately.

### 12.2. Protecting Signed Requests and Bearer Tokens

1. Use HTTPS between the Spring Vault client and Vault with CA and hostname verification; Vault connects to AWS STS over valid TLS.
2. Do not log the STS request's `Authorization` header, `X-Amz-Security-Token`, `iam_request_headers`, `X-Vault-Token`, AWS secret access keys, or Vault responses containing secrets.
3. Enable a distinct signed `X-Vault-AWS-IAM-Server-ID` for each Vault deployment.
4. Use AWS temporary credentials from a role/identity provider and restrict which environments/processes can read them.
5. Set reasonable Vault token TTLs, control renewability/revocation, and alert on anomalous logins.
6. Protect audit sinks; Vault-side auditing does not replace scrubbing logs/traces on the Java side.

### 12.3. Vault AWS Auth Administrative Permissions Also Need Controls

Permission to modify `auth/aws/role/*`, `auth/aws/config/client`, and ACL policies can alter who is allowed to log in. Do not grant administrative access to these endpoints to business application tokens. Role creation processes should go through review/authorized automation, with auditing and negative tests.

## 13. Layer-by-Layer Troubleshooting

| Symptom | Layer to Check | Likely Cause and Remediation |
|---|---|---|
| `Unable to load credentials` / no credentials | AWS SDK/runtime | Instance/task/pod has no assigned role, wrong profile, credentials provider overridden by env vars, metadata unreachable |
| `ExpiredToken` or `InvalidClientTokenId` from AWS | AWS temporary credentials/STS | Expired credentials, missing session token, provider has not refreshed |
| `SignatureDoesNotMatch` / request signature error | SigV4/STS | Mismatched Region, Host, method, body, signed headers, timestamp, or credentials |
| Valid signature but Vault login rejected | Vault auth role | Wrong `role`, `auth_type`, `bound_iam_principal_arn`, or unique-ID resolution failure |
| Invalid `X-Vault-AWS-IAM-Server-ID` | Vault/client binding | Server ID on Spring Vault does not match `iam_server_id_header_value` or header is missing from SignedHeaders |
| Vault reachable but STS times out | Vault server → AWS STS | Vault egress, DNS, proxy, STS endpoint/Region, firewall, or AWS outage |
| Vault login succeeds but KV returns 403 | Vault ACL | Token's policy does not allow `read` on `secret/data/prod/orders/payment`; auth and authorization are two separate steps |
| KV returns 404/null | KV engine/path | Different mount name, KV v1/v2 mix-up, deleted key, or missing field |
| TLS handshake error to Vault | Java HTTP/TLS | CA trust, hostname/certificate mismatch, expired certificate, system clock |
| Vault token expired/revoked | Session/token lifecycle | `SessionManager` renewal/re-login per token type; do not retry indefinitely with the same token |
| Credentials work on laptop but not on ECS | Runtime identity | Local profile uses a different role than the task role; verify the actual environment's principal |

**Useful diagnostic order:**

~~~text
1. Is the workload obtaining AWS credentials for the right role?
2. Are the STS Region/endpoint and system clock correct?
3. Do the SigV4 signed request and Server-ID match the Vault config?
4. Can the Vault server reach AWS STS?
5. Does the caller ARN match the Vault auth role binding?
6. Did Vault issue a token with the expected policies and TTL?
7. Does the policy allow the exact KV/Transit/PKI API path?
8. Is the application managing the retrieved secret with the right lifecycle?
~~~

**Do not fix AWS credential chain issues by hard-coding an administrative access key**; do not fix Vault 403s with a root token or wildcard policy. Identify the failing layer and fix the corresponding configuration/role.

## 14. Integration Testing the Real Authentication Loop

Mocking `VaultOperations` only proves Java handles a fake response; it does not prove SigV4 is actually accepted by STS or that Vault enforces the role properly. Use an isolated **Vault test instance** with an authorized AWS test IAM role/account; avoid using production principals, production secrets, or root tokens when running application tests.

### 14.1. Recommended Test Matrix

| Test | Input / Condition | Expected Result |
|---|---|---|
| IAM happy path | Valid AWS workload role; matching Vault auth role binding; matching Server-ID | Login succeeds, receives Vault token with expected TTL/policies |
| Wrong IAM role | Workload signs with a different principal | Vault does not issue a token for role `orders-iam` |
| Missing AWS credentials | No valid provider/role in test process | Login fails clearly, no fallback to a hard-coded token |
| Wrong Server-ID | Client signs dev value, Vault requires prod | Login rejected |
| Wrong STS Region/endpoint | Configuration mismatches signature/STS | Login rejected, with safe diagnostic telemetry |
| Vault cannot reach STS | Block egress from test Vault | Controlled timeout/error; no infinite retry |
| Valid KV v2 policy | Token only has `read` on `secret/data/prod/orders/payment` | Java reads the expected dummy field |
| Negative policy | Same token accesses another key / Transit decrypt | Vault returns 403 |
| Token TTL/revoke | Token expires or is revoked; AWS credentials remain valid | Client renews/re-logs in or fails appropriately; no token leaked |
| AWS role session changes | Provider supplies new valid temporary credentials | New login succeeds per role binding, independent of a fixed session name |
| Vault TLS error | Wrong CA trust or hostname | Client refuses connection, does not disable verification |
| Log/trace/audit | Enable appropriate test logging | Contains no AWS keys, signed login payloads, Vault tokens, or plaintext KV values |

### 14.2. End-to-End Scenario

~~~text
GIVEN:
  - Test Vault server with auth/aws and signed Server-ID = vault-test.example
  - Test AWS IAM role bound to Vault role orders-iam-test
  - KV v2 mount secret/ and key prod/orders/payment with a dummy value
  - Vault policy granting read only on that key
  - Spring Vault client configured with AWS SDK provider, role, Region, and TLS

WHEN:
  - Spring Vault builds a signed GetCallerIdentity request and logs in to Vault
  - OrdersPaymentSecretReader.requiredPaymentKey() is called

THEN:
  - STS verifies the IAM caller, and Vault returns a scoped token
  - Java reads the dummy api-key field via KV v2
  - Neither the secret nor the token appears in REST responses, logs, or traces
  - Reading another key or using the wrong AWS principal is rejected

WHEN:
  - The Vault token expires or Vault loses connectivity to STS

THEN:
  - The client renews/re-logs in or fails according to policy
  - There is no fallback to a root token or plaintext
~~~

To test **without contacting AWS**, you can mock `ClientAuthentication`/`VaultOperations` and test Java logic, but that is a **unit test** and does not prove IAM SigV4 integration. When verifying against real AWS STS, run tests only against authorized accounts/infrastructure and avoid writing raw requests into reports.

## 15. Case Studies

### Case A — Has AWS S3 Permissions but Vault Returns 403

`orders-service` runs under an IAM role with `s3:GetObject`. AWS IAM login to Vault succeeds, yet reading KV returns 403. Check the **Vault ACL** on `secret/data/prod/orders/payment` and the Vault token's policies. S3 permissions are not Vault KV permissions; do not add S3 permissions to fix a 403.

### Case B — EKS Pod Assumes the Right Role but Vault Login Fails

IRSA/Pod Identity is in place, but the Vault auth role binds a different IAM role ARN or lacks permission to resolve unique IDs at configuration time. Retrieve the caller identity via your test environment's safe diagnostic channel, compare the canonical role ARN, the Vault role binding, and the STS configuration. Do not conclude that "EKS does not support AWS IAM auth."

### Case C — Replaying a Request from Dev to Prod

Two Vault instances both allow the same IAM principal to log in. An attacker obtains a signed request from dev and tries sending it to prod. When the two instances **require different Server-IDs and the header is signed**, the dev request fails prod's requirement; this is why `X-Vault-AWS-IAM-Server-ID` is used. However, if the attacker compromises the principal's AWS credentials/signing capability itself, you must revoke/rotate credentials, fix the trust policy, and enforce least privilege; Server-ID alone does not eliminate all risk.

### Case D — Vault Token Still Valid While AWS Credentials Have Changed

Spring Vault holds a Vault token with remaining TTL, so subsequent KV calls do not immediately need another IAM login. When the token expires or the client needs to re-login, the AWS credential provider must be able to supply new valid credentials. Monitor **both the AWS credentials lifecycle and the Vault token lifecycle**, and do not confuse AWS session tokens with Vault tokens.

### Case E — Spring Cloud Vault Loads the Secret Successfully but the HTTP Client Uses the Old Key

IAM login succeeded and KV values loaded into Spring `Environment`, after which the API key was rotated. An HTTP client created at startup still holds the old copy. That is a client refresh/rebuild and third-party key revocation coordination issue, **not** a SigV4 failure. Loading secrets at bootstrap does not mean all beans automatically pick up newer KV versions.

## 16. Summary and Self-Check Questions

**Vault's AWS IAM authentication** turns the ability to sign an AWS STS `GetCallerIdentity` request with a workload's credentials into **proof of identity**. Spring Vault helps Java prepare the SigV4 request and log in; the Vault server uses AWS STS to verify it, matches the IAM principal against the Vault auth role, and issues a policy-scoped Vault token. Afterward, `VaultTemplate`/`VaultOperations` uses the Vault token to access KV, Transit, PKI, or other engines within allowed boundaries.

Five key takeaways:

1. An AWS IAM role, a Vault auth role, and a Vault ACL policy are three distinct entities.
2. A SigV4 signature proves authority for a specific request; the secret access key is **never** sent directly to Vault.
3. `X-Vault-AWS-IAM-Server-ID` must be **signed** and match Vault's configuration to limit replay across deployments.
4. Vault **must be able to reach AWS STS** to verify IAM logins; Java must have valid AWS credentials to sign.
5. AWS temporary credential TTLs, Vault login token TTLs, and secret lease TTLs are separate lifecycles.

**Self-Check Questions:**

1. Why must Vault send the signed `GetCallerIdentity` request to STS instead of trusting an ARN string declared by the client?
2. How are `OrdersRuntimeRole` in IAM and `orders-iam` in Vault similar and different?
3. Which request do `iam_request_url`, `iam_request_body`, `iam_request_headers`, and `iam_http_request_method` describe?
4. Why must `X-Vault-AWS-IAM-Server-ID` be in `SignedHeaders` rather than appended after signing?
5. When IAM login succeeds but reading KV v2 returns 403, which path and capability should you check?
6. In ECS and EKS, through which workload mechanisms does the AWS SDK obtain credentials?
7. Why is an AWS session token not a Vault login token? When the two expire at different times, what must the system do?
8. Can an EC2 instance profile only use AWS-EC2 auth, or can it also use AWS-IAM auth?
9. If the Vault server loses connectivity to STS while the Java client can still reach Vault, can IAM login succeed?
10. Which tests must run against real AWS STS and Vault instead of merely mocking `VaultOperations`?

## Official References

- [Spring Vault — Authentication Methods (AWS-IAM)](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — AwsIamAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthentication.html)
- [Spring Vault — AwsIamAuthenticationOptions Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html)
- [Spring Cloud Vault — Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [HashiCorp Vault — AWS Auth Method](https://developer.hashicorp.com/vault/docs/auth/aws)
- [HashiCorp Vault — AWS Auth Method HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/aws)
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Token Concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [AWS — STS GetCallerIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html)
- [AWS — STS Regional Endpoints](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_region-endpoints.html)
- [AWS — Signature Version 4 Signing Process](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html)
- [AWS SDK for Java 2.x — Credentials Chain](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/credentials-chain.html)

> **Version note:** The Java section illustrates the Spring Vault 4.1.x API with AWS SDK v2. Older Spring Vault versions may use a different AWS SDK, and some Vault AWS auth behaviors (role binding, unique-ID resolution, STS endpoint/Region, token policy) depend on version/configuration. All accounts, URLs, role names, and ARNs in this lesson are fictional examples; for production deployments, verify dependencies, role/trust policies, Vault auth configuration, TLS, and integration tests in an authorized environment.
