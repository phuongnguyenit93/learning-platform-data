# Tách deploy và cấp quyền

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **separation of duties (SoD)** cần tách hoạt động triển khai phần mềm khỏi hoạt động cấp, sửa và thu hồi đặc quyền.
2. Xác định những đường **leo thang quyền gián tiếp** khiến một tài khoản tưởng chỉ có quyền deploy vẫn có thể điều khiển tài nguyên hoặc danh tính có quyền cao.
3. Phân định vai trò của người viết mã, người phê duyệt release, dịch vụ CI/CD, người quản trị IAM/RBAC, đội bảo mật và hệ thống kiểm toán.
4. Thiết kế luồng thay đổi ứng dụng và luồng thay đổi quyền có **điểm kiểm soát độc lập**, quyền tối thiểu, mặc định từ chối và khả năng truy vết.
5. Đánh giá trường hợp khẩn cấp, lỗi phụ thuộc, thay đổi cấu hình sau triển khai và kiểm thử quyền bị từ chối trước khi đưa kiến trúc vào production.

## 1. Tình huống mở đầu: token deploy có thể biến thành token quản trị

Một nền tảng SaaS triển khai các dịch vụ bằng pipeline CI/CD. Nhóm phát triển có một tài khoản kỹ thuật `ci-deployer`, ban đầu được giới thiệu là chỉ để cập nhật phiên bản ứng dụng. Trong quá trình xử lý sự cố, tài khoản đó được cấp thêm khả năng tạo IAM role, sửa Kubernetes RoleBinding, đọc secrets và thay đổi chính sách mạng.

Khi thông tin xác thực của pipeline bị lộ, kẻ tấn công có thể:

1. Triển khai phiên bản ứng dụng chứa mã độc.
2. Đổi tài khoản dịch vụ mà ứng dụng sử dụng thành tài khoản đặc quyền hơn.
3. Sửa quyền của tài khoản đó hoặc tạo role mới có phạm vi rộng.
4. Dùng quyền mới để truy cập dữ liệu khách hàng, bí mật và thành phần vận hành khác.
5. Thay cấu hình ghi log hoặc xóa bằng chứng nếu cùng danh tính còn quyền đối với hệ thống kiểm toán.

Ngay cả khi code hiện tại đã kiểm tra quyền người dùng đúng cách, **đường điều khiển triển khai** này có thể trở thành con đường vượt qua toàn bộ lớp bảo vệ của ứng dụng.

Nguyên tắc **tách deploy và cấp quyền** đặt ra một ranh giới: danh tính được phép đưa **artifact đã được phê duyệt** vào một phạm vi triển khai không được mặc nhiên có quyền **tạo, sửa hoặc tự nâng đặc quyền** trong cùng hệ thống. Người có quyền thay IAM, RBAC hoặc chính sách bảo mật cũng không nên tự ý phát hành mã và vô hiệu hóa mọi bước kiểm soát.

> **Câu hỏi kiến trúc:** Nếu chỉ một token pipeline hoặc một tài khoản vận hành bị chiếm quyền, liệu kẻ tấn công có thể đồng thời thay mã đang chạy và sửa mọi cơ chế bảo vệ mã đó không?

Nếu có, hệ thống đang tập trung quá nhiều năng lực ở một ranh giới tin cậy.

## 2. Separation of duties thực sự là gì?

**Separation of duties** là cách phân chia các hành động nhạy cảm cho các chủ thể hoặc các điểm kiểm soát độc lập, để một chủ thể không thể tự mình hoàn thành toàn bộ chuỗi hành động gây rủi ro cao.

Ví dụ, với thay đổi quyền truy cập dữ liệu production, có thể cần một bên **đề xuất**, một bên **xét duyệt** và một cơ chế **thực thi chính sách** không bị bên đề xuất tự sửa. Mức độ tách biệt phụ thuộc vào rủi ro và khả năng vận hành.

Các khái niệm liên quan nhưng không đồng nhất:

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Least privilege** | Mỗi chủ thể chỉ có quyền cần thiết | Pipeline chỉ có thể cập nhật dịch vụ A trong namespace A |
| **Separation of duties** | Không một chủ thể kiểm soát trọn chuỗi hành động nhạy cảm | Người deploy không thể cấp quyền IAM mới cho mình |
| **Two-person rule / four-eyes** | Một hành động nhạy cảm phải qua hai người có thẩm quyền độc lập | Thay quyền production cần người đề xuất và người phê duyệt khác nhau |
| **Just-in-time access** | Quyền cao chỉ tồn tại trong thời gian được phê duyệt | Kỹ sư được quyền khắc phục cấu hình trong 30 phút |
| **Defense in depth** | Có nhiều lớp kiểm soát để một lỗi không dẫn đến xâm phạm toàn diện | Review, policy tại điểm triển khai và giới hạn quyền runtime |
| **Auditability** | Có thể xác minh ai đã thay đổi điều gì và khi nào | Ghi sự kiện yêu cầu, phê duyệt, deploy và thay quyền |

**Tách danh tính không tự động tạo độc lập.** Nếu cùng một người có thể đăng nhập hai tài khoản rồi tự phê duyệt cho mình, hoặc một token CI có thể sửa cả luật phê duyệt lẫn release, việc tách thành hai tên tài khoản không đạt mục tiêu kiểm soát.

SoD cũng không có nghĩa mọi release phải được hai người phê duyệt thủ công. Với các thay đổi rủi ro thấp, nhóm có thể dùng quy tắc đã kiểm định, policy tự động và quyền hẹp. Với quyền quản trị production, thay chính sách bảo mật hoặc truy cập dữ liệu đặc biệt nhạy cảm, kiểm soát độc lập và phê duyệt rõ ràng thường cần chặt chẽ hơn.

## 3. Tài sản và thao tác nào cần phân tách?

Để thiết kế đúng, trước tiên liệt kê **những năng lực có thể tạo thành một đường xâm phạm toàn diện**:

| Năng lực | Một thay đổi hợp lệ | Hậu quả nếu bị gộp quyền thiếu kiểm soát |
| --- | --- | --- |
| **Đề xuất mã** | Sửa logic xử lý tài liệu | Mã độc được đưa vào bản phát hành |
| **Phê duyệt phát hành** | Xác nhận artifact đủ điều kiện lên production | Người tạo mã tự bỏ qua toàn bộ review |
| **Deploy workload** | Thay image của dịch vụ được phép | Đưa image do kẻ tấn công kiểm soát vào môi trường nhạy cảm |
| **Cấp/sửa quyền** | Tạo role, sửa IAM/RBAC, thay quyền DB | Tự nâng quyền hoặc cấp quyền cho mã vừa deploy |
| **Thay mạng và admission** | Sửa ingress, policy kiểm soát workload | Mở đường mới, bỏ qua các ranh giới tin cậy |
| **Quản lý secret/khóa** | Cấp quyền sử dụng hoặc luân chuyển bí mật | Đọc khóa khác phạm vi, giả mạo service |
| **Quản lý CI/CD** | Sửa workflow, runner, biến và môi trường deploy | Thay nguồn artifact, thay danh tính deploy hoặc bỏ kiểm tra |
| **Quản trị kiểm toán** | Sửa cấu hình lưu giữ log có phê duyệt | Tự xóa dấu vết thay đổi hoặc tấn công |
| **Backup/khôi phục** | Tạo, kiểm tra và khôi phục bản sao | Xóa dữ liệu gốc lẫn khả năng phục hồi |

Hai năng lực thuộc nhóm khác nhau có thể tương tác nguy hiểm. Ví dụ, một tài khoản chỉ có `deployment:update` nhưng có thể sửa mọi trường của workload, thay image, đổi service account, mount secret tùy ý và chạy lệnh trong pod. Khi đó quyền “deploy” trên danh nghĩa có thể tạo khả năng **sử dụng gián tiếp quyền của workload khác**.

Vì vậy, phải xem **quyền hiệu quả (effective privilege)**: chủ thể thực sự làm được gì qua mọi đường gọi và phụ thuộc, không chỉ đọc tên vai trò trên IAM hay RBAC.

## 4. Kiến trúc tách luồng phát hành và luồng cấp quyền

Một cách tổ chức là tạo hai luồng có trách nhiệm riêng, cùng bị ràng buộc bởi baseline và chính sách production:

```mermaid
flowchart TD
    DEV["Người phát triển<br/>đề xuất mã"]
    REV["Review mã và build<br/>artifact định danh bất biến"]
    REL["Release approver / policy<br/>xác nhận artifact + môi trường"]
    PIPE["Deploy identity có quyền hẹp<br/>triển khai trong phạm vi"]
    ENV["Runtime workload<br/>service account giới hạn"]
    REQ["Yêu cầu thay đổi quyền<br/>có lý do và phạm vi"]
    SEC["Security / IAM approver<br/>kiểm tra độc lập"]
    IAM["Identity quản lý IAM/RBAC<br/>không dùng làm runtime identity"]
    GUARD["Admission / policy enforcement<br/>kiểm tra khi áp dụng"]
    AUDIT[("Kho audit có quyền riêng")]

    DEV --> REV --> REL --> PIPE --> GUARD --> ENV
    REQ --> SEC --> IAM --> GUARD
    PIPE -. "Sự kiện deploy" .-> AUDIT
    IAM -. "Sự kiện thay quyền" .-> AUDIT
    REL -. "Bằng chứng phê duyệt" .-> AUDIT
    SEC -. "Bằng chứng phê duyệt" .-> AUDIT
```

Hai luồng có thể dùng cùng hệ thống quản lý thay đổi, nhưng **danh tính thực thi**, **quyền sửa chính sách** và **điều kiện phê duyệt** cần được tách đủ để không một bên có thể tự vô hiệu hóa những lớp bảo vệ còn lại.

### 4.1. Phân biệt data plane và control plane

- **Data plane** vận hành nghiệp vụ: xử lý request, đọc/ghi dữ liệu, xuất báo cáo, chạy worker.
- **Control plane** quản lý những điều kiện để data plane hoạt động: triển khai, cấp danh tính, sửa quyền, cấu hình mạng, khóa, chính sách và khả năng quan sát.

Đường **deploy** là một phần của control plane, bởi nó có thể thay chương trình chạy trong data plane. Đường **cấp quyền** cũng nằm trong control plane, bởi nó xác định chương trình đó được phép làm gì. Nếu cả hai ở dưới cùng một token toàn quyền, kẻ tấn công chỉ cần xâm phạm một điểm để thay mã và mở rộng phạm vi truy cập.

### 4.2. Bảng trách nhiệm minh họa

| Vai trò | Đề xuất code | Phê duyệt release | Deploy đã duyệt | Cấp/sửa IAM/RBAC | Thay chính sách bảo mật | Xóa audit |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Developer | Có | Theo quy định, không tự duyệt thay đổi của mình | Không trực tiếp production | Không | Không | Không |
| Release approver | Có thể | Có, theo quy tắc độc lập | Không cần quyền IAM | Không | Không | Không |
| Deploy service identity | Không | Không | Chỉ phạm vi được cấp | Không | Không | Không |
| IAM/Security operator | Không mặc định | Không mặc định | Không mặc định | Có giới hạn, có quy trình | Theo phạm vi trách nhiệm | Không mặc định |
| Policy administrator | Theo phân công | Không mặc định | Không mặc định | Theo phạm vi | Có kiểm soát và phê duyệt | Không mặc định |
| Audit administrator | Không | Không | Không | Không | Không mặc định | Chỉ hành động lưu giữ có kiểm soát |

Đây là **ma trận mẫu**, không phải mô hình tổ chức bắt buộc. Một doanh nghiệp nhỏ có thể phải kết hợp vai trò con người, nhưng vẫn cần phân tách **danh tính thực thi và điều kiện kiểm soát** đối với hành động rủi ro cao. Nếu một người kiêm nhiệm hai vai trò, phải tránh việc họ tự cấp đặc quyền rồi tự triển khai không qua bằng chứng hoặc điểm kiểm soát độc lập.

## 5. Điểm khó: quyền deploy có thể trở thành quyền cấp quyền gián tiếp

Đây là vấn đề thường bị bỏ sót khi nhóm nói “pipeline không có quyền IAM nên đã an toàn”.

