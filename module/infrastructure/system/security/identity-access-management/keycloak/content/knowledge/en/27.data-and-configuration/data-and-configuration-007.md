# Environment-Based Configuration Management and Change Control

A Keycloak system typically has development, testing, staging, and production environments. They must share core identity rules, yet must differ in hostnames, databases, secrets, certificates, application addresses, and integrated systems. If differences exist only in operators' memories or unrecorded Admin Console edits, it becomes hard to tell which environment is accurate and where a change will take effect.

In the **Data and Configuration** chapter, this lesson explains how to organize configuration by environment, designate authoritative sources, and control the entire change lifecycle. The content covers servers, realms, clients, roles/groups, authentication flows, IdPs, and Keycloak operations in general; it does not depend on Java or Spring.

## 1. Learning Objectives

After this lesson, learners can:

- Classify build, runtime, realm, secret, and operational data configurations.
- Organize shared elements alongside per-environment differences.
- Explain the precedence order of server configuration sources.
- Choose the right tools for bootstrapping and updating existing realms.
- Design a workflow for diff review, testing, applying, and post-change verification.
- Detect drift and handle emergency changes without losing track of authoritative sources.

Option names, APIs, and configuration reload capabilities may vary by version. Configuration snippets in this lesson are illustrative and must be cross-checked against the Keycloak version, Operator, and admin tools in use.

## 2. Classify Configuration Before Choosing Storage

| Layer | Examples | Timing or Application Mechanism |
|---|---|---|
| Build | Database vendor, features or providers requiring build, health/metrics per corresponding option | Artifact creation or managed build step |
| Server runtime | Hostname, database address, pools, proxy trust, certificate paths | Startup and supported reload mechanisms per option |
| Realm configuration | Clients, redirect URIs, scopes, mappers, roles, authentication flows, IdPs | Admin Console, Admin REST API, or suitable admin tools |
| Secrets/sensitive material | Database passwords, client secrets, private keys, LDAP/SMTP credentials | Secret sources, keystores/vaults, or specialized mechanisms |
| Business identity data | Users, credentials, memberships, sessions, and runtime-generated state | Business flows and corresponding data storage mechanisms |
| Infrastructure | Ingress, DNS, TLS, Service, network policies, resource limits | Infrastructure and deployment management tools |

Do not bundle everything into a realm JSON file and treat it as representing the whole deployment. A realm export does not contain all server or infrastructure settings and may contain data unsuitable for version control.

Nor assume all user attributes or group memberships are infrastructure configuration. A system may source memberships from HR or LDAP; a configuration reconciler must not delete that data simply because it is absent from a repository.

## 3. Designate Authoritative Sources and Owners

For every resource or field group, know which source dictates the desired state. For example:

| Scope | Illustrative Authoritative Source | Owner |
|---|---|---|
| Image and build options | Build recipe plus approved artifact | Platform team |
| Runtime and networking | Deployment/Operator CR and infrastructure config | Operations team |
| An application's client | Application's managed declaration | Application team with IAM coordination |
| Authentication flows and client policies | Approved identity configuration set | IAM/security team |
| Secret values | Per-environment secret store | Credential-owning team |
| Users/memberships | Source systems and business processes | Identity administration team |

One field should not be written by multiple controllers from conflicting sources. If a repository keeps setting one redirect URI while another job keeps replacing it, the system will oscillate instead of reaching a steady state.

The Admin Console remains valuable for investigation and permitted actions. However, for fields managed by automation, direct edits must either be fed back into the authoritative source or reverted per procedure; otherwise, the next reconciliation cycle may overwrite them.

### Ownership Must Be Sufficiently Granular

A client may have configuration sections managed by an application team and its secret managed by the IAM team. Update tooling must understand field scope and how the API handles representations. Do not send a stale representation carrying out-of-scope fields and accidentally overwrite another team's valid changes.

## 4. Shared Elements vs. Environment Differences

