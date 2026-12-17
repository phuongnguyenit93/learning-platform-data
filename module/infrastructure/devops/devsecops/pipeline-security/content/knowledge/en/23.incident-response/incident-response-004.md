# Revoking Compromised Secrets, Tokens, and Trust Relationships

When a runner, workflow, repository, or artifact is compromised, an attacker may have obtained credentials that the pipeline uses to read source code, download dependencies, write to registries, sign artifacts, access cloud resources, or deploy to production. Deleting a secret string from a file or disabling a suspicious job does not invalidate credentials that have already been copied. Tokens may still be usable from another session; refresh tokens can mint new access tokens; certificates may continue to be accepted; workload identities may still trust a repository or workflow that is no longer safe. If you only rotate one secret while missing the trust relationships that issue tokens, or the related runners or service accounts, access can be regained immediately after containment.

Within **DEVSECOPS_PIPELINE_SECURITY**, credential incident response must address secrets, active sessions, workload identities, granted permissions, and the trust relationships that allow those identities to obtain credentials simultaneously. You must determine which credentials may be exposed, who can use them, which resources they are allowed to access, what copies exist, and which systems accept those identities. Revocation must occur at the authoritative issuer or control plane, followed by verifying that old tokens/certificates/sessions are genuinely denied. New credentials must only be issued after issuing sources, runners, workflows, and trust policies have been cleaned.

## 1. Distinguishing Secrets, Tokens, Credentials, and Trust Relationships

These terms are related but not identical:

- **Secret:** sensitive data that must be kept confidential, such as passwords, API keys, private keys, webhook signing secrets, or client secrets.
- **Credential:** information or artifacts used to prove identity or access rights; may be a secret, certificate, token, or key pair.
- **Access token:** a typically time-limited credential used to call APIs within a defined scope/audience.
- **Refresh token:** a credential used to request new access tokens; may persist longer than access tokens.
- **Session:** an active authenticated state at a service, which can remain valid after the underlying password or source secret changes.
- **Workload identity:** the platform-authenticated identity of a job, runner, service, or workload.
- **Trust relationship:** configuration allowing an issuer, principal, repository, workflow, audience, or account to receive an identity/permissions in another system.
- **Authorization policy:** rules determining what an authenticated identity is allowed to do on a resource.

Revoking a secret and revoking a trust relationship are two distinct operations. For instance, deleting a cloud access key does not automatically close an OIDC trust policy that still allows an untrusted workflow to exchange tokens for a new role. Similarly, deleting a PAT from a secret store does not revoke a copy of the PAT exfiltrated outside; the PAT must be revoked at the source provider.

## 2. Types of Credentials Commonly Found in CI/CD

| Type | Purpose | Where to Check During an Incident |
|---|---|---|
| PAT/API token | Read/write repositories, issues, packages, or APIs | Source provider, token inventory, audits, and sessions |
| OAuth access/refresh token | Service access via OAuth | Authorization server, grants, refresh token families, and clients |
| Cloud access key | Access cloud accounts/projects | IAM, key status, STS/sessions, and cloud audits |
| OIDC workload token | Exchange CI identity for cloud or service permissions | Issuer, audience, subject claims, and trust policies |
| Service account credential | Call APIs under a machine identity | Identity provider, role bindings, and workload mappings |
| SSH deploy key | Clone repositories or access hosts | Source repositories, authorized keys, and host access |
| TLS/client certificate | Authenticate services or connections | CA/PKI, certificate serials, revocation, and trust stores |
| Signing key | Sign artifacts, images, or provenance | HSM/KMS/signing service, key policies, and verifier trust |
| Webhook secret | Authenticate events from producers | Sender configuration, receiver secrets, and event replay |
| Runner registration token | Register runners with the CI control plane | Runner manager, registration scopes, and runner inventory |
| Package registry token | Pull/push packages and images | Registry identities, repository ACLs, and token audits |
| Database credential | Migrations or data access | Database users, sessions, roles, and connection pools |
| Deployment credential | Modify production or infrastructure | Deployment controllers, cloud/Kubernetes RBAC, and active sessions |

