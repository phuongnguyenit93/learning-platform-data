# Separating Practice Resources Using Naming Conventions and Labels

> **Chapter:** Preparing the Environment and Working with the Container Engine

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and container deployment lifecycles. When multiple labs, teams, or projects share a single container engine, containers, networks, volumes, and images can become intermingled in the same resource pool. Naming conventions and labels help identify the owner, environment, purpose, and lifecycle of each resource.

These two mechanisms complement each other: **names help humans recognize resources quickly; labels provide structured metadata for filtering, inventory, and automation**. Combining them properly reduces confusion when running multiple labs, cleaning up temporary resources, and preserving needed data.

## 1. Why Separate Practice Resources?

A single Docker Engine can manage many containers, images, networks, and volumes simultaneously. If everyone chooses arbitrary names like `test`, `app`, `db`, or `my-volume`, it soon becomes difficult to tell which resource belongs to which lab. This situation easily causes problems:

- A new container collides with the name of an existing container.
- Learners accidentally delete a network or volume used by another lab.
- Nobody knows which container belongs to `dev`, `test`, or a specific project.
- Temporary resources left behind after finishing a lab consume disk space and clutter test output.
- Cleanup scripts matching substrings of names may mistakenly pick similarly named resources.
- Operations teams struggle to find the owner when a container consumes abnormal CPU or memory.

Separating resources with names and labels establishes a consistent convention to answer: which project does this resource belong to, which environment, who owns it, what is it for, and when can it be deleted?

In this lesson, "separating" means organizing and selecting the right group of resources when sharing an engine. Project names and labels do not create kernel security boundaries, do not replace Docker daemon access controls, and do not turn containers into isolated servers.

## 2. Distinguishing Resource Names and Labels

### 2.1. Names Are Human-Readable Identifiers

Names are used to reference a resource in CLI commands or configurations. Examples:

- Container: `catalog-dev-api-1`
- Network: `catalog-dev-app-net`
- Volume: `catalog-dev-db-data`
- Image: `registry.example.org/catalog-api:1.2.0`

Container, network, and volume names must avoid collisions within the Docker Engine managing them. Images are typically referenced by repository and tag or digest; multiple tags can point to the same image content.

Good names should be short, readable, structured, and capture stable attributes. A simple pattern for practice resources is:

```text
<project>-<environment>-<component>-<instance>
```

Examples:

```text
catalog-dev-api-1
catalog-dev-worker-1
catalog-dev-app-net
catalog-dev-db-data
```

Not every resource type needs all four parts. Networks and volumes usually do not need an instance number; image names should follow repository/tag conventions.

Standardize on a few rules:

- Use lowercase letters and digits; use hyphens to separate parts.
- Use the same project name across related containers, networks, and volumes.
- Include the environment in the project name, such as `catalog-dev` and `catalog-test`.
- Use meaningful component names such as `api`, `worker`, `db`, `cache`.
- Keep names short for convenient typing and log reading.
- Avoid generic names like `test1`, `new-container`, `temp` without additional context.

Names must be unique within their engine. Two different Docker contexts can have identical resource names because they point to different daemons. Before acting, identify the right context and host.

### 2.2. Labels Are Key-Value Metadata

Docker labels are key-value pairs attached to an object such as a container, image, network, or volume. Labels describe resources using attributes that operations teams care about.

A reference label set:

| Label | Example value | Purpose |
|---|---|---|
| `org.example.project` | `catalog` | Project group |
| `org.example.environment` | `dev` | Deployment environment |
| `org.example.owner` | `platform-team` | Responsible team |
| `org.example.component` | `api` | Application component |
| `org.example.lifecycle` | `ephemeral` | Temporary or persistent lifecycle |
| `org.example.purpose` | `training-lab` | Usage purpose |
| `org.example.expires-at` | `2026-12-15` | Planned expiration date |

The keys in the example use the `org.example` domain for illustration. In an organization, replace it with an organization-managed namespace, usually in reverse-DNS format to avoid colliding with keys from other tools.

Labels should use consistent key names and easily filterable values. Stick to a shared vocabulary—such as `dev`, `test`, `prod` for environments and `ephemeral`, `persistent` for lifecycles. Avoid representing the same meaning with multiple spellings like `development`, `dev-env`, and `DEV`.

Labels are metadata. They do not automatically enforce CPU limits, network access rules, volume read permissions, or security policies. A label `owner=team-a` does not prevent another team from controlling the container if they also have access to the Docker daemon.

### 2.3. When to Use Names vs. Labels

