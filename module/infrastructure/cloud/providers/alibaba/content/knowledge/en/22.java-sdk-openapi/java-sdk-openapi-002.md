# Initializing an OpenAPI Client and Configuring Regional Endpoints in Java on Alibaba Cloud

## 1. Real-World Scenario: A Java Application Calls the Right Service in the Wrong Region

A learning platform runs **Spring Boot** on **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)**, or **Serverless App Engine (SAE)**. The application needs to look up ECS instances for classrooms, inspect resource configurations, and execute operational tasks via **Alibaba Cloud OpenAPI**. The development team hits these issues:

- `DescribeInstances` works on a developer's machine, but returns an empty list in production because the **region ID** is misconfigured.
- The client is created with the Singapore endpoint, yet the request passes `RegionId=cn-hangzhou`; a developer confused the API server endpoint with the location of the data being managed.
- The application runs inside a VPC but uses the **public endpoint** by default; a route/NAT change causes OpenAPI timeouts.
- A developer concatenates `ecs.<region>.aliyuncs.com` for every product, even though some services use a **central endpoint**, an endpoint map, or a **VPC endpoint** with a special naming pattern.
- Credentials sit in Git code or use a root account AccessKey; a leaked key could grant unintended privileges.
- Every HTTP request re-initializes the Credentials Client and Alibaba Cloud Client, wasting connection pools and making STS token refresh rates hard to control.
- When OpenAPI returns `403`, the team tweaks firewall rules instead of checking the **RAM action**, or conversely, on a DNS timeout they grant `AdministratorAccess`.

This lesson belongs to the **Java SDK and OpenAPI** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, part of the learning path for integrating Alibaba Cloud services into Spring Boot applications: RAM, VPC, ECS, OSS, RDS, containers/serverless, events, security, monitoring, and cost control.

**Core objective:** build an OpenAPI client with the **right SDK generation, right identity, right service endpoint, and right resource region**, reusable in Java/Spring Boot and capable of diagnosing connectivity errors.

### 1.1. Learning Outcomes

After this lesson, you can:

1. Distinguish **Alibaba Cloud SDK V2.0 (Darabonba/Tea)**, **Classic SDK V1.0**, and **Java Async SDK**.
2. Explain the relationship between **region ID, service endpoint, request RegionId, public/VPC endpoints**, and resource scope.
3. Look up authoritative endpoints on the **OpenAPI Developer Portal** and product endpoint documentation.
4. Initialize a `com.aliyun.ecs20140526.Client` via `com.aliyun.teaopenapi.models.Config` and the **Credentials tool**.
5. Use the **default credential provider chain**, ECS instance RAM roles, OIDC roles for ACK when applicable, STS, and the principle of least privilege.
6. Write a read-only `DescribeInstances` call against the Singapore endpoint, construct requests, and handle responses/exceptions.
7. Configure per environment, using one client per **service/region/network/credential boundary**.
8. Distinguish and troubleshoot **401/403, InvalidRegionId, endpoint resolution, DNS/SG, TLS, proxy, and throttling**.
9. Design Spring Boot configuration/factories, timeouts, retries, and safe logging.
10. Run positive/negative tests across multiple regions, public/VPC endpoints, and credential rotations.

### 1.2. Prerequisites and Conventions

- The lesson uses **Java 17 and Spring Boot 3.x** for illustration, though Alibaba Cloud SDK V2.0 may support Java 8+ per the maintenance matrix.
- **Never use a root AccessKey.** All examples read information or test machine configurations; real resource changes require approval.
- Code examples use **ECS OpenAPI 2014-05-26**, Maven package `com.aliyun:ecs20140526`. Source/endpoints for **OSS object APIs**, RocketMQ/Kafka broker SDKs, and Alibaba Cloud **OpenAPI** do not share the same client/protocol.
- `ap-southeast-1` denotes **Singapore** in examples; other regions and endpoints must be looked up from **product-specific** documentation, never guessed.
- Do not run `RunInstances`, `DeleteInstance`, or security group modifications in this lesson.
- All `<>` placeholders, hostnames, and IDs used in labs must be replaced with values from an authorized account.

## 2. The OpenAPI Model and How a Java Client Sends Requests

### 2.1. Components

~~~mermaid
flowchart LR
    APP["Spring Boot App<br/>ECS / ACK / SAE"] --> SDK["Alibaba Cloud Service SDK V2.0<br/>ECS Client"]
    CREDS["Credentials Client<br/>RAM Role / STS / OIDC"] --> SDK
    CFG["Tea OpenAPI Config<br/>endpoint · regionId · HTTPS"] --> SDK
    SDK --> DNS["DNS + TCP + TLS<br/>Public or VPC path"]
    DNS --> API["Alibaba Cloud ECS OpenAPI endpoint"]
    API --> RAM["Authenticate signature + RAM permissions"]
    RAM --> RESOURCE["Regional ECS resources"]
    API --> RESP["Response / RequestId / ErrorCode"]
    RESP --> SDK
~~~

| Component | Example | Responsibility |
| --- | --- | --- |
| **Service SDK** | `com.aliyun.ecs20140526.Client` | Defines `DescribeInstancesRequest`, serialization/signing, response models |
| **OpenAPI Config** | `com.aliyun.teaopenapi.models.Config` | Selects endpoint, region, HTTP transport settings, and credential provider |
| **Credentials Client** | `com.aliyun.credentials.Client` | Obtains/refreshes AccessKey/STS/OIDC/instance-role credentials |
| **Endpoint** | `ecs.ap-southeast-1.aliyuncs.com` | Hostname of **ECS OpenAPI**, not the ECS instance IP |
| **RegionId in request** | `ap-southeast-1` | Selects which region's resources to list/operate on |
| **RuntimeOptions** | `com.aliyun.teautil.models.RuntimeOptions` | Timeout/proxy/retry for a specific call |
| **RAM policy** | `ecs:DescribeInstances` | Allows/denies actions in the cloud control plane |
| **RequestId** | Value from API response/error | For support and tracing |
| **Environment configuration** | `ALIYUN_ECS_REGION`, `ALIYUN_ECS_ENDPOINT` | Separates dev/staging/prod and deployment regions |

### 2.2. OpenAPI Management Endpoints Differ from Data-Plane Endpoints

The **ECS OpenAPI endpoint** manages instances via API (list, create, modify). It is not the address learners use to SSH into or call a Spring Boot application running on ECS.

Similarly:

- **RDS OpenAPI** manages DB instances; to run SQL, you must use the **RDS database connection endpoint**, JDBC, and database credentials.
- **Object Storage Service (OSS)** has its own object request/signature/data APIs and Java SDK; do not replace OSS `getObject` with an ECS OpenAPI client.
- **ApsaraMQ for RocketMQ** has a broker data-plane endpoint; do not use a broker gRPC address as an OpenAPI endpoint.
- **EventBridge** has event bus APIs and connections/targets; each request type has its own endpoint/identity.

**Use the right service client for the right API operation.** There is no single ECS `Client` that calls all RPC/ROA operations across every product while preserving type-safe requests.

### 2.3. Alibaba Cloud SDK V2.0 Supports RPC and ROA

Alibaba Cloud provides multiple OpenAPI styles, commonly:

- **RPC style**: action-oriented operations like `DescribeInstances`.
- **ROA style**: resource-oriented paths/verbs in some products.

SDK V2.0 is generated from **Darabonba** to unify request construction, signing, and error handling across API styles. Developers should use the **generated SDK** for the product rather than manually assembling `Action=DescribeInstances` or writing HMAC signing from scratch unless there is a verified reason.

### 2.4. Distinguishing V1.0, V2.0, and Async SDK

| Criterion | Classic Java SDK V1.0 | Java SDK V2.0 | Java Async SDK |
| --- | --- | --- | --- |
| Typical package | `aliyun-java-sdk-core` + `aliyun-java-sdk-ecs` | `ecs20140526` | `alibabacloud-ecs20140526` |
| Client | `DefaultAcsClient` / `IAcsClient` | `com.aliyun.ecs20140526.Client` | `AsyncClient` builder |
| Endpoint config | `DefaultProfile` / request endpoint | `teaopenapi.models.Config` | Builder/OverrideConfiguration |
| Credential | Dedicated provider/DefaultProfile | `com.aliyun.credentials.Client` | Async credential provider |
| API calls | `client.getAcsResponse(...)` | `client.describeInstancesWithOptions(...)` | Async methods/futures per API |
| Recommendation for new projects | Only when legacy requirements remain | **Preferred** | When the use case truly needs nonblocking async |

Artifact naming for the Async SDK **differs** from synchronous SDK V2.0. Do not import `com.aliyun.auth.credentials.provider.DefaultCredentialProvider` from the Async SDK into code that uses `com.aliyun.credentials.Client` and assume they are the same class.

### 2.5. Resource Scope

Alibaba Cloud has both **regional resources** and **global/centralized products**. For ECS:

~~~text
Region resource:          ap-southeast-1 (Singapore)
API service:              ECS
Public endpoint:          ecs.ap-southeast-1.aliyuncs.com
VPC endpoint:             ecs-vpc.ap-southeast-1.aliyuncs.com
Request RegionId:         ap-southeast-1
~~~

For IAM/RAM, STS, and many centralized services, hostnames may **not contain a region** following the same pattern. Hence **the endpoint hostname does not automatically define the scope of managed resources** in every service. Read operation/parameter descriptions to know which region to pass.

## 3. Region ID, Endpoint, and Availability Zone Are Not the Same

### 3.1. Region ID

A region is a deployment location for cloud resources. ECS, VPC, vSwitch, and RDS instances are typically organized by region; example region IDs:

| Region | Region ID |
| --- | --- |
| Singapore | `ap-southeast-1` |
| Indonesia (Jakarta) | `ap-southeast-5` |
| China (Hong Kong) | `cn-hongkong` |
| China East 1 (Hangzhou) | `cn-hangzhou` |
| Japan (Tokyo) | `ap-northeast-1` |
| Germany (Frankfurt) | `eu-central-1` |

This table is for reference only. **Do not assume every product is available in every region**; when creating/selecting resources, check service availability in the target region.

### 3.2. Availability Zone (AZ) Is a Narrower Scope

A `ZoneId` like `ap-southeast-1a` belongs to region `ap-southeast-1`. Passing `ZoneId` into `Config.setRegionId(...)` is wrong: region settings do not accept a Zone ID string as a region.

In ECS, **request RegionId** specifies the region; some operations also accept `ZoneId` to filter or deploy. They are **two independent parameters**.

### 3.3. Endpoint

An endpoint is the **domain/host used to send OpenAPI requests**. V2.0 offers two approaches:

1. **Explicit endpoint:** `Config.setEndpoint("<endpoint>")` — documented as the **recommended** approach, especially for VPC endpoints.
2. **Region-based resolution:** `Config.setRegionId("<region>")` when **no explicit endpoint is given**; the SDK uses `endpointMap` or hostname construction rules.

**Priority:** an explicit endpoint **overrides** an endpoint inferred from the region. `setRegionId` does not overwrite an already-configured `setEndpoint`; when requests hit the wrong host, fix **Config** as well, not just `DescribeInstancesRequest.RegionId`.

### 3.4. Request RegionId Need Not Match Config RegionId If Misconfigured

Error example:

~~~java
Config config = new Config()
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Wrong: the request targets Singapore instead.
DescribeInstancesRequest request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1");
~~~

The SDK **sends the request to the explicitly specified Hangzhou endpoint**; the API may return an error or different results depending on the endpoint/operation. **Do not assume the SDK automatically redirects to Singapore.**

Rules for applications managing regions accurately:

- Choose regions from **approved configuration**, never from unvalidated HTTP request input.
- For ECS, use the same region in both **Config** and **DescribeInstancesRequest**.
- An explicit endpoint must match the **exact product, region, and network type** confirmed by docs.
- For multi-region support, create **one client per region/endpoint**; never mutate a shared runtime client concurrently.

### 3.5. Public and VPC Endpoints for ECS Singapore

From the official **ECS OpenAPI 2014-05-26** endpoint table updated **28/10/2026**:

| Access | Official Hostname | Use When |
| --- | --- | --- |
| Public | `ecs.ap-southeast-1.aliyuncs.com` | Runtime is permitted to call public OpenAPI |
| VPC | `ecs-vpc.ap-southeast-1.aliyuncs.com` | Workload inside private network with route to VPC API endpoint |
| Region | `ap-southeast-1` | Scope of ECS instances in Singapore |

**Choosing a VPC endpoint does not mean you can call it from a laptop outside the VPC.** DNS/private routing, Security Group/egress, NAT/PrivateLink infrastructure, and network policies must be compatible.

