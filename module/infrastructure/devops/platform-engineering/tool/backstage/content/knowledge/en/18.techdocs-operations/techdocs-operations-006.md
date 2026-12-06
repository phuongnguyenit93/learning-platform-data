# Controlling Documentation Access at the Backend and Storage Layer

## Learning Objectives

After completing this lesson, you will be able to:

- Distinguish authentication from authorization when users read TechDocs.
- Explain why TechDocs shows documentation to all signed-in Backstage users by default.
- Use Catalog entity read permissions to restrict documentation viewing by owner or group.
- Distinguish permissions to read source repositories, read generated sites, and publish sites.
- Design the TechDocs backend as the sole intermediary accessing storage.
- Grant least-privilege permissions for the CI publisher and TechDocs backend on S3 or equivalent object storage.
- Protect the local filesystem, SCM credentials, cache, and search index.
- Test access permissions across multiple identities and check direct-access paths.

## 1. Why Does TechDocs Need Its Own Access Policy?

TechDocs stores technical documentation as Markdown in repositories and generates static websites rendered inside Backstage. Many documents may contain information intended only for specific teams: internal network diagrams, incident response procedures, data recovery guides, integration configurations, or production environment details.

When a Component is registered in the Software Catalog, TechDocs Reader can locate and display that Component's site. In the default configuration, TechDocs documentation is visible to all Backstage users. Simply being signed in does not mean a user is automatically permitted to read every document under the organization's security policy.

