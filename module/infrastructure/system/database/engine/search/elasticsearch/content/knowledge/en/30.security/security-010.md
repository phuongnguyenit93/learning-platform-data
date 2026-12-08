# Checking Security Features by Version, License, and Deployment Type

Elasticsearch offers extensive security capabilities, but not every capability is available across every version, subscription tier, or deployment model. A configuration valid on a self-managed cluster may not apply on Elastic Cloud Serverless; an API may exist in the running version yet be restricted by license; an ECK TLS guide may require a newer operator version than the Elasticsearch version operators are familiar with.

Therefore, before designing or enabling a security feature, verify four factors together: the version of Elasticsearch and related components, the current license or feature tier, the deployment type, and the permissions of the account performing the action. This lesson shows how to build a compatibility matrix, inspect environments via APIs, consult version-matched documentation, and handle differences across self-managed, ECK, Elastic Cloud Hosted, and Elastic Cloud Serverless.

## 1. Why Check Multiple Conditions?

A security feature can be governed by multiple layers:

- **Product version:** APIs, settings, authentication mechanisms, or configuration syntax can be added, renamed, changed in default behavior, or removed across releases.
- **License/subscription:** some features are included in Basic, while others require higher tiers or an active trial. Tier names and entitlements can also evolve over time.
- **Deployment type:** self-managed exposes node and config file management; ECK delegates certain resources to a Kubernetes operator; Elastic Cloud Hosted restricts part of node configuration; Serverless manages infrastructure and some authentication controls at the organization/project level.
- **Principal permissions:** a feature may be supported and licensed, yet the user or API key lacks the required cluster, index, or administrative privileges.
- **Integrated components:** Kibana, ECK, Elastic Agent, Logstash, Beats, Java API Client, and integrations may have separate version requirements.

Thus, asking "Does Elasticsearch support this feature?" is not enough. You must specify: which feature, on which version, under which license, on which deployment type, via which API or UI, and which account is authorized to configure or use it.

## 2. Distinguishing Version, License, and Deployment Layers

### 2.1. Elasticsearch Version and Component Versions

The Elasticsearch version determines which APIs and settings the cluster understands. However, when a feature spans multiple components, check their versions as well:

- Elasticsearch and Kibana should be deployed according to Elastic's compatibility matrix.
- ECK has its own release lifecycle. The operator version dictates Custom Resource fields, Secret generation, and automated certificate capabilities.
- Elastic Agent, Fleet Server, Beats, Logstash, and APM Server may require minimum versions to support newer authentication or TLS features.
- Java API Client has independent release versions. Verify which APIs the client supports and compatibility with the target cluster.

Check cluster version:

```http
GET /
```

The response includes fields such as `version.number`, `version.build_flavor`, and `version.build_type`. Record the exact running version, not just "8.x" or "9.x." When working with ECK, check both the operator version and the Elasticsearch resource's `spec.version` field. On Elastic Cloud, check stack/project versions in Cloud Console or the management API.

### 2.2. License and Subscription

Licenses determine which features are permitted and the included support level. In self-managed Elasticsearch, licenses apply at the cluster level. For Elastic Cloud, Elastic Cloud Enterprise (ECE), and Elastic Cloud on Kubernetes (ECK), subscriptions are managed at the organization or orchestrator level per the product model. In Serverless, the organization's subscription mainly determines support level; project capabilities depend on each project's feature tier and add-ons.

Common names in the self-managed ecosystem include Basic, Gold, Platinum, and Enterprise; trials may be available. Some legacy tiers are no longer sold or apply only to existing customers. Never rely on an outdated pricing table or feature matrix to draw conclusions about a current cluster.

Check a self-managed cluster's license:

```http
GET _license
```

Fields typically worth recording include `type`, `status`, `issued_to`, `expiry_date`, and `max_nodes` if provided in the response. `status` shows whether the license is valid or expired. This API does not replace checking the current subscription matrix and does not by itself prove every desired feature is available.

If running a trial, record the expiration date and post-trial plan. Never design production workflows around features that only work during a trial without an appropriate subscription.

### 2.3. Deployment Type

