# Authorization by Cluster, Index, Document, and Field in Elasticsearch

An order management application typically has many user types: backend services needing to write orders, dashboards reading reports only, support staff permitted to view only orders within their assigned scope, and operations teams needing to monitor cluster status. If all accounts share a single user with broad privileges, a configuration error or leaked credential can impact all data.

Elasticsearch Security provides a role-based access control (RBAC) model. Permissions are granted via **roles**, roles are assigned to users or API keys, and each privilege specifies permitted actions within a defined scope. Authorization can be applied at the cluster, index, document, and field levels. Document-level security (DLS) restricts which documents a principal can read; field-level security (FLS) restricts which fields are returned in read results.

This lesson belongs to the **Security** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. The content focuses on designing permissions using the principle of least privilege, distinguishing cluster/index scopes, and applying DLS/FLS for multi-tenant data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain RBAC and the principle of least privilege.
2. Distinguish cluster privileges from index privileges.
3. Design roles aligned with application and user responsibilities.
4. Create, read, and inspect roles using the Security API.
5. Understand how permissions combine additively when a user has multiple roles.
6. Use document-level security to restrict readable documents.
7. Use field-level security to restrict returned fields.
8. Understand how DLS/FLS combine across multiple roles.
9. Recognize the limitations of DLS/FLS for write operations and metadata.
10. Check effective privileges and run negative access tests.
11. Separate permissions across applications, dashboards, and administrators.
12. Safely integrate Elasticsearch credentials and permissions in Java/Spring.

## 2. RBAC and the Principle of Least Privilege

RBAC is a model that grants permissions through roles rather than assigning individual actions directly to each user. A role describes permitted actions; a user or API key receives permissions via assigned roles.

Authorization flow:

~~~mermaid
flowchart TD
    U["User or API key"] --> R["One or more roles"]
    R --> C["Cluster privileges"]
    R --> I["Index privileges"]
    I --> D["Document-level query"]
    I --> F["Field-level rules"]
    C --> A["Permitted cluster APIs"]
    D --> S["Readable document set"]
    F --> O["Returned fields"]
    I --> X["Operations on indices"]
~~~

The principle of least privilege requires granting only the permissions needed for the task:

- Order-writing services do not need privileges to administer users or cluster settings.
- Read-only dashboards do not need privileges to index, update, or delete documents.
- Support staff do not need permission to view internal payment fields.
- Cluster operations accounts need appropriate administrative privileges, but should not be used as application credentials.

Do not grant broad privileges such as all or manage to an application merely to avoid authorization errors during development.

## 3. Authorization Layers

Elasticsearch Security has multiple permission scopes:

| Scope | Controls | Example |
|---|---|---|
| Cluster | Cluster-wide actions | View health, manage templates, manage security |
| Index | Actions on specified indices/data streams/aliases | Search, index, update, delete |
| Document | Which documents are readable | Read only orders with tenant_id = tenant-a |
| Field | Which fields are returned | Read status and amount, but not internal_notes |

Cluster privileges and index privileges are separate groups. Having cluster monitor permission does not automatically allow reading documents in any index; having read on an index does not automatically allow changing cluster settings.

DLS/FLS add granular conditions inside index read permissions. They do not replace granting basic index privileges.

## 4. Cluster Privileges

Cluster privileges control APIs operating at the cluster level or on cluster-wide metadata. Common privileges:

| Privilege | General Purpose |
|---|---|
| monitor | Read cluster monitoring information and status |
| manage | Manage various cluster resources/settings |
| manage_security | Manage users, roles, API keys, and security settings |
| manage_api_key | Manage API keys within permitted scope |
| monitor_enrich | Monitor enrich resources |
| manage_ilm | Manage lifecycle policies |
| manage_index_templates | Manage index templates |

The privilege list and covered APIs can vary by Elasticsearch version. Consult the privilege reference for your running version before designing administrative roles.

### 4.1. Example: Cluster Monitoring-Only Role

The following role allows viewing cluster status and reading data in orders indices:

~~~http
PUT /_security/role/orders_observer
{
  "cluster": [
    "monitor"
  ],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

This role lacks manage or manage_security. An account assigned this role cannot use monitor to create users, alter roles, or update cluster settings.

### 4.2. Security Administration Privileges

The manage_security privilege is highly sensitive because it can allow modifying identities and access permissions. Grant it only to authorized administrators, not to dashboards or data-writing services.

Do not use cluster privileges to solve an index-only problem. Grant the exact index privilege on the exact index pattern.

## 5. Index Privileges

Index privileges restrict actions on the list of indices, aliases, or data streams in a role descriptor.

Common privileges:

| Privilege | Purpose |
|---|---|
| read | Read/search documents |
| write | Perform common write operations |
| index | Index documents |
| create_doc | Create new documents |
| create_index | Create indices |
| delete | Delete documents |
| delete_index | Delete indices |
| view_index_metadata | Read index metadata and mappings |
| manage | Manage indices and various related administrative operations |
| monitor | View index stats/status |

Privileges can encompass multiple lower-level actions. For example, write is broader than a single index operation. When precise boundaries are needed, consult the privilege reference rather than inferring solely from the name.

### 5.1. Orders Read-Only Role

~~~http
PUT /_security/role/orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

This role permits reading indices matching orders-*. It does not grant write, delete, or manage.

### 5.2. Order Writer Role

~~~http
PUT /_security/role/orders_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-write"
      ],
      "privileges": [
        "write"
      ]
    }
  ]
}
~~~

This example uses the orders-write alias as the write target. The application does not need administrative privileges over all orders-* indices if it is only permitted to write through the designed alias.

### 5.3. Index Creation Role

If a service truly needs to create indices, grant create_index on the exact required pattern:

~~~http
PUT /_security/role/orders_index_creator
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "create_index",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Separating index creation from document writing helps control schemas and lifecycles. In many systems, migration/deployment jobs create indices and templates, while runtime applications only write to existing indices or aliases.

## 6. Role Descriptors and Role Assignment

Roles are created via the Security API or an appropriate management UI. A role descriptor typically includes:

- cluster: list of cluster privileges.
- indices: list of index patterns, privileges, and optional DLS/FLS.
- applications: permissions for integrated applications if used.
- run_as: users the principal is allowed to impersonate under run-as.
- metadata: descriptive information for governance.

Example reading a role:

~~~http
GET /_security/role/orders_reader
~~~

Users or API keys receive permissions through assigned/configured roles. User creation and password management should follow your organization's security workflow; never include real passwords in lessons, source code, or logs.

### 6.1. Permissions Combine Additively

If a user has multiple roles, effective permissions are typically the union of granted permissions. A restrictive role does not reduce broad permissions granted by another role.

For example:

- Role A grants read on orders-2026-*.
- Role B grants write on orders-*.
- A user with both A and B will have read/write permissions on overlapping indices according to the respective privileges.

You cannot create a deny role to revoke permissions granted by another role. To reduce permissions, remove or narrow the broad role.

## 7. Authorizing by Index Pattern, Alias, and Data Stream

Index patterns group permissions by dataset:

- orders-read-* for readable data.
- orders-write for the write alias.
- audit-* for audit events.
- app-logs-* for logs.

Example:

~~~http
PUT /_security/role/audit_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "audit-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

A role applies only to resources matching names. Verify the actual aliases/data streams used by the application and do not grant broader patterns than intended.

If an application writes through an alias, permissions must match the alias and target index according to API behavior. For data streams, use the appropriate privilege for write/create operations and permissions on the data stream/backing indices as designed. Test against the exact endpoints the application will call.

## 8. Document-Level Security (DLS)

DLS restricts which documents a user can read in an index. DLS is configured inside a role descriptor using a JSON query represented as a string.

For example, orders data has a tenant_id field. Staff for tenant-a can only read documents belonging to tenant-a.

### 8.1. Creating a Tenant-Scoped DLS Role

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
      "query": "{\"term\":{\"tenant_id\":\"tenant-a\"}}"
    }
  ]
}
~~~

The DLS query acts as a filter over the documents the principal can read. Searches by tenant-a only see documents where tenant_id is tenant-a.

### 8.2. DLS with Multiple Conditions

You can use a bool query to combine tenant, status, and other conditions:

~~~http
PUT /_security/role/tenant_a_active_orders_reader
{
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": "{\"bool\":{\"filter\":[{\"term\":{\"tenant_id\":\"tenant-a\"}},{\"term\":{\"status\":\"active\"}}]}}"
    }
  ]
}
~~~

DLS queries use Query DSL. Ensure referenced fields have consistent mappings and data across all indices matching the pattern.

### 8.3. DLS Applies to Reads

DLS restricts documents in supported read/search operations. Do not use DLS to restrict which documents a user can index, update, or delete. If a principal has write privileges, control writes via privileges, aliases, the application, or separate index models.

For example, a read-only role avoids confusion: the DLS query restricts visible documents, while write permissions are not granted at all.

## 9. Field-Level Security (FLS)

FLS restricts which fields a user is allowed to read in results. You can use grant to specify permitted fields and except to exclude fields from the granted set.

For example, support staff can view order_id, tenant_id, status, and amount, but cannot view internal_notes:

~~~http
PUT /_security/role/orders_support_reader
{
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
          "amount",
          "created_at"
        ],
        "except": [
          "internal_notes"
        ]
      }
    }
  ]
}
~~~

With grant, only listed fields are returned within FLS scope. Wildcards can describe groups of fields, but check carefully because newly added fields might accidentally match a wildcard.

### 9.1. Grant and Except

Example permitting most fields while excluding confidential data:

~~~json
{
  "grant": [
    "*"
  ],
  "except": [
    "internal_notes",
    "payment.card_number",
    "payment.token"
  ]
}
~~~

When using except, inspect nested/object mappings and field naming. Do not assume all new fields are hidden if the grant rule uses a wildcard.

### 9.2. FLS Is Not Write Validation

FLS controls readable fields in supported operations. It does not replace mappings, validation, or write rules. Do not grant write privileges to a user and expect FLS to prevent writing to sensitive fields.

If writable fields must be restricted, design business APIs that accept only permitted fields, use appropriate roles/privileges, and validate payloads at the application layer. Test specific write APIs on your running Elasticsearch version.

## 10. Combining DLS and FLS

DLS and FLS can be declared in the same index privilege entry:

~~~http
PUT /_security/role/tenant_a_support_reader
{
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": "{\"term\":{\"tenant_id\":\"tenant-a\"}}",
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "amount",
          "created_at"
        ],
        "except": [
          "internal_notes",
          "payment.*"
        ]
      }
    }
  ]
}
~~~

This role restricts documents to tenant-a and limits readable fields. It fits a read-only persona such as a support dashboard.

### 10.1. DLS/FLS with Multiple Roles

This deserves special attention. Permissions from multiple roles combine:

- DLS queries from roles on the same index are combined with OR.
- FLS grants from roles are unioned; a role granting broader read permissions can nullify field restrictions from another role.
- If a role permits reading without a DLS restriction on the same index, the user may gain broader document read access than expected.

For example, a user has:

- Role tenant-a: reads only tenant-a.
- Role tenant-b: reads only tenant-b.

The two DLS conditions allow reading documents from tenant-a or tenant-b. If the user also holds a broad read role on orders-*, tenant constraints may no longer restrict access as intended.

Do not assign multiple DLS/FLS roles to a user without verifying overall effective permissions.

### 10.2. Avoiding Unintended Role Overlaps

Separate roles by clear personas:

- tenant-a-support: tenant-a DLS, FLS for support screens.
- tenant-b-support: tenant-b DLS, FLS for support screens.
- orders-admin-reader: intentionally broad read access.

Do not assign an admin reader role to a tenant user just to let them see one extra field. Create a narrow role matching the exact requirement.

## 11. Limitations and Testing Points for DLS/FLS

DLS/FLS is a strong read-control layer, but should not be treated as a replacement for all security boundaries:

1. DLS does not restrict write, update, or delete operations.
2. FLS is not a validation mechanism for write payloads.
3. Permissions combine additively; broad roles can override restrictive roles.
4. DLS/FLS can affect query, aggregation, and cache performance; benchmark realistic workloads.
5. Some APIs or features may have compatibility limits depending on version, subscription, and deployment type.
6. DLS queries depend on mappings and fields existing across indices matching the pattern.
7. Index metadata, aliases, field mappings, or statistics may require separate privileges and do not equate to document access.

