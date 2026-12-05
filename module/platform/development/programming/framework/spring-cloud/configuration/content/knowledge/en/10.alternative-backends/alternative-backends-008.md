# Object Storage and Cloud Parameter Services: Version Support

Spring Cloud Config Server does not have to read configuration from Git. It works against an abstraction called `EnvironmentRepository`, so it can retrieve property sources from other backends such as object storage or a cloud provider's parameter management service. These options are useful when an organization wants to store configuration files in a bucket, manage individual properties via cloud APIs, or use workload identities and IAM instead of Git credentials.

Support depends on the Spring Cloud Config version, cloud client libraries, and activated Spring profile. Therefore, verify the documentation for your exact release train before adding dependencies or copying configuration. This article focuses on four examples described in the Spring Cloud Config documentation: AWS S3, AWS Systems Manager Parameter Store, Google Cloud Storage, and Google Cloud Parameter Manager.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish object storage from a service storing individual configuration parameters.
- Choose a backend suited to how configuration is organized and released.
- Identify the required profile, dependency, and property prefix for each backend.
- Understand how application, profile, label, or version are mapped in each service.
- Configure authentication using IAM roles, Application Default Credentials, or workload identities.
- Check support by Spring Cloud Config version and avoid confusing server backends with direct client-side configuration integration.

## What Role Does `EnvironmentRepository` Play?

Config Server receives requests with three main pieces of information: application, profile, and label. The configured backend looks up matching data and returns `PropertySource` objects. Config Clients still call the Config Server API as before; replacing Git with S3, Parameter Store, or GCS does not force clients to change how they read configuration as long as the property contract remains stable.

```mermaid
flowchart TD
    C[Config Client: application / profile / label] --> S[Spring Cloud Config Server]
    S --> R{EnvironmentRepository}
    R --> G[Git repository]
    R --> O[Object storage: S3 / GCS]
    R --> P[Parameter service: AWS SSM / GCP Parameter Manager]
    G --> E[PropertySource collection]
    O --> E
    P --> E
    E --> C
```

Object storage typically holds complete configuration files such as YAML, properties, or JSON. Parameter services typically store values key-by-key, with hierarchy, labels, or versions. These two models differ in naming, lookup, size limits, versioning, and permissions.

## Comparing the Options

| Backend | Primary Data Type | Grouping Mechanism | Common Authentication Mechanism |
|---|---|---|---|
| AWS S3 | `.yml`, `.yaml`, `.properties`, `.json` files in a bucket | Filenames, directories, labels, and search paths | AWS Default Credential Provider Chain, typically an IAM role |
| AWS Systems Manager Parameter Store | Key/value parameters in a hierarchy | Prefix, application, profile separator, and parameter version | AWS Default Credential Provider Chain, IAM policies |
| Google Cloud Storage | Configuration files in a bucket | Labels, application, profile, directory layout, and search paths | Application Default Credentials (ADC) |
| Google Cloud Parameter Manager | Named parameters with payload and labels | Application label, profile label, location, and parameter version | ADC and IAM |

S3 and GCS fit when a team wants to continue managing configuration as files. Parameter Store and Parameter Manager fit when managing individual values, granting per-parameter permissions, and integrating with cloud parameter governance services.

## Support by Spring Cloud Config Version

Do not infer that a backend is available merely because a provider's SDK exists. The backend must have an implementation provided by Spring Cloud Config, recognize the dependency, and activate the right Spring profile.

According to the Spring Cloud Config documentation consulted at the time of writing:

| Backend | Documentation Lines Describing Support | Additional Dependency | Spring Profile |
|---|---|---|---|
| AWS S3 | Present in 4.1.x, 4.2.x, 4.3.x, and 5.0.x docs | `software.amazon.awssdk:s3` | `awss3` |
| AWS Parameter Store | Present in 4.1.x, 4.2.x, 4.3.x, and 5.0.x docs | `software.amazon.awssdk:ssm` | `awsparamstore` |
| Google Cloud Storage | Described in 5.1.x docs | `com.google.cloud:google-cloud-storage` | `gcs` |
| Google Cloud Parameter Manager | Described in 5.1.x docs | `com.google.cloud:google-cloud-parameter-manager` | `parameter-manager` |

The table above reflects the documentation lines checked and does not replace your project's compatibility matrix. When using a specific patch release, open the documentation for that exact version and verify that the backend, dependency, property prefix, and Spring profile are actually present. If you are on 4.x or 5.0.x, do not add `gcs` or `parameter-manager` configuration just because 5.1.x examples include them.

