# Roles, Privileges, and the Principle of Least Privilege

**Chapter:** Security  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Designing authorization in Elasticsearch using roles and privileges; distinguishing cluster, index, application, and run-as permissions; creating custom roles, users, and role mappings; restricting data with document-level security (DLS) and field-level security (FLS); issuing workload-scoped API keys; checking effective privileges; integrating authentication and authorization in Java/Spring Data Elasticsearch.

## 1. Why Design Access Controls?

An Elasticsearch cluster often serves multiple workload groups:
- A product search API only needs to read the catalog index.
- A data sync consumer only needs to write to one group of indices.
- A dashboard needs to read data and inspect mappings to display fields.
- Operations teams need to view cluster health, shards, and statistics.
- Security administrators need to create users, roles, role mappings, and API keys.
- A multi-tenant application needs to restrict documents per tenant and hide internal fields.

If every workload shares a single account with superuser permissions, a bug in one application can delete indices, alter mappings, read out-of-scope data, or create extra credentials. Sharing credentials also makes it hard to identify which service performed an action.

Elasticsearch Security uses **role-based access control (RBAC)**. A user or API key is associated with one or more roles; each role contains privileges defining which actions are permitted on which resources.

The **principle of least privilege** requires each principal to receive only the exact permissions needed to accomplish its task, within an appropriate resource scope and timeframe.

### Learning Objectives

After this lesson, learners can:

- Distinguish authentication from authorization.
- Explain the relationship between users, roles, privileges, and resources.
- Distinguish cluster, index, application, and run-as privileges.
- Design custom roles per workload.
- Create native users and role mappings for external authentication groups.
- Use index patterns, aliases, and data streams in role definitions.
- Restrict documents with DLS and fields with FLS when licensed.
- Understand how multiple roles combine permissions and the risks of overlapping permissions.
- Issue API keys with a narrower scope than the creating user's permissions.
- Verify effective permissions using Security APIs.
- Separate application, operations, and security administration permissions.
- Integrate credentials safely in Java/Spring Data Elasticsearch.
- Test both allowed operations and operations that must be denied.

## 2. Authentication and Authorization

These two concepts answer two different questions:

- **Authentication:** who is sending the request?
- **Authorization:** what is the authenticated principal permitted to do?

~~~mermaid
flowchart TD
    A["HTTP request + credential"] --> B["Authentication realm / API key"]
    B --> C["Principal identified"]
    C --> D["Resolve roles"]
    D --> E["Collect cluster/index/application privileges"]
    E --> F{"Does request have sufficient privileges?"}
    F -->|Yes| G["Execute operation"]
    F -->|No| H["403 Forbidden"]
~~~

Elasticsearch can authenticate using the native realm, file realm, LDAP/Active Directory, SAML, OpenID Connect, Kerberos, PKI, API keys, or service accounts depending on deployment and configuration.

After authentication, Elasticsearch resolves roles from the user, role mappings, or API key role descriptors, then checks the privileges corresponding to the request.

### 2.1. Successful Authentication Does Not Mean the Request Is Permitted

A valid user can log in successfully yet still be denied access to another index. For example:
- catalog_reader authenticates successfully.
- The user calls search on products-* and is permitted.
- The user calls DELETE /orders-* and receives 403 if the role does not grant delete permission.
- The user calls PUT /_security/user/new-user and receives 403 if lacking security administration privileges.

Do not treat 401 and 403 API responses as the same type of error:
- 401 typically indicates missing or invalid credentials.
- 403 indicates the principal was identified, but permissions are insufficient or the request was rejected by security policy.

### 2.2. Principals, Users, and API Keys

A principal is the identity Elasticsearch uses to evaluate permissions. It can be:
- A native user.
- A user from LDAP/SAML/OIDC or another realm.
- An API key.
- A service account.
- A principal impersonated via run-as.

Do not share the same user across multiple independent services. When each service has its own principal, credentials can be revoked or scoped without affecting other workloads.

## 3. Roles and Privileges

A **role** is a collection of privileges. A **privilege** describes an allowed action on a resource type.

A role can contain the following permission groups:

| Group | Resource | Examples |
|---|---|---|
| cluster | Cluster-level APIs | monitor, manage, manage_security |
| indices | Index, alias, data stream | read, write, create_index, delete_index |
| applications | Applications with application privileges | catalog_app:catalog_read |
| run_as | Other users the principal may impersonate | service-* |

A role does not represent a single user on its own. One role can be assigned to many users; one user can receive multiple roles.

### 3.1. Cluster Privileges

Cluster privileges apply to cluster-wide operations, not limited to a specific index.

Common privileges:

| Privilege | Typical Purpose | Who Should Have It |
|---|---|---|
| monitor | Read cluster status and statistics | Monitoring/operations |
| manage | Manage various cluster settings and resources | Cluster administrator |
| manage_security | Manage users, roles, role mappings, API keys, and security settings | Security administrator |
| manage_index_templates | Manage index templates | Infrastructure provisioning |
| manage_ilm | Manage ILM policies and lifecycle operations | Data platform operator |
| manage_api_key | Manage API keys within allowed scope | Credential administrator |
| manage_own_api_key | Manage API keys owned by the current principal | Service/user managing its own keys |
| all | All cluster privileges | Specialized administration only |

