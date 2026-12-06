# Building a Lab with a Control Node and Multiple Linux Managed Nodes Using Ansible

One of the most effective ways to learn Ansible is to **build a multi-host lab yourself**, then run the same playbook against different host groups. When you do, concepts like `inventory`, `ansible_user`, SSH keys, `become`, `gather_facts`, `group_vars`, `host_vars`, `--limit`, `--check`, and idempotence stop being mere definitions: you can see the actual effect on each host.

This hands-on exercise belongs to the **Hands-on Practice** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. The module's goal is to master infrastructure configuration automation with Ansible through inventory, connections, playbooks, modules, and Jinja2 variables; learn to organize roles and collections, protect secrets with Vault, preview changes before execution, and operate multiple machines consistently. The lab below builds the foundation to practice all of those skills in a small network **independent of production**.

We will use **four Ubuntu Server virtual machines**: one `control node` with Ansible installed and three Linux `managed nodes`. The final result: Ansible from the control node connects to all three machines over SSH, applies the same baseline configuration, installs Nginx on only the two web machines, verifies HTTP, and then re-runs to observe **idempotence**.

> **Safety scope:** This lab is intended for virtual machines in an isolated lab network, not for modifying live servers serving real users. IP addresses, usernames, OS versions, and sudo privilege examples must be adjusted for your lab machines. If your host has limited RAM, you can start with the control node + two managed nodes, then add the third node later.

## 1. Objectives and Completion Criteria

After completing this lab, you will be able to:

1. Distinguish the responsibilities of `control node`, `managed node`, `inventory`, and `connection plugin`.
2. Build a virtual network with **NAT for downloading packages** and a **host-only network for SSH administration**, without exposing management ports to the Internet.
3. Generate a dedicated SSH key for the lab, distribute the public key to each managed node, and verify target host keys.
4. Install `ansible-core` inside a Python virtual environment on the control node, without installing Ansible on each managed node.
5. Create a YAML inventory containing `web` and `db` groups, and use `group_vars` and `host_vars`.
6. Run `ansible-inventory`, `ansible.builtin.ping`, and ad-hoc commands to verify connectivity.
7. Write playbooks using `apt`, `file`, `copy`, `template`, `service`, `uri`, `stat`, and `assert`.
8. Run a playbook on a canary host, expand to multiple hosts in a controlled way, and verify HTTP from the control node.
9. Compare `--syntax-check`, `--check --diff`, real apply, and a re-run to observe idempotence.
10. Diagnose network, host key, Python, sudo/become, inventory, and missing dependency errors.
11. Keep secrets and administrative privileges safe; know how to reset the lab using snapshots.

### End-of-Lab Verification Table

| Item | Expected Result |
|---|---|
| Connectivity | Control node can SSH to `web01`, `web02`, and `db01` over the lab network |
| Inventory | `ansible-inventory --graph` displays 2 hosts in `web`, 1 host in `db` |
| Ansible ping | All three hosts return `"ping": "pong"` |
| Baseline config | All three machines have `/etc/ansible-lab/node.conf` with correct content and mode `0644` |
| Grouping | Only `web01` and `web02` install/run Nginx from the web playbook |
| HTTP | `http://192.168.56.21/` and `http://192.168.56.22/` return the lab page |
| Repeatability | Re-running does not cause state-management tasks to keep reporting `changed` unnecessarily |
| Safety | No plaintext SSH/sudo passwords stored in inventory or Git |
| Recovery | Snapshots exist to revert to the pre-practice state |

## 2. Lab Architecture

### 2.1. Roles of the Four Machines

| Virtual Machine | Role | Host-only Network IP | User | Responsibility |
|---|---|---|---|---|
| `ansctl` | Control node | `192.168.56.10` | `student` | Install Ansible, store project/inventory, initiate SSH |
| `web01` | Managed node / web | `192.168.56.21` | `ops` | Baseline configuration and first Nginx page |
| `web02` | Managed node / web | `192.168.56.22` | `ops` | Baseline configuration and second Nginx page |
| `db01` | Managed node / db group | `192.168.56.23` | `ops` | Baseline configuration; **do not** install a real database |

The `192.168.56.0/24` address range is chosen as an easy-to-remember private network example and is not guaranteed not to overlap with your VPN/LAN. If it conflicts, pick another RFC1918 subnet and **update all addresses consistently** throughout the lab. Specifically, `db01` only simulates the **database machine group** to practice targeting; we do not deploy PostgreSQL/MySQL in this first lab.

### 2.2. Two Network Interfaces per Machine

~~~mermaid
flowchart TB
    I["Internet / package repositories"] --> N["Hypervisor-managed NAT"]
    N --> C["ansctl<br/>Control node<br/>192.168.56.10"]
    N --> W1["web01<br/>192.168.56.21"]
    N --> W2["web02<br/>192.168.56.22"]
    N --> D["db01<br/>192.168.56.23"]
    C <-->|"SSH over host-only"| H["Host-only network<br/>192.168.56.0/24"]
    H --- W1
    H --- W2
    H --- D
~~~

The **NAT adapter** on each VM is used to update the OS and download Python/Ansible/Nginx from trusted sources. The **host-only adapter** is used for SSH and HTTP between the VMs and the control node; it does not create an inbound path from the Internet. Most hypervisors allow the host OS to access the host-only network for debugging, which does not mean the network is completely isolated from the host machine. Keep using appropriate firewall and SSH permissions.

In VirtualBox, a common setup is:

- **Adapter 1 — NAT:** obtains a private DHCP address from the VM NAT engine; has the outbound default route.
- **Adapter 2 — Host-only Adapter:** connects to the hypervisor-managed host-only network, using static IPs in the example.
- Do not choose **Bridged Adapter** if the goal is to practice strictly in an isolated lab; bridged can place the VMs onto your real LAN.
- Do not create a new gateway/default route through the host-only adapter; keep the Internet path on the NAT adapter.

Actual network interface names are **not fixed**. On VirtualBox/Ubuntu you often see `enp0s3` for NAT and `enp0s8` for host-only, but verify rather than copying blindly.

### 2.3. What Resources Does the Host Machine Need?

Reference allocation example, not hard requirements:

| Component | Reference RAM | vCPU | Virtual Disk |
|---|---:|---:|---:|
| `ansctl` | 2 GiB | 2 | 20 GiB |
| `web01` | 1–1.5 GiB | 1 | 12–16 GiB |
| `web02` | 1–1.5 GiB | 1 | 12–16 GiB |
| `db01` | 1 GiB | 1 | 12–16 GiB |

