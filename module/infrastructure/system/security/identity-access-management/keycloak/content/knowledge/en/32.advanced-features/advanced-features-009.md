# Evaluating Support Status Before Enabling Optional Features

## 1. Objectives and Use Case

In an IAM system, enabling an optional Keycloak feature can change login flows, token structure, session management behavior, or how nodes share state. Therefore, the question to answer before changing configuration is not only "can the server start?" but also "does this feature match the level of commitment the system requires?"

Suppose an operations team sees a feature that reduces password entry friction. The feature appears in the documentation of a new release and can be enabled via configuration. However, production runs an older version; the vendor supports a different list; and application libraries do not yet satisfy the full protocol. Enabling the feature on a test machine does not close these gaps.

This lesson helps learners:

- Distinguish lifecycle status, configuration state, and operational support scope.
- Gather evidence for the exact Keycloak version and distribution in use.
- Assess dependencies, compatibility, attack surface, and data impact.
- Formulate a decision to enable, run a bounded evaluation, or defer the feature.
- Prepare testing, rollout, monitoring, and a plan to return to a safe state.

These principles apply to centralized identity management, OIDC/SAML, MFA, identity provider brokering, session management, and multi-tenant deployments. The content does not depend on any programming language or application framework.

## 2. Three Different Questions About a Feature

Do not use the word "supported" as a single conclusion for every dimension. Separate three questions:

| Question | Meaning | Evidence required |
|---|---|---|
| Does the feature exist in the running build? | The build contains the capability and recognizes related configuration | Version, distribution, feature list, and help output of that exact build |
| Is the feature enabled and actually active? | Configuration takes effect and behavior meets requirements | Effective configuration, matching startup info, behavioral tests |
| Within what scope is the feature supported? | Stability level, operating conditions, and incident resolution commitments | Lifecycle docs, support boundaries, release notes, vendor policy |

For instance, a feature may exist in source code yet be disabled by default. It may also work in a community build while falling outside the support commitments of a commercial distribution in use.

Conversely, a stable capability may require additional conditions regarding databases, protocols, browsers, proxies, or deployment topology. A "stable" label does not guarantee every configuration combination is valid.

## 3. Understanding Lifecycle Statuses Accurately

Exact names and definitions must be read from release and vendor documentation. The table below is an evaluation guide, not an immutable list of statuses across all Keycloak versions.

| Common status | How to interpret during evaluation | What must not be inferred |
|---|---|---|
| Supported or stable | Capability is considered ready for use under published scope and conditions | All scenarios, every extension, or every provider are supported |
| Preview | Capability offered for early evaluation; interfaces, behavior, or support conditions may still change | Safe for production simply because documentation exists |
| Experimental | Capability under exploration or development; assurance level may be lower | Long-term upgrade paths and compatibility are guaranteed |
| Deprecated | Capability recommended for retirement or replacement per roadmap | Already removed immediately, or maintained indefinitely |
| Removed | Capability dropped from the relevant release | Can be restored with an old configuration flag |
| Not in build | This distribution or version does not include the needed capability | Setting an arbitrary environment variable will add it |

A feature can transition between statuses across releases. One version of a feature may still be preview while another version has a different stability level. Never copy a status label from an old article and apply it to every environment.

### 3.1. Lifecycle Status Is Not Enable/Disable State

All of the following statements can be true simultaneously:

- A feature is supported yet currently disabled.
- A preview feature is enabled in a test environment.
- A deprecated feature is still running in production.
- A feature is enabled yet no realm or client uses it.

Therefore, evaluation records must document lifecycle, configuration, and actual usage separately.

### 3.2. Protocol Standards and Implementation Maturity

A published protocol standard does not prove every Keycloak feature implementing that standard shares the same support level. Check protocol profiles, mandatory options, limits, and interoperability with the other side.

Similarly, an identity provider advertising support for a standard does not mean every flow, algorithm, or client type is compatible with your environment.

