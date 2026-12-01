# Tìm kiếm nội dung trên Ansible Galaxy hoặc Automation Hub

## 1. Mục tiêu và bối cảnh

Khi tự động hóa cấu hình nhiều máy bằng Ansible, bạn hiếm khi phải tự viết tất cả module và role. Các **Ansible collections** đóng gói module, role, plugin và tài liệu thành những đơn vị có thể tìm kiếm, cài đặt, quản lý phiên bản và tái sử dụng. Việc chọn đúng nội dung giúp playbook gọn hơn, nhưng chọn nhầm collection có thể gây lỗi tương thích hoặc tạo rủi ro vận hành.

Bài học thuộc chương **Collections** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Trọng tâm là **tìm kiếm, phân biệt, đánh giá và xác minh nội dung trên Ansible Galaxy hoặc Automation Hub** trước khi dùng cho inventory, playbook, roles và môi trường nhiều máy. Bài có ví dụ thực hành với module UFW và cách đưa collection đã chọn vào quy trình triển khai nhất quán.

Sau khi học, bạn có thể:

1. Xác định cần tìm **collection**, **role**, **module** hay loại plugin khác từ một yêu cầu hạ tầng.
2. Tìm collection công khai bằng giao diện Ansible Galaxy và tìm nội dung được doanh nghiệp cung cấp qua Automation Hub.
3. Kiểm tra namespace, phiên bản, tài liệu, yêu cầu tương thích, nguồn phát hành và mức hỗ trợ.
4. Cài collection đã được chọn, dùng tên đầy đủ của module và xác nhận nội dung cài đúng bằng lệnh Ansible.
5. Ghi lại lựa chọn và khóa phiên bản phù hợp để nhiều máy và nhiều môi trường dùng cùng một bộ nội dung.

> Phạm vi: Bài tập trung vào quy trình tìm kiếm và lựa chọn. Các thao tác cài đặt được minh họa nhằm **xác minh kết quả tìm kiếm**, không thay thế quy trình phê duyệt thay đổi và kiểm thử triển khai của tổ chức.

## 2. Hiểu đúng nội dung đang tìm

Một kết quả tìm kiếm có thể là một **collection** chứa nhiều loại nội dung. Đừng nhầm tên collection với tên module hoặc role riêng lẻ.

| Khái niệm | Dùng để làm gì? | Ví dụ cách nhận diện |
|---|---|---|
| Collection | Gói phân phối có namespace và tên collection, gồm các plugin, module, role, tài liệu | `community.general`, `ansible.posix` |
| Module | Một đơn vị thao tác được gọi trong task, ví dụ cấu hình tường lửa hoặc tạo tài khoản | `community.general.ufw` |
| Role | Bộ task, handlers, templates, vars… tổ chức thành chức năng triển khai | Một role nằm trong collection và được gọi bằng tên của role |
| Plugin | Thành phần mở rộng cách Ansible kết nối, tìm inventory, tra cứu dữ liệu, lọc giá trị… | Lookup plugin, filter plugin, inventory plugin |
| Namespace | Không gian tên gắn với tác giả/tổ chức xuất bản | Phần `community` trong `community.general` |

**FQCN (Fully Qualified Collection Name)** giúp gọi chính xác nội dung. Một module thường được viết theo mẫu:

```text
<namespace>.<collection>.<module>
community.general.ufw
```

Collection được phân phối dưới tên `namespace.collection` (ví dụ `community.general`); module có thêm tên cuối (ví dụ `ufw`). Khi viết playbook, nên dùng FQCN để tránh trường hợp hai collection có module trùng tên. Một số module thuộc `ansible.builtin` có sẵn trong `ansible-core`, nên không nhất thiết phải tìm và cài từ Galaxy.

## 3. Chọn nơi tìm: Galaxy hay Automation Hub?

<https://galaxy.ansible.com> là cổng phân phối nội dung Ansible công khai. **Automation Hub** là danh mục và dịch vụ phân phối nội dung trong hệ sinh thái Red Hat Ansible Automation Platform, có thể ở dạng dịch vụ do Red Hat cung cấp hoặc **private Automation Hub** do tổ chức vận hành. Giao diện, nhãn lọc, đường dẫn và quyền truy cập có thể khác nhau theo phiên bản và cấu hình triển khai.

