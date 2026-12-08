# RAM roles for ECS and workload identity on ACK

An application running on Alibaba Cloud often needs to call APIs of other services: a backend on **Elastic Compute Service (ECS)** reads config files from **Object Storage Service (OSS)**, a background job queries resource information, or a **Pod in Container Service for Kubernetes (ACK)** writes results to a dedicated bucket. If long-term AccessKeys are placed in source code, environment variables, or Kubernetes Secrets, a leaked key allows unauthorized parties to exercise the application's permissions until the key is revoked.

**RAM roles** and **Security Token Service (STS)** solve workload identity needs by issuing **temporary, permission-scoped** credentials. On ECS, workloads typically inherit identity from an *instance RAM role* attached to the machine. On ACK, **RAM Roles for Service Accounts (RRSA)** allows a Pod to use a **Kubernetes ServiceAccount** and **OIDC** to obtain a dedicated RAM role, isolating Pod permissions from node permissions.

This lesson belongs to the **RAM Identity and Access Management** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, where learners build and operate Alibaba Cloud applications from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, monitoring, and cost control. The practical focus is designing identities for two workloads reading an OSS data area with **least privilege**, verifiable and traceable.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **RAM user**, **RAM role**, **trust policy**, **permission policy**, **STS session**, and **Kubernetes ServiceAccount**.
2. Create a RAM role trusted by ECS, attach the role to an instance, and configure SDK/CLI to use temporary credentials.
3. Explain why an ECS node's role does not meet identity isolation requirements across multiple Pods on ACK.
4. Design **RRSA** with the cluster's OIDC provider, RAM role, `oidc:sub` condition, ServiceAccount, and webhook (or manual token projection).
5. Verify the actual identity calling APIs, test both allowed and denied permissions, and diagnose common IAM/RRSA errors.
6. Apply least privilege, mitigate metadata/STS token exposure risks, audit with ActionTrail, and assess operational impacts.

## 2. RAM roles, STS, and permission boundaries

### 2.1. RAM users vs. RAM roles

**Resource Access Management (RAM)** manages identities and resource access permissions on Alibaba Cloud. A RAM user can hold long-term login credentials or AccessKeys to call APIs per granted permissions. A **RAM role** has no fixed password or long-term AccessKey; when a **trusted** principal assumes the role, STS issues temporary credentials.

| Component | Role | Example |
|---|---|---|
| **RAM user** | User/program identity, can hold long-term credentials | Lab resource operator |
| **RAM role** | Permission-bearing identity assumed by trusted principals | `ecs-oss-read-role`, `ack-orders-oss-role` |
| **Trust policy** | Determines *who or what entity can assume the role*, with conditions | Only the ECS service, or OIDC token of a specific ServiceAccount |
| **Permission policy** | Determines *which actions the role can perform on which resources* | `oss:GetObject` within an object prefix |
| **STS temporary credentials** | Temporary AccessKey ID, AccessKey Secret, and SecurityToken with expiration | Application API session |
| **ARN** | Alibaba Cloud resource identifier | `acs:ram::1234567890123456:role/ack-orders-oss-role` |

A successful request requires **both control layers**: the workload is genuinely permitted to assume the role, **and** the role has permission to call the API on the target resource (plus any other effective constraints like bucket policies, explicit denies, and access conditions).

**Two policies answer two different questions:**

- **Trust policy:** "Which ECS service or ServiceAccount can receive this role?"
- **Permission policy:** "After receiving the role, what is the application allowed to do?"

Never change a trust policy to wildcard permissions to "fix" an OSS call error, and never expand OSS permissions to solve an `AssumeRoleWithOIDC` error. The two errors occur at different layers.

### 2.2. Temporary credential flow

~~~mermaid
flowchart LR
    A["Workload on ECS / ACK"] --> B["Environment identity mechanism"]
    B --> C["RAM trust policy / STS"]
    C --> D["Temporary STS credentials"]
    D --> E["SDK / CLI signs OpenAPI request"]
    E --> F{"Permission check"}
    F -->|Allowed| G["OSS / ECS / RDS ..."]
    F -->|Denied| H["AccessDenied"]
~~~

Temporary credentials remain **secrets** while valid. Never put them in logs, source code, error responses returned to clients, chat, or repositories. A key security advantage is that **workloads can automatically obtain and refresh credentials**, rather than humans storing or rotating a long-term AccessKey.

