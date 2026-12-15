# Isolating Keys, Clients, and Secrets Across Environments

## Objectives and Scope

A learning platform may have development, test, staging, and production environments. If these environments share signing keys, client secrets, or integration accounts, an incident in a test environment can directly impact production logins and real data.

This lesson belongs to the **Keys and Secrets** chapter and helps you:

- Design boundaries across environments at deployment, realm, issuer, client, and secret-store levels.
- Separate configuration that should be standardized from keys, credentials, and state that must stay independent.
- Promote configuration changes from lower environments to production without carrying over secrets or user data.
- Verify APIs reject cross-environment tokens and pipelines cannot accidentally use production credentials.
- Handle cases where production keys or secrets were copied into a test environment.

Examples use Keycloak as a centralized identity management platform for a portal, course API, and sync job. Principles apply across languages and deployment models, independent of specific application frameworks. Domain names, clients, store paths, and versions in this article are illustrative.

## 1. Environment Isolation Bounds the Scope of Trust

### 1.1. Incidents to Prevent

Suppose staging is permitted to:

- Let developers test new login configurations.
- Create test users with admin roles.
- Increase logging verbosity for diagnostics.
- Change providers and restart frequently.

Production, meanwhile, must protect real accounts, real access rights, and system availability. Both sides have different operational trust levels. If credentials are shared, someone privileged in staging could intentionally or accidentally exercise those privileges in production.

Environment isolation goals can be stated as four requirements:

```text
Credentials in dev/staging cannot authenticate against production resources.
Tokens issued by dev/staging issuers are rejected by production APIs.
Rotating or deleting in non-production does not alter production state.
Restoring or rebuilding non-production requires no access to production secrets.
```

These requirements cannot be achieved simply by changing theme colors or appending `-dev` to client names. Names help humans recognize things; permissions and trust chains determine actual access.

### 1.2. Identical Structure Does Not Mean Identical Secret Values

Staging should match production configuration closely enough to test flows, roles, mappers, and rollout mechanics. That parity does not require sharing private keys, passwords, or external service accounts.

| Component | Standardizable across environments | Must stay independent or mapped per environment |
|---|---|---|
| Authentication flow | Step structure and controlled policies | Real accounts, sessions, credentials, and target endpoints |
| Client scopes, roles, mappers | Business model and semantics | Role assignments to real users/service accounts |
| Clients | Application type, enabled flows, PKCE requirements | Specific registration, redirect URIs, secrets, client keys |
| Realm signing | Algorithms and strength requirements | Public/private key pairs, lifecycles, rotation schedules |
| External SMTP, LDAP, IdPs | Integration type and TLS policy | Accounts, credentials, endpoints, data scope |
| Secret stores | Authorization and distribution pattern | Namespaces, read permissions, values, versions |
| Operations | Verification and monitoring procedures | Admin rights, log data, backups, and recovery |

## 2. Choosing Deployment and Realm Boundaries

### 2.1. Realms Create a Logical Administrative Boundary

A realm is a management space for users, clients, roles, and groups. Each realm has its own configuration and managed resources. Realm concepts and administrative roles are described in the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

You can create separate realms on one deployment, such as `learning-dev` and `learning-prod`. This separates identity namespaces, yet the realms may still share:

- Keycloak processes or cluster.
- Database and backup paths.
- Filesystems, volumes, or key providers.
- Super-admins, pipelines, and deployment credentials.
- CPU, memory, and fault-tolerance blast radius.

Thus, a realm alone is not an isolation boundary equivalent to separate servers or infrastructure accounts. An incident at elevated admin privileges, shared processes, or shared data stores can impact multiple realms.

### 2.2. Isolation Depth Should Follow Real Risk

| Option | Benefit | Shared dependencies to understand |
|---|---|---|
| Dev and prod clients in same realm | Fewer components to operate | Same issuer, identities, and many realm policies; provides no strong environment boundary |
| Separate realms in same deployment | Separates namespaces and many admin configs | Shares ops, super-admins, infrastructure, and data stores |
| Separate deployments for prod vs non-prod | Shrinks failure blast radius and shared rights | Still verify IAM, secret stores, pipelines, backups, and external services |
| Separate deployments plus per-env infra accounts/stores | Deeper boundaries for permissions and data | Higher ops overhead and stricter config-consistency requirements |

