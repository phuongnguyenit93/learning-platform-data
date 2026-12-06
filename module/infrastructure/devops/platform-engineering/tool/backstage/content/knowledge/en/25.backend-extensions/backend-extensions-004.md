# Adding a Processor or Policy for Custom Metadata Rules

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Backend Extensions  
> **Objective:** Build custom metadata rules for the Software Catalog using Catalog Processors and Backstage's policy/validation mechanisms. This lesson guides normalizing annotations and labels, validating metadata per entity kind, emitting relations, registering backend modules, and testing rules before rolling them out across the entire developer portal.

## 1. When Are Custom Metadata Rules Needed?

The Software Catalog provides a common model for Component, API, Resource, System, User, Group, and other entities. A common model helps Backstage plugins understand and connect data. Still, every organization has specific rules, such as:

- Components in the production lifecycle must have a runbook URL.
- Services in the payments domain must have a team-area label.
- Internal APIs must declare a data classification level.
- Components must use annotations under the proper namespace to link to CI/CD.
- Entities created from templates must include audit metadata.
- Certain kinds or Component types are only permitted when required business fields are present.

You should not leave each team to interpret these rules differently. A processor or policy in the Catalog backend enforces them consistently whenever entities are processed, whether data arrives from Git, SCM discovery, providers, or the Catalog registration API.

In DEVOPS_BACKSTAGE, high-quality metadata allows the Software Catalog to represent ownership accurately, Software Templates to generate compliant entities, TechDocs and DevOps plugins to locate the right resources, and platform teams to audit compliance across the portal.

## 2. What Stages Does Catalog Process Entities Through?

Catalog does not expose a newly read descriptor to the API immediately. An entity passes through ingestion, processing, and stitching:

~~~mermaid
flowchart LR
  Source["Git / SCM / Provider"]
  Ingestion["Ingestion<br/>raw entity"]
  Policies["Baseline policies"]
  Pre["preProcessEntity<br/>normalize / enrich"]
  Validate["validateEntityKind<br/>check custom rules"]
  Post["postProcessEntity<br/>relations / child entities"]
  Stitch["Stitching"]
  API["Catalog API"]
  UI["Catalog / TechDocs / plugins"]

  Source --> Ingestion --> Policies --> Pre --> Validate --> Post --> Stitch --> API --> UI
~~~

- **Ingestion:** an entity provider or location processor feeds raw data into Catalog.
- **Policies:** baseline rules for entity shape and validity are applied.
- **Processing:** Catalog Processors normalize, validate, parse, and may emit relations or child entities.
- **Stitching:** processed entity data, relations, and error states are merged into the final result.
- **Catalog API:** serves finished entities to the Backstage UI and plugins.

An entity does not appear in the Catalog API until processing and stitching complete. Consequently, introducing a new rule can put existing entities into a processing error state if their current metadata does not satisfy the rule.

## 3. Choosing the Right Extension Mechanism

Backstage provides several metadata-related extension points. Choose according to the type of rule being enforced:

| Requirement | Suitable mechanism | Scope |
| --- | --- | --- |
| Fill in missing annotations or labels | CatalogProcessor.preProcessEntity | Entity normalization/enrichment |
| Require fields based on kind or spec.type | CatalogProcessor.validateEntityKind | Per-entity business rules |
| Emit relations or child entities | CatalogProcessor.postProcessEntity | Graph and derived data |
| Adjust envelope field formats like metadata.name | catalogModelExtensionPoint.setFieldValidators | Catalog-wide field format validation |
| Declare a baseline EntityPolicy | EntityPolicy with CatalogBuilder in legacy backend | Policy applied to incoming entities |
| Restrict which kinds may be ingested | catalog.rules | Kind allow-list |
| Control who can read/delete/edit entities | Permission policy | Request/API authorization |
| Describe custom kinds, schemas, and relations declaratively | Catalog model layers | Declarative model; currently Alpha |

