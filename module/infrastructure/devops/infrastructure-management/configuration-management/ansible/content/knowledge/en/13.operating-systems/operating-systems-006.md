# Quản lý mount, filesystem và dung lượng với collection tương ứng

## Mục tiêu bài học

Máy chủ Linux thường dùng ổ đĩa block, phân vùng, LVM, filesystem như ext4/XFS và mount point. Khi triển khai hoặc mở rộng dung lượng, người vận hành cần thực hiện đúng thứ tự và xác nhận thiết bị đích trước khi ghi cấu trúc dữ liệu. Chọn nhầm ổ đĩa khi tạo partition hoặc filesystem có thể làm mất khả năng truy cập dữ liệu cũ.

Ansible có các module chuyên dụng trong những collection khác nhau:

- `community.general.parted` quản lý bảng phân vùng và partition.
- `community.general.lvg` quản lý LVM volume group và physical volume.
- `community.general.lvol` quản lý logical volume.
- `community.general.filesystem` tạo filesystem và hỗ trợ mở rộng một số loại.
- `ansible.posix.mount` quản lý mount đang hoạt động và cấu hình trong `/etc/fstab`.

Sau bài học, bạn có thể phân biệt các lớp storage, chọn collection/module phù hợp, viết playbook theo thứ tự kiểm tra thiết bị → phân vùng/LVM → filesystem → mount, theo dõi dung lượng và triển khai thay đổi có kiểm soát.

## 1. Phân biệt các lớp storage

Một luồng Linux phổ biến:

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
       | mkfs.xfs hoặc mkfs.ext4
       v
Filesystem: XFS / ext4
       |
       | mount
       v
Mount point: /srv/apps
```

Không phải hệ thống nào cũng cần đủ lớp này. Một disk có thể được dùng trực tiếp làm filesystem rồi mount. LVM hữu ích khi cần gộp dung lượng từ nhiều PV và cấp phát LV linh hoạt. NFS là filesystem mạng nên không cần tạo partition/LVM/filesystem cục bộ.

| Thành phần | Ý nghĩa | Module/công cụ |
| --- | --- | --- |
| Block device | Ổ đĩa hoặc thiết bị block | Facts, `lsblk` |
| Partition table/partition | Bảng phân vùng và vùng trên disk | `community.general.parted` |
| PV | Thiết bị được khởi tạo cho LVM | `community.general.lvg` |
| VG | Pool dung lượng từ một hay nhiều PV | `community.general.lvg` |
| LV | Thiết bị logic cấp từ VG | `community.general.lvol` |
| Filesystem | Cấu trúc lưu file như ext4/XFS | `community.general.filesystem` |
| Mount point | Thư mục gắn filesystem | `ansible.posix.mount` |

**Nguyên tắc:** xác định thiết bị và dữ liệu hiện có trước khi tạo partition, PV hoặc filesystem. Các thao tác này có thể ghi cấu trúc lên block device và khiến dữ liệu cũ không còn truy cập được.

## 2. Chọn collection và cài phụ thuộc

Các module storage trong bài không nằm trong `ansible-core` thuần. Cần cài collection trên đúng Python environment mà Ansible sử dụng:

| Collection | FQCN | Chức năng |
| --- | --- | --- |
| `community.general` | `community.general.parted` | Partition |
| `community.general` | `community.general.lvg` | PV/VG |
| `community.general` | `community.general.lvol` | Logical volume |
| `community.general` | `community.general.filesystem` | Filesystem |
| `ansible.posix` | `ansible.posix.mount` | Mount và fstab |

```bash
ansible --version
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
ansible-galaxy collection list
```

Trong dự án/CI, cố định phiên bản collection đã kiểm thử bằng tệp `requirements-collections.yml`:

```yaml
---
collections:
  - name: community.general
    version: "14.0.1"
  - name: ansible.posix
    version: "2.2.2"
```

Phiên bản trên là ví dụ tương ứng tài liệu tham khảo tại thời điểm biên soạn. Xác nhận tương thích với `ansible-core` và Python của dự án trước khi khóa phiên bản.

```bash
ansible-galaxy collection install -r requirements-collections.yml
ansible-doc community.general.parted
ansible-doc community.general.lvg
ansible-doc community.general.lvol
ansible-doc community.general.filesystem
ansible-doc ansible.posix.mount
```

Tra cứu module bằng `ansible-doc` để biết tùy chọn khả dụng trong phiên bản thực tế. Đặc biệt kiểm tra `remove_extra_pvs`, `resizefs` và các trạng thái của mount.

## 3. Kiểm kê trước khi thay đổi

Trước khi cấu hình, phải biết thiết bị nào mới, thiết bị nào đã mount, filesystem nào đang tồn tại và dung lượng còn lại. Các lệnh chỉ đọc phổ biến:

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
df -hT
sudo blkid
sudo pvs
sudo vgs
sudo lvs
```

