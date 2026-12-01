# Cài đặt Ansible trong môi trường Python được cô lập

## Mục tiêu bài học

Khi dùng Ansible để quản lý cấu hình nhiều máy, môi trường trên **máy điều khiển** (control node) cần ổn định và có thể tái tạo. Bài học này hướng dẫn cài Ansible bằng `pip` bên trong **Python virtual environment (`venv`)**, kiểm tra bộ cài bằng một playbook chạy cục bộ và quản lý phiên bản để những người cùng dự án có thể sử dụng nhất quán.

Sau bài học, bạn có thể:

- Phân biệt Python và các gói Ansible trên máy điều khiển với Python trên máy được quản lý.
- Tạo, kích hoạt, xác minh và thoát môi trường `venv`; cài đúng gói `ansible-core` hoặc `ansible`.
- Kiểm tra Ansible bằng lệnh CLI và playbook, lưu phụ thuộc, nhận biết lỗi cài đặt thường gặp.

## 1. Vì sao cần cô lập môi trường Ansible?

Ansible là công cụ tự động hóa cấu hình hạ tầng. Người vận hành chạy lệnh `ansible` hoặc `ansible-playbook` trên **máy điều khiển**; Ansible kết nối tới máy đích qua SSH, WinRM hoặc cơ chế tương ứng rồi thực thi tác vụ. Bộ điều khiển sử dụng Python, các thư viện Python và các tệp cấu hình của dự án.

Nếu cài Ansible trực tiếp vào Python hệ thống, những dự án khác nhau có thể yêu cầu phiên bản `ansible-core`, Jinja2, PyYAML hoặc plugin khác nhau. Cập nhật gói cho dự án này có thể ảnh hưởng dự án kia. Một số bản phân phối Linux còn hạn chế `pip` ghi vào Python do hệ điều hành quản lý.

`venv` tạo thư mục chứa Python và khu vực cài gói riêng cho từng dự án. Ví dụ, `project-a/.venv` có thể dùng một phiên bản `ansible-core` khác với `project-b/.venv`, miễn là từng phiên bản tương thích với Python của môi trường đó.

| Thành phần | Đặt ở đâu? | Vai trò |
| --- | --- | --- |
| Python của máy điều khiển | Hệ điều hành hoặc bản Python do nhóm chọn | Dùng để tạo môi trường ảo |
| `.venv/` | Trong thư mục dự án (hoặc vị trí riêng do nhóm quy định) | Chứa Python và các gói cài bằng `pip` cho bộ điều khiển |
| Ansible CLI và `ansible-core` | Bên trong `.venv` đã kích hoạt | Đọc inventory, playbook; điều phối tác vụ |
| Inventory, playbook, `ansible.cfg` | Trong mã nguồn dự án | Mô tả máy đích, tác vụ và cấu hình chạy |
| Python trên máy Linux đích | Trên chính máy đích, khi module yêu cầu | Thực thi phần lớn module Python từ Ansible |

**Giới hạn cần nhớ:** `venv` cô lập các gói Python trên máy điều khiển; nó **không** tạo máy ảo hoặc container, không cô lập SSH, kết nối mạng, biến môi trường, file bí mật hay tự động cài Python trên máy đích. Các Ansible collections/roles cũng có đường dẫn cài đặt riêng, cần quản lý bổ sung nếu muốn dự án tái tạo đầy đủ.

## 2. Chuẩn bị máy điều khiển

Ví dụ thực hành bên dưới dùng **Bash trên Linux, macOS hoặc Windows Subsystem for Linux (WSL)**. Với Windows, nên chạy Ansible control node trong WSL hoặc một môi trường Linux phù hợp; đừng giả định các lệnh Bash hoạt động trực tiếp trong PowerShell.

Điều kiện cần:

1. Máy có Python 3, module `venv` và khả năng chạy `pip` trong môi trường ảo.
2. Phiên bản Python **được phiên bản Ansible định cài hỗ trợ**. Yêu cầu thay đổi giữa các phiên bản `ansible-core`, nên kiểm tra tài liệu hỗ trợ Python trước khi chốt phiên bản cho dự án.
3. Có quyền cài gói Python trong thư mục dự án và có kết nối tới kho gói được nhóm cho phép.