| Tiêu chí | Ansible Galaxy | Automation Hub / private Automation Hub |
|---|---|---|
| Mục đích phổ biến | Tìm nội dung cộng đồng và nội dung được công khai | Tìm nội dung phù hợp chính sách nền tảng và danh mục nội bộ |
| Quyền truy cập | Thường có thể xem nội dung công khai | Có thể yêu cầu đăng nhập, quyền tổ chức hoặc thông tin truy cập API |
| Loại nguồn | Nhiều namespace do các tác giả khác nhau duy trì | Nội dung được Red Hat/đối tác cung cấp hoặc nội dung do tổ chức tuyển chọn |
| Dấu hiệu chất lượng | Xem tác giả, lịch sử phát hành, tài liệu, bảo trì và nguồn mã | Xem thêm mức chứng nhận/hỗ trợ nếu bản triển khai cung cấp nhãn đó |
| Dùng cho doanh nghiệp | Có thể dùng nếu qua đánh giá kỹ thuật và chính sách | Thường phù hợp khi cần nguồn được cấp phép, quản trị và kiểm soát tập trung |

Không suy ra một collection an toàn hoặc được hỗ trợ chỉ vì nó xuất hiện trong kết quả tìm kiếm. **Galaxy công khai không đồng nghĩa với được doanh nghiệp hỗ trợ**; mặt khác, không phải mọi nội dung hiện diện trong một Automation Hub đều có cùng mức hỗ trợ. Cần đọc nhãn và chính sách cụ thể của mục nội dung.

### Quy tắc chọn nhanh

- Dự án tự học hoặc khám phá module cộng đồng: bắt đầu trên **Galaxy**, rồi đọc kỹ trang collection.
- Tổ chức sử dụng Red Hat Ansible Automation Platform và có chính sách nội dung đã phê duyệt: tìm trong **Automation Hub được chỉ định** trước.
- Hệ thống bị giới hạn Internet: tìm trong **private Automation Hub** hoặc danh mục nội bộ đã đồng bộ; việc cài đặt phải đi qua nguồn được phép.
- Muốn tra cứu module đã có trên máy điều khiển: dùng `ansible-doc` hoặc `ansible-galaxy collection list` trước khi tìm thêm trên Internet.

## 4. Quy trình tìm kiếm sáu bước

```mermaid
flowchart TD
    A[Diễn đạt yêu cầu hạ tầng] --> B[Chọn Galaxy hoặc Automation Hub]
    B --> C[Tìm theo chức năng, namespace, collection]
    C --> D[Đọc trang collection và module/role]
    D --> E{Đạt tiêu chí tương thích và tin cậy?}
    E -- Chưa --> C
    E -- Đạt --> F[Chọn và ghi nhận phiên bản]
    F --> G[Cài thử, tra cứu bằng ansible-doc]
    G --> H[Đưa vào requirements và thử playbook]
```

### Bước 1. Diễn đạt yêu cầu bằng hành vi kỹ thuật

Thay vì chỉ gõ `firewall`, hãy xác định chính xác việc cần tự động hóa: quản lý rule UFW trên Ubuntu, cấu hình `firewalld` trên RHEL, hay sửa rule của thiết bị mạng? Ba yêu cầu có thể dẫn đến các collection và module khác nhau.

Ghi tối thiểu: hệ điều hành/thiết bị đích, loại tài nguyên, hành vi mong muốn (tạo/sửa/xóa/truy vấn), phiên bản `ansible-core`, phương thức kết nối, và hạn chế triển khai. Ví dụ:

```text
Tài nguyên: UFW firewall
Máy đích: Ubuntu
Tác vụ: Cho phép TCP 8080
Công cụ: Ansible playbook chạy từ control node
Ràng buộc: Không tự ý thay đổi chính sách mặc định của firewall
```

### Bước 2. Tìm theo nhiều dạng từ khóa

Kết hợp tên sản phẩm, tác vụ và loại nội dung:

| Loại truy vấn | Ví dụ | Khi hữu ích |
|---|---|---|
| Tên công nghệ | `ufw`, `nginx`, `kubernetes` | Chưa biết collection nào chứa chức năng cần thiết |
| Chức năng | `firewall`, `user management` | Cần tìm nhiều cách hiện thực |
| Tên namespace/collection | `community.general`, `ansible.posix` | Đã nghe tên collection và muốn kiểm tra chính xác |
| Tên module hoặc role | `ufw`, `docker_container` | Muốn xác định một thành phần có trong collection nào |

