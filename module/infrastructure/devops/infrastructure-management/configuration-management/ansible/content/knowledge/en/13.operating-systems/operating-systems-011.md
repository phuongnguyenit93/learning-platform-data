# Normalizing Differences Across Distributions Using Variables and Facts

## Learning Objectives

After this lesson, you will be able to:

- Explain Ansible operating system facts: `ansible_facts['os_family']`, `distribution`, `distribution_major_version`, `pkg_mgr`, and `service_mgr`.
- Distinguish platform detection from configuration normalization: the same software can have different package names, service names, and paths.
- Build configuration mappings by OS family, then use normalized variables in shared tasks.
- Combine `when`, `assert`, `set_fact`, `group_vars`, and `host_vars` to handle distribution-specific or per-host exceptions.
- Validate facts and profiles before installing packages, managing services, or rendering templates.
- Design playbooks extensible across Debian/Ubuntu and Red Hat families while halting cleanly on unsupported operating systems.

## 1. Why Normalize Differences Between Distributions?

A single playbook may need to install the same application across Ubuntu, Debian, Rocky Linux, and Red Hat Enterprise Linux. All of these are Linux, yet they do not necessarily share package names, service names, or file layouts.

Take Apache HTTP Server as an example:

| Component | Debian / Ubuntu | RHEL and many derivatives |
| --- | --- | --- |
| Package name | `apache2` | `httpd` |
| Service name | `apache2` | `httpd` |
| Typical main configuration file | `/etc/apache2/apache2.conf` | `/etc/httpd/conf/httpd.conf` |
| Typical package manager | APT / `apt` | DNF / `dnf` or YUM on older systems |
| Ansible OS family | `Debian` | `RedHat` |

If a playbook always installs `apache2`, the task fails on RHEL because that package does not exist in its repositories. If it always installs `httpd`, it fails on Ubuntu/Debian.

**Normalization** is the step that translates distribution-specific details into a unified set of variables for the rest of the playbook. For example:

- `web_package_name`: software package name.
- `web_service_name`: service name.
- `web_config_path`: main configuration file path.

These values are selected per operating system; package installation, service management, and template rendering tasks are then written only once.

```text
        Ansible facts on each managed host
       os_family / distribution / version
                       |
                       v
                Select OS profile
                 /            \
             Debian          RedHat
                |               |
       package=apache2     package=httpd
       service=apache2     service=httpd
       config path         config path
                \               /
                 \             /
                  v           v
            Normalized variable set
       web_package_name / web_service_name
                  web_config_path
                       |
                       v
              Shared Ansible tasks
        package / service / template / validation
```

This separation is especially valuable when operating many hosts: platform differences stay inside configuration data, while deployment logic is reused.

## 2. Ansible Operating System Facts

Facts are details Ansible collects from managed nodes using `ansible.builtin.setup`. In a standard play, `gather_facts: true` is the default. Facts are accessed through the `ansible_facts` dictionary.

| Fact | Meaning | Illustrative values |
| --- | --- | --- |
| `ansible_facts['system']` | Operating system type | `Linux`, `Windows` |
| `ansible_facts['os_family']` | Operating system family | `Debian`, `RedHat`, `Suse` |
| `ansible_facts['distribution']` | Specific distribution name | `Ubuntu`, `Debian`, `Rocky`, `AlmaLinux` |
| `ansible_facts['distribution_version']` | Full version | e.g., `22.04`, `9.4` |
| `ansible_facts['distribution_major_version']` | Major version | e.g., `22`, `9` |
| `ansible_facts['pkg_mgr']` | Detected package manager | `apt`, `dnf`, `yum`, `zypper` |
| `ansible_facts['service_mgr']` | Detected service manager | `systemd`, `service` |
| `ansible_facts['architecture']` | Machine architecture | `x86_64`, `aarch64` |

These are example values, not an exhaustive list. Actual values depend on the OS, version, and environment Ansible inspects.

### 2.1. Inspecting Real Facts

Create a playbook:

```yaml
---
- name: Inspect operating system facts
  hosts: all
  gather_facts: true

  tasks:
    - name: Show platform facts
      ansible.builtin.debug:
        msg:
          - "system={{ ansible_facts['system'] | default('unknown') }}"
          - "family={{ ansible_facts['os_family'] | default('unknown') }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "version={{ ansible_facts['distribution_version'] | default('unknown') }}"
          - "major={{ ansible_facts['distribution_major_version'] | default('unknown') }}"
          - "pkg_mgr={{ ansible_facts['pkg_mgr'] | default('unknown') }}"
          - "service_mgr={{ ansible_facts['service_mgr'] | default('unknown') }}"
```

Run:

```bash
ansible-playbook -i inventory.yml inspect-os.yml
```

To inspect distribution facts on one specific host:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
```

You can limit the subset of gathered facts:

```yaml
- name: Gather distribution facts only
  ansible.builtin.setup:
    gather_subset:
      - "!all"
      - "!min"
      - distribution
      - os_family
```

Limiting subsets reduces gathered data, but make sure every fact required by downstream logic is still collected.

### 2.2. Distinguishing `os_family` and `distribution`

- `os_family` groups operating systems sharing a similar base. Ubuntu and Debian typically belong to `Debian`; Rocky Linux and AlmaLinux typically belong to `RedHat`.
- `distribution` identifies the exact distribution. Use it when a derivative has a specific exception despite sharing the same family.
- `distribution_major_version` is used when packages, paths, or policies depend on the major release.
- `pkg_mgr` reports the detected packaging tool; it does not tell you which package name to install.
- `service_mgr` helps diagnose the service manager, but does not replace verifying exact unit/service names.

When differences follow OS family boundaries, `os_family` alone usually suffices. When exceptions occur, add conditions based on verified `distribution` or version values.

### 2.3. Facts vs. Inventory Variables

Inventory variables are declared by operators, for example:

```yaml
ansible_user: deploy
web_service_port: 8080
```

Facts are gathered from the host:

```yaml
ansible_facts:
  os_family: Debian
  distribution: Ubuntu
```

Avoid naming business variables identically to facts. Use distinct names like `platform_profile`, `web_package_name`, and `app_config_path` to separate discovered host data from configuration decisions.

## 3. Normalizing via OS Family Mappings

### 3.1. Declaring a Platform Configuration Table

A centralized mapping stores values specific to each OS family:

```yaml
vars:
  platform_profiles:
    Debian:
      web_package_name: apache2
      web_service_name: apache2
      web_config_path: /etc/apache2/apache2.conf
    RedHat:
      web_package_name: httpd
      web_service_name: httpd
      web_config_path: /etc/httpd/conf/httpd.conf
```

This is an illustrative profile for Apache on Debian and RedHat families. Paths may still vary by version, image, or custom installation; do not treat this table as covering every Linux distribution.

### 3.2. Checking Supported Platforms

Before indexing the mapping, confirm the OS family is present:

```yaml
- name: Verify that the OS family is supported
  ansible.builtin.assert:
    that:
      - "ansible_facts['os_family'] is defined"
      - "ansible_facts['os_family'] in platform_profiles"
    fail_msg: >-
      Unsupported OS family:
      {{ ansible_facts['os_family'] | default('unknown') }}.
      Add a verified platform profile before deployment.
```

If no profile exists, the assertion halts with a clear message. This is far safer than falling back to a "similar" profile and deploying onto an untested host.

### 3.3. Selecting the Profile for the Current Host

After confirming a valid family:

```yaml
- name: Select the profile for this host
  ansible.builtin.set_fact:
    platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"
```

Package and service tasks then consume the normalized variables:

```yaml
- name: Install the platform-specific web package
  ansible.builtin.package:
    name: "{{ platform_profile['web_package_name'] }}"
    state: present
  become: true

- name: Ensure web service is enabled and running
  ansible.builtin.service:
    name: "{{ platform_profile['web_service_name'] }}"
    enabled: true
    state: started
  become: true

- name: Show configuration path
  ansible.builtin.debug:
    msg: "{{ platform_profile['web_config_path'] }}"