| Need | Use name | Use label |
|---|---|---|
| Typing a command against a specific container | Very suitable | Can find the object first |
| Quickly spotting a project in a list | Suitable | Suitable |
| Filtering all resources by environment | Possible, but fragilely tied to string parsing | Better suited |
| Identifying ownership | Names become long and hard to standardize | Suitable |
| Automatically selecting temporary resources for cleanup | Should not rely solely on names | Better suited |
| Enforcing security boundaries between users | No | No |

Use names for identification and labels for classification. Without metadata, scripts must parse name strings and break easily when conventions change. Without readable names, operators struggle to recognize resources in logs or terminals.

## 3. Naming Conventions for Practice Resource Groups

A set of labs can use a short project code, environment, and component to name resources. For example, project `catalog` in environment `dev`:

| Resource type | Suggested name | Identifying labels |
|---|---|---|
| API container | `catalog-dev-api-1` | project=`catalog`, environment=`dev`, component=`api` |
| Worker container | `catalog-dev-worker-1` | project=`catalog`, environment=`dev`, component=`worker` |
| Network | `catalog-dev-app-net` | project=`catalog`, environment=`dev` |
| Database volume | `catalog-dev-db-data` | project=`catalog`, environment=`dev`, lifecycle=`persistent` |
| Image | `catalog-api:1.2.0` | project=`catalog`, component=`api`, version=`1.2.0` |

Each environment should have its own project name. For example, `catalog-dev` and `catalog-test` allow Compose to create resources with distinct prefixes. If two learners share one daemon, each can also use a distinct project name such as `catalog-dev-learner01` and `catalog-dev-learner02`.

Never place secrets, tokens, passwords, or personal data in names or labels. These values can surface in inspect output, APIs, logs, dashboards, and inventory systems. Labels should contain only non-sensitive metadata.

## 4. Separating Resource Groups Using Docker Compose Projects

Docker Compose provides the project concept to group resources declared in a Compose file. The project name serves as the default prefix for container, network, and volume names created by Compose. This lets multiple deployments of the same file coexist on one Docker Engine.

You can specify the project name with the `-p` flag:

```bash
docker compose -p catalog-dev up -d
```

Or set the project name in the Compose file via the top-level `name` attribute. When scripts or CI require an exact, repeatable project name, passing `-p` explicitly is easy to spot.

Example `compose.yaml` file:

```yaml
services:
  web:
    image: nginx:stable
    ports:
      - "8080:80"
    networks:
      - app-net
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.component: "web"
      org.example.lifecycle: "ephemeral"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache-data:/data
    networks:
      - app-net
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.component: "cache"
      org.example.lifecycle: "ephemeral"

networks:
  app-net:
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.lifecycle: "ephemeral"

volumes:
  cache-data:
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.lifecycle: "persistent"
```

Run the project:

```bash
# Preview Compose configuration after variable interpolation
docker compose -p catalog-dev config

# Create networks, volumes, and containers for the project
docker compose -p catalog-dev up -d

# List containers belonging to the project
docker compose -p catalog-dev ps
```

Compose usually constructs container names using the project, service, and sequence number, such as `catalog-dev-web-1`. Networks and volumes are also prefixed with the project, such as `catalog-dev_app-net` and `catalog-dev_cache-data`. Exact naming format can vary by version or when custom names are declared.

Compose automatically attaches management labels such as `com.docker.compose.project` and `com.docker.compose.service` to relevant resources. Users can add their own labels via the `labels` attribute as shown above. Never manually set or override reserved keys prefixed with `com.docker.compose.*`, as Compose uses them to manage and track resources.

A project name is a Compose-layer grouping scope. It prevents name collisions and scopes management commands to the project; it does not create kernel namespaces or independent security domains. Projects still share the same daemon, kernel, storage pool, and host hardware resources.

## 5. Attaching Labels When Creating Resources with Docker CLI

When not using Compose, labels can be attached directly via CLI flags.

### 5.1. Container

```bash
docker run -d   --name catalog-dev-worker-1   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.component=worker   --label org.example.lifecycle=ephemeral   alpine:3.20   sh -c "while true; do sleep 3600; done"
```

Multiple `--label` flags can be passed. Each attaches one key-value pair to the new container. The container name supports direct operations; labels allow filtering all containers in the same project or environment.

### 5.2. Network

```bash
docker network create   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.lifecycle=ephemeral   catalog-dev-app-net
```

### 5.3. Volume

```bash
docker volume create   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.lifecycle=persistent   catalog-dev-db-data
```

### 5.4. Image

Labels can be attached at image build time in a Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
LABEL org.example.project="catalog"
LABEL org.example.component="api"
LABEL org.example.image-purpose="application"
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Or passed at build time:

```bash
docker build   --label org.example.project=catalog   --label org.example.environment=dev   -t catalog-api:1.2.0 .
```

