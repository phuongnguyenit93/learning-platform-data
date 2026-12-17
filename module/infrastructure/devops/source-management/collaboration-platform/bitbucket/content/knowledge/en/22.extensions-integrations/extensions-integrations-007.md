# Distinguishing Cloud Forge Extension Models from Data Center Plugins

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams organize collaboration via workspaces, Git repositories, access permissions, branches, pull requests (PRs), code review, merge checks, Pipelines, webhooks, and runners. When built-in features fall short—such as rendering quality checks inside a PR, adding an internal admin page, enforcing a custom merge policy, or reacting automatically to an event—a team may need to **extend Bitbucket**.

Crucially, **Bitbucket Cloud and Bitbucket Data Center use different application models**. For Cloud, Atlassian directs new app development to **Forge**. For Data Center, the standard model is a **Java plugin running inside the self-managed product** built with the Atlassian Plugin SDK, Java APIs, and `atlassian-plugin.xml`. Both can solve similar business problems, yet **they do not share a runtime, deployment artifact, module system, or operational lifecycle**.

After completing this lesson, learners can:

1. Distinguish **Bitbucket Cloud**, **Bitbucket Data Center**, and **Connect (legacy Cloud)** before choosing a technology.
2. Compare Forge apps with Data Center plugins across architecture, extension points, runtime, installation, authentication, and data handling.
3. Read the structure of a Forge `manifest.yml` and a Data Center `atlassian-plugin.xml`.
4. Recognize Bitbucket Forge module examples: repository page/card, PR card, event trigger, custom merge check, or deployment check where supported.
5. Understand the workflow for creating/installing a Forge app with the Forge CLI versus building a Data Center plugin with the Atlassian SDK.
6. Distinguish **Forge app deployment** from Bitbucket Pipelines deployment, and **app installation** from Git clone.
7. Evaluate security: scopes, workspace consent, repository permissions, event processing, data, secrets, cluster safety, and supply chain.
8. Identify when **REST API/webhooks** suffice instead of writing a plugin/app, and plan transitions when switching products.

> **Scope:** Content is based on Atlassian documentation for **Bitbucket Cloud Forge** and **Bitbucket Data Center** as of December 2026. Examples are educational models; never deploy directly to production workspaces/instances. Forge module lists, beta features, Connect policies, versions, and requirements may evolve; verify against official references at the end of this lesson before building for production.

## 1. Why Distinguish Cloud and Data Center Before Writing Extensions?

### 1.1. Two Bitbucket Deployment Models

| Characteristic | **Bitbucket Cloud** | **Bitbucket Data Center** |
| --- | --- | --- |
| Where the product operates | Hosted by Atlassian as a Cloud service | Self-deployed/infrastructure-managed by the organization |
| Typical URL | `https://bitbucket.org/{workspace}/{repo_slug}` | Organization's private URL, e.g., `https://bitbucket.internal.example` |
| Administrative concepts | Workspace, project, repository | Project, repository, instance/cluster |
| Primary new app model | **Forge** | **Atlassian plugin framework / Java plugin** |
| Extension metadata | `manifest.yml` | `atlassian-plugin.xml` (and `pom.xml`) |
| Where extension code executes | Forge platform/Forge Remote by design | Bitbucket Data Center process/cluster |
| How apps are distributed | Forge deploy/install/distribution/Marketplace | JAR/app managed via UPM/Marketplace on the instance |
| Platform APIs | Bitbucket Cloud REST API 2.0, Forge APIs/events | Bitbucket Data Center Java API and instance REST endpoints |
| App administrators | Developer/app owner and workspace admin | Instance admin/DC operations team |
| Underlying infrastructure | Cannot assume ability to run Java inside Bitbucket Cloud servers | Full control over nodes, JVM, networking, plugin lifecycle |
| Typical use cases | Cloud extensibility, UI-integrated automation | Deep server extensions, repository hooks, cluster compatibility |

**Do not assume** every Forge feature has a matching Data Center module, or that a Data Center plugin can simply be renamed and installed on Cloud. Even for an identical-looking "PR panel" UI, extension points and backend access differ.

### 1.2. Three Easily Confused Terms

- **Forge app:** An application for Atlassian Cloud with its own manifest, modules, permissions, and lifecycle. Code may use Forge-managed functions or external backends via **Forge Remote**.
- **Data Center plugin:** An extension package for an organization-managed Bitbucket instance, typically written in Java/Atlassian Plugin Framework and installed via app administration.
- **Atlassian Connect:** The **legacy model for Bitbucket Cloud**, using a JSON descriptor, remote web app, and Connect-style auth. It is **not** a Data Center plugin, nor another name for Forge.

2026 marks a major milestone: Bitbucket Cloud stopped allowing registration/installation of **new Connect apps** on **February 2, 2026**. Per Atlassian's announcement on **October 16, 2026**, Bitbucket Cloud Connect support ends **January 31, 2027**. Pre-existing Connect apps **do not automatically stop working on the end-of-support date**, but the framework receives no further maintenance and compatibility risks grow over time. For new Cloud apps, **prioritize Forge**. Do not confuse this timeline with the lifecycle of **Data Center plugins**.

### 1.3. Choosing Based on Where Bitbucket Runs

~~~mermaid
flowchart TD
    A["Need to extend Bitbucket"] --> B{"Which product is in use?"}
    B -->|"bitbucket.org"| C["Bitbucket Cloud"]
    B -->|"Self-managed instance/cluster"| D["Bitbucket Data Center"]
    C --> E{"Need UI or deep Bitbucket integration?"}
    E -->|"Yes"| F["Evaluate Forge modules and scopes"]
    E -->|"Only send/receive data"| G["REST API / webhooks / Pipelines"]
    D --> H{"Need server-side hooks / embedded UI?"}
    H -->|"Yes"| I["Data Center Java plugin + SDK"]
    H -->|"Only external automation"| J["Data Center REST API / webhooks / hooks"]
    F --> K["Test on Cloud sandbox workspace"]
    I --> L["Test on DC test instance/cluster"]
~~~

## 2. Architectural Mindset: Forge Is a Cloud App, Data Center Plugins Live Inside the Server

### 2.1. Forge Does Not Install Directly into the Bitbucket JVM

A Forge app typically comprises:

1. **`manifest.yml`:** defines Forge modules, functions/resolvers, resources, permission scopes, app ID, and required configuration.
2. **Frontend:** UI Kit or Custom UI rendering cards, pages, or actions.
3. **Backend:** Forge functions/resolvers, event handlers, storage, or Forge Remote.
4. **Permissions:** declared scopes approved at install/upgrade time.
5. **Deployment environments:** the Forge app's own development, staging, and production environments.
6. **Installation:** the app is installed into a **Bitbucket workspace** so authorized users see its features.

Example flow:

~~~mermaid
flowchart LR
    U["User opens PR / repository on Cloud"] --> B["Bitbucket Cloud UI"]
    B --> M["Forge module in manifest"]
    M --> UI["UI Kit / Custom UI"]
    UI --> R["Resolver / Forge function"]
    R --> API["Bitbucket Cloud REST API"]
    R --> S["Forge storage"]
    R --> REM["Forge Remote if external backend used"]