```

`ansible.builtin.package` provides a generic package manager interface; `ansible.builtin.service` provides a generic service interface. Neither module **automatically translates package names, service names, or paths**. The profile must supply accurate values for the platform.

### 3.4. Complete Playbook

```yaml
---
- name: Configure Apache across supported Linux distributions
  hosts: web
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  pre_tasks:
    - name: Ensure that the OS family is supported
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] is defined"
          - "ansible_facts['os_family'] in platform_profiles"
        fail_msg: >-
          Unsupported OS family:
          {{ ansible_facts['os_family'] | default('unknown') }}.

    - name: Select platform-specific values
      ansible.builtin.set_fact:
        platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

    - name: Validate selected profile
      ansible.builtin.assert:
        that:
          - "platform_profile['web_package_name'] is string"
          - "platform_profile['web_service_name'] is string"
          - "platform_profile['web_config_path'] is string"
          - "(platform_profile['web_package_name'] | length) > 0"
          - "(platform_profile['web_service_name'] | length) > 0"
          - "(platform_profile['web_config_path'] | length) > 0"

  tasks:
    - name: Install Apache
      ansible.builtin.package:
        name: "{{ platform_profile['web_package_name'] }}"
        state: present
      become: true

    - name: Ensure Apache is running
      ansible.builtin.service:
        name: "{{ platform_profile['web_service_name'] }}"
        state: started
        enabled: true
      become: true

    - name: Report configuration path
      ansible.builtin.debug:
        msg: "{{ platform_profile['web_config_path'] }}"
```

This playbook expects an inventory with a `web` group and real hosts belonging to the Debian or RedHat family. It **installs packages and enables services** on targeted hosts. Verify inventory, `become` privileges, repositories, and scope before running; never use documentation IPs for deployment.

## 4. Which Fact Fits Each Decision?

| Need | Appropriate fact | Usage |
| --- | --- | --- |
| Pick broad Debian/RedHat/SUSE branch | `os_family` | Select default profile |
| Handle exception for a specific distro | `distribution` | Identify Ubuntu, Debian, Rocky, AlmaLinux, etc. |
| Branch by major release | `distribution_major_version` | Enable features at supported versions |
| Inspect package manager | `pkg_mgr` | Diagnose backend or handle special cases |
| Inspect service manager | `service_mgr` | Diagnose systemd/service |
| Pick binary by architecture | `architecture` | Select `x86_64`/`aarch64` artifact |

### 4.1. Avoid Branching by Version When OS Family Suffices

Do not write separate branches for each Ubuntu or Debian version if their profiles and behavior match. Grouping by `os_family` reduces duplication.

When a specific distribution has an exception, apply a centralized override:

```yaml
- name: Apply a verified Ubuntu-specific setting
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine({
            'web_config_path': '/etc/apache2/apache2.conf'
          })
      }}
  when: "ansible_facts['distribution'] == 'Ubuntu'"
```

Add overrides only after verifying on the target release. Do not scatter distribution conditionals across every individual task.

### 4.2. Comparing Major Versions

`distribution_major_version` is typically represented as a string. When performing numeric comparisons, cast intentionally:

```yaml
- name: Require a supported major release
  ansible.builtin.assert:
    that:
      - "ansible_facts['distribution_major_version'] is defined"
      - "(ansible_facts['distribution_major_version'] | int) >= 8"
  when: "ansible_facts['os_family'] == 'RedHat'"
```

Version 8 or higher here is just an example policy. Real requirements depend on the software and support policy. Do not assume all derivatives share identical lifecycles merely because they share a version number.

### 4.3. `pkg_mgr` Does Not Replace Package Name Profiles

`pkg_mgr` identifies the detected tool, such as `apt` or `dnf`. It does not indicate whether Apache's package is `apache2` or `httpd`.

```yaml
- name: Show detected package manager
  ansible.builtin.debug:
    var: ansible_facts['pkg_mgr']
