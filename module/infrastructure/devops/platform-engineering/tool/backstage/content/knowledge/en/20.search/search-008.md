# Integrating the Permission Framework to Restrict Searchable Content

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Backstage Search indexes and returns results from Catalog, TechDocs, and other sources.
2. Distinguish between indexing filters, query filters, and user-based authorization.
3. Describe the roles of `DocumentCollatorFactory.visibilityPermission` and `IndexableDocument.authorization.resourceRef`.
4. Use `catalog.entity.read` with conditional permissions to display only entities owned by the user.
5. Build policies based on owner, annotations, or content classification rules.
6. Link search documents to Catalog entities so permission policies evaluate access per resource.
7. Test search results via both the frontend and backend API, including direct access cases.
8. Recognize the boundary between hiding search results and protecting content at the API or storage layer.

> **DEVOPS_BACKSTAGE Context:** The developer portal combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and secure deployments. Search helps developers find services, APIs, templates, and documentation. The permission framework adds access context so results match the identity and permissions of the searching user.

## 1. Search and Permissions Solve Two Different Problems

Backstage Search indexes content from multiple sources. The Search backend receives documents from collators, writes them to a search engine, and processes user queries.

Common integrated sources:

- **Software Catalog:** entities such as Component, API, System, Group, and Template.
- **TechDocs:** Markdown documentation pages generated into static websites.
- **Other plugins:** content from internal sources or external systems via custom collators.

A high-level search flow:

```mermaid
flowchart TD
    CATALOG[Software Catalog] --> CC[Catalog collator]
    TECHDOCS[TechDocs] --> TC[TechDocs collator]
    CUSTOM[Internal content] --> XC[Custom collator]
    CC --> INDEX[Search index]
    TC --> INDEX
    XC --> INDEX
    USER[User query] --> AUTH[Permission framework]
    AUTH --> FILTER[Authorized search]
    INDEX --> FILTER
    FILTER --> RESULTS[Visible search results]
```

Search and Permissions have separate responsibilities:

- Search finds documents matching keywords, result types, and filters.
- Permission policies decide which resources a user is allowed to read.
- The Search backend enforces that decision when returning results.
- The frontend displays the result list permitted by the backend.

A keyword-matching query does not mean the user is allowed to read every matching document. Conversely, a document omitted from search results can still be accessed via a direct URL or dedicated API if that endpoint does not enforce authorization.

## 2. Distinguishing Three Types of Filters

This distinction must be clear before configuring search permissions.

| Mechanism | When Applied | Purpose | Is It Authorization? |
| --- | --- | --- | --- |
| Collator filter | During indexing | Selects the set of entities or documents put into the index | No |
| Search query/filter | When a user searches | Narrows results by keywords, type, or attributes | No |
| Permission decision | When the backend processes a query | Determines which documents the user is allowed to see | Yes |

### 2.1. Collator Filter

Example indexing only production Components and APIs:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['Component', 'API']
        spec.lifecycle: production
