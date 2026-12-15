# Credentials must not be in source code

## 1. From a short rule to a verifiable requirement

"Do not hardcode passwords" is a valid principle, yet insufficient for development, operations, and testing teams to align on implementation. A password might be moved out of a Java class and still sit in `application-prod.yml`, a Docker image, a committed `.env` file, a test report, or Git history. In that case, the risk remains intact.

In security requirements design, the objective is to separate **software definition content** from **authentication material used by the software**. Source code describes how to fetch and use credentials; credential values are supplied via a controlled channel, scoped by runtime identity and environment.

A sufficiently clear statement could be:

> Service source code and release artifacts must not contain secret values usable for authentication. The service must obtain secrets at runtime from an approved source; permission to read secrets binds to workload identity, environment, and intended purpose. If a mandatory credential cannot be retrieved, the service must not use a default credential or bypass authentication.

This statement directly links to the risks to mitigate:

- Readers of the repository obtain production credentials.
- A fork, source archive, or Docker image carries secrets outside control boundaries.
- A shared credential leaks and cannot be revoked individually for one service.
- Rotating a credential forces modifying source, rebuilding, and re-releasing the entire application.
- Logs, pipelines, or technical support tools inadvertently create extra copies of credentials.

This lesson focuses on specifying and proving this requirement across the development lifecycle. Selecting a specific secrets-management product is a subsequent architectural decision, not a substitute for the security requirement.

## 2. Identifying exactly what needs protection

### 2.1. Credentials and secrets are related but not synonymous

A credential is information or proof used in an authentication mechanism. A secret is data that must be kept confidential. A credential may comprise both public and secret parts—such as username and password, or client ID and client secret.

| Data | Must be kept secret? | How represented in source |
|---|---|---|
| Service account username | Depends on classification and context | May be configuration, yet avoid exposing unnecessary internal info |
| Service account password | Yes | Only reference names; never values |
| API key capable of granting service-call rights | Yes | Never commit real values |
| Active access token or refresh token | Yes | Never use as fixtures, examples, or debug data |
| OAuth client ID of a public application | Typically not a secret | May appear if matching the authentication mechanism's design |
| OAuth client secret | Yes | Issued only to components capable of protecting secrets |
| Public key or certificate containing only a public key | Not a secret cryptographically | May be distributed, yet integrity and authenticity still require protection |
| Private key, signing key, or keystore unlock password | Yes | Never place in source, even encrypted with an accompanying key |
| Logical name or path of a secret | Not a secret value | May be configured if matching metadata classification |

Do not ban every token-looking string without understanding its meaning; likewise, do not assume every label named "key" is public. A key embedded in a browser application might be an identifier designed to be public, or it might be a flaw exposing access rights. Classification must rely on privilege-granting capability and threat models.

### 2.2. Scope does not stop at `.java` files

Requirements must cover places where credentials commonly appear:

- Source, resources, profile-specific config files, and application startup scripts.
- Test fixtures, notebooks, documentation guides, request examples, and API-client collection files.
- Git commits, tags, branches, history deleted from the current branch, and accessible clones.
- Build scripts, pipeline config files, and parameters logged to build reports.
- Deployment config files, manifests, charts, and variables written directly in templates.
- JARs, WARs, source bundles, container images, image layers, and distributed build caches.

Outputs such as logs, traces, test reports, heap dumps, crash dumps, and technical support snapshots require separate controls within the same design, because credentials can flow from runtime into these locations even when initial source is clean.

A file deleted in a newer commit can still exist in history. Similarly, deleting a secret from the final directory inside a container does not guarantee it was never written to an earlier layer. Controls must follow the data path, not merely the visible state of the current directory.

## 3. Ways of "moving out of code" that keep the same risk

### 3.1. Moving passwords from Java into committed files

The example below remains a violation if the value replacing the placeholder is a real credential:

```yaml
# Illustrative example of configuration disallowed from commit with real values.
partner:
  username: service-account
  password: <REAL_PASSWORD_WOULD_BE_A_VIOLATION>
```

