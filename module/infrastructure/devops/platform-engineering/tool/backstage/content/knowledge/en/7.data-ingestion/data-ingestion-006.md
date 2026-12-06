# Role of Entity Policies, Processors, and Schema Validation in Backstage Catalog

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal that combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. The Software Catalog is only useful when ingested data is structured, consistent, and trustworthy. An entity YAML file may be syntactically valid yet violate a schema; it may pass schema checks yet break internal conventions; or it may lack information needed to form Catalog relationships.

Backstage provides several mechanisms to address these problems. Three concepts to distinguish:

- **Schema validation** checks an entity's structure and field data types against the Catalog's schemas.
- **Entity policies** enforce data acceptance rules, such as requiring a Component to have a valid owner or allowing only a fixed set of lifecycle values.
- **Catalog processors** process, normalize, and enrich entities, read locations, and emit relationships or supporting Catalog information.

After this lesson, learners can choose the right mechanism for a requirement, describe the ingestion flow, write appropriate policy/processor examples, and diagnose rejected or partially ingested entities.

## 2. Three Mechanisms Solving Three Layers of Problems

| Mechanism | Primary Question | Typical Work | Examples |
| --- | --- | --- | --- |
| Schema validation | Does the entity match the structure the Catalog understands? | Check kind, fields, data types, required structure | `metadata.name` must be a string; `spec` must match the kind's schema |
| Entity policy | Does the entity meet the organization's governance rules? | Reject data violating policies, enforce business constraints | Every production Component must have an owner; lifecycle must be in an allowed set |
| Catalog processor | How should the entity be read, normalized, enriched, or linked? | Process entity in pipeline, emit relations, emit errors/locations, or add auxiliary info | Normalize metadata, add relations from annotations, process locations |

A quick way to remember:

- **Schema** validates shape and data types.
- **Policy** decides whether data is accepted according to rules.
- **Processor** executes data processing so the Catalog can understand and link entities.

These mechanisms work together. Do not try to use processors to replace all validation, or use policies to perform tasks like reading repositories, calling APIs, and enriching data.

## 3. Looking at the Catalog Ingestion Flow

An entity can come from a `catalog-info.yaml` file in a repository, a URL location, a discovery provider, or an integrated data source. The Catalog receives the location/entity, processes its content, validates it, and stores its state along with resolved relations.

~~~mermaid
flowchart TD
  Source["Data source<br/>catalog-info.yaml / URL / provider"]
  Location["Location and entity discovered"]
  Parse["Read and parse YAML/JSON"]
  Normalize["Normalize input data"]
  Process["Catalog processors<br/>read, transform, enrich, emit relations"]
  Validate["Schema validation<br/>structure and data types"]
  Policy["Entity policies<br/>organizational acceptance rules"]
  Store["Catalog database<br/>entities, relations, locations, status"]
  UI["Software Catalog UI / API"]
  Error["Processing errors / status"]
  Source --> Location --> Parse --> Normalize --> Process --> Validate --> Policy
  Policy --> Store --> UI
  Parse -. error .-> Error
  Process -. error .-> Error
  Validate -. error .-> Error
  Policy -. rejected .-> Error
~~~

This diagram illustrates **logical responsibilities**, not a guarantee of the exact invocation order of every hook across all Backstage versions. Exact pipeline details and when a processor/policy is invoked depend on the Catalog version's API. When writing custom plugins or policies, check the corresponding interfaces in your project's dependency version.

At an operational level, teams need to understand these key points:

1. **Data source** identifies the entity or location to ingest.
2. **Parser** reads content and constructs entity data.
3. **Processors** participate in processing entities, reading locations, or adding information.
4. **Validation and policies** ensure entities comply with schemas and acceptance rules.
5. **Catalog persistence** stores entities along with relations and processing status.
6. **UI/API** serves Catalog-processed data to users and plugins.

If an entity does not appear in the Catalog, identify which step it stopped at instead of guessing edits to YAML.