The host machine should have enough RAM left for both its own OS and the VMs; around **8–12 GiB of available RAM** for the lab is comfortable, though you can reduce the number of VMs. Dynamically allocated disks save initial physical disk space; still leave room for package updates and snapshots.

## 3. Tool Preparation and Safety Principles

You need:

- A host machine supporting virtualization and **VirtualBox, VMware Workstation/Player, KVM/libvirt, or an equivalent hypervisor**.
- An Ubuntu Server **24.04 LTS** ISO for the VMs, or an Ansible-supported Linux distribution. This lab uses Ubuntu and `apt`; if switching to Rocky/Alma/Fedora, adjust the package manager, network configuration, and some service names.
- Console access to the VMs before modifying SSH/networking.
- Internet access **only** to install packages and updates; in offline environments, use approved mirrors and images.
- Permissions to operate on **VMs you created**, without using usernames/keys that manage production.

Before starting, take a set of snapshots named something like `fresh-ubuntu-before-ansible`. You should have snapshots of all VMs before running state-changing playbooks. Snapshots are a lab measure; they are **not production backups** or a replacement for tested rollback procedures.

### Note on Credentials

This lab uses the username `ops` on managed nodes and `student` on the control node. During OS installation, create **dedicated lab passwords**, never company passwords. We will switch to SSH public keys so automation does not need to embed SSH passwords in the inventory. Sudo may still require a password via `--ask-become-pass` (abbreviated `-K`).

## 4. Step 1 — Create Four Linux Virtual Machines

Open your hypervisor and create four Ubuntu Server VMs. Set the hostnames during OS installation:

~~~text
ansctl
web01
web02
db01
~~~

At the user creation step:

- On `ansctl`: create user `student`.
- On the three managed nodes: create user `ops`, allowed to use sudo per standard Ubuntu Server installation.
- Do not enable remote root login.
- Do not attach cloud credentials or real machines to the lab VMs.

With the **Ubuntu Server Installer**, you can choose to install OpenSSH Server right during setup on the three managed nodes. If skipped, you will install it in the next step.

### Check Hostname and Network Interfaces

On the **console of each VM**:

~~~bash
hostnamectl
ip -br link
ip -br address
ip route
~~~

Example typical output:

~~~text
lo        UNKNOWN   127.0.0.1/8
enp0s3    UP        10.0.2.15/24        # NAT, addresses may match across separate NAT VMs
enp0s8    UP        ...                 # Host-only
~~~

Do not copy the output as configuration. **Record which interface is NAT and which interface is host-only** on your machines. Use the hypervisor UI to match MAC addresses if it is hard to tell them apart.

### Quick Check of the Internet Path

~~~bash
ip route
getent hosts archive.ubuntu.com
~~~

If NAT is not working, fix it in the hypervisor first. Do not change the default gateway just because host-only does not yet have an IP.

## 5. Step 2 — Configure IP Addresses on the Host-Only Network

Ubuntu Server typically uses **Netplan**. The goal is to preserve the existing NAT adapter and configure only the host-only adapter, for example `enp0s8`.

**Before editing:** inspect the Netplan files created by the Ubuntu installer and check whether any file already manages `enp0s8`:

~~~bash
ls -l /etc/netplan/
sudo netplan get
ip -br address
~~~

If `enp0s8` is already managed in an installer/cloud-init file or another network renderer, adjust the **existing configuration** in a controlled manner; do not write two conflicting definitions for the same interface. The following are examples for machines where the host-only adapter **does not yet have static configuration**.

### On `ansctl`

Assuming the host-only interface name is indeed `enp0s8`:

~~~yaml
# /etc/netplan/90-ansible-lab.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp0s8:
      dhcp4: false
      dhcp6: false
      addresses:
        - 192.168.56.10/24
~~~

### On `web01`

~~~yaml
# /etc/netplan/90-ansible-lab.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp0s8:
      dhcp4: false
      dhcp6: false
      addresses:
        - 192.168.56.21/24
~~~

The remaining two machines use the same structure with these addresses:

- `web02`: `192.168.56.22/24`
- `db01`: `192.168.56.23/24`

These are examples of **file contents to create inside the VMs** during the exercise, not files in the lesson content repository.

### Apply Safely from the Console

Save the configuration on each VM using your editor, then run:

~~~bash
sudo chmod 600 /etc/netplan/90-ansible-lab.yaml
sudo netplan generate
sudo netplan try
~~~

`netplan try` lets you test a configuration with automatic revert if you do not confirm within the timeout. **Confirm via the VM console**; do not treat this as an absolute rollback mechanism for complex network setups. After confirming:

~~~bash
ip -br address
ip route
~~~

If `netplan try` already confirmed and applied successfully, you do not need to repeat `netplan apply`. Otherwise, `sudo netplan apply` applies the configuration after verification. Never modify networking over your sole SSH session without console/OOB access, as you can cut off your own management path.

### Verify Connectivity Between VMs

From `ansctl`:

~~~bash
ping -c 3 192.168.56.21
ping -c 3 192.168.56.22
ping -c 3 192.168.56.23
~~~

**Successful ICMP ping does not mean SSH works.** If ping fails, check IP, netmask, host-only network name, adapter state, and firewall. If your host-only static IPs overlap with the hypervisor's DHCP scope, disable DHCP on the **lab host-only network** or choose a static IP range outside the scope to avoid conflicts; do not disable DHCP across your entire host network.

## 6. Step 3 — Prepare Managed Nodes for Ansible

On **`web01`, `web02`, and `db01`**, log in as user `ops` via the console and run:

~~~bash
sudo apt update
sudo apt install -y openssh-server python3 python3-apt sudo
sudo systemctl enable --now ssh

# Verify sshd is running
sudo systemctl status ssh --no-pager

# Verify user is allowed to use sudo
id
sudo -l
~~~

These commands are for Ubuntu/Debian. `sudo -l` may prompt for a password and display the current sudo policy. If `ops` lacks sudo privileges, fix the configuration via the **VM console and admin user**, rather than granting arbitrary root access just to make the playbook run.

### Why Don't Managed Nodes Need Ansible Installed?

In the standard model:

- **`ansctl`:** has `ansible-core`, inventory, playbooks, and the SSH client.
- **`web01`, `web02`, `db01`:** have an SSH server, a compatible Python, and the OS libraries required by modules.
- Ansible uses SSH to transfer and execute modules on managed nodes; no persistent Ansible agent daemon needs to run there.

