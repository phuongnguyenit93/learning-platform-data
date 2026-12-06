# Distinguishing build, delivery, deployment, and release

In a DevOps workflow, the four terms **build**, **delivery**, **deployment**, and **release** often appear side by side. They are closely related, yet they describe different activities. Lumping them into a single operation makes it difficult for the development team to pinpoint whether a failure lies in building the software, distributing the package, putting the software into the runtime environment, or enabling a feature for users.

This lifecycle can be framed with four questions:

1. **Build:** Has the source code become an artifact that can be tested and distributed?
2. **Delivery:** Has the artifact been stored, verified, and prepared for delivery to the target environment?
3. **Deployment:** Has the artifact been installed or started in the target environment?
4. **Release:** Have users or consuming systems been permitted to use the new functionality?

These four questions help the team track the state of a software version throughout the deployment lifecycle, from a source code change to the moment the change impacts users.

## 1. The four activities and their outcomes

| Activity | Objective | Verifiable outcome |
|---|---|---|
| Build | Transform source code and dependencies into a software package | An artifact with a version or identifier, such as a JAR file or container image |
| Delivery | Place the artifact into storage/distribution and prepare information needed for deployment | The artifact can be retrieved, provenance-verified, and selected for deployment |
| Deployment | Put the artifact into the target environment and get the process/service running there | The new version is running; rollout status and health checks are recorded |
| Release | Allow users or a subset of users to access the new functionality | User scope, traffic share, or feature is enabled according to release policy |

An artifact that builds successfully has not necessarily been delivered. An artifact sitting in a registry has not necessarily been deployed. A version already running in production has not necessarily been released to all users.

In practice, a small system may perform deployment and release almost simultaneously. When a system requires risk control, these two steps are often separated so the team can put new code into production first, then decide when and to which users it becomes accessible.

## 2. Build: creating an artifact from source code

Building is the process of turning source code along with its dependencies into a software unit that can be stored, tested, delivered, and deployed. Inputs typically include source code at a specific commit, build tool configuration, runtime version, and dependency list.

A build job typically includes the following steps:

- Fetch source code from version control.
- Restore dependencies according to declared versions.
- Compile code, bundle assets, and produce the artifact.
- Run appropriate checks such as unit tests, type checks, linting, or security scans.
- Attach identifying metadata such as version, commit SHA, and build timestamp.

The output may be a JAR/WAR file, binary package, frontend bundle, or container image. For example, a service build may produce the image **registry.example.com/checkout-api:2.4.0** or an image identified by digest.

An artifact should be treated as **immutable after creation**. If the source code needs a fix, the team builds a new artifact rather than altering the contents of the old artifact while keeping the same version label. This ensures the team can determine exactly which version was tested, delivered, and deployed.

A reproducible build requires controlling the versions of the compiler, libraries, base image, and packaging tools. When the same inputs unexpectedly produce different outputs, investigating and reproducing releases becomes harder.

Environment-specific configuration, such as the production database address or service passwords, generally should not be baked directly into the artifact. The artifact should carry the software; the target environment supplies the appropriate configuration and secrets at deployment time.

**A successful build means the software package has been created and passed the checks configured at the build stage.** It does not prove the package is present in the registry, works properly in production, or is ready for users.

## 3. Delivery: preparing the artifact for deployment

Delivery is the process of moving the created artifact to a storage or distribution system that downstream steps can retrieve from. In CI/CD, delivery also encompasses preparing the artifact and deployment metadata so that the version can be brought to the target environment in a controlled manner.

Common activities include:

- Pushing the artifact to an appropriate registry or repository.
- Tagging the version and recording the digest to identify the exact content.
- Storing manifests, metadata, source commit references, and test results.
- Signing the artifact or verifying signatures, build provenance, and security policies when required by the workflow.
- Preparing references to configuration, secrets, and resources required in the target environment.
- Granting artifact retrieval permissions to the deployment system.

