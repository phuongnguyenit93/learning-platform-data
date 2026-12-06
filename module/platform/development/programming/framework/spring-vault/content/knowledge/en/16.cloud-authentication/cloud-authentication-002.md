# AWS Credential Sources and Application Runtime Identity Permissions

> **Chapter:** Cloud Authentication  
> **Spring Vault Context:** When a Java application logs in to HashiCorp Vault using AWS IAM authentication, what matters is not only signing the STS `GetCallerIdentity` request. We also need to know **which set of AWS credentials was selected**, **which IAM principal** it represents, which **trust policy** allows the principal to receive those credentials, and how that principal maps to a **Vault auth role/ACL policy**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `AwsCredentials`, `AwsCredentialsProvider`, the **default provider chain**, an IAM role, and a temporary role session.
2. Know the order in which AWS SDK for Java 2.x looks up credentials across system properties, environment variables, web identity, shared profiles, container credentials, and EC2 instance metadata.
3. Compare credential sources across **EC2, ECS/Fargate, Lambda, EKS IRSA, EKS Pod Identity, and local development**; identify cases where credentials from an unexpected source "shadow" the workload identity.
4. Distinguish between an **AWS trust policy**, an **AWS permissions policy**, a **Vault AWS auth role binding**, and a **Vault ACL policy**; apply the principle of least privilege.
5. Configure Spring Vault `AwsIamAuthentication` with a provider capable of refreshing temporary credentials; read KV v2 after receiving a Vault token.
6. Handle expiration of AWS credentials, Vault login tokens, or secret leases, and diagnose principal/STS/permission errors.
7. Build an integration test matrix and safety checklist to verify that the application runs with its intended identity.

## 1. The Core Question: "Which AWS Identity Is the Application Signing With?"

Suppose the same `orders-service` build runs on a laptop, ECS Fargate, and EKS. In Java, all three places use:

~~~java
import software.amazon.awssdk.auth.credentials.AwsCredentialsProvider;
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;

AwsCredentialsProvider provider = DefaultCredentialsProvider.create();
~~~

The code is identical, yet the **AWS identity can be completely different**:

- On a **laptop**, the SDK might read the `orders-dev` profile with credentials from a test role.
- On an **ECS task**, the SDK might fetch temporary credentials for the **task role** via the credentials endpoint provided by the ECS agent.
- On **EKS**, the SDK might obtain credentials via **IRSA web identity** or the **EKS Pod Identity agent**, depending on how the cluster and pod are configured.
- If an image carries `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`, environment variables can be chosen **before** the container agent's credential source. The application thinks it is using the task role, while in reality it signed with a different principal.

That is why implementing Vault AWS IAM auth must start from the **credential source** and **workload permissions**, not merely from the `role` name in Spring Vault configuration.

### 1.1. Five Distinct Entities

| Entity | Example | Actual Role |
|---|---|---|
| **IAM role** | `arn:aws:iam::123456789012:role/OrdersRuntimeRole` | Identity with a trust policy and permissions policy in AWS |
| **Role session** | `arn:aws:sts::123456789012:assumed-role/OrdersRuntimeRole/order-task-42` | Identity of a specific assume-role session; typically uses temporary credentials |
| **AWS credentials** | Access key ID, secret access key, and session token if temporary credentials | Capability to sign AWS SigV4; not a Vault token |
| **Vault AWS auth role** | `auth/aws/role/orders-iam` | Defines which AWS principals can log in to Vault and what policies/token TTL they receive |
| **Vault login token** | Value issued by `auth/aws/login` | Bearer token used to call `VaultOperations` against Vault secrets engines |

**An AWS role is not a Vault role.** An AWS permissions policy also **does not** grant `secret/data/...` permissions in Vault. The two systems have separate authorization models connected through Vault's AWS IAM authentication flow.

## 2. What Components Make Up a Set of AWS Credentials?

### 2.1. Long-Term Credentials vs. Temporary Credentials

| Component | Long-Term IAM User Credentials | Temporary Role Credentials |
|---|---|---|
| Access key ID | Yes | Yes |
| Secret access key | Yes | Yes |
| Session token | Typically no | **Yes** |
| Lifetime | Does not auto-expire by session TTL; requires administrative rotation/revocation | Has an expiration set by the role/STS issuance mechanism |
| Source | Created and managed in IAM | STS, EC2 instance profile, ECS task role, Lambda, EKS integration, etc. |
| Workload recommendation | Avoid if possible | **Prefer** workload identity and temporary credentials |

A temporary credential set is a **three-part bundle**. Using only the access key ID and secret access key without the session token can cause `InvalidClientTokenId` or `ExpiredToken`. Never persistently store these fields in `application.yml`, Git, container images, or uncontrolled caches.

### 2.2. Provider vs. Credentials Snapshot

In AWS SDK for Java v2:

- `AwsCredentials` represents a **set of credentials at the point of retrieval**.
- `AwsSessionCredentials` additionally includes the session token for temporary credentials.
- `AwsCredentialsProvider` exposes `resolveCredentials()` to supply credentials according to the provider's mechanism.
- `DefaultCredentialsProvider` checks sources in order; specialized providers can refresh temporary credentials according to their design.

If you resolve credentials once at startup and pass a fixed `AwsCredentials` instance into configuration, you can **lose the ability to replace credentials automatically** when the AWS session expires. Therefore, when integrating Spring Vault AWS IAM, prefer passing **`credentialsProvider(...)`** rather than hard-coding `AwsBasicCredentials` or holding onto a stale `AwsSessionCredentials` snapshot.

~~~mermaid
flowchart LR
    ID["AWS workload identity<br/>task / pod / instance / function"] --> P["AwsCredentialsProvider"]
    P -->|"resolve/refresh as needed"| C["Temporary AWS credentials"]
    C --> S["Spring Vault<br/>sign AWS SigV4"]
    S --> V["Vault auth/aws/login"]
    V --> T["AWS STS<br/>GetCallerIdentity"]
    T --> V
    V -->|"Vault login token"| A["VaultOperations<br/>KV / Transit / PKI"]
~~~