The goal is to reuse policies that must stay identical while expressing intentional differences clearly.

| Item | Can Be Shared | Often Differs by Environment |
|---|---|---|
| Role/scope model | Names, semantics, and core permission relationships | Certain integrations or test data |
| Authentication flows | Protection requirements requiring consistent testing | Test MFA/IdP systems, test data |
| Clients | Capabilities and required mappers | Redirect URIs, web origins, secrets |
| Servers | Artifacts and compatible features | Hostnames, databases, pools/resources per load |
| External connections | Integration types and TLS policies | Endpoints, CAs, service accounts |
| Observability | Rules and collection methods | Collector destinations, environment labels, appropriate thresholds |

Example parameter matrix:

| Parameter | Staging | Production |
|---|---|---|
| Public URL | `https://sso.staging.example.net` | `https://sso.example.net` |
| Database host | `db-staging.internal.example.net` | `db-prod.internal.example.net` |
| App callback | `https://learn.staging.example.net/callback` | `https://learn.example.net/callback` |
| SMTP | Controlled test mail-catching service | Approved mail-sending service |
| Secret reference | Staging namespace/path | Production namespace/path |

Never reuse production credentials for staging just to reduce variable counts. Nor retain redirect URIs of all environments inside a single production client without an explicitly evaluated requirement.

### Avoid Unrecognized Security Differences

Staging must resemble production closely enough to catch MFA, TLS, proxy, claim, and authorization bugs. If staging disables all these checks, test results scarcely reflect real behavior.

Necessary differences must be documented and covered by alternative verification. Using a development profile on a personal machine does not mean that configuration can go straight to production.

## 5. Server Configuration Source Precedence Order

