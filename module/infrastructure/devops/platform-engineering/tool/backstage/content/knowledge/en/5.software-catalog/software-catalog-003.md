# Declaring Name, Namespace, Description, Labels, and Annotations in the Backstage Software Catalog

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal combining **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. The Software Catalog is the central place aggregating structured information about software components, APIs, resources, and owning teams. For the Catalog to identify and present an entity accurately, teams must declare metadata consistently.

This lesson belongs to the **Software Catalog** chapter and focuses on five items in an entity descriptor:

- **name**: the stable identifier of the entity.
- **namespace**: the namespace used to distinguish entities with the same name.
- **description**: a brief description of function or purpose.
- **labels**: key/value pairs used for classification.
- **annotations**: key/value metadata intended for tools and integrations.

After this lesson, learners will be able to write a `catalog-info.yaml` file, explain the metadata fields, construct properly formatted entity references, and verify that the entity has been ingested by the Catalog.

## 2. How Is an Entity Descriptor Structured?

Backstage represents an object in the Software Catalog as an **entity**. Entities are typically declared in a YAML descriptor, commonly named `catalog-info.yaml`. General structure:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: Payment processing API for the commerce platform
  labels:
    platform.example.com/tier: critical
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

The top-level sections serve different purposes:

| Field | Meaning |
| --- | --- |
| `apiVersion` | Schema version of the entity descriptor. For standard Backstage entities, the value is `backstage.io/v1alpha1`. |
| `kind` | Entity type, such as `Component`, `API`, `Resource`, `System`, `Domain`, `Group`, `User`, or `Location`. |
| `metadata` | Identifier, display information, and extended metadata of the entity. |
| `spec` | Attributes following the schema of each `kind`, such as `type`, `lifecycle`, `owner`, and relations. |

The topics of this lesson reside inside `metadata`. However, when declaring an actual Component, remember that `spec` also describes business semantics. For example, a Component's **owner** is typically declared at `spec.owner`, not `metadata.owner`.

## 3. name: Machine-Readable Identifier of the Entity

`metadata.name` is the entity's identifying name in the Catalog. This name is used in entity references, links between entities, and lookup operations. Therefore, choose a name that is stable, concise, readable, and independent of the UI display name.

Example:

~~~yaml
metadata:
  name: payments-api
~~~

Practical rules:

- Use lowercase letters, numbers, and appropriate separators; prefer slug forms like `payments-api`, `customer-portal`, `orders-database`.
- Do not include personal names, sprint names, or volatile information in the identifier.
- Avoid changing `name` just to adjust presentation; use `metadata.title` for a human-friendly name.
- Within the same entity kind and namespace, do not create two entities with the same identifier.

`name` is not inherently an npm package name, repository name, or Kubernetes resource name. You may choose the same string across those systems for easier correlation, but treat it as a Catalog identifier following organizational conventions.

### name and title Are Different

| Field | Purpose | Example |
| --- | --- | --- |
| `metadata.name` | Stable identifier used in entity references | `payments-api` |
| `metadata.title` | Friendly display name, may contain spaces and capitalization | `Payments API` |

Example:

~~~yaml
metadata:
  name: customer-portal
  title: Customer Portal
~~~

If `title` is omitted, the UI or consumers may use `name` as the display label. Do not use `title` in place of `name`, because relations and references require the canonical identifier.

## 4. namespace: Partitioning Catalog Identifiers

`metadata.namespace` adds a naming scope to the entity. A full entity reference takes the form:

~~~text
<kind>:<namespace>/<name>
~~~

Examples:

~~~text
component:commerce/payments-api
component:default/payments-api
api:commerce/payments-api
~~~

The three references above represent three different identifiers: different namespaces create different scopes; `kind` is also part of the identity. Thus, `component:commerce/payments-api` is not identical to `api:commerce/payments-api`.

### Default Namespace

If `metadata.namespace` is omitted, Backstage uses the default namespace `default` for the entity. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notifications-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

This entity has the reference `component:default/notifications-api`. When an organization has multiple teams, units, or catalog sources using similar names, declaring an explicit namespace keeps references clear and avoids confusion.

### Catalog Namespace Is Not a Kubernetes Namespace

The two concepts serve different purposes:

| Catalog namespace | Kubernetes namespace |
| --- | --- |
| Partitions entity identifiers in the Software Catalog | Partitions resources in a Kubernetes cluster |
| Located in `metadata.namespace` | Located in Kubernetes manifests, typically in a resource's `metadata.namespace` |
| Part of entity references, e.g. `component:commerce/payments-api` | Used to organize workloads such as Pods, Services, and Deployments |

Do not automatically copy a Kubernetes namespace into a Catalog namespace if the two concepts do not share the same convention. If you need to represent deployment clusters or namespaces, use metadata/annotations or a Resource entity fitting your organization's model.

### When Should You Declare a Namespace?

- Use `default` when the project is small and organizational conventions do not require separate naming scopes.
- Use a namespace by unit, organization, or governance scope when name collisions are possible or entity sources must be distinguished.
- Agree on namespace naming before creating many descriptors; changing namespaces later impacts entity references and existing relations pointing to the entity.

Namespace is not a field for recording the owner. Ownership is still described using the appropriate relation in `spec.owner`.

## 5. description: Describing Function and Scope

`metadata.description` is a brief explanation so users understand what the entity does. Description should answer: **What purpose does this component serve and what is its scope?**

Example:

~~~yaml
metadata:
  name: payments-api
  title: Payments API
  description: API for receiving and processing payment transactions for the commerce platform
~~~

A useful description:

- Describes the core capability or responsibility rather than merely repeating the entity name.
- Uses concrete language, avoiding vague phrases like "important service" or "company application".
- Contains no passwords, tokens, sensitive internal URLs, or operational details requiring access control.
- Is updated when the component's scope changes significantly.

Description is prose for human readers. Do not stuff machine-readable data like environment codes, runtime versions, or pipeline IDs into description; structured data belongs in labels, annotations, or `spec` fields.

## 6. labels: Classifying Entities with Key/Value Pairs

`metadata.labels` is a map of string **key: value** pairs. Platform teams can use labels to represent stable classification attributes for searching, filtering, governance rules, or custom integrations.

Example:

~~~yaml
metadata:
  name: payments-api
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
    platform.example.com/data-classification: confidential
    platform.example.com/team: payments
~~~

In this example, the labels represent operational tier, runtime, data classification, and responsible team. This is an organization-defined taxonomy; keys use a domain prefix to avoid collisions with labels from plugins or other systems.

### Label Design Conventions

1. **Choose controlled value sets:** for example, `tier` only accepts `critical`, `standard`, or `experimental` per internal convention.
2. **Use consistent keys:** the same concept must use the same key across all entities; avoid mixing `team`, `owner-team`, and `squad`.
3. **Keep values concise:** labels suit classification and comparison; longer explanations belong in description or documentation.
4. **Do not use labels as identifiers:** entity name and entity reference remain the basis of identification.
5. **Do not encode secrets:** labels may appear in the UI and Catalog API, so only include shareable data.

Keys can use a domain-style prefix such as `platform.example.com/tier`. The prefix indicates the owner of the convention and reduces name collisions. For real projects, replace `example.com` with a domain controlled by your organization. Values are strings; if a value contains special characters or risks YAML parsing it as a boolean or number, wrap it in quotes.

### How Do Labels Differ from Tags?

Backstage also has `metadata.tags`, which is a list of free-form strings:

~~~yaml
metadata:
  tags:
    - payments
    - java
    - customer-facing
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
~~~

| Labels | Tags |
| --- | --- |
| Key/value map | List of strings |
| Suited for named attributes and clear taxonomies | Suited for flexible discovery keywords |
| One key holds one value per entity | Can have multiple independent tags |
| Example: `platform.example.com/tier: critical` | Example: `payments`, `java` |

There is no need to create a label for every tag. Use labels when you need structured conventions; use tags when you want to add keywords to help users discover entities.

## 7. annotations: Metadata for Tools and Integrations

`metadata.annotations` is also a key/value map, but its primary purpose is attaching machine-readable information for plugins or external tools. Annotations commonly point to repositories, dashboards, documentation, CI/CD systems, or integration details.

Example:

~~~yaml
metadata:
  name: payments-api
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
~~~

Meaning of the annotations in the example:

- `github.com/project-slug`: identifies the repository per GitHub integration convention; the GitHub plugin can use it to link repository data.
- `backstage.io/techdocs-ref`: specifies the TechDocs documentation source. The value `dir:.` indicates the current directory per TechDocs convention when an appropriate builder is configured.

Annotations only take effect when a consumer knows and processes the corresponding key. Adding an arbitrary key does not automatically create dashboards, grant permissions, or enable integrations. When using plugin-defined annotations, check plugin documentation and required configuration.