Không mặc định công cụ tìm kiếm có khả năng tìm đến từng module. Một số giao diện ưu tiên **collection ở cấp gói**: hãy mở kết quả collection, tìm trong phần danh mục plugin/module/role hoặc tài liệu của phiên bản đó.

### Bước 3. Sàng lọc kết quả trước khi mở tài liệu

Đọc **tên đầy đủ**, namespace xuất bản, mô tả chức năng, phiên bản, ngày phát hành và liên kết nguồn nếu có. Phân biệt một kết quả có tên gần giống với đúng gói bạn đang cần. Nếu có bộ lọc theo loại nội dung, nhà cung cấp hoặc trạng thái hỗ trợ, dùng bộ lọc phù hợp; tên bộ lọc thực tế tùy giao diện.

### Bước 4. Mở trang collection và xác minh plugin cụ thể

Trước khi chọn, kiểm tra những dữ kiện sau:

- **Đúng hành vi:** module/role hỗ trợ các tham số và trạng thái bạn cần hay chỉ một phần chức năng?
- **Đúng nền tảng:** module chạy trên Linux/Windows/thiết bị mạng nào; cần SSH, API hay connection plugin riêng?
- **Tương thích:** phiên bản `ansible-core` và Python, phụ thuộc collection và thư viện ngoài.
- **Vận hành:** module có hỗ trợ check mode/diff mode đến đâu, có idempotent không, cần quyền `become` hay token API không?
- **Tin cậy:** nguồn xuất bản, trạng thái duy trì, changelog, các issue đã biết, cảnh báo deprecated và giấy phép.
- **Mức hỗ trợ:** tài liệu, điều kiện hỗ trợ hoặc chứng nhận của chính bản collection/phiên bản đang chọn.

Tài liệu của module thường mô tả **Parameters**, **Requirements**, **Examples**, **Notes** và **Return Values**. Đọc các phần này trước khi sao chép ví dụ vào playbook.

### Bước 5. Chọn phiên bản cụ thể, ghi lý do

Nếu bản mới nhất của collection yêu cầu `ansible-core` mới hơn hệ thống hiện tại, chọn một bản phù hợp thay vì nâng cấp toàn bộ hạ tầng một cách tùy tiện. Đừng suy ra phiên bản tương thích chỉ từ số phiên bản: hãy kiểm tra thông tin phát hành, yêu cầu runtime và phụ thuộc.

Một bản ghi lựa chọn đơn giản:

| Trường | Giá trị minh họa |
|---|---|
| Chức năng | Quản lý UFW trên Ubuntu |
| Collection | `community.general` |
| Module dự định dùng | `community.general.ufw` |
| Nguồn | Ansible Galaxy hoặc mirror nội bộ đã được chấp thuận |
| Phiên bản | Điền **phiên bản thực tế đã xác minh tương thích** |
| Kiểm chứng | `ansible-doc`, thử playbook trên máy thử nghiệm |

Việc ghi bản đã chọn giúp tái hiện kết quả sau nhiều tháng, khi kết quả tìm kiếm và bản phát hành mặc định đã thay đổi.

### Bước 6. Cài thử và kiểm tra tên nội dung

Sau khi đã đánh giá gói và nguồn phát hành, cài một phiên bản cụ thể vào môi trường thử nghiệm, tra cứu tài liệu cục bộ và xác nhận tên FQCN. Nếu module không xuất hiện, hãy kiểm tra lại collection, phiên bản và đường dẫn Ansible tìm kiếm trước khi chỉnh sửa playbook.

## 5. Thực hành tìm trên Ansible Galaxy

**Tình huống:** Cần module khai báo rule UFW cho máy Ubuntu trong nhóm `webservers`.

1. Truy cập <https://galaxy.ansible.com>.
2. Tìm với từ khóa `ufw`; nếu giao diện chưa hiển thị module trực tiếp, thử tìm `community.general` ở cấp collection.
3. Mở trang collection `community.general` và tìm mục tài liệu/module `ufw` trong nội dung của phiên bản định dùng.
4. Kiểm tra mô tả chức năng, tham số `rule`, `port`, `proto`, yêu cầu cài đặt UFW trên máy đích, phiên bản `ansible-core` tương thích và các ghi chú về check mode.
5. Ghi tên module **`community.general.ufw`**, tên collection **`community.general`**, cùng phiên bản đã kiểm tra vào tài liệu triển khai.