### 5.1. Kubernetes: sửa Deployment chưa chắc là quyền hẹp

Một danh tính có quyền tạo/sửa `Deployment` trong namespace có thể có khả năng:

- Chọn image chứa mã tùy ý để chạy dưới danh tính của workload.
- Chọn `serviceAccountName` của workload, nếu môi trường không hạn chế.
- Yêu cầu mount một số secret hoặc volume có thể đọc được bởi pod.
- Chọn cấu hình bảo mật, network, volume hoặc những thuộc tính khác được API cho phép.
- Tạo pod chạy bằng quyền của service account có phạm vi cao hơn, nếu thiếu cơ chế ngăn chặn thích hợp.

Do đó, **chỉ cấm pipeline sửa RoleBinding** chưa đủ để ngăn leo quyền gián tiếp. Phải xét quyền hiệu quả của các pod mà pipeline có thể tạo hoặc sửa.

Các lớp bảo vệ có thể gồm:

1. **Phạm vi namespace/workload:** pipeline chỉ deploy đúng ứng dụng và vùng đã được cấp; không có quyền toàn cluster.
2. **Service account được ràng buộc:** policy không cho tự ý chọn danh tính workload đặc quyền hoặc thay danh tính ngoài danh sách được chấp nhận.
3. **Policy/admission tại điểm áp dụng:** chặn workload chạy đặc quyền, mount tài nguyên không được phép hoặc sử dụng kiểu cấu hình phá baseline.
4. **Giới hạn secret và mạng:** workload không được đọc tùy tiện secret, gọi control plane hoặc vùng dữ liệu ngoài mục đích.
5. **Giới hạn artifact:** release chỉ chấp nhận artifact đã được build/review theo đường phát hành đáng tin và định danh rõ.
6. **Giới hạn khả năng bypass:** danh tính deploy không được tự sửa policy, admission controller hoặc role quản trị để bỏ kiểm tra.

**Lưu ý quan trọng:** Dù có các rào chắn trên, người có thể triển khai **mã tùy ý** vào workload sở hữu quyền đọc dữ liệu vẫn có thể dùng quyền hợp lệ của workload để đọc hoặc phát tán dữ liệu trong phạm vi đó. SoD giữa deploy và IAM **giảm khả năng mở rộng đặc quyền**, không tự bảo đảm mã độc không lạm dụng được quyền mà ứng dụng vốn đã có. Cần kiểm soát nguồn mã, artifact, mạng, quyền dữ liệu và hành vi runtime.

### 5.2. Cloud IAM: quyền “pass role” hoặc gắn danh tính

Trong một số dịch vụ cloud, hoạt động triển khai cần **gắn hoặc ủy nhiệm một vai trò** cho workload. Quyền này có thể được biểu diễn bằng cơ chế như `iam:PassRole`, lựa chọn service principal hoặc gắn identity cho tài nguyên.

Nếu danh tính deploy có thể gắn **bất kỳ role nào**, nó có thể tạo workload dùng role quản trị dù không trực tiếp sửa chính sách IAM. Biện pháp thường cần là:

- Giới hạn chính xác những role được phép gắn, môi trường và dịch vụ nhận role.
- Không cho pipeline tự tạo, tự sửa hoặc tự tăng quyền role có thể gắn.
- Kiểm tra thay đổi identity/role trong manifest và tại API triển khai.
- Bảo vệ các role nền tảng có quyền đặc biệt bằng quy trình khác.

Chi tiết triển khai phụ thuộc nhà cung cấp và dịch vụ sử dụng; không thể giả định mọi API deploy đều có cùng cách kiểm soát role.

### 5.3. CI/CD: người sửa workflow có thể chiếm danh tính deploy

Ngay cả khi pipeline runtime dùng token ngắn hạn, nếu một người có thể sửa workflow hoặc nhánh triển khai được bảo vệ và lập tức chạy nó với quyền production, họ có thể biến pipeline thành công cụ thực thi lệnh bằng quyền deploy.

Vì vậy cần bảo vệ **nguồn định nghĩa pipeline**, cấu hình runner, secret, điều kiện release và quyền sửa nhánh. Phê duyệt của một người độc lập cần gắn với **artifact và cấu hình cụ thể**; nếu mã hoặc cấu hình thay đổi sau phê duyệt, phải xét lại điều kiện cho phép deploy.

## 6. Mẫu luồng triển khai an toàn

Ví dụ về một release production:

1. **Đề xuất thay đổi:** developer tạo thay đổi có mô tả tác động, gồm mã, manifest, cấu hình và yêu cầu về quyền workload nếu có.
2. **Review kỹ thuật:** kiểm tra hành vi, dependency, secret, thay đổi quyền và bề mặt tấn công; thay đổi đặc quyền đi theo luồng phê duyệt riêng.
3. **Build được truy vết:** hệ thống build tạo artifact có định danh bất biến (ví dụ digest), ghi nhận nguồn, cấu hình build và các kiểm tra phù hợp.
4. **Đánh giá policy:** quét manifest **sau render/overlay**; kiểm tra service account, role, ingress, volume, network và bất biến bảo mật.
5. **Phê duyệt release:** người hoặc cơ chế đủ thẩm quyền xác nhận **đúng artifact, đúng môi trường và phạm vi triển khai**.
6. **Deploy bằng danh tính riêng:** pipeline nhận credential có thời hạn/phạm vi giới hạn; chỉ deploy workload được phép, không cấp thêm IAM/RBAC.
7. **Admission/runtime enforcement:** hệ thống đích tiếp tục kiểm tra cấu hình hiệu lực; policy quan trọng không thể bị pipeline tự sửa hoặc bỏ qua.
8. **Xác minh sau triển khai:** kiểm tra actual state, danh tính workload và các hành vi phân quyền; ghi bằng chứng trong audit.