In the New Backend System, the standard way to add business metadata rules is to build a Catalog Processor and register it with catalogProcessingExtensionPoint. If you need to change validators for base fields, use catalogModelExtensionPoint. Neither extension point provides an addEntityPolicy method; CatalogBuilder.addEntityPolicy() belongs to the legacy backend's CatalogBuilder configuration.

## 4. Distinguishing EntityPolicy, CatalogProcessor, and PermissionPolicy

These three names contain "policy" or "processor" yet address different concerns:

| Component | Question answered | Example |
| --- | --- | --- |
| EntityPolicy | Does the entity meet baseline shape/validation rules upon entering Catalog? | Normalize namespace or reject malformed metadata |
| CatalogProcessor | What data needs normalizing, validating, or enriching during entity processing? | Production Components must have a runbook |
| PermissionPolicy | Is the current user allowed to perform an action on the entity? | Only owners may delete a Component |
| catalog.rules | Which kinds is Catalog permitted to ingest? | Allow Component, API, Template |

EntityPolicy is not a user authorization mechanism. PermissionPolicy is not the place to validate catalog-info.yaml structure. Do not substitute one policy type for another.

## 5. Designing Metadata Around Organizational Conventions

Before writing a processor, decide which fields belong in annotations, labels, or spec:

| Location | Purpose | Example |
| --- | --- | --- |
| metadata.annotations | Links to plugins, external systems, or integration info | Runbook URL, dashboard URL, CI project key |
| metadata.labels | Classification and entity filtering | Team area, data tier, criticality |
| spec | Business attributes of the kind | Type, lifecycle, owner, system |
| metadata.links | Links displayed directly to users | Runbook, architecture doc, migration guide |

Component example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API handling payment transactions
  annotations:
    company.com/runbook-url: https://docs.example.com/payments/runbook
    company.com/data-classification: confidential
  labels:
    company.com/team-area: payments
    company.com/criticality: tier-1
  links:
    - url: https://docs.example.com/payments/runbook
      title: Operations runbook
      type: runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

Key principles:

- Use your organization's domain prefix for custom annotations and labels, e.g., company.com/....
- Do not use the backstage.io prefix for organization-defined fields; that prefix is reserved for Backstage.
- Annotations are typically used by plugins or integrations that need to read specific values.
- Labels are well suited for categorization, filtering, and querying.
- Keep spec.owner as the authoritative ownership relation; do not overwrite owner by guessing from repository names.
- Never store tokens, secrets, personal information, or sensitive data in annotations/labels.
- Add custom fields to spec only when they are genuine domain properties with clear consumer conventions.

Backstage allows custom annotations and labels. Always namespace them to avoid colliding with future plugins or model updates.

## 6. Understanding CatalogProcessor Stages

CatalogProcessor offers several optional methods. The three most commonly used are:

| Method | Timing | Responsibility |
| --- | --- | --- |
| preProcessEntity | After ingestion, before validation | Normalize or enrich metadata |
| validateEntityKind | After pre-processing and basic validation | Recognize kind and enforce custom rules |
| postProcessEntity | After entity is valid | Emit relations, metadata, or child entities |

Other methods:

- getProcessorName() returns a unique name; this method is required.
- getPriority() adjusts processor ordering; default is 20, lower numbers run earlier.
- readLocation() reads a custom location type. This is not the default choice for enforcing metadata rules.

Catalog invokes processors across its processing loop. Each processor runs on every entity for the stages it implements; therefore, check the kind early and return the entity untouched if it does not apply.

## 7. Scaffolding a Backend Module for a Catalog Processor

The Backstage CLI provides a template for creating a processor module:

~~~bash
yarn new --select catalog-processor-module
~~~

Example package structure:

~~~text
plugins/
└── catalog-backend-module-metadata-rules/
    ├── package.json
    └── src/
        ├── index.ts
        ├── module.ts
        └── processor/
            ├── ComponentMetadataProcessor.ts
            └── ComponentMetadataProcessor.test.ts
~~~

The module attaches to the catalog plugin. It depends on the extension point provided by the Catalog plugin and registers the processor.

