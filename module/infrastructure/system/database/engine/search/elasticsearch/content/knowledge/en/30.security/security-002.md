# Authentication with Accounts, API Keys, and Service Accounts

## 1. Authentication and Authorization Are Two Distinct Steps

When an application calls Elasticsearch, the cluster needs to answer two questions: who is sending the request, and what is that identity allowed to do?

- **Authentication** verifies the identity of the person or service sending the request.
- **Authorization** checks whether the roles and privileges of that identity permit performing the operation.

For example, an application sends a request to search orders. Elasticsearch might successfully authenticate the `orders_api` account, yet if the account's role only permits reading `products-*`, requests to `orders-*` are still denied.

Elasticsearch supports multiple ways to send authentication credentials over HTTP:

| Mechanism | HTTP Authorization Scheme | Use Case |
|---|---|---|
| Username and password | `Basic` | Users, administrators, or application accounts in an appropriate realm. |
| API key | `ApiKey` | Applications, jobs, or clients needing a dedicated credential with scoped permissions and a manageable lifecycle. |
| Bearer token | `Bearer` | Tokens from a token service or service account tokens. |

This lesson belongs to the **Security** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and integrating Java or Spring Data Elasticsearch. Proper authentication enables applications and operators to access the cluster with the exact permissions needed.

After this lesson, you will be able to create dedicated users and roles, send Basic authentication, create scoped API keys, use service account tokens for appropriate integrations, inspect the authenticated identity, and revoke credentials when no longer in use.

## 2. Realms Verify User Identity

Elasticsearch uses an **authentication realm** to verify who sent a request. A realm is an identity source and authentication mechanism, for example:

- `native`: stores users in Elasticsearch's security index and manages them via Security APIs or Kibana.
- `file`: reads users from configuration files on each node; suitable only for deployment types supporting file realms such as self-managed and ECK.
- `ldap` or `active_directory`: integrates with enterprise identity systems.
- `pki`: authenticates based on X.509 certificates.
- Other built-in realms may support SAML, OpenID Connect, or Kerberos depending on architecture and deployment.

The native realm is built-in and enabled by default in standard configurations unless disabled or modified in the realm chain. With the native realm, users and roles are managed centrally within the cluster.

A realm only determines who the user is. Access rights are subsequently determined by the roles the user receives directly or through role mappings.

## 3. User Accounts, Roles, and Privileges

Do not assign permissions ad hoc per request. Design roles by responsibility, then assign roles to users.

For example:

```text
User: orders_api
  └── Role: orders_reader
        ├── Index pattern: orders-*
        └── Privileges: read, view_index_metadata
```

A role can contain:

- **Cluster privileges**: permissions at the cluster level, such as `monitor`, `manage_security`, `manage_api_key`.
- **Index privileges**: permissions on indices or data streams, such as `read`, `write`, `create_index`, `view_index_metadata`.
- **Application privileges**: permissions defined by integrated applications.
- **Run-as privileges**: allow executing requests as another user in supported deployments.

A user can have multiple roles. Effective permissions are the union of permissions granted across roles, so a broad role can negate the restrictions of a narrow role.

Follow least privilege: grant the exact index patterns and operations the application needs. Never use the `superuser` or `all` role for read-only accounts.

## 4. Creating a Read-Only Role for an Application

Create the `orders_reader` role allowing only reading `orders-*` indices and viewing necessary metadata:

```http
PUT /_security/role/orders_reader
{
  "description": "Read access to order indices for the orders API",
  "cluster": [],
  "indices": [
    {
      "names": ["orders-*"],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
```

Explanation:

- `cluster: []`: the role grants no cluster privileges.
- `names`: the index pattern the role is allowed to access.
- `read`: allows appropriate document read operations.
- `view_index_metadata`: allows viewing metadata needed for certain read and index discovery operations.

If an application needs to write documents, create a separate role with specific privileges such as `index`, `create_doc`, or `write` depending on the behavior. Do not grant `all` just to make a write request work.