Spring Cloud Config Server still requires the base `spring-cloud-config-server` dependency. Cloud SDKs are additional dependencies for the server module. Manage the Spring Cloud version with a BOM compatible with Spring Boot; AWS SDK and Google Cloud library versions should also be managed with their respective BOMs or the project's dependency management mechanism. Do not pick the latest SDK version arbitrarily and assume compatibility with every release train.

## AWS S3: Storing Configuration Files in a Bucket

The AWS S3 backend fits when a team wants to store YAML, properties, or JSON files in a bucket. According to Spring Cloud Config documentation, the backend is activated when the `awss3` profile is active and the AWS S3 SDK is on the classpath.

### Maven Dependency

```xml
<dependency>
    <groupId>software.amazon.awssdk</groupId>
    <artifactId>s3</artifactId>
</dependency>
```

The SDK version should be managed by the AWS SDK BOM or chosen dependency management. Do not hard-code multiple differing AWS SDK versions within the same application.

### Config Server Configuration

```yaml
spring:
  profiles:
    active: awss3
  cloud:
    config:
      server:
        awss3:
          region: ap-southeast-1
          bucket: platform-config
          useDirectoryLayout: true
```

Key properties:

- `region`: the AWS Region hosting the bucket.
- `bucket`: the name of the bucket storing configuration files.
- `endpoint`: can override the default S3 endpoint, such as when using an S3-compatible endpoint.
- `useDirectoryLayout`: enables a per-application directory structure.
- `search-paths`: specifies file search paths, which can contain `{application}`, `{profile}`, and `{label}`.

The backend locates files following naming conventions such as `{application}-{profile}.yml`, `{application}-{profile}.properties`, or `{application}-{profile}.json`. When directory layout is enabled, objects can be organized under folders named after the application. Labels can be used as path segments to distinguish configuration sets.

Bucket example:

```text
platform-config/
├── order-service/
│   ├── application.yml
│   ├── application-prod.yml
│   └── application-test.yml
└── inventory-service/
    ├── application.yml
    └── application-prod.yml
```

The S3 backend uses the AWS Default Credential Provider Chain. In production, use an IAM role attached to the workload or an appropriate EC2/ECS/EKS role instead of storing long-lived access keys in YAML. The backend documentation also describes support for bucket versioning and encryption; however, Config Server's label mapping must still be verified separately—do not assume S3 labels are automatically equivalent to Git branches or tags.

## AWS Systems Manager Parameter Store: Storing Individual Parameters

AWS Parameter Store fits when configuration is managed as individual parameters in a hierarchy. Config Server's backend uses the AWS SDK for SSM and the `awsparamstore` Spring profile.

### Maven Dependency

```xml
<dependency>
    <groupId>software.amazon.awssdk</groupId>
    <artifactId>ssm</artifactId>
</dependency>
```

### Config Server Configuration

```yaml
spring:
  profiles:
    active: awsparamstore
  cloud:
    config:
      server:
        awsparamstore:
          region: ap-southeast-1
          prefix: /config
          profile-separator: '-'
          recursive: true
          decrypt-values: true
          max-results: 10
```

Several important properties:

- `prefix`: top level of the hierarchy, defaulting to `/config`.
- `profile-separator`: character separating context name and profile, defaulting to a hyphen.
- `recursive`: reads parameters beneath the hierarchy.
- `decrypt-values`: requests decryption of encrypted values, such as `SecureString`, using the server identity's KMS/SSM permissions.
- `max-results`: maximum number of parameters per call; the documentation specifies values between 1 and 10.
- `region` and `endpoint`: selects the AWS Region or API endpoint to use.

Parameters can be organized as follows:

```text
/config/application/orders.default-currency
/config/application-prod/orders.tax-region
/config/order-service/orders.max-items
/config/order-service-prod/orders.payment-timeout
```

The `/application` hierarchy holds shared values. Application names and profiles are mapped into corresponding contexts; the profile separator determines how names are joined. Verify the exact naming rules in the documentation for your running version and call the Config Server API to confirm which parameters enter `PropertySource`.

AWS credentials are resolved through the Default Credential Provider Chain. IAM policies should scope read access to only the required paths and KMS decrypt permissions when using `SecureString`. `decrypt-values: true` does not automatically grant decryption permissions; Config Server's identity still needs the corresponding SSM and KMS permissions.