Some modules have specific requirements such as `python3-apt` for `ansible.builtin.apt`. The Python interpreter and version on managed nodes must be compatible with the `ansible-core` version in use.

### Firewall in the Lab

If UFW is enabled:

~~~bash
sudo ufw status verbose
~~~

Allow SSH only from the control node on the host-only interface according to policy. Example rule:

~~~bash
# Illustrated on a managed node, only if UFW is actively managed.
sudo ufw allow from 192.168.56.10 to any port 22 proto tcp
~~~

**Do not enable UFW or delete existing rules manually without assessing console/SSH access.** Later, when running Nginx and checking HTTP from `ansctl`, you will also need to allow port 80 from `192.168.56.10` or the appropriate lab subnet. Do not expose SSH/Nginx publicly to the Internet to troubleshoot lab connectivity errors.

## 7. Step 4 — Generate an SSH Key and Distribute the Public Key

On **`ansctl`**, logged in as user `student`, generate a **dedicated lab key**:

~~~bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

ssh-keygen -t ed25519 \
  -f "$HOME/.ssh/id_ed25519_ansible_lab" \
  -C "ansible-lab"
~~~

The command prompts for a passphrase. It is recommended to **set a passphrase** and use `ssh-agent`; this is better practice than keeping an unprotected private key. Two files are created:

- `~/.ssh/id_ed25519_ansible_lab`: **private key**; do not share it or commit it to Git.
- `~/.ssh/id_ed25519_ansible_lab.pub`: public key; can be distributed to the `ops` account on managed nodes.

### Using ssh-agent

~~~bash
eval "$(ssh-agent -s)"
ssh-add "$HOME/.ssh/id_ed25519_ansible_lab"
ssh-add -l
~~~

If `ssh-agent` is already provided by your desktop/session, you do not necessarily need to start a new agent. The passphrase is entered only to load the private key into the agent; do not write passphrases into inventory files.

### Copy the Public Key to the Three Managed Nodes

~~~bash
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.21
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.22
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.23
~~~

`ssh-copy-id` may prompt for the `ops` password on each VM the first time. It appends the public key to `~ops/.ssh/authorized_keys`; it does not transfer the private key.

**Verify the SSH host key** on first connection against the fingerprint from the console of the right VM, rather than accepting any host key blindly. Then test:

~~~bash
ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.21 'hostname && id -un && python3 --version'

ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.22 'hostname && id -un && python3 --version'

ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.23 'hostname && id -un && python3 --version'
~~~

Expect `hostname` to match the target machine and `id -un` to return `ops`. If SSH fails, **do not move on to Ansible yet**: resolve networking, sshd, authorized_keys, `~/.ssh` permissions, or host keys first.

### Do Not Disable Host Key Checking for Convenience

Avoid:

~~~text
StrictHostKeyChecking=no
ANSIBLE_HOST_KEY_CHECKING=False
~~~

These options remove a layer of protection against connecting to the wrong host or an impersonating host. When a VM is recreated and its host key changes, **verify the new fingerprint via the console** and update the old entry in `known_hosts`; do not blindly delete the entire `known_hosts` file.

## 8. Step 5 — Install Ansible on the Control Node

Run only on **`ansctl`**, under user `student`:

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openssh-client git

mkdir -p "$HOME/ansible-lab"
cd "$HOME/ansible-lab"

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install ansible-core

ansible --version
ansible-playbook --version
python --version
~~~

Using a Python virtual environment keeps Ansible's libraries separate from the OS Python. The `ansible` commands below assume you remain in `~/ansible-lab` with `.venv` activated.

The `ansible-core` version selected by PyPI can vary over time and by Python support. In projects requiring reproducible results, **pin a tested Ansible version**, manage dependency locks, and record the version in releases; in this first lab you can install a compatible version and note the output of `ansible --version`.

**Do not install** `ansible-core` on `web01`, `web02`, or `db01`. When running Ansible from macOS/Windows, you can use a Linux VM/WSL or an Ansible Execution Environment; this lab uses an Ubuntu control node so the syntax stays identical across all steps.

### Difference Between `ansible-core` and the `ansible` Package

`ansible-core` contains the engine and common `ansible.builtin.*` modules. The community `ansible` package distributes many additional collections. The examples in this lab use only `ansible.builtin.*`, so they **do not require** installing all community collections. When expanding to Windows, network devices, or external collections, manage `requirements.yml` and compatible versions separately.

## 9. Step 6 — Create the Ansible Project Structure

Inside `~/ansible-lab` on the control node:

~~~bash
mkdir -p inventory/group_vars inventory/host_vars
mkdir -p playbooks/templates

# Optional, to inspect folder structure
find . -maxdepth 3 -type d -not -path './.venv*' | sort
~~~

Final structure:

~~~text
ansible-lab/
├── .venv/                         # Venv on control node, do not commit to Git
├── ansible.cfg
├── inventory/
│   ├── hosts.yml
│   ├── group_vars/
│   │   ├── all.yml
│   │   └── web.yml
│   └── host_vars/
│       ├── web01.yml
│       └── web02.yml
└── playbooks/
    ├── baseline.yml
    ├── web.yml
    └── templates/
        └── index.html.j2
~~~

**Why place `group_vars` and `host_vars` next to `inventory/hosts.yml`?** Ansible automatically searches for group/host variables in locations relative to the inventory or playbook. Placing them in the **inventory directory** makes variable discovery clear when running `ansible-inventory`, ad-hoc `ansible`, and playbook commands from different directories.

When using Git, create a `.gitignore` to exclude `.venv/`, caches, logs, and lab credentials. Never commit private keys, Vault password files, or artifacts containing secrets.

## 10. Step 7 — Create `ansible.cfg`

Contents of `ansible.cfg`:

~~~ini
[defaults]
inventory = inventory/hosts.yml
host_key_checking = True
forks = 5
timeout = 15
retry_files_enabled = False

[ssh_connection]
pipelining = True
~~~

Explanation:

- `inventory`: default inventory file path for commands run from the project directory.
- `host_key_checking = True`: do not skip SSH host key verification.
- `forks = 5`: maximum concurrent workers Ansible can use; with only three hosts this does not need to be high.
- `timeout = 15`: default connection timeout, not a guarantee that every module finishes within 15 seconds.
- `pipelining = True`: reduces SSH round trips; on systems with sudo `requiretty` policies or special plugins this may require adjustment. Standard Ubuntu Server labs do not have that requirement.

