# Choosing a Java SDK by Product and API Version on Alibaba Cloud

## 1. Context: A Java Application Must Call Multiple Types of Cloud Services

An online learning platform development team deploys a **Spring Boot** application on **Elastic Compute Service (ECS)** or **Container Service for Kubernetes (ACK)**. The application needs to automate many operations:

- List ECS instances to display the status of learning environments.
- Create or update **VPC, vSwitch, and Security Group** configurations following an approved workflow.
- Read/write learner materials to **Object Storage Service (OSS)**.
- Use **ApsaraDB RDS/PolarDB** to store transactional data.
- Send events via **ApsaraMQ for RocketMQ/Kafka/RabbitMQ**.
- Call **Function Compute** to manage functions and orchestration APIs.
- Collect metrics and traces/logs for **CloudMonitor/Simple Log Service**.
- Manage RAM permissions, credential rotation, endpoints, quotas, and costs per region.

A seemingly simple library selection mistake can prevent the entire system from running: a developer adds **SDK V1.0** for ECS while copying **SDK V2.0** code; uses the **OSS V1** package with **OSS V2** classes; mistakes **API version 2014-05-26** for the **Maven version**; or uses a **management OpenAPI client** in place of a **data-plane messaging client**.

**The lesson "Choosing a Java SDK by Product and API Version"** belongs to the **Java SDK and OpenAPI** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The content combines Java programming with secure, scalable, observable, and cost-controlled Alibaba Cloud architecture; it is suitable for learners deploying services on ECS/ACK, OSS, RDS, containers, and serverless.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **Alibaba Cloud OpenAPI, API version, SDK generation, Maven artifact version, endpoint, and SDK protocol**.
2. Identify the correct **SDK family** by operation: control plane, object storage data plane, messaging client, database JDBC, event-driven, and service integration.
3. Find the exact **Product → API Version → API Operation → Java SDK V2.0 → Maven coordinates** using **OpenAPI Explorer/SDK Center**.
4. Read package names such as **com.aliyun.ecs20140526** or **com.aliyun.fc20230330** without mistaking the numeric suffix for the library version.
5. Distinguish **Classic Java SDK V1.0**, **Darabonba/OpenAPI SDK V2.0**, and standalone product SDKs such as **OSS Java SDK V2** or **RocketMQ gRPC**.
6. Initialize a V2.0 client with a **Credentials provider**, choosing appropriate RAM/STS/instance role/OIDC options; avoid storing static AccessKeys in code.
7. Configure **RegionId, Endpoint, network, TLS, timeout, retry, and request options** properly.
8. Handle **API exceptions, request IDs, pagination, idempotency, rate limits, and eventual consistency** in cloud automation programming.
9. Organize Maven/Gradle dependencies to avoid **Tea runtime** conflicts or mixing up API models across versions.
10. Practice Java code to read ECS and OSS and evaluate the RocketMQ SDK, verifying least-privilege permissions and cost.
11. Establish a process for updating SDK/API versions and protecting production from untested migrations.

### 1.2. Scope and Assumptions

- SDK selection examples are cross-referenced against Alibaba Cloud documentation valid as of **29/11/2026**. Package versions and support status may change: always check **SDK Center**, release notes, and Maven Central before deployment.
- Exercises **prioritize read-only APIs** to avoid accidentally creating billable ECS/RDS/VPC resources. Creating/deleting resources is part of design or hands-on practice only when a sandbox/budget and approval are available.
- **Java SDK V2.0** in general SDK documentation refers to the **OpenAPI SDK generation**; **OSS Java SDK V2** is the **OSS-specific SDK**; **RocketMQ 5.x SDK** is a **message protocol** client generation. Do not conflate these three "V2/5.x" labels.
- Java code samples are clearly marked as **compile-oriented** or **pseudocode**. Code with placeholders must be replaced with real values and tested in an authorized sandbox.
- Specialized STEP 6 Content QA is not performed during the authoring phase; the content serves as knowledge material for subsequent QA.

## 2. Eight Commonly Confused Axes of SDK Selection

When reading a Java document for calling ECS, several concepts can appear at the same time:

| Axis | Example | What question does it answer? |
|---|---|---|
| **Product** | ECS | Which service is being called? |
| **OpenAPI API Version** | **2014-05-26** | Which generation of operation/model contract does the product use? |
| **API Operation** | DescribeInstances | Which action is performed? |
| **SDK generation** | **V2.0 (Darabonba)** | Which foundational library is used to call OpenAPI? |
| **Maven artifact version** | **5.3.0** of ecs20140526 (04/2026 doc example) | Which release of the library is installed? |
| **Java runtime version** | JDK 17/21 or Java 8+ per support matrix | Which JDK does the application run on? |
| **SDK transport/protocol** | HTTPS RPC/ROA, gRPC, Kafka protocol, AMQP | What is the client's communication protocol? |
| **Region + Endpoint** | cn-hangzhou + ecs.cn-hangzhou.aliyuncs.com | Where is the request sent? |

The official **SDK Version Support Matrix (09/2026)** recommends **SDK V2.0** for new projects; Java V2.0 is in **GA**, requiring Java 8 at minimum. Alibaba Cloud still maintains SDK V1.0 for legacy systems, but recommends against starting new projects with V1.0.

### 2.1. Specific ECS Case

~~~text
Product             ECS
API version         2014-05-26
API operation       DescribeInstances
SDK generation      Alibaba Cloud SDK V2.0
Maven coordinates   com.aliyun:ecs20140526:5.3.0
Java package        com.aliyun.ecs20140526
Client              com.aliyun.ecs20140526.Client
Request             DescribeInstancesRequest
Response            DescribeInstancesResponse
Example region      cn-hangzhou
Example endpoint    ecs.cn-hangzhou.aliyuncs.com
~~~

**The number 20140526 is the encoded API version**, not the date the SDK library was released or the Maven version. **5.3.0 is the library version**, not the API date. A new Maven artifact release does not mean **DescribeInstances** changed its API version. Conversely, a service introducing a new API version does not force all applications to switch immediately if the older version is still supported.

### 2.2. Understanding the Dependency Layers

~~~mermaid
flowchart TD
    APP["Spring Boot app"] --> SDK["ECS Java OpenAPI SDK V2.0\ncom.aliyun:ecs20140526"]
    SDK --> TEA["Darabonba / Tea runtime\ntea-openapi + tea-util"]
    TEA --> CRED["Credentials provider\nRAM role / STS / OIDC"]
    SDK --> HTTPS["HTTPS request\nSignature + Endpoint + Region"]
    HTTPS --> API["ECS OpenAPI\n2014-05-26 DescribeInstances"]
    API --> ECS["ECS control plane\nresources"]
~~~

Java code does not send signed HTTP requests by manually building canonical strings when a generated SDK is available. **The SDK manages requests/responses, signatures, serialization, and runtime mechanics** per its current implementation; the application remains responsible for **choosing the right operation, permissions, inputs, retries, and impact control**.

## 3. Choose the Right SDK Family Before Choosing a Version

There is no single Java SDK that controls every Alibaba Cloud capability under the same package.

### 3.1. Control Plane, Data Plane, and Integration Layer

| Requirement | Execution Plane | Appropriate SDK |
|---|---|---|
| List/create ECS, VPC, Security Group | **Control plane** | **Alibaba Cloud SDK V2.0** for the product/API version |
| Create/update RDS instance config | **Control plane** | Corresponding RDS OpenAPI SDK |
| SELECT/INSERT SQL data in RDS | **Database data plane** | **JDBC/MySQL driver, Spring Data/JPA** |
| Upload/download objects in OSS | **Object storage data plane** | **OSS Java SDK V2** or version-supported OSS SDK |
| Create or manage OSS buckets via OSS data APIs | **OSS product SDK** | OSS Java SDK V2; verify API/endpoint/permissions |
| Send/receive RocketMQ messages | **Messaging data plane** | **Apache RocketMQ 5.x gRPC Java client** if instance supports it |
| Create RocketMQ topics/groups via Console/OpenAPI | **Control plane** | **ApsaraMQ OpenAPI SDK V2.0** for the exact product version |
| Kafka producer/consumer | **Kafka protocol data plane** | **org.apache.kafka:kafka-clients** + instance auth |
| RabbitMQ producer/consumer | **AMQP data plane** | **RabbitMQ Java client** |
| Deploy Function Compute functions | **Control plane** | **com.aliyun:fc20230330** (per 2026 docs) |
| Invoke Function Compute functions | **Invocation plane** | Specific SDK/API/protocol or event trigger |
| Orchestrate CloudFlow executions | **Workflow control plane** | OpenAPI SDK matching CloudFlow version or documented integration |
| Query/read logs | **Observability data plane** | Appropriate SLS product SDK and OpenAPI for management |
| Call API Gateway protecting business endpoints | **Application API** | HTTP client/WebClient/OpenFeign per API contract |
| Manage RAM/STS permissions | **Identity control plane** | RAM/STS OpenAPI or credentials tool for assume-role |

**Distinguish operations:** "Wanting to read RDS data" does not mean "adding `com.aliyun:rds...` to query tables." RDS OpenAPI manages instances, backups, security groups, and accounts/parameters, **it does not replace JDBC**. Similarly, RocketMQ OpenAPI manages topics/groups/instances **and does not replace the gRPC producer/consumer**.

### 3.2. Decision Flow

~~~mermaid
flowchart TD
    REQ["What does the Java code need to do?"] --> Q{"Does it manage cloud resources?"}
    Q -->|Yes| API["Open OpenAPI Explorer\nselect Product + API Version + Operation"]
    API --> V2["Prefer Java SDK V2.0\ncheck artifact and SDK compatibility"]
    Q -->|No| TYPE{"Which data-plane task?"}
    TYPE -->|OSS objects| OSS["OSS Java SDK V2"]
    TYPE -->|RDS SQL| JDBC["JDBC/ORM driver"]
    TYPE -->|RocketMQ| MQ["RocketMQ 5.x gRPC or compatible client"]
    TYPE -->|Kafka/RabbitMQ| PROTO["Kafka client / AMQP client"]
    TYPE -->|HTTP business API| HTTP["HTTP client per service contract"]
    V2 --> VERIFY["Credentials, Endpoint, RAM, version pinning, tests"]
    OSS --> VERIFY
    JDBC --> VERIFY
    MQ --> VERIFY
    PROTO --> VERIFY
    HTTP --> VERIFY
~~~

### 3.3. Questions to Answer Before Adding a Dependency

1. Is the task **resource management** or **reading/writing data**?
2. What is the exact product: **ECS/VPC/OSS/FC/RocketMQ/Kafka/RabbitMQ/SLS/RDS**?
3. Which **API versions** does the product have, and which version does the desired operation belong to?
4. Does **Java SDK V2.0** support that version? Does the product require a dedicated SDK?
5. What are the **Maven coordinates** displayed by SDK Center? Which version is in the support/compatibility matrix?
6. Is the SDK synchronous or **async**, and is the transport gRPC or HTTP/AMQP?
7. Is the endpoint in the right region/VPC, and does the capability support the corresponding features/quotas?
8. What is the credential model: ECS RAM role, ACK RRSA/OIDC, STS, or dev profile?
9. Does the action have side effects or costs? Are resource creations/deletions approved?
10. Can tests run without accessing production data or granting RAM Admin?

## 4. Naming Convention for OpenAPI Java SDK V2.0

V2.0 packages are generated from **product code + API version**, typically in the form:

~~~text
Maven groupId:       com.aliyun
Maven artifactId:    <product-code><YYYYMMDD>
Java package:        com.aliyun.<product-code><YYYYMMDD>
Client:              com.aliyun.<product-code><YYYYMMDD>.Client
Models:              com.aliyun.<product-code><YYYYMMDD>.models.*
Core config:         com.aliyun.teaopenapi.models.Config
Runtime overrides:   com.aliyun.teautil.models.RuntimeOptions
~~~

Confirmed examples from documentation:

| Product | API version | Maven artifact | Notes |
|---|---|---|---|
| ECS | **2014-05-26** | **com.aliyun:ecs20140526** | DescribeInstances, DescribeRegions |
| VPC | **2016-04-28** | **com.aliyun:vpc20160428** | VPC/vSwitch/EIP management |
| Function Compute 3.x | **2023-03-30** | **com.aliyun:fc20230330** | FC OpenAPI management |
| OSS Java SDK V2 | **Does not use similar product + API date naming** | **com.aliyun:alibabacloud-oss-v2** | Dedicated SDK with OSSClient |
| RocketMQ gRPC | **Does not use ECS-style API date in client** | **org.apache.rocketmq:rocketmq-client-java** | Messaging protocol Java SDK |

**Do not guess RAM/RDS/CloudFlow artifacts solely from the product name.** Open OpenAPI Explorer/SDK Center to obtain the exact supported API version and dependency; the same product may have multiple API versions or API surfaces.

### 4.1. V1.0 Uses Different Naming

V1.0 ECS used to have:

~~~xml
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>aliyun-java-sdk-core</artifactId>
  <version><!-- a supported pinned V1 release --></version>
</dependency>
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>aliyun-java-sdk-ecs</artifactId>
  <version><!-- supported V1 ECS release --></version>
</dependency>
~~~

In the Classic SDK, imports usually belong to **com.aliyuncs...**, client/request classes differ, and SDK core handles transport/credentials using V1 mechanisms. Do not copy **com.aliyun.ecs20140526.Client** code and simply change the artifact name to **aliyun-java-sdk-ecs**.

