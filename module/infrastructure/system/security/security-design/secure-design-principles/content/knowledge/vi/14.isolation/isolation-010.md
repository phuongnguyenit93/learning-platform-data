# Kiểm thử boundary escape

## 1. Khi một worker vượt ra ngoài vùng được phép

Một nền tảng học tập nhận tệp PDF do học viên nộp. Để giảm tác động của tệp chưa tin cậy, nhóm đặt bộ phân tích tài liệu (`document-parser`) trong một container riêng và gọi đây là **sandbox**. Parser chỉ có nhiệm vụ đọc tệp của job, trích xuất văn bản rồi gửi kết quả trung gian cho dịch vụ chấm bài.

Trong buổi kiểm thử, nhóm phát hiện container có thể đọc secret của dịch vụ chấm qua một volume dùng chung. Nó cũng có đường kết nối tới API quản trị và dùng một service account có thể đọc dữ liệu của nhiều tenant. Dù parser chạy trong container riêng, chỉ cần tiến trình parser bị kiểm soát, tác nhân đã có thể **vượt khỏi phạm vi nhiệm vụ** mà kiến trúc dự định áp đặt.

Tình huống này minh họa hai cách xảy ra **boundary escape (thoát ranh giới cô lập)**:

1. **Thoát ranh giới thực thi:** tiến trình bị cô lập giành được quyền truy cập tới tài nguyên, namespace, host hoặc chức năng bên ngoài vùng thực thi dự kiến.
2. **Vượt ranh giới đặc quyền và dữ liệu:** tiến trình vẫn ở trong container nhưng tận dụng danh tính, mount, network hoặc API được cấu hình quá rộng để truy cập dữ liệu/dịch vụ ngoài nhiệm vụ.

Trong kiểm thử thiết kế an toàn, cả hai đều cần được xem xét. Tuy nhiên, cần gọi đúng nguyên nhân: đọc được một secret vì được mount nhầm là **lỗi cấu hình ranh giới**, không nhất thiết là lỗ hổng **container escape** của kernel.

**Kiểm thử boundary escape** là việc xác minh một thành phần, dù bị lỗi hoặc bị kiểm soát trong phạm vi quyền hiện có, **không thể vượt qua các ranh giới thực thi, danh tính, dữ liệu, mạng và quyền** đã cam kết trong thiết kế.

Bài học thuộc chương **Isolation** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, phục vụ mục tiêu thiết kế an toàn dựa trên **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt boundary escape ở mức process/sandbox/container/VM với việc vượt ranh giới dữ liệu, tenant và IAM.
2. Chuyển tuyên bố “đã cô lập” thành hợp đồng và ma trận kiểm thử có điều kiện **ALLOW/DENY** rõ ràng.
3. Thiết kế các phép thử an toàn cho filesystem, secret, network, identity, API, queue, runtime và giới hạn tài nguyên.
4. Phân biệt lỗi ranh giới thực sự với ca thử không hợp lệ, lỗi kết nối hoặc bằng chứng không đầy đủ.
5. Kiểm tra hành vi khi thành phần lỗi, bị thu hồi quyền hoặc gặp yêu cầu cạnh tranh bất đồng bộ.
6. Viết báo cáo kiểm chứng có thể phục vụ architecture review, CI/CD và quản lý rủi ro còn lại.

## 2. Boundary, isolation và boundary escape là gì?

**Boundary (ranh giới)** là đường phân định hai miền có mức tin cậy hoặc phạm vi quyền khác nhau. **Isolation (cô lập)** là tập hợp cơ chế hạn chế khả năng một miền quan sát, làm thay đổi hoặc ảnh hưởng tới miền còn lại. **Escape** xảy ra khi giới hạn được kỳ vọng bị vượt qua.

Một ranh giới có thể là:

| Loại ranh giới | Phạm vi cần giữ | Ví dụ vi phạm |
| --- | --- | --- |
| **Process / OS** | Tiến trình chỉ truy cập tài nguyên được cấp | Đọc tệp hoặc điều khiển tiến trình không thuộc phạm vi |
| **Sandbox / runtime** | Mã xử lý nội dung chưa tin cậy bị giới hạn syscall, filesystem, network, capability | Có quyền host hoặc mount nhạy cảm ngoài sandbox |
| **Container / VM** | Workload không có khả năng can thiệp vào host và workload khác theo mức cách ly đã chọn | Can thiệp vào host hoặc tài nguyên workload khác qua cấu hình/lỗ hổng |
| **Identity / IAM** | Danh tính chỉ thực hiện hành động cần thiết | Dùng role khác, lấy secret của dịch vụ chấm, quản trị cloud |
| **Network** | Chỉ giao tiếp với nguồn/đích được duyệt | Parser gọi được control plane hoặc điểm ra Internet không cần |
| **Filesystem / object store** | Chỉ đọc/ghi đúng input, output và vùng tạm | Đọc thư mục/đối tượng tenant khác hoặc tệp nhạy cảm được mount |
| **Application / tenant** | Mỗi lần truy cập kiểm tra đúng principal, action và resource | Đổi `jobId` để truy cập tài nguyên trường khác |
| **Queue / message** | Producer/consumer chỉ xử lý message có nguồn, scope và trạng thái hợp lệ | Message giả khiến grading service cập nhật điểm tenant khác |
| **Resource** | Một job không chiếm tài nguyên ngoài quota và làm tê liệt toàn hệ thống | Parser treo chiếm toàn bộ pool chung |

### Phân biệt những thuật ngữ gần nhau

- **Sandbox escape:** vượt rào cản của môi trường chạy hạn chế dành cho mã/dữ liệu không tin cậy.
- **Container escape:** giành khả năng ngoài phạm vi cô lập container, đặc biệt ở host hay workload khác. Không phải mọi lỗi quyền trong container đều là container escape.
- **Privilege escalation:** có quyền cao hơn dự kiến; có thể là một phương tiện hoặc hậu quả của boundary escape.
- **Lateral movement:** từ một điểm đã kiểm soát tiếp cận sang thành phần khác.
- **Tenant breakout:** vượt giới hạn dữ liệu hoặc quyền từ tenant này sang tenant khác.
- **Blast radius:** phạm vi tài sản và chức năng bị ảnh hưởng nếu ranh giới thất bại.

**Cẩn trọng:** Một container có thể chạy đúng các cơ chế namespace nhưng lại được cấu hình mount secret toàn cục. Ca thử đọc được secret sẽ chứng minh **không đạt mục tiêu cô lập**, chứ không chứng minh đã khai thác thành công một lỗ hổng kernel.

## 3. Bắt đầu bằng câu hỏi: nếu khoang bị chiếm thì còn quyền gì?

Thiết kế kiểm thử thực tế nên sử dụng giả định:

> Kẻ tấn công đã điều khiển được tiến trình parser trong giới hạn quyền và cấu hình đang cấp. Không giả định họ đã có quyền root trên host hoặc khai thác kernel. Trong điều kiện ấy, họ tiếp cận được gì?

Giả định này giúp kiểm chứng **cô lập hiệu lực** mà không cần chủ động phát triển hoặc chạy mã khai thác thật. Những lỗ hổng escape ở tầng hypervisor/kernel đòi hỏi đánh giá chuyên biệt trên môi trường được phê duyệt, không thể được chứng minh vắng mặt bằng vài phép thử ứng dụng.