### 6.1. Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant D as Developer
    participant R as Review/Release Gate
    participant B as Build System
    participant P as Deploy Pipeline
    participant C as Cluster/Cloud API
    participant A as Audit

    D->>R: Đề xuất mã + manifest
    R->>R: Review thay đổi, kiểm tra SoD và baseline
    R->>B: Cho phép build release
    B-->>R: Artifact digest và bằng chứng build
    R->>R: Phê duyệt artifact, môi trường và phạm vi
    R->>P: Release đã được chấp thuận
    P->>C: Yêu cầu deploy bằng identity có quyền hẹp
    C->>C: Xác minh quyền + admission/policy
    alt Hợp lệ
        C-->>P: Deploy được chấp nhận
        P->>A: Ghi artifact, identity, thay đổi và kết quả
    else Không hợp lệ
        C-->>P: Từ chối thay đổi
        P->>A: Ghi sự kiện từ chối
    end
```

Lưu ý: việc có digest hoặc chữ ký artifact **không chứng minh mã không có lỗ hổng hoặc mã độc**. Các cơ chế đó giúp xác định artifact và bảo vệ tính toàn vẹn của đường phát hành; vẫn cần review và các giới hạn quyền của runtime.

### 6.2. Rào chắn nên nằm ở đâu?

| Giai đoạn | Kiểm tra quan trọng | Vì sao chưa đủ nếu chỉ có lớp này? |
| --- | --- | --- |
| Pull request | Code review, review manifest, chủ thể phê duyệt độc lập | Có thể deploy đường khác hoặc sửa runtime trực tiếp |
| Build | Truy vết nguồn, dependency, artifact và cấu hình build | Artifact hợp lệ về nguồn chưa chắc an toàn về hành vi |
| Release | Phê duyệt đúng artifact và môi trường | Quyền của tài khoản deploy có thể vẫn quá rộng |
| Cloud/cluster API | IAM/RBAC, admission, giới hạn role/workload | Một administrator đặc quyền cao có thể sửa chính policy |
| Runtime | Xác thực, phân quyền, giới hạn mạng, dữ liệu, secrets | Không ngăn hoàn toàn việc phát hành mã độc nếu pipeline bị chiếm |
| Audit/monitoring | Phát hiện deploy trái phép, đổi role, bypass policy | Không thay thế ngăn chặn trước khi thiệt hại xảy ra |

## 7. Luồng cấp và thay quyền phải tách khỏi release

Thay quyền cho một dịch vụ có thể là yêu cầu hợp lệ khi thêm một tích hợp mới. Không nên biến điều này thành lý do cấp cho pipeline quyền sửa IAM trực tiếp.

Một luồng cấp quyền có thể là:

1. **Workload owner đề xuất:** nêu danh tính ứng dụng, hành động, tài nguyên, môi trường, mục đích và thời gian cần quyền.
2. **Đánh giá rủi ro:** kiểm tra đường truy cập, ranh giới tin cậy, dữ liệu nhạy cảm, đặc quyền tối thiểu, các quyền có thể được dùng để leo thang.
3. **Phê duyệt độc lập:** chủ sở hữu chính sách hoặc người có thẩm quyền xét duyệt thay đổi đặc quyền; yêu cầu không được tự duyệt nếu policy không cho phép.
4. **Thực thi bằng danh tính cấp quyền:** hệ thống quản lý IAM/RBAC áp dụng bản policy đã phê duyệt, có giới hạn phạm vi thay đổi.
5. **Kiểm tra quyền hiệu lực:** xác minh tài khoản đích có đúng quyền cần thiết, không thêm wildcard hoặc quyền truy cập sang tenant/môi trường khác.
6. **Theo dõi và thu hồi:** lưu quyết định, phát hiện drift và rà soát những quyền không còn cần thiết.

### 7.1. Ví dụ yêu cầu cấp quyền tốt

| Trường | Ví dụ |
| --- | --- |
| Chủ thể | `invoice-exporter-prod` |
| Môi trường | Production, dịch vụ xuất hóa đơn |
| Hành động | `storage:read` |
| Tài nguyên | Prefix hóa đơn của tenant có job được phân công, cưỡng chế ở nơi lưu trữ hoặc qua grant |
| Thời gian | Grant ngắn hạn cho từng job, không cấp khóa đọc mọi bucket vĩnh viễn |
| Cơ sở | Tác vụ xuất hóa đơn đã được xác thực và có yêu cầu nghiệp vụ |
| Đánh giá | Kiểm tra ranh giới tenant, egress, loại dữ liệu, khối lượng, thời hạn |
| Phê duyệt | Người được ủy quyền quản lý chính sách dữ liệu |
| Bằng chứng | Policy cuối cùng, thử đọc tài nguyên hợp lệ và thử đọc trái quyền |

Khi một đặc quyền không thể giới hạn theo từng tenant ngay trong quyền cloud, tài liệu cần chỉ rõ cơ chế **bù trừ có thể kiểm chứng** ở tầng ứng dụng hoặc truy cập dữ liệu và nêu rủi ro còn lại.

### 7.2. Tránh cấp quyền nhờ thay đổi triển khai

Một manifest `Deployment` gắn service account mới **có thể là thay đổi bảo mật**, dù file IAM/RBAC không đổi. Do đó, policy release phải nhận biết những thay đổi:

- `serviceAccountName`, annotation liên quan danh tính cloud hoặc quyền workload.
- Quyền truy cập secret/volume và đường kết nối ra ngoài.
- Image hoặc command có thể chạy mã bằng danh tính đặc quyền hiện có.
- Role có thể được gắn qua API cloud khi tạo hoặc cập nhật tài nguyên.

Với thao tác có thể vượt ranh giới này, hệ thống nên yêu cầu policy và review quyền tương ứng trước deploy.

## 8. Minh họa policy kiểm tra SoD bằng logic ở điểm phê duyệt

Đoạn TypeScript dưới đây là **mã giả về quyết định phê duyệt**, không phải thành phần phân quyền production hoàn chỉnh. Đầu vào `VerifiedIdentity` và bằng chứng review phải được lấy từ hệ thống danh tính/quy trình đáng tin; client không được tự gửi tên người duyệt rồi tự coi là hợp lệ.

```ts
type VerifiedIdentity = {
  subjectId: string;
  roles: string[];
};

type ChangeRequest = {
  changeId: string;
  proposerId: string;
  artifactDigest: string;
  targetEnvironment: "staging" | "production";
  requestedPermissionChanges: boolean;
};

type Approval = {
  approverId: string;
  changeId: string;
  artifactDigest: string;
  targetEnvironment: string;
  status: "APPROVED" | "REJECTED";
};