### 2.3. Workload identity differs from Kubernetes API permissions

A Kubernetes ServiceAccount represents the identity of Pod processes **inside the cluster**. Permissions to read/write Pods, Secrets, or Deployments on the Kubernetes API are controlled via **Kubernetes RBAC**. RRSA uses the ServiceAccount's token as proof to **federate to a RAM role**, where Alibaba Cloud API access permissions are decided by RAM.

| Question | Decision layer |
|---|---|
| Can a Pod call the Kubernetes API to list Secrets? | Kubernetes RBAC |
| Can a Pod assume a RAM role? | OIDC provider + RAM trust policy |
| After assuming the role, can the Pod read `oss://app-data/readonly/report.json`? | RAM permission policy and related OSS policies |
| Can an engineer create or update an ACK cluster? | RAM for ACK management APIs, plus required Kubernetes permissions |

Do not equate "ServiceAccount has a ClusterRole" with "ServiceAccount has OSS permissions." Those two permission types belong to different systems and must be granted separately.

## 3. ECS instance RAM role: identity for applications on servers

### 3.1. How it works

An **instance RAM role** is a role that the **ECS service** is trusted to provide to an instance. When an application on ECS needs to call Alibaba Cloud APIs, the Credentials library can access the machine's **Instance Metadata Service (IMDS)** to retrieve STS credentials for the attached role, then use them to sign API requests.

~~~mermaid
sequenceDiagram
    participant App as Application on ECS
    participant SDK as SDK/Credentials
    participant IMDS as ECS IMDS
    participant API as OSS OpenAPI
    App->>SDK: Read object
    SDK->>IMDS: Request credentials for instance role
    IMDS-->>SDK: Temporary STS credentials
    SDK->>API: GetObject (signed request)
    API-->>App: Data or permission error
    Note over SDK,IMDS: SDK can auto-refresh when credentials near expiry
~~~

**Design limitation to plan ahead for:** an ECS instance can have only **one instance RAM role** attached at a time. If multiple processes on the same machine need different permissions, they may inadvertently share the instance's permission scope. Therefore, separate applications with differing trust boundaries onto suitable instances or execution environments, and avoid bundling overly broad permissions just to "make it work."

### 3.2. Designing a trust policy for ECS

In the RAM Console, create a role with **Trusted Entity / Principal Type = Cloud Service** and select **ECS**. The equivalent trust policy has the structure:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

This **allows the ECS service to assume the role**. It **does not grant OSS access permissions by itself**. A separate permission policy must be attached to the role, such as the specific object read-only policy in the next section.

### 3.3. Minimal permission policy for the OSS example

