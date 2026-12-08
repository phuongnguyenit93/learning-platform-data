# Deploying Code and Template Changes Synchronously

## Objectives

In an MVC application, a UI change often simultaneously touches the Controller, Model or application service, View template, DTO, configuration, and static resources. If only part of it is updated, users may receive new HTML while an old server does not understand the submitted data, or a new server may render an old template missing a required field. When the application runs across multiple instances, each instance could even serve a different version of code or templates at the same time.

Synchronous deployment is the process of rolling out related components into the runtime environment in compatible versions, in a controlled and observable manner. For MVC, this lesson uses the term templates to refer to View templates such as Thymeleaf or JSP, along with CSS, JavaScript, images, and assets referenced by the View.

This lesson covers packaging and releasing artifacts, managing compatibility between code and templates, updating multiple instances, handling caches, data migrations, rollbacks, and post-deployment monitoring. Examples use Java, Spring, and a typical CI/CD pipeline.

After studying this lesson, learners will be able to:

- Explain why code, View templates, static assets, and configuration must stay compatible.
- Design immutable artifacts and a build-once, deploy-to-many-environments workflow.
- Choose an appropriate rolling, blue-green, or canary strategy.
- Maintain compatibility between old and new versions during rollout.
- Synchronize templates, static assets, and caches across multiple instances.
- Deploy backward-compatible database migrations.
- Plan for rollback or forward-fix.
- Use health checks, logs, metrics, and traces to verify a release works properly.

## 1. What Does Synchronous Deployment Mean in MVC?

An MVC feature typically flows through multiple components:

    Browser
       |
       | HTTP request
       v
    Controller
       |
       v
    Application Service / Model
       |
       v
    Repository / Database
       |
       v
    Controller
       |
       v
    View Template
       |
       +---- HTML
       +---- CSS / JavaScript / Image
       |
       v
    Browser

For example, a change adding a registration status field may affect:

- Domain model or query projection providing the status.
- Application service and response model.
- Controller placing data into the View's Model.
- Template displaying the status.
- CSS styling the status badge.
- JavaScript handling the new action.
- Database migration adding or converting data.
- Caches and static resources distributed via CDN or reverse proxy.

If a new template uses the `registrationStatus` property while an old Controller has not populated it in the Model, the View may render blank or throw an error. If a new Controller requires a mandatory field that an old template does not submit, the request may fail. If new JavaScript calls an endpoint not yet deployed, the UI may behave unstably.

Therefore, synchronization is not just copying files at the same time. It is ensuring contracts between components remain valid throughout the version transition.

### Three Layers That Need Synchronization

| Layer | Examples | Version-Skew Risk |
|---|---|---|
| Runtime code | Controller, service, domain, serializer | Incompatible endpoints or processing behavior |
| Presentation assets | Thymeleaf/JSP, CSS, JavaScript, images | View missing data, stale assets, or scripts calling wrong APIs |
| Data and configuration | Schema, migrations, feature flags, config | Code unable to read new schema or configuration |

Not every change touches all three layers. Identify the exact set of involved components in each release and verify their compatibility.

## 2. Defining the Release Unit

A release unit is the set of components tested and deployed together as an identifiable version.

In a Spring MVC application packaged as an executable JAR, View templates on the classpath are normally packaged alongside application code. Deploying a new JAR replaces the Controller and templates in that JAR together. CSS, JavaScript, and images may also live inside the JAR or be built as a separate asset bundle.

In applications deploying multiple packages, a release unit may include:

- Application artifact: JAR, WAR, or container image.
- Frontend asset bundle: built JavaScript, CSS, and images.
- Template package if templates are stored and updated independently.
- Tested database migrations.
- Required configuration schema or feature flags.
- Release manifest recording the version and checksum of each component.

### Packaging Templates with the Application

Packaging View templates inside the artifact allows code and templates to be released as one unit. This is usually the simplest and most reliable option for server-side MVC applications.

Advantages:

- Avoids node A using a new template while node B uses an old template.
- Allows testing the exact artifact before deployment.
- Rolling back the application also restores the matching templates.
- Eliminates manual template file synchronization across servers.

Limitations:

- Changing templates also requires building and deploying a new artifact.
- Templates cannot be swapped instantaneously without deploying the application.
- Runtime templates cannot be edited independently outside the release process.