Lưu ý: việc tên `community.general.ufw` xuất hiện trong ví dụ không phải cam kết rằng một phiên bản cụ thể được chọn ngẫu nhiên sẽ hoạt động với mọi bản Ansible. **Phải kiểm tra tài liệu đúng phiên bản trước khi cài**.

### Kiểm chứng từ máy điều khiển

```bash
# Xem Ansible dang co nhung collection nao.
ansible-galaxy collection list

# Cai collection sau khi da danh gia nguon va phien ban.
ansible-galaxy collection install community.general

# Doc tai lieu module sau khi collection da duoc cai.
ansible-doc -t module community.general.ufw

# Liet ke cac module da co tren may dieu khien.
ansible-doc -t module -l
```

Lệnh `ansible-galaxy collection install community.general` ở đây nhằm **minh họa cú pháp**; nếu không chỉ định version, công cụ sẽ chọn bản theo nguồn hiện tại và chính sách giải quyết phiên bản. Trong dự án thực tế, nên cài từ `requirements.yml` có phiên bản đã đánh giá như mục 7.

**Không nhầm lẫn các lệnh:** `ansible-galaxy collection list` liệt kê collection **đã cài**, không tìm trên Internet. Để **khám phá** collection trên registry, dùng giao diện Galaxy/Hub và tài liệu của registry; không giả định có subcommand `ansible-galaxy collection search` trong phiên bản CLI bạn đang dùng.

### Dùng module sau khi cài

```yaml
---
- name: Cau hinh cong dich vu qua UFW
  hosts: webservers
  become: true
  tasks:
    - name: Cho phep TCP 8080
      community.general.ufw:
        rule: allow
        port: "8080"
        proto: tcp
```

Playbook trên chỉ minh họa cách dùng FQCN và một rule UFW. Máy đích cần có UFW và người thực thi phải có quyền phù hợp; cần kiểm tra chính sách firewall hiện hữu để không mất kết nối. Việc thêm một rule không tự động bảo đảm UFW đang được kích hoạt hoặc cổng dịch vụ đã lắng nghe.

## 6. Thực hành tìm trên Automation Hub

**Tình huống:** Một doanh nghiệp dùng Red Hat Ansible Automation Platform; nhóm DevOps phải lấy collection từ danh mục do tổ chức cho phép và cần biết collection nào đã được kiểm duyệt hoặc có mức hỗ trợ phù hợp.

### Tra cứu trên giao diện Hub

1. Mở **Automation Hub** qua liên kết chính thức của tổ chức hoặc qua giao diện Ansible Automation Platform được cấp quyền. Không đoán địa chỉ của private Hub.
2. Dùng ô tìm kiếm với tên công nghệ hoặc tên collection đã biết. Giới hạn kết quả theo namespace, loại nội dung hoặc nhãn hỗ trợ nếu giao diện có các bộ lọc đó.
3. Mở chi tiết collection. Xem namespace, bản phát hành, mô tả, danh mục module/role/plugin, tài liệu và yêu cầu phụ thuộc.
4. Kiểm tra các nhãn như **certified**, **validated** hoặc nguồn công bố, nếu có. Chỉ gán mức hỗ trợ theo chính sách và tài liệu đi kèm nội dung cụ thể; không tự đồng nhất các nhãn.
5. Xác nhận collection và phiên bản đó có thể tải về trong tài khoản/tenant của tổ chức, hoặc đã được đồng bộ vào private Hub.
6. Lấy **API URL** và hướng dẫn cấu hình CLI từ giao diện hay tài liệu Hub đang sử dụng; URL dành cho người dùng đăng nhập và URL API phục vụ `ansible-galaxy` có thể khác nhau.

### Cấu hình Ansible dùng nguồn Hub được phê duyệt

Ví dụ tổ chức cấp máy chủ Automation Hub tại `hub.example.com` với API endpoint tương ứng. Đường dẫn và tên máy chủ dưới đây là **minh họa**, phải thay bằng cấu hình thực tế do quản trị viên cung cấp:

```ini
# ansible.cfg
[galaxy]
server_list = company_hub

[galaxy_server.company_hub]
url = https://hub.example.com/api/galaxy/content/published/
```