Suppose the workload may only download files from the `readonly/` prefix of bucket `app-data-example`; the illustrative policy is:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:app-data-example/readonly/*"
      ]
    }
  ]
}
~~~

This policy does not allow the application to delete objects, write new objects, or automatically list the entire bucket. If the application needs to call another API such as listing objects, evaluate and grant exact permissions for that API. `app-data-example` is a **fictional name**; replace it with a real bucket managed by the lab environment and check the Resource ARN pattern in current OSS authorization documentation.

**Prefix-based reads** help shrink risk scope: a report-processing application receives access only to `readonly/*`, never accessing `private/*`. For other services such as RDS, IAM permissions for **management OpenAPIs** do not automatically replace database user accounts and SQL privileges.

### 3.4. Console setup steps

1. Prepare an ECS instance in an authorized lab account/region, e.g., Singapore (`ap-southeast-1`). Reuse existing resources if possible to avoid incurring new charges.
2. In **RAM → Identities → Roles**, create a role with ECS as principal and give it a clear name: `ecs-oss-read-role`.
3. Create or use a permission policy restricting exact `oss:GetObject` actions and the required bucket/prefix.
4. Attach the **permission policy** to the role; verify the role trusts `ecs.aliyuncs.com`.
5. Open **ECS → Instances**, select the right region, select the instance, and use **Instance Settings → Attach/Detach RAM Role** (menu names may vary across Console versions).
6. Select `ecs-oss-read-role` and confirm. Ensure the operator has permissions to manage/attach roles and **`ram:PassRole`** per documentation.
7. Verify the application can retrieve credentials and invoke a **read-only** API. Simultaneously verify an operation **outside** allowed permissions is denied.

**Note:** the permissions of the person **attaching a role to ECS** and the permissions the **workload receives after the role is attached** are two distinct permission sets. Do not broadly grant `ram:PassRole` or role-creation permissions to an application that only needs to read OSS.

### 3.5. Using Alibaba Cloud CLI directly on ECS

With Alibaba Cloud CLI **3.3.0 or later** running on an ECS instance with an attached role, configure a profile using the `EcsRamRole` mechanism:

~~~bash
# Run on ECS, not on a laptop outside ECS
aliyun version
aliyun configure --mode EcsRamRole --profile EcsOssRead

# Enter the attached role name and region at prompts.
# Verify the identity currently in use
aliyun sts get-caller-identity
~~~

Expected output includes `IdentityType` indicating assumed role and `Arn` containing `assumed-role/ecs-oss-read-role/...`. Role name, region, and profile must match the environment. `sts get-caller-identity` is useful to confirm **identity**, though it does not prove the role has all required permissions: the corresponding OSS API must still be tested.

**Do not use `EcsRamRole` on a personal laptop** and expect to find ECS metadata. This mechanism must run in an instance environment supporting IMDS.

### 3.6. Integrating the SDK for automatic credential refresh

Python example using the official Credentials library, **explicitly** configuring the ECS credential type. This snippet demonstrates creating a credential client; to call OSS, use the corresponding OSS client with the same credential provider.

~~~bash
python -m pip install alibabacloud_credentials
~~~

~~~python
from alibabacloud_credentials.client import Client as CredentialsClient
from alibabacloud_credentials.models import Config as CredentialConfig

credentials = CredentialsClient(
    CredentialConfig(
        type="ecs_ram_role",
        role_name="ecs-oss-read-role",
        disable_imds_v1=True,
    )
)

# Pass "credentials" into the service's OpenAPI client config.
# Do not print credentials.get_credential() to console/logs.
~~~

`disable_imds_v1=True` requires the library to use the token-based metadata mode (security hardening) rather than falling back to tokenless IMDS. Use a library version supporting this mode, and check compatibility with the ECS instance's current metadata settings.

Appropriate SDKs typically auto-refresh credential sessions. Long-running applications should test behavior upon token expiration, STS/IMDS latency, restarts, or when roles/policies change.

## 4. Protecting ECS metadata and limits of instance identity

The ECS metadata endpoint resides at internal address `100.100.100.200`. The endpoint provides instance information and, when a role is attached, can issue STS credentials. It is intended solely for authorized processes inside the instance environment. Never expose this endpoint to application users or proxy it through a public API.

**SSRF (Server-Side Request Forgery)** is a prominent risk: if an application accepts user-submitted URLs and fetches them itself, an attacker may attempt to direct the application to the metadata endpoint, exposing credentials.

Alibaba Cloud supports **IMDS security hardening mode**: clients first obtain a metadata token via a PUT request, then pass that token in subsequent GET requests. When configured properly, only this method is supported, mitigating unauthorized metadata access risks.

Coordinated controls needed:

- Enable metadata **security hardening** mode and require clients/SDKs not to fall back to legacy IMDS, after verifying compatibility.
- Do not let applications freely call internal URLs supplied by external users; restrict HTTP egress and validate inputs.
- Never log or dump responses containing `AccessKeySecret` or `SecurityToken`. Even temporary STS credentials can be abused before expiration.
- Restrict the instance role's permissions; consider isolating critical applications onto separate instances/Pods with dedicated identities.
- Use ActionTrail to inspect APIs invoked by assumed roles and periodically review permissions, access sources, and role changes.

Metadata can be tested using commands from ECS documentation, but **never print STS credential responses in assignment logs, shared screens, or pipelines**. In practice, prefer checking identity via `GetCallerIdentity` and read-only API results.

## 5. Why does ACK need Pod-level identity?

An ACK node deployed on ECS can also have an instance RAM role. If Pods rely solely on the node's metadata credentials, multiple Pods share the node's permissions: a service reading public data could inherit OSS or ECS management permissions intended for another process.

Suppose a cluster runs three workloads:

| Workload | Need | Reasonable cloud permissions |
|---|---|---|
| `orders-api` | Read order configurations | `oss:GetObject` on `app-config/orders/*` |
| `invoice-worker` | Write invoices | `oss:PutObject` on `billing/invoices/*` |
| `metrics-agent` | Send/read monitoring data | Dedicated permissions for the observability service used |

Attaching all of the above to a single **node role** and letting all three Pods use it widens exposure. The proper approach in ACK is **RRSA**: using a workload-specific ServiceAccount linked to a RAM role carrying the corresponding permission policy.

### Three easily confused concepts

1. **ECS instance RAM role**: identity of the **machine/node** via IMDS.
2. **Kubernetes ServiceAccount**: identity of the **Pod toward the Kubernetes cluster**.
3. **RRSA-linked RAM role**: **Alibaba Cloud OpenAPI identity of the Pod**, granted via OIDC federation and STS.

A Pod can hold both a Kubernetes token for the API server and a separate OIDC token for calling STS. The OIDC token's **audience**, **issuer**, and **subject** must match the trust policy. A token intended for the Kubernetes API is not automatically suitable for STS.

## 6. RRSA on ACK: OIDC federation flow

**RAM Roles for Service Accounts (RRSA)** supports the Workload Identity model on ACK. According to ACK guidance updated in October 2026, RRSA is available for supported ACK cluster editions and requires a compatible Kubernetes version (documentation currently states **1.22+** for listed cluster types). When RRSA is enabled, ACK configures an OIDC issuer for the cluster and a corresponding RAM OIDC identity provider, typically named `ack-rrsa-<cluster-id>`.

~~~mermaid
sequenceDiagram
    participant Pod as Pod orders-api
    participant SA as ServiceAccount orders-sa
    participant OIDC as ACK OIDC issuer
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role / trust policy
    participant OSS as OSS API
    Pod->>SA: Runs with serviceAccountName
    SA->>OIDC: Projected OIDC token
    OIDC-->>Pod: Token (iss, aud, sub)
    Pod->>STS: AssumeRoleWithOIDC + token
    STS->>RAM: Verify OIDC trust conditions
    RAM-->>STS: Allow if subject/audience match
    STS-->>Pod: STS credentials of RAM role
    Pod->>OSS: GetObject with STS credentials
    OSS-->>Pod: Data or AccessDenied
~~~

Difference from ECS: the Pod **does not need to use the node's metadata credentials** to access OSS. The SDK inside the Pod can use the OIDC provider and token mounted into the container to execute `AssumeRoleWithOIDC`. The RAM role is bound to a **specific namespace + ServiceAccount**, separating permissions across application teams.

With RRSA, **the RAM role's trust policy targets OIDC**, not the `ecs.aliyuncs.com` service principal. Migrating a workload from ECS to ACK typically requires updating the credential retrieval mechanism to fit the environment.

## 7. Configuring RRSA for an application on ACK

**Running scenario:** in an existing ACK cluster, Pod `orders-api` in namespace `app-prod` needs to read objects from prefix `readonly/orders/` on OSS. The admin team has appropriate permissions for ACK, RAM, and bucket management. Names below are examples only; substitute real lab account/cluster/bucket values.

### Step 1 — Enable RRSA on the cluster

From **ACK Console → Clusters → target cluster → Cluster Information → Security and Auditing**, enable **RRSA OIDC** if not yet enabled. Menu names may vary across Console versions. Record the **OIDC issuer URL** and the **OIDC provider ARN** configured by ACK in RAM.

Enabling this on a running cluster is a **cluster configuration change**; verify compatibility and follow your organization's change workflow. Newly created clusters may offer the RRSA option during advanced configuration steps.

### Step 2 — Create a RAM role for the OIDC provider

Create a role e.g. `ack-orders-oss-role` in RAM with trusted entity type **Identity Provider → OIDC** and select the provider linked to the ACK cluster.

The role must trust the exact **ServiceAccount in the designated namespace**. A sample **trust policy** has the following structure:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": [
          "<oidc-provider-arn>"
        ]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<oidc-issuer-url>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:app-prod:orders-sa"
        }
      }
    }
  ]
}
~~~

Replace `<oidc-provider-arn>` and `<oidc-issuer-url>` with exact values from the ACK/RAM Console, keeping the format required by service documentation.

In the expression `system:serviceaccount:app-prod:orders-sa`:

- `app-prod` is the Kubernetes namespace.
- `orders-sa` is the ServiceAccount used by the Pod.
- `oidc:aud` specifies audience `sts.aliyuncs.com`.
- `oidc:iss` must match the cluster's issuer.

Although the Pod calls API **`AssumeRoleWithOIDC`**, Alibaba Cloud's trust statement examples use action **`sts:AssumeRole`**. Do not rename actions by guessing; adhere strictly to the service's trust policy template.

If the trust policy omits the `oidc:sub` condition or uses an overly broad condition, unintended ServiceAccounts in the cluster may be able to assume the role. Therefore, constrain the subject by each exact namespace and ServiceAccount actually using the role.

### Step 3 — Attach a minimal permission policy to the role

Attach a policy restricting `oss:GetObject` for the application's OSS prefix:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:app-data-example/readonly/orders/*"
      ]
    }
  ]
}
~~~

The **trust policy** lets `orders-sa` assume the role; the **permission policy** grants the role permission to read a group of objects. When testing, include at least one **permitted** object and one **out-of-scope** object. If the bucket has an explicit deny policy or requires additional conditions, calls can still be denied even though the RAM permission policy contains Allow.

### Step 4 — Create ServiceAccount and Pod using the same identity

To use automatic configuration injection, install the **`ack-pod-identity-webhook`** add-on in ACK per official instructions. The webhook uses labels on the namespace and annotations on the ServiceAccount to inject required environment variables/mounts into Pods.

Example manifest **for testing injection configuration**, without needing to call OSS or print credentials:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-prod
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-sa
  namespace: app-prod
  annotations:
    pod-identity.alibabacloud.com/role-name: ack-orders-oss-role
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-identity-demo
  namespace: app-prod
spec:
  serviceAccountName: orders-sa
  containers:
    - name: identity-demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
  restartPolicy: Never
~~~

In a managed ACK environment with proper lab permissions, save the manifest as `rrsa-demo.yaml` and run:

~~~bash
kubectl apply -f rrsa-demo.yaml

# Check whether the Pod is bound to the right ServiceAccount
kubectl -n app-prod get pod orders-identity-demo -o yaml

# Inspect ServiceAccount annotations
kubectl -n app-prod get serviceaccount orders-sa -o yaml
~~~

Once the webhook is active, the Pod spec typically contains variables such as `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, and `ALIBABA_CLOUD_OIDC_TOKEN_FILE`, along with a corresponding **projected OIDC token volume**. ACK may add other STS endpoint/region config variables depending on version.

**Do not use `kubectl describe` or `kubectl exec` to read and print token contents to chat/logs.** Only verify the presence of mounts/variables (without printing secret values), Pod status, and read API results.

In practice, `serviceAccountName` should be set on the workload's **Deployment/Job/CronJob template**, rather than using the `default` ServiceAccount for all applications. Without the webhook, you can configure **serviceAccountToken projection** and OIDC variables manually per ACK instructions; that requires verifying the exact audience, mount path, and file permissions inside the container.

### Step 5 — SDK inside the Pod uses the OIDC role instead of AccessKey

The Alibaba Cloud Credentials library supports the `oidc_role_arn` type, taking configuration from environment variables injected into the Pod by the webhook. Python example creating the provider:

~~~python
import os
from alibabacloud_credentials.client import Client as CredentialsClient
from alibabacloud_credentials.models import Config as CredentialConfig

credentials = CredentialsClient(
    CredentialConfig(
        type="oidc_role_arn",
        role_arn=os.environ["ALIBABA_CLOUD_ROLE_ARN"],
        oidc_provider_arn=os.environ["ALIBABA_CLOUD_OIDC_PROVIDER_ARN"],
        oidc_token_file_path=os.environ["ALIBABA_CLOUD_OIDC_TOKEN_FILE"],
        role_session_name="orders-api",
    )
)

# Pass "credentials" to the application's Alibaba Cloud SDK/OSS client.
# SDK uses the mounted token for AssumeRoleWithOIDC and auto-refreshes the STS token.
~~~

The application image must include compatible versions of the SDK/credentials libraries. Never embed AccessKeys in container images, ConfigMaps, Secrets, or manifests as a "fallback" if RRSA fails; fix the actual OIDC flow instead.

**Token lifecycle:** OIDC ServiceAccount tokens have an expiration and are refreshed by kubelet/ACK. The credentials provider must read the token from the file when performing new authentication and manage STS credential refreshing itself. Do not read the token once and cache it forever in the application.

## 8. Comparing ECS roles and ACK RRSA

| Criterion | ECS instance RAM role | ACK RRSA |
|---|---|---|
| Identity attachment unit | ECS instance | Kubernetes ServiceAccount used by Pod |
| Trusted principal | Cloud Service `ecs.aliyuncs.com` | Cluster's RAM OIDC provider, with `iss/aud/sub` conditions |
| Credential retrieval path | ECS IMDS, then role STS credentials | Projected OIDC token → `AssumeRoleWithOIDC` → STS credentials |
| Cloud authorization layer | Role's RAM permission policy | Role's RAM permission policy |
| Sharing scope | Processes able to reach metadata on the same instance | Pods sharing the same ServiceAccount can use the same role |
| Number of attached roles | One instance RAM role per ECS instance | Multiple ServiceAccounts/roles per cluster needs |
| Configuration tools | RAM + ECS Console/API + SDK credentials | ACK RRSA + RAM OIDC + Kubernetes manifests + SDK |
| Notable risks | SSRF/metadata exposure, multiple apps sharing instance role | Broad `sub` trust, wrong token mount, Pod using wrong SA or falling back to node credentials |
| Best fit | One workload or group of workloads sharing a trust boundary on ECS | Multiple independent workloads requiring distinct cloud permissions on ACK |

**RRSA does not automatically guarantee complete Pod isolation.** If a container can access node metadata, has privilege escalation permissions, insecure mounts, or overly broad egress policies, risks persist. Combine RRSA with Pod Security, network policies, namespace/workload separation, and RBAC governance.

ACK **node roles** remain necessary for node/cluster infrastructure components per ACK guidance, but should never serve as a "super role" for all applications. Cluster management permissions and application data access permissions must be governed separately.

## 9. Positive and negative permission testing

A Pod starting up successfully **does not** prove it has the right cloud identity. Test layer by layer:

| Layer | How to verify | Expected result |
|---|---|---|
| ECS setup | Instance has role with right name, ECS trust, and fitting permissions | Role appears on instance |
| ECS identity | `aliyun sts get-caller-identity` on instance with `EcsRamRole` profile | Assumed role ARN matches |
| ACK setup | Pod uses `serviceAccountName: orders-sa` | Pod spec matches |
| Token/injection | OIDC variables and projected volume present | SDK locates token file |
| STS on ACK | SDK calls `AssumeRoleWithOIDC` | Receives STS credentials (do not print to logs) |
| **Allow** | SDK calls `GetObject` on `readonly/orders/sample.json` | Succeeds if object exists |
| **Deny** | SDK attempts `PutObject` or `GetObject` outside prefix | Denied due to missing permissions |
| Restriction after policy change | Narrow permissions then re-run after appropriate delay | Effects match current policy/session |

**Negative testing** is mandatory to catch roles broader than required. For example, running a successful `GetObject` call alone does not prove the application lacks `DeleteObject` permission.

Attach **ActionTrail** to trace management actions, request IDs, and role/sessions during API calls; correlate with application logs (with secrets stripped) and monitoring dashboards. For OSS data-plane operations, auditing detailed data access requires checking corresponding **data events** recording mechanisms, since default management events do not cover all object reads.

## 10. Troubleshooting by failure layer

| Symptom | Possible cause | How to check |
|---|---|---|
| ECS cannot get credentials | Role not attached, wrong role name, or cannot reach IMDS | Check ECS role config, metadata mode, and internal network path |
| SDK on ECS uses wrong AccessKey | Provider chain prioritizes credentials from env vars/other config | Check credential provider mechanism; configure `ecs_ram_role` explicitly when appropriate |
| ECS API returns `AccessDenied` | Role was assumed yet lacks operation permission or resource scope | Check permission policy, bucket policy, API Action/Resource ARN |
| ACK Pod lacks OIDC variables | RRSA not enabled, missing webhook, namespace label/SA annotation, or Pod created before changes | Check cluster RRSA, add-on, SA, and Pod spec; recreate Pod properly |
| ACK STS rejects `AssumeRoleWithOIDC` | OIDC provider/issuer, `aud`, `sub`, or trust policy mismatch | Verify provider ARN, issuer URL, namespace/SA name, and projected token audience |
| Pod gets unintended role | Pod uses wrong ServiceAccount, wrong annotation, or overly broad OIDC trust condition | Check `serviceAccountName`, annotation, `oidc:sub` trust, and namespace boundary |
| Pod calling OSS gets 403 | Role assumed yet action/resource restricted, explicit deny exists, or wrong bucket | Check actual policy, resource ARN, and OSS error/requestId |
| Works initially, then fails | OIDC/STS token expired, SDK cache does not refresh, or lost STS connectivity | Use refreshing credentials client; check time, STS endpoint, timeout errors |
| App is "more privileged than expected" | Env AccessKey present or accessing node metadata instead of RRSA | Audit credential sources, ban static keys, and restrict node IMDS access |

**Concise diagnostic workflow:**

1. Confirm actual environment: ECS instance or ACK Pod; account, region, and workload.
2. Confirm **which credential mechanism is actually used** (`EcsRamRole`, OIDC, or another source).
3. Confirm **role assumption succeeded**; log role name/ARN without logging STS secrets.
4. Inspect **permission policy and resource ARNs**, along with explicit denies or target-service policies.
5. Check request ID, error code, token lifetime, endpoint connectivity path, and ActionTrail traces.

Never fix issues by granting `*:*` or broad admin permissions to workloads. Doing so masks trust, endpoint, or credentials provider errors and creates long-term risk.

## 11. Designing for production environments

### 11.1. Authorization boundaries and lifecycle governance

An organization with development, staging, and production accounts should establish a consistent role naming convention, for example:

- `dev-ecs-orders-read-oss`
- `prod-ack-orders-read-config`
- `prod-ack-billing-write-invoices`

Separate roles by **workload, environment, and data scope**. Avoid sharing the same role across unrelated applications merely to reduce configuration count.

When application permissions change, update permission policies through review workflows; when workloads change environments, adjust trust principals and credential mechanisms properly. Automation can manage RAM roles, policies, ServiceAccounts, namespace labels, and add-ons via controlled Infrastructure as Code.

### 11.2. Identity monitoring and auditing

To trace an action such as a Pod reading or changing cloud configuration, collect:

- Account name, region, role ARN, STS session name, and target resource.
- UTC timestamp, request ID, error code, API action, and deployment context.
- History of trust/permission policy changes and ECS role attach/detach events.
- Management events from **ActionTrail**, alongside application/CI-CD logs; enable supported data events if data-plane investigation is needed.
- Alerts when a role's permissions suddenly expand, OIDC trust becomes overly broad, or denied requests spike anomalously.

Never log OIDC tokens, STS AccessKey Secrets, SecurityTokens, or full metadata responses. In incident reports, **ARNs and request IDs** are far more useful than capturing credentials.

### 11.3. Performance, availability, and cost

Calling STS on every OSS access increases latency, request volume, and rate-limiting risk. **Caching and auto-refreshing credentials providers** reduce load, but network disruptions, STS endpoints, quotas, and clock skew must be handled. For ACK inside a VPC, verify **STS VPC endpoint** configurations if using internal paths per architectural design.

Attaching roles to ECS or using RRSA does not inherently spawn new ECS instances or clusters; however **ECS, ACK, OSS, network traffic, monitoring, logs, and supporting services** still carry separate costs. Labs should reuse existing resources, clean up test Pods, and check pricing/limits at deployment time.

### 11.4. Responsibility matrix

| Task | Primary owner | Deliverable |
|---|---|---|
| Create RAM trust/permission policies | Cloud security / platform | Role ARN, permission scope, owner, review date |
| Attach role to ECS | Infrastructure ops | Instance ID, region, role name, approved change |
| Enable RRSA, OIDC, and webhook | ACK administration | Cluster ID, provider ARN/issuer, version/add-on |
| Bind ServiceAccount to workload | Application owner / DevOps | Namespace, SA name, manifest, and linked role |
| Integrate SDK | Application team | Provider mechanism, refresh, error handling, no secret logging |
| Monitoring and auditing | SRE / security | Alerts, ActionTrail, request ID, runbook |

## 12. Comprehensive hands-on exercise

**Context:** an order management application runs on ECS, then migrates one component to ACK. Both only need to read an object under `readonly/orders/` in OSS. The goal is completing an identity model **containing no fixed AccessKeys**, tested for both successful and denied permissions.

**Preparation:** lab account; an existing ECS instance and/or authorized ACK cluster; admin-granted RAM privileges; team-owned lab bucket. If no resources exist yet, complete the design on paper without provisioning billable machines/clusters.

### Part A — ECS

1. Create a role trusting ECS and grant `oss:GetObject` on the defined prefix.
2. Attach the role to ECS; confirm exact instance/region, and that only one role is attached.
3. Configure CLI `EcsRamRole` or SDK `ecs_ram_role` inside the instance.
4. Check assumed role identity, then attempt to read a permitted object; capture the error request ID when an out-of-scope operation fails.
5. Confirm no long-term AccessKey exists in the application or runtime environment.

### Part B — ACK RRSA

1. Confirm the cluster supports RRSA; enable OIDC and install the webhook per lab procedure.
2. Create an OIDC RAM role trusting `system:serviceaccount:app-prod:orders-sa`, constraining `aud` and `iss`.
3. Attach the same read-only OSS policy (or a separate policy per account/environment) to the role.
4. Deploy the ServiceAccount and Pod using `serviceAccountName: orders-sa`; verify OIDC injection.
5. In the SDK-enabled application version, use `oidc_role_arn` to call the OSS API, testing both in-scope and out-of-scope actions.

### Part C — Comparison

| Criterion | ECS role | ACK RRSA |
|---|---|---|
| Source identity | ECS instance | Namespace + ServiceAccount |
| Actual trust principal | `ecs.aliyuncs.com` | ACK's OIDC provider |
| STS credential provider | `ecs_ram_role` | `oidc_role_arn` |
| Permitted OSS API | `GetObject` on prefix | `GetObject` on prefix |
| Blocked OSS API | `PutObject` or outside prefix | `PutObject` or outside prefix |
| Role verification | `GetCallerIdentity`/SDK | OIDC injection, STS role, and SDK |
| ActionTrail correlation | Account, role, RequestId | Account, role, RequestId |

**Completion criteria:** learners can explain why the identity delivery mechanism changes when migrating from ECS to ACK; maintain separate trust policies and permission policies; demonstrate exact read-only scope; and know how to handle token expiration, Pods using the wrong ServiceAccount, and unwanted metadata access.

## 13. Self-assessment questions and common misconceptions

1. Why is a trust policy for `ecs.aliyuncs.com` insufficient to let ECS read OSS objects?
2. An ECS instance runs three applications with different permission requirements: why can a single instance RAM role create risk?
3. If `orders-api` and `invoice-worker` both use the `default` ServiceAccount in the same namespace, what can happen when binding RRSA?
4. In RRSA, what are the differences between `oidc:iss`, `oidc:aud`, and `oidc:sub`?
5. Why can `AssumeRoleWithOIDC` succeed yet `oss:GetObject` still return 403?
6. How do you verify the SDK is retrieving credentials from OIDC rather than an environment AccessKey?
7. Why must **denied** permissions be tested instead of testing only one successful API call?
8. Why should metadata/STS response contents not be saved to "debug faster"?

**Key takeaways:**

- A RAM role is an **assumed** identity, not a membership group like a RAM user group.
- A Kubernetes ServiceAccount **does not automatically gain** RAM permissions without proper RRSA/OIDC and role configuration.
- An ACK node's RAM permissions **do not equal** the permissions of individual Pods.
- Permission to assume a role and permission to call target service APIs are **two separate checks**.
- **Short-lived** STS credentials remain secrets and must be protected throughout their lifecycle.
- Least-privilege configuration protects data and clarifies audits; it does not eliminate the need for monitoring or rotation/refresh.

## 14. Official reference documentation

Examples use fictional account/role/cluster/bucket names. During real deployment, read the corresponding version documentation and verify support status of the cluster, SDK, endpoints, and RAM actions:

1. [RAM role overview — Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): roles, trust policies, STS, and the assume-role model.
2. [Instance RAM roles — Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance): creating and attaching roles, one-role-per-instance limit, getting credentials from IMDS.
3. [Instance metadata — Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/): metadata, security hardening mode, and SSRF.
4. [Configure ECS instance RAM role credentials — Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/ecs-ram-role): `EcsRamRole` profile, verifying caller identity.
5. [Use RRSA for pod-level access control — ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): enabling OIDC, configuring trust, webhook, manifests, and testing.
6. [Secure OpenAPI calls with Python credentials — Alibaba Cloud SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-python-access-credentials): credential types `ecs_ram_role` and `oidc_role_arn`, token refresh.
7. [Alibaba Cloud ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): tracing management events and supporting investigations.

**Core design mindset:** grant a **properly scoped trusted identity** to each workload, so the workload retrieves **temporary STS credentials**, uses them to call only **RAM-permitted APIs**, and leaves a verifiable audit trail. On ECS, the boundary is typically the **instance**; on ACK with RRSA, the boundary can narrow down to the **Pod's ServiceAccount**.