In the Vault IAM flow, the client uses AWS credentials to **sign** an STS `GetCallerIdentity` request; Vault receives the signed request and verifies it with AWS STS. The secret access key is not sent directly in the login payload. However, **the signed request and the Vault token are still sensitive** and must be protected from replay, logging, and exposure via traces.

## 3. DefaultCredentialsProvider: The AWS SDK Java 2.x Search Chain

AWS SDK v2 uses `DefaultCredentialsProvider` to check credential sources sequentially. **The first source that supplies a complete configuration wins**; the SDK does not automatically prefer an ECS/EKS role simply because it is running inside a container.

### 3.1. Source Precedence to Know

| Priority | Provider in Java SDK v2 | Data Source | Common Scenarios |
|---|---|---|---|
| **1** | `SystemPropertyCredentialsProvider` | JVM properties: `aws.accessKeyId`, `aws.secretAccessKey`, optionally `aws.sessionToken` | Apps launched with `-D...`, build/test tooling |
| **2** | `EnvironmentVariableCredentialsProvider` | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Container env, CI, operational tools |
| **3** | `WebIdentityTokenFileCredentialsProvider` | `AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_ROLE_ARN`, optional session name | **EKS IRSA** or similar workload federation |
| **4** | `ProfileCredentialsProvider` | Shared `~/.aws/config` and `~/.aws/credentials`, `AWS_PROFILE` or default profile | Local dev; SSO/IAM Identity Center, assume-role chains |
| **5** | `ContainerCredentialsProvider` | ECS/container credentials endpoint and corresponding authorization token | **ECS/Fargate task role** and **EKS Pod Identity** |
| **6** | `InstanceProfileCredentialsProvider` | EC2 Instance Metadata Service (IMDS) | **EC2 instance profile** |

This order applies to **AWS SDK for Java 2.x**. AWS SDK v1 has different details; do not mechanically copy `DefaultAWSCredentialsProviderChain` guides from v1 into code using v2's `software.amazon.awssdk.*` classes.

Within the profile step, the SDK can use SSO, credentials from a profile, `source_profile`/`role_arn`, `credential_process`, or configured web identity. It is **one provider** with multiple internal branches; "profile" does not necessarily mean a static access key.

### 3.2. Credentials Shadowing — An Easily Overlooked Bug

Suppose an EKS pod has IRSA configured properly, but the image contains:

~~~text
AWS_ACCESS_KEY_ID=AKIA...                 # structural example, not a real key
AWS_SECRET_ACCESS_KEY=...                # never commit real values
AWS_ROLE_ARN=arn:aws:iam::123456789012:role/OrdersRuntimeRole
AWS_WEB_IDENTITY_TOKEN_FILE=/var/run/secrets/eks.amazonaws.com/serviceaccount/token
~~~

`EnvironmentVariableCredentialsProvider` comes **before** `WebIdentityTokenFileCredentialsProvider`. If those two access key variables provide valid credentials, the SDK can sign with credentials from the **environment**, even though the pod has complete IRSA configuration. Vault may reject the login because the actual principal does not match the role—or worse, issue a token under a different role if policies are overly broad.

Therefore:

1. Never bake static AWS credentials into Docker images or manifests of workloads that already have a role identity.
2. Never assume code uses IRSA merely by seeing `AWS_ROLE_ARN`.
3. Verify the **actual principal** using safe diagnostics in an authorized environment.
4. Use **specific** principal bindings on Vault roles so misconfigurations fail visibly.

### 3.3. When No Valid Source Exists

If no provider finds credentials, the SDK typically throws `SdkClientException` with a message like `Unable to load credentials from any of the providers in the chain`. This is an **AWS credential resolution error**, occurring **before or while signing the IAM login**, not a Vault policy error on KV.

Fix it at the runtime environment level: task role/instance profile, pod association, profile/SSO, web identity token, IAM trust, metadata endpoint access permissions, JVM properties, or overridden env vars. Never fix it by placing a Vault root token into code.

## 4. Credential Sources by Runtime Environment

### 4.1. EC2: Instance Profile and IMDS

An EC2 instance can have an **IAM instance profile** attached containing an IAM role. AWS supplies temporary credentials to the instance via the **Instance Metadata Service**. The AWS SDK's `InstanceProfileCredentialsProvider` fetches and refreshes credentials, which Spring Vault then uses to sign IAM logins.

~~~text
EC2 instance
  -> Instance profile: OrdersRuntimeRole
  -> IMDSv2 / instance metadata
  -> Temporary AWS credentials
  -> SigV4 GetCallerIdentity
  -> Vault auth/aws -> Vault token
~~~

Operational notes:

- Prefer **IMDSv2**, configure the metadata hop limit, and block unnecessary IMDS access from other processes/containers.
- Do not assign an overly broad IAM role to an EC2 host just because multiple apps share the host; evaluate trust boundaries between workloads.
- Mitigate SSRF and restrict access to the metadata endpoint; anyone who obtains the role's temporary credentials can sign requests under that identity for their lifetime.
- Check credentials on the actual instance, because system properties/env/profiles can take precedence over IMDS.

### 4.2. ECS/Fargate: Task Role vs. Task Execution Role

ECS typically has **two kinds of IAM roles** to distinguish:

| Role Type | Used For | Should It Be the App's IAM Login Signing Identity? |
|---|---|---|
| **Task role** | AWS API calls made by code running **inside the container** | **Yes**: this is usually the principal the application should use |
| **Task execution role** | Actions performed by the ECS agent such as pulling images, shipping logs, fetching certain deployment resources | **Not by default**: not an arbitrary identity for application code |

With a task role, the ECS agent supplies temporary credentials via the container credentials endpoint; AWS SDK v2 uses `ContainerCredentialsProvider`. Variables like `AWS_CONTAINER_CREDENTIALS_RELATIVE_URI` tell the SDK where to fetch credentials.

Assign separate roles to tasks that need different Vault permissions. If multiple tasks share one task role, Vault IAM authentication sees the same AWS principal and **cannot tell which service it is**. Separate task roles and Vault auth roles/policies when application boundaries require it.

### 4.3. Lambda: Execution Role

AWS Lambda attaches an **execution role** to the function and supplies temporary credentials to the runtime. The AWS SDK can obtain them from the environment/runtime chain, and Spring Vault uses them to sign the IAM login.

Specific considerations:

- Execution environments can be reused across multiple invocations; the provider and Vault session manager may persist in process memory.
- Do not recreate the entire Vault client/token/session on every Lambda request if the application's initialization pattern does not require it; conversely, never cache an expired credentials snapshot.
- Function timeouts and Vault/STS call timeouts must be balanced against cold-start latency and network/VPC overhead.
- Separate Lambda execution roles by function/capability group when permissions differ, rather than sharing a single role with an overly broad Vault policy.

### 4.4. EKS IRSA: Web Identity Before Signing Vault Login

**IAM Roles for Service Accounts (IRSA)** combines a Kubernetes ServiceAccount with OIDC federation so workloads receive temporary AWS credentials. There are **two distinct AWS/Vault authentication steps**:

~~~mermaid
sequenceDiagram
    autonumber
    participant P as EKS Pod
    participant C as AWS SDK Web Identity Provider
    participant S as AWS STS
    participant V as Vault auth/aws
    participant K as Vault KV

    P->>C: Read ServiceAccount OIDC token + AWS_ROLE_ARN
    C->>S: AssumeRoleWithWebIdentity
    S-->>C: Role's temporary AWS credentials
    C-->>P: Active credentials
    P->>P: Sign GetCallerIdentity with SigV4
    P->>V: Send signed request to auth/aws/login
    V->>S: Verify signed GetCallerIdentity via STS
    S-->>V: ARN / Account / UserId
    V-->>P: Vault token per IAM principal binding
    P->>K: GET KV per Vault ACL policy
~~~

In IRSA, `AWS_WEB_IDENTITY_TOKEN_FILE` points to the **Kubernetes projected OIDC token**; `AWS_ROLE_ARN` is the IAM role to assume. The web identity provider exchanges this token with STS for temporary AWS credentials; afterward, Spring Vault signs a separate STS `GetCallerIdentity` request to log in to Vault. Do not confuse the OIDC token, AWS session token, and Vault login token as the same thing.

Requirements:

- The cluster's OIDC issuer/provider is configured and trusted in IAM.
- The IAM role trust policy matches the exact ServiceAccount, namespace, and audience; do not blindly bind all ServiceAccounts in the cluster.
- The ServiceAccount/pod is annotated or associated appropriately for IRSA per EKS setup.
- The SDK supports web identity and has the required STS dependency; network/DNS to STS works for `AssumeRoleWithWebIdentity`.

**Distinguish from Vault Kubernetes auth:** Vault's Kubernetes auth verifies the Kubernetes ServiceAccount JWT directly against the `kubernetes` auth method configuration. AWS IAM auth requires **AWS credentials to sign** an STS request. An EKS application chooses one or the other depending on its trust model; it does not have to use both simultaneously.

### 4.5. EKS Pod Identity: Container Provider, Not IRSA

**EKS Pod Identity** associates a Kubernetes ServiceAccount with an IAM role through an EKS Pod Identity association. The EKS Pod Identity agent supplies temporary credentials to the pod via the **container credentials provider**. Unlike IRSA, the SDK does not call `AssumeRoleWithWebIdentity` itself using an IRSA projected token; the agent and EKS Auth service handle the Pod Identity credential flow.

The AWS SDK receives container provider configuration from variables such as:

~~~text
AWS_CONTAINER_CREDENTIALS_FULL_URI
AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE
~~~

Key differences:

| Aspect | EKS IRSA | EKS Pod Identity |
|---|---|---|
| How AWS credentials are issued | SDK uses an OIDC web identity token to call `AssumeRoleWithWebIdentity` | Pod Identity agent/EKS Auth supplies credentials via the container endpoint |
| Typical provider | `WebIdentityTokenFileCredentialsProvider` | `ContainerCredentialsProvider` |
| IAM setup | OIDC provider + trust policy for ServiceAccount subject/audience | EKS Pod Identity association + role trust for service `pods.eks.amazonaws.com` |
| Precedence impact | Precedes profile/container/IMDS | Comes **after** system props, env, web identity, and profile |
| SDK requirement | SDK supports web identity/STS flow | SDK supports EKS Pod Identity/container credentials |

For Java SDK v2, use a version compatible with EKS Pod Identity; AWS documents support starting from **2.21.30** and above. When migrating from IRSA to Pod Identity, you must remove **higher-precedence credential sources** if you want the container provider to actually be selected.

### 4.6. Local Development and CI

On a laptop, you can use AWS IAM Identity Center/SSO or an assume-role profile for a test account. For example:

~~~bash
# Select only the profile name; never put access keys/passwords in commands.
export AWS_PROFILE=orders-dev
aws sts get-caller-identity --profile orders-dev
~~~

The CLI command shows the principal of **that CLI invocation** under the given profile, which is useful for diagnostics. However, it **does not prove** the JVM uses the same credentials: JVM system properties/env/web identity or profile selection can differ. When testing Java, verify the provider source inside the Java process and never log access keys/secrets/session tokens.

In CI, prefer OIDC/workload federation or short-lived assumed roles supported by your CI platform rather than long-lived static AWS access keys stored in secret variables. Separate CI roles from production runtime roles; CI may need deployment permissions, but should not by default hold a Vault policy to read production secrets.

## 5. AWS Trust Policy, Permissions Policy, and Vault Policy Differ

For an application to log in to Vault with IAM, **at least three authorization decisions** occur:

~~~mermaid
flowchart TB
    W["Workload: ECS task / EKS pod / EC2 / Lambda"] --> T{"1. AWS trust policy<br/>Allowed to receive/assume role?"}
    T -->|"Allowed"| C["Temporary AWS credentials<br/>for the IAM role"]
    C --> A{"2. Vault AWS auth role<br/>Is the IAM principal allowed to log in?"}
    A -->|"Bound ARN matches"| V["Vault token + policies + TTL"]
    V --> P{"3. Vault ACL<br/>Permitted for path/operation?"}
    P -->|"Yes"| E["KV / Database / Transit / PKI"]
    T -->|"No"| X["Does not receive role credentials"]
    A -->|"No"| Y["Vault login rejected"]
    P -->|"No"| Z["Vault API 403"]
~~~

### 5.1. Trust Policy: Who Can Assume the Role?