Hub có thể yêu cầu API token hoặc cơ chế xác thực khác. Cấu hình bí mật qua phương pháp được tổ chức phê duyệt (ví dụ biến môi trường hay secret manager), **không đưa token thật vào repository, tài liệu hoặc command được ghi log**. Có thể cần quyền truy cập mạng, chứng chỉ CA tin cậy và quyền truy cập repository tương ứng.

Sau khi cấu hình nguồn và xác thực hợp lệ, ví dụ:

```bash
# Xem cac tuy chon CLI co tren phien ban hien tai.
ansible-galaxy collection install --help

# Cai dung cac collection trong requirements.yml tu Hub da cau hinh.
ansible-galaxy collection install -r requirements.yml

# Kiem tra collection da duoc cai vao moi truong dang su dung.
ansible-galaxy collection list
```

Đặt `server_list = company_hub` giúp yêu cầu cài đặt từ registry chỉ định theo cấu hình trên. Nếu doanh nghiệp cho phép thêm nguồn khác, thứ tự trong `server_list` và quy tắc phân phối của nguồn cần được kiểm tra để tránh vô tình lấy một collection trùng tên từ nơi ngoài danh mục cho phép.

### Khi nào cần tìm trên Galaxy dù đang dùng Hub?

Nếu Hub không có chức năng yêu cầu, nhóm kỹ thuật có thể **tham khảo** tài liệu Galaxy để tìm phương án. Điều đó chưa có nghĩa được cài trực tiếp từ nguồn công khai. Tổ chức có thể cần rà soát mã nguồn, giấy phép, phụ thuộc, sau đó đồng bộ hoặc xuất bản phiên bản đã phê duyệt vào private Hub trước khi triển khai.

## 7. Đóng băng lựa chọn bằng `requirements.yml`

Kết quả tìm kiếm chỉ có ích lâu dài khi đội vận hành có thể tái tạo chính xác tập collection. Sử dụng `requirements.yml` để khai báo các phụ thuộc. Ví dụ:

```yaml
# requirements.yml
---
collections:
  - name: community.general
    version: "10.0.0"
```

**`10.0.0` là phiên bản minh họa cách khóa chính xác**, không phải khẳng định đây là bản mới nhất, được phê duyệt hoặc tương thích với mọi môi trường. Khi làm thật, thay bằng số phiên bản đã xác minh trong mục phát hành của registry và yêu cầu `ansible-core` của hệ thống.

```bash
# Cai tu nguon duoc cau hinh trong ansible.cfg.
ansible-galaxy collection install -r requirements.yml

# Xac nhan collection da cai va cac phien ban hien co.
ansible-galaxy collection list

# Xac nhan module muc tieu co tai lieu tren control node.
ansible-doc -t module community.general.ufw

# Kiem tra playbook sau khi collection duoc cai.
ansible-playbook -i inventory.ini site.yml --syntax-check
```

Với hệ thống nhiều control node hoặc execution environment, cần đảm bảo cùng `requirements.yml`, cùng nguồn registry đã phê duyệt và cùng cấu hình đường dẫn collection. **Cài collection trên control node không đồng nghĩa cài gói hệ thống hoặc thư viện Python cần thiết trên managed node**; yêu cầu phụ thuộc của module vẫn phải được đáp ứng riêng.

Trên máy có nhiều đường dẫn collection, `ansible-galaxy collection list` có thể hiển thị các bản khác nhau ở những vị trí khác nhau. Hãy kiểm tra đường dẫn mà runtime thực sự sử dụng, cấu hình `collections_path` hoặc biến môi trường tương ứng của phiên bản Ansible, và cách collection được đóng gói vào execution environment. Nếu trong runtime vẫn tìm nhầm phiên bản, việc khóa phiên bản trong tệp chưa đủ để chứng minh playbook đang chạy đúng bản.

### Chọn phiên bản cố định hay khoảng phiên bản?

| Cách khai báo | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| `version: "10.0.0"` | Khóa một phiên bản cụ thể | Dễ tái lập, phù hợp khi đã kiểm thử bản này |
| `version: ">=10.0.0,<11.0.0"` | Cho phép nhiều bản trong một khoảng | Mỗi lần cài có thể lấy phiên bản khác nếu có bản mới |
| Không có `version` | Để trình cài giải quyết theo các bản có sẵn | Khó bảo đảm các môi trường có cùng nội dung theo thời gian |