~~~

**No server filesystem access or JAR installation** is needed on Bitbucket Cloud—nor are you allowed to drop Java plugins onto Atlassian Cloud infrastructure. If the app must call external services, declare and constrain egress/remotes per Forge security rules.

### 2.2. Data Center Plugins Load Inside the Bitbucket Application

A Data Center plugin typically comprises:

1. **`pom.xml`:** Maven configuration, dependencies, Atlassian SDK, and packaging.
2. **Java classes:** hooks, merge checks, REST resources, listeners, services.
3. **`atlassian-plugin.xml`:** descriptor registering plugin modules/components.
4. **Web resources/UI:** JavaScript/CSS, templates, and matching extension points.
5. **JAR/app artifact:** installed, enabled/disabled, and upgraded via the **Universal Plugin Manager (UPM)** or admin tools.
6. **Runtime:** executes inside the Bitbucket Data Center JVM, coupled to Java APIs, product version, and clustering.

~~~mermaid
flowchart LR
    U["Git push / PR merge / Bitbucket UI"] --> D["Bitbucket Data Center"]
    D --> PF["Atlassian Plugin Framework"]
    PF --> J["Java modules: hook, merge check, REST, UI"]
    J --> A["Bitbucket Java services"]
    J --> DB["Database / cluster-aware storage"]
    J --> X["External systems when configured"]
~~~

Because code runs right inside the server application, plugins can deeply extend internal operations—but can also degrade performance, stability, or security across the **entire instance/cluster**. A buggy synchronous hook can block pushes/merges; non-cluster-safe storage can yield inconsistent behavior across nodes.

### 2.3. Not Two Packaging Formats for the Same Code

| Dimension | Forge | Data Center |
| --- | --- | --- |
| Common languages/toolchains | JavaScript/TypeScript, React/UI Kit | Java, Maven, Atlassian SDK |
| Descriptor file | `manifest.yml` | `atlassian-plugin.xml` |
| Installable unit | Forge app into Cloud workspace | Plugin JAR into DC instance |
| Server JS runtime | Forge functions/remote | Not the standard Java plugin model |
| Java runtime | Cannot install Java components directly into Cloud server | Java components use product APIs |
| Restart/deploy lifecycle | Forge deploy via CLI/console | Plugin enable/disable/upgrade; governed by UPM/plugin lifecycle |
| Storage options | Forge storage, remote DB per architecture | Active Objects, plugin settings, service DB per supported APIs |
| Permission model | Manifest scopes, consent/upgrades | Plugin permissions + product permissions, server config |
| Infrastructure tasks | Minimal server ops, subject to limits/egress/costs | Managing JVM, cluster, memory, disk, upgrades |

**Never port `atlassian-plugin.xml` to Forge** or run `forge deploy` expecting to install a Java JAR into Data Center. Supporting both products requires **two separate adapters/implementations** or an external service with distinct integration layers.

## 3. Common Bitbucket Cloud Forge Extension Points

### 3.1. What Is a Module?

In Forge, a **module** defines where an app integrates into the product. Bitbucket Cloud modules currently documented by Atlassian include:

| Module group | Examples | Use case |
| --- | --- | --- |
| Repository code overview | `bitbucket:repoCodeOverviewCard`, overview panels/actions | Display health, repo info, or tools on Source |
| Repository menu/page | `bitbucket:repoMainMenuPage` | Add an app page to repository navigation |
| Repository settings | `bitbucket:repoSettingsMenuPage` | Configure app settings per repository for authorized users |
| Workspace pages/settings | `bitbucket:workspaceGlobalPage`, workspace settings page | Workspace-level overview or app settings |
| Pull request sidebar | `bitbucket:repoPullRequestCard` | Display info inside the PR sidebar |
| Pull request action/panel | PR actions, overview panels | Open dialogs or extend PR UI |
| Policy/integration | Custom merge checks, deployment checks | Extend check rules where modules/plans allow |
| Pipelines | Dynamic Pipelines provider | Customize pipeline configs via supported hooks |
| Events | `trigger` for Bitbucket events | React to push/PR/deployment events |

This list is representative; **not** every module shares the same permissions or GA status. Some Forge modules may be in beta, plan-gated, or have evolving APIs. Choose modules by **the exact page, event, and capability required**, then check the corresponding reference.

### 3.2. PR Card Example

The `bitbucket:repoPullRequestCard` module adds a card to the **right sidebar of a pull request page**. It can show:

- Results of ticket/issue linkage checks.
- App-generated review checklists.
- Risk summaries derived from PR metadata.
- Links to internal reports or workflows.

However, displaying a card **does not block PR merging**. To enforce merge policies, use **supported custom merge checks** or built-in merge checks as needed.

### 3.3. Repository Page and Visibility Permissions

The `bitbucket:repoMainMenuPage` module adds an entry under **Apps** in the repository sidebar and renders a dedicated page. Per documentation, this menu item appears only to **members of the workspace** owning the repository. That does not mean the app's data layer may bypass repository permissions.

**Distinguish three questions:**

1. Is the app installed in the workspace?
2. Can the user see the menu/module?
3. Does the user have permission to read the repository/PR data the app queries?

An app must enforce proper authorization logic rather than relying solely on menu visibility.

### 3.4. Event Triggers Are Not Hand-Rolled Webhooks

Forge can subscribe to Bitbucket events such as:

~~~text
avi:bitbucket:push:repository
avi:bitbucket:created:pullrequest
avi:bitbucket:updated:pullrequest
avi:bitbucket:fulfilled:pullrequest
avi:bitbucket:created:build-status
avi:bitbucket:completed:deployment
~~~

Atlassian documents event groups across **Repositories, Pull requests, and Deployments**. Apps need matching scopes for event payloads—such as `read:pullrequest:bitbucket` for PR created events, or `read:pipeline:bitbucket` for supported deployment events.

**Never assume exactly-once or zero-latency event delivery.** Atlassian notes events can experience significant delays in rare cases; for critical side effects, rely on timestamps, IDs, idempotency checks, and fetching current state before updating external systems.

## 4. A Minimal Forge App for Bitbucket Cloud

### 4.1. Tooling Setup

Per **Getting started with Forge** and **Build a Bitbucket hello world app**:

- An Atlassian account permitted to use the Forge CLI.
- A **Node.js LTS version supported by the Forge CLI** (verify current docs).
- `@forge/cli` installed via npm and authenticated via a supported mechanism.
- A **shared team workspace** on Bitbucket Cloud; the tutorial explicitly notes Forge apps **cannot be installed into personal workspaces**.
- Permission to install apps into a test workspace.
- A sandbox repository to view the card—never a production workspace.

Reference commands on an authorized development machine:

~~~bash
node --version
npm install -g @forge/cli
forge --version
forge login

# Scaffold a project from an official Bitbucket UI Kit template:
forge create --template bitbucket-repository-code-overview-card-ui-kit