### 4.2. An Older API Version Date Does Not Mean the API Is "Obsolete"

A product may maintain API **2014-05-26** for many years while releasing a new V2.0 SDK in 2026. Decide on the version based on **API availability/deprecation, operations, and fields**, not solely on the date in the package name. Conversely, if API **2023-03-30** is required for new features, merely updating the Maven version of an older artifact will not magically create operations from another API version.
## 5. Process for Finding the Exact SDK in OpenAPI Explorer and SDK Center

**OpenAPI Explorer** is the authoritative source for identifying **product, API version, operation, request/response models, endpoint, IAM action, and sample code**. For a new Java project, follow these steps.

### 5.1. Ten Steps from Requirement to Dependency

1. Go to **[OpenAPI Explorer](https://api.alibabacloud.com/)** or the Alibaba Cloud SDK Center portal.
2. Search for the exact **product**, e.g., **Elastic Compute Service (ECS)**; distinguish marketing names from the product code in the API portal.
3. Select the **API version** required by the operation, e.g., **2014-05-26**.
4. Find the **API operation** by purpose: **DescribeRegions/DescribeInstances** before choosing **RunInstances**.
5. Read the field documentation: **Required/Optional, pagination, RegionId, ResourceId, filter, API permissions, quota, idempotency token**.
6. Check which **regions and endpoints** the operation/current instance supports; do not guess URLs from habit.
7. Under **SDK Sample Code**, select **SDK Version V2.0 → Java** (or Java async if genuinely required).
8. Read the Maven **groupId/artifactId/version** and copy **both the dependency and the sample**; check release notes/SDK support policy.
9. If needed, download the **complete sample project** from OpenAPI Explorer and test with a sandbox identity, prioritizing read-only APIs.
10. Write a **decision record** containing product/API version/SDK generation/artifact version/endpoint/security role/tests so other teams can reproduce it.

The **OpenAPI Explorer: SDK code generation (21/06/2026)** documentation demonstrates this exact sequence with ECS **DescribeRegions** and mentions the ability to **Initiate Call** directly on the portal. **Initiate Call is a live API call**: some operations can incur charges or modify resources. Only test mutating APIs after securing a sandbox and approval.

### 5.2. Checking Three Symptoms of "API Exists Without an SDK"

- **The operation exists on the OpenAPI portal, but the current SDK lacks the method:** you may need to **bump the Maven version** of the same API package or select a different API version.
- **A newer API version exists, but the current package is an older generation:** install the **artifact corresponding to the new API version**, do not just rename the call.
- **The capability is a data-plane protocol, not in OpenAPI SDK:** choose **OSS-specific/RocketMQ gRPC/Kafka/AMQP/JDBC** instead of looking for a **ProduceMessage/SQLSelect** method in the management client.

If an API operation only supports raw OpenAPI HTTP signing without a corresponding V2 Java SDK, check official **generic OpenAPI SDK/SDK generation support** or integrate following the request signing guide. Do not implement request signing yourself by copying an RPC sample for ROA without understanding signature version and endpoint differences.

### 5.3. Sample Decision Record

~~~yaml
# This is an illustrative INTERNAL architecture document, not a Cloud API config.
application: learning-platform-admin
runtime: Java-17
operation:
  product: ECS
  api_version: "2014-05-26"
  name: DescribeInstances
  purpose: read-only inventory query
sdk:
  family: Alibaba Cloud OpenAPI SDK V2.0
  dependency: "com.aliyun:ecs20140526:5.3.0"
  package: com.aliyun.ecs20140526
  sdk_release_checked_at: "2026-11-29"
network:
  region: cn-hangzhou
  endpoint: ecs.cn-hangzhou.aliyuncs.com
  protocol: HTTPS
security:
  credential: workload RAM role or temporary credentials
  permission: ecs:DescribeInstances
testing:
  sandbox_read_only: required
  pagination_and_throttling: required
owner: platform-team
~~~

The above is an **example of a verifiable selection**, not a policy mandating `cn-hangzhou` for every application. If resources are located in Singapore, Jakarta, or Hanoi/Ho Chi Minh City depending on product availability, select the specific region **supported by the product**, matching data residency and network access.

## 6. Maven Library Versions: Illustrations from 2026 Product Documentation

### 6.1. Same Maven Group, Multiple Products and API Versions

The versions listed below are **examples that appeared in official 2026 documentation pages**. They are not guaranteed to be the latest Maven releases at another operational time.

| Product | API version | Maven dependency illustrated in docs | Context |
|---|---|---|---|
| ECS | 2014-05-26 | **com.aliyun:ecs20140526:5.3.0** | ECS Java V2 guide 10/04/2026 |
| VPC | 2016-04-28 | **com.aliyun:vpc20160428:7.12.0** | ECS+VPC automation example 10/04/2026 |
| Function Compute | 2023-03-30 | **com.aliyun:fc20230330:4.3.5** | FC SDK reference updated 28/08/2026 |
| OSS Java SDK V2 | Dedicated OSS SDK | **com.aliyun:alibabacloud-oss-v2:0.5.1** | OSS quick start 12/10/2026 |
| RocketMQ 5.x gRPC | gRPC protocol v2 | **org.apache.rocketmq:rocketmq-client-java:5.2.2** | Version guide 27/08/2026 |
| RocketMQ Spring gRPC | gRPC protocol v2 | **org.apache.rocketmq:rocketmq-v5-client-spring-boot-starter:2.3.6** | Version guide 27/08/2026 |

**Maven artifact version 0.5.1 of OSS V2 does not mean OSS only supports API version 0.5.1.** Conversely, version 5.2.2 of the RocketMQ client is not the API version of an OpenAPI control-plane service.

### 6.2. Maven POM for an Application Managing ECS, VPC, and FC

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-openapi-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <!-- ECS OpenAPI 2014-05-26; illustrative version from 04/2026 docs -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>5.3.0</version>
    </dependency>
    <!-- VPC OpenAPI 2016-04-28 -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>vpc20160428</artifactId>
      <version>7.12.0</version>
    </dependency>
    <!-- Function Compute OpenAPI 2023-03-30 -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>fc20230330</artifactId>
      <version>4.3.5</version>
    </dependency>
  </dependencies>
</project>
~~~

**Note:** this is a learning Maven POM to identify dependencies and reproduce configuration. It does not yet include plugins to run a main class, a test framework, or application code; **do not run APIs with side effects automatically**. In a real project, check these releases on **Maven Central/SDK Center**, update to **tested** versions, and pin them in dependency management. This material uses JDK 17 as the application runtime; V2.0 SDKs generally support Java 8+, but you must verify **the compatibility of each product SDK and transitive dependencies**.

### 6.3. Tea Runtime Dependencies

SDK V2.0 commonly pulls in the following libraries:

- **com.aliyun:tea** — Darabonba runtime/error types.
- **com.aliyun:tea-openapi** — common OpenAPI Config and client transport.
- **com.aliyun:tea-util** — RuntimeOptions and utilities.
- **com.aliyun:credentials-java / credentials-api** — credentials management.
- **com.aliyun:openapiutil** — certain OpenAPI processing utilities.
- **com.aliyun:tea-xml / alibabacloud-gateway-spi** — depending on the product.

Do not manually add all of these with **latest** to your POM. Typically, the product SDK pulls them in transitively; add them directly only when you need a specific API class or have evidence of a version conflict to resolve. When multiple product SDKs pull in different Tea runtime versions, inspect the Maven **dependency tree** and manage a **tested compatible set of versions**, rather than forcing a transitive JAR upgrade solely to pass a security scanner without running regression tests.

### 6.4. Maven Version, API Version, and Lifecycle

A new release of **com.aliyun:ecs20140526** may:

- Add classes for new operations while keeping the **API version unchanged**.
- Fix bugs in request signing, endpoint resolution, serialization, or response mapping.
- Upgrade Tea/credentials dependencies or apply security patches.
- Add compatible retry/circuit behavior.
- Introduce serialization or field getter changes requiring regression tests.
- Retain deprecated methods while the portal suggests migration.

Therefore, **simply changing the version number in `pom.xml` and deploying** is not enough. You must read release notes, build/test, and verify request behaviors in a sandbox.

## 7. Java SDK V2.0: Client, Config, Request/Response, and RuntimeOptions

### 7.1. Key Classes

| Component | Role |
|---|---|
| **com.aliyun.ecs20140526.Client** | Generated ECS client, invokes ECS OpenAPI |
| **com.aliyun.teaopenapi.models.Config** | Credentials, endpoint, region, proxy, timeout, HTTPS |
| **com.aliyun.credentials.Client** | Default credential chain and auto-refresh (type-dependent) |
| **DescribeInstancesRequest** | Typed parameters for the operation |
| **DescribeInstancesResponse** | Typed response containing status/body |
| **com.aliyun.teautil.models.RuntimeOptions** | Per-request overrides for timeout, retry, proxy |
| **TeaException** | Service/business error; reads error code and request ID when present |
| **TeaUnretryableException** | Network/client failure after retry budget or unretryable error |
| **withOptions** methods | Invoke an operation with runtime overrides |
| **SDK generated request IDs** | Used to correlate with Alibaba Cloud support/logs |

### 7.2. Read-Only ECS Java Example Using the Default Credential Chain

~~~java
// Java 17 demo, SDK artifact com.aliyun:ecs20140526.
// Queries ECS metadata only; does not create or delete resources.
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyDemo {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("ALIBABA_CLOUD_REGION_ID");
        String endpoint = System.getenv("ALIBABA_CLOUD_ECS_ENDPOINT");
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("Missing region");
        }
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalArgumentException("Missing ECS endpoint");
        }

        // Credentials tool: default credential provider chain.
        // In ECS/ACK prefer workload role/OIDC rather than static AK.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();
        Config config = new Config()
            .setCredential(credentials)
            .setRegionId(region)
            .setEndpoint(endpoint)
            .setProtocol("HTTPS");

        Client ecs = new Client(config);
        DescribeInstancesRequest request = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageSize(10);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 5000; // milliseconds
        runtime.readTimeout = 10000;
        runtime.autoretry = false;      // explicit for this read-only lab

        try {
            DescribeInstancesResponse response =
                ecs.describeInstancesWithOptions(request, runtime);
            // In production log only necessary metadata, never all instance
            // details such as IPs/user data without business justification.
            System.out.println("DescribeInstances call succeeded.");
            if (response.body == null) {
                throw new IllegalStateException("Unexpected empty body");
            }
        } catch (TeaUnretryableException network) {
            System.err.println("Network/transport failure: " +
                network.getClass().getSimpleName());
            throw network;
        } catch (TeaException service) {
            System.err.println("ECS API error code: " + service.getCode());
            // Keep requestId separately from a sanitized error context.
            throw service;
        }
    }
}
~~~

**This snippet illustrates the SDK V2.0 structure** per ECS documentation: Config, Client, typed request/response, and RuntimeOptions. **`String.isBlank()` requires Java 11+**; the POM in section 6 uses **Java 17**. If learners must use Java 8, replace it with a **`trim().isEmpty()`** check. When actually building, verify the product SDK version, credential chain, and generated model getters against the pinned release.

**Do not run with a root AccessKey.** The default configuration only works when a valid credential source is present (RAM role on ECS, role/OIDC on ACK, STS, environment/profile). Otherwise, the SDK will report that no credentials were found — that is a good safeguard, not a reason to put secrets in source code.

### 7.3. Role of the Client Lifecycle

Instantiating a **Client** on every incoming HTTP request to the application wastes connections and credential fetching and can create pressure. Reuse the client at the application or service bean scope, managing credential provider caching and shutdown per the SDK contract. V2.0 is described by Alibaba Cloud as having thread-safe clients for multi-service applications; however, **mutable request objects, runtime settings, listeners, and standalone product SDKs** are not necessarily thread-safe. Do not share a single Request object and mutate `RegionId` across multiple threads.

### 7.4. Common Mistakes

~~~java
// WRONG: confusing Maven SDK version 5.3.0 with API version 2014-05-26.
// The client does not accept a parameter like "apiVersion=5.3.0" this way.

// WRONG: placing static AccessKey literals in source code.
// config.setAccessKeySecret("a-real-secret");

// WRONG: dumping the entire response to logs can expose private network metadata.
// System.out.println(response.body.toMap());

// RIGHT: pin dependency, use workload credential provider,
// per-region endpoint, read-only API test, request-ID tracing.
~~~

### 7.5. Should One Client Be Created Once for All Products?

There is no neutral **Client** that contains every ECS/VPC/FC operation. Each product SDK has a **generated Client class** per API version, and each class configures its corresponding **endpoint/region**. You can safely share **one credentials provider** across multiple product clients:

~~~text
                         shared CredentialsProvider
                               /     |     \
                              /      |      \
ECS Client (ecs20140526) ----       |       ---- VPC Client (vpc20160428)
                                    |
                           FC Client (fc20230330)

Each client:
  - own service endpoint and RegionId
  - own generated request/response models
  - own per-product error and quota behavior
~~~

## 8. Java SDK V1.0 vs. V2.0: When to Keep, When to Migrate?

### 8.1. Differences Go Beyond Dependency Names