### Templates Stored Outside the Artifact

Some systems need frequent template updates or allow operators to manage content. In such cases, templates may reside in object storage, a shared volume, or a content management service.

This introduces additional operational requirements:

- Template versions must be tagged and traceable.
- Templates must be validated before activation.
- All instances must read the same version or a compatible version.
- Atomic version switching is needed to avoid reading partially written files.
- Independent template rollback or synchronized restoration with code is needed.

Do not allow users to directly edit arbitrary executable templates if templates can access data or invoke internal expressions. Template editing permissions must be restricted and governed like code changes.

## 3. Build Once, Deploy the Same Artifact

An important CI/CD principle is building one tested artifact and promoting that exact artifact across environments. Avoid rebuilding separately for staging and production if doing so could produce different contents.

General workflow:

    Source + Dependencies
             |
             v
        CI Build
             |
             v
       Unit / MVC Tests
             |
             v
      Package Artifact
             |
             v
      Immutable Registry
             |
          +--+--+
          |     |
          v     v
       Staging Production
          |     |
          +--+--+
             |
        Verify Release

Artifacts should have an immutable version or digest. The exact artifact tested in staging should be promoted to production; environment configuration is injected at runtime per configuration management practices.

### Immutable Artifacts

Do not modify the contents of a JAR, container image, or template package after release. If changes are needed, build a new artifact with a new version.

Benefits:

- Exact identification of running code.
- Easy comparison between previous and current releases.
- Easy rollback to a known artifact.
- Reduced drift between environments.
- Checksums or image digests can be verified.

Do not use generic names like `latest` as the sole identifier for a running release. Convenience tags are fine, but deployment manifests should record concrete versions or digests.

### Release Manifest

A simple manifest might record:

    release:
      applicationVersion: 2.8.0
      imageDigest: sha256:...
      templateVersion: 2.8.0
      assetManifest: assets-2.8.0.json
      migrationVersion: 20261119_01
      commit: 4a1b2c3
      builtAt: 2026-11-19T10:00:00Z

This is an illustrative structure. Systems can store these values in deployment metadata, image labels, or release records. Do not include secrets, passwords, or tokens in the manifest.

### Distinguishing Build-Time Config and Runtime Config

Build-time config can include compiler flags, asset hashing, or version metadata. Runtime config includes service URLs, feature flags, connection strings, and environment-specific operational limits.

Do not bake production secrets into JARs or images. Use a secret manager, environment injection, or the deployment platform's security mechanism.

## 4. Managing Compatibility Between Code and View Templates

In MVC, templates often depend on property names in the Model, DTOs, or variables supplied by the Controller to the View. Changing a property name, type, or meaning can break compatibility with old templates.

For example, an old template uses:

    <span th:text="${registration.statusLabel}"></span>

The new template may use:

    <span th:text="${registration.displayStatus}"></span>

If the Controller switches to providing only `displayStatus` while another instance still serves the old template expecting `statusLabel`, the page may fail depending on which node handles the request.

### View Model Contracts

Treat data passed from the Controller to the View as a contract:

    public record RegistrationViewModel(
            UUID id,
            String courseTitle,
            String displayStatus,
            boolean canCancel) {
    }

The Controller constructs the View Model with a clear structure. Templates use the published fields rather than depending directly on persistence entities that may change.

Benefits:

- Limits data exposed to the View.
- Decouples templates from database schema.
- Allows entity changes without updating every template.
- Simplifies rendering and compatibility testing.

### Backward-Compatible Changes

When rolling out across coexisting versions, prefer applying changes in sequence:

1. Add the new property to the View Model while retaining the old property.
2. Deploy code capable of supplying both fields.
3. Update templates to use the new field.
4. Monitor errors and confirm all instances have switched.
5. Remove the old field only in a subsequent release after no consumers rely on it.

This is the expand-and-contract strategy applied to the contract between code and Views. Do not immediately delete a template variable still used by multiple versions or fragments.

### Testing Templates

Tests should verify:

- The Controller supplies all required attributes.
- Templates render with valid data.
- Null or optional states are handled explicitly.
- Shared fragments receive the expected variables.
- Field renames do not break related pages.
- Untrusted content is escaped properly for its context.

Use Spring MVC tests to verify view names and model attributes, combined with template integration tests to render actual templates.

## 5. Synchronizing Static Assets with HTML

