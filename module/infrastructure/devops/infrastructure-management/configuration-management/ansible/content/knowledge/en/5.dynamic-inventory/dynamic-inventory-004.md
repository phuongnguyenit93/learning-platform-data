# Xác thực tới nguồn inventory động bằng quyền chỉ đọc cần thiết

Trong hạ tầng có máy ảo và container thường xuyên được tạo, xóa hoặc đổi địa chỉ, **dynamic inventory** giúp Ansible truy vấn một nguồn dữ liệu như AWS, Azure, Google Cloud, VMware hoặc CMDB để lấy danh sách máy và nhóm trước khi chạy playbook. Để làm việc đó, tiến trình Ansible cần một danh tính có quyền truy cập API của nguồn inventory.

Một sai lầm dễ gặp là cấp cho tài khoản truy vấn inventory quyền quản trị toàn bộ hạ tầng vì cho rằng Ansible cuối cùng sẽ cần thay đổi máy chủ. Hai loại quyền này phục vụ **hai giai đoạn khác nhau**: quyền API đọc danh sách tài nguyên và quyền kết nối/thực thi tác vụ trên các máy đã được chọn. Khi chỉ cần lấy danh sách host, danh tính truy vấn inventory nên có **quyền đọc tối thiểu**; quyền thay đổi hạ tầng phải được cấp riêng cho những thao tác thực sự cần đến nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao dynamic inventory cần xác thực tới API nguồn và phân biệt danh tính API với tài khoản SSH hoặc `become`.
- Xác định những thao tác đọc cần thiết để truy vấn host, nhãn, nhóm và địa chỉ kết nối; loại bỏ quyền tạo, sửa, xóa tài nguyên không liên quan.
- Chọn phương thức cấp danh tính phù hợp: role/managed identity/workload identity, token ngắn hạn hoặc profile được bảo vệ.
- Cấu hình ví dụ inventory động với `amazon.aws.aws_ec2` mà không đưa khóa bí mật vào file inventory.
- Kiểm tra danh tính đang sử dụng, phạm vi dữ liệu trả về và lỗi xác thực hoặc phân quyền trước khi chạy playbook.
- Nhận biết giới hạn của bộ lọc inventory: lọc host **không đồng nghĩa** với giới hạn quyền đọc tại phía API.

## 1. Những danh tính nào tham gia quá trình dùng dynamic inventory?

Hãy xét một công việc cập nhật cấu hình cho các máy EC2 có nhãn `Environment=lab`. Trước khi kết nối SSH, plugin dynamic inventory cần gọi API EC2 để truy vấn danh sách instance. Đây là bước **khám phá tài nguyên**.

```text
Máy điều khiển / CI runner
  |
  | (1) Danh tính API: role/service identity có quyền đọc
  v
AWS EC2 / Azure / CMDB / nền tảng quản lý hạ tầng
  |
  | (2) Trả về metadata: instance ID, IP/DNS, tags, group...
  v
Inventory do Ansible dựng trong bộ nhớ
  |
  | (3) hosts: ... và --limit chọn tập máy mục tiêu
  v
Máy được quản lý
  |
  | (4) Kết nối SSH/WinRM bằng tài khoản máy đích
  | (5) Tùy tác vụ, become đổi sang tài khoản thực thi
  v
Module/role chạy để kiểm tra hoặc thay đổi cấu hình
```

| Vai trò | Danh tính dùng làm gì? | Ví dụ | Phạm vi quyền |
| --- | --- | --- | --- |
| **Danh tính truy vấn inventory** | Đọc danh sách máy, địa chỉ, nhãn và thông tin phân nhóm từ API nguồn. | IAM role `ansible-inventory-reader` | Các hành động `List`/`Describe`/`Get` thật sự cần thiết trên nguồn dữ liệu được phép. |
| **Tài khoản kết nối** | Đăng nhập vào máy nằm trong inventory. | `ansible_user=deploy`, SSH key | Quyền đăng nhập máy đích. |
| **Tài khoản thực thi tác vụ** | Chạy module dưới danh tính thường hoặc đặc quyền. | `become: true`, `become_user: root` | Quyền trên hệ điều hành của máy đích. |

Một IAM role chỉ có `ec2:DescribeInstances` có thể đủ cho phần khám phá đơn giản nhưng **không tự cấp quyền SSH hoặc sudo**. Ngược lại, một SSH key của tài khoản `deploy` cũng **không cho phép** truy vấn API EC2 nếu chưa có danh tính API hợp lệ.