Exact privilege names and scope can vary by Elasticsearch version. Check the Security privileges reference for your cluster version before granting permissions.

A search service usually does not need cluster privileges. If it needs to read cluster health or node stats, consider only monitor; never grant manage just so an application can check health.

### 3.2. Index Privileges

Index privileges apply to the index patterns, aliases, or data streams listed under names.

| Privilege | Practical Meaning | Notes |
|---|---|---|
| read | Search and read documents | Common privilege for search APIs |
| view_index_metadata | Read mappings, settings, and related metadata | May be needed by schema discovery tools |
| write | Write, update, and delete documents | Does not imply index management permissions |
| create_doc | Create new documents using create semantics | Useful for append-only workloads |
| create | Use the Index API to write documents; can overwrite existing documents with the same ID | Not equivalent to create-only |
| index | Index and update documents | Distinct from index management |
| auto_configure | Allow auto-creating indices/data streams and dynamic mapping updates within supported limits | Grant only when producers require auto-creation/auto-mapping |
| create_index | Create indices | Grant only if the application truly must create them itself |
| delete_index | Delete indices | Dangerous privilege; do not grant to business services |
| manage | Manage indices and many operational actions | Do not use as a substitute for read/write |
| all | All index privileges | Avoid using for applications |

Privileges like read or write are convenient groupings. When tighter boundaries are needed, choose specific privileges matching the actual APIs. Do not assume index management permissions are needed just because an application indexes documents.

### 3.3. Application Privileges

Application privileges are for integrated applications that declare their own namespaces and actions. They are often used to protect resources within an application integrated with Elasticsearch, such as permissions to read or manage resources in an internal app.

Application privileges do not replace index privileges. A search request against an index still requires index-level read permission.

### 3.4. Run-As Privileges

run_as allows a principal to impersonate another user. This is a sensitive mechanism because the request is subsequently evaluated under the impersonated identity.

Only grant run_as when a gateway or service truly needs to act on behalf of a user. Do not grant run_as to regular search services. Log both the original identity and the impersonated identity for clear auditing.

## 4. Built-in Roles and Custom Roles

Elasticsearch includes built-in roles for common purposes. Examples:
- superuser: very broad administrative permissions.
- kibana_system: internal credential for Kibana to communicate with Elasticsearch.
- monitoring_user: reads information for monitoring.
- ingest_admin: manages index templates and ingest pipelines; does not automatically grant index creation.
- snapshot_user: creates snapshots and views metadata; does not grant snapshot restore or repository management.

Built-in roles enable quick setup for well-defined use cases. Do not choose a role merely because its name sounds close to your need; verify its actual privileges before assigning.

Built-in roles have fixed privileges and cannot be edited. If a built-in role is broader or narrower than required, create a custom role instead of trying to modify the built-in role.

### 4.1. Never Use superuser for Applications

superuser can perform nearly all administrative operations. If a service's API key or password leaks, the impact can include:
- Reading out-of-scope data.
- Deleting or closing indices.
- Modifying mappings and templates.
- Changing lifecycle policies.
- Creating other users/roles or credentials.
- Interfering with cluster settings.

Create custom roles matching the exact indices and operations needed. Use separate administrative accounts for provisioning and operational tasks.

### 4.2. Custom Roles Are Easier to Audit

Role names should reflect workload and scope:
- products_search_reader
- products_ingest_writer
- orders_report_reader
- platform_monitor
- security_role_admin

Avoid vague names like developer, app_user, or admin without clear conventions. A role name does not grant permissions by itself; actual permissions reside in the descriptor.

## 5. Designing Roles by Workload

Start from the APIs the workload actually calls, then map each API to privileges.

### 5.1. Read-Only Catalog Search API

Requirements:
- Search products-*.
- Read documents.
- Possibly read mappings if the application needs field discovery.
- Do not create/delete indices.
- Do not write documents.
- Do not manage users or API keys.

The role may only need index privileges:

~~~http
PUT /_security/role/products_search_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

If the application needs to view mappings/settings, add view_index_metadata after verifying the actual endpoints:

~~~http
PUT /_security/role/products_search_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

Do not grant view_index_metadata by default if the service does not need it. Some UIs or clients may call mapping/field capabilities APIs at startup; verify rather than granting manage.

### 5.2. Ingest Service Writing Only to Pre-Provisioned Indices

Requirements:
- Write documents to products-v1-*.
- Do not create indices.
- Do not delete indices.
- Do not modify templates or ILM policies.

~~~http
PUT /_security/role/products_ingest_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-v1-*"
      ],
      "privileges": [
        "create_doc"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

This role is for append-only producers: creating new documents only, without overwriting existing ones. Requests must use create semantics:

~~~http
PUT /products-v1-000001/_doc/SKU-1001?op_type=create
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5
}
~~~

The infrastructure pipeline creates indices/templates ahead of time. The application only writes to provisioned indices and does not need create_index or manage. If the business logic must replace or update existing documents, select index or write privilege matching the API; write also allows dynamic mapping updates, so schema controls and privilege testing are required. Do not grant write just to resolve auto-mapping errors if you can provision mappings upfront or grant narrowly scoped auto_configure.

### 5.3. Reporting Service Reading Orders