CSS and JavaScript are often cached long-term by browsers or CDNs. If new HTML references a new asset file before the CDN has it, users can get 404s. Conversely, old HTML may keep referencing an asset removed too early.

### Using Fingerprints or Content Hashes

Instead of overwriting the same filename like `app.js`, the build can generate hashed names:

    app.4f83a1.js
    styles.9b2c10.css

HTML in the new release references the exact filenames. Because names change with content, browsers/CDNs can cache them long-term without version collisions.

The workflow should:

1. Upload new assets before releasing HTML that references them.
2. Verify assets are available on both origin and CDN.
3. Deploy the new application/templates.
4. Retain old assets long enough for browsers or open tabs from the previous version.
5. Delete old assets per retention policy once certain no references remain.

Do not delete old assets immediately at deploy time if users may still have tabs open with the previous version's HTML.

### Cache-Control

Different policies can be applied:

| Resource | Common Cache Policy |
|---|---|
| Fingerprinted assets | Long-term cache, immutable |
| Dynamic HTML | `No-store` or revalidation per data requirements |
| Server-side rendered templates | Server-side cache by version; do not cache publicly if containing private data |
| Asset manifest | Short cache or revalidate |
| Private API responses | Cache policy aligned with permissions and data |

Do not apply long-term caching to HTML containing user data or sensitive tokens. Cache configuration must consider the browser, reverse proxy, and CDN.

## 6. Synchronizing Template Caches Across Multiple Instances

Some template engines or frameworks cache parsed templates for performance. When templates change outside the artifact, each instance may hold its own cached copy.

For example:

- Instance A has loaded template version 2.8.
- Instance B still holds template version 2.7 in cache.
- Storage has switched to version 2.8.
- Two identical requests receive different HTML depending on the node.

This is hard to debug because errors may appear only when the load balancer routes requests to a specific instance.

### Templates Packaged in the Artifact

If templates live in an immutable JAR/image, the cache is tied to the process lifecycle. Deploying new instances loads templates bundled with the new artifact. This significantly reduces the need for distributed invalidation.

### Independently Updated Templates

If templates live outside the artifact, a consistent cache strategy is needed:

- Cache keys include the template version.
- Changing versions creates a new cache namespace.
- Instances receive invalidation notifications or detect new versions.
- Switch to the new template version only after the file is validated and ready.
- Retain the previous version for fast rollback.
- Log the template version per render or in diagnostic context.

Do not clear only the local cache on one node. Across multiple instances, use a fan-out mechanism or versioned cache keys so all nodes transition consistently.

### Do Not Read Partially Written Files

If templates update via a file system, write to a temporary file, complete validation, and then rename or update a pointer atomically as supported by the storage system. Never overwrite bytes in place on a file actively being rendered by requests.

With object storage, upload the new versioned object and then update a manifest or pointer once the object is ready. Each instance should read a specific version rather than guessing the newest file.

## 7. Multi-Instance Deployment Strategies

MVC applications commonly run multiple instances behind a load balancer. The rollout strategy determines how old and new versions coexist.

### Rolling Deployment

Rolling deployment replaces instances one at a time:

    v1  v1  v1  v1
     |   |
     v   v
    v2  v1  v1  v1
    v2  v2  v1  v1
    v2  v2  v2  v1
    v2  v2  v2  v2

Advantages:

- Does not require doubling the entire environment.
- Maintains service availability while replacing nodes gradually.
- Deployment resources are used incrementally.

Risks:

- Versions v1 and v2 serve requests simultaneously during rollout.
- Sessions or caches may be shared by both versions.
- Code, templates, and database must remain compatible during the transition.
- New assets must be available before new HTML references them.

Rolling deployment fits when old and new versions can safely operate side by side for a period.

### Blue-Green Deployment

Blue-green maintains two environments:

- Blue: the currently serving version.
- Green: the new version deployed and verified.

Once Green passes readiness, traffic switches to Green. If issues arise, traffic can switch back to Blue.

Advantages:

- Can verify the new environment before receiving live traffic.
- Fast traffic switchover.
- Application rollback is usually simpler than rolling.

Risks:

- Requires resources for two environments.
- Both environments may share the same database, so migrations must still be compatible.
- Shared sessions, uploads, and caches need careful design.
- Switching traffic does not automatically roll back committed data changes.