Keycloak prioritizes sources in the order: command line, environment variables, configuration file, and keystore configuration source. If the same option appears in multiple sources, the higher-priority source determines the value. [Keycloak — Configuration sources](https://www.keycloak.org/server/configuration#_configuring_sources_for_keycloak).

| Same Option | Representation |
|---|---|
| CLI | `--hostname=https://sso.example.net` |
| Environment | `KC_HOSTNAME=https://sso.example.net` |
| File | `hostname=https://sso.example.net` |

For example, if the configuration file changed the hostname yet the entrypoint still passes an old `--hostname`, the process continues using the CLI value. Inspecting individual files alone is insufficient; determine the effective configuration along with the source producing it.

### Keycloak Does Not Automatically Merge Environment Files

By default Keycloak reads `conf/keycloak.conf`. The `--config-file` option selects an alternative configuration file in place of the default; it does not automatically build a multi-file overlay mechanism named `dev`, `stage`, or `prod`. [Keycloak — Selecting a configuration file](https://www.keycloak.org/server/configuration#_format_to_include_a_specific_configuration_file).

If using bases and overlays, merging is the responsibility of the pipeline, templating tool, or infrastructure management tool. Merge rules must be defined and tested. Similarly, a `.env` file only takes effect if the shell, container runtime, or deployment tool actually loads it.

### Example Parameterizing a Runtime Config Snippet

```properties
# keycloak.conf snippet; deployment supplies DEPLOY_* variables.
hostname=${DEPLOY_PUBLIC_URL}
db-url-host=${DEPLOY_DATABASE_HOST}
db-url-database=keycloak
db-username=${DEPLOY_DATABASE_USERNAME}
db-password=${DEPLOY_DATABASE_PASSWORD}
```

Sensitive variables are supplied from a secret system, without placing real values in the repository. Never use a default fallback password that lets the process start silently when a variable is missing.

Server file placeholder syntax, realm import placeholders, and Vault SPI references belong to different contexts. Do not assume every Admin Console input box or every API field automatically resolves an environment variable shaped like `${...}`.

## 6. Separating Immutable Artifacts from Environment Configuration

A verifiable design typically promotes the same tested artifact across environments, supplying runtime configuration and secrets specific to each environment:

```text
Build recipe + version + providers/themes + build options
    → artifact with digest/checksum
        ├─ staging runtime + staging secrets
        └─ production runtime + production secrets
```

Keycloak's build options are baked into the optimized artifact; never put secrets into build options. Runtime options must be supplied via appropriate mechanisms instead of expecting a variable swap to alter a decision fixed at build time. [Keycloak — Optimized builds and runtime configuration](https://www.keycloak.org/server/configuration#_creating_an_optimized_keycloak_build).

If environments require different build options, treat them as distinct artifacts and test each. Do not call two artifacts "the same build" merely because they came from the same source revision.

Information to include in deployment records comprises the artifact digest, base config revision, overlay revision, admin tool schema version, and referenced secret identifiers. Actual secret values do not belong in that record.

## 7. Realm Bootstrap Differs from Updating an Existing Realm

Startup import via `--import-realm` is useful for initializing realms from JSON files. If a realm already exists, Keycloak skips that import operation. Thus editing an import file and restarting is not a repeatable update mechanism for all realm configurations. [Keycloak — Importing a realm during startup](https://www.keycloak.org/server/importExport#_importing_a_realm_during_startup).

| Need | Approach to Consider |
|---|---|
| Creating a new environment without realms | Tested bootstrap/import |
| Modifying existing clients or policies | Admin REST API, Admin CLI, or clearly scoped admin tools |
| Controlled migration/recovery | Suitable import workflow, backups, and node coordination |
| Continuous reconciliation | Controller with desired-state model, ownership, and dedicated verification |

CLI import with override is a different operation that can affect resources and caches in a running system. Do not use overwrite imports casually as a simple way to sync all of production on every merge. Adhere to the node stop/coordination requirements of the chosen import method. [Keycloak — Import and export commands](https://www.keycloak.org/server/importExport).

A community tool or script may provide reconciliation, but that capability belongs to the tool itself; it must not be assumed as Keycloak's default behavior. Check version compatibility, permissions, missing-field semantics, and deletion policies.

## 8. Designing Safe, Re-Runnable API Updates

The Admin REST API provides operations to manage realms, clients, roles, and other resources. Many endpoints distinguish realm name, business client ID, and internal client UUID; tooling must use the exact identifier for each operation. [Keycloak — Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/).

An update loop can be designed as:

```text
Read current state
    → identify exact resource and ownership scope
    → normalize managed fields
    → generate diff plan
    → apply changes in order
    → read back and verify result
```

### Idempotency Must Be Built, Not Assumed End-to-End

Re-running the same declaration must avoid creating duplicate clients, roles, or mappers. Tooling should check whether the target state already exists before creating new items, and inspect state when requests fail or time out.

If an API call succeeded server-side yet the client never received the response, blind retries can cause unintended side effects. Implement lookup and state confirmation before proceeding.

### Missing Fields and Lists Must Be Understood per API

Do not assume omitting a field always means "keep unchanged" or always means "delete." Test endpoint and tool semantics. Likewise, a list may be handled by full replacement rather than element-wise addition.

When multiple related changes exist, define creation order across roles, scopes, clients, mappers, and bindings. A sequence of API calls is not by default an atomic rollbackable transaction. If step three fails, know what steps one and two already modified and how to resume or revert.

### Deletion Policies Must Be Explicit

A resource absent from a declaration file is not necessarily authorized for deletion. It may belong to users, federation systems, or another team. Only reconcile deletions within explicitly marked ownership scope with a dedicated plan for that action.

## 9. Meaningful Diffs and Protecting Sensitive Data

Diffs must show reviewers before/after behavior, not just a huge JSON blob with shuffled key order. Keys may be normalized and read-only fields stripped per known schema, without losing critical differences.

| Data | How to Handle in Comparisons |
|---|---|
| Business names/keys | Use to match exact resources within environment scope |
| Internal IDs | Understand reference relationships; do not delete or alter arbitrarily |
| Object key ordering | May normalize to reduce noise |
| Meaningful list ordering | Preserve intact, e.g., execution order in authentication flows |
| Default values | Compare against known version/schema |
| Masked or unreadable secrets | Use managed references/versions; do not infer real values |
| Continuously changing operational data | Exclude from desired-state configuration scope |

Do not sort every array just to shrink diffs. Certain orderings represent execution behavior, priority, or mappings; improper normalization can hide a security change.

### Secrets Must Not Become Review Content

Store references or secret version identifiers rather than values. Final rendered artifacts may still contain secrets even when initial templates held placeholders; therefore control logs, caches, temporary files, and where change plans are stored.

Raw realm exports are not configurations safe to push to Git by default. They can contain secrets, credentials, and user data. A partial export masking certain fields does not make all remaining data public either.

If secret comparison is needed, design a mechanism at the authoritative source with appropriate permissions. Never print arbitrary hashes of low-entropy secrets into widely shared places, as they can aid value guessing.

## 10. Workflow for Controlling a Configuration Change

A workflow may consist of these stages:

1. **Propose:** describe the behavioral change, target resources/environment, and rationale.
2. **Plan:** read state close to application time, build diff within owned scope.
3. **Automated checks:** schema, required fields, environment-specific URLs, and security constraints.
4. **Test:** apply to a representative environment, test relevant flows.
5. **Review:** approve the diff and concrete impact, plus abort or recovery steps.
6. **Apply:** use a suitably scoped automation account, recording revision and per-step results.
7. **Readback:** re-read state, confirm actual configuration and behavior.
8. **Monitor:** observe errors, tokens, sessions, and drift post-change.

"Plan" or "dry run" in this workflow is a capability of the built or chosen automation, not a universal Keycloak flag for every realm change. Know whether the tool genuinely refrains from writing data in that mode.

### Reviews Must Spot Security Changes

Noteworthy diffs include opening redirect URIs/web origins, escalating role privileges, enabling service accounts, changing client authentication, adding mappers, altering authentication flows, weakening MFA requirements, changing IdP/JWKS endpoints, or altering proxy trust.

Reviewers must also see combined impacts. For example, adding a mapper and opening a scope together can inject new permissions into tokens even when each individual change looks small.

### Avoid Stale Plans

Between diff generation and application, another administrator or controller might modify the same resource. Implement coordination locks or revision/hash checks on managed portions, re-reading upon conflict and halting unexpected overwrites.

Do not assume every Keycloak endpoint provides identical optimistic concurrency mechanisms. If tooling needs it, confirm API behavior or coordinate at the tooling layer.

## 11. Environment Promotion Must Preserve Change Intent

Promotion should move the same tested logical change, with environment parameters explicitly bound:

```text
Shared configuration revision
    + staging overlay + staging secret references
        → test

Same shared configuration revision
    + production overlay + production secret references
        → production diff → apply → verify
```

Do not copy the entire staging state over production. Staging may hold test users, test endpoints, internal UUIDs, secrets, and temporary configs outside the approved change.

Environment checks may include:

- Production has no callbacks pointing to staging hostnames or developer machines unintentionally.
- Staging does not send emails or call production LDAP/IdP outside permitted scope.
- Secret references belong to the right environment and the deployment can read them.
- Hostname/issuer matches configurations of applications and token-consuming APIs.
- Proxy trust and egress scopes match each environment's network.
- Pool/resource settings are budgeted for actual replica counts.

Changing hostname or realm name can affect the issuer and identity trusted by external systems. Do not treat it as changing a display label. Plan for application configurations, existing tokens, and related callback flows.

## 12. When Using the Keycloak Operator

With the Operator, Keycloak infrastructure configuration should go through the corresponding Custom Resource. Official fields and `additionalOptions` make required information visible to the Operator; do not dump everything into `spec.env` when supported configuration fields exist. Secrets can be referenced via CR mechanisms. [Keycloak Operator — Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Example CR snippet for database password:

```yaml
spec:
  db:
    passwordSecret:
      name: keycloak-database-credentials
      key: password
```

Do not directly edit Operator-managed Deployments/StatefulSets and treat those edits as durable. Reconciliation can revert state from the CR. Clearly determine which changes trigger rollouts, how Secrets/ConfigMaps are watched, and which fields sit outside support scope.

Realm configuration remains a separate layer. The fact that an Operator manages the server does not prove it reconciles every client, role, and authentication flow from repository files. Verify exact capabilities of the deployed tooling.

## 13. Drift and Emergency Changes

**Drift** is divergence between actual state and desired state within tool-managed scope. Not every difference is an error: valid emergency changes, server-generated values, or out-of-scope resources may exist.

A drift check cycle should:

1. Read using a suitably scoped account without leaking secrets.
2. Normalize against known schema/version.
3. Compare strictly within the managed portion.
4. Classify differences and contact owners.
5. Choose to update the source, revert live state, or record a time-bound exception.

Do not automatically revert every sensitive drift upon detection. An emergency change locking an account, narrowing privileges, or disabling a compromised integration may be an active incident response measure. Controllers must have rules for this scenario.

### Break-Glass Workflow

Emergency actions should use governed accounts and privileges, recording who acted, timestamp, fields, and purpose. Once stabilized, bring retained changes back into the authoritative source and verify the reconciler does not restore an inappropriate state.

Break-glass accounts must not become the daily operational path. Periodically test emergency access per security procedures without letting credentials appear in docs or logs.

## 14. Reverting by Change Type

| Change | What to Assess When Reverting |
|---|---|
| Runtime without data impact | May require restart/reload per option mechanism |
| Build option or provider | Needs matching artifact and compatibility checks |
| Redirect URI, scope, role, mapper | Impact on existing tokens/sessions and dependent applications |
| Client secret/certificate/key | Is the old value still safe and authorized for use? |
| Authentication flow or MFA | Will users be locked out or forced to re-enroll? |
| Resource import/deletion | Were relationships, IDs, or non-recreatable data lost? |
| Version/schema upgrade | Needs data recovery plan per upgrade guide |

`git revert` only changes the declarative source; it does not automatically change Keycloak or infrastructure. Apply the matching revision and verify live state.

A leaked secret must never be restored simply for quick rollback. Tokens already issued with an unwanted permission do not automatically vanish after fixing the mapper or role. Account for token lifecycles, refreshes, sessions, and revocation mechanisms per architecture.

When an API call sequence fails midway, prioritize determining per-step state. Never restore the entire database to revert one client if doing so erases post-backup identity data without evaluation.

## 15. Verification and Change Records

Before considering a change complete, collect evidence for both configuration and behavior:

| Evidence | Examples |
|---|---|
| Approved source | Revision, change ID, environment scope |
| Artifact | Digest/checksum and related build options |
| Plan | Resources, fields added/modified/deleted, and expected impact |
| Readback | Saved state accurate within managed scope |
| Functional tests | Login, MFA, token claims, authorization, or relevant flows |
| Observability | No unexpected error spikes; all nodes received required config |
| Secrets | Accurate references/versions, no exposed values in artifacts |
| Recovery/exceptions | Error handling path and any remaining accepted differences |

A suitable practical exercise is creating a test client in staging, modifying a callback under control, inspecting the diff, applying, reading back, and re-running the same declaration. The second run should produce no unexpected changes. Then simulate drift within test scope and verify tooling classifies and handles it by ownership rather than deleting or overwriting arbitrarily.

Effective environment-based configuration management answers three questions: where the desired state lives, what the deployment actually runs, and which change brought it there. With clear ownership, meaningful diffs, and post-apply verification, Keycloak can be operated consistently across multiple environments and tenants while preserving an audit trail of security decisions.