# Fetching Released Artifacts and Verifying Checksums with Ansible

## 1. Why Download the Exact Artifact and Verify It?

In application deployment, an **artifact** is the output produced by a build and release pipeline: a `.jar`, `.war`, `.zip`, `.tar.gz`, installer package, or executable binary. Artifacts should be tested, versioned, and stored in a distribution repository before deployment. When managing multiple machines with Ansible, the consistent approach is to fetch **the exact identified release** rather than rebuilding the application on each target machine.

For example, a CI pipeline publishes `demo-api-1.8.3.jar`. The operations team wants to deploy that exact file to the `appservers` group. Knowing the download URL alone is not enough: the file at that URL could be replaced, corrupted in storage, or altered during publishing. You must verify its **checksum** before placing the file into the serving path.

A **SHA-256 checksum** is a hash value representing the contents of a file. Two files differing by even a byte are overwhelmingly likely to produce different checksums. Comparing the SHA-256 of the downloaded artifact against an expected value verified by the release process confirms data integrity.

After this lesson, you will be able to:

- Distinguish artifact, version, release URL, checksum, and trusted sources of checksums.
- Write a playbook using `ansible.builtin.get_url` to download an artifact constrained by SHA-256.
- Re-verify the file on the target machine using `ansible.builtin.stat` and `ansible.builtin.assert`.
- Decide when to download directly on managed nodes versus once on the control node.
- Organize files by version, avoid redundant downloads, and block activation of the wrong release.
- Recognize limitations of `--check`, TLS certificate errors, checksum mismatches, and artifact permission risks.

This lesson belongs to the **Application Deployment** chapter in the Ansible infrastructure configuration management track: inventory identifies target machines, playbooks describe desired state, modules apply changes, Jinja2 variables supply release information, and Vault can protect credentials for accessing the artifact repository.

## 2. Release and Integrity Verification Model

```mermaid
flowchart TD
    A[CI build and test] --> B[Publish versioned artifact]
    A --> C[Generate SHA-256 from published artifact]
    B --> D[Artifact store: repository or release registry]
    C --> E[Approved manifest or release record]
    D --> F[Ansible downloads artifact]
    E --> F
    F --> G{Actual checksum matches expected checksum?}
    G -- No --> H[Halt playbook, do not activate release]
    G -- Yes --> I[Store immutable release by version]
    I --> J[Verify and activate new version]
```

| Component | Illustrative Example | Meaning |
|---|---|---|
| Artifact | `demo-api-1.8.3.jar` | Built program file |
| Version | `1.8.3` | Identifies the exact build to deploy |
| Release URL | `https://artifacts.example.test/releases/demo-api/1.8.3/demo-api-1.8.3.jar` | Distribution address of the published artifact |
| Expected checksum | 64-character SHA-256 hex string | Reference digest from a verified release |
| Actual checksum | SHA-256 of file on managed node | Digest computed over the received bytes |
| Release path | `/opt/demo-api/releases/demo-api-1.8.3.jar` | Stores the application by version for traceability |

**Distinguishing integrity from authenticity:** a checksum is only effective when the **expected value** comes from a trusted source. If an attacker can replace both the artifact and the checksum on the same page, the comparison will still pass. In critical systems, obtain checksums from a signed release manifest or approved pipeline record, restrict artifact publishing permissions, and consider digital signatures or build attestations. SHA-256 alone does not replace publisher verification.

## 3. Prerequisites Before Writing the Playbook

Assume an HTTPS artifact repository **reachable by managed nodes** and an inventory with a Linux group `appservers`. Ansible is installed on the control node, can connect to managed nodes, and can use `become` to write to `/var/cache` or `/opt`.

Release requirements:

1. The artifact is already built and published; **do not rebuild** on managed nodes.
2. It has an explicit name and version; URLs/versions must not resolve to a mutable `latest` alias.
3. The expected SHA-256 is tied to **the exact same file** in a manifest or trusted release system.
4. Target service, CPU architecture, and runtime (e.g., Java) match the artifact.
5. Managed nodes have network access to the artifact store and can validate TLS; if the repository is private, valid access credentials exist.

To generate the SHA-256 from the artifact **publishing** system, the publisher can run:

```bash
sha256sum dist/demo-api-1.8.3.jar
```

Typical output shows a 64-character hex string, whitespace, and filename. Save this value in the release manifest, cross-check it against the artifact actually uploaded to the repository, and approve it before the playbook consumes it. Never compute the checksum from a freshly downloaded file and treat that as the expected value: that only proves the file matches itself.

**The domain `artifacts.example.test`, `demo-api`, and versions in this lesson are illustrative.** Replace them with a real URL, version, and checksum from your practice environment; no artifact exists to download at the example domain.

## 4. Locking Release Info in a Variable File

Separating release details from deployment logic lets operations review a release bump without editing the playbook.

```yaml
# release-lock.yml
---
artifact_name: demo-api
artifact_version: '1.8.3'
artifact_sha256: 'REPLACE_WITH_VERIFIED_64_HEX_SHA256'
```

`artifact_sha256` **intentionally holds an invalid placeholder**. Before running, replace it with the 64-character hex SHA-256 verified for the exact artifact; the playbook below includes an assertion to catch forgetting to replace it. A trusted release source can also provide both URL and checksum inside an access-controlled manifest.

Example project layout:

```text
ansible-deploy/
├── inventory/
│   └── production.yml
├── release-lock.yml
└── deploy-artifact.yml
```

Sample inventory (IP addresses are in documentation ranges):

```yaml
# inventory/production.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
```

For other environments, keep the same playbook and maintain separate release-lock files per release workflow. What matters is selecting version and checksum together, never pairing a new version's URL with an old digest.

## 5. Playbook: Downloading and Verifying SHA-256 on Managed Nodes

The main example uses modules in `ansible.builtin` with no external collections needed. `get_url` runs the download **on each managed node**, rather than automatically downloading to the control node and distributing. Hosts must be able to reach the URL.

```yaml
# deploy-artifact.yml
---
- name: Fetch released artifact and verify SHA-256
  hosts: appservers
  become: true
  vars_files:
    - release-lock.yml
  vars:
    artifact_base_url: 'https://artifacts.example.test/releases/demo-api'
    artifact_filename: '{{ artifact_name }}-{{ artifact_version }}.jar'
    artifact_url: '{{ artifact_base_url }}/{{ artifact_version }}/{{ artifact_filename }}'
    artifact_cache_dir: /var/cache/demo-api
    artifact_release_dir: /opt/demo-api/releases
    artifact_download_path: '{{ artifact_cache_dir }}/{{ artifact_filename }}'
    artifact_release_path: '{{ artifact_release_dir }}/{{ artifact_filename }}'

  tasks:
    - name: Validate release version and checksum inputs
      ansible.builtin.assert:
        that:
          - artifact_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - artifact_sha256 is match('^[0-9A-Fa-f]{64}$')
        fail_msg: 'Invalid version or SHA-256; check release-lock.yml'

    - name: Create artifact cache directory
      ansible.builtin.file:
        path: '{{ artifact_cache_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Download artifact and verify SHA-256 during download
      ansible.builtin.get_url:
        url: '{{ artifact_url }}'
        dest: '{{ artifact_download_path }}'
        checksum: 'sha256:{{ artifact_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true
        force: false
        timeout: 60

    - name: Recompute SHA-256 of downloaded file
      ansible.builtin.stat:
        path: '{{ artifact_download_path }}'
        checksum_algorithm: sha256
        get_checksum: true
      register: artifact_stat

    - name: Block subsequent tasks if content does not match
      ansible.builtin.assert:
        that:
          - artifact_stat.stat.exists
          - artifact_stat.stat.isreg
          - (artifact_stat.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Artifact missing or SHA-256 does not match approved release'

    - name: Create directory for releases
      ansible.builtin.file:
        path: '{{ artifact_release_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Copy verified artifact to release path
      ansible.builtin.copy:
        src: '{{ artifact_download_path }}'
        dest: '{{ artifact_release_path }}'
        remote_src: true
        owner: root
        group: root
        mode: '0644'

    - name: Verify SHA-256 of copy stored in release directory
      ansible.builtin.stat:
        path: '{{ artifact_release_path }}'
        checksum_algorithm: sha256
      register: release_stat

    - name: Ensure final release copy matches checksum
      ansible.builtin.assert:
        that:
          - release_stat.stat.exists
          - release_stat.stat.isreg
          - (release_stat.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Copy in release directory does not match SHA-256'
```

