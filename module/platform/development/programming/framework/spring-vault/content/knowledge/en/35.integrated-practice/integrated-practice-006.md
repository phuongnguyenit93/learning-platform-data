# Integrating a Cloud Authentication Method Suitable for an Emulated Environment

## 1. Problem Statement and Goals

A Java application named `orders-service` running on cloud infrastructure needs to read sensitive configuration from HashiCorp Vault. Instead of embedding a Vault root token or long-lived token in environment variables, the application should use **workload identity** to log in, obtain a short-lived policy-scoped Vault token, and access permitted secrets through Spring Vault.

In the **Integrated Practice** chapter of the **SPRING_VAULT** module, this exercise brings together `VaultTemplate`/`VaultOperations`, workload authentication, ACL policies, KV v2, token/lease lifecycles, error handling, observability, and integration testing. An extension also shows how to restrict Transit encryption and PKI permissions for the same workload architecture.

We choose **AWS IAM authentication**, specifically the `auth_type=iam` variant, because HashiCorp Vault supports verifying an AWS Signature Version 4 signed request to STS `GetCallerIdentity`. In the lab, you can pair a **test Vault** with **LocalStack IAM/STS** to exercise the message flow without needing access to a production AWS account.

**Reliability note:** LocalStack is an AWS emulator and does not automatically enforce SigV4 signatures, IAM permissions, identity canonicalization, or all STS behaviors identically to real AWS. Capabilities vary by LocalStack version and tier. Lab results verify only what was actually observed; before production, re-verify against real AWS STS in an authorized staging account.

### 1.1. After This Lesson, You Will Be Able To

- Explain the difference between AWS credentials used to sign an STS request, an IAM principal ARN, a Vault token, and secret data.
- Create a test IAM identity and use `GetCallerIdentity` to confirm its exact ARN.
- Configure Vault's AWS IAM auth role with `sts_endpoint`, `sts_region`, a server ID, and a scoped KV v2 policy.
- Use `AwsIamAuthentication` in Spring Vault 4.1+ with an AWS SDK v2 credentials provider and `VaultTemplate`.
- Test successful login, rejection on wrong identity or ACL, and simulated network/STS failures.
- Design token lifecycle handling, cleanup, error observability, and criteria separating a lab emulator from AWS production.

## 2. Choosing AWS IAM vs. Other Cloud Methods

| Method | Identity proof | Emulation feasibility | Caution required |
| --- | --- | --- | --- |
| **AWS IAM** | SigV4-signed `STS GetCallerIdentity`; Vault matches principal ARN against role. | Can pair Vault with an STS/IAM emulator. | Emulators may skip signature verification or default to a root ARN. |
| AWS EC2 | Instance identity document and signature/instance metadata. | Hard to emulate full trust chain and metadata cleanly. | Mocking an identity document does not prove real EC2 auth. |
| Azure Managed Identity | Identity token from metadata service and Azure identity. | Endpoint can be mocked for unit tests. | Mocks do not prove tokens are genuinely issued by Azure. |
| GCP Compute/IAM | GCP JWT/service account and signature verification. | Limited mocks/emulators available. | Must verify issuer, audience, and IAM bindings on real GCP. |
| Kubernetes auth | ServiceAccount JWT + TokenReview and Vault role. | Easy to lab with KinD/k3d. | Not a cloud provider's IAM auth even when running on EKS/GKE. |
| JWT/OIDC | Signed JWT, issuer, audience, and bound claims. | Can use a test identity provider. | Generic mechanism; does not prove cloud IAM on its own. |

For AWS workloads, IAM auth fits well because EC2/ECS/Lambda roles supply AWS temporary credentials via a credentials provider; the app never stores a fixed Vault token. In the lab, we use dummy IAM user/credentials purely to clarify the protocol—**static IAM access keys are not recommended for production**.

## 3. Communication Flow and Trust Boundaries

~~~mermaid
sequenceDiagram
    autonumber
    participant Java as Spring Vault / Java
    participant Vault as Vault AWS auth
    participant STS as AWS STS / LocalStack
    participant KV as Vault KV v2
    Java->>Java: AWS credentials provider + SigV4 signer
    Java->>Vault: POST auth/aws-ci/login with signed STS request
    Vault->>STS: Forward signed GetCallerIdentity
    STS-->>Vault: Account, Arn, UserId
    Vault->>Vault: Verify ARN against role/policy
    Vault-->>Java: Short-lived Vault token
    Java->>KV: GET kv-ci/data/orders/config + Vault token
    KV-->>Java: Secret or permission denied
~~~