Role management APIs require the `manage_security` cluster privilege. The Role API is the recommended way to manage roles in the native realm; roles defined in files cannot be modified via this API.

## 5. Creating a User in the Native Realm

Once the role exists, create the application user:

```http
POST /_security/user/orders_api
{
  "password": "REPLACE_WITH_A_STRONG_PASSWORD",
  "roles": [
    "orders_reader"
  ],
  "full_name": "Orders API",
  "email": "orders-api@example.com",
  "enabled": true
}
```

Key properties:

- `password`: the user's password; transmitted over HTTPS.
- `roles`: the list of roles assigned to the user.
- `full_name`, `email`: optional descriptive information.
- `enabled`: enables or disables the user.

Creating users requires appropriate security management privileges, typically `manage_security`. Only administrative accounts should be granted this privilege.

Never put real passwords into documentation, source code, Git, shell history, or logs. In the example, `REPLACE_WITH_A_STRONG_PASSWORD` is only a placeholder.

## 6. Sending Basic Authentication

Basic authentication encodes the string `username:password` in Base64 and sends it in an HTTP header:

```http
Authorization: Basic <base64(username:password)>
```

Example using curl:

```bash
curl --user 'orders_api' 'https://es.example.com:9200/orders-2026/_search'
```

With the command above, curl prompts for the password interactively instead of placing the password directly on the command line.

Base64 is merely encoding, not secure encryption. If a request travels over unencrypted HTTP, anyone observing traffic can recover the username and password. Always use HTTPS with certificates trusted by the client.

Never pass credentials in query strings or URLs. URLs often appear in access logs, proxy logs, browser history, and observability systems.

Basic auth suits administrative operations or environments requiring a user identity, whereas production applications should use dedicated service accounts with restricted roles and centralized secret management.

## 7. Built-in Users and Administrative Accounts

Elasticsearch includes built-in users for administration or internal component-to-component communication. Common examples:

- `elastic`: superuser for bootstrapping and emergency administration.
- `kibana_system`: system account that Kibana can use in compatible configurations.
- Other system accounts for Beats, Logstash, or Stack components depending on the version.

Never use `elastic` for regular applications. If the superuser credential is compromised, the entire cluster can be taken over.

For modern Kibana integrations, the `elastic/kibana` service account and service account tokens are purpose-built for Kibana-to-Elasticsearch communication. Exact configuration depends on version and deployment method.

Built-in users, service accounts, and application users are distinct identity types. Do not change passwords of internal accounts or modify system roles without understanding which components use those credentials.

## 8. Verifying the Authenticated Identity

Use the Authenticate API:

```http
GET /_security/_authenticate
```

The API returns identity details for the current request, which may include:

- `username`: username or principal.
- `roles`: assigned roles.
- `authentication_realm`: realm that authenticated the user.
- `lookup_realm`: realm used to look up user details.
- `authentication_type`: authentication type.
- API key or token details if the request used those credentials.

Abbreviated example response:

```json
{
  "username": "orders_api",
  "roles": [
    "orders_reader"
  ],
  "authentication_realm": {
    "name": "native",
    "type": "native"
  },
  "authentication_type": "realm"
}
```

Actual responses contain additional fields and can differ by credential type. The API returns HTTP 401 if the request cannot be authenticated.

The Authenticate API is very useful when debugging: instead of guessing which user an application is using, check the exact identity and realm that Elasticsearch sees.

## 9. What Is an API Key?

An API key is a dedicated credential generated by Elasticsearch so clients can authenticate without re-sending a user's username and password.

An API key consists of:

- `id`: identifier used to manage or revoke the key.
- `api_key`: the secret portion of the key.
- `encoded`: Base64 string of `id:api_key`, used directly in the HTTP Authorization header.
- `name`, metadata, and expiration if configured.

API keys are created by the API key service. An API key does not hold arbitrary permissions on its own: its effective permissions are bounded by the creating user's permissions and the role descriptors assigned to the key.

Using a separate key per application or environment allows independent lifecycle management. For example, `orders-api-prod`, `orders-api-staging`, and `nightly-report` should each use separate keys so any credential can be revoked without affecting other components.