## 4. Schema Validation: Checking Entity Structure

### 4.1. What Does a Schema Guarantee?

A schema describes the valid structure for a `kind`. It can define:

- Which fields are permitted or required.
- The data type of each field: string, object, array, boolean, or other types.
- Nested structures of `metadata` and `spec`.
- Format or value constraints supported by the schema.

Example Component descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Order management API
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
~~~

Common structural mistakes:

~~~yaml
# Invalid: name is not a string
metadata:
  name:
    value: orders-api
~~~

~~~yaml
# Invalid: labels must be a map of string key/value pairs,
# not a list of arbitrary objects
metadata:
  labels:
    - tier: critical
~~~

~~~yaml
# Invalid: owner is declared under spec per Component schema,
# not as an arbitrary field under metadata
metadata:
  name: orders-api
  owner: commerce-team
~~~

The examples above illustrate shape errors. Specific schemas also depend on the `kind`, entity model version, and Catalog schema extensions.

### 4.2. Schema Validation Does Not Understand Full Business Meaning

Suppose a schema accepts:

~~~yaml
spec:
  type: service
  lifecycle: experimental
  owner: group:commerce/orders-team
~~~

However, the organization mandates that every production Component must have lifecycle `production` and a verified owner. This is a business/relational rule, not merely a data-type check.

A schema can verify `lifecycle` is a string; a policy can verify the value belongs to an approved set and satisfies contextual conditions. Whether an owner reference exists and resolves also relates to relation processing and Catalog state.

### 4.3. Schemas for Custom Kinds

If an organization creates a custom entity kind, it must provide a corresponding schema so the Catalog knows the valid structure. Avoid creating a new kind merely to add a few fields to a Component; prefer existing fields/extensions where suitable. A custom kind should be designed with:

- A clear kind name and purpose.
- A versioned schema with valid and invalid examples.
- How entities are created, ingested, updated, and deleted.
- How relations to standard entities are represented.
- Long-term ownership and support.

A custom kind is part of the Catalog data model, so schema changes should be reviewed like data contract changes.

## 5. Entity Policies: Enforcing Data Acceptance Rules

### 5.1. What Are Policies Used For?

An entity policy is an additional layer of rules on entities, typically used to enforce organizational governance standards. Examples:

- Components must declare `spec.owner`.
- Production Components must declare `spec.system`.
- `spec.lifecycle` may only take published values.
- Namespaces must belong to a managed list of namespaces.
- Entities of certain kinds must include an organization-required annotation.

A policy should inspect data and **accept or reject** based on a clear condition. A policy should not call Git providers, query a CMDB, or perform side effects like creating repositories. Those tasks belong to providers, processors, or appropriate integration services.

### 5.2. Example Policy Requiring Component Owner

Catalog APIs evolve across versions. In the Catalog backend, a policy typically implements the `EntityPolicy` interface from the Catalog backend node API package. Example illustrating validation logic:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

export class RequireComponentOwnerPolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const owner = entity.spec?.owner;
    if (typeof owner !== 'string' || owner.trim().length === 0) {
      throw new Error(
        'Component must declare spec.owner as an entity reference',
      );
    }
  }
}
~~~

**Explanation:**

- The policy applies only to `Component`; other kinds are skipped.
- `spec.owner` must be a non-empty string.
- When the condition fails, the policy throws an error so the entity is rejected by the Catalog's policy mechanism.

This example checks **presence and basic shape** of the owner. It does not prove the entity reference points to an existing Group/User. Relation checks must rely on ingested Catalog data and appropriate relation/reference resolution mechanisms; never treat a syntactically valid string as proof of ownership.

### 5.3. Example Policy Restricting Lifecycle

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

const allowedLifecycles = new Set([
  'experimental',
  'production',
  'deprecated',
]);

export class ComponentLifecyclePolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const lifecycle = entity.spec?.lifecycle;
    if (
      typeof lifecycle !== 'string' ||
      !allowedLifecycles.has(lifecycle)
    ) {
      throw new Error(
        'Component spec.lifecycle must be experimental, production, or deprecated',
      );
    }
  }
}
~~~

