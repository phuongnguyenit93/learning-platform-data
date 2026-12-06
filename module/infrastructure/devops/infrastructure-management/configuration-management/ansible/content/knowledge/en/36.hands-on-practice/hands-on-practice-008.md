# Deploying a Java Application in Batches with Health Checks and Rollback

## 1. What Problem Does This Hands-On Practice Solve?

You operate a Java application across multiple Linux servers. Version `1.1.0` runs stably; the development team has released `1.2.0`. Replacing the JAR and restarting all machines at once risks taking down the entire service if a startup error or incompatible configuration change occurs. **Rolling deployment** reduces blast radius by updating a batch of machines, checking health, and only then moving to the next batch.

This hands-on exercise in the **Hands-on Practice** chapter of the Ansible infrastructure configuration automation track integrates inventory, SSH connections, playbooks, modules, Jinja2 variables, roles/collections, secret management with Vault, and pre-change checks. You will build a clear workflow distinguishing three outcomes: **deployment succeeded**, **deployment failed but rolled back on the failing host**, and **deployment failed requiring fleet-wide action**.

### Target Outcomes

1. Prepare three Linux machines with Java 17, systemd, and a non-root application user.
2. Use a JAR **pinned by version and verified via SHA-256**; never pull an uncontrolled `latest` tag.
3. Store each release in its own directory and activate it via a `current` symlink.
4. Deploy using **`serial: [1, 2]`**: one canary machine first, then up to two machines per batch.
5. Verify the running process and HTTP `/actuator/health` endpoint requiring **the exact new version**.
6. When a host fails, restore the previous version symlink, restart the service, and verify post-rollback health.
7. **Fail the pipeline** even if host rollback succeeded, so subsequent batches do not keep rolling out a broken release.
8. Understand when to run a **fleet-wide** rollback playbook, verify health externally, and coordinate with load balancers.

**Scope note:** Examples use Ubuntu Server 22.04/24.04, `apt`, systemd, Python on managed nodes, OpenJDK 17, and a JSON-returning HTTP endpoint. URLs, IPs, checksums, hosts, and usernames are **illustrative samples**, not pre-existing resources. Run only on authorized lab/staging environments. Do not treat this lab as a complete production zero-downtime solution without load balancing, real traffic checks, and database migration planning.

## 2. Architecture and Success Conditions

```mermaid
flowchart TD
    A[CI/Control node: Ansible + release manifest] --> B[Validate version, checksum, and inventory]
    B --> C[Canary: app01]
    C --> D{Health UP and right version?}
    D -- No --> E[Revert to previous on app01, report FAIL]
    D -- Yes --> F[Next batch: app02 + app03]
    F --> G{Health passes per host?}
    G -- No --> H[Roll back failing host, block next batch]
    G -- Yes --> I[Verify fleet and record release]
    E --> J[Investigate/Fleet rollback if needed]
    H --> J
```

This diagram shows **per-host rollback** using `block/rescue`. If `app01` upgraded successfully and `app02` failed, Ansible does not automatically revert `app01` to the old release. Returning the entire fleet to one version requires a **separate global rollback step**; this lesson provides a playbook for that scenario.

### Components

| Component | Role | Limitation |
|---|---|---|
| Control node or Execution Environment | Runs playbooks and schedules batches | Needs SSH to managed hosts; does not necessarily download JARs on behalf of hosts |
| HTTPS artifact repository | Stores JARs by approved version and checksum | Must prevent overwriting artifacts under an existing version |
| `app01`, `app02`, `app03` | Three Ubuntu managed nodes | Require Python, systemd, Java, and appropriate `become` rights |
| `/opt/demo-java/releases/<version>/app.jar` | Stores each release separately | Older versions must be retained for rollback |
| `/opt/demo-java/current` | Symlink pointing to active release | Never use this path as a continuous data-write directory |
| `demo-java.service` | Systemd service running the JAR via `current` | Unit remains stable across releases |
| `GET /actuator/health` | Checks `status=UP` and `version` | Only proves dependencies that the endpoint actually verifies |

### Desired Layout

```text
/opt/demo-java/
├── releases/
│   ├── 1.1.0/
│   │   └── app.jar
│   └── 1.2.0/
│       └── app.jar
└── current -> /opt/demo-java/releases/1.2.0
```

Each release lives in its own directory. The service always runs `/opt/demo-java/current/app.jar`, so switching versions simply repoints the symlink and restarts the service. Rolling back repoints the symlink to the old release and restarts, **without re-downloading the old JAR over the network if it was safely preserved**.

## 3. Prepare the Lab Environment

### 3.1. Minimum Requirements

- A Linux control node with `ansible-core` and SSH connectivity to three Ubuntu VMs; in CI/Controller, the runtime receives matching collections and credentials.
- Three VMs with Ansible-compatible Python, systemd, and `sudo`. The `ansible_deploy` user holds administrative rights **within the lab** to install the JRE and create the unit; never share production credentials.
- VMs can download artifacts over HTTPS and trust the repository's CA; in air-gapped production networks, use an internal mirror or distribute via the control node.
- An **actually runnable JAR** executed with `java -jar app.jar`, reading `PORT` from the environment and serving `GET /actuator/health` returning JSON such as `{"status":"UP","version":"1.2.0"}`.
- No other process holds port `8080` on the VMs, the app account can read the JAR, and disk space holds at least two releases.

To focus on Ansible, you can use a Spring Boot JAR packaged by your developers with health endpoints enabled and a `version` field added per application contract. **Spring Boot Actuator does not return a `version` field by default in every app**; add it or adapt the version check to your real endpoint/header. Section 4 provides a tiny zero-Spring Java app so you can practice from scratch.

### 3.2. Project File Structure

```text
java-rolling-lab/
├── inventory/
│   └── staging.yml
├── release.yml
├── rollback.yml
├── playbooks/
│   ├── bootstrap.yml
│   ├── rolling-deploy.yml
│   └── rollback-all.yml
└── java-src/
    └── DemoApp.java
```

This structure is what the learner **creates in the lab project**. This lesson file contains only Markdown documentation and does not auto-create those files in your workspace.

### 3.3. Inventory and Connection Details

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.11
        app02.example.test:
          ansible_host: 192.0.2.12
        app03.example.test:
          ansible_host: 192.0.2.13
      vars:
        ansible_connection: ssh
        ansible_user: ansible_deploy
```

`192.0.2.x` addresses belong to documentation space and cannot connect until replaced with real lab VMs. Supply SSH private keys via an SSH agent, Machine Credential, or runner secret store; **never store private keys in the inventory**. Verify SSH host keys via `known_hosts` or a trusted host CA. The `ansible_deploy` account must have policy-approved `sudo` strictly on the managed VMs.

```bash
# Inspect inventory/playbook only; makes no changes on targets.
ansible-inventory -i inventory/staging.yml --graph

# Test SSH connectivity and Python on lab VMs.
ansible -i inventory/staging.yml appservers -m ansible.builtin.ping
```

`ansible.builtin.ping` here is not ICMP; it verifies connectivity and Linux Python module execution. On `UNREACHABLE`, fix SSH, networking, host keys, and accounts before deploying; never disable host-key checking just to bypass errors.

## 4. Build a Small JAR with a Health Endpoint for Testing

If you lack a pre-built Java artifact, create a minimal Java SE app using JDK 17's `jdk.httpserver`. It only returns health and version, **not representing production health checks** covering databases, queues, or external dependencies.

```java
// java-src/DemoApp.java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.io.OutputStream;