```

Never infer "`pkg_mgr` is `apt`, so the OS must be Ubuntu"; the `Debian` family includes multiple distributions. Use `os_family`/`distribution` for platform selection and `pkg_mgr` for backend information.

## 5. Handling Distribution and Version Exceptions

### 5.1. Merging Base Profiles and Specific Overrides

Store base profiles by family alongside a separate override mapping:

```yaml
vars:
  platform_profiles:
    Debian:
      web_package_name: apache2
      web_service_name: apache2
      web_config_path: /etc/apache2/apache2.conf
    RedHat:
      web_package_name: httpd
      web_service_name: httpd
      web_config_path: /etc/httpd/conf/httpd.conf

  distribution_overrides:
    Ubuntu:
      web_config_path: /etc/apache2/apache2.conf
```

After selecting the family profile, merge any matching override:

```yaml
- name: Select family profile
  ansible.builtin.set_fact:
    platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

- name: Apply distribution override
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine(
            distribution_overrides[ansible_facts['distribution']] | default({})
          )
      }}
```

The `combine` filter creates a new mapping; keys in the second mapping overwrite matching keys in the first. This pattern keeps defaults shared by family while accommodating distribution-specific exceptions cleanly.

### 5.2. Overriding by Major Version

If a specific release has a distinct path, use an explicit condition:

```yaml
- name: Apply a version-specific override
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine({
            'web_config_path': '/etc/example/httpd.conf'
          })
      }}
  when:
    - "ansible_facts['distribution'] == 'Rocky'"
    - "ansible_facts['distribution_major_version'] == '9'"
```

The path above is illustrative only; confirm it on the exact release before adding it to an official profile.

### 5.3. Avoid Excessive `when` Branches

A playbook full of separate tasks per OS family duplicates logic. Whenever tasks differ only in package name, service name, or config path, move those differences into a mapping. Reserve separate `when` branches for genuinely different behavior—such as a package existing on only one OS or a step requiring an OS-specific tool.

## 6. Using `group_vars` and `host_vars` for Environment-Specific Settings

Not every difference can be inferred from facts. An organization may use internal repositories, custom paths, or non-standard service names. Those are environment settings, not OS properties.

Example layout:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      web.yml
    host_vars/
      web-custom-01.yml
```

In `group_vars/web.yml`:

```yaml
---
web_package_name: httpd
web_service_name: httpd
web_config_path: /etc/httpd/conf/httpd.conf
```

In `host_vars/web-custom-01.yml`:

```yaml
---
web_config_path: /opt/web/conf/httpd.conf
```

You can separate detected defaults from effective values resolved from profile or inventory:

```yaml
- name: Store detected platform defaults
  ansible.builtin.set_fact:
    detected_web_package_name: "{{ platform_profile['web_package_name'] }}"
    detected_web_service_name: "{{ platform_profile['web_service_name'] }}"
    detected_web_config_path: "{{ platform_profile['web_config_path'] }}"

- name: Resolve effective values
  ansible.builtin.set_fact:
    effective_web_config:
      package_name: "{{ web_package_name | default(detected_web_package_name) }}"
      service_name: "{{ web_service_name | default(detected_web_service_name) }}"
      config_path: "{{ web_config_path | default(detected_web_config_path) }}"
```

Here, inventory variables take precedence when defined; otherwise the playbook falls back to profile defaults. Naming variables `detected_*` and `effective_*` distinguishes discovered defaults from final resolved values.

Command to inspect inventory variables:

```bash
ansible-inventory -i inventory/production/hosts.yml --host web-custom-01
```

This shows merged inventory variables. It does not evaluate `set_fact` expressions inside playbooks. To inspect the final resolved profile, use `debug` safely on a test host without printing secrets.

## 7. Using Profiles in Package, Service, and Template Tasks

### 7.1. Installing Packages

```yaml
- name: Install the platform package
  ansible.builtin.package:
    name: "{{ effective_web_config['package_name'] }}"
    state: present
  become: true
```

`ansible.builtin.package` picks the backend, yet the package name must still match the distro and repository.

### 7.2. Managing Services