Vault IAM auth does not trust an ARN string self-reported by the client. The client signs a POST request to STS; Vault verifies the request by forwarding it to STS, extracts the IAM principal from the verification response, and matches that principal against `bound_iam_principal_arn` on the Vault role. Hence **the Vault server must be able to reach the STS endpoint**, and the Java client needs AWS credentials to sign and reach Vault.

| Information | Issued by whom? | Used for what? |
| --- | --- | --- |
| AWS AccessKeyId, SecretAccessKey, optional SessionToken | IAM/STS or lab emulator. | Signing `GetCallerIdentity` with SigV4. |
| ARN and Account | STS response for the signed request. | Vault checks whether the IAM identity matches the role. |
| Vault token | Issued by Vault AWS auth on valid login. | Calling Vault KV/Transit/PKI per policy. |
| `orders/config` in KV | Bootstrapped by a separate admin/fixture writer. | Data the application reads after logging in. |

AWS credentials are **not a Vault token**, and a Vault token is not an API key for AWS services. Successful login alone does not prove permission to read every secrets engine.

### 3.1. Signed Host and Server ID

A SigV4 request covers method, URL/Host, body, timestamp, region, and signed headers. With Vault IAM auth, the `X-Vault-AWS-IAM-Server-ID` header can be required in the signature to prevent replaying a login message across environments. Both Java and Vault must configure the **same server ID**.

If Java signs a request targeting `http://localhost:4566` while Vault inside a container must reach `http://localstack:4566`, changing the URL/Host after signing invalidates the SigV4 signature. Design networking so both sides use a consistent URI/Host.

## 4. Prerequisites and Lab Deployment Topology

This lab assumes a **dev/test Vault**, **LocalStack IAM+STS**, and a Java test app on the same isolated Docker network.

| Service | From host machine | From container on shared network |
| --- | --- | --- |
| Vault dev | `http://127.0.0.1:8200` | `http://vault:8200` |
| LocalStack | `http://127.0.0.1:4566` | `http://localstack:4566` |
| Java app | IDE or test container. | `http://vault:8200` and `http://localstack:4566` when running in Docker. |

Requirements: Docker/Compose, Vault CLI, AWS CLI, JDK 17+ for Spring Vault 4.1, and a LocalStack version/edition supporting IAM and STS. **Check the version and constraints of your LocalStack edition before running**; some versions require an auth token or alter how services are enabled. For reproducibility, pin verified image tags rather than using `latest`.

