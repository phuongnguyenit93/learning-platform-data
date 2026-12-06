# Managing Package Repositories, Signing Keys, and Software Versions with Ansible

## 1. Three Layers of Software Management

In Linux operations, installing a software package is only one step. To ensure servers receive the right release and configurations remain reproducible, operators also need to manage **repositories**, **keys used for signature verification**, **allowed installation versions**, and **update policies**.

- **Repository** determines where packages come from, which source metadata is downloaded from, and which packages can be selected.
- **Signing key** helps verify whether metadata or packages are signed by a trusted publisher identity.
- **Version and update policy** decide which version a machine installs, whether it may upgrade, or whether it must remain pinned during a deployment phase.

Ansible provides modules by OS family. Debian/Ubuntu typically use `ansible.builtin.apt_repository`, `ansible.builtin.apt`, and `ansible.builtin.dpkg_selections`. RHEL and RPM-based systems typically use `ansible.builtin.yum_repository`, `ansible.builtin.dnf`, and `ansible.builtin.rpm_key`.

~~~mermaid
flowchart TD
    P["Software policy<br/>source, key, version"]
    K["Install verified key<br/>keyring / RPM key"]
    R["Declare repository<br/>URL, suite, gpgcheck"]
    M["Refresh metadata"]
    G["Install or update package"]
    V["Verify version and source"]
    P --> K --> R --> M --> G --> V
~~~

Do not install packages from a new source before verifying the key and trust configuration. HTTPS protects the transport channel; package/repository signatures verify the content against a trusted public key. The two mechanisms complement each other.

## 2. Key Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Repository | Source storing metadata and packages | Ubuntu archive, internal mirror |
| Suite / distribution | Release branch of a Debian repository | noble, bookworm |
| Component | Package section | main, universe |
| Repository ID | Name of an RPM source | vendor-stable |
| Signing key | Public key verifying signatures | Vendor OpenPGP key |
| Keyring | Set of public keys trusted by the package manager | /etc/apt/keyrings/vendor.gpg |
| Package metadata | Version, dependencies, checksums, and source | APT index, DNF repodata |
| Package version | Version following distro rules | Debian version or RPM NEVRA |
| Pin / hold | Restrict version selection or upgrades | APT preferences, dpkg hold |

With APT, the archive key is used to verify metadata signatures (InRelease or Release.gpg); metadata links to indexes and packages via checksums. With RPM/DNF, `gpgcheck` verifies package signatures; `repo_gpgcheck` verifies metadata when the source provides corresponding signatures.

Do not disable signature verification just because TLS is working. Likewise, do not enable `repo_gpgcheck` for a source that does not sign repodata and then ignore errors. Configuration must match the vendor's signing model.

## 3. Pre-Flight Checks Before Adding a Repository

Before adding a software source across multiple hosts, verify:

1. **Operating system:** distro, release, architecture, and package manager version.
2. **Official URL:** does the repository support the exact distro, suite, and architecture?
3. **Key identity:** from which trusted channel was the fingerprint obtained? Does the key belong to the right publisher and is it still valid?
4. **Trust scope:** does the key verify only the corresponding repository or is it trusted system-wide?
5. **Version:** do you need a fixed version, a version range, or the latest allowed version?
6. **Updates:** how are maintenance windows, approvals, reboots, and rollbacks managed?
7. **Verification:** how do you prove the package came from the expected source and has the desired version?

A key filename or repository hostname does not prove a source is trustworthy. For production, use official URLs or approved mirrors, verify fingerprints independently, and document key rotation procedures.

## 4. Debian/Ubuntu: Dedicated Keyrings and `signed-by`

### 4.1. Narrowing Trust Scope

With modern APT, keys should be stored per repository in a directory such as `/etc/apt/keyrings` and referenced using `signed-by` in the source configuration. This limits a vendor's key to the corresponding repository, instead of adding it to the global trust store.

Do not use `apt-key add` in new guides. `apt-key` is deprecated; a global key model makes trust scope hard to control. On older systems that do not yet support dedicated keyrings, follow the documentation for the running APT version and plan an upgrade.