### 3.6. Do Not Infer Endpoints for Every Product

The fallback rule Java V2.0 may use for regionalized products is:

~~~text
<PRODUCT_CODE><SUFFIX><NET_WORK>.<REGION_ID>.aliyuncs.com
~~~

For centralized services, the hostname may not contain `REGION_ID`. The SDK also includes an **endpointMap** for cases not following the formula. VPC naming also differs across products; therefore, Java V2.0 docs state clearly:

> For VPC endpoints, you should **specify the exact hostname** rather than constructing it from the region ID.

Just because one product like ECS has a documented endpoint pattern **does not prove** RDS, SLS, STS, CDN, or OSS share the same prefix or `-vpc` suffix.

## 4. Finding Reliable Endpoints on the OpenAPI Developer Portal

### 4.1. Lookup Process

1. Open **Alibaba Cloud OpenAPI Developer Portal** at `https://api.alibabacloud.com/`.
2. Select **Products** → choose the product, e.g., **ECS**.
3. Open the product's **Endpoints / Regions** page.
4. Choose the **region ID** where the resources actually live.
5. Pick the appropriate **public endpoint** or **VPC endpoint** for your runtime network.
6. If the product has multiple API versions, verify the SDK artifact's version.
7. On the API Debugging page, open **Regions** to confirm supported endpoints.
8. Inspect the generated Java V2.0 code to cross-check `Config.setEndpoint(...)` and request parameters.
9. Save the endpoint/region in **reviewed application configuration**.

If the endpoint table lacks the region you need, **do not invent a hostname and push it to production**: check product availability/API docs or contact support.

### 4.2. Endpoint Matrix

~~~yaml
# Worksheet, NOT a config automatically loaded by the SDK.
cloud:
  product: ECS
  apiVersion: "2014-05-26"
  regions:
    singapore:
      regionId: ap-southeast-1
      publicEndpoint: ecs.ap-southeast-1.aliyuncs.com
      vpcEndpoint: ecs-vpc.ap-southeast-1.aliyuncs.com
    tokyo:
      regionId: ap-northeast-1
      publicEndpoint: ecs.ap-northeast-1.aliyuncs.com
      vpcEndpoint: ecs-vpc.ap-northeast-1.aliyuncs.com
  policy:
    productionNetwork: vpc
    doNotConstructVpcEndpointByString: true
~~~

This is **configuration data managed by the platform team**, not a file automatically read by the Java SDK. Align the endpoint map with the region whitelist and data residency policy.

### 4.3. DNS Verification Is Not Enough

`nslookup ecs-vpc.ap-southeast-1.aliyuncs.com` succeeding only proves DNS resolution. Separate the verification steps:

1. DNS resolution.
2. TCP port 443 reachability per route/SG.
3. TLS handshake and certificate hostname validation.
4. OpenAPI request signing/credentials.
5. RAM action permission.
6. Resource RegionId and service API support.

**A successful TLS handshake does not prove the RAM policy is correct**, and `InvalidAccessKeyId` cannot be fixed by changing hostnames if networking already works.

## 5. SDK V2.0, Maven, and Required Dependencies

### 5.1. JDK and Project Setup

For the lab:

- JDK **17**, Maven **3.x**.
- An Alibaba Cloud account with a RAM role/user **granted ECS read permissions** in the lab region; never use root.
- ECS instances may be zero; `DescribeInstances` returns an empty result yet the **API request can still succeed**.
- Internet connectivity or a private VPC route to the right endpoint.
- An IDE such as IntelliJ IDEA, though optional.

**No new ECS instance needs to be created to test `DescribeInstances`.** The lab is read-only.

### 5.2. Artifact Coordinates

Alibaba Cloud officially documents `com.aliyun:ecs20140526` on Maven; the Credentials tool uses `com.aliyun:credentials-java`. Minimal `pom.xml` example for Java 17:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-ecs-openapi-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <!-- Published pins; check CVEs, APIs, and update as needed. -->
    <alibaba.ecs.version>8.11.5</alibaba.ecs.version>
    <alibaba.credentials.version>1.0.8</alibaba.credentials.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>${alibaba.ecs.version}</version>
    </dependency>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>credentials-java</artifactId>
      <version>${alibaba.credentials.version}</version>
    </dependency>
  </dependencies>
</project>
~~~

**Version note:** `ecs20140526:8.11.5` and `credentials-java:1.0.8` have published releases on Maven Central as of September 2026. These are **pinned versions for learning**, not assertions of the "latest version" at all times, nor a substitute for dependency compatibility/security testing. Older ECS guides showed `ecs20140526:5.3.0` — obtain your project-verified version from **SDK Center**. The ECS SDK typically pulls in Tea dependencies; when resolving conflicts, inspect the dependency tree and align versions.

### 5.3. Packages to Import

~~~java
// SDK V2.0 synchronous ECS:
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;

// Alibaba Cloud OpenAPI Config + Credentials tool:
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.credentials.Client; // Name collision with ECS Client!
// RuntimeOptions:
import com.aliyun.teautil.models.RuntimeOptions;
~~~

**Note on the classification snippet above:** Java cannot import two classes with the same simple name `Client` into the same file and reference both by short name. In actual code, use the **fully qualified name** for one of them:

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

com.aliyun.credentials.Client credentials =
    new com.aliyun.credentials.Client();
Config config = new Config().setCredential(credentials);
Client ecs = new Client(config);
~~~

This avoids a very common pitfall when combining credential and SDK samples in a single Java source file.

### 5.4. Do Not Mix V1.0, V2.0, and Async SDKs

If code uses `DefaultProfile.addEndpoint(...)` or `DefaultAcsClient`, that is **Classic SDK V1.0**. If it uses `com.aliyun.auth.credentials.provider.DefaultCredentialProvider` and `AsyncClient.builder()`, that is **Java Async SDK**. If it uses `com.aliyun.teaopenapi.models.Config` with `com.aliyun.ecs20140526.Client`, that is **V2.0 synchronous**.

SDKs can coexist on the classpath during legacy migrations, but:

- Do not copy request/response models across generations.
- Do not assume identical retry/proxy/endpoint override behavior.
- Do not swap dependencies without running integration tests.
- Do not add `aliyun-java-sdk-core` just because a V1.0 guide mentions "client".

## 6. Credentials Client and Secure Identity Resolution Chain

### 6.1. Config Is Not Credentials

Calling OpenAPI successfully requires **both network reachability and identity**:

- `Config.setEndpoint(...)` only selects where requests are sent.
- `Config.setCredential(...)` supplies the credential manager used to sign requests.
- RAM policies determine whether **Actions/resources/conditions** are permitted.
- `DescribeInstancesRequest.RegionId` specifies the ECS resource scope.
- VPC routes/SGs/TLS determine whether the client can reach the host.

A program may have the right endpoint yet fail with `403 UnauthorizedOperation` due to RAM; conversely, valid credentials still fail with `UnknownHostException` when DNS is wrong.

### 6.2. Default Credential Provider Chain

Per the Alibaba Cloud Credentials tool updated **21/06/2026**, `new com.aliyun.credentials.Client()` with no explicit config searches for credentials along a priority chain. Common sources:

1. JVM **system properties** (`alibabacloud.accessKeyId`, `alibabacloud.accessKeySecret`, optional session token).
2. **Environment variables** (`ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, `ALIBABA_CLOUD_SECURITY_TOKEN`).
3. **OIDC RAM role** via role/provider/token-file environment configuration.
4. Other config/profile/role sources depending on tool version.
5. **ECS instance RAM role** via instance metadata (supporting auto token refresh).
6. **Credentials URI** if configured and network/URI trust is secured.

**The full chain and provider order must be checked against the exact `credentials-java` version in use**; do not assume a profile file takes precedence over a RAM role or that every runtime provides OIDC.

An operational hazard: production runs an ECS RAM role with narrow permissions, yet `ALIBABA_CLOUD_ACCESS_KEY_ID` from debugging remains set, causing the provider chain to **pick the environment AK before the instance role**. Always **remove unintended higher-precedence credentials**; never fix this by widening the RAM policy.

### 6.3. Initializing the Credentials Client

~~~java
import com.aliyun.teaopenapi.models.Config;

// Do not import two Client classes simultaneously; use fully-qualified name.
com.aliyun.credentials.Client credentials =
    new com.aliyun.credentials.Client(); // Default credential chain.

Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");

com.aliyun.ecs20140526.Client ecsClient =
    new com.aliyun.ecs20140526.Client(config);
~~~

**Key point:** passing the **Credentials Client** into `Config.setCredential(...)` lets the tool manage/refresh temporary credentials through its own mechanism. **Do not call `getCredential()` once and copy AccessKey + STS Token statically into Config forever**, because the token will expire.

### 6.4. ECS Instance RAM Role

For Java applications running on ECS:

1. Create a **RAM role trusting ECS**, attaching appropriate permissions such as **DescribeInstances** within allowed scope.
2. Attach the role to the ECS instance (instance profile/role per product).
3. Ensure outbound access to the **instance metadata service** under secure conditions.
4. Omit `ALIBABA_CLOUD_ACCESS_KEY_ID`/secret unless needed, so the provider chain uses the role.
5. Instantiate `new com.aliyun.credentials.Client()` and pass it to Tea Config.
6. Test STS refresh on long-running instances (role credentials are typically short-lived).
7. Document the permission schema and owner; never log tokens.

Per 2026 docs, the Credentials tool attempts **IMDSv2/hardened mode** by default, with possible fallback to v1 depending on settings. When policy requires blocking IMDSv1, verify `ALIBABA_CLOUD_IMDSV1_DISABLED=true` and the minimum supporting `credentials-java` version; do not enable insecure fallback without review.

### 6.5. ACK and OIDC RAM Role

In ACK, Pods do **not automatically** inherit a scoped RAM role just because the worker node has one. Identity assignment varies by ACK/cluster config; a sound design is **OIDC/RR-policy** for supported workload identity:

~~~text
Pod / ServiceAccount
   → OIDC projected token / identity provider
   → STS AssumeRoleWithOIDC
   → Temporary credentials
   → credentials-java client
   → Tea OpenAPI signed requests
~~~

The Credentials tool uses related environment variables:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

Ensure the role trust policy permits only the specific ServiceAccount/cluster/audience, and restrict token file permissions and refresh handling. **Do not copy Kubernetes service-account tokens or STS credentials into logs.** Exact deployment steps require reading ACK **RRSA/Workload Identity documentation** for your cluster version; do not copy AWS IRSA instructions mechanically.

### 6.6. SAE and Other Runtimes

- If SAE supports an appropriate **instance/service RAM role**, prefer temporary credentials via official integration.
- If the runtime lacks a role provider, consider **OIDC/STS/credentials URI** per capabilities and security model.
- Static AccessKeys are a last resort when no secure provider exists; attach a **least-privilege RAM user**, store in a secret manager, rotate, and monitor.
- Never pass AccessKeys via URL query strings or application logs.
- Never accept credentials from HTTP users and feed them directly into `Config` for privileged API calls.

### 6.7. Comparing Credential Modes

| Method | Source | Rotation/Expiry | Recommendation |
| --- | --- | --- | --- |
| ECS RAM role | Instance metadata / STS | Auto-refreshed when provider supports | Preferred on ECS |
| OIDC RAM role | K8s/SAE supported workload OIDC | Short-lived STS, auto-refresh | Preferred workload identity where supported |
| STS temporary token | AssumeRole provider | Expires, needs refresh | Cross-account/delegation |
| Default chain + env AK | Runtime environment variables | Often long-lived | Labs/legacy with governance only |
| Hard-coded AccessKey | Java source/Git | Insecure | **Do not use** |
| Root AccessKey | Alibaba Cloud owner account | Full privileges, huge blast radius | **Do not use** |

### 6.8. Least-Privilege RAM Policy for Reading ECS

The required permission is typically `ecs:DescribeInstances`. Formal example policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecs:DescribeInstances"],
      "Resource": ["*"]
    }
  ]
}
~~~

This is a **policy illustrating read-only permission**. `Resource: "*"` may be needed depending on the API's operation/resource-level authorization support, and **does not implicitly restrict regions**. If region guardrails are needed, add **supported conditions per the RAM Authorization Reference**, account/role policy scoping, and an application-side approved region allowlist; verify with a narrow-privilege principal in a test environment.

**Do not grant `AliyunECSFullAccess` or `AdministratorAccess` to code that only calls `DescribeInstances`.**

## 7. End-to-End Java: Creating an ECS OpenAPI Client for Singapore

### 7.1. ClientFactory with Default Credentials

The code below creates **one ECS client per region**, accepting an optional environment endpoint or resolving from a managed endpoint table. It intentionally fails fast on unapproved regions:

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

public final class EcsClientFactory {
    private static final String SINGAPORE = "ap-southeast-1";
    private static final String SINGAPORE_PUBLIC =
            "ecs.ap-southeast-1.aliyuncs.com";
    private static final String SINGAPORE_VPC =
            "ecs-vpc.ap-southeast-1.aliyuncs.com";

    private final com.aliyun.credentials.Client credentials;

    public EcsClientFactory(com.aliyun.credentials.Client credentials) {
        this.credentials = credentials;
    }

    public Client create(String region, boolean privateEndpoint)
            throws Exception {
        if (!SINGAPORE.equals(region)) {
            throw new IllegalArgumentException("Region not approved: " + region);
        }

        String endpoint = privateEndpoint
                ? SINGAPORE_VPC : SINGAPORE_PUBLIC;

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS")
                .setConnectTimeout(5_000)
                .setReadTimeout(10_000)
                .setMaxIdleConns(10);

        return new Client(config);
    }
}
~~~

**Why use an allowlist?** It prevents a client from taking regions/endpoints from HTTP user input and sending requests to unapproved regions or attacker-supplied hostnames. The multi-region section later will use an **explicit endpoint map** instead of hardcoding a single region.

**Why not instantiate a new Credentials Client every time?** SDK documentation recommends a **singleton**, leveraging credential caching to avoid rate limiting and overhead. In web apps, clients are normally created **once at startup**, not inside each HTTP request.

### 7.2. Main Class Calling Read-Only DescribeInstances

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teautil.models.RuntimeOptions;

public final class DescribeEcsInstancesLab {
    public static void main(String[] args) throws Exception {
        String region = "ap-southeast-1";

        // Automatically resolves STS/OIDC/instance-role/env via provider chain.
        com.aliyun.credentials.Client credentialClient =
                new com.aliyun.credentials.Client();

        EcsClientFactory factory = new EcsClientFactory(credentialClient);
        Client ecs = factory.create(region, false); // public endpoint

        DescribeInstancesRequest request =
                new DescribeInstancesRequest()
                        .setRegionId(region)
                        .setPageNumber(1)
                        .setPageSize(10);

        RuntimeOptions options = new RuntimeOptions();
        options.connectTimeout = 5_000;   // milliseconds
        options.readTimeout = 10_000;
        options.autoretry = true;          // read-only operation
        options.maxAttempts = 3;

        try {
            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, options);

            // Demo: log total count only, do not dump full JSON metadata.
            System.out.println("DescribeInstances succeeded");
            System.out.println(
                    "TotalCount=" + response.body.getTotalCount());
        } catch (TeaUnretryableException networkError) {
            // Log sanitized category/request ID if present; never log secrets.
            System.err.println(
                    "NETWORK_OR_RETRY_EXHAUSTED: " + networkError.getMessage());
            throw networkError;
        } catch (TeaException apiError) {
            System.err.println(
                    "OPENAPI_ERROR code=" + apiError.getCode());
            throw apiError;
        }
    }
}
~~~

Per Alibaba Cloud ECS V2.0 patterns, the corresponding types are `DescribeInstancesRequest` / `DescribeInstancesResponse` and `client.describeInstancesWithOptions(request, RuntimeOptions)`.

**Lacking ECS read permission in Singapore** → results in an AuthZ error. **Having zero ECS instances** → `TotalCount=0`, which is a successful request. That is distinct from a wrong endpoint.

**When verifying actual compilation**, always match imports/SDK model APIs to the pinned artifact version; `response.body` follows the public-field model used by official Java SDK V2.0 samples. Do not treat this snippet as a network benchmark without running it.

### 7.3. Enabling the VPC Endpoint in the Same Region

In an ECS/ACK/SAE environment with routing to the private ECS OpenAPI endpoint:

~~~java
Client ecsVpc = factory.create("ap-southeast-1", true);
~~~

This changes only the **API destination host**, not RAM credentials, request `RegionId`, or business logic. However:

- A local laptop without a VPC route will time out or fail name resolution.
- VPC DNS/SG/egress must allow the corresponding traffic.
- VPC endpoints still require **HTTPS** and request signatures.
- A VPC endpoint works only when the product/region/edition supports it per documentation.

### 7.4. Using Only Region ID and Letting the SDK Resolve the Endpoint

In cases where you rely on the ECS SDK's `endpointMap`:

~~~java
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();

Config config = new Config()
        .setCredential(credentials)
        .setRegionId("ap-southeast-1");

Client client = new Client(config);
~~~

Condition: the ECS SDK version contains addressing information for that region and API. **For VPC, still prefer `setEndpoint("<verified-vpc-endpoint>")`.** When the SDK lacks an endpoint map or construction support, you may encounter `config.endpoint can not be empty`, `InvalidRegionId`, or resolution errors — in that case, **do not guess an arbitrary hostname**.

### 7.5. HTTPS, Timeouts, and Retries Have Separate Scopes

`Config` holds client-wide settings for the ECS client:

~~~java
Config config = new Config()
        .setCredential(credentials)
        .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
        .setRegionId("ap-southeast-1")
        .setProtocol("HTTPS")
        .setConnectTimeout(5_000)
        .setReadTimeout(10_000)
        .setMaxIdleConns(10);
~~~

`RuntimeOptions` applies to a specific call and takes higher precedence than `Config` for timeouts:

~~~java
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3_000;
runtime.readTimeout = 8_000;
runtime.autoretry = true;
runtime.maxAttempts = 3;
~~~

**Defaults per Java V2.0 docs:** connect timeout 5,000 ms, read timeout 10,000 ms; auto-retry disabled unless enabled. `maxAttempts=3` is documented; verify how *attempts vs. retries* are counted in your exact SDK version. Never retry **non-idempotent resource creation** operations without a request idempotency token/`ClientToken` or reconciliation logic.

### 7.6. Safe Output Logging

Do not do this:

~~~java
// Do NOT do this in production:
// System.out.println(response.body.toMap());
// System.out.println(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
~~~

Reason: `DescribeInstancesResponse` may include private IPs, public IPs, security groups, VPC IDs, and internal metadata that must not go into public logs. Log only **requestId, product, region, endpoint type, action, latency, result/error category**, and redacted fields.

**Note:** `DescribeInstancesLab` is a read-only ECS inspection example. It runs no commands on VMs and alters no instance state.

## 8. Endpoint Precedence, Auto-Resolution, and Misrouted Target Cases

### 8.1. Explicit Endpoint Has Highest Priority

Java V2.0 docs describe:

~~~text
Config.endpoint explicitly supplied?
  YES → use that endpoint (even if Config.regionId is also set)
  NO  → SDK looks for product endpointMap for Config.regionId
          → matching region endpoint if known
          → otherwise product-specific construction rule
          → fail if addressing is impossible
~~~

**Do not assume `setRegionId` checks whether the endpoint belongs to the same region.** Developers must keep them aligned through config validation.

### 8.2. Request Region Differs from Resolution Region

Misconfigured combinations:

| Config.regionId | Config.endpoint | Request.RegionId | Expected Outcome |
| --- | --- | --- | --- |
| ap-southeast-1 | ecs.ap-southeast-1.aliyuncs.com | ap-southeast-1 | Consistent, permitted |
| cn-hangzhou | ecs.cn-hangzhou.aliyuncs.com | cn-hangzhou | Consistent, but resources are in a different region |
| ap-southeast-1 | ecs.cn-hangzhou.aliyuncs.com | ap-southeast-1 | **Mismatch**, do not expect SDK auto-redirect |
| ap-southeast-1 | ecs-vpc.ap-southeast-1.aliyuncs.com | ap-southeast-1 | Private route required |
| ap-southeast-1 | `<hostname-of-another-service>` | ap-southeast-1 | Wrong product API/host |

**Do not claim that a mismatched request region and endpoint always yields one fixed error code**; it varies by operation and service API gateway. When results are unexpected, check all three values.

### 8.3. Endpoints of Centralized Services

Not every OpenAPI endpoint contains a region in its host. Some services are **centralized**, sharing a common endpoint while requests still take region/resource parameters or none depending on the API. If you see an endpoint like `sts.aliyuncs.com`:

- Do not prepend or append `.<region>` arbitrarily to the hostname.
- Do not use an ECS region ID to infer an STS endpoint.
- When `AssumeRole` needs a public/VPC endpoint, consult official **STS service endpoints** documentation.
- Do not copy `setNetwork("vpc")` to every product without knowing endpoint support.

### 8.4. Custom Endpoints Must Never Come from User Input

Dangerous example:

~~~java
String endpoint = request.getParameter("endpoint");
Config config = new Config().setCredential(credentials)
        .setEndpoint(endpoint);
~~~

In code holding privileged OpenAPI access, this opens **SSRF/credential misuse/request signing to untrusted host** risks. Even with SDK transport/signature safeguards, never let callers control the hostname your server signs and calls.

Use **allowlist keys** instead:

~~~java
String region = approvedRegions.get(userRequestedRegionKey);
String endpoint = verifiedServiceEndpoints.get(region);
// Do not concatenate URLs or accept raw hosts from HTTP requests.
~~~

Even if a user is authorized to view multiple regions, business-level authorization is still required before choosing a region/client.

### 8.5. Endpoint Caching and DNS Changes

SDK clients maintain HTTP connection pools, DNS resolution, and STS token refresh lifecycles. When the platform changes an endpoint:

- Do not mutate `Config.endpoint` on a shared client actively serving requests.
- Create a new client from the new config version, using rolling deployment/bean refresh per policy.
- Let in-flight requests drain and close resources if supported by the SDK/framework.
- Monitor errors/latency and roll back if the endpoint is wrong.
- Never hard-code a static IP from DNS output, because endpoints may change backends/certs.

## 9. OpenAPI Endpoints Inside a VPC: Routes, DNS, TLS, and Network Security

### 9.1. Network Path from ECS/ACK/SAE

~~~mermaid
flowchart LR
    APP["Spring Boot runtime<br/>ECS/ACK/SAE"] --> VSW["VPC / vSwitch / Pod egress"]
    VSW --> DNS["Private DNS resolution"]
    DNS --> ROUTE["Routing + SG / NACL"]
    ROUTE --> EP["ECS VPC OpenAPI endpoint"]
    EP --> TLS["HTTPS + Signature"]
    TLS --> RAM["RAM AuthZ"]
    RAM --> ECS["Regional ECS resource metadata"]
~~~

**A private endpoint does not bypass authentication.** It changes the **network path to OpenAPI**, it does not grant `ecs:DescribeInstances`.

### 9.2. When to Prefer a VPC Endpoint?

- Workloads run on ECS/ACK/SAE in a compatible region/VPC.
- The organization restricts public Internet egress.
- Internal network isolation is required, reducing NAT/outbound Internet dependency.
- The product has an official VPC endpoint and an available route.

Still verify **DNS, private routing, region, availability, and billing**. Some services have PrivateLink/endpoint service/separate billing; do not assume all VPC endpoints are free or follow `*.vpc.aliyuncs.com`.

### 9.3. Checking from Where the Application Actually Runs

~~~bash
# Run only on an authorized ECS/ACK/SAE LAB node; contains no secrets.
ECS_API_HOST="ecs-vpc.ap-southeast-1.aliyuncs.com"

# DNS resolution does not verify RAM permissions:
nslookup "$ECS_API_HOST"

# TCP 443 reachability if netcat is available:
nc -vz "$ECS_API_HOST" 443

# Verify TLS handshake/cert chain and hostname:
openssl s_client -connect "$ECS_API_HOST:443" \
  -servername "$ECS_API_HOST" -verify_return_error
~~~

`openssl s_client` shows TLS/certificate behavior; **it does not perform Alibaba Cloud request signing**. To prove end-to-end success, make a read-only OpenAPI call using a client with an authorized RAM identity.

### 9.4. Layered Troubleshooting Guide

| Error | Suspected Layer | Verification Step |
| --- | --- | --- |
| `UnknownHostException` / NXDOMAIN | DNS, wrong endpoint | Product endpoint list, DNS resolver/route |
| TCP connect timeout | VPC route/SG/NACL/public egress | Routing, allowlist, VPC endpoint reachability |
| SSLHandshakeException / PKIX | Truststore/CA/SNI/hostname | TLS path/JDK truststore, do not disable SSL checks |
| HTTP 403 / `UnauthorizedOperation` | RAM actions/resource/conditions | Identity chain, assumed role, policy |
| HTTP 404 / API not found | Wrong product API/region/version | OpenAPI Portal, `endpointMap`, artifact |
| `InvalidRegionId` | Resource/request region mismatch | Region ID, SDK addressing, service availability |
| `SignatureDoesNotMatch` | Credential/signature/time/host | Valid STS session, system clock, endpoint |
| `Throttling` | OpenAPI quota | Backoff, rate limiting, request batching |
| `InvalidAccessKeyId` | Credentials chain/expired/disabled keys | RAM/STS, provider precedence, no secrets in logs |

### 9.5. Do Not Disable TLS Certificate Validation to Fix Errors

Tea V2.0 uses HTTPS by default. `RuntimeOptions.ignoreSSL=true` bypasses certificate verification, but **must never be used in production** as it opens MITM risks. When errors happen:

1. Confirm the endpoint from docs, not a guessed IP.
2. Check corporate proxy/interception.
3. Check the JDK CA truststore, certificate lifetime, and hostname/SNI.
4. Check system time/timezone and NTP.
5. Check whether traffic routes through the right VPC/private DNS.
6. Update truststore/CA only through security review, never blanket-disable TLS.

### 9.6. Proxies Can Also Break VPC Traffic

The SDK supports `Config.httpProxy/httpsProxy/noProxy` and matching `RuntimeOptions`. In a corporate environment with an HTTP proxy:

- Public OpenAPI endpoints may need to traverse the proxy.
- **VPC endpoints** usually must bypass the corporate public proxy if the proxy has no route to the VPC.
- `noProxy` must include only approved hostnames/domains, avoiding arbitrary bypasses.
- Never log proxy `user:password` values or printed URLs containing them.
- Test actual traffic from the Pod/ECS, not only from a laptop.

## 10. Organizing Clients in Spring Boot: Singletons, Config, and Lifecycle

### 10.1. Why Not Create a Client per Request?

A common anti-pattern:

~~~java
@RestController
class EcsController {
    @GetMapping("/instances")
    Object list() throws Exception {
        // DO NOT DO THIS: creates credential + service client on every HTTP request.
        com.aliyun.credentials.Client creds =
                new com.aliyun.credentials.Client();
        Config config = new Config().setCredential(creds)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
        com.aliyun.ecs20140526.Client client =
                new com.aliyun.ecs20140526.Client(config);
        // ...
        return null;
    }
}
~~~

Consequences:

- Creates multiple HTTP connection pools/transport resources.
- Fetches/refreshes STS credentials unnecessarily.
- Increases latency and memory/connection usage.
- Makes consistent retry budgets, timeouts, and metrics difficult.
- Can exhaust Credential provider or OpenAPI quotas under higher traffic.

Java SDK V2.0 integration docs state that **service Client instances are thread-safe and should be reused**. The Credentials tool also recommends singleton usage to leverage credential caching.

### 10.2. `application.yml` for Spring Boot

~~~yaml
app:
  alibaba:
    ecs:
      region: ap-southeast-1
      endpoint: ecs.ap-southeast-1.aliyuncs.com
      network: public # lab only; production usually private if route supported
      connect-timeout-ms: 5000
      read-timeout-ms: 10000
~~~

**Never place** `accessKeyId`, `accessKeySecret`, STS tokens, or proxy passwords in configuration files committed to Git. Values like `region` and `endpoint` are not secrets, but still require review because a wrong endpoint can route traffic to the wrong region.

To override per environment:

~~~bash
# Example Linux container / ECS LAB environment, no credentials.
export APP_ALIBABA_ECS_REGION="ap-southeast-1"
export APP_ALIBABA_ECS_ENDPOINT="ecs-vpc.ap-southeast-1.aliyuncs.com"
export APP_ALIBABA_ECS_NETWORK="vpc"
~~~

**Spring Boot relaxed binding** typically maps environment variable names to property names, though you should verify framework version naming at runtime. Avoid starting the app with an unrecognized host not on the platform allowlist.

### 10.3. OpenAPI Configuration Beans

~~~java
package com.example.learning.cloud;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaEcsClientConfiguration {

    @Bean
    public com.aliyun.credentials.Client alibabaCredentials()
            throws Exception {
        // Default chain: OIDC, ECS RAM role, env AK/STS, etc.
        // Provider chain resolves based on runtime/configured priority.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsOpenApiClient(
            com.aliyun.credentials.Client credentials,
            @Value("${app.alibaba.ecs.region}") String region,
            @Value("${app.alibaba.ecs.endpoint}") String endpoint,
            @Value("${app.alibaba.ecs.connect-timeout-ms:5000}")
                    int connectTimeoutMs,
            @Value("${app.alibaba.ecs.read-timeout-ms:10000}")
                    int readTimeoutMs
    ) throws Exception {
        validate(region, endpoint);

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS")
                .setConnectTimeout(connectTimeoutMs)
                .setReadTimeout(readTimeoutMs)
                .setMaxIdleConns(10);

        return new com.aliyun.ecs20140526.Client(config);
    }

    private void validate(String region, String endpoint) {
        if (!"ap-southeast-1".equals(region)) {
            throw new IllegalStateException("Unsupported ECS region");
        }
        if (!"ecs.ap-southeast-1.aliyuncs.com".equals(endpoint) &&
            !"ecs-vpc.ap-southeast-1.aliyuncs.com".equals(endpoint)) {
            throw new IllegalStateException("Unexpected ECS endpoint");
        }
    }
}
~~~

**Explanation:**

- Spring instantiates `alibabaCredentials` and `ecsOpenApiClient` **once** under the default singleton bean scope.
- `Config` uses no hard-coded keys.
- Configuration fails fast on endpoints outside the allowlist.
- You can switch to the VPC endpoint in production once routing is verified; client identity stays the same.
- Each application instance/Pod still holds **its own bean**, not a singleton shared across machines.
- When multiple services/regions are needed, separate providers/factories; do not share one bean and mutate `config.endpoint` per request.

**In environments where another module already defines a Credentials Client bean**, you may need qualifiers or a single bean owner to avoid duplicate beans. This code is a standalone example; verify Spring Boot app packaging and your project's dependency versions.

### 10.4. Service Uses SDK Only, Without Constructing Endpoints

~~~java
package com.example.learning.cloud;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class EcsInventoryService {
    private final Client client;
    private final String region;

    public EcsInventoryService(
            Client client,
            @Value("${app.alibaba.ecs.region}") String region) {
        this.client = client;
        this.region = region;
    }

    public String listFirstPageSummary() throws Exception {
        DescribeInstancesRequest req =
                new DescribeInstancesRequest()
                        .setRegionId(region)
                        .setPageNumber(1)
                        .setPageSize(10);

        RuntimeOptions opts = new RuntimeOptions();
        opts.connectTimeout = 3_000;
        opts.readTimeout = 8_000;
        opts.autoretry = true;
        opts.maxAttempts = 3;

        DescribeInstancesResponse resp =
                client.describeInstancesWithOptions(req, opts);
        return "Region=" + region
                + ", totalInstances=" + resp.body.getTotalCount();
    }
}
~~~

Do not expose this service via a public endpoint to everyone; **reading ECS metadata is an infrastructure management privilege** requiring application-level AuthN/AuthZ and rate limiting. If a learner dashboard is needed, **never allow HTTP clients to pass raw `RegionId` or account context**.

### 10.5. Health Checks Should Not Spam OpenAPI

An `/actuator/health` endpoint calling `DescribeInstances` every 5 seconds from 100 Pods generates thousands of OpenAPI calls and easily triggers throttling and observability costs. Better approach:

- Liveness: verifies the app JVM/threads/process are running.
- Readiness: verifies the app has its configuration and required internal dependencies, without necessarily probing OpenAPI every time.
- Synthetic integration probe: runs **one read-only OpenAPI call** on a slow cadence, with a deadline and alerts.
- Cache inventory snapshots if the business tolerates staleness of a few seconds/minutes.
- Set rate/concurrency budgets at the service layer, without conflating health with cloud admin privileges.

## 11. Multi-Region: One Client per Scope Instead of Mutating Endpoints

### 11.1. Why Is a Per-Region Client Pool Needed?

An admin dashboard may need to display ECS instances in Singapore, Tokyo, and Jakarta. If multiple threads share **one client** and keep changing `Config.endpoint`, a race occurs:

~~~text
Thread A wants Singapore:
  set endpoint Singapore

Thread B wants Tokyo:
  set endpoint Tokyo

Thread A sends DescribeInstances RegionId Singapore
  but endpoint might now target Tokyo.
~~~

**Do not update mutable `Config` on an active client.** Use immutable configuration when constructing the client.

### 11.2. Verified Region Catalog

~~~java
package com.example.learning.cloud;

import java.util.Map;

public final class EcsEndpointCatalog {
    private EcsEndpointCatalog() {}

    public record EndpointSet(String publicEndpoint,
                              String vpcEndpoint) {}

    public static final Map<String, EndpointSet> REGIONS = Map.of(
        "ap-southeast-1",
        new EndpointSet(
            "ecs.ap-southeast-1.aliyuncs.com",
            "ecs-vpc.ap-southeast-1.aliyuncs.com"),
        "ap-southeast-5",
        new EndpointSet(
            "ecs.ap-southeast-5.aliyuncs.com",
            "ecs-vpc.ap-southeast-5.aliyuncs.com"),
        "ap-northeast-1",
        new EndpointSet(
            "ecs.ap-northeast-1.aliyuncs.com",
            "ecs-vpc.ap-northeast-1.aliyuncs.com")
    );
}
~~~

These three hostname pairs come from the **ECS Endpoints 28/10/2026** table. When adding a region, do not use string concatenation; verify on the product page and review the catalog.

### 11.3. Thread-Safe Factory/Cache

~~~java
package com.example.learning.cloud;

import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class RegionalEcsClients {
    private final com.aliyun.credentials.Client credentials;
    private final boolean privateNetwork;
    private final ConcurrentMap<String, Client> clients =
            new ConcurrentHashMap<>();

    public RegionalEcsClients(
            com.aliyun.credentials.Client credentials,
            boolean privateNetwork) {
        this.credentials = credentials;
        this.privateNetwork = privateNetwork;
    }

    public Client forRegion(String region) {
        EcsEndpointCatalog.EndpointSet ep =
                EcsEndpointCatalog.REGIONS.get(region);
        if (ep == null) {
            throw new IllegalArgumentException("Region not approved");
        }

        return clients.computeIfAbsent(region, r -> {
            String endpoint = privateNetwork
                    ? ep.vpcEndpoint() : ep.publicEndpoint();
            try {
                Config config = new Config()
                        .setCredential(credentials)
                        .setRegionId(r)
                        .setEndpoint(endpoint)
                        .setProtocol("HTTPS");
                return new Client(config);
            } catch (Exception e) {
                throw new IllegalStateException(
                    "Failed to create ECS client for " + r, e);
            }
        });
    }
}
~~~

**Property:** if the factory has `privateNetwork=true`, all cached clients use VPC endpoints from the catalog. If different network types are needed per region, **include network type in the cache key** or create separate factories; never reuse the same region key for both public and VPC.

### 11.4. Service Calling Multiple Regions

~~~java
for (String region : EcsEndpointCatalog.REGIONS.keySet()) {
    Client client = regionalEcsClients.forRegion(region);

    DescribeInstancesRequest request =
        new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);

    DescribeInstancesResponse response =
        client.describeInstancesWithOptions(
            request, new RuntimeOptions());

    // Process each region; do not log full metadata unnecessarily.
    System.out.println(region + " has "
        + response.body.getTotalCount() + " ECS instances");
}
~~~

This snippet requires imports, the `regionalEcsClients` variable, and permission policies for all 3 regions; it is a **method snippet**, not a standalone runnable class. Production applications need **rate limiting, pagination, and partial-region failure handling**. Do not fail the entire dashboard when Tokyo times out if Singapore still returns data, unless the business contract demands all-or-nothing.

### 11.5. Multi-Account Is More Than Changing Endpoints

If data spans **multiple Alibaba Cloud accounts**, the client pool key needs:

~~~text
(clientIdentity/account/assumedRole, product, regionId, networkType, endpoint)
~~~

A credentials client with a RAM role in **account A** does not automatically have permission to manage account B. Cross-account access requires **AssumeRole/trust policies/ExternalId (where appropriate)** and least-privilege roles. Do not "switch endpoints" hoping to access another account.

### 11.6. User-Input Requests Must Pass Through Authorization

Suppose a user picks "Tokyo" in the dashboard:

1. Spring Security verifies the caller belongs to an ops team/tenant allowed to view Tokyo.
2. Map "Tokyo" → `ap-northeast-1` via the allowlisted catalog.
3. Select the scoped role/client for that account/region.
4. Call **read-only** `DescribeInstances` with pagination.
5. Redact metadata and record an audit log.
6. Never allow HTTP callers to supply endpoint hostnames or AccessKeys to the server.

## 12. Alternative Endpoint Resolution by Region

### 12.1. Short Configuration with Region Only

~~~java
com.aliyun.credentials.Client creds =
    new com.aliyun.credentials.Client();

Config config = new Config()
    .setCredential(creds)
    .setRegionId("cn-hangzhou");

Client ecs = new Client(config);
~~~

If the product SDK has an `endpointMap` or matching rule, the client can resolve the endpoint automatically. Otherwise, an endpoint-missing or invalid-region error occurs. In production, **prefer explicit verified endpoints** so network paths remain predictable.

### 12.2. `setNetwork("vpc")` Does Not Replace Explicit Endpoints in All Cases

Java V2.0 provides `Config.setNetwork("vpc")` and `Config.setSuffix(...)` to assist endpoint construction during region resolution. Example:

~~~java
Config config = new Config()
    .setCredential(creds)
    .setRegionId("ap-southeast-1")
    .setNetwork("vpc");
~~~

However:

- **Prefer `setEndpoint("ecs-vpc.ap-southeast-1.aliyuncs.com")`** for ECS VPC per the specific endpoint documentation page.
- `setNetwork("vpc")` does not mean private routing is ready.
- Some products use `intranet` or `accelerate` specifically; **SLS** has special cases.
- If `endpointMap` resolves a public host and the resolver does not handle the network type as you expect, verify with an actual call rather than guessing from a property.
- Never combine `setEndpoint("public-host")` with `setNetwork("vpc")` expecting the SDK to override the explicit endpoint.

### 12.3. Service Examples Beyond ECS

| Product | API/client | Endpoint to Look Up |
| --- | --- | --- |
| ECS | `ecs20140526.Client` | Regional ECS public/VPC table |
| VPC | `vpc20160428.Client` | VPC OpenAPI regional endpoints |
| RDS management | RDS service V2.0 SDK | Region + RDS OpenAPI endpoint, **not JDBC** |
| RAM/STS | IAM/STS SDK | Centralized/service endpoints per scope |
| EventBridge | EventBridge product SDK | Regional EventBridge OpenAPI endpoint |
| OSS | OSS Java SDK V2 | **OSS regional object endpoint** and dedicated signing/region config |
| FC | Function Compute SDK/OpenAPI | FC service endpoint + distinct endpoint version |
| SLS | SLS SDK/OpenAPI | Special `intranet`/`accelerate` network types |

**Never take an ECS endpoint and apply it to OSS.** An object URL like `https://bucket.oss-ap-southeast-1.aliyuncs.com/file.pdf` cannot be used as an ECS `DescribeInstances` endpoint.

## 13. HTTP Timeouts, Retries, TLS, Proxies, and Connection Pools

### 13.1. Defaults and Configuration Precedence

Per Java V2.0 docs:

| Feature | Default | Precedence |
| --- | --- | --- |
| Protocol | HTTPS | Config |
| Connect timeout | 5,000 ms | RuntimeOptions → Config → default |
| Read timeout | 10,000 ms | RuntimeOptions → Config → default |
| Automatic network retry | Disabled | RuntimeOptions → default |
| Attempts when retry enabled | 3 (per docs) | RuntimeOptions |
| TLS certificate validation | Enabled | `RuntimeOptions.ignoreSSL=false` |
| Idle connections | 5 default | Config/RuntimeOptions per API |
| Idle connection lifetime | 10 seconds (per connection pool docs) | SDK implementation |
| Proxy | Unused unless specified | Config/RuntimeOptions |

Never copy `ignoreSSL=true` from a debug snippet into production. When using an HTTPS client behind a corporate proxy, fix the CA chain/hostname properly instead of disabling verification.

### 13.2. Timeout Budget per Use Case

Read-only inventory:

~~~text
HTTP service deadline (total)    = 3 seconds (example)
ECS connect timeout              = 0.5 seconds
ECS read timeout                 = 1.0 seconds
Client retries                   = 0-1 bounded retries in 3s budget
Application fallback             = recent cached inventory with stale label
~~~

Numbers are **hypothetical design values**; if `RuntimeOptions` allows 3 attempts of 1s readTimeout each plus connection overhead, **the 3s deadline can be exceeded**, requiring application-level cancellation/time-budget enforcement.

Large resource-creation operations often have **long-running eventual completion**, yet the OpenAPI HTTP call itself should not wait unboundedly. Use an operation ID + bounded polling per API docs rather than holding an HTTP request open for minutes.

### 13.3. Choosing Retries by Error Type

| Error | Auto-Retry? | Notes |
| --- | --- | --- |
| TCP reset/temporary network | Yes, bounded | Retry SDK network exception |
| Connect timeout | Yes if idempotent | Recheck VPC path |
| HTTP 429/Throttling | Backoff per API guidance | Rate limiting, jitter |
| HTTP 500/503 | Depends on operation/idempotency | Check for ambiguous side effects |
| `UnauthorizedOperation` / 403 | Never blindly | Fix RAM policy/role |
| `InvalidRegionId` / invalid parameter | No | Fix request/region |
| Wrong endpoint hostname | No | Fix Config DNS/endpoint |
| TLS cert invalid | No | Fix truststore/cert |
| `DescribeInstances` read-only | Bounded retry usually safe | OpenAPI quota still applies |
| `RunInstances`/`DeleteInstance` | Never retry unconditionally | `ClientToken`/API idempotency and reconcile |

### 13.4. Optimizing the Connection Pool

Java V2.0 `Configure HTTP connection pool` docs:

~~~java
Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
    .setMaxIdleConns(10);
~~~

- Do not create 1,000 clients at startup when the app only calls 2 regions.
- Monitor sockets, latency, thread usage, and throttling.
- Do not confuse `maxIdleConns` with max in-flight requests, request queue size, or API quota.
- Measure actual capacity when running multiple Spring Boot pods, since each Pod owns an independent pool.
- Do not create one client per user/tenant when fewer assumed-role scopes and proper policies suffice.

### 13.5. Proxy/noProxy

If the environment requires a proxy:

~~~java
Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
    .setHttpsProxy("https://proxy.example.internal:8443")
    .setNoProxy("ecs-vpc.ap-southeast-1.aliyuncs.com");
~~~

**These illustrate API fields**; `proxy.example.internal` is not a real proxy. Avoid putting passwords directly in proxy URIs; retrieve them from a secret manager using supported client methods. When running in a VPC, verify `noProxy` so private endpoints are not routed through a public proxy unintentionally.

### 13.6. Retry Budgets and Indirect Costs

For example, 50 pods × 20 calls/s = **1,000 OpenAPI calls/s**. If each request hits a network error and retries twice more, that becomes **3,000 attempted calls/s**, causing throttling/quota exhaustion, latency, and log noise. Controls:

- Cache inventory snapshots per freshness SLA.
- Rate limit/circuit break per region and operation.
- Batch/paginate per API capabilities.
- Avoid overly frequent synthetic health checks.
- Add jitter to recurring audits.
- Alert on API throttling, unexpected retry spikes, and auth failures.

## 14. Troubleshooting: Isolating Bugs in Java, Credentials, or Endpoints

### 14.1. Layered Decision Flow

~~~mermaid
flowchart TD
    START["Java OpenAPI call failed or returned empty"] --> SDK{"Dependencies / JDK compatible?"}
    SDK -->|"No"| BUILD["SDK version, Maven tree, Java compiler"]
    SDK -->|"Yes"| CREDS{"Credentials chain resolved?"}
    CREDS -->|"No"| ID["System props, env, OIDC, ECS RAM role, STS"]
    CREDS -->|"Yes"| DNS{"Endpoint hostname resolves?"}
    DNS -->|"No"| HOST["Verified product/region endpoint and DNS"]
    DNS -->|"Yes"| TCP{"TCP HTTPS 443 and TLS works?"}
    TCP -->|"No"| NET["VPC route, SG, proxy, CA, truststore"]
    TCP -->|"Yes"| RAM{"Authorized for action/resource?"}
    RAM -->|"No"| POLICY["RAM identity, action, resource, conditions"]
    RAM -->|"Yes"| REGION{"Config region, endpoint, request RegionId aligned?"}
    REGION -->|"No"| FIX["Fix endpoint/region/version mismatch"]
    REGION -->|"Yes"| RESP["Response filters, pagination, account scope"]
    RESP --> DONE["Record sanitized RequestId and result"]
~~~

If `TotalCount=0` when OpenAPI succeeds, verify the account/region and filters before suspecting permissions. If `UnknownHostException` occurs, escalating RAM permissions targets the wrong layer.

### 14.2. Symptom Table

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| `Cannot find symbol Config` | Import/missing Tea SDK | `com.aliyun.teaopenapi.models.Config` |
| `DefaultAcsClient` class not found | Mixing Classic V1/V2 | Check Maven artifact and imports |
| `NoSuchMethodError` / `NoSuchFieldError` | Transitive dependency conflict | Maven dependency tree, runtime classpath |
| `release version 17 not supported` | Maven running an older JDK | `mvn -version`/Java toolchain |
| `Could not find artifact` | Wrong artifact/version | SDK Center/Maven Central |
| `unable to get credentials from any provider` | Missing AK/STS/OIDC/RAM role | Provider chain and runtime env |
| `Failed to get RAM session credentials` | ECS metadata role/IMDS config | Role attachment, IMDS mode |
| `InvalidAccessKeyId` | Wrong, disabled, or expired key | Credential source/rotation |
| `SignatureDoesNotMatch` | Secret/token/signature/time/hostname | STS session, clock, exact endpoint |
| `UnauthorizedOperation` / 403 | RAM action/resource/conditions deny | Role, policy, account |
| `AccessKey network restriction denied` | Source IP outside allowlist | AK network policy |
| `UnknownHostException` / NXDOMAIN | Wrong endpoint/DNS | Endpoint table, DNS resolver |
| TCP connect timeout | SG/NACL/VPC route/NAT/proxy | Network path to host:443 |
| Read timeout | Slow response or low timeout | Deadline, downstream p99 |
| `SSLHandshakeException` / PKIX | CA/hostname/truststore/proxy TLS | Cert chain, **do not disable** TLS validation |
| `Unexpected response code for CONNECT` | Invalid HTTP proxy tunnel | Proxy type and authentication |
| `Specified api is not found` / 404 | Wrong product API/endpoint/version | OpenAPI Developer Portal |
| `SDK.InvalidRegionId` | Wrong region or SDK lacks mapping | Region ID, SDK release, explicit endpoint |
| `config.endpoint can not be empty` | Could not resolve endpoint | Explicit verified hostname |
| `ThrottlingException` | API flow control/quota | Rate limit/cache/backoff |
| `TotalCount=0` | No ECS in account/region, wrong filters | Regional console, request pagination |
| Public works, VPC fails | Unstable private route/DNS/SG | VPC endpoint reachability |
| Staging works, production fails | Credential precedence/config drift | Compare sanitized config and principal |

### 14.3. Checking Dependency Conflicts

The Alibaba Cloud Java SDK FAQ updated **22/10/2026** recommends checking the dependency tree for version conflicts:

~~~bash
# Commands for learners in a test project; workers do not run builds.
mvn -version
mvn dependency:tree
mvn dependency:tree -Dincludes=com.aliyun
~~~

The Spring Boot BOM can affect HTTP/JSON/transitive Tea library versions. If artifacts download cleanly yet runtime throws `NoSuchMethodError`, inspect the **actual runtime classpath**, not just `pom.xml`.

### 14.4. RequestId, Region, and Identity in Logs

**OpenAPI RequestId** enables server-side request lookup. **Spring traceId** links the business call chain. **ECS instanceId** identifies the resource. These are three distinct IDs.

Example sanitized structured log:

~~~json
{
  "time": "2026-11-29T05:00:00Z",
  "application": "learning-platform-ops",
  "operation": "Ecs.DescribeInstances",
  "region": "ap-southeast-1",
  "endpointType": "vpc",
  "endpointHost": "ecs-vpc.ap-southeast-1.aliyuncs.com",
  "result": "ERROR",
  "errorCategory": "OPENAPI_UNAUTHORIZED",
  "requestId": "<sample-id>",
  "traceId": "trace-lab-101",
  "latencyMs": 108
}
~~~

Never log AccessKey secrets, STS tokens, signed authorization headers, full ECS metadata/IPs, or private proxy credentials. If error messages contain request internals, apply redaction before shipping to SLS.

### 14.5. Comparing Against OpenAPI Explorer

If the same API succeeds in **OpenAPI Explorer** but fails in Java, compare:

1. Product and API version.
2. Region ID/endpoint/network type.
3. Explorer's identity/account vs. the app's actual ECS RAM role/STS.
4. Exact request parameters, filters, and pagination.
5. DNS/VPC path differences between the portal and runtime.
6. Token expiry, signed timestamp, and credentials chain precedence.
7. SDK artifact and transitive versions.

**OpenAPI Explorer success does not prove an ACK Pod has the same route or permissions.** Never copy user credentials from the console into Git to "sync" two environments.

## 15. Security, IAM Governance, and Production Operations

### 15.1. Three Independent Guardrails

~~~mermaid
flowchart LR
    CONFIG["Approved region+endpoint catalog"] --> CLIENT["ECS Java SDK Client"]
    ROLE["ECS RAM role / OIDC"] --> STS["Temporary credentials"]
    STS --> CLIENT
    CLIENT --> HTTPS["TLS + VPC/public route"]
    HTTPS --> OPENAPI["ECS OpenAPI"]
    OPENAPI --> IAM["RAM action/resource/conditions"]
    IAM --> RESOURCE["Regional ECS resources"]
    AUDIT["ActionTrail, SLS, app metrics"] -. "Record control-plane calls" .-> OPENAPI
~~~

- **Network:** public/VPC endpoint, DNS, SG, proxy, TLS.
- **Authentication:** RAM role/OIDC/STS and provider chain.
- **Authorization:** RAM action/resource/conditions, approved regions, and account trust.

Opening a VPC route does not grant `ecs:DescribeInstances`. Having IAM permissions still fails if DNS is broken. And having permission to list instances does not authorize exposing metadata to learners.

### 15.2. Scoping Policies

The `ecs:DescribeInstances` policy with `Resource:"*"` in section 6 illustrates broad read-only capability. Per **DescribeInstances API authorization reference** updated **10/09/2026**, the API supports **resource-level ARNs for ECS instances** and the `ResourceOwner` condition.

Production reviews should therefore check:

- Can region/account/instance ARNs be scoped with the exact syntax?
- Is the exact action `ecs:DescribeInstances`; are there dependent actions?
- Which condition keys does this API support?
- Does the role trust policy for ECS/ACK specify the right principal?
- Is there an organization deny boundary blocking cross-region/cross-account calls?
- Does the application enforce an approved region allowlist to reduce mistakes?

**Never grant `AdministratorAccess` to fix a 403** without knowing the exact principal and action.

### 15.3. Provider Chain Precedence Is a Security Control

~~~text
Production ECS:
  Role attached      = learning-inventory-readonly
  Environment AK     = leftover staging AK
  Default provider   = environment credentials earlier than ECS role
  Actual API caller  = staging AK, not ECS role
~~~

Remove unintended environment/system properties holding credentials; use explicit roles/OIDC when determinism is needed, and verify principal/account via organization-approved identity APIs. Never write raw credentials to logs.

### 15.4. ActionTrail and OpenAPI Logs

**ActionTrail** records activities across console/OpenAPI/developer tools. **ActionTrail** documentation updated 15/06/2026 notes management events are retained by default for roughly **90 days**; **data events** are not automatically collected/stored unless a corresponding trail is enabled.

**OpenAPI log query** documentation updated 20/06/2026 introduces usage statistics and log queries via ActionTrail. **Do not assume every read-only API call produces an audit entry**; event support, account config, and ingestion delay must all be checked.

To investigate:

- Retrieve product/region/action/RequestId from application logs.
- Check API call usage statistics in OpenAPI Explorer.
- Query collected events in the ActionTrail console.
- For longer retention, configure delivery to SLS/OSS per policy.
- Never paste AccessKey secrets, PII, or sensitive metadata into tickets.

### 15.5. Credential Rotation and Endpoint Cutover

**Credential rotation:**

1. Update the role/secret at the supported source.
2. Providers with STS refresh automatically near expiry.
3. If using a long-lived AK, redeploy/reload clients as needed; static copies do not update themselves.
4. Run a read-only `DescribeInstances` check and monitor 401/403s.
5. Revoke the old AK after verification, except in compromise cases where immediate revocation is required.

**Endpoint cutover:**

1. Review product/region/data residency and the hostname table.
2. Update the catalog/config version.
3. Instantiate a new client instead of mutating a shared client.
4. Canary a read-only call; monitor errors/latency.
5. Roll out gradually across ECS/ACK/SAE with a rollback plan.
6. Never fail over to another region to fix a timeout when resources actually live in the original region.

### 15.6. Dependencies, Costs, and Observability

- Pin `ecs20140526` and `credentials-java` versions; audit CVEs/transitive dependencies.
- Never use literal `latest-version` as a Maven version.
- Keep JDK security updates and TLS hostname/CA validation current.
- Monitor OpenAPI throttling/rates, retry amplification, and connection pool usage.
- Track NAT/cross-region networking, PrivateLink (if used), proxy/SLS/CloudMonitor costs.
- Limit synthetic healthcheck OpenAPI call frequency.
- Protect the endpoint catalog as infrastructure config, even though hostnames are not secrets.
- Require peer review on endpoint/role/region change tickets.

### 15.7. Production Anti-Patterns

Do not:

- Hard-code root AccessKeys in `Config`/Dockerfiles/Git.
- Instantiate a `new Credentials Client()` on every request.
- Accept user-supplied arbitrary hostnames as endpoints.
- Blindly append `-vpc` for every product.
- Set `ignoreSSL=true` when certificates fail validation.
- Let SDKs retry resource create/delete operations infinitely.
- Use a shared mutable client that swaps endpoints per user request.
- Let human-facing dashboards return raw `DescribeInstancesResponse.body.toMap()`.
- Fall back to a different region without accounting for data location.
- Grant `AliyunECSFullAccess` to an inventory-only read app.

## 16. Lab A: ECS OpenAPI Public Endpoint, Safe Read

### 16.1. Objective

Use a **Java 17 Maven project** to call `DescribeInstances` for Singapore via the **ECS public OpenAPI endpoint** with an authorized identity. This lab **does not create, modify, or delete ECS instances**.

| Item | Value |
| --- | --- |
| API | `Ecs 2014-05-26 / DescribeInstances` |
| Region | `ap-southeast-1` |
| Public endpoint | `ecs.ap-southeast-1.aliyuncs.com` |
| SDK | `com.aliyun:ecs20140526` V2.0 |
| Credential | RAM user/test role with ECS read permission |
| Java/Maven | JDK 17, Maven 3.x |
| Result | API success, `TotalCount` ≥ 0 |
| Safety | No root AK, no metadata leaks, no resource modifications |

### 16.2. Step A1 — Prepare Identity

1. Log into an approved test account and select the Singapore region.
2. Use a RAM role/user with only `ecs:DescribeInstances` under an appropriately scoped policy.
3. If running on a laptop, use **temporary STS credentials** if your organization provides them; never create a root AK.
4. If an AccessKey must be used in the lab, pass it via secure environment/secret injection per policy, never echoing it to logs.
5. Never paste credentials into chat, issues, READMEs, screenshots, or Git.

### 16.3. Step A2 — Create the Project

Use the `pom.xml` from section 5.2. Create the classes in package:

~~~text
src/main/java/com/example/learning/alibaba/
  EcsClientFactory.java
  DescribeEcsInstancesLab.java
~~~

Commands **for learners**:

~~~bash
# Inside the LAB project directory containing pom.xml
java -version
mvn -version
mvn dependency:tree
mvn package -DskipTests
~~~

In CI/production, never skip tests when a test suite exists; `-DskipTests` is shown here only to illustrate verifying initial lab compilation.

### 16.4. Step A3 — Verify Configuration

~~~text
Credentials  = DefaultCredentialsProvider chain (approved)
Config.regionId  = ap-southeast-1
Config.endpoint  = ecs.ap-southeast-1.aliyuncs.com
Request.RegionId = ap-southeast-1
Protocol = HTTPS
Action   = DescribeInstances
~~~

Note that **selecting a region in the console does not automatically set `Request.RegionId` in Java code**. You must pass the exact value in your application.

### 16.5. Step A4 — Call the API

Run `DescribeEcsInstancesLab.main` or `EcsInventoryService.listFirstPageSummary()` in Spring Boot:

- A successful request with `TotalCount=0` is a **valid result** if the account has no ECS instances.
- A successful request with `TotalCount>0` proves data was queried within scope, not that update/delete permissions exist.
- Capture `RequestId` for troubleshooting without dumping full metadata.
- Record runtime SDK version, endpoint type, region, latency, and error code on failure.

### 16.6. Step A5 — Negative Tests

| Test | Scenario | Expected |
| --- | --- | --- |
| A1 | Valid region/endpoint/role | Success |
| A2 | Region outside allowlist `unknown-region` | Factory fail-fast |
| A3 | Test principal lacking `ecs:DescribeInstances` | AuthZ deny |
| A4 | Unresolvable wrong hostname | DNS error |
| A5 | Valid endpoint with zero ECS instances | Success `TotalCount=0` |
| A6 | Public endpoint with no network egress | Connect timeout |
| A7 | Remove permitted lab credential source | Provider-chain error |
| A8 | Wrong product endpoint | API/HTTP protocol error |
| A9 | Request `RegionId` differs from Config region | Mismatch; no auto-routing |
| A10 | Non-existent SDK artifact version | Maven resolution failure |

Negative test A3 must use a **separate lab principal**, never revoke RAM rights from a production service.

### 16.7. Results to Record

~~~yaml
# Lab worksheet, NOT an Alibaba Cloud OpenAPI payload.
labA:
  service: ECS
  sdkGeneration: V2
  endpoint: ecs.ap-southeast-1.aliyuncs.com
  regionId: ap-southeast-1
  credentialMode: "<RAM role / OIDC / STS / scoped AK>"
  observed:
    sdkDependencyResolved: "<pass/fail>"
    describeInstancesSucceeded: "<pass/fail>"
    emptyResultHandled: "<pass/fail>"
    denyWithoutPermission: "<pass/fail>"
    invalidRegionRejected: "<pass/fail>"
    wrongHostnameRejected: "<pass/fail>"
  security:
    secretsInLogs: "<measured>"
    reviewer: "<owner>"
~~~

## 17. Lab B: ECS RAM Role + VPC Endpoint

### 17.1. Objective

Call the same `DescribeInstances` API from a Java app running on an **ECS or ACK test node** inside a **VPC with routing to the ECS VPC API endpoint**. Do not use public endpoints or long-lived credentials when a role provider is available.

~~~mermaid
flowchart LR
    APP["ECS / ACK lab workload"] --> IMDS["RAM Role / OIDC STS"]
    IMDS --> SDK["Credentials tool + ECS V2 Client"]
    SDK --> NET["VPC DNS + routing + HTTPS 443"]
    NET --> EP["ecs-vpc.ap-southeast-1.aliyuncs.com"]
    EP --> IAM["RAM authorize ecs:DescribeInstances"]
    IAM --> ECS["Singapore ECS resources"]
~~~

### 17.2. Network/Security Preflight

| Condition | Check |
| --- | --- |
| Region | Workload and endpoint match `ap-southeast-1` |
| Endpoint | `ecs-vpc.ap-southeast-1.aliyuncs.com` |
| Network | VPC routes, vSwitch/SG egress, DNS |
| Protocol | HTTPS 443, TLS certificate validated |
| Credential | ECS RAM role or workload OIDC/STS |
| Permissions | Approved-scope `ecs:DescribeInstances` |
| Proxy | Prevent VPC requests from routing out via a public proxy unexpectedly |
| Security | No public endpoint fallback bypassing policy |
| Test | Authorized read and negative IAM deny |

### 17.3. Step B1 — Attach RAM Role

1. Create a test role trusting ECS (or an ACK OIDC role per cluster capabilities).
2. Grant the required `DescribeInstances` permission in the account/region.
3. Attach the role to the instance or ServiceAccount using the product-supported mechanism.
4. Remove unnecessary AccessKey env/system properties so the default chain does not prioritize them accidentally.
5. Verify the role/metadata credential provider issues STS tokens and refreshes.
6. Never print STS tokens to stdout, files, or screenshots.

### 17.4. Step B2 — Verify Routing

From the **ECS/ACK lab** runtime:

~~~bash
ECS_VPC_HOST="ecs-vpc.ap-southeast-1.aliyuncs.com"
nslookup "$ECS_VPC_HOST"
nc -vz "$ECS_VPC_HOST" 443
openssl s_client -connect "$ECS_VPC_HOST:443" \
  -servername "$ECS_VPC_HOST" -verify_return_error
~~~

**Note:** these are DNS/TCP/TLS diagnostics; they do not verify RAM permissions. If the app uses a corporate proxy, verify `noProxy`/private routing accordingly.

### 17.5. Step B3 — Select the VPC Endpoint in Config

~~~java
com.aliyun.credentials.Client creds =
        new com.aliyun.credentials.Client();

Config config = new Config()
        .setCredential(creds)
        .setRegionId("ap-southeast-1")
        .setEndpoint("ecs-vpc.ap-southeast-1.aliyuncs.com")
        .setProtocol("HTTPS");

com.aliyun.ecs20140526.Client ecs =
        new com.aliyun.ecs20140526.Client(config);
~~~

Execute `DescribeInstancesRequest.setRegionId("ap-southeast-1")` and read `TotalCount`.

### 17.6. Step B4 — Negative Tests

- From a **machine without a VPC route**, the VPC endpoint should fail resolution or connection; do not expect the SDK to fall back to public.
- Use a principal with network access lacking `DescribeInstances`: OpenAPI must deny.
- Switch to a public hostname with outbound Internet blocked: never open NAT/SG to "fix" it if architecture requires private access.
- Test the credentials tool when no ECS role is attached: expect a provider chain/IMDS error, not an endpoint error.
- Test a mismatched certificate hostname (in an authorized TLS lab): must be rejected without `ignoreSSL`.
- Rotate role credentials/wait for refresh in the test environment: long-running apps must keep reading per policy.

### 17.7. Step B5 — Comparison

| Criterion | Public | VPC |
| --- | --- | --- |
| Endpoint | `ecs.ap-southeast-1.aliyuncs.com` | `ecs-vpc.ap-southeast-1.aliyuncs.com` |
| Transport | HTTPS | HTTPS |
| RAM permission | Required | Required |
| Default credential chain | Same mechanism for same identity | Same mechanism for same identity |
| Client `RegionId` | `ap-southeast-1` | `ap-southeast-1` |
| Route requirement | Public Internet path allowed | Private VPC path allowed |
| Common errors | Proxy/NAT/egress | DNS/SG/VPC route |
| Automatic public fallback | Not by default | Not by default |
| Security | IAM/TLS/egress policies | IAM/TLS/private routing |

**A VPC endpoint does not grant extra permissions to read ECS.** If public succeeds and VPC fails, inspect **networking** first instead of granting RAM FullAccess.

## 18. Lab C: Multi-Region Endpoint Catalog and Mismatch Testing

### 18.1. Objective

Use `EcsEndpointCatalog` and `RegionalEcsClients` from section 11 to read one page of ECS instances from **Singapore**, **Tokyo**, and **Jakarta**, confirming no client/region races occur and verifying rejection of unapproved regions.

### 18.2. Prepare the Catalog

| Region | Public Hostname | VPC Hostname |
| --- | --- | --- |
| Singapore `ap-southeast-1` | `ecs.ap-southeast-1.aliyuncs.com` | `ecs-vpc.ap-southeast-1.aliyuncs.com` |
| Tokyo `ap-northeast-1` | `ecs.ap-northeast-1.aliyuncs.com` | `ecs-vpc.ap-northeast-1.aliyuncs.com` |
| Jakarta `ap-southeast-5` | `ecs.ap-southeast-5.aliyuncs.com` | `ecs-vpc.ap-southeast-5.aliyuncs.com` |

Endpoint tables are from ECS documentation dated **28/10/2026**. Resources in different regions may belong to the same account but still require proper permissions.

### 18.3. Step C1 — Create Factory by Network Type

- Use a verified credentials provider.
- Create a `RegionalEcsClients` instance for public or VPC; do not mix network modes under the same cache key.
- Instantiate a client per region from the catalog via `computeIfAbsent`.
- Never accept raw endpoint hostnames from REST queries.
- Apply a rate cap across multiple regions; test each region individually before running in parallel.

### 18.4. Step C2 — Run Read-Only Across Regions

~~~java
// Snippet inside a service class with regionalClients injected.
for (String region : EcsEndpointCatalog.REGIONS.keySet()) {
    var client = regionalClients.forRegion(region);
    var req = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);
    var resp = client.describeInstancesWithOptions(
            req, new RuntimeOptions());

    System.out.println(region
            + ": count=" + resp.body.getTotalCount());
}
~~~

