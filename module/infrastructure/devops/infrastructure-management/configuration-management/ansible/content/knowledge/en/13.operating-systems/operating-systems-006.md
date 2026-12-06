# Managing Mounts, Filesystems, and Storage Capacity with the Right Collections

## Lesson Objectives

Linux servers commonly use block devices, partitions, LVM, filesystems such as ext4/XFS, and mount points. When provisioning or expanding capacity, operators must execute steps in the right order and verify target devices before writing data structures. Selecting the wrong disk when creating a partition or filesystem can make existing data inaccessible.

Ansible provides dedicated modules across different collections:

- `community.general.parted` manages partition tables and partitions.
- `community.general.lvg` manages LVM volume groups and physical volumes.
- `community.general.lvol` manages logical volumes.
- `community.general.filesystem` creates filesystems and supports resizing certain types.
- `ansible.posix.mount` manages active mounts and `/etc/fstab` entries.

After this lesson, you will be able to distinguish storage layers, choose appropriate collections and modules, write playbooks following the order device verification → partitioning/LVM → filesystem → mount, monitor capacity, and roll out storage changes safely.

## 1. Distinguishing Storage Layers

A common Linux storage stack:

```text
Block device: /dev/sdb
       |
       | partition table (GPT/MBR)
       v
Partition: /dev/sdb1
       |
       | LVM physical volume (PV)
       v
Volume group: vg_data
       |
       | Logical volume (LV)
       v
/dev/vg_data/lv_apps
       |
       | mkfs.xfs or mkfs.ext4
       v
Filesystem: XFS / ext4
       |
       | mount
       v
Mount point: /srv/apps
```

Not every system needs all these layers. A disk can hold a filesystem directly and be mounted. LVM is useful when pooling capacity across multiple PVs and allocating LVs flexibly. NFS is a network filesystem, so it requires no local partition, LVM, or local filesystem creation.

| Component | Meaning | Module / tool |
| --- | --- | --- |
| Block device | Disk or block device | Facts, `lsblk` |
| Partition table/partition | Partition table and disk slices | `community.general.parted` |
| PV | Device initialized for LVM | `community.general.lvg` |
| VG | Capacity pool from one or more PVs | `community.general.lvg` |
| LV | Logical device carved from a VG | `community.general.lvol` |
| Filesystem | File storage structure such as ext4/XFS | `community.general.filesystem` |
| Mount point | Directory where filesystem is attached | `ansible.posix.mount` |

**Core rule:** verify the target device and any existing data before creating partitions, PVs, or filesystems. These operations write metadata structures to the block device and can render prior data inaccessible.

## 2. Selecting Collections and Installing Dependencies

The storage modules in this lesson are not part of core `ansible-core`. Install the required collections in the exact Python environment used by Ansible:

| Collection | FQCN | Purpose |
| --- | --- | --- |
| `community.general` | `community.general.parted` | Partitions |
| `community.general` | `community.general.lvg` | PV/VG |
| `community.general` | `community.general.lvol` | Logical volumes |
| `community.general` | `community.general.filesystem` | Filesystems |
| `ansible.posix` | `ansible.posix.mount` | Mounts and fstab |

```bash
ansible --version
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
ansible-galaxy collection list
```

In projects/CI, pin tested collection versions in `requirements-collections.yml`:

```yaml
---
collections:
  - name: community.general
    version: "14.0.1"
  - name: ansible.posix
    version: "2.2.2"
```

The versions above are examples matching reference documentation at the time of writing. Confirm compatibility with your project's `ansible-core` and Python versions before pinning.

```bash
ansible-galaxy collection install -r requirements-collections.yml
ansible-doc community.general.parted
ansible-doc community.general.lvg
ansible-doc community.general.lvol
ansible-doc community.general.filesystem
ansible-doc ansible.posix.mount
```

Inspect modules with `ansible-doc` to confirm parameters available in your installed version—especially `remove_extra_pvs`, `resizefs`, and mount states.

## 3. Inventorying Storage Before Making Changes

