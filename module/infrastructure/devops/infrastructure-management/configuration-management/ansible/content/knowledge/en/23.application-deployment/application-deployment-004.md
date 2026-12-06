# Managing Release Directories, the Current Symlink, and File Permissions When Deploying Applications with Ansible

When deploying an application directly into a fixed directory such as `/srv/www/shop`, overwriting files while the application is serving requests can cause users to see **a mix of the old and new versions**. If the new version fails, restoring the previous one also becomes difficult. A common layout places **each release in its own directory** and uses a `current` symbolic link to point to the active version.

With Ansible, you can create that structure with `ansible.builtin.file`, place artifacts into a release with `ansible.builtin.copy` or `ansible.builtin.unarchive`, verify them with `ansible.builtin.stat`, and only **switch the `current` symlink after the new release is ready**. At the same time, you must set `owner`, `group`, and `mode` properly, because even a well-structured directory layout creates risks if the application process can overwrite source code or unauthorized users can read secrets.

This lesson belongs to the **Application Deployment** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It applies inventory, connections, playbooks, modules, Jinja2 variables, roles, and collections to automate consistent multi-host deployments with inspectable changes and rollback capability.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of the `releases/` and `shared/` directories and the `current` symbolic link.
- Create safely named release directories, deploy artifacts into them, and verify before shifting traffic.
- Use `ansible.builtin.file` with `state: directory`, `state: link`, and `state: absent`, and use `ansible.builtin.stat` to inspect path state.
- Understand the differences between directory permissions, regular file permissions, and symlink permissions on Linux/POSIX.
- Design `owner`, `group`, and `mode` for read-only application code and writable data.
- Prevent redeploying different content under the same release ID.
- Perform rollback by pointing `current` back to a verified release.
- Recognize the limitations of symlink switching for long-running processes, multiple hosts, and special filesystems.

**Example scope:** target hosts run Linux/POSIX, Ansible connects via SSH with `become` privileges; the main example is a **static website served by Nginx**. On Windows, symbolic link mechanics and suitable modules differ; do not apply these `ansible.builtin.file` examples verbatim to Windows.

## 2. Why Use Release Directories?

### Direct-Overwrite Deployment

~~~text
/srv/www/shop/
├── index.html
├── css/
├── js/
└── assets/
~~~

During a release, if `index.html` is copied before JavaScript files, browsers may fetch the new HTML alongside old JavaScript during that window. If the copy task fails midway, the live directory is left in a half-updated state. Rolling back requires overwriting many files again.

### Release-Directory Organization

~~~text
/srv/www/shop/
├── releases/
│   ├── 2026.11.28-01/
│   │   ├── index.html
│   │   └── assets/
│   └── 2026.12.01-01/
│       ├── index.html
│       └── assets/
├── shared/
│   └── uploads/
└── current -> /srv/www/shop/releases/2026.12.01-01
~~~

Roles of each component:

| Component | Function | Management Principle |
|---|---|---|
| `releases/<release_id>/` | Holds application contents for one specific release | Treat published releases as **immutable**; do not overwrite if artifact changes |
| `current` | Symbolic link pointing to the active version | Update only after the new release has been staged and verified |
| `shared/` | Data that persists across deployments, such as uploads | Managed separately; never auto-deleted when pruning old releases |
| `logs/`, if present | Output written during operation | Placed outside immutable code; separate permissions and log lifecycle |

The names `releases`, `shared`, and `current` are **conventions**, not special Ansible syntax. The core idea is that the service reads through the stable `current` path while each release's contents remain isolated in its own directory.

Example Nginx configuration for a static site (assuming Nginx is installed and loads this config):