Điểm quan trọng trong bảo mật Ansible là tách ba nhóm quyền này theo nhiệm vụ. Ví dụ một pipeline có thể đọc EC2 bằng role chỉ đọc, sau đó dùng một cơ chế xác thực máy đích được kiểm soát độc lập để chạy playbook. Một công việc chỉ kiểm tra inventory thậm chí không cần quyền kết nối máy đích.

## 2. Thiết kế quyền đọc tối thiểu cho nguồn inventory

*Least privilege* nghĩa là danh tính chỉ có những quyền cần để hoàn thành công việc đã giao, trong phạm vi tài nguyên, dự án hoặc tài khoản phù hợp và trong thời gian cần thiết. Với inventory động, bắt đầu bằng các câu hỏi sau:

1. Plugin phải gọi **những API nào** để tìm máy, xác định trạng thái, vùng và nhãn?
2. Cần truy vấn **tài khoản, subscription, project, region hoặc nhóm tài nguyên nào**?
3. Có bắt buộc đọc thêm thông tin DNS, hệ thống quản lý cấu hình hoặc metadata từ dịch vụ khác không?
4. Plugin được chạy **bởi ai, từ môi trường nào và trong bao lâu**?
5. Có thể tách danh tính chỉ đọc inventory khỏi danh tính triển khai có quyền thay đổi hạ tầng không?

### 2.1. Phân loại các quyền

| Loại quyền/API | Ví dụ công việc | Có cần cho truy vấn inventory cơ bản? |
| --- | --- | --- |
| `List` / `Describe` / `Get` | Liệt kê instance, đọc IP, nhãn, trạng thái. | Thường có, tùy plugin và nguồn. |
| Đọc thêm dịch vụ phụ | Truy vấn bản ghi DNS, metadata SSM, thông tin network. | Chỉ khi bật chức năng thực sự sử dụng những nguồn đó. |
| `Create` / `Run` / `Update` / `Modify` | Tạo máy, đổi tag hoặc sửa cấu hình tài nguyên cloud. | **Không** cần cho bước chỉ đọc inventory. |
| `Delete` / `Terminate` / `Stop` | Xóa, dừng hoặc hủy máy. | **Không** cần cho bước chỉ đọc inventory. |
| Quản lý IAM/role hoặc cấp quyền | Tạo hoặc thay đổi chính sách quyền truy cập. | **Không** cần cho bước chỉ đọc inventory. |

**Không đồng nhất “chỉ đọc” với “an toàn tuyệt đối”.** API đọc có thể trả về IP nội bộ, tên máy, nhãn mô tả ứng dụng, kiến trúc mạng hoặc metadata nhạy cảm. Tài khoản đọc toàn bộ tổ chức có thể tiết lộ nhiều thông tin hơn yêu cầu dù không thể tạo hay xóa tài nguyên.

### 2.2. Giới hạn phạm vi tại hệ thống cấp quyền

Ưu tiên giới hạn theo account/subscription/project, region, resource group, tổ chức hoặc điều kiện IAM/RBAC mà nhà cung cấp hỗ trợ. Quyền truy cập **tại API** mới quyết định một danh tính có thể đọc tài nguyên nào.

Ví dụ, cấu hình plugin có `filters: tag:Environment: lab` chỉ yêu cầu inventory trả về các máy khớp nhãn. Bộ lọc này **không nhất thiết ngăn** cùng danh tính API gọi một câu truy vấn khác để xem máy production. Vì thế, không coi filter trong inventory là biện pháp thay thế IAM/RBAC.

Một số API liệt kê, như nhiều hành động `ec2:Describe*` của AWS, **không hỗ trợ giới hạn quyền theo ARN từng instance**. Khi buộc phải dùng `Resource: "*"` cho những hành động đó, cần xem xét thêm ranh giới account, điều kiện region nếu áp dụng được, chính sách tổ chức, danh tính riêng cho từng môi trường và hạn chế người có thể sử dụng credential. Ký tự `*` trong policy đọc không cấp quyền ghi, nhưng vẫn có thể cho phép đọc phạm vi rất rộng.

### 2.3. Tránh quyền quá rộng để “cho chạy được”