## 10. Creating a Scoped API Key

The current user needs the `manage_own_api_key` privilege to create an API key for themselves.

Example creating a key that only reads `orders-*` indices with a 30-day expiration:

```http
POST /_security/api_key
{
  "name": "orders-api-prod",
  "expiration": "30d",
  "role_descriptors": {
    "orders_reader_key": {
      "cluster": [],
      "indices": [
        {
          "names": ["orders-*"],
          "privileges": [
            "read",
            "view_index_metadata"
          ],
          "allow_restricted_indices": false
        }
      ]
    }
  },
  "metadata": {
    "application": "orders-api",
    "environment": "production"
  }
}
```

A successful response looks like:

```json
{
  "id": "API_KEY_ID",
  "name": "orders-api-prod",
  "expiration": 1790000000000,
  "api_key": "API_KEY_SECRET",
  "encoded": "BASE64_ENCODED_ID_AND_SECRET"
}
```

Values in the response are illustrative only. Save `encoded` into your secret manager immediately upon creation; the secret cannot be recovered from the ID once the initial response is discarded.

If `expiration` is omitted, the API key does not expire by default. For application credentials, always set an expiration and maintain a rotation schedule.

## 11. API Keys Cannot Grant More Permissions Than Their Owner

When creating an API key, Elasticsearch combines two permission sources:

1. The role descriptors specified for the API key.
2. A snapshot of the owning user's permissions at the time of creation or update.

Effective permissions are the **intersection of the two permission sets**. An API key cannot exceed the permissions held by its owner.

If `role_descriptors` is omitted or passed as an empty object, the API key inherits the creating user's permission snapshot at creation time. This is convenient but easily over-privileges the key if the user holds multiple roles.

For example, suppose a user can read `orders-*` and administer several other indices. Creating a key without role descriptors can give the key the user's entire permission snapshot. Therefore, always specify explicit role descriptors for application keys.

An API key created using another API key cannot be granted privileges. Elasticsearch rejects creating a child key with privileges; if a child key is created without privileges, it cannot call protected APIs.

## 12. Using an API Key in Requests

API keys use the `ApiKey` scheme and the `encoded` value in the header:

```http
Authorization: ApiKey <encoded-api-key>
```

Example:

```bash
curl -H 'Authorization: ApiKey REPLACE_WITH_ENCODED_KEY'   'https://es.example.com:9200/orders-2026/_search'
```

Do not use the raw `api_key` field alone as the header value. Use the `encoded` field returned by the create API key call, or properly encode the `id:api_key` pair yourself.

API keys suit applications, automation scripts, and clients needing credentials independent of user passwords. Never share one key across unrelated applications, as doing so prevents isolating impact during revocation.

## 13. Inspecting and Auditing API Keys

You can query API keys by ID, name, or management criteria via Security APIs. For example, finding a key by name:

```http
GET /_security/api_key?name=orders-api-prod
```

Or using the Query API to filter keys by condition:

```http
POST /_security/_query/api_key
{
  "query": {
    "term": {
      "name": {
        "value": "orders-api-prod"
      }
    }
  }
}
```

When reviewing permissions, check:

- `username` and `realm`: owner of the key.
- `role_descriptors`: permissions assigned to the key.
- `limited_by`: the owner's permission snapshot bounding the key.
- `expiration`: expiration timestamp, if set.
- `invalidated`: whether the key has been revoked.

Do not inspect only the role descriptor. Effective permissions must be evaluated against both `role_descriptors` and `limited_by`.

## 14. Revoking API Keys

When an application is decommissioned, a key is leaked, or a credential needs rotation, invalidate the key:

```http
DELETE /_security/api_key
{
  "id": "API_KEY_ID"
}
```

You can invalidate by name or by owner if the account has appropriate privileges. Common privileges include:

- `manage_own_api_key`: manages only keys owned by the current user.
- `manage_api_key`: broader management of REST API keys.
- `manage_security`: general security administration, including other key types within API scope.