Ansible follows **configuration file search and precedence rules**: the `ANSIBLE_CONFIG` environment variable or another `ansible.cfg` elsewhere can alter behavior. When in doubt, run:

~~~bash
ansible --version
ansible-config dump --only-changed
~~~

Check the `config file` line in `ansible --version` to verify the command is reading `~/ansible-lab/ansible.cfg`. Ansible intentionally avoids loading `ansible.cfg` from a **world-writable** working directory for security reasons; keep project directory permissions appropriate.

## 11. Step 8 — Create a Multi-Group YAML Inventory

Contents of `inventory/hosts.yml`:

~~~yaml
---
all:
  children:
    lab_linux:
      children:
        web:
          hosts:
            web01:
              ansible_host: 192.168.56.21
            web02:
              ansible_host: 192.168.56.22
        db:
          hosts:
            db01:
              ansible_host: 192.168.56.23

  vars:
    ansible_user: ops
    ansible_ssh_private_key_file: /home/student/.ssh/id_ed25519_ansible_lab
    ansible_python_interpreter: /usr/bin/python3
~~~

**Adjust the private key path** if your control node user is not `student`. This path belongs to the **control node**. Do not copy the private key to managed nodes.

Host classification:

- `all`: root group.
- `lab_linux`: parent group containing all three managed nodes.
- `web`: two machines for deploying the web server.
- `db`: one machine simulating the database role, currently only receiving baseline configuration.
- `ansible_host`: address Ansible connects to.
- `ansible_user`: SSH account on the target machine.
- `ansible_ssh_private_key_file`: key used for SSH authentication.
- `ansible_python_interpreter`: Python interpreter on the managed node used for Ansible modules.

### Why Not Put `ansible_password` in the Inventory?

Plaintext passwords in `inventory/hosts.yml` are easily committed, logged, and copied elsewhere. A lab key with a passphrase + agent is a better approach for this exercise. In environments requiring passwords or machine credentials, use **Ansible Vault** or a secret manager/Controller Credentials instead of plaintext in files.

### Create Shared and Group/Host Variables

`inventory/group_vars/all.yml`:

~~~yaml
---
lab_marker_name: "ansible-lab"
lab_baseline_packages:
  - ca-certificates
  - curl
~~~

`inventory/group_vars/web.yml`:

~~~yaml
---
lab_http_port: 80
lab_page_title: "Ansible Lab"
~~~

`inventory/host_vars/web01.yml`:

~~~yaml
---
lab_node_color: "blue"
~~~

`inventory/host_vars/web02.yml`:

~~~yaml
---
lab_node_color: "green"
~~~

Thus, all three hosts receive `lab_baseline_packages`; `web01` and `web02` additionally receive `lab_http_port` and `lab_page_title`, while each web node has its own label. In the playbook, Jinja2 will use `{{ inventory_hostname }}` and `{{ lab_node_color }}` to render different pages from the **same template**.

Do not define `lab_node_color` for `db01` because the web playbook does not run on that group. This is a role-based way of organizing variables without duplicating full per-server configurations.

## 12. Step 9 — Verify Inventory Before Connecting

From `~/ansible-lab` on the control node:

~~~bash
ansible-inventory --graph
ansible lab_linux --list-hosts
ansible web --list-hosts
ansible db --list-hosts
~~~

Expected summary:

~~~text
lab_linux: 3 hosts
web:       2 hosts (web01, web02)
db:        1 host  (db01)
~~~

These counts represent the **expectation for the lesson inventory**, not verbatim Ansible output. `ansible-inventory --graph` displays the group tree rather than three summary lines like above.

To inspect merged variables for a single host:

~~~bash
ansible-inventory --host web01
ansible-inventory --host web02
~~~

Inventory data can contain secrets in real projects, so **do not print `--list` or `--host` to public CI logs** when decrypted Vault values, tokens, or sensitive network details are present.

### Why Verify Groups Before Running a Playbook?

A mistake like `hosts: all` instead of `hosts: web` could install Nginx on `db01` as well. In production, the impact can be far worse. Before applying, run `--list-hosts` and use `--limit` to ensure the target hosts match what was approved.

## 13. Step 10 — Test SSH and Python via Ansible

`ansible.builtin.ping` is not an ICMP ping. This module verifies whether Ansible can **connect, transfer, and execute a Python module** on the target.

~~~bash
# No sudo needed; uses only the prepared SSH key and Python
ansible lab_linux -m ansible.builtin.ping
~~~

Typical successful output:

~~~text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
web02 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
db01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
~~~

Callback formatting may vary by Ansible version, but **`SUCCESS` and `pong`** are the key indicators. If the `ping` module fails, do not jump to editing package/template playbooks; fix SSH, keys, interpreter, or access permissions first.

### Read-Only Ad-Hoc Commands

~~~bash
ansible lab_linux -m ansible.builtin.command -a "hostname"
ansible lab_linux -m ansible.builtin.command -a "id -un"
ansible lab_linux -m ansible.builtin.command -a "uname -s"
~~~

`ansible.builtin.command` does not run through a POSIX shell by default; for complex commands, prefer `argv` to separate arguments instead of concatenating untrusted data into a shell string.

Test sudo privileges during an Ansible run with a **prompted sudo password**:

~~~bash
ansible lab_linux \
  -m ansible.builtin.command \
  -a "id -un" \
  --become \
  --ask-become-pass
~~~

Expect `root` returned on all VMs. **Note:** with `--ask-become-pass`, a normal invocation accepts **one sudo password value** to apply across hosts. This lab should use one consistent temporary sudo password for the `ops` account across the three VMs **only in the lab**, or handle per-host credentials via Vault/secret manager. Never reuse this password for real services.

If you want to keep different sudo passwords, run per host using `--limit` and the corresponding prompt, or declare per-host `ansible_become_password` **inside an encrypted Vault**. Do not put passwords into plaintext inventory or `-e ansible_become_password=...` arguments.

## 14. Step 11 — Write the Baseline Playbook for All Three Machines

Contents of `playbooks/baseline.yml`:

~~~yaml
---
- name: Configure baseline settings on Linux lab nodes
  hosts: lab_linux
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Allow only compatible Ubuntu lab hosts
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - (ansible_facts['distribution_major_version'] | int) >= 22
          - inventory_hostname in groups['lab_linux']
        fail_msg: "This playbook is intended only for declared Ubuntu lab VMs."
        quiet: true

  tasks:
    - name: Install baseline packages
      ansible.builtin.apt:
        name: "{{ lab_baseline_packages }}"
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Create Ansible-managed configuration directory
      ansible.builtin.file:
        path: /etc/ansible-lab
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Write host identification marker
      ansible.builtin.copy:
        dest: /etc/ansible-lab/node.conf
        owner: root
        group: root
        mode: "0644"
        content: |
          managed_by={{ lab_marker_name }}
          inventory_name={{ inventory_hostname }}
          distribution={{ ansible_facts['distribution'] }}

    - name: Read back actual file after changes
      ansible.builtin.stat:
        path: /etc/ansible-lab/node.conf
        follow: false
      register: marker_file
      when: not ansible_check_mode

    - name: Verify file exists with expected permissions
      ansible.builtin.assert:
        that:
          - marker_file.stat.isreg | default(false)
          - (marker_file.stat.mode | default('')) == '0644'
          - (marker_file.stat.pw_name | default('')) == 'root'
        fail_msg: "node.conf is missing or has wrong type/owner/mode."
      when: not ansible_check_mode
~~~

### Why These Modules?

| Task | Module | Purpose |
|---|---|---|
| Block wrong target | `ansible.builtin.assert` | Fail early if OS/scope does not match |
| Install packages | `ansible.builtin.apt` | Declare `present` state instead of using shell manually |
| Create directory | `ansible.builtin.file` | Ensure owner/group/mode |
| Write configuration | `ansible.builtin.copy` | Change only when content or metadata differs |
| Read result | `ansible.builtin.stat` | Observe actual file state |
| Post-check | `ansible.builtin.assert` | Do not rely solely on the `changed` flag |

`serial: 1` updates one host at a time in the lab; it does not automatically roll back if a host fails. `become: true` uses sudo solely because tasks must write to `/etc` and install packages. Do not place credentials in the playbook; pass `-K` when running.

### Run Pre-Checks First

~~~bash
# Check syntax and resolvable components
ansible-playbook playbooks/baseline.yml --syntax-check

# See which hosts will be affected
ansible-playbook playbooks/baseline.yml --list-hosts

# Simulate only on a single canary
ansible-playbook playbooks/baseline.yml \
  --limit web01 --check --diff --ask-become-pass
~~~

**Limitations of check mode on a fresh machine:** `apt`, `file`, and `copy` support simulation, but a task may depend on a directory or package that a preceding task **only predicted creating, without actually creating**. Therefore `--check --diff` on a clean machine may report predicted changes or fail on a dependent step; it cannot always simulate the entire chain. File post-check tasks are intentionally skipped because the target file does not yet exist until applied.

### Apply to One Host First, Then Expand

~~~bash
# Canary: web01
ansible-playbook playbooks/baseline.yml \
  --limit web01 --ask-become-pass

# Once web01 passes post-checks, run sequentially across the group
ansible-playbook playbooks/baseline.yml \
  --ask-become-pass
~~~

During the group run, `web01` already meets the desired state, so file/package tasks on `web01` typically report `ok`; `web02` and `db01` may report `changed` when creating the state for the first time.

### Verify Directly

~~~bash
ansible lab_linux \
  -m ansible.builtin.command \
  -a "cat /etc/ansible-lab/node.conf"
~~~

Expected output shows three different hostnames, all with `managed_by=ansible-lab`. Do not use `cat` on configuration files containing secrets in production; in this lab the file holds only non-sensitive lab metadata.

## 15. Step 12 — Use Group Variables to Deploy Nginx to Two Web Nodes

We want the **same playbook** to generate different web pages on `web01` and `web02` without duplicating HTML files per host.

### 15.1. Create the HTML Template

File `playbooks/templates/index.html.j2`:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ lab_page_title | e }}</title>
</head>
<body>
  <h1>Managed by Ansible lab</h1>
  <p>Node: {{ inventory_hostname | e }}</p>
  <p>Label: {{ lab_node_color | e }}</p>
  <p>Port: {{ lab_http_port }}</p>
</body>
</html>
~~~

Variables loaded by group/host:

- `lab_page_title` and `lab_http_port` come from `inventory/group_vars/web.yml`.
- `lab_node_color` is `blue` on `web01` and `green` on `web02`.
- `inventory_hostname` is the host name in the inventory, which does not always match the OS `hostname`.
- Jinja2's `| e` filter escapes strings when rendering into HTML. Although values are controlled in this lab, it remains a good habit when rendering data into HTML.

### 15.2. Create the Web Playbook

File `playbooks/web.yml`:

~~~yaml
---
- name: Install Nginx and node identification page on web nodes
  hosts: web
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Verify web configuration is only used on Ubuntu lab
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - lab_http_port is integer
          - lab_http_port == 80
          - lab_node_color in ['blue', 'green']
          - inventory_hostname in groups['web']
        fail_msg: "Host or web variable is outside lab scope."
        quiet: true

  tasks:
    - name: Install Nginx on the two web hosts
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Ensure web root directory exists
      ansible.builtin.file:
        path: /var/www/html
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render web page from shared template
      ansible.builtin.template:
        src: templates/index.html.j2
        dest: /var/www/html/index.html
        owner: root
        group: root
        mode: "0644"

    - name: Ensure Nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Wait for HTTP to serve the new page
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ lab_http_port }}/"
        method: GET
        status_code: 200
        return_content: true
      register: web_health
      retries: 5
      delay: 2
      until: (web_health.status | default(0)) == 200
      changed_when: false
      when: not ansible_check_mode

    - name: Confirm web page contains lab marker and right host
      ansible.builtin.assert:
        that:
          - "'Managed by Ansible lab' in web_health.content"
          - "inventory_hostname in web_health.content"
        fail_msg: "Nginx returned HTTP response without expected content."
      when: not ansible_check_mode
~~~

**Important assumptions:**

- The Ubuntu `nginx` package in this lab uses the default site configuration serving `/var/www/html/index.html` on port 80. If you changed Nginx site configs or another service occupies port 80, inspect and fix it in the **lab** first.
- There is no custom Nginx config in this exercise, so **Nginx does not need a reload** when static HTML content changes.
- `uri` runs **on the managed node** because there is no `delegate_to`; `127.0.0.1` is the loopback of `web01`/`web02`. This check does not prove the control node can reach it over the host-only network, so an external check must follow.
- `uri` is skipped in check mode because the package and service may not exist yet, and a predicted change does not create a real endpoint.
- File-writing tasks always quote `mode`; in production, HTML may involve different sensitivity and require different policies.

### 15.3. Run Canary Then Full Group

~~~bash
ansible-playbook playbooks/web.yml --syntax-check
ansible-playbook playbooks/web.yml --list-hosts