The YAML file is still part of source. That the file is meant only for a test environment does not make it safe: test credentials can unlock sensitive data, be reused in another environment, or help an attacker pivot within infrastructure.

### 3.2. Base64, string splitting, or hiding in variable names

Base64 is data representation, not secrecy. Concatenating string fragments, URL encoding, or renaming variables creates no access boundary. Anyone with source can recover the value.

Encrypting a secret file is meaningful only when the decryption key is independently protected. If ciphertext and the decryption key—or an unauthenticated way to fetch the key—coexist in the repository, repository readers can still retrieve the secret.

An encrypted-secrets-in-Git mechanism may be approved by an organization, yet requires its own contract: key management outside Git, decryption authorization, post-decryption content protection, rotation, and access tracking. It is not an automatic exception merely because a file ends in `.enc`.

### 3.3. Adding `.gitignore` after already committing

`.gitignore` helps prevent adding certain untracked files. It does not make Git stop tracking already-committed files, does not erase history, and does not revoke exposed credentials.

Hence having `.env` in `.gitignore` is a local-environment helper, not standalone proof that a repository contains no secrets.

### 3.4. Moving secrets to environment variables and calling it done

Environment variables can separate secrets from source, yet can still leak through deployment configs, process-management tools, debugging actions, or code printing the entire environment. Visibility depends on OS, runtime, and accessor privileges.

Mounted secret files also need read permissions, mount locations, lifecycles, and backup controls. A secrets-management service likewise needs proper access policies. **The secret-provisioning channel and access controls on that channel are part of the requirement**, not mere implementation details.

## 4. Model for provisioning credentials outside source

The desired flow can be depicted as follows:

```mermaid
flowchart LR
    R[Repository: code and reference names] --> B[Build receives no runtime secrets]
    B --> A[Artifact contains no credentials]
    A --> W[Deployed workload]
    I[Workload identity] --> S[Approved secret source]
    S -->|Issued by privilege and environment| W
    W -->|Authenticates| D[Target service]
```

This diagram distinguishes two needs often conflated:

1. **Build-process credentials:** such as permissions to read private dependencies or sign artifacts. They have their own lifecycle and privileges; they must never be packaged into outputs.
2. **Application runtime credentials:** such as database access or calling partner APIs. They never need to appear in source or during routine builds.

A pipeline having deployment privileges does not mean every test step, pull request, or dependency build needs production credentials.

### 4.1. Prefer workload identities and short-lived credentials where suitable

If the platform allows workloads to authenticate with an assigned identity and receive short-lived credentials, the application can reduce reliance on long-lived root secrets. Still, design must explicitly state:

- Which identities are granted access; whether services and environments are isolated.
- Which resources and actions credential requests are restricted to.
- When credentials expire and how they are renewed.
- What happens when the identity platform or secret source is unavailable.
- Whether issuance, reads, revocations, and access failures are logged.

Do not solve bootstrapping by committing a "master token" so the application can use it to fetch all remaining secrets. Bootstrap secrets must also have defined provisioning sources and protection boundaries.

### 4.2. Separate environments and narrow blast radius

Local applications must never automatically receive production secrets. A data-reading service does not need the same credentials as a migration process authorized to alter schemas. Credentials for two distinct services should be revocable independently per the target system's access design.

This separation answers the verification question: if service A's credential leaks, which resources remain outside the reach of that credential?

## 5. Writing security requirements with clear scope and acceptance

Not every system needs the same technology, rotation cadence, or availability tier. The figures below are **example decisions for a hypothetical system**, not mandatory thresholds for every product.