Reference Compose template (replace `<PIN>` with verified tags and add any LocalStack credentials per your version's docs):

~~~yaml
services:
  vault:
    image: hashicorp/vault:<PIN>
    command: ["server", "-dev"]
    environment:
      VAULT_DEV_ROOT_TOKEN_ID: "dev-root-lab-only"
      VAULT_DEV_LISTEN_ADDRESS: "0.0.0.0:8200"
    ports:
      - "127.0.0.1:8200:8200"
    cap_add:
      - IPC_LOCK

  localstack:
    image: localstack/localstack:<PIN>
    environment:
      SERVICES: "iam,sts"
      AWS_DEFAULT_REGION: "us-east-1"
    ports:
      - "127.0.0.1:4566:4566"
~~~

Both Compose services share a default network and can resolve hostnames `vault` and `localstack`. If running the app from outside Docker, the STS URI signed must preserve a Host reachable by the Vault server; the simplest setup is running the test app on the same network.

**Security boundaries:** Vault dev mode uses a deterministic test root token, allows HTTP, and stores no durable state. Run only on an isolated test network, never expose public ports, and never use production tokens, CAs, or secrets. All bootstrap commands under the root token must be run by the lab admin—never pass the root token to the app.

## 5. Creating an IAM User in LocalStack and Verifying Identity

From the host once the emulator is up, run the AWS CLI against the **LocalStack endpoint**:

~~~bash
# Default credentials strictly for bootstrapping the emulator.
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export AWS_DEFAULT_REGION=us-east-1

aws --endpoint-url http://127.0.0.1:4566 \
  iam create-user --user-name ci-orders

# Do not print the returned secret key to terminal or CI logs.
umask 077
aws --endpoint-url http://127.0.0.1:4566 \
  iam create-access-key --user-name ci-orders \
  > /tmp/ci-orders-access.json
~~~

The JSON file contains the `AccessKeyId` and `SecretAccessKey` **just created for `ci-orders`**. The test harness must inject this pair into the Java container via secret injection or isolated env, never committing or printing the file. If you keep using the default `test/test` keys, LocalStack may treat requests as the **root identity** instead of the newly created user.

Confirm STS using **that new key pair**:

~~~bash
# Run after the harness loads ci-orders' access keys into the CLI environment.
aws --endpoint-url http://127.0.0.1:4566 \
  sts get-caller-identity \
  --query '{Account:Account,Arn:Arn,UserId:UserId}' \
  --output json
~~~

Illustrative response:

~~~json
{
  "Account": "000000000000",
  "Arn": "arn:aws:iam::000000000000:user/ci-orders",
  "UserId": "<identity-id-from-emulator>"
}
~~~

**Do not guess the ARN.** Bind the Vault role to the *actual* ARN returned by `GetCallerIdentity`. If the response is `arn:aws:iam::000000000000:root`, your credential source is wrong. If the response is an STS assumed-role ARN, understand how Vault canonicalizes it to an IAM role ARN before binding; never replace the whole ARN with a wildcard indiscriminately.

LocalStack returning an ARN does not prove it validates SigV4 like real AWS. Test invalid keys/signatures later to expose emulator limits, then re-verify security against real AWS STS in staging.

## 6. Creating Vault KV v2, Fixtures, and Least-Privilege Policy

Use the Vault CLI from the host in the test environment:

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-root-lab-only

# Engine and dummy data strictly for lab use.
vault secrets enable -path=kv-ci -version=2 kv
vault kv put -mount=kv-ci orders/config \
  service=orders environment=local-lab feature_flag=enabled

# Create another existing fixture to test denial.
vault kv put -mount=kv-ci finance/config \
  service=finance environment=local-lab
~~~

Policy granting `orders` access to read only one path:

~~~hcl
# ci-orders-kv.hcl
path "kv-ci/data/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy:

~~~bash
vault policy write ci-orders-kv ci-orders-kv.hcl
~~~

KV version 2 requires `data/` in the ACL path. On the Java side, however, you will call `opsForKeyValue("kv-ci", KV_2).get("orders/config")`, so do not add `data/` to the argument of `get`.

Do not grant the app `list` across all KV metadata, `create/update/delete` on fixtures, or `sys/mounts` and `auth/*` just to get the lab working. The setup identity is **bootstrap admin**; the Java app identity is **workload**.

## 7. Configuring the AWS IAM Auth Mount in Vault

Enable a dedicated auth mount and point Vault to the emulator via its Docker network hostname:

~~~bash
vault auth enable -path=aws-ci aws

vault write auth/aws-ci/config/client \
  sts_endpoint="http://localstack:4566" \
  sts_region="us-east-1" \
  iam_endpoint="http://localstack:4566" \
  iam_server_id_header_value="vault-ci.internal"
~~~

| Parameter | Role |
| --- | --- |
| `sts_endpoint` | STS endpoint to which the **Vault server** forwards the signed `GetCallerIdentity`. |
| `sts_region` | Region of the custom STS endpoint; must align with the SigV4 signature. |
| `iam_endpoint` | Emulated IAM endpoint if Vault needs to query IAM metadata/Unique IDs. |
| `iam_server_id_header_value` | Requires the client to sign an anti-replay header equal to `vault-ci.internal`. |

Create the role bound to the exact IAM user ARN verified in step 5:

~~~bash
vault write auth/aws-ci/role/ci-orders-role \
  auth_type=iam \
  bound_iam_principal_arn="arn:aws:iam::000000000000:user/ci-orders" \
  resolve_aws_unique_ids=false \
  token_policies="ci-orders-kv" \
  token_ttl="10m" \
  token_max_ttl="30m"
~~~

**In the lab only**, `resolve_aws_unique_ids=false` reduces dependency on IAM `GetUser/GetRole` calls that an emulator may not fully implement. In production, resolving AWS principals to Unique IDs (defaulting to true in many cases) protects against **deleting and recreating an IAM user/role with the same name**; keep it enabled and configure valid IAM permissions.

Do not change `bound_iam_principal_arn` to `arn:aws:iam::000000000000:*` if login fails. A wildcard lets multiple identities log in, rendering negative tests meaningless. Do not disable server ID verification just to bypass a mismatch error either; inspect Signed Host, region, headers, and endpoints first.

### 7.1. Checking Role and Policy Boundaries

After a successful login, Vault issues a short-lived token with the role's policies; the role authenticates **who** the AWS principal is, while the Vault policy defines **what the token can do**. The app's token can only read `kv-ci/data/orders/config`—it cannot read `finance/config`, mint admin tokens, edit auth roles, or enable secrets engines.

Run `vault token capabilities` using the **workload token** to observe application permissions; running it with the bootstrap root token only shows root's permissions.

## 8. Integrating Spring Vault 4.1+ with AWS SDK v2

The example below uses `VaultClient` and `AwsIamAuthentication` in Spring Vault 4.1+, along with `AwsCredentialsProvider` from AWS SDK for Java v2. Spring Vault 3.x differs in constructors and older examples use AWS SDK v1; never mix `com.amazonaws.auth.BasicAWSCredentials` with `software.amazon.awssdk.auth.credentials.AwsBasicCredentials`.

Logical dependencies:

~~~text
org.springframework.vault:spring-vault-core
software.amazon.awssdk:auth
software.amazon.awssdk:regions
org.springframework:spring-context
org.springframework:spring-web
org.springframework.boot:spring-boot-starter-test  (if using Boot test)
~~~

Pin Spring Vault/Spring Boot/Framework and AWS SDK versions according to a supported BOM/matrix. Inside the Java container, supply these environment variables:

~~~text
LAB_VAULT_URL=http://vault:8200
LAB_STS_URL=http://localstack:4566
AWS_ACCESS_KEY_ID=<ci-orders AccessKeyId>
AWS_SECRET_ACCESS_KEY=<ci-orders SecretAccessKey>
AWS_REGION=us-east-1
~~~

These are **placeholders**, not credentials to commit into config files. When running inside a container, both `vault` and `localstack` must resolve on the same network. If running from the host, changing the URL can cause the signed Host and Vault's outbound route to diverge; re-verify signatures rather than swapping `localhost` blindly.

### 8.1. JavaConfig with Cloud IAM Workload Authentication

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AwsIamAuthentication;
import org.springframework.vault.authentication.AwsIamAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

import software.amazon.awssdk.auth.credentials.EnvironmentVariableCredentialsProvider;
import software.amazon.awssdk.regions.Region;

@Configuration(proxyBeanMethods = false)
public class AwsIamVaultLabConfiguration {

    @Bean
    VaultClient vaultClient(
            @Value("${LAB_VAULT_URL}") URI vaultUrl) {
        return VaultClient.create(VaultEndpoint.from(vaultUrl));
    }

    @Bean
    ClientAuthentication awsIamAuthentication(
            VaultClient client,
            @Value("${LAB_STS_URL}") URI stsUrl) {

        AwsIamAuthenticationOptions options =
                AwsIamAuthenticationOptions.builder()
                        .path("aws-ci")
                        .role("ci-orders-role")
                        .region(Region.US_EAST_1)
                        .endpointUri(stsUrl)
                        .serverId("vault-ci.internal")
                        .credentialsProvider(
                                EnvironmentVariableCredentialsProvider.create())
                        .build();

        return new AwsIamAuthentication(options, client);
    }

    @Bean
    VaultOperations vaultOperations(
            VaultClient client, ClientAuthentication authentication) {
        return new VaultTemplate(client, authentication);
    }
}
~~~

Spring Vault's `endpointUri` determines the STS URL **signed by Java**; Vault's `sts_endpoint` determines the STS target **Vault uses for verification**. This lab intentionally sets both to `http://localstack:4566`. `serverId("vault-ci.internal")` matches `iam_server_id_header_value` in Vault's config.

`EnvironmentVariableCredentialsProvider` reads credentials strictly from environment variables, which suits the lab and avoids hitting unintended metadata endpoints. **Production should use a workload-appropriate provider chain** (instance profile, ECS task role, Lambda role, or web identity) with automatically refreshed temporary credentials—never long-lived static IAM access keys as in the lab.

`VaultTemplate` wired with `ClientAuthentication` uses the token obtained from AWS IAM login. Check token/session lifecycle management for your library version; for long-lived applications, use a session manager supporting renewal/re-login or appropriate auto-configuration instead of caching a token forever.

### 8.2. Using VaultOperations to Read KV v2 After Login

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrdersVaultSettings {

    private final VaultOperations vault;

    public OrdersVaultSettings(VaultOperations vault) {
        this.vault = vault;
    }

    public Map<String, Object> load() {
        VaultResponse response = vault.opsForKeyValue(
                "kv-ci", KeyValueBackend.KV_2).get("orders/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing orders KV configuration");
        }

        return Map.copyOf(response.getData());
    }
}
~~~

