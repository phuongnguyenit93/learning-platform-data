# Source Code Integration and Navigating from Telemetry to Code

An error at `CouponPolicy.java:84` can be easy to understand when viewing the right file version, yet confusing if the investigator opens a `main` branch that has since changed. During a rolling deployment, two application versions can even produce errors at different line numbers simultaneously. A link to code is only valuable when it takes readers to the exact repository, commit, and location corresponding to the telemetry under review.

Datadog Source Code Integration connects observability data to repositories to support viewing related code when investigating errors, slow profiles, and other issues. The goal is shortening the step from operational evidence to the right code. [Source Code Integration Overview](https://docs.datadoghq.com/source_code/).

This lesson uses the Java service `checkout-api` in an illustrative repository `example-shop/commerce`. The names, errors, and paths below serve explanatory purposes; reading the lesson does not require connecting an account or deploying a real application.

## 1. Understand the Three Parts That Make a Correct Link

Navigating from telemetry to code requires connecting three groups of information:

| Information Group | Role | Question to Confirm |
| --- | --- | --- |
| Repository | Identifies where code lives | Is it the right project and right SCM instance? |
| Artifact commit | Identifies the code version that produced data | Does this hash belong to the running artifact? |
| File and line or function location | Identifies the relevant code section | Does this location exist at that commit? |

Repository access is also needed. A right hash does not grant a user read access to a private repository, and an installed integration does not automatically attach commit metadata to every application.

The linking flow can be pictured as:

```mermaid
flowchart LR
    A["Trace, error, profile, or test"] --> B["Repository + commit"]
    A --> C["Stack frame or code location"]
    B --> D["File at exact version"]
    C --> D
    E["SCM connection and read access"] --> D
    D --> F["Read code and continue investigation"]
```

The diagram illustrates conditions to verify, not a claim that every telemetry type contains stack frames. A CPU metric only shows resource usage; navigating to a specific function typically requires a profile or code-level evidence.

### Links and Code Previews

Datadog distinguishes code snippets—which display code directly inside the UI—from context links, which send users to the file, Git blame, or commit in the SCM. These capabilities appear across related products with their own input data requirements. [Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/).

Verify two operations separately: whether the link opens the right location, and whether the inline preview can render in Datadog. Seeing a button leading to the repository does not prove a stack frame mapped accurately to a line of code.

## 2. Preserve the Relationship Between Artifact and Commit

In the example, the team builds an artifact from commit A, tags release `2026.11.29.1`, and deploys to production. Afterward, the repository receives commit B. When an error arises from artifact A, the link must point to code at A even though `main` now points to B.

```text
Commit A → artifact A → instance A → error A
Commit B → artifact B → instance B → error B
```

`A` and `B` are symbols in this lesson. In real configurations, use the full Git hash of the corresponding commit.

| Scenario | Metadata Should Reflect | Common Mistake |
| --- | --- | --- |
| Deploying artifact A after branch advances to B | Commit used to build A | Grabbing latest HEAD at deploy time |
| Rolling back to an older artifact | Commit of the rolled-back artifact | Keeping the commit variable from the newest deploy |
| Two versions active simultaneously | Each instance carries its own artifact metadata | Assigning one shared SHA to all instances of a service |
| Rebuilding same code with different build config | Right commit plus artifact info to distinguish | Assuming SHA alone explains all binary differences |
| File renamed or moved after release | Path at the release's commit | Opening the new location on the current branch |

Service, env, and version remain useful for scoping, yet a team-chosen version name does not automatically become a Git SHA. A release may carry a business name; maintain a clear link from release to artifact and commit.

Git info should be captured at build time and travel with the artifact across environments. This ensures staging and production reference the same tested code source rather than each environment guessing from the repository at deploy time.

Datadog supports embedding repository and commit data into build artifacts so SDKs read and attach `git.repository_url` and `git.commit.sha` to spans; embedding depends on the SDK. [Service Mapping for Source Code Integration](https://docs.datadoghq.com/source_code/service-mapping/).

## 3. Connect the Repository via SCM Integration

Connecting the SCM enables Datadog to recognize and access repositories for source code features. It differs from attaching Git metadata to telemetry. Completing one step does not replace the other.

Datadog offers SCM integrations for GitHub, GitLab, Azure DevOps, and Bitbucket across varying SaaS/on-premises scopes. Check provider, instance type, and actual Datadog site against current support tables before choosing an option. [SCM Providers](https://docs.datadoghq.com/source_code/source-code-management/).

For the illustrative GitHub repository, setup starts from the GitHub integration in Datadog: select account or organization, pick source-code features needed, and install or update the GitHub App for the right repositories. The GitHub integration covers multiple feature groups; merely receiving repository events does not prove code access is configured. [GitHub Integration](https://docs.datadoghq.com/integrations/github/).

Before testing against telemetry, document these values clearly:

```text
Datadog organization: organization investigating checkout-api
SCM provider: GitHub
SCM instance: github.com
Repository: example-shop/commerce
Pilot scope: checkout-api / staging
Expected outcome: open file at the running artifact's commit
```

This is a team scope description, not a config file automatically read by Datadog. With GitHub Enterprise or self-hosted SCM, instance URL and connectivity must also be verified per provider instructions.

### Separate Three Layers of Permissions and Data

| Layer | What to Confirm | What Not to Use as Substitute Evidence |
| --- | --- | --- |
| Integration/App connection | App installed in right place with needed source-code features enabled | Another repository in the same organization works |
| Metadata on observability data | Event's repository and commit match artifact | App connected successfully |
| Access when user opens code | Investigator can access repository and complete preview auth if prompted | Another admin can open the file |

Select repository scope and permissions matching the feature being set up, per requirements shown by the integration. Do not enable automated pull request commenting or write actions on code just to test a file-read link.

For code snippets, Datadog docs describe a **Connect to preview** step that may require users to authorize with the SCM the first time for a repository. If links work yet previews do not appear, check this layer before changing commit metadata. [How to Open Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/).

## 4. Embed Build Metadata into the Application

Start from a service with working APM that is actively receiving spans. Without application data, an SCM connection cannot generate traces to investigate on its own.

For Java applications, Datadog supports embedding Git properties in artifacts or supplying `DD_GIT_*` environment variables. With Spring Boot, the tracer can read `git.properties` generated during build under compatible config. Check version and deployment model requirements in the Java guide. [Embedding Git Information in Java Build Artifacts](https://docs.datadoghq.com/source_code/service-mapping/java/).

### 4.1. Example Supplying Metadata at Runtime

Suppose the release system stored `ARTIFACT_COMMIT_SHA` and `ARTIFACT_REPOSITORY_URL` with the artifact. The Bash snippet below illustrates passing them into an instrumented application environment:

```bash
: "${ARTIFACT_COMMIT_SHA:?Missing commit recorded for this artifact}"
: "${ARTIFACT_REPOSITORY_URL:?Missing repository recorded for this artifact}"

export DD_GIT_COMMIT_SHA="$ARTIFACT_COMMIT_SHA"
export DD_GIT_REPOSITORY_URL="$ARTIFACT_REPOSITORY_URL"

# Launch the application using the project's APM-configured entrypoint.
```

The two `ARTIFACT_*` variables are conventions of this example, not variables Datadog detects automatically. CI or the release system must supply them from the artifact being deployed. Also do not place a CI tool API key in these two variables; they carry only source code information.

Datadog documents `DD_GIT_COMMIT_SHA` and `DD_GIT_REPOSITORY_URL` as ways to attach corresponding info onto APM spans under supported configs. Build values must reach the runtime environment where the application SDK reads them. [Tagging Telemetry with Git Environment Variables](https://docs.datadoghq.com/source_code/service-mapping/other/).

After a pilot deploy, inspect a fresh span to verify actual attributes. Seeing variables in a deployment manifest does not prove the tracer read them or that metadata reached Datadog.

### 4.2. Embed Metadata in the Artifact Instead of Inferring at Startup

A deployment image may lack the `git` executable or `.git` directory, which does not stop teams from passing build-recorded metadata. The artifact only needs to carry the right info for the instrumentation mechanism to read, or have the release system supply that info consistently.

A build contract can be designed as:

```text
artifact: checkout-api / release 2026.11.29.1
repository: https://github.com/example-shop/commerce
commit: full hash of the built commit
source-subdirectory: services/checkout
build-identity: build identifier or artifact digest
```

This is illustrative release record info, not a universal file format read automatically by all Datadog SDKs. Mapping into `git.properties`, environment variables, or other mechanisms must follow your chosen language and SDK.

The benefit of this contract is tracing instance → artifact → commit. If an image is retagged without rebuilding, Git metadata stays tied to the artifact. If code is rebuilt from a different commit under the same image tag, the record exposes that difference instead of relying on a mutable tag name.

### 4.3. When Using OpenTelemetry SDKs

For OpenTelemetry SDKs, Datadog guides using resource attributes `vcs.repository.url.full` and `vcs.ref.head.revision`. Confirm OpenTelemetry data arrives at Datadog and that the SDK reads the resource configuration; do not assume Datadog SDK variables automatically apply to all OpenTelemetry SDKs. [Git Information with OpenTelemetry SDKs](https://docs.datadoghq.com/source_code/service-mapping/opentelemetry/).

| Actual Instrumentation Mechanism | Checkpoints When Adding Metadata |
| --- | --- |
| Datadog SDK | Follow guide for exact language and deployment model |
| OpenTelemetry SDK | Resource attributes appear in actual resource and pass through export pipeline |
| Datadog SDK using OpenTelemetry API | Identify which SDK handles instrumentation/export before choosing config |

At acceptance, inspect received telemetry and navigation results. Having a config key in a manifest is an input; a span carrying right metadata and a working link is proof of the data flow.

## 5. Sync Git Metadata in CI When Needed

Besides tagging spans, some setups require syncing repository and file metadata to build links. Datadog describes `datadog-ci git-metadata upload` as an option for manual integration paths; uploaded data includes repository URL, SHA, and Git-tracked file paths. Run this for the commit needing synchronization. [Manual Metadata Integration Path](https://docs.datadoghq.com/source_code/source-code-management/).

The example below assumes the CLI is installed in CI, Git is on `PATH`, and the command runs in the checkout to report. `DD_API_KEY` must be injected by CI from secrets; change the illustrative site to match your target organization.

```bash
export DD_SITE=datadoghq.com

git rev-parse --verify HEAD

datadog-ci git-metadata upload \
  --repository-url https://github.com/example-shop/commerce
```

Per CLI docs, `--repository-url` overrides the URL inferred from the remote. The tool must run inside a Git repository using `DD_API_KEY` and proper site config. [datadog-ci git-metadata Command](https://github.com/DataDog/datadog-ci/blob/master/packages/base/src/commands/git-metadata/README.md).

Use the canonical URL without embedded credentials. In a monorepo, this URL remains the `commerce` repository, not a browser path pointing specifically to `services/checkout`. The service directory is part of the code path inside the repository.

Distinguish outcomes of the CI step:

| Confirmed Outcome | What Is Not Automatically Confirmed |
| --- | --- |
| CLI synced checkout metadata | Deployed artifact has the same commit |
| Runtime has accurate Git tags | User has permission to open private repository |
| SCM connection reads repository | Stack frame includes full file/line location |
| Link opens a file | File opens at the exact revision and matching line |

Do not turn metadata upload into a substitute for APM configuration. If the application still emits the wrong SHA, syncing the right commit in CI will not fix identities on fresh telemetry.

### Keep the Right Checkout Context

Before syncing, confirm the checkout matches the commit of the artifact to be built or already built. Avoid running the command from a tooling repository in a release job and attributing that metadata to a different application.

With shallow clones, special checkouts, or partially supported providers, check tool limitations and reported data. Do not treat a zero exit code as proof every historical commit is present in Datadog. Pick a specific commit and file to cross-check against telemetry of the corresponding build.

## 6. Map Code Locations, Especially in Monorepos

Even when repository and commit are right, paths can still mismatch. Suppose the illustrative repository has this layout:

```text
commerce/
  services/
    checkout/
      src/main/java/com/example/shop/CouponPolicy.java
    catalog/
      src/main/java/com/example/shop/CouponPolicy.java
  web/
    src/checkout/CouponPanel.tsx
```

`CouponPolicy.java` appears in two services. A stack frame containing only a filename without sufficient context does not let investigators pick randomly. Cross-check package, service, repository path, and the build's commit.

In the build environment, the path might be:

```text
/work/agent/job-42/commerce/services/checkout/src/main/java/...
```

In the repository, the path to resolve starts from the Git-tracked root:

```text
services/checkout/src/main/java/com/example/shop/CouponPolicy.java
```

A runner workspace path is not an SCM URL. Similarly, file placement inside an image does not necessarily match repository source layout. That is why actual links must be tested rather than comparing filenames alone.

One acceptance check should include a file renamed between two commits. For instance, at A the file is `CouponPolicy.java`, and at B it becomes `CouponValidator.java`. If an error from A opens the old file at A, the link accurately reflects history. If it tries to open the new name at B, recheck which revision was selected.

### Generated or Transformed Code

Not every frame points straight to a hand-written source file. Code generation, transpilation, and minification add a mapping layer. Identify artifact type and supporting data before blaming the SCM integration.

For transpiled Node.js, Datadog docs require generating and shipping source maps with the app and running Node.js with `--enable-source-maps` for code links and snippets to work. [Source Mapping for Node.js](https://docs.datadoghq.com/source_code/service-mapping/nodejs/).

For third-party library code, the application's repository and commit will not contain files from those frames. Start from a frame belonging to application code controlled by your team; a dependency frame failing to open in the app repository does not prove the whole integration is broken.

## 7. Investigate an Error from Telemetry to Line of Code

Suppose staging exhibits this illustrative error:

```text
IllegalArgumentException: Coupon rule is incomplete
  at com.example.shop.CouponPolicy.evaluate(CouponPolicy.java:84)
  at com.example.shop.CheckoutService.create(CheckoutService.java:132)
```

Before reading line 84, scope the data: `service=checkout-api`, staging environment, post-release time window, and the version under review. Open a specific error or trace; do not assume all events in a group come from the same artifact when multiple versions are live.

Error Tracking groups similar errors into issues using fingerprints derived from attributes such as error type, message, or stack trace. Therefore, when checking revisions, pick a representative event inside the issue rather than reading only the aggregate title. [Error Tracking Explorer](https://docs.datadoghq.com/error_tracking/explorer/).

Workflow for this example:

1. Pick an error event from an instance running artifact A.
2. Inspect Git metadata on that data, cross-checking against release record A.
3. Select the `CouponPolicy.evaluate` frame belonging to the service under investigation.
4. Use the file link or inline preview offered by the UI.
5. When opening the SCM, verify the URL or revision picker sits on commit A.
6. Read conditions at the target line and surrounding lines, then return to telemetry to test hypotheses.

In the last step, the code link orients you but does not prove root cause on its own. For instance, the line throwing an exception might merely detect missing data, while bad data originates from a dependency or config. Combine traces, logs, and request context to distinguish them.

### Use Files, Commits, and Blame Appropriately

| Action | Used For | Inference Boundary |
| --- | --- | --- |
| View file at revision | Reading actual release logic | Does not show input data in the failing request |
| View commit | Understanding changes in a fix | A change near the error timestamp does not prove causation |
| View Git blame | Viewing line history | Last person to touch a line is not necessarily the bug author |
| View code snippet in Datadog | Quickly reading context without switching tabs | For broader flow comprehension, still read surrounding code |

Keep the investigation trail evidence-based: which event, which artifact, which commit, which frame, and which hypotheses were checked. This lets others pick up without restarting from a revision-less error screenshot.

## 8. Apply to Profiles, Tests, and Frontend Errors

Different products can share source code info while still requiring their own data to locate positions. Do not treat a working APM link as proof all data types are configured.

### 8.1. From Profile to Target Function

In Continuous Profiler, pick the right service, env, version, and time range before reading a flame graph. A flame graph shows work distribution across frames; reading it depends on the profile type. [Find and View Profiles](https://docs.datadoghq.com/profiler/profile_visualizations/).

Suppose a CPU profile shows `CouponPolicy.evaluate` taking a notable share after release A. When opening code, inspect revision A and the relevant loop before comparing with B. If production still runs two versions, a profile from instance A does not represent code in B.

A wide frame on a profile does not automatically prove that function needs immediate rewriting. Request volume may have risen or input distribution shifted. The code link finds the right place to form hypotheses; throughput, latency metrics, and profile data provide evidence to evaluate them.

### 8.2. From Failed Test to Tested Code

Datadog supports navigating from failed test runs to the repository using info and locations present in test data. In Test Optimization, start from **Test Runs**, pick a failed execution, and use the preview or context link on a matching frame. [Context Links for Test Optimization](https://docs.datadoghq.com/source_code/snippets-and-links/).

A test run's commit can differ from production's running commit. For example, pull request B is under test while production remains on A. Investigators must keep the question clear: "why is test on B failing?" vs. "why is request on A failing?". Opening the same filename at two different revisions is right for those two questions.

If only test names and pass/fail statuses exist without frames or source locations, do not assume Datadog can jump to the exact test line. Check what data the test framework and actual collection path supply.

### 8.3. For Minified Frontend Errors

Source maps translate locations in a minified JavaScript bundle back to original source code. Datadog docs distinguish matching via Debug ID from matching via service/version; repository metadata is collected when the uploader runs inside the right Git working directory. Always use source maps from the exact release artifact. [Uploading JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

In the example, the browser reports an error in `checkout.abc123.min.js`. The repository holds `web/src/checkout/CouponPanel.tsx`. Adding a repository URL alone cannot map a bundle offset to a TypeScript line; the mapping layer from that exact build is needed.

When validating frontend, split two questions:

1. Did the stack trace resolve back to a readable source file and line?
2. Does that source file's link open the right repository and revision?

If the first fails, inspect source maps and artifact matching. If the second fails, inspect Git metadata, paths, and SCM permissions. Changing repository permissions will not fix a mismatched bundle source map.

### 8.4. For Logs and Metrics

A log containing a stack trace can start an investigation, yet do not assume every string containing `File.java:84` automatically gets source links. Check your product's capabilities and attached data. If a log links to a trace that already has accurate metadata, follow that path to continue.

An aggregate metric like service error rate helps detect issues, while detailed data locates code. You do not need to add Git hashes to every metric just to open the repository. Keep Git metadata where it serves investigation and weigh cardinality needs when designing data dimensions.

## 9. Scenario: Links Open, Yet Lead to the Wrong Code Version

The team deploys `checkout-api` in two stages:

| Time | Activity | Source and Runtime State |
| --- | --- | --- |
| 09:00 | Build artifact A | Built from commit A |
| 09:10 | Partial deploy of artifact A | New instances run A |
| 09:12 | Additional change B merged | `main` advances to B |
| 09:15 | Coupon error occurs | Event comes from an A instance |
| 09:20 | Investigator opens file on `main` | Current file is already code B |

At 09:20, line 84 in B may differ from the failing line in A. If the investigator looks only at the filename and concludes "this line cannot throw", they are inspecting the wrong version.

Verification can follow this sequence:

1. Take an event from 09:15 and identify instance, version, and rollout scope.
2. Cross-check that instance's artifact against release record A.
3. Verify whether the event/spans carry `git.commit.sha` equal to A.
4. Open the context link and verify the revision in the SCM.
5. Compare code lines at A with the stack frame; only afterward read changes in B if evaluating fixes.

There are two distinct investigation outcomes:

- **Metadata on the event is B:** the bug sits before navigation, usually requiring a look at how runtime receives build info or shared metadata assignment on the service.
- **Metadata on the event is A, yet link opens B:** inspect how the link is constructed, revision handling, and SCM opening behavior; do not rewrite the event to B to make it match the open page.

Next, the team rolls back to an artifact prior to A. A fresh check must show telemetry from the rolled-back artifact points to its corresponding commit. If metadata still says A, the system is tagging commits from the latest deploy rather than the actual artifact.

The operational lesson here is preserving history. Old data continues to describe old code; a new change in the repository must not make earlier events appear to originate from new code.

## 10. Isolate Issues When Links or Previews Do Not Work Yet

Instead of reinstalling the integration from scratch, check which link in the chain already has valid evidence.

| Symptom | First Check | Next Investigation Step |
| --- | --- | --- |
| No telemetry to open | Service, env, time range, and app instrumentation | Fix data ingestion before source code integration |
| Telemetry exists without Git metadata | Actual build/runtime config and SDK | Confirm values per artifact reach the process |
| Repository exists but SHA is wrong | Build record and deploy/rollback job | Find where latest SHA replaced artifact SHA |
| Git metadata right yet cannot open repository | Provider, instance, repositories covered by integration | Check user access and SCM connection |
| Link opens repository but wrong file | Path at selected commit | Check monorepo, workspace prefix, renames, or generated code |
| Link opens right file but line mismatches | File revision and location data | Check artifact, source maps/debug info if needed |
| Context link works but preview fails to show | Preview connection and access | Do not alter accurate Git metadata |
| One service works, another fails | Per-artifact/SDK configuration | Do not generalize from same org or same repository |
| Frontend errors still show minified bundle | Source map matching against artifact | Check mapping layer before SCM layer |
| Errors only in third-party library frames | Application vs. dependency frame | Pick right repository and inspectable code scope |

A practical check is opening the file manually at the exact hash reported by telemetry using an account with read access. If the file does not exist at that commit, investigate metadata or paths before suspecting previews. If the file exists and opens manually, proceed to check SCM connection and Datadog navigation.

Do not treat the symptom by pointing all links to `main`. That might silence path errors when a new file exists, while destroying historical version meaning.

When coordinating troubleshooting, prepare a small evidence bundle:

```text
Datadog: organization, service, env, event or trace to check
Artifact: identifier and commit recorded in release ledger
Metadata: actual repository and SHA on telemetry
Location: frame, file, and line being opened
Outcome: destination URL/revision, working link or access error
Scope: one instance, one service, or multiple repositories
```

Do not include API keys, SCM tokens, or unnecessary request data in notes. Version and location identifiers are usually enough to isolate link errors.

## 11. Exercise: Test Two Revisions and One Rollback

Use a practice application with APM, a repository you control, and an isolated test environment. Pick a small function capable of producing a controlled error, such as checking a coupon missing a required field.

### Preparation

1. Pick commit A with an easily identifiable file and line; record full hash in artifact A's record.
2. Create commit B changing the function's line or name while keeping an equivalent test case; build artifact B.
3. Connect the repository and configure metadata per your SDK mechanism.
4. Define verification via concrete events, not dashboard aggregate error counts.

### Execution and Reconciliation

| Step | Action in Practice Environment | Result to Confirm |
| --- | --- | --- |
| 1 | Run A and trigger sample error | Event carries metadata of A |
| 2 | Open code from event A's frame | Exact repository, file, and commit A |
| 3 | Run B and trigger sample error | New event carries metadata of B |
| 4 | Reopen event A | Still leads to A even though repo has B |
| 5 | Open event B | Leads to matching location in B |
| 6 | Rollback to A and trigger new event | New metadata reflects rolled-back artifact A |
| 7 | Check with appropriate user account | Separate SCM access from metadata accuracy |

At each step, save the hash from the artifact record, actual Git tags, and revision at the destination page. If the three values diverge, record where in the chain the mismatch begins; do not change multiple layers at once.

You can extend with a renamed file or another service in a monorepo to check paths. For frontend, add a separate bundle/source map check before concluding TypeScript links work.

The exercise succeeds when someone else can pick any event in the sample set and locate the exact code of the artifact that produced it. A link that opens the repository but always lands on the latest build does not meet this goal.

## 12. Maintain Links Throughout the Release Process

Source Code Integration must be maintained alongside build and deploy pipelines. When changing base images, build plugins, SDKs, repository paths, or release tooling, verify metadata on a test build before expanding.

Responsibilities can be divided as:

| Task | Person or Team Who Should Own It |
| --- | --- |
| Recording artifact repository and commit | Build pipeline team |
| Preserving metadata across deploy/rollback | Release engineering or platform team |
| SCM connection and repository scope | Integration administrator |
| Checking frames, source maps, or code locations | Application owning team |
| Navigating from telemetry to code in investigations | Service operations and development teams |

At handover, confirm these criteria:

- Sample telemetry was found under the right service, env, and version.
- Repository and commit on data match the actual artifact.
- File/line at that revision explains the frame location.
- Context link opens the right revision; preview checked separately if used.
- Two versions and a rollback do not accidentally share metadata.
- Monorepo or transformed code has verified mapping paths within scope.
- Access permission layers and config owners are clear.

Once these criteria hold, traces, errors, profiles, or tests become contextual starting points to read code. Investigators can focus on root-cause hypotheses and runtime evidence rather than spending time figuring out which code version the data describes.
