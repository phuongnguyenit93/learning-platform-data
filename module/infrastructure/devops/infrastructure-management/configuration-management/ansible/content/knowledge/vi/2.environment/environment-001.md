# Lựa chọn môi trường control node theo ma trận hỗ trợ

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

1. Phân biệt **control node** (nơi thực thi Ansible) với **managed node** (máy hoặc thiết bị được Ansible quản lý).
2. Đọc ma trận hỗ trợ để xác định một tổ hợp **hệ điều hành + Python + phiên bản `ansible-core`** có thể vận hành.
3. Chọn giữa Linux, macOS, WSL và **Execution Environment (EE)** theo mục đích học tập, phát triển, CI/CD hoặc production.
4. Kiểm tra bằng lệnh thực tế xem Ansible đang dùng Python nào, phiên bản nào và có thể chạy tác vụ cơ bản hay chưa.
5. Ghi lại quyết định lựa chọn môi trường dưới dạng có thể kiểm chứng, để đội ngũ triển khai inventory, playbook, roles, collections và Ansible Vault nhất quán về sau.

> **Mốc tham chiếu:** Ma trận phiên bản trong bài đối chiếu tài liệu Ansible chính thức tại **01/12/2026**. Lịch hỗ trợ và các phiên bản sẽ thay đổi; trước mỗi lần triển khai hoặc nâng cấp, cần kiểm tra [bảng phát hành và bảo trì của Ansible](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html) và hướng dẫn của các collections được dùng.

## 2. Tại sao phải chọn control node trước khi viết playbook?

Ansible là công cụ tự động hóa **agentless**: phần lớn thao tác điều phối diễn ra trên control node, từ đây Ansible gửi lệnh qua SSH, WinRM/PSRP hoặc connection plugin phù hợp tới các managed node. Một máy được quản lý thường **không cần cài Ansible**, nhưng vẫn phải đáp ứng các yêu cầu của module chạy trên máy đó.

```text
                  CONTROL NODE
    Hệ điều hành + Python + ansible-core
           + collections + thư viện
                    |
          inventory / playbook
                    |
         +----------+----------+
         |          |          |
        SSH       WinRM       API
         |          |          |
      Linux       Windows    Network/Cloud
        managed nodes / thiết bị / dịch vụ
```

**Hai loại yêu cầu không được nhầm lẫn:**

- **Control node Python**: phiên bản Python dùng để *chạy chính Ansible* và các plugin phụ thuộc phía điều khiển. Đây là trọng tâm của bài này.
- **Managed node Python/PowerShell**: runtime trên máy đích để module thực thi. Chẳng hạn máy Windows là managed node được hỗ trợ theo các quy tắc riêng, nhưng điều đó **không làm Windows native trở thành control node được hỗ trợ**.

Ví dụ, một máy Linux cài Python 3.11 có thể quản lý một máy Linux khác cài Python 3.13, nhưng **không thể mặc định** chạy mọi phiên bản `ansible-core`: phải đối chiếu riêng Python **phía điều khiển** với phiên bản core cần dùng.

### Các thành phần tạo nên một môi trường chạy Ansible

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Hệ điều hành control node | Ansible có thể chạy trên nền tảng này không? | Linux, macOS; không chạy Windows native |
| Python của control node | Core được chọn hỗ trợ dải phiên bản nào? | Python 3.13 cho `ansible-core` 2.22 |
| Gói Ansible | Cần runtime tối thiểu hay các collections tuyển chọn? | `ansible-core` hoặc gói cộng đồng `ansible` |
| Collections và thư viện | Plugin/module cần phiên bản core, Python SDK hay công cụ hệ thống nào? | Collection cloud cần SDK Python trên control node |
| Phương thức kết nối | Từ control node có đến được managed nodes không? | SSH, WinRM/PSRP, API, network plugin |
| Vòng đời vận hành | Có cần tái lập môi trường, cập nhật bản vá và chia sẻ giữa CI/team? | `venv` được quản lý phiên bản hoặc EE image |

**`ansible-core` khác với gói `ansible`:** `ansible-core` chứa runtime, ngôn ngữ playbook và các plugin/module built-in; gói cộng đồng `ansible` bổ sung nhiều collections. Hai gói có cách đánh số phiên bản khác nhau. Khi đọc ma trận Python, hãy lấy **phiên bản `ansible-core` thực tế** được cài, kể cả khi bạn cài gói `ansible`.