| Deployment Type | Control Surface | Security Management Considerations |
|---|---|---|
| Self-managed | Full management of nodes, config files, certificates, networking, and upgrades | Self-design TLS, realms, roles, auditing, secret storage, and certificate rotation workflows |
| ECK on Kubernetes | Manage Elasticsearch via Custom Resources and Kubernetes; operator orchestrates lifecycle | ECK generates TLS and Secrets by default; apply changes via ECK-supported fields and avoid overwriting operator-managed resources |
| Elastic Cloud Hosted (ECH) | Elastic manages infrastructure; users manage deployments within service limits | Security and TLS are enabled by default; some node/certificate configs are restricted; check capabilities per deployment and region |
| Elastic Cloud Enterprise (ECE) | Orchestrator manages deployments on organization-owned infrastructure | Separate deployment security from ECE orchestrator security; licenses and configs are managed via ECE |
| Elastic Cloud Serverless | Elastic manages infrastructure, nodes, shards, and upgrades | Users managed at organization/project level; no deployment-level Elasticsearch realms and no node access to edit settings |

Some security capabilities are managed automatically by the provider. That does not exempt applications from verifying authentication, access permissions, network policies, secrets, logs, or identity governance processes.

## 3. Reading the Security Feature Matrix by License

Do not memorize a static feature list tied permanently to a license name. Elastic may adjust tier names, entitlements, and product scopes over time. Use the Elastic subscriptions page and version-specific documentation as the final authority.

The table below provides a grouping to start your verification; it is not an entitlement table replacing the official subscription matrix:

| Feature Group | What to Check | Verification Questions |
|---|---|---|
| Core protection | TLS, authentication, RBAC, native/file users, API keys | Is security enabled on the cluster? Are core capabilities included in the current license/deployment? |
| Identity integration | LDAP, Active Directory, PKI, SAML, OIDC, Kerberos, JWT, custom realms | Does the realm or SSO mechanism require a specific subscription? Does the deployment allow configuring that realm? |
| Data restrictions | Document-level security (DLS), field-level security (FLS), attribute-based access control (ABAC) | Is the feature in the subscription and supported on this deployment type? |
| Auditing | Elasticsearch audit logging, Kibana audit logging, Cloud audit trails | Do you need events from the cluster, Kibana, organization, or project? Which tier provides that exact log type? |
| Network protection | IP filtering, private connectivity, mTLS | Is this an Elasticsearch setting, Cloud network layer feature, or Kubernetes ingress control? Does it depend on region or operator version? |
| Data-at-rest protection | Encryption at rest, customer-managed encryption keys, FIPS mode | Does the provider encrypt by default or must the customer configure it? Are specific tiers, hardware, or certifications required? |
| Cross-cluster | Advanced security for remote clusters, API-key-based cross-cluster access | Do both clusters support compatible security models and appropriate subscriptions? |

### 3.1. Common Misconceptions

- TLS, authentication, and role-based access control are core Elastic Stack capabilities. In modern versions, security is often enabled and auto-configured when initialization requirements are met; still verify the live cluster state.
- Elasticsearch audit logging is subscription-gated. Elastic Cloud organization/project audit trails are a different log source; do not assume the two log types are equivalent by default.
- DLS/FLS, ABAC, external realms, and SSO are governed by subscription or feature tier. Check each specific mechanism rather than inferring availability just because native users and RBAC work.
- API keys may be supported across multiple licenses/deployments, but key types, permission scopes, and management endpoints differ between Elasticsearch API keys and Elastic Cloud API keys.
- Encryption at rest may be supplied automatically by Cloud infrastructure; customer-managed keys or FIPS mode carry separate requirements.

If a subscription page shows a feature in a higher tier, verify that tier applies to the exact cluster or project. A valid organization-level license does not mean every Serverless project automatically includes every add-on.

## 4. Security Differences Across Deployment Types

### 4.1. Self-Managed Elasticsearch

Self-managed provides the deepest control. Operators are responsible for enabling and configuring security, creating CAs/certificates, securing transport and HTTP, managing realms, roles, users, API keys, secure settings, audit logs, firewalls, backups, and upgrades.

Starting in Elasticsearch 8.x, security initialization is automated in many fresh installs: security is enabled, the `elastic` password is generated, and TLS can be auto-configured. However, not every installation method or upgrade follows the same automated flow. Inspect startup logs and actual status, especially for multi-node clusters, upgrades from older versions, custom package/container setups, or custom certificate deployments.

Check current identity status:

```http
GET _security/_authenticate
```

The response confirms the authenticated principal, realm or authentication mechanism if provided, and associated roles. It does not prove TLS was properly verified on the client side; verify TLS separately via endpoint, CA, and client settings.