| ID | Illustrative requirement | Acceptance evidence |
|---|---|---|
| CRED-SRC-01 | Repositories and release outputs contain no real credential values, including non-production environment credentials | Scan report across defined scope; config review and inspection of representative artifacts |
| CRED-SRC-02 | Source holds only config names or secret references; no default secrets or credential-bearing fallback paths | Config inspection and missing-secret testing |
| CRED-SRC-03 | Each workload reads only secrets provisioned for its exact service, environment, and purpose | Access policies; attempting to read an out-of-scope secret fails |
| CRED-SRC-04 | Runtime credentials are provisioned via an approved source and never passed via CLI arguments in standard deployments | Deployment configs; inspection of launch commands and provisioning sources |
| CRED-SRC-05 | When mandatory credentials are absent, the application does not serve business logic needing them and never skips auth | Startup or readiness tests per architecture; explicit denial results |
| CRED-SRC-06 | Pipelines block secrets detected in new changes; exceptions require owner, justification, and expiration | Testing with disabled sentinel samples; evidence of gates blocking merge or release |
| CRED-SRC-07 | Logs, traces, error reports, and test reports contain no secret values; dumps potentially containing secrets have access and retention controls | Inspect outputs across supported success, failure, and debug branches |
| CRED-SRC-08 | Runtime credentials can be rotated without modifying or rebuilding source | Secret rotation drill; artifacts and source keep the same version |
| CRED-SRC-09 | The system has a workflow to revoke leaked credentials and confirm old credentials are no longer accepted | Revocation drill; authentication attempts with old credentials fail |
| CRED-SRC-10 | Inventory of owner, environment, purpose, target resource, and lifecycle policy exists for every credential type | Metadata catalog containing zero secret values |

CRED-SRC-01 cannot be proven solely by a "zero findings" scanner report. Scanners have limits; document what was scanned, with which rules, and what requires supplemental controls. A clean scan report is only one piece of evidence in the evidence set.

Each requirement should have an implementation owner and a verification owner. For instance, the app team owns removing fallbacks in Java; the platform team owns per-workload secret provisioning; QA verifies behavior on missing credentials and denied access.

## 6. Java example: fetching secrets at runtime and halting when missing

Suppose a payment service needs a token to call a partner. Source knows the config variable name `PAYMENTS_API_TOKEN`, yet not the token value.

```java
public final class RequiredSecrets {

    private RequiredSecrets() {
    }

    public static String paymentsApiToken() {
        return requiredEnvironmentSecret("PAYMENTS_API_TOKEN");
    }

    private static String requiredEnvironmentSecret(String variableName) {
        String value = System.getenv(variableName);

        if (value == null || value.isBlank()) {
            // Only mention the configuration name; never include values in errors.
            throw new IllegalStateException(
                "Missing required runtime secret: " + variableName
            );
        }

        // Do not trim or alter credential contents.
        return value;
    }
}
```

The snippet uses Java 11+ APIs. The secret source in this example is an environment variable; how that variable is provisioned belongs to out-of-source runtime configuration. Never put real values in a committed launch script to "satisfy" this example.

When integrating with an API client library, pass the token directly to the component responsible for authentication. Never print the token to prove it loaded; never put the token into URLs, error messages, or objects with a `toString()` that automatically dumps all fields.

Key decisions in the example:

- No default values like `dev-token`, shared local passwords, or "temporary" tokens.
- Both missing and blank cases are treated as invalid configuration per the application contract.
- The value is not normalized with `trim()`, as that can alter a credential generated by the issuer.
- Error messages supply sufficient operational signals without printing secret values.

The example does not solve secret-source access control, memory residency duration, or dynamic rotation on its own. If a library accepts only `String`, do not claim secrets can be guaranteed wiped from the Java heap: `String` is immutable and copies may exist outside application code control. Minimizing where references are held, avoiding needless copies, and restricting dump access are suitable complementary requirements.

### 6.1. Do not let fallback paths break the requirement

A configuration like the following creates risk even when normal production supplies the secret properly:

```text
token = runtimeValue exists ? runtimeValue : sharedDevelopmentToken
```

When deployment forgets to provide the variable, the app can silently run with a shared credential. This both hides misconfiguration and makes authentication behave differently from design.

If local mode needs a mock service requiring no credentials, specify it as an explicit profile or configuration bounded by environment and destination. Never use real credentials as a hidden bridge between local and production.

### 6.2. Distinguish fail-closed requirements from availability requirements

Fail-closed here means never performing an authenticated operation with invalid authority or by skipping authentication. It does not force every application to shut down its entire process immediately when a secret source briefly errors.