## 4. Locking Down Environment Identity Before Looking Up Docs

Evaluating simply under the name "Keycloak" is insufficient. First, identify exactly what is being evaluated:

- Full version, including patch level.
- Community distribution, vendor distribution, or internal build.
- Image digest or identifier of the artifact that will actually deploy.
- Deployment style: single-node, multi-node, containers, VMs, or managed service.
- Database, related versions, and HA model.
- Reverse proxy, ingress, public paths, and TLS termination mechanism.
- Extensions, themes, or integrated components with potential impact.
- Support tier or vendor commitment scope, if applicable.

Read-only commands can confirm versions and options advertised by the binary in use. Example using Unix-style commands:

```bash
bin/kc.sh --version
bin/kc.sh build --help
bin/kc.sh start --help
```

On other platforms, use the distribution's launcher and syntax. Help commands and output capabilities vary by version; never treat output from a different machine as evidence for the artifact heading to production.

Never paste full configuration or environment variables into public tickets. Output may contain internal URLs, credentials, or sensitive data depending on deployment and tooling.

## 5. Building an Evidence Chain

A sound decision should be reproducible by reviewers. Start reading from the exact version, then expand to other sources only when clarification is needed.

1. **Release feature catalog:** Exact name, feature version if any, status, default state, and dependencies.
2. **Configuration and operations guides:** How to enable/disable, when applied, deployment limits, and additional requirements.
3. **Release notes:** Behavior changes, known issues, bug fixes, and related warnings.
4. **Upgrade or migration guides:** Data changes, rollback capability, components that must upgrade together.
5. **Distribution support matrix:** Supported combinations and exceptions in service tiers.
6. **Integrator documentation:** Clients, wallets, identity providers, proxies, or related services.
7. **Test results in a representative environment:** Behavioral evidence for the specific configuration planned.

Issue trackers and community threads help uncover bugs, yet a comment never replaces an official support statement. Conversely, do not ignore a confirmed bug merely because an overview page still shows a stable label.

### 5.1. Reading for the Right Point in Time and Version

"Latest" documentation may describe a different version than production. Whenever possible, select versioned documentation and record the access date or documentation version.

If matching documentation cannot be found, document the gap explicitly and seek authoritative vendor sources. Never guess status from a feature name or a screenshot.

### 5.2. Recording Scoped Conclusions

A statement like "this feature is supported" is too broad. A more useful conclusion is:

> Approved use of feature X version Y in artifact Z, for clients in pilot group A, under configuration C and listed constraints. Not yet approved for remaining tenants.

Explicit scope prevents turning an experiment into a system-wide default rule.

## 6. Versioned Features and the Risk of Defaults

Some Keycloak versions support versioned features. Where applicable, feature name and feature version must be treated as two parts of configuration.

Points to verify:

- Which versions of the feature exist in the current server build?
- Which version does configuration select if only the feature name is specified?
- Can the version be pinned explicitly, and what is the exact syntax?
- Does a newer server release change the default selection or drop older versions?
- Are data or clients compatible across feature versions?

Never assume "omitting the version" guarantees identical behavior after an upgrade. Version selection rules depend on the mechanism published by that release.

Pinning a specific supported version communicates configuration intent clearly. However, it does not guarantee that feature version is maintained forever; keep tracking deprecation roadmaps and upgrade guides.

### 6.1. Avoid Enabling Whole Groups Just for One Capability

Broadly enabling a group of developing features can activate more capabilities than intended. Across upgrades, group membership may also change.

Prefer identifying the exact capability needed, exact version where applicable, and all required dependencies. Then compare the effective feature set before and after the change.

If documentation requires enabling dependencies, record each dependency and its impact. Never treat dependencies as implementation details to omit from security review.

## 7. Understanding When Configuration Takes Effect

Some feature settings belong to the server build phase. In deployments using pre-optimized builds, changing environment variables at startup may fail to produce the expected state if the artifact was not rebuilt accordingly.

