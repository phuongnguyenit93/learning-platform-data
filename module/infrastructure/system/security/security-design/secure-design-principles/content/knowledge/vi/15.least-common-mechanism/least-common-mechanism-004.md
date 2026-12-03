# Shared filesystem và cross-user access

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **shared filesystem** (hệ thống tệp dùng chung) là một **common mechanism** và rủi ro khi các người dùng, tenant hoặc workload khác mức tin cậy cùng dùng cơ chế đó.
- Nhận diện tình huống **cross-user access**: chủ thể A đọc, ghi, thay thế, xóa hoặc suy ra thông tin về tệp của chủ thể B khi không được phép.
- Phân biệt kiểm soát ở **hệ điều hành/filesystem** (UID, GID, mode, ACL, mount) với **phân quyền nghiệp vụ** ở ứng dụng (principal, action, object, tenant).
- Phân tích các lỗi liên quan thư mục tạm, quyền kế thừa, tên tệp dễ đoán, symlink, hardlink, path traversal, TOCTOU, shared volume, NFS/SMB và worker dùng quyền quá rộng.
- Đề xuất kiến trúc tách vùng lưu trữ, danh tính, tiến trình và quyền truy cập để giảm cơ chế dùng chung không cần thiết.
- Thiết kế kiểm thử âm và kiểm chứng **không có truy cập hay tác dụng phụ xuyên người dùng**, kể cả khi đổi đường truy cập, chạy song song hoặc xảy ra lỗi.

## 1. Least common mechanism nhìn từ hệ thống tệp

**Least common mechanism** là nguyên tắc thiết kế an toàn khuyến khích **giảm tối đa cơ chế, trạng thái hoặc tài nguyên được chia sẻ giữa các chủ thể không cần phải tin cậy lẫn nhau**. Cơ chế dùng chung có thể trở thành đường truyền ảnh hưởng qua ranh giới: một lỗi, cấu hình rộng hoặc đặc quyền của một người có thể ảnh hưởng người khác.

Hệ thống tệp dùng chung là ví dụ rõ nét. Một ổ đĩa, thư mục, filesystem mạng hoặc volume có thể phục vụ nhiều user, tenant, container và job. Nếu mọi tiến trình cùng ghi vào một thư mục và đọc bằng cùng danh tính máy, ta có **một đường ảnh hưởng chung** giữa những chủ thể đáng lẽ cần cô lập.

**Cross-user access** là truy cập từ chủ thể này tới tệp, metadata hoặc khả năng thao tác của chủ thể khác **ngoài phạm vi được ủy quyền**. Nó có thể biểu hiện dưới nhiều dạng:

- **Đọc:** người A mở báo cáo, tệp tải lên, file tạm hoặc backup của B.
- **Ghi/thay thế:** người A sửa nội dung, thay file cấu hình hoặc tráo đầu ra của B.
- **Xóa/khóa:** người A xóa hay làm kẹt tệp của B, chiếm tên file chung.
- **Suy luận metadata:** người A biết tên tệp, dung lượng, thời điểm tạo hoặc việc một tài liệu có tồn tại.
- **Tận dụng quyền cao hơn:** người A khiến worker hoặc dịch vụ tin cậy đọc file B rồi trả kết quả cho A.

> **Điểm cốt lõi:** Việc hai người dùng cần chia sẻ một dịch vụ **không có nghĩa họ cần chia sẻ toàn bộ filesystem, quyền truy cập hoặc cùng một không gian tên ghi được**.

### Ba tình huống để phân biệt

| Tình huống | Đánh giá thiết kế |
| --- | --- |
| Hai tenant được gán thư mục riêng, quyền OS và app được kiểm soát, không đọc chéo | Có phân tách; vẫn cần kiểm tra quyền hiệu lực và đường vận hành |
| Hai user hợp tác trong cùng dự án và đã được cấp quyền đọc chung tài liệu | Chia sẻ **có chủ đích**, không phải lỗi cross-user access |
| Mọi job dùng chung thư mục tạm với mode rộng; client chỉ định tên tệp đầu ra | Nguy cơ truy cập/thay thế file của người khác và nhầm lẫn tác vụ |

Nguyên tắc không đòi nhân bản tất cả thành phần cho từng người. Nó yêu cầu **đánh giá nơi dùng chung tạo rủi ro lớn hơn lợi ích**, rồi tách biệt hoặc đặt điểm kiểm soát đủ mạnh.

## 2. Xác định tài sản, chủ thể và ranh giới tin cậy

Xét một dịch vụ SaaS cho người dùng tải hóa đơn lên, xử lý PDF và tải báo cáo đã xuất. Tất cả API và worker chạy trên một máy, dùng thư mục chung để chứa tệp gốc, thumbnail và file tạm.

**Tài sản cần bảo vệ:** bytes tệp của khách hàng, metadata, nội dung được xuất, cấu hình xử lý, log, credential và khả năng thay đổi trạng thái công việc.

**Chủ thể:** người dùng A, người dùng B, admin, API process, worker xử lý tệp, job scheduler, operator và tiến trình có thể bị chiếm do đầu vào độc hại.

**Ranh giới tin cậy:**

1. Client → API nhận ID/tên tệp/tenant do client có thể khai.
2. API → bảng metadata ánh xạ ID nghiệp vụ đến storage key.
3. API/worker → filesystem chứa dữ liệu của nhiều người.
4. Queue → worker có quyền OS hoặc service account để đọc tệp.
5. Worker → vùng đầu ra hoặc URL tải.
6. Operator/backup/indexer → các bản sao hoặc quyền quản trị filesystem.

### Sơ đồ đường dữ liệu mẫu

```mermaid
flowchart TD
    UA["User A / Tenant A"] --> API["API: authn + object-level authz"]
    UB["User B / Tenant B"] --> API
    API --> META[("Metadata / policy source")]
    API --> Q["Queue: job theo object ID"]
    Q --> WA["Worker A (quyền hạn chế)"]
    Q --> WB["Worker B (quyền hạn chế)"]
    API --> FS[("Shared filesystem / volume")]
    WA --> FS
    WB --> FS
    FS --> OUT["Vùng output / download"]
    OUT --> API
    ADM["Backup / admin service"] --> FS
```