Key points when reading this playbook:

- `checksum: 'sha256:{{ artifact_sha256 }}'` forces `get_url` to validate content against the chosen digest. If the downloaded content mismatches, the task fails and subsequent tasks do not run on the failed host by default.
- If the destination file already exists with a matching checksum, `get_url` can skip downloading when `force: false`, saving bandwidth and supporting idempotent re-runs.
- `stat` computes SHA-256 on the managed node itself. `assert` re-verifies the downloaded file and the copy in the release directory. These post-checks improve observability and verify the final path, **but do not replace a trusted input digest**.
- `copy` with `remote_src: true` reads the source **on the managed node**, which fits because `get_url` downloaded onto that host. If the source sits on the control node, `copy` usage differs (see Section 7).
- `mode: '0644'` suits artifacts without secrets that must be readable by the service. If an artifact is sensitive, design stricter group ownership/permissions instead of defaulting to this mode.
- The playbook stops after placing the artifact in the release directory. **Service activation is separated** so it occurs only after content checks and deployment approval.

### Why Check the Checksum Again with `stat`?

`get_url` already validates the checksum on download, so `stat` is not mandatory for every system. However, it is useful for confirming the file sits at the expected path, creating an explicit checkpoint, and verifying the copy after moving it into the release directory. `stat` may default to another hash algorithm; explicitly specify `checksum_algorithm: sha256` to compare against the expected checksum type.

## 6. Understanding Two Ways to Declare Checksums in `get_url`

The `ansible.builtin.get_url` module accepts `checksum: 'algorithm:checksum'` or `checksum: 'algorithm:URL'`.

**Option 1 — Using an approved fixed digest:**

```yaml
- name: Download release locked by checksum
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '{{ artifact_download_path }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
```

This is ideal when the playbook or release-lock stores a pinned digest and code review checks every version bump.

**Option 2 — Using a URL that provides the checksum:**

```yaml
- name: Download artifact with checksum published at URL
  ansible.builtin.get_url:
    url: 'https://artifacts.example.test/releases/demo-api/1.8.3/demo-api-1.8.3.jar'
    dest: /var/cache/demo-api/demo-api-1.8.3.jar
    checksum: 'sha256:https://artifacts.example.test/releases/demo-api/1.8.3/sha256sum.txt'
```

In Option 2, Ansible downloads the checksum file from the declared URL to verify the artifact. You must ensure **the checksum file format matches** what the module expects and belongs to the exact artifact; not all JSON checksum APIs work directly here. If both the checksum URL and artifact are tampered with, the comparison can still succeed. For tightly controlled production deployments, prefer a digest pinned in a verified manifest/commit or paired with a signature rather than trusting a dynamic checksum URL.

Avoid MD5 or SHA-1 as defaults for new artifact verification flows when SHA-256 is supported. Hash algorithms must be supported on the managed node; on FIPS-enforced systems, older algorithms may be unavailable.

## 7. When Managed Nodes Cannot Reach the Artifact Store

Some infrastructures prevent production machines from connecting directly to registries. In that case, **the control node or an authorized deploy runner** can download and verify the artifact once, then distribute it over the Ansible connection to target hosts.

| Model | Where Does Download Happen? | How It Reaches Managed Nodes |
|---|---|---|
| Standard `get_url` in play | Each managed node | No extra transfer needed since file is on target host |
| `get_url` with `delegate_to: localhost` and `run_once` | Control node | `ansible.builtin.copy` with `src` pointing to local controller file |
| Artifact pre-staged in runner/CI | Control node or execution environment | `ansible.builtin.copy` or controlled internal distribution |

Example tasks to use **instead of direct download** when the control node has network access and a secure `/var/tmp/ansible-artifacts` directory exists:

```yaml
- name: Download artifact once on control node
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '/var/tmp/ansible-artifacts/{{ artifact_filename }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
    mode: '0600'
    validate_certs: true
  become: false
  delegate_to: localhost
  run_once: true

- name: Distribute verified artifact from control node
  ansible.builtin.copy:
    src: '/var/tmp/ansible-artifacts/{{ artifact_filename }}'
    dest: '{{ artifact_download_path }}'
    owner: root
    group: root
    mode: '0644'
```

The cache directory on managed nodes must still be created before `copy`; the cache directory on the control node should be pre-created with appropriately restricted permissions. After distribution, **keep the `stat`/`assert` steps on managed nodes** from Section 5 to verify SHA-256 at the destination. In this model, `copy` **does not** set `remote_src: true` because the source lives on the control node.

If running Ansible via Automation Controller or a containerized execution environment, `localhost` for a job is **the job's runtime environment**, not necessarily an operator's laptop or persistent storage across jobs. Design caching and distribution around the execution environment lifecycle; never assume a file downloaded to `/var/tmp` in one job persists in the next.

## 8. Downloading Private Artifacts and Handling Credentials

Enterprise artifact stores often require tokens, Basic Auth, mTLS, or short-lived credentials. **Never embed passwords/tokens in URLs committed to playbooks**, and suppress task output if it could expose sensitive data. Credentials can come from Ansible Vault, a CI secret store, or controller platform credentials.

Example repository accepting HTTP Basic Authentication, with secrets `artifact_repo_user` and `artifact_repo_password` supplied by an appropriate secret store:

```yaml
- name: Download artifact from private registry
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '{{ artifact_download_path }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
    url_username: '{{ artifact_repo_user }}'
    url_password: '{{ artifact_repo_password }}'
    force_basic_auth: true
    validate_certs: true
    mode: '0600'
  no_log: true
```

Use `force_basic_auth: true` only when required by the registry and authentication behavior is verified, and always ensure HTTPS and the right hostname. If the registry uses Bearer tokens or custom HTTP headers, check the module documentation for `headers`, paying attention to how headers behave on redirects. Never put tokens in query strings and never disable certificate verification with `validate_certs: false` as a quick fix for TLS errors.

`no_log: true` helps prevent task output leakage, but does not scrub sensitive data inside the artifact itself or guarantee proxy/registry/application logs are safe. Vault credentials used to decrypt variables are independent from credentials for connecting to managed nodes and credentials for downloading artifacts.

## 9. From Verified Artifact to Running Release

After verification, versions should reside at distinct paths:

```text
/opt/demo-api/
├── releases/
│   ├── demo-api-1.8.2.jar
│   └── demo-api-1.8.3.jar
└── current.jar -> releases/demo-api-1.8.3.jar
```

One way to switch versions is creating a `current.jar` symbolic link pointing to the verified release. This assumes the `demo-api` service and systemd unit are configured to launch `/opt/demo-api/current.jar`.

```yaml
# Illustrative tasks for the promote phase, run AFTER verification steps.
- name: Activate verified artifact
  ansible.builtin.file:
    src: '{{ artifact_release_path }}'
    dest: /opt/demo-api/current.jar
    state: link
    force: true
  notify: Restart demo-api

# In a role's handlers/main.yml or the play's handlers section.
- name: Restart demo-api
  ansible.builtin.systemd_service:
    name: demo-api
    state: restarted
```

The two YAML blocks above show **tasks and handlers from different sections**; in a real playbook, handlers belong under `handlers:` of the play or in a role's `handlers/main.yml`, never mixed inline with tasks in the same list. Perform promotion only after checksum verification, service read permissions, runtime conditions, and required tests have passed.

This deployment layout keeps each release at its own path, makes the running version easy to identify, and simplifies switching back to an older build. However, **switching a symlink does not guarantee the application starts cleanly**. Run health checks after restarting, inspect logs, and keep a tested rollback procedure. When updating multiple hosts, use `serial` in the play to roll out in small batches and limit blast radius if one host fails.

For `.tar.gz` or `.zip` artifacts, a sound flow is **downloading first with `get_url` and checksum verification**, then using `ansible.builtin.unarchive` with `remote_src: true` on the managed node. Do not rely on `unarchive` to replace download integrity verification. Inspect path safety inside archives before extracting and place them into versioned directories.