### 4.2. Creating a Keyring and Repository

Suppose the vendor publishes a GPG keyring file at an official URL. The URL and checksum below are placeholders; replace them with independently verified values.

~~~yaml
---
- name: Configure vendor repository on Debian or Ubuntu
  hosts: web
  become: true
  gather_facts: true
  vars:
    vendor_keyring_url: "https://packages.example.invalid/keys/vendor-archive-keyring.gpg"
    vendor_keyring_checksum: "sha256:REPLACE_WITH_PUBLISHED_SHA256"
    vendor_keyring_path: /etc/apt/keyrings/vendor-archive-keyring.gpg
    vendor_repository: >-
      deb [arch=amd64 signed-by=/etc/apt/keyrings/vendor-archive-keyring.gpg]
      https://packages.example.invalid/apt stable main
  tasks:
    - name: Create keyrings directory
      ansible.builtin.file:
        path: /etc/apt/keyrings
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Download keyring and verify checksum
      ansible.builtin.get_url:
        url: "{{ vendor_keyring_url }}"
        dest: "{{ vendor_keyring_path }}"
        checksum: "{{ vendor_keyring_checksum }}"
        owner: root
        group: root
        mode: '0644'

    - name: Declare repository with dedicated keyring
      ansible.builtin.apt_repository:
        repo: "{{ vendor_repository }}"
        filename: vendor
        state: present
        update_cache: true
~~~

`file` creates the directory; `get_url` downloads the keyring to the managed host and verifies its checksum; `signed-by` scopes the key to the declared repository; `apt_repository` manages the source and refreshes metadata. Do not leave placeholder checksums in real deployments.

The URL, `stable` suite, `main` component, and `amd64` architecture are illustrative only. Real repositories may require the distro codename or another architecture. Follow the vendor's exact documentation.

### 4.3. Selecting Suite Using Facts

~~~yaml
- name: Display distro and codename
  ansible.builtin.debug:
    msg:
      distribution: "{{ ansible_facts['distribution'] }}"
      version: "{{ ansible_facts['distribution_version'] }}"
      codename: "{{ ansible_facts['distribution_release'] | default('unknown') }}"
~~~

Facts must be gathered first. Do not apply an Ubuntu suite to Debian or vice versa. If the vendor only supports certain releases, use `assert` to halt the playbook when a host is out of scope.

## 5. Debian/Ubuntu: Installing and Pinning Versions

### 5.1. Installing a Specific Version

~~~yaml
- name: Install tested Nginx version
  ansible.builtin.apt:
    name: "nginx=1.24.0-1ubuntu2"
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
~~~

The version above only illustrates the format. Available versions vary by release, repository, architecture, and time. Check candidates on the exact target machine:

~~~bash
apt-cache policy nginx
apt-cache madison nginx
~~~

APT may stop serving old versions if mirrors prune packages. When a version does not exist, the task may fail; do not automatically switch to a newer version without a policy decision.

### 5.2. `present`, `latest`, and `absent`

| Declaration | Meaning | When to consider |
|---|---|---|
| `state: present` with package name | Ensure package is present, choosing candidate per APT policy | Accepting the current candidate |
| `state: latest` | Upgrade to the latest available version | Within an update window with testing |
| `name: package=version`, `present` | Require a specific version | Reproducing a tested release |
| `state: absent` | Remove package | With removal approval |

`latest` does not mean the latest version on the Internet; it is the version APT sees and selects based on repositories, pin priorities, and policy. For production environments requiring reproducibility, avoid using `latest` unconditionally.

### 5.3. Holding Packages with `dpkg` Hold

~~~yaml
- name: Hold current nginx version
  ansible.builtin.dpkg_selections:
    name: nginx
    selection: hold
  become: true
~~~

When updates are allowed again:

~~~yaml
- name: Unhold nginx
  ansible.builtin.dpkg_selections:
    name: nginx
    selection: install
  become: true