A credential may be stored in a secret manager, CI variables, runner environment, configuration files, caches, workspaces, logs, or artifacts. Inventory must locate where it is issued, stored, injected, and consumed—not just search variable names in workflows.

## 3. When to Trigger the Revocation Process

Containment should begin whenever there is evidence or reasonable suspicion that credentials may have been accessed unintendedly:

- A secret appears in source code, logs, artifacts, caches, build outputs, or tickets.
- An untrusted runner executed a job with secrets or write permissions.
- A token is used from an unusual principal, IP, region, repository, or timestamp.
- A signing request or deployment API call does not match an authorized workflow/run.
- A modified workflow/action could read secrets or request workload tokens.
- A PAT, OAuth grant, deploy key, or service account holds broader scope than needed.
- A private key or backup key may have left the HSM/KMS or control boundary.
- A trust policy permits untrusted forks, branches, or workflows to assume privileged roles.
- Sessions or refresh tokens remain unrevoked after the root secret rotated.

Do not wait to determine the entire scope before blocking high-risk credentials. For credentials with signing, publishing, or production deployment permissions, prioritize reducing ongoing abuse risk and investigate in parallel with evidence collection.

## 4. Scoping and Prioritization

Before revoking, identify the credential and the privileges it represents:

1. Which principal or workload identity owns the credential?
2. Which issuer minted it, and what are the token's audience, subject, and expiry?
3. What scopes, roles, groups, repository permissions, or resource ACLs are attached?
4. Can the credential create other credentials, modify trust policies, or grant privileges to other principals?
5. Which tokens/sessions were issued from this credential or grant?
6. Into which workflows, runner pools, environments, and services is the credential injected?
7. Do copies exist in secret stores, CI variables, local files, caches, backups, or deployment systems?
8. Which audit logs show the credential was used?

Highest priority generally goes to credentials capable of privilege escalation or impacting critical trust boundaries:

| Credential/Relationship | Potential Impact |
|---|---|
| Signing key or signing service identity | Signs forged artifacts/provenance trusted by consumers |
| Production deploy identity | Alters production workloads, images, secrets, or infrastructure |
| Broad cloud administrator/service account | Creates new identities, reads secrets, or modifies resources |
| Registry publish token | Replaces packages/images trusted downstream |
| CI control-plane token | Modifies workflows, secrets, runners, or repository permissions |
| Runner registration/management credential | Registers unauthorized runners or hijacks execution pools |
| Read-only source token | Reads private source code and repository data |

Read-only does not mean harmless. Private source, configurations, and workflows may contain details that facilitate further attacks. Prioritize by effective permissions, exposure, and blast radius—not merely the token's name.

## 5. Preserving Evidence Before and During Revocation

Emergency revocation may discard some operational state, but containment must not be delayed to gather every log. When feasible, capture at minimum before or concurrently:

- Credential ID, key ID, certificate serial, or token family ID; never copy raw secrets into incident tickets.
- Principal, issuer, audience, subject, scope, and expiration.
- Detection timestamp, last-known-good timestamp, and suspected exposure window.
- Secret manager version, CI variable references, and related workflows/runs.
- Audit events for access, creation, rotation, revocation, or usage of the credential.
- Runner ID, host/image, job ID, and repository/ref/event.
- Trust policies, role bindings, group memberships, and permission snapshots.
- Potentially active sessions/refresh tokens.
- Related artifact digests, signing requests, registry publishes, or deployment events.

Store evidence in an incident/audit system with restricted access. Record the collector, source, timestamp, query, and checksum of exported bundles. Never place token values, passwords, or private keys in logs, screenshots, chats, or reports.

## 6. Ordered Containment Workflow

A general sequence:

1. **Stop new privilege issuance:** pause jobs, workflows, or release paths that could continue fetching credentials.
2. **Isolate suspected sources:** disable/quarantine compromised runners, workspaces, or workloads per runbook.
3. **Revoke credentials at the issuer:** disable keys/tokens/grants/certificates or revoke permission to call signing/deployment services.
4. **Revoke derived sessions and tokens:** access tokens, refresh tokens, cloud sessions, PAT sessions, or application sessions.
5. **Close trust relationships:** remove untrusted subjects/audiences/repositories/workflows, affected role bindings, and federation mappings.
6. **Narrow authorization:** remove unnecessary permissions and block at-risk principals.
7. **Controlled purge of copies:** update secret stores/CI variables, runner images, caches, workspaces, and deployment configurations.
8. **Verify denial:** safely test with the old credential and inspect audit logs proving the issuer denies it.
9. **Provision new credentials after sources are clean:** use dedicated identities, minimal scope, and short lifetimes.
10. **Recover consumer by consumer:** re-grant permissions in a controlled, monitored, and audited manner.

Order may vary by system. For example, if a runner can still obtain new OIDC tokens, close the trust policy or stop the runner before merely rotating access keys. If credentials were abused to modify policies, verify policies are restored from a trusted source.

## 7. Revoking PATs, API Keys, and Static Tokens

For static tokens:

- Identify the token ID/owner and current permissions at the provider.
- Revoke the token at the issuing provider; deleting it from a secret store is only copy cleanup.
- Check whether the token has related token families, child tokens, or application grants.
- Check whether service-side sessions/caches can continue accepting the old token.
- Locate all consumers: repositories, workflows, runners, scripts, integrations, and operators.
- Inspect audit logs before and after the exposure timestamp to determine activity.
- Create a new token only if necessary, with narrower scope/repositories/environments.
- Assign an owner and expiry; store the token in a secret manager or appropriate injection mechanism.

Do not replace an old token with a new token holding the same broad privileges and consider the incident resolved. Use this opportunity to reduce scope and migrate to workload identity or short-lived tokens if supported by the platform.

## 8. Revoking OAuth Access Tokens and Refresh Tokens

OAuth involves multiple credential layers. Revoking an access token may be insufficient if a refresh token remains accepted and can mint new access tokens.

Check:

- Authorization grants and client/application IDs.
- Access tokens and refresh token families.
- Token rotation/reuse detection if supported by the authorization server.
- User/service principal login sessions.
- Consents, delegated permissions, and application permissions.
- Client secrets or private keys used to authenticate the OAuth client.
- Granted audiences, resource servers, and scopes.

Revoke grants or refresh token families at the authorization server per policy; terminate sessions if necessary. If a client secret is exposed, rotate client credentials and verify whether previously issued tokens are automatically revoked. Do not assume changing a client secret invalidates already-issued access tokens.

## 9. Revoking Cloud Access Keys and Temporary Sessions

Long-lived cloud API keys can often mint sessions or grant access to other resources. You must:

- Disable/delete access keys in IAM/identity provider.
- Check role assumptions, service account impersonations, and session policies.
- Revoke sessions/tokens if supported by the cloud provider; otherwise, restrict permissions or await expiration per incident plan while blocking new issuance.
- Verify workload identity federation no longer accepts untrusted subjects.
- Check whether the credential had permission to create new keys, roles, trust policies, or secrets.
- Review audit logs for API calls, resource changes, and secret accesses.
- Rotate downstream secrets the principal could have read.

Temporary cloud tokens have expirations, but remain functional until expiry. Deleting the root key alone does not necessarily revoke issued sessions. Verify the provider's revocation/deny mechanisms and monitor until old sessions expire.

## 10. Closing OIDC / Workload Federation Trust Relationships

OIDC allows CI workloads to exchange claim-bearing tokens for cloud or service permissions without storing long-lived secrets. Trust policies typically verify issuer, audience, and subject or equivalent claims. If policies are overly broad, workflows from forks, unprotected branches, or other repositories may assume privileged roles.

When federation abuse is suspected:

1. Identify the trusted issuer, audience, subject claims, and role/service account.
2. Identify repository/project IDs, workflow identities, refs, events, and environments currently accepted by the policy.
3. Temporarily block affected subjects or audiences at the relying party.
4. Revoke issued sessions if supported by the platform; otherwise, reduce permissions/deny at the resource layer and monitor expiry.
5. Tighten trust policies to accept only specific repositories/workflows/refs/environments.
6. Inspect all role bindings, service account impersonations, and downstream role assumptions.
7. Verify tokens from legitimate workloads still work while tokens from invalid workloads are denied.