The value set in this example is an illustrative organizational taxonomy. Align with the metadata dictionary and existing components before enabling the policy in blocking mode. If legacy data uses `prod` or `live`, create a migration plan first.

### 5.4. Registering Policies

In the Catalog backend, policies are attached when building the Catalog processor/pipeline using the API provided by the version in use. In some backend generations, the builder allows adding policies via a method like `addEntityPolicy(...)`; exact placement and registration must be verified against the application's package version.

Conceptual example:

~~~ts
catalogBuilder
  .addEntityPolicy(new RequireComponentOwnerPolicy())
  .addEntityPolicy(new ComponentLifecyclePolicy());
~~~

The snippet above only conveys the registration concept. Do not copy it directly into a new backend if the application already uses a different backend system/extension point; use the corresponding Catalog backend API and check examples for your exact Backstage version.

### 5.5. Policies Should Produce Actionable Error Messages

A good policy helps development teams fix data quickly:

- Clearly state the violated kind and field.
- State the expected values or condition.
- Provide a valid descriptor example or a link to convention docs.
- Never include tokens, secrets, or sensitive data in error messages.
- Avoid overly generic messages like `Invalid entity`.

Policies also need an adoption rollout strategy: start in warning or reporting mode if supported, tally violations, and only switch to blocking once teams have had time to fix existing data.

## 6. Catalog Processors: Processing and Enriching Entities

### 6.1. What Is a Processor Responsible For?

A Catalog processor participates in the entity processing pipeline. Depending on hooks/interfaces and versions, a processor can:

- Read or process locations and referenced content.
- Normalize or transform entities before/after other processing steps.
- Enrich data deterministically from trusted sources.
- Emit relations between entities.
- Emit processing errors or related information.
- Support integrating a format or data source into the Catalog.

For example, a processor can read an annotation holding a CMDB system ID, look up authorized data, and append verified relations/metadata. If the task is simply rejecting a Component missing an owner, an entity policy is a clearer choice.

### 6.2. Example Normalizing Metadata in a Processor

The Processor API has multiple hooks and changes across versions. To avoid presenting code that looks copy-pasteable yet mismatches your project's version, the example below shows **processing logic** in plain TypeScript:

~~~ts
import type { Entity } from '@backstage/catalog-model';

export function normalizeComponentTitle(entity: Entity): Entity {
  if (entity.kind !== 'Component') {
    return entity;
  }

  const title = entity.metadata.title;
  if (typeof title === 'string' && title.trim().length > 0) {
    return entity;
  }

  const name = entity.metadata.name;
  return {
    ...entity,
    metadata: {
      ...entity.metadata,
      title: name
        .split('-')
        .map(part => part.charAt(0).toUpperCase() + part.slice(1))
        .join(' '),
    },
  };
}
~~~

This function illustrates a pure transformation: if a Component lacks a title, derive a temporary title from its name. In a real system, consider whether auto-generating titles aligns with content conventions. If titles require owner confirmation, report an error/warning rather than guessing.

To turn this logic into a Catalog processor, implement the processor interface and hook for your Backstage version, then register the processor with the Catalog backend. Do not call this function directly as a processor without integrating it into the pipeline.

### 6.3. Processors Emitting Relations

An important use case is generating relationships between entities based on verified data. For example, a Component can provide an API; a processor or the Catalog model can emit the corresponding relation from `spec.providesApis`.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  providesApis:
    - orders-http-api
~~~

When the API entity is registered and the reference resolves, the Catalog can display the relationship between the Component and the API. Generally, use standard descriptor fields before writing custom processors. Custom processors are only needed when source data or relationship rules are not covered by the standard model.

## 7. Choosing the Right Mechanism for Each Requirement