FLS primarily controls returned fields. Do not treat hiding a field in responses as proof that users cannot infer information from queries, aggregations, sorting, errors, or other APIs. For highly sensitive data, test side channels and consider separating indices or services along security boundaries.

DLS/FLS availability and specific limits depend on Elasticsearch version and subscription/deployment. Confirm against official documentation for your running version before relying on it as a compliance boundary.

## 12. Checking Effective Privileges

Defining a role correctly is not enough; check the final permissions of a principal after all roles are combined.

### 12.1. Viewing the Current Principal's Privileges

~~~http
GET /_security/user/_privileges
~~~

The API returns effective privileges of the authenticated user. Use it to inspect cluster, index, and application privileges.

### 12.2. Checking Specific Actions

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": [
        "orders-2026"
      ],
      "privileges": [
        "read",
        "write",
        "delete"
      ]
    }
  ]
}
~~~

The response indicates whether the principal holds each requested privilege. This API checks privileges and does not replace testing DLS/FLS results on sample data.

### 12.3. Testing Reads and Writes

For each persona, test both allowed and denied cases:

- Search an index within the granted pattern.
- Search an index outside the pattern.
- Read a document belonging to the allowed tenant.
- Read a document belonging to another tenant.
- Read granted fields.
- Verify excluded fields are hidden.
- Attempt index/update/delete when the role only has read.
- Attempt a cluster API when the role has no cluster privileges.

Tests that only verify valid requests succeed are insufficient. You must prove unauthorized requests are actually denied or do not leak data.

## 13. Designing Roles by Persona

Example permission matrix for an orders system:

| Persona | Cluster | Index | DLS/FLS |
|---|---|---|---|
| Order API | No broad cluster privileges needed | write on alias orders-write | Not needed |
| Dashboard | monitor if health needed; read on orders-* | read | Can be scoped per dashboard |
| Tenant support | Not needed | read on orders-* | DLS by tenant, FLS by field |
| Data migration job | Permissions needed for specific migration | read/write or create_index on narrow pattern | Usually not needed |
| Security administrator | manage_security per responsibility | Grant extra only when needed | Manages roles/policies |
| Cluster operator | monitor/manage per task | Index privileges per operational task | Never use application credentials |

### 13.1. Separating Writers and Readers

A service often needs to write documents without searching all data. A dashboard often needs to read without writing. Using two separate roles reduces impact if a credential leaks.

### 13.2. Separating Deploy and Runtime Permissions

Deploy pipelines may need to create index templates, ILM policies, or indices. Runtime services usually only need to write to an already created alias or data stream. Separate the two credentials to avoid granting administrative permissions to request-serving processes.

### 13.3. Tenant Isolation

DLS can support tenant isolation when multiple tenants share an index. The tenant identifier must be written reliably and clients must not be able to alter it to another tenant. If tenant_id is sent directly by the client without backend verification, DLS cannot fix that broken trust boundary.

For strict isolation requirements, consider separate indices, separate clusters, or separate service boundaries. Choose the model based on sensitivity, cost, and operational requirements.

## 14. Managing Roles Safely

Role management operations:

~~~http
GET /_security/role
GET /_security/role/orders_reader
~~~

Create or update a role with PUT:

~~~http
PUT /_security/role/orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ],
  "metadata": {
    "owner": "orders-platform",
    "purpose": "Read-only access for order dashboards"
  }
}
~~~

Delete a role when no longer used:

~~~http
DELETE /_security/role/orders_reader
~~~

Before deleting or editing a role, check dependent users/API keys and assess impact. Manage roles via source-controlled configuration or reviewed deployment pipelines to avoid untracked manual changes.

## 15. API Keys and Least Privilege for Applications

API keys can serve as service-to-service credentials. When creating an API key, role descriptors limit the permissions granted to the key under API key rules; effective permissions are bounded by the creating principal's permissions and the specified role descriptors.

Illustrative example creating a read-only key:

~~~http
POST /_security/api_key
{
  "name": "orders-dashboard",
  "role_descriptors": {
    "orders_dashboard_reader": {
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
  }
}
~~~

The response contains the API key secret. Display/store the secret only via secure secret management; never put secrets into source control, logs, tickets, or learning materials. Revoke keys when services no longer need them or upon suspected compromise.

An API key is not a way to escalate permissions beyond the creating principal. Always verify effective privileges and test real APIs with the newly created key.

## 16. Integrating Java API Client and Spring Data Elasticsearch

The Java API Client supports authenticating with API keys or other authentication mechanisms deployed in the cluster. Example creating a transport with an API key:

The create API key response has an encoded field containing the Base64-encoded ID and secret pair. When passing the encoded field into the factory, do not Base64-encode it a second time.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.elasticsearch.client.RestClient;
import org.apache.http.HttpHost;

public class ElasticsearchClientFactory {
    public static ElasticsearchClient create(
            String endpoint,
            String encodedApiKey) {
        Header authorization = new BasicHeader(
                "Authorization",
                "ApiKey " + encodedApiKey);

        RestClient restClient = RestClient.builder(
                        HttpHost.create(endpoint))
                .setDefaultHeaders(new Header[]{authorization})
                .build();

        ElasticsearchTransport transport = new RestClientTransport(
                restClient,
                new JacksonJsonpMapper());

        return new ElasticsearchClient(transport);
    }
}
~~~

This example demonstrates the ApiKey header and should be adapted to the Java API Client/low-level REST client version in your project. In production, retrieve the API key from a secret manager or securely managed environment variable; never hardcode keys in source code.

With Spring Data Elasticsearch, configure the client using the service's credentials. Repositories and ElasticsearchOperations execute under the permissions of that credential. Never put an admin account in application.yml. Separate credentials per service or workload so each component holds only the permissions it needs.

## 17. TLS, Credentials, and Secret Management

Proper authorization is insufficient if credentials travel over an unprotected network.

- Use HTTPS/TLS for client connections to Elasticsearch.
- Verify certificates and hostnames; never disable TLS checks in production.
- Store passwords/API keys in a secret manager or secret injection mechanism.
- Rotate credentials and revoke unused ones.
- Never log Authorization headers or API keys.
- Use separate accounts for each application, job, and dashboard.
- Monitor audit/security logs per cluster policy.

Never share one admin credential across every service. If one service is compromised, scoped permissions limit the blast radius.

## 18. Auditing and Monitoring Access

Depending on version, subscription, and deployment, Elasticsearch can provide audit logging for security events. Audit logs assist in investigating:

- Who authenticated.
- Which requests were denied and for what permission.
- User/role/API key changes.
- Access to sensitive resources.

Audit logging can add data volume and operational overhead. Select appropriate events, protect the logs, and define retention. Do not store credentials or unnecessary sensitive contents in the audit pipeline.

## 19. Workflow for Designing and Testing Permissions

A practical workflow:

1. List personas: writer service, reader dashboard, support, operator, and security admin.
2. List the APIs each persona needs to call.
3. Identify target indices/aliases/data streams.
4. Select minimal cluster and index privileges.
5. Determine whether DLS/FLS are needed.
6. Design DLS queries based on trusted tenant fields.
7. Design FLS around fields that truly need to be displayed.
8. Check for overlapping roles and additive permissions.
9. Create roles in a test environment.
10. Assign roles/API keys to test principals.
11. Check effective privileges.
12. Run positive tests and negative tests.
13. Test queries, aggregations, sorts, and related metadata APIs.
14. Benchmark DLS/FLS on near-production data.
15. Place role definitions under version control and review workflows.
16. Monitor, review, and revoke permissions no longer needed.

## 20. Common Mistakes

**Mistake 1 — Using one admin user for every application.** A leaked credential can allow modifying security and cluster settings.

**Mistake 2 — Thinking a narrow role overrides a broad role.** Permissions are additive; you must remove the overly broad role.

**Mistake 3 — Restricting indices but forgetting documents.** Users can read all tenants in an index without DLS or another data boundary.

**Mistake 4 — Thinking DLS blocks writes too.** DLS restricts readable documents; writes require separate privileges and controls.

**Mistake 5 — Thinking FLS is write-field validation.** FLS does not replace payload validation and write authorization.

**Mistake 6 — Assigning an extra broad read role to a DLS user.** A broad role can eliminate the intended DLS restriction.

**Mistake 7 — Using FLS wildcards without checking.** Newly added fields may accidentally be granted.

**Mistake 8 — Letting the client decide the Tenant ID.** DLS is only trustworthy when tenant identity is authenticated and attached by a trusted component.

**Mistake 9 — Skipping negative test cases.** You must prove users cannot read out-of-scope indices, documents, or fields.

**Mistake 10 — Treating has_privileges as full DLS/FLS testing.** That API checks privileges; actual queries are required to verify document and field output.

**Mistake 11 — Granting manage so the app can create indices conveniently.** Separate deploy privileges from runtime privileges.

**Mistake 12 — Hardcoding API keys.** Secrets must be managed, rotated, and revoked.

## 21. Practice Exercises

### Exercise 1 — Read-Only Role

Create orders_reader with read and view_index_metadata on orders-*.

**Expected outcome:** search succeeds; index/update/delete are denied.

### Exercise 2 — Writer Role

Create orders_writer with only write on the orders-write alias. Attempt writing via the alias and attempting out-of-scope index administration.

**Expected outcome:** the service can write only to the granted resource.

### Exercise 3 — Cluster Monitor

Create a role with monitor and read cluster health. Attempt calling the Security API or cluster settings to confirm no administrative permissions exist.

**Expected outcome:** distinguish monitor from manage/manage_security.

### Exercise 4 — Tenant-Based DLS

Create data for tenant-a and tenant-b. Assign the DLS role for tenant-a and run a search.

**Expected outcome:** only tenant-a documents appear.

### Exercise 5 — Support FLS

Create a role granting only order_id, status, and amount while excluding internal_notes. Inspect the document response.

**Expected outcome:** out-of-scope fields are not returned.

### Exercise 6 — Combining DLS and FLS

Create a role with both a tenant query and field_security. Check documents and fields.

**Expected outcome:** both read restriction layers apply simultaneously.

### Exercise 7 — Overlapping Roles

Assign both the tenant-a role and a broad read role to the same user. Re-check the results.

**Expected outcome:** observe how broad permissions can nullify DLS/FLS restrictions.

### Exercise 8 — Checking Effective Permissions

Use _security/user/_privileges and _security/user/_has_privileges, then perform actual search/write operations.

**Expected outcome:** distinguish privilege checks from DLS/FLS output verification.

### Exercise 9 — API Keys

Create an API key for the dashboard with a read-only role descriptor. Use the key to run a search, then invalidate the key in the lab.

**Expected outcome:** application credentials have scoped permissions and can be revoked.

## 22. Self-Check Questions

1. What is RBAC?
2. Which risks does least privilege help reduce?
3. How do cluster privileges differ from index privileges?
4. How does monitor differ from manage_security?
5. What types of operations are read and write used for?
6. Why should deploy credentials be separated from runtime credentials?
7. How do permissions from multiple roles combine?
8. What type of access does DLS restrict?
9. Where is the DLS query declared in a role descriptor?
10. Why must tenant_id be attached by a trusted component?
11. How do FLS grant and except differ?
12. Can DLS and FLS be declared together?
13. How do DLS queries across multiple roles on the same index combine?
14. How can a broad read role affect DLS/FLS?
15. Why does DLS not replace write authorization?
16. Why is FLS not write validation?
17. What does _has_privileges check?
18. Why are negative tests necessary?
19. Whose permissions bound an API key role descriptor?
20. Why should credentials never be hardcoded in applications?

## 23. Key Takeaways

Elasticsearch RBAC grants permissions through roles. Cluster privileges control cluster-level APIs; index privileges control operations on indices, aliases, or data streams. Permissions from multiple roles are additive, so a broad role can negate the restrictions of a narrow role.

DLS restricts readable documents via Query DSL; FLS restricts returned fields. They do not replace write authorization, validation, or application-layer security boundaries. Design roles by persona, use narrow index patterns, check DLS/FLS across overlapping roles, verify effective permissions, and always run both positive and negative tests. Protect credentials with TLS and secret management, and separate application accounts from administrative accounts.