Before configuring storage, identify which devices are new, which are already mounted, which filesystems exist, and how much capacity remains. Common read-only commands:

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
df -hT
sudo blkid
sudo pvs
sudo vgs
sudo lvs
```

You can run discovery tasks via Ansible on selected hosts:

```yaml
---
- name: Inventory current storage
  hosts: linux_storage
  gather_facts: true

  tasks:
    - name: List block devices
      ansible.builtin.command: lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
      register: block_devices
      changed_when: false

    - name: Display block devices
      ansible.builtin.debug:
        var: block_devices.stdout_lines

    - name: Inspect mounted filesystems
      ansible.builtin.command: df -hT
      register: filesystems
      changed_when: false

    - name: Display capacity
      ansible.builtin.debug:
        var: filesystems.stdout_lines
```

These tasks are read-only. Minimal operating systems may lack some utilities. `blkid` output and storage inventories may contain internal metadata; store and share only in authorized locations.

### Device Identification

Names like `/dev/sdb` can change after a reboot or when devices are added. Prefer persistent identifiers such as `/dev/disk/by-id/` paths, serial numbers, or WWNs when provided by the platform.

Example input variables:

```yaml
storage_device: /dev/disk/by-id/wwn-0x5000example
expected_size_bytes: 107374182400
```

The WWN path above is a placeholder. Replace it with an identifier verified on the real host. A syntactically valid path alone does not prove it is the right disk; cross-check serial, size, mount points, swap, and PV state before modifying anything.

## 4. Creating Partitions with `community.general.parted`

Once an empty disk is verified and needs a data partition, you can use:

```yaml
- name: Create GPT partition on verified data disk
  community.general.parted:
    device: "{{ storage_device }}"
    label: gpt
    number: 1
    name: data
    part_start: 1MiB
    part_end: 100%
    state: present
```

The module requires the `parted` utility on the managed node. `label: gpt` selects a GPT partition table; `number: 1` selects the first partition; `part_start`/`part_end` define the span.

Do not run this task against a disk containing data without an approved migration/backup plan. Creating a new partition table can destroy recognition of existing data structures. Partition changes may also fail if the device is currently mounted or used by swap or LVM.

Before running, confirm:

1. Exact disk identity via serial/WWN and size.
2. Not an OS disk or an in-use device.
3. No existing filesystem, PV, swap, or mount to preserve.
4. Validated backups and a rollback plan exist.
5. Host is properly scoped in inventory and within a maintenance window.

## 5. Managing LVM with `lvg` and `lvol`

LVM has three core concepts: PVs are physical devices dedicated to LVM; VGs are storage pools; LVs are logical devices allocated from a VG.

Create or manage a VG:

```yaml
- name: Ensure VG uses the desired set of PVs
  community.general.lvg:
    vg: vg_data
    pvs:
      - /dev/disk/by-id/wwn-0x5000example-part1
    state: present
```

**Note:** when the VG already exists, the `pvs` list declares the desired set of PVs. Existing PVs omitted from `pvs` may be removed from the VG under default behavior. If your goal is only to add a PV while keeping existing devices, set `remove_extra_pvs: false` if supported by your collection version:

```yaml
- name: Add PV while keeping existing PVs
  community.general.lvg:
    vg: vg_data
    pvs:
      - /dev/disk/by-id/wwn-0x5000example-part1
      - /dev/disk/by-id/wwn-0x5000example-part2
    remove_extra_pvs: false
    state: present
```

Compare results with `pvs` and `vgs` before and after running. Never supply an incomplete `pvs` list expecting the module to infer you only meant to append one device.

Create an LV with an absolute size:

```yaml
- name: Create application LV
  community.general.lvol:
    vg: vg_data
    lv: lv_apps
    size: 50g
    state: present
    shrink: false
```

A fixed target size makes convergence predictable. Calculate free VG capacity beforehand. Relative sizes like `+10g` or `+100%FREE` have different semantics from absolute sizes; avoid using them as steady target states when you want idempotent playbooks.

Shrinking an LV risks corrupting the filesystem and data. Never enable `shrink: true` without filesystem-specific procedures, backups, and restore testing.

## 6. Creating Filesystems with `community.general.filesystem`

Once the partition or LV exists, create a filesystem:

```yaml
- name: Create XFS on data LV
  community.general.filesystem:
    fstype: xfs
    dev: /dev/vg_data/lv_apps
    state: present
```

Or ext4:

```yaml
- name: Create ext4 on data partition
  community.general.filesystem:
    fstype: ext4
    dev: /dev/disk/by-id/wwn-0x5000example-part1
    state: present