For example, a system might permit using a previously fetched credential if still valid and allowed by cache policy. Design must define cache limits, lifetimes, revocation handling, and eligible endpoints. If no valid credential existed initially, "secret source errored" must never justify switching to unauthenticated mode.

For readiness-managed workloads, the process may stay alive for diagnostics while not marking ready for credential-dependent business flows. Diagnostic endpoints also require information and access limits.

## 7. Controls on developer machines and pipelines

### 7.1. Development environments

Repositories may include template files like `.env.example` with variable names and clear placeholders. Templates must never contain an active token or shared password anyone can use to enter a real environment.

Each developer should receive access under their own identity or dedicated dev-environment credentials. If local files are needed, specify storage locations, permissions, preventing accidental syncs, and revocation when a machine is lost.

Dummy test values must genuinely have zero authentication capability. Never take a production token and tweak a few characters for an example: that can leak structure or partial real data while encouraging copying secrets into fixtures.

### 7.2. Pre-commit and centralized checkpoints

Hooks on developer workstations give early feedback yet can be bypassed. Hence designs should place centralized checkpoints at merge, change-intake, or release gates depending on organizational workflow.

Scan scope should be specified concretely, such as:

- On repository onboarding: scan accessible history within agreed scope, not only the latest file tree.
- On new changes: inspect content and commits entering integration branches, avoiding missing secrets added and deleted before the final commit.
- On release: check packaging configs and artifact types capable of carrying secrets.
- After rule changes or incidents: run supplemental scans across affected scope.

Scanners can detect vendor patterns, sensitive field names, private keys, or suspicious strings. They can still miss custom credentials and flag harmless data. Triage workflows must distinguish "proven false positive" from "real credential the dev team wants to ignore."

Never add a real credential to an allowlist merely to make a pipeline green. A baseline for legacy findings needs an owner and remediation plan; it does not turn valid credentials into approved public data.

### 7.3. CI/CD credentials

Pipelines are a separate workload. Their permissions must be scoped by job, repository, environment, and triggering event. A job running untrusted pull-request code should never receive release secrets merely because it shares the same CI system.

Requirements should typically state:

- Jobs receive secrets only during the exact step requiring them.
- Never pass secrets in command-line arguments or enable shell tracing on commands handling secrets.
- Never write secrets into config files uploaded as artifacts or caches.
- Log-masking features are a leakage-reduction layer, not a guarantee every encoding, split string, or transformation is masked.
- Build credentials are supplied through appropriate mechanisms so they never appear in image history, layers, or build output.

Do not check only that logs show `***`. Verify data did not leak into another path like test reports, request dumps, or attached configuration files.

## 8. Rotation and handling secrets committed to Git

### 8.1. Rotation independent of source changes

A good design criterion is being able to change credentials via the runtime source without editing source or rebuilding artifacts. That does not mean every application must hot-reload secrets in memory instantaneously.

Operational contracts must explicitly pick an appropriate method: controlled reload, fetching new credentials upon reconnection, or restarting workloads per deployment workflow. Account for connection pools and clients already initialized with old credentials.

If the target system supports a dual-credential overlap window, you can issue the new credential, switch the app, verify, and revoke the old credential. If unsupported, define the cutover plan and acceptable disruption. Never extend overlap windows indefinitely just to avoid updating straggler clients.

Deadlines such as rotation completion time, change-pickup latency, and compromise revocation time must be chosen based on risk. A requirement for "periodic rotation" without owner, trigger, and proof method is very hard to accept.

### 8.2. When a secret is found committed

Response sequencing must prioritize disabling credential usability:

1. Log the incident and identify credential type, owner, environment, permissions, and potential exposure scope. Never paste the secret value into tickets or chat as evidence.
2. Revoke or replace the credential per system urgency; if transition is needed to maintain service, enforce strict time and permission bounds.
3. Verify the old credential is no longer accepted and check for anomalous usage during the exposure window.
4. Remove the value from current source, fixtures, configs, artifacts, and identified propagation sites.
5. Evaluate history and clone cleanup via coordinated organizational procedures, since rewriting history affects repository users and dependent systems.
6. Add root-cause controls and retain closure evidence using safe metadata.

