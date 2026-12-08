# Initializing Servers with User Data and cloud-init on Alibaba Cloud ECS

> **Chapter:** ECS Virtual Machines  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Learning Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, OSS, and RDS to containers, serverless, monitoring, and cost. This lesson focuses on automatically configuring an **Elastic Compute Service (ECS)** server during instance creation so new machines have consistent, secure, and verifiable configurations.

## 1. The Problem: How Should a New Server Prepare Itself?

When creating an ECS instance manually, developers often perform many steps: logging into Linux, updating packages, installing the JDK, creating a service user, creating directories, copying the JAR, configuring systemd, and enabling monitoring. If 10 instances are needed across development, staging, and production, repeating manual steps easily introduces subtle, hard-to-detect differences.

**User data** is configuration/initialization data supplied to an instance during deployment or via supported ECS update mechanisms. On many Linux images integrated with **cloud-init**, the instance reads user data and executes bootstrap steps during initial startup. As a result, simple and repetitive tasks can be automated.

For example, when creating a new instance for the `order-service` application, we want:

1. A Java runtime compatible with the Spring Boot application.
2. A dedicated user to run the process, rather than `root`.
3. A directory and systemd unit for the service.
4. Logs/bootstrap markers indicating whether preparation succeeded or failed.
5. No RDS passwords, AccessKeys, or tokens embedded in user data.
6. Readiness to receive a built JAR/image from the deployment pipeline once bootstrap completes.
7. Ability to create a second instance from the same declaration with equivalent results.

This is the **server bootstrap** problem. User data and cloud-init do not replace long-term configuration management, CI/CD, or declarative infrastructure, but they form an important foundation when deploying applications on ECS.

After this lesson, learners can explain how user data reaches cloud-init; distinguish shell scripts from `#cloud-config`; author bootstrap configurations suitable for a Java server; check status and logs; design idempotency, credential handling, networking, and cost controls; troubleshoot bootstrap failures; and understand when to transition to custom images or configuration management tools.

**Applicability note:** How ECS ingests data, API/Console support, maximum payload size, Base64 encoding policies, user-data update mechanisms, cloud-init versions, and available modules may vary by image, operating system, and product. Always verify the exact requirements of your target image/Region in official ECS documentation before production rollout.

## 2. How Do User Data, cloud-init, Images, and Cloud Assistant Differ?

| Component | Role | What Is It Used For? | Limits to Remember |
| --- | --- | --- | --- |
| **ECS user data** | Payload supplied by ECS to the instance | Passing initialization scripts or configurations | Should not contain secrets; execution is not automatically guaranteed |
| **cloud-init** | Agent inside the guest OS that reads datasource/user data and runs modules | Creating users, writing files, installing packages, running stage commands | Must be installed and properly configured in the image |
| **Public/custom image** | Prepared OS and software disk image | Packaging baseline/JDK/agents for fast startup | Requires maintenance, patching, and image versioning workflows |
| **Cloud Assistant** | Tool for running commands/automation on instances via ECS features | Post-boot tasks, diagnostics, or remediation | Differs from initial bootstrap and requires access permissions |
| **IaC** (Terraform/ROS, etc.) | Declaring and provisioning infrastructure | Creating VPC, Security Groups, ECS, and referencing user data | Does not fix broken user data content or application bugs |
| **CI/CD / configuration management** | Delivering applications and post-bootstrap changes | Deploying JARs, rollbacks, environment-specific configurations | Requires artifact, secret, and target-state management |

An ECS instance created with Terraform can pass cloud-init content into its user data attribute. Terraform creates the resource; **cloud-init inside Linux** is what executes that configuration. If the image lacks cloud-init or the datasource fails, Terraform may still report instance creation success even though bootstrap never ran.

Cloud-init is suited for repeatable, concise, predefined tasks. In environments with dozens of Java releases per week, do not force the entire JAR deployment into a single bootstrap pass: separate **instance provisioning** from **artifact delivery**.

### 2.1. High-Level Mechanism

```mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant ECS as Alibaba Cloud ECS Control Plane
    participant VM as Linux Instance
    participant CI as cloud-init
    participant Repo as Package/Artifact Origin
    Dev->>ECS: Create ECS + image + user data
    ECS->>VM: Provision VM and expose metadata/user data
    VM->>CI: Run cloud-init across stages
    CI->>CI: Read datasource and identify instance ID
    CI->>Repo: Fetch packages if network path exists
    Repo-->>CI: Accessible packages/artifacts
    CI->>VM: Create user, config files, systemd unit
    CI-->>VM: Write bootstrap status and logs
    VM-->>Dev: Instance ready for deploy/health check
```

ECS reporting an instance status of **Running** only means the virtual machine is powered on in the control plane. It **is not sufficient to conclude that cloud-init has finished**, the JDK installed successfully, or the Spring Boot API is ready to accept requests.

## 3. What User Data Formats Does cloud-init Accept?

Two formats are commonly used on Linux:

### 3.1. Shell Script with Shebang

A payload starting with `#!/bin/bash` can be interpreted by cloud-init as a user-data script:

```bash
#!/bin/bash
set -Eeuo pipefail

logger -t ecs-bootstrap "Starting order-service baseline setup"
mkdir -p /opt/order-service
chmod 0755 /opt/order-service

printf '%s\n' "initialized" > /var/lib/order-service-bootstrap.marker
logger -t ecs-bootstrap "Bootstrap script completed"
```