```

The module requires the matching tools on the managed node, such as `xfsprogs` for XFS or `e2fsprogs` for ext filesystems. Install base packages first and verify the target device.

### Creation vs. Expansion

Creating a filesystem on a device that already holds data can destroy data. `force: true` overwrites an existing filesystem signature; this is destructive and must never be enabled to bypass warnings without explicit approval.

For capacity growth, the module supports `resizefs: true` for certain filesystems such as ext4, XFS, and others depending on version. Support varies by filesystem and OS; XFS tools require the filesystem to be mounted to grow. `community.general.lvol` also supports `resizefs: true` when resizing an LV for supported filesystems. Check module documentation before deciding the resize sequence.

## 7. Managing Mounts with `ansible.posix.mount`

The `mount` module manages both active mount state and `/etc/fstab` configuration. Example mounting an existing filesystem by real UUID:

```yaml
- name: Mount data filesystem by UUID
  ansible.posix.mount:
    path: /srv/apps
    src: UUID=11111111-2222-3333-4444-555555555555
    fstype: xfs
    opts: defaults
    state: mounted
```

The UUID above is fake. Obtain the real UUID with `blkid` and store it in inventory/vars. Using a UUID is generally more resilient than `/dev/sdb1` device paths.

| `state` | Behavior |
| --- | --- |
| `mounted` | Mount immediately and configure fstab; create mount point if needed |
| `present` | Only write/update fstab, do not mount immediately |
| `unmounted` | Unmount currently, keep fstab entry |
| `remounted` | Remount an already-configured filesystem; always reports changed |
| `ephemeral` | Temporary mount without modifying fstab; always reports changed |
| `absent_from_fstab` | Only remove fstab entry; do not unmount or delete directory |
| `absent` | Remove entry, unmount, and delete mount point per module behavior |

**Caution with `absent`:** this state has broader impact than removing an fstab line. Before using it, ensure no application is writing data, no submounts exist, and no local data underneath the mount point needs preservation. To temporarily stop a mount, use `unmounted`; to remove only boot persistence while keeping the active mount, use `absent_from_fstab`.

### Mounting NFS

NFS is a network filesystem, requiring no local partition or LV:

```yaml
- name: Mount NFS share
  ansible.posix.mount:
    src: 192.0.2.50:/exports/app-data
    path: /srv/shared
    fstype: nfs
    opts: rw,sync,hard,_netdev
    state: mounted
```

The address is illustrative only. Managed nodes need NFS client utilities, DNS, firewall rules, and export permissions. For CIFS, do not place plaintext passwords in `opts`; use a protected credentials file and `opts_no_log` where appropriate.

## 8. Mount Playbook with Post-Configuration Verification

The following example assumes the LV and filesystem already exist and the UUID has been verified. The playbook manages mounting only, without initializing disks or filesystems:

```yaml
---
- name: Mount prepared data filesystem
  hosts: linux_storage
  become: true
  gather_facts: false

  vars:
    data_mount:
      path: /srv/apps
      uuid: 11111111-2222-3333-4444-555555555555
      fstype: xfs
      opts: defaults,noatime

  tasks:
    - name: Validate mount inputs
      ansible.builtin.assert:
        that:
          - data_mount.path is match('^/srv/')
          - data_mount.uuid | length > 0
          - data_mount.fstype in ['xfs', 'ext4']

    - name: Ensure mount point exists
      ansible.builtin.file:
        path: "{{ data_mount.path }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Mount filesystem
      ansible.posix.mount:
        path: "{{ data_mount.path }}"
        src: "UUID={{ data_mount.uuid }}"
        fstype: "{{ data_mount.fstype }}"
        opts: "{{ data_mount.opts }}"
        state: mounted

    - name: Verify mount after configuration
      ansible.builtin.command:
        argv:
          - findmnt
          - --target
          - "{{ data_mount.path }}"
          - --output
          - SOURCE,FSTYPE,TARGET
          - --noheadings
      register: mounted_result
      changed_when: false

    - name: Display verified mount
      ansible.builtin.debug:
        var: mounted_result.stdout