~~~

Hold prevents upgrades at the `dpkg` layer, but does not replace APT preferences or version decisions in the playbook. Document the reason for the hold, owner, and review date; indefinite holds can cause machines to miss security patches.

### 5.4. Pinning with APT Preferences

~~~yaml
- name: Create priority policy for vendor source
  ansible.builtin.copy:
    dest: /etc/apt/preferences.d/vendor-example
    owner: root
    group: root
    mode: '0644'
    content: |
      Package: example-agent
      Pin: origin "packages.example.invalid"
      Pin-Priority: 700
  become: true
~~~

Origin and priority must match real metadata. Pin values can make one source override another or affect downgrade selection. Always check `apt-cache policy` before broad rollout.

## 6. RHEL/Fedora and RPM Systems: GPG Keys and DNF

### 6.1. Importing an RPM Key with Fingerprint

~~~yaml
- name: Trust vendor repository signing key
  ansible.builtin.rpm_key:
    key: "https://packages.example.invalid/keys/RPM-GPG-KEY-vendor"
    state: present
    fingerprint:
      - "REPLACE_WITH_VERIFIED_FINGERPRINT"
  become: true
~~~

The fingerprint must be obtained and verified from a trusted vendor channel. Replace the placeholder with the exact fingerprint; do not skip key identity verification just to let the playbook pass.

### 6.2. Declaring the Repository

~~~yaml
- name: Declare vendor RPM repository
  ansible.builtin.yum_repository:
    name: vendor-stable
    description: Vendor stable packages
    baseurl: "https://packages.example.invalid/rpm/stable/$releasever/$basearch/"
    enabled: true
    gpgcheck: true
    gpgkey: "https://packages.example.invalid/keys/RPM-GPG-KEY-vendor"
    repo_gpgcheck: false
  become: true
~~~

`gpgcheck: true` requires verifying RPM package signatures using a trusted key. `gpgkey` points to the verification key. `repo_gpgcheck` controls repository metadata signatures; the example sets `false` because not all vendors sign repodata. If the source supports metadata signing, configure and enable it according to their documentation.

`$releasever` and `$basearch` are RPM repository macros, not Jinja2 variables. Do not change them to `{{ releasever }}` without defining corresponding Ansible variables.

`yum_repository` is an `ansible-core` module that manages yum/dnf-style repo files. Check parameters for the version in use:

~~~bash
ansible-doc ansible.builtin.yum_repository
ansible-doc ansible.builtin.rpm_key
~~~

### 6.3. Installing an RPM Version

~~~yaml
- name: Install specific example-agent version
  ansible.builtin.dnf:
    name: "example-agent-2.4.1-3.el9"
    state: present
    update_cache: true
  become: true
~~~

RPM distinguishes name, epoch, version, release, and architecture (NEVRA); specifying only the upstream version sometimes fails to uniquely identify a package. Inspect versions and sources:

~~~bash
dnf info example-agent
dnf list --showduplicates example-agent
dnf repoquery --info example-agent
~~~

If rollback/downgrade is needed, verify the older package is still in the repository/cache and dependencies are compatible. Do not assume `state: present` always downgrades automatically; use parameters and workflows suited to the module and package manager.

## 7. Refreshing Metadata and Controlling Upgrades

APT:

~~~yaml
- name: Refresh APT cache
  ansible.builtin.apt:
    update_cache: true
    cache_valid_time: 3600
  become: true
~~~

DNF:

~~~yaml
- name: Refresh DNF metadata
  ansible.builtin.dnf:
    update_cache: true
  become: true
~~~

Refreshing cache can hit the network and take time. In internal mirror, proxy, or air-gapped environments, dedicated configuration is required.

Full-system updates have broad impact:

~~~yaml
- name: Upgrade all packages on Debian or Ubuntu
  ansible.builtin.apt:
    upgrade: dist
    update_cache: true
  become: true
~~~

~~~yaml
- name: Upgrade all packages on DNF systems
  ansible.builtin.dnf:
    name: "*"
    state: latest
    update_cache: true
  become: true