## 10. Check Mode, Diff Mode, and Idempotency

Testing Ansible runs before altering infrastructure is good practice, but you must distinguish **forecasting** from **real checksum verification**.

```bash
# Check playbook syntax.
ansible-playbook -i inventory/production.yml deploy-artifact.yml --syntax-check

# Preview changes; read warnings on file download tasks carefully.
ansible-playbook -i inventory/production.yml deploy-artifact.yml --check

# Execute on an approved environment.
ansible-playbook -i inventory/production.yml deploy-artifact.yml

# Re-run after success to verify idempotency.
ansible-playbook -i inventory/production.yml deploy-artifact.yml
```

`ansible.builtin.get_url` supports **partial check mode**: in check mode it typically issues an HTTP HEAD request and may predict `changed` differently from an actual download. Because it does not download the full artifact, the real checksum is not verified; `stat`/`assert` tasks depending on a file that does not yet exist will also fail on an initial dry run. Therefore, **never treat `--check` output as proof that an artifact was downloaded and verified**. You can design separate handling for dry runs (skipping content-dependent tasks when `ansible_check_mode` is true), but you still need an actual test run or dedicated verification before promotion.

`--diff` does not replace checksum verification either. For binary artifacts, diff output is rarely meaningful like config file diffs and adds noise; for token-authenticated steps, restrict logs and diffs to prevent exposure. Re-running the playbook after a successful download generally skips re-downloading when the checksum matches and `force: false`, and `copy`/`file` make no changes if state already matches.

Note: `get_url` checks the checksum at the **`dest` path of the download task**. If a previously copied release in `/opt/demo-api/releases/` is modified independently, the cached download checksum still matches; thus, the post-copy `stat` check is a valuable safeguard at the final path.

## 11. Failure Scenarios and How to Handle Them

| Symptom | Possible Cause | Recommended Action |
|---|---|---|
| `get_url` returns `404 Not Found` | Version, artifact filename, or path missing in registry | Check release manifest and full URL; do not fall back to `latest` |
| `401 Unauthorized` / `403 Forbidden` | Missing token or wrong repository permissions | Verify credentials and runner/host access; avoid printing tokens to logs |
| HTTPS certificate error | Untrusted CA, wrong hostname, expired cert | Fix trust chain/TLS and endpoint; do not disable `validate_certs` |
| Checksum mismatch | Wrong artifact version, tampered/corrupted file, wrong checksum | Halt promote; compare digest against verified release source |
| `stat` returns checksum undefined | File missing, not a regular file, or unreadable | Check download task, path permissions, and `stat` result |
| Cached file exists but release copy is wrong | Copy error or release path altered outside Ansible | Compare SHA-256 at both paths; do not activate bad copy |
| Works locally but fails in production | Managed nodes lack Internet, different proxy/CA, missing credentials | Consider single download on controller and distribute via `copy` |
| `--check` reports changed even when file may match | `get_url` only partially simulates check mode | Use an actual run or dedicated digest check; do not conclude from check mode |
| Hosts end up with different artifacts | Dynamic URL or unlocked version/checksum | Use an immutable release manifest and identical version–SHA-256 pair |
| File downloaded but service fails to start | Wrong runtime, app config, permissions, or broken release | Run health checks, read service logs, revert to verified release |

When encountering a checksum error, **never update the expected value to match the downloaded file without verifying the source**. Doing so defeats integrity verification. Inspect the release pipeline, signatures, or approval records before deciding which artifact is valid.

## 12. Advanced Patterns for Multi-Host Environments

**Internal artifact repositories/mirrors:** When production servers have restricted Internet access, publish artifacts to an internal repository with controlled access while keeping the same version–checksum pair. Mirroring a file to a new store must preserve exact bytes and SHA-256.

**Managing the release manifest:** Treat `release-lock.yml` as a reviewable input tied to the build pipeline, approvals, and rollback history. CI/CD can generate manifests automatically after build, provided the manifest matches the exact published artifact and cannot be altered after approval.

**Phased rollout:** If a playbook downloads, verifies, and activates the application, use `serial` in the inventory play to roll out sequentially. Check health after each batch before proceeding; if one host fails a checksum check, stop subsequent batches from receiving an unverified artifact.