Backstage allows restricting TechDocs viewing access by configuring view permissions for the Catalog. At the same time, operators must protect where generated files are stored so users cannot bypass Backstage and access object storage directly. These are two control layers with distinct responsibilities. [Backstage Threat Model](https://backstage.io/docs/next/overview/threat-model/)

In the **DEVOPS_BACKSTAGE** module, documentation access must be treated as part of ownership and developer portal governance. The goal is ensuring the right people read the documentation they need, while CI/CD and the backend hold only the credentials required for their roles.

## 2. Distinguishing Authentication and Authorization

These two concepts are often conflated:

| Concept | Question | Example in TechDocs |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | A user signs in via OIDC and is mapped to `user:default/alice` |
| **Authorization** | What is that identity allowed to do? | Alice may only read documentation for Components owned by her group |

Authentication is performed by an Auth plugin or a properly configured authenticating proxy. Upon sign-in, Backstage must map the external identity to a `User` entity in the Catalog. `Group` membership data is used to determine ownership.

Authorization is handled by the Permission Framework. A permission policy receives an identity and the permission being checked, then decides to allow, deny, or return conditions that must be satisfied. Backend plugins are responsible for enforcing that decision. [Authentication](https://backstage.io/docs/auth/) · [Permissions Overview](https://backstage.io/docs/permissions/overview/)

### 2.1. Permission Check Flow When Reading TechDocs

~~~mermaid
flowchart TD
    U[Developer] --> AUTH[Backstage sign-in]
    AUTH --> ID[User identity + group claims]
    ID --> READER[TechDocs Reader]
    READER --> CAT[Catalog entity lookup]
    CAT --> POLICY[Permission Policy]
    POLICY -->|Allowed| TD[techdocs-backend]
    POLICY -->|Denied| DENY[Access denied / entity unavailable]
    TD --> STORE[(Private TechDocs storage)]
    STORE --> TD
    TD --> READER
    READER --> U
~~~

This flow represents two decisions:

1. Backstage determines identity and checks whether the user is permitted to view the Catalog entity.
2. TechDocs backend fetches site files from storage using the backend's credentials.

The backend's storage credentials are not user identities. The backend acts as a service account with file-reading rights; the Permission Framework decides which users can view the entity and its corresponding documentation in the portal.

## 3. Default Model and Limitations to Understand

TechDocs has two common build modes:

- **Basic/local builder:** TechDocs backend builds documentation on demand and stores the site on the filesystem or configured publisher.
- **Recommended/external builder:** CI/CD builds the site and publishes to object storage; TechDocs backend only reads the site to serve the Reader.

Regardless of mode, all Backstage users can view TechDocs documentation by default. The Backstage Threat Model states clearly that viewing access to TechDocs sites can be restricted by configuring view permissions for the Catalog.

This has an important consequence: Catalog entity read permission is the control layer used by TechDocs documentation. If an organization wants everyone to see Component metadata while only certain groups can read TechDocs content, evaluate the granularity of the policy. Restricting `catalog.entity.read` alone may cause the entity to disappear from the Catalog entirely for unauthorized users, rather than hiding only the TechDocs tab.

When security requirements demand separating metadata visibility from documentation visibility, design additional authorization in the TechDocs backend or a dedicated service layer checking per-entity permissions. Never assume hiding a tab in the frontend secures the API.

## 4. Using Catalog Entity Read Permission to Restrict Documentation

The Catalog provides the `catalog.entity.read` resource permission, exported as `catalogEntityReadPermission` from the alpha entry point of the Catalog common package. This permission controls reading one or more entities. When a request is unauthorized, the entity may appear as non-existent in frontend and API responses.

You can start with a simple rule: users can read an entity only if they are the owner or a member of the owner Group. For example, Component `orders-api` has:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

Users belonging to Group `payments-platform` can be granted read access to the entity under an ownership rule. Users outside this group will not be able to view the entity under that policy.

### 4.1. Example Owner-Based Permission Policy

The snippet below illustrates handling `catalog.entity.read` in a Permission Policy. Catalog permission/rule APIs are in alpha, so check against your installed Backstage package versions.

~~~ts
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  catalogEntityReadPermission,
} from '@backstage/plugin-catalog-common/alpha';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { UserInfoService } from '@backstage/backend-plugin-api';

export class CatalogReadPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ) {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const ownershipEntityRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    // Combine the organization's remaining permission rules here.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

`ownershipEntityRefs` may contain `User` and `Group` references that Backstage uses to determine ownership. The `isEntityOwner` rule matches these references against the entity's `spec.owner` field.

This is an illustrative snippet for the Catalog read branch, not a complete production-ready policy. A real policy must explicitly define read permissions for other resources such as search, TechDocs actions, and related plugins. Avoid a broad default `ALLOW` branch if the goal is deny-by-default.

### 4.2. Access Control by Documentation Group

If documentation is partitioned across multiple teams, ownership or custom permission rules can express conditions:

| Documentation type | Suggested condition |
| --- | --- |
| Shared internal documentation | Allow all internal employee groups |
| Service-specific documentation | Allow owner Group and related operations teams |
| Sensitive production documentation | Allow only designated SRE/Platform groups |
| Security-only documentation | Allow only the Security Group |

If a Component's business owner does not match the groups allowed to read its documentation, do not alter `spec.owner` merely to repurpose it as an ACL. Create a custom permission rule or dedicated backend authorization to match authorized groups against user identities.

### 4.3. Synchronizing Users and Groups

Owner-based policies are only as accurate as identity data. Verify:

- The sign-in resolver maps users to the right `User` entity.
- `Group` memberships are ingested from an authoritative organizational source.
- User tokens and `UserInfoService` return the expected ownership references.
- Users removed from a `Group` lose access once identity data updates.
- Users cannot arbitrarily register fake `User`/`Group` entities if the Catalog serves as the organizational directory.

If `Group` membership is out of sync, legitimate users may be denied or former group members may retain unintended access.

## 5. TechDocs Backend as the Intermediary Layer Accessing Storage

TechDocs Reader sends requests to `techdocs-backend` with the entity reference and page path. The backend retrieves HTML, CSS, images, and metadata from the publisher/storage and returns content to the Reader.

Recommended architecture:

~~~mermaid
flowchart LR
    CI[CI/CD publisher] -->|Write credential| S[(Private object storage)]
    Reader[TechDocs Reader] -->|Backstage identity| API[techdocs-backend]
    API -->|Read credential| S
    API --> Reader
    Catalog[Catalog + Permission Policy] --> Reader
    Catalog --> API
~~~

Keep buckets/containers private and allow only TechDocs backend to read files when serving the Reader. Never issue storage credentials to browsers and never enable public-read on a bucket just to make TechDocs display.

If the Reader accesses public object storage URLs directly, users can bypass Backstage's Permission Framework by calling those URLs. In that case, Catalog policies no longer protect the content.

### 5.1. Separating Component Permissions

| Component | Required permissions in external builder model |
| --- | --- |
| Developer using Reader | Call Backstage APIs with authenticated identity |
| Catalog/Permission backend | Read entities and evaluate policies |
| TechDocs backend | Read objects and metadata from storage |
| CI/CD publisher | Write new sites and clean up old objects on republish |
| Storage administrator | Manage buckets, policies, lifecycle, and auditing |

With `builder: external`, TechDocs backend needs no publish permissions. CI/CD needs no read access across all documentation if the pipeline only publishes sites for entities it owns.

With `builder: local`, TechDocs backend both builds and publishes sites, so its credentials require publisher write access as well. This difference must be accounted for when migrating from Basic to Recommended deployments.

## 6. Configuring Private Storage and Least-Privilege Permissions

### 6.1. AWS S3

Create a dedicated bucket for TechDocs, enable Block Public Access, and configure a bucket policy allowing only the required IAM roles. Backstage configuration example:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
~~~

Never hardcode access keys or secret keys in Git. Prefer IAM roles/workload identities in deployment environments such as EKS, ECS, or EC2. [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)

### 6.2. Separating Read and Write IAM Policies

According to the TechDocs S3 guide, minimum permissions to read sites include:

- `s3:ListBucket` on the bucket.
- `s3:GetObject` on objects in the bucket.

Minimum permissions to publish sites include:

- `s3:ListBucket` on the bucket.
- `s3:PutObject` on objects.
- `s3:DeleteObject` and `s3:DeleteObjectVersion` to delete stale content on republish.

Read policy for TechDocs backend:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::techdocs-private"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::techdocs-private/*"
    }
  ]
}
~~~