```yaml
- name: Ensure the platform service is running
  ansible.builtin.service:
    name: "{{ effective_web_config['service_name'] }}"
    enabled: true
    state: started
  become: true
```

`service` provides a generic interface, without guaranteeing the service exists. Install the package and verify the unit name beforehand.

### 7.3. Rendering Templates to the Right Path

```yaml
- name: Deploy application configuration
  ansible.builtin.template:
    src: apache.conf.j2
    dest: "{{ effective_web_config['config_path'] }}"
    owner: root
    group: root
    mode: "0644"
    validate: "apachectl -t -f %s"
  become: true
  notify: Restart web service
```

`apachectl` is illustrative only. Binary paths and validation commands can differ by installation method. Before using `validate`, confirm the command exists on managed nodes and works with the temporary file passed by Ansible.

The handler uses the same normalized variable:

```yaml
handlers:
  - name: Restart web service
    ansible.builtin.service:
      name: "{{ effective_web_config['service_name'] }}"
      state: restarted
    become: true
```

This ensures tasks and handlers never drift on service names.

### 7.4. Validating the Profile Before Mutating Tasks

```yaml
- name: Validate effective platform configuration
  ansible.builtin.assert:
    that:
      - "effective_web_config is mapping"
      - "effective_web_config['package_name'] is string"
      - "effective_web_config['service_name'] is string"
      - "effective_web_config['config_path'] is string"
      - "(effective_web_config['package_name'] | length) > 0"
      - "(effective_web_config['service_name'] | length) > 0"
      - "effective_web_config['config_path'] is match('^/')"
    fail_msg: "The platform profile is missing valid package, service or path values."
```

`match('^/')` only checks that the path starts with `/`; it does not prove the file exists. To verify real resources, use `ansible.builtin.stat` or an appropriate module.

## 8. Unsupported Operating Systems and the Windows Branch

### 8.1. Failing Clearly When a Profile Is Missing

Never silently fall back from an unfamiliar OS to Debian or RedHat:

```yaml
- name: Stop when the OS family is unsupported
  ansible.builtin.assert:
    that:
      - "ansible_facts['os_family'] in platform_profiles"
    fail_msg: >-
      OS family {{ ansible_facts['os_family'] | default('unknown') }}
      is not supported by this playbook.
```

If Ansible cannot gather facts due to connectivity or missing Python, the failure occurs before the assertion. Handle connection/runtime prerequisites separately.

### 8.2. Adding Verified New Profiles

Before adding SUSE, Alpine, or another distribution, verify:

- Does the package name exist in the approved repository?
- Does the system service name match other platforms?
- Do configuration paths and include directories differ?
- Does the config validation command exist?
- Do user/group names and file permissions differ?
- Does the software version meet requirements?

The SUSE profile below illustrates how to extend the mapping; verify it on a real host:

```yaml
platform_profiles:
  Debian:
    web_package_name: apache2
    web_service_name: apache2
    web_config_path: /etc/apache2/apache2.conf
  RedHat:
    web_package_name: httpd
    web_service_name: httpd
    web_config_path: /etc/httpd/conf/httpd.conf
  Suse:
    web_package_name: apache2
    web_service_name: apache2
    web_config_path: /etc/apache2/httpd.conf
```

### 8.3. Windows Is a Separate Platform Branch

Never force Windows into a POSIX package/service mapping. Use the appropriate connection plugin and Windows modules such as `ansible.windows.win_package`, `ansible.windows.win_service`, or `ansible.windows.win_template`. Windows packages, services, paths, and connection mechanics differ from Linux; typically they warrant a separate play or role.

## 9. Missing, Stale, or Uncollected Facts

### 9.1. `gather_facts` Disabled

If a play sets:

```yaml
gather_facts: false
```

`ansible_facts['os_family']` may not exist unless facts were already gathered or cached. Either enable fact gathering or call `setup`:

```yaml
- name: Gather platform facts explicitly
  ansible.builtin.setup:
    gather_subset:
      - distribution
      - os_family
```

Never fabricate fake facts just to pass conditionals. Fetch real host data or supply intentional profiles via inventory.