Parameter Store maintains versions for each parameter. By default, the backend retrieves the latest version; this differs from pinning an entire configuration set to a Git commit. If reproducible deployments are needed, design a release workflow and record the parameter versions used.

## Google Cloud Storage: Configuration Files in a Bucket

The Google Cloud Storage backend is described in the Spring Cloud Config 5.1.x documentation. The backend is registered when the `gcs` profile is active and the Google Cloud Storage library is on the classpath.

### Maven Dependency

```xml
<dependency>
    <groupId>com.google.cloud</groupId>
    <artifactId>google-cloud-storage</artifactId>
</dependency>
```

### Config Server Configuration

```yaml
spring:
  profiles:
    active: gcs
  cloud:
    config:
      server:
        gcs:
          bucket: platform-config
          project-id: platform-prod
          use-directory-layout: false
          search-paths:
            - '{application}'
            - '{application}/{profile}'
```

`bucket` is a required field. `project-id` can be provided explicitly or resolved by the Google Cloud client library via its default mechanism. `use-directory-layout` selects directory-based lookup; `search-paths` supports `{application}`, `{profile}`, and `{label}` placeholders.

The backend supports `.properties`, `.json`, `.yml`, and `.yaml` files. Lookups are built from label, application, and profile; when search paths are declared, these patterns determine which files are included in the result.

The Google Cloud client library uses Application Default Credentials (ADC). In cloud environments, attach a service account or workload identity to Config Server and grant minimal permissions to list/read objects in the bucket. Avoid placing service account JSON keys inside repositories or container images.

## Google Cloud Parameter Manager: Parameters with Labels

The Google Cloud Parameter Manager backend is also described in the Spring Cloud Config 5.1.x documentation. Unlike GCS which stores files, Parameter Manager stores parameters and uses labels to map Config Server's application/profile.

### Maven Dependency

```xml
<dependency>
    <groupId>com.google.cloud</groupId>
    <artifactId>google-cloud-parameter-manager</artifactId>
</dependency>
```

### Config Server Configuration

```yaml
spring:
  profiles:
    active: parameter-manager
  cloud:
    config:
      server:
        gcp-parameter-manager:
          project-id: platform-prod
          location: global
          application-label: application
          profile-label: profile
          default-label: main
```

Properties:

- `project-id`: Google Cloud project containing parameters; must be declared.
- `location`: Parameter Manager location, defaulting to `global`.
- `application-label`: label name used to match the application, defaulting to `application`.
- `profile-label`: label name used to match the profile, defaulting to `profile`.
- `default-label`: label Config Server returns when the client does not pass a label, defaulting to `main`.
- `order`: repository order when used inside a composite repository.

Parameters are filtered by application and profile labels. When a client requests a specific application, parameters carrying the `application` application label are also included to provide shared configuration. The default profile can be included ahead of requested profiles.

One versioning caveat: the backend reads the latest version of each parameter and turns the rendered payload into property values. `default-label` is Config Server's default label; do not assume it automatically pins all of Parameter Manager to an immutable snapshot like a Git commit. If exact reproducibility is needed, design a separate release/recording mechanism for parameter versions.

The Parameter Manager client uses ADC. Config Server's service account or workload identity needs permissions to list and read parameters in the target project/location.

## Do Not Confuse Config Server Backends with Client-Side Integration

Some cloud libraries integrate directly into Spring Boot clients to add a `PropertySource` at startup. For example, Spring Cloud AWS offers a Parameter Store Config module for clients. This model differs from Config Server's AWS Parameter Store backend:

| Model | Who Calls the Cloud Service? | Configuration Flow |
|---|---|---|
| Config Server backend | Config Server | Cloud service → Config Server → Config Client |
| Client-side integration | Each Spring Boot application | Cloud service → each Config Client |

The two approaches differ in dependencies, property prefixes, bootstrap/Config Data APIs, permissions, and centralized control points. Do not take dependencies or properties from a client-side integration to configure an `EnvironmentRepository` on Config Server. Read the documentation for the exact product and deployed version.

## Choosing a Backend by Need

| Need | Usually Suitable Choice | Reason |
|---|---|---|
| Keep configuration as YAML/properties and manage files | S3 or GCS | Familiar file organization; supports buckets, directory layouts, and search paths |
| Give each property a path, version, and IAM policy | AWS Parameter Store | Parameter hierarchy, versioning, and `SecureString` |
| Map parameters by application/profile labels on GCP | Google Cloud Parameter Manager | Label model and per-parameter payloads |
| Review changes via pull requests, commits, and tags | Git | Explicit change history and labels via branches/tags/commits |
| Dedicated secret management | Secret Manager/Vault or an appropriate secret backend | Per-secret access control, rotation, and auditing |