### 4.2. Elastic Cloud on Kubernetes (ECK)

ECK deploys Elasticsearch on Kubernetes and automatically configures basic authentication and TLS for operator-managed resources. The operator generates certificates and Kubernetes Secrets, configures Kibana for secure connectivity, and can automatically rotate ECK-generated certificates.

When customizing security on ECK:

- Read ECK documentation for your exact version before adding Custom Resource fields.
- Use Kubernetes Secrets for secure settings and certificates; never commit private keys or passwords to Git.
- Check which resources are operator-managed. Editing files directly inside Pods is usually non-persistent because the operator may recreate Pods or reconcile configurations.
- If using a custom CA or `cert-manager`, clarify who is responsible for issuing, distributing, trusting, and rotating certificates.
- Check compatibility across ECK, Elasticsearch, Kibana, and connecting workloads.

For example, modern ECK configurations can manage TLS via `spec.http.tls`; exact structures must follow the installed operator's CRD. Some newer features appear only in specific ECK releases. For instance, current ECK documentation notes configuring Elasticsearch to require HTTP client certificates (mTLS) from ECK 3.4 onward and requiring an Enterprise license or Enterprise trial. Automated client certificate generation for connecting Elastic components also differs between ECK 3.4 and 3.5+. This is a clear example of checking operator version, component version, and license together.

### 4.3. Elastic Cloud Hosted (ECH)

Elastic Cloud Hosted manages infrastructure and protects communication channels by default. Users still configure users, roles, API keys, SSO, IP filters, and private connectivity according to application architecture. Cloud Console provides management controls matching the service.

Do not apply self-managed guides instructing edits to `elasticsearch.yml`, node filesystem access, or custom plugins when ECH does not support those operations. Certain TLS settings are Elastic-managed; for example, ECH endpoints do not support customizing SSL certificates in the self-managed manner. Check deployment limits and region/plan capabilities before designing custom domains or certificates.

### 4.4. Elastic Cloud Serverless

Serverless uses a different identity model than self-managed or ECH clusters. Users are managed at the Elastic Cloud organization level; Serverless does not expose Elasticsearch authentication realms. Permissions are governed through organization roles and project-level custom roles. Applications can use Serverless project API keys for project permissions; Elastic Cloud API keys handle organization or project administrative tasks depending on granted scope.

Serverless manages nodes, shards, upgrades, and many operational tasks. Therefore:

- Do not attempt to edit `elasticsearch.yml`, node settings, or realms on a project.
- Do not assume you can create native users or LDAP realms as on ECH/self-managed.
- Distinguish project API keys from Cloud API keys; select API access permissions matching requirements.
- Check project feature tiers and add-ons instead of checking only the organization subscription.
- Use appropriate Serverless/Cloud audit trails; do not assume node-configured Elasticsearch audit logging exists.

## 5. Process for Verifying a Security Feature

Follow this process before incorporating a feature into designs, deployment docs, or acceptance criteria.

### Step 1: State the Requirement Specifically

For example, "needs SSO" is too vague. Specify:

- Are users logging into Kibana, calling Elasticsearch APIs, or both?
- Is the identity provider SAML, OpenID Connect, Kerberos, LDAP, or JWT?
- Which groups/attributes must map to roles?
- Do applications need service accounts or API keys?
- Does auditing need login events, role changes, data access, or Cloud Console actions?

Similarly, "needs encryption" must distinguish HTTP TLS, node-to-node TLS, snapshot encryption, disk encryption, and customer-managed keys.

### Step 2: Gather Environment Details

Record exact versions of Elasticsearch, Kibana, ECK, or related agents; deployment type; region/project; license/subscription and expiration date if applicable. Never include passwords, API keys, or private keys in reports.

### Step 3: Read Version-Matched Documentation

Select the documentation version matching your cluster. Read feature availability, prerequisites, licensing, deployment limitations, API references, breaking changes, and deprecation notes. If a feature involves Kibana or ECK, read the documentation for that component as well.

Do not use `/current/` pages as sole proof for older clusters. Current pages describe the latest release and may document settings or APIs unsupported on older clusters.

### Step 4: Cross-Check Subscription and Deployment

Consult the official subscription matrix. Then review deployment comparison tables to verify whether the service permits configuring the feature. On Serverless, check project feature tiers/add-ons. On ECK, check operator version and supported CRD fields.

### Step 5: Verify Account Permissions