An invalidated key cannot authenticate new requests. Key metadata may remain queryable for a retention period before Elasticsearch automatically deletes the record.

Safe rotation workflow:

1. Create a new key with appropriate permissions and expiration.
2. Update the secret in the application.
3. Verify the application is using the new key.
4. Invalidate the old key.
5. Monitor logs and authentication errors after the cutover.

## 15. What Is a Service Account?

A service account is an identity intended for an external service connecting to Elasticsearch. Unlike individual users, a service account has a predefined set of privileges for a specific integration role.

Examples:

- `elastic/kibana`: Kibana communicating with Elasticsearch.
- `elastic/fleet-server`: Fleet Server communicating with Elasticsearch.
- Additional service accounts may be provided depending on integrations and version.

Service accounts are predefined in code and are always enabled, but cannot authenticate until a service account token is created.

Service accounts are not intended for end-user logins. Never use an `elastic/kibana` token for a business backend just because it works; it holds privileges tailored to Kibana's role, not your application's needs.

If a business application needs index read/write access, creating a dedicated user or a scoped API key is usually more appropriate.

## 16. Creating a Service Account Token

Create a token for the `elastic/kibana` service account:

```http
POST /_security/service/elastic/kibana/credential/token/kibana-prod-1
```

The token name must be unique within that service account. The API returns the credential token in the response; keep the token secret and store it in a secret manager.

Service tokens are used with Bearer authentication:

```http
Authorization: Bearer <service-account-token>
```

Example API call:

```bash
curl -H 'Authorization: Bearer REPLACE_WITH_SERVICE_TOKEN'   'https://es.example.com:9200/_security/_authenticate'
```

Creating tokens requires the `manage_service_account` privilege for built-in service accounts in the `elastic` namespace. For user-managed service account types in supported versions, privilege requirements may differ; check the API reference for your running version.

## 17. Service Account Tokens Do Not Expire Automatically

Service account tokens do not have automatic expiration. When a token is no longer needed, you must explicitly delete it.

Example deleting token `kibana-prod-1`:

```http
DELETE /_security/service/elastic/kibana/credential/token/kibana-prod-1
```

The response can return `found: true` if the token was deleted successfully.

Multiple tokens can be created for the same service account. This gives each instance of the same service its own credential; if one instance is compromised, its token can be deleted without sharing or rotating credentials across all instances.

Do not store service tokens in public configuration files or repositories. Because tokens do not expire automatically, track the owner, purpose, creation time, and revocation procedure.

## 18. Comparing API Keys, Users, and Service Accounts

| Criterion | User + Password | API Key | Service Account Token |
|---|---|---|---|
| Identity | User or service account in a realm | Credential representing bounded owner permissions | A specific integrated service |
| Scheme | Basic | ApiKey | Bearer |
| Permissions | User's roles | Intersection of role descriptor and owner permissions | Fixed privileges of the service account |
| Expiration | Passwords have no automatic expiration by default | No expiration by default; expiration can be set | Does not expire automatically |
| Revocation | Disable/delete user or change password | Invalidate key | Delete token |
| Best suited for | Operators, end users, or app accounts needing a user identity | Applications, jobs, clients | Stack integrations like Kibana or Fleet Server |
| Customizing permissions | Assign roles | Role descriptors bounding owner permissions | Privileges cannot be customized like regular user roles |

No single credential fits every scenario. Choose based on the identity being represented, required permissions, rotation capabilities, and deployment type.

## 19. Troubleshooting 401 and 403 Errors

Two common errors:

| HTTP Status | Meaning | What to Check |
|---|---|---|
| `401 Unauthorized` | Request was not authenticated | Check header scheme, credential, expiration, revoked token, TLS, and realm. |
| `403 Forbidden` | Identity authenticated, but lacks sufficient privileges | Check roles, index patterns, cluster privileges, and API key limits. |

Use the Authenticate API to verify the current user/realm:

```http
GET /_security/_authenticate
```

Then inspect the role:

```http
GET /_security/role/orders_reader
```