# Preview web01 only
ansible-playbook playbooks/web.yml \
  --limit web01 --check --diff --ask-become-pass

# Real canary apply on web01
ansible-playbook playbooks/web.yml \
  --limit web01 --ask-become-pass
~~~

Verify from **`ansctl`**, not from the managed node:

~~~bash
curl --fail --silent --show-error http://192.168.56.21/
~~~

Expected output includes:

~~~html
<h1>Managed by Ansible lab</h1>
<p>Node: web01</p>
<p>Label: blue</p>
~~~

Once the canary passes:

~~~bash
# Run on web group; web01 will be re-checked, web02 will be newly installed
ansible-playbook playbooks/web.yml --ask-become-pass

# Check both from the control node
curl --fail --silent --show-error http://192.168.56.21/
curl --fail --silent --show-error http://192.168.56.22/
~~~

If `curl` from `ansctl` fails while the `uri` task on the web node succeeded, the issue is usually **firewall/host-only networking**, not the HTML template. Consult troubleshooting before changing the playbook.

### 15.4. Verify `db01` Did Not Get the Web Server Installed

~~~bash
ansible db -m ansible.builtin.command -a "hostname"
ansible db -m ansible.builtin.ping
~~~

Do not run `web.yml` against the `db` group. On a freshly created lab with no other apps installed, `db01` **does not have Nginx installed by the web playbook**. If Nginx was already present for another reason, this lab cannot assert absolute absence of the package; the criterion to evaluate is **proper playbook group scoping**, not removing pre-existing Nginx on unrelated machines.

## 16. Step 13 — Verify Idempotence

A core principle of Ansible is **declaring the desired state**. When the system is already compliant, re-running should avoid unnecessary changes.

### First Run

When Nginx is not yet installed, `apt` and `template` tasks typically report `changed`. `service state: started` may also change if the service was not running.

### Second Run

~~~bash
ansible-playbook playbooks/baseline.yml --ask-become-pass
ansible-playbook playbooks/web.yml --ask-become-pass
~~~

Expected in `PLAY RECAP`: package/file/service tasks already in the desired state report `ok` and **do not keep making meaningless changes**. However, `apt update_cache` can report changed when refreshing the cache over time; `cache_valid_time: 3600` prevents constant cache refreshes within the same lab hour. Therefore, when evaluating idempotence, distinguish **metadata-refresh tasks** from actual resource-modifying tasks.

| Task | First Run on Clean Host | Second Run with Same Input |
|---|---|---|
| `apt state: present` | May be `changed` | Usually `ok` if package already present |
| `file state: directory` | `changed` when created | `ok` when compliant |
| `copy/template` | `changed` when content differs | `ok` when identical |
| `service state: started` | May be `changed` | `ok` when already running |
| `uri`, `assert` | No change | No change |

**Do not judge idempotence solely by `changed=0` if a task inherently varies with time** (cache updates, timestamps, rolling deployments) or if a module does not support check mode properly. Inspect whether the reported change is genuinely needed to reach the desired state.

### Create Intentional Drift in the Lab

On `web01`, from the console and within the lab VM scope, manually alter the HTML content and re-run `web.yml`. You will see `template` detect the difference and restore the page to the desired content. This is **configuration drift**. Then run one more time to observe `ok`.

Do not perform the same experiment on production files or files containing secrets without backups and a change process.

## 17. Step 14 — Practice Using `--limit` and `serial`

Three commands that are easy to confuse:

~~~bash
# Only list target hosts, make no changes
ansible-playbook playbooks/baseline.yml --list-hosts

# Run only on host web02
ansible-playbook playbooks/baseline.yml \
  --limit web02 --ask-become-pass

# Run on all hosts in playbook (lab_linux), serial=1 per play
ansible-playbook playbooks/baseline.yml --ask-become-pass
~~~

| Mechanism | Effect | Limitation |
|---|---|---|
| `hosts: lab_linux` | Target group defined by the play | If inventory is wrong, scope may be broader than intended |
| `hosts: web` | Web hosts only | Does not affect `db` if groups are categorized properly |
| `--limit web01` | Intersection of `hosts` pattern with CLI limit | Does not replace reviewing task contents |
| `serial: 1` | Processes one host per batch | Does not automatically guarantee service health or rollback |
| `--check` | Predicts changes where modules support it | Does not prove post-apply state |
| `--diff` | Shows before/after on supported modules | May expose secrets if used in production |
| `--ask-become-pass` / `-K` | Prompts for sudo password at runtime | A single shared prompt may not work with different per-host passwords |

To halt a rollout if a host genuinely fails, you can add `any_errors_fatal: true` on a play using `serial`, or gate per group in a pipeline. However, **losing SSH or management connectivity will not auto-roll back** via this mechanism. In the lab we have the console and snapshots for recovery.

## 18. Final Results to Collect

You can use a self-evaluation table after running:

| Host | SSH/pong | Baseline file | Nginx | HTTP from control node |
|---|---|---|---|---|
| `web01` | PASS | PASS | PASS | PASS |
| `web02` | PASS | PASS | PASS | PASS |
| `db01` | PASS | PASS | Out of web scope | Not required |

This is a **target table**, not actual results from your machine. Only mark PASS after inspecting real output.

### Gather Facts and Runtime Info

~~~bash
ansible lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'

ansible web \
  -m ansible.builtin.command \
  -a "hostname"
~~~

`setup` gathers facts and can return large payloads; filtering reduces output volume. When storing CI artifacts, retain only fields needed for verification and avoid leaking IPs/usernames/secrets to public logs.

### Distinguish Three Verification Checks

1. **Direct SSH:** confirms SSH, host key, and account work.
2. **Ansible ping:** confirms Ansible can use the connection and Python to run modules.
3. **HTTP health from the control node:** confirms the web application listens on a network address reachable by the control node.

Each check tests a different layer; do not use a `pong` result to conclude Nginx is healthy.

## 19. Layered Troubleshooting

### Diagnostic Tree

~~~mermaid
flowchart TD
    A["ansible lab_linux -m ping fails"] --> B{"Can ping IP over host-only?"}
    B -- No --> C["Check adapter / IP / Netplan / firewall"]
    B -- Yes --> D{"Direct SSH succeeds?"}
    D -- No --> E["sshd / user / key / host key / port 22"]
    D -- Yes --> F{"Python exists on managed node?"}
    F -- No --> G["Install compatible Python via console/authorized bootstrap"]
    F -- Yes --> H["Check inventory, ansible.cfg, interpreter, -vvv"]
    H --> I{"Does become only fail on tasks writing /etc?"}
    I -- Yes --> J["sudo rights and -K / Vault password"]
    I -- No --> K["Inspect actual module error, collections, and target state"]