Khi plugin báo `AccessDenied`, đừng lập tức cấp `AdministratorAccess`, `ec2:*` hay quyền quản trị tương đương. Hãy xác định API cụ thể bị từ chối và so sánh với chức năng plugin đang bật. Nếu chức năng đó không cần thiết, có thể tắt thay vì mở rộng quyền. Nếu thật sự cần, bổ sung **chỉ hành động đọc còn thiếu**, kiểm tra nguồn tài nguyên và giới hạn thời gian sử dụng.

Tương tự, một chính sách có tên “ReadOnlyAccess” của nhà cung cấp có thể cấp quyền xem **nhiều dịch vụ hơn** nhu cầu của inventory. Hãy ưu tiên chính sách được thu hẹp theo API và phạm vi truy vấn thực tế.

## 3. Chọn phương thức xác thực không làm lộ bí mật

Plugin inventory thường chạy trên **máy điều khiển** hoặc trong **execution environment/CI runner**. Danh tính được nạp từ môi trường thực thi đó, không phải từ các host chưa được khám phá.

| Cách xác thực | Trường hợp phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| Role/instance profile/managed identity | Runner hoặc máy điều khiển chạy trong nền tảng cloud. | Gắn đúng role chỉ đọc; giới hạn trust policy và phạm vi sử dụng. |
| Workload identity / OIDC / federation | CI/CD cần nhận credential tạm thời theo job. | Ràng buộc identity theo repository, nhánh, environment và đối tượng được tin cậy; dùng thời hạn ngắn. |
| Profile cục bộ | Kỹ sư thử nghiệm trên máy cá nhân được cấp quyền. | Giới hạn quyền đọc và bảo vệ profile; tránh đưa file credentials vào Git. |
| Token API riêng cho CMDB | Nguồn inventory là hệ thống quản lý tài sản hoặc dịch vụ khác. | Chọn scope `inventory:read` hoặc quyền tương đương, ngày hết hạn và phương thức thu hồi. |
| Khóa API dài hạn | Chỉ khi nguồn chưa hỗ trợ cơ chế tốt hơn. | Lưu ở kho bí mật, định kỳ xoay vòng, không ghi vào mã nguồn, log hoặc output CI. |

**Thứ tự lựa chọn thực tế:** ưu tiên danh tính workload/role với credential ngắn hạn và cơ chế tự cấp phát; dùng profile hoặc token được quản lý khi chưa có phương án identity tích hợp.

Không đặt `access_key`, `secret_key`, `password`, `token` dạng plaintext vào file inventory rồi commit cùng playbook. Ansible Vault có thể hỗ trợ lưu bí mật dạng mã hóa khi thực sự cần, nhưng **không phải mọi inventory plugin đều tự động đọc biến Vault để lấy credential**. Cần làm theo cơ chế credential của plugin và môi trường chạy; Vault chỉ bảo vệ bí mật khi lưu trữ, còn khi giải mã để sử dụng vẫn phải kiểm soát quyền và log.

### Phân biệt chứng thực nguồn với chứng thực máy đích

Ví dụ, trong Ansible:

```ini
# Đây là biến kết nối tới host, KHÔNG phải credential API cloud.
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
```

Trong khi đó, danh tính AWS API có thể đến từ IAM role của runner hoặc profile. **`ansible_user` không được dùng để đăng nhập API cloud**, và AWS role đọc instance không quyết định `become_user` khi chạy module. Phân tách rõ giúp tránh lưu chung SSH password và cloud API token trong một file có thể bị chia sẻ quá rộng.

## 4. Ví dụ: dynamic inventory EC2 với IAM role chỉ đọc

Giả sử một đội vận hành muốn lấy danh sách các máy EC2 đang chạy, có tag `Environment=lab` tại region `ap-southeast-1`. Đội muốn truy vấn inventory và kiểm tra tập host trước khi triển khai, nhưng danh tính dùng để truy vấn không được phép khởi tạo, dừng, xóa hoặc sửa instance.

### 4.1. Chuẩn bị trên máy điều khiển

Cần có `ansible-core`, collection `amazon.aws`, cùng thư viện Python phía controller do plugin yêu cầu (thông thường gồm `boto3`/`botocore`). Collection này không phải lúc nào cũng đi kèm khi chỉ cài `ansible-core`.

```bash
# Kiểm tra môi trường Ansible và plugin inventory.
ansible --version
ansible-galaxy collection list amazon.aws
ansible-doc -t inventory amazon.aws.aws_ec2
```