```

This filter applies to all users and excludes documents from the index set based on configured conditions. It is suitable when an organization does not want certain entity types searchable, but cannot substitute for per-user or per-group privacy.

### 2.2. Search Query and UI Filters

Users can select result types like Catalog or TechDocs, enter keywords, or use frontend-provided filters. These filters only alter the query scope requested by the user.

Do not rely on UI filters to protect data. Users can call the Search API directly or craft different queries using HTTP tools.

### 2.3. Per-User Permissions

The Permission framework can return different decisions for the same document depending on the accessing user's identity. For example:

- Members of the Payments team find entities owned by the Payments team.
- Members of the Commerce team find entities owned by the Commerce team.
- Entities annotated with `company.com/visibility: public` are found by users whose policy permits reading public content.

This is the layer to use when the requirement is restricting searchable content by permissions.

## 3. Permission Framework: Policy, Resource, and Condition

The Permission framework separates two responsibilities:

1. **Policy:** receives a permission request with user info and returns a decision.
2. **Plugin backend:** enforces the decision on resources managed by the plugin.

There are two groups of permissions:

- **Basic permission:** returns ALLOW or DENY for an action not tied to a specific resource.
- **Resource permission:** the decision can depend on the specific resource being read or modified. The policy can return a conditional decision for the plugin to evaluate per resource.

Catalog defines `catalog.entity.read` as a resource permission with resource type `catalog-entity`. When a user is not granted read access to an entity, the entity is treated as nonexistent in the Catalog API and Catalog UI.

Catalog provides commonly used conditions:

| Condition | Purpose |
| --- | --- |
| `isEntityOwner` | Checks whether the user is an owner of the entity |
| `hasAnnotation` | Checks an annotation and its value |
| `isEntityKind` | Checks the entity's kind |
| `hasMetadata` | Checks metadata |
| `hasSpec` | Checks fields in spec |
| `hasLabel` | Checks labels |

Conditions can be combined with `allOf` or `anyOf`. For example, `allOf` requires every condition to be true; `anyOf` requires at least one condition to be true.

## 4. How Search Documents Are Linked to Resources

Search supports two important properties on collators and documents.

### 4.1. Collator visibilityPermission

`DocumentCollatorFactory` has an optional `visibilityPermission` property. This permission controls the visibility of resources linked to documents created by the collator.

```ts
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';

export class InternalRunbookCollator {
  public readonly type = 'internal-runbooks';

  public readonly visibilityPermission = catalogEntityReadPermission;

  // getCollator() returns a stream of search documents
}
```

If the permission is a resource permission, each document must indicate the resource the permission will check.
With a Basic permission, the decision applies globally to the collator's result set; with a ResourcePermission, Search uses each document's resource reference to evaluate access per resource.

### 4.2. Document authorization.resourceRef

A search document can be linked to an entity reference:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import { IndexableDocument } from '@backstage/plugin-search-common';

const document: IndexableDocument = {
  title: 'Payment Service Runbook',
  text: 'Operations and troubleshooting guide for Payment Service.',
  location: '/catalog/default/component/payment-service',
  authorization: {
    resourceRef: stringifyEntityRef(paymentServiceEntity),
  },
};
```

`resourceRef` must point to a valid resource understood by the permission policy. In this example, the document is protected by read permission on the Catalog entity `component:default/payment-service`.

For documents derived from a Catalog entity, use the full entity reference including kind, namespace, and name. For content outside the Catalog, choose a permission and resource model matching the plugin providing the content.

### 4.3. Catalog Collator Built-In Entity Read Integration

By default, the Catalog collator uses `catalogEntityReadPermission` as `visibilityPermission` and sets each document's `authorization.resourceRef` to the corresponding entity reference.

Therefore, when a policy restricts `catalog.entity.read`, Search can enforce that same decision on Catalog results. Users will not see an entity in search if they are not permitted to read that entity.

For custom collators, declare `visibilityPermission` and attach `authorization.resourceRef` consistently. Missing either piece can prevent search documents from being checked against your intended resource policy.

## 5. Preparing the Permission Backend and Identity

Before writing policies, you need:

- Permission backend registered in the backend.
- Permission policy module initialized and used.
- `permission.enabled: true` in configuration.
- Identity resolver supplying user membership/ownership.
- Catalog and Search backends properly registered with plugins/modules.

Configuration example:

```yaml
permission:
  enabled: true
```

The backend needs the Permission plugin and custom policy module. In the new backend system, registration typically looks like:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.start();
```

The module package name above is an example. Use the actual package name generated in your Backstage instance repository.

The identity resolver must map the signed-in user to corresponding User and Group entities. The permission policy can retrieve `ownershipEntityRefs` from `UserInfoService`. If a user lacks an identity or ownership claims, the policy must handle that case explicitly.

## 6. Sample Policy: Only Finding Owned Catalog Entities

Suppose DEVOPS_BACKSTAGE wants to restrict Catalog search results by owner. Users in the Payments team only see entities they own; users in the Commerce team see entities owned by Commerce.

Policy example:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CatalogSearchPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipRefs,
        }),
      );
    }

    return { result: AuthorizeResult.ALLOW };
  }
}
```