### Canary Deployment

Canary sends a small percentage of traffic or a specific user group to the new version first:

    Traffic 100%
       |
       +---- 95% ----> v1
       |
       +----  5% ----> v2

Monitor error rates, latency, business metrics, and logs by release. If stable, gradually increase traffic share; otherwise, halt the rollout or shift traffic back to the old version.

Canary is useful for validating behavior under real traffic, provided data and side effects are not duplicated on retries or node switches.

### Choosing a Strategy

| Criterion | Rolling | Blue-Green | Canary |
|---|---|---|---|
| Resources | Moderate | Higher | Depends on routing setup |
| Traffic shift | Node by node | Full environment switch | Gradual |
| Error detection | During rollout | Pre- and post-switch checks | On a subset of live traffic |
| Old/new compatibility requirement | High during rollout | Still needed if sharing database/sessions | High during parallel run |
| Rollback | Redeploy old version | Switch traffic back to old environment | Stop or reduce new traffic |

No single strategy fits every application. Choose based on compatibility, criticality, acceptable disruption, and operational capability.

## 8. Maintaining Compatibility While Two Versions Coexist

During rolling or canary deployments, requests may hit either the old or new version. A user may open a form rendered by v1 and submit it to v2. Or a form rendered by v2 may send its next request to v1.

Key principles:

- Keep old endpoints working during the transition window.
- Add new fields as optional before making them required.
- Do not change the semantics of fields already used by clients without versioning.
- Preserve the ability to read data written by the old version.
- Preserve handling for forms opened before deployment.
- Avoid incompatible session serialization changes if sessions are shared.
- Retain old assets for open browser tabs.

### HTML Forms and Server Versions

An HTML form can sit open in a browser for hours. After a deployment, the user submits a form rendered by the old template. If the new server removed a field or changed CSRF/session handling, the request can fail.

Consider:

- Keeping old field names during the transition window.
- Accepting both old and new values where reasonable.
- Handling stale forms or optimistic versioning.
- Returning user-friendly errors if resource state changed.
- Never assuming every open form was rendered by the current version.

### Session Compatibility

If sessions are serialized into Redis or a database, changing session classes, principals, or attributes can prevent the new version from reading old sessions. During rolling deploys, both versions need compatible session schemas or an explicit session migration/expiration strategy.

A simpler approach can be keeping the session schema stable across releases, or forcing re-login in a clearly planned release. Unexpected deserialization failures should never occur after a rollout.

## 9. Database Migrations Must Align with Code Rollout

The database schema is typically shared across all application instances. If a migration breaks the schema while old code is still running, rolling deploys can cause a portion of requests to fail.

Use the expand-and-contract strategy:

### Expand

1. Add new columns or tables in a compatible way.
2. Keep old columns during the transition period.
3. Deploy code that can read both old and new data.
4. Start writing new data or dual-write as needed.
5. Backfill old data in controlled batches.

### Migrate

1. Switch read paths to the new structure.
2. Verify data has been migrated completely.
3. Monitor errors and metrics for both old and new paths.
4. Stop writing to the old structure once all instances use the new path.

### Contract

1. Confirm no code or jobs still reference the old column.
2. Remove old references in a later release.
3. Only then drop the old column or table.

Do not combine adding a column, changing code, and dropping the old column in a single migration if the application requires rolling deployments. If code rolls back, the expanded schema should remain compatible with the old version.

### Flyway or Liquibase

Migrations can be managed with Flyway or Liquibase. Migrations should:

- Have clear versions or identifiers.
- Be reviewed alongside code changes.
- Run in the pipeline against a test database.
- Check execution duration and locking impact.
- Contain no unplanned destructive data operations.
- Have documented recovery or forward-fix procedures.

Not every migration can be rolled back by running reverse SQL. Once data has been written or transformed, a forward migration to fix issues is often safer than automated rollback.

## 10. Synchronizing Configuration and Feature Flags

New code may require new configuration. Deploying code before the configuration exists can cause startup failures or unsafe default behavior.

Processes should define:

- Required vs. optional configuration.
- Safe default values.
- Startup configuration validation.
- Secret provisioning sources.
- How configuration changes without restarts if supported.
- Compatibility when two versions read the same configuration.

### Feature Flags

Feature flags let you deploy code first and enable new behavior later. This decouples code release from feature activation.