For example, after building the **checkout-api** image, the pipeline pushes the image to a container registry and records the image digest. The deployment manifest references that digest. The operations team can then use the exact same artifact tested in staging for the production deployment.

A critical point is that **delivery should never silently create a different build**. If staging uses an image built from commit A while production rebuilds from the current branch, the two environments may run different contents despite sharing the same version label. Promotion workflows should move the exact same artifact across environments and only change environment-specific configuration.

Delivery also does not mean users have received the new functionality. An artifact can be stored and ready for deployment while no workload is using it yet.

### Continuous Delivery

**Continuous Delivery** is a way of organizing pipelines so that every change passing the required quality gates produces a releasable version. The pipeline can automatically build, test, package, and bring the artifact to testing or pre-production environments. Bringing the version to production may still require a human decision or approval.

The goal is to keep the software always in a releasable state with a repeatable process and clear verification evidence.

## 4. Deployment: bringing the artifact into the runtime environment

Deployment is the process of installing, updating, or starting an artifact in a specific environment. The environment may be development, testing, staging, or production. At this step, the deployment system combines the artifact with environment configuration and the required runtime resources.

A deployment may perform the following actions:

1. Select an approved artifact and verify the exact version.
2. Provision or update runtime resources such as virtual machines, containers, pods, or serverless functions.
3. Inject configuration, secrets, access permissions, and connections to dependent services.
4. Execute the rollout according to the chosen strategy.
5. Check process status, readiness, health checks, and logs.
6. Record the running version along with the deployment outcome.

For example, when deploying a container image to Kubernetes, the system may update the image in a Deployment, create new Pods, wait for the Pods to reach the ready state, and sequentially replace the old Pods. If new Pods repeatedly fail to become ready, the rollout can be halted or operations can restore the previous version.

A successful deployment must be confirmed by runtime state and appropriate checks. A deploy command exiting with code 0 is not enough to conclude that the service works properly. A container may start up yet fail to connect to the database; a process may be alive yet fail to satisfy business requirements.

Strategies such as rolling deployment, blue-green deployment, and canary deployment determine how the new version replaces or runs alongside the old version. They affect rollout speed, observability, and how recovery is performed when failures occur.

## 5. Release: opening functionality to users

Release is the decision to put a version or feature into active use. This decision defines **who gets to use it, when they get to use it, and how much traffic it receives**. Release can happen at the same time as deployment, or it can be separated into an independent step.

Common ways to control a release include:

- **Feature flags:** deploy new code while keeping the feature turned off; turn the feature on when ready.
- **Cohort-based release:** open the feature only to internal staff, a pilot customer group, or a single tenant first.
- **Traffic splitting:** route a percentage of requests to the new version and increase it gradually as operational metrics remain stable.
- **Scheduled release:** deploy ahead of time, then turn on the feature at a scheduled time.
- **Entitlement-based release:** only users with matching roles or service tiers can see the feature.

For example, the image **checkout-api:2.4.0** has been deployed to production and passed health checks. However, the **new_checkout** feature flag remains off, so customers continue using the old payment flow. Once operations confirms metrics and support readiness, the team enables the flag for internal staff, then for 5% of users, and finally expands it to all users.

This scenario demonstrates that a version can be **deployed but not yet released**. Conversely, if a feature is already present in running software, the team can release that feature by toggling a feature flag without creating a new deployment.

A release requires clear monitoring criteria, such as error rate, latency, transaction success rate, and user feedback. If metrics cross thresholds, the team can disable the feature flag or adjust traffic routing to stop expanding exposure.

## 6. End-to-end example: releasing a new version of the payment service

Suppose a development team modifies the checkout flow in the **checkout-api** service. The pipeline may progress through the following states:

| Stage | Action performed | Evidence/status |
|---|---|---|
| Build | Build commit **abc123**, run tests, and create image **checkout-api:2.4.0** | Build green; image has digest |
| Delivery | Push image to registry, store metadata and manifest | Exact digest is retrievable from registry |
| Staging deployment | Update staging with the built image | Pods ready; integration tests pass |
| Production deployment | Roll out image to production with feature flag off | New version running; health checks pass |
| Pilot release | Enable feature for internal group, then 5% of users | Monitor errors, latency, and transactions |
| Full release expansion | Gradually expand scope to all users | Expand only while metrics stay within thresholds |

The diagram below illustrates the main flow and points where execution can pause to handle incidents:

~~~mermaid
flowchart TD
    A["Source code commit"] --> B["Build and test"]
    B -->|Pass| C["Immutable artifact"]
    B -->|Fail| X["Fix source code"]
    C --> D["Deliver to registry"]
    D --> E["Deploy to staging"]
    E --> F{"Staging checks pass?"}
    F -->|No| Y["Investigate and fix"]
    F -->|Yes| G["Deploy to production"]
    G --> H{"Health checks pass?"}
    H -->|No| Z["Halt rollout or roll back"]
    H -->|Yes| I["Release to small group"]
    I --> J{"Operational metrics pass?"}
    J -->|No| K["Disable flag or shift traffic back to stable version"]
    J -->|Yes| L["Expand release"]
~~~

In this example, the pipeline does more than answer "did the deploy succeed?". It also shows which artifact was created, where that artifact was delivered, which environment is running which version, and which user group has access to the new feature.

## 7. Pinpointing failures and choosing recovery actions

Distinguishing these four activities helps isolate incidents and select the appropriate remediation:

| Symptom | Likely stage | Common remediation |
|---|---|---|
| Fails to compile, tests fail, cannot produce package | Build | Fix source code, dependencies, or build config, then create a new artifact |
| Artifact missing from registry, wrong digest, missing metadata, or unretrievable | Delivery | Check permissions, registry, upload step, and artifact integrity |
| Pod not ready, process fails to start, or health check fails | Deployment | Halt rollout, investigate config/runtime, and consider restoring the stable version |
| Business errors rise after enabling feature or a user group encounters issues | Release | Disable feature flag, narrow user group, or shift traffic back to the stable version |

It is important to distinguish **deployment rollback** from **reverting data changes**. Reverting an application to an old image does not automatically revert database schemas or data written by the new version. Therefore, data changes must be designed to remain compatible with versions that may coexist during rollout and recovery. High-impact migrations must be evaluated separately before release.

## 8. Distinguishing Continuous Delivery and Continuous Deployment

These two terms are close, yet represent different levels of automation:

- **Continuous Delivery:** the pipeline automatically verifies and prepares changes to be releasable. An approval step or manual action may still be required before deploying to production or opening a feature to users.
- **Continuous Deployment:** every change that passes the required verification gates is automatically deployed to production without manual approval for each deployment.

Continuous Deployment typically demands strong automated testing, system observability, blast-radius controls, and reliable recovery mechanisms. Regardless of the model used, the team must still decide how and when to release features if deployment and release are decoupled.

One should not assume an organization practices Continuous Deployment merely because its pipeline automatically builds or automatically updates staging. It is necessary to identify clearly where automation stops and who or what condition authorizes the next step to proceed.

## 9. Questions to answer when tracking a release

When inspecting the status of a change, development and operations teams should be able to answer the following questions:

- Which commit produced the artifact, and what are its version and digest?
- Which registry or repository was the artifact delivered to?
- Which artifact is each environment running; is any environment running a different version?
- Where are configuration and secrets loaded from, and do they match the target environment?
- Has the rollout completed; do readiness and health checks pass?
- Which user group has the new feature been released to, and at what traffic percentage?
- Which metrics allow continued expansion; which thresholds force the team to stop or roll back?
- If reverting to a previous version is needed, are data changes still compatible?

When these answers are recorded in the pipeline and observability systems, release status becomes clear, traceable, and easier to act upon. This forms the basis for selecting rollout strategies, controlling configuration and data changes, automating CI/CD, and safely reverting when a deployment fails.