### Labels and Annotations Share the Same Data Type but Differ in Intent

| Criterion | Labels | Annotations |
| --- | --- | --- |
| Structure | String-to-string map | String-to-string map |
| Purpose | Classify entities by controlled attributes | Provide extended metadata for consumers/tools |
| Example | `platform.example.com/tier: critical` | `github.com/project-slug: acme/payments-api` |
| Consumer | Classification rules, filtering, search, internal integrations | Plugins, integrations, TechDocs, or automation that understand the key |
| Key naming | Prefer consistent taxonomy | Prefer conventions published by plugins/integrated systems |

Do not use annotations to replace labels for common classification attributes. Conversely, do not put repository URLs or external system identifiers into a label just because both are key/value pairs.

### Annotations Are Not for Storing Secrets

Entity metadata can be exposed through the UI and Catalog API. Therefore, never put access tokens, passwords, private keys, kubeconfigs, or credentials in annotations. Store secrets in a secret manager/CI environment and grant access through the backend or corresponding integration.

## 8. Complete Example for a Component

Suppose the Commerce team registers a payment processing service. The descriptor could look like this:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API for receiving and processing payment transactions for the commerce platform
  tags:
    - payments
    - java
    - customer-facing
  labels:
    platform.example.com/tier: critical
    platform.example.com/runtime: java
    platform.example.com/data-classification: confidential
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: commerce-platform
~~~

Explanation:

| Field | Value | Meaning |
| --- | --- | --- |
| `apiVersion` | `backstage.io/v1alpha1` | Backstage entity schema |
| `kind` | `Component` | A software component |
| `metadata.name` | `payments-api` | Stable identifier |
| `metadata.namespace` | `commerce` | Partitions the entity under Commerce |
| `metadata.title` | `Payments API` | Display name |
| `metadata.description` | Payment API description | Helps users understand functionality |
| `metadata.labels` | tier/runtime/data-classification | Structured classification attributes |
| `metadata.annotations` | GitHub slug, TechDocs ref | Metadata for integrations/consumers |
| `metadata.tags` | payments, java, customer-facing | Discovery keywords |
| `spec.owner` | `group:commerce/payments-team` | Responsible team |
| `spec.system` | `commerce-platform` | System the Component belongs to |

The Component's entity reference is:

~~~text
component:commerce/payments-api
~~~

Note: `spec.owner` and `spec.system` are entity references. Referenced entities must exist in the Catalog or be resolved by the Catalog through the appropriate workflow. Simply typing an owner string does not mean Backstage automatically creates the corresponding Group.

## 9. Where to Declare Descriptors and How the Catalog Recognizes Them

Creating `catalog-info.yaml` in a Component's repository is a common way to keep the descriptor next to source code. However, **merely creating the file does not mean the entity automatically appears in the Catalog**. The Catalog backend must learn about the location containing the descriptor through registration/import workflows or appropriate location configuration.

A common workflow:

1. Place `catalog-info.yaml` at the root of the service repository.
2. Commit the descriptor alongside source code.
3. Register the repository/location via the Backstage Import UI or the organization's location management mechanism.
4. The Catalog backend reads the descriptor, validates it, and processes the entity using configured processors/providers.
5. Open the Software Catalog, search for the entity by namespace and name, and inspect metadata, owner, and relations.