A trust policy is an **IAM role's resource-based policy**. It determines which AWS principals/services or federated principals can assume the role via `sts:AssumeRole`, `sts:AssumeRoleWithWebIdentity`, or related mechanisms.

Conceptual trust policy example for an **ECS task role**:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "ecs-tasks.amazonaws.com" },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "aws:SourceAccount": "123456789012"
        },
        "ArnLike": {
          "aws:SourceArn": "arn:aws:ecs:ap-southeast-1:123456789012:*"
        }
      }
    }
  ]
}
~~~

This is **an example for ECS**, not for IRSA/Pod Identity/Lambda/EC2. Trust principals and conditions must match your platform and AWS guidance. A misconfigured trust policy can either prevent the workload from getting role credentials or allow unintended workloads to assume the role.

### 5.2. Permissions Policy: Which AWS APIs Can the Role Call?

A role's permissions policy controls the AWS actions that **the assumed role** can perform, such as `s3:GetObject` on a bucket or `kms:Decrypt` on an authorized key.

To prove identity to Vault AWS IAM:

- The client signs `GetCallerIdentity` with the role's credentials.
- AWS STS verifies the signature and returns the caller identity.
- Per AWS documentation, `sts:GetCallerIdentity` **does not require a separate allow permission to return caller identity information**.
- **Never grant `AdministratorAccess` or `iam:*` to a workload** just to log in to Vault.

If the role also needs S3/DynamoDB/KMS for business logic, grant **specific AWS actions and resources** for that need. Those AWS permissions are independent of KV read permissions in Vault.

### 5.3. Vault AWS Auth Role: Which Principal Can Log In?

Example Vault administrator command to create the role:

~~~bash
# Command for a Vault operator in an authorized/test environment.
vault write auth/aws/role/orders-iam \
  auth_type=iam \
  bound_iam_principal_arn="arn:aws:iam::123456789012:role/OrdersRuntimeRole" \
  token_policies="orders-payment-read" \
  token_ttl="20m" \
  token_max_ttl="1h"
~~~

`bound_iam_principal_arn` binds the **IAM principal** of the signed STS request to the Vault role. The role name `orders-iam` is a name in **Vault**, not the IAM role name. With temporary role sessions, STS may return `arn:aws:sts::123456789012:assumed-role/OrdersRuntimeRole/<session-name>`; Vault uses its role identification/canonicalization mechanism to match against the IAM principal binding.

**Wildcard risk:** Binding `arn:aws:iam::123456789012:role/*` can allow **any role in the account** to log in under that role (subject to other constraints). If that role carries a Vault policy reading sensitive secrets, a less-trusted AWS workload could gain unintended Vault access. Use specific ARNs, separate environments, and add extra binding conditions where genuinely needed.

Some Vault configurations resolve ARNs to **AWS unique IDs** to mitigate the risk of a role being deleted, recreated with the same name, and inheriting previous access. That may require permissions and connectivity from the **Vault server** to AWS IAM APIs to resolve roles/users; this is never a reason to grant broad `iam:GetRole` permissions to **business applications**.

### 5.4. Vault ACL: What Can Be Done After Login?

Assuming KV v2 mount `secret/` and logical key `prod/orders/payment`:

~~~hcl
# orders-payment-read.hcl
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

The policy applies to the Vault token issued after IAM login. It **does not** allow reading `secret/data/prod/inventory/payment`, does not allow `list` on metadata across the mount, and does not allow Transit decryption.

In KV v2:

~~~text
Java logical key:  prod/orders/payment
Vault API:         GET /v1/secret/data/prod/orders/payment
Vault ACL:         secret/data/prod/orders/payment
Capability:        read
~~~

If login succeeds but reading KV returns `403`, inspect **Vault token policies and API paths**—do not blindly escalate AWS IAM permissions.

## 6. Spring Vault: Passing the Right `AwsCredentialsProvider` into Client Auth

### 6.1. Configuration Basis

In Spring Vault, `AwsIamAuthentication` uses AWS credentials to sign the STS `GetCallerIdentity` request and log in at Vault's `aws` auth method or another mount path. The example below targets Spring Vault APIs compatible with **AWS SDK for Java 2.x** (such as Spring Vault 4.1.x). For older versions using AWS SDK v1, **do not mix `com.amazonaws.*` and `software.amazon.awssdk.*` classes**.

Assume Vault Ops has already:

1. Enabled the AWS auth method at `auth/aws` and configured AWS identity verification and the STS endpoint.
2. Created Vault role `orders-iam` bound to `arn:aws:iam::123456789012:role/OrdersRuntimeRole`.
3. Attached policy `orders-payment-read` to the Vault role.
4. Enabled KV v2 mount `secret` and created key `prod/orders/payment`.
5. Configured signed `X-Vault-AWS-IAM-Server-ID` to mitigate replay across Vault deployments.

### 6.2. Java Bean Configuration Example

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AwsIamAuthentication;
import org.springframework.vault.authentication.AwsIamAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

import software.amazon.awssdk.auth.credentials.AwsCredentialsProvider;
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;

@Configuration
public class AwsWorkloadVaultConfiguration extends AbstractVaultConfiguration {

    private final AwsCredentialsProvider awsCredentials =
        DefaultCredentialsProvider.create();

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AwsIamAuthenticationOptions options =
            AwsIamAuthenticationOptions.builder()
                .path("aws")                      // Auth mount in Vault
                .role("orders-iam")                // Vault role, NOT AWS role
                .serverId("vault.internal.example")
                .credentialsProvider(awsCredentials)
                .region(Region.AP_SOUTHEAST_1)
                .endpointUri(URI.create(
                    "https://sts.ap-southeast-1.amazonaws.com/"))
                .build();

        return new AwsIamAuthentication(options, vaultClient());
    }
}
~~~

Points to verify:

- `DefaultCredentialsProvider.create()` **does not specify a role**. It fetches credentials from the highest-precedence AWS runtime source. Thus, **deployment identity** is an integral part of the configuration.
- `.role("orders-iam")` is the **Vault auth role**. The actual AWS principal must match `bound_iam_principal_arn` on Vault.
- `.serverId(...)` must match the `iam_server_id_header_value` set by Vault Ops so `X-Vault-AWS-IAM-Server-ID` is signed in the STS request.
- `.region(...)` and `.endpointUri(...)` in the example both point to **regional STS**. The SigV4 signing Region and the STS endpoint must be chosen consistently.
- `vaultClient()` must use HTTPS with valid truststore/CA and hostname verification, plus appropriate connect/read timeouts.
- `AbstractVaultConfiguration` manages Spring Vault beans; business services should not manually re-trigger login on every HTTP request when a properly configured session manager is in place.