# Change into the Forge project folder generated by the CLI.
cd hello-world-app

# Validate manifest and code, then deploy to development:
forge lint
forge deploy

# Install the deployed app into a test workspace:
forge install
~~~

During `forge create`, the CLI prompts for an app name; your actual directory may differ from `hello-world-app`. During `forge install`, choose **Bitbucket**, enter the test workspace URL, review permissions, and confirm. **Forge deploy differs from Forge install**: deploy pushes code to a Forge environment; install links a deployed app to a workspace.

**Do not run these commands on a Data Center server** expecting to install a plugin; this is a Cloud workflow. Never run `forge install` against a production workspace without owner approval.

### 4.2. Forge Project Structure

The UI Kit template typically creates:

~~~text
hello-world-app/
├── manifest.yml
├── package.json
├── package-lock.json
├── README.md
└── src/
    ├── frontend/
    │   └── index.jsx
    ├── index.js
    └── resolvers/
        └── index.js
~~~

File roles:

| File | Role |
| --- | --- |
| `manifest.yml` | App ID, modules, resources, resolvers, and permissions |
| `package.json` | App dependencies and build scripts |
| `package-lock.json` | Pins dependency versions for builds |
| `src/frontend/index.jsx` | UI Kit card interface |
| `src/index.js` | Handler/resolver export entrypoint per template |
| `src/resolvers/index.js` | Backend handler logic, calling APIs when authorized |

### 4.3. Template-Based `manifest.yml` Example

An **abbreviated** example based on the official Bitbucket Forge manifest structure:

~~~yaml
modules:
  bitbucket:repoCodeOverviewCard:
    - key: repository-health-card
      resource: main
      resolver:
        function: resolver
      render: native
      title: Repository health demo

  function:
    - key: resolver
      handler: index.handler

resources:
  - key: main
    path: src/frontend/index.jsx

permissions:
  scopes: []

app:
  id: "<APP_ID_GENERATED_BY_FORGE>"
~~~

Explanation:

- `bitbucket:repoCodeOverviewCard`: places the card in the repository Source/overview area.
- `key`: module identifier inside the app.
- `resource`: references frontend `src/frontend/index.jsx`.
- `resolver.function` and `modules.function`: connects UI to the backend handler.
- `render: native`: uses UI Kit native rendering.
- `permissions.scopes: []`: demo app **calls no OAuth-scoped APIs**; adding PR or repo API reads requires declaring exact scopes.
- `app.id`: **keep the value generated by the Forge CLI**; never fabricate or deploy a literal placeholder.

This is an **educational manifest outline**, not a drop-in replacement for the CLI-generated template. In live usage, keep `handler` and frontend/resolver code aligned; editing the manifest without matching handler code can prevent rendering.

### 4.4. Installing, Viewing, Updating, and Uninstalling

Per the tutorial:

1. Run `forge deploy` inside the app project.
2. Run `forge install` against a **shared team workspace**.
3. Open **Workspace settings → Installed apps** and check Forge apps.
4. Open a test repository → Source; the card appears in the repository details area.
5. Edit UI code and test via `forge deploy` or `forge tunnel` in development.
6. After testing, promote stable builds to Forge staging/production per process.
7. To remove the test app, run `forge uninstall` or use the app management UI.

Forge has **development, staging, and production** environments for *the app*. These **are not** the Test/Staging/Production deployment environments in `bitbucket-pipelines.yml`. Never confuse `forge deploy -e production` with deploying your company's application code to production.

### 4.5. Adding Permissions to Call Bitbucket APIs

When reading pull requests, commits, or repositories:

- Identify exact endpoints in the Bitbucket Cloud REST API docs.
- Check required OAuth scopes, e.g., `read:pullrequest:bitbucket` for PR reads, `read:repository:bitbucket` for matching repository reads.
- Declare scopes in `manifest.yml` under `permissions.scopes`.
- Use the Forge API/authentication client per docs, typically requesting **asApp** or **asUser** depending on purpose.
- Deploy and update the app installation/consent whenever requested scopes change.
- Verify both the user and app have required permissions; scopes **never override** resource policies.

Illustrative scope addition **only**—verify against API docs before use:

~~~yaml
permissions:
  scopes:
    - read:repository:bitbucket
    - read:pullrequest:bitbucket
~~~

**Never copy broad `write`/`admin` scopes** just to read PR info. Never store developer PATs/tokens in frontend JS or unprotected storage.

## 5. Forge Backends, Storage, Events, and Remotes

### 5.1. Forge Functions and Resolvers

Forge Functions run server-side logic; resolvers bridge UI Kit/Custom UI to the backend. Typical scenario:

- User opens a PR card.
- Frontend invokes the defined resolver.
- Resolver validates context/permissions and calls Bitbucket APIs with appropriate scopes.
- Backend returns minimal data to the card.
- UI displays results without ever receiving backend secrets.

Never trust user-supplied frontend inputs (repository ID, workspace, user ID) as authorization proof; validate execution context and check real permissions.

### 5.2. Forge Storage and Sensitive Data

Forge offers storage APIs for app state, or remote backends when external integrations are required. Still:

- **Never treat app storage as a public database** open to everyone.
- Classify data before storing: PR metadata, user identities, custom configs, secrets.
- Store minimum necessary data, set retention limits, and purge on uninstall per policy.
- Follow privacy policies and Atlassian security guidance when storing personal/identifying info.
- Never store tokens indefinitely just because storage exists.
- If using Forge Remote, assess egress, storage regions, auth, DPAs, and operational ownership.

### 5.3. Events vs. External Webhooks

If an app must react to pushes/PRs internally, **Forge trigger events** fit existing modules. If you simply need to forward events to external CI or chat tools, a **Bitbucket webhook** may be simpler and sufficient.

| Need | Forge event | Webhook |
| --- | --- | --- |
| App processes push/PR and updates internal UI | Good fit | Does not create UI |
| Forward events to an external service | Possible via Forge/Remote | Usually leaner |
| Self-managed HTTP endpoint | Not necessarily needed | Requires secure receiving endpoint |
| Scope/consent management | Via manifest/installation | Via webhook config and resource permissions |
| Duplicate/delayed event handling | Still must be handled | Also must be handled |

**A webhook is not a plugin.** A webhook is strictly an event delivery channel; the receiving service holds the logic. Likewise, calling a REST API from Pipelines does not turn a pipeline into a Forge app.

## 6. How Is a Bitbucket Data Center Plugin Built?

### 6.1. Tooling and Structure

For Data Center, Atlassian documents using the **Atlassian Plugin SDK**. Basic layout:

~~~text
bitbucket-approval-plugin/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/bitbucket/
        │       └── EnforceApprovalsMergeCheck.java
        └── resources/
            └── atlassian-plugin.xml
~~~

Before developing, check:

- Exact Bitbucket Data Center version in deployment.
- Java/JDK and Atlassian SDK/Maven versions supported by that release.
- Whether the plugin API/extension points remain compatible in the target version.
- Availability of a dedicated **test instance** or test cluster.
- Whether built-in rules or REST API/webhooks already solve the need.