Sơ đồ nêu **các đường cần phân tích**, không mặc định mọi luồng đều hợp lệ. Câu hỏi trọng tâm là: một tiến trình xử lý cho A có thể **đọc/ghi những gì thuộc B** chỉ vì cùng được mount chung một volume?

### Các tiêu chí nên ghi khi review

- Ai sở hữu và quản lý thư mục? UID/GID, ACL, namespace và mount nào quyết định quyền?
- Người dùng cuối có kiểm soát được **tên, đường dẫn, prefix hoặc symlink** không?
- Một service account có quyền trên toàn bộ cây tệp hay chỉ job được giao?
- Các process có thực sự tách danh tính OS, hay khác container nhưng cùng UID và cùng volume?
- Một file đã xóa hoặc job đã hoàn tất có còn nằm trong thư mục tạm, cache, backup hoặc log không?
- Nếu policy service lỗi, API/worker có tự dùng đường dẫn trên filesystem mà bỏ kiểm tra quyền nghiệp vụ không?

## 3. Cơ chế quyền filesystem: hiểu đúng phạm vi

### 3.1. POSIX owner, group và mode

Trên hệ Unix-like, tệp/thư mục thường có **owner UID**, **group GID** và các bit **read, write, execute** cho owner/group/others, cộng với ACL khi được hỗ trợ.

Ví dụ minh họa:

```text
drwx------  app-a app-a  /srv/tenant-a/
-rw-------  app-a app-a  /srv/tenant-a/invoice.pdf

drwx------  app-b app-b  /srv/tenant-b/
-rw-------  app-b app-b  /srv/tenant-b/invoice.pdf
```

Ý nghĩa cơ bản:

| Quyền | Với file | Với directory |
| --- | --- | --- |
| Read (r) | Đọc nội dung file | Liệt kê tên mục trong thư mục (còn phụ thuộc search permission) |
| Write (w) | Sửa nội dung file | Tạo/xóa/đổi tên mục trong thư mục khi có các quyền cần thiết |
| Execute (x) | Chạy file thực thi theo cơ chế OS | **Đi qua/search** thư mục để tra cứu tên bên trong |

**Bẫy quan trọng:** quyền trên **thư mục** ảnh hưởng khả năng xóa/đổi tên file. Một người không có quyền ghi vào một file vẫn có thể xóa hoặc thay thế mục đó nếu họ có quyền ghi và search trên thư mục cha, trừ các cơ chế khác như sticky bit hoặc ACL thích hợp.

Lệnh minh họa khi môi trường triển khai đã được kiểm soát:

```bash
# Chỉ là ví dụ quyền tệp trên hệ Unix; không chạy tùy tiện
# lên dữ liệu thực và không coi chmod là đủ cho multi-tenant.
chmod 700 /srv/tenant-a
chmod 600 /srv/tenant-a/invoice.pdf
```

Quyền POSIX có ý nghĩa theo **danh tính OS**. Nếu API và worker cho nhiều tenant đều chạy bằng **cùng một UID**, thì tách thư mục với `0700` nhưng cùng owner UID **không tách được giữa các tenant** ở mức OS. Khi đó phân quyền nghiệp vụ ở tầng ứng dụng vẫn là biện pháp bắt buộc; cần xem xét tách worker/danh tính/volume nếu rủi ro yêu cầu cô lập mạnh hơn.

### 3.2. Umask, ACL và quyền kế thừa

- **Umask:** tác động tới mode mặc định khi tạo tệp/thư mục; không bảo đảm các file cũ hoặc file do bên khác tạo đã được sửa đúng.
- **ACL:** có thể cấp quyền chi tiết hơn mode cơ bản; ACL mặc định trên thư mục có thể dẫn tới quyền kế thừa ngoài dự kiến.
- **Group membership:** một process có thể thuộc nhiều nhóm; cấp quyền nhóm trên thư mục dùng chung có thể làm mở phạm vi đọc/ghi cho process khác.
- **Quyền của đường dẫn cha:** ngoài file đích, mọi thành phần của đường dẫn phải được xét theo search permission và kiểm soát symlink.

### 3.3. Windows và file share mạng

Trên Windows, quyền truy cập còn chịu ảnh hưởng của **DACL/NTFS permissions**, chủ sở hữu, nhóm, quyền chia sẻ SMB và cách hệ thống ánh xạ danh tính. Không được giả định một ví dụ `chmod` của POSIX áp dụng trực tiếp.

Với NFS/SMB hoặc filesystem chia sẻ, cần kiểm tra **xác thực/mapping danh tính giữa máy khách và máy chủ**, cấu hình export/share, quyền ACL, giao thức và cache. Một thư mục gắn nhãn “private” trên client không đủ nếu server cấp quyền quá rộng hoặc ánh xạ UID/GID không nhất quán. Các biện pháp như `root_squash` trên NFS có thể giúp giảm rủi ro ở trường hợp phù hợp nhưng **không thay thế ACL và kiểm soát danh tính cho người dùng cuối**.

## 4. Những cơ chế dùng chung dễ gây cross-user access

