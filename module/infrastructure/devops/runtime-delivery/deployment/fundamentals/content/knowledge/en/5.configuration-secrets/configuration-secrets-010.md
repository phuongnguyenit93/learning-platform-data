# Preventing Local Configuration and Test Values from Entering Production

During development, applications often rely on developer-friendly settings: `localhost` endpoints, databases running on personal machines, test accounts, mock payment gateways, debug mode, or feature flags turned on to test a capability. These values speed up local iteration, yet can cause severe failures if accidentally packaged into artifacts or used in production.

The risk extends beyond connecting to the wrong host. Test configuration can cause data loss, bypass authentication, send fake notifications, use invalid signing keys, expose sample data, or make systems report success when no real business action occurred. Processes must therefore be designed so local configurations and test values are identified, governed, and blocked prior to release.

The goal is for each environment to receive its exact approved configuration while built and tested artifacts are promoted consistently. Production must start with explicit dependencies, endpoints, permissions, and operational modes; if a required value is missing or an unsafe setting is detected, the pipeline or application must refuse to proceed.

## 1. Identifying Local Configuration and Test Values

Local configuration typically serves only developer workstations or personal environments. Test values exist to exercise logic, integrations, or failure modes without touching live systems.

Common examples include:

| Category | Examples | Why Unsuitable for Production? |
|---|---|---|
| Local endpoints | `http://localhost:8080`, `127.0.0.1`, hostname `host.docker.internal` | May point back to the production container/host itself or fail to resolve |
| Test databases | `jdbc:postgresql://localhost/testdb`, database `demo` | Data is not production data; can cause mis-startup or writes to the wrong store |
| Sample accounts | `admin/admin`, `test-user`, default passwords | Easily guessed, overly privileged, or unmanaged lifecycle |
| Simulated services | Mock payment, fake SMTP, stub identity provider | Requests bypass real business workflows and controls |
| Debug mode | `DEBUG=true`, detailed stack traces, verbose SQL | Can leak internal details, data, or system architecture |
| Test keys | Test API keys, self-signed certificates, shared signing keys | Untrusted by production integration partners or susceptible to abuse |
| Feature flags | Enabling experimental flows for all users, skipping checks | Can expose unfinished functionality or alter behavior unexpectedly |
| Sample data | Seed data, fixtures, dummy files | Can overwrite, pollute, or corrupt live data |

Not every value containing the word `test` is dangerous, nor does every production value carry an obvious label. Controls must rely on value type, source, destination, permissions, and environment policy. For example, an internal hostname lacking `prod` may still be a valid production endpoint; conversely, a service named `test-runner` may be a legitimate pipeline component.

## 2. Separating Configuration by Environment with Explicit Sources

Applications can draw configuration from multiple sources: in-code defaults, configuration files, environment variables, command-line arguments, or config services. Define clearly which sources may supply values to each environment and which holds higher precedence.

A common structure:

- In-code defaults contain only safe, non-sensitive values suitable across environments.
- Local files such as `.env.local` or `application-local.yml` load only when running in local mode.
- Test configuration files such as `application-test.yml` load only in test runners or isolated test environments.
- Staging and production configurations come from pipelines, deployment platforms, or access-controlled config services.
- Secrets come from a secret manager or workload identity, never from committed local files.

Example file layout:

```text
config/
  application-default.yml
  application-local.example.yml
  application-test.yml
  application-staging.yml
  application-production.yml
```

`application-local.example.yml` can be committed to document variable names and structure, while personal files holding real passwords or tokens belong in `.gitignore`. Example files should use unmistakable placeholders such as `CHANGE_ME` and never load automatically in production.

Separating by filename helps only when profile selection is governed. If production can activate the `local` profile via an unchecked environment variable or argument, local files can still load. Allowed profiles must therefore be validated both in the pipeline and at application startup.

## 3. Profiles and Execution Modes Must Be Selected Explicitly

A profile (or environment mode) determines which configuration group the application loads. For example, Spring may use `spring.profiles.active`, while other applications use `APP_ENV` or `NODE_ENV`. Naming and selection mechanisms depend on the framework, yet the rule holds universally: a concrete value must be provided explicitly by the deployment environment.

Example:

```bash
# Local development
APP_ENV=local
PAYMENT_MODE=stub
DATABASE_HOST=127.0.0.1

# Production workload
APP_ENV=production
PAYMENT_MODE=live
DATABASE_HOST=db.production.internal
```

This snippet illustrates that local and production modes use distinct endpoints and integrations. In production, `APP_ENV` must be supplied explicitly by the platform; never rely on a missing variable causing the application to default silently to `local`.

Rules to enforce:

1. Production must specify an explicit profile.
2. Accept only valid profiles; reject local, test, or demo profiles when running in production.
3. Prevent test profiles from overriding production configuration through unexpected file-loading order.
4. Log profile name and config revision at startup without logging secret values.
5. Test the production startup path to verify the right profile is selected.