This snippet requires `DescribeInstancesRequest` and `RuntimeOptions` imports and an initialized `regionalClients`; it is not a standalone Java file. If one region returns 403, other regions **can still return results** if the app handles partial failures instead of aborting the whole loop.

### 18.5. Step C3 — Region/Endpoint Negative Tests

| Test | Configuration | Expected |
| --- | --- | --- |
| C1 | Singapore region + Singapore endpoint | Success |
| C2 | Tokyo region + Tokyo endpoint | Success if policy allows |
| C3 | Singapore region + Tokyo endpoint | Detect mismatch/fail validation |
| C4 | `invalid-xx-1` | Rejected by allowlist |
| C5 | VPC endpoint from public-only runner | DNS/route failure |
| C6 | One region lacks RAM permission | Region-specific authorization failure |
| C7 | Two threads request Singapore client concurrently | Reuse single cached client instance |
| C8 | Two threads request different regions | Independent clients, no endpoint mutation |
| C9 | Wrong product endpoint | API error, no credential leakage |
| C10 | Unintended `ALIBABA_CLOUD_ACCESS_KEY_ID` present | Detect unexpected principal/account |

### 18.6. Step C4 — Pure Unit Test for Catalog

No cloud calls are needed to test mapping/fail-fast behavior. Java JUnit 5 example (add JUnit dependency in your **test project**, do not write new files into the lesson module):