This method uses the **Vault token** granted with the AWS IAM login's policy. It does not send AWS access keys to read KV. Reading logical path `orders/config` maps to the underlying `GET /v1/kv-ci/data/orders/config` call.

If Spring Cloud Vault auto-configuration also creates another `VaultOperations` bean using a static token, verify which bean/identity is actually injected; a test succeeding with a leftover root token does not prove IAM auth worked.
## 9. Integration Testing: Proving Correct IAM Identity and Vault ACLs

A valid test suite must verify **two separate boundaries**:

- **Authentication:** Can the AWS credentials produce a signed `GetCallerIdentity`, and does Vault AWS auth issue a token for the expected role?
- **Authorization:** Can that token read the allowed KV path while being **denied access** to another existing secret?

Never use a root token, bootstrap token, or mocked `VaultOperations` to claim "IAM auth worked." Mocks are great for unit tests, but they do not prove Vault called STS or enforced real ACLs.

### 9.1. Positive Test with Fixture

When using Spring Boot Test with the JavaConfig from section 8:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AwsIamVaultIntegrationIT {

    @Autowired
    OrdersVaultSettings settings;

    @Test
    void loginAsIamUserAndReadAllowedKvSecret() {
        Map<String, Object> config = settings.load();

        assertNotNull(config);
        assertEquals("orders", config.get("service"));
        assertEquals("local-lab", config.get("environment"));
        assertEquals("enabled", config.get("feature_flag"));
    }
}
~~~