~~~

### Symptom and Remediation Table

| Symptom | Common Cause | First Check |
|---|---|---|
| `Network is unreachable` | Host-only adapters not on same network / wrong IP | `ip -br address`, `ip route` on each VM |
| `Connection timed out` | Firewall, sshd stopped, NIC disconnected | `ping`, `sudo systemctl status ssh` via console |
| `Connection refused` | SSH server not listening on port 22 | `sudo ss -lntp`, `systemctl status ssh` |
| `Permission denied (publickey)` | Wrong user/key, public key missing in authorized_keys | Direct SSH with `-i`, `~/.ssh` permissions |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | VM recreated or different host key | Verify fingerprint via console before updating `known_hosts` |
| `/usr/bin/python3 not found` | Python not installed or wrong interpreter path | `ssh ops@IP 'command -v python3'` |
| `No module named apt` | Missing `python3-apt` or wrong interpreter | Install right package on VM, inspect Python interpreter |
| `Missing sudo password` | Playbook sets `become: true` without password provided | Use `--ask-become-pass` or Vault credential |
| `ops is not in the sudoers file` | User lacks policy-compliant sudo privileges | Fix via console/lab admin; do not disable security |
| `Could not match supplied host pattern` | Wrong inventory group name or config not loaded | `ansible-inventory --graph`, `ansible --version` |
| `Undefined variable: lab_node_color` | Misplaced `host_vars` or play targets wrong group | Check `inventory/host_vars/web01.yml` and `hosts: web` |
| `Template not found` | Wrong template path | `playbooks/templates/index.html.j2` and `src` |
| `apt update failed` | NAT/DNS/mirror not working | `getent hosts archive.ubuntu.com`, `ip route` |
| `Nginx failed to start` | Port 80 occupied, bad config, incomplete package | `ss -lntp`, `systemctl status nginx`, `journalctl` |
| `uri 200` but `curl` from ansctl fails | Loopback OK but firewall/host-only blocks | Port 80 on web VM, `ufw status`, route |
| Check mode fails on new host | Later task depends on state not actually created | Read failing task; test apply in lab with snapshot |
| `WARNING inventory config` | Bad YAML indentation or wrong `ansible.cfg` | `ansible-inventory --graph` and `ansible --version` |

**Do not enable `host_key_checking=False`, disable the host firewall entirely, or switch sudo to `NOPASSWD: ALL` just to hide errors.** In the lab you have console access to inspect exact root causes; disabling security controls makes exercises easier to pass but builds bad operational habits.

### Verbosity When Diagnosing

~~~bash
ansible web01 -m ansible.builtin.ping -vvv
~~~

`-vvv` shows the SSH plugin, module path, and interpreter. Do not post high-verbosity logs to public tickets/CI if the project contains credentials, tokens, or sensitive inventory data. For secrets, use `no_log: true` and a proper vault/secret manager.

## 20. Next Level: Adding Hosts, Variables, and Roles

Once the basics are solid, try small extensions without rebuilding the whole environment.

### Extension A — Add `web03`

- Create another Ubuntu managed VM with host-only IP `192.168.56.24`.
- Install SSH/Python, add the public key, verify SSH.
- Add `web03` to the `web` group, create `inventory/host_vars/web03.yml` with `lab_node_color` from the accepted set or adjust the allowlist.
- Run `--list-hosts` then `--limit web03`, leaving other hosts untouched.
- Verify the page at `http://192.168.56.24/`.

Here you see Ansible's benefit: **no copy-pasted playbooks** to add another host to the same role.

### Extension B — Extract Tasks into a Role

You can move baseline tasks into `roles/lab_baseline/tasks/main.yml` and invoke the role from a playbook. Only do this once you understand why the root of `roles/.../tasks/main.yml` is a **task list**, not a play with `hosts`. Keep variables in defaults/vars according to policy and preserve idempotence.

### Extension C — Use Vault for a Synthetic Secret

Create a Vault file containing a **synthetic secret** to practice the workflow, such as `lab_demo_token`. Then write a playbook using it only in a `no_log: true` task in the lab, without printing plaintext or committing the Vault password. Practice `ansible-vault create`, `view`, and `edit` with `--vault-id lab@prompt`.

Never use real secrets, production passwords, or company private keys in practice exercises.

### Extension D — Use an Execution Environment

After running via a venv, try packaging Ansible + collections into an EE with a recorded image digest. Use the same digest across laptop, CI, and Controller to reduce runtime drift. **An EE is the Ansible runtime**; it does not replace managed VMs or resolve inventory/credential/network differences on its own.

## 21. Protecting the Lab and Avoiding Dangerous Habits

| Measure | Reason |
|---|---|
| Use host-only + NAT instead of bridged | Limit exposure to the real LAN |
| Create a dedicated SSH key for the lab | Keep production credentials off lab VMs |
| Set a passphrase and use ssh-agent | Reduce risk if the private key is copied |
| Keep host key checking enabled | Avoid connecting to the wrong or spoofed machine |
| Grant `become` only where tasks need it | Limit blast radius of task/variable mistakes |
| Do not use unconditional `NOPASSWD: ALL` | Avoid standing passwordless privileged sudo access |
| Do not commit `.venv`, private keys, Vault passwords | Prevent leaks in Git |
| Use `--limit` and `serial` | Control how many hosts change per batch |
| Run `--list-hosts` before applying | Prevent targeting the wrong group |
| Use `--check --diff` within appropriate scope | Preview changes while understanding limitations |
| Snapshot VMs before practicing | Keep a recovery path independent of SSH |
| Run `assert` and HTTP healthchecks | Verify actual state |

**Never use a lab SSH key on production.** If a lab key is exposed, revoke its public key on the VMs and generate a new key. If storing the project in Git, keep ignore rules tight and review `git status` carefully before committing.

### Suggested `.gitignore`

~~~gitignore
.venv/
*.retry
*.log
*.pem
id_ed25519*
vault-password*
__pycache__/
.pytest_cache/
~~~

These are suggestions for a **practice project**. Ignore rules do not undo a secret that was already committed; if a secret ever enters Git, revoke/rotate it rather than just adding `.gitignore`.

## 22. Resetting or Cleaning Up the Lab

The safest and most consistent approach is to **revert to the pre-Ansible snapshot** or delete **only the lab VMs you created**, after confirming no needed data remains.