**Network path and proxies:** By default `get_url` runs on managed nodes, so target host DNS, proxies, firewalls, and trust stores apply directly. When using `delegate_to`, those conditions shift to the delegated host. Document clearly where downloads happen and what the target path is to avoid confusion.

**Very large artifacts:** Check disk space, cache and release directory sizing, timeout limits, old-release retention policies, and network capacity before wide rollouts. Prune caches/old releases only according to a policy that retains rollback versions; never automatically delete a version currently in use.

**Supply chain security:** For higher security assurance, pair checksums with digital signature verification, build attestations, SBOMs, and publisher authorization policies. Ansible ensures consistent deployment, while artifact trustworthiness starts in the pipeline and registry.

## 13. Self-Check Exercises

### Exercise A — Release with Wrong Checksum

An approved release manifest lists the SHA-256 of `demo-api-1.8.3.jar`. During download, `get_url` reports a different checksum. An operator suggests immediately updating `release-lock.yml` with the checksum of the downloaded file so the playbook proceeds. Should you do that?

**Hint:** No. Halt the deployment and investigate the release pipeline, registry, version, URL, and official digest. The expected value must come from a trusted source, never from an unverified file.

### Exercise B — Targets Blocked from Internet Access

The `appservers` group cannot reach the registry, but the control node can. How would you adjust the download method?

**Hint:** Download and verify once on the control node using `delegate_to: localhost` and `run_once: true`, distribute using `ansible.builtin.copy` from local to target hosts, and verify SHA-256 with `stat`/`assert` after distribution. Set restricted permissions on the controller cache.

### Exercise C — Is a Successful Check Mode Run Enough?

A playbook using `get_url` ran with `--check` and reported `ok`. Can you conclude the right artifact was downloaded and safely promote to production right away?

**Hint:** No. `get_url` only supports check mode partially; it does not necessarily download and hash the full content. You must verify the actual file before promotion, alongside proper runtime/health checks.

### Exercise D — Multiple Hosts and One Release

Two application servers download from `/latest/app.jar`, and after the first host finishes, the pipeline publishes a new build. What risk occurs and how do you prevent it?

**Hint:** The two hosts can end up running two different artifacts in the same deployment. Pin the version, path, and SHA-256 from an approved manifest and apply the exact same metadata across all hosts.

### Exercise E — Recognizing Modules and File Sources

In the model that downloads artifacts on managed nodes, why does `copy` use `remote_src: true`, whereas distributing from the controller does not?

**Hint:** `remote_src: true` tells `copy` to read the source on the target host. When the source sits on the control node, let `copy` read local `src` and transfer the file to managed nodes using its default behavior.

## 14. Pre-Production Checklist

- [ ] Artifact is built, tested, and published in an approved repository.
- [ ] Version and URL point to one specific release, not a mutable `latest` alias.
- [ ] Expected SHA-256 comes from a trusted manifest or verified source.
- [ ] `get_url` receives `checksum: 'sha256:...'` and does not disable TLS verification.
- [ ] Artifact is re-verified on the target host before installation or activation.
- [ ] Registry credentials are protected by Vault/CI secrets/credential store; logs do not expose tokens.
- [ ] Cache and release paths have proper ownership, capacity, and retention policy.
- [ ] It is clear whether downloads run on managed nodes or the controller, along with the corresponding network requirements.
- [ ] Staging trial, health checks, phased rollout, and rollback plan are in place.
- [ ] Repeated runs avoid unnecessary downloads or changes when the artifact state already matches.

## Official Reference Documentation

- [Ansible `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): HTTP(S) download syntax, `checksum`, authentication, and `--check` behavior.
- [Ansible `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): inspecting file attributes and calculating SHA-256 on managed nodes.
- [Ansible `ansible.builtin.unarchive`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): extracting downloaded archives and `remote_src` usage.

**Conclusion:** Reliable deployment starts by **identifying the exact published artifact**, pinning version and digest, downloading from an authorized source, verifying SHA-256 on target machines, and only then activating the new release. This playbook structure ensures all hosts receive the same application build, detects content issues early, and supports traceability and rollback when needed.