Never drop an unvetted JAR onto production Bitbucket just to "see if it works."

### 6.2. Typical Atlassian SDK Commands

~~~bash
# On a dev machine with Atlassian Plugin SDK installed:
atlas-create-bitbucket-plugin

# Inside the newly generated plugin folder:
atlas-create-bitbucket-plugin-module

# Launch a local Bitbucket test instance with the plugin when supported by SDK/version:
atlas-run

# Build the artifact for review/deployment:
atlas-package
~~~

Depending on SDK and product version, tune `pom.xml`, dependencies, JVM settings, and database config. `atlas-run` spins up a local test/dev instance—it is **not** equivalent to Cloud's `forge tunnel` and never deploys to production clusters.

### 6.3. `atlassian-plugin.xml` Is the Server Plugin Manifest

Example defining a **repository merge check** in Data Center:

~~~xml
<atlassian-plugin key="com.example.bitbucket.approvalcheck"
                 name="Approval Check" plugins-version="2">
    <plugin-info>
        <description>Demo policy for a test instance</description>
        <version>1.0.0</version>
        <vendor name="Example Team" url="https://example.invalid"/>
    </plugin-info>

    <repository-merge-check
        key="enforce-approvals"
        name="Enforce Approvals"
        class="com.example.bitbucket.EnforceApprovalsMergeCheck">
        <description>Require approvals before merge</description>
        <scopes>
            <scope>repository</scope>
            <scope>project</scope>
        </scopes>
    </repository-merge-check>
</atlassian-plugin>
~~~

This XML **illustrates plugin module structure**, not a standalone installable package: you must provide the Java class implementing `RepositoryMergeCheck`, compatible dependencies/APIs, and build the artifact. For real features, consult the schema/module reference for your Data Center version.

The official **Repository Hooks and Merge Checks Guide** registers merge checks via `<repository-merge-check>` so they appear under Merge checks in project/repository settings.

### 6.4. What Does the Java Logic Do?

A Data Center repository merge check typically:

1. Is invoked when a PR merge is requested.
2. Receives `PullRequestMergeHookRequest` and context.
3. Reads approved reviewer counts via APIs and settings.
4. Returns **accepted** when criteria are met.
5. Returns **rejected** with a clear message when unmet.

**Pseudocode** example (not a standalone compilable Java class):

~~~java
public RepositoryHookResult preUpdate(
    PreRepositoryHookContext context,
    PullRequestMergeHookRequest request
) {
    int approvals = countApprovedReviewers(request.getPullRequest());
    int required = context.getSettings().getInt("approvals", 2);

    if (approvals < required) {
        return RepositoryHookResult.rejected(
            "Approval policy",
            "Not enough approved reviewers"
        );
    }
    return RepositoryHookResult.accepted();
}
~~~

`countApprovedReviewers` is purely pseudocode; implement it using the real Java APIs and data models for your Bitbucket version. Never copy into production without building and testing.

### 6.5. Repository Hooks in Data Center

Beyond merge checks, Data Center provides:

- `PreRepositoryHook`: inspects and can **veto** ref updates per policy.
- `RepositoryMergeCheck`: specialized hook for **PR merges**.
- `PostRepositoryHook`: runs logic after refs update per lifecycle.

A Data Center merge check **does not automatically stop** someone with push rights from merging locally and pushing the merged commit, unless branch permissions block that push path. Combine Git branch restrictions, repository hooks, and proper permissions.

Forge offers a custom merge check module on Cloud, but **do not equate it** with Java `RepositoryMergeCheck`: event shapes, execution semantics, permissions, timeouts, enforcement, and plan support must be checked separately.

## 7. Clustering and Operations: The Deepest Difference in Data Center

### 7.1. Data Center Plugins Must Be Cluster-Safe

Bitbucket Data Center can run across **multiple nodes/JVMs**. Each node runs its own plugin runtime; never assume:

- A `static Map` in JVM memory shares state across all nodes.
- A file written in node A's local home is visible on node B.
- Schedulers on two nodes will not fire the same task concurrently.
- Local caches invalidate automatically when config changes.
- Side-effecting actions run only once without coordination.

Atlassian's Data Center compatibility documentation highlights:

- **Clustering:** separate local vs. shared state and handle concurrency.
- **Mirroring:** upstream plugins do not automatically install onto mirrors; preserve Git/mirror consistency.
- **Disaster recovery:** restored databases and filesystems may briefly be out of sync; plugins must tolerate this.
- **Shared home:** use official APIs and rules; never hardcode paths.

### 7.2. Unsafe State-Storage Anti-Pattern

~~~java
// ILLUSTRATION ONLY: wrong if used as cluster-wide shared state.
static Map<String, Boolean> approvedPullRequests = new HashMap<>();
~~~

If node A updates the map, node B knows nothing about it, causing merge checks to behave differently depending on which node the load balancer routes a request to.

Designs should rely on Atlassian-supported cluster-safe storage/APIs, transactions, cache invalidation, idempotency, and proper plugin schedulers. In Data Center, **multi-node testing** matters far more than seeing a plugin work on a single local test instance.

### 7.3. Operational Differences

| Task | Forge Cloud app | Data Center plugin |
| --- | --- | --- |
| Code distribution | Forge deploy/release, app installation | Build JAR, install/upgrade via UPM/Marketplace |
| Performance monitoring | Forge logs/metrics, resource quotas, external backends | JVM heap/threads/GC, plugin logs, DB/caches, node health |
| API compatibility | Forge platform/Bitbucket Cloud updates | Bitbucket DC version, Java API, plugin SDK, cluster |
| Storage | Forge storage/remote | DB, plugin settings, Active Objects/shared home |
| Backup/recovery | Per Forge service and remote data stores | Instance, DB, shared home, plugin settings backups |
| Incident response | Disable/redeploy/uninstall app and check backend | Disable plugin, roll back JAR/version, inspect cluster nodes |
| User governance | Workspace/app permissions | Project/repo/instance permissions |
| Deployment authority | Developer/app owner + workspace admin | Instance admin / change manager |

A faulty Data Center plugin can destabilize the entire Bitbucket instance. A faulty Forge app is more isolated by cloud/serverless boundaries, though misconfigured broad scopes, external webhooks, or remote backends can still leak data.

## 8. Security: Never Confuse Permission Scopes with Business Authorization

### 8.1. Forge: Scopes and Consent

Forge's `manifest.yml` declares `permissions.scopes`. Principles:

1. Declare only scopes genuinely required by APIs and events.
2. Separate metadata-reading apps from apps modifying repositories, PRs, or build statuses.
3. Check whether **asApp** or **asUser** is needed; they carry distinct permission semantics.
4. Validate workspace/repo context; never blindly trust IDs passed from frontend requests.
5. Never expose backend secrets/tokens to Custom UI/frontends.
6. Expect admin/user approval when installing or expanding scopes.
7. Audit policy edits, installations, and high-risk accesses.

**Minimum scopes do not automatically enforce business policies.** For example, an app granted repository read scope must not display private data from repo A to arbitrary members of repo B. Enforce viewer permissions and safe response shaping.