1. Save any playbooks/inventories you wrote if you want to keep studying.
2. Record test results, Ansible version, and issues resolved.
3. Power off all four VMs in the hypervisor.
4. Restore the `fresh-ubuntu-before-ansible` snapshot to practice from scratch, or delete the specifically named VMs in the hypervisor.
5. When cloning/recreating VMs, verify hostnames, non-overlapping IPs, and **changed SSH host keys**.
6. Update `known_hosts` only after verifying the new fingerprint; do not disable host key checking.
7. If you used a lab registry or synthetic secrets, clean up only the approved lab resources.

**Do not put recursive deletes of `/etc`, `/var/www`, or wildcard VM deletions into a general cleanup playbook.** Explicitly scoped snapshot/VM deletion carries far less risk while learning.

## 23. Self-Assessment Practice Exercises

### Exercise 1 — Two-Layer Connectivity

Explain why `ping -c 3 192.168.56.21` succeeds while `ansible web01 -m ansible.builtin.ping` fails. List possible causes across SSH user, public key, host key, sshd, and Python on the managed node.

### Exercise 2 — Adding and Removing a Host from a Group

Add `web03` to the inventory, run `ansible-inventory --graph`, then run `ansible web --list-hosts`. Verify the host count updates properly. Then remove the host from the `web` group and explain why `playbooks/web.yml` should no longer affect that node.

### Exercise 3 — Group and Host Variables

Change `lab_node_color` for `web02` from `green` to `blue`, run `--check --diff`, and then apply on `web02`. Why can the same template still render different HTML on different hosts?

### Exercise 4 — Blocking Wrong OS

On a non-Ubuntu lab VM, design a preflight `assert` using `ansible_facts` to stop before running `apt`. Explain why successful YAML parsing alone is not enough to guarantee the right package manager.

### Exercise 5 — Idempotence

Record the `PLAY RECAP` from the first and second runs of `baseline.yml` and `web.yml`. Identify which tasks no longer need changes and which tasks may still change due to cache updates or external events.

### Exercise 6 — Checking the Management Path

Suppose you change a firewall rule on `web01` so the control node can no longer connect over SSH. Why isn't `block/rescue` in the same playbook guaranteed to rescue the VM? How do you use the hypervisor console/snapshot to recover, and why must a recovery path exist before changing networking?

### Exercise 7 — Secrets and Privileges

If a teammate suggests putting `ansible_become_password: password123` in `inventory/group_vars/all.yml`, describe the risks and design an alternative using `-K`, Vault, or Controller Credentials. Which secrets should never be baked into lab images/VMs?

### Exercise 8 — Canary Design

The team has 20 hosts and wants to update configuration one machine at a time. Propose combining `--limit`, `serial`, preflight/postcondition checks, and verification from another vantage point. What conditions must hold before expanding rollout?

### Review Questions

1. Why does Ansible need to be installed on `ansctl` but not on the Linux managed nodes?
2. Which two needs do the NAT and host-only network adapters address?
3. How does `ansible.builtin.ping` differ from ICMP `ping`?
4. What are `ansible_user` and `ansible_host`?
5. Why should SSH host key checking be used when copying the public key for the first time?
6. What problem does `--ask-become-pass` solve?
7. Which hosts does `inventory/group_vars/web.yml` apply to?
8. Why shouldn't `web.yml` with `hosts: web` install Nginx on `db01`?
9. Does `--syntax-check` verify that Nginx is actually running?
10. Does `--check --diff` replace staging apply and postcondition checks?
11. Why must a playbook be re-run to test idempotence?
12. Why does `curl` from the control node complement `uri` against localhost on the managed node?
13. In a playbook, does `become: true` increase the blast radius of bad inputs?
14. If a VM's IP changes, where must you update it and which layer should you check first?
15. Why should snapshots be taken before practicing firewall/routing changes?

**Answer hints:** (1) the control node orchestrates, managed nodes run modules over SSH/Python; (2) downloading packages from the Internet and internal connectivity; (3) Ansible ping tests module execution; (4) login user and target address; (5) confirms the right host; (6) sudo password; (7) `web01` and `web02`; (8) the `db` group is not in `web`; (9) no; (10) no; (11) detects unnecessary changes; (12) tests the network path from ansctl; (13) yes; (14) inventory plus checking IP/network; (15) provides a recovery path outside SSH.

## 24. Summary

A lab with one control node and multiple Linux managed nodes demonstrates how Ansible's core components work together:

- **Control node:** runs Ansible, holds the project and inventory, and initiates SSH.
- **Managed nodes:** Linux machines with an SSH server, Python, and appropriate permissions to execute modules.
- **Inventory:** describes `lab_linux`, `web`, and `db` groups, addresses, and connection variables.
- **Playbooks:** express desired state using idempotent modules instead of manual scripts.
- **Jinja2/variables:** a single template renders different per-host content.
- **Safe verification:** verify SSH, run `--list-hosts`, `--syntax-check`, `--check --diff`, apply to a canary, and inspect actual post-run state.
- **Multi-host operations:** `--limit` and `serial` bound scope, while snapshots/console provide recovery if connectivity is lost.

The most important outcome is not "Nginx is installed on two VMs," but that you have built a **verifiable practice environment** you can re-run and extend to learn roles, collections, Ansible Vault, testing, execution environments, and CI/CD without depending on production systems.

## Official References

- [Ansible — Getting started](https://docs.ansible.com/projects/ansible/latest/getting_started/index.html): control node, inventory, and managed nodes.
- [Ansible — Start automating](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_ansible.html): creating a project and installing Ansible.
- [Ansible — Building an inventory](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_inventory.html): host groups, connection variables, and Ansible ping.
- [Ansible — Creating a playbook](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html): play, task, and module structure.
- [Ansible — Connecting to remote hosts](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): YAML inventory, host/group variables, and connection data.
- [Ansible — SSH connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): SSH, keys, timeouts, and host key checking.
- [Ansible — `ansible.builtin.ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html): verifying Ansible module execution.
- [Ansible — `ansible.builtin.apt`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html): package installation, cache updates, and check mode.
- [Ansible — `ansible.builtin.template`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): Jinja2, content control, and file permissions.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP status and output for application verification.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation scope and dry-run limitations.
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): `become`, sudo, and password sources.
- [Ubuntu Server — Configuring networks](https://ubuntu.com/server/docs/configuring-networks/): Netplan, interfaces, static IPs, and applying network configuration.