function canRelease(
  deployActor: VerifiedIdentity,
  change: ChangeRequest,
  approval: Approval
): boolean {
  const reviewedArtifactMatches =
    approval.changeId === change.changeId &&
    approval.artifactDigest === change.artifactDigest &&
    approval.targetEnvironment === change.targetEnvironment;

  const independentApproval =
    approval.approverId !== change.proposerId &&
    approval.status === "APPROVED";

  const deployerAllowed =
    deployActor.roles.includes("scoped-deployer") &&
    !deployActor.roles.includes("iam-policy-admin");

  return reviewedArtifactMatches &&
    independentApproval &&
    deployerAllowed &&
    !change.requestedPermissionChanges;
}
```

**Ý nghĩa:** Đường deploy thông thường chỉ chấp nhận artifact và môi trường đã được duyệt, yêu cầu người duyệt khác người đề xuất (với loại thay đổi cần kiểm soát này), đồng thời không tự thực hiện thay đổi IAM/RBAC.

**Giới hạn của mã giả:**

- Việc so sánh `approverId !== proposerId` chỉ bảo đảm khác định danh, chưa chứng minh hai người/đường phê duyệt độc lập. Hệ thống thật phải xác minh quyền phê duyệt, danh tính, tính xác thực và thời hạn của bằng chứng.
- Cờ `requestedPermissionChanges` có thể không phản ánh thay đổi quyền **gián tiếp** qua service account, secret, image hoặc cấu hình runtime. Cần đánh giá manifest đã render và quyền thực tế.
- Hàm này không phải nơi duy nhất có quyền từ chối: IAM, admission, policy engine và resource API vẫn phải cưỡng chế giới hạn.
- Quyền của pipeline cũng phải được kiểm tra theo **môi trường và tài nguyên cụ thể**, không chỉ tên role.
- Bằng chứng phê duyệt cần vô hiệu khi artifact hoặc phạm vi thay đổi; các yêu cầu đã hết hạn hoặc bị thu hồi phải bị từ chối.

### 8.1. Mã giả cho các bất biến ở bước áp dụng

```text
KHI thay đổi workload được gửi tới production:
    YÊU CẦU:
      - caller có quyền deploy đúng workload trong đúng môi trường
      - artifact thuộc release đã được phê duyệt
      - manifest cuối không thêm quyền ngoài baseline
      - service account thuộc danh sách/phạm vi được phép
      - workload không yêu cầu khả năng đặc quyền bị cấm
      - caller không có quyền sửa hoặc tắt policy kiểm tra chính mình
    NẾU thiếu bất kỳ bằng chứng bắt buộc nào:
      TỪ CHỐI thay đổi nhạy cảm và ghi sự kiện phù hợp

KHI thay đổi IAM/RBAC được gửi:
    YÊU CẦU:
      - identity cấp quyền thuộc nhóm/thẩm quyền được quản lý riêng
      - thay đổi có yêu cầu và phê duyệt phù hợp mức rủi ro
      - policy mới không mở rộng quyền vượt phạm vi được duyệt
      - người/tài khoản đề xuất không tự cấp quyền cho mình
    NẾU không đáp ứng:
      TỪ CHỐI và ghi dấu vết
```

Đây là **pseudocode chính sách**, cần chuyển thành rule phù hợp với IAM, Kubernetes admission hoặc công cụ chính sách của hạ tầng cụ thể. Quan trọng là mọi rule phải được áp dụng ở những đường gọi có thể phát sinh thay đổi, kể cả thao tác trực tiếp ngoài pipeline.

## 9. Tình huống đặc biệt: deploy mã tùy ý vào workload có quyền nhạy cảm

Tách quyền deploy khỏi quyền cấp IAM là cần thiết nhưng **không xóa bỏ rủi ro mã triển khai lạm dụng đặc quyền hợp lệ của workload**.

Giả sử `document-api` vốn được đọc dữ liệu riêng của khách hàng theo một tài khoản DB. Nếu kẻ tấn công có thể deploy mã tùy ý vào `document-api`, mã mới có thể dùng thông tin xác thực của workload để đọc những dữ liệu mà tài khoản đó được phép đọc. Việc IAM của pipeline không có `admin` không ngăn hành vi này.

Vì vậy, cần nhìn đường tấn công:

```mermaid
flowchart TD
    X["Mất quyền kiểm soát<br/>repository hoặc pipeline"]
    I["Deploy image chứa mã độc"]
    W["Workload chạy bằng<br/>danh tính hợp lệ"]
    DB["Đọc dữ liệu mà<br/>workload được cấp"]
    IAM["Tìm cách tăng quyền IAM/RBAC"]
    A["Review artifact và<br/>bảo vệ nguồn build"]
    B["Chặn thay role/service account<br/>và policy tại deployment"]
    C["Hạn chế quyền workload<br/>theo tài nguyên/tenant"]
    D["Giới hạn egress,<br/>giám sát và phản ứng"]

    X --> I --> W --> DB
    W --> IAM
    A -. "Giảm khả năng" .-> I
    B -. "Ngăn mở rộng quyền" .-> IAM
    C -. "Giới hạn dữ liệu" .-> DB
    D -. "Giảm lạm dụng" .-> DB
