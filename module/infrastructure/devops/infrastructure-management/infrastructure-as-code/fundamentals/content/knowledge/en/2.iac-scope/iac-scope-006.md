# Boundaries Between Operating System Configuration, Machine Images, and Application Configuration

When using Infrastructure as Code (IaC), teams can create virtual machines, networks, disks, and foundational resources with code. However, a newly created virtual machine is not yet a server ready to serve an application. The operating system still needs to be configured, software needs to be installed, and the application needs to receive configuration tailored to its runtime environment.

Three groups of tasks commonly appear in that workflow: **operating system configuration**, **machine images**, and **application configuration**. They are closely related, yet have different lifecycles, owners, and change cadences. Defining clear boundaries helps teams know what to package ahead of time, what to configure at boot, and what must be supplied when the application runs.

In the DEVOPS_IAC_FUNDAMENTALS module, this delineation supports the goals of organizing IaC code, managing dependencies and state, reproducing environments consistently, and integrating testing and safe deployment into CI/CD.

## 1. Three concepts and core responsibilities

### 1.1. Operating system configuration

Operating system configuration defines how a server behaves at the OS level. Common settings include:

- Users, groups, access permissions, and authentication policies.
- Software packages, system libraries, and runtime versions installed on the machine.
- Background services, startup behavior, resource limits, and dependencies between services.
- Kernel parameters, sysctl, file descriptor limits, and host-level network settings.
- Local firewall, SSH, certificates, time synchronization, logging, and monitoring.
- Mount points, filesystem permissions, and patch update policies.

These settings typically apply to a class of servers or a machine role, such as web servers, worker nodes, or database servers. Operating system configuration establishes the underlying environment used by the application process.

Operating system configuration can be applied when building a machine image, during first boot, or after the machine is already running. Configuration management tools such as Ansible, Puppet, or Chef are often used to apply these settings repeatably. Some platforms also support policy-based configuration and remote server management.

### 1.2. Machine images

A machine image is a prepared template used to instantiate a computer or virtual machine. Depending on the platform, an image can include the operating system, partitions and filesystems, software packages, libraries, runtimes, monitoring agents, and tested baseline settings.

Instead of reinstalling the entire operating system and base packages each time a machine is created, a team can create a golden image, test it, and use that image version across many machines. Image-building tools such as Packer can automate image creation from a defined input configuration.

A machine image is a **versioned artifact**. A released image should be identified by an immutable version or ID, along with provenance information and test results. When OS patching or base runtime upgrades are needed, the team builds and releases a new image and deploys replacements according to plan.

A machine image does not necessarily contain all application software. Some teams bake the application into the image so every release produces a new image; others include only the OS, agents, and base runtime in the image and deploy the application after the machine is created. Both approaches can be valid if boundaries are clearly defined and the release process is reproducible.

### 1.3. Application configuration

Application configuration controls the behavior of software within a specific environment. Examples include:

- Dependent service addresses, database hostnames, and connection ports.
- Log levels, timeouts, maximum connections, and concurrency limits.
- Feature flags, operational modes, queue names, and business parameters.
- Bucket names, namespaces, API endpoints, or data regions used by the application.
- Credentials and access keys the application needs to connect to services.

Part of the configuration can be stored alongside source code as safe defaults or a schema. Values that vary by environment are typically supplied at deployment time or runtime via environment variables, configuration files, configuration management services, or dedicated APIs.

Regular configuration must be distinguished from secrets. Endpoints or log levels are usually not secrets, whereas passwords, tokens, private keys, and connection strings with credentials must be protected. Secrets should be stored in a secret manager or equivalent secrets management system and supplied to the application based on appropriate identity. Secrets should not be baked into machine images or committed to source repositories.

## 2. Comparing boundaries by lifecycle and change timing

