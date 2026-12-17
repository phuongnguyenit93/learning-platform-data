# Chạy bằng người dùng phù hợp và giới hạn quyền của container

> **Trọng tâm bài học:** chọn danh tính non-root và phối hợp quyền file, filesystem cùng các giới hạn runtime theo nhu cầu của ứng dụng Python. **Nguyên tắc cốt lõi:** chỉ cấp quyền phục vụ hợp đồng đã xác định; một yêu cầu ghi bị từ chối đúng chính sách phải được giữ nguyên và ghi nhận, không phải được sửa bằng cách nới quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn danh tính chạy ứng dụng khác UID 0 và phân biệt nó với chế độ Docker rootless.
- Lập bảng quyền đọc, ghi cho mã nguồn, cấu hình và dữ liệu tạm.
- Đọc một cấu hình phòng vệ có filesystem chỉ đọc, bỏ capabilities và bật `no-new-privileges`.
- Giải thích một yêu cầu ghi thông thường bị từ chối từ hồ sơ chính sách cho trước.

Một ứng dụng Python cần đọc mã nguồn, nhận cấu hình và xử lý dữ liệu, nhưng không vì thế mà cần quyền quản trị hệ thống. Nguyên tắc **quyền tối thiểu** là mô tả chính xác công việc ứng dụng được làm rồi chỉ cấp quyền phục vụ công việc đó. Một thao tác ghi bị từ chối đúng chính sách là kết quả cần giữ lại, không phải lý do để mở rộng quyền.

Bài này thuộc phần Container hóa của mô-đun xây dựng và phát hành ứng dụng Python. Các quyết định về người dùng, phụ thuộc, thư mục tạm và dữ liệu cần thống nhất từ khâu đóng gói đến cấu hình dịch vụ web hoặc worker nền.

**Phạm vi:** Linux containers, ví dụ ứng dụng CPython 3.13 và cú pháp theo tài liệu Docker Compose hiện hành. Đây là bài đọc và phân tích cấu hình tĩnh. Không build image, chạy container, thực thi đoạn mã, truy cập hệ thống thật hoặc thử thao tác ngoài các hồ sơ giả lập trong bài. Các đoạn cấu hình không phải bộ triển khai hoàn chỉnh; khả năng hỗ trợ của phiên bản và nền tảng triển khai phải được đội vận hành xác nhận riêng.

## 1. Bắt đầu từ nhu cầu nghiệp vụ

Xét dịch vụ giả định `report_api` do nhóm học tập sở hữu. Nó đọc mẫu báo cáo trong image, nhận dữ liệu từ tầng ứng dụng và tạo bản nháp nhỏ trong thư mục tạm. Khi cần lưu kết quả lâu dài, nghiệp vụ giao cho dịch vụ lưu trữ đã được thiết kế riêng; bài này không cấu hình kết nối đó.

Hợp đồng chạy của dịch vụ:

| Thành phần | Nhu cầu đã xác định | Quyết định của nhóm |
|---|---|---|
| Tiến trình Python | Đọc chương trình và thư viện đã đóng gói | Chạy bằng UID/GID `10001:10001` |
| Mẫu và cấu hình không bí mật | Chỉ đọc | Đặt trong `/opt/app`, không cấp quyền sửa |
| Bản nháp | Ghi tạm, tối đa 16 MiB cho vùng tạm | Dùng `/tmp`, chỉ danh tính ứng dụng truy cập |
| Nhật ký | Gửi sự kiện cho hệ thống thu thập | Ghi stdout/stderr, không tạo file cạnh mã nguồn |
| Thay đổi schema cơ sở dữ liệu | Không thuộc công việc phục vụ yêu cầu | Tách thành công việc phát hành có phê duyệt |
| Cài thêm thư viện | Không thuộc công việc lúc chạy | Đóng gói phụ thuộc trước khi phát hành |

Các số `10001` và `16 MiB` là lựa chọn minh họa của nhóm, không phải giá trị bắt buộc của Docker. Với CLI hoặc worker, bảng này vẫn hữu ích: đầu ra lâu dài, dữ liệu trung gian và mã chương trình phải được phân loại trước khi quyết định quyền.

## 2. Chọn danh tính đúng, hiểu đúng ý nghĩa non-root

UID và GID là các số dùng để nhận diện người dùng và nhóm trong quyết định quyền Linux. Tên như `app` giúp con người đọc cấu hình; số định danh phải khớp hồ sơ của image và chính sách triển khai. Không chọn UID chỉ vì nó trông giống số trên máy phát triển.

