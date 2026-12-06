# Cleaning Unused Networks Without Disrupting Other Stacks

Docker hosts often accumulate many networks after test runs, deployments, project renames, or container deletions. Old networks can clutter resource lists, but accidentally deleting a shared network can break connectivity for services in another stack. Cleanup therefore requires confirming the right Docker daemon, network owner, attached endpoints, and future usage intent.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study network namespaces, Docker network drivers, how containers communicate, and the deployment lifecycle. This lesson explains how to inventory networks, identify truly reclaimable networks, distinguish private Compose networks from shared or external networks, and perform controlled cleanup to protect active stacks.

## 1. Docker Networks Exist Independently of a Single Container Run

Docker networks are resources managed by the Docker Engine. Containers connect to a network via endpoints; a network can continue to exist after containers are deleted. This is useful when multiple containers share a network, though it also leaves old networks behind after experiments.

A network with no container endpoints at inspection time is not necessarily useless. For example:

- A stack is temporarily paused and will restart after maintenance.
- An external network is shared by multiple Compose projects, though no container is currently connected.
- A Swarm service is scaled to 0 or is mid-rollout.
- A pipeline creates the network first before deploying workloads.
- A network is retained for rollback or a scheduled deployment.

Therefore, distinguish between:

| Concept | Meaning |
|---|---|
| No endpoints | Currently no container endpoint is attached to the network |
| Unused by containers | Docker considers the network unused based on current endpoint state |
| No longer managed by a stack | The project or stack no longer owns the network per configuration |
| Safe to reclaim | Confirmed that no workload, stack, automation, or plan requires the network |

Docker can determine current usage status, but it does not know the organization's future operational intent.

## 2. Confirm the Right Docker Daemon Before Cleanup

Docker commands act upon the currently selected daemon/context. On machines with multiple contexts, Docker Desktop, remote Engines, or CI environments, a prune command can affect a host other than the one the operator has in mind.

Check context:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}} {{.DockerRootDir}}'
~~~

Before cleaning, confirm:

- Context points to the right host/environment.
- Whether the daemon is development, staging, or production.
- The operator has permission to manage resources on that daemon.
- No other deploy or maintenance session is actively modifying networks.

If you need a specific context, specify it explicitly:

~~~bash
docker --context production-engine network ls
~~~

The context name in this example is illustrative. Do not switch contexts or run cleanup commands before confirming the context endpoint.

## 3. Listing Existing Networks

View list:

~~~bash
docker network ls
~~~

View networks considered dangling:

~~~bash
docker network ls --filter dangling=true
~~~

Dangling networks are typically networks with no attached container endpoints. This is a candidate list for investigation, not an approved deletion list.

You can filter by driver or scope:

~~~bash
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
docker network ls --filter scope=local
docker network ls --filter scope=swarm
~~~

Common default networks:

| Network | Role |
|---|---|
| `bridge` | Default bridge of Docker Engine |
| `host` | Container uses the host's network namespace in supported modes |
| `none` | Container has no default network attached |
| `ingress` | Ingress network used by Swarm when routing mesh is active |

Never delete or alter system networks as part of routine cleanup. Do not use options that widen prune scope merely to shorten the network list.

## 4. Inspecting a Network Before Deciding

View detailed configuration:

~~~bash
docker network inspect app-net
~~~

Fields to read:

- `Name`, `Id`: network name and identifier.
- `Driver`: `bridge`, `overlay`, `macvlan`, `ipvlan`, or another driver.
- `Scope`: `local` or `swarm`.
- `Internal`: whether external connectivity is restricted by configuration.
- `Attachable`: whether standalone containers can attach to an overlay network.
- `IPAM`: subnet, gateway, and IP allocation config.
- `Labels`: metadata regarding project, owner, and lifecycle.
- `Containers`: currently attached container endpoints.

Print only endpoints:

~~~bash
docker network inspect \
  --format '{{range .Containers}}{{println .Name .IPv4Address .IPv6Address}}{{end}}' \
  app-net
~~~

If there are no endpoints, output may be empty. You must still check service/stack references and deployment configurations before deleting.

## 5. Checking Containers Connected to a Network

List all containers referencing a network:

~~~bash
docker ps -a --filter network=app-net
~~~

Use `-a` to include stopped containers. A stopped container can still hold an endpoint and prevent the network from being deleted.