Distinguish:

| Change type | Questions to answer |
|---|---|
| Build-time configuration | Must a new artifact be built? Into which build were values baked? |
| Runtime configuration | Is a restart needed? How does each node receive the exact same values? |
| Realm/client configuration | Where are changes stored? Who may edit them? Which apps are affected? |
| Extension or provider change | Must a new artifact be packaged and verified? Which server version is compatible? |

Configuration names such as `features` and `features-disabled` appear in Keycloak's feature management mechanism. When applying them, take feature names, values, and syntax from the running version. Never use illustrative names from internal docs as production values.

The deployment path should be explicit:

```text
Controlled configuration source
        ↓
Build artifact with approved feature set
        ↓
Test that exact artifact
        ↓
Deploy by immutable identifier
        ↓
Confirm post-deployment state and behavior
```

Do not just verify a config file contains the desired line. Verify the build, startup process, and runtime behavior all match the approved change.

In a multi-node cluster, never leave some nodes with a feature and others without it unless that combination is explicitly documented as valid. Inconsistencies often surface only when logins cross nodes or handle rare request types.

## 8. Assessing Impact Along the Identity Path

An optional feature can affect more steps than where it appears in the admin UI.

```mermaid
flowchart LR
    U[User or service] --> I[Login and authentication]
    I --> F[Identity linking and mapping]
    F --> P[Authorization decision]
    P --> T[Token or assertion]
    T --> A[Applications and APIs]
    I --> S[Sessions and logout]
    S --> A
    C[Feature configuration] --> I
    C --> F
    C --> P
    C --> T
    C --> S
```

### 8.1. Login and Authentication

Does the feature alter authentication methods, MFA requirements, assurance levels, or account recovery? Test success paths, failure paths, and users who do not yet meet prerequisites.

A new method must never create a bypass around mandatory controls. Different login paths must be evaluated under the same policy: direct login, identity provider brokering, account reset, and step-up flows if any.

### 8.2. Tokens, Assertions, and Clients

Does the feature alter claims, algorithms, audiences, lifetimes, or how clients receive information? A small server change can cause clients to reject tokens or accept information too broadly.

Test both OIDC and SAML applications if within impact scope. Never assume testing one client represents all client types.

### 8.3. Sessions and Logout

Evaluate milestones: session creation, refresh, expiration, revocation, and logout. If the feature changes where sessions are stored or how they synchronize, test multi-node scenarios, node failures, and sessions created prior to the change.

### 8.4. Authorization and Multi-Tenancy

Does the feature add admin roles, endpoints, or configuration access? Could a capability intended for one user group inadvertently apply to all realms or tenants?

In a shared-server deployment, enabling a feature at server level can have a wider reach than business scope at realm/client level. Configuring only one realm does not guarantee all global effects stay confined to that realm.

### 8.5. Data Governance

Check whether the feature adds tables, alters schemas, stores credentials, or generates new personal data. Define retention periods, backups, deletion, and recoverability.

Disabling a configuration flag rarely deletes data already created. New data can also prevent older server versions from reading the database after an upgrade.

## 9. Compatibility Must Be Tested in Combinations

Never evaluate a feature in isolation when the real system depends on many components.

| Component | Example compatibility questions |
|---|---|
| OIDC/SAML clients | Do they handle new responses, claims, and errors properly? |
| Identity providers | Do they support the exact flow and protocol profile used? |
| Browsers or devices | Does the feature require special APIs, cookie policies, or device capabilities? |
| Proxies and ingress | Are headers, public URLs, redirects, and connections handled properly? |
| Database | Are schema, migrations, transactions, and support limits compatible? |
| Keycloak cluster | Does it support the planned upgrade, sync, or mixed-version strategy? |
| Extensions and themes | Do they rely on modified interfaces or old behavioral assumptions? |
| Monitoring systems | Do they receive new signals and classify errors accurately? |