Các số trong bảng chỉ minh họa cú pháp. Khi cần tính nhất quán giữa môi trường thử nghiệm và sản xuất, **khóa một bản đã kiểm chứng** thường dễ kiểm soát hơn. Nên cập nhật bản mới theo quy trình đánh giá, thử nghiệm rồi thay đổi có kiểm soát, thay vì tự động lấy bản mới nhất vào mọi lần triển khai.

## 8. Đánh giá kết quả tìm kiếm trước khi cho vào playbook

Không phải module nào làm được chức năng mong muốn cũng phù hợp môi trường sản xuất. Sử dụng bảng đối chiếu sau để đưa ra quyết định minh bạch:

| Câu hỏi | Cách tìm bằng chứng | Quyết định điển hình |
|---|---|---|
| Collection đúng nguồn không? | Namespace, publisher, liên kết nguồn, registry được duyệt | Loại kết quả trùng tên không rõ tác giả |
| Có hỗ trợ nền tảng đích không? | Requirements, Notes và mô tả module/role | Chọn đúng module cho Ubuntu, RHEL hoặc thiết bị mạng |
| Có tương thích Ansible hiện tại không? | Release notes, runtime requirements, dependency metadata | Chọn bản phù hợp hoặc lập kế hoạch nâng cấp |
| Có duy trì và được hỗ trợ không? | Changelog, thông tin phát hành, nhãn hỗ trợ/chứng nhận | Ưu tiên nội dung được duy trì và phù hợp chính sách |
| Có phụ thuộc bổ sung không? | Module requirements, collection dependencies | Bổ sung package/SDK/credential cần thiết vào kế hoạch |
| Chạy lặp lại an toàn không? | Tài liệu idempotency, check mode, diff mode | Thử trên môi trường đại diện trước khi chạy hàng loạt |
| Có phù hợp bảo mật không? | Giấy phép, nguồn mã, đánh giá tổ chức, cách dùng secrets | Không đưa token và secrets vào code hoặc log |

**Ví dụ so sánh:** Bạn tìm hai module đều nói về “firewall”, nhưng một module sử dụng `firewalld` và module còn lại quản lý `ufw`. Nếu inventory gồm Ubuntu đang dùng UFW, chọn module được thiết kế cho UFW; nếu inventory là RHEL với `firewalld`, tìm đúng nội dung cho `firewalld`. Chức năng cùng tên không đảm bảo khả năng thay thế lẫn nhau.

**Đọc đúng bản tài liệu:** Một module có thể đổi tham số, thay đổi hành vi hoặc bị deprecate qua các bản collection. Kết quả từ công cụ tìm kiếm hoặc bài blog có thể nói về bản khác. Ưu tiên tài liệu tương ứng với bản sẽ cài và kiểm chứng bằng `ansible-doc` trên môi trường chạy thật.

## 9. Sự cố tìm kiếm và cài đặt thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tìm `ufw` không thấy kết quả trên Galaxy | Giao diện chỉ tìm theo collection, bộ lọc quá hẹp | Tìm `community.general`, mở mục module/plugin của collection |
| Tìm thấy collection nhưng không có module cần dùng | Module thuộc gói khác, đã đổi tên hoặc bản đang xem khác bản dự kiến | Tìm bằng FQCN, xem changelog và tài liệu đúng phiên bản |
| `ansible-galaxy collection list` không có kết quả mong muốn | Chưa cài hoặc cài ở đường dẫn khác | Kiểm tra lệnh cài, đường dẫn collection và môi trường runtime |
| `ansible-doc` báo không tìm thấy module | Sai FQCN, thiếu collection, lỗi đường dẫn hoặc phiên bản | Cài bản đúng, xác nhận namespace và kiểm tra paths |
| Automation Hub trả về `401` hoặc `403` | Thiếu/không hợp lệ token, không có quyền vào repository | Kiểm tra xác thực và quyền với quản trị viên Hub; không dán token vào log chia sẻ |
| Kết nối Hub báo lỗi TLS hoặc không truy cập được | API endpoint, chứng chỉ CA, proxy hoặc DNS sai | Dùng endpoint chính thức, xác minh CA và kết nối mạng |
| Cài đặt thất bại do dependency/version | Bản đích hoặc phụ thuộc không có trên registry, không tương thích | Đọc requirements, kiểm tra phiên bản hỗ trợ và nguồn phụ thuộc |
| Module chạy lỗi sau khi cài collection | Thiếu SDK, package, connection plugin hoặc quyền trên managed node | Đọc phần Requirements của module, bổ sung phụ thuộc và thử lại |

