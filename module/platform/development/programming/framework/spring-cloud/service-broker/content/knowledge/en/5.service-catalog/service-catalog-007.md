# Metadata, tags, documentation links, and marketplace display information

The catalog is the starting point for Cloud Foundry, Kubernetes, or another platform to discover services offered by a Spring Cloud Service Broker. Beyond ID, name, and description, a useful catalog needs metadata for the marketplace to present the service, tags to support search, and links for users to read documentation or get help. This information helps users pick the right service and service plan before provisioning.

The Open Service Broker API (OSB API) defines the catalog structure and several fields such as `tags`, `metadata`, `plans`, `bindable`, and `dashboard_client`. Among these, `metadata` is an open object for the broker to supply supplementary details; how the marketplace renders each metadata key depends on the platform. Therefore, catalog design must distinguish fields defined by the OSB API from marketplace-specific metadata conventions.

## 1. What information does the catalog provide?

The `GET /v2/catalog` endpoint returns the list of service definitions provided by the broker. A service typically includes these core fields:

- `id`: stable identifier of the service within the broker.
- `name`: technical name of the service.
- `description`: short description of functionality.
- `bindable`: indicates whether service instances support binding.
- `plans`: list of selectable service plans.
- `tags`: list of labels for categorization and search.
- `metadata`: object containing supplementary details, commonly used by the marketplace to display friendly names, images, long descriptions, and links.
- `dashboard_client`: client details for platform dashboard integration if the broker supports dashboard SSO per the OSB API.

A catalog can contain multiple services, each with multiple plans. Metadata can appear at either the service level or the plan level. Service-level metadata describes the offering overall; plan-level metadata describes variants, service tiers, or specifics of a single option.

Condensed structural example:

```json
{
  "services": [
    {
      "id": "postgresql-service-v1",
      "name": "postgresql",
      "description": "Managed PostgreSQL database service",
      "bindable": true,
      "tags": ["database", "relational", "sql", "postgresql"],
      "metadata": {
        "displayName": "PostgreSQL Database",
        "providerDisplayName": "Example Cloud",
        "longDescription": "PostgreSQL database operated and monitored by the platform.",
        "documentationUrl": "https://docs.example.com/services/postgresql",
        "supportUrl": "https://support.example.com/postgresql",
        "imageUrl": "https://cdn.example.com/catalog/postgresql.png"
      },
      "plans": [
        {
          "id": "postgresql-standard-v1",
          "name": "standard",
          "description": "For medium-workload applications",
          "free": false,
          "metadata": {
            "displayName": "Standard",
            "bullets": ["Daily backups", "20 GB storage"]
          }
        }
      ]
    }
  ]
}
```

This is an illustrative example. Metadata key names such as `displayName`, `longDescription`, `documentationUrl`, `supportUrl`, `imageUrl`, and `bullets` are common marketplace conventions; do not assume every platform is required to recognize or render them. OSB API fields such as `id`, `name`, `description`, `bindable`, `plans`, `tags`, and `metadata` form the protocol structure to adhere to.

## 2. Distinguishing metadata, tags, and protocol fields

### 2.1. Metadata is an open object

`metadata` is a JSON object containing supplementary key-value pairs. The broker can use it to provide details for the marketplace or platform-specific integrations. The OSB API does not mandate that every key inside metadata share the same meaning across all platforms.

Some common keys at the service level:

| Metadata key | Common meaning | Content suggestion |
|---|---|---|
| `displayName` | Friendly UI name | `PostgreSQL Database` |
| `providerDisplayName` | Displayed provider name | `Example Cloud` |
| `longDescription` | Extended description of features and service scope | Highlight operational capabilities, backups, monitoring, and key limits |
| `imageUrl` | Representative image or icon | HTTPS URL to an authorized image |
| `featuredImageUrl` | Featured image for detail pages if supported by marketplace | Banner image or illustration |
| `documentationUrl` | Product documentation page | Getting-started guides and technical reference |
| `supportUrl` | Support or ticket creation page | Customer support contact channel |