Determine whether the user/API key calling the API holds sufficient privileges. A `403` error may stem from missing privileges rather than licensing. Check the principal, roles, and effective privileges before concluding a feature is unsupported.

### Step 6: Test in a Non-Production Environment

Build a small repeatable test: configure the feature, invoke the corresponding API, verify expected behavior, inspect logs, and test with an unprivileged principal. Record exact errors and response bodies. Never test enabling new features directly in production if the change could disrupt authentication or lock out administrative access.

### Step 7: Record Verifiable Conclusions

Document version, deployment type, license/tier, reference docs, tested APIs or settings, outcomes, verification date, and remaining limitations. Re-run the matrix whenever upgrading or changing subscriptions.

## 6. Useful APIs for Verification

| API | Purpose | Caveats to Remember |
|---|---|---|
| `GET /` | Confirm Elasticsearch version and build | Does not show license or deployment feature tier |
| `GET /_license` | View self-managed cluster license type and status | Does not replace subscription matrix or Cloud project tier |
| `GET /_security/_authenticate` | Inspect how the current principal authenticated | Does not confirm full privileges on all indices |
| `GET /_security/user/_privileges` | View effective privileges of the current principal | Reflects only the principal making the request |
| `GET /_security/role` | Inspect roles the principal is allowed to view | Does not prove IdP role mappings work properly |
| `GET /_nodes/settings?include_defaults=true` | Inspect node settings readable via API | Some secure settings are omitted; managed deployments may restrict access |
| Cloud Console / Cloud API | Confirm deployment, project, region, subscription, or feature tier | Cloud API keys require appropriate API access levels and roles |

Example checking the current principal and privileges:

```http
GET _security/_authenticate
GET _security/user/_privileges
```

If an API returns `403`, inspect the calling user, role mappings, and required privileges. If the API returns an error indicating licensing or disallowed operations, cross-check the message against your current subscription. Never treat every `403`, `400`, or `404` as proof of an invalid license.

## 7. Reading Errors to Distinguish Version, License, Deployment, and Privilege Issues

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `unknown setting` or `unknown field` | Setting/CRD field does not exist in that version, misspelled, or unsupported in deployment | Check versioned docs, release notes, and CRD schemas |
| API returns `404` | Endpoint does not exist yet, wrong route, API unexposed, or resource missing | Check API reference and deployment type; test version-accurate endpoint |
| `403 security_exception` | Missing cluster/index/application privilege or policy denial | Check `_authenticate`, effective privileges, and role mappings |
| Feature/license operation not permitted message | License expired or does not include the feature | Check `GET _license`, subscription matrix, and trial status |
| ECK rejects resource or fails to reconcile | CRD/operator does not support field, invalid resource, or conflict with operator | Check ECK release notes, events, status, and CRD version |
| Cloud Console lacks configuration option | Managed by service or unsupported in deployment/region/plan | Read deployment comparisons, restrictions, and Cloud feature docs |
| Feature appears in docs but API missing on cluster | Reading `/current/` by mistake, wrong version, API belongs to another component, or add-on feature | Switch to exact version docs and check owning component |

Error messages are only one piece of evidence. Conclusions should rest on at least three sources: version/deployment facts, license or feature tier, and test responses/logs.

## 8. Example: Choosing a Security Approach Across Three Environments

A development team needs to meet three requirements: centralized user login, tenant-based data restrictions, and capturing administrative events.

### Option A: Self-Managed Cluster

The team can design a subscription-compatible realm, map identities to roles, apply DLS/FLS if licensed, and enable audit logging if covered by the current tier. The team operates TLS, network boundaries, audit log storage, and certificate rotation themselves. Before committing to DLS/FLS or auditing, verify the cluster license and test the APIs.

### Option B: ECK

The team uses ECK to manage certificates and Secrets, configures HTTP/transport TLS via Custom Resources, and uses authentication supported by the ECK/Elasticsearch versions. If HTTP client mTLS is needed, verify ECK 3.4+ and Enterprise license requirements in the corresponding documentation. DLS/FLS and auditing still require checking Elastic Stack subscriptions; ECK does not grant entitlements to license-gated features.

### Option C: Serverless

The team uses organization SSO and project custom roles to manage users, and creates least-privilege project API keys for services. Because Serverless has no Elasticsearch realms, an LDAP/native realm design from self-managed cannot be copied over directly. For auditing, identify the exact Serverless or Cloud audit trail provided for the project/organization; do not assume node-configured Elasticsearch audit logging exists.