In production code, manage `AwsCredentialsProvider` along the application lifecycle rather than resolving once and keeping an `AwsCredentials` snapshot permanently. For providers that manage their own resources, close them on shutdown via the corresponding API. Never log the output of `resolveCredentials()` for debugging.

### 6.3. Reading KV v2 After IAM Login

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersPaymentSecretReader {

    private final VaultKeyValueOperations kv;

    public OrdersPaymentSecretReader(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String readRequiredKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required secret not found");
        }
        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Required secret field missing");
        }
        return key; // Use internally; never log or return in REST responses.
    }
}
~~~

At this point, `VaultOperations` uses the **Vault login token** governed by ACL policies, rather than signing every KV read with an AWS access key. If a static key was issued by a third party, updating a KV version **does not automatically revoke** the old key at the issuer; the application must design its own refresh/caching and rotation handling.

### 6.4. Configuration When Using Spring Cloud Vault

If the main goal is loading secrets as Spring Boot properties, a compatible version of Spring Cloud Vault can be configured:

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

`vault://` loads **config contexts** according to Spring Cloud Vault and application settings; it does not automatically read `prod/orders/payment` unless the context path is configured accordingly. Verify source paths and policies, and remember that a bean that already bound a property will not necessarily update automatically when a KV secret rotates.

## 7. Verifying the Real Identity Without Exposing Credentials

To verify that an application is using the right AWS role, distinguish **principal diagnostics** from **printing credentials**:

### 7.1. In a Test Environment

The CLI helps verify caller identity:

~~~bash
# Run only in a test environment with granted permissions.
aws sts get-caller-identity --profile orders-dev
~~~

Example fictional output:

~~~json
{
  "UserId": "AROAEXAMPLEID:orders-dev-session",
  "Account": "123456789012",
  "Arn": "arn:aws:sts::123456789012:assumed-role/OrdersRuntimeRole/orders-dev-session"
}
~~~