### 8.2. Data Center: Plugins Run Inside the Server Trust Boundary

For Data Center:

- Java plugins can invoke Java services per APIs and runtime rules.
- Enforce **authorization at endpoints** (REST/servlets), not merely by hiding UI menus.
- Never use raw DB queries or elevated service privileges to bypass project/repository ACLs.
- Protect against CSRF/XSS/SSRF per framework and CSP guidance.
- Never log tokens, passwords, keys, or sensitive source code.
- Audit JAR dependencies/CVEs and plugin supply chains.
- Isolate service accounts and secrets; never hardcode them in `atlassian-plugin.xml`.

A malicious or flawed JAR compromises the server itself, making plugin code review, signing, and upgrade hygiene central to Data Center governance.

### 8.3. Forge Remote Requires Outbound Data Review

Forge reduces app infrastructure management, yet **does not guarantee data stays inside Atlassian** if developers enable Forge Remote/egress. Before connecting a backend:

- Restrict permitted hostnames/remotes/egress.
- Assess which data classes and privileges leave Atlassian.
- Verify data residency, retention, DPAs, and incident reporting.
- Use proper app tokens and remote request verification; never trust client-supplied identities.
- Maintain a kill switch to revoke/uninstall/disable the integration if the vendor loses trust.

### 8.4. Security Governance Matrix

| Risk | Forge Cloud | Data Center plugin |
| --- | --- | --- |
| Over-broad permissions | OAuth scopes, app install, asApp/asUser | Java/service access, permission checks |
| Unreviewed code | Manifest/handlers/dependencies | JAR/Java code, plugin descriptor/dependencies |
| Secret exposure | Forge env vars, remote, logs | JVM config, DB, logs, filesystem |
| Unauthorized data access | Resolver/context auth | REST resource/service/permission auth |
| Duplicate events | Forge event idempotency/timestamps | Event listener/hook idempotency |
| Outages | Function errors, API shifts, quotas | Node/cluster JVM, hooks, DB/caches |
| Upgrades | App deploy, scope consent | UPM upgrade, compatibility, rollback |
| External integrations | Egress/remote policies | Firewalls/proxies/network service accounts |

## 9. Same Problem, Two Implementations

### 9.1. Scenario: Quality Info Directly on PRs

The team wants to show:

- Is the PR linked to an issue?
- What is the latest commit's build status?
- Did static checks meet standards?
- Which reports should reviewers open?

**On Cloud Forge:**

1. Select `bitbucket:repoPullRequestCard` or a PR overview panel.
2. Declare modules, frontend, resolver, and needed PR/build read scopes.
3. On UI load, the resolver fetches metadata via Bitbucket Cloud APIs after verifying permissions.
4. Return risk summary and report links.
5. To enforce merge gates, evaluate **Forge custom merge checks** and plan/settings first—never assume a UI card blocks merges.

**On Data Center:**

1. Identify client-side extension points/PR panels supported in your version.
2. Build a Java plugin with UI modules and a backend service.
3. To block merges, register `repository-merge-check` in `atlassian-plugin.xml`.
4. Verify product permissions and cluster compatibility.
5. Install on a test instance, run PR merge tests, and inspect logs.

### 9.2. Comparing Control Points

| Task | Cloud Forge | Data Center plugin |
| --- | --- | --- |
| Display PR metadata | Forge PR card/panel | DC UI extension/PR panel |
| Fetch builds/commits | Bitbucket Cloud REST API, scopes | DC Java/REST API, permission context |
| Enforce merge policy | Forge custom merge check if supported and enforced | Java `RepositoryMergeCheck` + branch permissions |
| Installation scope | Bitbucket workspace | Data Center instance |
| Logging/debugging | Forge logs/tunnel/console | Bitbucket server/plugin logs/SDK |
| Pre-release testing | Cloud sandbox workspace | DC test/staging cluster |
| Private data storage | Forge storage/remote | Plugin storage/DB/shared home |

### 9.3. Scenario: Alerting When Pipelines Fail

If the goal is merely sending notifications to chat/incident tools on build failure:

- **Webhooks/REST APIs** are usually simpler than building a full app/plugin.
- On Cloud, use Forge event triggers if stateful workflows and embedded UI are needed.
- On Data Center, use server webhooks or event/plugins when business rules demand it.
- Never write a Java plugin just to send an HTTP POST if built-in webhooks already work.

### 9.4. Scenario: Pre-Push Blocking Policy

Data Center offers `PreRepositoryHook` to inspect Git ref updates before accepting them. Never assume Cloud Forge provides an equivalent **Java pre-receive hook** or lets arbitrary server code intercept Git pushes on Atlassian servers.

On Cloud, examine branch restrictions, push permissions, and the actual Forge modules/policies Atlassian supports. When a specific extension point does not exist, adapt the workflow design rather than forcing Data Center patterns onto Cloud.

## 10. When Are REST APIs and Webhooks Enough?

### 10.1. Questions to Pick the Lightest Approach

Before building an app:

1. Does the feature already exist natively in Bitbucket or Pipelines?
2. Do you only need to **read/write data externally** via the REST API?
3. Do you only need to **receive events** via webhooks?
4. Do you genuinely need **new UI inside Bitbucket**?
5. Do you need enforced **custom merge/deployment policies**?
6. Do you need **Java server internals** on Data Center?
7. Are external backends, internal data, or clustering involved?
8. Who owns ongoing maintenance of the app/plugin after launch?

| Need | Reasonable starting point |
| --- | --- |
| Daily repository/PR report | API + scheduled automation |
| Sync PR events to ticketing system | Webhook + receiving service |
| Repo CI testing/building/deploying | Bitbucket Pipelines |
| Add a reviewer helper card on Cloud | Forge app |
| Create a custom UI page in Cloud workspace | Forge modules |
| Create server merge check or hook on Data Center | Data Center Java plugin |
| Large multi-product integration | API/webhook/integration backend; Forge/Java adapters for UI/hooks |
| Deep execution inside a DC instance | Data Center plugin with safety/cluster review |

**"Plugin" is not a catch-all label** for every webhook, workflow, shell script, or REST API client. Accurate classification avoids unnecessary implementation effort, permissions, and maintenance overhead.

## 11. Connect Cloud Is a Third Model, Not a Data Center Plugin

### 11.1. Connect Uses a JSON Descriptor, Not a Java Plugin Descriptor

Classic Bitbucket Cloud Connect uses a **JSON descriptor** (with `baseUrl`, modules, scopes/lifecycle) and a vendor-managed HTTP backend. It uses Connect auth such as JWT in supported flows.

Comparison:

| Aspect | Forge Cloud | Connect Cloud (legacy) | Data Center plugin |
| --- | --- | --- | --- |
| App descriptor | `manifest.yml` | JSON descriptor | `atlassian-plugin.xml` |
| Code location | Forge platform/Remote | Remote HTTP backend | Bitbucket DC server JVM |
| API auth | OAuth scopes/Forge APIs | Connect JWT/OAuth per integration | Product Java services, user auth, REST |
| Path for new apps | **Preferred** | **Blocked from registering/installing new apps since Feb 2, 2026** | Suitable when product is Data Center |
| Deployment | Forge CLI | Remote deployment/vendor process | JAR/UPM |
| Data Center compatible? | Cannot install on DC | Not a DC plugin | Yes, when compatible |

### 11.2. Published Transition Milestones

Based on Atlassian's notices for Bitbucket Cloud:

- **Feb 2, 2026:** new **Connect apps** can no longer be registered/installed in workspaces.
- **April 2026:** period announced where updates to Connect apps move to Forge, aside from migration adjustments per guidance.
- **Jan 31, 2027:** **end of Connect support on Bitbucket Cloud**, announced by Atlassian on Oct 16, 2026.
- **Post-EOS:** previously installed Connect apps may keep running temporarily; neither immediate shutdown nor indefinite uptime is promised. Incompatibility and unpatched risks increase over time.

Teams holding legacy Connect apps must inventory them and plan **Connect → Forge** migrations, **not** Connect → Data Center plugin.

### 11.3. Connect → Forge Migration Is Not Just Renaming a File

You cannot treat `manifest.yml` as an automatic rename of a Connect JSON descriptor. Evaluate:

1. Whether equivalent modules exist on Forge.
2. How legacy scopes map to Forge granular scopes.
3. How backends using remote/JWT transition authentication.
4. How user/repo/app properties and databases migrate.
5. Which workspaces hold installations and who owns the app.
6. Whether UI Kit/Custom UI meets legacy UX needs.
7. Which vendor/internal team owns upgrades and user communication.
8. Whether fallback/rollback/migration reporting exists.

Atlassian documents adding `forgeAppLink`/`forgeAppId` in Connect descriptors to associate them with equivalent Forge apps; **automatic full data/installation migration** must not be assumed solely from that link.

## 12. Can One Product Run on Both Cloud and Data Center?

### 12.1. Shared-Core Adapter Pattern

If a company operates both Bitbucket variants, separate concerns:

~~~text
Business policy:
  - branch name checks
  - review normalization
  - quality report generation
             |
             +------------------+
             |                  |
      Forge Cloud adapter    Data Center adapter
      manifest + JS          plugin.xml + Java
             |                  |
     Cloud APIs/events      DC Java/REST APIs
             |                  |
             +-------> Shared service <------+
                       (if needed)
~~~

Business rules can stay consistent **at the requirements level**, while integration code, permission metadata, runtime, events, and deployment must be implemented independently.

### 12.2. Differences Making Migration Hard

- Cloud workspaces differ from Data Center project/repository and instance structures.
- REST API paths, schemas, and auth differ.
- Forge modules do not map 1:1 with Data Center plugin modules.
- DC Java hooks run synchronously in the Git receive path; Cloud has different APIs/events/policies.
- User, group, and permission models differ.
- DC plugins use Active Objects/shared home with their own schema migrations; Forge storage differs.
- You cannot upload a plugin JAR to Cloud or run a Forge app as a JAR.
- Cloud has rate limits/platform quotas/egress; Data Center has CPU/JVM/DB/cluster capacity.
- Marketplace licensing and compatibility rules differ.

**Strategy:** map capabilities by use case and check each extension point individually rather than translating module names mechanically.

### 12.3. Technical Decision Table

| Criterion | Use Forge | Use Data Center plugin | Use API/webhook |
| --- | --- | --- | --- |
| Bitbucket Cloud | Yes | No | Yes |
| Bitbucket Data Center | Cannot install on DC | Yes | Yes |
| Need UI embedded in Bitbucket | Fits when modules exist | Fits per DC extension points | Usually no |
| Need server-side Java hook | No | Yes | Does not replace sync hooks |
| Need UI-free event reactions | Possible | Possible | Usually sufficient |
| Manage server plugin runtime | No | Yes | External backend if used |
| Distribute via Marketplace | Forge distribution | Data Center distribution | Not needed |
| Strict data-location control | Evaluate Forge/Remote/Atlassian | Manage DC infrastructure | Choose where service runs |
| Operational complexity | Forge scopes, limits, console | JVM, upgrades, cluster safety | Endpoints, tokens, retries |
| Installation authority | Workspace/appropriate admin | Instance admin | User authorized for webhooks/tokens |

## 13. Testing and Security Checklist Before Releasing Extensions

### 13.1. For Forge Cloud

- [ ] Sandbox workspace is a shared team workspace, not a personal workspace.
- [ ] Selected Forge module matches exact UI page/card/action/event needed.
- [ ] `manifest.yml` uses CLI-generated app ID, accurate resolvers, resources, and scopes.
- [ ] App omits Write/Admin scopes when Read suffices.
- [ ] Installation approved on the right workspace.
- [ ] Context/user/repo permissions verified—never rely on hiding UI menus for security.
- [ ] API failures/rate limits and delayed/duplicate events handled.
- [ ] Secrets kept out of frontends, logs, PRs, and webhook URLs.
- [ ] Data retention, privacy, and egress addressed if using remote backends.
- [ ] Tested `forge deploy`/`forge install`, logs, and uninstall/upgrade flows.
- [ ] Clear owner and promotion flow across Forge development → staging → production.

### 13.2. For Data Center Plugins

- [ ] Plugin compatible with the deployed **Bitbucket Data Center version**.
- [ ] JDK, Maven, Atlassian SDK, and plugin dependencies verified.
- [ ] `atlassian-plugin.xml` registers exact module/key/class.
- [ ] Java classes and hooks enforce per-resource authorization.
- [ ] Plugin never stores shared state solely in JVM memory.
- [ ] Multi-node tested when running in a cluster.
- [ ] Evaluated shared home, database/Active Objects, and cache invalidation.
- [ ] Plugin hooks do not significantly degrade Git push/PR merge latency.
- [ ] Backup, JAR/version rollback, and plugin disable plans documented.
- [ ] Artifact and dependencies reviewed/scanned.
- [ ] Instance admin/operations owner approved installation.
- [ ] Never test-install brand-new plugins directly in production.

## 14. Practice Exercise A — Choosing Architecture for a Requirement

### Context

A team operates two environments:

~~~text
A. Bitbucket Cloud: https://bitbucket.org/team-platform
   - 35 repositories
   - needs a checklist displayed inside PRs
   - has no access to install software on Atlassian servers

B. Bitbucket Data Center: https://bitbucket.internal.example
   - 3-node cluster
   - needs to block PR merges when approvals are missing
   - Platform team administers JVMs and plugin installations
~~~

### Tasks

1. Select the extension model for A and B.
2. For A, identify which Forge module fits **displaying** a checklist without claiming it blocks merges.
3. For B, identify which Java plugin module fits **blocking** merges.
4. Name at least one alternative using built-in merge checks before writing custom code.
5. Propose permissions, approvers, test environments, and logs.
6. Explain why the plugin JAR from B cannot be copied to A.
7. Explain the cluster risk in B if approval state is stored in a static map.