This is a minimal file-operation example assuming Bash and root privileges during the image's script execution stage. It does not install Java, open port 8080, or start the application. After startup, check the marker/logs to confirm this step ran.

Key points:

- `#!/bin/bash` at the **very start of the payload** identifies it as a shell script; avoid blank lines or characters before the shebang.
- `set -Eeuo pipefail` catches many shell errors. A failing step halts the script; design error handling and retries intentionally.
- Never print secrets, tokens, or metadata containing credentials to stdout/stderr because they may end up in cloud-init logs.
- A marker file proves the script reached its final line, **not that every subsequent service is healthy**.

### 3.2. YAML-Formatted Cloud-Config

A payload beginning with `#cloud-config` can use cloud-init directives/modules to manage users, packages, and files. Simple example:

```yaml
#cloud-config
package_update: true
packages:
  - curl
write_files:
  - path: /etc/order-service-bootstrap.conf
    owner: root:root
    permissions: '0644'
    content: |
      environment=lab
      application=order-service
runcmd:
  - [ sh, -c, 'echo ready > /var/lib/order-service-bootstrap.marker' ]
```

This configuration instructs cloud-init to refresh package metadata, install `curl`, write a file, and create a marker. It runs only if the image and cloud-init support those directives; package names and the package manager must match the distro. Without a route to the repository, the package step will fail.

**Do not confuse cloud-config YAML with Spring Boot application YAML.** `#cloud-config` describes OS-level tasks; `application.yml` configures the Java application. The two files serve different purposes and are processed by different components.

### 3.3. Other User Data Types

Depending on the version, cloud-init may also support MIME multipart, include directives, boothooks, or other formats. These are useful when combining multiple parts, though they add complexity. For an ECS Java lab, starting with a clear shell script or a `#cloud-config` file makes testing and troubleshooting easier.

Do not assume every image ships the same cloud-init version, module set, or configuration paths; a custom image might have disabled cloud-init or altered execution frequencies.

## 4. Which Stages Does cloud-init Run In?

On Linux with cloud-init, execution is typically described in stages:

| Stage | Primary Role | Example |
| --- | --- | --- |
| **Local** (`cloud-init-local`) | Discover datasource and perform early actions before networking is fully configured | Identify metadata/datasource |
| **Network / Init** (`cloud-init`) | Initialization requiring network/datasource and base configuration | Set up environment/cloud-init context |
| **Config** (`cloud-config`) | Execute most cloud-config modules | Handle users, packages, `write_files` per distro stage |
| **Final** (`cloud-final`) | Run late tasks, user scripts, and finish bootstrap | Execute `runcmd`/scripts, signal completion |

Stages may map to systemd units. The exact order of **specific modules** depends on the image's cloud-init configuration. For example:

- `write_files` typically runs so files exist before user scripts reference them.
- `runcmd` registers commands; execution occurs when the `scripts-user` module runs in its stage, typically final.
- Standard user-data scripts run at an **once-per-instance** frequency by default, typically during initial provisioning.

**Important:** user data **is not a "startup script that runs on every reboot" by default**. Many cloud-init modules are designed to run once per new instance ID; rebooting an existing machine may not re-run them. If a task must run on every OS boot, use an appropriate systemd service/timer or a supported cloud-init module frequency, and verify on the actual image.

### 4.1. Instance ID and cloud-init State

Cloud-init stores state/semantics in paths such as `/var/lib/cloud/`. The datasource and instance ID determine which modules have already executed. When capturing a custom image from an instance that has run cloud-init, **old state must not pollute the image**: otherwise, new instances may skip tasks if caches are not properly prepared.

Building golden images requires a dedicated step to clean cloud-init state per image builder guidelines **before capturing the image** and in accordance with security requirements. Never run state-cleaning or cloud-init re-run commands on live production instances just to test.

### 4.2. Updating User Data After Instance Creation

Some ECS mechanisms/APIs allow viewing or modifying user data depending on instance state and current limits. However, changing the payload **does not mean cloud-init automatically re-runs** the new content on a running instance. Check the exact semantics and re-run mechanisms of ECS/the image before relying on it for rollouts.

For frequent application updates or configuration changes, use CI/CD, systemd deployments, Cloud Assistant, or configuration management instead of expecting "edit user data and reboot" to suffice.

## 5. Prerequisites for User Data to Succeed on ECS

Before creating an instance, verify:

1. **Image:** Linux OS supports cloud-init and an Alibaba Cloud ECS-compatible datasource; the installed version supports your cloud-config syntax.
2. **Payload input method:** Console, API, or IaC may handle encoding differently. Some APIs require user data to be **Base64-encoded**, while the console may accept plain text and encode it for you; consult the exact documentation to avoid double encoding.
3. **Size:** user data usually has size and format limits, so keep it concise; avoid embedding JARs, large certificates/private keys, or full source trees.
4. **Permissions and environment:** scripts must have appropriate execution context and valid OS paths; do not assume identical users, package managers, or service names across distros.
5. **Networking:** if bootstrap downloads packages from repositories, pulls artifacts from OSS, or calls APIs, the VPC/Security Group/NAT/EIP/endpoints and DNS must allow outbound traffic to the proper destinations.
6. **Repositories and versions:** packages must exist in the image's repositories; names like `java-17-openjdk-headless` vs. `openjdk-17-jre-headless` differ between RPM and Debian families.
7. **Compute and storage resources:** the system disk has sufficient space; ECS has enough CPU/RAM to install packages and start Java.
8. **Observability:** console/serial/log access or Cloud Assistant is available if SSH fails; clear criteria exist to verify bootstrap completion.