Isolating rules into a module gives metadata governance its own package, tests, and versioning. Other modules can extend Catalog without directly editing the Catalog backend codebase.

## 8. Normalizing Metadata with preProcessEntity

The following example automatically adds the company.com/team-area label derived from the Component name if the label is not already declared. If the descriptor already defines a value, the processor preserves it so owners can override the default rule.

~~~typescript
import type { Entity } from '@backstage/catalog-model';
import type { CatalogProcessor } from '@backstage/plugin-catalog-node';

const TEAM_AREA_LABEL = 'company.com/team-area';

export class ComponentMetadataProcessor implements CatalogProcessor {
  getProcessorName(): string {
    return 'ComponentMetadataProcessor';
  }

  async preProcessEntity(entity: Entity): Promise<Entity> {
    if (entity.kind !== 'Component') {
      return entity;
    }

    if (entity.metadata.labels?.[TEAM_AREA_LABEL]) {
      return entity;
    }

    const teamArea = entity.metadata.name.split('-')[0];

    if (!teamArea) {
      return entity;
    }

    return {
      ...entity,
      metadata: {
        ...entity.metadata,
        labels: {
          ...entity.metadata.labels,
          [TEAM_AREA_LABEL]: teamArea,
        },
      },
    };
  }
}
~~~

For example, payments-checkout-api receives the label company.com/team-area: payments.

Points to maintain:

- Check kind before processing.
- Populate a field only when it does not yet have a value.
- Preserve existing labels/annotations using object spread.
- Do not modify kind, apiVersion, metadata.namespace, or metadata.name.
- Logic must be idempotent: running repeatedly must not continuously mutate metadata.
- Only infer values from naming conventions if those conventions are agreed upon across the organization.

## 9. Checking Business Rules with validateEntityKind

Suppose the organization requires every Component in the production lifecycle to have an HTTPS runbook. This is a rule specific to DEVOPS_BACKSTAGE, not a universal Backstage schema requirement.

This method can be added to the same processor:

~~~typescript
async validateEntityKind(entity: Entity): Promise<boolean> {
  if (entity.kind !== 'Component') {
    return false;
  }

  if (entity.spec?.lifecycle === 'production') {
    const runbookUrl =
      entity.metadata.annotations?.['company.com/runbook-url'];

    if (!runbookUrl) {
      throw new Error(
        'Production Components must define company.com/runbook-url',
      );
    }

    let parsedUrl: URL;

    try {
      parsedUrl = new URL(runbookUrl);
    } catch {
      throw new Error(
        'company.com/runbook-url must be a valid URL',
      );
    }

    if (parsedUrl.protocol !== 'https:') {
      throw new Error(
        'company.com/runbook-url must use HTTPS',
      );
    }
  }

  return true;
}
~~~

Meaning of return values:

- true: the processor recognizes this kind and the entity passes its rules.
- false: the processor does not handle this kind, leaving validation to other processors.
- Throw error: the processor recognizes the entity, but the entity violates a rule.

Do not return false when a Component lacks a runbook. Returning false means the processor does not recognize the entity, not that the entity is rejected. Throw an error so Catalog records a processing error.

## 10. Adding Relations with postProcessEntity

If the organization wants to model custom relationships, a processor can emit relations after the entity is valid. For example, a Component declares spec.maintainer to indicate the Group responsible for maintaining the service, separate from spec.owner.

~~~typescript
import {
  getCompoundEntityRef,
  parseEntityRef,
} from '@backstage/catalog-model';
import {
  processingResult,
  type CatalogProcessor,
  type CatalogProcessorEmit,
} from '@backstage/plugin-catalog-node';
import type { Entity } from '@backstage/catalog-model';
import type { LocationSpec } from '@backstage/plugin-catalog-common';

export class MaintainerRelationProcessor implements CatalogProcessor {
  getProcessorName(): string {
    return 'MaintainerRelationProcessor';
  }