This test passes reliably only when the harness ensures:

1. `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` belong to `ci-orders`, not LocalStack bootstrap keys.
2. `VaultOperations` is backed by `AwsIamAuthentication`, not `TokenAuthentication` with a root token.
3. `kv-ci` is KV v2, and fixtures were pre-created by the admin.
4. LocalStack STS returns the expected ARN and the Vault role binds to that ARN.
5. Response matches the expected dummy values, with no access to unrelated secrets.

### 9.2. Negative Test: Denied Reading Out-of-Policy Secret

Fixture `finance/config` exists, while policy `ci-orders-kv` allows reading only `orders/config`. A simple test:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

@SpringBootTest
class AwsIamVaultNegativeIT {

    @Autowired
    VaultOperations vault;

    @Test
    void iamWorkloadCannotReadFinanceSecret() {
        assertThrows(VaultException.class, () ->
                vault.opsForKeyValue("kv-ci", KeyValueBackend.KV_2)
                        .get("finance/config"));
    }
}
~~~

**`assertThrows` alone is not enough to sign off on authorization.** Timeouts, missing mounts, or a sealed server also throw exceptions. In real tests, assert the HTTP status/exception type for **permission denied** matching your Spring Vault version (typically 403) and verify the `finance/config` fixture was seeded during bootstrap. If the emulator/Vault suffers a network error, the negative test must FAIL because it did not prove ACL enforcement.

### 9.3. Negative Tests for Principal, Signature, and Server ID

| Scenario | How to trigger failure in test Vault | Expected outcome |
| --- | --- | --- |
| Wrong principal | Supply keys causing STS to return an IAM principal other than `ci-orders`. | Vault rejects role `ci-orders-role`. |
| Wrong role binding | Bind role to an ARN not matching the actual principal. | Login fails; no fallback to root. |
| Wrong client server ID | Change `serverId` while keeping `iam_server_id_header_value` fixed. | Invalid header → rejected by Vault. |
| Tampered signed request | Alter Host/region/body after signing or use wrong secret key. | Must be rejected by real AWS STS; record LocalStack outcome separately due to emulator limits. |
| STS unreachable | Block network between **Vault container** and LocalStack. | Vault cannot verify caller; login fails cleanly. |
| Vault unreachable | Block network between **Java** and Vault. | Cannot log in; bounded retry/backoff, never switches to root token. |
| Vault token expired | Shorten lab TTL or revoke token as admin. | Stops using old token; re-logs in per policy when reachable. |
| Read out-of-policy path | `finance/config` exists. | Properly issued IAM token is still denied by Vault ACL. |

If LocalStack accepts a **tampered** signed request, record the finding as **EMULATOR_SECURITY_LIMITATION**, not as verified AWS anti-forgery behavior. Cases proving actual signature checks must run against real AWS STS in staging with approved permissions.

### 9.4. Do Not Equate Identity Failures with Policy Failures

Failures can happen at four stages:

~~~text
AWS credentials provider
   │  wrong access key / region / expired temporary credentials
   ▼
SigV4 request + STS verification
   │  wrong signed Host / signature / server ID / emulator limitation
   ▼
Vault AWS auth role binding
   │  principal ARN differs from bound ARN, wrong policy mapping
   ▼
Vault token + KV operations
      missing read capability on kv-ci/data/orders/config
~~~

A successful STS login followed by a KV 403 is **typically a Vault authorization error**, not evidence that IAM login failed. Conversely, broadening `ci-orders-kv` will never fix a broken SigV4 signature or wrong IAM principal.

## 10. Notes on Token Lifecycle and Credential Rotation

The AWS credentials used to sign login requests have a **different lifecycle** from the Vault token. In production, apps on EC2/ECS/Lambda or equivalent platforms receive temporary credentials and session tokens from a cloud credentials provider. These must refresh ahead of the next AWS IAM login.

A Vault token carries `token_ttl`/`token_max_ttl` from the Vault auth role and is subject to revocation and policy limits. A 10-minute token may be renewable or require re-login depending on token type, auth method, and configuration. Spring Vault provides session managers to handle token lifecycle; never call `authentication.login()` once and cache that static token string for days.

In the Java example:

- `EnvironmentVariableCredentialsProvider` suits only the **lab** using a test IAM user key pair; it does not query AWS workload metadata for fresh temporary credentials.
- For production, choose the AWS SDK-supported credential provider chain for your workload type so credentials refresh when the instance role or STS session rotates.
- If using `LifecycleAwareSessionManager`, configure and manage scheduler/lifecycle beans appropriately for your Spring Vault version, or use Spring Cloud Vault auto-configuration where suitable.
- When Vault is unreachable, never treat a token TTL as frozen. Once a token expires, the app must fail closed for operations requiring Vault.
- For static KV, renewing a Vault token **does not** automatically refresh a secret already cached in the application.
- With dynamic DB secrets, manage the **DB credential lease TTL** independently of the Vault token and refresh connection pools upon rotation.
- If using Transit encrypt/decrypt, those operations execute inside Vault; never export Transit keys locally to keep running while Vault is disconnected.

### 10.1. Separating Readiness from Liveness

An application remains "alive" during a transient Vault outage, even though it may lack valid credentials to handle business requests. Liveness checks the process; readiness checks whether Vault-dependent features hold a valid token/secret and consumers received valid config.

Do not let every Pod restart continuously over transient STS errors. Use backoff/jitter, timeouts, alerting, and degraded readiness instead of a re-login storm. Never infinitely retry calls that mint dynamic credentials, issue PKI certificates, or rotate Transit keys, as timeouts can occur after the server already executed the mutation.

## 11. Extending the Lab to Transit and PKI Without Loosening Default Policies

Once AWS IAM login and KV reads are verified, you can extend permissions *in separate test suites* without piling every permission onto `ci-orders-role`.

| Extension | Appropriate capability | What to verify |
| --- | --- | --- |
| Transit encrypt-only | `update` on `transit-ci/encrypt/orders-key`. | Can encrypt; cannot decrypt or export key. |
| Transit encrypt/decrypt | `update` on `encrypt` and `decrypt` for the test key. | Round-trip with context/algorithm matching key type. |
| PKI issue | `update` on `pki-ci/issue/orders-client`. | Issues only for permitted role, SANs, and TTL. |
| Dynamic database credentials | `read` on `database-ci/creds/orders-readonly`. | Leased credential, minimal DB privileges, cleanup/revoke. |

Encrypt-only Transit policy:

~~~hcl
path "transit-ci/encrypt/orders-key" {
  capabilities = ["update"]
}
~~~

PKI issue policy scoped to a dedicated role:

~~~hcl
path "pki-ci/issue/orders-client" {
  capabilities = ["update"]
}
~~~

Mounts, keys, CAs, and roles must be created by an admin in the **test Vault**. The app must have no administrative privileges over issuers or Transit key configuration. Never grant PKI or Transit permissions simply because cloud IAM login succeeded.

**Separate authentication from authorization:** AWS roles/STS verify the caller, the Vault role mints the token, and policies govern operations. A role that logs in successfully yet can only read one KV entry is the exact outcome of proper least-privilege design.

## 12. LocalStack Lab Is Not Equivalent to AWS Production

| Evaluation aspect | Vault + LocalStack | Real AWS STS + Staging Vault |
| --- | --- | --- |
| Java builds SigV4 request | Tests credentials provider, STS URI, and region setup. | Verified against real AWS SDK and STS endpoint. |
| GetCallerIdentity | Emulator can return an ARN for Vault role matching. | STS confirms identity from real AWS credentials. |
| Invalid signature rejected | **Not guaranteed by default**; depends on emulator. | Must be rejected per AWS STS SigV4 contract. |
| Role ARN and Unique ID | May use `resolve_aws_unique_ids=false` in lab. | Prefer true/identity bindings per Vault guidance and IAM permissions. |
| Credential source | Test IAM user/keys in emulator. | Instance profile, task role, Lambda role, web identity, or proper provider chain. |
| Vault ACLs and KV | Tests real read/deny paths against test Vault. | Must re-verify using staging Vault token for the actual workload. |
| Anti-replay server ID | Verifies header wiring; enforcement depends on emulator. | Verify signed header against real STS and standard Vault config. |
| IAM role rotation | Emulator does not guarantee all AWS policies. | Verify role/session lifecycle, trust policy, permissions, and audience. |
| Verdict | **FUNCTIONAL_LAB_PASS**, or FAIL/UNKNOWN. | Mark **CLOUD_AUTH_VERIFIED** only after real verification. |

When promoting to production, never leave `sts_endpoint=http://localstack:4566`, test access keys, or `resolve_aws_unique_ids=false` in place simply because the lab passed. Production requires TLS, DNS, organization-approved AWS STS/IAM endpoints, exact role ARNs, environment-specific signed server IDs, and workload identities free of long-lived static secrets.