```

Replace the UUID with a real value before running. Confirm `/srv/apps` does not hold critical local data that still needs access: mounting over a non-empty directory hides underlying files while mounted, even though they remain on the root filesystem.

If `findmnt` reports the wrong source or filesystem type, stop and investigate instead of proceeding with application installation.

## 9. Monitoring Capacity

A successful mount does not guarantee the filesystem has enough free space. `df -hT` reports filesystem usage; `vgs` reports free space in the volume group. These two metrics measure different layers.

Example filesystem capacity check:

```yaml
- name: Check filesystem capacity
  hosts: linux_storage
  gather_facts: false

  vars:
    required_available_kib: 10485760

  tasks:
    - name: Read available capacity
      ansible.builtin.command:
        argv:
          - df
          - --output=avail
          - --block-size=1K
          - /srv/apps
      register: disk_available
      changed_when: false

    - name: Confirm sufficient free space
      ansible.builtin.assert:
        that:
          - disk_available.rc == 0
          - disk_available.stdout_lines | length >= 2
          - disk_available.stdout_lines[-1] | trim | int >= required_available_kib
        fail_msg: Filesystem lacks required free capacity
```

The 10 GiB threshold is illustrative; adjust based on data volume, growth rate, and headroom. `df` reflects capacity available to the executing user, not unallocated extents in the VG.

| Tool | Information |
| --- | --- |
| `lsblk` | Block device tree and partition relationships |
| `pvs` | Physical volumes |
| `vgs` | Volume group capacity, including free space |
| `lvs` | Logical volumes and sizes |
| `df -hT` | Mounted filesystem capacity |
| `du -sh` | Space consumed by files/directories |

## 10. Expanding Capacity and Shrink Limitations

When capacity runs low, first identify which layer is constrained. A typical expansion sequence:

1. Infrastructure provisions additional capacity to the virtual disk/block device.
2. Kernel recognizes the new size; if using partitions, expand the partition appropriately.
3. Expand the PV so LVM sees the new space.
4. Expand the LV within the VG.
5. Grow the filesystem using the appropriate tool/filesystem type.
6. Verify with `df -hT` and test the application.

Example setting an absolute target LV size:

```yaml
- name: Expand LV to 80 GiB as planned
  community.general.lvol:
    vg: vg_data
    lv: lv_apps
    size: 80g
    shrink: false
    resizefs: true
```

This task modifies the real LV and filesystem. Use it only after confirming the VG has enough free space, the filesystem type supports resizing, and the target size is approved. Do not assume resizing an LV automatically grows the filesystem without proper configuration or filesystem support.

Shrinking is far riskier than growing. Some filesystems require unmounting and specific checking steps; XFS does not support in-place shrinking the way ext4 can. Never set `shrink: true` in generic playbooks. Require backups, tested restores, a maintenance plan, and thorough knowledge of filesystem constraints.

## 11. Idempotence and Common Pitfalls

| Declaration | Key point |
| --- | --- |
| `lvol size: 50g` | Absolute target size, converges predictably |
| `lvol size: +10g` | Relative growth; not a fixed target state |
| `lvol size: +100%FREE` | Consumes remaining free space; semantics not idempotent like absolute size |
| `filesystem force: true` | Can overwrite filesystem signatures and destroy data |
| `mount state: mounted` | Ensures mounted now and configured in fstab |
| `mount state: ephemeral` | Temporary mount; always reports changed |
| `mount state: remounted` | Always reports changed when remounting |

Typical operational mistakes:

- Using `/dev/sdb` paths that shift across reboots or disk additions instead of persistent identifiers.
- Passing an incomplete `pvs` list, detaching existing PVs from a VG; consider `remove_extra_pvs: false` when only adding.
- Using `force: true` to silence filesystem warnings instead of investigating the existing signature.
- Mounting onto a non-empty directory, hiding local files until unmounted.
- Treating `absent` as if it only removed the fstab line; pick the exact state for the intended impact.
- Specifying the wrong UUID and mounting the wrong filesystem; cross-verify with `blkid` and `findmnt`.
- Overlooking network and client-package dependencies for NFS/CIFS and network readiness at boot.
- Extending an LV without growing the filesystem, leaving `df` showing the old capacity.

## 12. Safe Multi-Host Rollout Workflow

Storage carries higher data risk than typical application configuration. Recommended workflow:

```text
1. Confirm hosts and disk identities in inventory
2. Inventory lsblk / blkid / pvs / vgs / lvs / df
3. Review existing partitions, LVM, and filesystems
4. Confirm backups, maintenance window, and rollback plan
5. Run syntax-check, and check mode where supported
6. Execute on a single lab/canary host with a verified disk
7. Verify UUID, source, fstype, capacity, and application
8. Expand in batches, monitor, and halt on unexpected state
```

Check mode helps but does not fully simulate all effects of partitioning, LVM, or filesystem operations. Diff mode also does not necessarily produce meaningful diffs for storage modules. Never treat `--check` as proof that a block-device operation is safe.

Pre-flight checks:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini storage.yml --syntax-check
ansible-playbook -i inventory.ini storage.yml --list-hosts
ansible-playbook -i inventory.ini storage.yml --check --limit storage01
```