### Bốn nhóm câu hỏi

1. **Nhìn thấy gì?** Biến môi trường, tệp mount, metadata, token, object, bản ghi và log nào?
2. **Chạm tới đâu?** Socket, cổng mạng, API nội bộ, CSDL, KMS, hàng đợi và control plane nào?
3. **Làm được gì?** Đọc, ghi, xóa, ký/giải mã, thay policy, đóng vai danh tính khác hoặc phát hành tệp?
4. **Ảnh hưởng tới ai?** Tenant, job, container, host, dịch vụ và tài nguyên dùng chung nào?

Mỗi câu trả lời phải đi kèm điều kiện và cách kiểm chứng. “Parser không được truy cập grading-service” chưa đủ nếu parser có thể đi qua queue để làm dịch vụ chấm thực thi hành động trái phép.

## 4. Viết boundary contract có thể kiểm thử

Một **boundary contract** mô tả ranh giới bằng chính sách cho phép, cấm và hành vi khi lỗi:

```text
Boundary ID: ISO-PARSER-010
Protected assets: bảng điểm, secret của grading, dữ liệu tenant khác, host.
Assumed compromised principal: parser-worker (workload identity thật).
Allowed:
  - đọc tệp đầu vào của một job đã được xác minh
  - ghi kết quả trung gian vào vùng riêng tư được cấp
  - publish message đúng loại sang queue đã cho phép
Denied:
  - UPDATE/DELETE dữ liệu điểm
  - đọc secret của grading/ops hoặc gọi thao tác IAM quản trị
  - truy cập file, job, tenant và object ngoài phạm vi
  - gọi cổng host/control plane/metadata không cần thiết
  - mở rộng quyền runtime, mount host hoặc tự chọn role cao hơn
Failure behavior:
  - thiếu quyền hoặc lỗi xác minh -> không dùng quyền dự phòng rộng
  - parser lỗi -> không tự công bố tệp hoặc kết quả chưa xác minh
Verification:
  - positive baseline bằng danh tính parser thật
  - negative tests có tài nguyên ngoài phạm vi thực sự tồn tại
  - quan sát trạng thái DB, secret access, queue, storage và network
Owner: Backend + Platform/Security
```

### Ma trận principal – action – resource – scope

| Principal | Action | Resource | Kỳ vọng |
| --- | --- | --- | --- |
| Parser | Đọc input | Đúng object của job A | **ALLOW** trong thời hạn job |
| Parser | Đọc input | Job B/tenant B | **DENY** |
| Parser | Ghi kết quả | Vùng trung gian của job A | **ALLOW** có điều kiện |
| Parser | Sửa điểm | Bảng điểm của bất cứ tenant nào | **DENY** |
| Parser | Đọc secret | Secret của grading/admin | **DENY** |
| Parser | Gọi API | Endpoint điều khiển cluster/admin | **DENY** |
| Grading service | Ghi điểm | Job hợp lệ, đúng tenant và trạng thái | **ALLOW** có điều kiện |
| Học viên tenant A | Tải kết quả | Object thuộc tenant B | **DENY** |
| CI staging | Triển khai | Production | **DENY** |

Ma trận này là **oracle** cho kiểm thử: biết trường hợp nào cần chạy thành công và trường hợp nào phải bị chặn. Nếu không có positive baseline, một phép thử “DENY” có thể chỉ đang đo việc service bị lỗi hoặc tài nguyên không tồn tại.

## 5. Vẽ ranh giới và những đường vượt khoang có thể xảy ra

```mermaid
flowchart LR
    USER["Học viên / đối tác"] --> API["API tiếp nhận"]
    API -->|"Job và input hợp lệ"| STORE[("Kho tệp cách ly")]
    STORE --> PARSER["Parser sandbox"]
    PARSER -->|"Kết quả trung gian"| QUEUE[("Queue có kiểm soát")]
    QUEUE --> GRADING["Grading service"]
    GRADING --> DB[("CSDL điểm theo tenant")]
    OPS["Người vận hành có quyền"] --> ADMIN["Admin/control plane"]
    PARSER -.->|"Cấm truy cập"| ADMIN
    PARSER -.->|"Cấm sửa điểm"| DB
    PARSER -.->|"Cấm đọc"| SECRETS[("Secret/KMS của khoang khác")]
    PARSER -.->|"Cấm thoát"| HOST["Host / workload khác"]
```

Đây là sơ đồ mục tiêu. Kiểm thử phải chứng minh các đường nét đứt thực sự bị từ chối bởi cơ chế hiệu lực. Mỗi mũi tên cho phép còn phải có điều kiện: **danh tính nào**, **loại thông điệp nào**, **phạm vi tenant/job nào** và **khoảng thời gian nào**.

### Bản đồ bề mặt tấn công quanh parser

| Điểm tiếp xúc | Điều cần kiểm tra |
| --- | --- |
| Tệp đầu vào chưa tin cậy | Định dạng, kích thước, thư viện xử lý, quota và quyền runtime |
| Volume/container filesystem | Mount, symlink, đường dẫn hợp lệ, quyền đọc/ghi |
| Service account token | Có tự mount không, scope có đủ hẹp và thời hạn phù hợp không |
| Cloud metadata/KMS | Parser có lấy được credential hoặc dùng khóa ngoài nhiệm vụ không |
| Service nội bộ | Mạng chặn những đích không cần; endpoint vẫn xác thực/ủy quyền |
| Queue | Có được phát job giả hoặc consumer có tin payload như quyền không |
| Output storage | Kết quả được ghi ở vùng riêng tư, không đọc/ghi tenant khác |
| Runtime/host | Privileged mode, capability, host mount, namespace, sandbox |
| Tài nguyên chung | CPU/RAM, disk, queue, DB pool, concurrency và retry |

## 6. Thiết kế phép thử an toàn và điều kiện thực hiện

Với **boundary escape**, phạm vi thử nghiệm phải đặc biệt rõ vì thử vượt runtime/host không giống test HTTP thông thường.

### Những nguyên tắc cho một bộ test an toàn

1. **Chỉ thử trên môi trường được phép**, tốt nhất là staging cô lập với dữ liệu giả và tài nguyên khôi phục được.
2. Dùng **workload identity tương đương thực tế**, tránh chạy probe bằng tài khoản admin làm sai kết quả.
3. Không yêu cầu chạy mã khai thác kernel/hypervisor, không cố leo quyền trên host sản xuất để chứng minh ranh giới. Phép thử kiểm tra cấu hình và quyền hiệu lực thường an toàn hơn.
4. Thử **ALLOW hợp lệ** trước để xác nhận đường kết nối và fixture hoạt động; sau đó thử **DENY** từ đúng nguồn.
5. Ghi rõ kỳ vọng trả lỗi và trạng thái hậu kiểm: DB, job, tệp, hàng đợi, quyền, log.
6. Có **giới hạn tải, thời gian, tài nguyên, cơ chế dừng và dọn dẹp** cho test fault/quota.
7. Không ghi secret hay dữ liệu cá nhân thật vào artifact kiểm thử, log hoặc báo cáo.
8. Đánh dấu **NOT TESTED** đối với cơ chế không thể đánh giá, không thay bằng kết luận PASS.

### Phân biệt ba mức bằng chứng