Represent the test matrix around combinations actually needed rather than testing every theoretical permutation. Prioritize high-traffic combinations, high-privilege combinations, and those with strict assurance demands.

Never use a single-node test result to conclude a feature fits a high-availability cluster. Sync, session, or cache bugs frequently require node-failover and recovery scenarios to surface.

## 10. Pre-Activation Test Plan

Testing aims to confirm business requirements and security constraints—not merely checking that a flag appears.

### 10.1. Expected Flows

- Eligible users or clients use the feature successfully.
- Out-of-scope targets continue following the designed policy.
- Tokens, assertions, sessions, and output data contain the exact required content.
- Recovery mechanisms or fallback methods meet business requirements.

### 10.2. Rejected Flows

- Requests missing mandatory conditions are rejected.
- Invalid, expired, revoked, or wrong-tenant data is not accepted.
- Unauthorized users cannot modify related configuration or data.
- Alternate paths do not allow bypassing the required authentication level.

### 10.3. Disruptions and Load

- Slow, failing, or disconnected dependencies.
- A node stopping mid-transaction.
- Retried requests, expired sessions, or users navigating back to prior screens.
- Increased traffic and accumulated data approaching production operations.

### 10.4. Upgrade and Rollback

- New artifact deploys from the exact tested configuration source.
- Existing sessions and legacy data are handled per expected policy.
- Backups restore successfully per defined procedures.
- Discontinuing the feature does not strand users without any valid login path.

A failed test must change the decision or configuration. Never lower acceptance criteria just to match current output without re-evaluating requirements.

## 11. Disabling a Feature and Rolling Back Are Two Different Things

Many teams treat "flipping the flag back to false" as a complete rollback plan. That holds only when verified that the change leaves no state or data needing further handling.

Ask:

1. When the feature is turned off, is newly created data kept, ignored, or in need of conversion?
2. How will users who enrolled in the new method continue signing in?
3. Do already-issued tokens and sessions persist after turning it off?
4. Did the schema change? Does the old version support the modified database?
5. Will new realm or client configs break the older version?
6. Must components outside Keycloak roll back simultaneously?

Never run an older server binary against an upgraded database solely because the old container image is still available. Rollback capability must rest on verified migration guides and recovery plans.

A rollback plan may involve halting new traffic, preserving data consistency, restoring an appropriate snapshot, deploying the matching artifact, and re-verifying login paths. Data loss during the recovery window must be evaluated before deployment.

## 12. Deciding to Enable, Pilot, or Defer

Use the following table to structure decisions:

| Condition | Typically appropriate decision |
|---|---|
| Status and support scope meet requirements; tests pass; recovery path exists | Approve deployment within defined scope |
| Feature still in preview but evaluation needed and environment is isolated | Bounded pilot with explicit owner and evaluation deadline |
| Missing evidence on support or deployment combinations | Defer from critical paths; gather evidence first |
| Bug affects authentication integrity or authorization | Do not deploy until mitigations satisfy requirements |
| Feature deprecated with an available alternative | Plan transition; avoid unnecessary expansion of use |
| No recovery path meeting service requirements | Adjust deployment design before enabling |

Never use an average score to obscure a mandatory requirement. For example, UX benefits cannot offset uncertainty over who can grant admin privileges or inability to recover within committed bounds.

Preview does not mean forbidden in all cases. It demands a decision aligned with context, risk appetite, accountability, and change tolerance. Likewise, a supported label does not waive testing and operations.

## 13. Sample Evaluation Record

The template below is an internal decision record, not a Keycloak configuration file. Replace bracketed placeholders with real evidence.