| Criterion | Operating system configuration | Machine image | Application configuration |
| --- | --- | --- | --- |
| Primary target | Operating system and host background services | Template used to instantiate machines | Behavior of the application process |
| Typical contents | Users, packages, services, kernel, firewall, mounts | Installed OS, patches, agents, runtimes, and baseline settings | Endpoints, timeouts, feature flags, log levels, business parameters |
| Application timing | During image build, at boot, or across machine lifecycle | Before creating machines from the image | At deployment time or when the application starts/runs |
| Typical change cadence | Following platform, security, and machine role policies | Following patch cycles, base upgrades, and image releases | Following application releases or per-environment changes |
| Impact scope | One machine or a group of machines sharing a role | New machines created from that image version | One application, service, or environment |
| Common owner | Platform or systems operations team | Platform and image release team | Development or service operations team |
| Verification method | Checking machine state, services, and OS policies | Scanning, testing, and verifying image metadata | Validating schema, values, connectivity, and application behavior |

This is a classification by responsibility and lifecycle, not three rigid technical walls. For instance, a monitoring agent can be installed into the image to ensure every machine has the agent from the start; the agent's endpoint configuration can still be supplied at boot. An application can be packaged inside an image, while environment-specific values still need to be passed at runtime.

What matters is identifying **what is stable and shared**, **what varies by environment**, and **what must change independently of the application artifact**.

## 3. Choosing where configuration lives based on change characteristics

A sound boundary decision should consider at least five factors:

1. **Change frequency:** components that change infrequently and are shared across many machines may fit well in an image. Values that change often should be supplied separately.
2. **Dependency level:** settings needed before the OS or agents can operate may belong in the image or bootstrap step. Configuration dependent on the target environment is often only known at deployment time.
3. **Reusability:** if multiple environments need the same OS foundation, a standard image avoids inconsistent setups across machines.
4. **Sensitivity:** authentication data and secret keys must be managed through appropriate provisioning and revocation mechanisms, never hardcoded into images.
5. **Ownership and recoverability:** the team responsible for a component needs a way to test, release, observe, and roll back changes to that component.

The following guiding rules can be used:

- Place in the machine image stable, tested foundational components that must be uniform across every machine created from that image.
- Manage separately operating system configurations that must vary by machine role, security policy, or individual environment state.
- Supply application configuration at deployment or runtime if values depend on the environment, need to change independently of releases, or require centralized management.
- Supply secrets from a secrets management system when the machine or application has an appropriate identity; limit permissions and credential lifetimes.

Do not turn these rules into rigid restrictions. For example, if a small application is released together with a specialized OS in an immutable image, baking the application artifact into the image can enable synchronized deployment. However, endpoints, secrets, and values that differ across environments should still be separated.

## 4. Common deployment patterns

### 4.1. Baking base configuration into machine images

In the image baking pattern, an image build pipeline installs the OS, patches, base packages, runtimes, and required agents. The image is then security-scanned, tested, and released with a specific version.

Basic flow:

~~~mermaid
flowchart TD
    A["Base config and package versions"] --> B["Image build pipeline"]
    B --> C["Scan and test image"]
    C --> D["Release versioned image"]
    D --> E["IaC creates machines from image"]
    E --> F["Minimal bootstrap"]
    F --> G["Deploy app and environment config"]
    G --> H["Service health checks"]
~~~

The advantages of this approach are faster machine startup, more consistent baseline state, and the ability to test images before using them in production. When rollback is needed, the team can launch machines from a previous image version provided that version is still supported and service data is handled appropriately.

In return, every patch or upgrade to a component inside the image may require building, testing, and releasing a new image. Therefore, the pipeline must automate image builds, record artifact provenance, scan vulnerabilities, and manage old version lifecycles. Never modify a released image in place and keep reusing the same ID as though its contents had not changed.

Images should contain components that are safe to share. Do not put private keys, environment passwords, long-lived tokens, user data, or configuration valid only for one specific machine into an image.

### 4.2. Configuring machines on first boot

