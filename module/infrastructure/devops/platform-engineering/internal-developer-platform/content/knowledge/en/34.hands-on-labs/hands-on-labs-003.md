# Building a Catalog Model Linking Services, Owners, Repositories, and Environments

An Internal Developer Platform (IDP) needs a service catalog trustworthy enough for developers to find services, know who is responsible, open the right repository, and understand which environments a service can deploy to. A catalog is only truly useful when records are linked by stable identifiers and those links are validated.

In this lab, you build a sample catalog for the **Orders API** service. You will create records for the service, owning team, repository, and three environments; connect them into a queryable model; and then check integrity using manual rules and an optional validation script. The lab creates simulated data only. No access to real infrastructure is needed and no deployments are performed.

## Learning objectives

After completing this lab, you will be able to:

- Distinguish service, owning team, repository, and environment records in a service catalog.
- Choose stable identifiers for each entity and represent relationships using reference IDs.
- Build a service record linked to the right team, repository, and environments.
- Detect missing links, duplicate identifiers, inconsistent ownership, and unsafe environment policies.
- Prepare evidence so a platform team can assess catalog quality before integrating it into the IDP.

## Duration and prerequisites

Suggested duration: 90–120 minutes.

You need to know how to read basic YAML structures and understand software services, responsible teams, Git repositories, and development environments. Prepare a text editor and a local working directory. If you want to run the validation script at the end, you need Python 3 and the PyYAML library.

No cloud accounts, Kubernetes cluster admin permissions, write access to shared repositories, or internal system credentials are required.

## Scenario and model to build

An e-commerce team is onboarding services into the IDP. Developers need to open the catalog and quickly answer:

1. What is this service and what lifecycle state is it in?
2. Which team is responsible for operating it and receiving incidents?
3. Where is the official repository located?
4. Which environments does the service have and what is the deployment policy for each environment?

You will model a service named Orders API in the Commerce domain. The service is owned by Commerce Engineering, its source code lives in an internal Git repository, and it has three environments: Development, Staging, Production.

Key relationships:

~~~mermaid
flowchart LR
    S["Service: svc-orders-api"]
    T["Team: team-commerce"]
    R["Repository: repo-orders-api"]
    D["Environment: env-dev"]
    ST["Environment: env-staging"]
    P["Environment: env-prod"]

    S -->|"owner_team_id"| T
    S -->|"repository_id"| R
    S -->|"environment_ids"| D
    S -->|"environment_ids"| ST
    S -->|"environment_ids"| P
    R -->|"owner_team_id"| T
~~~

Relationships are stored by ID, not by display name. Team names or repository names can change; stable IDs keep links from breaking when display information changes. The Repository record also stores the owning team so cases where the service and repository declare two different teams can be detected.

## Part 1 — Create the catalog structure

Create a working directory with the following structure:

~~~text
catalog-lab/
  catalog/
    teams/
      team-commerce.yaml
    repositories/
      repo-orders-api.yaml
    environments/
      env-dev.yaml
      env-staging.yaml
      env-prod.yaml
    services/
      svc-orders-api.yaml
  tools/
    validate_catalog.py
  evidence/
~~~

Each YAML file represents one entity. Splitting directories by entity type helps catalog maintainers find and inspect data easily. In a real platform, data may be stored in Git, a database, or a service catalog API; the logical structure and reference rules still need to be clear.

Before entering data, agree on ID naming conventions:

| Entity type | Prefix | Example |
|---|---|---|
| Service | `svc-` | `svc-orders-api` |
| Team | `team-` | `team-commerce` |
| Repository | `repo-` | `repo-orders-api` |
| Environment | `env-` | `env-dev` |

IDs must be unique in the catalog, readable, and free of frequently changing information such as a person's name or Git branch name. Do not use URLs as IDs because URLs can change when repositories move.

## Part 2 — Declare the owning team

Open `catalog/teams/team-commerce.yaml` and enter:

~~~yaml
id: team-commerce
kind: team
name: Commerce Engineering
contact:
  channel: "#team-commerce"
  escalation: "on-call-commerce"
status: active
~~~

The team record is the reference source for ownership. The `contact` field contains sample contact channels only; in a real catalog, use channels confirmed by the organization and ensure users have access. Avoid putting personal information or secrets in the catalog.

Verify:

- The ID is `team-commerce` and is used consistently across other records.
- The display name helps readers identify the team.
- A contact or incident escalation path is present.
- The `active` status reflects that the team is still responsible.

If the organization has domain or business unit concepts, you can add them once the catalog schema explicitly defines those fields. Do not add arbitrary fields if the IDP importer does not yet support them.

## Part 3 — Declare the repository

Open `catalog/repositories/repo-orders-api.yaml`:

~~~yaml
id: repo-orders-api
kind: repository
name: Orders API source
url: "https://git.example.com/commerce/orders-api"
default_branch: main
visibility: internal
owner_team_id: team-commerce
status: active
~~~

The URL above is an illustrative address in an example domain, not a real repository. When practicing in your own environment, replace it only with a test URL you are permitted to use.

The `owner_team_id` field points to the team declared in the previous part. As a result, the catalog can display the team responsible for the repository and cross-check it against the service's owning team.

Verify:

- `id` does not collide with another repository's ID.
- The URL is accessible by the intended user group; do not put tokens or credentials into the URL.
- `default_branch` matches the actual default branch of the sample repository.
- `owner_team_id` exists in the team records.

## Part 4 — Declare the environments

Each environment needs its own ID, understandable name, clear classification, and deployment policy. Create the following three files.

File `catalog/environments/env-dev.yaml`:

~~~yaml
id: env-dev
kind: environment
name: Development
class: development
target_ref: platform-target-dev
deploy_policy:
  approval_required: false
  checks:
    - ci_passed
status: active
~~~

File `catalog/environments/env-staging.yaml`:

~~~yaml
id: env-staging
kind: environment
name: Staging
class: staging
target_ref: platform-target-staging
deploy_policy:
  approval_required: false
  checks:
    - ci_passed
    - integration_tests_passed
status: active
~~~

File `catalog/environments/env-prod.yaml`:

~~~yaml
id: env-prod
kind: environment
name: Production
class: production
target_ref: platform-target-prod
deploy_policy:
  approval_required: true
  approval_group: release-approvers
  checks:
    - ci_passed
    - integration_tests_passed
    - release_approved
status: active
~~~

`target_ref` is a reference to a deployment target managed by the infrastructure system. In this lab, these values are simulated IDs only. The catalog does not need to store kubeconfigs, passwords, access keys, or secret connection details.

The sample policies demonstrate increasing control by environment. Development allows an automated flow after CI passes; Staging adds integration tests; Production requires release approval. An organization may use a different workflow, but Production policy must be clearly defined and must not be accidentally relaxed when copying configurations.

Check each file:

- `class` belongs to the schema-defined set, here `development`, `staging`, or `production`.
- `target_ref` follows an ID format and would be recognized by the platform system in a real environment.
- The Production environment has `approval_required: true`.
- The checks in `checks` reflect policies agreed upon by the platform team and service teams.

## Part 5 — Connect the entities in the service record

Open `catalog/services/svc-orders-api.yaml`:

~~~yaml
id: svc-orders-api
kind: service
name: Orders API
description: Order lifecycle management API for the Commerce domain.
domain: commerce
lifecycle: production
criticality: tier-2
owner_team_id: team-commerce
repository_id: repo-orders-api
environment_ids:
  - env-dev
  - env-staging
  - env-prod
documentation_url: "https://docs.example.com/services/orders-api"
tags:
  - commerce
  - backend
  - api
status: active
~~~

This is the central record IDP users typically open first. The reference fields connect the service to its team, repository, and environments. The `lifecycle` field describes the service's stage; `criticality` describes its importance per organizational conventions. Neither field replaces environment deployment policies.

Re-read the record and trace every link:

1. Take `owner_team_id`, open the team record, and confirm the team exists.
2. Take `repository_id`, open the repository record, and confirm the URL and owning team.
3. Take each ID in `environment_ids` in turn and open the corresponding environment record.
4. Confirm Production requires approval.
5. Check that documentation and repository URLs are syntactically valid illustrative URLs containing no credentials.

If a referenced ID has no corresponding record, the catalog will create a broken link. If the team name were copied directly into multiple files instead of using an ID, renaming it would force updates in many places and easily cause inconsistent data.

## Part 6 — Verify catalog integrity

First, use the manual checklist:

| Rule | How to check | Expected result |
|---|---|---|
| Unique IDs | Compare IDs within each entity group | No duplicate IDs |
| Valid service owner | Match `owner_team_id` against team files | `team-commerce` found |
| Valid repository | Match `repository_id` against repository files | `repo-orders-api` found |
| Consistent owner | Compare service team and repository team | Both are `team-commerce` |
| Valid environments | Match each element of `environment_ids` | All three environments found |
| Controlled Production | Check `approval_required` and `approval_group` | Approval required |
| No secrets | Review URLs and text fields | No tokens, passwords, or keys |

Record the results in `evidence/catalog-validation.md`, including check timestamp, performer, record counts per type, PASS/FAIL per rule, and how errors were fixed. Do not record tokens, passwords, or sensitive data in evidence.

### Optional: automate reference checks

If Python 3 is available, install PyYAML in an appropriate working environment:

~~~bash
python -m pip install PyYAML
~~~

Create `tools/validate_catalog.py` with the following contents:

~~~python
from pathlib import Path
import yaml

ROOT = Path("catalog")
errors = []