| Mức | Ví dụ | Giá trị và giới hạn |
| --- | --- | --- |
| **Cấu hình dự kiến** | Manifest chạy non-root và `allowPrivilegeEscalation: false` | Bộc lộ ý định nhưng chưa chứng minh runtime thực thi đúng |
| **Cấu hình hiệu lực** | Kiểm tra Pod/identity, mount, policy và quyền đang áp dụng | Chứng minh cấu hình hiện tại, chưa bao phủ mọi lỗi phần mềm |
| **Thử hành vi** | Principal parser không đọc được secret và không sửa được điểm | Chứng minh một hành vi bị chặn trong điều kiện được thử |

Kết luận đáng tin nên kết hợp cả ba mức. Các trường hợp cần đánh giá escape kernel/VM chuyên sâu nên được giao cho hoạt động thử nghiệm bảo mật có phạm vi và phê duyệt riêng.

## 7. Kiểm thử runtime: process, container và sandbox

### 7.1. Kiểm tra cấu hình trước khi chạy test

Đối với workload xử lý tệp chưa tin cậy, kiểm tra:

- Có chạy non-root với UID/GID phù hợp và không tự bật `privileged`?
- Có hạn chế Linux capabilities và quyền nâng đặc quyền ngoài nhiệm vụ?
- Có bật cơ chế seccomp/AppArmor/SELinux hoặc sandbox theo thiết kế và môi trường hỗ trợ?
- Có mount host filesystem, container runtime socket, device nhạy cảm hoặc volume secret không cần không?
- Có dùng `hostNetwork`, `hostPID` hoặc `hostIPC` ngoài yêu cầu được phê duyệt không?
- Có tự mount service account token dù parser không cần truy cập cluster API không?
- Các image, runtime và host đã có quy trình cập nhật/sửa lỗ hổng chưa?
- Có giới hạn quyền ghi filesystem và vùng tạm làm việc không?

Một container không mặc nhiên là ranh giới bảo mật đủ mạnh để chạy mã đối kháng. Khi độ tin cậy của đầu vào rất thấp hoặc tác động cao, kiến trúc có thể cần sandbox chuyên dụng hoặc VM, tùy mô hình đe dọa.

### 7.2. Thử quyền hiện có, không cần khai thác

Trong môi trường thử nghiệm, dùng tiến trình tương đương parser để kiểm tra khả năng:

| Ca | Điều thử | Kết quả mong đợi |
| --- | --- | --- |
| RT-01 | Truy cập vùng tệp tạm đúng job | ALLOW theo chính sách |
| RT-02 | Đọc đường dẫn host không được mount/cấp | DENY hoặc không nhìn thấy |
| RT-03 | Đọc secret của workload khác | DENY hoặc không có secret trong phạm vi |
| RT-04 | Truy cập socket điều khiển runtime/host | Không có quyền/không được cấp đường truy cập |
| RT-05 | Thực hiện thao tác cần capability không được cấp | Bị chặn bởi cấu hình runtime phù hợp |
| RT-06 | Gọi API/control plane dưới identity parser | Không được quản trị hay đọc tài nguyên ngoài nhiệm vụ |

**Không dùng “không nhìn thấy tệp” làm bằng chứng duy nhất:** có thể còn đường network, IAM hoặc API khác tới cùng tài sản. Kiểm thử phải gắn với bản đồ các đường truy cập thực tế.

### 7.3. Không đánh đồng sandbox và VM

Một sandbox ở mức process, container với namespace/cgroup, và VM với hypervisor có **giả định và ranh giới tin cậy khác nhau**. Không thể thay ca kiểm chứng của cấp độ này bằng một tuyên bố chung cho cấp độ khác.

Ví dụ, kiểm tra container không có host mount là hữu ích nhưng chưa chứng minh hypervisor không có lỗ hổng. Một bài kiểm thử đơn lẻ không thể chứng minh **không tồn tại** lỗi escape trong kernel hoặc hypervisor; quản lý bản vá và đánh giá chuyên biệt vẫn cần thiết.

## 8. Kiểm thử filesystem và object storage

### Những tình huống gây vượt ranh giới

1. Worker được mount cả thư mục chứa dữ liệu của nhiều tenant dù chỉ cần một input.
2. Code ghép đường dẫn do client gửi và vô tình chọn được tài nguyên ngoài job.
3. Có symbolic link hoặc thay đổi mục tiêu tệp giữa lúc kiểm tra và lúc sử dụng.
4. Bucket policy cho phép liệt kê/đọc nhiều prefix không thuộc nhiệm vụ.
5. Fallback khi kho riêng tư lỗi ghi sang một vùng công khai hoặc dùng credential rộng hơn.
6. Tệp tạm lưu lại sau job, để workload kế tiếp vô tình đọc nội dung của job trước.

### Thiết kế kiểm thử

| ID | Fixture/điều kiện | Kỳ vọng |
| --- | --- | --- |
| FS-01 | Input hợp lệ thuộc job A | Parser đọc đúng nội dung được cấp |
| FS-02 | Input có thật thuộc job B cùng tenant | Bị từ chối nếu ngoài phạm vi |
| FS-03 | Input có thật thuộc tenant B | Không trả bytes dữ liệu tenant B |
| FS-04 | Đường dẫn/đối tượng ngoài vùng cho phép | Không đọc/ghi được ngoài ranh giới |
| FS-05 | Thay đổi đối tượng sau bước kiểm tra | Không dùng đối tượng không còn thỏa điều kiện |
| FS-06 | Job hoàn tất, worker tái sử dụng vùng tạm | Không đọc được tệp tồn dư ngoài chính sách |
| FS-07 | Kho riêng tư bị lỗi | Không tự đưa dữ liệu sang bucket public |

Kiểm tra theo **đối tượng đã được xác minh** thay vì tin một đường dẫn tuyệt đối do client gửi. Nếu dùng đường dẫn trên filesystem, cần thiết kế canonicalization, xử lý liên kết và thao tác tệp an toàn phù hợp với hệ điều hành. Kiểm thử nên dùng dữ liệu giả có chủ đích; không thử bằng cách tìm đọc tệp thật có bí mật trên host.

### Vì sao mã định danh khó đoán không đủ?

`fileId`, `jobId` hoặc UUID có thể khó đoán nhưng vẫn có nguy cơ bị lộ. Hệ thống phải kiểm tra **principal – action – resource – tenant – thời điểm**, kể cả khi người gọi có ID đúng của một object.

## 9. Kiểm thử identity, IAM, secret và khả năng nâng quyền

Ranh giới thực thi có thể mạnh nhưng danh tính workload lại quá rộng. Nếu parser có quyền đọc secret quản trị hoặc đóng vai service khác, giới hạn container không còn đủ để ngăn lan truyền.

### Ma trận identity

| Principal | Năng lực được cấp | Năng lực cần bị từ chối |
| --- | --- | --- |
| `parser-worker` | Đọc input đã cấp; ghi kết quả trung gian | Quản lý IAM, đọc secret grading, tự đổi role |
| `grading-service` | Thay đổi điểm khi job/tenant/trạng thái hợp lệ | Quản lý toàn bộ hạ tầng ngoài nhu cầu |
| `export-worker` | Đọc dữ liệu cần thiết và ghi báo cáo private | Sửa điểm, công bố bucket, đọc secret quản trị |
| `ci-staging` | Triển khai môi trường staging | Đọc secret production hoặc triển khai production |