~~~http
PUT /_security/role/orders_report_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ]
    }
  ]
}
~~~

A reporting service does not need permission to read products or customer-private-* if the reports do not use those indices.

### 5.4. Monitoring Service

~~~http
PUT /_security/role/platform_monitor
{
  "cluster": [
    "monitor"
  ],
  "indices": [],
  "applications": [],
  "run_as": []
}
~~~

A monitoring role should not be granted manage. If dashboards need to read documents in metrics-* indices, add index read on that exact pattern; do not expand to read on all indices.

### 5.5. Security Administrator

A security administrator may need manage_security to manage identities and roles. This is an administrative permission, not a business service permission.

Keep this credential separate from runtime applications. Use it only in controlled automation or administrative workflows, and audit every role/user/API key change.

## 6. Index Patterns, Aliases, and Data Streams

The names field in index permissions defines the resource scope. Broader patterns grant broader permissions.

~~~json
{
  "names": [
    "products-v1-*",
    "products-v2-*"
  ],
  "privileges": [
    "read"
  ]
}
~~~

Stable aliases such as products-read or data streams such as logs-app-prod can be used if the workload only accesses those names.

### 6.1. Avoid Overly Broad Wildcards

Patterns:
- products-v1-* limits access to one index group.
- orders-* limits access to the orders domain.
- * can open access to nearly every matching index.

Never use * simply to avoid 403 errors. Identify the exact indices/aliases/data streams the application needs to access.

### 6.2. Aliases Are Not Independent Security Boundaries If Patterns Expand

If a role allows products-*, the user can access multiple indices matching the pattern, including new indices created later. When creating new indices, review whether existing wildcards accidentally cover sensitive data.

An alias can provide a stable access name for applications. However, if a role also grants permissions on a broad backing index pattern, the alias does not narrow that permission on its own.

### 6.3. Data Streams

Data streams have backing indices created over time. Roles should grant permissions to the data stream name or required pattern according to the documentation for your version. Avoid hardcoding internal backing indices like .ds-... in applications.

If read/write access to a data stream is required, test using the exact data stream name in requests. Permissions to create backing indices and perform rollovers belong to infrastructure/ILM; do not automatically grant manage to producers.

### 6.4. Restricted Indices

Certain internal indices are marked as restricted. Role descriptors have an allow_restricted_indices option to control granting permissions on this group.

Do not enable allow_restricted_indices with broad wildcards. Grant permissions to restricted indices only for well-defined operational use cases, specifying the narrowest possible index names.

## 7. Creating Native Users and Assigning Roles

The native realm stores users in the Elasticsearch security index. It is a convenient choice for labs or systems needing internal users.

### 7.1. Creating a User for a Search Service

~~~http
PUT /_security/user/catalog_search_svc
{
  "password": "<SET_FROM_SECRET_MANAGER>",
  "roles": [
    "products_search_reader"
  ],
  "full_name": "Catalog Search Service",
  "enabled": true,
  "metadata": {
    "owner": "catalog-platform",
    "environment": "production"
  }
}
~~~

The password placeholder must be replaced with a secret generated and distributed via a secret manager. Never commit passwords into source code, configuration YAML, container images, or logs.

### 7.2. Reading User Information

~~~http
GET /_security/user/catalog_search_svc
~~~

The API returns user details and assigned roles. Do not rely on this response alone to infer complete effective privileges if the user receives additional roles through role mappings or other credentials.

### 7.3. Disabling or Deleting a User

Disable a user:

~~~http
PUT /_security/user/catalog_search_svc/_disable
~~~

Re-enable when needed:

~~~http
PUT /_security/user/catalog_search_svc/_enable
~~~

Delete a user:

~~~http
DELETE /_security/user/catalog_search_svc
~~~

Disabling is appropriate when pausing a credential while preserving the record for investigation. Deleting a user is an administrative change; confirm no workloads still depend on it before executing.

### 7.4. Do Not Assign Administrative Roles to Runtime Users

A service user should not simultaneously have products_search_reader, manage_security, and superuser. Assigning multiple roles broadens effective permissions and complicates auditing.

Separate identities by purpose:
- catalog-search runtime.
- catalog-ingest runtime.
- deployment provisioning.
- security administration.

## 8. Role Mappings for LDAP, SAML, and External Realms

In enterprise systems, users are often authenticated via LDAP, Active Directory, SAML, or OIDC. Role mappings map principal/group attributes from a realm to Elasticsearch roles.

Role mappings do not authenticate users. They only determine which roles are assigned after the realm has authenticated the principal.

### 8.1. Mapping by Group

For example, assigning the products_search_reader role to the catalog-readers group:

~~~http
PUT /_security/role_mapping/catalog_readers
{
  "enabled": true,
  "roles": [
    "products_search_reader"
  ],
  "rules": {
    "field": {
      "groups": "catalog-readers"
    }
  },
  "metadata": {
    "owner": "catalog-platform"
  }
}
~~~

Group names must match the groups data provided by the realm. With LDAP, SAML, or OIDC, inspect the actual principal metadata before writing rules.

### 8.2. Mapping by Multiple Conditions

Rules can combine:
- username.
- groups.
- distinguished name (dn).
- realm name/type.
- metadata.
- authentication type.

Example for users belonging to the catalog-operators group:

~~~json
{
  "any": [
    {
      "field": {
        "groups": "catalog-operators"
      }
    },
    {
      "field": {
        "username": "catalog-breakglass"
      }
    }
  ]
}
~~~

The rule DSL can use all, any, and except to express complex conditions. Keep rules simple and easy to audit; avoid broad username wildcards or mapping entire groups to administrative privileges.

### 8.3. Reading and Deleting Role Mappings

~~~http
GET /_security/role_mapping/catalog_readers
~~~

~~~http
DELETE /_security/role_mapping/catalog_readers
~~~

When a user does not receive expected roles:
1. Check whether the realm authenticated the right user.
2. Inspect the groups/metadata supplied by the realm.
3. Check whether the role mapping rule matches.
4. Inspect the role descriptor.
5. Check whether other roles are expanding permissions.

### 8.4. Native User Roles and Role Mappings Coexisting

A user can receive roles directly from a native user record and from role mappings. Effective permissions are the combination of all assigned roles. Never assume a role mapping overrides or narrows directly assigned roles.

## 9. Document-Level Security (DLS)

DLS restricts which documents a user can read in an index. It is useful when multiple groups or tenants share an index but should only read documents belonging to their own scope.

DLS/FLS is designed for read-only principals. Do not use a role with DLS/FLS to perform write operations on the same index; separate writer and reader identities if a workload both writes and reads.

For example, the orders-* index has a tenant_id field. Tenant A can only view orders with tenant_id = tenant-a.

~~~http
PUT /_security/role/tenant_a_orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    }
  ]
}
~~~

When a user has this role, searches, aggregations, and read operations protected by DLS only see documents matching the security query. Queries sent by the application are combined with the DLS filter; the application cannot bypass the filter by omitting the tenant condition from the request.

### 9.1. DLS Does Not Replace API-Layer Tenant Authorization

The backend must still authenticate the tenant context and verify user permissions. DLS is a protective layer inside Elasticsearch. Do not take an arbitrary tenant_id from a request body and dynamically create roles per request.

### 9.2. DLS Requires Stable Fields and Accurate Mappings

Fields used in DLS should:
- Be present on every document needing protection.
- Have an appropriate mapping, typically keyword.
- Be populated from a trusted source.
- Not be modifiable by clients to switch to another tenant.
- Be tested against documents missing tenant_id.

If a document lacks the tenant field or the field is mapped incorrectly, results may behave unexpectedly. Verify both the schema and the ingestion pipeline.

### 9.3. DLS When a User Has Multiple Roles

This is a critical security point. Permissions from multiple roles combine additively, rather than later roles overriding earlier ones.

For DLS, query restrictions from multiple roles can be combined with OR. If one role grants read on the same index without a DLS query, that role can open read access to all documents in the index, negating the tenant role's restriction.

For example:
- Role A reads only tenant-a.
- Role B reads only tenant-b.
- A user with both roles can read documents from tenant-a or tenant-b.
- If the user also has a read role without a DLS restriction on orders-*, read access can become unrestricted across documents.

Never assign an unrestricted read role on the same index to a user needing tenant isolation. Design and test the effective permissions of the entire role set.

## 10. Field-Level Security (FLS)

FLS restricts which fields a user is allowed to read. For example, support staff may read order_id, status, and created_at, but must not see card_token or internal_note.

FLS is also a read-path protection mechanism. Do not rely on FLS to control writable fields; validate payloads and enforce write permissions separately.

~~~http
PUT /_security/role/orders_support_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "created_at",
          "total"
        ]
      }
    }
  ]
}
~~~

You can use except to exclude fields from the granted set:

~~~json
{
  "field_security": {
    "grant": [
      "*"
    ],
    "except": [
      "payment.card_token",
      "internal.*",
      "customer.personal_id"
    ]
  }
}
~~~

Using a grant allowlist is usually safer than an except denylist because newly added mapping fields do not automatically become readable.

### 10.1. FLS and Multiple Roles

FLS permissions from multiple roles combine additively. If one role grants only a few fields while another grants broader or all fields, the user may receive a wider set of fields than intended.

Do not use FLS as a "deny override" mechanism between roles. Design the role set so no other role re-exposes sensitive fields.

### 10.2. FLS Is Not Field Encryption

FLS controls fields returned via protected operations. It does not encrypt data in _source or replace encryption at rest. Administrators with broad privileges or backup systems may still access the data depending on their own permissions.

If sensitive data needs stronger protection, consider:
- Not indexing fields if they do not need to be searched.
- Tokenization or encryption at the application layer.
- Splitting indices along sensitivity boundaries.
- Restricting snapshots, exports, and administrative privileges.
- Auditing data access.

### 10.3. Licensing and DLS/FLS Features

DLS/FLS depends on license/subscription and deployment version. Before using in production, check your current license and the corresponding Elastic feature matrix. If not licensed, use index separation, application authorization, and data minimization to achieve equivalent boundaries.

## 11. Application Privileges

An integrated application can declare custom privileges within an application namespace.

### 11.1. Creating an Application Privilege

~~~http
PUT /_security/privilege/catalog_app/catalog_read
{
  "actions": [
    "data/read/*"
  ],
  "metadata": {
    "description": "Read catalog resources"
  }
}
~~~

