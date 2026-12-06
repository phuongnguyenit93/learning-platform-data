# Writing a Template to Create a Java Service with Catalog Descriptor and Starter Documentation

In this hands-on exercise, you will build a Backstage **Software Template** so team members can create a new Java service through a unified self-service workflow. Users enter the service name, description, owner, system, GitHub organization, and Java version. The Scaffolder uses those values to generate a repository from a skeleton, produce `catalog-info.yaml`, add initial TechDocs documentation, run the repository publish flow, and register the Component in the Software Catalog.

The result is a Java repository with a consistent initial structure, a clear owner, visibility in the catalog, and operational documentation for the team to continue building upon. The exercise focuses on connecting Backstage components into a complete service creation flow: **Software Templates → Scaffolder actions → Git repository → Software Catalog → TechDocs**.

## 1. Expected Outcomes

After completing this exercise, you will be able to:

1. Explain the roles of the Template entity, Scaffolder, skeleton, and actions.
2. Declare a parameter form with input validation and pickers retrieving owners/systems from the catalog.
3. Create a skeleton for a Java service with Maven, a health endpoint, a CI workflow, and a Dockerfile.
4. Generate `catalog-info.yaml` with `kind: Component`, owner, system, lifecycle, and TechDocs annotations.
5. Write `mkdocs.yml` along with starter documentation so TechDocs can build the docs site.
6. Configure repository publishing and Component registration steps using the Scaffolder.
7. Test the template, verify permissions and secrets, and troubleshoot common errors.

## 2. Architecture of the Self-Service Flow

Templates are stored in a repository managed by Platform Engineering. Backstage reads the template file and renders a form under the Create section. When a user submits the form, the Scaffolder executes steps sequentially: fetching the skeleton, substituting template variables, creating a GitHub repository, and registering the repository's descriptor in the Software Catalog.

```mermaid
flowchart TD
    U[Developer opens Backstage Create] --> F[Fill Java service form]
    F --> T[Software Template]
    T --> S[Scaffolder task]
    S --> A[fetch:template]
    A --> G[Java Skeleton + catalog-info + docs]
    G --> P[publish:github]
    P --> R[GitHub Repository]
    R --> C[catalog:register]
    C --> SC[Software Catalog Component]
    SC --> TD[TechDocs reads docs/]
    SC --> D[Developer opens Component page]
```

Each part has one responsibility:

| Component | Responsibility |
|---|---|
| Software Template | Describes the form, parameters, execution steps, and displayed output |
| Scaffolder | Orchestrates tasks, passes parameters, and invokes registered actions |
| `fetch:template` | Copies the skeleton and renders template variables |
| `publish:github` | Creates the repository and pushes rendered content to GitHub |
| `catalog:register` | Registers the Component descriptor into the catalog |
| `catalog-info.yaml` | Declares metadata, owner, system, and annotations of the Component |
| TechDocs | Builds documentation from Markdown and MkDocs config in the repository |

A Template entity and a Component entity are two different entity kinds. The Template describes how to create software; the Component describes the specific service that was created. `catalog:register` in this flow registers the new Component, while the template itself needs to be ingested into the catalog as a `kind: Template` to appear in the Create UI.

## 3. Preparing the Environment and Template Repository

### 3.1. Prerequisites

You need a test Backstage instance with:

- Catalog and Scaffolder installed and running.
- An owner group, such as `group:default/platform-engineering`, already present in the catalog.
- At least one `System` available to select in the form.
- GitHub integration configured and the backend authorized to create repositories in the test organization.
- TechDocs configured to build and publish documentation.
- A developer account with permission to run Scaffolder tasks.

Package names and backend module registration may differ between the legacy Backstage backend and the new backend. Use packages from the same release line as your running Backstage version; do not mix packages from different releases.

### 3.2. Repository Structure

Create a template management repository, for example `platform-templates`, with the structure:

```text
platform-templates/
└── templates/
    └── java-service/
        ├── template.yaml
        └── skeleton/
            ├── catalog-info.yaml
            ├── pom.xml
            ├── Dockerfile
            ├── README.md
            ├── mkdocs.yml
            ├── .gitignore
            ├── .github/
            │   └── workflows/
            │       └── ci.yml
            ├── docs/
            │   ├── index.md
            │   └── runbook.md
            └── src/
                ├── main/java/com/example/Application.java
                └── test/java/com/example/ApplicationTest.java
```