## 3. Ma trận nền tảng cho control node

Tài liệu cài đặt chính thức cho phép dùng phần lớn hệ điều hành dạng Unix có Python, gồm Linux, macOS, BSD và bản phân phối Linux chạy trong WSL. Tuy nhiên, tài liệu quản lý Windows nói rõ **WSL không được Ansible hỗ trợ cho hệ thống production**. Vì vậy phải phân biệt *chạy được về kỹ thuật* với *phù hợp để vận hành chính thức*.

| Nền tảng chạy Ansible | Tình trạng và điểm cần lưu ý | Quyết định thực tế |
| --- | --- | --- |
| **Linux native/VM** (Ubuntu, Debian, RHEL, Fedora, v.v.) | Phù hợp hướng dẫn control node; kiểm tra phiên bản Python, thư viện OS và vòng đời bản phân phối | **Ưu tiên** cho control node production, runner CI/CD hoặc VM vận hành |
| **macOS** | Là hệ Unix-like được nêu trong tài liệu; một số collections/SDK có yêu cầu hệ thống riêng | Phù hợp máy cá nhân để phát triển, thử nghiệm; rà soát nếu muốn chạy tác vụ định kỳ quan trọng |
| **Windows PowerShell/CMD native** | **Không được Ansible hỗ trợ làm control node** | Không chọn môi trường Python/Ansible native trên Windows để vận hành |
| **Windows + WSL (Linux distribution)** | Có thể cài và học Ansible trong môi trường Linux; tài liệu Windows **không hỗ trợ WSL cho production** | Dùng cho **học tập và phát triển**; chuyển job production sang Linux runner/VM hoặc EE phù hợp |
| **Linux container / Execution Environment (EE)** | EE đóng gói Python, `ansible-core`, collections và dependencies thành image; yêu cầu runtime container và cấu hình truy cập hợp lệ | Phù hợp **CI/CD, AWX/Automation Controller**, đội ngũ cần khả năng tái lập |
| **BSD/Unix-like khác** | Được đề cập như môi trường Unix-like có thể dùng; độ tương thích package/collection phụ thuộc bản phát hành và thư viện cụ thể | Chọn khi đã kiểm thử đầy đủ runtime và các plugin thiết yếu |

**Nhớ:** bảng này phân loại khả năng chạy *control node*, không phải danh sách các hệ điều hành Ansible có thể quản lý. Chẳng hạn Windows Server có thể là **managed node** qua WinRM/PSRP hoặc SSH dù Windows native không được hỗ trợ làm control node.

### Lưu ý khi dùng Windows cho việc học

Nếu người học sử dụng Windows 11, có thể chạy Linux trong WSL 2 và thực hiện lệnh Ansible **bên trong shell Linux**. Nên đặt dự án trong hệ thống tệp Linux, ví dụ `~/ansible-lab`, để tránh các khác biệt về quyền và hiệu năng khi làm việc từ mount Windows. Đây là khuyến nghị tổ chức môi trường thực hành, **không phải cam kết hỗ trợ WSL cho production**.

Nếu cần máy tự động hóa vận hành liên tục, hãy dùng Linux VM/server, Linux CI runner hoặc EE; quản lý kết nối, credentials và lịch chạy theo nền tảng đó.

## 4. Ma trận hỗ trợ Python theo phiên bản `ansible-core`

Từ `ansible-core` 2.12, một nhánh core thường hỗ trợ **ba phiên bản Python mới nhất tại thời điểm phát hành** trên control node. Quy tắc đó không có nghĩa mọi bản Python 3 đều chạy được với bản core mới.

Bảng sau trích các dải **Python trên control node** và mốc vòng đời theo ma trận chính thức tại 01/12/2026:

| `ansible-core` | Python của control node | Trạng thái vòng đời tại 01/12/2026 | Gợi ý khi chọn |
| --- | --- | --- | --- |
| **2.22** | **3.13–3.15** | Phát hành 11/2026; dự kiến EOL 05/2028 | Ưu tiên cân nhắc cho dự án mới nếu collections hỗ trợ |
| **2.21** | **3.12–3.14** | Phát hành 05/2026; dự kiến EOL 11/2027 | Phù hợp nếu đang dùng Python 3.12 hoặc collection mới chỉ xác minh trên 2.21 |
| **2.20** | **3.12–3.14** | Đã sang giai đoạn sửa lỗi bảo mật từ 11/2026; dự kiến EOL 05/2027 | Chỉ duy trì có kiểm soát khi cần tương thích |
| **2.19** | **3.11–3.13** | EOL 11/2026 | Không chọn cho triển khai mới; lập kế hoạch nâng cấp |

**Cách đọc bảng:** giao điểm giữa phiên bản core và Python phải nằm trong ô hỗ trợ. Ví dụ:

- **Python 3.13 + core 2.22** → thuộc dải hỗ trợ của control node.
- **Python 3.12 + core 2.22** → **ngoài** dải hỗ trợ; chuyển lên Python 3.13+ hoặc chọn nhánh core còn hỗ trợ 3.12 sau khi kiểm tra dependencies.
- **Python 3.11 + core 2.21** → **ngoài** dải hỗ trợ; không giải quyết bằng việc ép `pip` cài đặt.
- **Python 3.13 + core 2.21** → nằm trong dải hỗ trợ; vẫn phải kiểm tra collections và SDK.

Vòng đời có nhiều giai đoạn bảo trì: từ sửa lỗi thông thường đến các bản sửa lỗi nghiêm trọng/bảo mật, sau đó EOL. **Có thể cài được** không đồng nghĩa nhánh đó còn nhận bản vá. Những ngày dự kiến có thể được điều chỉnh trong tương lai.

Ma trận hỗ trợ **target node** là một bảng riêng: ví dụ core 2.22 hỗ trợ Python **3.9–3.15 trên target**; không được lấy dải đó để suy ra control node có thể chạy Python 3.9. Tương tự, PowerShell được liệt kê trong bảng target nói về **managed node Windows**, không phải Windows control node.

## 5. Lựa chọn bằng quy trình kiểm chứng

Bắt đầu từ yêu cầu vận hành, sau đó lọc các lựa chọn qua từng lớp tương thích. Bất kỳ bước nào không đạt cũng phải thay đổi lựa chọn hoặc khắc phục trước khi sử dụng thực tế.

```mermaid
flowchart TD
    A["Xác định môi trường: học tập, dev, CI hay production"] --> B{"Có chạy Ansible trên Windows native?"}
    B -->|Có| C["Chọn Linux VM/runner hoặc môi trường Linux phù hợp"]
    B -->|Không| D["Chọn Linux, macOS hay EE"]
    C --> E["Chốt phiên bản ansible-core có vòng đời phù hợp"]
    D --> E
    E --> F{"Python control node nằm trong dải hỗ trợ?"}
    F -->|Không| G["Đổi Python hoặc nhánh core được hỗ trợ"]
    G --> F
    F -->|Có| H{"Collections và thư viện tương thích?"}
    H -->|Không| I["Điều chỉnh collection, SDK hoặc chọn nhánh core"]
    I --> H
    H -->|Có| J{"Kết nối và kiểm tra thực tế thành công?"}
    J -->|Không| K["Sửa quyền, mạng, cấu hình và dependencies"]
    K --> J
    J -->|Có| L["Ghi lại phiên bản; dùng môi trường đã kiểm chứng"]
```

### Năm câu hỏi ra quyết định

1. **Ai chạy Ansible, ở đâu?** Máy của lập trình viên, runner CI, bastion/VM quản trị hay AWX? Control node phải có khả năng kết nối các mạng và tài nguyên cần quản lý.
2. **Yêu cầu hỗ trợ thế nào?** Đây là bài lab ngắn hạn hay hệ thống production nhiều năm? Hãy chọn nhánh core còn được bảo trì và tính thời điểm nâng cấp.
3. **Runtime Python thực sự là gì?** Kiểm tra interpreter được Ansible sử dụng, không chỉ phiên bản `python` đầu tiên trên PATH.
4. **Có những phụ thuộc riêng nào?** Kiểm tra `requires_ansible` trong metadata collection, Python SDK dùng bởi plugin, thư viện hệ thống, kiến trúc CPU và yêu cầu của plugin kết nối.
5. **Có thể tái lập và kiểm tra không?** Có bản kê phiên bản, cấu hình execution environment/venv, smoke test, quyền truy cập và quy trình nâng cấp hay chưa?