  async postProcessEntity(
    entity: Entity,
    _location: LocationSpec,
    emit: CatalogProcessorEmit,
  ): Promise<Entity> {
    if (entity.kind !== 'Component') {
      return entity;
    }

    const maintainer = entity.spec?.maintainer;

    if (typeof maintainer === 'string') {
      emit(
        processingResult.relation({
          source: getCompoundEntityRef(entity),
          type: 'maintainedBy',
          target: parseEntityRef(maintainer, {
            defaultKind: 'Group',
            defaultNamespace: 'default',
          }),
        }),
      );
    }

    return entity;
  }
}
~~~

A relation is a directed edge from source to target. If the target Group does not exist yet, the relation becomes a dangling relation; verify entity references and synchronize Users/Groups beforehand or concurrently.

Custom relations do not automatically generate inverse relations. If the Catalog graph needs both directions, declare relation pairs in the corresponding Catalog model layer. Model layers are currently an Alpha feature, so check the API version before using them.

## 11. Registering the Processor with the New Backend System

Create a module for the Catalog plugin:

~~~typescript
import {
  createBackendModule,
} from '@backstage/backend-plugin-api';

import {
  catalogProcessingExtensionPoint,
} from '@backstage/plugin-catalog-node';

import {
  ComponentMetadataProcessor,
} from './processor/ComponentMetadataProcessor';

export const catalogModuleMetadataRules = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'metadata-rules',

  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },

      async init({ catalog }) {
        catalog.addProcessor(
          new ComponentMetadataProcessor(),
        );
      },
    });
  },
});
~~~

Register both the Catalog backend and the module in the backend entrypoint:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));

backend.add(
  import('@internal/plugin-catalog-backend-module-metadata-rules'),
);

backend.start();
~~~

Key points:

- pluginId: 'catalog' identifies the plugin being extended.
- moduleId must be unique within the Catalog plugin.
- The module depends on catalogProcessingExtensionPoint.
- catalog.addProcessor() registers the processor into the processing chain.
- The backend must install both the Catalog plugin and the custom module.

In the New Backend System, modules extend plugins through extension points. Do not directly import internal Catalog backend implementations to modify the processing loop manually.

## 12. Adjusting Processor Ordering and Status

Processors default to priority 20. Lower numbers execute earlier. This is useful when processor B needs to read an annotation added by processor A.

Example configuration:

~~~yaml
catalog:
  processorOptions:
    ComponentMetadataProcessor:
      disabled: false
      priority: 15
~~~

disabled allows toggling the processor via config; priority adjusts execution order. The key name must match the processor's getProcessorName() result.

All processors still run on the same Catalog processing loop. catalog.processingInterval governs the entity processing cycle; there is no per-processor frequency. Before changing priorities, map dependencies between processors and verify actual ordering when multiple modules are active.

## 13. EntityPolicy and CatalogBuilder in the Legacy Backend

EntityPolicy is an abstraction for validating or transforming an entity as it enters Catalog. The interface defines:

~~~typescript
type EntityPolicy = {
  enforce(entity: Entity): Promise<Entity | undefined>;
};
~~~

A policy can return the original entity, return a transformed entity, or throw an error to reject the entity. Returning undefined indicates the policy does not handle that entity.

In the legacy backend using CatalogBuilder, policies can be added with:

~~~typescript
const builder = await CatalogBuilder.create(env);

builder.addEntityPolicy(
  new RequireProductionRunbookPolicy(),
);
~~~

addEntityPolicy() appends a policy to the existing set. replaceEntityPolicies() replaces the entire default policy set; this is high risk because it can remove foundational Catalog checks.

In the New Backend System, Catalog's public extension points provide catalogProcessingExtensionPoint for adding processors and catalogModelExtensionPoint for configuring model/field validators. Neither extension point includes an addEntityPolicy method. Therefore, if you are on the New Backend System and need custom per-entity rules, implement them using CatalogProcessor.validateEntityKind. Use CatalogBuilder.addEntityPolicy() only when the application still relies on the legacy CatalogBuilder architecture and the corresponding API is supported by your project's version.

## 14. Adjusting Field Formats with catalogModelExtensionPoint