Action strings are contracts defined by the application; Elasticsearch does not interpret internal business semantics inside the application. The application must enforce the appropriate action when accessing resources.

### 11.2. Attaching an Application Privilege to a Role

~~~http
PUT /_security/role/catalog_app_reader
{
  "cluster": [],
  "indices": [],
  "applications": [
    {
      "application": "catalog_app",
      "privileges": [
        "catalog_read"
      ],
      "resources": [
        "catalog/*"
      ]
    }
  ],
  "run_as": []
}
~~~

A user needs both application privileges and index privileges if the application subsequently calls Elasticsearch index APIs. Application privileges do not automatically grant index read permissions.

### 11.3. When Are Application Privileges Unnecessary?

If you only use Elasticsearch to search indices, index privileges are usually sufficient. Do not create an application namespace merely to replace read/write. Use application privileges when an application explicitly checks actions/resources under this model.

## 12. API Keys and Workload-Scoped Permissions

API keys suit service-to-service authentication. You can create keys with role descriptors narrower than the creating user's permissions.

### 12.1. Creating a Read-Only Catalog API Key

~~~http
POST /_security/api_key
{
  "name": "catalog-search-runtime",
  "expiration": "30d",
  "role_descriptors": {
    "catalog_search_key": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "products-v1-*"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  },
  "metadata": {
    "owner": "catalog-platform",
    "environment": "production"
  }
}
~~~

The response returns id, name, and encoded. encoded is the credential for the client to use. Store encoded only in a secret manager; do not write it to logs or source control.

If role_descriptors is omitted or passed as an empty object, the API key inherits the creating user's permission snapshot. For least privilege, always declare explicit role_descriptors for the workload and create the key using a principal whose base permissions are already limited.

### 12.2. API Keys Cannot Escalate Beyond Their Creator

An API key's effective privileges are bounded by the creating user's permissions and the role descriptors declared at creation. A key's role descriptor cannot grant permissions exceeding what the creator held when creating the key.

Therefore:
- Create keys using a narrowly scoped user.
- Declare workload-specific role descriptors.
- Do not use superuser to create keys for every service.
- Do not treat role descriptors as a way to grant extra permissions to the creator.
- Verify the key's effective privileges in a real environment.

An API key is a separate credential with its own lifecycle and state. When a user's roles change, do not assume all existing API keys automatically change the way you expect; manage and rotate keys explicitly after major permission changes.

Creating an API key for the current principal typically requires manage_own_api_key; administrators managing keys for other principals may need manage_api_key. Only grant broader key management privileges when a clear credential administration workflow exists.

### 12.3. Using an API Key in Requests

~~~http
GET /products-v1-000001/_search
Authorization: ApiKey <BASE64_ENCODED_API_KEY>
~~~

The client sends the encoded value returned from the create API key call. Do not re-encode id and api_key yourself when the encoded field is already provided.

### 12.4. Expiring API Keys

Set expiration based on need:
- Short-lived job credentials get short expirations.
- Service runtime credentials get expirations matching the rotation policy.
- Do not create non-expiring keys if the organization can support expirations.
- Maintain a schedule to rotate before keys expire.

### 12.5. Listing and Revoking API Keys

Find a key by name:

~~~http
GET /_security/api_key?name=catalog-search-runtime
~~~

Revoke by ID:

~~~http
DELETE /_security/api_key
{
  "ids": [
    "<API_KEY_ID>"
  ]
}
~~~

Revoking by name or owner may also be supported by the corresponding API. Use specific IDs to avoid accidentally revoking other keys in the same system.

After revocation, verify the old credential is no longer used and the service has switched to the new key.

## 13. Checking Effective Privileges

Do not just read role JSON and conclude a user has the expected permissions. A principal can receive multiple roles, role mappings, and API key descriptors.

### 13.1. Identifying the Current Principal

~~~http
GET /_security/_authenticate
~~~

The API returns the principal, realm, and roles of the current credential. Use it to verify which identity an application is connecting with.

### 13.2. Viewing the Current User's Effective Privileges

~~~http
GET /_security/user/_privileges
~~~

The output shows effective cluster, index, and application privileges for the current principal.

### 13.3. Checking a Specific Set of Permissions

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": [
        "products-v1-*"
      ],
      "privileges": [
        "read",
        "write",
        "delete_index"
      ]
    }
  ],
  "application": [
    {
      "application": "catalog_app",
      "privileges": [
        "catalog_read"
      ],
      "resources": [
        "catalog/*"
      ]
    }
  ]
}
~~~

The API returns booleans for each queried privilege. This checks whether a role meets workload requirements without attempting destructive operations.

### 13.4. Positive and Negative Testing

For products_search_reader:

| Operation | Expectation |
|---|---|
| Search products-v1-* | Allowed |
| Get document products-v1-* | Allowed |
| Search orders-* | Denied |
| Index document products-v1-* | Denied |
| Delete index products-v1-* | Denied |
| Create user | Denied |
| Update ILM policy | Denied |

Test both allowed and forbidden operations. Simply verifying that search succeeds is not enough to prove the role follows least privilege.

## 14. Combining Multiple Roles: Permissions Are Additive