For systems holding real data and significant security requirements, separate production from test infrastructure according to organizational risk tolerance. If resource limits force sharing some layers, document exactly what is shared, who holds access, and which incidents could cross boundaries.

Separate deployments that still share full-privilege admin accounts, production secrets inside dev pipelines, and shared database copies fail to achieve isolation.

```mermaid
flowchart TB
    T[Controlled config template] --> D[Dev deployment]
    T --> S[Staging deployment]
    T --> P[Production deployment]
    VD[Dev secret store] --> D
    VS[Staging secret store] --> S
    VP[Production secret store] --> P
    D --> AD[Dev apps and APIs]
    S --> AS[Staging apps and APIs]
    P --> AP[Production apps and APIs]
```

Arrows from each secret store point solely to workloads in the matching environment. Shared config templates contain none of the secret values from the three stores.

## 3. Issuer Is Part of Environment Identity

### 3.1. Use Clear, Stable Issuers

Example of separate deployments keeping the same realm name:

| Environment | Illustrative issuer |
|---|---|
| Dev | `https://sso.dev.example.org/realms/learning` |
| Staging | `https://sso.staging.example.org/realms/learning` |
| Production | `https://sso.example.org/realms/learning` |

Identical realm names do not make three issuers identical. Conversely, renaming a client to `portal-dev` under the same issuer does not create an independent issuing server.

