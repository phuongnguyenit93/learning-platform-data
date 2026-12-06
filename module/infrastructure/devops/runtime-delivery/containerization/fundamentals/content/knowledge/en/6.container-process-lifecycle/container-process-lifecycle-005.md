# Restarting a Stopped Container vs. Creating a New Container

A stopped container can still be started again if the container object still exists. The **docker start** command re-runs the configured process in an existing container, preserving its container ID and writable layer. Conversely, **docker run** creates a new container from an image and starts it; the new container gets its own ID, writable state, and creation-time configuration. Distinguishing these two operations helps avoid creating unintended containers, clarifies what data survives a stop, and guides when to restart versus recreate a container.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on the process lifecycle: identifying stopped containers, using `start` to re-run them, using `run` to create new instances, reading states, and managing data when containers are stopped or removed.

## 1. Containers Are Objects with Their Own Lifecycle

An image is an immutable template used to create containers. A container is a runtime object created from an image, consisting of creation-time configuration, a filesystem writable layer, mounts, and process state. When a container runs, its main process is launched in an isolated environment. When the main process exits or the container is stopped, the container moves to a non-running state, while the container object may still remain in Docker Engine.

Common states:

| State | Meaning |
|---|---|
| **created** | Container object has been created, but its process has not run yet |
| **running** | Container's main process is running |
| **paused** | Processes inside the container are temporarily frozen |
| **restarting** | Engine is performing a restart cycle |
| **exited** | Main process has terminated or the container was stopped |
| **dead** | Container encountered a critical error state and cannot be managed normally |

The **docker ps** command displays only running containers. To view stopped containers as well, run:

~~~bash
docker ps -a
~~~

A container in the **exited** state can still be started again if it has not been removed. A container in the **paused** state must be unpaused using **docker unpause**, because its processes still exist in a frozen state. A removed container no longer has an object to start.

## 2. Distinguishing create, start, and run

These three commands have distinct roles:

- **docker create** creates a container object from an image and supplied configuration without starting the process.
- **docker start** starts an existing container in an eligible state such as `created` or `exited`.
- **docker run** creates a new container and starts it. It can be thought of as combining `create` and `start` in one command.

| Command | Creates a New Container? | Starts the Process? | When to Use |
|---|---:|---:|---|
| **docker create** | Yes | No | Stage a container first, then start it later |
| **docker start** | No | Yes | Re-run a previously created, still-existing container |
| **docker run** | Yes | Yes | Create a new instance from an image and run it immediately |
| **docker restart** | No | Yes, after stopping then starting | Restart an existing container, even while it is running |

Example creating a container without running it:

~~~bash
docker create --name batch-job alpine:3.20 sh -c 'echo "job started"; date'
docker ps -a --filter name=batch-job
~~~

The **batch-job** container is created in the `created` state. Start that object:

~~~bash
docker start -a batch-job
~~~

`start` uses the command configuration saved during `create`. It does not create a new container and does not take an image reference like `docker run`.

If you run:

~~~bash
docker run --name batch-job alpine:3.20 sh -c 'echo "another job"'
~~~

Docker attempts to create a new container named **batch-job**. Because that name is already taken by the existing container, the command reports a name conflict. To create a new instance, use a different name or remove the old container after confirming it is no longer needed.

## 3. Restarting a Stopped Container with docker start

After a container stops, inspect the list:

~~~bash
docker ps -a
~~~

Start it again by name or ID:

~~~bash
docker start batch-job
~~~

To view stdout and stderr in the current terminal, use the attach option:

~~~bash
docker start -a batch-job
~~~

For containers needing stdin kept open, combine with interactive:

~~~bash
docker start -ai interactive-shell
~~~

The **-a** option attaches container output to the terminal. **-i** keeps stdin open. Without attach, the process still runs according to its saved configuration; output can be read via **docker logs** if the application logs to stdout/stderr.

Check status after starting:

~~~bash
docker ps --filter name=batch-job
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}}' batch-job
~~~

If the main process completes quickly, the container may return to `exited` before you catch it with **docker ps**. This is normal for batch jobs or short commands. Use **docker ps -a**, **docker inspect**, and **docker logs** to examine the outcome.

## 4. Does Starting Again Preserve the Container and Its Data?

When starting a stopped container, Docker reuses the existing container object. Important characteristics:

- **Container ID stays the same:** it remains the exact same container object.
- **Writable layer is preserved:** filesystem changes written to the container's writable layer persist across stop and start.
- **Mounts are reattached:** volumes or bind mounts configured for the container are used when the container starts again.
- **Creation-time configuration is preserved:** environment variables, command, user, port mappings, network mode, and other options remain part of that container's configuration.
- **Process is recreated:** the main process starts fresh from the beginning per `Entrypoint`/`Cmd`; the old process does not resume from the exact instruction or memory state prior to stopping.

`start` does not restore the RAM state of a terminated process. If an application needs to resume interrupted work, the application itself must persist checkpoints or durable state in an appropriate store.