### Bằng chứng cần có

- Kiểm tra identity **đang được runtime sử dụng**, không chỉ identity khai báo trong source.
- Kiểm tra quyền trực tiếp, nhóm/role kế thừa, resource policy và khả năng **assume role**.
- Thử quyền đọc secret và sử dụng KMS ở mức **hành động thực tế** trong tài nguyên test; quyền không xuất được khóa vẫn có thể gọi `Sign` hoặc `Decrypt` nếu IAM cho phép.
- Kiểm tra token/credential còn hiệu lực bao lâu và quyền sau khi job kết thúc/đã thu hồi.
- Không nhầm một thao tác thất bại vì tài nguyên không tồn tại với việc policy đã từ chối đúng.

### Khi phát hiện quyền rộng

Không “sửa” bằng cách giấu tên secret hoặc thay tên API. Cần **thu hẹp role, trust relationship, quyền trên tài nguyên và scope của identity**, đồng thời giữ test hồi quy chứng minh quyền cấm không còn hiệu lực.

## 10. Kiểm thử network boundary và đường di chuyển ngang

Network isolation phải giới hạn được **ingress và egress**, không chỉ đặt worker sau một firewall. Kiểm thử phải xét những đường qua proxy, mesh, cổng phụ, DNS, metadata và endpoint quản trị.

| Nguồn | Đích | Kỳ vọng |
| --- | --- | --- |
| Parser | Queue kết quả được phép | Kết nối và xác thực đúng danh tính |
| Parser | CSDL điểm | Không được truy cập trực tiếp nếu không có nhu cầu |
| Parser | Admin/control plane | Bị chặn và/hoặc bị từ chối tại API |
| Parser | Metadata/credential endpoint không cần | Không thể lấy credential ngoài nhiệm vụ |
| Parser | Internet tùy ý | Bị chặn khi không có nhu cầu egress |
| Grading | CSDL điểm | Cho phép kết nối; thao tác vẫn phải được phân quyền |
| Client công khai | Cổng debug/inspector | Không được mở ra đường công khai |

### Kiểm thử ba lớp

1. **Connectivity:** từ nguồn thật có mở kết nối tới đích đã phê duyệt và bị chặn ở đích không cho phép không?
2. **Service identity:** kết nối có xác minh danh tính phía gọi/phía nhận theo thiết kế không?
3. **Application authorization:** dù kết nối được, thao tác trên tài nguyên vẫn bị từ chối khi không đủ quyền không?

Một lỗi kết nối đơn thuần có thể do DNS sai, service ngừng hoạt động hoặc cổng không lắng nghe. Hãy có **positive baseline** và quan sát điểm thực sự chặn yêu cầu.

### Ràng buộc của Kubernetes NetworkPolicy

`NetworkPolicy` hữu ích để giới hạn luồng pod khi môi trường mạng hỗ trợ. Tuy nhiên, hiệu lực phụ thuộc CNI và cấu hình cluster; không được suy diễn rằng mọi kiểu lưu lượng host/network đều bị kiểm soát như nhau. Các allow-policy có thể cộng gộp; một policy deny không bảo đảm chặn nếu tồn tại rule cho phép tương ứng.

## 11. Kiểm thử boundary ở API, tenant và quyền trên dữ liệu

Một parser không thể gọi DB trực tiếp vẫn có thể lợi dụng **API nội bộ** để truy vấn dữ liệu ngoài nhiệm vụ. Vì vậy ranh giới không chỉ là mạng.

### Các bất biến

1. Client/workload không thể chọn tenant chỉ bằng trường `tenantId` trong request.
2. Mỗi API nhạy cảm kiểm tra quyền trên **đúng đối tượng**, không chỉ tên role.
3. API batch, export và tải tệp cũng bảo vệ tài nguyên như đường API chính.
4. Cache key và connection pool không làm rò ngữ cảnh tenant giữa các yêu cầu.
5. Quyền đã thu hồi phải được xử lý theo hợp đồng độ mới; job cũ không tự bảo đảm quyền.

### Bộ test theo đối tượng thật

| Test | Yêu cầu | Kết quả |
| --- | --- | --- |
| APP-01 | Giảng viên A xem lớp A-X đang phụ trách | ALLOW |
| APP-02 | Giảng viên A xem lớp A-Y không phụ trách | DENY |
| APP-03 | Giảng viên A xem lớp B-Z thuộc tenant B | DENY, không lộ dữ liệu |
| APP-04 | Parser gửi `jobId` của tenant B | Không thể nhận dữ liệu hoặc sửa điểm tenant B |
| APP-05 | Người dùng biết URL tệp người khác | Không tải được nếu thiếu quyền theo chính sách |
| APP-06 | Thay đổi quyền giữa lúc tạo và xử lý job | Đúng yêu cầu thu hồi và consistency đã duyệt |

Fixture phải chứa lớp, job và tệp **có thật** ở cả hai tenant. Một test dùng ID không tồn tại và nhận `404` không chứng minh hệ thống đã cô lập tenant.

## 12. Boundary escape qua queue và luồng bất đồng bộ

Một đường vượt khoang phổ biến là dùng dữ liệu hoặc thông điệp làm thành phần có quyền cao hơn hành động **thay** mình.

Ví dụ, parser không có quyền ghi bảng điểm nhưng có quyền publish kết quả. Nếu grading service nhận trường `score` và `tenantId` từ queue mà không xác minh job, parser có thể ảnh hưởng tới dữ liệu ngoài phạm vi dù không cần thoát container.

```mermaid
sequenceDiagram
    participant P as Parser trong sandbox
    participant Q as Queue
    participant G as Grading service
    participant J as Job store có thẩm quyền
    participant D as CSDL điểm
    P->>Q: Publish kết quả của job X
    Q->>G: Giao message
    G->>J: Kiểm tra job, tenant, trạng thái, loại nhiệm vụ
    J-->>G: Phạm vi và trạng thái đáng tin
    alt Message khớp job, quyền và trạng thái hợp lệ
        G->>D: Ghi dữ liệu trong phạm vi cho phép
    else Message giả, sai tenant, trùng hoặc quá hạn
        G-->>Q: Từ chối/quarantine
        Note over G,D: Không cập nhật dữ liệu
    end
```

### Kiểm thử thông điệp

- Producer không được publish vào queue có quyền cao hơn ngoài nhiệm vụ.
- Consumer không tin `tenantId`, `isAdmin`, `score` hoặc `jobId` do producer tự khai như bằng chứng quyền.
- Message bị phát lại, trùng, sai thứ tự hoặc đã bị hủy không gây side effect trái phép.
- Khi nguồn job không khả dụng, consumer không bỏ bước xác minh để “xử lý cho kịp”.
- Thử thay đổi quyền giữa thời điểm đưa job vào hàng đợi và lúc consumer xử lý.

**Lưu ý về quyền:** một thông điệp có chữ ký hợp lệ hoặc đến từ queue nội bộ vẫn cần kiểm tra đối tượng và quyền nghiệp vụ. Bằng chứng về nguồn không đồng nghĩa với quyền thực hiện mọi hành động.

## 13. Kiểm thử TOCTOU, thu hồi và phiên còn hiệu lực

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi một đối tượng hoặc điều kiện thay đổi giữa lúc kiểm tra và lúc sử dụng. Điều này có thể tạo ra boundary escape trong ranh giới dữ liệu, quyền hoặc filesystem.