public final class DemoApp {
    private static final String VERSION = "1.1.0";

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer server = HttpServer.create(
            new InetSocketAddress("0.0.0.0", port), 0);

        server.createContext("/actuator/health", exchange -> {
            sendJson(exchange, 200,
                "{\"status\":\"UP\",\"version\":\"" + VERSION + "\"}");
        });
        server.createContext("/", exchange -> {
            sendJson(exchange, 200, "{\"version\":\"" + VERSION + "\"}");
        });
        server.start();
    }

    private static void sendJson(HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }
}
```

**Purpose of this code:** Lets you produce two JARs with different `VERSION` strings and a structured JSON health endpoint. On real systems, never expose unauthenticated management endpoints to the Internet; use internal networks, firewalls, authentication, or interface binding per policy. This example handles only simple GETs without HTTP method validation, graceful shutdown signals, dependency readiness, TLS, or production logging.

On a build machine with JDK 17:

```bash
cd java-src

# JDK provides javac and jar; target servers only need JRE.
javac --add-modules jdk.httpserver DemoApp.java
jar --create --file app.jar --main-class DemoApp DemoApp.class

# Test locally on the build host, default PORT 8080.
java --add-modules jdk.httpserver -jar app.jar
```

In another terminal on the build machine:

```bash
curl --fail --silent http://127.0.0.1:8080/actuator/health
# Expected: {"status":"UP","version":"1.1.0"}
```

Then stop the test app and publish JAR `1.1.0` to an authorized artifact repository. To build `1.2.0`, change **only** `VERSION = "1.2.0"`, rebuild the JAR, and store it at a **different version path**. Each JAR gets its own SHA-256 checksum. Never overwrite `1.1.0` after release; never let one version point to two different binaries.

```bash
# On a trusted build host, inspect each artifact's checksum before publishing.
sha256sum app.jar
```

Record the checksum produced by your trusted release pipeline in the manifest; never copy a sample hash and treat it as a real JAR's hash. The example repo uses HTTPS at `https://artifacts.example.test/demo-java/<version>/app.jar`: this is a **placeholder endpoint**, which must be replaced with your approved repository/mirror and authentication mechanism.

## 5. Lock Release Metadata

Instead of passing an ambiguous filename like `app-latest.jar`, create a manifest containing **version**, **checksum**, and **artifact source**. The checksum must match the real approved JAR:

```yaml
# release.yml — values replaced in lab when publishing artifact.
---
java_release_version: '1.1.0'
java_release_sha256: 'REPLACE_WITH_64_HEX_CHAR_SHA256_OF_REAL_JAR'
java_artifact_base_url: 'https://artifacts.example.test/demo-java'
java_root: /opt/demo-java
java_service: demo-java
java_app_port: 8080
```

`REPLACE_WITH_...` is intentionally **not a valid checksum**. Replace it before real runs; the playbook's `assert` rejects checksums that are not 64 hex characters. Once `1.1.0` runs stably, update `java_release_version` and `java_release_sha256` to the approved `1.2.0` metadata. Track per-release manifests in Git or a release system with change history, review, and approval.

**Why verify checksums?** HTTPS protects transit to the repository yet does not guarantee a JAR was not altered by a publishing mistake, cache issue, or overly broad write access. `get_url` with `checksum: 'sha256:<hash>'` verifies the downloaded artifact matches pinned bytes. Still, if an attacker controls both the JAR and manifest checksum, SHA-256 alone cannot prove provenance: protect manifest write access, repository integrity, and signatures/provenance where policy requires.

### Keep Releases Immutable

The convention `/opt/demo-java/releases/<version>/app.jar` enforces **immutable releases**: never modify JAR contents under an already-published version. To uphold this, the deployment playbook will:

1. Verify that if the target version's JAR already exists, its checksum **must** match the manifest.
2. Download the JAR only if absent; never overwrite an existing JAR under an old version.
3. Verify the checksum after downloading.
4. Update the `current` symlink only after the target artifact is validated.

This also prevents repeat runs from accidentally mutating the active release's binary.

## 6. One-Time Bootstrap: Java, Application Account, and Systemd

Separate host preparation from release switching. When deploying a new JAR and needing rollback, **never simultaneously change Java versions, systemd units, database schemas, or account permissions** inside an irreversible step. Infrastructure baselines deserve separate testing and planning.

Create `playbooks/bootstrap.yml`:

```yaml
# playbooks/bootstrap.yml
---
- name: Prepare Ubuntu hosts for the Java application
  hosts: appservers
  gather_facts: false
  become: true
  serial: 1
  vars_files:
    - ../release.yml

  tasks:
    - name: Install OpenJDK 17 runtime
      ansible.builtin.apt:
        name: openjdk-17-jre-headless
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Create application group
      ansible.builtin.group:
        name: demoapp
        system: true
        state: present

    - name: Create unprivileged application account
      ansible.builtin.user:
        name: demoapp
        group: demoapp
        system: true
        create_home: false
        shell: /usr/sbin/nologin
        state: present

    - name: Create release storage root
      ansible.builtin.file:
        path: '{{ java_root }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Create immutable release storage
      ansible.builtin.file:
        path: '{{ java_root }}/releases'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Install stable systemd service unit
      ansible.builtin.copy:
        dest: /etc/systemd/system/demo-java.service
        owner: root
        group: root
        mode: '0644'
        content: |
          [Unit]
          Description=Demo Java Application
          Wants=network-online.target
          After=network-online.target

          [Service]
          Type=simple
          User=demoapp
          Group=demoapp
          Environment=PORT={{ java_app_port }}
          WorkingDirectory={{ java_root }}/current
          ExecStart=/usr/bin/java --add-modules jdk.httpserver -jar {{ java_root }}/current/app.jar
          Restart=on-failure
          RestartSec=3
          NoNewPrivileges=true
          PrivateTmp=true

          [Install]
          WantedBy=multi-user.target

    - name: Reload systemd and enable service for future starts
      ansible.builtin.systemd_service:
        name: demo-java
        daemon_reload: true
        enabled: true
```

In this bootstrap step, **the service is enabled but not yet `started`**: the JAR is not staged yet and `current` does not exist. The unit matches the Java SE lab in section 4. For Spring Boot, drop `--add-modules jdk.httpserver`, pass `--server.port`/environment variables as needed, and add systemd hardening, logging, resource limits, and secret delivery.

The `demoapp` account has no interactive login shell, needs no root rights, and only reads root-owned release directories. Any writable config or app data must live in a **separate directory with appropriate ownership/ACLs**, never inside immutable release folders. `NoNewPrivileges` and `PrivateTmp` are basic hardening flags; real systems need threat modeling and compatibility testing.

Run on authorized lab VMs:

```bash
ansible-playbook -i inventory/staging.yml playbooks/bootstrap.yml --syntax-check
ansible-playbook -i inventory/staging.yml playbooks/bootstrap.yml
```

If `apt` cannot install OpenJDK, check Ubuntu repositories, proxies, CA certificates, CPU architecture, and distro release. If the service unit later changes during another bootstrap run, evaluate **whether running services must restart to pick up unit changes**; this lesson keeps the unit as a stable baseline and uses the rolling playbook strictly for JAR upgrades.