Example writing a file to the writable layer across stop/start:

~~~bash
docker create --name counter-demo alpine:3.20 sh -c 'echo "started" >> /tmp/start-count; cat /tmp/start-count'

docker start -a counter-demo
docker start -a counter-demo
~~~

The first run prints one **started** line. The second run prints two lines because **/tmp/start-count** remains in the same container's writable layer. The container ID does not change.

Inspect ID and state:

~~~bash
docker inspect --format 'id={{.Id}} status={{.State.Status}}' counter-demo
~~~

## 5. How Is Creating a New Container with docker run Different?

Each successful **docker run** invocation creates a new container object from the supplied image reference and configuration. The new container has:

- A new container ID.
- A fresh writable layer initialized from the image filesystem.
- Fresh process state.
- Creation-time configuration that may differ from the old container.
- New mounts and network attachments according to the provided flags.

Example:

~~~bash
docker run --name counter-new alpine:3.20 sh -c 'echo "started" >> /tmp/start-count; cat /tmp/start-count'
~~~

This creates the **counter-new** container. **/tmp/start-count** starts from the image's filesystem, so this run prints only one line. It does not see **counter-demo**'s writable layer.

Comparison of the two cases:

| Action | ID | Writable Layer | Creation-Time Configuration |
|---|---|---|---|
| Stop then start same container | Preserved | Preserved | Preserved |
| Restart same container | Preserved | Preserved | Preserved |
| Remove then run again from image | New | New | Taken from the new creation options |
| Run another container from same image | New | New | Can be declared differently |

The underlying image may be identical, yet containers are independent instances. Writes inside one container's writable layer are not automatically saved into the image and do not appear in a new container.

## 6. Stopping, Restarting, and Killing Containers

Stop commands behave differently:

| Command | Behavior |
|---|---|
| **docker stop** | Sends graceful stop signal (default SIGTERM), waits for grace period, then sends SIGKILL if the process has not exited |
| **docker kill** | Sends a signal to the process; defaults to SIGKILL, though another signal can be chosen |
| **docker restart** | Stops the container and starts the same container object again |
| **docker pause** | Freezes processes without terminating them |
| **docker unpause** | Resumes paused processes |

Stopping a running container:

~~~bash
docker stop --time 10 web-api
~~~

Docker sends `SIGTERM` and waits up to 10 seconds. The application can handle the signal to close connections, flush data, and exit orderly. If time expires before the process exits, the engine sends `SIGKILL`.

Restarting a running or stopped container:

~~~bash
docker restart --time 10 web-api
~~~

`restart` performs a stop-and-start cycle on the same container. It does not create a new ID or reset the writable layer. If the container is already stopped, `restart` starts it again.

Avoid using **docker kill** as the default way to stop normal applications, because `SIGKILL` gives processes no chance to clean up. It is useful for terminating unresponsive processes or sending a specific signal.

## 7. Why Does a Container Exit Again After Being Started?

`start` simply launches the configured command. If the main process finishes or errors out, the container transitions back to `exited`. Common causes:

- The container command is a one-off task that completed.
- Wrong `Entrypoint` or `Cmd` path or arguments.
- Missing required environment variables or configuration.
- External dependencies are not ready, such as a database or message broker.
- Application cannot read/write a path due to permissions or mounts.
- Process was terminated by the OOM killer after exceeding memory limits or host RAM exhaustion.
- Application received a termination signal or exited on error.

Inspect state and exit code:

~~~bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  web-api
~~~

Read logs:

~~~bash
docker logs --tail 100 --timestamps web-api
~~~

Inspect start and finish timestamps:

~~~bash
docker inspect --format \
  'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  web-api
~~~

Exit code `0` normally indicates successful termination, yet for a continuous service, exiting with `0` immediately after start can still be unintended behavior. Non-zero exit codes normally indicate errors, though logs and the application's contract must be checked to determine the exact cause.

## 8. Changing Configuration: When to Start vs. Recreate?

A container stores its creation-time configuration. **docker start** does not accept arbitrary creation flags like environment variables, port mappings, volume mounts, or network mode. To change those settings, you generally must create a new container from the image with the new options.

For example, suppose a container was created with:

~~~bash
docker run -d --name web-api \
  -e APP_MODE=production \
  -p 8080:8080 \
  my-web-image:1.0
~~~

To change **APP_MODE** or the port mapping, stop and remove the old container after handling any data to retain, then create a new container:

~~~bash
docker stop web-api
docker rm web-api
docker run -d --name web-api \
  -e APP_MODE=staging \
  -p 8081:8080 \
  my-web-image:1.0
~~~

Before removing a container, verify that data to preserve resides in a volume or bind mount. Certain resource limits and restart policies can be updated using **docker update**, whereas core creation settings such as image, command, port bindings, and mounts cannot be arbitrarily changed via `start`.