Some rules belong not to Component business logic, but to the general format of the entity envelope—for example, character restrictions on metadata.name. In the New Backend System, field validators can be configured via catalogModelExtensionPoint.

Example:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  catalogModelExtensionPoint,
} from '@backstage/plugin-catalog-node/alpha';

export const catalogNameFormatModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'name-format',

  register(env) {
    env.registerInit({
      deps: {
        catalogModel: catalogModelExtensionPoint,
      },

      async init({ catalogModel }) {
        catalogModel.setFieldValidators({
          isValidEntityName(value) {
            return (
              typeof value === 'string' &&
              value.length >= 1 &&
              value.length <= 63 &&
              /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value)
            );
          },
        });
      },
    });
  },
});
~~~

This illustrates a rule restricting entity names to lowercase letters, numbers, and hyphens. It affects the shared field format, not just Components.

Changing validators can render existing entities invalid and prevent updates. Before enabling a rule:

1. Check whether all existing entities satisfy the new format.
2. List the entities that will be affected.
3. Fix source data before deploying the validator.
4. Run tests with representative and edge-case data.
5. Roll out environment by environment and monitor processing errors.

Do not use field validators to enforce rules like "production Components must have a runbook"; that is a kind-specific business check suited for a processor.

## 15. Distinguishing catalog.rules from Metadata Validation

catalog.rules specifies which kinds are allowed to be ingested. Example:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
        - User
        - Group
~~~

By default, Catalog permits only a basic set of kinds such as Component, API, and Location. When you want to ingest other kinds, declare appropriate rules.

catalog.rules does not check which annotations are required, whether URLs use HTTPS, or whether labels follow a taxonomy. Those rules require appropriate processors, schemas, or policies.

Do not broaden the allow-list merely to bypass metadata errors. Permitting a kind to be ingested and validating an entity of that kind are two separate steps.

## 16. When Are Custom Kinds or Catalog Model Layers Needed?

If you only need extra metadata on a Component, prefer annotations, labels, or a clearly documented spec field. Do not create a new kind just to avoid writing a small processor.

When you truly need a distinct concept—such as Technology, DataProduct, or DeploymentEnvironment—clarify:

- Does the kind have its own schema and a clear owner?
- Which plugins need to read that kind?
- How are entity references and namespaces structured?
- Which relations connect the new kind to Components, Resources, or Systems?
- Do existing plugins understand the new kind?

Catalog model layers allow declaring kinds, JSON Schemas, relation pairs, annotations, and labels declaratively. This is an Alpha feature using exports from /alpha. If no model source is registered, Catalog continues behaving according to the built-in model.

Once a model source is registered, the model-driven processor may replace the built-in kinds processor. Ensure your model layer includes the default model or uses Backstage-provided helpers to layer onto the default model. Never register an empty model source that causes built-in kinds to vanish from validation.

## 17. Avoid Calling External Systems on Every Processing Cycle

Processors are invoked repeatedly for every entity on every processing cycle. A slow HTTP call to HR, SCM, or a CMDB can stall the entire Catalog processing loop.

Practical rules:

- If data is already in the entity or descriptor, use preProcessEntity.
- If structural validation is needed, use validateEntityKind.
- If emitting relations from existing data, use postProcessEntity.
- If syncing data from an external system on a schedule/webhook, prefer an Entity Provider.
- Call external APIs from a processor only when a provider cannot be used and explicit caching/ETag, timeouts, and backoff are in place.

CatalogProcessorCache allows caching data across processing runs of the same entity. When using the cache, include a version in the cache key to avoid reading stale data after changing cache formats. Caching does not replace source synchronization and must not mask critical validation errors.

## 18. Understanding Processing Errors and Impact on Existing Entities

If a processor throws an error during validation, Catalog records a processing error on the entity. The entity is not updated to a new valid revision until the error is fixed.

When an entity was previously processed successfully, a new processing error does not overwrite the last error-free state with broken data. This prevents Catalog from publishing invalid metadata as if it were valid while still surfacing the problem to operators.

Guidelines:

- Do not catch all errors and return the entity unchanged if the rule is mandatory.
- Do not turn transient source failures into fake valid metadata.
- Do not delete entities from a processor; processors do not directly delete entities.
- If a processor stops emitting a child entity, that child may become an orphan and be handled according to orphanStrategy.
- Monitor processing error events and error status on entity pages.

If a new rule is stricter than existing data, clean up descriptors beforehand or roll out in stages. Enabling a strict rule across the whole Catalog at once can trigger widespread processing errors simultaneously.

## 19. Testing Processors and Policies

Testing should focus on valid data, invalid data, and idempotency across repeated runs:

| Case | Expected outcome |
| --- | --- |
| Non-Component entity | Processor returns unchanged or false in validation |
| Component already has team-area label | Declared value is preserved |
| Component missing label with compliant name | Processor adds the label |
| Production Component with HTTPS runbook | Validation succeeds |
| Production Component missing runbook | Validation throws error |
| Runbook uses HTTP or invalid URL | Validation throws error |
| Staging Component missing runbook | Production-only rule is not applied |
| Entity processed multiple times | Metadata does not oscillate or duplicate |
| Relation points to existing Group | Relation appears in the Catalog graph |
| Relation points to nonexistent Group | Dangling relation detected during tests |

Unit test example:

~~~typescript
import type { Entity } from '@backstage/catalog-model';
import { describe, expect, it } from '@jest/globals';

import { ComponentMetadataProcessor } from './ComponentMetadataProcessor';

describe('ComponentMetadataProcessor', () => {
  const processor = new ComponentMetadataProcessor();

  it('adds a team area label when missing', async () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payments-checkout-api',
      },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'group:default/payments',
      },
    } as Entity;

    const result = await processor.preProcessEntity(entity);

    expect(result.metadata.labels?.['company.com/team-area'])
      .toBe('payments');
  });

  it('preserves an explicitly declared label', async () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payments-checkout-api',
        labels: {
          'company.com/team-area': 'commerce-platform',
        },
      },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'group:default/payments',
      },
    } as Entity;

    const result = await processor.preProcessEntity(entity);

    expect(result.metadata.labels?.['company.com/team-area'])
      .toBe('commerce-platform');
  });
});
~~~

In real tests, type fixtures with Entity or project fixture helpers so TypeScript validates the complete shape. Add tests for validateEntityKind, module registration, and the post-processing entity output in Catalog.

## 20. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Processor does not run | Module not added to backend | Check backend.add(...) and package entrypoint |
| Processor is not called | Wrong pluginId or extension point | Use pluginId: catalog and catalogProcessingExtensionPoint |
| Entity enters processing error | Rule throws error or entity is invalid | Read the error on the entity and inspect the descriptor |
| Label gets overwritten | Processor does not check for existing value | Add only if label is absent |
| Metadata duplicates or mutates repeatedly | Logic is not idempotent | Produce deterministic output and avoid repeated appends |
| External API slows down Catalog | Processor calls remote API per entity | Move to a provider or use caching/ETag |
| Custom policy not applied | Running New Backend System with legacy CatalogBuilder code | Register processor via current extension point |
| All entities fail after changing name validator | New field validator rejects existing entities | Audit and normalize data before rollout |
| New kind not ingested | catalog.rules does not allow the kind | Expand allow-list in a controlled manner |
| Permission policy cannot alter metadata | Wrong mechanism used | Use Catalog Processor or validator |
| Inverse relation not shown | Relation pair/model layer not declared | Add relation pair if inverse relation is needed |
| Child entity becomes orphan | Processor stopped emitting child entity | Check emit logic and orphanStrategy |
| Processors run in wrong order | Priority or module registration order mismatch | Check getPriority() and catalog.processorOptions |

## 21. Hands-on Practice: Enforcing a Metadata Policy for Payments API

### Scenario

The platform team requires every production Component to have an HTTPS runbook, and every Component to carry a team-area label so DevOps plugins can filter by team.

### Step 1 — Define the rules

