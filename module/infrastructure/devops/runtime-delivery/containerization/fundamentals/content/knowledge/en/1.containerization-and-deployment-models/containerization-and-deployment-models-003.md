# Distinguishing Image, Container, and Registry in the Application Lifecycle

In the **Containerization Fundamentals and Choosing Deployment Models** chapter, the three concepts of image, container, and registry form the foundation for packaging, distributing, and running applications. For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, data layers, runtimes, namespaces, and cgroups, as well as how to build, distribute, and run images, and manage networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on clarifying the roles of image, container, and registry throughout that entire workflow.

The key takeaway is: **an image is the software package used to create a runtime environment; a container is an instance created from an image and managed by a runtime; and a registry is the place that stores and distributes images**. The three components are closely related but handle three distinct jobs.

After this lesson, learners can:

- Explain what an image, a container, and a registry are, and what each stores or manages.
- Describe the relationship between Dockerfile, image, container, and registry.
- Distinguish between data stored in an image, a container's writable layer, and data stored on a volume.
- Perform the basic workflow: build an image, run a container, tag it, push to a registry, and pull it to another environment.
- Choose appropriate image references for development, testing, and deployment.

## 1. Image: the distributable application package

A **container image** is a content-immutable package containing the filesystem needed to launch an application along with metadata describing how to run it. An image typically includes:

- Application code and required assets.
- Libraries, dependencies, and part of an operating system's user space, such as utilities or system libraries.
- Default settings such as working directory, default environment variables, process user, entrypoint, and command.
- Identification metadata and filesystem layer structure.

An image does not contain the host operating system's kernel. Linux containers typically use the host machine's Linux kernel and rely on kernel isolation mechanisms to run processes. This is an important difference between containers and virtual machines.

An image is produced from a source describing the packaging process, usually a Dockerfile or an equivalent build configuration. For example:

~~~dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
EXPOSE 80
~~~

In this example:

- **FROM** selects an existing base image.
- **COPY** copies the website content into the new image's filesystem.
- **EXPOSE** records the port the application is expected to listen on. This instruction is metadata documenting the port; by itself, it does not open a port on the host machine.

During a build, the builder reads the Dockerfile and build context (the directory or files provided to the build process) and creates an image with a name and tag chosen by the builder. Local images can be viewed with:

~~~bash
docker build -t web-demo:1.0.0 .
docker image ls
docker image inspect web-demo:1.0.0
~~~

The dot at the end of the build command specifies the current directory as the build context. Unnecessary files should be excluded from the context using **.dockerignore**; this reduces the data sent to the builder, prevents accidentally including sensitive files in the build process, and improves cache utilization.

### Images are made up of layers

An image is typically organized into multiple filesystem **layers**. Build operations that modify the filesystem, such as installing packages or copying files, can create layers. Layers are stacked in order to form the image's final filesystem.

A simple example:

1. The base image provides user space and foundational libraries.
2. The next layer adds application dependencies.
3. Another layer places built source code or application artifacts into the image.

Layers can be shared across multiple images if their contents are identical. As a result, builders and target machines can reuse existing data instead of downloading or recreating the entire image. Caching also shortens build times when inputs for earlier steps have not changed.

An image manifest describes the image structure and references the configuration and layers. In the OCI ecosystem, components are typically identified by content-based digests. Content-addressable organization enables integrity verification and layer reuse.

Images are treated as immutable in deployment workflows: when a new version of an application is needed, you normally build a new image rather than modifying the contents of an image currently in use. A tag can be updated to point to a different image, whereas the content itself is identified by its digest.

## 2. Container: a runnable instance created from an image

A **container** is an instance created by a runtime from an image, accompanied by specific runtime configuration and its own lifecycle state. When launching a container, the runtime prepares the filesystem, process configuration, networking, mounts, and required isolation mechanisms, then starts the process inside the container.

A container typically has:

- A reference to the image used to create it.
- Runtime configuration such as environment variables, ports, networking, resource limits, and restart policy.
- One or more processes, usually organized around the main application process.
- Its own writable layer to store filesystem changes occurring at runtime.
- A state such as created, running, paused, or stopped, depending on the runtime.

The image provides the filesystem and default configuration. When creating a container, an operator can override certain defaults—for example, passing environment variables, choosing a different command, attaching volumes, or setting CPU and memory limits. Thus, two containers created from the same image can still run with different configurations.

### Containers have their own writable layer

Image layers are normally used in read-only mode. The runtime adds a writable layer for each container. When a process creates, modifies, or deletes files in the container's filesystem, those changes are recorded in this writable layer according to the storage driver used by the runtime.

This leads to three consequences:

1. Multiple containers can share the read-only layers of the same image.
2. Changes in one container's writable layer do not automatically alter the original image or another container's writable layer.
3. When a container is deleted, its private writable layer is typically deleted with it. Data that needs to survive across container recreations must be stored on a volume or an appropriate storage system.

Therefore, a container's writable layer should not be treated as persistent storage for application data. Databases, user-uploaded files, or data that must survive container replacement should be placed on volumes, bind mounts, or external storage services. Images should contain the application and dependencies; operational data should have its own lifecycle.

### How are containers isolated?

A container is not a miniature virtual machine with its own kernel. On Linux, containers are processes running on the host kernel, isolated and constrained by kernel mechanisms, most notably:

- **Namespaces** create isolated views for resources such as process IDs, networking, mounts, hostname, and user IDs. As a result, processes in a container can see an isolated process space or network according to configuration.
- **Cgroups** group processes and enforce monitoring, allocation, or limits on resources such as CPU and memory.
- **Capabilities, seccomp, and OS security mechanisms** can restrict the privileges a process is allowed to use.

The runtime sets up these mechanisms according to the container configuration. They isolate the application at the process and resource level, but do not create an independent kernel boundary like a virtual machine. Hence, container security still depends on kernel patching, runtime configuration, process privileges, and access restrictions.

In a common Docker architecture, the Docker CLI sends requests to Docker Engine; Engine coordinates with containerd to manage container and image lifecycles; and an OCI runtime such as **runc** handles creating the low-level container process environment. This is a common implementation, not a mandatory definition for every container platform.

## 3. Registry: where images are stored and distributed

A **container registry** is a service that stores and distributes images. Registries enable development teams, CI/CD systems, and deployment servers to exchange the same packaged artifacts.

A registry typically organizes data by:

- **Registry host**: service address, optionally with a port, e.g. **registry.example.com**.
- **Namespace or organization**: the group owning the repository, e.g. **team**.
- **Repository**: a group of images related to one application, e.g. **catalog-api**.
- **Tag**: a human-readable name referencing a version or release stream, e.g. **1.4.2**, **staging**, or **latest**.
- **Digest**: a content-based identifier, typically formatted as **sha256:...**, used to reference exact manifest content.

A full image reference may look like:

~~~text
registry.example.com/team/catalog-api:1.4.2
~~~

Here, **registry.example.com** is the registry, **team** is the namespace, **catalog-api** is the repository, and **1.4.2** is the tag.

A registry does not run applications and does not manage the state of running containers. A registry stores image components so clients can push or pull them. Creating and running containers happens on a machine or platform equipped with a container runtime.

Registries can be public or private services. Private registries often integrate authentication, per-repository authorization, artifact retention policies, vulnerability scanning, or image provenance controls. Users need appropriate permissions to pull from or push to protected repositories.

### Tags and digests have different meanings

Tags are human-readable and convenient for releases. However, a tag can be updated to point to different image content. For example, **web-demo:stable** might point to one digest today and to a different digest after the next push.