```yaml
assessment:
  feature_name: "<exact feature name>"
  feature_version: "<version if applicable>"
  server_version: "<full version>"
  distribution: "<distribution>"
  artifact_digest: "<artifact identifier>"
  lifecycle_status: "<per chosen version documentation>"
  enabled_by_default: "<confirmed or not applicable>"
  vendor_support_scope: "<scope and limits>"
  intended_use: "<problem to solve>"
  affected_realms: ["<in-scope realm>"]
  affected_clients: ["<in-scope client>"]
  dependencies: ["<verified dependency>"]
  evidence:
    - "<version documentation and relevant section>"
    - "<release notes or migration guide>"
    - "<artifact test results>"
  data_effects: "<data changes and retention>"
  recovery_plan: "<verified recovery procedure>"
  decision: "<enable / limited-evaluation / defer>"
  owner: "<responsible team>"
  review_trigger: "<upgrade, status change, or specific date>"
```

`lifecycle_status` records what the vendor publishes; `decision` records the organization's choice. Never replace lifecycle labels with personal opinions like "looks fine."

Once decided, actual configuration, deployment manifests, and artifacts must trace back to the same record. If the environment is later edited manually, initial evaluation evidence may no longer accurately describe the system.

## 14. Bounded Rollout and Post-Activation Monitoring

For high-impact features, rolling out by scope helps catch bugs before broad exposure. Scope can be a test environment, internal users, or selected clients if architecture and the feature permit such boundaries.

Do not assume every feature can be enabled for a subset of nodes or a subset of realms. For server-level settings, design containment on an appropriate deployment set and confirm support conditions first.

After activation, monitor metrics reflecting both purpose and risk:

- Login success and failure rates by flow, client, or required scope.
- Authentication completion times and user retry counts.
- Token refresh, logout, and account recovery errors.
- Unusual shifts in permission grants or token issuance.
- Latency, downstream dependency errors, and cluster resources.
- Support tickets or feedback showing users getting stuck.

Define stop or rollback criteria before rollout. Criteria should come from service requirements and system baselines rather than arbitrary numbers.

When all metrics align, expand per the decided scope. If errors appear, record exact configuration and artifacts to distinguish feature bugs, integration bugs, and misconfiguration.

## 15. Re-Evaluating on Upgrades

A decision to enable a feature does not hold indefinitely. Trigger re-evaluation on:

- Server version upgrade or distribution change.
- Feature lifecycle transition or default version change.
- Security advisories, critical bugs, or support-boundary changes.
- Database, proxy, deployment method, or HA model changes.
- Upgrades to clients, identity providers, or integrated components.
- Expansion to tenants or user types with different requirements.
- Changes in data regulations, authentication assurance levels, or business requirements.

Before every upgrade, compare at least three things: desired features, configured features, and effective features in the new artifact. Changed defaults must be treated as deployment changes even when configuration files show no diff.

## 16. Practice Exercise

An organization operates Keycloak for an employee portal and a partner portal on a multi-node cluster. The product team wants to enable a new login feature because a demo went well. The demo guide used the latest docs, while production lags by one release branch. The new feature may require users to enroll additional authentication data.

Build an evaluation record covering:

1. Which details must be pinned down about the server version and distribution?
2. What evidence is needed to conclude support status on the exact running version?
3. Is the feature enabled at build, runtime, or realm/client level? How does this affect rollout?
4. Which user group should test first, and does the feature support that scoping?
5. How will users who enrolled new data sign in if the feature must be turned off?
6. Which tests prove MFA is not bypassed and federated login is unaffected?
7. How will you confirm all nodes share matching configuration?
8. Which events will require re-evaluating the decision?

A good outcome is not necessarily enabling immediately. A good outcome is an evidence-backed decision with clear scope and operational readiness matching real requirements.

## 17. Principles to Remember

An optional feature should enter critical IAM paths only when its status on the specific artifact, support scope, dependencies, security impact, and data lifecycle are thoroughly understood.

Maintain the traceability chain from business requirement to support evidence, configuration, tests, deployment artifact, and recovery plan. This chain lets operations teams adopt Keycloak's advanced capabilities deliberately and re-evaluate them cleanly as the system evolves.