Inspect individual containers:

~~~bash
docker inspect \
  --format '{{.Name}} {{json .NetworkSettings.Networks}}' \
  api
~~~

Do not disconnect serving containers merely to make a network dangling. If endpoints still exist, first identify which service/project owns the container and why it requires that network.

Deleting a network currently in use is normally rejected by Docker. This is a helpful safeguard, though it does not protect a network that temporarily lacks endpoints yet is expected by a stack.

## 6. Identifying Networks Created by Docker Compose

Compose usually creates a default network per project. For example, a project named `payments` might create:

~~~text
payments_default
~~~

Compose attaches metadata to identify the project and logical network. View labels:

~~~bash
docker network inspect \
  --format '{{json .Labels}}' \
  payments_default
~~~

Common labels:

- `com.docker.compose.project`: Compose project name.
- `com.docker.compose.network`: logical network name in the Compose file.
- `com.docker.compose.version`: Compose version that created the resource, if recorded.

Specific labels may vary by version. Inspect the actual network rather than merely inferring names from directory names.

List Compose projects:

~~~bash
docker compose ls --all
~~~

This helps identify projects managed by Compose. A project may be stopped or have no remaining containers; check the project list and operational records before treating its network as junk.

## 7. Checking Networks Belonging to a Compose Project

If you know the project name, query networks by label:

~~~bash
docker network ls \
  --filter label=com.docker.compose.project=payments
~~~

Check services/containers of that exact project:

~~~bash
docker compose -p payments ps -a
~~~

If the Compose file is not in the current directory, specify the known config file with `-f`. Do not guess project names from folder names; projects may be named via `-p`, `COMPOSE_PROJECT_NAME`, or Compose configuration.

Before deleting a network:

1. Confirm the project name and the right daemon.
2. Determine whether the project is still used or scheduled to run again.
3. Check container endpoints.
4. Check whether the network is declared `external`.
5. Confirm the network is not shared with another stack/project.

## 8. Distinguishing Private and External Compose Networks

Private networks created by Compose usually have a lifecycle tied to the project. Running `docker compose down` for the right project deletes containers and project-managed networks.

Example private network:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  backend:
~~~

An external network is created and managed outside the project:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - shared-backend

networks:
  shared-backend:
    external: true
    name: platform-backend
~~~

With `external: true`, Compose uses an existing network and is not responsible for creating/deleting it within the project lifecycle.

This does not mean Docker Engine protects an external network from `docker network prune`. Pruning operates at the daemon level; if an external network currently has no endpoints and matches prune conditions, it can still be deleted. Other stacks will fail to start if the shared network disappears.

Therefore, external networks require clear ownership, lifecycle labels, and centralized governance.

## 9. Applying Labels to Distinguish Temporary vs. Shared Networks

When creating networks manually, attach owner and lifecycle labels:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=payments-team \
  --label org.example.lifecycle=ephemeral \
  --label org.example.environment=development \
  payments-test-net
~~~

For networks that must be kept:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=platform-team \
  --label org.example.lifecycle=persistent \
  --label org.example.environment=shared \
  platform-backend
~~~

Label values follow organizational conventions. Standardize:

| Label | Purpose |
|---|---|
| `org.example.owner` | Responsible team |
| `org.example.lifecycle` | `ephemeral`, `persistent`, or `managed` |
| `org.example.environment` | `development`, `staging`, `production`, or `shared` |
| `org.example.expiry` | Expected expiration date in a standard format |
| `org.example.stack` | Owning stack or product |

Labels are metadata only; they do not automatically prevent deletion. To protect shared networks, cleanup workflows should select only networks labeled as reclaimable, such as `lifecycle=ephemeral`.

For Compose-created networks, define labels on non-external networks:

~~~yaml
networks:
  backend:
    labels:
      org.example.owner: payments-team
      org.example.lifecycle: ephemeral
      org.example.environment: development
~~~

For external networks, create and label them beforehand using network administration tools; Compose only references them.

## 10. Previewing Candidates Before Deletion

`docker network prune` lacks a dry-run mode guaranteed to list every exact impact without deleting. Build a preview step using read-only commands:

~~~bash
docker network ls --filter dangling=true
~~~

If managing ephemeral networks by label:

~~~bash
docker network ls \
  --filter dangling=true \
  --filter label=org.example.lifecycle=ephemeral
~~~

Inspect each candidate:

~~~bash
docker network inspect payments-test-net
docker ps -a --filter network=payments-test-net
~~~

Record name, ID, driver, scope, labels, project owner, and reason for reclamation. For critical environments, ask the owner to confirm the network is not part of a rollback plan or upcoming deployment.

Never treat `dangling=true` as automatic approval. It only describes endpoint state at query time.

## 11. Deleting a Specific Network

Once confirmed that a network is no longer used and can be reclaimed, delete it by name or ID:

~~~bash
docker network rm payments-test-net
~~~

Delete multiple approved networks:

~~~bash
docker network rm payments-test-net old-demo-net
~~~

Then verify:

~~~bash
docker network inspect payments-test-net
~~~

`inspect` should report that the network does not exist. Simultaneously verify that related stacks continue operating normally.

Deleting specific networks keeps change scope clearer than daemon-wide pruning. However, use only the reviewed IDs/names; do not automatically pipe listing outputs into deletion commands while skipping owner confirmation.

## 12. When to Use `docker network prune`?

`docker network prune` removes networks Docker considers unused under current conditions. By default, it focuses on unused custom networks; expansion options like `-a` broaden the scope.

Basic command:

~~~bash
docker network prune
~~~

Do not run this on a shared daemon without an inventory. A temporarily stopped stack's network may be deleted even though the stack is expected to restart.

If your organization labels networks eligible for reclamation:

~~~bash
docker network prune \
  --filter label=org.example.lifecycle=ephemeral
~~~

You can combine with an age filter:

~~~bash
docker network prune \
  --filter label=org.example.lifecycle=ephemeral \
  --filter until=168h
~~~

The `until` filter relies on network creation time per Docker CLI semantics; it does not prove the network was unused for that entire duration. Combining filters still does not replace previewing and owner confirmation.

Check `docker network prune --help` on your running Engine version to verify supported filters. Do not use `-a` as routine cleanup on shared hosts because it expands the range of reclaimable networks.

## 13. Why Pruning Can Disrupt Other Stacks

A typical scenario:

1. Project A and Project B both reference external network `platform-backend`.
2. Both projects are stopped for maintenance, leaving the network with no endpoints.
3. An operator runs `docker network prune` on the daemon.
4. The shared network is deleted because no container is currently attached.
5. Project A or B restarts and fails to find the external network.

A Compose external network must already exist before a project uses it. Thus, the stack cannot start if that network was pruned.

A network may also be used by services in another environment or scheduled jobs. Endpoint state at cleanup time does not reflect all future usage plans.

## 14. Checking Networks in Docker Swarm

Swarm has `swarm`-scoped networks, typically using the `overlay` driver to connect services across nodes. Do not apply a workflow based solely on local containers on a single node.

List overlay networks:

~~~bash
docker network ls --filter driver=overlay
docker network ls --filter scope=swarm
~~~

View stacks and services:

~~~bash
docker stack ls
docker service ls
docker stack services payments
~~~

Check networks in a service spec:

~~~bash
docker service inspect \
  --format '{{json .Spec.TaskTemplate.Networks}}' \
  payments_api
~~~

Replace the example service name with the actual service name. Check tasks/containers across nodes and network endpoints before cleaning up. A service can reference a network even when its current task count is 0.

Do not delete system networks like `ingress` or networks still referenced by stacks/services. Overlay network cleanup should run on a manager per Swarm procedures, with confirmation from stack owners.

## 15. Network Drivers and Deletion Impact

| Driver | Common Purpose | What to Confirm |
|---|---|---|
| `bridge` | Container communication on a single Docker host | Container endpoints, port publishing, and projects |
| `overlay` | Connects containers/services across Swarm nodes | Service specs, stacks, tasks across nodes |
| `macvlan` | Containers appear as devices on physical networks | Assigned IPs/MACs and dependent network hardware |
| `ipvlan` | Connects containers via parent interface in IPvlan mode | Infrastructure network policies and IPAM |
| `host` | Uses host network namespace | System network, not a custom network for routine pruning |
| `none` | No default network attached | System network, keep intact during routine cleanup |

Deleting `macvlan`/`ipvlan` networks can affect IP design outside Docker. Confirm with network administrators before reclaiming resources tied to physical infrastructure.