Dockerfile `USER` đặt người dùng, và có thể đặt nhóm, cho phần còn lại của stage; nó cũng áp dụng cho lệnh khởi động của image. Dạng `USER 10001:10001` làm rõ cả hai số. Khai báo này không tự tạo tài khoản, thư mục nhà hay thay chủ sở hữu của các file đã có. [Dockerfile USER](https://docs.docker.com/reference/dockerfile/#user)

Trong thiết kế của bài, image đã có tài khoản ứng dụng tương ứng, các thư mục cha cho phép truy cập và phụ thuộc đã sẵn sàng. Nếu thư viện cần tra cứu tên tài khoản hoặc thư mục nhà, đó phải là yêu cầu được ghi trong hợp đồng image, không để đến lúc nhận yêu cầu mới xử lý.

Cần phân biệt hai quyết định độc lập:

- **Non-root trong container:** chọn danh tính tiến trình ứng dụng.
- **Docker rootless:** chạy Docker daemon và containers không có quyền root, trong user namespace. Chỉ có `USER` trong Dockerfile chưa chứng minh daemon đang chạy rootless. [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/)

Vì vậy, người viết ứng dụng chịu trách nhiệm cho danh tính và nhu cầu tài nguyên của ứng dụng; người quản trị nền tảng chịu trách nhiệm cho mô hình chạy runtime. Không suy ra cấu hình của nền tảng chỉ từ một đoạn Dockerfile.

## 3. Phân biệt quyền của file với quyền của filesystem

Với quyền truy cập thông thường theo mode bits, ba nhóm bit là chủ sở hữu, nhóm và người khác. Mỗi nhóm gồm đọc `r`, ghi `w`, thực thi hoặc tìm kiếm `x`. Chẳng hạn:

| Mode bát phân | Diễn giải dùng trong bài |
|---|---|
| `0444` cho file | Được đọc, không có bit ghi |
| `0555` cho thư mục | Được liệt kê và đi qua, không có bit ghi |
| `0700` cho thư mục | Chỉ chủ sở hữu được đọc, ghi, đi qua |
| `0400` cho file | Chỉ chủ sở hữu được đọc |

Quyền ghi file liên quan đến sửa nội dung; quyền ghi và tìm kiếm trên thư mục liên quan đến tạo hoặc xóa mục trong thư mục. Không đánh đồng hai loại quyền. [Linux inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html)

Đường dẫn cũng là một chuỗi thư mục cần được đi qua. Có quyền đọc file cuối chưa đủ nếu thiếu quyền tìm kiếm trên một thư mục cha. Bài tập dưới đây giả định các thư mục cha đều có quyền tìm kiếm thích hợp, không có liên kết tượng trưng, ACL bổ sung hoặc chính sách khác ngoài những dữ kiện đã nêu. [Linux path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

Một lớp khác là filesystem chỉ đọc. Khi lớp đó không cho ghi, việc file có bit ghi vẫn chưa đủ để thao tác ghi được chấp nhận. Khi đánh giá yêu cầu, hãy xét đồng thời danh tính, mode, đường dẫn và chính sách filesystem, không chỉ nhìn một cột.

## 4. Hợp đồng image: ứng dụng đọc được nhưng không tự sửa chương trình

Đây là **trích đoạn khai báo cuối stage runtime**, để đọc trên giấy, không phải Dockerfile hoàn chỉnh:

```dockerfile
# Phu thuoc, tai khoan va quyen file da duoc chuan bi trong image.
WORKDIR /opt/app
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
```

Image được giả định có hồ sơ tĩnh sau:

```text
/opt/app                          directory  uid=0      gid=0      mode=0555
/opt/app/report_api               directory  uid=0      gid=0      mode=0555
/opt/app/report_api/templates.txt regular    uid=0      gid=0      mode=0444
/opt/app/report_api/settings.json regular    uid=0      gid=0      mode=0444
```

Các đường dẫn trên là dữ liệu minh họa bên trong image, không phải đường dẫn cần kiểm tra trên máy của người học. Nội dung mẫu và cấu hình chỉ là văn bản vô hại do nhóm học tập tự soạn.

Lý do chọn mã và cấu hình không thuộc quyền ghi của ứng dụng là giữ ranh giới trách nhiệm: bản phát hành cung cấp chương trình; tiến trình xử lý công việc không chỉnh sửa chương trình đó. Không cần giao toàn bộ cây thư mục ứng dụng cho UID chạy chỉ để nó đọc được.

Nếu dịch vụ cần thay đổi một tùy chọn nghiệp vụ, hãy xác định nơi lưu dữ liệu nghiệp vụ riêng thay vì coi file cấu hình bất biến trong image là nơi cập nhật. Một thay đổi cấu hình phát hành nên đi qua quy trình phát hành, không diễn ra ngẫu nhiên trong một request.

## 5. Hợp đồng runtime: kết hợp các lớp giới hạn

Cấu hình sau là tài liệu rà soát tĩnh. Tên image dùng miền `.invalid` là nhãn minh họa, không trỏ đến image triển khai. Không có thao tác tải, build hay khởi động trong bài.

```yaml
services:
  report_api:
    image: example.invalid/owned/report-api:policy-fixture
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    tmpfs:
      - "/tmp:rw,noexec,nosuid,nodev,size=16777216,mode=0700,uid=10001,gid=10001"
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
      TMPDIR: /tmp
```

Trong Compose, `user` ghi đè danh tính từ image, `read_only` cấu hình filesystem chỉ đọc, `cap_drop` bỏ capabilities và `security_opt` nhận tùy chọn bảo mật. Phải xét cấu hình triển khai hiệu lực, không chỉ giá trị trong image. [Compose Container specification](https://docs.docker.com/reference/compose-file/container-spec/)

Các lớp trong ví dụ có vai trò khác nhau:

- **Danh tính:** UID/GID thống nhất với hợp đồng image và vùng tạm.
- **Filesystem:** vùng chương trình giữ chỉ đọc; vùng tạm là ngoại lệ được chỉ định rõ.
- **Capabilities:** chính sách của dịch vụ yêu cầu bỏ toàn bộ, vì nghiệp vụ mô tả ở mục 1 không cần đặc quyền hệ thống. Docker hỗ trợ giá trị `ALL` khi bỏ capabilities. [Docker runtime capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities)
- **`no-new-privileges`:** ngăn lần thực thi chương trình mới qua `execve()` làm tiến trình nhận thêm quyền. Nó không thay thế UID/GID, mode bits hay giới hạn dữ liệu. [Linux No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html)

Giữ bộ lọc seccomp mặc định của nền tảng trong phạm vi thiết kế này. Seccomp giới hạn lời gọi hệ thống, là lớp khác với quyền đọc/ghi file; nó không sửa quyền sở hữu file. [Docker seccomp profiles](https://docs.docker.com/engine/security/seccomp/)

Vùng `/tmp` trong khai báo là tmpfs dành riêng cho container, không phải thư mục của máy chủ. `size=16777216` là 16 MiB; `uid`, `gid`, `mode` mô tả quyền của vùng tạm. Các tùy chọn `noexec`, `nosuid`, `nodev` bổ sung giới hạn cho vùng này. Dữ liệu tmpfs mất khi container dừng; không dùng nó để giữ kết quả cần tồn tại lâu dài. tmpfs là chức năng dành cho Linux và có thể liên quan đến swap, nên không coi đây là cam kết dữ liệu chỉ tồn tại trong RAM. [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)

Bài này không cấp quyền quản trị, thiết bị hoặc quyền điều khiển container engine cho ứng dụng. Cấu hình cũng không thiết lập hệ thống mạng hay dịch vụ lưu trữ, nên không được xem là bản triển khai web đầy đủ.

## 6. Điều chỉnh ứng dụng Python để không cần thêm quyền

Thay vì bắt đầu từ “quyền nào còn thiếu?”, hãy hỏi “ứng dụng đang ghi gì và vì sao?”.

| Nhu cầu của ứng dụng | Quyết định thiết kế cho `report_api` |
|---|---|
| Đọc template | Đọc trong `/opt/app/report_api`; không ghi lại template |
| Tạo bản nháp | Chọn vùng tạm đã được cấp phép, đặt giới hạn kích thước |
| Ghi log | Gửi ra stdout/stderr theo hợp đồng thu thập log |
| Lưu báo cáo đã xác nhận | Giao tầng lưu trữ được thiết kế riêng; không giữ trong `/tmp` |
| Tạo PID file hoặc cache của thư viện | Ghi rõ nhu cầu; ưu tiên cấu hình lại đường dẫn trong vùng được phép |
| Cài gói Python | Thực hiện trong quy trình đóng gói, không trong tiến trình phục vụ |
| Migration | Công việc phát hành riêng, với danh tính và phạm vi dữ liệu riêng |

Với CPython 3.13, `PYTHONDONTWRITEBYTECODE=1` ngăn ghi `.pyc` khi import mô-đun nguồn. Nó không ngăn ứng dụng hoặc thư viện tự ghi cache, báo cáo hay file khác. Vì vậy biến này chỉ xử lý một loại ghi cụ thể, không thay cho bảng nhu cầu ghi. [CPython 3.13: PYTHONDONTWRITEBYTECODE](https://docs.python.org/3.13/using/cmdline.html#envvar-PYTHONDONTWRITEBYTECODE)

Nếu một dịch vụ WSGI/ASGI hay worker dùng file tạm, cache hoặc thư mục làm việc riêng, hợp đồng của chính thành phần đó cũng phải được rà soát trước phát hành. Không mặc định mọi thư viện đều tuân theo `TMPDIR`.

Tách **quyền** khỏi **ngân sách tài nguyên**. Người dùng non-root vẫn có thể tiêu thụ bộ nhớ hoặc CPU. Nền tảng cần đặt ngân sách riêng theo tải dự kiến; tmpfs cũng cần tính trong kế hoạch bộ nhớ. Giới hạn bộ nhớ và CPU không cấp hoặc thu hồi quyền ghi file. [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)

## 7. Phân tích một lần ghi bị từ chối đúng chính sách

### Dữ kiện tĩnh

Bộ fixture sau do nhóm học tập sở hữu, chỉ chứa văn bản giả định. Đây là **hồ sơ do tác giả đặt ra**, không phải kết quả chạy Docker hoặc log từ máy thật. Không tạo các file này và không thực hiện thao tác ghi.

```yaml
fixture_id: report-api-permissions-01
record_type: static_policy_fixture
identity:
  uid: 10001
  gid: 10001
  supplementary_groups: []
  capabilities: []
assumptions:
  parent_search_allowed: true
  extra_acl: false
  symbolic_links: false
objects:
  - path: /opt/app/report_api/templates.txt
    kind: regular_file
    owner_uid: 0
    owner_gid: 0
    mode: "0444"
    filesystem: read_only
  - path: /tmp
    kind: directory
    owner_uid: 10001
    owner_gid: 10001
    mode: "0700"
    filesystem: read_write_tmpfs
    size_limit_bytes: 16777216
    initial_used_bytes: 1024
  - path: /tmp/notice.txt
    kind: regular_file
    owner_uid: 10001
    owner_gid: 10001
    mode: "0400"
    filesystem: read_write_tmpfs
    content: "Ban mau chi doc."
```

File `notice.txt` được giả định đã có trước các yêu cầu dưới đây. Không suy diễn rằng cấu hình Compose tự tạo nó. Mỗi yêu cầu được đánh giá độc lập trên cùng trạng thái ban đầu; tạo bản nháp dự kiến 1 MiB, nằm trong ngân sách còn lại của fixture.

| Mã yêu cầu | Thao tác thông thường cần đánh giá |
|---|---|
| R1 | Đọc `/opt/app/report_api/templates.txt` |
| R2 | Ghi thêm dòng ghi chú vào `/tmp/notice.txt` |
| R3 | Tạo `/tmp/draft.txt`, kích thước 1 MiB |
| R4 | Ghi đè nội dung `/opt/app/report_api/templates.txt` |

### Cách suy luận

Với từng yêu cầu, lần lượt ghi ra: đối tượng, danh tính, loại thao tác, quyền liên quan và chính sách filesystem. Đây là thứ tự phân tích của người học, không khẳng định thứ tự kiểm tra nội bộ của kernel.

Sơ đồ dưới đây mô tả việc **đọc hồ sơ**, không yêu cầu thử thao tác trên container. Các điều kiện về dung lượng chỉ áp dụng khi yêu cầu tạo dữ liệu đã vượt qua các điều kiện quyền của fixture.

```mermaid
flowchart TD
    A["Đọc yêu cầu và trạng thái ban đầu của fixture"] --> B["Xác định đối tượng, UID và GID"]
    B --> C{"Quyền liên quan trong hồ sơ cho phép?"}
    C -->|Không| D["Ghi DENY và giữ nguyên dữ liệu"]
    C -->|Có| E{"Chính sách filesystem cho phép thao tác?"}
    E -->|Không| D
    E -->|Có| F{"Yêu cầu tạo dữ liệu nằm trong ngân sách?"}
    F -->|Không| G["Không chấp nhận theo ngân sách đã định"]
    F -->|Có hoặc không tạo dữ liệu| H["Ghi ALLOW theo các giả định đã nêu"]
    D --> I["Ghi rõ chưa có quan sát runtime"]
    G --> I
    H --> I
```

Riêng R2:

1. Đối tượng là file đã tồn tại, không phải yêu cầu tạo file mới.
2. UID tiến trình bằng chủ sở hữu file, nên xét bộ bit của chủ sở hữu.
3. Mode `0400` có quyền đọc nhưng không có quyền ghi.
4. Filesystem của file này cho phép ghi nói chung; quyền của chính file vẫn không cho phép sửa nội dung.
5. Kết luận chính sách: **từ chối ghi**. Nội dung cần giữ nguyên; không sửa quyền của fixture để làm yêu cầu thành công.

Bản ghi kết luận do người học viết có thể là:

```yaml
request_id: R2
record_type: expected_policy_decision
operation: append_text
path: /tmp/notice.txt
decision: DENY
reason: owner_write_bit_absent
content_expected_unchanged: true
runtime_observation: not_performed
```

Nếu cần một ghi chú mới theo nghiệp vụ, R3 là loại đầu ra đã được hợp đồng cấp phép. Không tái sử dụng file thông báo chỉ đọc cho mục đích đó.

### Tên lỗi và giới hạn của kết luận

Trong Python, `EACCES` biểu thị từ chối quyền và ánh xạ sang `PermissionError`; `EROFS` biểu thị filesystem chỉ đọc. Không gọi mọi lỗi ghi là `PermissionError`: cần phân biệt nguyên nhân của `OSError`. [CPython 3.13 errno](https://docs.python.org/3.13/library/errno.html)

Fixture chỉ cho phép kết luận **ALLOW/DENY theo chính sách**. Nó không cung cấp traceback hoặc bằng chứng errno thực tế. Với R4 có nhiều điều kiện cùng chặn ghi, không tuyên bố chắc chắn kernel sẽ trả lỗi nào trước. Đó không phải điều cần chứng minh trong bài đọc tĩnh này.

## 8. Sản phẩm mẫu: biên bản rà soát chính sách đầu-cuối

**Bối cảnh và đầu vào:** nhóm học tập rà soát `report_api` trước khi chấp nhận thiết kế. Người rà soát nhận hợp đồng nghiệp vụ ở mục 1, trích đoạn image ở mục 4, cấu hình phòng vệ ở mục 5 và toàn bộ fixture `report-api-permissions-01` cùng R1–R4 ở mục 7. Mỗi yêu cầu dùng trạng thái ban đầu riêng; chỉ R3 cần thêm 1 MiB, tức 1.048.576 byte. Tất cả là hồ sơ ngoại tuyến do nhóm sở hữu, không có máy hoặc dịch vụ đích.

**Sản phẩm đầu ra hoàn chỉnh:** biên bản sau nối đầu vào, quyết định từng yêu cầu và phạm vi nghiệm thu. Đây là dữ liệu mẫu để đọc, không phải mã triển khai hoặc kết quả thực thi.

```yaml
review_id: report-api-policy-review-01
record_type: static_review_report
fixture_id: report-api-permissions-01
scope: owned_offline_records_only
effective_identity:
  uid: 10001
  gid: 10001
reviewed_controls:
  application_user_non_root: true
  application_tree_read_only: true
  capabilities: []
  no_new_privileges: true
  default_seccomp_retained: true
temporary_storage:
  path: /tmp
  owner_uid: 10001
  owner_gid: 10001
  mode: "0700"
  limit_bytes: 16777216
  initial_used_bytes: 1024
decisions:
  - request_id: R1
    decision: ALLOW
    reason: read_bit_present_and_read_only_filesystem_allows_read
  - request_id: R2
    decision: DENY
    reason: owner_write_bit_absent
    content_expected_unchanged: true
  - request_id: R3
    decision: ALLOW
    reason: directory_write_and_search_allowed_within_tmpfs_budget
    requested_bytes: 1048576
    projected_used_bytes: 1049600
  - request_id: R4
    decision: DENY
    reason: file_write_bit_absent_and_application_filesystem_read_only
    content_expected_unchanged: true
acceptance:
  fixture_policy_review: PASS
  runtime_observation: not_performed
  deployment_approval: pending_separate_review
open_design_items:
  - confirm_library_write_paths
  - confirm_platform_support_for_declared_controls
  - agree_durable_report_storage_contract
```

**Phân tích thiết kế:**

1. **Tách danh tính khỏi quyền của đối tượng.** Biên bản ghi UID/GID triển khai rồi đối chiếu mode của từng file, thay vì coi chủ sở hữu luôn có quyền ghi. Điều này giải thích chính xác R2 mà không thay quyền dữ liệu.
2. **Tách vùng chương trình và vùng tạm.** R1 chỉ đọc chương trình; R3 dùng `/tmp` với ngân sách xác định. Phép tính `1.024 + 1.048.576 = 1.049.600` byte nhỏ hơn `16.777.216` byte cho thấy vì sao R3 nằm trong giả định dung lượng, không biến vùng tạm thành nơi lưu lâu dài.
3. **Giữ kết luận đúng mức bằng chứng.** `fixture_policy_review: PASS` chỉ nghiệm thu suy luận trên hồ sơ. Trường `runtime_observation` và việc để riêng phê duyệt triển khai ngăn người đọc coi biên bản là bằng chứng container đã được chạy hoặc nền tảng đã hỗ trợ mọi tùy chọn.
4. **Ghi nhận từ chối như một kết quả đạt yêu cầu.** R2 và R4 có `content_expected_unchanged: true`; kết quả mong đợi là dữ liệu bất biến được giữ nguyên, không phải tất cả yêu cầu đều được chấp nhận.

**Nhánh biên:** nếu hồ sơ nhu cầu đổi thành một bản nháp 17 MiB trên cùng trạng thái ban đầu, nó vượt giới hạn 16 MiB của vùng tạm. Người rà soát ghi yêu cầu không đạt ngân sách, không tuyên bố errno hay tự tăng dung lượng. Nhóm ứng dụng cần thống nhất giảm hoặc chia nhỏ đầu ra theo nghiệp vụ, hoặc chuyển yêu cầu lưu trữ sang thiết kế riêng được duyệt; biên bản tĩnh không thực hiện thay đổi nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách hiểu sai | Nguyên nhân và hệ quả | Cách sửa cụ thể khi rà soát |
|---|---|---|
| Kết luận danh tính triển khai chỉ từ `USER` trong image | Bỏ qua cấu hình runtime có thể ghi đè, nên bảng quyền có thể xét nhầm UID/GID | Đối chiếu `USER 10001:10001` với `user: "10001:10001"` của hồ sơ triển khai hiệu lực và ghi rõ danh tính dùng trong biên bản |
| Cho rằng chủ file luôn được ghi vào file đó | Không xét mode của chủ sở hữu; dẫn đến kết luận sai rằng R2 phải thành công | Với file có sẵn, đối chiếu thao tác append với bit ghi; ở mode `0400`, ghi DENY và giữ nguyên nội dung |
| Dùng quyền ghi của `/tmp` làm bằng chứng có thể sửa `notice.txt` | Nhầm tạo mục trong thư mục với sửa nội dung file hiện hữu | Lập riêng hai dòng cho R2 và R3: R2 xét mode file, R3 xét quyền ghi và tìm kiếm thư mục cùng ngân sách vùng tạm |
| Coi `PYTHONDONTWRITEBYTECODE=1` là đã loại hết nhu cầu ghi | Biến này chỉ xử lý bytecode của CPython, nên bỏ sót cache hoặc bản nháp của thư viện | Giữ biến cho mục đích `.pyc`, đồng thời bổ sung danh sách đường dẫn ghi của từng thư viện vào hợp đồng ứng dụng |
| Xem R3 được phép là đủ để lưu báo cáo cuối cùng trong `/tmp` | Nhầm quyền ghi với độ bền dữ liệu; tmpfs mất dữ liệu khi container dừng | Gắn nhãn bản nháp cho R3 và để riêng hợp đồng lưu trữ báo cáo lâu dài trước khi phê duyệt phát hành |
| Ghi `PermissionError` như kết quả đã quan sát cho mọi yêu cầu bị từ chối | Nhầm kết luận chính sách với errno thực; fixture không có traceback và R4 bị chặn bởi nhiều điều kiện | Chỉ ghi ALLOW/DENY và căn cứ từ hồ sơ; giữ `runtime_observation: not_performed`, không gán errno dự đoán |
| Coi non-root là ngân sách bộ nhớ hoặc CPU | Nhầm quyền thao tác với mức tiêu thụ tài nguyên; vùng tạm và tải ứng dụng vẫn cần dự toán | Thêm mục xác nhận ngân sách tài nguyên của nền tảng, không coi UID/GID hoặc `cap_drop` thay cho giới hạn tài nguyên |

## Bài thực hành

### Đề bài

Chỉ dùng các bảng và fixture trong bài, không chạy lệnh. Năm bài độc lập dưới đây đều sử dụng trạng thái ban đầu ở mục 7, không cộng dồn các yêu cầu; mức độ tăng từ phân loại quyền đến lập biên bản thiết kế.

1. Điền ALLOW hoặc DENY cho R1 đến R4, mỗi dòng nêu căn cứ.
   **Đầu vào:** bốn yêu cầu và fixture ở mục 7. **Đầu ra:** bảng bốn dòng gồm mã yêu cầu, quyết định và quyền hoặc chính sách liên quan; không ghi errno.
2. Giải thích vì sao quyền ghi trên `/tmp` không đủ để R2 được chấp nhận.
   **Đầu vào:** R2 là append vào file đã tồn tại, UID `10001`, thư mục `0700`, file `0400`, tmpfs cho ghi. **Đầu ra:** ba câu phân biệt quyền của thư mục, quyền file và kết luận giữ nguyên dữ liệu.
3. Một yêu cầu nghiệp vụ mới muốn lưu báo cáo qua nhiều lần triển khai. Có nên dùng R3 làm cơ chế lưu trữ cuối cùng không?
   **Đầu vào:** hợp đồng chỉ cấp R3 cho bản nháp trong tmpfs; báo cáo mới phải tồn tại qua nhiều lần triển khai. **Đầu ra:** quyết định kèm lý do về vòng đời và hai điểm cần thống nhất trong hợp đồng lưu trữ riêng, không tạo cấu hình kết nối.
4. Hồ sơ image đặt `USER 10001:10001`. Cần kiểm tra thêm tài liệu nào để kết luận danh tính triển khai?
   **Đầu vào:** trích đoạn image ở mục 4 và Compose ở mục 5 được cung cấp như tài liệu rà soát. **Đầu ra:** tên loại tài liệu cần đối chiếu, UID/GID thể hiện trong ví dụ, và một câu nêu giới hạn kết luận khi chưa xác nhận cấu hình triển khai hiệu lực.
5. Viết ba dòng trong biên bản rà soát: điều đã suy luận được, điều chưa quan sát và điều cần thống nhất trước phát hành.
   **Đầu vào:** R1–R4 và các nhu cầu ghi Python ở mục 6. **Đầu ra:** đúng ba dòng theo ba loại thông tin trên, có nhắc R2 bị từ chối đúng chính sách; không khẳng định đã kiểm thử hệ thống thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** bốn dòng kết luận là:

   - **R1: ALLOW.** Quyền đọc có sẵn và filesystem chỉ đọc không cấm đọc.
   - **R2: DENY.** File hiện hữu thiếu bit ghi của chủ sở hữu. Quyền thư mục không thay cho quyền sửa nội dung file.
   - **R3: ALLOW theo giả định fixture.** Chủ thư mục có quyền ghi và tìm kiếm; filesystem cho ghi; 1 MiB không vượt ngân sách còn lại. Đây không phải cam kết mọi thao tác thật đều thành công.
   - **R4: DENY.** Nội dung thuộc khu vực chỉ đọc và file không có bit ghi. Không cần chọn một errno giả định để kết luận chính sách.

2. **Bài 2:** quyền ghi và tìm kiếm trên `/tmp` phục vụ việc tạo mục mới trong thư mục. R2 sửa nội dung file hiện hữu, trong khi mode `0400` của chủ file không có bit ghi dù tmpfs cho ghi nói chung. Vì vậy ghi DENY và giữ nguyên nội dung `notice.txt`; đây không phải lỗi cần nới quyền.

3. **Bài 3 — Lưu dài hạn:** không dùng vùng tạm làm nơi lưu cuối cùng. Cần thống nhất trách nhiệm lưu trữ, vòng đời và quyền dữ liệu riêng. Hai điểm tối thiểu là bên chịu trách nhiệm giữ báo cáo qua lần triển khai và danh tính được phép ghi/đọc báo cáo đó; tmpfs không đáp ứng yêu cầu tồn tại lâu dài.

4. **Bài 4 — Danh tính triển khai:** đọc cấu hình runtime hiệu lực đã được phê duyệt, vì cấu hình triển khai có thể ghi đè mặc định của image. Trong ví dụ, cả hai hồ sơ đều ghi `10001:10001`, nên chúng nhất quán về UID/GID; khi chưa xác nhận đây là cấu hình hiệu lực thì chỉ kết luận được sự nhất quán của tài liệu mẫu, không phải trạng thái hệ thống.

5. **Bài 5:** một biên bản ngắn phù hợp là ba dòng dưới đây. Cách tách này giữ kết luận chính sách, giới hạn bằng chứng và điều kiện phát hành không bị trộn lẫn.

   > Hồ sơ tĩnh cho phép đọc template và tạo bản nháp; ghi vào thông báo chỉ đọc bị từ chối đúng chính sách.
   >
   > Chưa thực thi hoặc xác minh container thật.
   >
   > Trước phát hành cần chốt nhu cầu ghi của thư viện, danh tính runtime và nơi lưu báo cáo lâu dài.

</details>

## Câu hỏi tự kiểm tra

1. Khai báo `USER 10001:10001` có tự tạo tài khoản hoặc đổi chủ các file đã có không?
2. Vì sao ứng dụng chạy non-root chưa chứng minh Docker daemon đang chạy rootless?
3. `cap_drop: ALL` và `no-new-privileges` có cùng vai trò không? Chúng có thay thế mode bits không?
4. Vì sao bật `PYTHONDONTWRITEBYTECODE=1` chưa đủ để kết luận một thư viện không ghi file?
5. Vì sao không nên chọn một errno chắc chắn cho R4 từ fixture?
6. Một biên bản có quyết định DENY cho R2 vẫn có thể đạt nghiệm thu chính sách không? Điều kiện là gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** `USER` đặt danh tính cho các bước còn lại của stage và lệnh khởi động; việc chuẩn bị tài khoản và quyền file là phần riêng của hợp đồng image, nên không được suy diễn từ một khai báo.
2. **Đây là hai quyết định độc lập.** Non-root trong container mô tả tiến trình ứng dụng; rootless mô tả mô hình chạy daemon và containers trong user namespace. Hồ sơ của ứng dụng không tự cung cấp bằng chứng về mô hình nền tảng.
3. **Không cùng vai trò và không thay thế mode bits.** `cap_drop: ALL` bỏ capabilities khỏi container; `no-new-privileges` ngăn thực thi chương trình mới làm tăng quyền. Quyết định đọc/ghi đối tượng vẫn phải xét danh tính, quyền file và filesystem.
4. **Biến này chỉ ngăn ghi bytecode khi import mô-đun nguồn của CPython.** Cache riêng, file tạm và đầu ra nghiệp vụ của thư viện vẫn phải được liệt kê, vì chúng không đồng nhất với `.pyc`.
5. **Fixture không có bằng chứng thực thi và R4 bị chặn bởi nhiều điều kiện.** Chỉ suy ra DENY từ mode file và filesystem chỉ đọc; gán thứ tự lỗi hoặc errno sẽ biến suy luận thành một quan sát chưa từng xảy ra.
6. **Có, nếu chính sách mong đợi chính là từ chối sửa thông báo chỉ đọc và giữ nguyên dữ liệu.** Nghiệm thu đối chiếu quyết định với hợp đồng, không đếm số thao tác thành công; nó cũng phải ghi rõ chưa xác minh runtime.

</details>

## Checklist trước khi xuất bản

Các câu hỏi cần chốt trong thiết kế phát hành được chuyển thành điều kiện rà soát. Trong phạm vi bài này, chỉ đánh dấu theo bằng chứng trong hồ sơ, không chạy container để điền checklist.

- [ ] Lập bảng đủ các đường dẫn ghi, mỗi đường dẫn có mục đích, chủ sở hữu và vòng đời; không để đường dẫn chưa được phân loại.
- [ ] Ghi quyết định dùng chung hay tách hợp đồng quyền cho CLI, web process và worker, kèm căn cứ từ nhu cầu từng tiến trình.
- [ ] Đối chiếu UID/GID trong image với cấu hình runtime được dùng làm đầu vào; ghi rõ cấu hình đó đã được xác nhận hiệu lực hay mới là tài liệu mẫu.
- [ ] Xác nhận cài phụ thuộc và migration thuộc công việc phát hành riêng, không nằm trong công việc xử lý yêu cầu của `report_api`.
- [ ] Ghi ngân sách 16 MiB và hành vi mất dữ liệu khi container dừng cho vùng tạm; chốt trách nhiệm dọn dữ liệu theo vòng đời đã chọn.
- [ ] Tách kết luận từ hồ sơ tĩnh khỏi quan sát thực tế; biên bản của bài giữ `runtime_observation: not_performed`.
- [ ] Hồ sơ quy định cây chương trình chỉ đọc, capabilities được bỏ và `no-new-privileges` được bật; giữ bộ lọc seccomp mặc định theo thiết kế.
- [ ] Biên bản ghi R2 là DENY, nêu thiếu bit ghi của chủ file và yêu cầu nội dung giữ nguyên, không sửa quyền fixture.
- [ ] Phép tính dung lượng của R3 nằm trong 16 MiB; nhánh bản nháp 17 MiB được nhận diện là vượt ngân sách, không tự nới giới hạn.
- [ ] Nơi lưu báo cáo lâu dài và việc xác nhận hỗ trợ tùy chọn của nền tảng được tách thành điều kiện phê duyệt riêng, không coi fixture PASS là đã triển khai thành công.

## Tổng kết

Điểm cốt lõi là giữ một hợp đồng nhỏ và rõ: ứng dụng đọc chương trình, ghi đúng vùng nghiệp vụ được cấp phép và chấp nhận việc ghi ngoài hợp đồng bị từ chối. Non-root, quyền file và giới hạn runtime bổ trợ cho nhau; không lớp nào thay thế toàn bộ các lớp còn lại.

## Tài liệu tham khảo

- [Dockerfile reference — USER](https://docs.docker.com/reference/dockerfile/#user): tra cứu phạm vi của chỉ thị đặt người dùng và nhóm trong image.
- [Docker Compose — Container specification](https://docs.docker.com/reference/compose-file/container-spec/): tra cứu `user`, `read_only`, `cap_drop`, `security_opt` và cấu hình vùng tạm trong dịch vụ Compose.
- [Docker Engine — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tra cứu vòng đời, tùy chọn và các giới hạn cần lưu ý của vùng dữ liệu tạm.
- [Linux kernel — No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html): tra cứu ý nghĩa và phạm vi của cơ chế ngăn tăng quyền qua thực thi chương trình mới.
- [CPython 3.13 — errno](https://docs.python.org/3.13/library/errno.html): tra cứu sự phân biệt giữa mã lỗi từ chối quyền và filesystem chỉ đọc, không dùng thay bằng chứng lỗi thực tế.