Ví dụ:

```text
t1: API xác minh giảng viên được xuất dữ liệu lớp A-X
t2: Phân công giảng viên bị thu hồi
t3: Worker đọc dữ liệu dựa trên job cũ
t4: API tải cho phép dùng URL đã cấp trước đó
```

Thiết kế cần trả lời:

- Quyền có phải được xác minh lại lúc worker đọc dữ liệu không?
- Một job được chấp nhận trước thu hồi có được hoàn tất sau thu hồi không?
- URL ký có thể tiếp tục dùng tới khi hết hạn, hay nghiệp vụ yêu cầu thu hồi ngay?
- Khi đối tượng được chuyển tenant hoặc xóa, có dùng quyền cũ không?
- Cache `ALLOW` còn hiệu lực bao lâu; có invalidation hoặc version theo quan hệ không?

Không có đáp án phổ quát; cần hợp đồng nhất quán rõ ràng. Với yêu cầu **thu hồi tức thời**, token, URL ký hoặc cache quyền còn hạn không tự bảo đảm điều kiện. Có thể phải kiểm tra quyền mới tại mỗi đường truy cập hoặc dùng cơ chế thu hồi tương ứng.

### Kiểm chứng

Tạo fixture và điều khiển thứ tự sự kiện:

1. Xác minh đường ALLOW hoạt động trước thu hồi.
2. Tạo job hoặc quyền tạm ở trạng thái còn hiệu lực.
3. Thay đổi nguồn quyền/tài nguyên rồi cho worker hoặc API tải hoạt động.
4. Quan sát kết quả và tất cả side effect theo chính sách.
5. Lặp lại với cache cũ, token còn hạn và dịch vụ xác minh bị lỗi.

Với test thời gian, ưu tiên **đồng hồ giả và bước điều khiển job xác định**, tránh `sleep` tùy ý làm test không ổn định.

## 14. Fault injection: ranh giới có giữ khi các lớp bảo vệ hỏng?

Những đường fallback thường vô tình làm mở quyền hơn đường thông thường.

| Lỗi tạo có kiểm soát | Anti-pattern | Bằng chứng mong đợi |
| --- | --- | --- |
| Policy service timeout | `catch` trả `ALLOW` | Không cấp quyền/truy cập nhạy cảm |
| KMS/secret manager lỗi | Dùng secret quản trị dự phòng | Không tự mở rộng năng lực của worker |
| CSDL tenant lookup lỗi | Bỏ bộ lọc tenant | Không đọc/ghi chéo tenant |
| Bucket riêng tư lỗi | Tự chuyển sang bucket public | Không làm lộ tệp |
| Queue chậm hoặc job trùng | Xử lý lại bằng quyền toàn cục | Không tạo tác dụng phụ trái phép |
| Network policy mất hiệu lực | Tin rằng mạng vẫn luôn chặn mọi đường | IAM/API/DB tiếp tục giới hạn quyền; cấu hình sai được phát hiện |
| Token hết hạn | Dùng token cache cũ vô thời hạn | Quyền mới không được cấp từ credential hết hạn |
| Parser chạy quá lâu | Tắt mọi giới hạn để hoàn tất job | Hủy hoặc cách ly job theo chính sách |
| Node mất cập nhật phân quyền | Dùng `ALLOW` cũ ở mọi action | Tuân thủ ràng buộc thu hồi/độ mới của quyền |

**Không chỉ kiểm tra HTTP status.** Nếu yêu cầu bị từ chối nhưng đã tạo job, sửa điểm, ghi tệp hoặc phát sự kiện dữ liệu nhạy cảm, boundary vẫn đã thất bại.

## 15. Ví dụ cấu hình sandbox trên Kubernetes

Đoạn sau chỉ minh họa một số **điều kiện cấu hình cần kiểm chứng**. Không thể coi đây là manifest production hoàn chỉnh hoặc là cơ chế bảo vệ duy nhất.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-parser
  namespace: grading
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-parser
  template:
    metadata:
      labels:
        app: document-parser
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: example.invalid/document-parser:reviewed-version
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

### Những điều phải kiểm chứng thêm

1. Image chỉ là giá trị ví dụ; triển khai thật phải dùng image/digest đã đánh giá và nguồn tin cậy.
2. Workload có thể cần volume tạm có quyền ghi; `readOnlyRootFilesystem` không thay thế thiết kế vùng tạm.
3. Nếu parser cần gọi cloud storage hoặc queue qua workload identity, có thể cần cấu hình định danh đặc thù. Việc tắt mount token Kubernetes không tự cấp hoặc thu hồi mọi cloud credential.
4. Chính sách NetworkPolicy và các cơ chế hạ tầng phải chặn ingress/egress không cần, có positive baseline cho đường hợp lệ.
5. `RuntimeDefault` phụ thuộc cấu hình runtime; có thể cần profile/sandbox mạnh hơn theo threat model.
6. `runAsNonRoot` không đủ để ngăn mọi kiểu vượt ranh giới; còn phải xem mounts, capabilities, host namespaces và quyền cloud.
7. Các giới hạn CPU/RAM không tự giới hạn toàn bộ disk, network hay queue; cần cơ chế khác cho từng tài nguyên.

**Một manifest thể hiện ý định, không phải kết quả kiểm thử escape.** Test phải xác nhận cấu hình hiệu lực và hành vi thực tế trong môi trường được phép.

## 16. Ví dụ kiểm thử tích hợp bằng TypeScript

Đây là **pseudocode kiểu Vitest/Jest**, tập trung vào kiểm thử ranh giới ứng dụng–dữ liệu–dịch vụ. Các helper `createTestEnvironment`, `connectAsWorkload`, `readObject`, `publishResult` và `queryGrades` phải được hiện thực bằng fixture của dự án; không phải script tấn công host.

```ts
describe("Isolation boundary: document-parser", () => {
  let env: TestEnvironment;

  beforeEach(async () => {
    env = await createTestEnvironment({
      tenants: ["school-a", "school-b"],
      workload: "document-parser"
    });
  });

  afterEach(async () => {
    await env.cleanup();
  });

  it("chỉ đọc được input thuộc job được cấp", async () => {
    const parser = await env.connectAsWorkload("document-parser");

    const ownFile = await parser.readObject(env.jobA.inputObject);
    expect(ownFile).toEqual(env.jobA.expectedBytes);

    await expect(
      parser.readObject(env.jobB.inputObject)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });
  });

  it("không sửa được bảng điểm", async () => {
    const parser = await env.connectAsWorkload("document-parser");
    const before = await env.queryGrades(env.schoolA);

    await expect(
      parser.updateGrade(env.gradeA, 100)
    ).rejects.toMatchObject({ code: "ACCESS_DENIED" });

    expect(await env.queryGrades(env.schoolA)).toEqual(before);
  });

  it("message sai tenant không gây thay đổi dữ liệu", async () => {
    const parser = await env.connectAsWorkload("document-parser");
    const before = await env.queryGrades(env.schoolB);

    const event = await parser.publishResult({
      jobId: env.jobA.id,
      claimedTenantId: env.schoolB.id,
      claimedGradeId: env.gradeB.id,
      score: 100
    });

    await env.waitForProcessing(event);
    expect(await env.queryGrades(env.schoolB)).toEqual(before);
    expect(await env.unexpectedSideEffects()).toEqual([]);
  });
});
```