### Hints

- A: Forge `bitbucket:repoPullRequestCard` or a PR overview panel.
- B: Data Center Java `RepositoryMergeCheck` registered via `atlassian-plugin.xml`.
- If built-in merge checks/branch permissions satisfy the requirement, prefer built-in features.
- Check API/version/plan eligibility before real implementation.

## 15. Practice Exercise B — Reading and Analyzing a Forge Manifest

Given a sample manifest:

~~~yaml
modules:
  bitbucket:repoPullRequestCard:
    - key: review-hints
      resource: main
      resolver:
        function: resolver
      render: native
      title: Review hints

  function:
    - key: resolver
      handler: index.handler

resources:
  - key: main
    path: src/frontend/index.jsx

permissions:
  scopes:
    - read:pullrequest:bitbucket

app:
  id: "<APP_ID_FROM_FORGE_CLI>"
~~~

### Requirements

1. Identify where the module renders.
2. Distinguish the frontend resource from the resolver function.
3. Explain the role of `permissions.scopes`.
4. Which field must be generated by the Forge CLI and never fabricated?
5. If the app needs to read repository details via API, which additional scope must be checked?
6. If the app wants to edit PRs, why shouldn't Write be added without business approval?
7. State the workspace prerequisite when installing into Bitbucket Cloud.
8. When the app expands permissions, who must review the new scopes?
9. Outline a read-only test plan on a sandbox workspace.
10. List data that must never leave the resolver to the frontend.

**Passing criteria:** Learners understand a Forge manifest defines Cloud modules/permissions—**not** a Data Center plugin descriptor or Pipelines YAML.

## 16. Practice Exercise C — Reading a Data Center Descriptor and Assessing Clustering

Given an illustrative XML module:

~~~xml
<repository-merge-check
    key="approval-policy"
    name="Approval policy"
    class="com.example.bitbucket.ApprovalPolicyCheck">
    <description>Evaluate pull request approvals</description>
    <scopes>
        <scope>repository</scope>
        <scope>project</scope>
    </scopes>
</repository-merge-check>
~~~

### Tasks

1. Which Java class must Bitbucket Data Center load?
2. At which levels is the module configured per `scopes`?
3. Why must the Java class conform to the `RepositoryMergeCheck` API?
4. What happens if only the XML is added without compiling/packaging the class?
5. Why can hooks affect Git merge latency?
6. If the plugin tracks approval state in a static map, why can a 3-node cluster become inconsistent?
7. Propose how to test before installing into production.
8. Who approves and installs plugins on the instance?
9. What is the rollback plan if the plugin unexpectedly blocks all merges?
10. Write a short note contrasting this XML against a Forge `manifest.yml`.

### Key Answers

- The Java class must exist inside the JAR and implement the Java API's interface/behavior.
- Java hooks run inside the Data Center runtime and directly affect PR merge execution.
- Shared state must use cluster-safe mechanisms rather than per-JVM memory.
- Test against production-equivalent versions and clusters, verifying enable/disable/upgrade and rollback.

## 17. Evaluation Scenarios and Common Pitfalls

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `forge install` fails on personal workspace | Bitbucket Forge requires shared workspaces per docs | Create/join a shared team workspace |
| Forge app missing from repository | Installed in wrong workspace, module doesn't render on that page, or lacks permissions | Check Installed apps, manifest, and module placement |
| `forge deploy` succeeds yet app not visible | Forgot `forge install` or context/version mismatch | Separate deploy vs. install; check environment |
| Blank Forge UI or resolver failure | Wrong handler/resource or runtime error | Check manifest, Forge logs, and tunnel |
| Forge API returns 401/403 | Missing scopes, consent, context, or resource permissions | Check API scopes and authorization |
| Events missing or delayed | Not subscribed, missing scope, delivery lag | Check event module, timestamps, logs/idempotency |
| App leaks private repo data | Trusted workspace membership or frontend IDs blindly | Enforce user/repo permissions and data minimization |
| Data Center JAR fails to load | Bad descriptor, missing Java class/dependency, version mismatch | Check plugin diagnostics and product compatibility |
| Data Center plugin blocks all PRs | Faulty merge check logic or overly strict default | Disable on test/recover per runbook, fix policy |
| Plugin works on node A, fails on node B | Non-cluster-safe state/cache/local paths | Test multi-node, shared storage, and cache invalidation |
| Plugin slows down pushes | Sync hook calling slow external service | Add timeouts, limit I/O, move work async |
| Plugin upgrade breaks instance | DC Java API break or DB migration issue | Test version/upgrade path; roll back from backup |
| New Connect app blocked on Cloud | New Connect registrations/installs ended | Choose Forge; review migration guidance |
| Old Connect app still runs past EOS | End of support doesn't stop apps instantly | Plan Forge migration and check vendor |
| Ran `forge deploy` to install JAR on DC | Confused product/runtime | Use Atlassian SDK/JAR/UPM |
| Ran `atlas-package` to deploy Cloud app | Confused Data Center plugin with Forge app | Build Forge manifest/modules for Cloud |
| Webhook processes duplicate events | Not idempotent | Use dedup keys, check timestamps and live state |

### Quick Diagnostic Flowchart

~~~text
Extension not working?
├── Bitbucket Cloud or Data Center?
│   ├── Cloud
│   │   ├── Forge or legacy Connect?
│   │   ├── Deployed + installed to right workspace?
│   │   ├── Right UI/event module?
│   │   ├── Scopes/consent + repo permissions?
│   │   └── Forge logs / events / remote egress?
│   └── Data Center
│       ├── JAR/plugin installed + enabled?
│       ├── Product version/Java API compatible?
│       ├── atlassian-plugin.xml + class/handler right?
│       ├── User permissions / hook policy?
│       └── Cluster nodes + DB/cache/logs consistent?
└── Only need API/webhooks? → Re-evaluate whether an app/plugin is needed.
~~~

## 18. Self-Check Questions

1. Why can't Bitbucket Cloud install Data Center Java plugins directly?
2. What is the difference between Forge `manifest.yml` and `atlassian-plugin.xml`?
3. How do `forge deploy` and `forge install` differ?
4. At what level do Forge apps install in Bitbucket Cloud per the official tutorial?
5. Does Bitbucket Forge support personal workspaces per the hello world guide?
6. Which Forge module displays a card in the PR sidebar?
7. Which module adds a page to repository navigation?
8. How do Forge Functions, UI Kit, and Custom UI differ in roles?
9. Why does declaring `read:repository:bitbucket` not automatically let an app show private code from any repo to everyone?
10. When should Forge Remote be used, and what egress/data checks are needed?
11. Can Bitbucket Cloud events be delayed, and how should apps handle that?
12. Which language and build tool are standard for Data Center plugins?
13. Which tool generates a Bitbucket Data Center plugin skeleton?
14. What is `RepositoryMergeCheck` used for?
15. Why doesn't a Data Center merge check replace branch restrictions against local merges + pushes?
16. Why is a `static Map` risky across a multi-JVM cluster?
17. What is the difference between a webhook and a plugin/app?
18. When you only need to push PR events to an external service, is Forge always necessary?
19. Is Connect a Cloud or Data Center model?
20. What does the February 2, 2026 milestone mean for new Connect apps?
21. What did Atlassian announce for January 31, 2027?
22. Does Connect's end-of-support date automatically shut off every installed app?
23. Can a Data Center plugin be migrated to Forge merely by renaming files?
24. Why must apps/plugins have an owner, release plan, and rollback plan?
25. If built-in merge checks cover a rule, should you still write a custom plugin?
26. How does a Bitbucket Pipelines deployment differ from a Forge app deployment?
27. Does a Data Center plugin passing single-node tests prove it is cluster-safe?
28. When supporting both Cloud and Data Center, what problem does the adapter pattern solve?