~~~java
package com.example.learning.cloud;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EcsEndpointCatalogTest {
    @Test
    void singaporeVpcEndpointIsExplicit() {
        var endpoints = EcsEndpointCatalog.REGIONS.get(
            "ap-southeast-1");
        assertNotNull(endpoints);
        assertEquals(
            "ecs-vpc.ap-southeast-1.aliyuncs.com",
            endpoints.vpcEndpoint());
    }

    @Test
    void unapprovedRegionIsAbsent() {
        assertFalse(EcsEndpointCatalog.REGIONS
            .containsKey("invalid-xx-1"));
    }
}
~~~

**Unit tests on the catalog do not verify DNS/STS/RAM**; integration tests on an ECS/ACK lab verify end-to-end execution.

### 18.7. Step C5 — Record Results

~~~yaml
# Lab C report worksheet; not an SDK config.
labC:
  selectedAccount: "<approved-account-scope>"
  credentialMode: "<ECS role / OIDC / STS>"
  regions:
    ap-southeast-1: "<observed-success-failure>"
    ap-northeast-1: "<observed-success-failure>"
    ap-southeast-5: "<observed-success-failure>"
  tests:
    regionEndpointAligned: "<pass/fail>"
    unauthorizedRegionRejected: "<pass/fail>"
    concurrentClientsNoMutation: "<pass/fail>"
    publicVsVpcNetworkDistinct: "<pass/fail>"
    principleOfLeastPrivilege: "<reviewed>"
  monitoring:
    requestIdsCollected: "<count>"
    secretsLogged: false
  cleanupApproved: false