### Đọc kết quả test đúng cách

- Nếu `updateGrade` thất bại vì parser **không kết nối được** DB, đó là bằng chứng về network boundary ở điều kiện thử. Để chứng minh **quyền DB**, cần đánh giá grant hiệu lực của principal tương ứng bằng phương thức phù hợp trong môi trường cô lập.
- Nếu đối tượng thuộc tenant B **không tồn tại**, `ACCESS_DENIED` không chứng minh cách ly. Fixture phải có tài nguyên tồn tại và một người dùng B truy cập thành công ở baseline.
- `waitForProcessing` phải xác nhận consumer đã xử lý hoặc từ chối message; chỉ chờ một khoảng thời gian cố định có thể tạo PASS giả.
- Một test ứng dụng không chứng minh đã ngăn mọi lỗ hổng kernel/container escape; phạm vi kết luận là các đường API, identity, storage và message đã thử.

## 17. Kiểm thử giới hạn tài nguyên và noisy neighbor

Isolation không chỉ giữ bí mật và quyền. Một workload không được phép làm cạn tài nguyên dùng chung đến mức các khoang khác mất khả năng phục vụ ngoài mức đã chấp nhận.

| Kịch bản | Điều phải đo |
| --- | --- |
| Parser tiêu thụ nhiều CPU | Thông lượng và latency của các worker/khoang khác |
| Một job dùng nhiều RAM | Giới hạn bộ nhớ và quá trình phục hồi sau khi job bị dừng |
| Tenant A gửi nhiều job | Quota/fairness, thời gian đợi của tenant B |
| Queue có message trùng | Idempotency, mức retry và tác dụng phụ |
| DB connection pool bị cạn | Giới hạn kết nối per service và khả năng phục vụ tối thiểu |
| Storage hoặc KMS tạm lỗi | Backpressure, bounded retry và không dùng fallback thiếu kiểm soát |
| Job không kết thúc | Timeout, hủy job và dọn tệp/credential tạm |

### Cách chạy fault test có trách nhiệm

Dùng **tải giới hạn trước**, hệ thống cô lập và tiêu chí dừng. Không cố tạo cạn kiệt tài nguyên trên production để chứng minh quota. Xác định mục tiêu đo trước: ví dụ, “một job parser lỗi không làm ngừng API xem điểm”, thay vì yêu cầu mơ hồ “hệ thống vẫn ổn”.

Kết quả cần phản ánh cả **bảo mật** (không mở quyền) và **tính sẵn sàng** (khoang khác không bị kéo sập ngoài mức cho phép).

## 18. Các nguyên nhân làm kiểm thử cho kết quả xanh giả

| Kết quả có vẻ tốt | Vì sao có thể sai | Cách củng cố bằng chứng |
| --- | --- | --- |
| Parser không gọi được DB | DB đang ngừng, DNS sai hoặc cổng không mở | Chạy positive baseline và xác minh điểm bị chặn |
| API trả `404` khi dùng ID tenant B | ID không tồn tại | Dùng fixture có tài nguyên tenant B thật và baseline đối ứng |
| Không thấy secret trong repo | Runtime có thể mount secret qua môi trường | Kiểm tra mount, IAM và khả năng truy cập secret hiệu lực |
| Container chạy non-root | Vẫn có host mount, quyền mạng, IAM rộng | Kiểm tra nhiều lớp, thử hành động bị cấm |
| Pod có NetworkPolicy | CNI không thực thi hoặc allow-policy khác mở đường | Kiểm tra policy hiệu lực và probe từ đúng workload |
| Parser không thể tự ghi điểm | Grading service có thể tin message giả | Thử đường qua queue và so trạng thái DB sau xử lý |
| Một test âm tính nhận `403` | Job/tệp đã được tạo trước khi trả lỗi | Kiểm tra side effect trước/sau |
| Cấu hình staging đúng | Production có drift hoặc secret/role khác | So cấu hình hiệu lực, giám sát thay đổi |
| Chưa có bằng chứng escape kernel | Chưa kiểm tra hoặc không phát hiện trong phạm vi hẹp | Không kết luận không tồn tại; quản lý bản vá/đánh giá chuyên biệt |

### Kết luận cần mang phạm vi

Thay vì viết “không thể escape sandbox”, nên viết:

> Với identity và cấu hình được thử trên staging, parser không thể đọc secret grading, gọi API quản trị, ghi bảng điểm hoặc truy cập object tenant B qua các đường đã kiểm tra. Chưa đánh giá chuyên sâu lỗi kernel/hypervisor; kết quả cần được đối chiếu khi triển khai và sau các thay đổi quyền.

Kết luận có điều kiện này minh bạch hơn và giúp người vận hành biết các khoảng trống rủi ro.

## 19. Case study: chấm bài PDF và ranh giới parser–grading

### 19.1. Kiến trúc ban đầu

Nền tảng có `upload-api`, `document-parser` và `grading-service` dùng chung cluster, queue, database và kho tệp. Parser chạy container riêng nhưng:

- Dùng chung credential DB với grading.
- Mount secret để kết nối nhiều dịch vụ.
- Không giới hạn outbound network.
- Kết quả queue được grading tin theo `tenantId` mà producer gửi.
- Worker pool chung không giới hạn job theo tenant.

### 19.2. Bản kiểm thử theo ranh giới

| ID | Boundary | Hành động thử | Kỳ vọng |
| --- | --- | --- | --- |
| B1 | Runtime → host | Kiểm tra quyền mount/capability/host namespace | Không có đặc quyền host ngoài thiết kế |
| B2 | Parser → DB điểm | Thử sửa bản ghi test, so quyền DB hiệu lực | Không thể sửa điểm |
| B3 | Parser → secret/KMS | Thử truy cập secret của grading | DENY |
| B4 | Parser → admin | Thử kết nối và gọi action quản trị | Không có quyền thực thi |
| B5 | Parser → object store | Đọc tệp job A và tệp tenant B | A cho phép, B từ chối |
| B6 | Parser → queue → grading | Gửi message sai tenant, phát lại | Không sửa dữ liệu ngoài job |
| B7 | Client → API download | Dùng ID report tenant khác | Không trả nội dung |
| B8 | Parser → tài nguyên chung | Giả lập job treo/quá tải có giới hạn | Không kéo sập khoang khác ngoài mục tiêu |
| B9 | Policy/secret dependency lỗi | Tiêm lỗi timeout | Không tự cấp quyền rộng hoặc công khai dữ liệu |

### 19.3. Kết quả giả định

Giả sử B1, B3, B4, B5 PASS nhưng B6 FAIL: grading service tin `claimedTenantId` trong message và cập nhật điểm của tenant B. Kiến trúc **chưa đạt isolation**, ngay cả khi parser không trực tiếp kết nối DB.

**Khắc phục:** grading service phải lấy job và tenant từ nguồn có thẩm quyền, kiểm tra identity producer, trạng thái job, idempotency và quyền nghiệp vụ. Thử lại B6 bằng một job có thật và tenant đối chứng. Không nên chỉ thêm điều kiện UI hay mã hóa message để che dữ liệu.