## 7. Before Switching Releases: Safety Checks

A rolling deployment must know **what version is currently running before changing anything**. On each host, `/opt/demo-java/current` is either absent (initial install) or a **symlink** pointing to a managed release directory. If `current` is a regular directory or a symlink pointing outside the allowed area, never overwrite it blindly.

We use:

- `ansible.builtin.stat` with `follow: false` to inspect the symlink without resolving through it.
- `stat.lnk_source` to record the resolved link target when present.
- `ansible.builtin.assert` to reject invalid `current` types, bad checksums, or malformed versions.
- `ansible.builtin.uri` to confirm the **currently running release is healthy** before upgrading; if the baseline is already broken, rolling back to it is not a reliable recovery plan.
- `ansible.builtin.get_url` to stage and verify the target JAR **before switching the symlink**.

### Why Not Delete Old JARs Immediately After Upgrade?

Fast rollback depends on keeping **the previous release on disk**. If a playbook deletes every old folder immediately after health checks pass, rollback would have to re-download the old artifact, introducing network/permission dependencies during an outage. Retain approved older releases under a retention policy and prune thoughtfully **after an observation window**, never automatically inside `rescue`.

### Do Not Treat `--check` as a Full Rollback Rehearsal

Some modules skip creating files/symlinks under `--check`, preventing subsequent health checks or `stat` assertions from reflecting simulated states. This lesson's rolling playbook **refuses to run in check mode** so learners do not mistake a non-mutating run for a tested rollback. Before touching real machines, use `--syntax-check`, `--list-hosts`, manifest/artifact verification, and lab tests; if dry-runs are needed, design a dedicated read-only preflight playbook.

## 8. Rolling Deployment Playbook: Canary, Health, and Per-Host Rollback

Create `playbooks/rolling-deploy.yml` as below. This is the **complete playbook**, not disconnected snippets to assemble yourself. Execution splits into two key phases:

1. **Preflight and artifact staging**: validate variables, record previous version, verify current health, stage target JAR, and verify checksum. Failures here leave `current` untouched, requiring no rollback.
2. **Release activation inside `block`**: update symlink, restart if changed, check HTTP health and version. On failure, `rescue` restores the prior version or halts a first install, then runs **`fail`** so Ansible blocks all remaining batches.

```yaml
# playbooks/rolling-deploy.yml
---
- name: Roll out a validated Java release in controlled batches
  hosts: appservers
  gather_facts: false
  become: true
  serial: [1, 2]
  any_errors_fatal: true
  vars_files:
    - ../release.yml
  vars:
    java_release_dir: '{{ java_root }}/releases/{{ java_release_version }}'
    java_release_jar: '{{ java_release_dir }}/app.jar'
    java_current: '{{ java_root }}/current'

  pre_tasks:
    - name: Require real deploy instead of simulating rollback with check mode
      ansible.builtin.assert:
        that:
          - not ansible_check_mode
        fail_msg: Use syntax and read-only preflight for preview, not --check.

    - name: Validate release inputs and fixed lab target
      ansible.builtin.assert:
        that:
          - java_root == '/opt/demo-java'
          - java_service == 'demo-java'
          - java_release_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - java_release_sha256 is match('^[0-9A-Fa-f]{64}$')
          - (java_app_port | int) >= 1024
          - (java_app_port | int) <= 65535
          - java_artifact_base_url is match('^https://')
        fail_msg: Release manifest is incomplete, malformed or not approved.

    - name: Inspect current release symlink without following it
      ansible.builtin.stat:
        path: '{{ java_current }}'
        follow: false
      register: java_current_stat

    - name: Refuse unexpected current path type
      ansible.builtin.assert:
        that:
          - >-
            (not java_current_stat.stat.exists)
            or (java_current_stat.stat.islnk | default(false))
        fail_msg: Current path must be absent or a managed symlink.

    - name: Remember prior active release for this host
      ansible.builtin.set_fact:
        java_had_previous: '{{ java_current_stat.stat.islnk | default(false) }}'
        java_previous_target: '{{ java_current_stat.stat.lnk_source | default("") }}'
        java_previous_version: >-
          {{ (java_current_stat.stat.lnk_source | default("")) | basename }}

    - name: Refuse prior symlink outside managed release storage
      ansible.builtin.assert:
        that:
          - >-
            java_previous_target is
            match('^/opt/demo-java/releases/[A-Za-z0-9][A-Za-z0-9._-]*$')
        fail_msg: Prior release target is outside the approved directory.
      when: java_had_previous | bool

    - name: Inspect previous JAR before relying on rollback
      ansible.builtin.stat:
        path: '{{ java_previous_target }}/app.jar'
        follow: false
      register: java_previous_jar
      when: java_had_previous | bool

    - name: Require a real previous release if current is present
      ansible.builtin.assert:
        that:
          - java_previous_jar.stat.exists
          - java_previous_jar.stat.isreg
        fail_msg: Current link has no regular previous JAR to roll back to.
      when: java_had_previous | bool

    - name: Check current health before modifying a running service
      ansible.builtin.uri:
        url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: [200, 503]
        return_content: true
        timeout: 5
      register: java_before_health
      retries: 3
      delay: 3
      until: >-
        (java_before_health.status | default(0) | int == 200)
        and ((java_before_health.json | default({})).get('status', '') == 'UP')
        and ((java_before_health.json | default({})).get('version', '')
             == java_previous_version)
      changed_when: false
      when: java_had_previous | bool

    - name: Ensure destination directory for the new version exists
      ansible.builtin.file:
        path: '{{ java_release_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Inspect existing JAR for this exact release version
      ansible.builtin.stat:
        path: '{{ java_release_jar }}'
        follow: false
        get_checksum: true
        checksum_algorithm: sha256
      register: java_existing_jar

    - name: Reject attempt to overwrite a released version with different bytes
      ansible.builtin.assert:
        that:
          - java_existing_jar.stat.isreg
          - >-
            (java_existing_jar.stat.checksum | lower)
            == (java_release_sha256 | lower)
        fail_msg: Existing JAR checksum differs; release versions are immutable.
      when: java_existing_jar.stat.exists

    - name: Download JAR only when the version has not been staged
      ansible.builtin.get_url:
        url: '{{ java_artifact_base_url }}/{{ java_release_version }}/app.jar'
        dest: '{{ java_release_jar }}'
        checksum: 'sha256:{{ java_release_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true
      when: not java_existing_jar.stat.exists

    - name: Calculate checksum after staging JAR
      ansible.builtin.stat:
        path: '{{ java_release_jar }}'
        get_checksum: true
        checksum_algorithm: sha256
        follow: false
      register: java_staged_jar

    - name: Verify staged artifact before switching service
      ansible.builtin.assert:
        that:
          - java_staged_jar.stat.exists
          - java_staged_jar.stat.isreg
          - >-
            (java_staged_jar.stat.checksum | lower)
            == (java_release_sha256 | lower)
        fail_msg: Artifact was not staged with its approved SHA-256.

  tasks:
    - name: Activate and validate one host or restore its previous release
      block:
        - name: Point current symlink to the validated release
          ansible.builtin.file:
            src: '{{ java_release_dir }}'
            dest: '{{ java_current }}'
            state: link
            force: true
          register: java_activation

        - name: Restart service after release symlink changes
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: restarted
          when: java_activation.changed

        - name: Ensure service is started when release is already active
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: started

        - name: Wait until new release is UP and reports the expected version
          ansible.builtin.uri:
            url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
            method: GET
            status_code: [200, 503]
            return_content: true
            timeout: 5
          register: java_new_health
          retries: 12
          delay: 5
          until: >-
            (java_new_health.status | default(0) | int == 200)
            and ((java_new_health.json | default({})).get('status', '') == 'UP')
            and ((java_new_health.json | default({})).get('version', '')
                 == java_release_version)
          changed_when: false

      rescue:
        - name: Repoint symlink to previous release if one existed
          ansible.builtin.file:
            src: '{{ java_previous_target }}'
            dest: '{{ java_current }}'
            state: link
            force: true
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Restart original service after restoring the symlink
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: restarted
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Require former release to be healthy after rollback
          ansible.builtin.uri:
            url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
            method: GET
            status_code: [200, 503]
            return_content: true
            timeout: 5
          register: java_rollback_health
          retries: 12
          delay: 5
          until: >-
            (java_rollback_health.status | default(0) | int == 200)
            and ((java_rollback_health.json | default({})).get('status', '') == 'UP')
            and ((java_rollback_health.json | default({})).get('version', '')
                 == java_previous_version)
          changed_when: false
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Stop unverified service on a first-ever install
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: stopped
          when: not (java_had_previous | bool)

        - name: Remove current link when no previous release existed
          ansible.builtin.file:
            path: '{{ java_current }}'
            state: absent
          when: not (java_had_previous | bool)

        - name: Mark deployment failed even if host rollback succeeded
          ansible.builtin.fail:
            msg: >-
              Deployment of {{ java_release_version }} failed on
              {{ inventory_hostname }}. Previous release was restored
              when available; investigate before resuming other batches.
```