- Production Components must define company.com/runbook-url.
- The runbook URL must use HTTPS.
- Components lacking company.com/team-area get it populated from the entity name.
- If the descriptor already specifies team-area, preserve it.
- spec.owner remains the primary ownership source.

### Step 2 — Prepare the descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-checkout-api
  annotations:
    company.com/runbook-url: https://docs.example.com/payments/runbook
  labels:
    company.com/criticality: tier-1
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

### Step 3 — Create and register the processor

- Scaffold the package with yarn new --select catalog-processor-module.
- Implement preProcessEntity to populate team-area.
- Implement validateEntityKind to validate the production runbook.
- Register the processor inside a module with pluginId: catalog.
- Add the module to the backend entrypoint.

### Step 4 — Test

- A production descriptor with an HTTPS runbook must process successfully.
- Remove the runbook annotation to verify validation fails.
- Change the URL to HTTP to verify validation fails.
- Change lifecycle to staging to verify the production-only rule does not apply.
- Specify an explicit team-area different from the inferred value to verify the processor does not overwrite it.
- Re-run processing to verify metadata stability.

### Step 5 — Roll out

- Audit existing production Components.
- Add runbook URLs in repositories before enabling the rule.
- Deploy the module to a staging environment.
- Monitor processing errors and entity statuses.
- Expand rollout once existing data complies with the rule.

## 22. Pre-Production Checklist for Metadata Rules

- [ ] Rule has a clear owner and purpose.
- [ ] Correct mechanism chosen among processor, EntityPolicy, field validator, Catalog rule, and PermissionPolicy.
- [ ] Custom annotations/labels use the organization's domain prefix.
- [ ] backstage.io prefix is not used for custom metadata.
- [ ] No secrets or PII are stored in annotations/labels.
- [ ] preProcessEntity enriches only when needed and preserves owner-declared values.
- [ ] validateEntityKind returns false for unhandled kinds and throws when an entity violates a rule.
- [ ] postProcessEntity emits relations/child entities only with valid identifiers.
- [ ] Processor does not alter entity identity fields.
- [ ] Processor logic is idempotent.
- [ ] No slow external API calls on every processing cycle.
- [ ] Providers are used when external data needs scheduled or event-driven sync.
- [ ] Processor is registered through the proper module and extension point.
- [ ] getProcessorName() is stable and unique.
- [ ] Priorities are verified if processors depend on one another.
- [ ] Default EntityPolicies are not replaced without justification and thorough testing.
- [ ] Field validators are rolled out only after auditing existing entities.
- [ ] catalog.rules is used solely for controlling the kind allow-list.
- [ ] Unit tests cover valid/invalid entities and pre-declared metadata values.
- [ ] Integration tests verify Catalog API results and processing status.
- [ ] Dashboards/alerts monitor processing errors after rollout.
- [ ] Remediation plan exists if new rules invalidate existing entities.

## References

- [Backstage — Custom Processors](https://backstage.io/docs/next/features/software-catalog/external-integrations/processors/): processor lifecycle, preProcessEntity, validateEntityKind, postProcessEntity, priority, and caching.
- [Backstage — Extending the Model](https://backstage.io/docs/features/software-catalog/extending-the-model/): annotations, labels, relations, field validators, and extending the entity model.
- [Backstage — Catalog Configuration](https://backstage.io/docs/next/features/software-catalog/configuration/): processor options, priority, and catalog.rules.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend modules and extension points.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, processing errors, and orphaning.
- [Backstage API — EntityPolicy](https://backstage.io/api/stable/types/_backstage_catalog-model.index.EntityPolicy.html): enforce(entity) contract.
- [Backstage — Catalog Model Layers](https://backstage.io/docs/next/features/software-catalog/catalog-model-layers/): schema-based model and relation pairs (Alpha).

> **Version note:** Primary examples use the New Backend System and Catalog Processor modules. catalogModelExtensionPoint is currently imported from /alpha; Catalog model layers are also Alpha. EntityPolicy/CatalogBuilder.addEntityPolicy() is presented in the context of the legacy backend; verify package APIs in your lockfile before applying.