def load_records(folder_name):
    folder = ROOT / folder_name
    records = []

    for path in sorted(folder.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{path}: invalid YAML: {exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"{path}: content must be a YAML object")
            continue

        data["_source"] = str(path)
        records.append(data)

    return records


def make_index(records, label):
    index = {}

    for record in records:
        record_id = record.get("id")
        source = record.get("_source", label)

        if not record_id:
            errors.append(f"{source}: missing id")
        elif record_id in index:
            errors.append(f"{source}: duplicate id: {record_id}")
        else:
            index[record_id] = record

    return index


teams = make_index(load_records("teams"), "teams")
repositories = make_index(load_records("repositories"), "repositories")
environments = make_index(load_records("environments"), "environments")
services = make_index(load_records("services"), "services")

for repo in repositories.values():
    owner_id = repo.get("owner_team_id")
    if owner_id not in teams:
        errors.append(
            f"{repo['_source']}: owner_team_id does not exist: {owner_id}"
        )

for service in services.values():
    source = service["_source"]
    owner_id = service.get("owner_team_id")
    repo_id = service.get("repository_id")

    if owner_id not in teams:
        errors.append(f"{source}: owner_team_id does not exist: {owner_id}")

    repo = repositories.get(repo_id)
    if repo is None:
        errors.append(f"{source}: repository_id does not exist: {repo_id}")
    elif repo.get("owner_team_id") != owner_id:
        errors.append(
            f"{source}: service owner team does not match repository owner team"
        )

    env_ids = service.get("environment_ids", [])
    if not isinstance(env_ids, list):
        errors.append(f"{source}: environment_ids must be a list")
        continue

    for env_id in env_ids:
        env = environments.get(env_id)
        if env is None:
            errors.append(f"{source}: environment_id does not exist: {env_id}")
            continue

        policy = env.get("deploy_policy") or {}
        if (
            env.get("class") == "production"
            and policy.get("approval_required") is not True
        ):
            errors.append(
                f"{env['_source']}: Production must require approval"
            )

if errors:
    print("FAIL - Catalog has issues:")
    for error in errors:
        print(f"- {error}")
    raise SystemExit(1)

print(
    "PASS - "
    f"{len(services)} service, "
    f"{len(teams)} team, "
    f"{len(repositories)} repository, "
    f"{len(environments)} environment; "
    "all checked references are valid."
)
~~~

Run from `catalog-lab/`:

~~~bash
python tools/validate_catalog.py
~~~

With the sample dataset, the expected output looks like:

~~~text
PASS - 1 service, 1 team, 1 repository, 3 environment; all checked references are valid.
~~~

The script checks YAML syntax, IDs within each entity type, team and repository references, ownership consistency, linked environments, and the approval requirement for Production. This is a minimal check suite for the lab; a real catalog also needs schema validation, URL reachability checks, data source status checks, and a workflow for handling invalid records.

## Part 7 — Inject faults and verify detection capability

Make a copy of the data or use a separate working branch before testing failures. Change only one attribute at a time, re-run the checklist or validation script, record the message, and restore valid data before trying the next scenario.

| Scenario | Test change | Fault to detect | How to restore |
|---|---|---|---|
| Non-existent team | Change `owner_team_id` to `team-comerce` | Reference to a team not in catalog | Change back to `team-commerce` |
| Non-existent repository | Change `repository_id` to `repo-orders` | Repository record not found | Change back to `repo-orders-api` |
| Mismatched owners | Set `owner_team_id` in repository to `team-platform` | Service and repository have different owning teams | Confirm official owner and synchronize both records |
| Non-existent environment | Add `env-qa` to `environment_ids` without creating a record | Dangling environment link | Create a valid record or remove the invalid reference |
| Production missing approval | Set `approval_required: false` in `env-prod.yaml` | Production policy fails lab minimum requirement | Restore to `true` |
| Duplicate ID | Copy an environment file and keep the same ID | Two records share an identifier | Assign a distinct ID and update related references |

For each scenario, record three things: what data changed, what validation signal was detected, and how it was restored. If the tool fails to detect an error required by the checklist, note that as a validator gap and propose an additional rule.

## Part 8 — Evaluate the catalog from an IDP user's perspective

Once all checks pass, simulate how a developer uses the catalog. From the `svc-orders-api` record, a user should find all information in a single lookup:

| Information on service page | Value from catalog |
|---|---|
| Service name | Orders API |
| Business domain | commerce |
| Owning team | Commerce Engineering |
| Support channel | `#team-commerce` |
| Repository | `https://git.example.com/commerce/orders-api` |
| Default branch | `main` |
| Environments | Development, Staging, Production |
| Production conditions | CI, integration tests, and release approval |

Answer for yourself:

- Does a new team member know whom to contact when the service has an incident?
- Can users open the right repository without manual searching?
- Can test environments be distinguished from Production?
- Can the catalog explain why Production requires approval?
- If the owning team changes, which records must be updated and how do we detect records that were not updated?

A good catalog page helps users take the next action with less guesswork. Links must point to authoritative sources, statuses must stay current, and contact info must have an assigned maintainer.

## Deliverables and evidence

The lab is complete when the working directory contains:

1. One team record in `catalog/teams/`.
2. One repository record in `catalog/repositories/`.
3. Three environment records in `catalog/environments/`.
4. One service record in `catalog/services/` properly linked to the records above.
5. Integrity check results, including the PASS/FAIL table or validation script output.
6. A fault injection and recovery log in `evidence/catalog-validation.md`.
7. A screenshot or brief description of the simulated service page showing owning team, repository, and environments.

Evidence must clearly state the version of data checked. If you change the catalog after running validation, re-run and save the new output. Do not use old screenshots to prove current state.

## Completion criteria

- [ ] All four entity types are present: service, team, repository, and environment.
- [ ] Every ID referenced by the service points to an existing record.
- [ ] Owning team in the service record matches the repository's owning team.
- [ ] Service links to Development, Staging, and Production.
- [ ] Production requires approval and declares an approval group.
- [ ] No secrets appear in YAML, URLs, or evidence.
- [ ] Fault scenarios have been detected and recovered.
- [ ] Final validation result is PASS and evidence matches the checked data.

## Safety and cleanup

This lab uses simulated data. Do not enter tokens, passwords, SSH keys, kubeconfigs, connection strings, or personal data into the catalog. Do not use real URLs unless you are authorized to publish those links to catalog readers.

Do not connect the sample `target_ref` to a Production cluster and do not trigger deployment pipelines. Production fields here illustrate metadata and policy only. If testing on a shared catalog, follow your organization's change process, use least privilege, and obtain approval from the data owner before writing.

After saving evidence, you can delete the local `catalog-lab/` directory or keep it in a personal exercise repository. Only delete data you created yourself in this lab; do not delete shared catalogs, team repositories, or real environment resources.

## Common troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Parser reports YAML error | Inconsistent indentation, missing `:`, tabs used | Use spaces, indent consistently, and inspect the reported line |
| Owning team not found | Wrong reference ID or team file not created yet | Check `id` in team file and `owner_team_id` in service/repository |
| Repository not found | `repository_id` does not match repository file's `id` | Cross-check spelling and ID suffixes |
| Inconsistent owner | Team in service differs from team in repository | Verify actual ownership and update authoritative records |
| Environment missing on service page | Missing ID in `environment_ids` or invalid environment file | Check reference list and environment record |
| Validator reports Production missing approval | `approval_required` is not boolean `true` or approval group missing | Set `approval_required: true`, declare `approval_group`, and re-run |
| URL will not open | Example URL not replaced with valid test environment URL, or insufficient permissions | Confirm URL and permissions with repository owner; do not embed credentials in URL |
| Validation script fails to run | PyYAML not installed or run from wrong directory | Install PyYAML in the right environment and run from `catalog-lab/` |

## Reflection questions

1. Why should a service record reference teams and repositories by ID instead of copying names or URLs into multiple places?
2. If a team changes its name or a repository moves, how should the catalog update process run to avoid broken links?
3. Who should be the data owner for each entity type: the platform team, service teams, or a catalog governance team? Why?
4. Beyond the checks in this lab, what checks would you add to detect stale URLs, inactive teams, or decommissioned environments?
5. When a catalog is used to gate self-service permissions, what data must be verified before allowing users to request deployment to Production?

Conclude with a brief proposal: choose one validation rule to automate first in your IDP, state what error that rule prevents, and identify the team responsible for maintaining the rule.
# Building a Catalog Model Linking Services, Owners, Repositories, and Environments

## 1. Lab introduction

This hands-on lab guides learners to build a Service Catalog model capable of answering basic operational questions: which services exist, which team is responsible, where the source code lives, which business system a service belongs to, and which environments/resources it connects to.

In an Internal Developer Platform (IDP), the catalog is the map developers use to discover software and route work. When a service has an incident, on-call responders need to find the owner and runbook; when changing an API, developers need to know the repository and consumers; when inspecting an environment, platform operators need to know which workloads are involved. If metadata is scattered or lacks clear relationships, teams have to ask each other in chat, maintain manual spreadsheets, or guess from repository names.

The lab uses the Backstage Software Catalog as an example because it is a common model for developer portals. The concepts still apply to other catalogs. Learners will create entities for Domain, System, Group, Component, API, and Resource; link the service with owner, repository, API, and development environment; register descriptors in the catalog; and inspect the relationship graph and metadata quality.

The running scenario is the `order-status-api` service of the Commerce team. The service has its own repository, belongs to the `order-management` system, provides an API, and depends on a database and development environment. All data consists of sandbox examples.

## 2. Learning objectives

After this lab, learners will be able to:

- Explain the role of a Software Catalog in an IDP.
- Distinguish Domain, System, Component, API, Resource, Group, and User.
- Identify data sources and owners for each metadata type.
- Write YAML descriptors for team, domain, system, service, API, and resource.
- Link a service to its owner, repository, API, and environments/resources.
- Register or sync catalog locations according to the lab environment process.
- Check entity references, relations, metadata, and ingestion status.
- Recognize stale metadata, orphan entities, and misdeclared relationships.
- Propose governance rules so the catalog maintains reliability.

## 3. Scenario and target model

The Commerce team is developing `order-status-api`, a REST API for looking up order status. Developers want to find the owner, repository, API contract, business system, database dependency, and development environment from a single service page.

Target model:

```mermaid
flowchart TD
    D[Domain: commerce] --> S[System: order-management]
    G[Group: team-commerce] --> S
    G --> C[Component: order-status-api]
    S --> C
    C --> A[API: order-status-api]
    C --> E[Resource: commerce-development]
    C --> R[Resource: orders-db-development]
    C -. source location .-> REPO[Repository: order-status-api]
```

The diagram depicts relationships conceptually. In Backstage, core entities have relationships generated from fields such as `owner`, `system`, `providesApis`, and `dependsOn`. Repositories are typically displayed via annotations/links to source control; they are not inherently a separate core entity. Environments can be modeled as a Resource entity or with an extended entity kind if the organization needs specialized deployment relationships.

## 4. Lab scope and safety conditions

Perform this lab in a catalog sandbox or test namespace. Do not register descriptors with URLs or sensitive metadata from production systems without authorization.

Before starting, confirm:

- You have permission to view the catalog and register locations per the lab procedure.
- You have a test repository or descriptor directory provided by the instructor.
- You have a valid sandbox team/group and project.
- Source control, TechDocs, and environment URLs are test URLs permitted for sharing.
- No tokens, passwords, private keys, accessible secret references, or customer data are placed in descriptors.
- No fake owners are declared to bypass permissions or misrepresent accountability.
- No broad location pointing to repositories outside lab scope is registered.

If no Backstage portal is available, you can complete descriptor design and schema validation using tools provided by the environment. Clearly record what was simulated and what was actually ingested by a catalog backend.

## 5. Preparation and directory structure

Prepare a descriptor directory that can be registered as a catalog location. Illustrative structure:

```text
catalog-lab/
  group-team-commerce.yaml
  domain-commerce.yaml
  system-order-management.yaml
  resource-commerce-development.yaml
  resource-orders-db-development.yaml
  api-order-status.yaml
  catalog-info.yaml
```

Each file declares one entity so learners can easily review, version, and debug. Organizations may use other layouts as long as the catalog location can read them and entity references remain consistent.

### 5.1. Record the source of truth

Before writing descriptors, identify which system is authoritative for each field:

| Information | Suggested source of truth | Who is responsible |
|---|---|---|
| User and team membership | Identity/organization directory | Identity or IT team |
| Team owner | Organization directory or ownership registry | Team owner/engineering management |
| Service name and description | Repository descriptor/service registry | Service owner |
| Repository URL | Source control provider | Service owner/SCM integration |
| System/domain | Domain ownership registry/catalog governance | Domain owner |
| Environment inventory | Platform/cloud inventory | Platform operations |
| Database/resource inventory | Cloud provider/resource controller | Resource owner/platform team |
| API contract | API specification in repository or schema registry | API owner |

Avoid letting multiple sources write to the same field without precedence rules. When conflicts occur, it must be clear which source wins and who fixes bad data.

## 6. Understand entity kinds in the catalog

Backstage Software Catalog uses entities to represent objects and relationships in the software ecosystem.

| Entity kind | Meaning | Example |
|---|---|---|
| Domain | Broad business capability area | `commerce` |
| System | Group of components/resources forming a capability | `order-management` |
| Component | A unit of software that can be developed/operated | `order-status-api` |
| API | Interface provided or consumed by a component | `order-status-api` |
| Resource | Infrastructure/asset used or depended on by software | Database, queue, environment resource |
| Group | Team/organization owning software | `team-commerce` |
| User | Individual user in the organization | A developer or service owner |
| Location | Source containing descriptors read by the catalog | Repository or catalog location URL |

`Template` can also appear in the catalog to describe templates that scaffold components. This exercise focuses on service, owner, repository, and environment, so creating a template entity is not required.

### 6.1. Entity identity

An entity is identified by kind, namespace, and name. For example:

```text
component:default/order-status-api
group:default/team-commerce
system:default/order-management
resource:default/commerce-development
```

Namespace is usually `default` in simple labs. In multi-tenant or multi-domain organizations, clear namespace conventions are needed. Entity names should be stable, readable, and independent of mutable display titles.

## 7. Step 1 — Declare a Group as owner

Create `group-team-commerce.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-commerce
  description: Team developing and operating Commerce services
spec:
  type: team
  children: []
  members: []
```

In the lab, leave the `members` list empty if membership is synced from an identity provider or organization provider. Do not invent non-existent usernames. If the catalog receives Groups from an organizational source, use the synced entity rather than creating a duplicate Group.

Verify:

- `kind` is `Group`.
- `metadata.name` matches the owner reference used in Component/System.
- The Group has a description sufficient to distinguish it from other teams.
- Membership is sourced from an authoritative system.

**Completion condition:** you have identified the Group entity representing the owning team and its membership data source.

## 8. Step 2 — Declare Domain and System

Domain represents a broad business scope; System groups components, APIs, and resources serving a single capability.

Create `domain-commerce.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Commerce and order business capabilities
spec:
  owner: group:default/team-commerce
```

Create `system-order-management.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-management
  description: System for managing order lifecycle and status
spec:
  owner: group:default/team-commerce
  domain: domain:default/commerce
```

Verify:

- Domain has a responsible owner.
- System references the right Domain.
- Component will reference System via a valid entity reference.
- Domain/System describe meaningful scope, not merely repeating the team name.

**Completion condition:** the catalog model expresses the business relationship where `commerce` contains system `order-management` with an identifiable owner.

## 9. Step 3 — Model environment and database as Resources

In the core catalog, an environment or infrastructure resource can be represented using entity kind `Resource`. `spec.type` describes the resource type per organizational convention. For this lab, use `environment` for the development environment and `database` for the sandbox database.

Create `resource-commerce-development.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: commerce-development
  description: Shared development environment for Commerce workloads in the lab
  tags:
    - development
    - sandbox
  annotations:
    platform.example.com/environment-name: development
    platform.example.com/environment-scope: commerce-sandbox
spec:
  type: environment
  owner: group:default/team-commerce
  system: system:default/order-management
```

Create `resource-orders-db-development.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db-development
  description: Sandbox database serving order-status-api
  tags:
    - database
    - development
spec:
  type: database
  owner: group:default/team-commerce
  system: system:default/order-management
```

Annotations in the example are organization-specific metadata; they do not automatically create relationships or verify environments. Values must stay synced with actual inventory if used operationally.

### 9.1. What are the limitations of an Environment entity?

Backstage core does not enforce a single standard `Environment` kind across all organizations. Using `Resource` is a simple way to bring environments into the catalog. If you need specific semantic relationships like `deployedTo`, per-release deployment status, or multiple runtime targets, the organization can build custom entities/processors/plugins to define those relations. Do not assume custom annotations automatically generate graph relations.

In this lab, the Component uses the core `dependsOn` relation to link to the environment resource and database resource. This creates a discovery path; if the system needs to clearly distinguish "depends on" from "deployed to", add a dedicated relation/plugin in a later design step.

**Completion condition:** Resource entities exist for the development environment and sandbox database, each with a clear owner/system.

## 10. Step 4 — Declare the API and service contract

An API entity enables the catalog to represent interfaces provided by a component. Create `api-order-status.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: order-status-api
  description: API for reading order status in the test environment
spec:
  type: openapi
  lifecycle: experimental
  owner: group:default/team-commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Order Status API
      version: 1.0.0
    paths:
      /orders/{orderId}/status:
        get:
          summary: Get order status
          parameters:
            - name: orderId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Order status
```

This is a condensed contract for the hands-on exercise, not a complete production API. Do not put sensitive internal endpoints or sample data that could identify customers into a public catalog.

**Completion condition:** the API entity has an owner and definition; learners understand that the API entity describes the contract rather than a runtime endpoint.

## 11. Step 5 — Declare the Component and link entities

Create `catalog-info.yaml` in the `order-status-api` repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-status-api
  description: REST API for looking up order status
  tags:
    - rest
    - commerce
  annotations:
    backstage.io/source-location: url:https://git.example.internal/commerce/order-status-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://git.example.internal/commerce/order-status-api
      title: Source repository
      type: repository
    - url: https://docs.example.internal/commerce/order-status-api
      title: Service documentation
      type: documentation
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-commerce
  system: system:default/order-management
  providesApis:
    - api:default/order-status-api
  dependsOn:
    - resource:default/commerce-development
    - resource:default/orders-db-development
```

Replace the example URLs with the sandbox URLs assigned to you. `backstage.io/source-location` links the source; `links` displays user-friendly links on the entity page. Repositories are represented via source metadata/links without needing a separate Resource entity unless the organization needs to inventory repositories as independent assets.

Key relations inferred from `spec`:

- `owner` creates an ownership relation to the Group.
- `system` links the Component to the System.
- `providesApis` links the Component to the API it provides.
- `dependsOn` links the Component to the Resources required for operation.
- `System` references Domain via `domain` and owner via `owner`.

**Completion condition:** the Component has owner, system, repository link, API relation, and resource dependencies matching the scenario.

## 12. Step 6 — Check entity references and naming

Backstage entity references follow the form `kind:namespace/name`. Some fields allow shorthand forms, but using the full form makes reviews easier and reduces confusion when multiple namespaces exist.

Cross-check the references in the lab:

| Field | Expected entity reference |
|---|---|
| Component owner | `group:default/team-commerce` |
| Component system | `system:default/order-management` |
| System domain | `domain:default/commerce` |
| System owner | `group:default/team-commerce` |
| Component provides API | `api:default/order-status-api` |
| Component depends on environment | `resource:default/commerce-development` |
| Component depends on database | `resource:default/orders-db-development` |

Check for common mistakes:

- Wrong kind, e.g. referencing `user` instead of `group`.
- Wrong namespace or mismatched casing in name.
- Referenced entity has not been registered yet.
- Owner points to an old team or an inactive Group.
- System points to the wrong Domain.
- API name matches Component name, causing the kind to be confused.
- Relation written into a field unsupported by the catalog.

Do not resolve reference errors by creating fake entities. Verify the source of truth and fix the descriptor or sync source within your granted permissions.

## 13. Step 7 — Register catalog locations

Descriptors appear in the catalog only after the catalog backend is configured to read them. Depending on the environment, learners can register locations via the UI, admin config files, or source control integrations.

General workflow:

1. Push descriptors to a sandbox repository or prepare a permitted URL.
2. Open the lab environment's catalog import/register flow.
3. Provide a location pointing to `catalog-info.yaml` or the source holding the entity descriptors.
4. Confirm location type and registration permissions.
5. Wait for the catalog backend to ingest and process entities.
6. Open each entity to view its status and relations.

Do not modify catalog backend configurations yourself or add org-wide locations if the lab only grants permission to register a single repository. If catalog locations are centrally managed, submit a request to the platform operator and record the request reference.

### 13.1. Location and entity source

A location tells the catalog where to find descriptors; it is not the entity owner and does not prove the content is trustworthy. Sources must be scoped to permitted repositories/paths. An overly broad location can cause the catalog to ingest unexpected entities.

**Completion condition:** the catalog has ingested the assigned entities or learners have clear evidence of a step awaiting operator action.

## 14. Step 8 — Verify entities in the catalog

Open the catalog and inspect in order:

1. `team-commerce` in Groups.
2. `commerce` in Domains.
3. `order-management` in Systems.
4. `order-status-api` in Components.
5. `order-status-api` in APIs.
6. `commerce-development` and `orders-db-development` in Resources.

For each entity, verify:

- Kind, namespace, and name are accurate.
- Description is clear.
- Owner is accurate and opens the Group.
- System/domain relations are accurate.
- Repository/documentation links work.
- API relation displays accurately.
- Resource dependencies display accurately.
- Lifecycle reflects actual service state.
- Source location and update timestamp are identifiable.

Do not check only individual entity pages. Follow links from Component to owner, System, API, and Resource, then back to Component to confirm the bidirectional graph aligns.

**Completion condition:** others can find the service and trace key relationships without knowing the repository URL beforehand.

## 15. Step 9 — Verify repository and source code

On the Component page, open the Source repository link. Verify:

- URL points to the right repository.
- Repository belongs to the expected organization/project.
- README and `catalog-info.yaml` live at the declared source.
- Owner in the catalog aligns with CODEOWNERS or repository ownership processes if present.
- Branch/release policies are managed in source control.
- TechDocs or documentation links match the service.

The repository URL in the catalog is discovery metadata; it does not prove the viewer has read permission on the repository. The source control provider must still enforce access controls. Do not put tokens or credentials into annotations or links.

### 15.1. Does a repository need its own entity?

For most services, annotations and links to the source repository suffice. If the organization needs to manage repositories as independent assets — for example, with their own lifecycle, separate owners, shared across multiple services, or compliance inventory — they can be represented as Resources or custom entities under an internal model. Avoid creating duplicate entities just to display a URL.

## 16. Step 10 — Verify environment and resource mapping

Open Resource `commerce-development`. Check description, owner, system, tags, and annotations. Compare information against the environment inventory or designated lab source.

For the database resource, verify:

- Logical resource name and database type.
- Owner and system.
- Environment scope is development.
- Which services depend on the resource.
- Links to dashboards or inventory if present.
- Whether metadata clearly shows sync time or data source.

Do not place hostnames, connection strings, secrets, or credentials into catalog metadata. Links to resource management systems can be shown; actual access remains controlled by those systems.

If a Resource entity does not reflect current provider state, record a catalog freshness gap. Do not create a new resource entity to "fix" an unclear mapping; first verify the resource ID and owner with the inventory source.

## 17. Step 11 — Explore relationships from different directions

Try answering these questions using the catalog:

- Starting from the service, who is the owner?
- Which system/domain does the service belong to?
- Which APIs does the service provide?
- Which databases and environment resources does the service depend on?
- Starting from a Group, can you find services owned by the team?
- Starting from a System, can you discover related components?
- Starting from an API entity, can you trace back to the component providing it?
- Starting from a Resource, can you find services depending on it?

Catalog relations typically have specific directions and types. For example, `ownedBy` and `ownerOf` are two directions of ownership; `dependsOn` and `dependencyOf` are two directions of dependency. The UI may display relations in different tabs or cards.

If one direction does not appear, inspect the entity source, relation support, and UI plugins before concluding the data is missing. A custom annotation only displays a value; it does not automatically create relations in the catalog graph.

## 18. Step 12 — Check metadata quality

A catalog is only useful if metadata is complete, accurate, and maintained. Evaluate entities against this checklist:

| Criterion | Question |
|---|---|
| Completeness | Are name, description, owner, system, and required source links present? |
| Correctness | Are owner, relations, lifecycle, and URLs accurate? |
| Consistency | Do naming/tags/types follow conventions? |
| Freshness | Is metadata updated when sources/owners/resources change? |
| Traceability | Can you tell which repository/location a descriptor came from? |
| Discoverability | Can developers find the service by name, tag, team, or domain? |
| Accountability | Is there an owner and a process for handling stale/orphan entities? |

A minimal service checklist can be used:

- Has a valid owner Group.
- Has logical System and Domain.
- Has working repository links.
- Has description and lifecycle.
- Has API relations if the service provides APIs.
- Has key Resource dependencies.
- Has documentation or runbook links.

Not every service has the same types of dependencies. If a field does not apply, do not invent fake relations just to satisfy metadata counts.

## 19. Step 13 — Handle orphan, stale, and duplicate entities

Common catalog data errors:

- **Orphan entity:** owner, system, or source location no longer exists.
- **Stale metadata:** repository, team, or resource changed but the catalog has not updated.
- **Duplicate entity:** the same service registered from multiple locations or under different names.
- **Broken reference:** descriptor points to an un-ingested entity.
- **Wrong ownership:** service assigned to a team that is not responsible.
- **Retired entity still active:** service has been decommissioned, yet the catalog still shows it as operational.

Handling procedure:

1. Identify the entity and its source location.
2. Check the source of truth for the incorrect field.
3. Contact the appropriate owner or platform operator.
4. Fix the descriptor or integration at the authoritative source.
5. Re-run ingestion/refresh per the lab procedure.
6. Verify updated relations and status.
7. Document the change and responsible person.

Do not delete an entity directly in the catalog UI just to tidy it up if the source still exists and will be re-ingested. Fix or retire it at the authoritative source.

## 20. Step 14 — Govern ownership and service lifecycle

The catalog needs rules so ownership is not lost when teams rename, members leave, or services switch domains.

A governance model should define:

- Who can create Component entities?
- Who can change `owner`, `system`, and lifecycle?
- Where is Group membership synced from?
- Who is responsible when an owner no longer exists?
- When a service transfers teams, what approvals or handovers are required?
- When a service is retired, how are catalog entities and related Resources handled?
- How often must owners and links be re-verified?

Ownership in the catalog helps locate responsible parties, but it does not automatically grant permissions. Authorization must be checked via the identity provider and policy backend. Someone may view a service without having permission to edit metadata or deploy that service.

## 21. Step 15 — Test metadata changes via source control workflow

If the lab permits editing the repository, modify a safe field such as `description` or add an appropriate tag. Create a pull request/commit via the provided workflow, then wait for catalog ingestion.

Observe:

- Can the descriptor be located in the repository?
- Does the pull request have appropriate reviewers/owners?
- Does the catalog update after merge?
- Can you determine when metadata was refreshed?
- If the descriptor fails schema validation, where is the error shown?
- Is there a way to revert to the previous commit?

Do not change owner, system, or resource dependencies in a real environment without owner consent. The lab requires only safe metadata edits in the sandbox.

## 22. Step 16 — Design automated checks for the catalog

In real environments, catalog checks should be automated in CI or the ingestion pipeline. Rules can include:

- Descriptor parses cleanly and has valid API version/kind.
- `metadata.name` follows naming conventions.
- Component has description and owner.
- Owner reference exists in the organization catalog.
- System/domain references are valid.
- Repository URL belongs to a permitted source control domain.
- Lifecycle is within the supported set of values.
- Documentation links can be checked.
- No secrets or credentials in descriptors.
- Relations do not point to non-existent entities.

Automated checks cannot verify every business detail. For instance, an owner reference may exist while that team is not actually responsible. Combine policy validation with owner confirmations and periodic audits.

## 23. Step 17 — Describe environments at the right level of detail

An organization may have multiple environments: development, test, staging, production, regions, or clusters. Avoid creating an entity for every deployment instance if the catalog only needs to describe shared environment classes.

Choose the modeling level based on the questions to answer:

| Need | Suggested model |
|---|---|
| Just show the service has development/staging/production | Resource entity per environment class |
| Link to specific cluster/namespace | Resource entity plus annotations/links from inventory |
| Track individual deployments/releases | Deployment plugin or dedicated entity model |
| Semantic `deployedTo` relationship | Governed custom relation/processor or plugin |
| View runtime health | Integration with monitoring/deployment source of truth |

Avoid stuffing the entire deployment history into a static descriptor. The catalog describes topology and ownership; rapidly changing runtime states should come from the appropriate operational systems.

## 24. Step 18 — Summarize evidence and evaluate the model

After ingestion and verification, build an evidence table:

| Object | Entity reference | Evidence |
|---|---|---|
| Owning team | `group:default/team-commerce` | Group page and membership source |
| Domain | `domain:default/commerce` | Domain page |
| System | `system:default/order-management` | System page and Domain relation |
| Service | `component:default/order-status-api` | Component page, owner, and system relation |
| API | `api:default/order-status-api` | API page and provides relation |
| Development environment | `resource:default/commerce-development` | Resource page and dependency relation |
| Database | `resource:default/orders-db-development` | Resource page and dependency relation |
| Repository | URL from Component source metadata | Repository opens properly and source descriptor |

Also record:

- Registered catalog location.
- Ingestion/refresh timestamp.
- Any missing entities or warnings.
- Any relations not appearing as expected.
- Metadata needing confirmation with the owner.
- Limitations of the environment/repository model.

## 25. Troubleshooting

| Symptom | Possible cause | Check/resolution |
|---|---|---|
| Entity does not appear | Location not registered or ingestion error | Check catalog location and processing status |
| YAML parse error | Incorrect indentation, quoting, or structure | Check descriptor and parser errors |
| Missing owner relation | Incorrect Group reference or Group not ingested | Check kind/namespace/name and Group source |
| System does not show Domain | Incorrect Domain reference or missing entity | Check `spec.domain` and Domain entity |
| Broken repository link | Incorrect URL or broken annotation/link | Open URL and check source metadata |
| API not linked to Component | Incorrect `providesApis` reference | Check API entity and entity reference |
| Resource not linked to service | Missing `dependsOn` or incorrect reference | Check Resource entities and `dependsOn` field |
| Unclear environment semantics | Generic Resource model or custom relation absent | Document semantics; design extension if needed |
| Duplicate entities | Multiple locations declare the same entity | Identify source of truth and unregister duplicate per procedure |
| Stale metadata | Ingestion not refreshed or source changed | Check sync timestamp and owner |
| Orphaned entity | Group/System/Location deleted or renamed | Fix references at the authoritative source |

When reporting to a platform operator, provide the entity reference, catalog location, timestamp, processing error, and source repository. Do not send tokens or secrets in tickets.

## 26. Post-lab cleanup

After submitting evidence:

1. If the repository/descriptors are for lab use only, retire or delete them per sandbox administrator guidance.
2. Unregister the test catalog location via the authorized process.
3. Confirm lab entities are no longer ingested from another location.
4. Do not delete shared Groups/Systems/Resources if other entities still reference them.
5. If entities must remain for class use, update lifecycle/description per instructions rather than deleting.
6. Revoke temporary credentials if issued.
7. Record any remaining resources and entities to avoid orphans.

Catalog locations and entities can be regenerated from source. Deleting an entity in the UI without fixing the source can cause it to reappear on the next ingestion.

## 27. Evaluation criteria

| Criterion | Pass when |
|---|---|
| Entity model | Properly distinguishes Domain, System, Group, Component, API, and Resource |
| Ownership | Component/System have valid owner references |
| Repository | Source location/links point to the right sandbox repository |
| Environment | Environment modeled and semantics explained |
| Relationships | System, API, and Resource relations verified in the catalog |
| Ingestion | Descriptors ingested or error status explained with evidence |
| Data quality | Identifies missing, stale, orphan, and duplicate metadata |
| Governance | Identifies source of truth and owner for each field |
| Safety | No secrets or unauthorized production metadata placed in catalog |
| Reflection | Proposes grounded improvements for the catalog model |

If the lab lacks permission to register locations, learners can still pass the design portion by validating descriptors and presenting static check evidence; clearly mark ingestion as not performed instead of claiming completion.

## 28. Reflection questions

- Can a developer find the owner without knowing the team name beforehand?
- From which metadata source is the repository linked on the Component?
- When an owner transfers teams, which source updates Group and Component?
- Should environment be a Resource, custom entity, or data from a deployment plugin in this case? Why?
- Is the `dependsOn` relation accurate enough to describe environments, or is a `deployedTo` relation needed?
- Is the catalog storing rapidly staling runtime state?
- Who is allowed to edit owner and system metadata?
- How do we detect a service that no longer has an owner or whose repository was archived?
- Which fields require automated checks in CI?
- If a service spans multiple repositories or multiple environments, how must the model change?

## 29. Extension exercises

**A. Multiple environments:** add Resource entities for staging and production in the sandbox catalog. Compare naming, ownership, scope, and Component links. Do not add real endpoints or credentials.

**B. Multiple services in one System:** create a second test Component and link it to `order-management`. Observe the System page and ownership relations.

**C. Ownership handover:** simulate an owner change in a sandbox branch, update the descriptor, and verify relations post-ingestion. Describe the approval workflow required in an organization.

**D. Catalog quality report:** list entities missing description, owner, source links, or documentation. Distinguish data errors from non-applicable fields.

**E. Environment relation design:** propose a custom `deployedTo` relation and describe the processor/plugin required for the relation to appear. Do not declare custom relations in a production catalog unless the supporting processor is deployed.

## 30. Conclusion

This lab builds a catalog graph linking Domain, System, Group, Component, API, and Resource so users can trace from a service to its owner, repository, API contract, and related environments/resources. Descriptors are valuable only when entity references are valid, sources of truth are clear, and catalog locations are governed.

Repositories are typically linked via source annotations and links; environments can be modeled as Resources or specialized extensions depending on needs. The catalog aids discovery and topology understanding, but it does not replace authorization, resource inventory, or runtime monitoring. When ownership, freshness, lifecycle, and metadata remediation processes are managed, the catalog becomes a reliable map for developers and platform teams to coordinate throughout the service lifecycle.