Có thể gọi lệnh kiểm kê bằng Ansible trên một host đã được chọn:

```yaml
---
- name: Kiểm kê storage hiện tại
  hosts: linux_storage
  gather_facts: true

  tasks:
    - name: Liệt kê block devices
      ansible.builtin.command: lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
      register: block_devices
      changed_when: false

    - name: Hiển thị block devices
      ansible.builtin.debug:
        var: block_devices.stdout_lines

    - name: Xem filesystem đã mount
      ansible.builtin.command: df -hT
      register: filesystems
      changed_when: false

    - name: Hiển thị dung lượng
      ansible.builtin.debug:
        var: filesystems.stdout_lines
```

Đây là tác vụ chỉ đọc. Một số hệ điều hành tối giản có thể chưa cài đủ tiện ích. Output `blkid` và inventory storage có thể chứa metadata nội bộ; chỉ lưu/chia sẻ ở nơi được phép.

### Định danh ổ đĩa

Tên `/dev/sdb` có thể đổi sau reboot hoặc khi thứ tự thiết bị thay đổi. Nên dùng định danh ổn định như đường dẫn trong `/dev/disk/by-id/`, serial hoặc WWN khi nền tảng cung cấp.

Ví dụ biến đầu vào:

```yaml
storage_device: /dev/disk/by-id/wwn-0x5000example
expected_size_bytes: 107374182400
```

Đường dẫn WWN ở trên chỉ là placeholder. Thay bằng định danh đã kiểm tra trên host thật. Một chuỗi đường dẫn hợp lệ về cú pháp chưa chứng minh đó là disk đúng; hãy đối chiếu serial, kích thước, mount point, swap và trạng thái PV trước khi thay đổi.

## 4. Tạo partition bằng community.general.parted

Nếu disk trống đã được xác nhận và cần một phân vùng dữ liệu, có thể dùng:

```yaml
- name: Tạo GPT partition trên disk dữ liệu đã xác nhận
  community.general.parted:
    device: "{{ storage_device }}"
    label: gpt
    number: 1
    name: data
    part_start: 1MiB
    part_end: 100%
    state: present
```

Module yêu cầu tiện ích `parted` trên managed node. `label: gpt` chọn bảng phân vùng GPT; `number: 1` chọn phân vùng đầu tiên; `part_start`/`part_end` xác định vùng sử dụng.

Không áp dụng task này lên disk đang có dữ liệu nếu chưa có kế hoạch chuyển đổi/backup được phê duyệt. Tạo mới partition table có thể làm mất khả năng nhận diện cấu trúc dữ liệu hiện có. Việc thay đổi partition cũng có thể không thực hiện được nếu thiết bị đang được mount, dùng cho swap hoặc LVM.

Trước khi chạy, xác nhận:

1. Disk đúng bằng serial/WWN và kích thước.
2. Không phải disk hệ điều hành hoặc thiết bị đang được sử dụng.
3. Không có filesystem, PV, swap hoặc mount cần giữ lại.
4. Có backup và phương án khôi phục phù hợp.
5. Host được giới hạn đúng trong inventory và maintenance window.

## 5. Quản lý LVM với lvg và lvol

LVM có ba khái niệm chính: PV là thiết bị vật lý dành cho LVM; VG là pool dung lượng; LV là thiết bị logic được cấp phát từ VG.

Tạo hoặc quản lý VG:

```yaml
- name: Đảm bảo VG sử dụng tập PV mong muốn
  community.general.lvg:
    vg: vg_data
    pvs:
      - /dev/disk/by-id/wwn-0x5000example-part1
    state: present
```

**Chú ý:** khi VG đã tồn tại, danh sách `pvs` mô tả tập PV mong muốn. PV hiện có không được liệt kê có thể bị loại khỏi VG theo hành vi mặc định. Nếu mục tiêu chỉ là thêm PV mà giữ lại thiết bị cũ, dùng `remove_extra_pvs: false` nếu phiên bản collection hỗ trợ:

```yaml
- name: Bổ sung PV nhưng giữ các PV hiện có
  community.general.lvg:
    vg: vg_data
    pvs:
      - /dev/disk/by-id/wwn-0x5000example-part1
      - /dev/disk/by-id/wwn-0x5000example-part2
    remove_extra_pvs: false
    state: present
```

Đối chiếu kết quả với `pvs` và `vgs` trước/sau khi chạy. Không khai báo `pvs` thiếu phần tử rồi mong module tự hiểu rằng chỉ muốn thêm một thiết bị.

Tạo LV kích thước tuyệt đối:

```yaml
- name: Tạo LV dung lượng ứng dụng
  community.general.lvol:
    vg: vg_data
    lv: lv_apps
    size: 50g
    state: present
    shrink: false
```

Kích thước đích cố định giúp việc hội tụ dễ dự đoán. Cần tính dung lượng trống của VG trước. Các giá trị tương đối như `+10g` hoặc `+100%FREE` có semantics khác kích thước tuyệt đối; không nên dùng chúng như trạng thái đích ổn định khi muốn playbook idempotent.

Thu nhỏ LV có nguy cơ phá hỏng filesystem và dữ liệu. Không bật `shrink: true` nếu chưa có quy trình filesystem-specific, backup và thử nghiệm phục hồi.

## 6. Tạo filesystem bằng community.general.filesystem

Sau khi partition hoặc LV đã tồn tại, tạo filesystem:

```yaml
- name: Tạo XFS trên LV dữ liệu
  community.general.filesystem:
    fstype: xfs
    dev: /dev/vg_data/lv_apps
    state: present
```

Hoặc ext4:

```yaml
- name: Tạo ext4 trên partition dữ liệu
  community.general.filesystem:
    fstype: ext4
    dev: /dev/disk/by-id/wwn-0x5000example-part1
    state: present
```

Module cần các tiện ích tương ứng trên managed node, ví dụ `xfsprogs` cho XFS hoặc `e2fsprogs` cho ext filesystem. Hãy cài gói nền tảng trước và xác minh thiết bị đích.

### Tạo mới khác với mở rộng

Tạo filesystem trên thiết bị đang chứa dữ liệu có thể làm mất dữ liệu. Tham số `force: true` cho phép ghi đè filesystem signature hiện có; đây là thao tác phá hủy, không bật để vượt cảnh báo khi chưa có phê duyệt.

Đối với yêu cầu tăng dung lượng, module hỗ trợ `resizefs: true` cho một số filesystem như ext4, XFS và các loại khác theo phiên bản. Khả năng hỗ trợ khác nhau theo filesystem và hệ điều hành; XFS chỉ grow khi được mount theo yêu cầu công cụ. `community.general.lvol` cũng có tùy chọn `resizefs: true` khi resize LV cho tập filesystem được hỗ trợ. Kiểm tra tài liệu module trước khi chọn chuỗi resize.

## 7. Quản lý mount với ansible.posix.mount

Mount module có thể điều khiển trạng thái đang mount và cấu hình tự động trong `/etc/fstab`. Ví dụ mount filesystem đã được tạo bằng UUID thực:

```yaml
- name: Mount filesystem dữ liệu theo UUID
  ansible.posix.mount:
    path: /srv/apps
    src: UUID=11111111-2222-3333-4444-555555555555
    fstype: xfs
    opts: defaults
    state: mounted
```

UUID trong ví dụ là giả. Lấy UUID thật bằng `blkid` rồi đưa vào inventory/vars. Dùng UUID thường ổn định hơn đường dẫn `/dev/sdb1`.

| state | Hành vi |
| --- | --- |
| `mounted` | Mount ngay và cấu hình fstab; tạo mount point nếu cần |
| `present` | Chỉ ghi/cập nhật fstab, không yêu cầu mount ngay |
| `unmounted` | Unmount hiện tại, giữ entry fstab |
| `remounted` | Remount filesystem đã có cấu hình; luôn báo changed |
| `ephemeral` | Mount tạm thời, không sửa fstab; luôn báo changed |
| `absent_from_fstab` | Chỉ bỏ entry khỏi fstab, không unmount hoặc xóa thư mục |
| `absent` | Bỏ entry, unmount và xóa mount point theo hành vi module |