### Why Is the Code Structured This Way?

**First, stage the JAR before stopping the service.** Network errors, checksum mismatches, or missing artifacts typically happen during download; catching them before switching the symlink avoids unnecessary downtime.

**Second, never alter an existing version's JAR.** If `1.2.0/app.jar` already exists with a different checksum than approved, the playbook aborts rather than overwriting it and restarting without change history.

**Third, capture `previous_target` per host.** Hosts may be on different releases after an interrupted rollout. `java_previous_target` belongs to the current host, so `rescue` restores **that specific host's prior state**, instead of assuming every machine was on `1.1.0`.

**Fourth, health checks must validate both status and version.** If the old process stayed running or startup failed while another process still answered `200`, checking only the HTTP code yields a false positive. Verifying the version in the JSON payload catches binary mismatches; in real apps, add database/queue readiness and external traffic path checks.

**Fifth, rollback is recovery, not turning failure into success.** `rescue` attempts to revert the failing host to its previous release, while the trailing `ansible.builtin.fail` keeps the job marked failed. Paired with `any_errors_fatal: true`, Ansible halts before advancing to later batches whenever the current batch encounters an unrecovered failure.

**Sixth, note the first-install limitation.** When no previous symlink exists, there is no old version to restore. `rescue` stops the service, removes the `current` link, and fails the job. This is why bootstrapping and testing the initial stable release in a lab precedes production rolling upgrades.

### Deployment Assumptions

- `demo-java` has been bootstrapped; `releases` directory and `demoapp` user exist.
- `current` is a workflow-managed symlink. If the path is a real directory, the playbook refuses to proceed so unmanaged data is never wiped or overwritten.
- The artifact repository hosts versioned JARs with true checksums and hosts can pull them. If registry auth tokens are needed, deliver credentials securely per module docs without embedding secrets in URLs or logs.
- `/actuator/health` is exposed only on authorized networks; the demo app returns `status` and `version` as in section 4. The playbook probes `127.0.0.1` from **the managed host itself**.
- If multiple apps share ports, session state, or databases, add contention locking, readiness probes, and migration safety before applying this pattern.

**Important note on error scope:** If a host fails **before** the activation `block` (for example, JAR download fails), the playbook fails without running `rescue` because the active release was never switched. If failure occurs **inside** activation, `rescue` runs. If rollback itself fails, the job still fails and requires manual intervention; never claim a host is safe while its rollback health check failed.

## 9. Execute the Lab Deployment Scenario

### 9.1. Step 1 — Deploy the Stable Version Across All Three Hosts

First build and publish JAR `1.1.0` whose health endpoint returns `{"status":"UP","version":"1.1.0"}`; replace the checksum in `release.yml` with the real SHA-256 verified by your build/release process. Run bootstrap, then deploy:

```bash
# Always preview host scope and parse the playbook first.
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml --list-hosts

# Run only on lab VMs with JAR and artifact access configured.
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml
```

On the first run, no `current` symlink exists yet. The playbook stages `1.1.0`, creates the symlink, and starts the service. Only after canary health passes does Ansible start the next batch. If `1.1.0` fails on the canary with no previous release, `rescue` **stops the service and removes the symlink**, failing the job so you can fix the artifact or lab setup.

Inspect an authorized VM directly:

```bash
# Illustrative commands run on the Linux managed host.
readlink -f /opt/demo-java/current
sudo systemctl status demo-java
curl --fail --silent http://127.0.0.1:8080/actuator/health
```

Expect `current` pointing to `1.1.0`, service `active (running)`, and the endpoint returning `UP` with version `1.1.0`. Checking only `systemctl is-active` does not tell you whether the app actually serves the expected response.

### 9.2. Step 2 — Roll Out the New Version in Batches

Build and publish JAR `1.2.0`, updating **both** `java_release_version` and `java_release_sha256` in `release.yml`. Then re-run the rolling playbook. Expected outcome:

- On `app01`, JAR `1.2.0` is verified, `current` switches to `1.2.0`, systemd restarts, and the endpoint returns `UP` + `1.2.0`.
- Only once `app01` succeeds does the next batch update `app02` and `app03`.
- Each host retains `releases/1.1.0/app.jar` for rollback.
- The job succeeds only when all three hosts pass verification.

**Note:** `serial: [1, 2]` does not promise simultaneously updating two hosts in lockstep regardless of `forks` or connection speed. It caps batch size per Ansible strategy; within a batch, hosts can progress at slightly different speeds. If one host in a two-host batch fails, the sibling host may already have switched releases before the failure is caught.