**Phân biệt hai kiểu tương thích:** một nền tảng có thể *đạt ma trận core/Python* nhưng vẫn *không chạy được playbook cụ thể* nếu thiếu collection, SDK, quyền SSH/WinRM hoặc API. Ma trận là điều kiện cần; kiểm thử kịch bản thật là điều kiện tiếp theo.

### Ví dụ lựa chọn cho từng bối cảnh

| Bối cảnh | Môi trường nên chọn | Lý do và bước xác minh |
| --- | --- | --- |
| Người học dùng Windows 11 | WSL 2 với bản phân phối Linux và Python tương thích | Phù hợp lab; chạy lệnh bên trong Linux, không dùng làm job production |
| Nhóm phát triển dùng macOS và Linux | Mỗi người dùng `venv` riêng, cùng nhánh core và collections đã khóa phiên bản | Hạn chế khác biệt môi trường; chạy smoke test trên cả hai hệ |
| Pipeline cấu hình nhiều máy Linux | Linux runner/VM với Python tương thích, hoặc EE image cố định | Chạy theo lịch và có thể audit; xác minh quyền truy cập SSH và chính sách cập nhật |
| AWX cần chia sẻ môi trường giữa các job | Execution Environment xây từ `ansible-builder`, gắn image được kiểm duyệt với job | Gom Python/core/collections/SDK vào một runtime có thể tái lập |
| Máy control hiện chỉ có Python 3.12, muốn core 2.22 | Cài thêm Python 3.13+ tương thích và thử trong `venv`/EE; nếu chưa thể nâng, cân nhắc core 2.21 và vòng đời của nó | Python 3.12 không thuộc dải control node của core 2.22 |

## 6. Thực hành: tạo và kiểm chứng một control node

**Giả định:** đang ở **Linux hoặc macOS** (hoặc shell Linux của WSL cho mục đích học tập), có Python **3.13**, `venv`, `pip` và quyền tạo thư mục. Đây là ví dụ minh họa với nhánh core 2.22; nếu bộ Python/core của bạn khác, hãy chọn lại từ ma trận trước khi chạy.

### Bước 1: xác nhận hệ điều hành và Python

```bash
uname -s
python3.13 --version
command -v python3.13
```

Kỳ vọng: máy trả về một hệ Unix-like và Python 3.13.x. Nếu `python3.13` không tồn tại, cài bản Python tương thích bằng cơ chế quản lý gói phù hợp hệ điều hành; **không tự gán** `python3` hiện có là 3.13.

### Bước 2: cô lập runtime theo dự án

```bash
mkdir -p ~/ansible-lab
cd ~/ansible-lab

python3.13 -m venv .venv
source .venv/bin/activate

python --version
python -m pip install --upgrade pip
python -m pip install 'ansible-core>=2.22,<2.23'
```

`venv` giúp tách dependencies của bài tập khỏi Python hệ thống. Ràng buộc `>=2.22,<2.23` giữ phiên bản trong cùng nhánh core, nhưng **không khóa patch version tuyệt đối**; production nên khóa chính xác phiên bản đã thử nghiệm, dependencies/collections và nguồn image hoặc artifact triển khai.

Nếu nhu cầu có nhiều collections thông dụng, có thể dùng gói `ansible` cộng đồng và đối chiếu **phiên bản `ansible-core` mà gói đó kéo theo**, thay vì giả định số phiên bản của hai gói là một.

### Bước 3: xác minh interpreter và cấu hình Ansible

```bash
ansible --version
ansible-playbook --version
ansible-config dump --only-changed
```

Trong đầu ra `ansible --version`, tìm:

- `ansible [core 2.22.x]`: phiên bản core thực tế.
- `python version = 3.13.x` và `python executable` trỏ vào `.venv` mong muốn.
- `config file`, `module search path` và `collection location` để biết Ansible đang đọc tài nguyên nào.

Lệnh `ansible-config dump --only-changed` giúp nhận diện các giá trị cấu hình đã bị thay đổi so với mặc định. Nếu interpreter hoặc vị trí collections không như dự kiến, hãy sửa môi trường trước khi chạy lên máy thật.

### Bước 4: chạy smoke test không tác động máy từ xa