For API keys, check both `role_descriptors` and `limited_by`. For service accounts, verify the token belongs to the right namespace/service and the service account matches the intended integration.

Never fix a 403 by immediately granting `superuser`. Identify the exact privilege the API requires and grant only the smallest necessary scope.

## 20. Protecting Credentials in Applications

Credentials are secrets that grant access to data. Key practices:

- Use HTTPS and verify Elasticsearch's certificate.
- Store passwords, API keys, and service tokens in a secret manager or platform secret management mechanism.
- Do not commit credentials to Git, Docker images, frontend bundles, or public configuration files.
- Do not log Authorization headers or include them in traces.
- Use separate credentials for development, staging, and production.
- Set expirations on API keys and schedule rotation.
- Delete service account tokens when an instance or integration ends.
- Track owner, purpose, environment, and creation time for every credential.
- Grant least privilege to users/roles and API keys.
- Have an incident response process if a secret leaks: rotate, invalidate, inspect audit logs, and reconcile access.

Base64 in Basic auth or the API key `encoded` field is not secret encryption. Protecting transport with TLS and securing secret storage are mandatory.

## 21. Deployment Differences

User and service account management capabilities depend on the deployment model:

| Deployment | Notes |
|---|---|
| Self-managed | Supports native and file realms; file realm requires syncing user/role files across nodes. |
| ECK | Can use native and file realms; manage secrets/configs via Kubernetes and the operator. |
| Elastic Cloud Hosted / ECE | Uses user, role, API key, and service account mechanisms provided by the deployment; some node-level settings are platform-managed. |
| Elasticsearch Serverless | Uses authentication and permission mechanisms supported by Serverless; file-based realms/roles are unavailable. Non-operator users can only create/delete service tokens for `elastic/fleet-server` and `elastic/fleet-server-remote`; other service accounts require an operator. |

Do not assume a self-managed configuration applies verbatim on Serverless or Cloud Hosted. Consult the corresponding API reference and deployment documentation.

## 22. Credential Lifecycle Operations

A credential management workflow should have clear steps:

1. **Create identity**: purpose-built user, API key, or service account token.
2. **Grant permissions**: create minimal roles/role descriptors.
3. **Distribute secret**: store in a secret manager and expose only to the workload needing it.
4. **Verify**: call the Authenticate API and test operations within scope.
5. **Monitor**: track owner, expiration, usage, and authentication errors.
6. **Rotate**: create the new credential, switch the client, verify, and then revoke the old credential.
7. **Revoke**: disable user, invalidate API key, or delete service token when no longer needed.
8. **Reconcile**: check logs to confirm the old credential is no longer used.

Creating the new credential before revoking the old one enables zero-downtime rotation. However, keep the overlap window where both credentials are active as short as possible to reduce exposure.

## 23. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Basic auth returns 401 | Wrong password, disabled user, or realm failed to authenticate. | Use Authenticate API, check realm and user status. |
| Basic auth works over HTTP but fails over HTTPS | Client does not trust certificate or hostname mismatches. | Install proper CA and verify certificate; never disable TLS checks in production. |
| User logs in but index read returns 403 | Role lacks privileges or index pattern does not match. | Inspect roles and index privileges. |
| Cannot create API key | Missing `manage_own_api_key` or API key service unavailable. | Check privileges and security service configuration. |
| API key has broader permissions than expected | Key created without role descriptors so it inherited owner's permission snapshot. | Create a new key with scoped role descriptors; inspect `limited_by`. |
| API key cannot access index despite read in role descriptor | Owner lacks matching permissions or key expired/invalidated. | Inspect `limited_by`, expiration, and key status. |
| API key fails with wrong header | Used raw `api_key` instead of encoded `id:api_key`. | Use the `encoded` field with the `ApiKey` scheme. |
| Cannot create service token | Wrong service principal or missing `manage_service_account`. | Check namespace/service and privileges. |
| Service token fails after rotation | Client still uses old token or token was deleted. | Update secret, verify Bearer header, and check token lifecycle. |
| Token still exists after service shutdown | Service account tokens do not expire automatically. | Delete token with the Delete Service Account Tokens API. |
| Serverless rejects token creation for non-Fleet service | Serverless operator permission restrictions. | Use supported integration mechanisms or request an operator to act. |
| Request returns 403 after successful authentication | Authentication succeeded, but authorization is insufficient. | Find the required privilege; never grant superuser to bypass the error. |