| Cơ chế / tình huống | Lỗi thường gặp | Hậu quả |
| --- | --- | --- |
| **Thư mục temp chung** | Tên dự đoán được, mode quá rộng, bỏ sót file cũ | Tráo/đọc file giữa các job |
| **Volume mount chung** | Nhiều container cùng ghi, cùng UID hoặc GID | Job của tenant A sửa đầu ra tenant B |
| **Shared cache trên disk** | Cache key chỉ là tên tệp, thiếu principal/tenant | Trả nội dung của người khác |
| **Shared download directory** | URL ghép trực tiếp filename hoặc object ID | Đọc chéo file hoặc liệt kê tên |
| **User-controlled path** | Ghép input vào đường dẫn mà không có kiểm soát ranh giới | Path traversal, đọc/ghi ngoài thư mục dự định |
| **Symlink/hardlink** | Theo liên kết tới mục mà ứng dụng không chủ ý | Chạm file ngoài phạm vi hoặc nhầm tài sản |
| **Worker chạy quyền rộng** | Quyền OS/storage có thể đọc mọi tenant | Confused deputy, làm lộ dữ liệu qua export |
| **ACL và group chung** | Dùng group “app” cho nhiều chủ thể không tin nhau | Đọc/ghi ngoài nhu cầu thực tế |
| **Bản sao backup/indexer** | Bản gốc private, bản sao hoặc index được chia sẻ rộng | Lộ dữ liệu qua đường phụ |
| **NFS/SMB share** | Danh tính, export hoặc share ACL quá rộng | Người trên máy khác truy cập tệp không được cấp |
| **Job retry/concurrency** | Cùng filename, ghi đè hoặc dọn dẹp của job khác | Mất toàn vẹn, rò rỉ dữ liệu, gây từ chối dịch vụ |
| **Log chứa đường dẫn/dữ liệu** | Ghi path nhạy cảm, nội dung file, URL có hiệu lực | Thông tin bị truy cập qua hệ thống quan sát |

Một file có thể an toàn khi tải qua API nhưng không an toàn khi **được copy sang thư mục export công khai**, hoặc khi worker phát một đường dẫn mà client có thể tự sửa. Vì thế, đừng chỉ kiểm thử đường tải chính.

## 5. Những kiểu tấn công logic cần hiểu

### 5.1. Path traversal

Nếu API tạo đường dẫn bằng phép nối đơn giản từ input không đáng tin, người dùng có thể yêu cầu một đường nằm ngoài thư mục được dự định.

**Phản ví dụ:**

```python
# Phản ví dụ để học, KHÔNG sử dụng trong production.
from pathlib import Path

BASE = Path("/srv/app/uploads")


def read_unsafe(tenant_name, filename):
    path = BASE / tenant_name / filename  # Cả hai đến từ client.
    return path.read_bytes()                # Không phân quyền tài nguyên.
```

Lỗi có hai lớp: path do client ảnh hưởng và không có **object-level authorization**. Việc chỉ xóa chuỗi đặc biệt khỏi filename vẫn không tự chứng minh chính sách quyền; có thể còn encoding bất thường, symlink, thay đổi đường dẫn giữa lúc kiểm tra và mở, hoặc một object hợp lệ về đường dẫn nhưng thuộc user khác.

**Thiết kế tốt hơn:** client gửi **object ID nghiệp vụ**; server đọc metadata có thẩm quyền để biết tenant và storage key, kiểm tra quyền `principal–action–object`, rồi dùng tầng storage tin cậy mở **đúng khóa đã được cấp**. Nếu phải nhận tên tệp, cần chuẩn hóa và kiểm tra định dạng phù hợp mục đích; không để tên tệp trở thành đường dẫn hệ thống tùy ý.

### 5.2. Symlink và TOCTOU

Một process kiểm tra `path` nằm trong thư mục hợp lệ, rồi một process khác thay mục thành symlink trước khi thao tác mở. Đây là ví dụ **time-of-check to time-of-use (TOCTOU)**. Việc dùng `Path.resolve()` hoặc kiểm tra prefix chuỗi một lần **không đủ** để bảo vệ trước thay đổi đường dẫn đồng thời.

Trên nền tảng hỗ trợ, có thể dùng **mở file tương đối với file descriptor của thư mục đáng tin**, không theo symlink ở thành phần cuối (`O_NOFOLLOW` khi được hỗ trợ) và kiểm tra metadata file đã mở. Với cây đường dẫn phức tạp cần cơ chế kiểm soát **từng thành phần đường dẫn** và semantics cụ thể của nền tảng, không chỉ thêm một cờ rồi tuyên bố hết mọi race condition.

### 5.3. File tạm đặt tên dễ đoán

Nếu các job cùng tạo `/tmp/report-123.pdf` hoặc `/tmp/output.pdf`, hai job có thể va chạm và một job thay file của job khác. Trên nhiều hệ Unix, `/tmp` có **sticky bit** để hạn chế xóa/đổi tên mục của người khác; sticky bit không bảo vệ khỏi mọi kiểu đọc/ghi, theo symlink, quyền quá rộng hoặc process cùng UID.

Với tệp tạm nhạy cảm, ưu tiên **thư mục riêng có quyền hạn chế** và API tạo file ngẫu nhiên/an toàn của ngôn ngữ (`tempfile` trong Python). Vòng đời file cần có owner và quy tắc xóa, kể cả khi job lỗi hoặc retry.

### 5.4. Quyền dịch vụ biến thành quyền của người dùng

Một worker có thể chạy bằng tài khoản có quyền đọc toàn bộ `/mnt/shared`. Nếu job nhận tên file hoặc object ID do người dùng A gửi mà **không kiểm tra quyền và phạm vi job**, worker có thể đọc file B rồi đưa vào ZIP của A. Đây là lỗi **confused deputy**: một thành phần được tin cậy sử dụng quyền của chính nó thay cho quyền mà người yêu cầu thực sự có.

Giảm cơ chế chung bằng cách tách quyền worker, gắn job với scope, kiểm tra quyền theo tài nguyên, và không để người dùng tự khai `tenantId` hay đường dẫn được dùng làm bằng chứng cấp quyền.

## 6. Kiến trúc giảm chia sẻ không cần thiết

Có thể áp dụng nhiều mức phân tách tùy độ nhạy:

| Cấp cô lập | Cách thực hiện | Giới hạn phải biết |
| --- | --- | --- |
| **Tên và metadata logic** | Mỗi object có owner/tenant ID, storage key riêng, API kiểm tra quyền | Nếu API bị chiếm và service có quyền toàn kho, có thể tác động rộng |
| **Thư mục và ACL** | Thư mục riêng theo chủ thể, quyền OS giới hạn | Không cô lập nếu tất cả process đều dùng cùng UID hoặc quyền admin rộng |
| **Tiến trình/danh tính OS** | Worker khác UID/GID, mount chỉ vào đúng phạm vi | Cần kiểm tra quyền thư mục, ACL, nhóm và privileged access |
| **Container/namespace/volume** | Tách mount, security context, volume, hạn chế hostPath | Container không tự động là ranh giới bảo mật tuyệt đối; cấu hình và runtime quyết định |
| **Service account và policy storage** | IAM riêng, bucket/prefix/scope riêng khi phù hợp | Quyền máy vẫn cần đủ hẹp; bucket/prefix không thay phân quyền người dùng |
| **Dịch vụ trung gian** | Mọi truy cập file đi qua một file service có guard tường minh | File service trở thành thành phần quan trọng cần kiểm tra, cô lập và giám sát |
| **Cô lập mạnh hơn** | Worker riêng theo tenant/độ tin cậy, vùng lưu riêng | Tăng chi phí và vận hành; cần đánh giá threat model để quyết định |

### Quy tắc kiến trúc mẫu

- **Client không nhìn thấy đường dẫn vật lý.** API nhận ID nghiệp vụ thay vì `/srv/tenant-a/...`.
- **Metadata là nguồn có thẩm quyền.** Server xác định tenant, owner, version và storage key.
- **Kiểm tra quyền ở điểm sử dụng.** Guard cho đọc, xuất, chia sẻ, xóa và file dẫn xuất; không chỉ lúc upload.
- **Không dùng một vùng temp toàn cục cho dữ liệu nhạy cảm.** Nếu phải chia sẻ ổ đĩa, tách thư mục/vòng đời và giảm quyền.
- **Worker chỉ nhận job hợp lệ.** Tập file và scope được ràng buộc ở server; không nhận path tùy ý.
- **Tách quyền machine identity khi khả thi.** Mỗi thành phần chỉ đọc/ghi khu vực cần thiết.
- **Giữ trạng thái lỗi an toàn.** Khi không xác minh quyền, không xuất dữ liệu hay tạo link tải có hiệu lực.
- **Bao phủ bản sao.** Thumbnail, ZIP, cache, log, backup và file tạm cần chính sách riêng.

### Sơ đồ thiết kế đề xuất

```mermaid
flowchart TD
    A["User A"] --> API["File API: authn + authz"]
    B["User B"] --> API
    API --> DB[("Metadata: owner, tenant, object, version")]
    API --> P{"Quyền và trạng thái hợp lệ?"}
    P -->|Không / lỗi| DENY["Không phát dữ liệu hoặc job"]
    P -->|Có| JOB["Job có scope, principal, request ID"]
    JOB --> WA["Worker cô lập / quyền tối thiểu"]
    WA --> FA[("File region thuộc phạm vi job")]
    FA --> RESULT["Artifact riêng tư"]
    RESULT --> API
    OPS["Backup/operations có quyền riêng"] --> FA
```

Từ “region thuộc phạm vi job” có thể được triển khai bằng thư mục và UID khác, filesystem mount riêng, object-storage policy, hoặc file service có guard tùy nền tảng. Sơ đồ không thay thế bằng chứng cấu hình và kiểm thử quyền thực tế.

## 7. Mã giả: tách object ID khỏi đường dẫn vật lý

### Phản ví dụ: tải trực tiếp từ shared directory

```python
# PHẢN VÍ DỤ, KHÔNG DÙNG TRONG PRODUCTION.
from pathlib import Path

SHARED = Path("/mnt/shared")


def download_unsafe(user, filename):
    # Không có kiểm tra quyền trên owner/tenant của file.
    # Client kiểm soát filename, và mọi người dùng chung kho.
    return (SHARED / filename).read_bytes()
```

Đường này có cả lỗi **path không đáng tin** lẫn **thiếu object-level authorization**. Nếu thay `filename` bằng UUID không đoán được nhưng vẫn không kiểm tra quyền, hệ thống vẫn chưa đạt least privilege hoặc complete mediation.

### Mẫu dịch vụ có hợp đồng quyền rõ ràng

```python
# MÃ GIẢ minh họa hợp đồng dịch vụ. StorageService phải tự bảo đảm
# scope, đường dẫn và quyền OS/backend; không phải thư viện hoàn chỉnh.

def download_document(identity, document_id, metadata_repo, authorizer, storage):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = metadata_repo.get_by_id(document_id)
    if doc is None:
        raise NotFound()

    # tenant/owner/storage_key đến từ nguồn server có thẩm quyền.
    # Không sử dụng path hoặc tenant do client tự khai làm bằng chứng quyền.
    decision = authorizer.evaluate(
        principal=identity.user_id,
        action="document:download",
        resource=doc.id,
        tenant=doc.tenant_id,
        version=doc.version,
    )
    if decision != "ALLOW":
        # DENY, timeout, lỗi và trạng thái không xác định đều không cấp quyền.
        raise AccessNotGranted()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # StorageService nhận opaque key do server quản lý, không dùng
    # tên đường dẫn tự do do người dùng nhập.
    return storage.read_scoped(
        tenant_id=doc.tenant_id,
        opaque_object_key=doc.storage_key,
        expected_version=doc.version,
    )
```

**Giới hạn:** cần xác định cách xử lý exception từ metadata/policy/storage theo hướng không làm lộ nội dung, tránh **TOCTOU** giữa đánh giá quyền và đọc object, và kiểm tra quyền máy thực tế của `storage`. Mã trên chỉ minh họa điều kiện bảo mật; nếu một service account toàn quyền vẫn truy cập mọi tenant thì **blast radius** khi API bị chiếm vẫn lớn.

### Tạo file tạm an toàn hơn

Ví dụ Python sau minh họa cách dùng API tạo tên tạm ngẫu nhiên **trong thư mục riêng đã được bảo vệ**:

```python
import os
import tempfile
from pathlib import Path


def create_private_job_file(job_private_dir: Path, payload: bytes) -> Path:
    # Điều kiện tiên quyết: directory được provision riêng cho job,
    # không cho actor khác sửa/đổi tên; được kiểm tra qua deployment.
    with tempfile.NamedTemporaryFile(
        mode="wb", prefix="work-", suffix=".bin",
        dir=job_private_dir, delete=False
    ) as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
        return Path(handle.name)
```

`NamedTemporaryFile` giúp tránh tên dễ đoán và tạo file mới bằng cơ chế của nền tảng, nhưng **không tự giải quyết** quyền trên thư mục cha, quyền của process, cleanup sau crash, nội dung bị đưa vào log, hoặc việc nhiều tenant chạy dưới cùng UID. Cần có cleanup theo job, quota dung lượng và kiểm thử race condition. Không sử dụng file được tạo theo cách này làm file chia sẻ public nếu chưa qua quy trình phân quyền riêng.

## 8. Shared filesystem trong container và Kubernetes

Tách container không nhất thiết tách quyền filesystem. Nếu hai pod cùng mount một PersistentVolume hoặc hostPath có quyền ghi, một pod có thể tác động file của pod kia tùy UID/GID, ACL, filesystem và chính sách mount.

### Những chi tiết dễ hiểu sai

- **`runAsUser`** quyết định UID thực thi của process trong nhiều trường hợp, nhưng nếu nhiều tenant cùng UID thì quyền POSIX không phân biệt được họ.
- **`fsGroup`** có thể cho process quyền nhóm trên volume theo hỗ trợ của storage/driver; cấu hình rộng có thể làm vùng chia sẻ lớn hơn dự kiến.
- **`readOnly` trên volumeMount** và **`readOnlyRootFilesystem`** giảm khả năng ghi, nhưng **không thay thế phân quyền đọc** hoặc tách volume giữa chủ thể.
- **PersistentVolume access mode** như `ReadWriteOnce` chủ yếu mô tả ràng buộc mount theo node/pod tùy mode và driver; **không phải cơ chế phân quyền theo tenant**.
- **`hostPath`** chia sẻ đường trên host với container; cần thận trọng vì làm yếu ranh giới file và tăng khả năng ảnh hưởng host, tùy cấu hình.
- **Privileged container**, mount quyền rộng hoặc nhiều process cùng dùng credential có thể bỏ qua ý định cô lập ở tầng ứng dụng.
- **NetworkPolicy** chỉ kiểm soát lưu lượng mạng theo phạm vi thực thi của plugin; nó **không chặn** một process đọc local volume mà nó đã mount.

### Cấu hình workload minh họa

Đoạn YAML dưới đây chỉ thể hiện **một phần** cấu hình cho một worker có volume riêng đã được provision, không phải manifest có thể triển khai nguyên trạng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker-example
  namespace: processing
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 20001
    runAsGroup: 20001
  containers:
    - name: worker
      image: example.invalid/invoice-worker:reviewed-version
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: workspace
          mountPath: /work
          readOnly: false
  volumes:
    - name: workspace
      emptyDir: {}
