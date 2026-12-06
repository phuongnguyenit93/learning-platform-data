# Distinguishing 401, 403, and Integration Service Permissions

**Chapter: Troubleshooting**

This lesson belongs to the DEVOPS_BACKSTAGE service. Backstage combines the Software Catalog, ownership metadata, Software Templates, TechDocs, and plugins to deliver a self-service experience for developers. A single portal action can traverse multiple authentication and authorization layers: the browser calls the Backstage backend, the backend calls another plugin, and that plugin calls an external system such as GitHub, Kubernetes, cloud storage, or CI/CD.

When encountering HTTP 401 or 403 errors, do not rush to grant admin privileges or swap tokens randomly. First determine **which layer returned the error**, which identity is being used, and which permission is being checked. HTTP 401 usually indicates an authentication problem; HTTP 403 usually indicates the request was denied by an access policy. However, proxies, WAFs, and external providers can return different status codes, so you must cross-check responses, logs, and request IDs at the exact layer.

This lab guides you through distinguishing authentication from authorization errors, diagnosing user identities vs. service identities, inspecting permission policies/RBAC, and fixing integration permissions following the principle of least privilege.

## 1. Request Model and Trust Boundaries

An operation in Backstage can cross multiple hops:

~~~mermaid
flowchart LR
    U["Browser / User"] -->|"Session or user token"| B["Backstage backend"]
    B -->|"Plugin service token"| P["Backstage plugin API"]
    P -->|"Provider credential"| E["External system"]
    E --> P
    P --> B
    B --> U
    B -.-> A["Auth / Permission policy"]
    P -.-> A
    E -.-> I["External IAM / RBAC / scopes"]
~~~

For example, when a user opens TechDocs:

1. Browser sends a request to the Backstage backend.
2. Backend identifies user credentials or session.
3. TechDocs backend looks up the site in the publisher.
4. Backend calls object storage using the backend's identity.
5. Storage checks IAM policy and returns the object.
6. Backstage returns the content to the browser.

A 403 at step 4 may be the backend's S3 permissions; a 403 at step 2 may be Backstage's permission policy. Same HTTP status code, completely different fix.

Distinguish three credential types:

- **User credential:** represents the signed-in user.
- **Backstage service credential:** represents a plugin/backend service calling another plugin.
- **External integration credential:** token, app installation credential, cloud role, or service account used to call external systems.

Never substitute one token type for another.

## 2. Meaning of HTTP 401 and 403

| Code | Typical Meaning | First Diagnostic Question |
|---|---|---|
| 401 Unauthorized | Request lacks valid credentials or credentials are rejected | Was a token/session sent, is it unexpired, and do issuer/audience match? |
| 403 Forbidden | Server understands the request but denies access | Was identity resolved, and which policy/scope/role denied it? |

The name "Unauthorized" for HTTP 401 can be misleading. In practice, 401 is normally an authentication error, while HTTP 403 is normally an authorization error.

Common causes of 401:

- Missing `Authorization` header or session cookie.
- Expired, revoked, or malformed token.
- Invalid token signature.
- Wrong issuer or audience.
- Token issued for a different environment/host.
- Clock skew making the token not yet valid or expired.
- Backend does not trust the identity provider or cannot fetch signing keys.
- Proxy strips headers when forwarding requests.

Common causes of 403:

- User is signed in but lacks the required permission.
- Permission policy or RBAC role denies the action.
- Plugin service identity is not allowed to call the target plugin.
- External token is valid but lacks scopes or access to the repository/resource.
- Cloud IAM role lacks required actions/resources.
- Kubernetes service account lacks verbs, resources, or namespace scope.
- Resource exists, but policy denies access to the current identity.

Some proxies/WAFs or external providers return 403 for unauthenticated requests, or return 404 to hide resource existence. Therefore, never conclude based on status code alone.

## 3. Pinpointing the Exact Layer Returning the Error

Before changing configuration, collect evidence:

- HTTP method, path, and host.
- Status code and sanitized response body.
- Response headers such as `WWW-Authenticate`, request ID, trace ID, and provider error code.
- Timestamp with timezone.
- Plugin/service handling the request.
- Identity type: user, Backstage plugin service, or external integration.
- Denied resource/operation.
- Matching request ID in backend logs and external provider audit logs.