Trong hệ thống doanh nghiệp, lỗi tìm kiếm và lỗi cài đặt là hai vấn đề riêng. Tìm được collection trên giao diện không chứng minh máy chạy playbook có quyền tải nó; tải được collection cũng không chứng minh môi trường managed node đã đáp ứng yêu cầu thực thi.

## 10. Tình huống thực hành tự kiểm tra

### Bài tập A — Chọn từ khóa và registry

**Đề:** Cần triển khai cấu hình firewall trên các máy RHEL được tổ chức quản trị bằng Automation Platform, và quy định chỉ dùng nội dung trong private Hub. Bạn bắt đầu ở đâu?

**Gợi ý:** Xác định daemon firewall thực tế và phiên bản Ansible; tìm trên private Hub bằng tên công nghệ/chức năng; mở chi tiết collection/role/module phù hợp; đọc nền tảng hỗ trợ và ghi lại phiên bản. Chỉ dùng nguồn ngoài để tham khảo khi chính sách cho phép.

### Bài tập B — Phân biệt kết quả tìm kiếm và nội dung cài đặt

**Đề:** Bạn thấy `community.general` trên Galaxy và muốn dùng module `ufw`. Trong playbook, nên gọi `community.general` hay `community.general.ufw`?

**Gợi ý:** `community.general` là tên collection để cài; `community.general.ufw` là FQCN của module trong task. Kiểm tra bằng `ansible-doc -t module community.general.ufw` sau khi cài.

### Bài tập C — Đánh giá tương thích

**Đề:** Collection mới nhất tìm thấy yêu cầu bản `ansible-core` mới hơn môi trường hiện tại. Có nên cài ngay bản mới nhất lên production?

**Gợi ý:** Không. Kiểm tra tài liệu phiên bản, chọn bản tương thích đã được phép sử dụng hoặc lên kế hoạch nâng cấp và kiểm thử toàn bộ. Ghi chính xác bản đã chọn trong `requirements.yml`.

### Bài tập D — Tái tạo nhiều môi trường

**Đề:** Dev cài một bản collection từ Galaxy, staging cài một bản khác từ Hub, còn production dùng execution environment cũ. Cùng playbook cho kết quả không giống nhau. Cần kiểm tra gì?

**Gợi ý:** So sánh FQCN, phiên bản thực sự được nạp, registry nguồn, `requirements.yml`, đường dẫn collection, phiên bản `ansible-core` và image execution environment. Khóa và triển khai cùng bộ nội dung đã kiểm thử theo quy trình của tổ chức.

## 11. Checklist trước khi sử dụng nội dung đã tìm

- [ ] Đã xác định rõ nhu cầu và loại nội dung cần tìm: collection, module, role hoặc plugin.
- [ ] Đã chọn registry phù hợp chính sách: Galaxy công khai, Automation Hub hoặc private Hub.
- [ ] Đã kiểm tra namespace, publisher và tên FQCN thực tế.
- [ ] Đã đọc tài liệu **đúng phiên bản** và yêu cầu tương thích.
- [ ] Đã xác minh phụ thuộc, điều kiện xác thực, giấy phép và mức hỗ trợ nếu áp dụng.
- [ ] Đã chọn, ghi lại và khóa phiên bản phù hợp trong `requirements.yml`.
- [ ] Đã kiểm tra cài đặt bằng `ansible-galaxy collection list` và tài liệu bằng `ansible-doc`.
- [ ] Đã thử playbook trên môi trường đại diện và xem xét thay đổi trước khi áp dụng lên nhiều máy.

**Kết luận:** Tìm được một collection chỉ là bước khám phá. Khả năng vận hành nhất quán đến từ việc **tìm đúng nguồn, đọc đúng bản, xác minh đúng module/role, quản lý phiên bản và thử nghiệm với hệ thống đích**. Quy trình này giúp tận dụng Ansible Galaxy và Automation Hub mà vẫn giữ được khả năng kiểm soát cấu hình hạ tầng.