Do not rely solely on branch names in claims if branches can be created or altered by untrusted contributors. Prefer immutable IDs, reviewed workflow revisions, and ref protection conditions enforced by the control plane.

### 10.1. Example Narrow Federation Policy

The pseudocode below illustrates the conditions; actual claim syntax depends on the issuer and cloud provider:

~~~text
ALLOW role: production-deployer ONLY IF
  issuer == approved CI identity issuer
  audience == production deployment service
  repository_id == approved repository
  workflow_identity == reviewed release workflow
  workflow_revision == approved revision
  ref == protected release ref
  event_type == approved release trigger
  environment == production
OTHERWISE DENY
~~~

Policies must be stored in a configuration management system with reviews, versioning, and audits. Do not use org-wide wildcards or match all branches when a role holds production deployment permissions. When workflows are refactored, update trust policies through change control and test both allowed and denied cases.

## 11. Revoking Signing Keys and Signing Request Permissions

Signing keys protect the authenticity of artifacts and provenance. When a key or signing identity is suspected exposed:

- Disable/revoke the key or certificate at the HSM/KMS/PKI/signing service.
- Revoke workload identities or permissions to call the signing API.
- Inspect key backups, replicas, exports, and administrative permissions.
- Audit signing requests by principal, digest, run ID, workflow, and timestamp.
- Identify artifacts signed during the suspected window; quarantine any that cannot be verified.
- Update verifier trust policies and certificate revocation handling.
- Generate new keys inside a protected boundary, restricting signer identities and signable statement types.
- Test-sign a non-sensitive artifact and verify end-to-end before reopening releases.

A private key inside an HSM can still be abused if a hijacked principal can arbitrarily invoke the signing API. Therefore, revoke caller permissions to the signing service as well—do not merely check whether the key was exportable. Historical signatures must be evaluated using timestamps, transparency records, revocation status, and policy; do not automatically treat all old signatures as valid or invalid.

## 12. Revoking SSH Deploy Keys, Certificates, and Webhook Secrets

**SSH deploy keys**

- Remove the public key from repositories/hosts/`authorized_keys` everywhere it is used.
- Determine whether the key was read-only or write, and its repository/account scope.
- Revoke certificates/SSH CA mappings if keys were CA-issued.
- Inspect agent forwarding, `known_hosts`, and host access logs.
- Create separate new keys per repository/automation if still needed.

**TLS/client certificates**

- Identify serial, issuer, subject, SAN, expiry, and service consumers.
- Revoke certificates at the CA and update CRL/OCSP/trust stores per system capabilities.
- Rotate private keys and issue new certificates from a trusted source.
- Check whether services cache certificates/trust bundles and their reload times.
- Do not treat certificate expiration as a sufficiently fast revocation measure for an active incident.

**Webhook secrets**

- Rotate secrets on both sender and receiver in sequence to avoid an invalid acceptance window.
- If the provider supports dual concurrent secrets, use a short controlled transition window.
- Verify signature validation, timestamp/replay protection, and endpoint allowlists.
- Revoke or remove the old secret once receivers confirm using the new secret.
- Monitor for event replay and anomalous webhook deliveries.

## 13. Revoking Runner Registration and Runner Management Permissions

A compromised runner can register new runners, pick up jobs, read secrets, or reuse host credentials. Investigation and containment must cover:

- Disabling runner registration tokens or runner management credentials.
- Removing/quarantining unrecognized runners from the control plane.
- Revoking runner machine identities, cloud instance roles, or service accounts.
- Stopping runners and isolating networking per incident policy.
- Reprovisioning from a clean image rather than merely deleting suspicious files.
- Identifying jobs that ran on the runner and secrets/tokens injected.
- Inspecting caches, workspaces, artifact staging, and logs.
- Rotating credentials the runner could have read.