Inspection flow:

~~~mermaid
flowchart TD
    A["Receive 401 or 403"] --> B["Identify response issuer"]
    B --> C{"Error between browser -> Backstage?"}
    C -->|Yes| D["Check session/user token"]
    C -->|No| E{"Error between Backstage plugins?"}
    E -->|Yes| F["Check plugin service token and target plugin"]
    E -->|No| G["Check external provider credential"]
    D --> H{"Identity valid?"}
    F --> H
    G --> H
    H -->|No| I["Fix authentication"]
    H -->|Yes| J["Check permission / RBAC / scope"]
    J --> K["Grant minimal required permission"]
    I --> L["Retry and verify"]
    K --> L
~~~

If traffic goes through a gateway, ingress, or service mesh, inspect access logs at those layers. A proxy may reject a request before Backstage ever sees it, leaving no corresponding permission decision in plugin logs.

## 4. Diagnosing 401: Sessions and User Tokens

For requests from the browser to Backstage:

1. Confirm the user signed into the right Backstage instance.
2. Check whether the cookie/session is still valid.
3. If the API uses bearer tokens, verify the header is being sent.
4. Check token expiry (`exp`), issuer (`iss`), and audience (`aud`) against identity provider config.
5. Check whether the browser calls the wrong host, protocol, or environment.
6. Check whether the reverse proxy forwards `Authorization`/`Cookie`.
7. Check clock synchronization between the issuer and backend.
8. Verify signing key/JWKS rotations were picked up by the backend.

Never paste real tokens into tickets, chat, shell history, or public JWT decoders. If you need to inspect claims, use an approved internal tool and display only non-sensitive metadata.

A user may be logged in successfully yet still receive 401 on an API request if the frontend fails to send credentials properly or the endpoint expects a different credential type. Inspect the specific failing request rather than checking only the logged-in avatar.

## 5. Diagnosing 403: Authenticated User Lacking Permissions

Once identity is recognized, pinpoint the exact denied permission:

- Reading an entity or modifying an entity?
- Creating a component via Software Templates or viewing a template?
- Reading TechDocs or accessing a restricted document?
- Running a Scaffolder action or viewing task logs?
- Viewing Kubernetes resources or performing a mutating operation?
- Calling a plugin API or calling an external provider?

In Backstage, the permission framework can evaluate access based on user identity, ownership, resource type, and custom policies. Inspect policy implementation, role mappings, and decision logs instead of granting admin rights to test.

For example, users in group `catalog-platform` may be allowed to read entities owned by that group if the policy is configured accordingly. The `spec.owner` metadata by itself only describes Catalog ownership; it does not automatically grant permissions unless the permission policy uses it.

## 6. Authentication and Authorization in Backstage

Distinguish two questions:

- **Authentication:** Who does this request represent? Does Backstage trust that identity?
- **Authorization:** Which actions on which resources is this identity allowed to perform?

Relevant components and mechanisms in Backstage may include:

| Component | Responsibility |
|---|---|
| Identity provider / sign-in resolver | Authenticates users and maps identities |
| Auth service | Manages credentials and tokens for backend flows |
| HTTP auth service | Reads and verifies credentials from requests |
| Permission service | Evaluates permissions for actions/resources |
| Permission policy | Decides ALLOW/DENY according to rules |
| Catalog | Provides entities and metadata like owner |
| Plugin backend | Protects routes and calls other services |
| External provider | Enforces its own scopes, IAM, or RBAC |

A request can pass authentication and still be rejected by a permission policy. Conversely, the policy may never run if the request fails authentication first.

## 7. Distinguishing User Identity from Plugin Service Identity

A plugin backend can call another plugin backend. Those requests need proper service-to-service credentials.

Example flows:

- TechDocs backend calls Catalog to fetch entity metadata.
- Scaffolder backend calls Catalog to register a new entity.
- An internal plugin calls another plugin's API to fetch data.
- Backend calls an internal service using a workload identity.

Do not default to forwarding the browser user's token for every backend call. Choose the semantics intentionally:

- Act on behalf of the user when downstream must preserve user-level permissions.
- Act with service identity when the operation is a backend responsibility allowed by policy.
- Never use an external GitHub PAT or cloud access key as a Backstage plugin service token.