Kiểm tra Python:

```bash
python3 --version
python3 -m venv --help
```

Nếu Ubuntu/Debian báo thiếu `venv` hoặc `ensurepip`, hãy cài gói dành cho môi trường ảo bằng trình quản lý gói của hệ điều hành, chẳng hạn:

```bash
sudo apt-get update
sudo apt-get install -y python3-venv
```

Trên macOS, hãy dùng một bản Python 3 có hỗ trợ `venv` (ví dụ Python do Homebrew cung cấp). Tránh dùng `sudo pip install` hoặc ép `pip` sửa môi trường Python hệ thống.

## 3. Tạo môi trường ảo và cài Ansible

Trong một thư mục thực hành mới, chạy các lệnh sau:

```bash
mkdir ansible-lab
cd ansible-lab

# Tạo môi trường Python riêng cho dự án
python3 -m venv .venv

# Kích hoạt trong Bash hoặc Zsh
source .venv/bin/activate

# Xác minh python và pip đang thuộc môi trường vừa tạo
command -v python
python -c 'import sys; print(sys.executable)'
python -m pip --version

# Cài engine Ansible và công cụ dòng lệnh
python -m pip install --upgrade pip
python -m pip install ansible-core
```

Sau khi kích hoạt, `command -v python` thông thường trỏ tới `ansible-lab/.venv/bin/python`. Dùng cú pháp `python -m pip` giúp lệnh cài gói đi theo đúng Python đang hoạt động, tránh nhầm với `pip` nằm ngoài môi trường ảo.

### Chọn `ansible-core` hay `ansible`

| Gói cài qua `pip` | Bao gồm | Khi nào dùng |
| --- | --- | --- |
| `ansible-core` | Engine, CLI và các plugin/module lõi như `ansible.builtin` | Muốn quản lý rõ các collections bổ sung, phù hợp nhiều dự án tự động hóa hạ tầng |
| `ansible` | `ansible-core` cùng bộ sưu tập các Ansible community collections được đóng gói theo bản phát hành | Muốn có sẵn nhiều collections phổ biến để học hoặc dùng thử |

Nếu dự án yêu cầu gói cộng đồng đầy đủ, trên môi trường mới hãy dùng:

```bash
python -m pip install ansible
```

Trong bài thực hành này, **`ansible-core` là đủ** cho playbook kiểm tra. Không cần cài cả hai lệnh cài ở trên chỉ để hoàn thành bài học: gói `ansible` đã có `ansible-core` như một phụ thuộc. Khi chuyển sang dự án thật, nhóm nên thống nhất gói và phiên bản sẽ sử dụng.

### Xác minh Ansible đã được cài vào đúng môi trường

```bash
ansible --version
ansible-playbook --version
command -v ansible
python -m pip show ansible-core
python -m pip check
```

Quan sát thông tin đường dẫn chương trình, phiên bản Ansible và đường dẫn Python trong kết quả `ansible --version`. Chúng cần phù hợp với `.venv` hiện tại. Lệnh `python -m pip check` xác định các phụ thuộc Python có xung đột phiên bản đã khai báo hay không.

Nếu `ansible` vẫn trỏ tới bản cài toàn hệ thống, hãy kiểm tra bạn đã kích hoạt đúng môi trường và thứ tự `PATH`. Trên Bash, có thể chạy `type -a ansible` để thấy các bản thực thi đang được tìm thấy.

## 4. Chạy thử một playbook cục bộ

Tạo tệp `smoke.yml` ngay trong `ansible-lab` với nội dung:

```yaml
---
- name: Xác minh môi trường Ansible trên máy điều khiển
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Hiển thị Python đang chạy ansible-playbook
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Kiểm tra thực thi module Python ở localhost
      ansible.builtin.ping:
```

Thực thi:

```bash
ansible-playbook --syntax-check smoke.yml
ansible-playbook smoke.yml
```

Kết quả mong đợi:

- Kiểm tra cú pháp hoàn tất mà không báo lỗi.
- Biến `ansible_playbook_python` trỏ tới Python trong `.venv` đang dùng để chạy bộ điều khiển.
- Tác vụ `ansible.builtin.ping` trả về `pong` và play recap không có tác vụ thất bại.

`ansible.builtin.ping` **không phải ICMP ping** như lệnh mạng `ping` của hệ điều hành. Đây là module thử khả năng thực thi Ansible và sử dụng Python trong môi trường đích. Vì playbook dùng `hosts: localhost` với `connection: local`, bài thử không cần máy chủ từ xa hoặc khóa SSH.

> Nếu playbook chạy trên máy điều khiển thành công nhưng kết nối tới một máy Linux khác thất bại, hãy tách việc chẩn đoán: lỗi mạng/SSH, quyền đăng nhập hoặc Python trên máy đích không đồng nghĩa với lỗi cài đặt `venv` trên máy điều khiển.

## 5. Cố định phiên bản và tái tạo môi trường

Để các thành viên trong nhóm hoặc pipeline CI dùng các phiên bản phụ thuộc nhất quán, hãy lưu danh sách gói từ môi trường đã kiểm thử:

```bash
python -m pip freeze > requirements-controller.txt
python -m pip check
```

Tệp `requirements-controller.txt` chứa các gói Python cùng phiên bản đang cài, bao gồm cả phụ thuộc gián tiếp. Sau khi lấy lại mã nguồn trên máy khác, với phiên bản Python tương thích, tạo một `venv` mới và cài lại:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-controller.txt

ansible --version
python -m pip check
```

Đưa `requirements-controller.txt` vào hệ thống quản lý phiên bản. **Không commit thư mục `.venv/`**: nó có đường dẫn và các file thực thi phụ thuộc vào máy tạo ra. Thêm `.venv/` vào `.gitignore` của dự án.

Cần hiểu giới hạn tái tạo: `pip freeze` mô tả trạng thái các gói Python hiện tại; trên hệ điều hành, kiến trúc hoặc phiên bản Python khác, một số gói có thể không cài được hoặc hoạt động khác. Với môi trường sản xuất, nhóm cần kiểm tra khả năng tương thích, kiểm thử bản nâng cấp và duy trì cơ chế khóa phụ thuộc phù hợp.

### Collections và roles cần quản lý riêng

Các module trong `ansible.builtin` đi cùng `ansible-core`. Tuy nhiên, nhiều tác vụ hạ tầng cần collections bổ sung, chẳng hạn để cấu hình mạng, cloud hoặc một nền tảng quản trị. Những collections được cài bằng `ansible-galaxy` **không mặc nhiên nằm trong `.venv`**; chúng có đường dẫn tìm kiếm và cơ chế phiên bản riêng.

Với dự án thực tế, hãy khai báo collection cùng phiên bản đã được kiểm thử trong tệp requirements dành cho Ansible Galaxy, sau đó cài theo đường dẫn dự án. Ví dụ, nếu dự án có tệp `requirements-collections.yml` hợp lệ:

```bash
ansible-galaxy collection install -r requirements-collections.yml -p ./collections
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-galaxy collection list -p ./collections
```

Biến `ANSIBLE_COLLECTIONS_PATH` trong ví dụ này chỉ áp dụng cho phiên shell hiện tại; khi chạy CI, phải thiết lập lại qua cấu hình pipeline hoặc `ansible.cfg` phù hợp. Vai trò (roles) cũng có cơ chế cài đặt/đường dẫn riêng. Vì vậy, danh sách gói `pip` là một phần của khả năng tái tạo môi trường Ansible, chưa phải toàn bộ.

## 6. Sử dụng môi trường ảo trong công việc hằng ngày

Mỗi khi mở terminal mới để làm việc với dự án:

```bash
cd ansible-lab
source .venv/bin/activate

ansible --version
# Chạy lệnh Ansible của dự án tại đây