~~~

Never fill in "success" for a region you did not actually run. Record test limits, policy scope, and owner in the report.

## 19. Common Misconceptions

**"Region ID and Availability Zone ID are the same."** No. `ap-southeast-1` is a region, `ap-southeast-1a` is a zone; never pass a `ZoneId` into `setRegionId`.

**"Config.regionId automatically routes all requests to the right host even if setEndpoint is set elsewhere."** No. **Explicit endpoints** take higher precedence than region-based addressing.

**"Request.RegionId always determines the hostname the SDK connects to."** No. The hostname is determined by `Config.endpoint` or SDK resolution; the API request field specifies the resource scope per operation.

**"I selected Singapore in the console, so Java will use Singapore automatically."** No. Java configuration and request values are independent of UI region selection.

**"Any endpoint with ecs in its name can manage resources in any region."** Never assume this. Use the exact region/service endpoint per docs; some services have central endpoints with specific semantics.

**"Every VPC endpoint follows product-vpc.region.aliyuncs.com."** No. Service/edition naming can vary; never construct it blindly.

**"Using a VPC endpoint automatically grants permission to read ECS."** No. Credentials and RAM permissions are still required.

**"With the right RAM role, DNS/HTTPS don't matter."** No. Networking and identity are independent layers.

**"Public endpoints are always faster than VPC endpoints."** No. Latency depends on runtime region, routing, internet/NAT, and product implementation; measure it.