`Arn` and `Account` may be sensitive under internal policy; share only in authorized diagnostic channels. Never print `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, or the entire `AwsCredentials` object into logs.

**Limitation:** The CLI using `--profile` may resolve different credentials than the Java SDK. A more reliable approach is verifying the principal **directly inside a Java test environment using the same provider** or checking Vault metadata/audit logs upon successful IAM login.

### 7.2. Java Diagnostic Using the Same Provider

The snippet below is for **testing/diagnostics only**; it actively calls AWS STS `GetCallerIdentity` from the Java process itself (unlike the normal Vault IAM flow, where the Vault server forwards the signed request to STS):

~~~java
import software.amazon.awssdk.auth.credentials.AwsCredentialsProvider;
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.sts.StsClient;

public final class CheckWorkloadIdentity {

    public static void main(String[] args) {
        AwsCredentialsProvider provider = DefaultCredentialsProvider.create();
        try (StsClient sts = StsClient.builder()
                .credentialsProvider(provider)
                .region(Region.AP_SOUTHEAST_1)
                .build()) {
            var identity = sts.getCallerIdentity();
            // Output only to a controlled test console; never print credentials.
            System.out.println("AWS caller ARN: " + identity.arn());
        }
    }
}
~~~

Running this code requires a compatible AWS SDK `sts` module and network reachability to STS from the test process. A diagnostic client calling STS does not prove Vault IAM auth is configured correctly; the next step is still logging in to Vault with the proper role and running negative policy checks. If outputting the ARN to the console is not permitted, assert on the ARN in code and log only pass/fail.

### 7.3. Separating Identity Metadata from Secret Data

Things you can verify more safely than logging raw keys:

- The **expected** AWS account/role per approved manifests/IaC.
- The Vault auth role and policies attached to the Vault token per controlled audit records.
- That reading `secret/data/prod/orders/payment` succeeds while another service's path returns 403.
- That login fails for a different AWS principal, even if that principal holds other AWS permissions.

Never build a REST endpoint like `/debug/aws-credentials` that returns an `AwsCredentials` object. If debugging is needed, perform it through authorized operational tooling and disable it afterward.

## 8. Credential Lifecycles: Three Clocks and Two Refresh Mechanisms

~~~mermaid
flowchart TB
    A["AWS temporary credentials<br/>Expiration controlled by AWS"] --> B["New SigV4 request<br/>for Vault IAM login"]
    B --> C["Vault login token<br/>TTL per Vault role"]
    C --> D["Vault API with ACL policy"]
    D --> E["Static KV secret<br/>version managed by KV"]
    D --> F["Dynamic database credential<br/>separate lease TTL"]
    D --> G["Transit / PKI operations"]
~~~

| Item | Who issues it? | Who refreshes/revokes it? | What happens on expiration? |
|---|---|---|---|
| **AWS role session credentials** | AWS STS/runtime/provider | AWS provider refreshes while source remains valid; AWS role/session lifecycle | Cannot sign a **new login** once credentials are no longer valid |
| **Signed STS request** | Spring Vault/SigV4 signer using AWS credentials | Newly created whenever login is needed | Old timestamp/signature cannot be used indefinitely; a new request must be built |
| **Vault login token** | Vault auth/token subsystem | `SessionManager` can renew/re-login per configuration and token type | Vault API rejects expired/revoked tokens |
| **API key in KV v2** | Key issuer, stored in KV | Secret owner + app refresh; revoked at issuer | Key may be rejected by issuer even while KV remains readable |
| **Dynamic database secret** | Vault Database engine/DB backend | Lease renew/reissue/revoke per policy; app replaces pool | DB may stop accepting old credentials |

### 8.1. When AWS Credentials Expire While the Vault Token Is Still Valid

If `SessionManager` already holds a valid Vault token, the app can continue calling Vault with that token **without immediately re-signing an STS request**. However, when the token needs to re-login, the provider must supply **valid AWS credentials**. Therefore:

- Do not cache a fixed temporary AWS credentials set for the entire JVM lifetime.
- Do not confuse Vault token renewal with extending an AWS role session.
- Ensure the provider can fetch fresh credentials from the agent/metadata/STS rather than relying on manually injected credentials with an elapsed TTL.
- With EKS IRSA, ensure the projected token, IAM/OIDC trust, and connectivity to STS for `AssumeRoleWithWebIdentity` remain healthy.
- With ECS/EKS Pod Identity, ensure the agent/credentials endpoint works and is not shadowed by a higher-precedence source.

### 8.2. Vault Token vs. Secret Lease

A valid Vault token **does not** automatically extend the lease TTL of a previously issued database credential. If using Spring Vault's `SecretLeaseContainer`, register leased secrets and handle renew/rotate events properly for the engine. The application must also **replace the connection pool** or client using the username/password; do not assume values in `Environment` automatically update every bean.

With Transit, rotating key versions is not renewing a DB credential; with PKI, certificates have X.509 validity and require reloading the TLS context before expiration. Successfully reading KV also does not guarantee a payment API key is still valid with the third-party provider.

## 9. Security Risks Related to Credential Sources

### 9.1. Over-Shared Role Across Too Many Workloads

If ten ECS tasks/EKS pods share the IAM role `SharedAppsRole` and the Vault auth role allows `SharedAppsRole` to read secrets for every service, one compromised workload can read secrets belonging to the others. Vault IAM authentication proves the **AWS principal**, not the exact container name or business function running.

Mitigations:

1. Dedicated IAM roles **per workload or uniform trust/permission group**.
2. Separate Vault auth roles/policies per service, environment, and key/operation.
3. Trust policies controlling who can assume the role; avoid unnecessary broad wildcards.
4. Vault permissions granting only `read` on needed keys or `update` on Transit encrypt when a service only encrypts.
5. Negative tests: one workload cannot read another workload's key.

### 9.2. Static Credentials Accidentally Overriding Temporary Role Credentials

JVM `-Daws.accessKeyId` and environment variable `AWS_ACCESS_KEY_ID` are evaluated **before** container/provider IAM roles. This creates **credential shadowing**:

- Code/tests appear to use a least-privilege role, while the build server injects an access key with broad permissions.
- When deployed to ECS/EKS, the image carries old env vars that give the wrong AWS principal for the Vault role.
- A test passes on a laptop with an admin profile but fails in production because the workload role lacks bindings.

Inspect image/deployment configurations, CI-injected environment variables, and JVM startup args without printing secret values. Monitor at the level of expected principal/role without logging raw credentials.

### 9.3. Untrusted Workloads Accessing the Credential Endpoint

On EC2, IMDS access can be abused via SSRF or another process; on container platforms, access to the agent/credentials endpoint and pod/task isolation affect security. Configure IMDSv2, network restrictions, Linux process/container isolation, and service account permissions per platform guidance.

**Temporary does not mean harmless**: stolen credentials remain usable until they expire or are revoked, within the IAM role's scope. Preventing credential exfiltration and scoping IAM permissions remain mandatory.

### 9.4. Replaying a Signed IAM Login Request

When Spring Vault signs an STS `GetCallerIdentity` request, the signed payload is a **login proof** that can be replayed within its validity window if leaked. Always:

- Use HTTPS to Vault with CA/hostname verification.
- Configure `iam_server_id_header_value` on Vault and `serverId(...)` in Spring Vault to sign `X-Vault-AWS-IAM-Server-ID`.
- Use distinct Server-IDs across Vault deployments or environments with different trust boundaries.
- Never log raw `iam_request_headers`, SigV4 `Authorization`, AWS session tokens, or Vault tokens.
- Limit the lifetime and permission scope of the Vault token issued after login.

Server-ID reduces the risk of **replay across Vault deployments**; it does not replace least privilege or stop an attacker who already controls the AWS role credentials and can sign fresh requests.

## 10. Layer-by-Layer Diagnosis When AWS IAM Login or KV Read Fails

| Symptom | Likely Cause | Safe Check |
|---|---|---|
| `Unable to load credentials from any of the providers` | No valid credential source in the SDK chain | Task/instance/pod role, env/system props, IRSA token file, profile/SSO, agent/IMDS |
| `ExpiredToken`, `InvalidClientTokenId` | Temporary credentials expired or missing session token | Provider refresh, AWS runtime source, STS connectivity, complete session credentials |
| Login signs successfully but ARN does not match role | Credentials came from a **different-precedence source** | Check actual principal in a test process; compare against `bound_iam_principal_arn` |
| IRSA `AccessDenied` on `AssumeRoleWithWebIdentity` | IAM role trust, OIDC issuer, `sub`/`aud`, service account, or STS | Inspect trust policy and projected token; do not print the OIDC token |
| EKS Pod Identity does not supply credentials | Association/agent/SDK or higher-precedence env var | Check Pod Identity association, agent, container endpoint, and provider chain |
| Wrong ECS task role | Task definition missing task role or confused with execution role | Check `taskRoleArn`, ECS metadata, and test ARN |
| EC2 IMDS credentials unreachable | Instance profile/IMDSv2/hop limit/network | Check metadata options and process/container networking |
| SigV4 signature error | Region, STS endpoint, Host, timestamp, credentials, or signed headers | Verify endpoint + Region match and system clock is accurate |
| Vault server cannot reach STS | Egress/proxy/DNS/VPC endpoint on Vault side | SRE/Vault Ops check network connectivity from Vault to AWS STS |
| Vault IAM login rejected despite valid STS | Vault auth role, bound ARN, AWS unique ID, Server-ID | Vault Ops inspect role binding and audit logs via safe metadata |
| Vault login succeeds, KV returns `403` | Vault token ACL lacks `read` on KV v2 API path | Compare `secret/data/prod/orders/payment` with token policies |
| KV returns `404` or missing field | Wrong mount, key, KV v1/v2 backend, deleted secret | Verify logical key and data schema |
| App continues using old API key | Refresh/cache not synchronized | Check KV rotation and HTTP client/downstream refresh |

### 10.1. An Ordered Diagnostic Procedure

~~~text
1. Does the workload have the right IAM role/trust policy?
2. Which provider does AWS SDK v2 actually select inside the Java process?
3. Are the AWS credentials valid and for the expected ARN?
4. For IRSA/Pod Identity, does temporary credential issuance succeed?
5. Are the STS endpoint/Region/TLS/time sync correct?
6. Do the signed request and Server-ID match the auth/aws configuration?
7. Can Vault verify the identity and bind it to the Vault auth role?
8. Was the Vault login token issued with the expected policies/TTL?
9. Does the ACL permit the exact secrets engine API path?
10. After reading, is the secret refreshed and applied properly downstream?
~~~

**Do not fix a wrong principal by relaxing a Vault role to a wildcard; do not fix a 403 policy error with a root token.** Debugging output must distinguish AWS credential errors, Vault authentication errors, Vault authorization errors, and target-system credential usage errors.

## 11. Monitoring and Safe Operations

### 11.1. Useful Signals

| Location | Monitor | Do Not Log |
|---|---|---|
| AWS workload/provider | Credential resolution/refresh failures, authentication failure timestamps, expected role selected | AWS secret access key, session token, web identity token |
| Spring Vault client | IAM login success/failure, renewal/re-login errors, latency to Vault, 403/404/timeouts | SigV4 Authorization header, login payload, Vault token, secret value |
| Vault server | Auth denials, role/policy mismatches, audit events, STS connectivity, token issuance health | Audit data in public locations or unnecessary secret material |
| Secret consumer | Payment 401s, DB login failures, connection pool rollovers, TLS cert expiry | API keys, DB passwords, private keys, Transit plaintext |

Naming metric labels is also a security decision. Service/environment/error-class labels may be used when permitted, while avoiding credential values, tokens, and unnecessary sensitive identifiers.

### 11.2. Who Owns Which Concern?

- **Platform/Cloud team:** provisioning IAM workload roles, trust policies, container/metadata providers, and network reachability to STS.
- **Vault Ops/Security:** `auth/aws` mount, bound principal ARNs, unique ID handling, Server-ID, policies, token TTLs, auditing, and Vault-to-STS connectivity.
- **App Dev:** configuring `DefaultCredentialsProvider`/Spring Vault per SDK version, TLS, retries/timeouts, safe secret handling, rotation/caching, and monitoring.
- **Secret owner:** issuing/revoking keys at the target system or managing the corresponding lifecycle policy.

A successful IAM login only proves identity and Vault auth role conditions. It does not by itself prove Java is not leaking secrets, that the AWS role has least privilege for other AWS APIs, or that database credentials are being rotated properly.

## 12. Integration Testing in an Authorized AWS/Vault Environment

Unit tests mocking `VaultOperations` can check field-parsing logic, yet **cannot prove** the real provider chain picks the right IAM role, that the trust policy permits assuming the role, that STS accepts SigV4, or that Vault enforces the bound principal.

Prepare an **isolated test environment** with a test AWS IAM role and test Vault instance, dummy KV v2 keys, and scoped roles/policies. Never use production credentials, root tokens, or real secrets in test fixtures.

| Case | Condition | Expected Verification |
|---|---|---|
| **Right provider on EC2/ECS/EKS** | Workload role properly assigned, no env override | Java resolves credentials for the expected principal |
| **Precedence / shadowing** | Add system properties or env credentials in a safe test environment | Principal shift is detected; Vault role does not accidentally accept via wildcard |
| **IRSA trust policy** | Pod with right/wrong ServiceAccount or namespace | Only the matching OIDC subject/audience can assume the role |
| **EKS Pod Identity** | Matching association/agent/SDK | Container credentials provider supplies the expected role |
| **ECS task role** | Task has separate task role and execution role | IAM login uses the application's **task role** |
| **AWS session expiration** | Temporary credentials rotate under test controls | Provider obtains new credentials when re-login is needed, without holding an expired snapshot |
| **Vault IAM login happy path** | Matching bound ARN, matching Server-ID, STS reachable | Vault token carries expected policies/TTL |
| **Wrong AWS principal** | Test workload uses a different IAM role | Vault auth role rejects login |
| **Wrong Server-ID** | Signed header differs from Vault config | Login rejected without leaking signed request |
| **Wrong STS Region/endpoint** | Signature and endpoint are inconsistent | Controlled error without loosening permissions |
| **Vault cannot reach STS** | Simulate network failure on **test** Vault | Bounded retry/clear timeout, no fallback to admin credentials |
| **KV v2 read** | Policy grants only `read` on `secret/data/prod/orders/payment` | `OrdersPaymentSecretReader` reads the dummy field |
| **Negative ACL** | Same token reads another service's key | Vault returns `403` |
| **Vault token revoked** | Revoke test token while AWS role remains valid | Session handles renew/re-login or fails per design |
| **Audit/log/trace** | Record telemetry during login/read/errors | Contains no AWS credentials, signed requests, Vault tokens, or API keys |

### 12.1. Sample End-to-End Scenario

~~~text
GIVEN:
  Test AWS role OrdersRuntimeRole has a trust policy for the intended workload
  AWS SDK v2 in Java uses DefaultCredentialsProvider
  Test Vault auth/aws role orders-iam binds the exact role ARN
  Signed Server-ID matches between Spring Vault and Vault
  KV v2 mount secret/, key prod/orders/payment contains a dummy api-key
  Policy grants only read on secret/data/prod/orders/payment

WHEN:
  Spring Vault needs a token and logs in with AWS IAM
THEN:
  Provider resolves valid temporary AWS credentials
  Spring Vault signs STS GetCallerIdentity and logs in to Vault
  Vault verifies the ARN and issues a token with the right policy

WHEN:
  OrdersPaymentSecretReader.readRequiredKey() is called
THEN:
  The app reads the dummy api-key via KV v2 and does not return it in REST responses
  The token cannot read out-of-scope KV paths

WHEN:
  The AWS role changes / temporary credentials expire or the Vault token is revoked
THEN:
  The system refreshes credentials and re-logs in when valid
  Or rejects the operation cleanly without using a root token
~~~

If real AWS STS cannot be used, you may mock the provider or client to test Java error handling. Label those clearly as **unit/component tests**; do not claim end-to-end IAM auth has been verified.

## 13. Case Studies

### Case A — ECS Task Has the Right Role Assigned, Yet Vault Receives a Different Principal

The task definition specifies the correct `taskRoleArn`, but the deployment injected `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` from CI. Because the environment provider precedes the container credentials provider, the JVM signs with the CI credentials. Fix: remove the unnecessary override source, verify the test process's principal, and keep the Vault role binding tight; do not broaden Vault permissions.

### Case B — EKS IRSA Is Configured, Yet `AssumeRoleWithWebIdentity` Is Denied

The pod has `AWS_ROLE_ARN` and a projected token, but the IAM role trust policy allows only a ServiceAccount in another namespace or has the wrong OIDC provider/audience. The SDK receives no AWS credentials and therefore cannot sign the Vault IAM login. Fix the **trust policy/ServiceAccount binding** before investigating Vault ACLs.

### Case C — EKS Pod Identity Is Not Selected Even Though the Association Exists

The workload still has IRSA's `AWS_WEB_IDENTITY_TOKEN_FILE`/`AWS_ROLE_ARN` or profile credentials with higher precedence than the container provider. The SDK picks that source instead of Pod Identity. Migration requires inspecting the runtime provider chain, updating/removing the old configuration, and re-verifying the IAM principal.

### Case D — AWS Role Has DynamoDB Permissions, Yet Vault KV Returns 403

The AWS permissions policy grants `dynamodb:Query`, Vault IAM login succeeds, and then `kv.get(...)` returns 403. DynamoDB permissions do not grant Vault KV permissions. Check the Vault token policy for `read` on `secret/data/prod/orders/payment` and the path sent by Java.

### Case E — AWS Credentials Rotated While the Vault Token Session Continues Running

The AWS SDK provider can obtain fresh temporary credentials, while the current Vault token remains valid and the client keeps reading KV. When the Vault token expires or requires re-login, Spring Vault will need a **new signed request** using active AWS credentials. Monitor both lifecycles; never copy an old credential snapshot for perpetual signing.

### Case F — Two Applications Share an IAM Role but Need Different Vault Permissions

Vault AWS auth verifies the same principal and therefore cannot tell whether the caller is `orders-api` or `billing-job`. Create **separate** IAM roles per workload with matching trust policies, and separate Vault auth roles/policies restricted by path/operation; never rely on self-declared container names to grant broad access.

## 14. Summary

**The AWS credential source is part of Spring Vault's security boundary.** With the exact same Java code and `DefaultCredentialsProvider`, the actual identity depends on the runtime environment and **the provider chain precedence**. In the cloud, issue **temporary credentials via workload identity** and verify the actual principal; avoid static access keys in source, images, or system properties/environment variables that could accidentally shadow the intended role.

For IAM authentication with Vault to be secure, all five layers must align:

1. **AWS trust:** only the intended workload can receive/assume the IAM role.
2. **AWS credentials provider:** the JVM picks the right source and can refresh temporary credentials.
3. **Vault AWS auth:** the signed STS request proves the right principal, with tight bound role ARN/Server-ID settings.
4. **Vault ACL:** the Vault token can operate only on the required KV/Transit/PKI/Database paths.
5. **Java application:** uses secrets internally, leaks no tokens/credentials, and handles renewal, leases, rotation, and errors properly.

### Self-Check Questions

1. In what order does AWS SDK Java v2's `DefaultCredentialsProvider` evaluate credential source groups?
2. Why can an `AWS_ACCESS_KEY_ID` env var prevent an ECS task from **using its configured task role**?
3. In ECS, how do `taskRoleArn` and `executionRoleArn` differ?
4. Through which two SDK mechanisms do IRSA and EKS Pod Identity supply credentials?
5. What are the roles of `AWS_WEB_IDENTITY_TOKEN_FILE` and `AWS_ROLE_ARN` in IRSA?
6. What four distinct things do **trust policy**, **permissions policy**, **Vault auth role**, and **Vault ACL policy** govern?
7. Why does an IAM role with `s3:GetObject` not automatically have permission to read a KV secret?
8. When Vault login succeeds but reading KV v2 returns 403, which ACL path should you inspect?
9. Why should you pass `AwsCredentialsProvider` into Spring Vault rather than holding a temporary `AwsSessionCredentials` snapshot?
10. When the Vault token is still valid but AWS credentials have expired, how do current KV requests differ from a subsequent **re-login**?
11. What risk arises if different workloads assume the same AWS role bound in Vault with a wildcard?
12. Which tests require real AWS STS and Vault, and which tests can simply mock the provider?

## Official References

- [AWS SDK for Java 2.x — Default Credentials Provider Chain](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/credentials-chain.html)
- [AWS SDK for Java 2.x — DefaultCredentialsProvider Javadoc](https://sdk.amazonaws.com/java/api/latest/software/amazon/awssdk/auth/credentials/DefaultCredentialsProvider.html)
- [AWS SDK for Java 2.x — Troubleshooting Credentials](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/troubleshooting.html)
- [Amazon ECS — Task IAM Role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html)
- [Amazon EC2 — IAM Roles for EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html)
- [Amazon EKS — IAM Roles for Service Accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [Amazon EKS — Pod Identity and SDK Integration](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-minimum-sdk.html)
- [Amazon EKS — How Pod Identity Works](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [AWS — STS GetCallerIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html)
- [AWS — IAM Role Trust Policies](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_terms-and-concepts.html)
- [Spring Vault — AWS IAM Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — AwsIamAuthenticationOptions Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [HashiCorp Vault — AWS Authentication](https://developer.hashicorp.com/vault/docs/auth/aws)
- [HashiCorp Vault — AWS Auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/aws)
- [HashiCorp Vault — Vault ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)

> **Limitations and version compatibility:** The code uses the Spring Vault Java API compatible with AWS SDK for Java v2 (e.g., Spring Vault 4.1.x); older versions may use SDK v1 and have different APIs. Credential sources, provider precedence, EKS Pod Identity, and IAM role behavior also depend on AWS SDK and platform versions. Role names, account IDs, URLs, and API keys in this lesson are fictional. For real deployments, verify dependencies, trust policies, Vault AWS auth roles, and integration tests in an authorized environment before releasing to production.