~~~

Both tasks can update libraries, kernels, services, or base packages that affect applications. Do not place them in routine configuration playbooks without maintenance windows, testing, and a reboot policy. Not every update requires a reboot. For clusters, update in batches using `serial` and health checks to avoid losing full serving capacity simultaneously.

## 8. Verifying Packages After Installation

~~~yaml
- name: Gather installed package information
  ansible.builtin.package_facts:
    manager: auto

- name: Display Nginx entries
  ansible.builtin.debug:
    msg: "{{ ansible_facts['packages']['nginx'] | default([]) }}"
~~~

The structure of `ansible_facts['packages']` depends on the package manager and package name; multiple entries may exist. Inspect real data before writing assertions on version/release.

~~~yaml
- name: Ensure Nginx is in the package list
  ansible.builtin.assert:
    that:
      - "'nginx' in ansible_facts['packages']"
    fail_msg: "Nginx is not installed on host {{ inventory_hostname }}"
~~~

To check versions accurately, verify the package facts schema on the target distro. Do not use simple string comparisons across all systems when versions include epochs, releases, or vendor suffixes.

Direct inspection task on Debian/Ubuntu:

~~~yaml
- name: Read nginx version from dpkg
  ansible.builtin.command: dpkg-query -W nginx
  register: nginx_version
  changed_when: false
  failed_when: nginx_version.rc != 0
~~~

This task is only suitable for Debian/Ubuntu and assumes the package is installed. On RPM systems, you can use `rpm -q` or DNF query tools. To inspect candidate sources, APT uses `apt-cache policy package-name`; DNF uses `dnf info package-name` or `repoquery`.

## 9. Separating Variables by Operating System

~~~yaml
---
- name: Install agent by OS family
  hosts: monitored
  become: true
  gather_facts: true
  tasks:
    - name: Install agent on Debian family
      ansible.builtin.apt:
        name: example-agent
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'Debian'

    - name: Install agent on RedHat family
      ansible.builtin.dnf:
        name: example-agent
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'RedHat'
~~~

This only illustrates selecting a module by OS family. Real repositories, keys, and versions must be configured per distro/release. Hosts outside these two families will skip both tasks; if unsupported, use `assert` or fail explicitly.

Group vars can hold different versions per distro:

~~~yaml
# group_vars/debian.yml
example_agent_package: example-agent
example_agent_version: "2.4.1-1"
~~~

~~~yaml
# group_vars/redhat.yml
example_agent_package: example-agent
example_agent_version: "2.4.1-3.el9"
~~~

Debian and RPM do not necessarily use the same version string even for the same upstream release. Declare the exact format supported by each system's package manager.

## 10. Pre-Rollout Checks

~~~bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts

ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

ansible-playbook -i inventory.yml site.yml --limit web01
~~~

`--check` and `--diff` have limitations depending on the module and package manager. Downloading keys, refreshing metadata, install transactions, and side effects from package scripts are not always fully simulated. Check mode does not replace staging tests.

Before broad rollout, verify:

- Does the key have the right fingerprint and trust only the intended source?
- Does the repository match the distro/release/architecture and signing model?
- Does the candidate version comply with policy?
- Are any packages unexpectedly downgraded, removed, or upgraded as collateral?
- Are holds/pins blocking required security patches?
- Is a reboot or service restart needed?
- Is there a rollback path to the previous version and does the repository still retain it?

## 11. Key Rotation and Repository Changes

Signing keys may be rotated when expired, revoked, or when a vendor changes processes. Typical workflow:

1. Verify the new key and fingerprint through an independent trusted channel.
2. Deploy the new keyring according to a transition plan.
3. Update repositories to reference the new key or valid transitional key set.
4. Refresh metadata and verify signatures on a representative host.
5. Confirm package transactions work properly under the new trust policy.
6. Remove the old key once no metadata or packages still require the old signature.