| Criterion | Classic SDK V1.0 | Darabonba/OpenAPI SDK V2.0 |
|---|---|---|
| Positioning | Legacy systems | **Preferred for new projects** |
| ECS artifact example | **aliyun-java-sdk-ecs** + core | **ecs20140526** |
| Java packages | Typically **com.aliyuncs...** | **com.aliyun.ecs20140526...** |
| Client | Legacy DefaultAcsClient/IClientProfile | Generated **Client(Config)** per API |
| Request/response | Classic SDK models | Darabonba generated models |
| Core dependencies | aliyun-java-sdk-core | tea/tea-openapi/tea-util/credentials |
| Credentials | V1 profile/credential mechanisms | V2 Credentials provider/temporary role support |
| Runtime options | V1-specific API methods | **RuntimeOptions** via withOptions |
| 2026 support direction | Maintenance, restricted for new projects | Java V2.0 GA, recommended |
| Code migration | No drop-in class replacement | Must update imports, client, auth, exception handling |

**V2.0 is not directly binary- or semantically compatible with V1.0**, though they can **coexist in the same project** due to different namespaces. Alibaba Cloud recommends upgrading gradually product by product / module by module to avoid big-bang migrations. When a V1.0 app runs stably with no new upgrade requirements, do not rush to upgrade simply because of the V2 label; plan with regression tests and a lifecycle/security risk assessment.

### 8.2. V1.0 Sample for Recognizing Legacy Code

~~~java
// Illustrates Classic V1.0 style only; do not run in production.
import com.aliyuncs.DefaultAcsClient;
import com.aliyuncs.IAcsClient;
import com.aliyuncs.profile.DefaultProfile;
import com.aliyuncs.ecs.model.v20140526.DescribeInstancesRequest;

DefaultProfile profile = DefaultProfile.getProfile(
    "cn-hangzhou", "RAM_USER_KEY_ID", "RAM_USER_KEY_SECRET");
IAcsClient legacyClient = new DefaultAcsClient(profile);

DescribeInstancesRequest req = new DescribeInstancesRequest();
req.setRegionId("cn-hangzhou");
// Legacy method: client.getAcsResponse(req).
~~~

**This V1 illustration must not be copied verbatim**: it shows a signature with static AKs that must be replaced by a secure provider in real environments, and illustrates how packages differ from V2. Do not migrate by search-and-replacing **com.aliyuncs** with **com.aliyun**, because request/response models and client methods do not map one-to-one.

### 8.3. Module-by-Module Upgrade Roadmap

1. Build an **inventory of existing V1 SDKs**: ECS, VPC, RAM, RDS, other products, versions, and import usages.
2. Identify the actual **API operations** being called: DescribeInstances, CreateInstance, Modify...; document request parameters and expected outputs.
3. On SDK Center, select the right **API version + Java SDK V2.0**; verify operation support.
4. Add V2 dependencies alongside V1 **temporarily** in a migration branch.
5. Build an adapter interface so callers do not depend directly on SDK classes.
6. Migrate **credential provider**, region/endpoint, timeouts, errors, pagination, and request IDs.
7. Run mock/service contract tests, read-only sandbox tests, and idempotent write operation tests.
8. Check the dependency tree, scan for CVEs, and verify source-level compatibility; upgrade modules incrementally.
9. Canary-deploy low-risk endpoints, compare V1/V2 outputs (without logging PII), and prepare a rollback plan.
10. Remove V1 product/core artifacts once unused; lock dependency versions and update runbooks.

### 8.4. Avoid Mixing Models Across Two API Versions

~~~text
V1  import com.aliyuncs.ecs.model.v20140526.DescribeInstancesRequest;
V2  import com.aliyun.ecs20140526.models.DescribeInstancesRequest;

Both classes have the same simple name but are TWO distinct types.
Do not pass a V1 request into a V2 client.
~~~

In a multi-module Spring Boot app, keep generated models behind a **service adapter boundary** and map them to application business DTOs. Do not let controllers return raw SDK ECS `DescribeInstancesResponse` objects, as model upgrades will unintentionally alter your public API contract.

## 9. OSS Is a Standalone SDK: Choose Java SDK V2 Instead of Guessing OpenAPI Names

### 9.1. Two OSS Java SDK Families

| Attribute | OSS Java SDK V1 | OSS Java SDK V2 |
|---|---|---|
| Maven artifact | **com.aliyun.oss:aliyun-sdk-oss** | **com.aliyun:alibabacloud-oss-v2** |
| Typical Java packages | **com.aliyun.oss...** | **com.aliyun.sdk.service.oss2...** |
| Client | OSSClient/OSSClientBuilder | **OSSClient.newBuilder()** |
| Credential provider | V1 OSS credentials classes | V2 OSS credentials classes |
| Actions | PutObject/GetObject, bucket APIs | PutObject/GetObject, paginator, async support |
| Resource lifecycle | V1 shutdown mechanism | **AutoCloseable/close()** in V2 |
| Versioning | Official V1 samples still exist | V2 is a standalone SDK, not a Tea OpenAPI generated SDK |

Per the **OSS SDK Quick Start (12/10/2026)**, Java V2 shows example dependency **0.5.1**. Per **OSS SDK for Java 2.0 (05/2026)**, SDK V2 supports Java 8+ and the page is marked **preview**; therefore, verify **current support status/feature parity** at production time, especially if workloads require OSS-specific upload/download/streaming, signed URLs, resumable upload, or migration from V1.

### 9.2. An OSS V2 Example Uploading an Object to a Sandbox Bucket

~~~xml
<!-- OSS V2 Java: this is NOT artifact com.aliyun:oss20190517 -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>alibabacloud-oss-v2</artifactId>
  <version>0.5.1</version>
</dependency>
~~~

~~~java
// OSS Java SDK V2, illustrated on a private test bucket.
// EnvironmentVariableCredentialsProvider reads OSS_ACCESS_KEY_ID/SECRET.
// Use a dedicated object key only; do not run against a production bucket.
import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.credentials.EnvironmentVariableCredentialsProvider;
import com.aliyun.sdk.service.oss2.models.PutObjectRequest;
import com.aliyun.sdk.service.oss2.transport.BinaryData;

public class OssV2Lab {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("OSS_REGION");
        String bucket = System.getenv("OSS_LAB_BUCKET");
        if (region == null || bucket == null) {
            throw new IllegalArgumentException("Missing OSS lab settings");
        }

        try (OSSClient oss = OSSClient.newBuilder()
            .region(region)
            .credentialsProvider(new EnvironmentVariableCredentialsProvider())
            .build()) {

            PutObjectRequest put = PutObjectRequest.newBuilder()
                .bucket(bucket)
                .key("sdk-lab-001/hello.txt")
                .body(BinaryData.fromString("Hello Alibaba Cloud OSS"))
                .build();
            oss.putObject(put);
            System.out.println("Uploaded demo object to lab bucket.");
        }
    }
}
~~~

**Least-privilege permission:** **oss:PutObject** on the specific bucket's object prefix; do not grant permission to manage all buckets. This code **writes an object**, may incur storage/request charges, and **overwrites an object with the same key** if policy permits. Use a unique key per lab run, check Versioning/Object Lock, and clean up objects **only after verifying ownership**. In production, **EnvironmentVariableCredentialsProvider** is only suitable when valid secrets are supplied via secret injection; prefer a RAM role/STS provider or V2 credential chain supported by the app and test rotation, avoiding long-lived static AKs in pods.

### 9.3. Differences to Check When Migrating OSS V1 → V2

- **OSSClientBuilder** and class names differ; do not use V1 code with the V2 artifact.
- V2 **OSSClient** supports try-with-resources; do not create and discard a client per request—manage a clear lifecycle.
- **Bucket region/endpoint** represents the data region; you cannot arbitrarily use an ECS endpoint to access OSS.
- **Signature V4** and endpoint policies must follow current requirements; some accounts/regions require specific domains.
- Starting **20/03/2025**, OSS documentation notes a policy restricting certain **default public endpoints for new OSS users in Chinese mainland**; a **CNAME/custom domain/HTTPS certificate** may be required for corresponding data APIs if applicable. Do not assume this condition is identical across all countries/regions.
- **Multipart/resumable upload**, retry policies, and payload streaming have different idempotency/ETag/checksum behaviors; test separately for large workloads.
- Migrate **signed URL, ACL, bucket encryption, and server-side KMS** logic to the new SDK using its specialized APIs rather than just swapping artifacts.
- V2 Java SDK has a dedicated **OSSAsyncClient**; do not mistake it for the async artifact of ECS OpenAPI.

### 9.4. Important Fact About OSS API Version

OSS data-plane APIs follow their own HTTP signature and endpoint rules; **OSS Java SDK V2 does not follow the `com.aliyun:ossYYYYMMDD` naming style of ECS**. If you are managing OSS via an Alibaba Cloud OpenAPI that has its own date/version, look up that exact operation in SDK Center. However, object uploads/downloads should generally use the **OSS-specific SDK** supported by current OSS documentation.

## 10. ApsaraMQ: Instance Version, Protocol, and SDK Must Match

### 10.1. New RocketMQ Java Projects: Prefer gRPC Where Applicable

Per the **ApsaraMQ for RocketMQ Java SDK Version Guide (27/08/2026)**:

| Option | Artifact | Protocol | Guidance |
|---|---|---|---|
| **RocketMQ 5.x gRPC** | **org.apache.rocketmq:rocketmq-client-java** | gRPC v2 | **Recommended for new projects on 5.x instances** |
| RocketMQ 5.x Remoting | **org.apache.rocketmq:rocketmq-client** | Remoting | Legacy/protocol compatibility |
| RocketMQ Spring gRPC | **org.apache.rocketmq:rocketmq-v5-client-spring-boot-starter** | gRPC v2 | Spring Boot integration |
| RocketMQ Spring Remoting | **org.apache.rocketmq:rocketmq-spring-boot-starter** | Remoting | Systems using legacy protocol |
| RocketMQ ONS TCP | **com.aliyun.openservices:ons-client** | ONS/TCP | Migration/legacy compatibility |
| RocketMQ **management OpenAPI** | Product/version-specific generated SDK | HTTP RPC/ROA | **Create/manage topics/groups/instances**, not a data-plane client |

August 2026 documentation illustrates:

~~~xml
<!-- RocketMQ gRPC 5.x: messaging SDK, not Alibaba Cloud OpenAPI V2 -->
<dependency>
  <groupId>org.apache.rocketmq</groupId>
  <artifactId>rocketmq-client-java</artifactId>
  <version>5.2.2</version>
</dependency>
~~~

**Do not install `com.aliyun:ecs20140526` to send RocketMQ messages.** Likewise, do not install **rocketmq-client 5.3.1 Remoting** and copy **rocketmq-client-java 5.2.2 gRPC** sample code: builder classes, client endpoints, auth, and consumer semantics differ.

### 10.2. RocketMQ Compatibility Checklist

1. Is the instance running **5.x or 4.x**, and which subscription/edition?
2. Does the broker endpoint accept **gRPC or Remoting**; are VPC/public endpoints and TLS compatible?
3. Is the SDK version supported by the instance documentation, and are there public endpoint restrictions for Serverless?
4. Producer types and message types: normal, ordered, delayed, transactional?
5. Consumer type **PushConsumer/SimpleConsumer**, ACK/visibility/retry policy?
6. Is **broadcasting** or legacy stream mode needed? Feature parity varies between gRPC and Remoting.
7. How do credentials involving **instance-level ACL user/AccessKey** differ from management OpenAPI RAM?
8. Is the Spring Boot starter version compatible with the current Spring Boot/JDK?
9. Are retry/DLQ retention/consumer group settings configured for the right protocol?
10. Before migrating, is there a plan for **offsets, group identity, and duplicate message handling**?

**Migrating SDK protocols changes behavior**, not just library versions. Consumer group/retry/transaction semantics may differ. Test with a sandbox topic/group and ensure at-least-once/idempotency at the business layer.

### 10.3. Kafka and RabbitMQ

| Task | SDK client | Must verify |
|---|---|---|
| Send/receive Kafka messages | **Apache Kafka Java client** (org.apache.kafka:kafka-clients) | Broker version, SASL/TLS, bootstrap servers, consumer group/offset |
| Send/receive RabbitMQ messages | **AMQP Java client** (com.rabbitmq:amqp-client) | vhost, exchange/queue, TLS, ACK/NACK, retry/DLX |
| Manage ApsaraMQ for Kafka instance | OpenAPI SDK per Kafka product/API version | IAM/RAM, endpoint, instance region |
| Manage ApsaraMQ for RabbitMQ instance | OpenAPI SDK per RabbitMQ product/API version | Resource creation vs. AMQP data plane |

**Kafka `bootstrap.servers` is not an OpenAPI endpoint** and a **RabbitMQ AMQP URL is not an Alibaba Cloud RPC API URL**. Choosing the wrong client can cause protocol/SSL handshake errors even when the hostname and credentials are valid.

## 11. ApsaraDB RDS, PolarDB, and Java SQL Clients

### 11.1. Two Completely Different Access Paths

A Java service using RDS MySQL may need both:

1. **RDS OpenAPI SDK**: create instances, view backups, edit whitelists/parameters/monitoring, or configure accounts. Select the product/API version in OpenAPI Explorer.
2. **JDBC**: SELECT/INSERT/UPDATE transactional data inside MySQL. Use **MySQL Connector/J**, Spring Data JDBC/JPA, MyBatis, or an appropriate ORM.