When an image tag is updated on a registry, existing containers remain bound to the image ID they were created from. Starting an old container does not pull a new image or switch the container to a newer image. To deploy a new image, pull the desired image and create a new container from the chosen reference/digest.

## 9. Restart Policies Are Not the Same as docker restart

Docker supports restart policies so the engine automatically decides whether to restart a container after its process exits or the daemon restarts. Policies are configured at container creation or updated via **docker update**.

Common values:

| Policy | Behavior |
|---|---|
| **no** | Does not restart automatically; this is the default |
| **on-failure[:max-retries]** | Restarts when the process exits with a non-zero error code; retries can be capped |
| **always** | Always attempts to restart when the container stops; also applies when the daemon restarts |
| **unless-stopped** | Automatically restarts unless the container was intentionally stopped by an operator |

Example creating a service with a policy:

~~~bash
docker run -d --name api-service \
  --restart unless-stopped \
  my-api:1.0
~~~

Inspect configured policy:

~~~bash
docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' api-service
~~~

Update the policy of an existing container:

~~~bash
docker update --restart on-failure:5 api-service
~~~

A restart policy is an automatic engine mechanism, whereas **docker restart** is a manual command requesting an immediate stop-and-start cycle. Policies do not replace health checks, monitoring, or application-level error handling. If an application fails repeatedly, a policy can cause continuous restarts; read logs and resolve the root cause.

## 10. What About Containers with --rm?

The **--rm** option tells Docker to remove the container automatically once its process ends. This suits short tasks, test containers, or utility commands:

~~~bash
docker run --rm alpine:3.20 echo "one-time task"
~~~

Once the command finishes, the container object and writable layer are cleaned up. Because the object is gone, **docker start** cannot be used to re-run that container. To run the task again, execute **docker run** to create a new container.

For data needing persistence, attach a volume:

~~~bash
docker volume create job-data
docker run --rm -v job-data:/data alpine:3.20 \
  sh -c 'date >> /data/runs.log; cat /data/runs.log'
~~~

The container may be deleted after running, yet the volume persists under its own lifecycle. Manage and back up volumes according to application requirements; **--rm** does not mean data inside named volumes is automatically deleted.

## 11. Hands-On Workflow Comparing start and run

The following lab demonstrates that `start` preserves the writable layer while `run` creates a fresh layer. Run in a lab environment with Docker Engine:

### Step 1: Create a Container Without Running It

~~~bash
docker create --name lifecycle-demo alpine:3.20 \
  sh -c 'echo started >> /tmp/count.txt; cat /tmp/count.txt'
~~~

Inspect status:

~~~bash
docker inspect --format '{{.State.Status}}' lifecycle-demo
~~~

Expected result is **created**.

### Step 2: Start Twice

~~~bash
docker start -a lifecycle-demo
docker start -a lifecycle-demo
~~~

The first run prints one line **started**; the second prints two lines. This shows the same container object and writable layer are reused across runs.

### Step 3: Create a New Container from the Same Image

~~~bash
docker run --name lifecycle-demo-new alpine:3.20 \
  sh -c 'echo started >> /tmp/count.txt; cat /tmp/count.txt'
~~~

The new container prints only one line because its writable layer was freshly created from the image. It does not inherit **/tmp/count.txt** from the old container.

### Step 4: Compare IDs and Clean Up

~~~bash
docker inspect --format '{{.Name}} {{.Id}}' lifecycle-demo lifecycle-demo-new
docker rm lifecycle-demo lifecycle-demo-new
~~~

The two containers have different IDs. Repeatedly calling `start` on **lifecycle-demo** does not change its ID; `run` creating **lifecycle-demo-new** creates a new instance. After observing, remove the lab containers to release the objects and writable layers.

## 12. Checklist for Choosing the Right Operation

Before running a command, identify the goal:

- Container is stopped and needs to run again with the exact same configuration: use **docker start**.
- Container is running and needs a stop-and-start cycle with the same configuration: use **docker restart**.
- Need a fresh instance from an image: use **docker run**.
- Need to stage a container without starting it yet: use **docker create**, then **docker start**.
- Container is paused: use **docker unpause**.
- Need to change environment variables, port mappings, mounts, or command: recreate the container with the new settings.
- Container used **--rm** and finished: create a new container with **docker run**.
- Need data to survive removal/recreation: store it in a volume or durable storage.
- Container starts and exits immediately: check `State`, `ExitCode`, `OOMKilled`, and logs before retrying.
- Need automatic recovery after process exit: select an appropriate restart policy and monitor for crash loops.

## Conclusion

**docker start** re-launches an existing container object, keeping its ID, creation-time configuration, and writable layer while starting the main process anew. **docker run** creates a new container from an image and launches it, resulting in a new ID and a new writable layer. **docker restart** stops and starts the same container, whereas restart policies control automatic engine behavior. When core settings change or a newer image is needed, create a new container and ensure persistent data lives on volumes or storage with an independent lifecycle.