**Cẩn trọng với `absent`:** trạng thái này có tác động lớn hơn việc bỏ dòng fstab. Trước khi dùng phải xác nhận không có ứng dụng ghi dữ liệu, không có mount con và dữ liệu local bên dưới mount point cần giữ lại. Nếu chỉ muốn ngừng mount tạm thời, dùng `unmounted`; nếu chỉ bỏ cấu hình boot nhưng vẫn giữ mount hiện tại, dùng `absent_from_fstab`.

### Mount NFS

NFS là filesystem mạng, không cần tạo partition hoặc LV cục bộ:

```yaml
- name: Mount NFS share
  ansible.posix.mount:
    src: 192.0.2.50:/exports/app-data
    path: /srv/shared
    fstype: nfs
    opts: rw,sync,hard,_netdev
    state: mounted
```

Địa chỉ chỉ để minh họa. Managed node cần NFS client utilities, DNS, firewall và quyền truy cập export phù hợp. Với CIFS, không đưa mật khẩu dạng rõ vào options; dùng credentials file được bảo vệ và tùy chọn `opts_no_log` khi thích hợp.

## 8. Playbook mount có kiểm chứng sau cấu hình

Ví dụ sau giả định LV và filesystem đã tồn tại, UUID đã được xác minh. Playbook chỉ quản lý mount, không khởi tạo disk hoặc filesystem:

```yaml
---
- name: Mount filesystem dữ liệu đã chuẩn bị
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
    - name: Kiểm tra dữ liệu mount
      ansible.builtin.assert:
        that:
          - data_mount.path is match('^/srv/')
          - data_mount.uuid | length > 0
          - data_mount.fstype in ['xfs', 'ext4']

    - name: Đảm bảo mount point tồn tại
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

    - name: Xác minh mount sau cấu hình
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

    - name: Hiển thị mount đã xác minh
      ansible.builtin.debug:
        var: mounted_result.stdout
```

Thay UUID bằng giá trị thật trước khi chạy. Kiểm tra `/srv/apps` không chứa dữ liệu local quan trọng đang cần truy cập: mount lên một thư mục không rỗng sẽ che khuất nội dung bên dưới trong lúc mount hoạt động, dù dữ liệu đó chưa bị xóa khỏi filesystem gốc.

Nếu `findmnt` báo nguồn hoặc loại filesystem không đúng, dừng và điều tra thay vì tiếp tục cài ứng dụng.

## 9. Theo dõi dung lượng

Mount thành công không có nghĩa filesystem còn đủ dung lượng. `df -hT` cho biết dung lượng filesystem đang dùng; `vgs` cho biết dung lượng trống trong volume group. Hai số đo này thuộc hai lớp khác nhau.

Ví dụ kiểm tra filesystem:

```yaml
- name: Kiểm tra dung lượng filesystem
  hosts: linux_storage
  gather_facts: false

  vars:
    required_available_kib: 10485760

  tasks:
    - name: Đọc dung lượng còn trống
      ansible.builtin.command:
        argv:
          - df
          - --output=avail
          - --block-size=1K
          - /srv/apps
      register: disk_available
      changed_when: false

    - name: Xác nhận còn đủ dung lượng
      ansible.builtin.assert:
        that:
          - disk_available.rc == 0
          - disk_available.stdout_lines | length >= 2
          - disk_available.stdout_lines[-1] | trim | int >= required_available_kib
        fail_msg: Filesystem không đủ dung lượng theo ngưỡng yêu cầu
```

Ngưỡng 10 GiB chỉ minh họa; điều chỉnh theo dữ liệu, tốc độ tăng và dung lượng dự phòng. `df` phản ánh dung lượng filesystem khả dụng cho user thực thi, không phải dung lượng còn trống trong VG.

| Công cụ | Thông tin |
| --- | --- |
| `lsblk` | Cây block device và quan hệ partition |
| `pvs` | Physical volume |
| `vgs` | Dung lượng volume group, gồm phần còn trống |
| `lvs` | Logical volume và kích thước |
| `df -hT` | Dung lượng filesystem đã mount |
| `du -sh` | Dung lượng file/thư mục đang chiếm dụng |

## 10. Mở rộng dung lượng và giới hạn shrink

Khi cần tăng dung lượng, phải xác định lớp đang thiếu trước. Một chuỗi thường gặp:

1. Hạ tầng cấp thêm dung lượng cho virtual disk/block device.
2. Kernel nhận dung lượng mới; nếu dùng partition, mở rộng partition phù hợp.
3. PV được mở rộng để LVM nhận phần dung lượng mới.
4. LV được mở rộng trong VG.
5. Filesystem được grow theo công cụ/loại filesystem.
6. Kiểm tra lại bằng `df -hT` và kiểm tra ứng dụng.