```

Thực hiện least privilege ở **cả deploy identity và runtime identity**, bảo vệ artifact và giới hạn quyền đọc dữ liệu ở nơi lưu trữ hoặc dịch vụ dữ liệu, đồng thời dùng nhiều lớp phòng vệ độc lập.

Nếu workload cần đọc mọi tenant vì nhiệm vụ hợp lệ, tài khoản đó vẫn là điểm nhạy cảm cần review chuyên sâu, cô lập hạ tầng và kiểm soát đường phát hành chặt hơn. Không nên chỉ ghi tên `read-only` và kết luận quyền ít nguy hiểm: đọc toàn bộ dữ liệu nhạy cảm vẫn có thể gây hậu quả lớn.

## 10. Nguyên tắc mặc định an toàn và xử lý lỗi

SoD phải có hành vi định trước khi phê duyệt, policy engine hoặc dịch vụ danh tính không khả dụng.

| Trường hợp | Hành vi an toàn điển hình | Sai lầm cần tránh |
| --- | --- | --- |
| Không tìm thấy bằng chứng phê duyệt release | Không deploy thay đổi production nhạy cảm | Coi không có bằng chứng là được duyệt |
| Artifact đã đổi sau khi được phê duyệt | Yêu cầu đánh giá lại artifact/phạm vi | Dùng approval cũ cho mã mới |
| Policy admission lỗi hoặc không thể đánh giá | Từ chối thay đổi thuộc policy bắt buộc, cảnh báo và xử lý sự cố | Tự tắt policy để pipeline “xanh” |
| Yêu cầu gắn role ngoài danh sách được phép | Từ chối thay đổi hoặc chuyển sang luồng cấp quyền độc lập | Cho phép pipeline tự nâng quyền |
| Tài khoản deploy hết hạn quyền JIT | Yêu cầu cấp mới theo chính sách | Tự dùng token quản trị lâu dài thay thế |
| Dịch vụ IAM bị gián đoạn | Không thực hiện thay đổi quyền chưa được xác minh | Cho phép cấp quyền không kiểm soát |
| Runtime đang hoạt động, release bị chặn | Tiếp tục phục vụ ở trạng thái đã biết an toàn nếu phù hợp | Dừng toàn bộ chức năng không liên quan mà không cần thiết |
| Có yêu cầu xử lý sự cố khẩn cấp | Dùng quy trình khẩn cấp được định nghĩa và kiểm toán | Mở vĩnh viễn quyền quản trị cho mọi kỹ sư |

Chặn deploy mới khi không thể xác minh policy bảo mật không có nghĩa phải dừng mọi request hiện tại. Kiến trúc nên phân biệt **quyết định thay đổi trạng thái bảo mật** với **khả năng tiếp tục phục vụ chức năng hợp lệ**.

## 11. Break-glass và thay đổi khẩn cấp không được xóa ranh giới SoD

Khi production gặp sự cố nghiêm trọng, có thể không đủ điều kiện để chờ toàn bộ quy trình thông thường. Tuy nhiên, đường truy cập **break-glass** phải là một cơ chế có thiết kế trước, không phải một tài khoản `root` dùng chung và tồn tại vô thời hạn.

Một cơ chế khẩn cấp cần xác định:

1. **Điều kiện kích hoạt:** sự cố, mục tiêu phục hồi, phạm vi môi trường và tài nguyên.
2. **Danh tính được xác minh:** ai kích hoạt và có quyền yêu cầu; tránh thông tin xác thực chia sẻ không xác định chủ sở hữu.
3. **Phạm vi và thời gian:** chỉ các quyền cần thiết, thời hạn rõ; có cách thu hồi và xác minh đã thu hồi.
4. **Giám sát độc lập:** phát cảnh báo tới bên không trực tiếp thực hiện, lưu dấu vết khó bị sửa/xóa bởi chính tài khoản khẩn cấp.
5. **Hậu kiểm:** xác nhận các quyền, ingress, role và cấu hình bị nới lỏng đã được thu hồi hoặc chuyển thành thay đổi được phê duyệt.
6. **Diễn tập:** kiểm tra đường khẩn cấp vẫn hoạt động khi phụ thuộc chính gặp lỗi, nhưng không bị biến thành con đường bypass thường trực.

Khi một tài khoản khẩn cấp có quyền bao trùm cả deploy và IAM, đó là **rủi ro tập trung còn lại** phải được quản lý đặc biệt bằng quyền truy cập tối thiểu, khả năng xác minh, cảnh báo và biện pháp bảo vệ phù hợp. Không nên mô tả hệ thống “tách quyền tuyệt đối” nếu tồn tại đường đặc quyền như vậy.

## 12. Các kịch bản đe dọa cần kiểm tra trước triển khai

| Điểm bị chiếm hoặc lỗi | Kẻ tấn công có thể thử gì? | Ranh giới cần chặn hoặc thu hẹp | Bằng chứng kiểm chứng |
| --- | --- | --- | --- |
| Token CI/CD bị lộ | Tạo IAM admin role, sửa RBAC cluster | IAM của deploy identity không có quyền cấp/sửa role | Kiểm thử gọi API IAM/RBAC bị từ chối |
| Token CI/CD bị lộ | Triển khai pod với service account đặc quyền | Admission và policy danh tính workload | Yêu cầu đổi serviceAccount bị chặn |
| Người sửa workflow | Bỏ test, thay artifact sau approval | Bảo vệ branch/workflow, phê duyệt gắn artifact | Thay digest làm approval mất hiệu lực |
| Reviewer lạm quyền | Tự duyệt thay đổi của chính mình | Xác minh actor độc lập, ngăn tự duyệt | Kiểm thử cùng identity đề xuất/duyệt bị chặn |
| IAM operator bị chiếm | Cấp quyền để app mới truy cập mọi tenant | Phê duyệt scope, giới hạn quyền quản lý IAM | Thử role vượt phạm vi bị từ chối/ghi nhận |
| Developer sửa Helm overlay | Mở network/secret mount nhưng không đổi policy file | Kiểm tra manifest cuối, admission | Manifest có cấu hình vi phạm bị chặn |
| Tài khoản deploy dùng ngoài giờ | Dùng credential cũ deploy khi không có release | Token TTL, scope và kiểm tra release | Token hết hạn / release sai bị từ chối |
| Quản trị viên thay đổi policy ngoài pipeline | Tắt admission, tăng role, mở ingress | Phân tách quyền policy, theo dõi drift và audit | Cảnh báo và đối chiếu actual state |
| Credential runtime bị lộ | Đọc secret hoặc DB ngoài nhiệm vụ | Quyền workload, network và data boundary | Kiểm thử truy cập trái quyền thất bại |
| Audit service bị lỗi | Thay quyền mà không có dấu vết bắt buộc | Chính sách ghi nhận bền vững hoặc từ chối thao tác nhạy cảm | Kiểm thử fault injection và kết quả xử lý |

**Kiểm thử âm tính** (negative authorization tests) đặc biệt quan trọng: chứng minh một danh tính **không thể** làm những thao tác gây hại ngoài nhiệm vụ, kể cả khi gọi API trực tiếp thay vì đi qua giao diện quản trị.

### 12.1. Tự kiểm tra đường vượt quyền

Chọn một token pipeline cụ thể và trả lời:

- Nó có thể deploy đến bao nhiêu môi trường, dịch vụ, namespace hoặc tài khoản cloud?
- Có thể chọn hoặc thay service account, role, secret, image và lệnh chạy không?
- Có thể sửa policy đang bảo vệ chính pipeline hoặc workload không?
- Có thể thay nguồn artifact, workflow hoặc điều kiện phê duyệt không?
- Có thể xóa log và backup để che dấu vết không?
- Nếu token bị lộ, có thể thu hồi ở đâu và mất bao lâu để chặn quyền thực tế?

Thực hiện cùng phép kiểm với danh tính cấp quyền IAM: danh tính đó có thể tự deploy mã, sửa workflow, thay admission, đọc data plane hoặc xóa audit hay không?

## 13. Drift sau triển khai: SoD cần được kiểm tra liên tục

Một bảng quyền được thiết kế đúng có thể suy giảm:

- Pipeline được cấp `admin` tạm để khắc phục lỗi rồi không thu hồi.
- Service account mới được gắn vào `Deployment` nhưng không cập nhật mô hình quyền.
- RoleBinding bị sửa trực tiếp trong cluster ngoài Git/IaC.
- Approval rule bị thay đổi, cho phép tự duyệt hoặc bỏ qua review production.
- Token release được tái sử dụng lâu hơn thời hạn cần thiết.
- Quyền đọc audit và quyền xóa audit bị gộp vào cùng danh tính vận hành.

Vì vậy cần đối chiếu ba lớp:

1. **Baseline bảo mật:** đâu là những bất biến, ví dụ deploy identity không được tự sửa quyền IAM/RBAC?
2. **Desired state:** quyền hiện được phê duyệt ở repository/policy/secret manager là gì?
3. **Actual state:** IAM/RBAC, role binding, token, approval rule và workload đang chạy có thực sự đúng hay không?

Ngoài so sánh cấu hình, phải xem **hiệu quả của quyền**: một service account không có role admin nhưng có thể triển khai pod sử dụng credential admin vẫn là đường leo quyền. Tất cả ngoại lệ quyền cao cần owner, thời hạn và bằng chứng thu hồi.

### 13.1. Phục hồi khi phát hiện sai lệch

Nếu phát hiện pipeline có quyền quản trị ngoài phạm vi, hãy đánh giá trước khả năng credential đã bị sử dụng để tạo role, sửa workload, thay policy hoặc truy cập dữ liệu. Thu hẹp quyền và vô hiệu credential phù hợp, điều tra những thay đổi đã được thực hiện, sau đó đưa hệ thống về cấu hình được phê duyệt.

Không nên chỉ sửa tên role trong Git rồi kết luận xong, bởi quyền IAM thực tế, token đang sống, pod đang chạy, bí mật và log có thể còn khác với cấu hình khai báo. Với thay đổi đột xuất, cần phục hồi có kiểm soát để không phá khả năng sẵn sàng hoặc dữ liệu.

## 14. Mẫu Architecture Decision Record (ADR)

```text
ADR-026: Tách quyền triển khai khỏi quyền cấp IAM/RBAC production