Some settings can only be determined after the platform provisions the machine—such as registering the machine with a management system, attaching environment tags, fetching network configuration, or starting an agent with the machine's identity. User data, cloud-init, or equivalent bootstrap tools are commonly used for this initial work.

Bootstrap should be concise and safe to rerun if invoked again. It can verify version, connect to management services, register the machine, and trigger the next configuration step. Complex installations that need version control or long-term state convergence should usually be delegated to a configuration management tool or image pipeline.

Bootstrap can fail because networking is not ready yet, external services do not respond, or permissions have not propagated. Therefore, include timeouts, bounded retries, sufficient diagnostic logs, and a completion status signal. Do not treat a VM being in the `running` state as proof that bootstrap has finished.

### 4.3. Managing OS configuration after machine creation

With the configuration management pattern, IaC creates foundational resources and machines from a base image. Then a tool such as Ansible, Puppet, or Chef applies the desired OS state: creating users, installing packages, configuring services, updating parameters, and applying security hardening.

A good configuration should be idempotent: running multiple times with the same inputs brings the machine to the same desired state without making unnecessary changes. Idempotency simplifies failure recovery and drift detection.

This pattern works well when OS configuration changes independently of images, or when managing a fleet of existing machines. However, if machines are edited manually over time, environments can gradually diverge. Teams need scheduled configuration runs, state verification, version tracking, and a machine replacement process when major foundational changes occur.

### 4.4. Supplying application configuration at deployment or runtime

An application artifact should be built and tested once, then deployed across multiple environments. Each environment provides its own values through managed configuration: endpoints, queue names, log levels, feature flags, or resource limits.

There are two common delivery approaches:

- **At deployment or startup:** the pipeline or orchestration system generates configuration files, environment variables, or startup arguments for the application version.
- **At runtime:** the application fetches configuration from a configuration management service or secret manager using the workload's identity. This supports independent updates, though the application must define refresh behavior, caching, and handling when the config service is temporarily unavailable.

Configuration schemas and validation rules should be checked before deployment. The application should reject invalid values in an easily diagnosable way, rather than starting with missing configuration or silently falling back to unsafe defaults.

## 5. Boundaries in container environments

With containers, boundaries are structured differently from virtual machines, though the principles remain similar:

- Container images typically hold the application, runtime, and dependencies required to run the application.
- Environment-specific configuration is injected when creating the workload or running the container.
- Secrets are supplied through the platform's secrets management mechanism or secret manager integration.
- Host kernel, node, networking, storage, and node agent configurations belong to the container platform layer or node operating system.

For example, an API service image can contain the binary, libraries, and required public CA certificates. When running in staging or production, the workload receives the database endpoint and log level appropriate to the environment. Database credentials are supplied separately from a secret manager.

In Kubernetes, a ConfigMap is typically used for non-sensitive configuration data, while a Secret is the object intended for sensitive data. Using a Secret object does not automatically solve all security concerns: access permissions, encryption at rest according to cluster capabilities, namespace isolation, and keeping secrets out of logs or broadly shared manifests must still be configured.

Do not embed production configuration into a container image. Doing so forces the same application version to be built separately per environment, making it harder to test and correlate artifacts between staging and production.

## 6. Practical example: deploying a web service on virtual machines

Suppose a team needs to deploy a web service consisting of application servers, a load balancer, and a managed database. Responsibilities can be assigned across layers as follows:

| Component | Appropriate management place | Example |
| --- | --- | --- |
| Infrastructure | IaC code | Networks, subnets, firewalls or security groups, VMs, load balancer, IAM roles, and database references |
| Machine image | Image build pipeline | Patched OS, pinned runtime version, monitoring agent, tested baseline configuration |
| Role-based OS configuration | Configuration management or bootstrap | Service user, directory permissions, file limits, background services, logging config, and hardening |
| Application artifact | Build and release pipeline | Application package with an explicit version or digest |
| Application configuration | Per-environment configuration system | Database endpoint, queue names, log levels, and timeouts |
| Secrets | Secret manager | Passwords or connection tokens, signing keys, and required credentials |