Ví dụ đặt kích thước LV đích tuyệt đối:

```yaml
- name: Mở rộng LV tới 80 GiB theo kế hoạch
  community.general.lvol:
    vg: vg_data
    lv: lv_apps
    size: 80g
    shrink: false
    resizefs: true
```

Task này có thể thay đổi LV và filesystem thật. Chỉ sử dụng sau khi xác nhận VG đủ dung lượng, loại filesystem hỗ trợ resize và kích thước đích đã được duyệt. Đừng mặc định resize LV luôn làm filesystem tăng theo nếu thiếu cấu hình hoặc filesystem không hỗ trợ.

Shrink nguy hiểm hơn grow. Một số filesystem yêu cầu unmount và quy trình kiểm tra riêng; XFS không hỗ trợ thu nhỏ tại chỗ theo cách ext4 có thể làm. Không bật `shrink: true` trong playbook tổng quát. Cần backup, kiểm thử restore, kế hoạch maintenance và hiểu rõ giới hạn filesystem.

## 11. Idempotence và các bẫy thường gặp

| Cách khai báo | Điểm cần nhớ |
| --- | --- |
| `lvol size: 50g` | Kích thước đích tuyệt đối, dễ hội tụ |
| `lvol size: +10g` | Tăng thêm dung lượng theo kiểu tương đối; không phải trạng thái đích cố định |
| `lvol size: +100%FREE` | Dùng dung lượng trống còn lại; semantics không idempotent như giá trị tuyệt đối |
| `filesystem force: true` | Có thể ghi đè filesystem signature và phá dữ liệu |
| `mount state: mounted` | Đảm bảo đang mount và có cấu hình fstab |
| `mount state: ephemeral` | Mount tạm, luôn báo changed |
| `mount state: remounted` | Luôn báo changed khi remount |

Các lỗi vận hành điển hình:

- Disk path `/dev/sdb` thay đổi sau reboot hoặc thêm ổ; cần định danh bền vững.
- Danh sách `pvs` không đầy đủ có thể khiến PV ngoài danh sách bị tách khỏi VG; cân nhắc `remove_extra_pvs: false` khi chỉ bổ sung.
- `force: true` không phải cách sửa cảnh báo filesystem; cần điều tra signature hiện tại.
- Mount lên thư mục đã có nội dung sẽ che khuất dữ liệu local cho tới khi unmount.
- `absent` không đồng nghĩa chỉ xóa dòng fstab; chọn đúng state theo tác động mong muốn.
- UUID sai có thể mount nhầm filesystem; xác minh bằng `blkid` và `findmnt`.
- NFS/CIFS phụ thuộc mạng và client package; cấu hình boot phải xem xét network readiness.
- LV đã tăng nhưng filesystem chưa grow thì `df` vẫn hiển thị dung lượng cũ.

## 12. Quy trình triển khai an toàn nhiều máy

Storage có rủi ro dữ liệu cao hơn cấu hình ứng dụng thông thường. Quy trình đề xuất:

```text
1. Xác nhận host và disk identity trong inventory
2. Kiểm kê lsblk / blkid / pvs / vgs / lvs / df
3. Review partition, LVM và filesystem hiện tại
4. Xác nhận backup, maintenance window và phương án khôi phục
5. Chạy syntax-check, check mode nếu module hỗ trợ
6. Thực hiện trên một host lab/canary với disk đã xác nhận
7. Kiểm tra UUID, source, fstype, dung lượng và ứng dụng
8. Mở rộng theo lô, giám sát và dừng khi trạng thái lệch
```

Check mode có ích nhưng không mô phỏng đầy đủ mọi tác động của partition, LVM hoặc filesystem. Diff mode cũng không nhất thiết tạo diff hữu ích cho module storage. Không coi `--check` là bằng chứng rằng thao tác block device đã an toàn.