The `skeleton` directory contains files that will be copied into the service repository. The `template.yaml` file sits outside `skeleton` because it describes how the Scaffolder creates the repository, not runtime files of the Java service.

### 3.3. Registering the Template Repository with Backstage

Bring `template.yaml` into the catalog using one of the methods permitted by your organization: adding a controlled catalog location in configuration, using the catalog import flow, or managing locations via repository/platform automation.

Example catalog location pointing to the template file on GitHub:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme-platform/platform-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow: [Template]
```

Replace `acme-platform` with your actual organization. The configuration above is only an example of a managed location; do not add arbitrary user-supplied URLs to catalog config. After registering, verify the catalog has a `kind: Template` entity named `java-service-template` and the template appears in the Create UI.

When updating the template, refresh the corresponding location in the Catalog so Backstage ingests the new version; otherwise, the Create UI may continue showing old template metadata or content.

## 4. Writing the Software Template

Create `templates/java-service/template.yaml` with the following content. This example uses the `scaffolder.backstage.io/v1beta3` template API; confirm that the API version and action versions are compatible with your Backstage instance.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service-template
  title: Java service
  description: Create a Java service with Maven, catalog metadata, and TechDocs
  tags:
    - java
    - maven
    - service
    - techdocs
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service details
      required:
        - description
        - owner
        - system
        - repoUrl
      properties:
        description:
          title: Description
          type: string
          minLength: 12
          maxLength: 180
        owner:
          title: Owner group
          type: string
          description: Team responsible for operating the service
          ui:field: OwnerPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: Group
        system:
          title: System
          type: string
          description: System that this service is part of
          ui:field: EntityPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: System
            defaultKind: System
    - title: Repository location and runtime
      required:
        - repoUrl
        - javaVersion
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Select an organization and repository name from the allowed list
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOwners:
              - acme-platform
        javaVersion:
          title: Java version
          type: string
          enum:
            - '17'
            - '21'
          default: '21'
  steps:
    - id: fetch
      name: Create project from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.repoUrl | parseRepoUrl | pick('repo') | lower }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}
          githubOrg: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
          repoUrl: ${{ parameters.repoUrl }}
          javaVersion: ${{ parameters.javaVersion }}

    - id: publish
      name: Create GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
        repoVisibility: private

    - id: register
      name: Register Component in catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Open GitHub repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open Component in catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

### 4.1. Understanding Form Parameters

`repoUrl` uses `RepoUrlPicker` to choose the host, organization, and repository name; this example allows only `github.com` and the `acme-platform` organization. Replace the allowlist with organizations approved by the platform team. The template uses `parseRepoUrl` and `pick` filters to extract the repository name and organization into skeleton values.

`owner` uses `OwnerPicker` with `catalogFilter` to display only Groups present in the catalog and disallow arbitrary input. `system` uses `EntityPicker` and filters only `System` entities, preventing entering a name not in the catalog.

`RepoUrlPicker` limits the hosts and organizations shown in the form; actual permissions are still governed by the GitHub integration identity and organization policies. `javaVersion` constrains the baselines supported by the platform team.

### 4.2. Understanding Scaffolder Steps

1. `fetch:template` reads the `skeleton` directory, substitutes `{{ values.* }}` expressions, and populates the task workspace.
2. `publish:github` creates the repository according to `repoUrl`, then publishes the workspace contents. The action returns the repository URL and repository contents URL.
3. `catalog:register` uses `repoContentsUrl` to locate `catalog-info.yaml` in the new repository and registers the Component.

Steps are referenced by `id`. Scaffolder expressions `${{ parameters.* }}` read form data; `${{ steps.publish.output.* }}` read output from the `publish` step. Do not confuse Scaffolder expression syntax `${{ ... }}` with skeleton file rendering syntax `{{ values.* }}`.

An already existing repository may cause the publish step to fail. Templates need repository naming rules and rerun instructions; do not automatically delete existing repositories or overwrite existing content to make the task pass.

## 5. Generating the Catalog Descriptor for the Service

In `skeleton/catalog-info.yaml`, declare the Component of the created service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
  description: {{ values.description | dump }}
  tags:
    - java
    - maven
  annotations:
    github.com/project-slug: {{ values.githubOrg }}/{{ values.name }}
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: {{ values.owner | dump }}
  system: {{ values.system | dump }}
```

Important fields:

- `metadata.name` is the Component identifier in the catalog and must be stable and unique within its namespace.
- `metadata.description` helps readers understand what the service does.
- `github.com/project-slug` links the Component to the GitHub repository per GitHub integration convention.
- `backstage.io/techdocs-ref: dir:.` tells TechDocs to fetch documentation from the repository root.
- `spec.owner` links the service to the responsible team.
- `spec.system` places the service in the appropriate business/technical system.
- `lifecycle: experimental` reflects the initial state; the owner updates it when the service meets the organization's production criteria.

The `dump` filter helps serialize string values into safer YAML, especially for descriptions containing quotes or colons. Verify the rendered output with a YAML parser before publishing. Owner and system must be valid entity references, not free-form display names.

## 6. Creating the Java Service Skeleton

### 6.1. Maven Project

Create `skeleton/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>{{ values.name }}</artifactId>
  <version>0.1.0-SNAPSHOT</version>
  <name>{{ values.name }}</name>

  <properties>
    <maven.compiler.release>{{ values.javaVersion }}</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>${junit.version}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <release>${maven.compiler.release}</release>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-jar-plugin</artifactId>
        <version>3.4.2</version>
        <configuration>
          <archive>
            <manifest>
              <mainClass>com.example.Application</mainClass>
            </manifest>
          </archive>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

The Maven plugin and JUnit versions in the example are illustrative pinned baselines. When putting the template into shared use, the platform team should manage dependency versions via an approved parent POM or BOM, update them periodically, and check compatibility with the selected Java runtime.

### 6.2. Java Application with Health Endpoint

Create `skeleton/src/main/java/com/example/Application.java`:

```java
package com.example;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class Application {
    private static final String DEFAULT_SERVICE_NAME = "{{ values.name }}";

    private Application() {}

    static String serviceName() {
        return System.getenv().getOrDefault("SERVICE_NAME", DEFAULT_SERVICE_NAME);
    }

    static String healthPayload() {
        return "{\"status\":\"UP\",\"service\":\"" + serviceName() + "\"}";
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", port), 0);
        server.createContext("/health", exchange -> respond(exchange, 200, healthPayload()));
        server.createContext("/", exchange -> respond(
                exchange,
                200,
                "{\"service\":\"" + serviceName() + "\",\"message\":\"Java service is running\"}"));
        server.start();
        System.out.printf("%s listening on port %d%n", serviceName(), port);
    }

    private static void respond(HttpExchange exchange, int status, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

This is a minimal HTTP service using the built-in `jdk.httpserver` in the JDK, suited to illustrating template-generated structure. When building a real service, replace the handlers with your organization's framework and API standards; add timeouts, graceful shutdown, logging, metrics, tracing, authentication, and appropriate readiness/liveness semantics. The `/health` endpoint in the example only proves the process can answer HTTP, not a full dependency check.

### 6.3. Starter Unit Test

Create `skeleton/src/test/java/com/example/ApplicationTest.java`:

```java
package com.example;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ApplicationTest {
    @Test
    void healthPayloadReportsUpAndServiceName() {
        String payload = Application.healthPayload();

        assertTrue(payload.contains("\"status\":\"UP\""));
        assertTrue(payload.contains("\"service\":\""));
    }
}
```

This test verifies the basic payload of the skeleton. It does not replace integration tests or health checks running in a container/cluster.

### 6.4. Dockerfile

Create `skeleton/Dockerfile`:

```dockerfile
FROM maven:3.9-eclipse-temurin-{{ values.javaVersion }}-alpine AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp clean verify

FROM eclipse-temurin:{{ values.javaVersion }}-jre
WORKDIR /app
COPY --from=build /workspace/target/{{ values.name }}-0.1.0-SNAPSHOT.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Verify the builder/runtime image tags allowed by your organization's container registry and platform. In production environments, pin images by digest, run as a non-privileged user, scan images, restrict runtime permissions, and provide SBOM/provenance per policy.

## 7. Adding README and Initial TechDocs

### 7.1. README.md

Create `skeleton/README.md`:

````markdown
# {{ values.name }}

{{ values.description }}

## Local development

Requirements: JDK {{ values.javaVersion }} and Maven 3.9 or compatible.

```bash
mvn clean verify
mvn package
java -jar target/{{ values.name }}-0.1.0-SNAPSHOT.jar
```

Health endpoint: `http://localhost:8080/health`.

## Ownership

- Owner: `{{ values.owner }}`
- System: `{{ values.system }}`

See [TechDocs](docs/index.md) for the service overview and operational notes.
````

### 7.2. MkDocs Configuration

Create `skeleton/mkdocs.yml`:

```yaml
site_name: {{ values.name }}
nav:
  - Overview: index.md
  - Runbook: runbook.md
plugins:
  - techdocs-core
```

TechDocs uses MkDocs to build documentation. The build environment needs the `techdocs-core` plugin; in standard setups, the plugin is provided by the TechDocs builder image. If your organization uses a custom builder, install and pin the plugin according to the platform's dependency management process.

### 7.3. Overview Page

Create `skeleton/docs/index.md`:

```markdown
# {{ values.name }}

{{ values.description }}

## Ownership and context

- **Owner:** `{{ values.owner }}`
- **System:** `{{ values.system }}`
- **Runtime:** Java {{ values.javaVersion }}
- **Repository:** [{{ values.githubOrg }}/{{ values.name }}](https://github.com/{{ values.githubOrg }}/{{ values.name }})

## Local verification

Run `mvn clean verify` to compile the service and execute unit tests.

Run the packaged application and request `/health` to check the starter endpoint.

## Before production

Complete the team's service readiness checklist: API contract, authentication,
secrets, dependency health, resource limits, telemetry, alerting, backup and
operational ownership.
```

### 7.4. Initial Runbook

Create `skeleton/docs/runbook.md`:

```markdown
# Operational runbook

## Health check

The starter service exposes `GET /health`. This endpoint reports process-level
availability only. Add dependency-aware readiness checks before production use.

## Build and test

Run `mvn -B -ntp clean verify` in CI. Review test output and dependency scan
results before merging a release.

## Configuration

The starter reads `SERVICE_NAME` and `PORT` from environment variables.
Inject credentials through the approved secret manager; never commit secret
values to this repository or to TechDocs.

## Incident response

Record the release identifier, symptom, affected routes and relevant logs.
Follow the owning team's incident process and escalation path. Add service-
specific rollback, dependency and data recovery instructions before launch.
```

This documentation is a starting point, not a complete production runbook. The owning team must add actual dashboards, alerts, dependencies, escalation paths, backup/restore procedures, and rollback steps.

## 8. Adding the CI Workflow and Basic Config Files

Create `skeleton/.github/workflows/ci.yml`:

```yaml
name: Java CI

on:
  push:
    branches:
      - main
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '{{ values.javaVersion }}'
          cache: maven
      - name: Build and test
        run: mvn -B -ntp clean verify
```

The workflow uses minimal `contents: read` permissions for basic builds. If the pipeline needs to publish artifacts, sign images, or deploy, grant additional permissions per job and use credentials via secrets/OIDC per policy. Do not put Backstage's GitHub token into the new repository.

Create `skeleton/.gitignore`:

```gitignore
target/
.idea/
*.iml
.vscode/
.DS_Store
```

## 9. Configuring the Scaffolder Backend and GitHub Integration

Template YAML can only call actions registered in the Scaffolder backend. Ensure the backend has Scaffolder core and the GitHub module compatible with your Backstage version.

With the new backend, the GitHub module is typically added to the backend entrypoint using the module pattern:

```ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
```

Package names and installation steps must match the release line in use. If the project uses the legacy backend, register GitHub actions following the legacy backend structure supported by that version. After configuring, check startup logs to confirm that `fetch:template`, `publish:github`, and `catalog:register` actions are registered.

GitHub integration requires backend-managed credentials, for example configuring host and token from an environment variable/secret manager:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` is a runtime secret provided by the operator. Do not commit the token to `app-config.yaml`, print the token in logs, or pass the token into template values. Token permissions must be sufficient to create repositories in the right organization, but no broader than what the Scaffolder needs.

In addition to the token, check:

- The GitHub organization allows repository creation by the integration identity.
- Default repositories comply with organization visibility, branch protection, and policies.
- Scaffolder tasks allow only authorized users to run templates.
- `OwnerPicker`/`EntityPicker` return only appropriate entities in the catalog.
- Actions do not allow users to supply arbitrary URLs or targets to publish outside the approved scope.

## 10. Testing the Template Before Releasing to Developers

Do not expose a template in Create merely because the YAML parses. Verify rendered output, repository publishing, and catalog registration in a test environment.

### 10.1. Static Checks

- [ ] `template.yaml` parses and has `apiVersion`, `kind: Template`, `metadata`, and `spec`.
- [ ] `name` obeys the pattern and does not produce invalid repository names.
- [ ] `owner` and `system` use pickers with proper filters.
- [ ] All `parameters.*` are passed into `fetch:template`.
- [ ] Step IDs are unique and step outputs are referenced accurately.
- [ ] Required actions are registered on the backend.
- [ ] All skeleton files are present and `values.*` variables are provided.
- [ ] Rendered `catalog-info.yaml` is valid YAML and owner/system exist.
- [ ] `mkdocs.yml` and docs are sufficient for TechDocs to build.

### 10.2. Running a Trial Task

1. Register the template in the test Backstage catalog.
2. Open Create and select the Java service template.
3. Enter test data, select a valid owner/system, and select a sandbox GitHub organization.
4. Run the task and watch each step's logs.
5. Open the created repository and inspect rendered contents, especially `pom.xml`, `catalog-info.yaml`, `Dockerfile`, and documentation.
6. Run `mvn -B -ntp clean verify` in the new repository.
7. Verify `catalog-info.yaml` registered the right Component, owner, system, and annotations.
8. Open the Component in the catalog and verify TechDocs builds/publishes.

Do not run test tasks against production repositories or with broad personal tokens. Use a sandbox organization/repository and non-sensitive data.

### 10.3. Verifying Expected Outcomes

| Item | Expected Outcome |
|---|---|
| Repository | Created in the right GitHub organization with the entered name |
| Maven | `mvn clean verify` completes successfully |
| Java service | Application starts and `/health` returns JSON `status=UP` |
| Catalog descriptor | Has `kind: Component`, correct name, description, owner, and system |
| GitHub annotation | Component links to the newly created repository |
| TechDocs | Overview and runbook pages are built from the `docs/` directory |
| Scaffolder output | Has links to the repository and the Component in the catalog |

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Inspection / Fix |
|---|---|---|
| Template does not appear in Create | Template location not yet ingested by catalog or entity error | Check catalog location, refresh entity, and backend logs |
| `fetch:template` cannot find skeleton | Relative URL wrong or skeleton not beside template | Verify `./skeleton` path in template repository |
| Rendered file still has `{{ values.name }}` | Value not passed to `fetch:template` or file excluded from rendering | Check `input.values`, variable names, and action copy/render config |
| `catalog-info.yaml` YAML fails to parse | String with quotes/colons not safely serialized | Serialize values with proper type, parse YAML after rendering, and fix template |
| Owner not recognized | `OwnerPicker` returned non-existent entity ref or wrong kind | Check owner entity in catalog and picker policy |
| Component not registered | Wrong `repoContentsUrl` or `catalogInfoPath`; missing catalog permission | Check publish output and `catalog:register` action logs |
| GitHub publish returns 403 | Token lacks permission or blocked by organization policy | Check runtime secret, integration permissions, and org policy |
| Repository already exists | Duplicate name or previous task published successfully | Choose a different name or handle existing repository per workflow; do not auto-delete |
| Maven build fails | Mismatched Java version or incompatible dependency/plugin baseline | Check `javaVersion`, JDK, Maven, and dependency policy |
| TechDocs has no pages | Wrong annotation, `mkdocs.yml`, docs path, or builder | Check `backstage.io/techdocs-ref`, `techdocs-core`, and build logs |
| Component appears but lacks GitHub link | Wrong `github.com/project-slug` or GitHub integration not configured | Compare `org/repo` and integration host |

## 12. Security and Template Governance

A Software Template is a workflow that creates resources and repositories, so it must be governed as a capability with execution privileges.

- **Least privilege:** The GitHub integration identity is granted only necessary permissions in target organizations/repositories.
- **Input validation:** Constrain names, owners, systems, organizations, and runtime choices; do not accept arbitrary commands, URLs, or paths and pass them directly into actions.
- **Secret handling:** Secrets exist only in the backend secret store/environment; do not render them into source code, docs, task outputs, or logs.
- **Action allowlist:** Register only actions approved by the platform team; review custom actions before allowing execution.
- **Auditability:** Retain task logs, user identity, template version, repository URL, and release metadata per retention policy.
- **Template ownership:** Declare an owner for the Template entity so it is clear which team maintains the template and handles bug reports.
- **Versioning:** Template changes undergo review, changelogs, and regression testing; consider template versioning/tracks for breaking changes.
- **Generated repository ownership:** New Components must have real owners and valid systems; do not default all services to Platform Engineering.
- **Lifecycle:** `experimental` is the initial state. The owner updates the lifecycle once it meets organizational operational criteria.

Do not allow users to freely enter `catalogInfoPath` or an arbitrary URL in this template. The descriptor path is fixed to `/catalog-info.yaml`; `RepoUrlPicker` restricts the host to `github.com` and organizations to an allowlist. These are guardrails that help prevent the template from being used to register or publish unintended resources.

## 13. Extended Exercises

### Exercise 1 — Enforcing Ownership Metadata

A developer wants to create a service, but there is no suitable owner or system in the catalog yet. How do you handle this so metadata does not become a free-form string or get assigned to the wrong owner?

**Hint:** Stop service creation until the owner/system entity is registered or an existing entity is selected. `OwnerPicker` and `EntityPicker` support selecting standard entities; the platform team needs a process to create Groups/Systems before the template is run.

### Exercise 2 — Adding a Database Choice

Extend the form so users can choose `postgres` or `none`. When `postgres` is selected, the skeleton adds a sample connection configuration and dependency documentation. Describe how to ensure the template does not generate default passwords or credentials.

**Hint:** Use an enum/conditional parameter step or template conditional to generate a configuration file without secrets. Runtime retrieves credentials from a secret manager/workload identity. Never write secret values into the repository.

### Exercise 3 — Creating an Additional TechDocs Page

Add an `architecture.md` page to navigation, describing request flow, dependencies, and data ownership. Verify that the TechDocs builder can locate the page and navigation works properly.

**Hint:** Update `mkdocs.yml` and add the file under `docs/`. The `backstage.io/techdocs-ref: dir:.` annotation still points to the repository root.

### Exercise 4 — Publish Succeeds but Register Fails

The task created the GitHub repository, but `catalog:register` failed due to a bad descriptor. How do you fix and rerun without creating a duplicate repository or losing published content?

**Hint:** Open the created repository, fix the descriptor/template or task input following review procedures, then register the location/Component using the appropriate catalog flow. Separate publish errors from register errors; do not automatically delete the repository when a later step fails.

### Exercise 5 — Managing Template Changes

The platform team wants to change the skeleton structure and make a `supportChannel` field required. Determine how to test and release the change without breaking ongoing service creations.

**Hint:** Update the template in a branch, run render tests and sandbox tasks, and verify sample repositories, catalog descriptors, Maven, and TechDocs. Review versioning/changelog and roll out per policy; do not edit running tasks directly.

## 14. Template Handover Checklist for Platform Engineering

### Template and Form

- [ ] Template entity has discoverable title, description, owner, and tags.
- [ ] Form requires description, owner, system, and repository destination; Component name is normalized from the repository name.
- [ ] Inputs are validated and pickers only select appropriate entities.
- [ ] Template locks down actions, hosts, and descriptor path within approved scope.

### Repository Skeleton

- [ ] Maven project builds with supported Java versions.
- [ ] Has a health endpoint, unit test, and Dockerfile.
- [ ] Has a CI workflow with least-privilege permissions.
- [ ] README covers local execution and starter TechDocs.
- [ ] Contains no secrets, credentials, or real environment data.

### Catalog and TechDocs

- [ ] `catalog-info.yaml` parses after rendering.
- [ ] Component has accurate owner, system, type, and lifecycle.
- [ ] GitHub annotation points to the right repository.
- [ ] TechDocs annotation and `mkdocs.yml` are valid.
- [ ] Documentation pages build and display from the Component page.

### Backend and Operations

- [ ] Scaffolder core and GitHub actions are registered.
- [ ] GitHub integration secret is managed securely.
- [ ] Sandbox task publishes and registers successfully.
- [ ] Audit logging, template maintainer owner, and update process exist.
- [ ] Guidance exists for handling task failures after repository creation.

## Key Takeaways

- A Software Template describes the service creation workflow; a Component descriptor describes the created service.
- `fetch:template` renders the skeleton, `publish:github` creates the repository, and `catalog:register` registers the Component.
- Owner and system should be selected from the Software Catalog so metadata is traceable and usable for governance.
- `catalog-info.yaml` is the bridge connecting the repository, Software Catalog, and TechDocs.
- `backstage.io/techdocs-ref: dir:.`, `mkdocs.yml`, and the `docs/` directory must be consistent.
- The skeleton must produce a service that can build, test, and run; starter documentation must clearly state what is not yet production-ready.
- GitHub tokens and runtime credentials must be managed in the backend/secret manager, never placed in templates or repositories.
- Only release the template to developers after testing the complete flow of repository creation, catalog registration, and TechDocs.