~~~mermaid
flowchart TD
    APP["Java service"] --> ADMIN["RDS OpenAPI SDK\nmanagement control plane"]
    APP --> JDBC["JDBC/Connection pool\nbusiness data plane"]
    ADMIN --> ALI["Alibaba Cloud control plane\nDescribeDBInstances/Modify..."]
    JDBC --> MYSQL["RDS MySQL private endpoint\nSQL transactions"]
    MYSQL --> DATA["orders, users, outbox tables"]
~~~

Do not manage credentials the same way: **OpenAPI SDK** uses RAM/STS, whereas **JDBC** uses **database user/password/credential rotation**. Granting RAM permission to manage RDS does not grant SQL SELECT access to the database; granting a MySQL user does not allow that user to create or resize an RDS instance.

### 11.2. When Do RDS APIs Require a Different Region?

If a **DB instance** is in **region A** but an OpenAPI request is sent to region B's endpoint, you may receive **InvalidRegionId/instance not found** or a routing mismatch. Look up the API version and endpoint in the RDS portal rather than reusing an ECS or OSS URL. For JDBC, use the **private connection string** in the app's VPC/RDS region with proper allowlists, security groups, TLS, and credential policies.

### 11.3. Anti-Confusion Examples

~~~text
Requirement: read the orders table in RDS MySQL
Wrong: look for an RDS OpenAPI DescribeOrders and generate a Maven artifact.
Right: Spring JDBC/JPA -> SELECT ... FROM orders WHERE order_id = ?

Requirement: list RDS instances in an account
Wrong: use a JDBC connection to query cloud account metadata.
Right: select RDS Product + DescribeDBInstances in OpenAPI Explorer.

Requirement: take a DB snapshot or change instance class
Right: RDS OpenAPI SDK + RAM permission + approval + cost review.
~~~

## 12. Credential Strategy: Choose Identity Before Running the SDK

Alibaba Cloud SDK V2.0 uses the **Credentials tool** to obtain AccessKeys/STS tokens and refresh session credentials. The **Manage Credentials (21/06/2026)** guide describes **access_key, sts, ram_role_arn, ecs_ram_role, oidc_role_arn, credentials_uri, and bearer** types, along with the default provider chain.

### 12.1. Which Credential Type Should Be Used?

| Java App Environment | Recommendation | Reason |
|---|---|---|
| **Local laptop/CI sandbox** | RAM user access via approved profile/STS; avoid root | Easy to revoke, minimal privilege |
| **ECS instance** | **Instance RAM Role** via metadata service | Avoids storing long-term AK on the machine |
| **ACK Pod** | **RRSA/OIDC RAM Role**, dedicated ServiceAccount | Per-workload role, automatic STS renewal |
| **Function Compute** | Appropriate function execution/service role | Runtime manages identity per product support |
| **Cross-account automation** | **AssumeRole (RAMRoleARN)**, with external ID when needed | Limits scope/TTL and enables auditing |
| **Trusted credential broker** | **Credentials URI** following security policy | Dynamic token delivery |
| **Build/release pipeline** | Federated workload identity/STS if supported | Avoids long-lived AKs in CI logs |
| **OSS Java SDK V2** | Product-specific CredentialsProvider | Do not use Tea provider as a drop-in if adapter unsupported |
| **RocketMQ gRPC** | Per-instance client ACL/user/TLS | Distinct from RAM used for management API |

**Do not use a root AccessKey in production**, even for read-only ECS operations. A root AK typically has broad scope, and leaking a single secret can compromise the entire account.

### 12.2. Using the Default Credential Provider Chain

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

// Java OpenAPI V2; do not put secrets in source code.
Client credentialClient = new Client();
Config ecsConfig = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
~~~

Condition: the runtime must have a valid credential source. The provider chain can try **JVM system properties, environment variables, OIDC RAM role, shared profile/config, ECS RAM role/metadata, and credentials URI** per **Credentials tool V2** docs. **The exact order and profile format** depend on the version; do not read V1 docs and assume the V2 provider chain behaves identically.

### 12.3. ECS: Instance RAM Role and IMDS

An ECS worker should not hold a static AK. Approach:

1. Platform admin creates a **RAM role** with a trust policy for ECS.
2. Grant scoped custom permissions such as **ecs:DescribeInstances** or **vpc:DescribeVSwitches**.
3. Attach the role to the ECS instance in the appropriate environment.
4. SDK Credentials tool uses **ecs_ram_role/default chain** to obtain STS tokens via the **Instance Metadata Service**.
5. Protect IMDS with hardened mode (IMDSv2), blocking metadata SSRF and unnecessary container access.
6. The credential provider automatically refreshes per cache/expiry policy.
7. Negative test: the role cannot create/delete resources outside its permissions.

2026 documentation states that the Credentials tool can refresh **ecs_ram_role** about **15 minutes** before expiry, depending on version. For production, verify **credentials-java**, IMDSv2, and token-expiry behavior.

### 12.4. ACK: RRSA and OIDC Roles

ACK can bind **RAM Roles for Service Accounts (RRSA)** to a Kubernetes ServiceAccount so pods receive a mounted OIDC token. The **Credentials tool `oidc_role_arn`** exchanges the token via STS for temporary permissions:

~~~mermaid
flowchart LR
    POD["ACK Pod\nServiceAccount"] --> OIDC["OIDC token file"]
    OIDC --> TOOL["Credentials tool\noidc_role_arn"]
    TOOL --> STS["AssumeRoleWithOIDC"]
    STS --> TEMP["Temporary credentials"]
    TEMP --> SDK["ECS/VPC OpenAPI Client"]
~~~

Environment variables commonly mentioned in docs:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

**Do not copy OIDC tokens into Docker images**; do not share one broad-permission role across all namespaces. Kubernetes ServiceAccount permissions, RAM permissions, and SQL database permissions are **three separate layers**.

### 12.5. Reusing Credential Providers and Avoiding Wrong Chains

Do not call `getCredential()` manually on every HTTP request and print AccessKeys, as this increases network calls to STS/IMDS, risks throttling, and leaks secrets. Reuse the credentials client/provider and cloud product clients with a clear lifecycle.

**Pitfall:** when a workload is expected to use a role but the container still has legacy **ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET** in the environment, the provider chain may pick the other credential due to precedence. Detect the **credential source** without printing secrets, use an explicit provider if needed, remove static AKs from production, inspect ActionTrail, and test negative permissions using the actual runtime identity.

## 13. Region, Endpoint, and Network: Three Different Parameters

### 13.1. RegionId Is Not a Hostname

| Component | Example | Purpose |
|---|---|---|
| **RegionId** | cn-hangzhou | Region where the resource resides |
| **Endpoint** | ecs.cn-hangzhou.aliyuncs.com | Actual hostname to send HTTPS requests to |
| **Network** | public/VPC | Network path to the service |
| **Product code** | ECS/VPC/FC | API/endpoint table per product |
| **Resource ID** | i-xxxxxxxx | Object identifier within account/region |
| **Identity** | RAM principal | Who is authorized to act |

For **Describe/Modify/Delete**, choose the **resource's region**. For **Create**, choose the region suited for latency, data residency, cost, and availability. An endpoint responding over HTTPS does not prove the operation or feature supports that resource region.

### 13.2. Two Ways to Configure SDK V2.0

Per **Configure Endpoints (29/08/2026)**:

~~~java
// Approach 1: explicit endpoint, verified in the API portal.
Config explicit = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Approach 2: let the SDK resolver use RegionId when supported by the product.
Config resolved = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou");
~~~

If a VPC endpoint is needed and supported by the product/region:

~~~java
Config privateConfig = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setNetwork("vpc");
~~~

**Network `vpc`** is not a URL transformation applicable to every product. Notably, Simple Log Service has specific endpoint options, such as **intranet/accelerate** per its documentation; do not blindly append **-vpc** to every host. When an explicit endpoint is set, verify precedence with the region/network resolver.

### 13.3. Choosing a Secure Access Path

~~~mermaid
flowchart TD
    APP["Java workload"] --> LOC{"Inside Alibaba Cloud VPC?"}
    LOC -->|Yes| P["Check product's VPC endpoint support"]
    LOC -->|No| PUB["Public HTTPS endpoint\nTLS + egress control"]
    P -->|Available| PRIV["Private endpoint/DNS\nVPC route + RAM"]
    P -->|Unavailable| PUB
    PRIV --> CALL["OpenAPI request"]
    PUB --> CALL
    CALL --> CHECK["Validate RegionId and resource permissions"]
~~~

With ECS/ACK, check VPC/vSwitch/Security Group/Network ACL, DNS, NAT/proxy, and TLS truststore. **Do not disable SSL validation** or open RDS ingress to the entire Internet to fix timeouts. Public endpoints may face account/region restrictions, especially for certain OSS data operations.

### 13.4. Endpoint Error Classification

| Error | Investigate first |
|---|---|
| **UnknownHostException** | Host typo, DNS/VPC resolver |
| **ConnectTimeoutException** | Route/NAT/security group/network ACL |
| **SSLHandshakeException** | TLS, CA truststore, SNI, proxy |
| **InvalidRegionId / endpoint can't operate this region** | Host/region mismatch or unsupported region |
| **403 UnauthorizedOperation** | Credential/RAM policy/resource scope |
| **404 API not found** | Wrong endpoint/path/method/API version |
| **Throttling/RequestLimitExceeded** | API quota/rate limits |
| **SDK.ServerUnreachable** | Network/server, inspect sanitized logs |

## 14. Timeouts, Retries, and Idempotency in Java SDK V2.0

### 14.1. Defaults per Java Documentation

| Setting | Reference default | Notes |
|---|---|---|
| Connect timeout | **5,000 ms** | Connecting to the endpoint |
| Read timeout | **10,000 ms** | Waiting for response |
| Automatic retry | **Disabled by default** | When enabled, max 3 attempts per docs if unset |
| Retry | Network exceptions, not business errors | Behavior depends on product/runtime |
| RuntimeOptions vs Config | **RuntimeOptions takes precedence** | Per-request overrides global |

Defaults reference 2025–2026 documentation; do not treat them as immutable across all SDKs/products. **A timeout does not prove the server has not created the resource.**

### 14.2. Per-Call RuntimeOptions

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

// Apply ONLY to READ-ONLY DescribeInstances.
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000;
runtime.readTimeout = 10000;
runtime.autoretry = true;
runtime.maxAttempts = 3;

DescribeInstancesResponse response =
    ecsClient.describeInstancesWithOptions(describeRequest, runtime);
~~~

**Do not copy this retry setting to CreateDisk/RunInstances/DeleteObject.** Commands with side effects need a **ClientToken or idempotency contract**, plus state checkpointing if the response is lost.

### 14.3. ECS ClientToken

ECS **How to Ensure Idempotence (10/04/2026)** documentation describes many operations supporting **ClientToken** (`RunInstances`, `CreateInstance`, `CreateDisk`, `CreateSnapshot`, `ModifyInstanceSpec`...). Retrying with the same token + same parameters preserves the logical outcome; the same token with different parameters can return **IdempotentParameterMismatch**.

~~~text
Business operation: provision-training-vm-20261129-001
ClientToken: 523f4b68-7b11-466e-8d7f-1b1ec8b57acc

Attempt 1: RunInstances(SAME token, parameters)
Attempt 2: RunInstances(SAME token, SAME parameters)
After confirmed: Save InstanceId into operation ledger

New unrelated resource: NEW token after approval
~~~

For operations without `ClientToken` support, query resource state/tags, use an operation ledger and reconciliation, and retry only when safe. Do not generate a new UUID per attempt, as that can create multiple VMs and multiple bills.

### 14.4. Backoff, Throttling, and Nested Retries

An illustrative backoff:

\[
t_n = \min(t_{\max},t_0 \cdot 2^{n-1}) + jitter
\]

If the SDK retries 3 times, Spring Retry retries 3 times, and the message consumer retries 3 times, a single logical action can produce **27 attempts**. Use bounded retries, deadlines, token buckets, circuit breakers, metrics, and a unified policy.

When an API returns **Throttling/429/RequestLimitExceeded**: check quotas per product/region/account, limit concurrency, apply backoff+jitter, honor `Retry-After` if present, and do not spawn unbounded threads. For billable resource-management APIs, investigate actual effects before retrying.

## 15. Pagination and Data Completeness

Products use different pagination mechanisms: **PageNumber/PageSize**, **NextToken/MaxResults**, **Marker/NextMarker**, or OSS Java V2's dedicated paginator.

### 15.1. The First Page Is Not All Resources

~~~text
DescribeInstances(region=cn-hangzhou, pageSize=10)
  => may return at most 10 records/page.

If an account has 213 ECS instances,
an app reading only the first page and reporting "10 instances exist" is a BUG.
~~~

### 15.2. Bounded Pseudocode

~~~java
// Pseudocode: field names/response structures depend on the specific API.
int page = 1;
int size = 50;
while (page <= MAX_PAGES) {
    Request req = new Request().setPageNumber(page).setPageSize(size);
    Response response = client.describeResources(req);
    for (Resource resource : response.items()) {
        collectSafely(resource);
    }
    if (response.items().isEmpty() ||
        page * size >= response.totalCount()) break;
    page++;
}
~~~