Some marketplaces also read additional keys such as `bullets`, `shareable`, or vendor-specific metadata. Before releasing, determine which keys the target platform actually consumes. Unrecognized keys may be ignored without invalidating the catalog, though they will not necessarily appear in the UI.

Plan-level metadata can include `displayName`, `bullets`, descriptions, or pricing information per marketplace conventions. The OSB API also defines dedicated fields on plans such as `free`, `bindable`, `schemas`, `maximum_polling_duration`, and `maintenance_info` depending on the version. When a piece of information already has a dedicated protocol field, use that field rather than duplicating it in metadata. For instance, use `free: false` to indicate a paid plan under the OSB contract rather than merely writing a `paid` string in metadata.

### 2.2. Tags are a separate list of labels

`tags` is a service-level string array, typically used for categorization and search assistance. For example:

```json
"tags": ["database", "relational", "sql", "postgresql"]
```

Tags should be concise, have stable meanings, and reflect searchable characteristics. For a database service, labels like `database`, `relational`, `sql`, and `postgresql` are more useful than generic words like `best`, `new`, or `popular`. Never place secrets, tenant IDs, customer names, or personal data into tags.

Tags do not replace metadata. Tags fit filtering and classification; metadata fits structured presentation content. Also do not use `tags` to describe contract capabilities when the OSB API already provides the `requires` field for platform capabilities/requirements needed by the service, such as `route_forwarding`, `syslog_drain`, or `volume_mount`.

### 2.3. Documentation links differ from dashboard URLs

`documentationUrl` and `supportUrl` links are typically placed in metadata because they represent presentation information or marketplace conventions. The broker should provide stable HTTPS URLs accessible from the marketplace user's network without embedding secret tokens in query strings.

`dashboard_client` is a separate protocol field used for platform dashboard SSO integration. It is not a substitute for `documentationUrl` or `supportUrl`. If the broker does not provide a dashboard or the platform does not use this feature, do not fabricate a dummy object merely to include extra links. When using `dashboard_client`, follow the structure and authentication flow specified by the OSB API; never expose internal admin system secrets in ordinary metadata.

## 3. How does a marketplace use metadata?

Marketplaces typically feature at least two display areas:

1. **Service listing:** displays name, icon, short description, and select tags so users can recognize or filter products.
2. **Service detail page:** displays long description, provider, documentation, support, plans, and per-plan feature details.

Example information mapping:

| UI component | Commonly used catalog data |
|---|---|
| Service name | `metadata.displayName`, fallback `name` |
| Provider | `metadata.providerDisplayName` |
| Short description | `description` |
| Detailed description | `metadata.longDescription` |
| Representative image | `metadata.imageUrl` |
| Search labels | `tags` |
| Documentation | `metadata.documentationUrl` |
| Support | `metadata.supportUrl` |
| Plan name in UI | `plan.metadata.displayName`, fallback `plan.name` |
| Plan highlights | `plan.metadata.bullets` if supported by marketplace |

The mapping above is purely a presentation convention. A marketplace might render only `name`, `description`, and `plans` while ignoring certain metadata. The broker should not rely on the UI necessarily rendering a field the platform does not guarantee to support. When important content must be visible to all OSB clients, place the core details in standard fields like `description` or accessible external documentation.

## 4. Designing metadata for services and plans

Metadata should follow a consistent structure across services. An example for a PostgreSQL service:

```json
{
  "displayName": "PostgreSQL Database",
  "providerDisplayName": "Example Cloud",
  "longDescription": "Managed PostgreSQL service supporting backups, monitoring, and data recovery.",
  "documentationUrl": "https://docs.example.com/services/postgresql",
  "supportUrl": "https://support.example.com/postgresql",
  "imageUrl": "https://cdn.example.com/catalog/postgresql.png"
}
```

The `standard` plan can supplement its own details:

```json
{
  "displayName": "Standard",
  "bullets": [
    "20 GB storage capacity",
    "Daily backups",
    "Suitable for medium-workload production environments"
  ]
}
```

When designing an internal schema, standardize:

- Key naming rules and the data type of each key.
- Which keys belong to the service and which belong to the plan.
- Which fields are mandatory in the internal catalog and which are optional.
- Which URLs require HTTPS checks, allowed hosts, and reachability verification.
- How to handle cases where a marketplace does not support a given metadata key.
- How to version custom metadata if multiple clients depend on an extended structure.

Do not dump full deployment configuration into metadata. Database connection details, credentials, internal secret manager references, private control plane addresses, or topology details are not marketplace content. The catalog may be cached or displayed widely within the platform; include only information needed for service discovery and selection.

## 5. Building the catalog with Spring Cloud Open Service Broker

In Spring Cloud Open Service Broker, the application supplies the catalog through `CatalogService`. `Catalog`, `ServiceDefinition`, and `Plan` structures represent the OSB API catalog response. You can centralize metadata in a configuration source or database and convert it into protocol models when `getCatalog()` is called.

Illustrative example of a static catalog:

```java
@Service
public class ExampleCatalogService implements CatalogService {

    @Override
    public Catalog getCatalog() {
        Map<String, Object> serviceMetadata = Map.of(
                "displayName", "PostgreSQL Database",
                "providerDisplayName", "Example Cloud",
                "longDescription", "Managed PostgreSQL database.",
                "documentationUrl", "https://docs.example.com/services/postgresql",
                "supportUrl", "https://support.example.com/postgresql",
                "imageUrl", "https://cdn.example.com/catalog/postgresql.png"
        );

        Map<String, Object> planMetadata = Map.of(
                "displayName", "Standard",
                "bullets", List.of("20 GB storage", "Daily backups")
        );

        Plan standardPlan = Plan.builder()
                .id("postgresql-standard-v1")
                .name("standard")
                .description("For medium-workload applications")
                .free(false)
                .metadata(planMetadata)
                .build();

        ServiceDefinition postgres = ServiceDefinition.builder()
                .id("postgresql-service-v1")
                .name("postgresql")
                .description("Managed PostgreSQL database service")
                .bindable(true)
                .tags(List.of("database", "relational", "sql", "postgresql"))
                .metadata(serviceMetadata)
                .plans(List.of(standardPlan))
                .build();

        return Catalog.builder()
                .serviceDefinitions(List.of(postgres))
                .build();
    }
}
```

This example follows the library's builder pattern; exact builder method names or collection types may differ across Spring Cloud Open Service Broker versions. Check your actual dependency API when integrating. The design principles stay the same: `tags` belong on the service definition, service metadata attaches to the service, plan metadata attaches to the plan, and standard fields such as `id`, `name`, `description`, `bindable`, and `free` are explicitly configured.

### 5.1. Managing metadata from configuration

For catalogs with many services, avoid scattering metadata across controllers. Store data in YAML or a database and build a mapping layer:

```text
Catalog configuration / Catalog repository
                 |
                 v
       CatalogDefinitionMapper
                 |
                 v
       Catalog + ServiceDefinition
                 |
                 v
        CatalogService.getCatalog()
                 |
                 v
           GET /v2/catalog
```

The mapper handles normalizing tags, validating metadata, attaching metadata at the right level, and building OSB models. The controller should only receive the request and return the constructed catalog. This allows updating images, links, or descriptions without modifying provisioning logic.

### 5.2. Per-platform instance catalogs

If the broker serves multiple platform instances, the catalog may vary by capability, tenant, or registered policy. For example, a plan supporting only volume mounts should not appear as an available option on a platform that does not support that capability. When filtering the catalog by platform, use an authenticated `PlatformContext` and check permissions; do not select a catalog based solely on a client-supplied header or query parameter.

Display metadata may also vary by platform, but `service_id` and `plan_id` must stay stable within the broker's managed scope. Never change IDs just because `displayName`, images, or descriptions change. Already provisioned resources still reference the service and plan IDs selected at creation time.

## 6. Catalog update and versioning workflow

The catalog is typically reloaded by the platform periodically or upon changes. A metadata change can directly impact how a product appears in the marketplace, so a release workflow is needed:

1. **Author metadata:** update display names, descriptions, tags, images, and links in the configuration source.
2. **Validate:** verify data types, required fields, URLs, duplicate tags, and ensure metadata contains no secrets.
3. **Verify compatibility:** test the catalog on the target platform and confirm the marketplace renders the platform-supported fields properly.
4. **Release:** deploy the configuration or broker version containing the new catalog.
5. **Monitor:** call `GET /v2/catalog`, inspect the response, and watch logs when the platform fetches the catalog.

Service and plan `id` values are protocol identifiers and should remain stable when only presentation content changes. If a change affects compatibility or introduces a new product/plan, evaluate assigning a new ID and decide how to handle existing instances. Never reuse an old ID for a product with a different meaning.

Metadata may be cached at the platform or gateway. If changes do not appear immediately, check the platform's catalog refresh interval and cache policy. The broker should not assume metadata changes appear instantaneously in the marketplace.

## 7. Catalog quality checks

Before publishing the catalog, validate both the OSB API contract and the marketplace experience:

| Item | Check |
|---|---|
| Service identity | `id` is unique and stable; `name` and `description` are meaningful |
| Plan identity | Each plan has a stable ID, clear name, and description |
| Bindability | `bindable` and actual capabilities align with binding operations |
| Tags | String array, non-empty and meaningful, no duplicates, no sensitive data |
| Metadata | Valid JSON object, proper data types, placed at the right service/plan level |
| Documentation | Valid HTTPS URL, containing no tokens or internal details |
| Support | URL leading to a staffed support channel |
| Marketplace | Tested on target platform to confirm metadata keys render as expected |
| Compatibility | Does not delete or change IDs of plans used by existing service instances |
| Exposure | Does not return credentials, secrets, private admin endpoints, or internal configs |

An example validation check in code:

```java
static void validateCatalogMetadata(Map<String, Object> metadata) {
    Object displayName = metadata.get("displayName");
    if (displayName != null && !(displayName instanceof String)) {
        throw new IllegalArgumentException("metadata.displayName must be a string");
    }

    for (String key : List.of("documentationUrl", "supportUrl", "imageUrl")) {
        Object value = metadata.get(key);
        if (value == null) {
            continue;
        }
        if (!(value instanceof String url) || !url.startsWith("https://")) {
            throw new IllegalArgumentException(key + " must be an HTTPS URL");
        }
    }
}
```

This snippet illustrates only type and scheme checks. Production systems should use a URI parser, host allowlists where needed, length checks, and access rules; never fetch arbitrary URLs during catalog requests as that can introduce SSRF risks. Metadata validation should happen when configuration is loaded or during release pipelines, avoiding broken catalog requests at runtime due to invalid values.

## 8. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting all information into `description` | Marketplace struggles to separate name, image, links, and tags | Use standard fields and supported metadata conventions |
| Assuming all platforms render the same metadata keys | UI may silently drop certain details | Test on the target marketplace and keep core info in `description` |
| Using tags instead of metadata | Cannot present structured descriptions or links | Use tags for categorization, metadata for supplementary content |
| Putting documentation URL in `dashboard_client` | Confuses dashboard SSO purpose with documentation | Use appropriate metadata keys for docs and support |
| Changing service/plan IDs when editing display names | Existing instances may fail to match the catalog | Keep IDs stable across presentation changes |
| Putting secrets into metadata | Secrets may be displayed or cached | Publish only marketplace-intended data |
| Inconsistent service and plan metadata | UI displays wrong or missing information | Standardize schemas and mappers per level |
| Assuming instant catalog updates | Marketplace continues showing stale cached data | Check platform refresh and cache mechanisms |

## 9. Conclusion

Metadata, tags, and documentation links turn a Spring Cloud Service Broker catalog into a discoverable, user-friendly marketplace directory. Use standard OSB API fields for service identity and behavior, `tags` for classification, `metadata` for platform-convention presentation details, and `dashboard_client` strictly for dashboard SSO. Manage metadata centrally, keep service/plan IDs stable, validate URLs and sensitive data, and verify the output on your target marketplace before releasing.