```

`emptyDir` là volume gắn với vòng đời pod, phù hợp một số trường hợp file tạm nhưng **không mã hóa và không bảo vệ tự động giữa các container trong cùng pod**. Nếu nhiều container cùng mount `workspace`, chúng vẫn chia sẻ nội dung; việc sử dụng UID khác và ACL, hoặc tách pod/volume, cần được thiết kế theo nhu cầu.

Manifest thực tế còn phải xem tài khoản dịch vụ, network egress, quota, cách image xử lý file và dữ liệu còn tồn tại trong node sau khi kết thúc. Đối với dữ liệu nhạy cảm cần chính sách lưu giữ/xóa và kiểm tra vòng đời cụ thể.

## 9. Phân tích tính hợp lệ của nhu cầu chia sẻ

**Least common mechanism không có nghĩa cấm tất cả chia sẻ.** Nhiều tính năng như cộng tác tài liệu, phân phối gói hay cache dữ liệu công khai cần lưu trữ chung để vận hành hiệu quả. Câu hỏi là **ai cần chia sẻ cái gì và qua giao diện nào**.

| Nhu cầu | Thiết kế nên ưu tiên | Điều cần tránh |
| --- | --- | --- |
| Hai user cùng xem báo cáo trong dự án | Quyền chia sẻ cấp đối tượng, danh tính rõ, có thu hồi và audit | Cấp quyền đọc toàn bộ thư mục của tenant hoặc toàn hệ thống |
| Nhiều worker cùng đọc file input của một job | Capability/job-scoped handle hoặc object storage có IAM phù hợp | Cấp mount read/write toàn bộ file của mọi job |
| Cache thư viện hoặc dữ liệu công khai | Cache chỉ chứa nội dung không nhạy cảm, quyền đọc/ghi được tách | Dùng chung cache dữ liệu tenant nhưng key thiếu tenant/permission |
| Tệp tạm trong pipeline | Workspace riêng theo job, filename an toàn, dọn theo vòng đời | Một thư mục temp global với tên người dùng kiểm soát |
| Sao lưu tập trung | Role backup riêng, lưu trữ hạn chế, kiểm soát khôi phục | Backup có quyền đọc từ mọi người dùng hoặc endpoint công khai |
| Truyền file giữa dịch vụ | API/file service có kiểm tra quyền, scope và audit | Chia sẻ filesystem writable rộng cho mọi container |

Trong nhóm nhỏ, một **file service chung** có phân quyền chính xác có thể dễ bảo trì hơn tạo hàng trăm bản sao; tuy nhiên file service trở thành **common mechanism quan trọng**, cần được cô lập, giảm đặc quyền, rà soát các đường bypass và kiểm thử lỗi. Phải đánh giá chi phí vận hành cùng blast radius, không mặc định kiến trúc nhiều microservice an toàn hơn.

## 10. Threat modeling: những kịch bản cần chủ động thử

| Kịch bản | Tài sản/hậu quả | Căn nguyên | Kiểm soát đề xuất |
| --- | --- | --- | --- |
| A biết storage filename của B | Lộ nội dung B | API dùng filename thay vì quyền object | ID nghiệp vụ + phân quyền server-side + key nội bộ |
| A tạo job có đường dẫn trỏ tới thư mục B | Worker đọc/ghi file B | Worker tin path/client và có quyền máy rộng | Job scope bất biến, quyền máy giới hạn, validation nguồn |
| A thay symlink khi worker sắp mở file | Đọc/ghi ngoài workspace | TOCTOU và đường dẫn có thể bị sửa | Workspace đáng tin, descriptor-relative open/anti-follow theo nền tảng |
| Hai job dùng cùng tên tệp tạm | Lẫn đầu ra, ghi đè | Shared namespace, tên dự đoán được | Tên ngẫu nhiên, workspace riêng, exclusive creation |
| Một process bị chiếm đọc toàn bộ mount | Lộ dữ liệu nhiều tenant | UID/GID/IAM chung, volume rộng | Tách identity/mount/prefix, cô lập tiến trình phù hợp |
| Thư mục cha writable bởi người khác | Thay thế hoặc xóa file dù mode file hẹp | Quyền directory và ACL sai | Giới hạn directory owner, mode, ACL, kiểm thử đổi tên/xóa |
| NFS ánh xạ UID không nhất quán | Đọc/ghi từ client khác | Cơ chế export/identity mapping bị cấu hình sai | Kiểm tra quyền phía server, xác thực, mapping và ACL |
| File xuất xong còn trong shared download folder | Người khác tải artifact cũ | Không có vòng đời và phân quyền bản dẫn xuất | Artifact riêng, TTL, cleanup, scope và kiểm thử |
| Cờ scan/policy lỗi được bỏ qua | Tệp chưa duyệt trở thành công khai | Fail-open | Chỉ phục vụ tệp trạng thái hợp lệ, lỗi không tạo ALLOW |
| Cache key thiếu tenant | Trả file B từ cache của A | Shared state không đủ ngữ cảnh | Cache key/partition, invalidation theo chính sách |

### Xem xét rủi ro không chỉ là lộ dữ liệu

Cross-user access có thể làm mất **toàn vẹn**: tenant A thay file để worker của tenant B thực thi hoặc hiển thị nội dung khác. Nó cũng có thể ảnh hưởng **tính sẵn sàng**: chiếm tên file, tạo quá nhiều file, làm đầy đĩa dùng chung khiến tất cả user không xử lý được. Bởi vậy ngoài ACL và authz, cần xem **quota theo tenant/job, giới hạn tài nguyên, dọn file tạm và khả năng giám sát**.

## 11. Ma trận kiểm thử âm và kiểm chứng side effect

Kiểm thử với **ít nhất hai người dùng/tenant và hai workload** dùng dữ liệu giả để tạo tình huống đọc và ghi không được phép. Kết quả cần chứng minh **tại filesystem hoặc storage**, không chỉ mã HTTP.

| Mã | Thử nghiệm | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| F01 | User A yêu cầu object ID của B | Không trả bytes, URL hoặc metadata được bảo vệ của B | API response + storage |
| F02 | A gửi tên file chứa thành phần đường dẫn không hợp lệ | Không đọc/ghi ngoài đối tượng được cấp | API + filesystem state |
| F03 | A cố thay file output của B qua workspace chung | Không sửa hash hoặc nội dung B | File checksum + audit |
| F04 | Hai job chạy song song với tên đầu ra tương tự | Không lẫn hoặc ghi đè artifact | Job ID → artifact mapping |
| F05 | Worker nhận job không có nguồn hoặc không có quyền | Không đọc file B, không tạo ZIP chứa B | Queue + worker + artifact |
| F06 | Symlink được thay trong thời điểm job xử lý | Không truy cập ngoài phạm vi được cấp | Kết quả thử race trong môi trường cho phép |
| F07 | Pod khác user/group thử đọc shared mount | Bị từ chối theo chính sách isolation | UID/GID/ACL + test thực |
| F08 | ACL/group bị thay theo kịch bản cấu hình lỗi | Test bảo mật thất bại, không báo đạt | Drift detection + quyền hiệu lực |
| F09 | Job bị retry sau khi timeout | Không sinh bản xuất trái quyền hoặc ghi đè của job khác | Job DB + file state |
| F10 | Policy service timeout | Không phục vụ file B hay sinh capability mới | API + artifact + URL |
| F11 | Tệp gốc private nhưng thumbnail/backup tồn tại | B không truy cập được bản sao của A | Preview/export/backup policy |
| F12 | Một tenant tạo lượng lớn tệp tạm | Không làm vô hạn tài nguyên dùng chung | Quota + metrics + cleanup |

### Given–When–Then cho ba ca quan trọng

```text
Given: A có quyền xem file A1, B có file B1 riêng tư.
When: A yêu cầu tải B1 bằng ID hoặc tên gốc.
Then: Không trả nội dung B1 và không phát URL tải có hiệu lực.

Given: Worker xử lý job do A yêu cầu.
And: A không có quyền trên file B1.
When: A cố đưa B1 hoặc đường dẫn tương ứng vào payload job.
Then: Worker không đọc B1 và không xuất artifact chứa B1.
And: Phạm vi đọc thực tế của worker được đối chiếu với job đã duyệt.

Given: Hai job thuộc hai user cùng sử dụng tài nguyên tạm.
When: Một job bị retry hoặc lỗi ở giữa lúc ghi.
Then: Không có file của user này bị thay/xóa bởi job kia.
And: Dọn dẹp chỉ tác động workspace và artifact của job tương ứng.
```

### Pseudocode kiểm thử tích hợp

```python
# Fixture và helper giả định, cần điều chỉnh cho ứng dụng thực.
def test_user_cannot_read_another_users_file(
    client, user_a, file_b, storage_audit
):
    response = client.download(user_a, file_b.id)
    assert response.status_code in {403, 404}
    assert not response.contains_bytes(file_b.content)
    assert not response.has_valid_download_link(file_b)
    assert not storage_audit.has_unauthorized_read(user_a, file_b.id)