Tiền kiểm:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini storage.yml --syntax-check
ansible-playbook -i inventory.ini storage.yml --list-hosts
ansible-playbook -i inventory.ini storage.yml --check --limit storage01
```

Trước khi chạy thật, xác minh disk, hiện trạng dữ liệu và phê duyệt. Với nhiều host, dùng playbook có `serial` để chia lô và có bước kiểm tra sau từng lô. `--forks` điều chỉnh mức song song nhưng không thay thế rollout theo đợt và kiểm chứng.

## 13. Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không resolve được `community.general.filesystem` | Collection chưa cài hoặc sai Python environment | `ansible-galaxy collection list`, `ansible-doc` |
| `parted: command not found` | Managed node thiếu tiện ích parted | Cài gói theo hệ điều hành và kiểm tra phiên bản |
| Không thể sửa partition | Device đang mount, dùng cho swap hoặc LVM | Kiểm tra `lsblk`, `findmnt`, `swapon --show`, `pvs` |
| mkfs từ chối vì có signature | Thiết bị đang chứa filesystem/PV | Kiểm tra `blkid`; không bật force để vượt lỗi |
| VG không đủ extents | Dung lượng PV/VG chưa đủ | Kiểm tra `pvs`/`vgs` và kế hoạch cấp dung lượng |
| PV biến mất khỏi VG | Danh sách `pvs` đã loại PV ngoài danh sách | Kiểm tra `pvs`/`vgs`, `remove_extra_pvs` |
| Không mount sau reboot | State tạm, fstab sai hoặc network chưa sẵn sàng | `findmnt`, `/etc/fstab`, boot log |
| Mount nhầm nguồn | UUID/source sai hoặc inventory trỏ nhầm máy | Đối chiếu `blkid` và `findmnt` |
| `df` không tăng sau LV resize | Filesystem chưa grow hoặc không hỗ trợ | Kiểm tra `lvs`, `lsblk` và thao tác grow phù hợp |

Chuỗi kiểm tra chỉ đọc:

```bash
lsblk -f
blkid
pvs
vgs
lvs
findmnt /srv/apps
df -hT /srv/apps
```

Không chạy `pvremove`, `vgremove`, `lvremove`, `mkfs` hoặc lệnh xóa partition chỉ để thử khắc phục lỗi chưa rõ nguyên nhân. Xác định đúng lớp storage và thiết bị trước.

## 14. Bài thực hành

Bạn có một Linux VM lab với một virtual disk mới được cấp riêng và không chứa dữ liệu cần giữ. Chỉ tiến hành thay đổi block device khi disk đã được xác nhận và máy lab có thể khôi phục/xóa.

1. Dùng `lsblk` và `blkid` xác nhận thiết bị; ghi lại serial/WWN, kích thước và lý do chắc chắn đó là disk dữ liệu.
2. Tra cứu `ansible-doc` cho parted, lvg, lvol, filesystem và mount; xác định collection của từng module.
3. Vẽ luồng disk → partition → PV → VG → LV → filesystem → mount; giải thích trường hợp có thể bỏ lớp.
4. Viết playbook tạo partition/LVM có biến thiết bị rõ ràng và task tiền kiểm để xác nhận không có mount, swap hoặc PV ngoài dự kiến.
5. Tạo filesystem, mount bằng UUID và kiểm tra `findmnt`, `lsblk -f`, `df -hT`.
6. Chạy lại playbook và giải thích task nào `ok`/`changed`; so sánh kích thước tuyệt đối với `+100%FREE`.
7. Mô tả khi nào dùng `absent_from_fstab`, `unmounted` và `absent`; giải thích rủi ro của từng state.
8. Đề xuất cách mở rộng LV/filesystem, theo dõi dung lượng và vì sao shrink cần quy trình riêng.
9. Lập kế hoạch triển khai 20 host bằng canary, backup, `serial`, kiểm tra sau mỗi lô và điều kiện dừng.

**Tiêu chí hoàn thành:** bạn chọn đúng collection cho mỗi lớp storage, giải thích luồng block device tới mount point, hiểu khác biệt các state mount, xác minh dung lượng trước/sau thay đổi và xây dựng được playbook có kiểm tra thiết bị, quyền truy cập, backup cùng phương án khôi phục.

## Tài liệu tham khảo

- [Ansible — community.general.parted](https://docs.ansible.com/projects/ansible/latest/collections/community/general/parted_module.html): quản lý partition.
- [Ansible — community.general.lvg](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lvg_module.html): quản lý PV/VG và danh sách pvs.
- [Ansible — community.general.lvol](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lvol_module.html): logical volume, resize và giới hạn shrink.
- [Ansible — community.general.filesystem](https://docs.ansible.com/projects/ansible/latest/collections/community/general/filesystem_module.html): tạo filesystem và hỗ trợ resize.
- [Ansible — ansible.posix.mount](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/mount_module.html): mount point, fstab và state.
- [Ansible — Working with collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): cài đặt và sử dụng collection.