Do not mistake a network failure for a cloud-init bug. Cloud-init may receive the payload intact and fail at `dnf install` because a private VM lacks egress or repository DNS cannot resolve.

### 5.1. Choosing an Image for the Lab

For learning on Alibaba Cloud, choose an **Alibaba Cloud Linux** image or another ECS-supported Linux distro with cloud-init. This lab uses an **RPM/systemd-compatible Linux** as its example. On Ubuntu/Debian, adjust package names and the package manager accordingly; on Windows, use initialization mechanisms supported by ECS/Windows images rather than assuming Linux cloud-init applies directly.

Verify `cloud-init` on the image using inspection commands after startup; do not manually install another cloud-init package into a production image without checking the datasource and image build tooling.

## 6. Main Example: Preparing an ECS to Receive a Spring Boot JAR

**Problem:** A team has built `order-service` with Maven/Gradle into `order-service.jar`. We want a new instance ready for the pipeline to copy the JAR and start it after bootstrap. For production, separate cloud permissions and database credentials; user data handles only OS-level setup.

### 6.1. Reference Bootstrap Cloud-Config

This example uses standard cloud-init syntax and the `java-17-openjdk-headless` package assuming an RPM image whose repository provides that package. **Verify the exact package name and Java path on the target image before applying.**

```yaml
#cloud-config
package_update: true
packages:
  - java-17-openjdk-headless

users:
  - default
  - name: orderapp
    system: true
    shell: /sbin/nologin
    lock_passwd: true

write_files:
  - path: /etc/order-service/runtime.env
    owner: root:root
    permissions: '0644'
    content: |
      SPRING_PROFILES_ACTIVE=lab
      SERVER_PORT=8080
  - path: /etc/systemd/system/order-service.service
    owner: root:root
    permissions: '0644'
    content: |
      [Unit]
      Description=Spring Boot Order Service
      Wants=network-online.target
      After=network-online.target

      [Service]
      Type=simple
      User=orderapp
      Group=orderapp
      WorkingDirectory=/opt/order-service
      EnvironmentFile=/etc/order-service/runtime.env
      ExecStart=/usr/bin/java -jar /opt/order-service/order-service.jar
      Restart=on-failure
      RestartSec=5
      NoNewPrivileges=true
      PrivateTmp=true

      [Install]
      WantedBy=multi-user.target

runcmd:
  - [ install, -d, -o, orderapp, -g, orderapp, -m, '0755', /opt/order-service ]
  - [ systemctl, daemon-reload ]
  - [ touch, /var/lib/order-service-bootstrap.ready ]
```

**What this configuration does:**

- Installs the Java runtime from the image's package repository.
- Creates system user `orderapp` with password login locked and a nologin shell.
- Creates an environment file containing only **non-sensitive configuration** (profile and port).
- Writes a systemd unit to run the JAR as `orderapp`; the process restarts on failure per `Restart=on-failure`.
- Prepares the artifact directory and creates a marker once `runcmd` commands succeed.
- Reloads systemd so the new unit is recognized.

**What this configuration intentionally does NOT do:** it does not create a database, download the JAR, assign a RAM role, fetch secrets from a secrets manager, start the service, or open Security Groups. This is deliberate: the JAR is delivered separately by the deployment pipeline once dependencies are ready.

Pay attention to the exact cloud-init module order of the image and actual package versions. If the environment lacks a package with that name or `/usr/bin/java` does not exist after installation, bootstrap must report failure and be fixed; never mark an instance compliant solely because the systemd unit file was written.

### 6.2. Deploying the Artifact After Bootstrap

Once the instance passes cloud-init verification, the deployment pipeline or authorized personnel can copy the built JAR onto the machine through a secure channel. Example commands **run on the instance** after the JAR has been transferred to a temporary directory:

```bash
# Assumes /tmp/order-service.jar was securely delivered.
sudo install -o orderapp -g orderapp -m 0640 \
  /tmp/order-service.jar /opt/order-service/order-service.jar

# Verify runtime and unit created by cloud-init.
java -version
sudo systemctl daemon-reload
sudo systemctl enable --now order-service
sudo systemctl status order-service --no-pager

# Inspect output and health.
sudo journalctl -u order-service -n 80 --no-pager
curl -fsS http://127.0.0.1:8080/actuator/health
```

These commands illustrate **post-provisioning deployment steps**, not content to cram into user data. The health URL requires Spring Boot Actuator to be enabled in the project. If `order-service` requires an RDS connection at startup, provide connection settings/credentials securely **before** starting the service; otherwise, it may crash-loop.

### 6.3. When You Want the Instance to Self-Start Immediately

Bootstrapping can be designed to fetch an artifact from a trusted store and start the service. That additionally requires:

- An **immutable** artifact source with version/checksum, such as a versioned object in OSS or an internal artifact repository.
- An instance RAM role with least-privilege permissions, credential provider, or supported temporary-token retrieval.
- Verifying artifact checksum/signature before execution.
- Bounded retries with backoff and timeouts if networking is not ready yet.
- Running `systemctl enable --now` only after the file downloads and validates cleanly.
- A failure reporting mechanism to the pipeline/Auto Scaling, never treating a `Running` instance as `healthy`.