Nếu chưa có collection hoặc thư viện, thực hiện cài đặt theo phiên bản Ansible và tài liệu yêu cầu của plugin trong môi trường được quản lý. Cần bảo đảm thư viện Python được cài **vào môi trường chạy plugin**.

Tạo file `inventory/lab.aws_ec2.yml`:

```yaml
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  "tag:Environment": lab
  instance-state-name: running
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
strict_permissions: true
```

Giải thích từng trường:

- `plugin` chọn implementation inventory của collection `amazon.aws`. Tên file nguồn **phải kết thúc bằng `aws_ec2.yml` hoặc `aws_ec2.yaml`**, ví dụ `lab.aws_ec2.yml`.
- `regions` giới hạn vùng cần truy vấn cho ví dụ này. Không truy vấn mọi vùng khi chỉ quản lý một vùng xác định.
- `filters` chọn các instance đang chạy và mang nhãn `Environment=lab`. Đây là bộ lọc dữ liệu inventory, **không phải chính sách phân quyền**.
- `hostnames` dùng instance ID làm tên inventory; `compose` gán IP riêng vào `ansible_host` để dùng cho kết nối khi có thể định tuyến tới mạng riêng đó.
- `strict_permissions: true` giữ lỗi từ chối quyền ở trạng thái thất bại thay vì bỏ qua một số lỗi `403`. Không nên che lỗi `AccessDenied` vì điều đó có thể khiến inventory thiếu host mà người vận hành không nhận ra.

Không có access key hoặc secret key trong YAML này. Plugin dùng chuỗi tìm kiếm credential phù hợp của AWS SDK hoặc các tùy chọn xác thực được cấu hình ở môi trường máy điều khiển.

### 4.2. Ví dụ policy chỉ đọc ban đầu

Một chính sách IAM minh họa cho việc khám phá EC2 trong một region được chỉ định:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadInstancesForInventory",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeRegions"
      ],
      "Resource": "*"
    }
  ]
}
```

Chính sách trên chỉ liệt kê **hành động đọc** và là một **điểm khởi đầu**, không phải cam kết quyền tối thiểu cho mọi phiên bản hoặc mọi chức năng của plugin. Khi bật các tính năng như truy vấn DNS hoặc metadata từ dịch vụ khác, plugin có thể cần thêm hành động đọc. Phải kiểm tra yêu cầu thực tế, chỉ bổ sung quyền cần thiết và rà soát lại khi nâng cấp collection.

**Vì sao `Resource: "*"`?** Các hành động `Describe*` EC2 thường không hỗ trợ giới hạn quyền trên từng ARN instance. Cần bảo vệ bằng việc gắn role vào đúng tài khoản môi trường, giới hạn region hoặc điều kiện khi chính sách hỗ trợ và giới hạn nơi role được giả định. Chỉ lọc `Environment=lab` trong plugin sẽ **không** làm policy ở trên chỉ cho phép xem các instance mang nhãn `lab`.

Ngoài ra, nếu role nhận thêm quyền qua các policy khác, quyền thực tế của nó có thể **rộng hơn** nội dung policy ví dụ. Muốn kết luận một danh tính thật sự chỉ đọc, phải xem **tập quyền hiệu lực**, bao gồm các policy gắn vào danh tính, permission boundary và chính sách tổ chức liên quan.

### 4.3. Cấp danh tính cho tiến trình truy vấn

**Phương án A — Runtime có IAM role:** Gắn role chỉ đọc, ví dụ `ansible-inventory-reader`, vào runner hoặc service identity phù hợp. Không chèn khóa tĩnh trong repository. Plugin có thể lấy credential ngắn hạn theo cơ chế của môi trường thực thi.

**Phương án B — Profile trên máy điều khiển:** Nếu đã được cấp profile `inventory-reader-lab` và profile này có quyền đọc:

```bash
# Lệnh AWS CLI bên dưới là tùy chọn, yêu cầu AWS CLI đã cài đặt.
aws sts get-caller-identity --profile inventory-reader-lab