def test_export_job_cannot_read_out_of_scope(
    api, user_a, file_a, file_b, jobs, artifacts
):
    response = api.export(user_a, [file_a.id, file_b.id])
    assert response.is_denied()
    assert not jobs.has_authorized_job_with(user_a, file_b.id)
    assert not artifacts.has_file_in_user_export(user_a, file_b.id)


def test_two_jobs_never_share_output(
    runner, job_a, job_b, storage
):
    runner.start_concurrently(job_a, job_b)
    assert storage.get_output(job_a.id) != storage.get_output(job_b.id)
    assert storage.owner_of_output(job_a.id) == job_a.owner
    assert storage.owner_of_output(job_b.id) == job_b.owner
```

Các helper ở trên là **pseudocode**, không thể chạy nguyên trạng. Với job, một kiểm thử đủ mạnh cần kiểm tra cả **quyền OS/storage** của worker, không chỉ logic của API gửi job. Một response `403` vẫn là lỗi nếu worker đã đọc tệp trái quyền hoặc tạo artifact trước khi API kết thúc.

## 12. Xử lý các ranh giới khó: quyền máy, đồng thời, backup và thu hồi

### Khi mọi tenant dùng cùng một UID

Nếu một process xử lý mọi tenant bằng cùng UID và có quyền `rw` trên toàn bộ cây thư mục, **OS mode riêng theo tenant không tách được các yêu cầu khác nhau bên trong cùng process**. Các quy tắc object-level auth của ứng dụng là tuyến kiểm soát chính; cần giảm quyền service, dùng per-job capability hoặc tách process/mount khi độ nhạy yêu cầu.

Không nên tuyên bố “đã tách thư mục nên bảo mật” mà chưa kiểm tra danh tính OS thực tế và quyền của worker.

### Khi tài nguyên được tạo và đổi tên đồng thời

Các thao tác kiểm tra path rồi mở file có thể chịu race condition. Đối với kết quả job, dùng ID ngẫu nhiên do server cấp, ghi vào vùng riêng, thao tác tạo mới nguyên tử khi nền tảng hỗ trợ, đánh dấu trạng thái sau khi hoàn tất và chỉ phát artifact qua đường có phân quyền.

Cần bảo vệ **directory traversal và symlink ở mọi thành phần** nếu cấu trúc path có đoạn bị tiến trình không tin cậy sửa được. Một API `O_NOFOLLOW` cho mục cuối không tự bảo vệ toàn bộ đường dẫn nhiều tầng.

### Khi phải sao lưu và khôi phục

Backup thường là cơ chế chung có quyền đọc rộng hơn ứng dụng. Vì thế phải có **danh tính riêng, kênh lưu trữ hạn chế, mã hóa khi phù hợp, audit, kiểm soát restore và phân tách nhiệm vụ**. Một bản sao tệp nhạy cảm bị để trong thư mục tải chung làm vô hiệu hóa quyền của bản gốc.

Cần kiểm thử quyền truy cập vào **bản sao** và quy trình **khôi phục**, không chỉ nơi lưu file hiện tại.

### Khi một user bị thu hồi quyền

Việc thay ACL hoặc quyền ứng dụng phải có semantics rõ cho file đã mở, handle còn tồn tại, job đang chạy và URL đã phát. Một process có file descriptor đang mở có thể còn khả năng truy cập theo semantics của OS ngay cả khi path/ACL thay đổi; vì thế yêu cầu “thu hồi tức thì” cần cơ chế thiết kế phù hợp, không thể suy ra từ một lần cập nhật metadata.

Với job nhạy cảm, cân nhắc kiểm tra trạng thái quyền trước khi thực thi hoặc dùng capability có thời hạn và scope tường minh. Chỉ những thao tác được ủy quyền theo chính sách mới được tiếp tục.

## 13. Đánh giá thiết kế trước triển khai

Một buổi review có thể theo các bước:

1. **Xác định ai chia sẻ cơ chế:** tenant, user, worker, container, batch job, admin và backup.
2. **Liệt kê dữ liệu chung:** thư mục, file tạm, cache, metadata, log, đầu ra, volume và bản sao.
3. **Vẽ ranh giới tin cậy:** từ API đến filesystem, queue tới worker, storage tới download, operator tới backup.
4. **Phân tích quyền thực tế:** UID/GID, group, ACL, mount, volume mode, IAM, quyền đọc/ghi của service identity.
5. **Kiểm tra nhu cầu chia sẻ:** phần nào phải hợp tác, phần nào có thể tách mà không làm phức tạp quá mức.
6. **Thiết kế điểm enforcement:** object-level auth, scoped storage, process/volume separation và quyền tối thiểu.
7. **Chạy kiểm thử âm và fault injection:** path bất thường, file tạm, đồng thời, retry, policy timeout, cross-user export.
8. **Ghi bằng chứng và rủi ro còn lại:** kết quả thực nghiệm, owner, thời hạn ngoại lệ và trigger review lại.

### Mẫu bảng theo dõi quyết định

| Thành phần chia sẻ | Rủi ro | Biện pháp đã chọn | Bằng chứng chấp nhận |
| --- | --- | --- | --- |
| Shared upload directory | A truy cập tệp B | Metadata có thẩm quyền, file key nội bộ, guard object | A không đọc/ghi B qua API hoặc worker |
| Shared temp area | Job tráo file/va chạm tên | Job-private directory, unique file, cleanup | Concurrent/retry tests không lẫn file |
| Shared PVC | Các pod dùng cùng quyền filesystem | Phân tách volume/UID hoặc service guard được thẩm định | Pod không được phép không đọc/ghi được |
| Backup filesystem | Bản sao vượt phạm vi bảo vệ | IAM backup riêng, mã hóa/ACL, restore có kiểm soát | Test đọc trái quyền và audit restore |
| Shared cache | Cache key thiếu tenant | Partition theo quyền hoặc cache key đủ scope | Thử A/B xen kẽ không lộ dữ liệu |

## 14. Bài thực hành: xử lý file PDF đa tenant

**Bối cảnh:** Ứng dụng nhận file PDF từ tenant A và B. API đặt tệp vào `/mnt/shared/uploads/{filename}` theo tên client gửi. Worker dùng cùng UID với API, đọc mọi file trong `/mnt/shared` để chuyển đổi và ghi kết quả vào `/mnt/shared/output/{request_id}.pdf`. Sau xử lý, API trả link download theo `request_id`. Nhóm triển khai đã đặt mode `0700` cho thư mục `/mnt/shared` và kết luận mọi tenant đã được cô lập.

### Nhiệm vụ

1. **Chỉ ra ít nhất sáu vấn đề thiết kế** có thể xảy ra, gồm cùng UID, tên file do client kiểm soát, tên đầu ra, worker toàn quyền, link download, quyền trên bản dẫn xuất và job retry.
2. **Vẽ luồng dữ liệu** qua client, API, metadata, queue, worker và download, đánh dấu chỗ nào cần kiểm tra quyền.
3. **Đề xuất một phương án tối thiểu:** object ID do server cấp, metadata chứa owner/tenant/storage key, API authz, job scope và workspace riêng.
4. **Đề xuất phương án cô lập mạnh hơn** khi xử lý PDF không tin cậy: worker riêng theo job/tenant hoặc quyền OS/storage hạn chế, giới hạn CPU/disk/network và chỉ mount những file cần thiết.
5. **Thiết kế sáu kiểm thử âm**, trong đó có A truy cập B theo ID, A đưa đường dẫn B vào job, hai job cùng tên tệp, symlink/race, download artifact cũ và policy timeout.
6. **Viết rủi ro còn lại** nếu vì chi phí chỉ dùng một worker với cùng UID và cùng filesystem; nêu lớp bảo vệ nào phải đặc biệt được kiểm chứng trước production.

### Gợi ý lời giải

Đặt `0700` cho **một thư mục chung mà mọi workload cùng UID sở hữu** không tách được các tenant. Nếu user A kiểm soát filename và worker có quyền rộng, một lỗi phân quyền hoặc xử lý path có thể gây đọc/ghi chéo. Tương tự, một link dựa vào request ID không đủ khi API không kiểm tra quyền trên artifact.

Phương án tối thiểu là **không cho client quyết định path vật lý**, ràng buộc object với owner/tenant ở metadata, kiểm tra quyền khi gửi và nhận dữ liệu, cấp job scope server-side và tạo output có định danh riêng. Phương án mạnh hơn tách quyền worker/mount hoặc thực thi xử lý tệp không tin cậy trong môi trường cô lập; quyền file và network bị giảm theo nhu cầu. Test phải đối chiếu **bytes, trạng thái filesystem, quyền máy và side effect**, không chỉ status code.

## 15. Checklist least common mechanism cho shared filesystem

- [ ] Đã xác định mọi user, tenant, tiến trình và dịch vụ cùng dùng filesystem hoặc volume.
- [ ] Rõ nguồn chân lý của owner, tenant, object ID, storage key và trạng thái file; không tin giá trị client tự khai.
- [ ] Đã kiểm tra permission của **file và toàn bộ thư mục cha**, UID/GID/group/ACL thực tế và khả năng xóa/đổi tên.
- [ ] Không coi mode `0700` là cô lập tenant nếu nhiều tenant cùng chạy với một UID.
- [ ] Phân quyền nghiệp vụ ở mọi đường đọc, tải, preview, export, chia sẻ, xóa và đường phụ.
- [ ] Không để người dùng chỉ định arbitrary absolute path hoặc traversal; storage key được quản lý phía server.
- [ ] Tệp tạm có workspace và tên riêng, được tạo theo cách tránh va chạm, dọn dẹp có chủ đích và quota.
- [ ] Đã xem xét symlink, hardlink, TOCTOU, race giữa job và quyền đổi trạng thái.
- [ ] Worker/job không tin payload không có nguồn gốc; quyền máy bị giới hạn theo phạm vi nhiệm vụ.
- [ ] Container/PVC/mount được kiểm tra trên runtime thực; `fsGroup`, UID, volume access mode và `hostPath` không bị hiểu sai.
- [ ] Với NFS/SMB, đã kiểm tra mapping danh tính, ACL/export/share quyền hiệu lực và quyền từ client khác.
- [ ] Thumbnail, ZIP, cache, index, backup, log và đường download có bảo vệ không yếu hơn tài sản tương ứng.
- [ ] Khi policy/worker/storage lỗi, không phát nội dung hoặc capability trái quyền.
- [ ] Có positive tests cho chia sẻ hợp lệ và negative tests cho cross-user read/write/delete, concurrency, retry và thu hồi.
- [ ] Audit đủ để điều tra nhưng không chứa secret, nội dung file hoặc URL có hiệu lực không cần thiết.
- [ ] Mọi exception chia sẻ dữ liệu có owner, mục đích, phạm vi, thời hạn và kiểm tra lại khi kiến trúc đổi.

## Kết luận

**Shared filesystem và cross-user access** minh họa trực tiếp nguyên tắc **least common mechanism**: tài nguyên dùng chung có thể tạo đường ảnh hưởng giữa những chủ thể không cần phải tin cậy nhau. Thiết kế an toàn không chỉ dựa vào một thư mục private hoặc tên file khó đoán mà phải hiểu **quyền OS thực tế, danh tính tiến trình, phạm vi mount, đường đi dữ liệu và phân quyền nghiệp vụ**. Giảm sharing không cần thiết, tách workspace và quyền, gắn job với tài sản đã được ủy quyền, xử lý lỗi theo hướng từ chối và kiểm thử toàn bộ đường đọc/ghi giúp giảm attack surface và blast radius trước khi triển khai.