If a runner pool is shared across multiple repositories or trust tiers, evaluate all consumers and jobs that ran on the pool during the suspected window. Even an ephemeral runner can leave behind caches, volumes, disk snapshots, or tokens in systems external to the runner machine.

## 14. Finding and Removing Secret Copies Across the Pipeline

After revoking at the issuer, remove copies to prevent reuse and further exposure:

- Secret manager versions and replicas.
- CI/CD variables at organization, group, project, repository, environment, and deployment scopes.
- Runner environments, filesystems, workspaces, and process environments.
- Build caches, package caches, and shared volumes.
- Logs, test reports, crash dumps, and debug traces.
- Artifacts, container layers, SBOM annotations, or release bundles.
- IaC state, deployment manifests, and configuration backups.
- Relevant local developer machines or automation integrations.

Purging secrets from Git history or logs must follow evidence preservation and retention procedures. If a secret was committed, revoke it first; rewriting history does not invalidate the old credential and can break audits. Never expose secret values in shell commands, command history, or tool output during cleanup.

## 15. Identifying Derived Credentials and Potentially Escalated Privileges

One credential can be used to mint other credentials or modify policies. Trace:

- Token exchanges and role assumptions.
- Service account impersonations.
- OAuth consents/grants and application permissions.
- Newly created keys/certificates.
- Secrets read from secret managers.
- PATs/deploy keys added to repositories.
- Newly registered runners or webhooks.
- Modified trust policies, IAM bindings, group memberships, or environment protections.
- Registry tokens or deployment credentials created from the initial role.

Review indirectly granted privileges too. If a service account can impersonate another principal, revoking the initial key is insufficient. If a principal could edit trust policies, inspect modified policies and restore from trusted configuration sources.

## 16. Ordered Credential Rotation to Avoid Loss of Control

Rotation is not merely generating a new value and updating a secret store. A safe workflow:

1. Identify the credential's owner, issuer, consumers, and dependencies.
2. Prepare a new identity/key with narrow scope, expiry, and proper policy.
3. Update trusted consumers to support the new credential.
4. Cut over workloads in batches and verify operation.
5. Revoke the old credential at the issuer, derived sessions/tokens, and old trust mappings.
6. Verify the old credential is denied across all critical consumers.
7. Remove old copies from secret stores, CI variables, runners, and caches.
8. Monitor authentication errors and anomalous behavior post-cutover.
9. Record the rotation event, approver, timestamp, and verified consumers.

During an active incident, do not maintain a long dual-active overlap window merely to avoid disruption. If overlap is unavoidable, bound its duration, scope, consumers, and rollback criteria; explicitly define who is allowed to use the new identity. For exposed credentials, revoke the old one as soon as containment and necessary cutover are ready.

## 17. Verifying Revocation Effectiveness

Do not mark revocation complete merely because the revoke API returned success. Verify:

- The issuer displays the token/key/certificate/grant as revoked/disabled.
- Old tokens are denied when calling a side-effect-free verification endpoint.
- Old refresh tokens cannot mint new access tokens.
- Old sessions are terminated or their permissions are denied at the resource layer.
- Trust policies no longer accept untrusted subjects/audiences.
- Signing services reject requests from the old principal.
- Old runner registrations or machine identities cannot acquire new jobs/privileges.
- Old secrets no longer exist in active CI variables or workload configurations.
- Audit logs record the revocation and any subsequent usage attempts.

Some systems have caching or eventual consistency. Document propagation times and verify across regions/replicas. While waiting, apply deny rules/resource policies or network isolation to reduce risk. Never test an exposed token by printing its value or calling mutating APIs; use safe authentication checks per provider guidance.

## 18. Re-granting Permissions Under Least Privilege

After containment, do not restore all permissions as they were. Re-evaluate:

- Is the credential genuinely needed?
- Can it be replaced by short-lived OIDC/workload identity?
- Can it be restricted by repository, workflow, ref, event, and environment?
- Can read access for source/dependencies be separated from write access for publish/deploy?
- Do tokens have minimal audience and scope?
- Can network egress or resource paths be restricted?
- Do new credentials have assigned owners, expiries, rotation, and alerts?
- Can separate approvals be enforced for production/signing?