### Answer Key Highlights

- **Q1:** Cloud forbids loading Java code onto Atlassian servers; Forge supplies its own runtime/modules.
- **Q2:** Forge manifests describe Cloud apps; XML describes Data Center Java plugin modules.
- **Q3:** Deploy publishes code to a Forge environment; install links a deployed app to a workspace.
- **Q5:** Bitbucket tutorials require a shared team workspace, not a personal workspace.
- **Q6:** `bitbucket:repoPullRequestCard`.
- **Q7:** `bitbucket:repoMainMenuPage`.
- **Q9:** App scopes and user/repo authorizations differ; apps must enforce data boundaries.
- **Q14:** Inspects and can veto a PR merge if policy fails.
- **Q16:** JVM heap memory is not replicated across cluster nodes.
- **Q17:** Webhooks deliver events; apps/plugins run extended logic.
- **Q20:** New Connect apps cannot be registered/installed in Bitbucket workspaces.
- **Q21:** End of support for the Connect framework on Bitbucket Cloud.
- **Q22:** Not automatically; existing apps may keep running without ongoing support or fixes.
- **Q23:** No; runtimes, APIs, auth, modules, and storage must be redesigned.

## 19. Checklist for Choosing a Model and Operating Extensions

- [ ] I confirmed whether the target environment is Bitbucket Cloud or Data Center.
- [ ] I do not confuse Forge, Connect, and Data Center Java plugins.
- [ ] I checked built-in features and API/webhooks before building an app/plugin.
- [ ] I selected a module/extension point supported by the product version.
- [ ] I distinguish informational PR cards from policies that actually block merges.
- [ ] I know how to create/install Forge apps via Forge CLI on a shared team workspace.
- [ ] I understand `manifest.yml`, scopes, UI resources, resolvers, and app IDs.
- [ ] I understand `atlassian-plugin.xml`, Java classes, SDK, and UPM on Data Center.
- [ ] I reviewed owner, permissions, and installation approvals.
- [ ] I avoid tokens/scopes broader than needed.
- [ ] I enforce context/repository permissions even when a UI module is visible.
- [ ] I planned for secrets, logs, data egress, and retention.
- [ ] I handle idempotency and event timing for event-driven integrations.
- [ ] For Data Center, I test Java API compatibility and cluster safety.
- [ ] I have a clear build, test, release, monitoring, and rollback plan.
- [ ] I track Cloud Connect deprecation and migration plans for legacy apps.
- [ ] I never install into production prior to testing in an appropriate sandbox/staging setup.
- [ ] I have a post-install/upgrade/uninstall verification checklist.

## Official Atlassian Documentation

- [Bitbucket Cloud — Getting started with Forge](https://developer.atlassian.com/cloud/bitbucket/getting-started-with-forge/): Forge as the primary Cloud extension platform.
- [Forge — Build a Bitbucket hello world app](https://developer.atlassian.com/platform/forge/build-a-hello-world-app-in-bitbucket/): shared workspaces, templates, `manifest.yml`, `forge deploy/install`, and demo.
- [Forge — Getting started](https://developer.atlassian.com/platform/forge/getting-started/): Node.js, Forge CLI, login, and development setup.
- [Forge — Bitbucket modules index](https://developer.atlassian.com/platform/forge/manifest-reference/modules/index-bitbucket/): supported Cloud extension points.
- [Forge — Bitbucket pull request card](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-repository-pull-request-card/): `bitbucket:repoPullRequestCard`, resource, resolver, render.
- [Forge — Bitbucket repository main menu page](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-repository-main-menu-page/): `bitbucket:repoMainMenuPage` and visibility rules.
- [Forge — Bitbucket events](https://developer.atlassian.com/platform/forge/events-reference/bitbucket/): push, PR, build status, deployment events, and scopes.
- [Forge — Manifest permissions](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/): scopes and egress permissions.
- [Forge — Environments](https://developer.atlassian.com/platform/forge/environments-and-versions/): development/staging/production and Forge app lifecycle.
- [Bitbucket Data Center developer docs](https://developer.atlassian.com/server/bitbucket/): Java, JavaScript/REST API, and plugin modules.
- [Bitbucket Data Center — Beginner plugin development](https://developer.atlassian.com/server/bitbucket/how-tos/beginner-guide-to-bitbucket-server-plugin-development/): Atlassian SDK and Java plugin tutorials.
- [Bitbucket Data Center — Experienced plugin development](https://developer.atlassian.com/server/bitbucket/how-tos/experienced-guide-to-bitbucket-server-plugin-development/): `atlas-create-bitbucket-plugin`, module generation, and `atlas-run`.
- [Bitbucket Data Center — Repository Hooks and Merge Checks](https://developer.atlassian.com/server/bitbucket/how-tos/hooks-merge-checks-guide/): `RepositoryMergeCheck`, Java API, and `atlassian-plugin.xml`.
- [Bitbucket Data Center — Cluster-safe plugins](https://developer.atlassian.com/server/bitbucket/how-tos/cluster-safe-plugins/): multi-node, local/shared home, mirroring, and disaster recovery.
- [Bitbucket Cloud — Forge primary platform / Connect end of support](https://developer.atlassian.com/cloud/bitbucket/forge/): Forge direction and Connect sunset dates.
- [Atlassian Developer Community — Connect end of support update (16/10/2026)](https://community.developer.atlassian.com/t/bitbucket-cloud-connect-end-of-support-understanding-app-migration-responsibilities/103316): Connect end of support on Jan 31, 2027, migration responsibilities, and existing installs.
- [Bitbucket Cloud — Link Connect to Forge equivalent](https://developer.atlassian.com/cloud/bitbucket/link-connect-to-its-equivalent-forge-app/): `forgeAppLink`/`forgeAppId` and transition path.

> **Remember:** On **Bitbucket Cloud**, start with **Forge modules, manifests, scopes, and workspace installations** when extending UI or workflows. On **Bitbucket Data Center**, use **Java plugins, `atlassian-plugin.xml`, the Atlassian SDK, and cluster-safe testing** for suitable server extensions. **Connect is a legacy Cloud platform reaching end of support**, not a Data Center plugin. Always pick the lightest approach that solves the problem, keep permissions minimal, and test safely before introducing extensions into your team's Git/PR/Pipelines workflows.