If an application supports combining multiple profiles, specify which combinations are allowed. A `production,debug` combination could inadvertently expose diagnostic endpoints or log sensitive data; unless explicitly approved, reject that combination.

## 4. Never Package Local or Test Values into Artifacts

Artifacts must be built from controlled build inputs. `.env` files, personal configuration files, database dumps, fixtures, mock server binaries, or test credentials must not be packaged into container images or release packages unless explicitly approved and sanitized.

With Docker, use `.dockerignore` to exclude unnecessary files from the build context:

```dockerignore
.env
.env.*
!.env.example
application-local.yml
application-test.yml
*.pem
*.key
test-data/
fixtures/
```

Adapt this example to your repository. If a non-secret configuration file is genuinely required inside an image, include it via an explicit build step and inspect the final contents. `.dockerignore` keeps files out of the build context, but does not replace secret scanning or post-build image inspection.

Do not pass secrets through Docker build arguments or write secrets into Dockerfiles. Build arguments can linger in metadata or build history depending on usage; supply secrets via dedicated build-secret mechanisms only when strictly required at build time, or better yet, inject them exclusively at runtime if the build does not need them.

For frontends, any variable embedded into a JavaScript bundle can be downloaded and inspected by end users. Never place API secrets, private keys, passwords, or privileged tokens into frontend build-time variables. When browsers must talk to backends, expose suitable public endpoints and keep sensitive credentials on the backend.

## 5. Fail-Closed Production Configuration Validation

Fail-closed means the system refuses to start or release when safe conditions cannot be verified. This is especially important for endpoints, profiles, credentials, and integration modes.

A production check can verify:

- `APP_ENV` is strictly `production`.
- No `local`, `test`, `demo`, or out-of-policy debug profiles are active.
- Database hosts, API endpoints, and domains belong to the environment's allowlist.
- Payment, email, identity, and storage point to approved production providers/endpoints.
- Credentials reference the right secret store with least-privilege scope.
- No default passwords, test tokens, self-signed certificates, or known test signing keys are used.
- Debug endpoints, mock servers, and test fixtures are disabled.
- Required variables are present, properly typed, and contain no placeholders such as `CHANGE_ME`.

Example validation pseudocode:

```text
if APP_ENV != "production":
    rejectStartup("production profile required")

if profile contains any of ["local", "test", "demo"]:
    rejectStartup("non-production profile is forbidden")

if PAYMENT_MODE != "live":
    rejectStartup("payment provider must be live")

if DATABASE_HOST not in approvedProductionHosts:
    rejectStartup("database endpoint is not approved")

if anyRequiredValueIsPlaceholder():
    rejectStartup("required configuration is incomplete")
```

Approved host and provider lists should be managed per environment rather than scattered across hardcoded checks. In multi-region or multi-account cloud setups, allowlists must distinguish approved environments and accounts accurately.

Fail-closed checks require helpful messages. Logs should report the field name and failure reason without printing secret values. If a credential is missing, log `DATABASE_PASSWORD: missing` rather than printing received content.

## 6. Distinguishing Mocks, Stubs, Sandboxes, and Live Systems

Simulators are valuable testing tools when their usage boundaries are controlled.

- **Mock:** simulates a dependency and can verify how the application interacts with it.
- **Stub:** returns canned responses for a specific call or scenario.
- **Fake implementation:** a simplified substitute for a real system, such as an in-memory fake repository.
- **Sandbox:** a provider-hosted environment for testing integrations with production-like behavior using test data and test credentials.
- **Production provider:** the live system processing real transactions, sending real notifications, or accessing live data.

Do not rely solely on a flag like `PAYMENT_MODE` to prevent calling the wrong provider. Verify endpoint, credential, account/project ID, and network policies together. For example, a sandbox token sent to a production URL will likely fail; conversely, a live token configured in a test environment could execute unintended real transactions.

For integrations with external side effects—payments, SMS, email, or account provisioning—enforce a clear control gate before allowing live requests. Automated tests must use bounded fake/sandbox credentials, whereas production workloads receive live credentials exclusively through a secret manager. Where platforms support network egress policies, restrict outbound destinations to match workload needs.

## 7. Pre-Release Controls in the CI/CD Pipeline

Preventing misconfiguration should occur across multiple layers. Commit-time checks catch errors early; build checks confirm artifacts hold no unexpected files or secrets; pre-deploy checks verify environment configuration; startup checks act as the final safeguard.

A pipeline can structure validation gates as follows:

1. **Source checks:** scan for secrets and check whether personal `.env` files, local config files, or fixtures were mistakenly included for packaging.
2. **Build checks:** build the artifact once, record its digest, scan package/image contents, and inspect metadata.
3. **Test checks:** run unit/integration tests against mocks or sandboxes; ensure test credentials are scoped solely to test jobs.
4. **Artifact promotion:** promote the exact tested artifact; never rebuild with production values to create a different binary/image.
5. **Production config validation:** verify profile, endpoint allowlists, secret references, feature flags, and required values.
6. **Deployment admission:** block manifests or release requests that enable debug mode, mock providers, local profiles, or unapproved images.
7. **Runtime verification:** verify config revision, provider mode, health checks, and business signals once new instances launch.