### 9.2. Fact Caching

Fact caches persist facts across runs. If a host is upgraded or re-imaged, stale cached facts can make Ansible select the wrong profile. For significant platform changes, refresh facts per your caching policy.

### 9.3. Environment-Dependent Fact Gathering

Some facts may be missing or take default values if supporting packages/tools are absent. Whenever logic depends on a specific fact:

1. Verify real values using `ansible.builtin.setup`.
2. Use `default('unknown')` only for display or diagnostics—never treat fallback placeholder strings as valid profiles.
3. If a required fact is missing, halt with `assert`.
4. Verify dependencies or switch to a tested detection approach.

## 10. Practice Lab: Normalizing Apache Settings on Localhost

This exercise reads facts from the local Ansible machine, picks a profile, and displays values. It **installs no packages and modifies no services**, so you can practice without remote servers. Your local OS must belong to the Debian or RedHat family to pass the assertion.

Create `os-profile-demo.yml`:

```yaml
---
- name: Normalize Apache settings by OS family
  hosts: localhost
  connection: local
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  pre_tasks:
    - name: Show detected operating system facts
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"
          - "Major version: {{ ansible_facts['distribution_major_version'] }}"
          - "Package manager: {{ ansible_facts['pkg_mgr'] | default('unknown') }}"

    - name: Require a supported OS family
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] in platform_profiles"
        fail_msg: "This demonstration supports Debian and RedHat families only."

    - name: Select the OS profile
      ansible.builtin.set_fact:
        platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

    - name: Validate profile fields
      ansible.builtin.assert:
        that:
          - "platform_profile['web_package_name'] is string"
          - "platform_profile['web_service_name'] is string"
          - "platform_profile['web_config_path'] is string"

  tasks:
    - name: Display normalized configuration values
      ansible.builtin.debug:
        msg:
          - "Package: {{ platform_profile['web_package_name'] }}"
          - "Service: {{ platform_profile['web_service_name'] }}"
          - "Config: {{ platform_profile['web_config_path'] }}"
```

Check syntax and run:

```bash
ansible-playbook -i 'localhost,' os-profile-demo.yml --syntax-check
ansible-playbook -i 'localhost,' os-profile-demo.yml
```

The trailing comma after `localhost` forms an inline inventory. `connection: local` requires no SSH. If your local OS is not in the mapping, the assertion stops—that is expected because no profile is defined for other systems.

### 10.1. Inspecting Both Mappings Without Faking Facts

You can inspect all profiles together without spoofing OS facts:

```yaml
- name: Inspect platform mapping entries
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  tasks:
    - name: Show every supported profile
      ansible.builtin.debug:
        msg: "{{ item.key }} => {{ item.value }}"
      loop: "{{ platform_profiles | ansible.builtin.dict2items }}"
```

This only inspects mapping data; it does not prove packages or services exist on any host.

### 10.2. Extending to a Multi-Host Inventory

A real inventory can group hosts by function:

```yaml
all:
  children:
    web:
      hosts:
        debian-web01:
          ansible_host: 192.0.2.31
        rhel-web01:
          ansible_host: 192.0.2.41
```

The IPs here belong to the documentation range, not live hosts. In real infrastructure, substitute valid addresses and verify SSH, Python, and permissions.

Before running:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml configure-web.yml --list-hosts
```

Once `hosts: localhost` is replaced by `hosts: web` in a real playbook, Ansible gathers facts per host and chooses each host's matching profile. Test one host per family, run `--check --diff` where supported, and review the planned changes carefully before applying for real.

## 11. Common Errors and Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ansible_facts['os_family']` undefined | Fact gathering disabled or `setup` not run | Enable `gather_facts` or call `ansible.builtin.setup` |
| RedHat host selects `apache2` package | Wrong family in profile or unintended override | Inspect facts and effective mapping |
| Package installs yet service does not exist | Service name differs from package name or wrong profile | Check actual unit/service on the host |
| Template written to wrong location | Path varies by distro/version | Verify profile against facts and overrides |
| `pkg_mgr` unexpected | Different backend or facts not gathered properly | Check `setup` facts and repositories |
| Ubuntu misidentified as RedHat | Wrong fact used or manually assigned data | Rely on real `os_family` and `distribution` facts |
| Profile missing a required key | Incomplete mapping | Add `assert` to validate structure before mutating tasks |
| Stale facts after OS upgrade | Fact cache not refreshed | Refresh facts per caching policy |
| `package` module runs yet package name not found | `package` does not translate package names | Declare exact package names in profile |
| Works on one distro, fails on another in same family | Unmodeled distro/version exception | Add verified override |