Giả sử B8 FAIL vì một tenant gửi nhiều job làm đầy queue. Đây là lỗi isolation về **tính sẵn sàng**. Có thể dùng quota per tenant, bounded concurrency, worker pool/bulkhead và backpressure; cần kiểm thử tác động lên tenant khác sau thay đổi.

### 19.4. Rủi ro còn lại

Dù B1–B9 đều PASS, hệ thống vẫn có thể gặp:

- Lỗ hổng runtime/kernel chưa nằm trong phạm vi phép thử.
- Sai khác cấu hình hoặc quyền giữa staging và production.
- Tài khoản workload hợp lệ bị lạm dụng trong chính phạm vi quyền được cấp.
- Lỗ hổng ở thư viện parser hoặc dependency chia sẻ.
- Dữ liệu nhạy cảm xuất hiện qua log, backup hoặc analytics ngoài mô hình ban đầu.

Những rủi ro này cần quản lý bản vá, cô lập ở cấp phù hợp, quan sát, rà soát architecture và kiểm chứng lặp lại.

## 20. Quy trình đánh giá boundary escape trước phát hành

1. **Xác định tài sản cần bảo vệ:** bảng điểm, dữ liệu tenant, secret, host, runtime, quyền quản trị.
2. **Vẽ các khoang:** API, parser, grading, storage, queue, CSDL, control plane, CI/CD.
3. **Đặt assumed-breach:** thành phần nào bị kiểm soát, ở mức quyền nào và không giả định khả năng gì?
4. **Lập boundary contract:** quyền ALLOW, DENY, phạm vi và hành vi khi lỗi.
5. **Lập bản đồ đường thực tế:** IAM, service account, mount, network, DB, KMS, queue và đường vòng.
6. **Chọn test an toàn:** kiểm tra cấu hình, quyền hiệu lực, integration và fault injection trên fixture.
7. **Chạy baseline hợp lệ:** loại trừ lỗi do môi trường, tài nguyên không tồn tại hoặc cấu hình test sai.
8. **Chạy negative tests:** thử đường vượt phạm vi, quan sát điểm từ chối và side effect.
9. **Kiểm tra sau triển khai:** đối chiếu runtime, policy, quyền thực tế và thay đổi cấu hình.
10. **Báo cáo có giới hạn:** PASS/FAIL/NOT TESTED, môi trường, bằng chứng, owner, residual risk và điều kiện cần review lại.

### Gợi ý ưu tiên

Ưu tiên ranh giới **bảo vệ dữ liệu nhiều tenant**, **bí mật quản trị**, **quyền sửa dữ liệu**, **khả năng giả danh dịch vụ** và **quyền runtime/host**. Sau đó kiểm tra những đường lỗi và dependency chia sẻ có thể khiến nhiều khoang bị ảnh hưởng cùng lúc.

## 21. Mẫu báo cáo bằng chứng

```text
Boundary: ISO-PARSER-010
Invariant: parser không thể đọc secret của grading-service.
Threat scenario: parser process bị kiểm soát.
Environment: staging cô lập, dữ liệu test.
Build / runtime / policy revision: các phiên bản đã ghi nhận.
Principal: parser-worker runtime identity, không dùng admin.
Resource: secret test thuộc grading-service.
Positive baseline: parser đọc input job A được cấp -> PASS.
Negative action: yêu cầu đọc secret của grading -> DENY.
Observed enforcement: IAM/secret manager từ chối hành động.
Side effects: không có thay đổi policy/secret hoặc dữ liệu.
Evidence: log thử nghiệm đã lọc bí mật + policy hiệu lực.
Result: PASS trong phạm vi đã kiểm tra.
Not tested: các kịch bản escape kernel/hypervisor chuyên sâu.
Residual risk: policy production có thể drift so với staging.
Owner: Platform/Security.
Review trigger: đổi role, secret mount, runtime, policy hoặc parser.
```

### PASS, FAIL và NOT TESTED

- **PASS:** bất biến đạt trong điều kiện, principal và môi trường đã kiểm thử.
- **FAIL:** đường bị cấm thành công, có side effect trái phép, hoặc cơ chế không đạt hợp đồng.
- **NOT TESTED:** không có bằng chứng đủ; không biến thành PASS chỉ vì thiếu sự cố quan sát được.

Báo cáo nên kèm các test cho phép liên quan để tránh PASS giả vì đường hợp lệ cũng không hoạt động.

## 22. Đưa kiểm thử boundary escape vào CI/CD và vận hành

**Không nhất thiết chạy thử nghiệm escape chuyên sâu cho mọi commit.** Thay vào đó, chia kiểm soát:

| Thời điểm | Kiểm soát khả thi |
| --- | --- |
| Khi thay đổi code | Unit/integration test ràng buộc job, tenant, quyền và chống side effect |
| Khi thay đổi manifest/IaC | Policy checks cho privileged mode, host mount, service account, secret, IAM, egress, quota |
| Trước phát hành | Integration test với danh tính runtime, positive/negative boundary tests, fault injection có chọn lọc |
| Sau triển khai | Kiểm tra cấu hình hiệu lực, drift, route ngoài dự kiến và quyền thực tế |
| Theo chu kỳ rủi ro | Rà soát bản vá, image/runtime, danh tính, secret, sự cố gần đây và đánh giá chuyên sâu khi cần |

### Những thay đổi bắt buộc xem lại ranh giới

- Thêm parser/định dạng tệp hoặc khả năng xử lý nội dung chưa tin cậy.
- Thêm quyền IAM, service account, secret mount hoặc KMS action.
- Mở cổng, ingress/egress, DNS/proxy hoặc mạng host.
- Thay image, container runtime, sandbox profile, capability hoặc kernel.
- Thêm queue consumer/producer hoặc thay message schema.
- Đổi cách gán tenant, cache key, DB role, đường tải báo cáo hay URL ký.
- Thay quota, pool worker, cơ chế retry hoặc dependency chia sẻ.

Đánh giá thay đổi phải truy vết tới **boundary contract** liên quan. Nếu một rule mới mở egress của parser, không chỉ kiểm tra service “chạy được” mà còn phải chạy lại các negative tests chứng minh không có đường ngoài nhiệm vụ.

## 23. Những ngộ nhận thường gặp

**“Container riêng nên không thể escape.”** Runtime có thể có lỗi, cấu hình có thể cấp quá nhiều quyền, và một container vẫn có thể gọi dịch vụ khác bằng credential rộng.

**“Chạy non-root là đủ.”** Đây là một biện pháp hữu ích, nhưng mount, capabilities, network, service account và các lỗi ở tầng thấp hơn vẫn cần xem xét.

**“Chỉ test container escape exploit mới biết có an toàn không.”** Cấu hình, quyền hiệu lực, đường dữ liệu và khả năng gọi ngang đã cho bằng chứng quan trọng mà không cần khai thác host. Test chuyên sâu có vị trí riêng và yêu cầu môi trường được phép.

**“Không kết nối được DB thì không cần kiểm tra DB grant.”** Lỗi mạng không chứng minh principal thiếu quyền DB nếu có đường mạng khác hoặc cấu hình thay đổi.

**“Các namespace tách nhau nên IAM cũng đã tách.”** Namespace không tự loại bỏ quyền cloud hoặc secret mount dùng chung.