**Do not use this pseudocode verbatim**: read the actual pagination contract in OpenAPI Explorer. With **NextToken**, pass the exact token returned by the server and stop when no token remains. When account inventory changes between pages, data may be duplicated or missed; deduplicate by ResourceId or use APIs with snapshot semantics if required.

### 15.3. Best Practices for Large Inventories

- Respect page size limits from API docs; do not set 10,000 arbitrarily.
- Do not query full cloud inventory every time a user opens a dashboard.
- Retry with backoff when throttled; maintain checkpoints for long-running jobs.
- Deduplicate resource IDs and protect private metadata (IPs, tags, DNS).
- For large datasets, use streaming/processors rather than holding everything on the heap.
- Where an SDK offers a built-in paginator, prefer the supported implementation.

## 16. Proper Exception and Request ID Handling

### 16.1. Two Common Exception Groups in Tea SDK

Per **ECS Java SDK V2.0 Call Examples (10/04/2026)**:

- **TeaException:** typically represents business/service/API errors, exposing **getCode(), getMessage(), getData()**. Classify by code rather than catching and retrying everything.
- **TeaUnretryableException:** typically indicates network/transport issues or an exhausted retry budget. You may inspect the last request for debugging, but never dump raw HTTP requests if headers/tokens contain sensitive information.
- **RuntimeException/IllegalArgumentException:** application/validation bugs, not provider outages.
- **CredentialException:** unable to find credentials or STS fetch failed, distinct from a 403 service permission error.
- **Other product SDK exceptions:** OSS Java V2 has its own **ServiceException**; RocketMQ gRPC, Kafka, and JDBC have their own exception models.

### 16.2. Error Codes Determine Action, Not `catch(Exception)`

| Error Pattern | Category | Action |
|---|---|---|
| UnauthorizedOperation, Forbidden | Permission | Check RAM/resource scope, **do not retry** |
| MissingAccessKeyId, credential chain empty | Client configuration | Supply valid role/profile, do not log secrets |
| InvalidRegionId/invalid endpoint | Configuration | Fix resource region/host |
| InvalidParameter, MissingParameter | Bad request | Fix typed fields, validation |
| ResourceNotFound | Business or eventual consistency | Check resource ID/region/status |
| QuotaExceeded | Capacity/Quota | Manage quotas, request approved increase, do not spam |
| Throttling | Transient/capacity | Backoff+jitter, rate limit |
| InternalError/ServiceUnavailable | Potentially transient | Bounded retry if idempotent, log request ID |
| Connection timeout | Network/unknown outcome | Investigate connectivity, do not assume write didn't happen |
| Read timeout after CreateInstance | **Ambiguous side effect** | Check ClientToken/resource state before retrying |
| SSL handshake fail | Security/network | Check CA/proxy/TLS; do not disable verification |

### 16.3. Controlled API Error Handling Example

~~~java
try {
    DescribeInstancesResponse resp =
        ecs.describeInstancesWithOptions(request, runtime);
    System.out.println("Read-only ECS query completed");
} catch (TeaUnretryableException e) {
    // Do not log raw e.getLastRequest() or credential headers.
    System.err.println("Transport failure, check endpoint/timeout");
    throw e;
} catch (TeaException e) {
    String apiCode = e.getCode();
    System.err.println("API error class: " + apiCode);
    // Business/service-level mapping happens in the adapter.
    throw e;
}
~~~

**Do not return `TeaException.getMessage()`/`getData()` directly in public HTTP responses.** Those fields may contain request metadata or resource identifiers; expose only normalized error codes and a correlation ID to callers, while keeping controlled request IDs in logs.

### 16.4. Request ID Is Not an Idempotency Key

- **RequestId** is assigned by the server to correlate a single API request.
- **ClientToken** is a client input ensuring idempotency for a logical create/modify operation when supported by the API.
- **TraceId** links observability across multiple services.
- **Business operationId** is generated by the application to track an ECS/resource provisioning saga.

Do not use the first attempt's RequestId as the ClientToken for a retry, because RequestId may only be known **after a response** and lacks idempotency semantics.

## 17. Spring Boot Integration: One SDK Adapter per Product

### 17.1. Why Avoid Calling SDKs Directly from REST Controllers?

If a controller depends directly on ECS generated models, every SDK field, endpoint, or error class change can break your application's API response. Controllers also struggle to manage retries, caching, rate limits, RBAC, and auditing.

A recommended structure:

~~~mermaid
flowchart TD
    HTTP["REST Controller\nbusiness DTO"] --> USE["Application Use Case\npermission and approval"]
    USE --> PORT["CloudInventoryPort\nbusiness interface"]
    PORT --> ECS["AlibabaEcsAdapter\nECS V2 Client"]
    USE --> OSSPORT["LearningObjectPort"]
    OSSPORT --> OSS["OssV2Adapter\nOSSClient"]
    USE --> MQPORT["EventsPublisherPort"]
    MQPORT --> MQ["RocketMqGrpcPublisher\nmessage client"]
    ECS --> AUD["SLS/ARMS + requestId metrics"]
    OSS --> AUD
    MQ --> AUD
~~~

### 17.2. Illustrative Spring Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaCloudClientConfig {

    @Bean
    public com.aliyun.credentials.Client credentialClient() throws Exception {
        // Workload role/STS/OIDC/profile, not hardcoded secrets.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials) throws Exception {
        String region = requireEnvironment("ALIBABA_CLOUD_REGION_ID");
        String endpoint = requireEnvironment("ALIBABA_CLOUD_ECS_ENDPOINT");
        com.aliyun.teaopenapi.models.Config config =
            new com.aliyun.teaopenapi.models.Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint);
        return new com.aliyun.ecs20140526.Client(config);
    }

    private static String requireEnvironment(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing setting: " + key);
        }
        return value;
    }
}
~~~

This is an **illustrative bean configuration**; product-specific VPC/FC/OSS beans are needed per actual library/version. Do not use a **`com.aliyun.ecs20140526.Client`** bean to call FC. Sharing the Credentials tool across service adapters should only be done when the same identity scope is approved; if an adapter requires a cross-account role, use a separate credential provider/role and audit clearly.

### 17.3. Adapters Should Not Leak Generated DTOs

~~~java
// Business port independent from cloud SDK models.
public interface CloudInventoryPort {
    int countInstances(String region);
}

// Pseudocode: implementation uses ECS DescribeInstances and
// complete pagination; do not expose DescribeInstancesResponse outside.
~~~

Your business API should return **VM count, capacity tier, environment status**, not the entire raw ECS Request/Response JSON. This reduces private metadata leaks and lets you upgrade SDKs without breaking API contracts.

### 17.4. Dependency Injection and Client Reuse

- Create one client per **product + endpoint/region + identity** or specific requirement, not per HTTP request.
- Set timeouts suited to operations; do not apply one project-wide value to both read and write APIs.
- For multi-region inventory, **cache clients by region** with bounds and lifecycle/eviction.
- If the credentials provider refreshes sessions, do not hold a static token copy outside the provider.
- Close **OSSClient/OSSAsyncClient** properly per their lifecycle; for other product SDKs, follow their specific contract.
- Do not share mutable Request/RuntimeOptions across concurrent threads if fields are still modified.
- Record metrics by **product, operation, region, outcome**; avoid high-cardinality labels like `instanceId`.

## 18. Synchronous vs. Asynchronous Java SDK: Choosing by Load and Semantics

### 18.1. Three Types of "Async" Often Confused

| Scenario | Meaning | Example |
|---|---|---|
| **Java async OpenAPI SDK** | SDK method returns a future/non-blocking per separate async package | Java (async) SDK in SDK Center |
| **OSSAsyncClient** | Dedicated OSS V2 client for object operations | Multipart, bucket/list, object I/O |
| **Async cloud operation** | Server accepts request while resource remains CREATING | ECS RunInstances, FC task, CloudFlow execution |
| **Function Compute async invocation** | Function runs after server acceptance | Event-trigger/async FC |
| **ApsaraMQ asynchronous delivery** | Producer sends/broker ACKs and consumer processes later | RocketMQ event stream |

**The Java async SDK does not turn an asynchronous control-plane API into an immediate completion.** For example, `CreateECS` returns an `InstanceId` while the instance is still `STARTING`; both sync and async clients must **poll `DescribeInstanceStatus`** and handle timeouts/rollbacks per lifecycle.

### 18.2. When to Choose the Async SDK?

Choose Java async when:

- Making many independent **read-only Describe** calls at high throughput.
- Avoiding blocking request threads during network I/O.
- The application already uses **CompletableFuture/reactive pipelines** with clear concurrency and cancellation policies.
- The async SDK for the exact product/API version is released and compatibility-tested.

Do not default to async when:

- A provisioning job runs only a few times a day; sync is easier to debug.
- DB transactions are needed within the same thread/context without explicit async boundary management.
- The async SDK version lacks the operation or current JDK support.
- A mutation lacks idempotency, retry budgets, and reconciliation.

### 18.3. Async Maven Artifacts Are Not Sync Artifacts with Renamed Classes

The **Architectural models of Alibaba Cloud Java SDK** page gives the **Java (async)** ECS example as **`com.aliyun:alibabacloud-ecs20140526`** (different from synchronous **`com.aliyun:ecs20140526`**) with its own version. Copy async dependencies **verbatim from SDK Center at the time of use**, as naming, versions, and generated APIs vary across products.

**Do not wrap a synchronous client in `CompletableFuture.supplyAsync` and claim you have upgraded to the async SDK**: that merely moves blocking I/O to another thread pool, still consumes threads, and behaves differently regarding timeouts/cancellation. If justified, use a bounded executor, metrics, deadlines, and shutdown handling.

### 18.4. Async Requires Backpressure and Error Handling

- Enforce **max outstanding requests** instead of creating unbounded futures.
- Classify network vs. service errors inside future `exceptionally`/completion handlers.
- Do not chain non-idempotent `CreateResource` mutations in parallel when resource dependencies exist.
- When cancelling a future, the API request/server side effect **may already have been sent**.
- Maintain an operation ledger and **ClientToken** for supported mutations.
- With Netty/HTTP async clients, control event loops/connection pools and resource shutdown.
- Measure P95/P99 latency, throttling, and CPU/RAM, not just "low thread count."

## 19. API Version Migration and Compatibility Control

### 19.1. Three Distinct Types of Upgrades

| Change | Example | Checks |
|---|---|---|
| **SDK patch/minor release** | ecs20140526 5.x.y → newer release | Maven conflicts, behavior/exception/serialization |
| **New API version** | Product changes YYYY-MM-DD | Operations/models, endpoint, authorization |
| **Protocol/client generation** | RocketMQ Remoting → gRPC, OSS V1 → V2 | Compatibility, auth, replay, resource lifecycle |
| **JDK runtime upgrade** | Java 8 → Java 17/21 | TLS, Java modules, transitive dependencies |
| **Cloud service edition upgrade** | RocketMQ 4.x → 5.x, FC older → FC 3.0 | Supported features, SDK/client contracts |

### 19.2. Version Selection Prioritizes Compatibility

1. Identify the **required API operation**; do not upgrade solely because a newer Maven version exists.
2. Verify that the product API version supports your purchased region/edition/instance.
3. Choose SDK generation V2 if supported and appropriate.
4. Choose the Maven artifact and **pin a tested release**, saving SHA/build locks where required.
5. Verify the dependency graph, vulnerability patches, and runtime compatibility.
6. Write **contract tests** for critical request parameters, response fields, and error codes.
7. Test **resource not found, permission denied, throttling, timeout, and pagination**.
8. For mutations, test idempotency and eventual consistency; avoid production charges.
9. Canary/rollback per service adapter for critical deployments.
10. Document the API version, artifact version, endpoint/region, owner, and deprecation lifecycle in a decision record.

### 19.3. When an API Operation Is Missing in the Generated Client

Do not immediately assume Alibaba Cloud removed the feature. Check sequentially:

- Was the right **Product** selected? Do not confuse ECS with ECI/ESS/ACS.
- Is the **API version** in the package correct?
- Is the Maven artifact version new enough to include the operation?
- Is the operation public, or only supported in specific releases/regions/editions?
- Did the new method/Request model name change in casing or pluralization?
- Was the SDK Center code generated for **Java V2.0** or another SDK generation?
- Are dependencies/classpath loading **two artifacts**, causing import confusion?
- Has Maven/IDE cache not reloaded, or is a repository proxy stale?
- Is **API authorization** granted for the new operation?
- If deprecated, what is the migration guide and current replacement?

### 19.4. One Product Can Have Multiple API Surfaces

For example, **Function Compute** has **FC/2023-03-30** resource management APIs alongside runtime invocation/trigger interfaces. **RDS** has a management API and a SQL endpoint. **RocketMQ** has a management API and gRPC message transport. Always read the **documentation surface** before selecting a package.

Products may use **RPC-style** or **ROA-style** APIs, both of which can be abstracted by V2 generated SDK signing. However, if signing HTTP manually, do not apply one product's signature/canonical request rules to all products. **Prefer generated SDKs** over writing custom signature providers unless truly necessary.
## 20. Security from Maven Dependencies to RAM and Data Plane

### 20.1. Layering Execution Permissions