Keycloak discovery metadata is served at `/realms/{realm-name}/.well-known/openid-configuration`. Clients can use this metadata to obtain endpoints for the right issuer. See [Keycloak: Securing applications and services with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

Production applications must fetch metadata from the configured trusted production issuer. Never read `iss`, `jku`, or other URLs supplied by a token to fetch keys arbitrarily over the network for trust decisions.

### 3.2. Client IDs Can Match, but Registrations Must Be Separate

You can use client ID `course-api` across all three realms/deployments to standardize configuration. In each environment, it is an independent registration. Client IDs need not be secret, and appending an environment name to an ID is no substitute for separating issuers.

If all environments share audience `course-api`, production APIs must enforce issuer verification even more strictly. A staging token may carry the exact same audience and role yet must still be rejected in production.

```text
Token A:
  iss = https://sso.staging.example.org/realms/learning
  aud = course-api
  role = course-admin

Production API trusts only:
  iss = https://sso.example.org/realms/learning
  aud contains configured API audience

Outcome: Token A is rejected before granting admin access.
```

Never rely on custom claims like `environment=prod` as sole proof. A staging issuer could emit a claim with that string if misconfigured; APIs must rely on pre-trusted issuers and keys.

### 3.3. A Valid Signature Is Not Enough

Verifiers must enforce algorithm, issuer, audience, time, and purpose-matched token type. These requirements are detailed in [RFC 8725, Section 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Pseudocode for a production API:

```text
config = load_trusted_production_configuration()
key_set = cache_scoped_to(config.issuer, config.jwks_uri)

claims = verify_with_library(
    token,
    trusted_keys = key_set,
    allowed_algorithms = config.allowed_algorithms,
    expected_issuer = config.issuer,
    expected_audience = config.api_audience
)

validate_time_and_token_purpose(claims)
apply_production_authorization_policy(claims)
```

Never cache keys system-wide keyed solely by `kid`. `kid` is a lookup hint within a key set, not a global environment identifier. Caches must be partitioned by trusted issuer and matching configuration. Identical `kid`s across two realms must never make an API use the wrong key or skip issuer checks.

## 4. Signing and Encryption Keys Must Have Separate Lifecycles

### 4.1. Never Copy Private Keys Between Environments

Production and non-production may use the same algorithms, yet must generate independent key material. Sharing private keys lets a lower-security environment craft signatures trusted by the other.

Even when APIs validate issuers properly, key reuse increases exposure: anyone holding the private key can forge token contents and sign them. Never treat issuer validation as an excuse to share private keys.

Separate:

- Token signing keys and related artifacts per realm/environment.
- Encryption or decryption keys for integrations using them.
- Client private keys when using signature-based client auth.
- Access permissions to key providers or external KMS systems.
- Backups holding key material and permissions to restore them.

For strictly public keys or certificates, distributing them to verifiers is normal. What must be controlled is **which trust store** they enter. Never add staging public keys to a production API's trust store merely to make a test pass.

### 4.2. Do Not Rotate All Environments Together Merely Because They Share a Template

A config template can standardize algorithms and rotation reminders, while execution timing should be coordinated per environment. Testing procedures in dev/staging before production catches issues without pulling every environment into a single outage.

Rotation has two milestones: starting signing with the new key and stopping trust in the old key. Keep old keys to verify valid artifacts per that specific environment's plan. Never use staging token schedules to compute production key removal times.

If a key source was ever copied into a lower-trust environment, treat the situation as potential private key compromise. Keeping the old key long-term to preserve tokens could leave forgery open. In that case, execute an incident response plan rather than a routine rotation schedule.

## 5. Isolating Clients, Redirect URIs, and Service Account Permissions

### 5.1. Each Environment Has Its Own Allowed URL Set

Example web client `learning-portal`:

| Field | Staging | Production |
|---|---|---|
| Application URL | `https://portal.staging.example.org` | `https://portal.example.org` |
| Redirect URI | `https://portal.staging.example.org/oidc/callback` | `https://portal.example.org/oidc/callback` |
| Allowed Web Origin | `https://portal.staging.example.org` | `https://portal.example.org` |
| Post-logout target | Registered staging URL | Registered production URL |
| Backend credential | Staging-specific value | Production-specific value |

Beyond redirect URIs, inspect Root URL, Home URL, Admin URL, post-logout redirect URIs, and callback URLs matching real config. One field still pointing to staging can send notifications or protocol responses to the wrong environment.

Register exact URIs, permitting only needed destinations. Never add `localhost`, dev domains, or broad wildcards to production clients for testing convenience. Exact redirect URI matching and preventing open redirects are covered in [RFC 9700, Section 4.1.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.1.3).

CORS and Web Origins do not replace API authentication or authorization. A browser being blocked from reading a response does not prove a staging token cannot work when sent from non-browser tools. Validate tokens at the point accepting requests.

### 5.2. Public Clients Do Not Need Fake Secrets

Apps running entirely in browsers or native apps cannot protect a client secret embedded in user-distributed code. Design proper client types and flows, such as Authorization Code with PKCE as required, instead of generating a secret and assuming each environment is protected.

Backend confidential clients need independent credentials per environment. These can be secrets or key material for the chosen auth method. Never place backend secrets into JavaScript bundles, public frontend configs, or build variables injected into browser code.

Environment isolation does not replace proper flow design: each environment still needs appropriate client types, redirect URIs, and auth requirements.

### 5.3. Staging Service Accounts Hold No Production Privileges

CI, sync, or admin tasks should have clients/service accounts scoped by environment and purpose. Grant only the minimum roles, scopes, and admin rights required for the task.

A staging client should not hold credentials able to call production Admin APIs. Test-data seeding pipelines need no read access to real user lists. When promoting changes to production, use a separately controlled production deployment identity rather than adding roles to a dev credential.

Do not judge solely by role names. A `realm-admin` role in the wrong environment can be massive privilege. Match issuer, target realm, admin client, and actual operation endpoints.

## 6. Isolating Secret Stores and Outbound Connections

### 6.1. Separate Namespaces Must Pair with Separate Permissions

Example reference structure in a secret manager:

```text
learning/dev/oidc/portal-client-secret
learning/staging/oidc/portal-client-secret
learning/prod/oidc/portal-client-secret

learning/dev/smtp/credential
learning/staging/smtp/credential
learning/prod/smtp/credential
```

This is an illustrative external-store convention, not a mandatory Keycloak path. A staging workload should read only the staging branch. If all three branches are readable by the same identity, renaming creates no permission isolation.

A `${vault.portalSecret}` expression across two deployments can share the same logical name as long as the provider and store supply the right environment's value. Verify namespaces, mount paths, resolvers, and workload permissions; never assume expressions auto-detect dev vs prod.

Vault fields and usage rules must match the running Keycloak version's capabilities. See [Keycloak: Using a vault](https://www.keycloak.org/server/vault). Never insert references into arbitrary fields assuming values will resolve.

### 6.2. Every Outbound Connection Has a Corresponding Boundary

| Dependency | Non-production design | What not to bring from production |
|---|---|---|
| SMTP | Test/sandbox server, dedicated account, controlled recipients | Production mail credentials and real user email lists |
| LDAP | Test directory or policy-approved scoped OU | Broadly privileged production bind account, full real directory |
| External OIDC IdP | Separate client registration, clear staging callbacks | Production client secret and production redirect URIs |
| SAML integration | Separately managed entity ID, endpoints, trust sets | Production private keys or unintentionally mixed metadata |
| Database | Database/credentials per deployment boundary | Production accounts granting access to test workloads |
| Logging and backups | Permissions and retention fit for test data | Copies holding production credentials or data for debugging convenience |

If the same corporate IdP must let employees log into multiple environments, still use separate integration registrations and credentials. Sharing a user source does not mandate sharing client secrets. Restrict who can enter test environments and avoid automatically mapping production groups into overly broad permissions.

If testing requires near-realistic data, design redacted or synthetic datasets. Never copy an entire directory merely because the bind account is read-only. Read rights can still expose personal data and org structure.

### 6.3. Test Environments Must Not Cause Unintended Production Effects

Importing production SMTP into staging can send test password-reset emails to real users. A writable LDAP error can alter real profiles. A misconfigured endpoint can make test jobs call production APIs.

Use defense in depth:

- Separate credentials and least privilege.
- Environment-managed endpoints.
- Egress/network policies blocking unnecessary paths.
- Controlled test accounts, emails, and test data.
- Config checks before letting workloads run background tasks.

Never rely solely on an `ENV=staging` flag. Networks and permissions must enforce boundaries even when an application is misconfigured.

## 7. Promote Configuration, Do Not Clone Production State

### 7.1. What Should Travel Through Release Pipelines

A config promotion might include:

- Adding approved roles or client scopes.
- Updating mappers with clear business meaning.
- Updating authentication flows and MFA policies.
- Changing client structure or redirect URI restrictions.
- Adjusting provider configurations per controlled templates.

Environment-dependent values come from a separate config layer. Keys and secrets are generated or supplied in the target environment. Real users, sessions, OTP/WebAuthn credentials, tokens, and broker states are not data for routine config promotion.

Never use full database clones or exports holding sensitive info as the default way to build staging. They drag key material, credentials, users, and configs outside their original protection boundaries. Export formats and contents must be evaluated by version and exact options; never treat every export as pre-sanitized.

### 7.2. Use Shared Templates and Per-Environment Parameter Layers

Example intent config:

```yaml
# Deployment intent document, not Keycloak's realm import schema.
application: learning-portal
clientId: learning-portal
flows:
  authorizationCode: true
  pkceRequired: true

environments:
  staging:
    issuer: https://sso.staging.example.org/realms/learning
    redirectUri: https://portal.staging.example.org/oidc/callback
    clientCredentialRef: learning/staging/oidc/portal-client-secret
  production:
    issuer: https://sso.example.org/realms/learning
    redirectUri: https://portal.example.org/oidc/callback
    clientCredentialRef: learning/prod/oidc/portal-client-secret
```

Deployment tooling maps this document into supported Keycloak configurations. Never feed illustrative fields straight into Admin API or realm imports expecting them to work.

Config builders should enforce field allowlists and type validation. Running find-and-replace on domains in an export file can miss URLs, embedded secrets, mappers, or provider states. Unsupported fields should fail the build cleanly with explanations rather than being silently ignored.

### 7.3. Verifiable Promotion Steps

```text
Config template + approved changes
    -> render environment-specific config
    -> verify issuer/URLs/references/permissions
    -> deploy using target environment identity
    -> issue secrets and private keys at target
    -> test appropriate login/API/revocation flows
    -> store evidence containing no secret values
```

Values returned from Admin APIs, exports, or deployment tools may be masked, omitted, or replaced with placeholders depending on context. Never treat masked strings like `**********` as recovery credentials. Tooling must know which fields are references, which are supplied externally, and which are absent from artifacts.

## 8. CI/CD Must Know Which Environment It Operates On

### 8.1. Do Not Infer Environment Solely from Branch Names

A pipeline named `deploy-staging` can still call production URLs if variables get overridden. Before any write operation, bind a controlled set of checks:

```text
target environment
expected issuer
expected admin/API endpoint
expected realm
credential identity/scope
secret namespace
artifact/configuration revision
```

On mismatch, abort before writing. Never fall back to another endpoint after auth errors, and never search for higher-privilege credentials to "make it succeed".

Staging deploy identities must hold no production deploy rights. Production secret read access must not be granted to every job merely for running on the same CI system. Shared artifacts should hold configs and code, never pre-baked secrets from one environment.

### 8.2. Verify Public Metadata Before Deployment

Read-only Bash example checking a predetermined production issuer's discovery:

```bash
EXPECTED_ISSUER='https://sso.example.org/realms/learning'

curl --fail --silent --show-error \
  "$EXPECTED_ISSUER/.well-known/openid-configuration" \
  | jq --arg expected "$EXPECTED_ISSUER" \
      'if .issuer == $expected then
         {issuer, authorization_endpoint, token_endpoint, jwks_uri}
       else
         error("unexpected issuer")
       end'
```

This checks issuer inside metadata. Pipelines must further verify endpoints per policy and handle tool exit codes properly, including pipeline shell failures. Never treat this illustrative snippet as a complete deployment system.

Never print admin access tokens, client secrets, or full environment variables to prove you targeted production. Use workload identity, environment names, revisions, and safe metadata.

### 8.3. Drift Must Be Detected Per Environment

If someone manually adds a dev redirect to a production client, the next release must detect the drift. You need a way to diff live config against approved intent without pulling real secrets into public diffs.

Note that per-environment differences can be valid: endpoints, credential references, accounts, and rotation timestamps need not match. Comparisons should normalize allowed differences while still catching shared keys or over-broad privileges.

## 9. Boundary Verification Matrix

### 9.1. Negative Tests Matter as Much as Positive Tests

One successful production login does not prove staging is isolated. Test paths that ought to be blocked using authorized accounts and tools in controlled environments.

| Scenario | Expected result |
|---|---|
| Production token with right audience and permissions calling prod API | Accepted when all other conditions pass |
| Staging token carrying same audience and role calling prod API | Rejected due to wrong issuer/trust set |
| Dev token self-declaring `environment=production` | Rejected; that claim creates no trust |
| Production token with wrong audience | Rejected even with valid signature |
| Staging client credential sent to production token endpoint | Fails authentication against prod registration |
| Staging deploy identity calling prod Admin API | Blocked by designed permissions or network boundaries |
| Dev workload reading production secret namespace | Denied |
| Production client requesting redirect to staging callback or localhost | Rejected if outside approved design |
| Staging email job | Reaches only permitted test services/recipients |
| Rebuilding staging from config template | Works using staging keys and secrets without reading prod data |

Never use real production credentials to "test whether staging accepts them" when metadata, store permissions, and controlled token tests can prove it. Every test must avoid opening a new leak vector.

### 9.2. Proving Private Keys Are Not Reused

For asymmetric keys, compare public-key fingerprints or JWK thumbprints to detect identical key material across environments. You do not need to export private keys to do this.

Comparing `kid` alone is insufficient:

- Two different `kid` values can still point to identical key material.
- Two identical `kid` values can represent different keys across two issuers.

Inventories should tie fingerprints to environment, issuer, algorithm, purpose, and provider. For shared secrets, rely on provenance, versioning, and controlled workflows; never dump all plaintext into one file to compare.

### 9.3. Test Recovery Paths and New Nodes

A freshly provisioned node or recovered environment might pull stale images/configs mounting the wrong namespace. Boundary checks must therefore cover:

- Nodes freshly built from current artifacts.
- Database restores connecting to the right environment's secret store.
- Scaling the cluster to another region.
- Background jobs like LDAP sync, email sending, or Admin API calls.
- App behavior when discovery/JWKS is temporarily unreachable.

Never let network failures make an application fail over to another environment's issuer. High-availability designs must preserve designed trust boundaries rather than picking a weaker identity source just because it responds.

## 10. When Shared Keys or Secrets Are Discovered

### 10.1. Triage Before Fixing

Suppose staging and production are found to share a signing key fingerprint. Answer:

1. Is it identical private key material or merely a colliding `kid` name?
2. Where does the key live: provider, file, image, database snapshot, or backup?
3. Who and which workloads were able to read sources holding the key?
4. Which APIs trust that key and do they validate issuer/audience properly?
5. Were other credentials also copied during the same staging build?

Do not merely rename `kid` or rename the provider. Those actions do not alter shared key material.

### 10.2. Production Key Reached a Lower-Trust Environment

If exposure of a production private key is realistic, treat it as an incident of matching scope:

- Generate a new production key in a secure source; confirm all issuers switched.
- Decide trust withdrawal for the old key across verifiers, including JWKS caches and pinned static keys.
- Assess where sessions must terminate, permissions be revoked, or re-authentication required.
- Clean copies across staging, artifacts, images, backups, and related access grants.
- Monitor tokens/errors and anomalous activity within available observability.

Simply adding a new key while leaving the compromised key trusted indefinitely does not finish remediation. Forged tokens can carry lifetimes chosen by whoever holds the private key, so waiting for "normal access tokens to expire" is insufficient.

### 10.3. Connection Secrets Shared Across Environments

For client secrets, SMTP credentials, or LDAP bind passwords, issue separate values at the owning sources and migrate the right workloads. After verification, revoke the shared value according to urgency.

Changing the secret only in staging does not stop production from depending on the old value. Changing the value at a shared source can break both sides. Inventory all consumers and coordinate rather than editing individual files blind to target-system permissions.

Never copy a production value into a new staging secret store and call that environment isolation. A new namespace must hold a new value with appropriate new access rights.

## 11. Backups, Data, and Recovery by Environment

Production backups sit inside the production protection boundary even while unrestored. Anyone able to download snapshots holding keys and credentials could bypass Admin Console controls.

When generating test data:

1. Prefer synthetic datasets or data de-identified through formal procedures.
2. Provision realms/clients from controlled configurations.
3. Create separate test users, role assignments, and test credentials.
4. Supply keys and secrets from non-production stores.
5. Check background jobs and egress before opening the environment to testers.

Never rely on "we'll delete secrets after cloning" if the clone was created in a broadly accessible place or booted and called real systems. Sensitive copies existed in that window and may have been read.

If an organization needs to restore production into an isolated environment for drills, design separate permissions, networking, data handling, and disposal. It is not equivalent to ordinary daily staging for developers.

## 12. Applied Exercise

A team runs three realms in the same Keycloak cluster. Client ID is `portal` everywhere. For testing convenience, they:

- Copied the production key provider into staging.
- Shared the portal backend secret.
- Added `https://portal.dev.example.org/*` to the production client's redirect URIs.
- Let dev pipelines read the entire secret store.
- Configured APIs to verify only signature and audience `course-api`.

**Task:** point out cross-boundary paths and propose a remediation order.

**Analysis approach:**

1. APIs lack issuer validation, so they can accept out-of-environment tokens if signature and audience match. Bind issuers and right key sets, then run cross-environment negative token tests.
2. Copying the key provider introduces the risk of production private keys being used in staging. Treat as an incident, generate fresh material, and withdraw old trust per plan; renaming realm or `kid` is insufficient.
3. Sharing backend secrets lets lower-environment credentials authenticate against the production client. Issue independent credentials per registration and revoke shared values.
4. Production redirect URIs permit dev targets, creating a path leaking protocol outputs to lower-trust sites. Narrow to exact production callbacks, checking logout and other URLs too.
5. Dev pipelines can read production secrets, so store permissions must be narrowed alongside re-issuing potentially exposed values.
6. Three realms sharing one cluster still share underlying risk layers. After urgent remediation, evaluate separating production at deployment, admin, data, and backup levels.

Exact ordering depends on evidence of active exploitation and blast radius. Coordinate fixes across issuers, verifiers, and secret stores; never complete one item in isolation and leave remaining paths open.

A useful boundary inventory can be written as:

```text
Environment: production
Issuer and realm: verified values
Deployment/database/backup: boundaries and authorized principals
Clients: registrations, types, flows, callbacks, audiences
Keys: public fingerprint, provider, owner, lifecycle
Secrets: references and versions, no plaintext
Deployment identity: permissions and scope
External integrations: endpoints, accounts/clients, accessed data
Cross-environment rejection evidence: test IDs and outcomes
Remaining shared exceptions: reason, risk, owner
```

The target competency is demonstrating that a user or workload privileged in staging **still cannot exercise those privileges in production**. Proof must come from independent keys, bound issuers, separate clients and credentials, properly scoped infrastructure rights, and cross-environment rejection tests.