~~~nginx
server {
    listen 8080;
    server_name _;
    root /srv/www/shop/current;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

When `current` switches from release A to release B, new path lookups can resolve to B without editing `root`. For long-running applications (Node.js, Java, Python, systemd services), **switching a symlink does not automatically restart the process**; you must pair it with restarts/reloads or a suitable rollout strategy.

## 3. Safe Deployment Sequence

~~~mermaid
flowchart TD
    A["Determine release_id and artifact"] --> B["Validate release name and checksum"]
    B --> C["Prepare releases/<release_id>"]
    C --> D["Copy/unarchive artifact and set permissions"]
    D --> E["Verify files, permissions, and pre-cutover checks"]
    E --> F{"Release valid?"}
    F -- No --> X["Stop: current still points to old release"]
    F -- Yes --> G["Record previous current target"]
    G --> H["Switch current to new release"]
    H --> I["Smoke test application"]
    I --> J{"Checks pass?"}
    J -- Yes --> K["Record release and monitor"]
    J -- No --> L["Point current back to old release / rollback"]
~~~

Distinguish **staging** from **cutover**:

1. **Staging:** create the new directory, copy artifacts and assets into it, set permissions, and verify. This does not touch `current`, so the new version is not exposed yet.
2. **Cutover:** update the `current` symlink. This is the moment the stable path begins resolving to the new release.
3. **Verification:** run HTTP or health checks after cutover; if they fail, revert to the previous release.

Never let `current` point to a directory that does not exist yet or is still receiving uploads. Above all, never reuse the same `release_id` for two artifacts with different contents.

## 4. Three Core Modules for Managing Paths

### 4.1. `ansible.builtin.file`

The `file` module manages filesystem object types and their attributes:

~~~yaml
- name: Create root application directory
  ansible.builtin.file:
    path: /srv/www/shop
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

With `state: directory`, Ansible creates the directory if missing and adjusts attributes as needed. Quote `mode` values to avoid inconsistent YAML octal parsing.

To create or update a symbolic link:

~~~yaml
- name: Switch current path to new release
  ansible.builtin.file:
    src: /srv/www/shop/releases/2026.12.01-01
    dest: /srv/www/shop/current
    state: link
    follow: false
~~~

- `src`: the **target path the symlink points to**.
- `dest` or `path`: the **name of the symlink** being created/managed.
- `state: link`: specifies a symbolic link.
- `follow: false`: prevents following the symlink to alter the target's attributes. This is especially important when combining `file` with attribute options.

Swapping `src` and `dest` creates a link in the wrong place. Use absolute paths so they are easy to inspect. On POSIX systems, a symlink can hold a relative path, which resolves **relative to the symlink's own directory**, not the playbook working directory.

**Do not blindly add `force: true`.** That option lets Ansible create a symlink even when `src` does not exist yet, or replace a regular file at the symlink location. In a deployment workflow, it is safer to verify the new release exists and refuse to proceed if `current` is an actual file or directory needing planned migration. Updating an existing symlink to another target does not require `force: true` by default.

### 4.2. `ansible.builtin.stat`

`stat` reads metadata for a file or directory on the target host, similar to the Linux `stat` command:

~~~yaml
- name: Inspect what current currently is
  ansible.builtin.stat:
    path: /srv/www/shop/current
    follow: false
  register: current_before

- name: Stop if current exists and is not a symlink
  ansible.builtin.assert:
    that:
      - not current_before.stat.exists or (current_before.stat.islnk | default(false))
    fail_msg: "current exists but is not a symbolic link; manual handling required."
~~~

With `follow: false` (the default for `stat`), you inspect the symlink itself. With `follow: true`, the module inspects the target object instead of the link itself, which is unsuitable for recording the rollback target.

Commonly used fields:

| Field | Meaning |
|---|---|
| `stat.exists` | Whether the path exists under the current check mode |
| `stat.islnk` | Object is a symbolic link |
| `stat.isdir` | Object is a directory |
| `stat.isreg` | Object is a regular file |
| `stat.lnk_source` | Normalized target path of the symlink |
| `stat.lnk_target` | Raw target string; stays relative if the link is relative |
| `stat.pw_name`, `stat.gr_name` | Owner and group names, if readable |
| `stat.mode` | Permissions as an octal string (e.g., `"0755"` or `"0644"`) |
| `stat.checksum` | File checksum if computed by the module |

Fields such as `islnk`, `checksum`, or `lnk_source` may be **omitted** when a path does not exist or does not apply. In conditions, use `| default(false)` or `is defined` rather than assuming every key is always present.

### 4.3. `ansible.builtin.copy` and `ansible.builtin.unarchive`

Use `copy` to transfer a file or file tree from the control node to managed nodes:

~~~yaml
- name: Copy index.html into new release
  ansible.builtin.copy:
    src: "{{ playbook_dir }}/artifacts/site-2026.12.01-01/index.html"
    dest: /srv/www/shop/releases/2026.12.01-01/index.html
    owner: root
    group: root
    mode: "0644"
~~~

By default, `copy`'s `src` resides on the **control node**. When extracting an archive such as `.tar.gz`, use `unarchive` with `remote_src: false` (default) to push from the control node and extract on the target, or `remote_src: true` if the archive is already on the managed node. Know the archive's internal layout before extracting so you do not create an unwanted extra directory level.

~~~yaml
- name: Extract release into created directory
  ansible.builtin.unarchive:
    src: "{{ playbook_dir }}/artifacts/site-2026.12.01-01.tar.gz"
    dest: /srv/www/shop/releases/2026.12.01-01
    remote_src: false
~~~

This example assumes the archive contains `index.html` and `assets/` at the top level rather than wrapped inside a `site/` folder. For archives from untrusted sources, check paths, symlinks, permissions, and checksums before deploying; never extract arbitrarily under high-privilege accounts.

**Do not set `mode: "0755"` on every file in an artifact tree just to "make it work".** Executables, HTML files, secrets, and directories require different permissions. Artifact permissions should be controlled during build or applied separately by file type.

## 5. Complete Example: Versioned Static Website Deployment

Let us build a playbook targeting the `webservers` group. Assumptions:

- Nginx is installed and configured with `root /srv/www/shop/current`, serving HTTP on `127.0.0.1:8080` on each managed node.
- Ansible can SSH into each Linux host and use `become: true` to write to `/srv/www`.
- The control node holds `artifacts/site-2026.12.01-01/index.html`.
- The artifact consists of **static files containing no secrets**. Separate configs/secrets need stricter permissions and delivery.
- Already-published releases must never have their contents modified under the same `release_id`.

### Step 1 — Organize Directory Layout on the Control Node

~~~text
ansible-deploy/
├── ansible.cfg
├── inventory.ini
├── deploy.yml
└── artifacts/
    └── site-2026.12.01-01/
        └── index.html
~~~

Sample `artifacts/site-2026.12.01-01/index.html`:

~~~html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Shop demo</title></head>
<body><h1>Release 2026.12.01-01</h1></body>
</html>
~~~

Example inventory; replace addresses with real test hosts:

~~~ini
[webservers]
web01 ansible_host=192.0.2.10
web02 ansible_host=192.0.2.11
~~~

The `192.0.2.0/24` addresses are reserved for documentation, not reachable hosts on the Internet.

### Step 2 — Playbook to Prepare, Verify Checksum, and Update Symlink

File `deploy.yml`:

~~~yaml
---
- name: Deploy static website using versioned release directories
  hosts: webservers
  become: true
  serial: 1

  vars:
    app_root: /srv/www/shop
    release_id: "2026.12.01-01"
    release_dir: "{{ app_root }}/releases/{{ release_id }}"
    artifact_file: "{{ playbook_dir }}/artifacts/site-{{ release_id }}/index.html"

  tasks:
    - name: Validate release_id has no unsafe path characters
      ansible.builtin.assert:
        that:
          - release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
        fail_msg: "release_id may contain only letters, digits, dots, underscores, and hyphens."

    - name: Inspect source artifact on control node
      ansible.builtin.stat:
        path: "{{ artifact_file }}"
        checksum_algorithm: sha256
      delegate_to: localhost
      become: false
      register: local_artifact

    - name: Ensure source artifact exists and is a regular file
      ansible.builtin.assert:
        that:
          - local_artifact.stat.exists
          - local_artifact.stat.isreg | default(false)
        fail_msg: "Valid artifact file not found on control node."

    - name: Check if artifact already exists on managed node
      ansible.builtin.stat:
        path: "{{ release_dir }}/index.html"
        checksum_algorithm: sha256
        follow: false
      register: remote_artifact

    - name: Prevent reusing release_id with different content
      ansible.builtin.assert:
        that:
          - >
            not remote_artifact.stat.exists or
            (
              (remote_artifact.stat.isreg | default(false)) and
              (remote_artifact.stat.checksum == local_artifact.stat.checksum)
            )
        fail_msg: "Release ID already exists with a different checksum; create a new release_id."

    - name: Create release directories
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - "{{ app_root }}"
        - "{{ app_root }}/releases"
        - "{{ release_dir }}"

    - name: Copy artifact into release directory
      ansible.builtin.copy:
        src: "{{ artifact_file }}"
        dest: "{{ release_dir }}/index.html"
        owner: root
        group: root
        mode: "0644"

    - name: Verify artifact after copying
      ansible.builtin.stat:
        path: "{{ release_dir }}/index.html"
        checksum_algorithm: sha256
      register: staged_artifact

    - name: Confirm checksum matches source file
      ansible.builtin.assert:
        that:
          - staged_artifact.stat.isreg | default(false)
          - staged_artifact.stat.checksum == local_artifact.stat.checksum
        fail_msg: "Artifact on managed node has an incorrect checksum."

    - name: Record current state before cutover
      ansible.builtin.stat:
        path: "{{ app_root }}/current"
        follow: false
      register: current_before

    - name: Prevent accidentally overwriting a real file or directory
      ansible.builtin.assert:
        that:
          - >
            not current_before.stat.exists or
            (current_before.stat.islnk | default(false))
        fail_msg: "current already exists and is not a symlink."

    - name: Update current after release is ready
      ansible.builtin.file:
        src: "{{ release_dir }}"
        dest: "{{ app_root }}/current"
        state: link
        follow: false
      register: current_switch

    - name: Display cutover summary
      ansible.builtin.debug:
        msg:
          - "Release: {{ release_id }}"
          - "current changed: {{ current_switch.changed }}"
          - "Previous: {{ current_before.stat.lnk_source | default('none') }}"
~~~

**Important points in the playbook:**

1. `release_id` is checked with a regular expression to block slashes and path traversal strings. In real deployments, also enforce that it matches the build ID supplied by the pipeline.
2. `stat` on **localhost** computes the SHA-256 of the source artifact. `become: false` avoids unnecessarily escalating privileges on the control node just to read build files.
3. `stat` on the managed node computes SHA-256 if the file already exists; if the checksum differs, the playbook stops before altering `current`. This enforces **release ID immutability**.
4. `file` with `state: directory` ensures `app_root`, `releases`, and the release directory exist. Root ownership prevents normal web processes from modifying published content.
5. `copy` places the file with mode `0644`; Nginx can read static files through `0755` directories. This is appropriate for **public content**, not tokens or private keys.
6. After copying, the playbook re-verifies the checksum on the managed node. Only if it matches does it record state and switch `current`.
7. `stat` with `follow: false` verifies `current` is indeed a symlink so a real directory is never replaced by mistake.
8. `serial: 1` processes each host in `webservers` one by one; each host maintains its own symlink and deployment state.

**Example limitations:** This illustrative playbook only switches the link after the staged artifact passes its checksum; it does not yet run smoke tests or automatic rollback within the same playbook. In production, add pre- and post-cutover health checks, concurrency locking, and phased rollouts aligned with your load balancer.

### Step 3 — Check and Deploy

~~~bash
# Validate playbook structure
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Preview changes and supported diffs
ansible-playbook -i inventory.ini deploy.yml --check --diff

# Deploy to managed nodes
ansible-playbook -i inventory.ini deploy.yml
~~~

**Note on `--check`:** check mode does not actually create directories or copy artifacts. If the release directory does not yet exist, subsequent tasks that depend on it may not verify completely or may fail because the symlink target does not exist yet. This is a simulation limitation, not proof that the real deployment playbook is wrong. Always test on a staging machine with a realistic environment before releasing.

After a real run, verify on a managed node:

~~~bash
ls -ld /srv/www/shop /srv/www/shop/releases /srv/www/shop/current
readlink -f /srv/www/shop/current
ls -l /srv/www/shop/releases/2026.12.01-01/index.html
curl --fail http://127.0.0.1:8080/
~~~

The expected result is `current` pointing to `/srv/www/shop/releases/2026.12.01-01`, `index.html` existing, and HTTP returning the new release's content. `curl` checks the configured service; if Nginx is not running or lacks a server block, HTTP may fail even though path management succeeded.

## 6. Understanding Directory and File Permissions on Linux

Linux permissions are defined across three groups: **user (u)**, **group (g)**, and **others (o)**. Each group has three bits: read `r=4`, write `w=2`, execute/traverse `x=1`.

| Mode | Regular File | Directory |
|---|---|---|
| `"0644"` | Owner read/write; group and others read-only | Usually **unsuitable**: lacks traverse permission |
| `"0755"` | Owner read/write/execute; group and others read/execute | Owner manages contents; group/others can list and traverse |
| `"0750"` | Owner read/write/execute; group read/execute; others none | Only owner and group can access/traverse |
| `"0700"` | Owner read/write/execute only | Only owner can read/write/traverse |
| `"0640"` | Owner read/write; group read-only; others none | Unsuitable as directory permissions |
| `"0600"` | Owner read/write only | Unsuitable as directory permissions |

**Common confusion:** On a **directory**, `x` means being able to traverse/access entries by name; `r` grants permission to list entry names. Without `x`, a process generally cannot open a file inside even if the file itself grants read permission.

For Nginx to read `/srv/www/shop/current/index.html`, the Nginx user needs traverse permission on **all parent directories** and read permission on `index.html`. For public static site content, `0755` directories and `0644` files are typical; for private configurations, use a service group and narrower permissions.

### `owner`, `group`, and `mode` Fields

~~~yaml
- name: Create config directory accessible only to root and app group
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: appsvc
    mode: "0750"

- name: Deploy config file without public secrets
  ansible.builtin.template:
    src: app.ini.j2
    dest: /etc/example-app/app.ini
    owner: root
    group: appsvc
    mode: "0640"
    backup: false
~~~

This snippet assumes the `appsvc` group already exists and the application process is a member of that group. In production, create the group in the corresponding preparation step using `ansible.builtin.group` or another account management mechanism.

Permission choices must match the **account running the application**, not just Ansible's SSH account. `become: true` lets Ansible create/adjust files as root; it does not mean the service runs as root.

### Avoiding Overly Broad Permissions

Do not use `0777` on releases, `0666` on configs, or assign ownership of all source code to the web process user merely to work around `Permission denied`. Doing so can let a compromised process tamper with code executed on future runs.

Separate permissions like this:

~~~text
/srv/www/shop/
├── releases/         root:root   0755
│   └── <release_id>/ root:root   0755
│       └── index.html root:root  0644
└── shared/
    └── uploads/      appsvc:appsvc 0750
~~~

If a static website needs the HTTP server to read uploaded files, configure the account/group and permissions accordingly; `0750` only works if the reading process belongs to `appsvc`. Do not assume every application needs write access to `shared/uploads`.

## 7. Symbolic Link Permissions Differ from Target File Permissions

On many Linux systems, symlinks display permissions like `lrwxrwxrwx`. Those bits generally **do not determine** whether a process can read the target file; actual access is checked against the parent directories and the target object itself.

For example:

~~~text
lrwxrwxrwx ... current -> /srv/www/shop/releases/2026.12.01-01
drwxr-xr-x ... /srv/www/shop/releases/2026.12.01-01
-rw-r--r-- ... /srv/www/shop/releases/2026.12.01-01/index.html
~~~

Even though the link shows `777`, users do not automatically gain write access to `index.html` if it is owned by root without write permissions for them. Setting `mode: "0755"` on a symlink is also not how you protect a release directory; depending on the OS and `follow`, changing mode may affect the **link target** or be unsupported.

Therefore:

- Manage permissions **directly on actual directories/files** with `file`, `copy`, and `template`.
- Use `follow: false` when acting on **the symlink itself** or inspecting it with `stat`.
- Do not make release directories writable by the application process unless genuinely required and tightly controlled.
- Restrict who has permission to change `current`, since updating the link redirects the service to a different file tree.

### Why Not Set `force: true` Unconditionally?

Suppose a legacy system already has:

~~~text
/srv/www/shop/current/  (an actual directory containing live data)
~~~

If automation does not check object types, attempting to replace `current` can behave unexpectedly. The example playbook **refuses** if `current` exists and is not a symlink. When migrating legacy systems, perform a deliberate migration: back up data, move the old directory into a valid release, verify integrity, and then establish the symlink.

## 8. Choosing and Controlling Release Identifiers

A good `release_id` should be **unique, traceable, and immutable in meaning once published**.

Examples:

- `2026.12.01-01`: date and build sequence.
- `v2.4.1-3f92c1a`: version tag plus short commit hash.
- `build-1842`: pipeline build number.

Avoid `latest`, branch names, or timestamps generated independently on **each host** when the goal is deploying the identical artifact across a fleet. For multiple hosts, CI should lock a single release ID and single artifact before running.

### Why Do Checksums Matter?

A release must not change content after being published:

~~~text
releases/v2.4.1/index.html  SHA-256 = AAA...
releases/v2.4.1/index.html  SHA-256 = BBB...  # Different content!
~~~

If `v2.4.1` is reused for two different files, logs and rollbacks can no longer tell which code the application is actually running. The playbook in Section 5 uses `ansible.builtin.stat` to block that scenario for `index.html`.

For **multi-file artifacts**, a single-file checksum is insufficient. Verify the **archive SHA-256**, build manifest, artifact signature, or checksums of all extracted contents before marking a release ready. Do not treat `release_id` as proof of integrity unless the pipeline enforces that invariant.

### Never Build Release IDs from Unvalidated User Input

Unvalidated interpolation like the following is dangerous if `release_id` is `../../other-app`:

~~~yaml
# DO NOT USE if release_id is unvalidated
release_dir: "/srv/www/shop/releases/{{ release_id }}"
~~~

Restrict allowed characters at the very start of the playbook, or better yet, accept IDs from approved artifacts/builds. Especially before `state: absent` tasks, verify that the computed target path lies strictly under the valid releases root.

## 9. The `shared/` Directory: Separating Mutable Data from Release Code

Applications often require data that changes after deployment, such as uploads, caches, sessions, or user-generated files. Placing them inside `releases/<id>/` causes data to "disappear" from the path the app reads upon switching `current`, or get deleted when old releases are pruned.

Separate them:

~~~text
/srv/apps/catalog/
├── releases/
│   ├── v2.3.0/
│   └── v2.4.0/
├── shared/
│   ├── uploads/
│   └── runtime/
└── current -> /srv/apps/catalog/releases/v2.4.0
~~~

Depending on architecture, configure the app to read `/srv/apps/catalog/shared/uploads` directly via config variables, or create a symlink **inside each release** pointing to the shared path:

~~~yaml
- name: Create shared/uploads for application
  ansible.builtin.file:
    path: /srv/apps/catalog/shared/uploads
    state: directory
    owner: appsvc
    group: appsvc
    mode: "0750"

- name: Link uploads inside a staged release
  ansible.builtin.file:
    src: /srv/apps/catalog/shared/uploads
    dest: /srv/apps/catalog/releases/v2.4.0/uploads
    state: link
    follow: false
~~~

This assumes the `appsvc` user/group exists and the `uploads` path inside the release is not already occupied by a real file or directory. If the artifact bundles a real `uploads` folder, adjust the build or migration so it does not collide with the symlink.

**Do not place secrets in `shared` with broad permissions by default.** Config files holding tokens, keys, or passwords need strict `owner`/`group`/`mode`, sourced from Ansible Vault or an appropriate secret manager; apply `no_log: true` and `diff: false` on tasks handling secrets, and control data at rest on the target.

## 10. Rolling Back by Switching `current`

With versioned release directories, rolling back does not necessarily mean re-copying the entire artifact. If the previous release remains intact, you can point `current` back to it:

~~~text
Before rollback:
current -> releases/v2.4.1

After rollback:
current -> releases/v2.4.0
~~~

### Example Validated Rollback Playbook

The following `rollback.yml` assumes the old release is still present on the host:

~~~yaml
---
- name: Revert to previous release
  hosts: webservers
  become: true
  serial: 1

  vars:
    app_root: /srv/www/shop
    rollback_id: "2026.11.28-01"
    rollback_dir: "{{ app_root }}/releases/{{ rollback_id }}"

  tasks:
    - name: Validate rollback ID format
      ansible.builtin.assert:
        that:
          - rollback_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')

    - name: Check target rollback release directory
      ansible.builtin.stat:
        path: "{{ rollback_dir }}"
        follow: false
      register: rollback_release

    - name: Roll back only to an existing directory
      ansible.builtin.assert:
        that:
          - rollback_release.stat.isdir | default(false)
        fail_msg: "Release to roll back to was not found."

    - name: Check artifact inside old release
      ansible.builtin.stat:
        path: "{{ rollback_dir }}/index.html"
      register: rollback_artifact

    - name: Roll back only to a release with required artifact
      ansible.builtin.assert:
        that:
          - rollback_artifact.stat.isreg | default(false)
        fail_msg: "Old release is missing index.html."

    - name: Switch current back to previous release
      ansible.builtin.file:
        src: "{{ rollback_dir }}"
        dest: "{{ app_root }}/current"
        state: link
        follow: false
~~~

Example invocation:

~~~bash
ansible-playbook -i inventory.ini rollback.yml \
  -e rollback_id=2026.11.28-01
~~~

If an earlier deployment recorded `current_before.stat.lnk_source`, use that path as a rollback hint only after **verifying it actually resides within the managed releases tree and remains intact**. Never blindly point to an arbitrary path simply because it was read from the old symlink: someone may have modified the symlink outside Ansible.

### Is a Quick Symlink Rollback Enough?

Rolling back a path restores only **content accessed through that link**. It does not automatically:

- Revert database schemas or data modified by the new version's migrations.
- Undo side effects from background jobs or message queues.
- Restart long-running processes holding old/new code in memory.
- Revert container images or external configs outside the release directory.
- Guarantee in-flight user requests remain unaffected.

For dynamic applications, design backward-compatible migrations and health checks; you may also need load balancer coordination, systemd service restarts, or rolling deployments. For static websites, HTTP and asset URL verification after switching links remains essential.

## 11. Atomicity and When a New Release Becomes Visible

Switching `current` is usually much faster than replacing an entire application directory. On POSIX filesystems supporting atomic renames and when modules perform safe updates, switching links minimizes windows where intermediate states are visible. `ansible.builtin.file` defaults to atomic operations and provides `unsafe_writes` for filesystems that do not support them.

However, **do not promise that every link switch is atomic in every environment**:

- Special mounts, NFS, bind mounts, or container filesystems may handle file operations differently from local filesystems.
- `unsafe_writes: true` enables an unsafe fallback when atomic updates fail, increasing race condition risks. Do not enable it by default.
- Updating one host at a time with `serial: 1` does not switch the entire cluster simultaneously.
- A request or process may have opened a file before cutover and continue reading old contents until it closes the descriptor.
- Web servers with caches or long-lived runtimes may not reload code solely because a symlink changed.

To minimize disruption, coordinate staging, health checks, connection draining, appropriate restarts/reloads, and temporary backward compatibility.

## 12. Multi-Host Deployment and State Consistency

Ansible applies desired state to each managed node. Suppose there are three servers:

~~~text
web01  current -> releases/v2.4.1
web02  current -> releases/v2.4.0
web03  current -> releases/v2.4.0
~~~

If the playbook uses `serial: 1`, this temporary divergence may be an **intentional state** mid-rolling deployment. However, if a pipeline halts midway, the cluster can stay split across versions until you complete or roll back.

A sound workflow:

1. Build an immutable artifact, recording `release_id` and checksum once in CI.
2. Deploy the new version to staging and verify the application.
3. Before touching production, check target environments, compatibility conditions, and capacity.
4. Roll out the release to individual hosts or small batches; verify health after each batch.
5. Proceed to remaining hosts only when the prior batch meets criteria.
6. Record the `host -> release_id` mapping to handle rollbacks if needed.

Across multiple regions, autoscaling groups, or load balancers, release lifecycles must also coordinate routing and version discovery. `current` is a **per-host** symlink, not a cluster-wide switch.

## 13. Safely Pruning Old Releases

Keeping past releases enables fast rollback, but unbounded growth consumes disk space. Conversely, deleting the release that `current` points to breaks the symlink and takes down the service.

### Read-Only Inspection Step

~~~yaml
- name: List release directories on host
  ansible.builtin.find:
    paths: /srv/www/shop/releases
    file_type: directory
    recurse: false
  register: release_directories

- name: Display discovered release paths
  ansible.builtin.debug:
    msg: "{{ release_directories.files | map(attribute='path') | list }}"
~~~

Before deleting anything, verify at a minimum:

- Which directory `current` points to on **each host**.
- Which prior release is designated for rollback.
- Whether any other job or symlink still references an old release.
- Retention policy: by count, age, disk usage, and audit requirements.
- That every deletion path is verified to lie under `<app_root>/releases/` and matches an intended release.

### Why `state: absent` Requires Special Caution

~~~yaml
# SAMPLE SNIPPET: use only after verifying the exact path
- name: Remove a retired release from lifecycle
  ansible.builtin.file:
    path: /srv/www/shop/releases/2026.10.01-01
    state: absent
~~~

With `state: absent`, if `path` is a directory, Ansible **recursively deletes its entire contents**. Therefore, never pass an unvalidated path variable to `state: absent`, never use broad wildcards for bulk cleanup without protective exclusions, and never delete the active release or retained rollback targets.

**`shared/` is outside the scope of release cleanup.** Uploads, application data, operational logs, and secrets require their own retention and deletion policies.

## 14. Common Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| `current` is a symlink but Nginx returns 404 | Link points to wrong release, missing `index.html`, insufficient parent dir permissions | `readlink -f`, `stat`, `ls -ld` on each dir, check Nginx `root` |
| Link creation task fails | `src` does not exist or `current` is a real file/directory | Use `stat` first; migrate explicitly rather than blindly adding `force` |
| Website still serves old version after link switch | Cache/CDN, different Nginx config, asset cache, or process not reloaded | Check URL/backend/headers and restart/cache procedures |
| Second playbook run reports `changed` | Artifact changed under same release ID, wrong mode/owner, non-idempotent task | Verify checksums, permissions, and avoid needless `touch` |
| `Permission denied` | Process lacks traverse on parent or read on file | Check full path, service user/group, ACLs/SELinux |
| File created with unexpected mode | `mode` entered as unquoted non-standard YAML integer | Use quoted strings `"0755"`, `"0644"` |
| Source exists but `copy` fails to find it | `src` resides on managed node instead of control node | Check `playbook_dir`, `delegate_to`, and `remote_src` as appropriate |
| `--check` fails on link task | Release directory was not actually created in check mode | Run syntax check and test on staging under realistic conditions |
| Rollback still fails | Incompatible DB migration, un-restarted old process, or corrupted old artifact | Check health, preserve artifacts, plan multi-layer rollback |
| Release pruning breaks website | Deleted target of `current` or rollback target | Inspect all symlinks and protected list before deleting |
| Entire release owned by app user | App has permissions to modify its own code/runtime | Separate read-only code from writable `shared/` and restrict accounts |

### Special Cases: ACLs and SELinux

POSIX `owner/group/mode` is not the only access control layer. Linux systems may enforce ACLs, SELinux, or AppArmor; a file can show `0644` yet remain inaccessible to the service due to another security policy. Inspect SELinux contexts and policies appropriately rather than "quick fixing" with `chmod 777` or disabling security controls.

## 15. Checklist Before Switching `current`

| Check Item | Purpose |
|---|---|
| Is `release_id` safe and tied to the exact artifact/commit? | Prevents path traversal and version mix-ups |
| Is the artifact in its own directory with the expected layout? | Avoids publishing an incomplete release |
| Do checksums/manifests match the approved artifact? | Guarantees integrity |
| Does the release have appropriate `owner`/`group`/`mode`? | App can read without modifying code |
| Is `current` a symlink or not yet present? | Avoids overwriting an old real directory by mistake |
| Was the current target recorded for rollback? | Enables fast reversion if needed |
| Are pre/post-switch health checks in place? | Catches broken releases |
| Is a restart/reload mechanism configured for dynamic apps? | Ensures the process actually loads the new code |
| Are DB/shared state dependencies evaluated? | Prevents incompatible rollbacks |
| Were `--syntax-check`, staging, and change previews run? | Reduces operational errors |

Do not treat `ansible-playbook --check --diff` as absolute confirmation: check mode has simulation limits, and diff can leak sensitive data if template tasks render configs with secrets. For secret tasks, set `no_log: true` and `diff: false` per data protection policies.

## 16. Hands-On Practice

### Exercise 1 — Build a Minimal Release Tree

On a test host, use `ansible.builtin.file` to create:

~~~text
/srv/www/demo/
├── releases/
│   ├── v1/
│   └── v2/
└── current -> /srv/www/demo/releases/v1
~~~

Set directory permissions to `0755`, and set `index.html` in `v1` and `v2` to `0644`. Run the playbook twice and verify the second run makes no unexpected changes. Then switch `current` to `v2` without deleting `v1`.

### Exercise 2 — Prevent Content Changes Under an Existing Release ID

Use the example playbook in Section 5. Modify the artifact file contents **while keeping `release_id` unchanged**, re-run, and predict which task blocks the deployment. Explain why this behavior matters during rollbacks or multi-host incident investigations.

### Exercise 3 — Analyze Access Permissions

A release has:

~~~text
drwx------ root root /srv/www/demo/releases/v2
-rw-r--r-- root root /srv/www/demo/releases/v2/index.html
~~~

Nginx runs under a non-root user. Why can Nginx still not read `index.html` even though its mode is `0644`? Propose appropriate directory permissions for a static website and identify when a dedicated group is needed.

### Exercise 4 — Design a Rollback

Suppose `current -> releases/v3` and `v3` returns HTTP 500 while `v2` remains intact. Write `stat`, `assert`, and `file` (`state: link`) tasks to revert to `v2`. Explain why switching the symlink cannot undo database schema changes.

### Exercise 5 — Separate Immutable Release Code from Shared Data

An application saves uploaded images under `releases/v3/uploads` and deploys `v4`. What can happen to old images? Design a `shared/uploads` location, suitable group/mode, and the path the application should use to access data.

### Review Questions

1. Why must artifacts be fully copied before switching `current`?
2. What do `src` and `dest` mean when `state: link`?
3. Why use `follow: false` when inspecting `current`?
4. What is the difference between `0755` on a directory and `0644` on a file?
5. What happens when the same `release_id` is reused for a different artifact?
6. Why shouldn't all source code be writable by the application's runtime user?
7. Does `serial: 1` switch the entire cluster to the new version simultaneously?
8. Does rolling back a symlink revert database migrations?

**Answer key:** (1) avoids serving an incomplete release; (2) `src` is the target, `dest` is the link created; (3) inspects the link itself rather than following its target; (4) `x` on directories grants traversal, while regular files need `r` to read; (5) breaks immutability and traceability; (6) increases risk of code tampering if the process is compromised; (7) no, hosts update sequentially one after another; (8) no.

## 17. Conclusion

Organizing `releases/<id>` alongside `current` gives application deployments clear structure, separating **artifact staging** from **release publication** while retaining the ability to revert to an earlier version. In Ansible, the core actions are creating directories with `file`, copying or extracting artifacts with `copy`/`unarchive`, validating with `stat` and checksums, and updating the symbolic link last.

File permissions must be designed **per object type**: releases holding code should restrict write access, static files should be readable by the serving process, files with secrets should have tight permissions, and writable data should be separated into `shared`. In multi-host environments, add health checks, phased rollouts, release tracking, process management, and rollback planning. That is how Ansible takes deployments beyond "copying files to a server" into an inspectable, repeatable, and controlled release process.

## Official Documentation for Further Reading

- [Ansible — `ansible.builtin.file`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): managing directories, symlinks, POSIX permissions, `force`, `follow`, and `unsafe_writes`.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): inspecting file types, symlinks, permissions, and checksums.
- [Ansible — `ansible.builtin.copy`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): deploying files and setting owner/group/mode.
- [Ansible — `ansible.builtin.unarchive`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): extracting artifacts and handling `remote_src`.
- [Ansible — `ansible.builtin.find`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/find_module.html): listing releases prior to cleanup.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): previewing changes before applying and simulation limits.
- [Ansible — Controlling playbook execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): the `serial` parameter for host-by-host rollouts.