| Requirement | Suitable Mechanism | Why |
| --- | --- | --- |
| `metadata.name` must be a string per schema | Schema validation | Checks structure and data types |
| Component must declare an owner | Entity policy | Governance acceptance rule |
| Lifecycle only accepts approved values | Entity policy or appropriate schema extension | Controls organizational taxonomy |
| Read YAML from repositories and locations | Catalog ingestion/processor/provider | Handles data sources |
| Normalize a field from a trusted source | Processor or provider before entity processing | Transforms/enriches data |
| Create Component-provides-API relationship | Standard fields and relation processing | Uses built-in Catalog model |
| Check whether owner reference resolves | Catalog relation/processing and Catalog data checks | Must know whether target entity exists |
| Disallow entities with annotations containing secrets | Appropriate security scanning/policy | Security rule; avoid logging exposed values |
| Add a new kind with custom structure | Custom entity schema and corresponding ingestion support | Catalog needs the schema of the kind |

Quick selection rules:

1. If the question is **"does the field have the right shape?"**, look at schema.
2. If the question is **"does the entity meet organizational standards?"**, look at entity policy.
3. If the question is **"what does the Catalog need to do with this data?"**, look at processor or provider.
4. If the question is **"which entities does this entity relate to?"**, prefer standard fields/relations; extend only when the existing model is insufficient.

## 8. Distinguishing Processors, Providers, and Policies

Beyond the three main concepts, the Catalog also has **entity providers**. A provider is responsible for bringing entities or locations from an external source into the Catalog, such as SCM discovery, a CMDB, or a service management system. Processors participate in processing entities after sources have entered the pipeline.

| Component | Responsibility | Examples |
| --- | --- | --- |
| Entity provider | Syncs/discovers entities from a data source | Scans org repositories to find descriptors |
| Processor | Processes entities/locations, normalizes, enriches, emits relations | Reads locations, adds relations from metadata |
| Entity policy | Accepts or rejects entities by rule | Requires owner on Components |
| Schema validation | Confirms structure against schema | Checks `spec` types and layout |

Example flow:

~~~mermaid
flowchart LR
  SCM["Git repositories"] --> Provider["Entity provider<br/>discovers catalog-info.yaml"]
  Provider --> Catalog["Catalog ingestion"]
  Catalog --> Processor["Processors<br/>process entities and relations"]
  Processor --> Schema["Schema validation"]
  Schema --> Policy["Entity policies"]
  Policy --> DB["Catalog database"]
~~~

Providers answer **where to fetch data and which entities to sync**; processors answer **how to process entities**; policies answer **whether the entity is accepted**.

## 9. Designing Safe Policies and Processors

Catalog processing components typically run inside the backend with system privileges. Therefore, design must pay attention to:

### Limiting Sources and Access Permissions

- Call only configured and permitted data sources.
- Use proper service authentication/authorization when calling internal APIs.
- Never take an arbitrary URL from an annotation and fetch it directly without source validation; prevent SSRF and unintended access to metadata endpoints.
- Never write tokens or sensitive responses into logs.

### Idempotency and Performance

- Processing the same entity repeatedly must yield stable results when source data is unchanged.
- Avoid creating duplicate relations or mutating unrelated data.
- Use controlled caching/rate limiting when calling external services.
- Set timeouts and handle network errors; do not let one slow integration stall all ingestion.
- Never perform hard-to-reverse side effects inside entity processing hooks.

### Observability

- Log processors/policies with component name and entity reference.
- Distinguish parse errors, schema errors, policy rejections, external integration errors, and relation resolution errors.
- Provide actionable messages for owners.
- Track error entity counts, processing latency, retries, and non-compliant data rates.

### Rollout Process

1. Test policies/processors on a representative entity set in development.
2. Run a violation report across existing data.
3. Fix descriptors and run migrations before enabling enforcement.
4. Enable scoped policies while monitoring errors and rollback readiness.
5. Update TechDocs and Software Templates so users produce compliant data from the start.

## 10. Checking and Diagnosing Un-ingested Entities

When an entity does not appear or displays an error state:

1. **Check the source:** did the location/provider discover the right repository and file?
2. **Check syntax:** does the YAML parse cleanly? Are there indentation, type, or duplicate key mistakes?
3. **Check schema:** are `apiVersion`, `kind`, `metadata`, and `spec` valid against the schema?
4. **Check processors:** did any processor throw an error, fail to handle the location, or emit bad data?
5. **Check policies:** was the entity rejected by a policy? Does the error message name the field/condition?
6. **Check references:** do owner, System, API, and Resource have the right kind/namespace/name and exist in the Catalog?
7. **Check Catalog status:** inspect processing status, errors, and corresponding backend logs.

### Symptom Table

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Entity fails to parse | Invalid YAML syntax or unreadable URL | Check location, file contents, and source read logs |
| Schema error reported | Field has wrong type, wrong placement, or mismatches kind | Compare descriptor against the kind's schema |
| Entity rejected by policy | Missing owner or value outside taxonomy | Read policy message and fix descriptor/metadata |
| Entity appears but lacks relations | Wrong reference or target entity not ingested yet | Check namespace, kind, name, and relation processing |
| Entity repeatedly flips to error state | Processor/provider calling unstable external source | Check timeouts, retries, credentials, and logs |
| Metadata changes unexpectedly | Processor is normalizing/enriching data | Inspect processing order and original source data |
| Slow ingestion | Processor making synchronous API calls or processing too many entities | Measure each integration's latency, cache, and cap concurrency |

Do not disable all policies or processors just to make an entity appear. Identify the specific root cause and fix the right processing layer.

## 11. Hands-On Exercise

**Scenario:** The Platform team wants to standardize Software Catalog data:

- Every Component must have `spec.owner`.
- Components may only use lifecycle `experimental`, `production`, or `deprecated`.
- Production Components must declare `spec.system`.
- Some repositories include an annotation holding a service code from the CMDB; the team wants to use this code to link with the asset management system.

**Requirements:**

1. Identify which conditions belong to schema and which belong to entity policies.
2. Write a policy validating owner and lifecycle for Components.
3. Describe how to check whether owner/system relationships resolve.
4. Design a processor or integration reading the CMDB service ID from annotations; address data source, call permissions, timeouts, and error handling.
5. Determine when to use a provider instead of a processor for CMDB data.
6. Design error messages so development teams know the exact field to fix.
7. Plan a policy rollout across existing data before enabling enforcement.

**Completion Criteria:** Learners can explain the boundary between structure, acceptance rules, and data processing/enrichment; point out the right mechanism for each requirement; and describe how to inspect failing entities.

## 12. Checklist When Developing Catalog Extensions

- [ ] Schema matches the `kind` and entity version in use.
- [ ] Entity policies only check clearly defined acceptance rules.
- [ ] Processors perform only necessary processing/enrichment and use version-appropriate hooks.
- [ ] Providers are used when discovering/syncing entities from external sources.
- [ ] Policies are not used to replace processors/providers or vice versa.
- [ ] Error messages state the entity reference and violated field/condition.
- [ ] External calls include authentication, timeouts, source limits, and error handling.
- [ ] No secrets are logged or stored in metadata.
- [ ] Repeated processing is idempotent and does not create duplicate relations.
- [ ] Owner/reference resolution and ingestion status are checked.
- [ ] Existing data is audited before enabling blocking policies.
- [ ] Documentation and Software Templates guide users to declare valid metadata.

## 13. Key Takeaways

**Schema validation** confirms an entity has valid structure; **entity policies** apply organizational acceptance standards; **Catalog processors** process, normalize, enrich entities, and generate relation information; **entity providers** discover/sync entities from external sources. Choosing the right layer keeps the ingestion pipeline understandable, testable, and easy to operate. In DEVOPS_BACKSTAGE, these mechanisms help the Software Catalog maintain reliable ownership metadata and system models for development teams.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Catalog Backend](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Backend Plugins and Modules](https://backstage.io/docs/backend-system/architecture/plugins/)