Example:

    if (featureFlags.isEnabled("new-registration-view", actor)) {
        return "registrations/detail-v2";
    }

    return "registrations/detail";

Feature flags are useful for:

- Enabling features for a small group.
- Quickly turning off new behavior if metrics degrade.
- Experimenting by tenant or user cohort.
- Separating data migration from UI exposure.

However, flags add branches that require testing. Every flag needs an owner, purpose, default value, and cleanup timeline. Do not leave stale flags around indefinitely.

### Secrets and Sensitive Configuration

Do not place database passwords, API keys, or signing keys in templates, source control, or artifacts. Secrets must be provisioned per environment with restricted access. When rotating secrets, account for the window where two versions coexist so both old and new versions can transition safely.

## 11. Data Caches and View Caches

Beyond template caches and browser asset caches, MVC may cache query results, fragments, or responses.

Deployment risks:

- Caches contain DTOs matching an old schema.
- Cache keys omit tenant or permission context.
- New instances read cached entries written by old instances in a different format.
- Fragment caches contain HTML rendered from an old template.
- CDNs keep serving HTML or assets that are no longer compatible.

### Versioning Cache Keys

When cached data structures change, include a version in the key:

    registration-view:v2:{registrationId}

New key versions prevent deserializing old structures by mistake. Old cache entries can expire naturally or be evicted on schedule.

### Controlled Cache Invalidation

Do not flush the entire cache at once if doing so puts heavy load on the database. You can:

- Evict by namespace or key group.
- Use versioned keys to transition gradually.
- Warm caches before increasing traffic.
- Limit cache rebuild concurrency.
- Monitor cache hit rates and database load.

For personal data, ensure cache keys and cache policies never allow one user to receive another user's response. Test cross-user/cross-tenant isolation after deployment.

## 12. CI/CD Workflow for MVC Changes

A deployment pipeline may consist of:

1. Check source code and dependencies.
2. Compile and run unit tests.
3. Run MVC/controller tests and template rendering tests.
4. Run security tests for authentication, authorization, and CSRF.
5. Build assets and generate fingerprints.
6. Package an immutable artifact.
7. Generate manifest, checksums, and release metadata.
8. Scan dependencies/images and validate configuration.
9. Run migrations in a test environment.
10. Deploy to staging and run smoke tests.
11. Verify health checks, logs, metrics, and template versions.
12. Deploy to production via rolling, blue-green, or canary.
13. Monitor metrics and business outcomes.
14. Complete rollout or execute rollback/forward-fix per defined criteria.

### Testing Templates in the Pipeline

Templates can contain errors that surface only at render time, such as expressions referencing nonexistent properties or fragments missing variables. Compiling Java alone is not enough.

Include rendering tests for key pages with representative data:

- List pages.
- Detail pages.
- Create and update forms.
- Error pages.
- Pages under different permission roles.
- Pages supporting multiple locales.
- Shared fragments like navigation or sidebar.

If the template engine evaluates expressions at runtime, initialize the engine in tests and actually render templates to catch errors early.

## 13. Safe Deployment with Health Checks and Graceful Shutdown

A new instance should not receive traffic before it has fully started and can serve requests.

### Liveness and Readiness

- Liveness indicates the process is alive and not deadlocked to the point of needing a restart.
- Readiness indicates the instance is ready to accept traffic.
- Startup probes can give the application time to boot or load configuration.

Readiness should check dependencies required to serve requests per policy. Avoid putting optional dependencies into readiness if doing so would take the whole cluster out of rotation when a secondary integration fails.

### Graceful Shutdown

When replacing an old instance:

1. Mark the instance not ready so the load balancer stops sending new requests.
2. Wait for in-flight requests to complete within a timeout limit.
3. Stop accepting new work.
4. Complete or hand off background tasks per policy.
5. Close connection pools and resources.
6. Terminate the process.

With sticky sessions or WebSockets, have a draining strategy and transition window. Do not drop sessions or sever connections abruptly while users are performing critical operations.

## 14. Rollback and Forward-Fix

Rollback returns the system to a previously known release. Forward-fix deploys a new release to fix a bug without reverting the entire state.

### When Is Rollback Appropriate?

Application rollback is usually suitable when:

- The new artifact fails to start.
- New templates break most pages.
- Error rates or latency breach defined thresholds.
- A new feature causes severe impact while the old version remains compatible with the current schema.
- New assets are not distributed properly.

Before rolling back, verify whether database migrations and modified data remain compatible with the old code.

### When Is Forward-Fix Needed?

Forward-fix may be appropriate when:

- A migration transformed data in a way that cannot be safely reversed.
- Users have already created data under the new schema.
- Rollback would lose data or make old code unable to read it.
- The bug can be fixed with a small patch and fast deployment.

### Rollback Plan

Every release should record:

- Previous artifact and digest.
- Previous template and asset versions.
- Executed migrations.
- Related feature flags.
- Changed configuration.
- Potentially irreversible data impacts.
- Commands or steps to shift traffic back to the old version.
- Owners responsible for deciding and verifying rollback.

Do not treat changing an image tag as a complete rollback if the CDN still serves new assets, external templates remain on the new version, or the database was altered incompatibly.

## 15. Observing Releases After Deployment

A successful release is not just a process starting up. Verify users can complete use cases and related components are running the expected versions.

### Attaching Release Metadata to Logs

Logs should be able to identify:

- Application version or release ID.
- Instance/pod ID.
- Template version if managed separately.
- Asset manifest version.
- Request ID or trace ID.
- Route template and status code.
- Related use case or event.

Do not log secrets or personal data just to identify a release.

### Monitoring Metrics

Useful post-deploy metrics:

| Category | Metrics |
|---|---|
| Availability | Success request rate, 5xx, readiness |
| Performance | Latency p50/p95/p99, throughput |
| View rendering | Template render errors, render time, missing attributes |
| Static assets | 404s, cache hit rate, CDN origin errors |
| Database | Connection pool, query latency, lock waits, migration duration |
| Business | Completion rate of registrations, payments, or core actions |
| Rollout | Instance count by version, traffic ratio by release |

In particular, group by application version and template version to spot errors occurring only on one combination.

### Following Logs and Traces

When a request fails, logs and traces should help determine:

- Which instance received the request.
- Which release the instance is running.
- Which template version was used.
- Which dependency was slow or failed.
- Whether the error occurred in Controller, application service, repository, or View rendering.
- Whether the request was handled by a different version after a redirect.

Do not put sensitive Model data into trace attributes. Log only internal IDs or metadata evaluated as safe.

### Post-Deploy Smoke Tests

After shifting traffic, run representative verification flows:

- Open a public page.
- Sign in with a test account.
- View a page with data.
- Submit a valid form.
- Submit an invalid form and verify errors display.
- Verify static assets load.
- Verify authorized endpoints and denied endpoints.
- Verify health/readiness and release version.

Smoke tests do not replace full test suites, but catch integration issues between components in a live environment.

## 16. Security Impact of Template Changes

View templates are part of the security surface. A small change can leak data or break protections.

### Output Escaping

Templates must escape untrusted content appropriately for HTML, attribute, URL, or JavaScript contexts. Do not use raw HTML rendering for user content unless sanitized per policy.

Template tests should pass strings containing special HTML characters and assert they render as text rather than executable markup.

### CSRF Tokens

State-changing forms must continue sending CSRF tokens. When modifying form templates, verify hidden fields or automatic Spring Security integration still works.

### Authorization in Views

Hiding buttons or menus by permission improves UX but does not replace server-side authorization. When updating templates, tests should verify the UI shows only permitted actions while endpoints still reject unauthorized requests.

### Do Not Put Secrets in Templates

Do not embed API keys, session secrets, or credentials into JavaScript/HTML. Values rendered to the browser can be viewed or extracted via developer tools.

## 17. Example Release Workflow for an MVC Change

Suppose a release adds a cancel-registration button and displays a new status.

**Changes to prepare:**

- Application service supports the cancel use case.
- Controller provides a `POST` endpoint and checks permissions.
- View Model includes status and a `canCancel` flag.
- Thymeleaf template shows the button if allowed.
- Form submits a CSRF token.
- CSS includes styles for the cancelled status.
- Database stores the new status if schema updates are needed.
- Metrics record cancellation counts and failure rates.

**Safe deployment sequence:**