~~~mermaid
flowchart TD
    USER["Java application / workload identity"] --> CRED["STS / RAM role / OIDC provider"]
    CRED --> SDK["Product-specific Java SDK"]
    SDK --> MGMT["Management OpenAPI\nECS/VPC/RDS/FC"]
    SDK --> DATA["Data plane client\nOSS/RocketMQ/JDBC"]
    MGMT --> RAM["RAM action/resource policy"]
    DATA --> ACL["OSS bucket policy\nRocketMQ ACL/DB user"]
    MGMT --> AUDIT["ActionTrail / CloudMonitor"]
    DATA --> LOGS["SLS/ARMS + business audit"]
~~~

| Component | Recommended Permissions | What NOT to Grant by Default |
|---|---|---|
| ECS inventory reader | `ecs:DescribeInstances`, relevant Describe APIs | `ecs:RunInstances`, `DeleteInstance` |
| VPC inventory reader | `vpc:DescribeVpcs/VSwitches` and scoped model | `vpc:DeleteVpc`, attach network resources |
| FC deployer | Permission to update specific functions via pipeline | Account-wide `AliyunFCFullAccess` |
| OSS upload worker | `oss:PutObject` in lab bucket/prefix | `oss:DeleteBucket`, public-read ACL |
| RocketMQ app consumer | Subscribe to specific topic/group per instance ACL | Resource management/OpenAPI privileges |
| RDS query service | SQL SELECT/UPDATE on specific tables and DB user | RDS cloud instance admin |
| Automation provisioner | Create + describe + tags, limits, idempotency | Out-of-scope resource deletion permissions |
| Audit/support operator | Read logs/metrics, sanitized request IDs | Access to secrets/PII payloads |

**Major distinction:** a RAM policy for ECS/VPC OpenAPI **does not automatically allow** a Java app to read RDS business rows or send RocketMQ messages. Data-plane clients require separate product-specific credentials and permissions.

### 20.2. Secrets and Ephemeral Tokens

- Do not store AccessKeys in **Git, Dockerfiles, Spring `application.yml`, logs, CloudFlow inputs/outputs, or request headers**.
- Do not attach a root AK to CI runners; use time-limited RAM roles/STS/OIDC where possible.
- Do not print **`getCredential().getAccessKeySecret()`** for debugging.
- Use **Secrets Manager/KMS** when credentials are needed for external products; manage rotation/expiry.
- Scope **least privilege** to specific resource ARNs/bucket prefixes/topics when supported.
- Separate **dev/staging/prod accounts and roles**; do not use a laptop admin profile in production pods.
- Enforce service-to-service authentication/HTTPS; never accept **`ignoreSSL=true`** in production.
- Inspect copied logs/dumps, especially `exception.getData()`, last request, and DLQ message bodies.

### 20.3. SCA and Supply-Chain Governance

A signed dependency on Maven Central is not automatically safe. You should:

1. Obtain **groupId/artifactId/version from SDK Center/official docs**.
2. Pin versions in POM or version catalogs; never use **LATEST/RELEASE/dynamic ranges**.
3. Scan Maven dependencies and transitive Tea/HTTP/Jackson/Netty/JDBC libraries with organizational tools.
4. Maintain an **SBOM** and flag **unsupported/EOL** libraries, especially Classic SDK V1 or preview SDKs.
5. Bump dependencies only after security/release review and sandbox regressions.
6. Control Maven repos/mirrors; prevent artifact shadowing or dependency confusion.
7. Check **Licenses/Support** for OSS/RocketMQ open-source clients and Spring Boot plugins.
8. For runtime containers, pin image and JDK patch versions.
9. Secure build environments, signing, and deployment approvals.
10. Have an adapter-level rollback plan when an SDK update breaks the application.

### 20.4. Permission Provisioning Path for Labs

Do not ask users to paste AccessKeys in chat. If permissions are missing:

- Ask an account admin for a **read-only RAM user/role** with ECS Describe access in a sandbox.
- Verify session credentials are injected into the right environment.
- Test only **DescribeInstances** or **DescribeRegions**, never `RunInstances`.
- For OSS, use a **dedicated private test bucket**, a lab object prefix, and minimal cost.
- For RocketMQ, test only on a **test topic/group**, not production event streams.
- Revoke temporary roles/tokens and clean up after the lab, keeping audit trails without raw secrets.

## 21. Observability: Turning SDK Calls into Operational Metrics

### 21.1. Attributes to Collect

| Attribute | Why It Is Needed | Notes |
|---|---|---|
| product | ECS/VPC/OSS/RocketMQ/RDS | Low-cardinality tag |
| sdk_generation | V1.0/V2.0/OSS-V2/gRPC | Diagnose API mismatches |
| api_version | ECS 2014-05-26 | Do not confuse with Maven release |
| sdk_artifact_version | ecs20140526:5.3.0 | Reproduce bugs |
| operation | DescribeInstances/PutObject | Distinguish read vs. mutate |
| endpoint_type | public/VPC | Do not log URLs with secrets |
| region | cn-hangzhou | Residency/network |
| duration_ms | P50/P95/P99 | SLO and timeout tuning |
| response_code | 2xx/4xx/5xx/transport | Error budget |
| error_code | UnauthorizedOperation/Throttling | Remediation classification |
| retry_attempts | 0/1/2 | Retry storm |
| request_id | Server request identifier | Support correlation, controlled logging |
| principal_type | ECS role/RRSA/STS | Must not include access token |
| idempotency_key_hash | Hash/logical action ref | Avoid logging raw client tokens if sensitive |

**Do not use instance IDs/secret values as high-cardinality metric labels.** Instead, place necessary IDs into structured logs/traces with controlled retention and access.

### 21.2. Tracing Flow

~~~mermaid
sequenceDiagram
    participant API as Spring Boot REST
    participant AD as ECS V2 Adapter
    participant CLOUD as Alibaba Cloud OpenAPI
    participant LOG as SLS / ARMS
    API->>AD: List instances (traceId)
    AD->>CLOUD: DescribeInstances(region, page)
    CLOUD-->>AD: Response(RequestId)
    AD->>LOG: operation, requestId, duration, status
    AD-->>API: business DTO with safe fields
~~~

Distributed tracing does not automatically correlate Alibaba Cloud's request ID with Spring Boot's trace ID without adapter instrumentation. At the error boundary, log **product + operation + requestId + correlationId + sanitized error code**, which is sufficient for operations teams to look up.

### 21.3. Alerts by Symptom and Consequence

- **Throttling spikes:** reduce concurrency or request quota, avoid retry storms.
- **CredentialException:** role/profile expired or STS/IMDS endpoint unreachable.
- **403 spikes after deploy:** RAM policy/role assume/auth change.
- **Timeouts only on VPC endpoint:** DNS/VPC route/SG differs from public.
- **Read API succeeds but item count is short:** pagination bug.
- **Create API succeeds but resource is not READY:** eventual consistency/lifecycle; needs state polling.
- **NoSuchMethodError after SDK dependency update:** transitive runtime conflict, roll back artifact.
- **Latency increases:** wrong region endpoint, proxy, pool, SDK runtime/JDK.
- **Object Put succeeds but customer cannot read it:** OSS bucket policy/CNAME/CORS/access path.
- **RocketMQ producer connected but no ACK:** gRPC/Remoting mismatch, instance ACL, network.

**An HTTP 200 does not prove the business workflow is finished.** For example, ECS `CreateInstance` returns an `InstanceId` while still `CREATING`; OSS `PutObject` ACK confirms the write per service semantics, not that downstream has scanned the file.

### 21.4. Reproducible Debugging Sequence

1. Capture **product, API version, Maven artifact version, and JDK version**.
2. Identify region/endpoint/network, operation, and sanitized request parameters.
3. Verify RAM/STS identity, permissions, and resource ARN.
4. Read error code/HTTP status/request ID; classify network/permission/invalid parameters/throttling.
5. Compare an **OpenAPI Explorer read-only call** against the SDK call using equivalent operation/region/identity.
6. Check SDK Center sample, endpoint resolver, and Maven dependency tree.
7. If the error occurs only on ACK/ECS, inspect DNS/VPC/NAT/metadata/OIDC.
8. Test in a sandbox with minimal payload and bounded retries.
9. Record the fix decision in an incident/change record.
10. Never deploy a fix based solely on **elevating a RAM role to Admin**.

## 22. Cost: Choosing the Wrong SDK Can Increase Your Bill

### 22.1. The SDK Library Itself Is Rarely the Biggest Bill Driver

| Cost Category | Examples | Control Measures |
|---|---|---|
| OpenAPI request usage/quota | Rate-limited APIs, some billable operations | Choose right operations, cache/limits |
| ECS/VPC resources | RunInstances/CreateDisk/EIP/NAT | Read-only tests, approval, lifecycle |
| OSS object API | PutObject/GetObject/List + storage/egress | Batching, lifecycle, private VPC |
| RDS/PolarDB | Instances, backups, SQL workload | Connection pooling, avoid query spam |
| RocketMQ/Kafka | Broker instances, message traffic, retention | Right-size, bounded retry |
| Function Compute | Invocations/memory/duration | No unbounded retries |
| NAT/public egress | Cross-region/service data transfer | Use private endpoints when feasible |
| CloudMonitor/SLS/ARMS | Logs/metrics/trace ingestion/retention | Sampling/redaction |
| CI/rebuild costs | Dependency updates, integration tests | Pin artifacts, deterministic builds |
| Incident remediation | Duplicate resources, security exposure | ClientToken/idempotency, governance |

**OpenAPI Explorer "Initiate Call" can perform real actions**, so do not invoke **RunInstances/CreateDisk/CreateBucket** on a production account just to prove the SDK works.

### 22.2. Cost Spike Example from Non-Idempotent Retries

Suppose a batch needs to create **20 ECS instances**, but the app sends **RunInstances twice** per operation due to response timeouts without `ClientToken`. If duplicate calls actually provision VMs, you may end up with **40 billed instances** when the business only needed 20. Actual counts depend on quotas, API semantics, and parameters; this is a **hypothetical scenario** for illustration.

With a stable `ClientToken`, ECS provides idempotency for supported operations, reducing duplicate provisioning risk. However, if the API action lacks token support or the token exceeds retention, **resource reconciliation** is still required.

### 22.3. Cost of Pagination and Polling

Suppose an application calls **DescribeInstances** every 5 seconds across **30 accounts × 10 regions**, equivalent to:

\[
30 \times 10 \times 12 = 3600\ \mathrm{calls/minute}
\]

That does not yet include multiple pages, retries, and users. Every user opening a dashboard should not trigger a full inventory scan; use **inventory caches, event-driven refreshes, change detection**, and API quotas. When state polling is needed after Create, use a **bounded exponential interval** instead of a tight `while(true)` loop.

### 22.4. Cost Also Lies in Response Time

A synchronous SDK with a long read timeout can tie up servlet threads, causing API Gateway/ALB timeouts and triggering client retries. The async SDK can reduce blocking but must enforce a concurrency cap; otherwise, it generates more requests than your quota allows. Choose based on **actual SLOs and throughput**, without assuming async is always cheaper.

## 23. Troubleshooting Matrix: Right Artifact Can Still Be Misused

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Package **com.aliyun.ecs20140526** does not exist | Installed V1 `aliyun-java-sdk-ecs` or wrong artifact | SDK Center + Maven dependency tree |
| **NoSuchMethodError** Tea | Transitive JAR conflict | Maven tree, pin tested version |
| **ClassNotFoundException** credentials | Missing `credentials-java` or incompatible version | Product SDK transitive libs |
| **Cannot invoke getCredential() because null** | SDK client `Config` missing credential/AK | Provider chain setup |
| **CredentialException unable to get credentials** | No auth source, STS/IMDS blocked | Workload role/profile/network |
| **Forbidden** after migration | Identity or permission scope changed | RAM role, ActionTrail |
| **Endpoint can't operate this region** | Region/host mismatch | API portal endpoints |
| **SSLHandshakeException** | Proxy/TLS truststore | CA/hostname, do not disable SSL |
| **DescribeInstances returns 10 rows** | Reading page 1 only | Pagination contract |
| **RunInstances creates duplicates** | Retry missing `ClientToken` | Operation ledger/ClientToken |
| **OSS V2 class does not exist** | Installed OSS V1 or unsupported SDK | Artifact/product SDK docs |
| **OSS 403 AccessDenied** | Bucket policy/RAM/region mismatch | OSS role/bucket prefix |
| **OSS public endpoint blocked** | Region/account/CNAME policy | OSS 2025+ documentation |
| **RocketMQ gRPC handshake fails** | Installed Remoting client against gRPC endpoint | SDK protocol matrix |
| **Kafka producer auth fails** | Wrong SASL_SSL/mechanism/bootstrap | Kafka instance connection info |
| **JDBC SELECT fails, RDS OpenAPI works** | DB credentials differ from RAM | SQL GRANT/VPC |
| **SDK calls throttled** | Per-API quota or retry storm | CloudMonitor/API metrics |
| **Request model method missing** | Wrong API version/Maven release | SDK Sample Code |
| **JDK UnsupportedClassVersionError** | SDK/transitive build requires newer Java | Java version and release notes |
| **UnknownHostException only on ACK** | Pod DNS/VPC/NetworkPolicy/egress | Resolve endpoint inside pod |
| **Response 200 but resource missing** | Eventual consistency/state not READY | Poll lifecycle + region |
| **IDE compiles okay, runtime fails** | Shaded JAR/dependency conflicts | Runtime dependency tree |
| **Credentials refresh fails after 1 hour** | STS refresh/reachability/clock skew | Token expiry/IMDS/OIDC |
| **Multiple SDK clients share class `Client`** | Java import naming conflict | Fully qualified package names |
| **SDK generated model has breaking change** | Untested SDK artifact update | Pin/release notes/contract tests |