The **latest** tag is also just an ordinary tag. It does not automatically guarantee that the referenced image is the newest in time, stability, or quality. When a Docker command omits a tag, the client usually defaults to the **latest** tag; that does not mean the registry automatically selects the best version.

A digest identifies specific content. When reproducible deployments are needed and you want to pinpoint the exact artifact that was tested, you can reference an image by digest:

~~~text
registry.example.com/team/catalog-api@sha256:<digest>
~~~

In release workflows, clear version tags help humans track releases, while digests identify the exact content deployed. You should record the digest of the tested artifact so you can cross-check or redeploy the exact same content.

## 4. Comparing image, container, and registry

| Criterion | Image | Container | Registry |
|---|---|---|---|
| Role | Packages the application and filesystem environment | Creates and manages the application's runtime environment | Stores and distributes images |
| Primary contents | Layers, configuration, and metadata | Runtime config, process(es), state, and private writable layer | Repositories, manifests, layers, and reference metadata |
| Where it exists | Can reside in local cache or a registry | On a host/platform with a runtime | Registry service |
| Directly runs the application? | No | Yes, via the runtime | No |
| Lifecycle | Build, tag, push, pull, remove local copy | Create, start, stop, restart, remove | Create repository, push/pull, manage tags and retention policies |
| How it is identified | Repository name, tag, or digest | Container name or ID | Host and repository |
| Data changes at runtime | Image content remains unchanged per digest | Container's writable layer can change | Tags can be updated; image content is identified by digest |

You can remember this with three questions:

- **Image** answers: what files and default settings are needed to create the runtime environment?
- **Container** answers: what application is running, with what configuration and state?
- **Registry** answers: where are images stored so machines or pipelines can fetch them?

## 5. Relationships in the application lifecycle

A container deployment workflow typically goes through the following steps:

~~~mermaid
flowchart TD
    A["Source code and dependencies"] --> B["Dockerfile and build context"]
    B --> C["Build image"]
    C --> D["Test and scan image"]
    D --> E["Tag version"]
    E --> F["Push image to registry"]
    F --> G["Deployment host pulls image"]
    G --> H["Runtime creates container"]
    H --> I["Application runs and is monitored"]
    I --> J["Stop, replace, or update container"]
~~~

Meaning of each step:

1. **Application development**: source code and dependencies are managed in version control.
2. **Packaging definition**: Dockerfile specifies the base image, files to copy, and default startup command.
3. **Build image**: the builder creates the image from the Dockerfile and build context. Cache can be reused if step inputs are unchanged.
4. **Verify image**: the development team tests runs, checks configuration, scans for vulnerabilities, and verifies the application starts properly.
5. **Tagging**: the image is named after a release version or commit hash.
6. **Push**: the client sends the manifest and required layers to the registry. Layers already present in the registry can be reused.
7. **Pull**: the deployment host downloads the image from the registry. If the image or layers are already in the local cache, the client can avoid re-downloading that data.
8. **Create container**: the runtime uses the pulled image along with environment configuration to create and start the container.
9. **Operation**: the system monitors logs, health, resources, networking, and mounted data.
10. **Update or terminate**: deploy a new version with a new container, shift traffic using an appropriate strategy, then stop and remove the old container when safe.

The registry serves as the artifact exchange point between build environments and runtime environments. One image can be used to create multiple containers across different hosts. A container can be deleted and recreated from the same image, provided the application's configuration and persistent data are properly managed.

## 6. Hands-on: build, run, push, and pull an image

The example below packages a static website with Nginx. Suppose the working directory has the structure:

~~~text
web-demo/
├── Dockerfile
└── site/
    └── index.html
~~~

Dockerfile contents:

~~~dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
EXPOSE 80
~~~

### Step 1: Build the image

Run the command inside the **web-demo** directory:

~~~bash
docker build -t web-demo:1.0.0 .
~~~

This command instructs the builder to create an image and assign the local name **web-demo** with tag **1.0.0**. Inspect the image:

~~~bash
docker image ls
docker image inspect web-demo:1.0.0
~~~

The image is now in Docker's local image store on the build machine. A registry is not needed yet if you only run the image on this same machine.

### Step 2: Create and run the container

~~~bash
docker run -d --name web-demo -p 8080:80 web-demo:1.0.0
~~~

Meaning of the flags:

- **-d** runs the container in detached (background) mode.
- **--name web-demo** gives the container an easily recognizable name.
- **-p 8080:80** maps port 8080 on the host to port 80 inside the container.
- **web-demo:1.0.0** is the image used to create the container.

Then:

~~~bash
docker ps
docker logs web-demo
docker inspect web-demo
~~~

If the website serves the expected content, it can be accessed at **http://localhost:8080** from the host machine. Distinguish between **EXPOSE 80** in the Dockerfile and **-p 8080:80** at runtime: **EXPOSE** documents the port the application expects to use, while **-p** actually configures port mapping from the host into the container.

The **docker run** command creates a new container and starts it. If a container already exists in a stopped state, use **docker start web-demo** to start that container again. **docker stop web-demo** stops the container while preserving the container object and its writable layer; **docker rm web-demo** deletes the container object.

### Step 3: Tag with the registry address and push

Suppose the team has push access to the registry at **registry.example.com**, repository **team/web-demo**:

~~~bash
docker tag web-demo:1.0.0 registry.example.com/team/web-demo:1.0.0
docker login registry.example.com
docker push registry.example.com/team/web-demo:1.0.0
~~~

**docker tag** creates an additional name reference for an existing image. It does not rebuild the image. **docker login** authenticates with the registry; credentials should be managed through the environment's security mechanism and not written into Dockerfiles or source code. **docker push** uploads the image to the specified repository.

After a successful push, other machines with repository access can download the image. The registry distributes the image, while containers are only created when a runtime on a target machine executes a run command.

### Step 4: Pull and run on another machine

On the deployment machine:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/web-demo:1.0.0
docker run -d --name web-demo -p 8080:80 registry.example.com/team/web-demo:1.0.0
~~~

The target machine does not need the source code or Dockerfile to run the pushed image. It needs a compatible runtime, registry access permissions, appropriate runtime configuration, and any external resources outside the image required by the application.

### Step 5: Stop and clean up the test environment

~~~bash
docker stop web-demo
docker rm web-demo
~~~

These two commands stop and remove the container. The image may still remain in the local image store. If the test image is no longer needed, it can be removed separately with:

~~~bash
docker image rm web-demo:1.0.0
~~~

Removing a container and removing an image are two distinct operations. Before cleaning up a live environment, confirm that the container is no longer serving traffic and that data to be retained has been stored in a persistent location.

## 7. Application in CI/CD pipelines and deployment environments

In a CI/CD pipeline, the workflow is typically automated as follows:

1. Check out source code at a specific commit.
2. Run required tests and quality checks.
3. Build the image from the Dockerfile.
4. Scan the image and check security policies.
5. Apply a traceable tag, such as a release version or commit SHA.
6. Push the image to the registry.
7. Deploy the tested image to the target environment.
8. Verify health and readiness; if an incident occurs, redeploy a previously verified artifact.

A useful principle is **build once, deploy the same artifact across environments**. For example, an image built and tested in an integration environment can be promoted to staging and then production using the same digest. Each environment injects its own runtime configuration such as service URLs, environment variables, secrets, and volumes. This approach reduces the risk of each environment accidentally running an image built from different inputs.

Recommended practices to apply:

- Use meaningful, traceable tags such as version numbers or commit SHAs. Avoid relying solely on mutable tags like **latest**.
- Record the digest of tested and deployed images. For strict reproducibility requirements, reference images by digest.
- Use private registries and grant least-privilege permissions to pipelines, developers, and deployment hosts.
- Never place passwords, tokens, private keys, or environment secrets into image layers. Files deleted in a later layer can still exist in an earlier layer.
- Prefer small, maintained base images from clear sources; scan for vulnerabilities per organizational policy.
- Run processes as an unprivileged user whenever possible; grant only the capabilities and filesystem permissions actually needed.
- Store persistent data on volumes or separate storage services. Do not rely on the container's ephemeral writable layer.
- Use **.dockerignore** to exclude unnecessary files and prevent secrets or local build artifacts from entering the build context.
- Set CPU and memory limits and restart policies appropriate for load and operational requirements.
- Maintain retention, old-tag cleanup, and registry access revocation procedures to control costs and attack surface.

## 8. Common confusions

**"Image and container are the same thing."** An image is an artifact used to create an execution environment. A container is an entity created from an image with its own configuration, state, and writable layer. One image can produce multiple containers.

**"A stopped container has been deleted."** Stopping only terminates the process or transitions the container state. The container object can still exist and be started again. Deleting the object requires a remove operation.

**"Removing a container also removes the image."** The two resource types have separate lifecycles. Removing a container usually removes that container's writable layer, but does not remove the image from the local image store or the registry.

**"Data written inside a container is always preserved."** Data in a container's writable layer is tied to the container lifecycle. When the container is removed, that writable layer is usually lost. Data that must be kept has to be mounted from a volume or stored in an external system.

**"A registry is where containers run."** A registry distributes images. The runtime on a host or deployment platform is what creates and runs containers.

**"The latest tag is always the newest version."** **latest** is just a tag name that may or may not be updated. To know exactly which image is running, inspect the digest or deployment metadata.

**"EXPOSE automatically opens a port on the host."** **EXPOSE** only records the application's expected port in image metadata. To publish a port on a Docker host, you must configure port mapping when creating the container or configure corresponding networking on the deployment platform.

**"Containers have their own kernel like virtual machines."** Typical Linux containers share the host's kernel and use namespaces, cgroups, and security mechanisms to isolate processes. Virtual machines provide a guest OS kernel inside a hypervisor-managed virtual machine.

## 9. Knowledge check

Try explaining or working through the following scenarios:

1. An image **catalog-api:2.3.0** is used to create three containers. If one container writes a new file into its filesystem, do the other two containers and the original image automatically receive that file? Explain based on the container's writable layer.
2. A deployment machine has pulled an image from a registry. If the registry becomes temporarily unreachable, does the running container automatically stop immediately? Distinguish the roles of the registry and the runtime in your answer.
3. A development team pushes a new image to the same **stable** tag. Why is looking only at the tag insufficient to prove that two deployments use the exact same artifact?
4. An application needs to retain user-uploaded files across multiple container updates. Where should the files be stored, and why is the container's writable layer unsuitable?
5. Given the command **docker run -d --name api -p 9000:8080 registry.example.com/team/api:2.3.0**, identify the image, container name, host port, and container port.
6. Why cannot a registry replace a container runtime? State the distinct responsibilities of each component in the build and deployment workflow.

A good answer identifies the exact object being discussed: packaging artifact, running entity, or distribution service. When troubleshooting issues, check the image reference and digest, registry access permissions, container creation configuration, process logs, networking, volumes, and resource limits in turn.

## 10. Key takeaways

- An **image** packages the filesystem, dependencies, and metadata needed to create an execution environment. Images are organized into layers and can be identified by tag or digest.
- A **container** is an entity created by a runtime from an image, with its own configuration, processes, state, and writable layer. Linux containers typically share the host kernel and use namespaces and cgroups for isolation and resource limiting.
- A **registry** stores and distributes images across development machines, pipelines, and deployment environments. A registry does not directly run applications.
- In the application lifecycle, teams build images, verify, tag, and push them to a registry; deployment hosts pull images and the runtime creates containers.
- Environment configuration and persistent data must be managed separately from images so applications can be redeployed, updated, and recovered consistently.