Separate identities by role: test, build, publish, sign, promote, and deploy. Never share one token across all jobs. A source-reading job does not need registry write permissions; a scan job does not need production credentials; a deploy job does not need an artifact-signing private key.

## 19. Example Revocation Matrix

| Suspected Exposure Source | Where to Revoke | Relationships to Check | Post-Revocation Verification |
|---|---|---|---|
| Repository PAT | Source provider | Token scope, app grants, sessions | API denies old token |
| OAuth refresh token | Authorization server | Grants, client secret, access token families | Cannot refresh; sessions closed |
| Cloud key | IAM/cloud identity | Assumed roles, STS sessions, impersonation | API denied and audits show no remaining access |
| OIDC trust | Cloud/service relying party | Issuer, audience, subject, role bindings | Invalid workloads denied |
| Signing key | HSM/KMS/PKI/signing service | Signer identity, verifier trust, backup keys | Requests from old identity rejected |
| SSH deploy key | Repository/host/SSH CA | Authorized keys, agent forwarding | Old SSH auth fails |
| Runner credential | CI control plane/cloud IAM | Runner registration, machine identity, job scope | Old runner cannot register/acquire jobs |
| Webhook secret | Sender and receiver | Event replay, endpoints, sender identity | Old signature rejected |
| Registry token | Registry | Namespace ACLs, robot accounts, mirrors | Old pull/push denied |
| Deployment credential | Cloud/cluster/controller | Role bindings, active sessions, break-glass | Deploy API calls from old identity denied |

This matrix is a starting point. A single incident may involve multiple credential types simultaneously; build a specific list by principal and consumer rather than checking off just one row.

## 20. Example Runner Credential Revocation Runbook

The framework below must be tailored to your CI provider and cloud:

~~~text
TRIGGER:
  Runner compromise suspected or secret exposure confirmed.

CONTAIN:
  1. Pause privileged workflows using the affected runner pool.
  2. Disable runner registration/management credential.
  3. Quarantine affected runner hosts and revoke machine identity.
  4. Block new job assignment and isolate network paths as required.

INVENTORY:
  1. List jobs, repositories, refs, events and environments executed.
  2. List secrets, OIDC roles, tokens and signing/deploy permissions exposed.
  3. Preserve runner, CI, cloud, registry and identity audit evidence.

REVOKE:
  1. Revoke exposed PATs, API keys, sessions and refresh tokens.
  2. Close affected OIDC trust relationships and role bindings.
  3. Revoke signing/deployment access and inspect derived credentials.
  4. Rotate downstream secrets the runner could read.

RECOVER:
  1. Reprovision runners from a verified image.
  2. Apply narrow workload identity and permission policy.
  3. Verify old credentials are denied.
  4. Resume workflows gradually and monitor identity/audit events.
~~~

The runbook must specify who has authority to stop pools, revoke tokens, modify trust policies, approve re-granting permissions, and confirm recovery. Never allow a suspected runner to perform its own verification steps.

## 21. Monitoring After Revocation

Post-containment, monitor for:

- Continued attempts to use old tokens/keys/certificates.
- Unusual creation of new principals or sessions.
- OIDC token exchanges from subjects/refs/workflows outside the allowlist.
- Signing requests, registry pushes, or deployment calls from unfamiliar identities.
- New runner registrations, jobs running outside expected pools, or unusual cache access.
- Secret manager reads, role assumptions, and IAM/trust policy modifications.
- Consumers reporting authentication failures after rotation.
- New credentials holding broad scope or used from unexpected locations.

Configure alerts by principal, credential ID, issuer, audience, target, and timestamp. An attempt to use an old token after revocation may indicate the credential was copied; retain the audit event and expand the investigation.

## 22. Common Mistakes