Write policy for CI publisher:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::techdocs-private"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:DeleteObjectVersion"
      ],
      "Resource": "arn:aws:s3:::techdocs-private/*"
    }
  ]
}
~~~

These are sample policies illustrating action scope. For production deployments, replace the bucket name, add environment/organization conditions, and check requirements for your exact publisher/version. `s3:PutObjectAcl` is only needed for certain legacy object migration flows and should not be included by default if the pipeline does not run migrations.

### 6.3. Google Cloud Storage and Azure Blob Storage

The same principles apply to GCS and Azure:

- Use private buckets/containers.
- Use a service account or workload identity for TechDocs backend.
- Use a separate identity for the CI publisher.
- The external-builder backend only needs object and metadata read permissions.
- CI needs object creation and update/delete permissions for publishing.

The TechDocs GCS configuration guide describes service accounts and custom roles; the Azure guide describes `Storage Blob Data Reader` for read-only external publishers/backends and write-capable roles when publishing is required. Select the narrowest role matching your provider and actual workflow.

### 6.4. Local Filesystem Publisher

If using `publisher.type: local`, sites are stored on the TechDocs backend's filesystem. Operators must:

- Restrict read/write permissions on the publish directory to the OS user running Backstage.
- Never serve the publish directory directly as a public static web root.
- Use an appropriate persistent volume if the backend runs in containers or across multiple replicas.
- Protect backups and snapshots containing generated sites.
- Verify file permissions after deployments or restores.