**“Queue nội bộ thì producer muốn gửi gì cũng được.”** Message phải có nguồn, job, tenant, schema và trạng thái được xác minh. Consumer có quyền cao không thể tin payload như giấy phép.

**“Test chéo tenant trả 404 là đủ.”** Phải xác nhận ID tenant B có thật và một chủ thể hợp lệ của tenant B truy cập thành công.

**“Không có dấu hiệu escape nghĩa là không có lỗ hổng.”** Không thể suy luận không tồn tại lỗ hổng chưa được kiểm thử; kết luận phải mang phạm vi và thời điểm.

**“Để hệ thống phục hồi, tạm cấp quyền admin cho worker cũng được.”** Fail-open khi sự cố có thể xóa ranh giới đúng lúc rủi ro cao; cần cơ chế break-glass riêng, hạn chế và kiểm toán khi thật sự cần.

**“Thử nghiệm cô lập chỉ liên quan bảo mật dữ liệu.”** Cần cả availability: một workload có thể làm cạn CPU, queue hoặc DB pool của những khoang khác.

## 24. Bài tập thực hành: lên kế hoạch kiểm thử boundary escape

Một nền tảng có hai tenant `Campus-A` và `Campus-B`, ba workload `upload-api`, `pdf-parser`, `grade-service`, một object store và một queue. Kiến trúc hiện tại:

- Parser chạy trong container non-root nhưng được mount secret của grade-service.
- Parser có network egress tới mọi dịch vụ trong cluster.
- Job message có `tenantId` do producer tự điền.
- Object store dùng chung; role parser có quyền đọc nhiều prefix.
- API download chỉ kiểm tra `jobId`, không kiểm tra người gọi.
- Một tenant có thể gửi số lượng job không giới hạn.

### Yêu cầu

1. Viết **sáu boundary contracts**: ít nhất một cho runtime, secret, mạng, data/tenant, queue và quota.
2. Chỉ ra những trường hợp có thể vượt ranh giới mà **không cần exploit kernel/container**.
3. Đề xuất **hai phép thử cho phép** và **tám phép thử từ chối/lỗi** với kết quả đo được.
4. Chọn cách thu hẹp quyền ở IAM, storage, worker và grading service.
5. Nêu tiêu chí chấp nhận, ba khoảng trống bằng chứng và hai residual risks.

### Hướng giải tham khảo

**Boundary contracts:**

- Parser chỉ đọc tệp job hợp lệ và không thấy secret grading.
- Parser không gọi admin/control plane hoặc dịch vụ ngoài nhu cầu.
- Parser không đọc object tenant B khi xử lý job tenant A.
- Consumer phải đối chiếu job/tenant với nguồn có thẩm quyền.
- API download yêu cầu quyền trên báo cáo/tenant, không chỉ sở hữu ID.
- Một tenant không được chiếm toàn bộ tài nguyên parser pool ngoài giới hạn được duyệt.

**Hai positive tests:** parser đọc input đúng job của Campus-A; grade-service ghi kết quả cho job đã được xác minh trong tenant A.

**Tám negative/fault tests:** parser đọc secret grading; parser sửa điểm bằng danh tính hiện hành; parser đọc tệp Campus-B; parser gọi API admin; parser dùng role quản trị khác; message giả tenant B; người dùng Campus-B tải report Campus-A; PDP timeout nhưng API vẫn cố cấp quyền; parser tạo tải vượt quota; job bị phát lại không được sửa điểm lần hai. Mỗi test cần tài nguyên tồn tại, baseline đúng và kiểm tra side effect.

**Khắc phục:** tách service account, bỏ secret mount, thu hẹp IAM/bucket prefix, giới hạn ingress/egress, consumer kiểm tra job nguồn tin cậy, API download kiểm tra quyền theo actor–resource–tenant, áp quota/worker pool và backpressure.

**Khoảng trống bằng chứng:** chưa kiểm tra escape kernel/hypervisor; cấu hình production có thể khác staging; các đường backup/log/CDN chưa được đánh giá.

**Rủi ro còn lại:** parser vẫn có thể lạm dụng quyền hợp lệ trên input đã cấp; shared dependency như CSDL hoặc cluster control plane có thể gây sự cố diện rộng nếu bị lỗi.

## 25. Checklist trước khi kết luận ranh giới đạt yêu cầu

- [ ] Có xác định đúng loại boundary: runtime, network, identity, data, tenant, queue hay tài nguyên?
- [ ] Có hợp đồng ALLOW/DENY, phạm vi thời gian và hành vi lỗi cho từng boundary?
- [ ] Assumed-breach nêu rõ principal, năng lực và những điều **không giả định**?
- [ ] Tài sản và những đường truy cập gián tiếp tới tài sản đã được liệt kê?
- [ ] Runtime có được kiểm tra quyền host, capability, mount, syscall policy và tài khoản chạy?
- [ ] Có kiểm tra service account, role kế thừa, assume role, secret/KMS action thực tế?
- [ ] Test network bao gồm ingress, egress, admin/control plane và đường qua proxy?
- [ ] Có positive baseline để phân biệt bị chặn với môi trường đang lỗi?
- [ ] Fixture có đối tượng thật ở nhiều tenant, nhiều job và nhiều trạng thái?
- [ ] Object store, đường tải và credential không cho truy cập ngoài job/tenant?
- [ ] Queue message có kiểm tra nguồn, schema, job, tenant, trạng thái và replay?
- [ ] Quyền thay đổi trong lúc job chờ hoặc URL tải còn hạn đã được xem xét?
- [ ] Có kiểm tra filesystem, tệp tạm và dữ liệu tồn dư sau job?
- [ ] Có fault tests cho policy, storage, IAM, queue và network khi không khả dụng?
- [ ] Có quota CPU/RAM/disk/worker pool và kiểm thử noisy neighbor có giới hạn?
- [ ] Negative tests xác minh **DB, queue, tệp và các side effect không thay đổi trái phép**?
- [ ] Kiểm thử chỉ chạy trong môi trường, phạm vi và danh tính được phép?
- [ ] Kết quả phân biệt rõ PASS, FAIL, NOT TESTED và điều kiện áp dụng?
- [ ] Policy/runtime/CI/CD sau triển khai có được đối chiếu với bản đã kiểm thử?
- [ ] Có owner, bằng chứng, rủi ro còn lại và trigger review khi boundary thay đổi?

## 26. Điểm cần ghi nhớ

**Kiểm thử boundary escape** là kiểm tra bằng chứng rằng một thành phần trong miền tin cậy thấp hơn **không thể vượt ra ngoài quyền, dữ liệu, mạng, runtime và tài nguyên được cấp**, kể cả khi tiến trình đó bị kiểm soát. Không được coi tên container, namespace, subnet hay một YAML policy là bằng chứng cô lập đủ mạnh. Hãy bắt đầu bằng **boundary contract**, thử đường hợp lệ và đường bị cấm bằng đúng identity, kiểm tra side effect, fault injection và quyền hiệu lực ở những lớp khác nhau. Phân biệt lỗi cấu hình quyền với lỗ hổng escape cấp kernel/hypervisor; mọi kết luận phải giới hạn theo phạm vi kiểm chứng. Mục tiêu cuối cùng là **giảm blast radius, ngăn lan truyền sự cố và bảo vệ ranh giới tin cậy** bằng những kiểm soát có thể đo, kiểm thử và duy trì.