1. Expand migration adds required values or columns in a way old code can still read.
2. Deploy backend with the new endpoint while keeping the UI button disabled.
3. Deploy new templates and assets in the same artifact or clearly versioned package.
4. Run smoke tests on a subset of traffic or staging.
5. Enable the feature flag for a small group.
6. Monitor authorization failures, CSRF errors, render failures, and business metrics.
7. Expand rollout once metrics stabilize.
8. Once all instances and clients have transitioned, consider removing legacy compatibility code in a later release.

If templates are packaged in the JAR, deploying code and templates can be a single artifact release. If templates are managed separately, manifests and version compatibility must specify the exact permitted backend/template pairs.

## 18. Common Mistakes

### Editing Templates Directly on a Server

Other instances still hold the old template. Load balancers cause users to see inconsistent UIs. Put templates into the artifact or a centralized version-managed system.

### Rebuilding Artifacts per Environment

Contents can differ between staging and production. Build once, promote the same digest, and inject environment configuration.

### Deleting Old Assets Immediately After Deploy

Open browser tabs may still reference them. Use fingerprints and retain old assets for an appropriate window.

### Deploying New Code Before Migrations

New instances may query columns that do not yet exist. For rolling deploys, compatible expand migrations must precede code.

### Dropping Old Columns in the Same Release as Code Changes

Old instances may still read those columns. Use expand-and-contract across multiple releases.

### Assuming All Requests Hit the New Version

In rolling/canary rollouts, old versions still serve traffic. Test compatibility between old forms and new backends, as well as between coexisting versions.

### Checking Only That the Process Started

The process may be alive while template rendering fails or business endpoints malfunction. Use readiness, smoke tests, and business metrics.

### Rolling Back Code While Forgetting Templates and Assets

HTML, CSS, JavaScript, or external templates might remain on the new version. Release manifests must cover every related component.

### Not Observing by Release

Aggregate metrics can hide errors occurring only on the new version. Tag logs/metrics with release ID and template version for comparison.

## 19. Process for Deploying Code and Template Changes

A process applicable to every release:

1. Identify change scope: Controller, Model, service, templates, assets, config, and schema.
2. List contracts across View Models, form fields, and endpoints.
3. Evaluate compatibility between old and new versions during rollout.
4. Write unit, MVC, template rendering, security, and integration tests.
5. Build an immutable artifact with fingerprinted assets and a release manifest.
6. Run database migrations using the expand-and-contract strategy.
7. Publish new assets to distribution locations before new HTML references them.
8. Deploy via rolling, blue-green, or canary.
9. Route traffic to instances only once readiness passes.
10. Monitor render errors, 4xx/5xx, latency, asset 404s, and business metrics by release.
11. Confirm smoke tests and core business flows.
12. Complete rollout, or execute rollback/forward-fix per plan.
13. Clean up feature flags, compatibility code, and old assets after the transition window expires.

## 20. Pre- and Post-Deployment Checklist

### Pre-Deployment

- Artifact has an immutable version/digest.
- Code and View templates have been tested together.
- New assets have fingerprints and a clear manifest.
- Migrations are compatible with running code.
- Runtime config is ready and secrets are not inside the artifact.
- Sessions, caches, and template versions are compatible while multiple versions coexist.
- Health checks, readiness, and graceful shutdown are configured.
- Rollout halt and rollback criteria exist.
- Release ID is available to slice logs, metrics, and traces.

### Post-Deployment

- All instances are running the expected version.
- Template versions and asset manifests match the release.
- No abnormal render errors or missing model attributes.
- Static assets show no spike in 404s.
- 4xx/5xx rates and latency are within thresholds.
- Database migrations finished without abnormal locking.
- Users can complete primary use cases.
- CSRF, authorization, and output escaping remain active.
- Caches do not return data or templates from another version.
- The exact release serving each request can be identified.

## Conclusion

Deploying code and template changes synchronously ensures that Controllers, Models, View templates, static assets, configuration, and databases all adhere to compatible contracts. Immutable artifacts, clear versioning, and rendering tests reduce drift across environments. Rolling, blue-green, and canary strategies allow controlled version transitions, while requiring code, templates, sessions, and schemas to remain compatible during the transition window.

After deployment, health checks, smoke tests, and release-tagged logs, metrics, and traces confirm the system actually serves the intended versions and completes use cases. Rollback plans must consider code, templates, assets, and modified data together. Managing the entire release lifecycle as an observable, recoverable process reduces deployment defects and preserves a consistent user experience in MVC applications.