Key points:

- `isPermission` narrows the permission type to `catalogEntityReadPermission`.
- `UserInfoService` retrieves ownership claims from the user's credentials.
- `catalogConditions.isEntityOwner` creates a condition based on the entity's owner.
- `createCatalogConditionalDecision` returns a conditional decision for Catalog to evaluate per entity.
- Users without ownership claims will not match the owner condition.

This sample policy focuses on Catalog read permissions to illustrate Search. In real deployments, merge it with the organization's full existing policy; do not let a default ALLOW branch accidentally grant access to other permissions the organization intends to restrict.

## 7. Advanced Policy: Allowing Public Content or Team-Owned Content

A common rule is allowing all users to see entities marked public, while keeping other entities visible only to owners.

Example:

```ts
const ownershipRefs = user
  ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];

return createCatalogConditionalDecision(
  request.permission,
  {
    anyOf: [
      catalogConditions.isEntityOwner({
        claims: ownershipRefs,
      }),
      catalogConditions.hasAnnotation({
        annotation: 'company.com/visibility',
        value: 'public',
      }),
    ],
  },
);
```

A public entity can declare:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: developer-portal
  annotations:
    company.com/visibility: public
spec:
  type: website
  lifecycle: production
  owner: group:platform-engineering
```

Internal entities do not need the public annotation and are only readable if the user has matching ownership claims.

Before using an annotation as a security attribute, control who can edit descriptors and enforce change review workflows. If any contributor can add `visibility: public` on their own, the policy condition will fail to protect content as intended by the organization.

## 8. Using Permissions with a Custom Search Collator

An internal plugin may index runbooks, ADRs, or operational docs. If the content is tied to a Catalog entity, the custom collator can reuse Catalog read permissions.

Document example:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import { IndexableDocument } from '@backstage/plugin-search-common';

const runbookDocument: IndexableDocument = {
  title: 'Payment Service Incident Runbook',
  text: 'Incident response and recovery procedure for Payment Service.',
  location: '/catalog/default/component/payment-service',
  authorization: {
    resourceRef: stringifyEntityRef(paymentServiceEntity),
  },
};
```

The collator factory declares the permission:

```ts
import { Readable } from 'node:stream';
import { catalogEntityReadPermission } from '@backstage/plugin-catalog-common/alpha';
import { DocumentCollatorFactory } from '@backstage/plugin-search-common';

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'internal-runbooks';

  public readonly visibilityPermission = catalogEntityReadPermission;

  async getCollator(): Promise<Readable> {
    return Readable.from([runbookDocument]);
  }
}
```

With this approach, the Catalog entity's owner policy filters runbooks attached to that entity. If a document relates to multiple resources, clearly designate one representative resource or design a dedicated permission rule; do not attach an unrelated reference merely to pass type checks.

If documents follow a distinct permission model, create a matching permission/resource type instead of forcing all content types onto `catalog.entity.read`. For example, compliance docs might require permissions by system, domain, classification, or approved groups.

## 9. TechDocs: Restricting Search Results vs. Reading Documentation

TechDocs has its own collator to index documentation pages. The `TechDocsDocument` type has an optional authorization resource reference field that can link documentation results to a Catalog entity.

For Search to actually enforce permissions on TechDocs results, confirm that the collator in your installed version declares the corresponding `visibilityPermission` and that documents have `authorization.resourceRef` attached. The authorization field on a document is resource-identifying metadata; by itself, it does not create a permission check.

This is useful for limiting search results by entity read permissions. However, distinguish two access paths:

1. **Search API:** returns the result list. The Search backend can filter documents using `visibilityPermission` and `authorization.resourceRef`.
2. **TechDocs backend/storage:** serves HTML, images, CSS, and static site files. Search permissions do not automatically protect these endpoints or storage URLs.

The Backstage Threat Model describes TechDocs as visible to Backstage users by default and notes that restricting sites may relate to Catalog view permissions. This is not equivalent to an independent permission for documentation content. If the requirement is for everyone to find Component metadata while only certain groups can read runbooks, verify the actual protection mechanisms in your deployed TechDocs version. Do not treat hiding search results or hiding frontend tabs as complete access control.