A user can be assigned multiple roles directly or via mappings. Elasticsearch evaluates the combined permission set; there is no "deny" role to revoke permissions granted by another role.

For example:
- products_search_reader grants read on products-*.
- products_ingest_writer grants write on products-v1-*.
- A user receiving both roles has read and write access to products-v1-*.

If role A allows reading all orders-* and role B attempts to enforce tenant-based DLS, role A can widen document access beyond the tenant. Similarly, broad FLS in one role can re-expose fields another role attempted to restrict.

### 14.1. Designing Non-Overlapping Roles

- Do not assign admin roles to runtime users.
- Do not combine an unrestricted read role with a tenant-scoped role on the same index.
- Do not assign a narrow FLS role alongside a full-field read role.
- Scope roles by workload and domain.
- Inspect role mappings for nested groups.
- Inspect both direct permissions and permissions inherited from realms.

### 14.2. Separating Users by Environment

Never use the same principal for dev, staging, and production. Each environment should have:
- Separate credentials.
- Separate index patterns.
- Separate secret stores.
- Separate rotation policies.
- Separate audit trails.

This prevents a dev credential from being used to access production data.

## 15. Safe Role Governance and Operations

### 15.1. Versioning Role Definitions

Roles directly affect security. Manage role definitions in infrastructure-as-code or deployment automation:
- Store role JSON in a protected repository.
- Review privilege changes.
- Diff current roles against desired roles.
- Apply per environment.
- Test permissions after updates.
- Maintain a rollback procedure.

Do not edit roles manually in production and forget to update the configuration source.

### 15.2. Role Changes Can Grant Permissions Immediately

When a role is updated, users assigned that role may immediately receive new permissions. Therefore:
- Review wildcard changes carefully.
- Never add all/manage as a quick fix for 403 errors.
- Assess impact across all principals assigned the role.
- Test the role with a representative user before rollout.
- Monitor audit/security logs after changes.

### 15.3. Revoking Permissions and Credentials

When staff leave the team or a service is decommissioned:
1. Disable or delete unused users.
2. Invalidate associated API keys.
3. Remove unneeded role mappings.
4. Confirm workloads no longer connect with old credentials.
5. Verify no other roles re-grant equivalent permissions.

Removing a single role mapping is insufficient if the user still receives roles directly or through another group.

### 15.4. Audit and Observability

Monitor:
- User/role/role mapping changes.
- API key creation, rotation, and invalidation.
- Unusual spikes in 401/403 requests.
- Principals accessing indices outside expected workloads.
- Destructive operations such as delete_index or closing indices.
- Usage of security administration privileges.

Audit logging depends on license and deployment configuration. Ensure logs are protected, retained appropriately, and contain no plaintext passwords or API keys.

## 16. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| User authenticates but search returns 403 | Missing index read privilege or pattern mismatch | Inspect authenticate, roles, and has_privileges |
| Can search but cannot view mapping | Missing view_index_metadata | Add only if the application truly requires it |
| Writer cannot create index | Role only has document write, missing create_index | Pre-provision indices or grant limited index creation |
| Service unexpectedly deletes indices | Role has manage/delete_index or broad wildcard | Narrow index names and privileges |
| Tenant A user reads Tenant B data | Another role grants unrestricted read or DLS query is wrong | Check entire role set and DLS composition |
| Sensitive fields appear | Another role widens FLS or field pattern is too broad | Use grant allowlist and audit effective roles |
| Role mapping does not assign role | Realm does not provide expected groups/metadata | Check authenticate and principal metadata |
| API key lacks expected permissions | Creator lacked permission or role descriptor is wrong | Create key with proper principal and test has_privileges |
| API key is too broad | Role descriptor contains wildcards or manage privileges | Revoke and create a new workload-scoped key |
| Application accidentally uses superuser | Shared credential or fallback configuration | Separate service identities and secrets |
| Application gets 403 calling Security API | Runtime role lacks manage_security | Move provisioning actions to an admin workflow |
| Old permissions still remain | User receives roles from multiple mappings | Check all role assignment sources |
| DLS fails to isolate tenants | Documents lack tenant_id or mapping is wrong | Validate ingest and inspect the DLS query |
| Old API key continues working | Key was not invalidated | Invalidate by ID and verify |
| FLS does not replace data protection | Fields still exist in source/backups | Apply data minimization, encryption, and index separation |

## 17. Java and Spring Data Elasticsearch Integration

### 17.1. Using API Key Credentials

The Java API Client can authenticate with an API key. The encoded value is retrieved from the create API key response and stored in a secret manager.

~~~java
// PSEUDOCODE: exact builder depends on Elasticsearch Java API Client version.
BasicCredentialsProvider credentialsProvider =
    new BasicCredentialsProvider();

credentialsProvider.setCredentials(
    AuthScope.ANY,
    new UsernamePasswordCredentials(
        "ApiKey",
        apiKeyEncoded
    )
);