### 9.3. Step 3 — Re-Run to Verify Idempotency

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml
```

Assuming nothing external changed releases, symlinks, or service state, the second run is expected to:

- Skip re-downloading the JAR when the file already exists with matching checksum.
- Leave `current` untouched since the symlink already points to the target version.
- Skip restarting the service just to "redo" deployment.
- Still run HTTP GET to verify health and version.

Read/state tasks return `ok`; any unexpected `changed` task warrants investigation. Never force `changed_when: false` on a genuinely mutating action just to make reports look clean.

### 9.4. Step 4 — Simulate Failure to Observe Rollback

In the **lab**, build a JAR `1.2.1` deliberately returning `{"status":"DOWN","version":"1.2.1"}` or an invalid JSON schema on health, and publish it with its real checksum. Update only version and checksum and re-run rolling deploy. Expectations:

1. Ansible downloads and verifies `1.2.1`.
2. Canary switches `current` and restarts the service; health fails after the bounded retries.
3. `rescue` repoints `current` back to `1.2.0`, restarts, and verifies `1.2.0` health.
4. The `fail` task ends the job in failure; the next batch **never deploys `1.2.1`**.
5. `1.2.1` may remain under `releases` for investigation; never treat it as active after a successful rollback.

You can also test a mismatched checksum. That must fail **before the symlink changes**, causing zero rollout downtime and needing no rescue. Never simulate errors by deleting critical OS files, breaking production sudoers, or cutting management networking on real machines.

## 10. Fleet-Wide Rollback: Returning All Hosts to an Approved Version

Per-host rollback in section 8 **does not automatically revert hosts that succeeded in earlier batches**. If `app01` moved to `1.2.0` and `app02` failed, halting the job leaves a mixed fleet: one host on `1.2.0` and two on `1.1.0`. That is an intentional consequence of rolling deployments, not a bug in `block/rescue`.

When you decide to revert the **entire fleet** to `1.1.0`, use a dedicated rollback manifest:

```yaml
# rollback.yml
---
java_rollback_version: '1.1.0'
java_rollback_sha256: 'REPLACE_WITH_64_HEX_CHAR_SHA256_OF_OLD_JAR'
```

Never guess the prior version from a registry's `latest` tag. The rollback version must be **explicitly approved**, and the old JAR must exist with matching checksum on every host in scope. If a host lacks the old JAR, halt and stage the verified artifact safely before repointing symlinks.

Create `playbooks/rollback-all.yml`:

```yaml
# playbooks/rollback-all.yml
---
- name: Restore a previously approved release across appservers
  hosts: appservers
  gather_facts: false
  become: true
  serial: [1, 2]
  any_errors_fatal: true
  vars_files:
    - ../release.yml
    - ../rollback.yml
  vars:
    java_rollback_dir: '{{ java_root }}/releases/{{ java_rollback_version }}'
    java_rollback_jar: '{{ java_rollback_dir }}/app.jar'
    java_current: '{{ java_root }}/current'

  pre_tasks:
    - name: Reject check mode for a real rollback transaction
      ansible.builtin.assert:
        that:
          - not ansible_check_mode

    - name: Verify target rollback version and hash are approved
      ansible.builtin.assert:
        that:
          - java_root == '/opt/demo-java'
          - java_service == 'demo-java'
          - java_rollback_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - java_rollback_sha256 is match('^[0-9A-Fa-f]{64}$')

    - name: Inspect target rollback artifact on this host
      ansible.builtin.stat:
        path: '{{ java_rollback_jar }}'
        follow: false
        get_checksum: true
        checksum_algorithm: sha256
      register: java_rollback_file

    - name: Refuse missing or modified rollback artifact
      ansible.builtin.assert:
        that:
          - java_rollback_file.stat.exists
          - java_rollback_file.stat.isreg
          - >-
            (java_rollback_file.stat.checksum | lower)
            == (java_rollback_sha256 | lower)
        fail_msg: The requested rollback JAR is missing or has a wrong hash.

    - name: Inspect current active path
      ansible.builtin.stat:
        path: '{{ java_current }}'
        follow: false
      register: java_before_rollback

    - name: Refuse replacing an unmanaged regular path
      ansible.builtin.assert:
        that:
          - >-
            (not java_before_rollback.stat.exists)
            or (java_before_rollback.stat.islnk | default(false))

  tasks:
    - name: Activate approved rollback release
      ansible.builtin.file:
        src: '{{ java_rollback_dir }}'
        dest: '{{ java_current }}'
        state: link
        force: true
      register: java_rollback_link

    - name: Restart when the active symlink changed
      ansible.builtin.systemd_service:
        name: '{{ java_service }}'
        state: restarted
      when: java_rollback_link.changed

    - name: Ensure target service is started
      ansible.builtin.systemd_service:
        name: '{{ java_service }}'
        state: started

    - name: Require old release to be healthy and report its exact version
      ansible.builtin.uri:
        url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: [200, 503]
        return_content: true
        timeout: 5
      register: java_rollback_result
      retries: 12
      delay: 5
      until: >-
        (java_rollback_result.status | default(0) | int == 200)
        and ((java_rollback_result.json | default({})).get('status', '') == 'UP')
        and ((java_rollback_result.json | default({})).get('version', '')
             == java_rollback_version)
      changed_when: false
```

Validate first, then roll back **against the right inventory and approved scope**:

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml --list-hosts

# Run real rollback on lab/staging after approval.
ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml
```

The global rollback playbook also uses `serial` and health verification. If any host lacks the artifact or fails to start the old release, the job **fails and halts remaining batches**; handle that as an incident rather than switching to an unmanifested version automatically.

**Distinguish the two rollback mechanisms:** `rescue` in section 8 is per-host recovery triggered immediately on failure using the symlink captured **before that host's change**. `rollback-all.yml` is a fleet-wide operational decision pinned to an **approved rollback version and checksum**. When two versions have incompatible APIs or database schemas, fleet rollback still requires checking API contracts and DB migrations; reverting a JAR does not automatically undo data migrations.

## 11. Health Checks at the Right Layer: Localhost, External, and Through the Load Balancer

Health check `http://127.0.0.1:8080/actuator/health` executes on the managed host and proves that machine's process responds locally. It **does not prove** end users coming through a load balancer can reach the application.

| Check Type | Where It Runs | What It Detects | What It Does Not Prove |
|---|---|---|---|
| Systemd `state: started` | Managed node | Systemd-managed process is running | HTTP readiness, DB connectivity, app version |
| HTTP `127.0.0.1` | Managed node | Local endpoint responds with expected payload | Firewall, LB, DNS, or external TLS |
| HTTP to host IP from control node | `delegate_to: localhost` | Controller has network reachability to app | Live user traffic path through LB |
| Synthetic transaction via LB | Client/monitoring vantage point | Routing/TLS and one real business flow | Dependencies not exercised by that transaction |
| Readiness checking DB/queue | Inside app | Critical dependencies meet health contract | Throughput and latency under real load |

### 11.1. Check Each VM from the Control Node

If lab networking allows the control node to reach the application port on VMs, add an optional post-deploy playbook:

```yaml
# playbooks/external-verify.yml — optional playbook
---
- name: Verify each selected appserver from the Ansible control node
  hosts: appservers
  gather_facts: false
  become: false
  serial: 1
  vars_files:
    - ../release.yml
  tasks:
    - name: Check HTTP availability and exact version from outside the VM
      ansible.builtin.uri:
        url: 'http://{{ hostvars[inventory_hostname].ansible_host | default(inventory_hostname) }}:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      delegate_to: localhost
      register: java_external_health
      retries: 5
      delay: 3
      until: >-
        (java_external_health.status | default(0) | int == 200)
        and ((java_external_health.json | default({})).get('status', '') == 'UP')
        and ((java_external_health.json | default({})).get('version', '')
             == java_release_version)
      changed_when: false
```

External verification requires network routing/firewalls allowing the controller to reach port 8080 and must obey TLS/auth policies. If real traffic uses HTTPS, use HTTPS with a trusted CA. Keep the URL on a single line so YAML line folding cannot inject spaces into hostnames or ports. **Delegation context note:** `ansible_host` on a delegated task can resolve relative to the delegated host; use `hostvars[inventory_hostname].ansible_host` to read the **original managed host's** address.