For sensitive documentation:

- Keep storage private; only the TechDocs backend should have permission to read objects.
- Do not generate public URLs or long-lived pre-signed URLs for internal documentation.
- Test TechDocs endpoints directly with an unauthorized user.
- If docs read permissions must be independent of Catalog metadata, place an authorization-enforcing backend/proxy layer in front of file serving, or use a documentation solution with supported access controls.
- Check image paths, attachments, and search indexes, not just `index.html`.

Search permissions align search results with permissions. They do not replace authorization where the underlying content is actually served.

## 10. Indexing, Policy Changes, and Latency

Search collators collect documents on a schedule. Catalog and TechDocs collators have default run schedules that can be tuned to content change frequency.

Operational principles:

- The search index may contain documents the current user is not permitted to see.
- Authorization is applied at query time based on permission policies and resource references.
- Owner or annotation changes must be updated in the Catalog; collators refresh search documents on schedule.
- Policy changes can alter visible results without rebuilding documentation content, provided resource references and permission metadata are already accurate.
- When changing collator type or resource mapping, inspect old indexes and rebuild schedules to avoid leftover documents.

Do not use deleting documents from the index as a substitute for per-user authorization. The index should be shared, while read access is evaluated against the request's identity.

## 11. Testing Permissions and Search

Testing must go through the backend API, not just UI observation.

| User | Entity Owner | Annotation | Expected Result |
| --- | --- | --- | --- |
| Payments member | `group:default/payments` | None | Sees Payments entity |
| Commerce member | `group:default/payments` | None | Does not see Payments entity |
| Any member | `group:default/platform` | `public` | Sees public entity |
| Anonymous | None | None | Does not see internal entity |
| Payments member | `group:default/payments` | None | Sees entity-linked runbook if collator uses same resource permission |

Testing steps:

1. Create at least two users belonging to two different Groups in the Catalog.
2. Create a public entity and internal entities with different owners.
3. Ensure the Catalog collator has indexed the entities.
4. Sign in as each user and search the same keyword.
5. Call the Search backend API directly with each identity and verify results.
6. Call the Catalog API directly to verify denied entities are hidden as expected.
7. Call TechDocs endpoints and static asset URLs with an unauthorized user.
8. Test changing owner, annotations, and permission policies; verify results after Catalog and Search refresh.
9. Check logs to confirm access tokens or sensitive data are not recorded.

### Negative Test Matrix

- Users outside the owner group must not see private entities.
- Users without an identity must not be granted ownership claims.
- The Search API must not return documents denied by policy.
- Changing UI filters or calling APIs directly must not leak documents.
- A document lacking `authorization.resourceRef` must not be assumed protected by a resource permission by default.
- Unprotected content endpoints must be treated as bugs to fix, even if search results are hidden.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Entity hidden even from owner | Identity resolver does not return accurate ownership claims | Check User entity, Group membership, and `UserInfoService` |
| Search still returns private entities | Collator does not declare `visibilityPermission` or document lacks `resourceRef` | Inspect factory and authorization metadata |
| UI hides results but Search API returns them | Filtering done only in frontend | Enforce permissions in backend and test API directly |
| Documents filtered out erroneously | `resourceRef` points to wrong entity or namespace | Use full entity reference and verify target entity |
| Public entity still not searchable | Annotation does not match condition or index not refreshed | Check annotation, policy condition, and collator schedule |
| Owner policy does not work | Group membership not resolved | Check identity resolver and `memberOf` relations |
| Search index lacks new results | Collator hasn't run or index filter excluded documents | Check scheduler, logs, and collator filter |
| TechDocs search result hidden but docs URL still opens | Search permission does not protect TechDocs content endpoints | Protect backend/storage independently and test directly |
| Policy changed but results unchanged | Search document lacks matching resource reference or request hits backend without new policy | Check collator, permission backend, and deployment |
| All content blocked | Policy uses DENY or overly broad condition | Narrow specific permission and audit policy branches |