**"VPC endpoints are always free and require no network setup."** Never assume this. Check network topology and service-specific billing models.

**"A `DefaultAcsClient` can be used like `com.aliyun.ecs20140526.Client`."** No. V1.0 and V2.0 differ in packages, request/response types, and config.

**"Java Async SDK and synchronous SDK V2.0 share the same credential/endpoint builders."** No. Artifacts and classes differ; follow the respective docs.

**"Just adding `aliyun-java-sdk-core` is enough to compile ECS V2."** No. You need the V2 product-specific artifact `ecs20140526` and V2 Tea dependencies.

**"Since both classes are named Client, importing both `Client` classes works fine."** Java cannot import two identical simple names in the same file; use the fully qualified name for the Credentials Client.

**"To use VPC, just call `setNetwork("vpc")` without knowing the endpoint."** Do not guess; Java SDK docs recommend an explicit verified VPC host.

**"The Singapore ECS VPC endpoint is the SSH URL for an ECS instance."** No. It is the **ECS management OpenAPI host**.

**"RDS JDBC endpoints and RDS OpenAPI endpoints are the same."** No. One is the SQL data plane, the other is the cloud control plane.

**"An OSS object URL can be used as an ECS OpenAPI endpoint."** No. Product client, signature, and protocol all differ.

**"When `DescribeInstances` returns 0, credentials are wrong."** No; the account/region may simply have no instances or filters may be too narrow.

**"A `403` means port 443 needs to be opened."** Not if the API already returned HTTP 403; check RAM actions/resource conditions/identity.

**"`UnknownHostException` can be fixed by granting AdministratorAccess."** No; check the endpoint hostname/DNS first.

**"`SignatureDoesNotMatch` only happens due to a wrong AccessKey."** It can also be caused by tokens, timestamps, host/canonical request mismatches, or signing bugs.

**"`config.endpoint can not be empty` is always caused by missing `setRegionId`."** No; the product SDK might lack an `endpointMap` or resolution rule, requiring an explicit endpoint.

**"Every HTTP request should instantiate a new SDK Client for thread safety."** No. Alibaba SDK V2.0 Clients are thread-safe and should be reused.

**"Fetching an STS token once from Credentials Client and putting it into static Config auto-refreshes."** No. Pass the provider client via `setCredential` so it manages the credential lifecycle; a static token copy will expire.

**"ECS RAM role always takes priority over env AccessKeys."** Not in the default chain; environment credentials can be checked before ECS roles.

**"ACK Pods automatically inherit the node's RAM role with least privilege."** Never assume this. Use supported workload identity/OIDC and trust boundaries.

**"Changing the endpoint is enough to switch accounts."** No. Accounts depend on credentials/assumed roles and permissions.

**"Mutating the endpoint on a running shared client is a stable multi-region approach."** No. It causes races; use one client per region/credential scope.

**"The SDK retries all errors by default."** No. Java SDK V2.0 docs state automatic network retries are disabled by default.

**"Enabling 3 retries is always safe when creating/deleting resources."** No. For ambiguous side effects, use `ClientToken`/idempotency and reconciliation.

**"Disabling SSL hostname verification is the fix for PKIX errors."** Not in production. Fix the CA/truststore/hostname/proxy instead.

**"`maxIdleConns` limits API QPS."** No. It limits idle HTTP connections; quotas and concurrency are separate concerns.

**"Succeeding in OpenAPI Explorer means my ECS Pod will also succeed."** No. Principal, VPC, endpoint, SDK version, and request parameters can all differ.

**"RAM policy `Resource:"*"` only reads Singapore because Config.regionId=Singapore."** No. Config is not an IAM guardrail; policies/scopes must be reviewed separately.

**"`DescribeInstancesResponse.body.toMap()` is always safe to log."** No. It can expose sensitive resource and network metadata.

**"No tracking is needed because OpenAPI has RequestId."** RequestId helps trace a single call, not replace application tracing, security auditing, or SLO monitoring.

## 20. Safe Deployment Checklist

### 20.1. Preparing the SDK and Region