```bash
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

Kết quả kỳ vọng gồm `SUCCESS` và `"ping": "pong"`. Đây là module `ping` của Ansible để thử Python và khả năng thực thi module, **không phải ICMP ping**. `-c local` giúp chạy ngay trên control node, không cần đăng nhập SSH vào máy khác.

Smoke test này chỉ chứng minh runtime local tối thiểu hoạt động; **chưa chứng minh** kết nối đến managed nodes, collection bên ngoài hay quyền thay đổi hệ thống đã hợp lệ. Trước khi áp dụng playbook thật, cần kiểm tra inventory, kết nối, quyền và chế độ chạy thử tương ứng.

### Bước 5: ghi dấu cấu hình có thể tái lập

Ví dụ một bản ghi môi trường lưu trong tài liệu dự án:

```yaml
control_node:
  runtime: linux_vm
  purpose: ci
  os: "Ubuntu LTS (ghi rõ phiên bản thực tế)"
  python: "3.13.x (ghi bản patch thực tế)"
  ansible_core: "2.22.x (ghi bản patch thực tế)"
  dependencies: "requirements/lock hoặc EE image digest"
  connection_types: ["ssh"]
  checks:
    core_python_matrix: passed
    collection_compatibility: passed
    local_smoke_test: passed
    remote_connectivity: pending
  reviewed_at: "2026-12-01"
```

Các giá trị dạng `x` và chuỗi mô tả ở đây là **chỗ cần điền kết quả thực đo**, không phải hồ sơ tự động phát sinh từ lệnh. Với EE, thay thông tin `venv` bằng tên image **và digest** đã kiểm thử; bảo đảm image mang đúng Python/core/collections/SDK.

## 7. Khi nào chọn Execution Environment?

Một **Execution Environment (EE)** là image container đóng gói runtime Ansible. Nó giúp tránh tình trạng laptop dùng một bộ thư viện trong khi CI hoặc AWX chạy bộ khác. Theo tài liệu Ansible Builder, EE có thể cung cấp Python, `ansible-core`, collections, Python SDK và các gói hệ thống cần thiết.

Mô hình triển khai:

```text
Code playbook + requirements / định nghĩa EE
                    |
             ansible-builder
                    |
        Image chứa Python + core
          + collections + SDK
                    |
       CI / ansible-navigator / AWX
                    |
          kết nối managed nodes