## 13. Monitoring and Error Handling

| Symptom | Likely cause | Action |
| --- | --- | --- |
| STS returns `root` instead of `ci-orders` | Provider picked up default `test/test` keys. | Check `GetCallerIdentity` with app keys; never bind Vault role to root. |
| Vault cannot reach LocalStack | `sts_endpoint` uses `localhost` inside Vault container, or Docker DNS failed. | Use service name `localstack` on the shared network and verify region/URI. |
| App cannot reach Vault | Wrong `LAB_VAULT_URL`, container DNS/TLS/port issue. | Check network, TLS, and server health without logging tokens. |
| Login fails due to server ID | Signed header differs from `iam_server_id_header_value`. | Align client `serverId` with Vault config; do not disable the check. |
| Login `400`/`403` | IAM ARN mismatches role binding, bad SigV4 body/headers, missing role/mount. | Inspect STS principal, signed method/path, and Vault auth role. |
| Login OK, KV `403` | ACL lacks `read` on KV v2 `data/` path. | Check active policies and Vault token identity. |
| KV `404` | Fixture/mount missing or KV v1/v2 mismatch. | Run `vault secrets list -detailed` and verify path. |
| Java fails to compile | Spring Vault 3.x mismatch or missing AWS SDK v2 dependency. | Check dependency tree and version-specific Javadoc. |
| Token expired | Session manager failed to renew/re-login or AWS provider lacks valid credentials. | Monitor TTLs, auth errors, and rotation. |
| Tampered signature test still passes | Emulator does not enforce AWS-equivalent signature checks. | Record limitation and re-test against real STS. |
| Slow requests/`429`/`5xx` | Overloaded Vault/STS emulator, network, or HA failover. | Backoff, rate limiting, timeouts; never retry infinitely. |

Metrics should track login success/failure by error class, STS/Vault latency, re-login counts, token age, and KV read denials. Never place AWS secret keys, Vault tokens, signed `iam_request_headers`, plaintext KV values, PKI keys, or wrapping tokens into logs, traces, or metric labels.

Never enable full HTTP wire logging when debugging IAM logins: request headers and bodies contain signatures and sensitive material that could be replayed within the validity window if anti-replay controls are weak.

## 14. End-to-End Practice Checklist

~~~text
PREPARE
  [ ] Pin Vault/LocalStack/Spring Vault/AWS SDK/JDK versions
  [ ] Dev Vault + LocalStack IAM/STS in an isolated Docker network
  [ ] Test IAM user ci-orders and dedicated test AccessKeyId/SecretAccessKey
  [ ] AWS CLI GetCallerIdentity returns the user ARN, not root

PROVISION VAULT (lab admin only)
  [ ] KV v2 kv-ci and fixtures orders/config, finance/config
  [ ] Policy ci-orders-kv read-only on kv-ci/data/orders/config
  [ ] AWS auth at aws-ci, configured STS endpoint, region, server ID
  [ ] IAM role bound to exact ARN, short Vault token TTL

RUN JAVA
  [ ] AwsIamAuthenticationOptions has right role, path, region, STS URI
  [ ] serverId matches Vault setting, signed Host is consistent
  [ ] AWS SDK v2 provider reads test IAM user credentials
  [ ] VaultTemplate/Operations uses IAM login, never root token

ASSERT
  [ ] Positive read of orders/config succeeds
  [ ] Negative read of finance/config returns permission denied
  [ ] Wrong principal, wrong role, wrong server ID are rejected
  [ ] STS/network failure does not fall back to elevated privileges
  [ ] Explicitly note which signature tests the emulator does not enforce

CLEANUP
  [ ] Revoke test Vault tokens/leases and remove test data/policies as appropriate
  [ ] Delete IAM access keys before deleting the emulator IAM user
  [ ] Tear down test containers/volumes and remove temp credential files
  [ ] Verify no secrets remain in logs or CI artifacts
~~~

### 14.1. Resource Cleanup

If each CI job spins up a dedicated Vault dev container and LocalStack stack, destroying them after the run simplifies cleanup. On shared staging, delete only the roles, policies, paths, and run-IDs belonging to your suite—never delete mounts shared by other tests.

When deleting an IAM user, deactivate/delete its access keys first. Deleting the temporary JSON file on the host does not revoke keys inside the IAM provider. For KV v2, deleting metadata destroys all versions—use it only on test fixtures owned by the current run.

Never leave AWS credentials in GitHub Actions/Jenkins output, Gradle/Maven build logs, test snapshots, exceptions, or container images.

## 15. Advanced Exercises and Acceptance Criteria

### 15.1. Mandatory Tasks