deactivate
```

`deactivate` chỉ thoát khỏi môi trường ảo trong terminal hiện tại, **không gỡ gói** và không xóa `.venv`.

Khi mở rộng từ bài thử cục bộ sang inventory và playbook thật, dùng quy trình kiểm tra trước khi thay đổi hạ tầng. Ví dụ, **sau khi dự án đã có** `inventory.ini` và `site.yml`:

```bash
ansible-inventory -i inventory.ini --list
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` mô phỏng thay đổi khi module hỗ trợ check mode; `--diff` cho biết khác biệt nếu module hỗ trợ. Hai tùy chọn này không bảo đảm mọi tác vụ đều mô phỏng hoàn toàn. Hãy xem kết quả và kiểm thử trong môi trường phù hợp trước khi áp dụng lên nhiều máy.

Không đưa mật khẩu, private key hoặc khóa Vault vào mã nguồn hay tệp `requirements`. Môi trường ảo không phải nơi lưu bí mật an toàn; hãy dùng Ansible Vault hoặc giải pháp quản lý bí mật được tổ chức phê duyệt.

## 7. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| `python3 -m venv .venv` báo thiếu `ensurepip` | Chưa cài thành phần `venv` của bản Python hệ thống | Cài gói `python3-venv` tương ứng rồi tạo lại môi trường |
| `pip` báo `externally-managed-environment` | Đang cài vào Python do hệ điều hành quản lý | Kích hoạt `.venv`, kiểm tra `python -m pip --version` rồi cài trong môi trường đó |
| `ansible: command not found` | Chưa kích hoạt môi trường hoặc chưa cài gói | Chạy `source .venv/bin/activate`, `python -m pip show ansible-core` và `command -v ansible` |
| Ansible chạy nhưng dùng Python ngoài `.venv` | Sai `PATH` hoặc dùng nhầm terminal | Kiểm tra `ansible --version`, `command -v python`, `command -v ansible`; mở terminal mới và kích hoạt lại |
| `pip install` báo gói/phiên bản không tương thích | Phiên bản Python không được bản Ansible chọn hỗ trợ, hoặc ràng buộc phụ thuộc xung đột | Chọn cặp Python–Ansible tương thích theo tài liệu chính thức, sau đó tạo `venv` mới và cài lại |
| Playbook chạy local được nhưng máy từ xa thất bại | SSH, quyền truy cập, mạng hoặc Python trên managed node | Kiểm tra inventory, kết nối và phiên bản Python **trên máy đích**; đừng chỉ sửa `venv` của controller |
| Không tìm thấy module thuộc collection bên ngoài | Chưa cài collection hoặc sai đường dẫn tìm kiếm | Kiểm tra `ansible-galaxy collection list`, tệp requirements của Galaxy và đường dẫn collections được cấu hình |

## 8. Bài thực hành tự kiểm tra

Hãy thực hiện lại bài trên một thư mục mới và tự trả lời:

1. Khi kích hoạt `.venv`, kết quả `command -v python` và phần Python trong `ansible --version` thay đổi thế nào?
2. Sau khi chạy `deactivate`, terminal còn tìm thấy lệnh `ansible` không? Vì sao kết quả phụ thuộc vào các bản cài bên ngoài `.venv`?
3. Một thành viên khác có thể tạo lại môi trường chỉ bằng `requirements-controller.txt` hay cần biết thêm phiên bản Python, các collections và cấu hình dự án?
4. Nếu `smoke.yml` thành công nhưng `ansible.builtin.ping` tới server Linux thất bại, nên kiểm tra những thành phần nào trước?

**Tiêu chí hoàn thành:** môi trường `.venv` hoạt động, `ansible --version` dùng Python dự kiến, `python -m pip check` không báo xung đột và `ansible-playbook smoke.yml` chạy thành công. Bạn cũng biết cách lưu phụ thuộc Python và phân biệt vấn đề ở máy điều khiển với vấn đề ở máy đích.

## Tài liệu tham khảo

- [Ansible — Installing Ansible](https://docs.ansible.com/ansible/latest/installation_guide/intro_installation.html): phương thức cài đặt và yêu cầu nền tảng.
- [Python — `venv`](https://docs.python.org/3/library/venv.html): cách tạo và sử dụng môi trường ảo.
- [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using.html): cài đặt và tìm kiếm collections.