This is an advanced pattern. For production systems updated frequently, versioned custom images or pipeline rollouts are often more reliable and easier to roll back than downloading every dependency via user data on every boot.

## 7. Writing Safe, Repeatable Shell User Data

Long scripts should be broken into **idempotent** operations, meaning re-running them does not corrupt state or create duplicate resources. Cloud-init user scripts usually run once per instance, yet idempotency remains vital for testing, retries, and image building.

The example below touches no secrets and avoids overwriting application files:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR=/opt/order-service
APP_USER=orderapp
MARKER=/var/lib/order-service-baseline.done

if [[ -f "$MARKER" ]]; then
  logger -t order-bootstrap "Baseline already initialized"
  exit 0
fi

if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --shell /sbin/nologin "$APP_USER"
fi

install -d -o "$APP_USER" -g "$APP_USER" -m 0755 "$APP_DIR"

# Write marker only after mandatory steps succeed.
touch "$MARKER"
logger -t order-bootstrap "Baseline initialized"
```

**Limitations of markers:** a marker file is a simple control flag, not a substitute for version/configuration verification. If bootstrap partially succeeds and fails before creating the marker, retries must handle already-completed steps; if requirements change (e.g., a JDK upgrade), an old marker will not apply the new configuration.

For Git-managed scripts, log the **bootstrap version** to logs/markers and test against fresh images. A long boot script packed with unrelated shell commands makes failure diagnosis difficult; consider splitting into modular steps/commands with logging and failure handling.

### 7.1. Avoiding Dangerous Operations in Bootstrap

- Never wipe volumes or format disks based solely on assumed device names. Data disk attachment and filesystems must be verified separately.
- Never run `chmod 777` on application, log, or secret directories.
- Never open all SSH/DB ports to `0.0.0.0/0` for convenience.
- Never place passwords, private keys, or AccessKeys into user data, cloud-init logs, or images.
- Never download scripts from unverified sources and pipe them straight into a root shell.
- Never disable firewalls, auditing, or SSH hardening to bypass installation issues.
- Never ignore package installation failures and mark bootstrap successful anyway.
- Never run `cloud-init clean` on a live environment just to test "re-running user data."

## 8. Using cloud-init to Configure Users and SSH Safely

Cloud-init can create users and configure public SSH keys when supported by the datasource and image. For instance, the `users` section in cloud-config can define deployment users and sudo rules per organizational policy.

However, the **application service user** does not need to be an **SSH admin user**. For `orderapp`:

- Use a system user with `/sbin/nologin` shell and no login password.
- Grant read/execute permissions only for the JAR and required application directories.
- Do not add it to `sudo` or `docker` groups unless explicitly required.
- Do not use this user to create/delete ECS instances, RAM roles, or OSS buckets.

Human/pipeline identities need separate accounts with controlled SSH/Cloud Assistant or secure management channel access. Some images have specific default user and SSH key behaviors; when declaring `users`, keep `- default` if you need to preserve the default user per cloud-init mechanics. Before production, verify user/SSH key creation to avoid locking yourself out of the instance.

### 8.1. RAM Role for Java Workloads

Applications may need to call the OSS SDK or other Alibaba Cloud APIs. On ECS, assign an appropriate **RAM role** to the instance/workload via supported mechanisms instead of placing static `ALIYUN_ACCESS_KEY_ID` and `ALIYUN_ACCESS_KEY_SECRET` values in user data.

Design flow:

```mermaid
flowchart LR
    ECS["ECS / Spring Boot"] --> Provider["Alibaba Cloud credential provider"]
    Provider --> IAM["Temporary credentials\nvia role/metadata mechanism"]
    IAM --> OSS["OSS API"]
    ECS --> DB["RDS private\nseparate DB user/secret"]