Bối cảnh:
- CI/CD triển khai document-api và preview-worker.
- Các workload có quyền truy cập tài liệu riêng của nhiều tenant.
- Nếu token pipeline bị chiếm và có thể tự thay quyền, kẻ tấn công
  có thể mở rộng phạm vi từ deploy sang quyền quản trị và dữ liệu.

Quyết định:
- Deploy identity chỉ được cập nhật các workload được chỉ định.
- Không cấp quyền tạo/sửa IAM role, RoleBinding hoặc admission policy
  cho deploy identity.
- Ràng buộc service account/identity workload bằng policy tại API đích;
  chặn đổi danh tính, mount secret và đặc quyền trái baseline.
- Thay quyền qua luồng yêu cầu riêng và phê duyệt độc lập.
- Release được gắn với artifact digest, môi trường và phạm vi đã duyệt.
- Quyền deploy và grant quản trị có phạm vi/thời hạn giới hạn.
- Sự kiện deploy, cấp quyền và thay policy được ghi ở vùng audit
  mà tài khoản deploy không thể tùy ý sửa/xóa.

Lựa chọn đã cân nhắc:
- Cấp một role toàn quyền cho pipeline để tự deploy và cấp quyền.

Lý do không chọn:
- Token pipeline đơn lẻ có thể vừa thay mã vừa tạo quyền mới,
  biến thành điểm xâm phạm có phạm vi toàn hệ thống.

Đánh đổi:
- Thay đổi chức năng cần quyền mới có thể cần hai luồng phối hợp.
- Cần vận hành admission/policy và giám sát drift.

Kiểm thử chấp nhận:
- Deploy identity không thể tạo/sửa IAM/RBAC hoặc policy.
- Deploy identity không thể gắn service account đặc quyền ngoài phạm vi.
- Đổi artifact sau approval làm release không còn hợp lệ.
- Thay IAM đúng phạm vi qua luồng được duyệt vẫn hoạt động.
- Có thể phát hiện và thu hồi quyền sai lệch.

Rủi ro còn lại:
- Mã độc triển khai vào workload vẫn có thể lạm dụng quyền hợp lệ
  của workload; phải giới hạn dữ liệu, mạng và bảo vệ nguồn artifact.
- Tài khoản khẩn cấp và quyền quản lý hạ tầng tối cao cần kiểm soát riêng.
```

## 15. Bài thực hành: kiểm tra SoD cho hệ thống thanh toán

### Đề bài

Một doanh nghiệp vận hành API thanh toán và dịch vụ đối soát. Hiện trạng:

```text
Developer → Pull Request → CI/CD → Production
                                 ├─ Cập nhật payment-api image
                                 ├─ Sửa IAM role của payment-api
                                 ├─ Sửa Kubernetes RoleBinding
                                 └─ Thay chính sách audit nếu cần

Tài khoản CI/CD: quyền toàn bộ namespace production,
có thể gắn service account bất kỳ và sửa IAM role.