### Sample Decision Matrix

| Requirement | Self-Managed | ECK | Serverless |
|---|---|---|---|
| HTTP and transport TLS | Self-configured and rotated | ECK-managed by default, with supported customization options | Elastic-managed |
| Native/LDAP realm | Check license and configure realm | Same as Elasticsearch, configured via operator/Secrets per guide | No Elasticsearch realms; use organization SSO |
| Project-level custom roles | Elasticsearch roles by cluster/index | Elasticsearch roles by cluster/index | Project custom roles available |
| DLS/FLS | Check subscription and version | Check subscription and version | Check project feature tier and specific capabilities |
| Auditing | Elasticsearch audit logging if licensed | Elasticsearch audit logging if licensed | Use appropriate Serverless/Cloud audit trails |
| HTTP client mTLS | Per Elasticsearch version/license capabilities | Check ECK version and Enterprise license | Check documented managed-service capabilities |

This matrix guides which questions to verify. Never deploy based on generic checkmarks; always cross-check current documentation and subscriptions for the actual environment.

## 9. Managing Changes During Upgrades or License Changes

A feature working today can change behavior after an upgrade or trial expiration. Before every upgrade:

1. Inventory all security settings and APIs currently in use.
2. Read release notes, deprecation logs, and breaking changes for every intermediate version.
3. Check compatibility across Elasticsearch, Kibana, ECK, and agents/clients.
4. Check current licenses and licenses after environment transitions.
5. Test login, role mappings, API keys, DLS/FLS, auditing, TLS trust, and certificate rotation in staging.
6. Prepare a fallback administrative account and a tested rollback procedure.
7. After upgrading, re-run verification APIs and archive evidence.

When changing licenses or subscriptions, verify license status afterward, watch warning logs, and re-test tier-dependent features. Do not delete old settings simply because a UI option disappears; first determine whether the setting remains supported, active, or requires migration.

## 10. Pre-Deployment Feature Verification Checklist

**Environment Information**

- [ ] Recorded exact Elasticsearch version and build.
- [ ] Recorded versions of Kibana, ECK, Elastic Agent, or related components.
- [ ] Identified self-managed, ECK, ECH, ECE, or Serverless.
- [ ] Confirmed license/subscription, feature tier, add-ons, and expiration date if applicable.

**Feature Verification**

- [ ] Defined concrete security requirements and identified the owning component.
- [ ] Read version-matched documentation.
- [ ] Checked subscription matrix and deployment comparison.
- [ ] Checked prerequisites, regions, managed-service limitations, and API availability.
- [ ] Verified the user/API key holds necessary privileges.

**Testing and Operations**

- [ ] Tested APIs/configurations in staging and saved responses.
- [ ] Tested both authorized and unauthorized cases.
- [ ] Verified TLS trust, certificate rotation, and secret storage where relevant.
- [ ] Planned upgrades, license renewals, and matrix re-evaluation.
- [ ] Recorded documentation sources, verification date, and owner.

## 11. Conclusion

Elasticsearch security capabilities are determined by version, license/subscription, deployment type, and principal permissions. Self-managed offers deep control but places configuration responsibility on operations teams. ECK adds Kubernetes operator management; Elastic Cloud Hosted manages infrastructure with some configuration limits; Serverless uses an organization/project model without Elasticsearch realms.

Start with concrete requirements, gather version and deployment facts, check licenses or project tiers, read version-matched documentation, and validate via APIs in staging. Record conclusions with evidence so upgrades, subscription changes, or deployment migrations never break critical security assumptions.

## Official References

- [Security in the Elastic Stack](https://www.elastic.co/docs/deploy-manage/security)
- [Detailed deployment comparison](https://www.elastic.co/docs/deploy-manage/deploy/deployment-comparison)
- [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license)
- [Elastic Stack subscriptions](https://www.elastic.co/subscriptions)
- [Compare Elastic Cloud Hosted and Serverless](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/differences-from-other-elasticsearch-offerings)
- [ECK TLS certificates](https://www.elastic.co/docs/deploy-manage/security/eck-tls)
- [Elasticsearch client certificate authentication on ECK](https://www.elastic.co/docs/deploy-manage/security/k8s-es-client-certificate-auth)
- [Security settings in Elasticsearch](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings)
- [Elasticsearch license API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-license-get)