```

The RAM role governs cloud API permissions; the database has its own identity and credential mechanism. For OSS, scope the policy to the specific bucket/prefix and actions the app needs. For RDS, use private endpoints, TLS, and compliant credential management. Bootstrap must never print sensitive metadata, tokens, or secret config files to logs.

### 8.2. Metadata Service and Sensitive Data

ECS provides an **instance metadata** mechanism so the guest can inspect instance attributes and retrieve temporary credentials as configured. Metadata access from processes inside the instance must be treated as a security boundary. Where supported, prefer the token-based metadata version/mode and appropriate SSRF mitigations; do not expose metadata to untrusted applications.

**User data can often be stored or queried by administrative components or inside the guest depending on image and ECS mechanics.** Therefore, assume user data is *not a secret vault*. Any token, private key, or password placed in the payload risks appearing in metadata, state files, or logs. For secrets, use a managed secrets system with RAM/KMS controls and load them at runtime via supported methods.

## 9. Managing Configuration, Secrets, and the Filesystem

Divide configuration into three categories:

| Data Category | Examples | Appropriate Management Place |
| --- | --- | --- |
| Non-sensitive baseline | App name, port, environment label, service paths | User data/cloud-config or custom image |
| Artifact/version | JAR checksum, container image tag, build ID | CI/CD, artifact repository, version manifests |
| Secrets | RDS password, API tokens, private keys | Controlled secrets manager/vault; issued via roles |

If `/etc/order-service/runtime.env` contains only `SPRING_PROFILES_ACTIVE=lab` and `SERVER_PORT=8080`, file permissions `0644` may suffice in a lab. If the same file ever holds real secrets, revisit the design: use stricter permissions (e.g., `0600`), restrict group reads, protect backups/logs, and prefer avoiding long-lived plaintext secrets on disk.

### 9.1. Example Environment File for Spring Boot

```properties
SPRING_PROFILES_ACTIVE=staging
SERVER_PORT=8080
JAVA_TOOL_OPTIONS=-XX:MaxRAMPercentage=70.0
```

The content above consists only of non-sensitive variables. In systemd, `EnvironmentFile` has its own parsing rules; do not assume every Docker Compose `.env` syntax is compatible with systemd. Also test `JAVA_TOOL_OPTIONS` against your JDK version and allocated instance memory limits.

### 9.2. Spring Boot Readiness After Bootstrap

For load balancers or Auto Scaling to know the application can accept traffic, a proper health/readiness endpoint is needed. Spring Boot Actuator can expose `/actuator/health` and configured health groups. Do not expose all Actuator endpoints publicly if sensitive management endpoints are enabled.

Cloud-init completing only proves bootstrap tasks ran according to log output. It does not mean:

- The app JAR exists.
- DB credentials were provisioned.
- Spring Boot can connect to RDS.
- The ALB target health check has passed.
- Real HTTPS traffic succeeds.

**Two separate checks** are needed: bootstrap completion and application readiness.

## 10. Network Dependencies During Bootstrap

User data runs **very early**. Several steps may require networking even before the application starts:

| Step | Dependency | Common Error |
| --- | --- | --- |
| Install JDK via package manager | DNS, repository, Internet route or internal mirror | Timeout / host resolution failure |
| Download JAR from OSS | OSS endpoint, RAM role, bucket/object permissions, network | 403 or connection timeout |
| Fetch config from service discovery | DNS, API service, TLS/auth | Connection refused / timeout |
| Call Secrets Manager/KMS | Endpoint and valid RAM policy | AccessDenied / timeout |
| Ship logs to managed service | Agent, endpoint, permissions, and network | Logs missing despite bootstrap running |
| Connect to RDS on startup | VPC, SG/allowlist, endpoint, DB user | JDBC connection failure |

A private ECS without an EIP may require an **Internet NAT Gateway + EIP/SNAT** to download packages from the Internet, or use Alibaba Cloud-supported internal repositories/endpoints. Creating a `0.0.0.0/0` route does not guarantee Internet egress if NAT/SNAT/SG/DNS are misconfigured.

**Do not use user data to "fix networking" by opening all ports.** The person provisioning ECS must configure the VPC, vSwitch, Security Group, and egress paths properly; user data only sets up the OS within those boundaries.

### 10.1. Avoiding Network Dependencies That Slow Down Auto Scaling

If every new instance must download gigabytes of packages, compile Java source, and fetch many dependencies before starting, **scale-out time** becomes unpredictable and origin repositories can overload when multiple instances boot simultaneously.

Practical solutions:

- Use a **custom image preloaded with JDK/agents and baseline** when boot speed matters.
- Download only versioned required artifacts, leveraging nearby object storage/repositories in the same Region.
- Use bounded timeouts/retries/backoff to prevent infinite loops when an origin fails.
- Set health check grace periods matching measured bootstrap and application readiness times.
- Never run destructive schema compilation/migrations inside every instance boot.
- Measure p50/p95 boot time and error rates for new instances.

## 11. Observing cloud-init: Status, Logs, and Errors

On images with cloud-init, common inspection commands include:

```bash
# View version and status; --wait availability depends on version.
cloud-init --version
sudo cloud-init status
sudo cloud-init status --long

# Inspect per-stage logs and script output.
sudo tail -n 100 /var/log/cloud-init.log
sudo tail -n 100 /var/log/cloud-init-output.log

# Observe systemd services (if image uses systemd).
sudo systemctl status cloud-init-local --no-pager
sudo systemctl status cloud-init --no-pager
sudo systemctl status cloud-config --no-pager
sudo systemctl status cloud-final --no-pager

# Verify artifacts produced by bootstrap.
getent passwd orderapp
ls -ld /opt/order-service
ls -l /etc/systemd/system/order-service.service
test -f /var/lib/order-service-bootstrap.ready && echo bootstrap-ready
```

Depending on the image and cloud-init version, unit names or CLI options may differ; inspect actual logs and services. `cloud-init status` may return `running`, `done`, or an error state; never treat `done` as app-ready without checking markers, packages, services, and health.

### 11.1. Interpreting Logs by Root Cause

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| User data did not run | Image lacks cloud-init, wrong user data format, datasource unrecognized | Version/service/datasource and early boot logs |
| Cloud-config failed to parse | Invalid YAML, bad indentation, quotes, or keys | `cloud-init schema` if supported; logs |
| Script ran partway then stopped | Non-zero exit code, `set -e`, or missing file | Output log and failing command line |
| `packages` failed | Missing repo, wrong package name, network/DNS issue | Package manager logs, `getent hosts`, routes |
| User/systemd unit missing | Cloud-init module did not run/apply | Module logs, `write_files`, `runcmd` |
| Unit exists, app not running | JAR not deployed, wrong Java version, missing env/DB | `systemctl status` and `journalctl -u` |
| Service runs, ALB unhealthy | SG, port, health check, app readiness | ALB target health, `curl localhost` |
| Script does not re-run on reboot | Module runs at once-per-instance frequency | Check cloud-init state/frequency |
| Instance from custom image skips bootstrap | Stale cloud-init state left in image or wrong datasource | Image build workflow and instance ID |
| OSS read returns 403 | Wrong role/policy or bucket policy | Actual principal, action/resource, and request ID |

### 11.2. Ordered Investigation

```mermaid
flowchart TD
    Start["ECS Running but bootstrap/app fails"] --> Img{"Does image have working cloud-init?"}
    Img -->|No| FixImg["Check image/datasource"]
    Img -->|Yes| Data{"Is user data format/encoding valid?"}
    Data -->|No| FixData["Fix payload on a new instance launch"]
    Data -->|Yes| Logs{"Are there errors in cloud-init logs?"}
    Logs -->|Yes| Reason{"Package, permissions, YAML, or network?"}
    Reason --> FixStep["Fix failing step, test on fresh lab instance"]
    Logs -->|No| App{"Marker, Java, JAR, systemd OK?"}
    App -->|No| FixApp["Check artifact/config/unit"]
    App -->|Yes| Health{"Spring Boot health/ALB pass?"}
    Health -->|No| FixHealth["Investigate VPC/SG/RDS/app"]
    Health -->|Yes| Good["Bootstrap and application ready"]