Image labels help identify an image's origin and purpose in a registry or local image store. Avoid baking rapidly changing deployment-environment details into an image if the exact same image will be promoted across multiple environments. Metadata such as application version, commit, or build team is generally more appropriate; deployment environment should be attached to runtime containers or resources.

## 6. Filtering and Inventorying Resources by Label

The Docker CLI supports filtering by label across many list commands. This enables operators to query the exact group of resources without reading every name manually.

For example, list containers for project `catalog` in the `dev` environment:

```bash
docker ps -a   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"
```

List networks and volumes for the project:

```bash
docker network ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"

docker volume ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"
```

You can filter by auto-generated Compose labels:

```bash
docker ps -a   --filter "label=com.docker.compose.project=catalog-dev"
```

Inspect a container's labels:

```bash
docker inspect catalog-dev-web-1   --format '{{json .Config.Labels}}'
```

Inspect a volume's labels:

```bash
docker volume inspect catalog-dev_cache-data   --format '{{json .Labels}}'
```

The names passed to inspect commands must match the actual resources. If Compose uses custom names, generated names may differ from examples. Use `docker compose -p catalog-dev ps`, `docker network ls`, and `docker volume ls` to check current names before inspecting.

Label filters typically take the form `label=key` to match objects having a key or `label=key=value` to match an exact key-value pair. Negated forms `label!=key` or `label!=key=value` work on commands that support them. Check command-specific documentation because filter support varies slightly across command groups.

## 7. Cleaning Up Resources by Project and Lifecycle

Cleanup is where naming conventions and labels show their greatest value. Classify resources right when creating them:

- **Ephemeral:** temporary containers or networks for a single experiment; safe to delete when the lab ends.
- **Persistent:** volumes or data that need to be retained to continue practicing.
- **Shared:** base images or intentionally shared networks; only appropriate managers should clean them up.

For Compose-managed resources, pass the exact project name to clean up:

```bash
# Stop and remove containers and networks belonging to the project
docker compose -p catalog-dev down
```

This command does not remove named volumes by default. Therefore, data volumes such as `catalog-dev_cache-data` remain available for reuse on the next startup.

If you intentionally want to remove the project's named volumes as well, you can use:

```bash
docker compose -p catalog-dev down --volumes
```

The `--volumes` flag removes volumes managed by Compose in the project, including named volumes declared in the file. Use it only when data can be recreated or has been backed up. Volumes can hold database data and critical state.

For manually created resources, preview stopped containers matching labels first:

```bash
docker container ls -a   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

After confirming the list contains only temporary resources from the intended project, run prune with the same filters to remove stopped containers:

```bash
docker container prune   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Prune commands only remove objects meeting that command's criteria, yet you should still verify the list beforehand. `docker container prune` removes only stopped containers; it does not stop running containers.

Unused networks can be cleaned up by label:

```bash
docker network prune   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Be extra careful with volumes because unattached volumes may still hold data worth keeping. List matching volumes first:

```bash
docker volume ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Only once you have confirmed those volumes are truly temporary and their data is unneeded should you consider `docker volume prune --all` with the same label filters. `--all` allows pruning unused named volumes; this operation can delete data. Keep the `persistent` label on data volumes that must be preserved.

Do not use `docker system prune` as the default cleanup method on an engine shared across multiple labs. That command has broad scope and can affect resources outside your current project. Select the exact resource type, project, environment, and lifecycle before deleting.

## 8. Designing an Extensible Label Convention

A good convention should be agreed upon before multiple people or scripts adopt it. Labels can be grouped into categories:

| Metadata group | Suggested keys | Examples |
|---|---|---|
| Identification | `org.example.project`, `org.example.component` | `catalog`, `api` |
| Environment | `org.example.environment` | `dev`, `test`, `prod` |
| Ownership | `org.example.owner`, `org.example.team` | `platform-team` |
| Lifecycle | `org.example.lifecycle`, `org.example.expires-at` | `ephemeral`, `2026-12-15` |
| Purpose | `org.example.purpose`, `org.example.lab-id` | `training-lab`, `lab-04` |
| Traceability | `org.example.version`, `org.example.revision` | `1.2.0`, `a1b2c3d` |

When designing:

1. Pick a key namespace owned by your organization or team.
2. Document the list of keys, value formats, and meanings of each value.
3. Standardize lowercase, separators, and value formatting.
4. Choose a small set of mandatory labels for every team-created resource, such as project, environment, and owner.
5. Add a lifecycle label for resources eligible for automated cleanup.
6. Put labels in Dockerfiles, Compose files, or provisioning scripts to reduce manual effort.
7. Verify actual labels using inspect after creation.
8. Never use labels to store secrets, tokens, passwords, or personal data.

Avoid creating too many unused keys. Every label should support a concrete action such as searching, inventorying, external tooling authorization, reporting, or cleanup.