| Mistake | Why It Is Insufficient | Proper Handling |
|---|---|---|
| Deleting secret from CI variable | Copied value remains valid | Revoke at issuer and verify denial |
| Rotating only client secret | Old access/refresh tokens may remain valid | Revoke grants, token families, and sessions |
| Deleting only cloud access key | Already-issued sessions/role assumptions may continue | Revoke/deny sessions and inspect downstream roles |
| Rotating OIDC token while keeping broad trust policy | Untrusted workflows can still mint new tokens | Tighten subject/audience/issuer trust |
| Revoking signing key while keeping signer API permission | Hijacked principal may still sign with new key | Revoke caller identity and enforce signing policy |
| Deleting only the runner | Machine identity/caches/sessions may persist | Disable runner at control plane, revoke identity, reprovision |
| Issuing new token with same broad scope | Preserves blast radius | Separate roles and apply least privilege |
| Trusting revoke API success response | Caches/replicas/sessions may persist | Verify denial and audits across all consumers |
| Deleting logs or rewriting history before investigating | Destroys evidence and fails to revoke credentials | Preserve evidence; revoke first, controlled cleanup later |

## 23. Recovery and Incident Closure Criteria

Only restore privileged pipelines when:

- Suspected exposed credentials are revoked/disabled at the issuer.
- Sessions, refresh tokens, and derived credentials are handled.
- Affected trust relationships and authorization policies are reviewed, fixed, and verified.
- Runners/workflows/sources that could have exposed credentials are cleaned or reprovisioned.
- Duplicate secret copies are replaced or removed per inventory.
- New credentials have clear owners, scopes, audiences, expiries, and audits.
- Testing confirms old credentials are denied.
- Valid workflows can obtain new identities; invalid workflows are denied.
- Signing, registry, promotion, and deployment gates operate properly.
- Audit evidence, data gaps, and affected consumers are documented.
- Incident owner/security approver approves reopening by trust tier.

Incident closure requires a timeline, scope, revoked credentials/relationships, updated consumers, denial test results, related artifacts/deployments, and preventive actions. If you cannot prove a session expired or a consumer rotated, document the residual risk and risk owner; do not claim complete revocation.

## 24. Checklist for Revoking Secrets, Tokens, and Trust Relationships

- [ ] Credentials are identified by ID/issuer/principal; no plaintext secrets in tickets/logs.
- [ ] Scopes, roles, audiences, subjects, expiries, and resource accesses are determined.
- [ ] Consumers, runners, workflows, environments, and credential copies are inventoried.
- [ ] Sessions, refresh tokens, token families, and derived credentials are reviewed.
- [ ] Secrets/tokens/keys/certificates are revoked at the authoritative issuer.
- [ ] Affected OIDC/federation trust, role bindings, impersonations, and application grants are addressed.
- [ ] Signing/deployment services have blocked untrusted caller identities or keys.
- [ ] Runner registrations, machine identities, workspaces, and caches are handled.
- [ ] Secret copies in CI variables, secret managers, logs, artifacts, and backups are reviewed.
- [ ] Audit evidence is preserved with source, timestamp, query, and checksum.
- [ ] Old credentials are denied; old refreshes/sessions cannot grant new access.
- [ ] New credentials have minimal scope, owner, expiry, and narrow trust policies.
- [ ] Valid and invalid workflows pass positive/negative testing.
- [ ] Privileged pipelines reopen only after approval and end-to-end verification.
- [ ] Alerts exist for old credential usage, unfamiliar identities, and trust policy changes.

## Conclusion

Credential revocation in CI/CD must encompass root secrets, derived tokens and sessions, authorization permissions, workload identities, and the trust relationships enabling privilege issuance. Deleting a secret from CI variables does not invalidate an exposed token; changing a client secret does not necessarily revoke access tokens; deleting a cloud key does not automatically terminate issued sessions; disabling a signing key while leaving signer API access open leaves an abuse path. Investigations must determine issuers, principals, scopes, audiences, subjects, consumers, and copies. Revoke at authoritative control planes, verify old credentials are denied, tighten trust policies, reprovision suspected sources, and issue new credentials only after the pipeline is clean. Evidence of revocation, denial, rotation, and recovery must be retained for audit.