```

Nên chọn EE khi nhiều runner cùng chạy playbook, có các dependencies hệ thống phức tạp, hoặc phải duy trì môi trường ổn định giữa dev/test/prod. Một EE không tự bảo đảm mọi thứ tương thích: vẫn phải chọn **base image có Python đúng dải**, xác minh version core/collection, kết nối và secrets đưa vào lúc chạy. Tránh đưa khóa riêng SSH hay mật khẩu Vault vào image.

**Điểm cần hiểu về dependencies:** các plugin và tác vụ thực thi ở phía controller (ví dụ lookup, inventory plugin, kết nối API, tác vụ `delegate_to: localhost`) cần thư viện ngay trong EE/control node. Module được chuyển sang managed node có thể cần thư viện *trên chính managed node*. Việc đặt SDK đúng nơi quyết định khả năng chạy thành công.

## 8. Những lỗi lựa chọn thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách giải quyết |
| --- | --- | --- |
| Cài `ansible-core` mới rồi gặp lỗi Python | Python control node nằm ngoài dải hỗ trợ | Kiểm tra `ansible --version`; dùng Python tương thích trong `venv`/EE |
| Lệnh `python --version` đúng nhưng Ansible dùng Python khác | PATH, `pipx`, `venv` hoặc shell đang trỏ đến executable khác | So sánh `command -v ansible` và `ansible --version`; cố định runtime |
| Playbook chạy trên laptop nhưng lỗi ở CI | Core/collection/SDK/OS khác nhau | Đồng bộ phiên bản và phụ thuộc; cân nhắc EE image cố định |
| Windows làm managed node được nhưng chạy `ansible-playbook` trong PowerShell lỗi | Nhầm vai trò managed node với control node | Chuyển control node sang Linux/macOS hoặc môi trường Linux phù hợp |
| WSL hoạt động ở máy cá nhân nên đưa thẳng vào production | Nhầm khả năng chạy lab với hỗ trợ production | Chuyển job production sang Linux VM/runner hoặc EE |
| Module cloud/API không tìm thấy Python SDK | Dependency cần trên control node hoặc EE, không có ở đúng runtime | Đọc docs collection/plugin và cài SDK đúng môi trường |
| `ansible.builtin.ping` local thành công nhưng tác vụ remote thất bại | Smoke test local không kiểm tra mạng, SSH, WinRM, credentials hoặc quyền | Thử kết nối đến máy đích và xác minh quyền bằng tác vụ an toàn |
| Dùng nhánh core đã EOL vì “vẫn cài được” | Không xét vòng đời và nguồn bản vá | Lập kế hoạch nâng core/Python/collections, thử nghiệm trước nâng cấp |

## 9. Bài tập vận dụng: chọn control node có căn cứ

Với mỗi tình huống sau, hãy chỉ ra **nền tảng**, **Python control node**, **nhánh core**, **cách kiểm chứng** và **rủi ro cần giải quyết**.

**Tình huống A.** Một học viên có Windows 11 và muốn viết inventory, chạy playbook cấu hình một máy Linux thử nghiệm. Học viên đang cân nhắc chạy Ansible trực tiếp trong PowerShell.

**Gợi ý đáp án:** chọn Linux trong WSL 2 cho lab; dùng Python 3.13 + core 2.22 như ví dụ thực hành, kiểm tra interpreter và `ansible.builtin.ping` local, rồi xác minh SSH đến máy thử nghiệm. Tránh Windows native làm control node. Nếu chuyển sang hệ thống production, dùng Linux runner/VM hoặc EE.

**Tình huống B.** Một máy CI hiện có Python 3.12. Nhóm định cài core 2.22 vì đây là nhánh mới nhất trong ma trận tháng 12/2026.

**Gợi ý đáp án:** tổ hợp **không đạt ma trận** vì core 2.22 cần Python 3.13–3.15 trên control node. Nên bổ sung Python tương thích trong `venv`/EE và chạy lại kiểm thử; nếu phải giữ 3.12 tạm thời, đánh giá core 2.21 cùng vòng đời và compatibility của collections trước khi phê duyệt.

**Tình huống C.** Một đội có macOS cho lập trình viên, Linux cho CI và AWX để chạy job định kỳ. Plugin cloud cần thư viện Python riêng, hiện môi trường hay lệch phiên bản.

**Gợi ý đáp án:** chuẩn hóa một EE image có Python/core/collections/SDK tương thích, dùng image đã kiểm tra trong CI/AWX và, khi phù hợp, cả môi trường phát triển. Khóa phiên bản, xem xét yêu cầu hệ điều hành/kiến trúc CPU, thử API access và quản lý credentials ngoài image.

### Tiêu chí tự đánh giá

Một quyết định chọn control node được xem là **có cơ sở** khi bạn trả lời được đủ bốn câu hỏi:

- Có chứng cứ từ **ma trận chính thức** rằng Python control node nằm trong dải của core đã chọn không?
- Nền tảng chạy thực tế có phù hợp với **mục đích lab hay production** không?
- Các **collections, SDK, connection plugins** và đường kết nối có được kiểm tra không?
- Người khác có thể **tái tạo môi trường và chạy lại smoke test** từ thông tin bạn ghi lại không?

## 10. Tài liệu đối chiếu chính thức

1. [Ansible – Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): bảng phiên bản `ansible-core`, dải Python cho control/target node và vòng đời bảo trì.
2. [Ansible – Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html): yêu cầu của control/managed node, khác biệt giữa `ansible` và `ansible-core`, các cách cài đặt.
3. [Ansible – Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): Windows làm managed node, hạn chế của Windows native và WSL khi chạy control node.
4. [Ansible – Getting started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/index.html): EE hoạt động như control node đóng gói.
5. [Ansible Builder – Introduction](https://docs.ansible.com/projects/builder/en/stable/): xây dựng EE với Python, Ansible, collections và dependencies.

**Kết luận thực hành:** trước khi tự động hóa cấu hình hạ tầng, hãy chọn một control node được hỗ trợ theo **nền tảng + phiên bản Python + nhánh core**, xác minh đủ dependencies và kết nối, rồi ghi lại môi trường đã kiểm chứng để đội ngũ có thể tái sử dụng an toàn.