Private repositories do not remove the need for revocation: users, integrations, developer machines, and backups may already have read the secret. Deleting a commit or rewriting history does not guarantee all clones lost the data, nor does it invalidate a leaked token.

An appropriate ticket may record credential type code, owner, revocation time, and verification results. Avoid storing tokens, passwords, partial tokens, or password checksums in reports as default identifiers. When correlation is needed, use system-issued management IDs or an approved correlation mechanism.

## 9. Designing meaningful acceptance scenarios

The following scenarios illustrate turning requirements into concrete observations; they guide a project's verification cycle rather than claiming any system has already been tested.

| Scenario | Execution in test environment | Result to observe |
|---|---|---|
| Missing secret | Start application without providing mandatory credential | No defaults used; dependent business capability not ready; errors print no secret |
| Invalid secret | Supply fake unprivileged credential | Operation rejected; no fallback to other hardcoded credentials; logs expose no value |
| Out-of-scope read | Have workload A request workload B's secret | Denied by secret source; corresponding access event emitted |
| Detection at integration point | Add a harmless sentinel pattern recognized by test rule | Gate blocks change; reports safe location and remediation guidance |
| Credential added then deleted in branch | Create sentinel data in an intermediate commit, then delete in final commit | Designed scanning catches it across committed intake scope |
| Packaging check | Build using test data and inspect in-scope outputs | No runtime secrets in packages or images; build secrets do not leak into outputs |
| Rotation | Change credential at source and update workload per design | Service transitions to new credential within defined deadline; source and artifacts unchanged |
| Revocation | Invalidate old credential then attempt re-authentication | Target system rejects old credential within committed bounds |
| Diagnostic outputs | Trigger errors, timeouts, and permitted log levels using sentinel | Logs, traces, and reports contain no sentinel; error paths still allow investigation |

Sentinels must be non-authenticating test data crafted for the rule being tested. Catching one sentinel does not prove a scanner catches all secrets; it proves one specific control works on that sample.

Never use production credentials to test scanners or intentionally inject them into logs to verify masking. Acceptance testing itself must never create a new incident.

## 10. A complete specification example

Suppose an order-reconciliation service must read from a database and call a payment API. The project team could write requirements as follows:

```text
Assets to protect:
  Reconciliation database read credentials and payment API calling token.

Risk:
  Source or artifact readers gain data access
  and call the API beyond granted job scope.

Requirements:
  1. Source, committed configs, fixtures, and artifacts contain
     no real credential values.
  2. Both credentials are provisioned at runtime from an approved source,
     using the service's identity in the right environment.
  3. Database privileges are restricted to defined read operations;
     migration credentials are managed separately.
  4. Missing mandatory credentials prevent marking the service
     ready for reconciliation and never fall back to defaults.
  5. Rotating credentials requires no source edits or rebuilds.
  6. Logs and reports contain no credential values, including on error paths.
  7. An owner and revocation procedure exist, verifying old credentials are rejected.

Evidence:
  Provisioning-source and permission configs, repo/artifact scan results,
  outcomes for missing-secret, out-of-scope read, rotation,
  revocation, and diagnostic-output scenarios.
```

In a real specification, add service-risk parameters: transition time limits, secret-source failure behavior, scan scope, audit retention, and finding triage owners. Do not leave those parameters as implicit assumptions interpreted differently by each team.

## 11. Key takeaways

Keeping credentials out of source code is a requirement about **access boundaries and lifecycles**, not merely variable declaration syntax. Moving values into another file is insufficient if that file is committed or packaged with the application.

A verifiable design must establish: which data are secrets, where secrets must never reside, where runtime fetches them, which identities may read them, behavior when missing or revoked, and what evidence proves those conditions.

The desired outcome is that source and artifacts can be managed without spreading authentication authority, while credentials are issued, bounded, rotated, and revoked along their own lifecycle.