RestClient restClient = RestClient.builder(
    new HttpHost("elasticsearch.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setDefaultCredentialsProvider(credentialsProvider)
).build();
~~~

This code illustrates using HTTP Basic credentials with username ApiKey and the encoded API key as the password. Newer client versions may have dedicated API key authentication methods; prefer the official API of your dependency.

Production connections must use HTTPS with trusted CAs/certificates and hostname verification. Do not disable certificate validation to resolve TLS errors.

### 17.2. Never Hardcode Credentials

Retrieve API keys from:
- Cloud secret managers.
- Encrypted, RBAC-protected Kubernetes Secrets.
- Vault or internal secret systems.
- Environment injection from the deployment platform.

Do not:
- Commit API keys to Git.
- Print credentials in logs.
- Return credentials in business service API responses.
- Share the same key across unrelated workloads.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch uses the underlying Elasticsearch client to execute repositories and operations. Roles are configured in Elasticsearch; Spring Data does not create its own authorization boundary.

Illustrative configuration:

~~~java
// PSEUDOCODE: client bean creation varies by Spring Boot/Spring Data version.
@Configuration
public class ElasticsearchClientConfiguration {

    @Bean
    public ElasticsearchClient elasticsearchClient(
            @Value("${app.elasticsearch.url}") String url,
            @Value("${APP_ELASTICSEARCH_API_KEY}") String apiKey) {

        // Create RestClient/transport with HTTPS and API key authentication.
        // apiKey is injected from a secret manager, not stored in application.yml.
        return createAuthenticatedClient(url, apiKey);
    }
}
~~~

Once the client authenticates with the key, all repositories and ElasticsearchOperations using that client share the key's role restrictions.

### 17.4. Separating Provisioning from Business Runtime

Runtime applications should not create their own roles, users, or API keys. Separate two flows:
- Provisioning identity: creates roles, users, mappings, index templates, and policies.
- Runtime identity: only reads/writes required indices.

If a service must rotate API keys automatically, build a dedicated credential management component with appropriate permissions and auditing; do not grant manage_security to every business service.

### 17.5. Testing Authorization in Integration Tests

Test with real principals or scoped API keys:
- Searching permitted indices.
- Searching out-of-scope indices.
- Writing when only read is granted.
- Deleting indices without delete_index.
- Accessing FLS-restricted fields.
- Reading cross-tenant documents under DLS.
- Verifying API keys after rotation/revocation.

Do not rely solely on superuser in all tests because it masks authorization defects.

## 18. Lab 1 — Creating Reader and Writer Roles

**Objective:** Create two independent workloads, verifying the reader only reads and the writer only operates on the designated index.

### Step 1 — Create the Lab Index

~~~http
PUT /products-security-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

### Step 2 — Create the Reader Role

~~~http
PUT /_security/role/lab_products_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-security-lab"
      ],
      "privileges": [
        "read"
      ]
    }
  ]
}
~~~

### Step 3 — Create the Writer Role

~~~http
PUT /_security/role/lab_products_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-security-lab"
      ],
      "privileges": [
        "create_doc"
      ]
    }
  ]
}
~~~

### Step 4 — Create Lab Users

~~~http
PUT /_security/user/lab_reader
{
  "password": "<LAB_SECRET>",
  "roles": [
    "lab_products_reader"
  ],
  "enabled": true
}
~~~

Create lab_writer similarly with lab_products_writer. Use temporary passwords in the lab environment and never reuse production credentials.

### Step 5 — Verify Permissions

With lab_reader:
- Search products-security-lab: succeeds.
- Index document: denied.
- Delete index: denied.

With lab_writer:
- Index document with op_type=create or the _create endpoint: succeeds.
- Overwrite document with the same ID: denied.
- Search document: denied if role only has create_doc.
- Delete index: denied.

If the writer needs to read documents back for verification, explicitly add read and re-test.

## 19. Lab 2 — DLS/FLS for Tenants

**Requirement:** Tenant A reads only tenant-a orders and cannot see internal_note.

### Step 1 — Create the Lab Index

~~~http
PUT /orders-security-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total": {
        "type": "double"
      },
      "internal_note": {
        "type": "text"
      }
    }
  }
}
~~~

### Step 2 — Load Data for Two Tenants

~~~http
POST /orders-security-lab/_bulk?refresh=true
{"index":{"_id":"order-a-1"}}
{"order_id":"order-a-1","tenant_id":"tenant-a","status":"paid","total":100,"internal_note":"Fraud review"}
{"index":{"_id":"order-b-1"}}
{"order_id":"order-b-1","tenant_id":"tenant-b","status":"paid","total":200,"internal_note":"VIP customer"}
~~~

### Step 3 — Create the DLS/FLS Role

~~~http
PUT /_security/role/lab_tenant_a_orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-security-lab"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "total"
        ]
      },
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    }
  ]
}
~~~

### Step 4 — Create a User and Verify

Assign the role to lab_tenant_a_user. Search all of orders-security-lab as this user:
- Sees only order-a-1.
- Does not see order-b-1.
- Does not see internal_note in _source.

If the license does not support DLS/FLS, do not treat the lab failure as a JSON error; check feature availability and use separate per-tenant indices in the lab instead.

### Step 5 — Test Assigning an Additional Unrestricted Role

Create a second role with only read on orders-security-lab and assign it to the same user. Re-run the query. Observe why a role without a DLS restriction widens the readable document set.

After testing, remove the unrestricted role and verify that tenant restrictions work again.

## 20. Lab 3 — Least-Privilege API Key

### Step 1 — Create the API Key