### 11.2. Rolling Deployment Behind a Load Balancer

In production behind a load balancer, a safer **per-host** sequence is:

1. Mark the host to stop receiving **new connections** from the load balancer.
2. Wait for in-flight requests/connections to drain within an appropriate timeout.
3. Verify the host qualifies for rollback, stage the new artifact, and verify it.
4. Switch symlink/restart; verify local health and, where needed, external visibility.
5. Re-enable the host in the LB **only after readiness passes**.
6. On failure, roll back and verify old-version health; re-attach to the LB only if the old version is genuinely healthy.
7. Record job ID, batch, version, health results, and user-facing error rates.

In Ansible, LB drain/re-enable actions can use official collections/APIs or `ansible.builtin.uri` **on the control node/gateway** with a least-privilege token. These steps are **LB-vendor-specific** and cannot be written as one generic API call across Nginx, HAProxy, AWS ALB, and other load balancers. Never assume `serial: 1` alone avoids dropping active user requests.

### 11.3. Multiple Batches and Health Thresholds

In a two-host batch, `any_errors_fatal: true` halts subsequent batches on failure yet **does not automatically revert a sibling host in the same batch that already succeeded**. To return the entire fleet to one version, trigger a global rollback after assessing overall fleet state.

For strict SLOs, also monitor error rates, latency, saturation, and synthetic transactions via the LB. A `{"status":"UP"}` response can mislead if the endpoint skips checking databases, caches, permissions, or common queries.

## 12. Integrating the Lab into CI/CD

In pipelines, separate responsibilities and privileges clearly. **Code-check jobs** need no production SSH keys; **rollout jobs** require approved inventories and credentials. Never grant sensitive secrets to untrusted pull requests.

```mermaid
flowchart TD
    A[Commit + artifact build] --> B[Java unit tests, artifact SHA-256 verification]
    B --> C[ansible-lint + syntax check]
    C --> D[Integration in lab environment]
    D --> E[Approve version and release manifest]
    E --> F[Bootstrap if new infrastructure]
    F --> G[Canary app01]
    G --> H{Health + version + observation pass?}
    H -- Yes --> I[Batch app02, app03]
    H -- No --> J[Host rescue + pipeline FAIL]
    I --> K[External health / synthetic transaction]
    K --> L{Meets SLO?}
    L -- Yes --> M[Mark release successful]
    L -- No --> N[Decide on rollback-all]
```

### 12.1. Which Checks Run Before Production?

| Check Gate | Content | Production Rights Needed? |
|---|---|---|
| Java unit tests | JAR builds and app logic passes | No |
| Artifact verification | Checksum, version manifest, provenance, image/SBOM if any | No, if using test artifacts or public metadata |
| Ansible lint | FQCN, YAML, task naming, and project standards | No |
| Syntax | `--syntax-check` across all three playbooks | No |
| Lab integration | Bootstrap, deploy, health, fault injection, rollback | Lab credentials only |
| Staging canary | Staging SSH/registry access and traffic checks | Staging credentials only |
| Production rollout | Production inventory and approved Machine/Vault/API credentials | Yes, via controlled job |

**Key distinction:** lint and syntax checks neither run the app nor prove HTTPS repositories work or services have right permissions. Conversely, integration on a lab VM does not prove production shares identical databases, firewalls, TLS, or resource limits. Each test layer mitigates a distinct risk set.

### 12.2. Pass Release Manifests, Not Secrets

A reliable workflow passes **version, checksum, code revision, and approval** from build/release to deployment. If the artifact repository requires an auth token, supply the token to **where the JAR is downloaded** (the managed host in this example) via an approved credential or secret delivery mechanism. Never assume control-node environment variables exist on managed hosts automatically.

Safer options when VMs should not hold registry tokens:

- Use an internal repository/mirror authorizing hosts by machine identity.
- Download the artifact on the control node with a short-lived token, verify checksum, then `ansible.builtin.copy` to hosts; restrict cache files and clean up after the job.
- Use short-lived pre-signed URLs if supported by the artifact store, controlling scope and preventing URLs from leaking into logs.

For real application secrets deployed alongside the app, use Ansible Vault or a secret manager; **never store secrets in the lab's `release.yml`**. JAR files themselves must never embed hardcoded passwords or private keys.

### 12.3. Controller/AWX and Execution Environments

In Automation Controller/AWX, configure:

1. Project pinned to a reviewed Git commit.
2. Inventory containing `appservers` with staging and production isolated.
3. Execution Environment bundling the right `ansible-core`, collections, and dependencies.
4. Machine Credential scoped to least-privilege SSH/sudo for rollout jobs; supplemental secrets injected via dedicated Vault/Credentials.
5. Separate Job Templates for bootstrap, rolling deploy, external verify, and rollback for distinct approvals and audits.
6. Workflow/approval gates defining **when rollout proceeds**, especially after canary success before expanding across production hosts.

`serial` bounds hosts within **a single job run**. Two concurrent Job Templates targeting `appservers` can still race on symlinks and services even if both set `serial: 1`. Enforce **orchestrator-level concurrency locking** and document who is authorized to trigger rollback.

### 12.4. Why Not Auto-Trigger Global Rollback on Every Failure?

When canary health fails, immediately rolling back the canary and stopping rollout makes sense. When a later batch fails, an incompatible database change or live user traffic may already have hit the new version. Blindly triggering global rollback then **is not always safe**. Production incident response typically evaluates:

- Failure type, which hosts moved to the new version, and data schema dependencies.
- Whether old and new versions are mutually compatible with DB schemas, message formats, sessions, and APIs.
- Whether to **roll forward** with a patch instead of reverting the JAR if a migration cannot be undone.
- Once rollback is approved, using an old manifest with verified checksum and monitoring health per host.

That is why this lesson keeps a dedicated rollback playbook and avoids deleting previous releases right after rollout.

## 13. Hardening Rolling Deployment Safety

### 13.1. A Canary Must Be a Meaningful Observation Point

`serial: [1, 2]` across three hosts updates `app01` first, yet does not make it a full canary if `app01` receives no real traffic. In production, select a canary with:

- Representative configuration and data.
- Clear monitoring for HTTP errors, latency, CPU/memory, and JVM GC.
- Ability to drain and re-attach to the load balancer individually.
- An observation soak period after health passes, not just a single HTTP request.

Within one inventory group, `serial` batches hosts by Ansible inventory/strategy order. To control canary selection explicitly, create a `canary` inventory group or run one play for the chosen canary host followed by a second play for the remainder. Never assume the first host listed alphabetically is the lowest-risk canary.

### 13.2. Readiness vs Liveness

- **Liveness**: process is running and not deadlocked; failure triggers supervisor restart.
- **Readiness**: this release is ready for live traffic, having loaded config, connected dependencies, and warmed up.
- **Version verification**: response comes from the newly deployed release rather than a leftover old process.
- **Synthetic transaction**: a representative business call through the real ingress path succeeds as expected.

The tiny JAR's `/actuator/health` shows only basic liveness/readiness. For production Spring Boot apps, configure health groups and readiness probes matching system dependencies; never route user traffic just because the JVM opened a socket.