Example static location configuration in Catalog config (example only; replace the URL with a real source matching the backend's access mechanism):

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-api/blob/main/catalog-info.yaml
~~~

Depending on the SCM type and deployment setup, an organization may use discovery providers, URL locations, entity providers, or the import flow. Avoid registering the same entity multiple times from unnecessary duplicate sources, as this can cause conflicts or ownership/location warnings.

## 10. Metadata Quality Checks

Before merging a descriptor, verify across these areas:

| Check | Question |
| --- | --- |
| Structure | Are `apiVersion`, `kind`, `metadata`, and schema-required fields present? |
| Identity | Is `name` stable, valid, and unique within the same kind/namespace? |
| Namespace | Does it follow namespace conventions? Is `default` or a custom namespace intentional? |
| Display | Do `title` and `description` help users understand the entity? |
| Labels | Are keys consistent? Do values belong to the team's defined value sets? |
| Annotations | Are keys supported by plugins/consumers? Do values match expected formats? |
| Relations | Do `spec.owner`, `spec.system`, and references point to appropriate entities? |
| Security | Are there any tokens, passwords, private keys, or sensitive data in metadata? |
| Ingestion | Has the location been registered and does the entity appear in the Catalog? |

### Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a display name with spaces in `metadata.name` | Reference is invalid or breaks naming conventions | Use a slug like `payments-api`; move friendly name to `title` |
| Not realizing namespace was left blank | Entity is placed in the default `default` namespace | Declare `metadata.namespace` if a custom scope is needed |
| Treating Catalog namespace like Kubernetes namespace | Entity relations and classification are misunderstood | Separate Catalog identity namespace from deployment namespace |
| Putting owner in `metadata.owner` | Catalog does not create owner relation per standard Component schema | Declare `spec.owner` with an entity reference |
| Using labels for URLs or long descriptive strings | Taxonomy becomes hard to govern and reuse | Use annotations or description as appropriate |
| Adding arbitrary annotations expecting plugins to work automatically | No consumer handles that key | Use conventions supported by plugins or build a corresponding consumer |
| Writing `enabled: true` unquoted in an annotation/label map | YAML may parse it as a boolean instead of a string | Use `enabled: "true"` |
| Putting tokens in annotations | Secrets can leak via UI/API and Git history | Revoke credentials and store secrets in a dedicated secret system |
| YAML file exists but entity does not appear | Location not registered, parse error, or rejected by processor | Check location, ingestion status, and Catalog backend logs |

### Checking YAML vs. Checking in the Catalog

First, verify valid YAML using a YAML linter in the repository's workflow. Then verify at the Catalog layer: the descriptor is registered, the entity is ingested, and relations resolve. These are two separate steps: valid YAML does not guarantee the entity satisfies the Backstage schema or that all references exist.

When verifying in the UI, check:

- The entity opens at the expected `kind`, `namespace`, and `name`.
- Title and description render as intended.
- Labels, annotations, and tags have the right values.
- Owner/System appear as valid relations.
- TechDocs or repository links work if the corresponding integrations are configured.

## 11. Practice Exercise

**Scenario:** The Platform team needs to onboard three Components into the Software Catalog:

- `orders-api` in namespace `commerce`, handling orders.
- `identity-service` in namespace `platform`, providing internal authentication.
- `developer-portal` in namespace `platform`, the organization's Backstage application.

**Requirements:**

1. Create a descriptor for each Component with `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`, `title`, and `description`.
2. Design at least two shared labels across all three entities, e.g., `platform.example.com/tier` and `platform.example.com/runtime`.
3. Add a repository annotation matching your SCM; if using TechDocs, declare `backstage.io/techdocs-ref` according to the actual docs structure.
4. Use `metadata.tags` for discovery keywords; do not turn tags into duplicates of labels.
5. Declare `spec.owner` using the entity reference of a registered Group.
6. Register the locations and confirm all three entities appear in the Catalog.

**Completion criteria:** Each entity has a unique identifier, follows namespace conventions, has a helpful description, consistent labels, annotations with matching consumers, and no secrets. Owner relations resolve to real entities.

## 12. Pre-Merge Checklist

- [ ] `apiVersion` and `kind` match the entity being declared.
- [ ] `metadata.name` is a stable identifier; `metadata.title` is used for the display name.
- [ ] `metadata.namespace` is chosen intentionally; default `default` behavior is understood.
- [ ] `metadata.description` describes concrete functionality without sensitive data.
- [ ] Labels use consistent keys/values with defined conventions.
- [ ] Annotations use keys supported by consumers with properly formatted values.
- [ ] Tags are used strictly as discovery keywords.
- [ ] `spec.owner` and relations reference valid entities.
- [ ] The descriptor is registered as a Catalog location and ingestion succeeds.
- [ ] No tokens, passwords, private keys, or secrets exist in metadata.

## 13. Key Takeaways

In the Software Catalog, `metadata.name` and `metadata.namespace` define **who the entity is**; `title` and `description` help humans understand the entity; `labels` provide a structured taxonomy; and `annotations` connect the entity to other tools and systems. `tags` aid keyword discovery, while Component ownership usually lives in `spec.owner`.

When teams apply consistent metadata conventions, the Software Catalog becomes a reliable source of truth for the developer portal, Software Templates, TechDocs, and DevOps integrations.

## References

- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Register Existing Components](https://backstage.io/docs/features/software-catalog/configuration/)