## 24. Practice Exercises

**Exercise 1 — Authentication and authorization.** A user authenticates successfully but queries an index outside their role scope and receives 403. Which step failed?

*Answer:* Authorization. The identity is valid, but the role does not grant permission for that index.

**Exercise 2 — Realms.** Where does the native realm store users?

*Answer:* In Elasticsearch's security index; users are managed using Security APIs or Kibana.

**Exercise 3 — Least privilege.** An application only reads `orders-*`. Which privileges should be granted?

*Answer:* `read` on `orders-*`, plus `view_index_metadata` if the application needs to inspect index metadata. Do not grant `all` or `superuser`.

**Exercise 4 — Basic auth.** Does Base64 protect passwords from network eavesdroppers?

*Answer:* No. Base64 is only encoding; HTTPS/TLS is required to protect credentials in transit.

**Exercise 5 — API keys.** What happens if `role_descriptors` is omitted when creating a key?

*Answer:* The key receives a snapshot of the creating user's permissions at the time of creation.

**Exercise 6 — API key bounds.** Why can a role descriptor not grant more permissions than the owner holds?

*Answer:* Effective permissions are the intersection of the role descriptors and the owner's permission snapshot (`limited_by`).

**Exercise 7 — API key header.** Which response field is used to build the Authorization header?

*Answer:* The `encoded` field, formatted as `Authorization: ApiKey <encoded>`.

**Exercise 8 — Service accounts.** Are service account tokens suitable for human users logging into Kibana?

*Answer:* No. Service accounts are for integrated services, not end users.

**Exercise 9 — Token lifecycle.** Do service account tokens expire automatically?

*Answer:* No. Tokens must be explicitly deleted when no longer in use.

**Exercise 10 — Revocation.** When an API key is compromised, which operation disables it?

*Answer:* Call Invalidate API Key with the key's ID; then create a new credential if the application still needs access.

**Exercise 11 — Diagnostics.** Which API verifies the identity and realm of the current request?

*Answer:* `GET /_security/_authenticate`.

**Exercise 12 — 401 vs 403.** What is the key difference between these two statuses?

*Answer:* 401 means unauthenticated; 403 means authenticated, but lacking sufficient permissions.

## 25. References

- [Elastic — User authentication](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/user-authentication): authentication concepts, realms, and identity system integration.
- [Elastic — Authentication realms](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/authentication-realms): native, file, and external realms.
- [Elastic — Native user authentication](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/native): managing users and passwords in the native realm.
- [Elastic — Create or update roles API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-put-role): creating roles, cluster/index privileges, and role management permissions.
- [Elastic — Authentication API schemes](https://www.elastic.co/docs/api/doc/elasticsearch/authentication): Basic, API key, and Bearer Authorization headers.
- [Elastic — Create an API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key): creating keys, expiration, role descriptors, and encoded credentials.
- [Elastic — Query API key information](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/query-api-keys): inspecting owner, role descriptors, and limited_by.
- [Elastic — Invalidate API keys](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-invalidate-api-key): revoking API keys.
- [Elastic — Service accounts](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/service-accounts): fixed privileges, service principals, and service tokens.
- [Elastic — Create a service account token](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-service-token): creating tokens for service accounts.
- [Elastic — Delete service account tokens](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-delete-service-token): revoking service tokens.
- [Elastic — Authenticate a user](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-authenticate): verifying the identity, roles, and realm of the current request.

**Key takeaway:** User/password represents an identity in a realm; an API key is a dedicated credential bounded by its owner's permissions; a service account token represents a service with fixed privileges. Apply least privilege, transmit credentials over TLS, store secrets securely, verify with the Authenticate API, and maintain clear expiration, rotation, or revocation workflows.