## 16. Cleanup Sequence for a Stopped Compose Project

If the goal is to remove a specific project, run Compose with the exact project name:

~~~bash
docker compose -p demo-stack ps -a
docker compose -p demo-stack down
~~~

`down` stops and removes containers along with project-managed networks per Compose behavior. It does not delete external networks. Do not add volume deletion flags without a separate decision regarding data.

After `down`:

~~~bash
docker network ls --filter label=com.docker.compose.project=demo-stack
~~~

Project-private networks are usually removed by Compose if unused and managed by the project. If a network remains, inspect it to see which endpoints or resources are holding it.

Never run `docker compose down` in an arbitrary directory with a default project name when targeting a specific stack. Always specify the right project/file to avoid stopping the wrong workload.

## 17. Never Disconnect Running Containers to Force a Network to Become Unused

Docker has the command:

~~~bash
docker network disconnect app-net api
~~~

This removes the container's endpoint from the network. If `api` serves traffic over that network, connectivity breaks even though the process continues running.

Disconnect only when:

- The container belongs to a decommissioned workload or is within a maintenance window.
- The owner confirms the endpoint is no longer required.
- Alternative connectivity and rollback plans exist.
- Service discovery, IPs, and dependent routes have been checked.

Never disconnect active containers merely so `docker network prune` can delete the network. Deleting a network does not take priority over stack continuity.

## 18. Protecting Shared Networks with Ownership

A multi-project host should maintain a network inventory with at least:

| Field | Example |
|---|---|
| Network name | `platform-backend` |
| Owner | `platform-team` |
| Stack/project | `payments`, `billing` |
| Environment | `staging` |
| Driver/scope | `bridge/local` |
| Lifecycle | `persistent` |
| External/shared | `yes` |
| Expiry/review date | `2026-12-31` |
| Cleanup approval | ticket/change reference |

Suggested conventions:

- Shared/persistent networks must have an owner and be excluded from automated pruning.
- Ephemeral networks must have an owner, environment, and expiration time.
- Compose-managed networks should retain project labels.
- External networks must be managed centrally outside any single project's lifecycle.
- Networks with unknown owners must be investigated before deletion.

Labels assist with filtering and automation, while the inventory or change record captures governance intent and owner approval.

## 19. Establishing a Controlled Cleanup Workflow

A safe periodic workflow might include:

1. Select the Docker context/daemon to inspect.
2. List networks and filter dangling ones.
3. Collect driver, scope, labels, and endpoints.
4. Cross-reference Compose projects, Swarm stacks/services, and the inventory.
5. Exclude system, external/shared, persistent, and unknown-owner networks.
6. Send the candidate list to owners for confirmation if required by the environment.
7. Delete specific networks or prune by approved ephemeral labels.
8. Verify target networks are gone.
9. Check status of related stacks and run connectivity smoke tests.
10. Record deleted list, timestamp, context, and operator.

Do not run daemon-wide prune as a default step in every build pipeline. CI jobs may share Docker hosts with other workloads; cleanup must be scoped per builder/project or run on isolated runners.

## 20. Example: Previewing and Deleting an Ephemeral Network

Create a labeled lab network:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=training-team \
  --label org.example.lifecycle=ephemeral \
  --label org.example.environment=development \
  lab-old-net
~~~

List candidates:

~~~bash
docker network ls \
  --filter dangling=true \
  --filter label=org.example.lifecycle=ephemeral
~~~

Inspect the network:

~~~bash
docker network inspect lab-old-net
docker ps -a --filter network=lab-old-net
~~~

If confirmed there are no endpoints and the network belongs solely to the lab:

~~~bash
docker network rm lab-old-net
~~~

Verify:

~~~bash
docker network ls --filter name=lab-old-net
~~~

If the network no longer appears, cleanup is complete. If Docker reports the network is in use, stop and check endpoints rather than trying to force deletion.

## 21. Example: Preserving a Shared Network When Cleaning Up a Project

Suppose projects `payments` and `billing` share external network `platform-backend`. Each project's Compose file declares:

~~~yaml
networks:
  backend:
    external: true
    name: platform-backend
~~~

Check owner and endpoints:

~~~bash
docker network inspect platform-backend
docker ps -a --filter network=platform-backend
docker network inspect \
  --format '{{json .Labels}}' \
  platform-backend
~~~

When decommissioning only the `payments` project:

~~~bash
docker compose -p payments down
~~~

Then verify:

~~~bash
docker network inspect platform-backend
docker ps -a --filter network=platform-backend
~~~

The external network must remain intact for the `billing` project. Do not run unfiltered daemon-wide pruning while the shared network temporarily lacks endpoints; Compose does not manage deleting that external network.

## 22. Verifying Stacks After Cleanup

After deleting networks, check related projects:

~~~bash
docker compose -p payments ps
docker compose -p billing ps
docker network ls
~~~

For services with healthchecks, check status:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Networks}}'
~~~

Run smoke tests:

- Can the API resolve service names and connect to the database?
- Can workers connect to the broker?
- Can the reverse proxy reach upstreams?
- Does service discovery return expected endpoints?
- Can new containers join the network after deployment?

If errors occur, review change records and deleted network IDs. Recreate the network from saved configuration/inventory if needed; note that a newly created network may have a different ID, subnet, or IP assignments. Do not assume recreating with the same name restores all previous endpoints and addresses.

## 23. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `docker network rm` reports network is in use | Container endpoints still attached | Inspect network and containers, identify owner first |
| Network appears in dangling list | No endpoints at query time | Check stacks, external references, and usage plans |
| Compose fails to start after cleanup | External network was pruned | Recreate network per config/IPAM and verify shared projects |
| Prune deleted another project's network | Cleanup ran daemon-wide while network temporarily lacked endpoints | Use ephemeral labels and owner approval workflows |
| Overlay network still referenced by service | Service spec/tasks still depend on it | Check Swarm stacks/services before deleting |
| Stopped container holds network endpoint | Old container not deleted or disconnected | Check container data/lifecycle; do not delete blindly |
| Network name differs from expectation | Custom Compose project name or network name | Inspect labels and Compose project metadata |
| Network missing after switching hosts | Different Docker context | Confirm `docker context show` |
| Stack encounters DNS errors after cleanup | Network/service discovery changed | Check shared networks, aliases, and DNS resolution |
| `macvlan`/`ipvlan` network affects external host | Physical infrastructure dependencies | Coordinate with network owner and check IP/MAC mappings |

## 24. Checklist Before Deleting a Network

- [ ] Confirmed the right Docker context and daemon.
- [ ] Listed networks and inspected driver, scope, IPAM, and labels.
- [ ] Checked endpoints via network inspect and `docker ps -a --filter network`.
- [ ] Identified owning Compose project or Swarm service.
- [ ] Determined whether the network is private, external, or shared.
- [ ] Excluded `bridge`/`host`/`none`/`ingress` and system networks.
- [ ] Confirmed the network is not used for rollback or upcoming deploy schedules.
- [ ] Obtained owner and approval appropriate for the environment.
- [ ] Previewed candidates; did not treat dangling as deletion approval.
- [ ] Chose to delete specific networks or prune by ephemeral labels.
- [ ] Did not disconnect running workloads just to make a network unused.
- [ ] Verified other stacks and ran smoke tests after cleanup.
- [ ] Recorded network ID, context, timestamp, and outcome.

## 25. Key Takeaways

- A network with no current endpoints is not necessarily unneeded in the future.
- Docker context determines which daemon cleanup commands affect.
- `docker network ls --filter dangling=true` only builds a candidate list.
- `docker network inspect` and `docker ps -a --filter network=...` identify endpoints.
- Private Compose networks and external networks have different lifecycles.
- External networks are not deleted by `compose down`, yet they can still be removed by daemon-wide pruning.
- Swarm overlay networks must be inspected through stacks, services, and tasks.
- `docker network rm` by specific name/ID limits blast radius.
- `docker network prune` acts daemon-wide; ephemeral labels constrain candidates.
- The `until` filter reflects network age from creation time, not idle time.
- Do not run broad prunes on shared hosts or delete system networks.
- Verify stacks and connectivity after cleanup to catch unintended side effects.

Safe network cleanup starts with ownership and dependencies. By confirming the right daemon, inspecting endpoints alongside stack references, selecting only verified ephemeral networks, and re-checking services afterward, operators can reduce clutter while keeping connectivity intact for other stacks.