The deployment workflow can proceed as follows:

1. The image pipeline builds a new machine image version from managed OS configuration, installs required base packages, scans for vulnerabilities, and tests system services.
2. IaC references the released image version to create networks, access rules, virtual machines, workload identities, and related resources.
3. When a machine boots, bootstrap registers the machine with the management system and confirms foundational prerequisites are ready.
4. The configuration management tool applies role-specific OS settings if those settings are not baked into the image.
5. The release pipeline deploys the tested application artifact and supplies environment-specific configuration.
6. The application retrieves secrets using its assigned identity, then the pipeline runs smoke tests, checks the health endpoint, and verifies connectivity to dependencies.

When changing the application's log level, the team can update application configuration and test how the value is reloaded. When kernel patching or base agent updates are required, the team builds a new image and replaces machines using an appropriate deployment strategy. When changing a firewall policy, the team updates IaC code, reviews the plan, and applies it. Each change follows the lifecycle of the component responsible for it.

## 7. Organizing code and pipelines by boundary

Clear boundaries should be reflected in repository and pipeline structure. A reference structure:

~~~text
infrastructure/
  environments/
    staging/
    production/
  modules/
    network/
    compute/
    identity/

images/
  base-linux/
  web-runtime/

os-config/
  roles/
    web-server/
    monitoring-agent/

applications/
  web-api/
    source/
    config-schema/
~~~

This is only an example of organizing responsibilities. An organization can use multiple repositories or a monorepo; what must be preserved is that versions, ownership, and release processes for each layer remain clear.

A general pipeline may include these stages:

| Stage | What is checked or produced | Promotion condition |
| --- | --- | --- |
| Validate changes | Format, validate, lint, test IaC modules and OS configuration | Code is valid, baseline policies pass |
| Build image | Build image from pinned package versions and configuration | Image scan and tests pass, metadata stored |
| Review infrastructure | Generate plan, check permissions and resource impacts | Plan approved by responsible owner |
| Provision resources | Create or update infrastructure with IaC | Foundational resources meet readiness criteria |
| Configure machines | Bootstrap and apply OS configuration | Machines pass policy and health checks |
| Release application | Deploy artifact, supply configuration and secrets | Functional, connectivity, and health tests pass |
| Operate | Observe, detect drift, patch, and recover | Signals and incident procedures in place |

Stages can be split into independent pipelines so each team releases on its own cadence. When splitting, explicitly manage outputs and dependencies: which image version the infrastructure pipeline references; which platform version the application pipeline requires; which configuration must exist before the application starts.

When using Terraform or similar IaC tools to create resources, you may encounter capabilities to run installation commands or provisioners on machines. These operations are useful for simple bootstrap in some situations, but if used to manage the entire OS and application lifecycle, infrastructure code becomes hard to test, hard to rerun, and hard to isolate failures. Prefer minimal bootstrap mechanisms or clean integration with dedicated configuration management tools and release pipelines.

## 8. Security and change management across layers

Clear boundaries also reduce data leak risks and limit blast radius during incidents.

- **Do not bake secrets into images:** images can be copied and used to launch many machines. Hardcoded secrets in an image can be exposed across environments or persist longer than intended.
- **Use identities instead of long-lived credentials when possible:** machines or workloads should obtain access via assigned identities, with minimal scope and lifetime.
- **Control state and logs:** state files, deployment plans, bootstrap logs, and tool outputs can contain sensitive values. Restrict read permissions, encrypt storage, and scrub data before logging.
- **Pin artifact versions:** use explicit versions or digests for images, application packages, and dependencies. Do not rely on mutable tags like `latest` in production workflows.
- **Test before release:** scan images for vulnerabilities, check OS configurations, validate application schemas, and test in an equivalent environment.
- **Have a rollback plan:** retain previous image and artifact versions for an appropriate period; manage data compatibility when rolling back applications or replacing machines.
- **Monitor drift:** detect manual changes in infrastructure, OS configuration, and application configuration. Identify the authoritative source before overwriting or resynchronizing.