```

Do not delete logs or re-run the entire bootstrap on a production instance without assessing impact. For preflight failures, launching a **fresh lab instance** with the corrected payload usually gives cleaner, reproducible results.

### 11.3. Cloud-init Schema and YAML Errors

Some cloud-init versions provide a syntax validation tool:

```bash
# Run on an image that supports this command.
cloud-init schema --config-file /path/to/cloud-config.yml
```

This checks structure against the installed cloud-init version; it does not prove packages exist, network permissions work, or cloud-config will succeed in production. Combine schema checks with a real boot test on the target image.

## 12. User Data and Zero-Downtime Change Processes

Bootstrap executes at **instance initialization time**, whereas the application may deploy many times during the machine's lifecycle. Separate into three phases:

```mermaid
flowchart LR
    IaC["IaC: ECS/VPC/SG/role/user data"] --> Boot["Cloud-init: Java/user/systemd"]
    Boot --> Deploy["CI/CD: JAR/config/release"]
    Deploy --> Check["Health + ALB + metrics"]
    Check --> Roll["Roll forward / rollback"]
```

**Benefits:** engineers know which phase failed; CI/CD rolls back JARs without destroying VMs; Auto Scaling launches new instances from a consistent baseline; and secrets stay out of user data.

### 12.1. When Is User Data Alone Sufficient?

Appropriate when:

- Only a few small baseline commands, directory/file creations, and agent configurations are needed.
- There are few network-dependent tasks.
- The system replaces instances to apply baseline changes.
- Bootstrap content is versioned with clear log/health verification.

### 12.2. When Is a Custom Image Needed?

Consider a custom image when:

- Heavy packages/JDK/agents take several minutes to install at boot.
- Auto Scaling needs new instances ready quickly and reliably.
- Package repositories are not always available or involve too many external dependencies.
- A standardized, pre-tested security baseline is required.

Custom images still require patching and lifecycle management. Never use an image containing credentials or source instance state.

### 12.3. When to Use Containers / SAE / ACK?

If your goal is deploying Spring Boot via images with fast scaling, managed container/application platforms can eliminate manual Linux and systemd configuration. Still, understanding user data/cloud-init remains useful when operating traditional ECS instances or underlying nodes/infrastructure beneath other platforms. Choose based on desired control, cost, complexity, and operational goals.

## 13. Declarative Infrastructure and Bootstrap Version Control

When provisioning ECS with **Terraform, Alibaba Cloud Resource Orchestration Service (ROS)**, or compatible IaC tools, user data should be a versioned template reviewed in Git. Rollout plan:

1. Specify Image ID/version, ECS instance type, VPC/vSwitch, SG, disks, and RAM role.
2. Put cloud-config/script contents into reviewed source control.
3. If the API/provider expects Base64, encode **exactly once** per the tool's contract; never double-encode.
4. Do not inject raw secrets via template variables or expose them in unprotected plans/logs/state files.
5. Provision in staging/lab and verify cloud-init + app readiness.
6. Record bootstrap version/image version in instance tags or inventory.
7. Roll out to production via controlled instance replacement when updating baselines.
8. Keep image and artifact rollback plans; decommission old instances only after traffic shifts and dependencies clear.

**Terraform note:** how the `user_data` attribute or encoding behaves can differ across provider versions. For example, one provider may accept plaintext and encode internally while another requires Base64. Check the schema of the **exact Alibaba Cloud provider** in use. Do not blindly copy examples from another cloud platform.

### 13.1. Can User Data Be Changed Without Recreating the Instance?

Behavior depends on ECS/API/provider and cloud-init module frequency. On many platforms, changing user data in IaC may update or recreate the instance per provider rules, and you should not assume the new payload executes on an already-booted machine. Inspect the **actual plan** and cloud-init mechanics before changing, especially on stateful instances.

Baseline changes should favor **immutable rollouts** when possible: create new instances with the updated image/user data, wait for health checks to pass, shift ALB traffic, and terminate old instances. Business data lives in RDS/OSS rather than relying on an ephemeral ECS disk.

## 14. Auto Scaling and Multi-Instance Bootstrap

When ECS Auto Scaling provisions multiple servers, user data can provide uniform initialization per instance. Risks include:

- **Bootstrap storm:** dozens of instances downloading packages/JARs simultaneously overwhelm repositories or gateways.
- **Race conditions:** multiple instances running DB migrations, creating queues, or performing destructive schema operations concurrently.
- **Artifact drift:** scripts always pulling `latest.jar` cause servers in the same group to run different versions.
- **Timing mismatch:** instances report `Running` before the JDK/app is ready.
- **Single point of failure:** every instance relies on a single file server or NAT route at boot.
- **Cost spikes:** instance count, outbound traffic, disk snapshots, and logs grow with scaled instances.

Appropriate safeguards:

1. Pin image versions, JAR/container image versions, and checksums.
2. Run schema migrations **once** in a controlled pipeline, not inside every instance's bootstrap.
3. Configure health check grace periods based on measured boot times.
4. Allow ALB to send traffic only after readiness passes.
5. Use network-appropriate repositories/OSS endpoints and reduce download load with pre-baked images.
6. Set bounded timeouts and retries with backoff for network tasks; avoid infinite loops.
7. Track `time-to-ready` metrics and boot error rates; alert when new instances fail health checks.

If cloud-init fails across multiple instances simultaneously, inspect **shared payloads/images/dependencies** before scaling out more machines.

## 15. Performance, Security, and Cost

### 15.1. Measuring Time from ECS Creation to Application Readiness

A useful breakdown:

```text
Total time-to-ready =
  ECS provisioning time