# Chỉ định profile khi truy vấn inventory trong một lần chạy.
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph
```

Đầu ra `get-caller-identity` cho biết account và danh tính AWS thực tế, giúp tránh nhầm tài khoản production với lab. Nếu môi trường đã export `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` hoặc session token khác, hãy kiểm tra nguồn credential đang được AWS SDK ưu tiên; đặt `AWS_PROFILE` một mình không đảm bảo ghi đè tất cả credential đã tồn tại.

Một cách khác là dùng role tạm thời do hệ thống CI cấp thông qua federation. Quan trọng là xác thực **đúng danh tính đã định** trước khi đọc inventory và không dùng chung credential quản trị cho bước khám phá.

### 4.4. Xác nhận kết quả mà chưa kết nối SSH

```bash
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph

AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --list
```

Hai lệnh trên yêu cầu API truy vấn metadata, nhưng **không chạy playbook lên các máy EC2**. Phần `--list` có thể in ra IP, tags và host vars nhạy cảm; nên kiểm tra trong môi trường bảo vệ và không đăng nguyên văn vào ticket hoặc CI log công khai.

Sau khi xem group và host trả về, có thể thử:

```bash
AWS_PROFILE=inventory-reader-lab ansible -i inventory/lab.aws_ec2.yml all --list-hosts
```

`--list-hosts` giúp kiểm tra phạm vi logic. Chỉ khi cần triển khai thật mới dùng playbook có `hosts:` và `--limit` phù hợp, đồng thời cần **credential kết nối máy đích** được cấp riêng.

Nếu không có AWS account hoặc quyền lab phù hợp, bạn vẫn có thể đọc và phân tích ví dụ; không cần cấp credential cloud mới chỉ để hoàn thành phần lý thuyết này.

## 5. Nguyên tắc tương tự với Azure, Google Cloud và CMDB

Hình thức credential khác nhau, nhưng yêu cầu xác thực và phân quyền ở API nguồn vẫn giống nhau.

| Nguồn inventory | Danh tính thường dùng | Cách giới hạn quyền |
| --- | --- | --- |
| AWS EC2 | IAM role trên runtime, role được assume qua OIDC hoặc profile cục bộ | Chỉ các API `Describe`/`List` cần thiết; ranh giới tài khoản, region và trust policy phù hợp. |
| Azure | Managed identity, workload identity hoặc service principal | Role đọc ở subscription/resource group phù hợp; cân nhắc custom role nếu `Reader` quá rộng. |
| Google Cloud | Service account/workload identity | Các quyền đọc Compute API cần thiết tại project/folder phù hợp; tránh cấp role chỉnh sửa VM. |
| VMware/vCenter | Tài khoản dịch vụ chuyên đọc inventory | Quyền xem VM, folder, host, network tối thiểu trên đối tượng được phép. |
| CMDB hoặc API tài sản nội bộ | Token dịch vụ có scope chỉ đọc | Endpoint `GET`/scope xem tài sản, lọc tenant và nhóm phù hợp; hạn chế dữ liệu nhạy cảm trong phản hồi. |

Không có một tên role chung cho mọi nền tảng. Một quyền `Reader` có thể bao gồm nhiều loại tài nguyên hơn inventory cần. Khi lựa chọn role dựng sẵn, phải so sánh những API plugin thật sự gọi với quyền mà role cung cấp và phạm vi hiệu lực của nó.

## 6. Kiểm chứng quyền hiệu lực và độ tin cậy của inventory

Một quy trình xác minh nên có **ba lớp độc lập**:

1. **Xác thực:** Tiến trình inventory đang dùng đúng identity, account/project/tenant và thời hạn credential; không rơi về credential quản trị khác.
2. **Phân quyền:** Identity có các hành động đọc được yêu cầu và không có hành động ghi hay quyền IAM bổ sung ngoài chủ đích. Kiểm tra IAM/RBAC hiệu lực và policy simulator/audit phù hợp. Không thử bằng một lệnh tạo hoặc xóa tài nguyên thực tế.
3. **Phạm vi kết quả:** Inventory trả về đúng host, group và metadata được phép; không vô tình bao gồm production khi chạy lab. So sánh số lượng host từ `ansible-inventory --graph` với nguồn quản lý.

Quyền đọc thành công không chứng minh inventory đã **đầy đủ**. Nó vẫn có thể thiếu host do bộ lọc tag sai, region không khớp, credential truy cập sai account, API bị throttling, plugin bị lỗi hoặc dùng cache đã cũ.

### Phân biệt API read-only với phạm vi chạy playbook

Giả sử policy IAM cho phép `ec2:DescribeInstances` trên account lab và plugin trả về ba host. Nếu playbook dùng `hosts: all` thì cả ba host có thể được chọn; nếu dùng `--limit env_lab` thì phạm vi được thu hẹp theo group có thật. Nhưng **quyền API đọc** không ngăn một người được cấp SSH/sudo tiếp tục thực thi tác vụ thay đổi trên những host đã chọn.

Mô hình an toàn cần cả hai: quyền đọc inventory đúng nguồn **và** quyền kết nối/thực thi đúng máy, đúng tác vụ. Cùng với đó, nên sử dụng `ansible-playbook --list-hosts` và kiểm tra thay đổi trước khi chạy theo quy trình triển khai.

### Bảo vệ dữ liệu metadata, log và cache

- Không đặt mật khẩu, token, private key hoặc thông tin bí mật khác trong **tags** của cloud hay thuộc tính CMDB có thể trở thành host vars.
- Không in tràn lan kết quả `ansible-inventory --list` vào log công khai. Dùng quyền truy cập và cơ chế che bí mật phù hợp cho log.
- Nếu bật cache inventory, thiết lập thời hạn làm mới theo tốc độ thay đổi hạ tầng; bảo vệ thư mục/cache backend vì nó có thể lưu thông tin mạng và metadata nội bộ.
- Giới hạn người hoặc job được phép giả định role inventory; thu hồi credential khi hết nhiệm vụ, theo dõi truy vấn bất thường và xoay vòng các token dài hạn nếu bắt buộc dùng.
- Với truy vấn định kỳ, chú ý quota API và xử lý lỗi phân trang/throttling theo khả năng của plugin. Tránh chuyển lỗi không có quyền thành inventory rỗng một cách âm thầm.

## 7. Xử lý sự cố khi truy vấn nguồn inventory

| Hiện tượng | Nguyên nhân cần xem | Cách kiểm tra |
| --- | --- | --- |
| `Unable to parse ... as an inventory source` | File chưa đúng mẫu tên, thiếu collection, sai cú pháp YAML hoặc plugin không được bật. | Xác nhận đuôi file `aws_ec2.yml`, `plugin: amazon.aws.aws_ec2`, `ansible-doc -t inventory` và phiên bản collection. |
| `NoCredentialsError` hoặc lỗi thiếu token | Runner không có credential, profile sai tên hoặc thông tin credential hết hạn. | Kiểm tra nguồn credential trên **máy điều khiển**, role được gắn và thời hạn token. |
| `AccessDenied`, `UnauthorizedOperation` hoặc `403` | Danh tính hợp lệ nhưng thiếu API đọc cần thiết hoặc bị ràng buộc bởi chính sách tổ chức. | Xác nhận danh tính và hành động API bị từ chối; rà soát policy hiệu lực trước khi thay đổi quyền. |
| Inventory rỗng nhưng API không báo lỗi | Region/account không đúng, filter tag khác giá trị thực tế, không có instance chạy hoặc cache cũ. | Dùng `--graph`/`--list`, đối chiếu với nguồn quản lý và điều kiện lọc. |
| Thấy host production khi chỉ muốn lab | Trỏ sai account, thiếu filter, nhãn sai hoặc account có nhiều môi trường. | Kiểm tra `get-caller-identity`, `regions`, `filters`, giới hạn account và `--list-hosts`. |
| Lệnh chạy bằng role quản trị ngoài ý muốn | Credential khác đang ưu tiên hơn profile/role mong muốn. | Xem cấu hình AWS SDK, biến môi trường, profile và identity thực tế của tiến trình. |
| Plugin trả về host nhưng SSH thất bại | Credential cloud chỉ đọc metadata, không cung cấp quyền kết nối máy đích; IP riêng không định tuyến được. | Kiểm tra `ansible_host`, mạng, SSH/WinRM, `ansible_user` và key; phân biệt lỗi API với lỗi máy đích. |
| Kết quả đôi khi thiếu host hoặc lỗi chậm | Cloud API eventual consistency, throttling, pagination/caching hoặc phiên bản plugin. | Kiểm tra log truy vấn, timeout, hạn mức, dữ liệu cloud và chính sách cache. |

Để điều tra lỗi plugin, có thể dùng mức verbose phù hợp trên máy điều khiển:

```bash
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph -v
```

Chỉ tăng mức chi tiết khi cần và không chia sẻ nguyên trạng log nếu chúng chứa thông tin tài khoản, metadata hạ tầng hoặc chuỗi xác thực.

## 8. Bài thực hành: đánh giá thiết kế quyền chỉ đọc

**Bối cảnh:** Một pipeline lấy inventory EC2 của môi trường lab mỗi lần chuẩn bị triển khai. Nhóm đang đề xuất dùng chung một role với cả `ec2:DescribeInstances`, `ec2:RunInstances`, `ec2:TerminateInstances` và quyền quản lý IAM. Hãy thiết kế lại theo mục tiêu chỉ đọc inventory.

**Bước 1 — Xác định nhu cầu:** Pipeline chỉ cần instance ID, IP riêng, trạng thái `running` và tag `Environment`. Từ đó xác định các API đọc cần cho phiên bản plugin, giới hạn region và account lab.

**Bước 2 — Rà soát quyền:** Tách role `inventory-reader-lab` khỏi role triển khai. Bỏ các hành động tạo, dừng, xóa và quản lý IAM khỏi danh tính inventory. Kiểm tra các policy khác có vô tình mở rộng quyền của role không.

**Bước 3 — Lựa chọn xác thực:** Dùng role/credential tạm thời trên CI runner; nếu thực hành cục bộ, sử dụng profile có quyền tương đương. Không lưu khóa bí mật trong `lab.aws_ec2.yml`.

**Bước 4 — Kiểm tra bằng thao tác đọc:** Nếu có account lab và quyền được cấp, chạy `aws sts get-caller-identity`, rồi `ansible-inventory --graph` như mục 4.3–4.4. Xác nhận đúng account, đúng tập host. Không gọi API ghi chỉ để kiểm chứng một role bị từ chối quyền ghi; hãy xem chính sách hiệu lực hoặc dùng công cụ đánh giá quyền phù hợp.

**Bước 5 — Đánh giá tình huống thay đổi:** Nếu sau này plugin cần thêm dữ liệu DNS để tạo tên host, chỉ xem xét cấp quyền đọc DNS tương ứng sau khi xác nhận tính năng thật sự được bật, phạm vi nguồn DNS và mức độ nhạy cảm của metadata.

**Bằng chứng mong đợi:** Mô tả danh tính API, nguồn credential và hạn dùng; danh sách các quyền đọc được cấp; vùng/tài khoản được phép; kết quả kiểm tra số host và lý do các API ghi bị loại bỏ. Với môi trường có quy trình thay đổi quyền, bằng chứng phê duyệt chính sách cũng nên được lưu.

## 9. Tự kiểm tra kiến thức

1. Vì sao IAM role chỉ đọc EC2 vẫn có thể phục vụ Ansible trong một playbook cuối cùng phải cấu hình máy Linux?
2. Khai báo `filters: tag:Environment: lab` có khiến danh tính API chỉ nhìn thấy host lab hay không?
3. Tại sao `Resource: "*"` có thể xuất hiện trong chính sách chỉ có `ec2:DescribeInstances`, và điều gì cần kiểm soát bổ sung?
4. Nếu `ansible-inventory --graph` báo `AccessDenied`, vì sao không nên cấp `AdministratorAccess` ngay?
5. Vì sao `ansible-inventory --list` có thể làm lộ thông tin ngay cả khi chỉ sử dụng API đọc?
6. Nếu inventory truy vấn thành công nhưng `ansible.builtin.ping` báo lỗi SSH, nên điều tra nhóm credential nào trước?
7. Một role đã gắn policy chỉ có `DescribeInstances` có chắc chắn chỉ đọc hay không nếu còn những policy khác?

**Gợi ý trả lời:** (1) API đọc chỉ phục vụ khám phá, còn kết nối và thực thi có danh tính/quyền khác; (2) không, đó là bộ lọc kết quả; (3) vì nhiều hành động EC2 Describe không có quyền cấp theo từng instance, cần khoanh account/region và kiểm soát người dùng role; (4) phải xác định API thiếu và cấp đúng quyền đọc cần thiết; (5) metadata có thể chứa tên máy, IP, nhãn và host vars nhạy cảm; (6) SSH/WinRM và tài khoản máy đích; (7) không, phải xem toàn bộ quyền hiệu lực.

## Tài liệu tham khảo

- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — `amazon.aws.aws_ec2` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [AWS — Identity-based policies for Amazon EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-policies-for-amazon-ec2.html)
- [AWS — Actions, resources, and condition keys for Amazon EC2](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ec2.html)