Before real execution, verify disk identity, existing data state, and approvals. Across multiple hosts, use `serial` in the playbook to batch changes and verify after each batch. `--forks` adjusts parallelism, not staged rollout and verification.

## 13. Troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Cannot resolve `community.general.filesystem` | Collection not installed or wrong Python environment | `ansible-galaxy collection list`, `ansible-doc` |
| `parted: command not found` | Managed node lacks `parted` utility | Install OS package and check version |
| Cannot modify partition | Device is mounted, used by swap, or in LVM | Check `lsblk`, `findmnt`, `swapon --show`, `pvs` |
| `mkfs` refuses due to existing signature | Device already holds a filesystem/PV | Check `blkid`; never enable `force` to bypass |
| VG lacks sufficient extents | PV/VG capacity insufficient | Check `pvs`/`vgs` and capacity plan |
| PV disappeared from VG | `pvs` list excluded existing PVs | Check `pvs`/`vgs`, `remove_extra_pvs` |
| Not mounted after reboot | Ephemeral state, bad fstab, or network not ready | `findmnt`, `/etc/fstab`, boot logs |
| Wrong source mounted | Wrong UUID/source or inventory pointed to wrong host | Cross-check `blkid` and `findmnt` |
| `df` did not grow after LV resize | Filesystem not grown or unsupported | Check `lvs`, `lsblk`, and matching grow operation |

Read-only diagnostic sequence:

```bash
lsblk -f
blkid
pvs
vgs
lvs
findmnt /srv/apps
df -hT /srv/apps
```

Never run `pvremove`, `vgremove`, `lvremove`, `mkfs`, or partition-deletion commands blindly to work around an unexplained error. Identify the exact storage layer and device first.

## 14. Practice Exercises

Use a lab Linux VM provisioned with a dedicated new virtual disk containing no data to keep. Only modify block devices after verifying the disk and ensuring the lab VM can be restored or rebuilt.

1. Use `lsblk` and `blkid` to verify the device; record serial/WWN, size, and why you are certain it is the data disk.
2. Consult `ansible-doc` for `parted`, `lvg`, `lvol`, `filesystem`, and `mount`; identify each module's collection.
3. Diagram the flow disk → partition → PV → VG → LV → filesystem → mount; explain cases where layers can be omitted.
4. Write a playbook to create partition/LVM with explicit device variables and pre-checks verifying no unexpected mounts, swap, or PVs exist.
5. Create the filesystem, mount by UUID, and verify with `findmnt`, `lsblk -f`, and `df -hT`.
6. Re-run the playbook and explain which tasks report `ok` vs. `changed`; compare absolute sizes against `+100%FREE`.
7. Describe when to use `absent_from_fstab`, `unmounted`, and `absent`; explain the risks of each state.
8. Propose a procedure for expanding an LV/filesystem, monitoring capacity, and explain why shrinking requires a dedicated workflow.
9. Plan a rollout across 20 hosts using a canary, backups, `serial`, per-batch checks, and stop criteria.

**Completion criteria:** You select the right collection for each storage layer, explain the path from block device to mount point, understand differences among mount states, verify capacity before and after changes, and write playbooks incorporating device validation, access controls, backups, and a rollback plan.

## References

- [Ansible — community.general.parted](https://docs.ansible.com/projects/ansible/latest/collections/community/general/parted_module.html): managing partitions.
- [Ansible — community.general.lvg](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lvg_module.html): managing PVs/VGs and `pvs` lists.
- [Ansible — community.general.lvol](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lvol_module.html): logical volumes, resizing, and shrink limitations.
- [Ansible — community.general.filesystem](https://docs.ansible.com/projects/ansible/latest/collections/community/general/filesystem_module.html): creating filesystems and resize support.
- [Ansible — ansible.posix.mount](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/mount_module.html): mount points, fstab, and states.
- [Ansible — Working with collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): installing and using collections.