Diagnostic workflow:

1. Inspect real facts with `ansible.builtin.setup`.
2. Check `os_family`, `distribution`, version, `pkg_mgr`, and `service_mgr`.
3. Display the selected profile on a test host.
4. Validate that the profile has non-empty package, service, config path, and expected types.
5. Verify actual packages/services/files on the specific distro.
6. Only then apply to the managed host group.

Never print secrets in `debug`. If profiles hold sensitive data, use Ansible Vault and appropriate logging policies.

## 12. Design Principles for Multi-Distribution Playbooks

- **Identify with facts, never infer from hostnames.** Hostnames do not guarantee the running OS.
- **Normalize data first, share tasks afterward.** Centralize package names, service names, paths, and exceptions inside profiles.
- **Use just enough abstraction.** `ansible.builtin.package` and `ansible.builtin.service` hide backend differences without translating resource names.
- **Distinguish family from distribution.** Add version branches only for verified differences.
- **Fail explicitly on unsupported platforms.** Never fall back silently to a similar profile.
- **Keep overrides intentional.** Use `group_vars` for groups and `host_vars` for host exceptions; avoid hardcoding in tasks.
- **Test each family member.** Working on Ubuntu does not guarantee identical behavior across all RHEL derivatives.
- **Pin execution environments.** Ansible, Python, collections, package managers, and service managers all influence outcomes.

## 13. Self-Check Questions

**1. What is the difference between `os_family` and `distribution`?**  
`os_family` groups operating systems by family; `distribution` gives the specific distribution name. Use family for shared defaults and distribution for exceptions.

**2. Why does using `ansible.builtin.package` alone not resolve all Ubuntu/RHEL differences?**  
The module standardizes the installation interface, yet package names, service names, and config paths can still differ.

**3. When is `distribution_major_version` needed?**  
When packages, features, or policies depend on the major version; cast types explicitly before numeric comparisons.

**4. What happens if `gather_facts: false` is set yet a task reads `ansible_facts['os_family']`?**  
The fact may not exist; enable fact gathering or call `ansible.builtin.setup` beforehand.

**5. Does `pkg_mgr: dnf` mean the package name is definitely `httpd`?**  
No. `pkg_mgr` only indicates the package manager; package names depend on the distribution and repository.

**6. Why assert when no profile exists for an OS family?**  
To fail early and avoid installing packages, managing services, or writing files with incompatible settings.

**7. Where should an exception for a single server live?**  
Use `host_vars` if it is a host-specific configuration; use a distribution/version profile if it is a platform difference.

**8. How can fact caching cause normalization errors?**  
Stale facts after an OS upgrade or re-image can cause Ansible to pick the wrong profile; refresh data as needed.

**9. What happens if a profile has the right package name but the wrong service name?**  
Package installation may succeed while the service management task fails. Both must be verified.

**10. Should Windows be forced into a Debian/RedHat profile?**  
No. Windows has distinct connection mechanics, packages, services, and paths; organize separate branches or roles with Windows modules.

## Official Documentation

- [Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, accessing `ansible_facts`, and fact caching.
- [Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): using `os_family`, `distribution`, and versions in conditionals.
- [ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html): gathering facts and `gather_subset`.
- [ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html): generic package manager interface and package name caveats.
- [ansible.builtin.service module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html): managing services through a generic interface.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): validating profiles before mutating tasks.
- [Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): organizing and using variables.
- [Variable precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence between inventory, play, and extra-vars.