Object storage does not automatically become a secret manager. Buckets can use encryption and versioning, yet still require IAM, policies, auditing, backups, and key rotation workflows. Parameter Store can hold `SecureString` values, yet requires KMS permissions and understanding of service limits, quotas, payload sizes, and API costs.

## Configuring Authentication and Security

Config Server is a component with read access to configuration data for many applications, so its identity must be tightly governed:

- For AWS, prefer IAM roles/workload identities and the Default Credential Provider Chain. Do not store long-lived access keys in `application.yml`.
- For Google Cloud, prefer ADC backed by service accounts or Workload Identity. Do not package JSON keys inside container images.
- Scope read permissions to the required buckets, prefixes, parameter paths, projects, and locations.
- Enable `SecureString` decryption only when applications genuinely need it; grant KMS permissions to exact keys and operations.
- Do not put secrets into parameter names, labels, or logs. Do not log sensitive payloads in access logs or exceptions.
- Protect the Config Server API with TLS, authentication, and authorization per application/environment.
- Verify encryption at rest, versioning, retention, auditing, and backups according to cloud provider policies.

When operating multiple environments, separate buckets or paths/projects and corresponding IAM policies. A Config Server serving multiple applications should avoid using an identity permitted to read all production resources when only specific repositories or projects are required.

## Verifying the Backend After Configuration

After adding dependencies and activating the profile, verify from the Config Server runtime environment itself:

1. Confirm the dependency tree includes the required SDK without version conflicts.
2. Check that the backend Spring profile is actually active (`awss3`, `awsparamstore`, `gcs`, or `parameter-manager`).
3. Verify the region/project/location/bucket/prefix and workload identity.
4. Check that IAM/ADC has permissions to list and read the target resources; for `SecureString`, also verify KMS permissions.
5. Create non-sensitive test configuration for `application` and a specific application.
6. Call the Config Server API by application/profile/label and inspect `propertySources` and returned values.
7. Change a value in the test environment, wait for or trigger the appropriate update mechanism, and confirm the backend returns the expected version.
8. Test permission errors, missing parameters, empty buckets, timeouts, and API rate limits.

Example of checking the general Config Server endpoint:

```bash
curl -i http://localhost:8888/order-service/prod/main
```

If the response is empty or missing properties, check how the backend maps application/profile/label and how data is laid out. For parameter services, inspect paths/labels and parameter versions; for object storage, inspect object keys, directory layouts, search paths, and labels. Do not assume that S3, GCS, SSM, and Parameter Manager map them identically.

## Version and Upgrade Considerations

When upgrading Spring Boot or the Spring Cloud release train, re-verify:

- Whether the backend is still registered in the new version and whether the activating Spring profile changed.
- Whether cloud client dependencies still use the same artifact/group IDs and remain compatible with Java/Spring Boot.
- Whether property prefixes, property names, and data types changed.
- Whether label mapping, profile separators, directory layouts, and search paths changed.
- Whether default credential mechanisms and IAM/ADC permissions remain valid.
- Whether API limits, pagination, timeouts, and retries meet the new scale.

Do not upgrade cloud SDKs independently while ignoring BOMs and compatibility matrices. When a new backend only appears in documentation for a newer release train, upgrade along a compatible Spring Boot/Spring Cloud path or choose a backend already supported in your current version.

## Conclusion

Spring Cloud Config can read configuration from object storage and cloud parameter services through their respective `EnvironmentRepository` implementations. AWS S3 and GCS store configuration files; AWS Parameter Store and Google Cloud Parameter Manager store parameters by hierarchy or labels. Each backend has its own dependencies, Spring profile, authentication mechanism, and application/profile/label mapping rules.

Check documentation for your exact version before deploying. Keeping BOMs and SDKs aligned, scoping permissions by workload, testing the Config Server API, and documenting backend version/label semantics allow switching storage sources without breaking the configuration contract applications rely on.

## References

- [Spring Cloud Config – AWS S3 Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/aws-s3-backend.html)
- [Spring Cloud Config – AWS Parameter Store Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/aws-parameter-store-backend.html)
- [Spring Cloud Config – Google Cloud Storage Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/gcp-storage-backend.html)
- [Spring Cloud Config – Google Cloud Parameter Manager Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/gcp-parameter-manager-backend.html)
- [Spring Cloud Config – Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