The Backstage Threat Model emphasizes that operators are responsible for protecting file permissions where assets are stored when using the local builder. [Backstage Threat Model](https://backstage.io/docs/next/overview/threat-model/)

## 7. Protecting Documentation Sources in SCM

TechDocs sources may live in private repositories. When the backend must prepare sources to build, it uses SCM integrations or `UrlReaderService` per Backstage configuration.

This creates a boundary to understand clearly:

- SCM credentials allow the backend to read source repositories.
- Catalog permissions decide which users can view entities/TechDocs in Backstage.
- Storage credentials allow the backend to read generated sites.

Backend credentials are typically service credentials. They do not automatically mirror the Git permissions of the user opening the Reader. Therefore, never assume a private GitHub/GitLab repository automatically restricts TechDocs Reader visibility to users with SCM access.

### 7.1. Restricting `UrlReaderService`

The Backstage Threat Model notes that `UrlReaderService` operates in a service context without directly integrating user permissions. The `backend.reading.allow` configuration specifies which hosts the backend is permitted to read from. Restrict this list strictly to necessary hosts.

Do not allow the backend to read arbitrary URLs. Cloud provider metadata endpoints or sensitive internal services must never appear in the allowlist. If using Catalog placeholder resolvers or other plugins to fetch external content, evaluate whether those reads bypass a user's SCM permissions.

### 7.2. Credential Management

- Use a GitHub App, GitLab bot, or dedicated service account scoped to read only required repositories.
- Store credentials in a secret manager or deployment environment secret mechanism.
- Never commit tokens into `app-config.yaml`, Docker images, or documentation repositories.
- Rotate credentials per organizational policy.
- Audit which repositories the service identity can read.
- Separate the CI publisher identity from the source-reading identity if processes require it.

## 8. Search, Cache, and Secondary Access Paths

Securing the TechDocs tab alone is insufficient if content leaks through another access path.

### 8.1. Search Index

TechDocs can be fed into Backstage Search via the TechDocs collator. If documentation has restricted classification, verify:

- Restricted entities are excluded from search results for unauthorized users.
- Titles, snippets, and metadata do not expose sensitive information.
- The Search API enforces the same visibility rules as Catalog entity read permissions.
- Unauthorized users cannot access document URLs or API results directly.

Never assume hiding the Reader page automatically purges already-indexed records in Search. Test against your deployed plugin version and search configuration.

### 8.2. Cache

TechDocs backend can cache responses to reduce latency when storage is distant from the backend. Caching is a performance mechanism, not an authorization mechanism.

When caching is enabled:

- Ensure requests still pass permission checks before returning content.
- Do not share responses authorized for one user with another user if policies are user-scoped.
- Verify invalidation when entities are deleted, docs are replaced, or permissions are revoked.
- Verify behavior after permission policy updates.

### 8.3. Direct Access and Frontend

Storage URLs, TechDocs backend routes, and search endpoints must be tested independently. Hiding buttons or tabs in the frontend only improves UX; it does not protect APIs unless the backend enforces authorization.

TechDocs frontend performs HTML sanitization and strips JavaScript from generated sites before rendering. This mitigates active content/XSS risks, not document read authorization.

## 9. Distinguishing `techdocs.actions.read` from Document Read Permission

In Backstage v1.56, TechDocs backend registers the `get-techdocs-metadata` action with the Actions Registry and introduces the `techdocs.actions.read` permission to control listing/invoking registered TechDocs actions.

This permission applies to the Actions Registry. It is not a general permission replacing Catalog entity read permission to govern who can open TechDocs Reader. When designing policies, distinguish:

| Permission | Scope |
| --- | --- |
| `catalog.entity.read` | Reading Catalog entities; the mechanism identified by the Threat Model for restricting TechDocs site viewing |
| `techdocs.actions.read` | Reading/executing TechDocs actions registered in the Actions Registry |
| IAM `s3:GetObject` or equivalent | TechDocs backend reading object storage |
| IAM `s3:PutObject` or equivalent | CI publisher writing sites to storage |

`techdocs.actions.read` is exported from an alpha entry point in the corresponding release; check release notes and APIs for your installed Backstage version before using it. [Backstage v1.56.0](https://backstage.io/docs/next/releases/v1.56.0/)

## 10. Testing Access Policies

Test permissions across identities and access paths rather than merely loading the page once as an admin account.

| Case | Expected result |
| --- | --- |
| Unauthenticated user | Cannot read protected Backstage APIs |
| Employee outside owner Group | Cannot view restricted entity/TechDocs |
| Member of owner Group | Views entity and TechDocs per policy |
| Member recently removed from Group | Loses access once identity/group membership syncs |
| Direct request to S3/GCS URL | Denied without valid IAM credentials |
| TechDocs backend using read-only role | Reads objects; cannot publish or delete |
| CI using publisher role | Publishes site; lacks bucket admin rights |
| Unauthorized user calling Search API | Does not receive titles/snippets of restricted docs |
| User hitting backend route directly | Backend still enforces authentication/authorization as required |

### 10.1. Testing Direct Access Paths

After configuring the policy:

1. Sign in as a user in the owner Group.
2. Open TechDocs for the protected Component.
3. Sign in as a user outside that Group.
4. Attempt to open the same entity URL in the Reader.
5. Call the Catalog entity API using the unauthorized user's token.
6. Attempt to call the TechDocs backend route using that token.
7. Attempt to access the object URL from a browser without cloud credentials.
8. Check Search results for both users.
9. Remove the user from the Group, sync identity, and repeat the checks.

Do not use an admin account to verify a policy works. Admins typically have broad permissions that can mask misconfigurations.

### 10.2. Testing After Revoking Permissions

When a user is removed from a Group or a Component changes owners:

- Verify tokens/ownership claims reflect the new membership.
- Verify the Catalog API denies entity reads.
- Verify the Reader does not keep showing content from stale state.
- Verify cache and Search no longer return out-of-scope content.
- Verify object storage URLs cannot be accessed directly.

Permission revocation must be tested end-to-end because identity data, caches, and search indexes may update on different cycles.

## 11. Common Errors and Remediation

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| All employees can view TechDocs | Catalog view permission not configured or policy overly permissive | Check permission backend and policy for `catalog.entity.read` |
| Owner cannot view documentation | Wrong sign-in resolver or `Group` membership | Check `User` entity, ownership refs, and `Group` data |
| Entity disappears from Catalog | Read permission denied | Review policy; Catalog may represent forbidden entities as non-existent |
| Reader reports storage error | Backend missing `GetObject`/`ListBucket` or wrong bucket config | Check IAM role and publisher config |
| CI publish fails | Missing `PutObject`, `ListBucket`, or old-object delete permissions | Check writer role against publisher requirements |
| Backend can write/delete bucket despite external builder | Backend granted broader permissions than needed | Separate reader and writer roles |
| Users can open S3 URLs directly | Bucket/objects are public or uncontrolled URLs are exposed | Disable public access and restrict access to backend only |
| User without SCM access still reads TechDocs | Backend uses service credentials to read repository | Use Catalog permissions/backend authorization to control Reader |
| User removed from Group still sees docs | Identity claims, cache, or search index not yet updated | Check sync cycles and invalidation |
| Tab hidden yet API still returns content | Frontend-only control | Protect backend routes and test direct requests |
| `techdocs.actions.read` does not block Reader | Using Actions Registry permission expecting site protection | Use Catalog entity read policy or custom backend authorization |

## 12. Procedure for Implementing TechDocs Access Controls

An implementation rollout can follow this order:

1. **Classify documentation:** identify which sites are internally shared and which are restricted to owners or privileged groups.
2. **Standardize ownership:** ensure every Component has an accurate owner `Group` in the Catalog.
3. **Authenticate identities:** configure sign-in resolvers and sync `User`/`Group` from an authoritative source.
4. **Enable Permission Framework:** install the permission backend and deploy a policy with Catalog entity read rules.
5. **Protect sources:** restrict SCM integrations and `backend.reading.allow` to necessary hosts.
6. **Choose publisher:** prefer external builder with private object storage for production.
7. **Separate credentials:** CI has publish permissions; TechDocs backend has read permissions.
8. **Protect network/storage:** keep buckets private, never expose credentials to browsers, and restrict access paths.
9. **Check Search/cache:** ensure secondary results honor the same visibility policy.
10. **Test and audit:** execute the access matrix with real users, test direct APIs, and log denied access attempts.

## 13. Lab Exercises

### Exercise A — Owner-Based Access Control

Component `orders-api` is owned by `group:default/payments-platform`. One employee belongs to this Group and another belongs to the marketing Group.

Tasks:

1. Describe how Backstage determines each user's ownership references.
2. Write the policy branch for `catalog.entity.read` using `isEntityOwner`.
3. Predict the outcome when both users open TechDocs.
4. Explain the impact when Group membership changes.

### Exercise B — Separating CI and Backend Permissions

An organization uses S3 as its TechDocs publisher with the external builder.

Tasks:

1. Write the reader policy containing `ListBucket` and `GetObject`.
2. Write the writer policy containing `ListBucket`, `PutObject`, `DeleteObject`, and `DeleteObjectVersion`.
3. Explain why the backend does not need write permissions in the external model.
4. Describe how to use IAM roles instead of static access keys.

### Exercise C — Protecting Private Repository Documentation

The backend uses a GitHub App to read private repositories. A user without GitHub access can still open the Component in Backstage.

Tasks:

1. Explain why the backend's SCM credentials do not automatically become per-user ACLs.
2. Identify the role of Catalog permissions.
3. Propose how to restrict `backend.reading.allow`.
4. Design a test proving users outside the owner Group cannot read the documentation.

### Exercise D — Finding Paths That Bypass the Reader

The TechDocs bucket currently has `public-read` enabled so users load images and HTML faster.

Tasks:

1. Analyze how users can bypass the Backstage Permission Framework.
2. Propose a private bucket and backend-only access configuration.
3. List required IAM permissions for CI and the backend.
4. Check cache, Search, and API routes to prevent content leakage.

### Exercise E — Designing an Access Matrix

A portal hosts shared documentation, per-service documentation, production documentation, and Security documentation.

Tasks:

1. Build a user/group/permission matrix for each documentation category.
2. Identify what can use `spec.owner` and what requires custom rules.
3. Distinguish entity viewing permission from documentation content viewing permission.
4. Propose an audit and permission revocation procedure.

## 14. Key Takeaways

Authentication identifies users; the Permission Framework decides which entities users may read; TechDocs backend fetches sites using service credentials; object storage should grant access only to required identities. In the external builder model, the CI publisher needs write access while TechDocs backend needs read access.

Protect both the reading path inside Backstage and direct access paths to storage. Use Catalog view permissions or per-entity backend authorization, keep `User`/`Group` data accurately synchronized, keep buckets private, separate reader/writer IAM roles, and test Search, cache, and API routes. When these layers are configured consistently, TechDocs serves documentation strictly within each team's scope of responsibility.

## Official References

- [Backstage Threat Model — TechDocs](https://backstage.io/docs/next/overview/threat-model/)
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Using Cloud Storage for TechDocs generated files](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [catalogEntityReadPermission API](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html)
- [techdocsActionsReadPermission API](https://backstage.io/api/next/variables/_backstage_plugin-techdocs-common.plugins_techdocs-common_src_alpha.techdocsActionsReadPermission.html)
- [Backstage v1.56.0 Release Notes](https://backstage.io/docs/next/releases/v1.56.0/)