- [ ] Choose **Alibaba Cloud Java SDK V2.0** for the right product and API version.
- [ ] Verify compatible JDK/Maven, pinned dependencies, and CVE scans.
- [ ] Do not mix V1.0 or Async SDK imports/methods in synchronous V2 code.
- [ ] Document service, resource region, API version, and network type in config.
- [ ] Look up endpoints from the **OpenAPI Portal** or service endpoint tables, never guess.
- [ ] Align `Config.regionId` and `Request.RegionId` per operation.
- [ ] Match `Config.endpoint` to the exact product/region/network type.
- [ ] If endpoint is omitted, test the product SDK's region resolution.
- [ ] Verify VPC endpoint DNS/routing/SG/HTTPS from the actual runtime.
- [ ] Use public endpoints only when policy allows Internet egress.
- [ ] Put regions/endpoints into a reviewed **allowlisted catalog**.
- [ ] Never pass raw endpoint URLs from HTTP user input.
- [ ] For multi-region, use one client per credential/product/region/network scope.
- [ ] Never mutate `Config` on a shared client across threads.

### 20.2. Credentials, RAM, and Connectivity

- [ ] No root AccessKeys or hard-coded secrets in code/Git/CI logs.
- [ ] Use `com.aliyun.credentials.Client` for the default chain/STS auto-refresh as appropriate.
- [ ] Audit env/system property AKs that could override ECS/ACK roles.
- [ ] On ECS, configure a RAM role with proper trust policy and sufficient permissions.
- [ ] On ACK/SAE, use workload identity/OIDC/roles per supported integration.
- [ ] Scope IAM action `ecs:DescribeInstances` by resource/region/account where supported.
- [ ] Maintain policy reviews and audit/rotation/revocation procedures.
- [ ] HTTPS/TLS certificate validation enabled; no `ignoreSSL=true` in production.
- [ ] Proxy/noProxy aligned for public/VPC paths without leaking proxy passwords.
- [ ] Timeouts and retries bounded per SLO; never blindly retry write APIs.
- [ ] Reuse SDK Clients and Credentials Clients instead of instantiating per request.
- [ ] Monitor connection pool metrics; do not equate `maxIdleConns` with QPS.

### 20.3. Verification and Operations

- [ ] Test read-only `DescribeInstances` in the right region, including the 0-instance case.
- [ ] Test public vs. VPC endpoints where both paths are permitted.
- [ ] Test region mismatch, unknown region, and unauthorized principal in the lab.
- [ ] Test STS credential refresh/rotation over a safe window.
- [ ] Run read-only smoke tests before production rollout.
- [ ] Emit structured logs with product/action/region/endpointType/RequestId/latency.
- [ ] Ensure logs/traces contain no AccessKeys, STS tokens, or raw private metadata.
- [ ] Configure API quota/throttling and retry-storm alerts.
- [ ] Maintain network timeout, DNS, TLS, and RAM error dashboards and runbooks.
- [ ] Enable security auditing via ActionTrail/SLS where event recording is supported.
- [ ] Follow endpoint/region config change process with canary and rollback.
- [ ] Conduct FinOps review for egress/NAT/proxy/monitoring and synthetic API calls.
- [ ] Document owner/evidence for every test; never mark production-ready just because code compiles.

### 20.4. Go/No-Go Sheet

~~~yaml
# Production readiness worksheet; NOT an SDK or Cloud API payload.
goNoGo:
  serviceName: CLOUD_PROVIDERS_ALIBABA
  lesson: "Initializing an OpenAPI client and configuring regional endpoints"
  sdk:
    generation: "Java V2.0"
    product: ECS
    apiVersion: "2014-05-26"
    dependencyVersionsPinned: "<evidence>"
    dependencyAuditPassed: "<evidence>"
  endpoint:
    regionId: "ap-southeast-1"
    hostname: "ecs-vpc.ap-southeast-1.aliyuncs.com"
    explicitEndpointVerified: "<evidence>"
    vpcDnsTcpTlsPassed: "<evidence>"
    correctRequestRegionPassed: "<evidence>"
  credentials:
    provider: "<RAM role / OIDC / STS>"
    precedenceReviewed: "<evidence>"
    leastPrivilegeReviewed: "<evidence>"
    rotationTested: "<evidence>"
  operations:
    authorizedReadSucceeded: "<evidence>"
    unauthorizedReadDenied: "<evidence>"
    networkFailureClassified: "<evidence>"
    regionMismatchRejected: "<evidence>"
    noSensitiveLogging: "<evidence>"
    ownerApproval: "<required>"
~~~

This is a **planning worksheet**, not evidence that tests have been executed on a real account.

## 21. Self-Assessment Questions

1. Why is `RegionId` not the same as `ZoneId`?
2. What is the purpose of an endpoint, and how does it differ from an ECS instance public IP?
3. When `Config` sets both `regionId` and `endpoint`, which determines the hostname?
4. Why is `DescribeInstancesRequest.RegionId` still required even when an endpoint is configured?
5. Why shouldn't a Singapore endpoint be used to manage ECS resources in Tokyo?
6. When should an explicit endpoint be preferred over the region-based resolver?
7. How does the Java V2.0 resolver use `endpointMap` and fallback hostname rules?
8. Why shouldn't VPC endpoints be built with generic string concatenation across all products?
9. What are the Singapore ECS public endpoint and corresponding VPC endpoint?
10. Does a VPC endpoint automatically bypass RAM permissions?
11. Why is an RDS JDBC hostname not an RDS OpenAPI hostname?
12. How do Alibaba Cloud Java SDK V1.0 and V2.0 differ in packages and clients?
13. Does the Java Async SDK use the same `Client` API as Java V2.0 synchronous?
14. What does the product Maven artifact `ecs20140526` signify?
15. Which settings go into `com.aliyun.teaopenapi.models.Config`?
16. What does `com.aliyun.credentials.Client` do?
17. Why is `Config.setCredential(credentials)` better than static STS tokens?
18. What are common sources in the default credential provider chain?
19. How can an env AK unintentionally override an ECS instance role?
20. How do you grant proper read-only permissions for `DescribeInstances`?
21. Does `Resource:"*"` automatically restrict access to `Config.regionId`?
22. Can you use `AliyunECSFullAccess` as a quick fix for 403 errors?
23. Why should SDK Clients be reused in Spring Boot?
24. What key should a multi-region factory use when multiple accounts and network modes exist?
25. Why shouldn't you mutate a shared `Config.endpoint` under multithreading?
26. Does Java V2.0 auto-retry by default?
27. How do `RuntimeOptions` and `Config` differ in timeout precedence?
28. When is retrying `DescribeInstances` safe, and when does retrying `RunInstances` require caution?
29. How does `maxIdleConns` differ from a rate limit?
30. How do DNS success, TCP success, TLS success, and OpenAPI success differ?
31. On `SSLHandshakeException`, why shouldn't you disable `ignoreSSL`?
32. If `TotalCount=0`, what are three valid reasons to inspect?
33. If a client in ACK has no credentials, what role/node/Pod trust items should be checked?
34. When OpenAPI Explorer works but Java production fails, what should you compare?
35. How should `RequestId`/region/action be logged without leaking resources?
36. What evidence is sufficient for a Go/No-Go deployment decision?

**Answer hints:** (1) A zone belongs to a region; (2) API hostname vs. resource IP. (3) Explicit endpoint. (4) Specifies operation resource scope. (5) Region mismatch/routing risk. (6) VPC endpoints/known service hosts. (7) Map → construction rule → error if unresolvable. (8) VPC names vary. (9) `ecs.ap-southeast-1.aliyuncs.com` and `ecs-vpc.ap-southeast-1.aliyuncs.com`. (10) No. (11) SQL data plane vs. control plane. (12) `DefaultAcsClient` vs. ECS V2 `Client`/Tea `Config`. (13) No, different builders/credential providers. (14) Product + API version. (15) Credential/endpoint/transport/timeouts. (16) Resolve/refresh credentials. (17) Token rotation. (18) System props/env/OIDC/instance role/URI per chain. (19) Env provider has higher precedence. (20) RAM action/resource/conditions. (21) No. (22) Not recommended. (23) Thread safety/caching/pooling. (24) Identity/product/region/network/endpoint. (25) Data race. (26) No. (27) `RuntimeOptions` overrides `Config`. (28) Read-only vs. potential side-effect duplication. (29) Pool idle connections ≠ OpenAPI QPS quota. (30) Each step checks a distinct layer. (31) MITM/security risk. (32) No ECS instances, wrong region/account, filters/pagination. (33) OIDC/service account/IMDS role/permissions. (34) Principal, region, endpoint, network, SDK, request. (35) Sanitize. (36) Positive+negative tests, security review, metrics, rollback, owner approval.

## 22. Official Documentation and References

The following documents reflect **2026** publications, except where older technical references remain valid. Endpoints/SDKs/permissions may update after this date; before production, verify the **version/region/edition** and latest policies.

### 22.1. Java SDK V2.0 and OpenAPI Configuration

- [Alibaba Cloud SDK: Configure endpoints for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — explicit endpoint precedence, `endpointMap`, region resolution, VPC; updated 21/09/2026.
- [Alibaba Cloud SDK: Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, ECS role, OIDC, STS, refresh, `Config.setCredential`; updated 21/06/2026.
- [Alibaba Cloud SDK: V2.0 Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `Config` fields, `RuntimeOptions`, network, timeouts; updated 23/06/2026.
- [Alibaba Cloud SDK: Integrate a Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — JDK 8+, generated request/response, thread-safe client; updated 11/09/2026.
- [Alibaba Cloud SDK: V1.0 and V2.0](https://www.alibabacloud.com/help/en/sdk/product-overview/differences-between-v1-and-v2-sdks) — generation and naming differences; updated 21/06/2026.
- [Alibaba Cloud SDK: SDK version support matrix](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix) — lifecycle and minimum Java; updated 24/09/2026.
- [Alibaba Cloud SDK: Upgrade V1.0 to V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/upgrade-v1-sdk-guide) — migration strategy and client compatibility.
- [Alibaba Cloud SDK: Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — errors `InvalidRegionId`, endpoint, TLS, 403, dependency conflicts; updated 22/10/2026.
- [Alibaba Cloud SDK: Retry mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — disabled by default, `RuntimeOptions`, network retries.
- [Alibaba Cloud SDK: Timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — timeout precedence, defaults.
- [Alibaba Cloud SDK: HTTP connection pool](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client) — `maxIdleConns` and reuse.
- [Alibaba Cloud SDK: Async Java endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration) — distinguishing `AsyncClient` from Tea sync SDK.
- [Alibaba Cloud SDK: Classic Java endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-1) — `DefaultProfile` and V1 behavior.

### 22.2. ECS Product Endpoints and API

- [ECS: Endpoints (API 2014-05-26)](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-endpoint) — Singapore/Tokyo/Jakarta public and VPC hosts; updated 28/10/2026.
- [ECS: Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — Maven, `DescribeInstancesRequest`/Response, `RuntimeOptions`, exceptions; updated 10/04/2026.
- [ECS: DescribeInstances API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — `RegionId`, paging, request parameters, RAM authorization; updated 10/09/2026.
- [Common region IDs](https://www.alibabacloud.com/help/en/user-center/developer-reference/common-region-id-reference) — region IDs by product, not uniform across the whole service portfolio.
- [Alibaba Cloud OpenAPI Developer Portal](https://api.alibabacloud.com/) — products, API debugging, SDK examples, and endpoints.

### 22.3. Audit and Supporting Repositories

- [OpenAPI: Query logs](https://www.alibabacloud.com/help/en/openapi/query-logs) — OpenAPI usage statistics and ActionTrail; updated 20/06/2026.
- [ActionTrail: What is ActionTrail?](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — control-plane event audit, 90-day management event window; updated 15/06/2026.
- [Alibaba Cloud Credentials Java GitHub](https://github.com/aliyun/credentials-java) — source, credential types, and Maven integration.
- [Maven Central: ECS SDK](https://central.sonatype.com/artifact/com.aliyun/ecs20140526) — artifact version lookup.
- [Maven Central: Credentials Java](https://central.sonatype.com/artifact/com.aliyun/credentials-java) — artifact version lookup.

### 22.4. Notes When Expanding to Other Services

When continuing to OSS/RDS/VPC/EventBridge in this module, keep the same **methodology** (identity provider → `Config` → verified endpoint → request `RegionId`/parameters → safe API call → error handling), but **never mechanically reuse** ECS hostnames, model classes, HTTP data protocols, or permission actions.

**Conclusion:** Initializing a Java OpenAPI client on Alibaba Cloud does not stop at `new Client(...)`. A reliable implementation requires **SDK V2.0 for the right product and version**, a **Credentials Client with a safe lifecycle**, **least-privilege RAM**, an **endpoint verified for the right region/network type**, and a **request RegionId aligned with the resource scope**. In Spring Boot, share clients per **service/region/identity/network**, never re-instantiate per request, and never mutate the endpoint on a shared client. Combine HTTPS/TLS, bounded timeouts/retries, DNS/VPC checks, RequestId/auditing, and negative tests to prevent wrong-region bugs, credential leaks, or unauthorized OpenAPI calls.