+ OS/cloud-init boot time
+ package and artifact download/install time
+ JVM startup time
+ readiness/ALB health time
```

If an application needs to scale within tens of seconds while cloud-init installs numerous packages each time, the architecture will struggle to meet targets even if ECS provisions rapidly. Measure each phase instead of blaming everything on the JVM or the cloud.

### 15.2. Pre-Production Security Checklist

- [ ] Source image is trusted, with OS/JDK patching and cloud-init verification processes.
- [ ] User data contains **no** real AccessKeys, DB passwords, private keys, or tokens.
- [ ] Application runs under a dedicated user; files/directories/systemd units have least-privilege permissions.
- [ ] RAM role scopes OSS/API permissions strictly to requirements, and metadata access is controlled.
- [ ] Packages/artifacts are fetched from trusted sources with pinned versions and verified checksums.
- [ ] VPC/SG/NACL allow only necessary ports; SSH/management access is source-restricted.
- [ ] Secrets are provisioned via secure services/workflows and never appear in cloud-init logs.
- [ ] Bootstrap includes logging, error handling, markers/versions, and explicit readiness criteria.
- [ ] No destructive DB migrations run per instance during scale-out.
- [ ] Instance replacement and rollback plans exist if a new image/user data fails.
- [ ] Disks/snapshots/logs, retention, and auditing align with organizational policy.

### 15.3. Associated Cost Factors

| Component | Cost Impact |
| --- | --- |
| ECS instance and bootstrap wait time | Instance accrues billing while not yet serving traffic, depending on billing model |
| System/data disks, snapshots, images | Capacity and snapshots may incur fees |
| NAT Gateway, EIP, outbound traffic | Downloading packages/artifacts and calling external Internet APIs |
| OSS and requests | Storing/downloading artifacts, logs, and application data |
| Logs/monitoring | Agents, ingestion, retention, and dashboards |
| Auto Scaling | Many instances booting simultaneously can create cost spikes |
| Package repositories/private artifact servers | Bandwidth, request counts, or intermediary services |

Pricing, hourly/per-second billing, quotas, and data transfer depend on Region, product, and plan. Set budgets/cost alerts before starting labs and delete test instances, EIPs/NATs, and temporary snapshots/volumes/endpoints when no longer needed.

## 16. Lab: From Creating ECS to a Spring Boot Health Endpoint

**Objective:** Create an ECS using cloud-config user data, verify cloud-init prepared Java, the `orderapp` user, directories, and the systemd unit; then deploy a JAR and verify health.

### 16.1. Prerequisites

- Lab Alibaba Cloud account with valid RAM permissions and a bounded budget.
- Region/Zone supporting suitable ECS images; a Linux image with cloud-init.
- VPC/vSwitch/Security Group with secure admin access and required outbound connectivity for package repositories.
- Built Spring Boot JAR in development/staging with `/actuator/health` enabled.
- Authorized ECS access tools; do not rely on public root login.
- The `#cloud-config` payload from Section 6.1 saved for instance creation; no embedded secrets.

**Before provisioning:** verify the package name `java-17-openjdk-headless`, Java binary location, cloud-init version, and how your image/Console/API accepts user data. If using Ubuntu, adjust package names and distro-specific details.

### 16.2. Practice Procedure

1. Launch an ECS in the VPC with the verified image. Supply user data in the mode expected by the Console/API.
2. Wait for boot, inspect `cloud-init status` and `cloud-init-output.log`. If bootstrap fails, record the failure rather than continuing deployment as if it succeeded.
3. Verify `java -version`, user `orderapp`, `/opt/order-service`, unit file, and marker.
4. Confirm `/etc/order-service/runtime.env` contains only non-sensitive settings.
5. Deliver `order-service.jar` to ECS via a secure deployment channel and verify checksum/artifact version.
6. Provide required runtime configs/secrets per environment policy.
7. Run `systemctl enable --now order-service` and inspect `journalctl -u order-service`.
8. Call `curl http://127.0.0.1:8080/actuator/health` from the instance and test via ALB/approved management path.
9. Perform a controlled reboot of the lab instance; confirm systemd starts the application automatically while the bootstrap user script does not unexpectedly re-execute.
10. Provision a **new instance** from the same image/user data; compare user, Java version, unit, and time-to-ready.
11. Record errors/costs and clean up resources after saving needed outputs.