Not every change can be rolled back simply by deploying an old artifact. Changes to database schemas, data formats, kernels, or security policies can produce impacts that are hard to reverse. Release plans must account for backward compatibility, backups, and data recovery procedures.

## 9. Diagnosing failures at the right layer

When a service stops working, classifying the problem by layer narrows down the investigation:

| Symptom | Layer to inspect first | Example checks |
| --- | --- | --- |
| Machine fails to boot or cannot be logged into | Machine image and OS | Image version, boot status, console logs, SSH configuration, and accounts |
| Background service is not running | Operating system configuration | Service status, system logs, file permissions, dependencies, and listening ports |
| Machine is running but cannot reach another service | Infrastructure and OS configuration | Routes, DNS, firewalls, security groups, proxies, and certificates |
| Application starts but connects to the wrong environment | Application configuration | Endpoints, namespaces, environment variables, and config version |
| Application reports authentication errors | Secrets management and identity | Secret retrieval permissions, token expiration, secret version, and access policies |
| New machines behave differently from old machines | Image and OS configuration | Differences in image version, packages, configuration, bootstrap, and drift |

For example, if an application cannot connect to a database, do not default to replacing the machine image. First check the endpoint and secret the application is receiving; next verify DNS, routes, and firewalls; then check identity permissions and database status. Only change the OS or image layer when there is evidence the fault lies in the runtime, libraries, certificates, or background services.

## 10. Common mistakes when defining boundaries

**Putting environment-specific configuration into machine images.** This ties an image to staging or production, forcing separate images per environment and introducing unnecessary divergence. Separate endpoints, feature flags, and secrets from images.

**Baking secrets into images or user data.** Images and startup data can be stored, copied, or exposed in management systems. Supply secrets through a secret manager and workload identity, and limit logging.

**Using bootstrap for everything.** A long script that installs the OS, configures services, deploys the application, and updates secrets is usually hard to rerun and hard to debug. Separate image creation, OS configuration, and application release according to their lifecycles.

**Performing manual installations after machines are running.** Manual operations cause machine state to diverge from code and make reproduction difficult. Move settings into images, configuration management code, or controlled deployment workflows.

**Using mutable image tags.** If a tag is repointed to a new image without tracking, the same IaC code can create machines with different contents. Pin immutable IDs, versions, or digests.

**Assuming correct configuration means the service is ready.** A machine may be created and background services running while the application still has a wrong endpoint or missing permissions. Check health at every layer and run application-level smoke tests.

## 11. Pre-release review questions

Before promoting a change to production, the team can check:

- Which components belong to infrastructure, machine images, operating system configuration, and application configuration?
- Does every component have one clear declaration source and one accountable team?
- Can image versions, OS packages, runtimes, and application artifacts be traced back deterministically?
- Have values that change per environment been separated from images and artifacts?
- Are secrets supplied by identity with least privilege, and absent from code, images, and logs?
- Does bootstrap have explicit timeouts, retries, logs, and a completion signal?
- Can OS configuration be applied repeatably and checked for drift?
- Does the application validate configuration before serving traffic?
- Does the pipeline have testing, approval, and rollback plans matched to the impact level?

## Conclusion

Operating system configuration defines how a server operates; machine images package a prepared baseline state to instantiate machines; application configuration controls software behavior in a specific environment. The three layers can involve related components, yet must be delineated by lifecycle, change frequency, sensitivity, and ownership.

An IaC workflow is cleanly reproducible when infrastructure code references explicitly versioned images, OS configuration is managed and tested, and application configuration plus secrets are supplied per environment through appropriate mechanisms. When each layer has its own declaration source, pipeline, and checks, teams can detect divergence, troubleshoot incidents, and release changes more safely.