Docker labels are typically applied at object creation time. For existing containers, there is no general `docker container update` flag to edit labels the way CPU or memory limits can be updated. Changing a container's labels usually requires recreating the container with the updated configuration. For Compose resources, update the Compose file and redeploy so objects are recreated with the desired metadata.

## 9. Separating Resources in Multi-User Environments

When multiple learners share one Docker Engine, project naming conventions should include a user or team identifier to avoid collisions. Examples:

```text
catalog-dev-learner01
catalog-dev-learner02
catalog-test-team-a
```

Each project can still use the shared standard label set while adding `org.example.learner` or `org.example.team` when filtering is needed. When querying, combine project, environment, and owner to narrow results.

Before running commands that modify or delete resources, check the active Docker context:

```bash
docker context show
docker info
```

The Docker CLI acts on the daemon pointed to by the current context. If the context points to a remote host, create, inspect, or prune commands execute on that host. Never assume the terminal is connected to a local Docker Engine.

Also distinguish resource organization from access control. Anyone with permission to control the Docker daemon usually holds very broad privileges over the host. A label like `owner=learner01` does not stop another person from deleting the container or mounting a volume if they also have daemon control. When true user isolation is needed, use separate daemons or VMs, OS-level access controls, isolated execution environments, or a multi-tenant platform with explicit authorization.

## 10. Hands-On Lab: Creating, Filtering, and Cleaning Up an Isolated Project

Follow this lab to test naming conventions and labels from resource creation through cleanup.

**Step 1: Verify the engine and project name.**

```bash
docker context show
docker compose -p inventory-dev version
```

Use a dedicated project name for this lab. If working on a shared engine, add a learner ID to the project name to avoid colliding with others.

**Step 2: Create the Compose file.**

Create `compose.yaml` with two services, one network, and one volume. Each service, network, and volume must have project, environment, and owner labels. Attach `lifecycle=ephemeral` to containers/networks and `lifecycle=persistent` to the volume to retain.

**Step 3: Validate config and start the stack.**

```bash
docker compose -p inventory-dev config
docker compose -p inventory-dev up -d
docker compose -p inventory-dev ps
```

**Step 4: Filter by metadata.**

```bash
docker ps -a --filter "label=org.example.project=inventory" --filter "label=org.example.environment=dev"
docker network ls --filter "label=org.example.project=inventory"
docker volume ls --filter "label=org.example.project=inventory"
```

Record the resources found. Match generated names against the declared project name and labels.

**Step 5: Inspect metadata.**

Run `docker inspect` on one container and one volume to verify the labels were attached. If labels are missing, check where they are declared in the Compose file and recreate the affected resources.

**Step 6: Stop the project and verify data.**

```bash
docker compose -p inventory-dev down
docker volume ls --filter "label=org.example.project=inventory"
```

Confirm the persistent volume still exists. If continuing the lab, run `docker compose -p inventory-dev up -d` again and inspect the data in the volume. Delete the volume only when the lab is finished and the data is no longer needed.

The expected outcome is that learners can identify every resource belonging to a project, filter them by metadata, and clean up the exact intended scope while preserving persistent data.

## 11. Common Mistakes

**Resource name collisions.** Check `docker ps -a`, `docker network ls`, or `docker volume ls` in the right context. Choose a different project name or remove old resources after confirming they are unused.

**Labels missing from filter results.** Verify spelling of keys and values, whether the resource type actually received the label, and that the command queries the right Docker context. Label filters perform exact value matches; `dev` and `development` are two distinct values.

**Compose generates unexpected names.** Check the effective project name, `-p` flag, `COMPOSE_PROJECT_NAME` variable, `name` attribute, and custom container/network/volume names in the Compose file. Run `docker compose ls` to view managed projects.

**Cleanup causes data loss.** Inspect the lifecycle label and resource type before pruning. Containers and networks can usually be recreated; volumes can store long-lived data. Never tag a volume you need to keep as `ephemeral`.

**Mistaking labels for access control.** Labels assist with filtering and classification. Use OS permissions, daemon access restrictions, or an authorization-capable management platform to control who can perform operations.

**Resources on the wrong server.** Confirm `docker context show` before running commands. Identical project names on two different contexts do not belong to the same engine.

## 12. Conclusion

Naming conventions and labels form the foundation for organizing container resources when multiple labs or projects share an engine. Names help operators quickly reference containers, networks, volumes, and images; labels supply consistent metadata for searching, inventorying, automation, and cleanup by project, environment, owner, and lifecycle.

Choose a distinct project name per environment or learner, attach labels upon resource creation, verify with filter commands, and confirm the right Docker context before operating. Clearly separating temporary resources from data worth keeping keeps practice orderly, prevents collisions, and avoids accidental data loss.