Do not delete the old key if current metadata still needs it for verification. When switching repositories, distinguish changing a mirror, changing a suite/component, rotating a signing key, and changing the publishing entity. Changing keys or publishers is a trust-boundary change that must be reviewed under security policy.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| APT `NO_PUBKEY` | Missing key or wrong `signed-by` path | Verify fingerprint, keyring, owner/mode |
| APT `EXPKEYSIG` | Expired key or metadata signed by invalid key | Check vendor notices, rotate key |
| Repository not signed | Source lacks valid signed metadata or wrong suite | Check URL/suite; do not disable verification |
| DNF GPG check FAILED | Wrong/missing key or package not signed by trusted key | Verify RPM key and repo |
| Package not found | Wrong release/architecture, stale cache, or bad URL | Check facts, URL, and package policy |
| Desired version unavailable | Repository pruned package or wrong version string | Verify version/NEVRA and retention |
| APT keeps old version | Pin priority or hold | Check `apt` policy, holds, and preferences |
| Package changed unexpectedly | Used `latest`, multiple sources, or pulled-in dependencies | Pin candidate and test in staging |
| Unintended global key trust | Used global keyring | Switch to dedicated keyring and `signed-by` |
| New repo not visible | Metadata not refreshed yet | Refresh cache after configuration |
| Metadata signature error | `repo_gpgcheck` enabled on a source that does not sign metadata | Verify whether vendor supports metadata signing |
| Check mode did not predict everything | Module/transaction lacks full support | Test in staging; do not treat check mode as a sandbox |

## 13. Example Role for Installing an Agent by Distro

~~~yaml
# roles/example_agent/defaults/main.yml
example_agent_state: present
example_agent_update_cache: true
~~~

~~~yaml
# roles/example_agent/tasks/main.yml
- name: Install agent on Debian family
  ansible.builtin.apt:
    name: "{{ example_agent_package }}={{ example_agent_version }}"
    state: "{{ example_agent_state }}"
    update_cache: "{{ example_agent_update_cache }}"
  when: ansible_facts['os_family'] == 'Debian'

- name: Install agent on RedHat family
  ansible.builtin.dnf:
    name: "{{ example_agent_package }}-{{ example_agent_version }}"
    state: "{{ example_agent_state }}"
    update_cache: "{{ example_agent_update_cache }}"
  when: ansible_facts['os_family'] == 'RedHat'
~~~

Before the package installation tasks, the role also needs to configure distro-specific keyrings/repositories. Do not substitute `disable_gpg_check: true`. If package/version variables are unset, use an assertion:

~~~yaml
- name: Verify agent version is declared
  ansible.builtin.assert:
    that:
      - example_agent_package is defined
      - example_agent_version is defined
    fail_msg: "Package and version must be declared per operating system"
~~~

This is an illustrative skeleton; versions, repositories, and package parameters must be tested on real distros. For RPM, production should store the exact NEVRA or version expression supported by the package manager.

## 14. Reinforcement Practice

Practice on a dedicated VM or staging environment you are authorized to manage. Do not deploy with placeholder URLs/fingerprints:

1. Gather facts and confirm distro, release, and architecture.
2. Inspect repositories and package candidates with APT or DNF.
3. Use a dedicated keyring with `signed-by` for a test APT repository, or import an RPM key with a verified fingerprint and enable `gpgcheck`.
4. Install a package at an explicitly specified version; record the version and candidate source.
5. Test holding an APT package, verify its state, then unhold it according to procedure.
6. Change the version on staging; use `--check --diff` to assess, then run for real on a single host after review.
7. Simulate a checksum/fingerprint mismatch in an isolated environment; confirm Ansible halts instead of trusting another key.
8. Plan a key rotation: install the new key, verify the repository, then remove the old key in phases.

When managing software with Ansible, keep the chain of trust clear: **repository → verified key → verified metadata/package → selected version → post-install state**. Combining the right OS-specific modules, time-bounded pin/hold policies, and post-deployment verification ensures servers install the right software, update in a controlled manner, and reduce risks from untrusted package sources.