1. Spin up dev Vault and an IAM/STS emulator on a pinned-version isolated network.
2. Create a test IAM user, mint new access keys, and verify the ARN with `GetCallerIdentity`.
3. Configure Vault `aws-ci` with server ID and STS URI; bind the role strictly to the test user's ARN.
4. Write KV v2 fixtures `orders/config` and `finance/config`, attaching a policy to read only one key.
5. Configure Spring Vault `AwsIamAuthentication` with `VaultClient`, signing STS requests via an AWS SDK v2 provider.
6. Run positive KV read, negative ACL read, and at least one negative auth case.
7. Test network/STS errors and emulator limits; never widen policies just to force tests to pass.
8. Write a report listing dependency versions, ARN, auth path, role, policy, pass/fail outcomes, and cleanup proof.

### 15.2. Extension Exercises

- Switch the lab IAM user to STS assumed-role credentials if supported by your LocalStack version; compare assumed-role ARNs against canonical IAM role ARNs.
- Wire `LifecycleAwareSessionManager` and simulate token TTL expiration while Vault is unreachable; verify readiness and fail-closed behavior.
- Use an encrypt-only Transit policy and confirm encryption succeeds while decryption and key export are denied.
- Create a dedicated PKI role in test Vault, issue a leaf certificate with an allowed SAN, and verify out-of-policy SANs are rejected.
- Use Testcontainers to spin up an ephemeral environment per CI run and revoke leases, tokens, certificates, and keys during teardown.

### 15.3. Acceptance Rubric

| Criterion | PASS evidence |
| --- | --- |
| Accurate IAM identity | STS returns the `ci-orders` ARN from dedicated credentials, not root. |
| AWS IAM login | Vault matches principal to role and issues a short-TTL token. |
| Signed server ID | Vault and Java both enforce `vault-ci.internal`; mismatch is rejected in tests. |
| Vault ACL | `orders/config` succeeds, while existing `finance/config` is denied. |
| Spring Vault wiring | `VaultTemplate`/`VaultOperations` uses workload auth, not a root token. |
| Resilience | STS/Vault failures and token expiration are classified with bounded retries. |
| Emulator limitations | Signature/IAM Unique ID guarantees are not claimed beyond emulator capability. |
| Cleanup | No production AWS/Vault credentials used, and test resources are revoked/cleaned. |

If an emulator does not support STS signed requests or proper principal mapping, **do not replace the Vault role binding with a wildcard**. Mark cloud auth as `PARTIAL/UNKNOWN`, retain the independently verified KV/policy tests, and verify IAM login against real AWS staging prior to rollout.

## 16. Self-Assessment Questions

1. Why are AWS access keys and a Vault token two distinct credentials?
2. What does Vault use `STS GetCallerIdentity` to verify?
3. Why does STS returning a root ARN render the test meaningless?
4. How does `AwsIamAuthenticationOptions.endpointUri` differ from `auth/aws-ci/config/client sts_endpoint`?
5. How do Signed Host, SigV4 region, and `X-Vault-AWS-IAM-Server-ID` relate?
6. Why is `resolve_aws_unique_ids=false` acceptable only to work around lab emulator limits?
7. Which HTTP/ACL path corresponds to KV v2 `get("orders/config")`?
8. Why is a successful Vault login followed by a KV 403 not necessarily an AWS authentication error?
9. Why is a LocalStack test insufficient to prove AWS SigV4 anti-forgery enforcement?
10. How does a Vault token's TTL differ from AWS temporary credentials expiration?
11. If a role binds an account-wide wildcard ARN, are negative auth tests still meaningful?
12. When moving from a lab IAM user to a real EC2/ECS/EKS role, which credentials provider changes and what trust settings must be checked?
13. Which fields can leak credentials if HTTP wire logging is enabled?
14. When should you fail closed rather than relying on a stale KV snapshot?
15. Why should Transit/PKI permissions never be granted by default to every cloud auth role?

## References

- [HashiCorp Vault — AWS auth method](https://developer.hashicorp.com/vault/docs/auth/aws)
- [HashiCorp Vault — AWS auth HTTP API: STS endpoint, server ID, role](https://developer.hashicorp.com/vault/api-docs/auth/aws)
- [Spring Vault — Authentication Methods, AWS IAM](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault 4.1 — AwsIamAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthentication.html)
- [Spring Vault 4.1 — AwsIamAuthenticationOptions.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html)
- [Spring Vault 4.1 — VaultClient](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html)
- [Spring Vault 4.1 — VaultTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault 4.1 — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [AWS — STS GetCallerIdentity API](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html)
- [LocalStack — IAM service](https://docs.localstack.cloud/aws/services/iam/)
- [LocalStack — STS service](https://docs.localstack.cloud/aws/services/sts/)
- [HashiCorp Vault — KV v2 engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