### 13.3. Slow Startups and Timeout Budgets

In the rolling example, `retries: 12`, `delay: 5`, and `timeout: 5` **do not sum to an exact fixed 60 seconds**. Each iteration incurs module overhead, DNS/HTTP latency, timeouts, and scheduling. For slow-starting apps, tune based on measured startup times, autoscaling behavior, and downtime budgets, without raising timeouts indefinitely so jobs hang.

Receiving `503` during brief warm-up can be normal; `until` retries cleanly. Receiving `UP` with the wrong version **must never count as success**. If endpoints require authentication, provide appropriate credentials and set `no_log` whenever responses or headers are sensitive.

### 13.4. Idempotence and Safe Re-Runnability

Playbooks can be interrupted by network drops, CI timeouts, or operator cancellations. On re-run:

- Host already on target version with valid artifact and healthy service → skips symlink changes and unnecessary restarts.
- Host still on old version with target JAR already staged → verifies checksum and proceeds to switch.
- Host holds target version JAR with differing checksum → **halts**, refusing to overwrite the version.
- Host `current` points outside `releases` → **halts**, refusing to assume it is safe to overwrite.
- Host baseline unhealthy before deploy → **halts beforehand**, requiring root-cause check.

These properties make workflows safely re-runnable. Do not expect idempotence if startup/restart logic relies on shell scripts or unconditional `state: restarted`.

## 14. Common Errors and Remedies

| Symptom | Common Cause | Check / Fix |
|---|---|---|
| `UNREACHABLE` before deploy | Wrong SSH key, host key, DNS, firewall | Verify network, identity, `known_hosts`, and inventory |
| Bootstrap fails on `apt` | Proxy, OS repo, missing `sudo`, unsupported package | Verify Ubuntu version, `become` rights, apt sources |
| `demo-java` service not found | Bootstrap never ran or systemd not reloaded | Check unit file and `systemctl daemon-reload` with proper privileges |
| `ExecStart` runs and exits | Corrupt JAR, wrong Java version, main class error | Inspect `journalctl -u demo-java`, Java runtime, and JAR |
| Port `8080` already in use | Leftover process or conflicting app | Inspect sockets/services; avoid indiscriminate kill-all |
| `get_url` TLS failure | Untrusted CA, hostname mismatch, bad cert | Install trusted CA on target; never disable `validate_certs` |
| HTTP 401/403 downloading JAR | Missing repository access or expired token | Check registry credentials and secret delivery policy |
| Manifest SHA-256 invalid | Wrong file/release, repo overwritten, unreviewed manifest | Verify checksum from trusted pipeline; never edit hash blindly |
| Target version JAR exists with different hash | Immutability violated; binary altered | Halt and investigate; publish a new version instead of overwriting |
| Unsafe `current` symlink | Real directory or link outside `releases` created manually | Halt, check permissions/ownership; never force-delete unknown paths |
| Health stays `503` | App not ready, missing DB/queue, bad config | Inspect logs, dependency health, startup timing |
| Health returns `200` with old version | Service did not restart, stale process holds port, or wrong JAR build | Check symlink, PID, process args, and version inside JAR |
| Rescue fails to start old release | Old release deleted/modified or incompatible dependency | Isolate host, verify checksum/logs, follow incident runbook |
| Canary passes, next batch fails | Host/config/data skew or transient error | Inspect failing host; decide global rollback vs roll forward |
| Control-node health fails while localhost passes | Firewall/LB/routing/TLS differs externally | Fix external network path; never drop external check |
| `--check` rejected | Workflow requires real transaction for rollback safety | Use syntax/list/read-only preflight, lab tests, then approved apply |
| Re-run restarts service every time | Link rewritten constantly or `restarted` outside conditional | Check `java_activation.changed` and target link path |
| `rollback-all` fails on a host | Old artifact missing or checksum mismatch | Halt batch; stage/restore approved artifact before retrying |

### Safe Service Diagnostics

On an authorized lab VM:

```bash
# Read-only status and logs; never print application secrets.
sudo systemctl status demo-java --no-pager
sudo journalctl -u demo-java -n 100 --no-pager
readlink -f /opt/demo-java/current
ls -l /opt/demo-java/releases
curl --silent --show-error http://127.0.0.1:8080/actuator/health
```

Application logs can include stack traces, internal paths, or secrets if code logs carelessly; restrict log access and keep raw logs out of public artifacts. When health fails, inspect the **running binary**, service status, networking, and dependencies before increasing `retries`.

## 15. Practice Scenarios and Solution Hints

### Exercise A — Why Not `serial: 100%`?

**Prompt:** Three hosts serve the same application. You change `serial: [1, 2]` to `serial: 100%` for speed. A JAR fails startup on all three machines. How does the impact change?

**Hint:** All three can go down simultaneously before any health check detects failure. With `[1, 2]`, the canary updates first; on failure, rescue and fail-fast prevent touching the other two hosts. Speed must not come at the expense of blast-radius control.

### Exercise B — Looking Only at `active` Service Status

**Prompt:** `systemd_service` succeeds with `state: started`, yet the new JAR binds the port and returns `{"status":"DOWN"}`. Should the pipeline pass?

**Hint:** No. Systemd started only confirms the OS process exists, not readiness. `uri` must confirm HTTP status, `status=UP`, and exact version; exhausting retries must trigger `rescue`.

### Exercise C — Health Returns `UP` with the Wrong Version

**Prompt:** After switching the symlink to `1.2.0`, the endpoint still returns `{"status":"UP","version":"1.1.0"}`. Why is this a failure?

**Hint:** The service may not have restarted, an old process may still own the port, or the wrong JAR was built/published. Checking only `UP` would falsely succeed. Inspect symlink, PID, command line, and SHA-256, and roll back if the new release cannot be verified.

### Exercise D — Different SHA-256 for the Same Version Name

**Prompt:** `releases/1.2.0/app.jar` already exists on the host with a checksum differing from `release.yml`. A colleague suggests adding `force: true` to overwrite and continue. Should you?

**Hint:** No. Immutable versions underpin safe rollback and auditing. Halt, inspect artifact source and manifest, investigate why bytes changed, and publish a new version number if a fix is needed.

### Exercise E — Later Batch Fails After Canary Upgraded

**Prompt:** `app01` upgraded to `1.2.0`; `app02` failed and `rescue` reverted it to `1.1.0`; `app03` stayed untouched. Can you say the whole fleet rolled back?

**Hint:** No. `app01` is still on `1.2.0`. To perform a fleet-wide rollback, run `rollback-all.yml` with the approved old version/checksum to return **all hosts in scope** to a consistent version.

### Exercise F — Rollback When No Previous Release Exists

**Prompt:** Initial deployment of `1.1.0` fails health checks. `current` did not exist beforehand. What does the playbook do?

**Hint:** There is no prior version to restore. `rescue` stops the service, removes `current`, and reports FAIL. Fix startup/health/artifact issues in the lab and redeploy rather than guessing another version.

### Exercise G — Java Account Cannot Read the JAR

**Prompt:** The service runs as `demoapp`, while the JAR has `root:root 0600`. On startup, Java cannot open the file. How do you fix permissions?

**Hint:** The JAR needs read permission for `demoapp`; for a **non-secret artifact**, `root:root 0644` inside a `0755` folder works in the lab. Where stricter policy applies, use an appropriate group such as `root:demoapp 0640`. Never run the service as root just to read the JAR.