Simple pipeline assertion examples:

```text
assert APP_ENV == "production"
assert PAYMENT_MODE == "live"
assert DATABASE_HOST in PRODUCTION_DATABASE_ALLOWLIST
assert noValueMatchesPlaceholderPattern(config)
assert noLocalOrTestProfileEnabled(config)
assert artifactDigest == testedArtifactDigest
assert secretReferencesUseProductionScope(config)
```

These assertions are illustrative conditions. Real pipelines should implement them via schema validation, policy-as-code, or tested validation scripts. Output must specify which rule failed and at which stage the release was blocked.

## 8. Feature Flags and Debug Controls in Production

Feature flags allow toggling functionality without producing a new artifact. This helps with gradual rollouts or quickly disabling faulty features, yet experimental flags must be governed like production configuration with clear owners and scopes.

Key principles:

- Set safe production defaults; never enable an experimental flag simply because a value is missing.
- Restrict eligible users, tenants, or traffic percentages.
- Record who changed a flag, why, when, and its impact scope.
- Define expiration dates or cleanup criteria for temporary flags.
- Never use feature flags as security controls in place of backend authorization.
- Govern debug endpoints and diagnostic modes separately; never let a convenient flag open administrative access.

For instance, `FEATURE_NEW_CHECKOUT` might be enabled for an internal group in staging. In production deployments, the flag must default to off and be enabled only per an approved rollout plan. If a flag alters data processing or API contracts, test both enabled and disabled states.

## 9. Detecting Misconfiguration After Deployment

Even with pipeline checks, configuration can be altered manually or overwritten by another system. Runtime must therefore emit enough information to detect misconfiguration without exposing sensitive data.

Effective measures:

- Log `environment`, `config revision`, artifact digest, and provider mode at startup.
- Export metrics for configuration validity status, load timestamps, and failed reload counts.
- Alert if a production workload reports a local/test profile, debug mode, or sandbox provider.
- Compare live configuration against the approved revision; report only status and field names, never secret values.
- Monitor dependency connections to catch applications calling the wrong endpoint or account.
- Attach deployment IDs to logs, traces, and audits to pinpoint which change introduced bad configuration.

If production is caught running test configuration, assess the impact before hot-patching. For example, switching a payment provider from sandbox to live may require updating credentials, accounts, callback URLs, and reconciliation checks together. Editing a single variable in isolation can fail transactions or create inconsistent state. Apply a complete, pre-validated config revision with a recovery plan.

## 10. Example: Blocking Mock Payment and Localhost from Production

An e-commerce application uses a local configuration file:

```yaml
app:
  profile: local
database:
  url: jdbc:postgresql://localhost/commerce_dev
payment:
  mode: stub
  endpoint: http://localhost:9090/mock-payment
debug:
  enabled: true
```

This file lets developers run the app and test ordering flows locally. Production requires separately provisioned configuration:

```yaml
app:
  profile: production
database:
  url: jdbc:postgresql://db.production.internal/commerce
payment:
  mode: live
  endpoint: https://payments.example.com/api
debug:
  enabled: false
```

Database and payment credentials are absent from both files. Workloads fetch them from a secret manager using dedicated identities. The pipeline confirms profile is `production`, endpoints appear on the allowlist, `payment.mode` is `live`, debug is off, the artifact digest matches the tested build, and secret references belong to the production scope.

Post-deployment smoke tests verify API readiness and safe integration connectivity. Never execute real financial transactions merely to prove an endpoint works; use provider-approved health/status endpoints or test transactions. Startup logs record only provider mode and config revision, never tokens or passwords.

## 11. Common Mistakes

- **Setting `local` as the universal default profile:** production can start against the wrong database or provider when an environment variable is missing.
- **Checking only variable names:** `PAYMENT_MODE=live` is insufficient if the endpoint or credential still belongs to sandbox.
- **Assuming `.gitignore` protects everything:** previously committed files remain in Git history; files can also slip into Docker build contexts or artifacts via other packaging steps.
- **Leaving mocks enabled in production to avoid integration errors:** the application can report false successes and corrupt business data.
- **Embedding secret frontend variables into bundles:** everything shipped to browsers can be inspected by users.
- **Enabling debug for troubleshooting and forgetting to disable it:** debug mode can expose data or unapproved endpoints.
- **Using test credentials in production or live credentials in test:** both can cause unintended consequences.
- **Validating only in CI:** configuration can drift after deployment; runtime must also detect invalid profiles and providers.
- **Falling back to convenient defaults when values are missing:** for required endpoints and credentials, missing settings should cause release or startup to fail clearly.

Before each release, verify the production profile, approved endpoints and providers, properly scoped secret references, disabled debug/mock modes, absence of personal configs from artifacts, and matching tested artifact digests. After release, continue monitoring config revisions and runtime status. These control gates preserve development convenience without letting test values affect live production users and data.