## 8. Issuing Tokens for Inter-Plugin Calls

In the backend system using the auth service, a plugin can request a token targeted at a destination plugin. Illustrative example:

~~~typescript
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const response = await fetch(catalogUrl, {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

This snippet illustrates a service-to-service call from one plugin to the `catalog` plugin. Check the exact API against your project's Backstage version and backend plugin wiring.

To act on behalf of a user, extract credentials verified by the HTTP auth service from the request and pass them as `onBehalfOf` per your version's API. This preserves user context when downstream evaluates authorization.

When receiving 401 at the target plugin, check:

- Does `targetPluginId` match the exact plugin ID?
- Was the token issued by an auth service trusted by the target backend?
- Was the token modified, truncated, or expired before sending?
- Did the request pass through a proxy that stripped the `Authorization` header?
- Do both backends have compatible auth configs?

When receiving 403, verify whether the target plugin allows that service identity to call the specific route/action. A valid service token does not automatically grant access to every endpoint.

## 9. Protecting Backend Routes and Calling the Permission Service

Backend routes should perform two distinct steps: authenticate credentials and check permissions matching the resource/action.

Pseudo-code example following the Backstage permission framework pattern:

~~~typescript
const credentials = await httpAuth.credentials(req);

const [decision] = await permissions.authorize(
  [
    {
      permission: catalogEntityReadPermission,
      resourceRef: 'default/component/catalog-api',
    },
  ],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Not allowed to read this entity');
}
~~~

Permission names, resource references, and how the permission service is injected depend on the active plugin/API. This example illustrates the flow, not a complete route to copy verbatim across all Backstage versions.

For resource permissions, the decision can be `ALLOW`, `DENY`, or `CONDITIONAL`. The pseudo-code above illustrates accepting only `ALLOW` for a simple read operation. If a policy returns `CONDITIONAL`, the plugin must apply the returned conditions to the resource before returning data; `CONDITIONAL` must neither be treated as full unconditional access nor turned into `DENY` if business logic requires filtered resources.

Never rely solely on hiding buttons in the frontend. The backend must enforce permissions because clients can call APIs directly. If the permission framework returns `DENY`, the frontend may display an appropriate message, but it cannot elevate privileges.

## 10. Distinguishing 401/403 from External Integrations

Once the Backstage backend calls out externally, the destination system enforces its own auth mechanisms.

| System | Authentication | Authorization |
|---|---|---|
| GitHub/GitLab | PAT, OAuth token, or App installation token | Repo access, organization membership, API permissions/scopes |
| Kubernetes API | Kubeconfig, client certificate, or service account token | Kubernetes RBAC: verb, resource, namespace |
| AWS S3 | Workload role, OIDC role, or credential provider | IAM action/resource, bucket policy, KMS key policy |
| CI/CD platform | Service token/OIDC identity | Project, pipeline, environment, and deployment permissions |
| Internal API | Service token/mTLS | Route-level permission, role, or policy |

An external token may be valid yet have read-only access to one repository; calling a file-write API will be denied. Do not fix a single missing permission by swapping in an overly broad token.

## 11. GitHub/GitLab: Valid Token Cannot Read Repository

For GitHub, distinguish:

- Classic vs. fine-grained personal access tokens.
- GitHub App installation tokens.
- Repositories granted to the installation.
- Organization policies and SSO authorization.
- Token expiration/revocation.
- Specific permissions such as Contents read, Metadata read, or Pull Requests read/write.

For GitLab, inspect:

- Token type: personal, project, group, or job token.
- Scopes such as `read_api`, `read_repository`, `write_repository`.
- Project membership and role.
- Protected branch/environment policies.
- Token expiry and group policies.

Resolution:

1. Identify the exact API endpoint and operation.
2. Read the provider error body and audit log.
3. Verify token identity and resource access.
4. Compare needed permissions against current scopes/installation permissions.
5. Grant the exact permission on the exact repository/project.
6. Rotate/reissue the token through the secret manager if expired or revoked.
7. Retest with the same endpoint and identity.

Never log tokens or credential-bearing URLs. Avoid using an individual developer's token as a long-term credential for Backstage production when a GitHub App, project token, or managed workload identity can be used.

## 12. Kubernetes Plugin: Distinguishing Tokens and RBAC

The Kubernetes API typically returns 401 when credentials/service account tokens are invalid or rejected. 403 typically occurs when the identity authenticated successfully, yet RBAC forbids the verb/resource/namespace.

Example minimal Role to read Pods and Deployments in namespace `catalog`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-read-workloads
  namespace: catalog
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

The Role must be bound to the right ServiceAccount via a RoleBinding in the same namespace. If the plugin needs multiple namespaces, evaluate per-namespace RoleBindings or a scoped ClusterRole. Never grant `cluster-admin` just to clear 403 errors.

You can check permissions using:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-readonly \
  --namespace=catalog

kubectl auth can-i get deployments.apps \
  --as=system:serviceaccount:backstage:backstage-readonly \
  --namespace=catalog
~~~

The `--as` flag requires impersonation permissions for the caller. If unavailable, work with an administrator or an organization-approved RBAC verification process.

## 13. TechDocs and Object Storage: Separating Read from Publish Permissions

In the external builder model:

- CI builds and publishes TechDocs into shared storage.
- Backstage TechDocs backend reads objects to serve users.
- Browsers receive content via the Backstage backend per the portal access model.

Separate permissions:

| Identity | Example S3 Permissions |
|---|---|
| CI publisher | `PutObject` into permitted entity prefixes; additional actions if required by publisher |
| Backstage backend | `GetObject` and required list permissions on prefix |
| Developer | Modify docs via Git review; no bucket write access needed |
| Storage administrator | Manage bucket policies, lifecycle, encryption, and auditing |

If publishing hits 403, inspect the CI role, bucket policy, prefix, and KMS key policy. If reading TechDocs in the portal hits 403, inspect the backend workload identity and object read permissions. Granting write permissions to the backend just to fix a read error is the wrong direction.

On AWS, `AccessDenied` can originate from identity policies, bucket policies, service control policies, permissions boundaries, or KMS key policies. Inspect provider error/audit events and request context before modifying policies.

## 14. Permission Framework, Ownership, and Role Mapping

The Software Catalog may store owner metadata such as:

~~~yaml
spec:
  owner: group:default/catalog-platform
~~~

The `owner` field helps identify entity responsibility. Whether it governs permissions depends on your permission policy and how your organization maps users/groups/roles.

Check:

- Does the sign-in resolver map the user identity to the right namespace and entity reference?
- Do corresponding user/group entities exist in the Catalog?
- Is group membership synchronized accurately?
- Does the permission policy evaluate ownership relationships?
- Does the resource permission pass the right entity reference?
- Do identity/catalog caches hold stale data?
- Does a deny rule take precedence over an allow rule?

A user whose name renders properly on their avatar may still have a wrong identity reference and fail to map to the group expected by policy. Inspect the actual entity reference rather than relying on display names.

## 15. Scaffolder: Template Execution Rights vs. Action Rights

Software Templates and Scaffolder enforce multiple permission layers:

- Whether the user can view the template.
- Whether the user can create a task.
- Whether the task can execute a specific action.
- Whether the backend action can use an external credential.
- Whether the Git provider allows creating repositories/branches/PRs.
- Whether the target environment allows deployment.

A task may be created successfully while an inner action receives 403 from GitHub or CI/CD. Separate the checks:

1. Does Backstage's permission policy allow the user to create the task?
2. Does the Scaffolder backend allow that action to run?
3. Does the external integration token have access to the repository/project?
4. Do branch protection or environment approvals block the operation?

Do not grant admin privileges to Scaffolder to fix an action lacking a repository scope. Isolate credentials by action/environment and restrict permitted repositories.

## 16. Easily Overlooked Causes of Errors

| Symptom | Potential Cause | How to Check |
|---|---|---|
| 401 occurs only on one replica | Secret/config or signing key mismatch | Compare config versions, pod identities, and key refreshes |
| 401 after token rotation | Backend still uses old credential or cache | Check secret version and restart/reload procedure |
| 401 only through ingress | Headers/cookies stripped or host/proto wrong | Compare requests at ingress and backend |
| 403 only on a single entity | Differing ownership/resource policy | Inspect `entityRef` and permission decision |
| 403 after adding user to group | Group sync/cache not yet updated | Inspect catalog membership and refresh |
| 403 from Kubernetes | RBAC missing verb/resource/namespace | `kubectl auth can-i` and RoleBinding |
| 403 from S3 | IAM/bucket/KMS policy | Cloud audit events and effective policy |
| 403 from Git provider | Token lacks repo permission or lacks SSO authorization | Provider token details and audit logs |
| Fails only when backend calls another plugin | Plugin service token has wrong target or auth policy | Check `targetPluginId` and backend logs |
| Some requests succeed, others fail | Token rotation, cache, or replica config drift | Correlate request IDs with pods/replicas |

## 17. Safe Credential Verification Procedure

When verifying tokens:

- Check the token issuer/source and owner.
- Check expiry, rotation date, and revocation status.
- Check issuer, audience, subject, and target plugin/provider.
- Verify the token is injected into the right process/Pod/job.
- Check whether credentials acquired stray quotes, newlines, or whitespace when stored in secrets.
- Verify clock sync.
- Use a secret manager or workload identity.
- Log only a short token fingerprint or secret version if policy allows; never log raw tokens.
- Never pass credentials over chat, tickets, or command-line arguments saved in shell history.

For JWTs, decoding claims does not prove a valid signature. The backend/provider must verify signatures and claims against trust configuration. Never accept a token simply because its payload decodes cleanly.

## 18. Least-Privilege Remediation Procedure

Once the root cause is identified:

1. Identify the exact principal making the request.
2. Identify the exact denied resource and action.
3. Identify the responsible policy layer.
4. Read decision logs/provider audits and effective permissions.
5. Compare against a working equivalent request.
6. Grant the minimal permission on the required resource.
7. Use dedicated roles/scopes per service or environment.
8. Record the change, owner, expiry, and rationale.
9. Run both positive and negative tests.
10. Revoke temporary permissions upon completion.

Avoid these fixes:

- Granting admin, `cluster-admin`, or wildcard `*` just to clear errors.
- Disabling permission policies in production.
- Disabling authentication on backend routes.
- Sharing one PAT or access key across multiple plugins.
- Logging tokens to debug causes.
- Bypassing 403 by calling an unapproved endpoint.
- Granting write access to a service that only needs read access.

## 19. Post-Fix Testing

Every permission change must test both allowed and denied scenarios.

| Test | Expected Result |
|---|---|
| Valid user with permission calls target resource | Succeeds |
| Valid user without permission | 403 or `DENY` decision per API |
| No token/session on auth-protected route | 401 |
| Expired token or wrong audience | Authentication fails |
| Plugin A calls Plugin B with token targeting B | Succeeds if policy permits |
| Plugin A calls Plugin B using token targeting Plugin C | Denied |
| CI role publishes into granted prefix | Succeeds |
| CI role publishes to another prefix | Denied |
| Backend role reads granted TechDocs objects | Succeeds |
| Backend role attempts object write | Denied if write is unnecessary |
| Kubernetes service account lists Pods in granted namespace | Succeeds |
| Same service account lists resources out of scope | 403/forbidden |

Negative tests prove the policy is not overly permissive. Do not verify only that the desired action succeeds.

## 20. Backstage 401/403 Incident Runbook

**Step 1 – Record the Request**

- Capture timestamp, request ID/trace ID, method, path, and status.
- Identify whether the response originated from ingress, Backstage backend, or an external provider.
- Strip tokens, cookies, and sensitive data from evidence.

**Step 2 – Identify the Identity**

- User identity, plugin service identity, or external integration identity?
- Who issued the token/session?
- What is the actual principal/subject?
- Did the request hit the right environment and target?

**Step 3 – If 401**

- Check whether credentials were sent.
- Check expiry, issuer, audience, signature, and clock.
- Check proxy/header forwarding.
- Check secret version and token rotation.
- Check backend trust/JWKS or session configuration.

**Step 4 – If 403**

- Check Backstage's permission decision.
- Check role/group/ownership mapping.
- If plugin-to-plugin, check target plugin and service identity.
- If external provider, check scopes/IAM/RBAC/resource policies.
- Check branch protection, environment approvals, or resource boundaries.

**Step 5 – Fix Permissions**

- Grant the exact action on the exact resource.
- Use separate identities per integration.
- Do not escalate broad privileges to test.
- Document owner, reason, and duration.

**Step 6 – Verify and Close Incident**

- Run positive and negative tests.
- Check logs/audits on both ends of the request.
- Confirm no credentials were exposed.
- Revoke temporary permissions or old tokens.
- Document root cause, changes, and evidence.

## 21. Lab Exercise: Diagnosing Three Integration Layers

Perform this in Backstage staging using test users, test plugins, and sandbox providers. Never use production tokens.

### Scenario A – User Request Receives 401

1. Sign in with a test user.
2. Call an authentication-required backend route.
3. Simulate a missing token or use an expired test token.
4. Observe status, response headers, and backend logs.
5. Confirm the identity is rejected.
6. Restore valid credentials and retry.

Expected outcome: distinguish session/token errors from permission errors.

### Scenario B – User Request Receives 403

1. Use the signed-in test user.
2. Call a route requiring a permission the user lacks.
3. Inspect the permission decision and entity reference.
4. Grant the exact role/permission in staging.
5. Retry the endpoint.
6. Try an out-of-scope resource to verify it remains denied.

Expected outcome: the user has access within scope and remains blocked outside scope.

### Scenario C – Plugin Call to External Provider Is Denied

1. Configure the test plugin to use an external credential from the secret manager.
2. Call a provider endpoint requiring repository or object read permission.
3. Use a token lacking scope or a role lacking permissions in the sandbox.
4. Read provider error and audit logs to identify principal/resource/action.
5. Grant the minimal required permission.
6. Retry and run a negative test against a different resource.

Expected outcome: distinguish provider token issues from provider resource permissions.

### Scenario D – Plugin-to-Plugin Service Token Targets Wrong Plugin

1. Plugin A mints a request token targeting Plugin B.
2. Call an allowed route on B.
3. Mint a token targeting Plugin C and try calling B.
4. Compare status codes and logs on Plugin B.
5. Fix the target plugin and re-verify.

Expected outcome: understand target plugin/audience and how service identity differs from external provider credentials.

### Lab Record Sheet

| Item | Information to Record |
|---|---|
| Request | Method, path, host, timestamp, request ID |
| Error source | Browser, ingress, Backstage plugin, or provider |
| Status | 401 / 403 / provider-specific code |
| Identity | User, plugin service, CI role, or external principal |
| Credential | Type, issuer, audience, expiry/secret version (omit values) |
| Resource | Entity/repository/namespace/bucket/action |
| Policy | Permission, role, scope, IAM, or RBAC rule |
| Root cause | Authentication vs. authorization |
| Fix | Changed permission/credential and owner |
| Verification | Positive test and negative test |
| Result | PASS / FAIL / INCONCLUSIVE and action items |

## 22. Completion Criteria

Learners complete the lesson when they demonstrate:

- Accurately distinguishing the typical meaning of HTTP 401 and 403.
- Pinpointing the failing layer in the chain Browser -> Backstage -> plugin -> external provider.
- Distinguishing user credentials, Backstage service credentials, and external integration credentials.
- Inspecting sessions, token expiry, issuer, audience, signature, and clocks.
- Inspecting permission policies, identity mappings, ownership, and group memberships.
- Understanding that Catalog owner metadata does not auto-grant permissions unless policies evaluate it.
- Checking plugin-to-plugin tokens and target plugins.
- Diagnosing GitHub/GitLab permissions, Kubernetes RBAC, cloud IAM, and TechDocs storage.
- Separating CI publish rights from Backstage backend read rights.
- Remediating via least privilege without granting admin permissions to test.
- Running positive and negative tests after changes.
- Recording request IDs, audit evidence, and root cause without exposing credentials.

When handling 401/403 errors in Backstage, the most critical step is identifying the exact identity and trust boundary that rejected the request. 401 normally requires fixing credentials or trust configuration; 403 normally requires examining permission policies, scopes, IAM, or RBAC. Since a single portal action crosses multiple layers, trace the request to the exact source of the error. Once fixed, test both allowed and denied cases so integrations work cleanly without over-privileging access.