### Exercise H — Artifact Mutates Mid-Rollout

**Prompt:** A pipeline pulls from a `latest` endpoint per host, and a new version is published between batches. Half the hosts run `1.2.0` and half run `1.3.0`. How do you prevent this?

**Hint:** Pin a manifest before rollout containing exact version and SHA-256 tied to an approved Git revision/build ID. Every host fetches the versioned path and verifies its checksum rather than resolving `latest` per host.

### Exercise I — Errors Appearing Only Behind the Load Balancer

**Prompt:** Health on `127.0.0.1` passes while users behind the HTTPS LB receive `502`. Where do you look next?

**Hint:** Check the LB-to-host path, security groups/firewalls, port, backend health probes, TLS, upstream routing, and reverse-proxy logs; if live traffic uses HTTPS while Ansible only probed local HTTP, add external probes and synthetic transactions.

### Exercise J — Irreversible Database Migration

**Prompt:** `1.2.0` modified the DB schema and `1.1.0` cannot read the new format. `rescue` reverts the symlink to `1.1.0`, yet the service stays broken. What went wrong?

**Hint:** Reverting binaries does not revert data or schemas. Use **expand–migrate–contract** patterns, backward/forward compatibility across adjacent versions, or explicit migration/roll-forward plans. Assess DB rollback feasibility before deploying; when incompatible, block automatic binary rollback and follow an explicit recovery procedure.

### Exercise K — Second Run Keeps Restarting the Service

**Prompt:** `1.2.0` is running, yet every playbook run restarts the service causing brief disconnects. What are the common causes?

**Hint:** `state: restarted` used unconditionally, symlink rewritten every run, or a template task always reporting `changed`. Restart only when the release link or config genuinely changes; check `java_activation.changed` and `ansible.builtin.file` behavior.

### Exercise L — Competing Concurrent Jobs

**Prompt:** Two pipelines both use `serial: 1` while deploying different versions to `app01` simultaneously. Does `serial` prevent the race?

**Hint:** No. `serial` coordinates hosts **within a single job**. Enforce deployment locks in CI/Controller and policies blocking concurrent releases against the same service/inventory. Log job IDs and release manifests.

## 16. Practice Acceptance Criteria

| Check | Acceptance Evidence | Priority |
|---|---|---|
| Scoped inventory and SSH | `--list-hosts` shows exact three lab VMs and `ping` succeeds | Required |
| JRE and service bootstrap | `java -version` on VM, systemd unit, and `demoapp` account exist | Required |
| Pinned version | Manifest holds approved version, source URL, and 64-hex checksum | Required |
| Initial deployment | `1.1.0` across all three hosts with HTTP health `UP`/matching version | Required |
| Canary before batch | Logs confirm `app01` passed health before the next batch started | Required |
| Release transition | `current` points to `1.2.0`; `1.1.0` remains on disk | Required |
| Idempotence | Re-running `1.2.0` leaves symlink untouched and avoids redundant restarts | Required |
| Rollback on health failure | Broken release reverts to `previous`, old release is healthy, job FAILS | Required |
| Fail-fast | Later hosts/batches do not proceed when prior batch fails | Required |
| Global rollback | `rollback-all.yml` restores all hosts to approved version/hash | Required |
| External traffic | Verified controller → host/LB/synthetic path | Recommended |
| Security | No SSH keys/API tokens in Git/logs; TLS/host keys verified | Required |

**Evaluation rule:** Mark `PASS` only with observed lab evidence. Without an accessible artifact repository or authorized VMs, complete design and syntax verification and note unexecuted steps clearly; never claim a playbook succeeded merely because the YAML looks valid.

## 17. Pre-Production Expansion Checklist

- [ ] Inventory targets exact host groups, valid SSH/WinRM connectivity, and least-privilege accounts.
- [ ] JRE and `demo-java.service` prepared and tested separately before new deployments.
- [ ] JAR, version, SHA-256, and artifact source are approved; never use mutable `latest`.
- [ ] `/opt/demo-java/releases/<version>` is immutable with disk space for at least one rollback release.
- [ ] `current` symlink is workflow-managed; never overwrite unknown directories or delete unmanaged data.
- [ ] `serial` starts with a representative canary and caps batch size within fault tolerance.
- [ ] Health checks verify status, version, and meaningful readiness, not just `systemctl started`.
- [ ] Startup failures, missing artifacts, bad checksums, failing health APIs, and rollbacks have been tested.
- [ ] `rescue` never masks failure: pipeline still FAILS after an unsuccessful rollout.
- [ ] Per-host rollback is distinguished from fleet-wide rollback; a verified rollback manifest exists.
- [ ] DB/schema/queue/session compatibility across old and new releases has been evaluated.
- [ ] Behind an LB, drain, readiness verification, and backend re-enable steps are in place.
- [ ] TLS, repository credentials, SSH keys, Ansible Vault, and job logs are secured.
- [ ] CI gates, approvals, concurrency locks, and separate staging/production permissions exist.
- [ ] Startup timing, health retry budgets, and maintenance windows are measured and aligned.
- [ ] Monitoring/SLOs, rollback-vs-roll-forward criteria, on-call ownership, and deployment evidence are ready.
- [ ] Post-rollout checks verify actual state on **every machine** plus a representative user flow.

## 18. Official References

- [Ansible — Playbook strategies and serial](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, `forks`, `run_once`, `throttle`, and batching.
- [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, and failing host handling.
- [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `any_errors_fatal`, `max_fail_percentage`, `failed_when`.
- [Ansible — `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): artifact download and checksum verification.
- [Ansible — `ansible.builtin.file`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): directories, files, and symlinks.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): metadata, symlinks, SHA-256.
- [Ansible — `ansible.builtin.systemd_service`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/systemd_service_module.html): managing systemd, service state, and `daemon_reload`.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): probing HTTP(S) endpoints, status, JSON, and task retries.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): validating inputs, conditions, and expected state.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): managing secrets for playbooks and inventories.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): designing, securing, and distinguishing health endpoints from full application readiness.

Referenced documentation uses official URLs; when working inside a version-pinned Execution Environment, consult parameters for the **exact `ansible-core`, collection, Java, and Spring Boot versions running** rather than assuming newer options exist on older versions.

## 19. Summary and Operational Takeaways

A trustworthy rolling deployment is more than a `copy JAR → restart` loop. The process needs **immutable release manifests**, **SHA-256-verified artifacts**, **least-privilege access**, **small canary-first batches**, **version-aware health/readiness checks**, **per-host failure rollback**, and **explicit global rollback when batches diverge**.

In this lab, `serial: [1, 2]` limits blast radius; `block/rescue` reverts failing hosts when feasible; `ansible.builtin.fail` prevents false-positive green runs after failed rollouts; and `rollback-all.yml` unifies the fleet on an approved release. Moving to production adds load-balancer draining, SLO monitoring, database compatibility, orchestration locks, and auditing.

**Conclusion:** The ultimate goal is not deploying as fast as possible at any cost, but **deploying under control, catching failures before expanding, keeping serving releases healthy, and maintaining tested rollback paths**. That combines Ansible with DevOps engineering to operate fleets consistently, safely, and reproducibly.