### 23.1. Risk-Reducing Investigation Order

1. **Do not modify production RAM policies** just to test.
2. Verify Maven coordinates/API version/client class.
3. Verify credential identity (without printing AKs).
4. Verify product endpoints/region/VPC/DNS.
5. Check operation docs + permissions.
6. Test a read-only call with sensible timeout/retry settings.
7. Add redacted requestId/traceId logging.
8. If an API with side effects must be tested, use a separate sandbox/ClientToken/approval.
9. Fix the root cause instead of just increasing timeouts/threads.
10. Run regression tests with the locked SDK/JDK/versions before deploying.

## 24. End-to-End Lab: Selecting and Using Java SDKs for ECS/OSS

**Goal:** apply the workflow **Product → API Version → SDK Generation → Maven Artifact → Endpoint → RAM Identity → Request/Response**; demonstrate that a Java application can invoke a read-only ECS API and distinguish it from the OSS V2 data plane. The lab is designed **not to require creating ECS instances** and not to touch production. If no account/credentials are available yet, a paper design section is included.

### 24.1. Prerequisites and Scope

| Item | Requirement |
|---|---|
| Environment | Alibaba Cloud sandbox with owner and budget |
| Runtime | **JDK 17** for demo; Java SDK V2 generally supports Java 8+ |
| Build | Maven/IDE with access to official dependencies |
| ECS | A product-supported region; **zero instances** is fine |
| Credential | Read-only RAM role/STS, strictly no root AK |
| Permissions | **ecs:DescribeInstances** within appropriate scope |
| Endpoint | Look up **ECS API Portal** for the corresponding region |
| Network | HTTPS, VPC/private if workload is in VPC and product supports it |
| OSS extension | Dedicated private lab bucket + object prefix, **oss:PutObject** |
| Cost | OpenAPI calls/OSS requests may incur small bills; no VMs created |
| Hygiene | Do not write secrets to Git, console output, or screenshots |
| Cleanup | Delete only lab-created objects and revoke temporary issued credentials |

### 24.2. Part A — Write the SDK Decision Table Before Coding

Fill in the cells for each requirement:

| Requirement | Operation Type | Chosen SDK | Why? |
|---|---|---|---|
| List ECS in a region | Control plane read | **ecs20140526 V2.0** | DescribeInstances OpenAPI |
| View vSwitches list | Control plane read | **vpc20160428 V2.0** | VPC Describe |
| Read orders in RDS | SQL data plane | **JDBC/MySQL driver** | Do not use RDS OpenAPI |
| Upload OSS documents | Object data plane | **alibabacloud-oss-v2** | OSS-specific client |
| Publish OrderCreated event | Messaging data plane | **rocketmq-client-java** for 5.x gRPC | Do not use management OpenAPI |
| Create RocketMQ topic via API | Control plane | SDK from RocketMQ OpenAPI version provided on portal | Do not use gRPC producer |
| Deploy Function Compute function | Control plane | **fc20230330 V2.0** | FC API version 2023-03-30 |
| Call internal Spring REST service | Application HTTP API | HTTP/WebClient/Feign | App contract, not Alibaba SDK |

**Only after choosing the right operation type** does checking the version make sense. Confusing data plane and control plane is an architectural error, not simply a Maven error.

### 24.3. Part B — Look Up the API on the Portal

1. Open **OpenAPI Explorer** and search for ECS.
2. Select **API Version 2014-05-26**.
3. Select **DescribeInstances**.
4. Read **RegionId, PageNumber/PageSize, InstanceIds/Tags**, required permissions, and limits.
5. Open **SDK Sample Code → V2.0 → Java**, and note the dependency artifact and version shown by the portal.
6. Reference dependency **com.aliyun:ecs20140526:5.3.0** as an **illustrative version from 04/2026 docs**, but if the portal has a newer release, write the decision record for your chosen version.
7. Verify your sandbox region's endpoint; do not copy **cn-hangzhou** if you chose another region.
8. Do not click **Initiate Call** when unsure whether an operation mutates resources or incurs charges.

**Expected result:** record a summary with **Product=ECS, API version=2014-05-26, Operation=DescribeInstances, SDK V2.0, Java package=com.aliyun.ecs20140526** and the verified Maven coordinates.

### 24.4. Part C — Prepare the Java Project

Use the POM from section 6; you may **keep only the ECS dependency** for the main exercise. Set **ALIBABA_CLOUD_REGION_ID** and **ALIBABA_CLOUD_ECS_ENDPOINT** to the right region/endpoint. The provider chain will resolve credentials from the environment.

Example **secret-free** configuration:

~~~text
ALIBABA_CLOUD_REGION_ID=cn-hangzhou
ALIBABA_CLOUD_ECS_ENDPOINT=ecs.cn-hangzhou.aliyuncs.com

Credential source:
- ECS instance RAM role; or
- ACK RRSA/OIDC role; or
- approved temporary RAM/STS credentials in local sandbox
~~~

**Do not print AccessKeys to the terminal for screenshots**, and do not place secrets in committed `application.properties` files. Run **EcsReadOnlyDemo** from section 7 once properly configured; learners should be able to build/run from Maven/IDE without needing create permissions.

### 24.5. Part D — Read ECS and Test Permission Errors

Tests:

1. **Valid sandbox role:** DescribeInstances returns success even when the list is empty.
2. **Region/endpoint mismatch:** in a separate test client, use a wrong endpoint to observe a controlled error without altering global prod env.
3. **Missing credential:** run a local test process with no credential source; the SDK must report missing configuration, not fall back to root.
4. **Permission denied:** use a **dedicated test role** lacking `ecs:DescribeInstances`, verify 403/UnauthorizedOperation; do not revoke a production role.
5. **Pagination:** if the sandbox has more than `pageSize` instances, loop through pages per contract and compare totals; otherwise, run unit tests with mocked pages.
6. **Retry read-only:** simulate network timeout via a test transport/mock to verify `RuntimeOptions`; do not flood the ECS API.
7. **Structured logs:** log product/operation/region/latency/errorCode/requestId; do not print instance IPs/private tags.
8. **Clock/security:** verify HTTPS certificate validation remains enabled.

When no live cloud account is available, run **request/response unit tests** with valid fixtures and write a rationale table. Do not treat successful compilation as proof that cloud API permissions work.

### 24.6. Part E — Identify Wrong SDK Types from Imports

Given the snippet:

~~~java
import com.aliyun.oss.OSSClient;
import com.aliyun.ecs20140526.Client;
import com.aliyun.sdk.service.oss2.OSSClientBuilder;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
~~~

Answers:

- **com.aliyun.oss.OSSClient** belongs to the **OSS Java V1** family; do not use it directly as a V2 class.
- **com.aliyun.ecs20140526.Client** belongs to **ECS OpenAPI V2**.
- **com.aliyun.sdk.service.oss2.OSSClientBuilder** belongs to **OSS Java V2**.
- **org.apache.rocketmq.client.apis.ClientServiceProvider** belongs to the **RocketMQ 5.x gRPC client**.

Place clients behind **proper adapter interfaces**; avoid importing two classes named **Client** in the same file when working with ECS and credentials simultaneously. Use **fully qualified names** when necessary.

### 24.7. Part F — Optional OSS V2 Lab

Proceed only if you have a **dedicated private test bucket**:

1. Look up **OSS Java SDK V2** documentation, verifying current artifact/status and bucket region.
2. Install an approved version of **com.aliyun:alibabacloud-oss-v2**.
3. Configure **OSS_ACCESS_KEY_ID/SECRET** via a lab provider or switch to a workload role/provider supported by OSS V2; do not hardcode secrets.
4. Use the **OssV2Lab** example from section 9 with object key **sdk-lab-001/hello.txt** or a key with a unique `runId`.
5. Verify the object exists via OSS Console/SDK with **GetObject/HeadObject** permissions; no public URL needed.
6. Clean up **only the lab-owned object key** after confirming it is not shared/needed for audit; if the bucket has Versioning, perform version-aware deletion.
7. Close `OSSClient` and verify no abnormal storage/requests remain.

**Negative test:** an OSS V2 client cannot be replaced by an **ECS Client** to perform `PutObject`, and having read-only ECS RAM permissions does not grant OSS read access.

### 24.8. Part G — RocketMQ SDK Selection Paper Lab

A team has a **RocketMQ 5.x instance** and a Spring Boot app that needs to publish events. Fill in:

~~~yaml
# Illustrative decision record, not SDK configuration.
product: ApsaraMQ for RocketMQ
instance_major: "5.x"
operation: PublishMessage
plane: message-data
preferred_protocol: gRPC-v2
artifact: "org.apache.rocketmq:rocketmq-client-java"
sdk_version_reference_2026: "5.2.2"
management_sdk_required: false
auth: instance ACL + TLS/network
fallback: Remoting only after compatibility assessment
~~~

A second team needs to **create topics** via automation: that operation belongs to the **control plane**. They must go to **RocketMQ OpenAPI Explorer** and pick the appropriate version/Java SDK, **not use the gRPC producer**.

**Outcome:** learners explain why both teams use RocketMQ yet have different Maven dependencies, auth mechanisms, and endpoints.

### 24.9. Verification Sheet

| Item | Expectation | Evidence |
|---|---|---|
| SDK classification | 8 requirements mapped accurately | Decision table |
| ECS API version | 2014-05-26 | OpenAPI Explorer |
| Maven artifact | ecs20140526 | pom.xml |
| SDK generation | V2.0 | SDK Center sample |
| ECS read-only | Success or valid empty list | Sanitized result/requestId |
| Missing credential | Clear failure, no secrets printed | Negative test |
| Permission deny | Under-privileged role rejected | Sandbox evidence |
| Pagination | No skipped pages | Test/mocked pages |
| OSS V2 | Right artifact/namespace; object in private bucket | Result/cleanup |
| RocketMQ | gRPC messaging distinct from management OpenAPI | Decision record |
| Security | Least privilege and no hardcoded AK | Code inspection |
| Cost | No ECS/RDS resources created | Billing/resource inventory |
| Cleanup | Lab objects/roles cleaned per approval | Checklist |

## 25. Real-World Scenarios: What Bugs Does Choosing the Wrong SDK Cause?

### 25.1. Internal Admin Portal Managing ECS + VPC

**Requirement:** app needs to list instances across multiple regions and vSwitches assigned to workspaces.

**Choose:** ECS **ecs20140526** and VPC **vpc20160428** per API docs, each product client with its own endpoint, sharing a read-only credentials provider. For multiple regions, cache clients and batch results; use pagination, rate limiting, and SLS request IDs.

**Do not choose:** OSS SDK, RDS JDBC, or a new V1 SDK (which creates migration debt).

### 25.2. File Service Using OSS Upload and Signed URLs

**Requirement:** app uploads learner files and issues short-lived signed URLs.

**Choose:** OSS product SDK V2 where version/features are supported, or a team-tested OSS SDK. Private bucket, least-privilege Put/Get, STS/role rotation, signed URL expiration, and CORS/CNAME policy.

**Do not choose:** ECS OpenAPI SDK or a custom V1 request-signing HTTP client when OSS V2 supports it. Any signed URL can leak, so restrict TTL and HTTP method.

### 25.3. Spring Boot Order Service Sending RocketMQ 5.x Messages

**Requirement:** publish `OrderCreated` and consume `OrderPaid`.

**Choose:** **org.apache.rocketmq:rocketmq-client-java** gRPC v2 (if instance supports it) or the protocol-matching Spring starter; implement `eventId`/idempotency, retries, consumer groups, and DLQ.

**Do not choose:** OpenAPI management SDK to send messages, or a RabbitMQ AMQP client against a RocketMQ endpoint.

### 25.4. DevOps CI/CD Automating Function Compute Deployment

**Requirement:** create or update functions and triggers.

**Choose:** FC/2023-03-30 product API, Java V2 **fc20230330** per docs and SDK Center, using an exact RAM role, never root. Check side-effect operations, egress, quotas, rollback, and deploy versions/aliases.

**Do not choose:** the Java Function Compute runtime handler library assuming it contains management API client methods.

### 25.5. RDS Reports Unauthorized in SQL While OpenAPI Works

**Requirement:** read business orders.

**Choose:** JDBC/ORM with DB user permissions; requires RDS VPC connectivity. OpenAPI credentials do not grant SQL privileges.

**Mistake:** adding `AliyunRDSFullAccess` to fix SQL `SELECT denied`; this expands cloud management access without fixing DB `GRANT`s.

### 25.6. Upgrading RocketMQ 4.x to 5.x

**Requirement:** migrate from Remoting/ONS TCP to gRPC.

**Choose:** evaluate the instance/protocol compatibility matrix and supported gRPC SDK version, migrating by group/consumer ID/ordering/retry/transaction type; data-plane changes require regression testing before cutover.

**Do not choose:** merely bumping the Maven version on the Remoting artifact and expecting gRPC behavior.

### 25.7. ACK Workload Hits Permission Errors After Adopting RRSA

**Requirement:** ECS `DescribeInstances` from a pod.