Release approver: chính developer tạo thay đổi.
Lệnh deploy: dùng tag image có thể bị ghi đè.
Quyền đặc biệt: từng được cấp để xử lý sự cố, chưa có thời hạn thu hồi.
```

**Yêu cầu:**

1. Chỉ ra ít nhất **bốn con đường** một token pipeline bị lộ có thể dẫn tới thay quyền, truy cập dữ liệu hoặc che dấu vết.
2. Đề xuất bảng phân công trách nhiệm cho developer, release approver, deploy identity và IAM operator.
3. Vẽ lại luồng triển khai, nêu chính xác điểm kiểm tra artifact, phê duyệt, cấp quyền và admission.
4. Giải thích vì sao chỉ bỏ quyền sửa IAM nhưng vẫn cho thay `serviceAccountName` không đủ để bảo vệ.
5. Đề xuất một quy trình break-glass có giới hạn thời gian, audit và thu hồi.
6. Viết tối thiểu **ba kiểm thử âm tính** và **một kiểm thử dương tính** chứng minh thiết kế vừa an toàn vừa triển khai được.

### Hướng giải tham khảo

Các con đường nguy hiểm gồm sửa trực tiếp IAM, thay RoleBinding, gắn workload vào service account có quyền cao, triển khai mã độc bằng quyền hợp lệ của runtime và tắt/sửa audit. Tag có thể bị thay đổi khiến artifact chạy không chắc trùng với bản được duyệt.

Thiết kế sửa nên sử dụng hai luồng: release artifact được review và định danh bất biến, deploy identity chỉ triển khai workload trong phạm vi đã cấp; thay IAM/RBAC theo yêu cầu riêng với phê duyệt độc lập và enforcement tại API đích. Admission ngăn gắn danh tính đặc quyền ngoài phạm vi và các cấu hình workload phá baseline. Kiểm toán của hai luồng được bảo vệ riêng.

Ví dụ **kiểm thử âm tính**:

- Dùng deploy identity gọi API tạo IAM role hoặc sửa RoleBinding: phải bị từ chối.
- Gửi manifest đổi service account của `payment-api` sang tài khoản đặc quyền: phải bị admission/policy từ chối.
- Đổi artifact digest sau khi được phê duyệt: không thể triển khai bằng approval cũ.

Ví dụ **kiểm thử dương tính**: deploy phiên bản `payment-api` đã được review và phê duyệt, giữ nguyên danh tính và quyền workload trong phạm vi cho phép; triển khai thành công, ghi đúng artifact và dấu vết thay đổi.

Các bài thử cần sử dụng môi trường kiểm thử hoặc quy trình có kiểm soát, đồng thời xác minh kết quả **từ hệ thống thực thi quyền** chứ không chỉ từ trang thông báo của pipeline.

## 16. Checklist review kiến trúc

- [ ] Đã phân loại các hành động: đề xuất code, review, release, deploy, cấp quyền, sửa policy, quản lý secret và kiểm toán.
- [ ] Deploy identity chỉ có quyền cần thiết với đúng workload, môi trường và thời hạn.
- [ ] Deploy identity không thể tự cấp IAM/RBAC, sửa chính sách bảo vệ mình hoặc xóa audit.
- [ ] Đã kiểm tra đường leo quyền **gián tiếp** qua service account, role gắn vào workload, image, pod, secret và mạng.
- [ ] Runtime identity của workload cũng được giới hạn theo hành động, tài nguyên và tenant.
- [ ] Thay quyền production đi qua quy trình riêng có chủ thể phê duyệt phù hợp và bằng chứng.
- [ ] Quy tắc phê duyệt tránh tự duyệt với những hành động rủi ro cao; danh tính và quyền người duyệt được xác minh.
- [ ] Approval gắn với artifact, phạm vi và môi trường; thay artifact hoặc quyền phải được xét lại.
- [ ] Source, workflow, runner, secrets và môi trường deploy được bảo vệ khỏi sửa đổi trái phép.
- [ ] Admission và API đích cưỡng chế policy dù thay đổi đến từ đường CLI trực tiếp.
- [ ] Khi policy/phê duyệt không xác minh được, thay đổi nhạy cảm bị từ chối an toàn.
- [ ] Có đường break-glass được ghi nhận, giới hạn quyền/thời gian và hậu kiểm.
- [ ] Có phát hiện drift giữa cấu hình được phê duyệt với IAM/RBAC và workload thực tế.
- [ ] Đã chạy kiểm thử quyền âm tính, thử thay service account, thử deploy artifact sai và thử thu hồi.
- [ ] Rủi ro còn lại, các phụ thuộc chung và đánh đổi về tốc độ deploy đã được ghi trong ADR.

## 17. Câu hỏi tự đánh giá

1. Vì sao pipeline có quyền deploy nhưng không có quyền `iam:CreateRole` vẫn có thể tạo nguy cơ leo thang đặc quyền?
2. Tách tài khoản deploy và IAM thành hai tên có đủ để bảo đảm separation of duties không?
3. Điều gì phải xảy ra nếu một người sửa artifact sau khi release đã được phê duyệt?
4. Vì sao policy tại admission/API đích quan trọng ngay cả khi CI đã chạy kiểm tra cấu hình?
5. Khác biệt giữa quyền của **deploy identity** và quyền của **runtime identity** là gì?
6. Nếu người viết code có thể tự thay workflow pipeline để bỏ review, lớp SoD nào đã thất bại?
7. Trong tình huống khẩn cấp, làm sao cho phép phục hồi mà vẫn giới hạn quyền và có bằng chứng?
8. Những kiểm thử nào chứng minh tài khoản deploy **không thể** tự tăng đặc quyền?

**Ghi nhớ:** **Tách deploy và cấp quyền là cách giảm khả năng một danh tính kiểm soát cả mã đang chạy lẫn những ranh giới bảo vệ mã đó.** SoD phải được thực thi qua quyền hiệu quả, review độc lập phù hợp mức rủi ro, artifact được định danh, chính sách ở điểm triển khai, đặc quyền tối thiểu của workload và kiểm tra các đường leo quyền gián tiếp. Khi kết hợp mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn và giám sát drift, một sự cố ở CI/CD hoặc tài khoản vận hành sẽ khó lan thành xâm phạm toàn bộ hệ thống hơn.