~~~http
POST /_security/api_key
{
  "name": "lab-products-reader",
  "expiration": "1d",
  "role_descriptors": {
    "lab_reader": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "products-security-lab"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  }
}
~~~

Store encoded in an environment variable or lab secret store. Never put the real value into documentation or terminal transcripts.

### Step 2 — Use the Key

Send a search request with Authorization: ApiKey and the encoded credential. Verify the search succeeds.

### Step 3 — Attempt Forbidden Operations

Use the same key to:
- Index a document.
- Delete an index.
- Create a user.

These operations must be denied if the role descriptor only grants read and the creator did not widen it.

### Step 4 — Revoke the Key

~~~http
DELETE /_security/api_key
{
  "ids": [
    "<API_KEY_ID>"
  ]
}
~~~

Retry a request with the revoked key. Verify the credential is no longer accepted.

## 21. Pre-Production Checklist

- [ ] Every workload has its own principal.
- [ ] Authentication realm and identity source are defined.
- [ ] Roles are designed by task, not by vague job titles.
- [ ] Cluster privileges are granted only when necessary.
- [ ] Index names are restricted with narrow patterns.
- [ ] Runtime services do not have superuser/manage_security.
- [ ] create_index/delete_index permissions are separated from document write permissions.
- [ ] Data streams/aliases are tested using exact access names.
- [ ] Restricted indices are not opened through wildcards.
- [ ] Role mappings accept only trusted groups/metadata.
- [ ] Direct permissions and permissions from all role mappings are verified.
- [ ] DLS/FLS licensing and effective role composition are verified.
- [ ] DLS is not widened by another unrestricted role.
- [ ] FLS uses an allowlist where possible.
- [ ] API keys have minimal role descriptors and expirations.
- [ ] API keys are stored in a secret manager with rotation.
- [ ] Old credentials are invalidated upon decommissioning.
- [ ] Positive and negative tests exist for every role.
- [ ] Appropriate audit/security logging is enabled.
- [ ] Role definitions are managed as versioned configuration.
- [ ] Java/Spring runtimes use separate credentials per environment.

## 22. Self-Check Questions

1. How do authentication and authorization differ?
2. How do roles, privileges, and principals relate to each other?
3. How do cluster privileges differ from index privileges?
4. When does a search service need view_index_metadata?
5. Why does write not imply index management?
6. Why should superuser never be granted to a business service?
7. What risks can wildcard index patterns introduce?
8. How are aliases and data streams used in names?
9. How does role mapping differ from user authentication?
10. From what sources can a native user receive roles?
11. How does DLS restrict data at the document level?
12. How does FLS restrict returned fields?
13. Why can an unrestricted read role break tenant isolation?
14. How do FLS permissions combine when a user has multiple roles?
15. Is FLS data encryption?
16. What bounds API key role descriptors?
17. Why do API keys need expiration and rotation?
18. What risks does run_as carry?
19. What does _has_privileges help verify?
20. Why must both allowed and forbidden operations be tested?
21. Why should runtime identities be separated from provisioning identities?
22. When removing a role mapping, why must other role assignment sources be checked?

### Case Study Exercise

An e-commerce platform has these workloads:
- Catalog Search API reading products only.
- Product Ingestion Worker writing products-v1-*.
- Order Reporting API reading orders-* only.
- Monitoring Agent reading cluster health and node stats.
- Security Automation creating users, roles, and API keys.
- Tenant Support Portal reading only orders belonging to assigned tenants and unable to view internal_note.

Design:

1. Separate principals for each workload.
2. Minimal cluster/index role privileges.
3. Index creation permissions separated from document write permissions.
4. Appropriate index patterns and aliases/data streams.
5. Group-based role mappings for support staff.
6. Tenant-based DLS and an FLS allowlist.
7. Checks for the risk of multiple roles widening DLS/FLS.
8. Expiring API keys for each service.
9. Separate provisioning and runtime permissions.
10. Positive/negative authorization tests.
11. Rotation, invalidation, and audit workflows.
12. Java/Spring configuration using a secret manager.

Explain why a single shared role cannot be used for all workloads, and why DLS/FLS do not replace index boundary design, identity design, and data minimization.

## 23. References

- [Role management APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-security) — creating, reading, updating, and deleting roles, users, role mappings, and API keys.
- [Built-in roles](https://www.elastic.co/docs/reference/elasticsearch/roles) — list of built-in roles and permission scopes.
- [Defining roles](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/defining-roles) — cluster, index, application, and run-as privileges.
- [Users and roles](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth) — managing users, realms, and roles.
- [Role mappings](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/role-mapping) — mapping groups and principals to roles.
- [Document and field-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level) — document/field restrictions, read-only scope, and how multiple roles combine permissions.
- [API keys](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/api-keys) — creating, bounding, inspecting, and revoking API keys.
- [Has privileges API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-has-privileges) — checking effective privileges.
- [Authenticate API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-authenticate) — identifying the principal of the current request.

**Completion criteria:** Learners can design custom roles per workload; distinguish cluster/index/application/run-as privileges; create users and role mappings; restrict permissions by index pattern; understand DLS/FLS and how multiple roles combine permissions; create and revoke expiring API keys; check effective privileges; and implement Java/Spring services with dedicated identities, secure credentials, and authorization tests covering both permitted and denied cases.