## 13. Hands-On Exercise: Restricting Search Results by Ownership

**Scenario:** DEVOPS_BACKSTAGE has two teams: `platform-engineering` and `payments`. The portal holds service metadata, APIs, and runbooks. The organization wants everyone to find public documents, while internal documents are visible only to owners.

**Tasks:**

1. Enable the Permission framework and register a custom permission policy.
2. Confirm the identity resolver maps users to Groups accurately.
3. Create two Components with different owners and one Component with annotation `company.com/visibility: public`.
4. Use the `catalog.entity.read` policy with the `isEntityOwner` condition.
5. Extend the policy using `anyOf` to allow public entities.
6. Verify the Catalog collator has `visibilityPermission` and documents have `authorization.resourceRef`.
7. Create a custom collator for runbooks and attach resource references to the owning Component.
8. Search the same keyword as a Payments user, a Platform user, and an unauthorized user.
9. Call the Search API directly to confirm the backend filters results.
10. Call TechDocs endpoints and asset files directly to test actual permission boundaries.
11. Document where additional authorization is needed beyond Search.
12. Propose shared rules for ownership, public annotations, and classification across the portal.

Documentation template:

```markdown
# Search permission design

Permission:
- Name: ...
- Resource type: ...
- Collator type: ...
- visibilityPermission: ...

Resource mapping:
- Search document: ...
- authorization.resourceRef: ...
- Catalog entity: ...

Policy:
- User identity source: ...
- Ownership claims: ...
- Public condition: ...
- Default decision: ...

Validation:
- Owner search result: ...
- Non-owner search result: ...
- Public search result: ...
- Direct Search API result: ...
- Direct Catalog API result: ...
- Direct TechDocs URL result: ...

Security:
- Search index: ...
- TechDocs storage: ...
- Backend authorization: ...
- Audit/logging: ...
```

### Self-Assessment Criteria

- Accurately distinguish collator filters, query filters, and authorization.
- Understand `visibilityPermission` and `authorization.resourceRef`.
- Policy uses accurate ownership claims and Catalog conditions.
- Search backend filters results per user.
- Tested Search API and Catalog API directly.
- Do not treat frontend filters as a security boundary.
- Distinguish search result access from TechDocs content read permissions.
- Have a plan to protect endpoints and storage for sensitive content.

## 14. Connecting to DEVOPS_BACKSTAGE Capabilities

Permission-aware search is part of the portal's self-service experience:

- **Software Catalog:** displays entities strictly according to read permissions and ownership.
- **Ownership metadata:** uses Group membership to decide which documents appear to a user.
- **TechDocs:** searches runbooks and architecture docs by entity, while checking content read permissions in backend/storage.
- **API Catalog:** helps developers discover APIs they are permitted to read.
- **Software Templates:** restricts templates or guide docs by authorized teams.
- **DevOps integration:** controls search results from pipelines, deployments, and internal operational docs.
- **Identity and governance:** standardizes ownership, classification annotations, and policies across plugins.

When collators link each document to an appropriate resource and the backend enforces policies at query time, Search can share a single index while returning results tailored to user identity. For sensitive content, protect both APIs and storage holding the origin content so search permissions and read permissions never drift apart.

## References

Official Backstage documentation:

- [Backstage Search](https://backstage.io/docs/features/search/): Search overview, search engines, and content sources.
- [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): installing Search frontend/backend and registering collators.
- [Search Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collators, filters, and indexing schedules.
- [DocumentCollatorFactory API](https://backstage.io/api/next/interfaces/_backstage_plugin-search-common.DocumentCollatorFactory.html): collator `visibilityPermission`.
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/): policies, resources, rules, and conditional decisions.
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): `catalogConditions`, `createCatalogConditionalDecision`, and `UserInfoService`.
- [Catalog Permissions](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html): `catalog.entity.read` and entity-hiding behavior upon denial.
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): how TechDocs Reader fetches files from backend/storage and storage protection notes.
- [TechDocs access-control discussion](https://github.com/backstage/backstage/issues/34211): discussion on dedicated permission needs for TechDocs content.