### 16.3. Test Matrix

| Test | Expected Result |
| --- | --- |
| cloud-init received user data | Logs and status reflect bootstrap was processed |
| Java runtime | `java -version` matches application requirement |
| Unprivileged user | `orderapp` exists, is non-root, and has no password login |
| Configuration files | Runtime env and systemd unit present with proper permissions |
| Bootstrap marker | Present only after mandatory commands succeed |
| Before JAR deployment | Service is not treated as ready solely because ECS is Running |
| Deploy JAR and enable service | `systemctl status` active, health endpoint returns OK |
| Missing required EIP/egress | Bootstrap may fail downloading packages; logs indicate root cause |
| Reboot | systemd manages the app; cloud-init does not re-run the entire user script by default |
| Fresh instance from same template | Consistent baseline configuration within pinned versions and repos |
| Secret exposure | No real credentials in user data, logs, or artifacts |
| Cleanup | Lab resources no longer incur unexpected charges |

### 16.4. Controlled Fault-Injection Exercises

Perform only on **lab instances**:

- Change a package name to a non-existent package; observe package manager/cloud-init errors. Fix the template and launch a new lab machine.
- Cut outbound egress to the repository; distinguish DNS/network errors from cloud-config syntax errors.
- Introduce an indentation error into cloud-config; identify it using schema/logs.
- Deploy a JAR built for an incompatible JDK; observe `UnsupportedClassVersionError` and fix runtime/artifact.
- Keep the valid JAR but misconfigure RDS settings; compare app readiness with cloud-init success.
- Reboot after bootstrap completes; observe what systemd starts versus what runs once-per-instance.

For each fault, document: **symptom → log evidence → root cause → fix → post-fix verification**. There is no need to write automated tests merely asserting YAML contains an initial string; the test's value lies in real ECS/JVM/OS behavior.

## 17. Self-Assessment Questions and Further Extension

1. What is user data and what role does cloud-init play in ECS?
2. Why does ECS `Running` not prove Spring Boot is ready?
3. What is the difference between a `#!/bin/bash` payload and `#cloud-config`?
4. Which stage does `runcmd` execute in, and why shouldn't you assume it re-runs on every reboot?
5. If bootstrap needs to install Java packages but the ECS lacks Internet egress, which step fails? How do you provide a safe network path?
6. Why must AccessKeys/DB passwords never be placed in user data, even if the payload is only used at creation time?
7. When using a RAM role on ECS, what permissions does the role govern? Which layer governs database passwords and SQL authorization?
8. Why does creating a custom image from a machine that ran cloud-init require managing cloud-init state?
9. Why should the JAR delivery pipeline be separated from server bootstrap in frequently released applications?
10. What impact can Auto Scaling launching 20 ECS instances simultaneously have on package repositories or RDS?
11. If cloud-init reports `done` but the systemd service crashes, which logs should you inspect and how do you classify the failure?
12. When changing `user_data` via Terraform/provider, what must you verify regarding update/recreate behavior and script re-execution?
13. Why is a marker file insufficient to conclude a service is truly healthy?
14. To shorten time-to-ready, when should you move from long user data scripts to a custom image?
15. Which charges can still exist even when an instance is only used for a lab?

**Extension exercise:** design an `IaC → ECS + RAM role → cloud-init baseline → fetch versioned artifact → systemd → ALB health check` pipeline for a Java application. Propose rollback mechanisms for bootstrap failure, faulty artifacts, and unavailable DBs. Specify which component holds permissions to modify VPC/ECS, which holds only OSS download permissions, and how to verify no credentials exist in user data.

## 18. Official Documentation to Cross-Check During Implementation

Prioritize checking official documentation for your exact image, Region, and version:

- **Alibaba Cloud ECS — Use instance user data:** payload formats, Base64 requirements, size limits, Console/API usage, and per-OS support.
- **Alibaba Cloud ECS — Linux instance initialization/cloud-init:** how images ingest user data, datasources, cloud-init versions, modules/stages, and runtime status.
- **Alibaba Cloud ECS — Instance metadata / RAM roles:** obtaining temporary credentials, protecting the metadata service, and restricting access.
- **Alibaba Cloud VPC / Security Groups / NAT Gateway:** outbound networking for packages, OSS endpoints, and private RDS connectivity.
- **Alibaba Cloud ECS Images / Custom Images / Auto Scaling:** baseline images, cloud-init state during image capture, instance replacement workflows, and health checks.
- **Alibaba Cloud Cloud Assistant / monitoring/logging:** running administrative commands, monitoring bootstrap, and collecting logs.
- **Spring Boot / systemd / Java runtime:** health endpoints, runtime configuration, memory, graceful shutdown, and reliable JAR execution.
- **Alibaba Cloud Terraform provider or ROS:** current `user_data` schema and how resources behave when templates are updated.

**Core principle:** Treat **ECS user data** as input instructions, **cloud-init** as the in-guest executor, **images** as versioned baselines, and **health checks** as proof the application can serve requests. Combining these with RAM roles, secure networking, immutable artifacts, and CI/CD makes Java/Spring Boot deployments repeatable, scalable, and controllable.