**Choose:** OIDC role credential provider, RAM role with Describe permission, and the right endpoint. Verify the default chain is not overridden by a static AK env var; check token file and STS reachability.

**Do not choose:** mounting a long-term root AK into a Secret for all pods or opening all IAM permissions.

### 25.8. Multiple Java Service SDKs in One Spring Boot Fat JAR

**Requirement:** app uses ECS, VPC, FC, and OSS V2.

**Choose:** pin dependencies, inspect the Maven tree, scan Tea/HTTP transitive versions, and isolate product-specific adapters; test the packaged runtime JAR (not just the IDE). OSS V2 has its own runtime.

**Do not choose:** importing all generated models into public controllers, using dynamic Maven versions, or ignoring `NoSuchMethodError`.
## 26. SDK Selection Checklist and Production Acceptance Criteria

### 26.1. Minimum Documentation Before Writing Code

A change proposal using an Alibaba Cloud Java SDK should answer:

1. **Purpose:** what does the request do, and are there side effects or charges?
2. **Product:** ECS, VPC, FC, OSS, RDS, RocketMQ, or which product?
3. **Plane:** management OpenAPI, storage data plane, messaging protocol, JDBC SQL, or REST application API?
4. **API version:** which `YYYY-MM-DD` does the portal support for the operation?
5. **SDK generation/protocol:** V2.0 Darabonba, OSS V2, RocketMQ 5.x gRPC, Kafka/AMQP?
6. **Artifact:** which Maven `groupId/artifactId/version`, verified by SDK Center?
7. **Java runtime:** are SDK/JDK/Boot/runtime libraries compatible?
8. **IAM:** least-privilege runtime identity and RAM/ACL/SQL permissions?
9. **Network:** are region/endpoint/VPC/TLS/proxy and data residency verified?
10. **Call semantics:** timeout, pagination, retries, and idempotency?
11. **Failure model:** 403, 429, timeout, eventual consistency, quota, and schema/model mismatch?
12. **Observability:** request IDs, redacted logs, latency, and alerts?
13. **Cost:** side-effect resources, calls/egress/retries, and budget owner?
14. **Test:** sandbox, negative permissions, faults, canary/rollback?
15. **Lifecycle:** who monitors deprecations, CVEs, release notes, and SDK upgrades?

### 26.2. Quick Decision Matrix for Java Teams

| If the requirement is... | Choose... | Avoid... |
|---|---|---|
| Describe/Run ECS | ECS OpenAPI Java V2 per API version | OSS SDK or V1 code mixed in imports |
| Describe/Create VPC | VPC OpenAPI Java V2 per API version | ECS Client instead of VPC |
| Deploy FC | FC/2023-03-30 Java V2 per docs | Function runtime handler SDK |
| Put/Get OSS object | OSS Java SDK V2 or supported dedicated version | Guessed ECS-style naming |
| Query RDS MySQL | JDBC/MySQL driver | RDS OpenAPI manager |
| Manage RDS instance | RDS OpenAPI SDK matching product API version | JDBC to resize cloud instances |
| Produce/Consume RocketMQ 5.x | RocketMQ gRPC SDK if compatible | RocketMQ management OpenAPI client |
| Produce/Consume Kafka | Kafka Java client | RocketMQ/RabbitMQ client |
| Produce/Consume RabbitMQ | AMQP client | Kafka bootstrap API |
| Get resource metrics/logs | SLS/CloudMonitor SDK for the operation | Scraping endpoints with wrong permissions |
| Call internal REST API | HTTP client fitting the contract | Alibaba SDK if not cloud management |
| Build async high throughput | Supported Java async SDK | Unbounded threads + retry storms |

### 26.3. Conditions of Done for an Integration

- All dependencies **pin exact versions**, with no Maven runtime classpath conflicts.
- SDK family/API version/endpoint/region are documented in an ADR.
- Workload uses a **least-privilege temporary identity**; no root/long-term AK in the repository.
- Read-only queries have **pagination** and bounded calls; mutations use `ClientToken`/idempotency when supported.
- Timeouts and retry budgets are configured per API semantics.
- Error codes/request IDs are mapped to business-safe errors/structured logs.
- TLS, VPC/private DNS, and proxy/egress have been tested.
- SDK client lifecycle is properly managed, never instantiated per HTTP request.
- Version upgrades include release notes, dependency/SCA scans, and regression tests.
- Evidence of testing **permission denied, invalid endpoint, throttling, and unexpected empty page**.
- Create/delete calls run only in approved environments with rollback and approved cost.
- Sensitive data/metadata is never logged or exposed via public REST APIs.
- On-call has a runbook and a designated owner monitoring support lifecycles.

## 27. Self-Assessment Questions

1. How does OpenAPI differ from a Java SDK?
2. Are product code, API version, and Maven release version the same thing?
3. In **com.aliyun:ecs20140526:5.3.0**, what are `20140526` and `5.3.0` respectively?
4. Why can ECS API version `2014-05-26` still be used with a 2026 SDK release?
5. How does SDK generation V2.0 differ from OSS Java SDK V2?
6. Is the RocketMQ 5.x SDK version an OpenAPI API version?
7. When should you use the Alibaba Cloud OpenAPI SDK instead of JDBC?
8. Why doesn't RDS management permission automatically grant SQL SELECT?
9. Which SDK should be chosen to read/write OSS objects?
10. For RocketMQ 5.x gRPC, what is the Java artifact?
11. For RocketMQ Remoting, is the artifact the same as gRPC?
12. When should you use `kafka-clients` or the AMQP Java client?
13. On OpenAPI Explorer, why must you select the API version **before** copying the SDK sample?
14. Should you use Initiate Call for `RunInstances` in a production account to test code?
15. What information does SDK Sample Code provide besides the code snippet?
16. How do V2.0 SDK and V1.0 differ in Java package namespaces?
17. Why shouldn't you search-and-replace V1 imports with V2 and deploy immediately?
18. Can V1 and V2 coexist in the same Java project?
19. When should V1 be kept temporarily instead of doing a big-bang migration?
20. What are the common Darabonba/Tea runtime dependencies?
21. Why pin Maven dependencies instead of using `latest`/dynamic ranges?
22. Why does the dependency tree matter when adding ECS, VPC, and FC together?
23. Should generated Request/Response models be used directly as public REST DTOs?
24. What is the package name of the ECS Java SDK V2 client?
25. What types of information does SDK V2 `Config` hold?
26. What is `RuntimeOptions` used to adjust?
27. Between `RuntimeOptions` and `Config`, which takes precedence when both set a timeout?
28. Is auto-retry enabled by default in Java SDK V2 per 2025/2026 docs?
29. Why shouldn't automatic retries be enabled blindly for `RunInstances`?
30. What role does `ClientToken` play when an ECS API call times out?
31. If the same `ClientToken` is sent with a different payload, what can the API return?
32. How does the Default Credentials provider chain work?
33. When running on ECS, which credential type should you choose?
34. When running on ACK, what advantages does RRSA/OIDC have over static AKs?
35. Which environment variables help the Credentials tool recognize an OIDC role?
36. Why shouldn't you dump credentials/`lastRequest` for debugging?
37. Are RAM and RocketMQ instance ACLs the same permission system?
38. How does `RegionId` differ from `endpoint`?
39. When should a VPC network endpoint be used?
40. Why doesn't `config.setNetwork("vpc")` automatically apply to every product?
41. If an endpoint returns 404 API not found, what should you check?
42. If an app sees only 10 ECS instances, what might be wrong?
43. How does `PageNumber` pagination differ from `NextToken` pagination?
44. How do `TeaException` and `TeaUnretryableException` differ in error handling?
45. How does `RequestId` differ from `ClientToken` and `traceId`?
46. When should you choose the Java async SDK over sync?
47. Does the Java async SDK guarantee a newly created ECS is immediately `Running`?
48. Why shouldn't you create a new Product Client per HTTP request?
49. Which metrics should be observed when calling OpenAPI?
50. In the lab, what evidence suffices to confirm the right SDK was chosen without creating unintended resources?

### 27.1. Answer Key and Discussion Guide

| Question | Key Points |
|---|---|
| 1–6 | SDK is the client library; API version is the operation contract; Maven release is the library version; OSS V2 and RocketMQ 5.x are separate families |
| 7–12 | Management vs. data plane: JDBC for SQL, OSS SDK for objects, gRPC/Kafka/AMQP for messages |
| 13–15 | SDK Center/Explorer confirms product/version/operation, IAM/endpoints, and sample; Initiate Call executes a real API call |
| 16–19 | V1 `com.aliyuncs` differs from V2 `com.aliyun`; can coexist during module-by-module migration |
| 20–24 | Tea runtime/dependency graph, version pinning, adapter boundary; ECS `com.aliyun.ecs20140526` |
| 25–31 | `Config`/`RuntimeOptions`, retries disabled by default, `ClientToken` protects a logical operation |
| 32–36 | Default chain, ECS RAM role, ACK OIDC, STS auto-refresh, and never logging credentials |
| 37–41 | RAM vs. product ACL, right `RegionId`/Endpoint, VPC/TLS, and API operation |
| 42–45 | Pagination, error taxonomy, `requestId` distinct from `ClientToken`/`traceId` |
| 46–50 | Async needs concurrency controls, cloud resources remain eventual; reuse clients, observe metrics and sandbox evidence |

## 28. Official Alibaba Cloud Documentation

The following documents are cross-referenced as of **29/11/2026**. Links point to official guides/portals so learners can check **actual SDK versions, API versions, and region requirements**. Maven numbers cited in this lesson are **illustrative as of the documentation date**, not guarantees of the newest stable release for every account.

### 28.1. OpenAPI Explorer, SDK V1/V2, and Java

- [OpenAPI Explorer](https://api.alibabacloud.com/) — find products, API versions, operations, endpoints, IAM actions, and SDK code.
- [SDK code generation (21/06/2026)](https://www.alibabacloud.com/help/en/openapi/user-guide/sdk-code-is-automatically-generated) — selecting ECS/2014-05-26/DescribeRegions and Java SDK V2.
- [SDK Version Support Matrix (24/09/2026)](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix) — SDK V2 GA, Java 8+, V1 support.
- [Differences between V1 and V2 SDKs](https://www.alibabacloud.com/help/en/sdk/product-overview/differences-between-v1-and-v2-sdks) — naming, migration, Java examples.
- [Upgrade V1 SDK to V2 SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/upgrade-v1-sdk-guide) — phased migration, compatibility.
- [Integrate Java SDK V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — SDK Center, authentication, and API calls.
- [Java SDK V2 common dependencies and Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Tea runtime, credentials, endpoint/network/timeout.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — credential errors, endpoints, request failures, and code.
- [Manage Java V2 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — access_key/STS/RAMRoleARN/ECS role/OIDC/default provider chain.
- [Configure SDK endpoints](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — region, network VPC, explicit endpoints.
- [Configure timeouts](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — RuntimeOptions vs. Config, default connect/read timeouts.
- [Java V2 automatic retries](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — automatic retry disabled by default, network errors.
- [Java SDK architecture and sync/async](https://help.aliyun.com/en/sdk/developer-reference/read-write-mode) — Java async artifact/naming and architecture.

### 28.2. ECS, VPC, and Function Compute

- [ECS Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — ecs20140526, DescribeInstances, exceptions, and Request/Response.
- [Create ECS using Java SDK V2](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-an-sdk-to-create-ecs-instances) — ECS/VPC Maven versions and automation (billable if actually executed).
- [Ensure ECS API idempotence with ClientToken](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — RunInstances, CreateDisk, and ClientToken rules.
- [Function Compute SDK reference 2023-03-30](https://www.alibabacloud.com/help/en/functioncompute/sdk-reference-20230330) — fc20230330 Java artifact and product SDK.

### 28.3. OSS Java V1/V2 and Data-Plane SDK

- [OSS Java SDK V2 (documentation, preview 05/2026)](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — OSSClient, OSSAsyncClient, region, credentials.
- [OSS SDK quick start (12/10/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start) — OSS V2 Maven, Put/Get/Delete, and CNAME policy note.
- [OSS Java SDK V1](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — com.aliyun.oss:aliyun-sdk-oss, V1 examples.
- [OSS V2 SDK source and release information](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — official project, changelog/feature status.

### 28.4. RocketMQ Java Protocol and OpenAPI Distinctions

- [ApsaraMQ RocketMQ SDK version guide (27/08/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — gRPC vs. Remoting, Maven coordinates, and Spring starter.
- [ApsaraMQ RocketMQ SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — protocol/instance compatibility.
- [ApsaraMQ RocketMQ Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — gRPC/Remoting producers and consumers.
- [RocketMQ 5.x vs. 4.x compatibility](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/differences-between-apsaramq-for-rocketmq-4-x-instances-and-apsaramq-for-rocketmq-5-x-instances) — migration considerations.

**Conclusion:** to select the right Java SDK on Alibaba Cloud, do not start by searching for a dependency whose name resembles the product. Start from the **actual operation and functional layer (control plane or data plane)**, then determine **Product → API Version → Operation → SDK generation/protocol → Maven artifact release → Region/Endpoint → Credentials/IAM**. With SDK V2.0, OSS V2, and RocketMQ 5.x, remember that the word **"version" refers to different things**. When selection is paired with **runtime compatibility, idempotency, pagination, observability, security, and cost control**, a Java service can integrate and operate multiple Alibaba Cloud products without introducing risk from the client libraries themselves.
