# Refactor shared credential

Trong một hệ thống lâu năm, nhiều dịch vụ, cron job, máy chủ và cả nhân viên vận hành có thể cùng dùng một tài khoản database `app_admin`, một API key hoặc cùng một mật khẩu để kết nối tới hệ thống đối tác. Cách làm này dễ triển khai ban đầu nhưng khi một tiến trình bị xâm nhập, **toàn bộ thành phần dùng chung bí mật đều nằm trong phạm vi ảnh hưởng**. Tổ chức cũng khó biết ai thực sự gây ra một thao tác, không thể thu hồi quyền của một consumer mà không ảnh hưởng consumer khác, và thường ngại xoay khóa vì sợ ngừng hoạt động.

**Refactor shared credential** là quá trình thay mô hình nhiều chủ thể dùng chung một thông tin xác thực bằng **danh tính và quyền phù hợp cho từng workload hoặc chủ thể**, cùng cơ chế quản lý vòng đời credential có thể xoay, thu hồi, giám sát và kiểm chứng. Đây không phải đơn giản là đổi tên biến môi trường hoặc copy một secret thành nhiều secret có cùng giá trị. Giá trị bảo mật đến từ **tách danh tính có thể xác minh, tách quyền được thực thi và giảm phạm vi mất an toàn khi một credential bị lộ**.

Bài học thuộc chương **Legacy refactoring** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Việc chuyển đổi phải vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và giảm **bề mặt tấn công**, trong khi tôn trọng ràng buộc thực tế của ứng dụng legacy: khó dừng dịch vụ, phiên kết nối sống lâu, thiếu owner, cấu hình phân tán và phụ thuộc bên thứ ba không dễ thay đổi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt shared credential, shared account, workload identity, secret, token, service principal và quyền hữu hiệu của một tài khoản.
2. Lập danh sách các chủ thể đang dùng credential chung và xác định đường đi của bí mật từ build/deploy tới runtime, log, backup và công cụ vận hành.
3. Phân tích rủi ro bị lộ bí mật, đặc quyền quá mức, không thể quy trách nhiệm, khó thu hồi và những dependency ẩn trong hệ thống legacy.
4. Thiết kế mô hình thay thế có danh tính riêng, policy tối thiểu, credential ngắn hạn hoặc cơ chế federation khi khả thi.
5. Lập kế hoạch chuyển đổi từng phần: tạo identity mới, kiểm tra quyền, cutover consumer, theo dõi, thu hồi tài khoản cũ và xử lý rollback an toàn.
6. Chứng minh bằng negative tests, audit và kiểm thử sự cố rằng mỗi consumer chỉ có thể thực hiện đúng chức năng được cấp.
7. Nhận biết khi một dịch vụ legacy không hỗ trợ identity riêng và lựa chọn broker hoặc adapter được bảo vệ như biện pháp cô lập tạm thời có thời hạn.

## 2. Shared credential là gì và khác gì shared secret?

**Credential** là thông tin hoặc bằng chứng dùng để xác thực một chủ thể: mật khẩu, API key, access token, chứng chỉ client hoặc tổ hợp các yếu tố khác. **Secret** là dữ liệu bí mật cần giữ kín; nhiều credential chứa secret, nhưng một số cơ chế danh tính dựa vào khóa phần cứng hoặc credential do nền tảng cấp không yêu cầu ứng dụng lưu mật khẩu lâu dài.

**Shared credential** trong bài này là credential được **nhiều chủ thể độc lập** cùng sử dụng để hệ thống đích nhận diện họ như một danh tính hoặc một nhóm quyền chung. Cần phân biệt:

| Trường hợp | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| Nhiều service dùng một user DB | API, worker, cron đều đăng nhập `legacy_app` | Một service bị lộ có thể dùng quyền của cả ba |
| Nhiều nhân viên dùng tài khoản admin chung | `root-support` | Không quy trách nhiệm theo cá nhân, thu hồi nhân viên khó |
| Nhiều tenant dùng một API key | Mọi tenant gọi gateway đối tác qua key duy nhất | Khó giới hạn tenant, lộ một key ảnh hưởng mọi tenant |
| CI và runtime dùng cùng secret | Pipeline build và ứng dụng production dùng cùng token | Script dependency trong CI có thể lấy quyền production |
| Nhiều tiến trình có bản sao cùng secret | Mỗi container có biến `SHARED_PASSWORD` | Copy nhiều nơi không tạo danh tính độc lập |
| Secret khác nhau nhưng cùng role quá rộng | Worker A/B có key riêng, đều là global admin | Tách truy vết một phần nhưng blast radius vẫn quá lớn |

Một ứng dụng có thể dùng **cùng IdP hoặc cùng nguồn quản lý credential** mà vẫn không phải dùng chung credential: mỗi service được cấp danh tính, audience, scope và quyền riêng. Ngược lại, đặt các giá trị khác nhau vào hai biến cấu hình mà tất cả vẫn xác thực thành cùng một superuser thì chưa đạt mục tiêu.

### 2.1. Vì sao credential chung từng phổ biến?

Trong hệ thống cũ, mô hình này thường xuất hiện vì đơn giản hóa kết nối, thư viện driver chỉ hỗ trợ username/password, không có hệ thống cấp danh tính workload, tác vụ batch được sao chép từ ứng dụng chính, hoặc nhu cầu tránh downtime khi thay đổi. Review cần hiểu nguyên nhân kỹ thuật để chọn lộ trình thực tế, **không** tự giả định mọi trường hợp dùng chung là do sơ suất của đội phát triển.

## 3. Hậu quả bảo mật và vận hành

### 3.1. Mở rộng phạm vi tác động khi bị lộ

Nếu service chỉ tạo thumbnail có được credential DB đọc toàn bộ hồ sơ tài chính, việc khai thác một parser ảnh có thể dẫn đến lộ dữ liệu ngoài nhiệm vụ. Credential chung biến **quyền ứng dụng mạnh nhất** thành quyền mặc định của mọi consumer.

### 3.2. Thiếu khả năng truy vết chính xác

Log database ghi `actor=legacy_app` khi API, cron và worker cùng dùng tài khoản đó. Một số log bổ sung có thể gắn `service_name`, nhưng trường tự khai bởi mã ứng dụng không thay thế danh tính được dịch vụ đích xác minh. Nếu một consumer bị xâm nhập, kẻ tấn công có thể giả mạo nhãn ứng dụng.

### 3.3. Thu hồi và xoay khóa trở thành thao tác nguy hiểm

Khi muốn chặn worker bị chiếm, vô hiệu hóa user chung sẽ cắt cả API hợp lệ. Đội vận hành có xu hướng trì hoãn thu hồi, giữ secret lâu dài hoặc duy trì cửa hậu tương thích. Đây là **rủi ro bảo mật do nợ kiến trúc gây ra**.

### 3.4. Lan truyền bí mật qua quá nhiều môi trường

Secret có thể xuất hiện trong biến môi trường, file cấu hình, image, job scheduler, runner CI, công cụ hỗ trợ, backup, bản dump và tài liệu triển khai. Kể cả sau khi đổi credential ở DB, các bản sao cũ vẫn có thể được sử dụng nếu tài khoản chưa bị vô hiệu hóa.

### 3.5. Vượt ranh giới trách nhiệm

Một tài khoản dùng đồng thời để đọc dữ liệu, sửa schema, chạy migration và backup khiến không thể áp dụng separation of duties. Một lỗ hổng ở tầng API có thể được dùng để thao tác schema hoặc xóa bảng, mặc dù API không có nhu cầu thực hiện việc đó.

## 4. Preflight trước khi refactor: đừng đổi mật khẩu vội

Việc thay credential chung ngay mà chưa biết đầy đủ consumer có thể cắt các job thưa chạy theo tuần/tháng, một công cụ recovery hoặc tích hợp chỉ hoạt động lúc sự cố. Trước thay đổi, cần lập **inventory có bằng chứng**.

### 4.1. Xác định nơi credential được dùng

| Hạng mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Principal tại hệ thống đích | Credential ánh xạ tới user/role/key nào? | Danh sách identity và quyền hữu hiệu |
| Consumers | Service, job, máy chủ, công cụ, nhóm người nào đang dùng? | Metadata kết nối, cấu hình triển khai, owner xác minh |
| Môi trường | Production/staging/dev có dùng chung không? | Inventory secret reference và môi trường |
| Điểm lưu | Secret manager, file, env, CI variables, máy cá nhân? | Metadata về vị trí, không xuất plaintext |
| Quyền hiện tại | SELECT/INSERT/UPDATE/DELETE/admin/list/export cụ thể? | Policy/IAM/DB grants và test kiểm chứng |
| Hoạt động thực tế | Tần suất, bảng/API đích, giờ chạy, ngoại lệ? | Audit từ hệ thống đích, job schedule, metrics |
| Phụ thuộc ẩn | Agent backup, migration, monitoring, recovery? | Kiểm tra với vận hành và các job hiếm |
| Khả năng đổi | Driver hỗ trợ re-auth, cert, token, secret reload? | Kết quả thử trong môi trường kiểm soát |

**Không** in credential ra màn hình, commit vào tài liệu hoặc gửi nó đến hệ thống giám sát khi kiểm kê. Điều cần thu thập là **định danh tham chiếu, phạm vi quyền và bằng chứng usage**, không phải giá trị secret.

### 4.2. Cẩn thận với thông tin từ log

Một credential chung có thể chỉ cho biết username ở server, chưa đủ xác định consumer. Có thể đối chiếu địa chỉ kết nối, workload metadata, thời điểm job và audit ở phía nguồn, nhưng không coi IP hay `application_name` do client tự khai là danh tính bảo mật. Nếu không thể truy nguồn chính xác, hãy ghi `UNKNOWN_OWNER` như một **blocker của cutover**, thay vì tự kết luận credential đã không còn dùng.

### 4.3. Bảng inventory tối thiểu

```text
Legacy identity: legacy_orders_rw
Target resource: orders database
Current privileges: SELECT/INSERT/UPDATE/DELETE trên nhiều schema
Consumers:
  - order-api (liên tục, owner Backend)
  - invoice-worker (theo queue, owner Billing)
  - nightly-report (hằng đêm, owner Data)
  - migration-runner (theo release, owner Platform)
  - unknown legacy cron (chưa xác minh, trạng thái BLOCKED)
Secret references: vault path ref, env key name (không chứa giá trị)
Cutover prerequisite: xác định owner cron và quyền thật từng consumer
```

Inventory chỉ hoàn tất khi mỗi consumer có owner, nhiệm vụ, nhu cầu truy cập, môi trường, phương thức cấp lại và kế hoạch xác nhận sau chuyển đổi.

## 5. Threat model và trust boundaries của credential chung

Hãy lập sơ đồ đường mà credential đi qua và những tài nguyên nó có thể mở:

```mermaid
flowchart LR
    CI[CI / deploy pipeline] --> CFG[Secrets / config distribution]
    CFG --> API[Order API]
    CFG --> WRK[Invoice worker]
    CFG --> JOB[Nightly job]
    CFG --> MIG[Migration runner]
    API --> DB[(DB: shared principal)]
    WRK --> DB
    JOB --> DB
    MIG --> DB
    DB --> AUD[(DB audit)]
    O[Operators / scripts] --> CFG
```

Sơ đồ cũ cho thấy nhiều đường có thể tiết lộ cùng một secret; DB nhìn thấy một principal dù các nguồn khác nhau. Dựa trên sơ đồ, đánh giá:

1. **Ranh giới người → công cụ:** nhân viên có thể xem/copy secret hay chỉ kích hoạt thao tác đã được ủy quyền?
2. **CI → production:** build script có thể đọc secret production không?
3. **Control plane → runtime:** ai sửa secret reference, policy hoặc service identity?
4. **Service → database/cloud:** DB/API có biết chính xác service nào đang gọi không?
5. **Tenant → service:** credential dùng chung có bỏ qua chính sách tenant ở tầng dữ liệu không?
6. **Backup/restore:** secret hoặc phiên cũ có quay lại từ image/cấu hình backup không?

Một mô hình đe dọa hữu ích cần gồm ít nhất: worker bị thực thi mã tùy ý, tài khoản CI bị chiếm, nhân viên cũ giữ secret, token xuất hiện trong log và một môi trường staging vô tình có quyền production.

## 6. Xác lập bất biến bảo mật cho trạng thái đích

Trước khi chọn vault hoặc sản phẩm IAM, hãy định nghĩa những điều **phải luôn đúng** sau refactor:

```text
INV-01. Mỗi workload production có danh tính có thể xác minh riêng.
INV-02. Không workload nghiệp vụ nào dùng credential DB admin.
INV-03. API, worker và report job chỉ có quyền theo đúng nhiệm vụ.
INV-04. Không service nào có thể dùng identity của service khác
        nếu không có ủy quyền hợp lệ và được kiểm tra.
INV-05. Thu hồi identity của một worker không tự làm API khác mất quyền.
INV-06. Không có secret dùng chung giữa CI build và runtime production.
INV-07. Thao tác nhạy cảm có audit nhận diện được principal thực,
        thời điểm, tài nguyên và kết quả.
INV-08. Khi thiếu credential hoặc cấp quyền thất bại, hệ thống
        không fallback sang superuser cũ.
INV-09. Không có secret cũ còn hiệu lực sau khi cutover hoàn tất.
```

Các bất biến cần được sửa cho hợp đồng hệ thống đích. Ví dụ, trong một ứng dụng cũ DB có thể chỉ hỗ trợ một số role cơ bản; khi đó có thể cần broker ở giữa để thực thi quyền theo job. Đừng đánh dấu hoàn tất bất biến chỉ vì thêm một field `service_name` vào kết nối.

### 6.1. Rõ ràng về giới hạn

Việc dùng một principal DB riêng cho từng service giúp giảm quyền và cải thiện audit, nhưng **chưa tự phân quyền từng người dùng cuối**. Nếu cùng một `orders_api` identity được quyền xem mọi tenant, API vẫn phải kiểm tra `actor + action + resource + tenant` tại điểm truy cập; trong trường hợp rủi ro cao cần chính sách DB/row-level hoặc broker bổ sung.

## 7. Thiết kế trạng thái đích: danh tính riêng và quyền tối thiểu

Một sơ đồ đích minh họa:

```mermaid
flowchart LR
    A[Order API: order-api identity] --> PA[Policy / authz của API]
    PA --> DB[(Orders DB)]
    B[Invoice worker: invoice-worker identity] --> PB[Policy theo job]
    PB --> DB
    C[Reporting job: report-reader identity] --> DB
    D[Migration runner: migration identity tạm] --> DB
    IDP[Workload identity / IAM] --> A
    IDP --> B
    IDP --> C
    IDP --> D
    DB --> AUD[(Audit theo principal)]
```

Mỗi đường có quyền hữu hiệu khác nhau:

| Principal đề xuất | Nhiệm vụ | Quyền ví dụ | Điều phải bị từ chối |
| --- | --- | --- | --- |
| `orders_api` | Tạo và cập nhật đơn | Đọc/ghi bảng đơn theo schema cần thiết | Đổi role DB, sửa schema, xóa backup |
| `invoice_worker` | Tạo hóa đơn | Đọc đúng đơn cần xử lý, ghi trạng thái hóa đơn | Đọc hồ sơ không liên quan, sửa ACL, tạo user DB |
| `report_reader` | Xuất báo cáo đã duyệt | Đọc view/procedure đã giới hạn phạm vi | UPDATE/DELETE dữ liệu giao dịch |
| `migration_operator` | Nâng cấp schema theo release được duyệt | Quyền DDL có thời hạn, đúng DB/schema | Không duy trì quyền admin cho ứng dụng hằng ngày |
| `backup_operator` | Sao lưu/phục hồi theo quy trình | Quyền theo tác vụ được cấp | Không xem dữ liệu tùy tiện ngoài nhiệm vụ |

Mẫu quyền chỉ có ý nghĩa nếu được thực thi tại hệ thống đích. “Read-only” không tự hạn chế dữ liệu nếu tài khoản có thể đọc toàn bộ bảng nhạy cảm; nên dùng view/procedure có giới hạn, điều kiện tenant, RLS khi phù hợp hoặc broker được kiểm tra.

### 7.1. Ưu tiên identity không phải secret lâu dài

Khi nền tảng và dịch vụ đích hỗ trợ, có thể dùng **workload identity federation**, credential tạm có thời hạn hoặc xác thực dựa trên danh tính môi trường thực thi thay vì một mật khẩu chung tồn tại nhiều năm. Ví dụ: service có identity từ nền tảng, sử dụng kết nối được xác thực để nhận token ngắn hạn cho đúng audience/resource.

Lợi ích gồm giảm secret lưu trên đĩa, thu hẹp thời hạn sử dụng credential bị lộ và dễ tách policy theo workload. Nhưng điều đó chỉ đúng khi identity nguồn đáng tin, quyền federation đúng scope, token được ràng buộc và nơi nhận xác thực đúng `issuer`, `audience`, subject và hạn sử dụng. Token ngắn hạn vẫn có thể bị sử dụng trong khoảng hiệu lực.

### 7.2. Khi vẫn phải dùng username/password

Một số DB hoặc đối tác cũ chỉ hỗ trợ mật khẩu/API key. Khi đó vẫn có thể cải thiện đáng kể:

- Mỗi consumer một user/key hoặc một phạm vi riêng nếu hệ thống đích hỗ trợ.
- Secret lưu trong cơ chế quản lý tập trung có truy cập theo workload identity.
- Không đưa secret vào image, repository, command-line argument hoặc log.
- Lập lịch rotation và quy trình khôi phục cho từng consumer.
- Tách môi trường production, staging, dev; không dùng cùng password giữa các vùng.
- Với hệ thống không hỗ trợ multi-key, xem xét adapter/broker phía server, tránh copy credential rộng ra nhiều consumer.

## 8. Phân tách bảo mật giữa con người và service

Tài khoản dùng chung giữa nhiều nhân viên là một bài toán khác tài khoản dùng chung giữa microservice. Con người cần danh tính cá nhân, xác thực phù hợp, quyền theo vai trò/ngữ cảnh và audit có thể truy xuất tới người thực hiện. Tài khoản service không nên được dùng để đăng nhập tương tác thường ngày.

| Đối tượng | Thiết kế ưu tiên | Ghi chú |
| --- | --- | --- |
| Nhân viên vận hành | Tài khoản cá nhân qua SSO/MFA, role phù hợp | Không chia sẻ `admin` password |
| Automation | Workload identity riêng, quyền ngắn hạn theo job | Không dùng token cá nhân của một nhân viên |
| Migration | Quyền nâng cao có phê duyệt, thời gian và mục đích xác định | Tách khỏi quyền API runtime |
| Hỗ trợ khẩn cấp | Break-glass theo quy trình có kiểm toán, giám sát và hậu kiểm | Không coi là credential chung dùng hằng ngày |
| Đối tác | Credential theo ứng dụng/tenant/phạm vi khi được hỗ trợ | Giới hạn quota, audience, nguồn và hạn sử dụng |

**Break-glass** là ngoại lệ được thiết kế để xử lý sự cố đặc biệt. Nó cần xác thực/kiểm soát mạnh, lưu trữ bảo vệ, phạm vi phù hợp, kiểm soát sử dụng, cảnh báo và diễn tập. Không để credential khẩn cấp được hard-code vào ứng dụng như “phương án dự phòng” khi phân quyền lỗi.

## 9. Giới hạn quyền tại database và tài nguyên đích

Tách credential mà không thay đổi policy là **mới tách danh tính, chưa hoàn thành đặc quyền tối thiểu**. Một số DB dùng role theo schema, object hoặc lệnh; một số cloud API dùng IAM theo action/resource; bên thứ ba có scope API key. Lập ma trận **consumer × action × resource × điều kiện**, rồi hiện thực ở nơi nhận:

| Consumer | Thao tác được cấp | Phạm vi hợp lệ | Kiểm chứng |
| --- | --- | --- | --- |
| Order API | `SELECT/INSERT/UPDATE` đơn hàng | Các bảng/view phục vụ đơn; tenant được xác minh tại API | Thử đọc bảng nhân sự hoặc thay đổi schema phải bị từ chối |
| Invoice worker | Đọc đơn, tạo hóa đơn | Job đã được cấp; chỉ bảng/vùng cần thiết | Job ngoài tenant bị từ chối tại broker hoặc DB |
| Report reader | `SELECT` view báo cáo | Loại trường và phạm vi được phê duyệt | `UPDATE/DELETE` và bảng thô bị từ chối |
| Migration runner | DDL đúng schema/release | Thời hạn và quy trình change được duyệt | Token hết hạn không còn quyền DDL |
| Support | Thao tác theo vụ việc được phân công | Không toàn bộ DB | Ghi rõ actor, reason, thời hạn và audit |

### 9.1. SQL minh họa tách role

Ví dụ sau mô tả **ý định** trong một hệ quản trị hỗ trợ role và GRANT tương ứng; cú pháp và quyền mặc định có thể khác nhau theo phiên bản và cấu hình:

```sql
-- Ví dụ nguyên tắc, không chạy nguyên xi trên production.
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE orders TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON reporting.approved_order_summary TO report_reader;

-- Không cấp DDL, không cấp quyền ghi và không kế thừa admin.
-- Review default privileges, role inheritance và quyền PUBLIC.
```

Đừng chỉ xem các câu `GRANT` mới. Kiểm tra **quyền hữu hiệu** từ role kế thừa, membership, quyền mặc định/public, owner privilege, security-definer procedure, quyền qua view và các role có thể `SET ROLE`/assume. Một role mang tên `readonly` vẫn có thể đọc toàn bộ dữ liệu nhạy cảm nếu quyền `SELECT` quá rộng.

### 9.2. Tenant isolation không tự xuất hiện khi đổi user DB

Nếu mỗi service có identity riêng nhưng service chính vẫn có quyền đọc tất cả tenant, một lỗi IDOR/BOLA ở API vẫn có thể làm lộ dữ liệu chéo tenant. Cần kiểm tra actor, tenant, action và resource tại điểm thực thi; nơi có rủi ro phù hợp có thể bổ sung row-level security hoặc truy cập qua thủ tục/view được scope. Với connection pool, phải bảo đảm ngữ cảnh tenant không rò giữa hai request.

### 9.3. Kiểm tra các kết nối không thường xuyên

Backup, migration và tác vụ kiểm kê có thể cần quyền khác với request thông thường. Không vì một script hiếm dùng quyền cao mà cấp quyền đó cho mọi instance ứng dụng. Tách principal và thực thi quyền ngắn hạn khi có sự phê duyệt, có audit và khả năng thu hồi.

## 10. Khi hệ thống đích không hỗ trợ nhiều credential: broker và adapter

Một hệ thống ERP legacy hoặc đối tác có thể chỉ cấp **một API key** cho toàn tổ chức. Trong trường hợp này, không thể tạo tách biệt ở hệ thống đích chỉ bằng cách phát nhiều “token nội bộ” cho consumer. Một lựa chọn là xây **credential broker / adapter** có đặc quyền, giữ key gốc và cung cấp những API nghiệp vụ hẹp cho các consumer.

```mermaid
flowchart LR
    A[Service A: identity A] --> G[Gateway / broker có authz]
    B[Service B: identity B] --> G
    C[Job C: identity C] --> G
    G --> Q[Quota, action, tenant, validation, audit]
    Q --> L[Legacy adapter duy nhất giữ credential gốc]
    L --> P[Legacy external API]
    Q --> AUD[(Audit riêng)]
```

Broker phải:

1. Xác thực nguồn caller/workload, không tin `service_name` do payload tự khai.
2. Ràng buộc action, tenant, resource và mục đích đã xác minh với quyền caller.
3. Chỉ hỗ trợ các operation nghiệp vụ cụ thể; tránh proxy `path + method + body` không giới hạn.
4. Kiểm tra đối tượng, tham số, đầu ra, quota, rate limit và giới hạn fan-out.
5. Giữ secret trong workload riêng, không gửi raw credential cho client/service.
6. Bảo vệ egress, truy cập mạng, log/audit và xác thực chiều đi tới dịch vụ legacy.
7. Có cơ chế thu hồi một consumer dù key bên dưới vẫn dùng chung.
8. Có kế hoạch dài hạn thay giao thức hoặc tích hợp để thu hồi điểm dùng chung còn lại.

**Giới hạn:** broker là thành phần có đặc quyền cao, trở thành mục tiêu quan trọng và điểm lỗi tiềm tàng. Nếu broker bị xâm nhập, key gốc vẫn có thể bị lạm dụng. Vì vậy mô hình này **giảm phân phối credential**, không tương đương cô lập đầy đủ phía đối tác. Cần hardening, audit độc lập, network policy, giới hạn tài nguyên và quản trị vòng đời nghiêm ngặt.

### 10.1. Chặn confused deputy

Đừng để service A với quyền đọc tài liệu A gửi `documentId=B` cho broker rồi khiến broker quyền cao lấy dữ liệu B. Broker phải kiểm tra quyền trên tài nguyên thực, lấy tenant từ ngữ cảnh có thẩm quyền và ràng buộc request với operation được cấp. Việc đặt tên endpoint `secureProxy` không chứng minh kiểm soát đã tồn tại.

## 11. Lộ trình refactor từng bước thay vì big-bang

Một cuộc chuyển đổi an toàn phải giảm thời gian credential cũ tiếp tục có hiệu lực, nhưng cũng phải tránh vô hiệu hóa khi còn consumer chưa di chuyển. Có thể chia thành những pha có điều kiện:

```mermaid
flowchart TD
    I[Inventory consumers, quyền, secret paths] --> M[Threat model và bất biến]
    M --> N[Tạo principal riêng, grants tối thiểu]
    N --> T[Test quyền âm tính ở môi trường kiểm soát]
    T --> D[Cấp secret ref / workload federation]
    D --> C[Canary một consumer có owner]
    C --> O{Auth, chức năng, audit và quyền đạt?}
    O -->|Không| R[Chặn mở rộng, điều tra, rollback có kiểm soát]
    O -->|Có| E[Chuyển từng consumer và xác nhận]
    E --> U[Kiểm tra legacy identity còn traffic không]
    U --> V{Đã hết phụ thuộc và xử lý đường hiếm?}
    V -->|Chưa| E
    V -->|Có| X[Vô hiệu/revoke legacy credential]
    X --> Z[Test hệ thống vẫn chạy và quyền cũ bị từ chối]
```

### Pha 0 — Đặt điều kiện và ranh giới rollback

Thống nhất yêu cầu không được vi phạm: không giảm kiểm soát truy cập, không tạm mở superuser cho ứng dụng, không gửi secret qua log. Xác định cửa sổ thay đổi, người có thẩm quyền, biểu đồ kiểm tra, điểm dừng và runbook khi migration lỗi.

### Pha 1 — Kiểm kê và đo baseline

Ghi số kết nối hiện tại, nguồn call, tần suất job, lỗi xác thực, quyền hữu hiệu, luồng dữ liệu và phiên lâu. Lưu dấu mốc theo principal/consumer để so sánh trước và sau, nhưng không log giá trị credential.

### Pha 2 — Tạo chính sách và identity mới trước khi chuyển lưu lượng

Tạo principal riêng, cấp quyền tối thiểu và kết nối thử. Kiểm tra cả **đường hợp lệ phải hoạt động** và **đường trái phép phải thất bại**. Đừng triển khai credential mới chưa được cấp đủ quyền rồi chữa bằng cách cho quyền admin vì phát sinh lỗi.

### Pha 3 — Canary consumer

Chuyển một workload có owner rõ và lưu lượng giới hạn. Xác nhận danh tính ở **hệ thống đích**, không chỉ biến cấu hình trong ứng dụng. Đảm bảo không có fallback âm thầm sang shared credential cũ.

### Pha 4 — Chuyển từng nhóm phụ thuộc

Chuyển API, worker, batch, pipeline, support tool theo kế hoạch. Với job ít chạy, cần một lần thực thi có kiểm soát hoặc bằng chứng chủ sở hữu xác nhận. Theo dõi mỗi consumer mới có login đúng principal, quyền đúng và không tăng lỗi nghiệp vụ.

### Pha 5 — Thu hồi và loại bỏ credential chung

Khi đã chứng minh không còn consumer hợp lệ dùng credential cũ, **vô hiệu hóa principal hoặc thu hồi credential ở hệ thống đích**. Dọn bản sao secret/reference, pipeline và cấu hình cũ. Tái chạy negative tests để chứng minh credential cũ không thể đăng nhập, đồng thời xác nhận các consumer mới vẫn hoạt động.

### Pha 6 — Duy trì và giám sát

Thiết lập rotation, expiry, ownership, cảnh báo đăng nhập sai hoặc đặc quyền bất thường; cập nhật runbook recovery và onboarding service mới để tránh quay về mô hình shared credential sau vài tháng.

## 12. Chiến lược rotation không gây gián đoạn ngoài ý muốn

**Rotation** là thay giá trị credential có thể còn được phép dùng; **revoke** là loại bỏ khả năng sử dụng. Cả hai phải được áp dụng tại hệ thống xác thực đích, không chỉ thay file cấu hình ở client.

### 12.1. Khi hệ thống hỗ trợ nhiều key cho cùng một principal

Một chiến lược có thể là:

```text
1. Xác minh owner, scope, TTL và chính sách rollback.
2. Tạo key mới (chưa xóa key cũ) với quyền không rộng hơn.
3. Lưu key mới trong secret manager; chỉ cấp cho consumer mục tiêu.
4. Deploy/reload consumer, xác nhận kết nối và thao tác bằng key mới.
5. Theo dõi key cũ còn được dùng từ đâu, bao gồm job chạy chậm.
6. Khi điều kiện hoàn tất đạt, revoke key cũ tại hệ thống đích.
7. Kiểm chứng thử dùng key cũ bị từ chối; key mới vẫn hoạt động.
8. Xóa bản tham chiếu cũ và kiểm tra audit.
```

**Hai key khác nhau cùng ánh xạ một principal** có thể giảm downtime khi rotation nhưng không tạo danh tính độc lập giữa service. Vì vậy, đây là bước kỹ thuật hỗ trợ, không thay thế việc tách principal/role.

### 12.2. Khi hệ thống chỉ hỗ trợ một mật khẩu

Cập nhật password có thể cắt các phiên tạo kết nối mới của consumer chưa chuyển. Kế hoạch cần tính cả connection pool, thời hạn phiên, driver reconnect, job scheduler và cách kích hoạt load lại credential. Có thể phải chuyển theo nhiều user mới nếu DB hỗ trợ, hoặc dùng broker/tạm duy trì một vùng tương thích trước khi thu hồi tài khoản cũ.

Không hứa “zero downtime” nếu bên đích không cho phép đồng thời key cũ và mới, và không có cách chuyển kết nối từng nhóm. Đặt lịch phù hợp và thông báo mức gián đoạn có thể xảy ra.

### 12.3. Chú ý token còn hạn và phiên sống lâu

Đổi secret nguồn không luôn chấm dứt mọi session, access token, connection đã mở hoặc URL ký trước. Xác định cơ chế thu hồi ở hệ thống đích: đóng phiên, vô hiệu token, đổi key ký, epoch/deny list, TTL hoặc kết thúc tiến trình bị ảnh hưởng. Cần đo trạng thái thu hồi **tại điểm sử dụng**, không suy từ dashboard secret manager.

## 13. Quản lý secret an toàn trong trạng thái chuyển tiếp

Một nguyên tắc quan trọng: **không gửi giá trị credential qua tài liệu refactor, chat, ticket, commit, PR, log hoặc pipeline output**. Quy trình nên chuyển **secret reference** (đường dẫn/identifier) và quyền truy cập thay vì chuyển plaintext qua tay người.

### 13.1. Mẫu metadata của secret

```yaml
# Dữ liệu minh họa; không chứa thông tin xác thực thật.
service: invoice-worker
environment: production
credential_reference: secrets/prod/invoice-worker/db
principal: invoice_worker
target: orders-db
allowed_operations:
  - read_order_for_invoice
  - write_invoice_status
rotation_owner: platform-secrets
review_due: policy_defined
```

Metadata giúp review quyền, owner và vòng đời; bản thân `credential_reference` có thể tiết lộ cấu trúc nội bộ nên vẫn cần quyền xem phù hợp.

### 13.2. Phân tách nhiệm vụ trong cấp secret

Người viết ứng dụng có thể đề xuất scope, nhưng không nhất thiết có quyền đọc secret production. Pipeline triển khai có thể gắn workload identity với secret reference mà không hiển thị plaintext trong logs. Thay đổi policy cần audit và phê duyệt theo rủi ro; ứng dụng runtime thường chỉ cần **đọc đúng secret của mình**, không được tạo, xóa hoặc liệt kê mọi secret.

### 13.3. Tránh đường rò khi debug

Secret có thể lọt ra qua:

- In biến môi trường khi lỗi startup, chạy `set`, `env` hoặc dump config.
- Ghi full connection string chứa password vào exception/trace.
- Chụp heap/core dump, debug memory, file log tại máy build.
- Truyền secret qua command-line argument dễ nhìn thấy ở process metadata.
- Đóng gói secret vào Docker image, artifact hoặc bản backup không kiểm soát.

Refactor cần đi kèm test redaction, cấu hình collector và phân quyền người truy cập log. Chỉ xóa một dòng log mà chưa thu hồi credential từng bị lộ không xử lý được nguy cơ tồn tại.

## 14. Connection pool, cache và những phiên xác thực khó thấy

Một ứng dụng legacy có thể dùng connection pool mở nhiều session DB với user chung. Sau khi đổi cấu hình sang principal mới, các kết nối cũ vẫn đang hoạt động cho đến khi pool đóng chúng hoặc server hủy. Nếu chỉ xem dashboard ứng dụng đã cập nhật environment, ta có thể kết luận nhầm là đã cutover.

Cần xác minh:

1. Driver có hỗ trợ thay credential khi đang chạy không?
2. Pool tạo mới và tái sử dụng session theo quy tắc nào?
3. Các transaction dài hoặc streaming query có thể giữ phiên cũ bao lâu?
4. Khi secret bị revoke, session cũ có tiếp tục được phép theo chính sách DB không?
5. Có cần rolling restart, drain kết nối hoặc đóng cưỡng bức trong cửa sổ đã duyệt không?
6. Nếu DB dùng session-level tenant context, có biện pháp tránh rò context giữa request không?

### 14.1. Đừng kiểm tra dựa vào tên biến

Ví dụ service có `DB_USER=invoice_worker` sau deploy nhưng DB audit vẫn ghi `legacy_app` vì connection pool chưa mở lại. **Bằng chứng cutover nên đến từ hệ thống đích**: principal thực tế trên session mới, quyền hữu hiệu, truy cập theo mục tiêu, rồi mới so sánh với cấu hình phía ứng dụng.

### 14.2. Rolling migration trong hệ thống có nhiều replica

Canary một pod không có nghĩa mọi replica đã đổi credential. Khi rollout, ghi rõ workload instance, phiên bản image, secret reference, principal kết nối, tỷ lệ lưu lượng và trạng thái health. Không vô hiệu user cũ cho đến khi các replica hợp lệ đã chuyển hoặc đã được drain, ngoại trừ trường hợp ứng cứu bảo mật yêu cầu cắt ngay và chấp nhận gián đoạn.

## 15. Xử lý CI/CD, migration runner và công cụ vận hành

Shared credential thường tồn tại trong pipeline vì runner deploy “cần truy cập mọi thứ”. Đây là một trong những ranh giới có hậu quả lớn: một dependency install script độc hại hoặc tài khoản repo bị chiếm có thể đọc token production.

Thiết kế mới nên:

- Tách job **build/test** không có credential production khỏi **release/deploy** dùng identity chuyên dụng.
- Dùng credential ngắn hạn và audience/environment binding khi nền tảng hỗ trợ.
- Bảo đảm branch hoặc PR không đáng tin không tự kích hoạt công việc có secret production.
- Tách migration runner có quyền DDL khỏi runtime API; approval cho thay đổi schema.
- Đối với công cụ support/recovery, dùng danh tính cá nhân/JIT và audit thay vì đưa password DB admin vào runbook.
- Gắn artifact được build/test với artifact deploy để tránh tải dependency mới ngoài quy trình kiểm tra.

### 15.1. Test đường build bị lạm dụng

Trong môi trường thử, một script build đại diện dependency không đáng tin phải **không thể đọc token deploy production**, không có quyền xuất secret và không được phép sửa cấu hình hạ tầng production. Kiểm tra cả quyền từ máy chạy runner, environment variables, secret mounts và API metadata. Nếu pipeline chỉ tách tên stage nhưng cùng process/runner vẫn giữ token có quyền rộng, ranh giới có thể chưa thật.

## 16. Fallback và lỗi cấp credential: giữ mặc định an toàn

Một trong các anti-pattern nguy hiểm nhất là:

```text
connectWithNewIdentity()
if failed:
    connectWithLegacySuperuser()  # sai: lỗi tạo đường tăng quyền
```

Tùy nhiệm vụ, fallback có thể cần nhưng **không được âm thầm mở rộng đặc quyền**. Thiết kế lỗi nên phân loại:

| Tình huống | Không nên làm | Hành vi bảo vệ được đề xuất |
| --- | --- | --- |
| Identity mới chưa có quyền SELECT cần thiết | Cấp admin cho nhanh | Sửa policy hẹp có review và kiểm thử |
| Secret manager timeout | Đọc password chung từ file hard-coded | Hoãn request/job nhạy cảm, retry có giới hạn theo policy |
| Token hết hạn | Bỏ xác thực hoặc dùng token của service khác | Refresh qua kênh hợp lệ, từ chối nếu không xác minh được |
| DB từ chối role mới | Chạy lệnh bằng `legacy_app` để tránh lỗi | Dừng mở rộng canary, điều tra quyền/schema |
| Một consumer còn dùng secret cũ | Kéo dài quyền cũ vô thời hạn không theo dõi | Xác định owner, quản lý ngoại lệ có hạn, đo và chuyển |
| Rotation làm đứt một kết nối | Tắt audit/logging để giảm tải | Retry và reconnect có hạn, giữ chứng cứ |
| Broker không xác thực được caller | Tin service name trong body | Không thực hiện thao tác đặc quyền |
| Hạ tầng IAM không khả dụng | Cấp quyền rộng tạm thời | Dùng runbook suy giảm chức năng hoặc break-glass được duyệt |

**Fail secure** không có nghĩa phải ngừng toàn bộ ứng dụng: có thể tiếp tục hiển thị dữ liệu công khai nếu không cần credential mới, trong khi job xuất dữ liệu nhạy cảm ở trạng thái `pending`. Nhưng đường nhạy cảm không được chuyển `UNKNOWN` thành `ALLOW` hoặc dùng shared superuser theo thói quen.

## 17. Rollback an toàn không phải quay về quyền quá rộng

Refactor legacy có thể cần rollback, nhưng “khôi phục mọi service về password chung” thường phục hồi cả lỗ hổng ban đầu. Cần chuẩn bị phương án theo mức rủi ro:

1. **Rollback mã nhưng giữ principal mới:** khi mã mới có lỗi không liên quan identity, phiên bản cũ có thể chạy với quyền hẹp nếu tương thích.
2. **Đưa consumer vào read-only/paused:** khi thiếu quyền cần thiết cho thao tác ghi, giảm chức năng tạm thời thay vì cấp admin.
3. **Khôi phục cấu hình mới đúng:** sửa policy/secret reference có kiểm tra và giám sát, không sao chép secret chung.
4. **Duy trì legacy credential tạm có điều kiện:** chỉ khi chưa thể cutover mà không gây hậu quả nghiêm trọng, có owner, hạn chót, giới hạn nguồn, audit, cảnh báo và kế hoạch dứt điểm.
5. **Ứng cứu khi key đã bị lộ:** không khôi phục key đã bị nghi lộ chỉ để có sẵn rollback; ưu tiên revoke/cô lập, điều tra và giảm chức năng.

Mỗi hướng phải xác định thời điểm được phép dùng, ai phê duyệt, scope, ảnh hưởng nghiệp vụ, cách xác minh sau thao tác và điều kiện chấm dứt ngoại lệ. Khi identity chung đã bị revoke và xác nhận không còn dùng, **không nên giữ một bản password dự phòng còn hiệu lực không được quản lý**.

## 18. Audit và quan sát: chứng minh danh tính mới đã được sử dụng

Một refactor được tuyên bố hoàn tất khi file cấu hình đã thay đổi nhưng DB vẫn thấy tài khoản cũ là **chưa hoàn tất**. Cần quan sát hành vi thực tại hệ thống đích, không phụ thuộc hoàn toàn vào log tự khai của ứng dụng.

### 18.1. Bằng chứng trước và sau

| Bằng chứng | Trước chuyển đổi | Kết quả kỳ vọng sau chuyển đổi |
| --- | --- | --- |
| Principal trên kết nối DB/API | `legacy_app` cho nhiều consumer | `orders_api`, `invoice_worker`, `report_reader` riêng |
| Permission grants thực tế | SELECT/UPDATE/DDL rộng | Mỗi principal chỉ có action/resource cần thiết |
| Secret paths và consumer ACL | Một secret cấp cho nhiều workload | Tham chiếu và policy đọc tách theo workload |
| Audit thao tác | Mọi request cùng một username | Principal nguồn riêng, correlation ID, action/resource |
| Sử dụng credential cũ | Có request, login, job định kỳ | Không còn usage hợp lệ qua khoảng quan sát thích hợp |
| Đăng nhập bằng credential đã revoke | Thành công | Bị từ chối tại hệ thống đích |
| Hoạt động nghiệp vụ | Baseline tỷ lệ lỗi/độ trễ | Được theo dõi và không sai lệch ngoài ngưỡng đã duyệt |

Đừng đưa secret hoặc connection string đầy đủ vào báo cáo kiểm chứng. Audit có thể ghi principal, workload source, resource, action, outcome, policy version, thời điểm và correlation ID; những giá trị này cũng cần được bảo vệ theo chính sách dữ liệu.

### 18.2. Chỉ số vận hành

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| Số principal còn được nhiều consumer sử dụng | Theo dõi phần shared identity chưa loại bỏ | Đòi hỏi inventory consumer chính xác |
| Số consumer đã cutover / tổng consumer xác minh | Tiến độ chuyển đổi | Không đếm consumer chưa biết thành “đã xong” |
| Số login/operation bằng principal cũ | Phát hiện phụ thuộc còn tồn tại | Tác vụ hiếm cần thời gian quan sát phù hợp |
| Số quyền admin/broad wildcard còn tồn tại | Theo dõi blast radius | Phải xét quyền kế thừa và quyền thực thi |
| Lỗi authn/authz trên principal mới | Phát hiện scope thiếu hoặc cấu hình lỗi | Không tự cấp quyền rộng chỉ để giảm lỗi |
| Thời gian revoke một credential | Khả năng ứng cứu sự cố | Phải đo cả session/token đang hoạt động |
| Tỷ lệ workload có rotation owner và expiry | Bảo đảm khả năng duy trì sau refactor | Metadata đầy đủ chưa chứng minh rotation chạy |
| Số thao tác nhạy cảm có audit theo principal | Khả năng quy trách nhiệm | Cần audit tại hệ thống đích, không chỉ self-report |

Nếu metric gắn trực tiếp user ID, secret reference chi tiết hoặc session ID vào nhãn có cardinality rất cao, hệ thống quan sát có thể vừa tốn kém vừa tạo kênh rò dữ liệu. Chọn độ chi tiết phù hợp và giữ log kiểm toán ở kho có quyền giới hạn.

### 18.3. Xác nhận thu hồi bằng negative evidence

Thấy số lần dùng tài khoản cũ bằng 0 trong vài phút **không chứng minh** tài khoản đã bị vô hiệu: job theo tháng có thể chưa chạy, còn session sống lâu hoặc một client ngoài inventory đang nghỉ. Sau khi xác nhận đủ phụ thuộc đã chuyển, phải **revoke thực tế** và thử xác thực bằng credential cũ trong môi trường kiểm soát để bảo đảm đích từ chối. Có thể cần đồng thời kiểm tra session cũ và token đã phát còn hiệu lực hay không.

## 19. Ví dụ xuyên suốt: tách một tài khoản DB cho bốn service

### 19.1. Bối cảnh

Nền tảng xử lý đơn hàng có bốn consumer cùng dùng `legacy_orders_rw`:

- `order-api`: xử lý đặt hàng, đọc và cập nhật đơn.
- `invoice-worker`: lấy dữ liệu đơn để tạo hóa đơn.
- `report-job`: mỗi đêm đọc dữ liệu để tổng hợp.
- `schema-migrator`: chạy DDL mỗi lần release.

Tài khoản hiện có quyền đọc/ghi toàn bộ schema, một số quyền quản trị role và khả năng truy cập dữ liệu của mọi tenant. Mật khẩu nằm trong một secret reference dùng chung; CI build, deploy job và application đều có quyền đọc vì “đơn giản triển khai”.

**Abuse case 1:** parser trong invoice-worker bị khai thác, kẻ tấn công đọc password chung và truy cập DB để sửa đơn hoặc xem mọi tenant. **Abuse case 2:** một dependency install script ở pipeline có thể lấy credential production. **Abuse case 3:** khi cần revoke do nghi lộ, đội vận hành không dám khóa user vì sẽ dừng toàn nền tảng.

### 19.2. Ma trận quyền mục tiêu

| Consumer | Cần đọc | Cần ghi | Không được phép |
| --- | --- | --- | --- |
| Order API | Đơn theo phạm vi được xác minh, dữ liệu sản phẩm cần thiết | Tạo/sửa đơn trong phạm vi policy | DDL, sửa user/role, đọc secret và bảng audit nhạy cảm |
| Invoice worker | Đơn tương ứng job và thông tin hóa đơn tối thiểu | Trạng thái hóa đơn cần thiết | Đọc hồ sơ khác tenant, sửa toàn bộ đơn, DDL |
| Report job | View báo cáo được duyệt | Không ghi DB giao dịch | `UPDATE`, `DELETE`, schema admin |
| Schema migrator | Metadata schema cần cho migration | DDL theo kế hoạch release | Tài khoản tồn tại thường trực trong runtime API |

Nội dung permission chính xác phải dựa trên quan sát và review schema. Một hạn chế riêng ở DB hữu ích, nhưng không thay thế authz phía API để biết người dùng cuối có quyền với đơn hàng đó hay không.

### 19.3. Minh họa đường cutover

```mermaid
sequenceDiagram
    participant P as Platform / Security
    participant S as Secrets + IAM
    participant O as Order API
    participant W as Invoice Worker
    participant DB as Database Authority
    P->>DB: Tạo principal mới với quyền tối thiểu
    P->>S: Cấp secret reference riêng hoặc federation
    S-->>O: Nhận credential của order-api qua identity riêng
    O->>DB: Kết nối / query hợp lệ bằng principal mới
    DB-->>O: Thành công
    O->>DB: Thử thao tác DDL không được phép
    DB-->>O: Denied
    S-->>W: Nhận identity của invoice-worker
    W->>DB: Query phạm vi job hợp lệ
    DB-->>W: Thành công
    W->>DB: Thử đọc dữ liệu ngoài scope được bảo vệ
    DB-->>W: Denied
    P->>DB: Kiểm tra các consumer còn dùng legacy identity
    P->>DB: Revoke legacy identity sau khi đủ điều kiện
    DB-->>P: Legacy login bị từ chối
```

Sơ đồ mô tả logic, không nói các bước phải đồng bộ tuyệt đối trên một request. Khi quyền theo tenant được thực thi bằng API hoặc broker, test “worker query ngoài scope” phải xác nhận chính thành phần đó từ chối; không ghi rằng DB đã chặn nếu DB chưa có policy phù hợp.

### 19.4. Kế hoạch theo đợt

**Đợt 1 – Report job:** chuyển tác vụ chỉ đọc trước, cấp `report_reader` quyền `SELECT` view phù hợp, test từ chối ghi và so sánh dữ liệu đầu ra. Đồng thời kiểm tra đây là job chạy hằng đêm chứ không chỉ chạy thử thủ công.

**Đợt 2 – Invoice worker:** dùng identity riêng, giảm số bảng được đọc và ghi, hạn chế queue/DB theo job. Trong giai đoạn một số worker còn chạy code cũ, phải gắn nhãn phiên bản và quan sát principal thật trên DB.

**Đợt 3 – Order API:** tách credential, kiểm tra transaction quan trọng, pool reconnect, user authorization, tenant scope và rollback không mở quyền. Vì API nhận lưu lượng lớn, rollout canary theo instance có health/guardrail rõ.

**Đợt 4 – Schema migrator:** tách role DDL thành công việc theo release, không để bí mật migration trong runtime. Chỉ cấp quyền theo change được duyệt và thu hồi sau xong.

**Đợt 5 – Cắt credential cũ:** xác nhận cả các job theo tuần/tháng, công cụ support, migration và backup. Khi đã đủ bằng chứng, thu hồi quyền sử dụng `legacy_orders_rw`, kiểm tra thử login cũ bị từ chối và không còn session cũ không được phép.

### 19.5. Khi phát hiện worker chưa chuyển

Giả sử lúc cutover, một batch report có lịch ngày 1 hằng tháng vẫn đang dùng tài khoản cũ. Không nên vì dashboard 7 ngày không thấy kết nối mà kết luận credential có thể revoke ngay. Xác định owner và chạy thử trong môi trường được duyệt bằng identity mới, hoặc quản lý một ngoại lệ có thời hạn và giảm quyền cho tài khoản cũ trong phạm vi khả thi. Khi sự cố bảo mật buộc revoke gấp, chấp nhận dừng batch và xử lý theo runbook thay vì giữ cửa cho credential đã lộ.

## 20. Tình huống đặc biệt: SaaS đa tenant, API key đối tác và legacy monolith

### 20.1. Nhiều tenant dùng một key của đối tác

Nếu đối tác hỗ trợ key theo tenant, tạo key riêng, giới hạn quota và scope, quản lý vòng đời độc lập. Nếu chỉ có một key doanh nghiệp, không gửi key đó xuống trình duyệt hoặc nhúng vào app mobile. Đặt key trong adapter/broker server-side, xác thực caller theo tenant, validate thao tác và theo dõi usage. Cần ghi rõ rủi ro còn lại: đối tác vẫn thấy một danh tính chung nên trách nhiệm hạn chế tenant phụ thuộc broker.

### 20.2. Monolith có nhiều module chung một tiến trình

Nếu những module chạy trong cùng tiến trình và dùng một DB connection pool, việc gán `module_name` trong log không làm mỗi module có principal DB độc lập. Có thể:

- Trước mắt tách đường truy cập qua repository API có policy, giảm quyền của **toàn tiến trình**.
- Tách các tác vụ rủi ro (report, import, preview) sang worker/process/service có identity riêng.
- Dần thay module gọi SQL tự do bằng API nghiệp vụ được scope.
- Đưa quyền DDL, backup và administrative action ra khỏi runtime.

**Giới hạn phải công khai:** khi mọi module vẫn có quyền hệ điều hành và credential của cùng process, ranh giới phần mềm bên trong process không chống được mã độc truy cập tài nguyên toàn tiến trình. Kiến trúc tương lai cần đường tách hạ tầng nếu mức rủi ro yêu cầu.

### 20.3. Credential gắn với chứng chỉ client

Chuyển từ một chứng chỉ mTLS chung sang chứng chỉ riêng theo workload có thể cải thiện danh tính và thu hồi. Tuy nhiên phải kiểm tra CA/trust chain, subject/SAN được xác thực và ánh xạ thành policy, vòng đời private key, cơ chế renew/revoke, và nguy cơ một proxy chung đại diện nhiều service mà không giữ được danh tính người gọi gốc. Có chứng chỉ riêng nhưng mọi client vẫn được cấp `admin` ở nơi nhận thì chưa đủ.

## 21. Test matrix cho refactor shared credential

Một chương trình verification cần chứng minh **đường hợp lệ tiếp tục hoạt động**, **đường vượt quyền bị từ chối** và **tài khoản cũ thực sự không còn sử dụng được**.

| Test ID | Tình huống | Oracle / bằng chứng kỳ vọng |
| --- | --- | --- |
| CRED-01 | Order API đăng nhập bằng identity mới | Hệ thống đích ghi principal `orders_api`, chức năng hợp lệ thành công |
| CRED-02 | Order API thử DDL | DB từ chối; không thay schema |
| CRED-03 | Invoice worker cố truy vấn bảng không liên quan | DB/broker từ chối đúng phạm vi |
| CRED-04 | Report reader thực hiện `UPDATE` | Bị từ chối; số hàng không thay đổi |
| CRED-05 | Job tenant A yêu cầu dữ liệu tenant B | API/broker/DB policy tương ứng chặn; không xuất |
| CRED-06 | Workload A thử đọc secret của B | Secret manager/IAM từ chối |
| CRED-07 | Runtime worker thử dùng quyền cloud admin | IAM từ chối, không tạo tài nguyên |
| CRED-08 | CI build script thử truy cập secret deploy | Không có quyền hoặc secret trong build context |
| CRED-09 | Secret manager timeout | Không tự chuyển sang legacy credential |
| CRED-10 | Token/secret mới bị thu hồi | Request mới bị từ chối; phiên cũ xử lý theo policy |
| CRED-11 | Rotate key khi có connection pool | Worker reconnect đúng principal; lỗi trong ngưỡng đã duyệt |
| CRED-12 | Một replica chưa nhận secret mới | Canary/monitor phát hiện; không tự cấp quyền rộng |
| CRED-13 | Job định kỳ sau cutover | Thực thi bằng principal mới, đúng quyền |
| CRED-14 | Credential cũ bị revoke | Login mới dùng credential cũ thất bại ở hệ thống đích |
| CRED-15 | Audit sau refactor | Phân biệt principal, action, resource và kết quả chính xác |
| CRED-16 | Break-glass được gọi | Chỉ đúng người/điều kiện/quy trình có thể dùng, có hậu kiểm |
| CRED-17 | Hạ tầng bên đích từ chối một quyền hợp lệ còn thiếu | Rollout bị dừng, có finding; không dùng superuser |
| CRED-18 | Tác vụ rollback sau cutover | Không khôi phục secret chung trái chính sách |

### 21.1. Kiểm tra quyền hữu hiệu thay vì chỉ tên role

Việc query cấu hình hiện tại cho thấy `invoice_worker` có role `restricted` mới là bằng chứng **một phần**. Test cần thử thao tác thật trong môi trường kiểm soát bằng principal đó. Đồng thời rà soát role inheritance, grants cho `PUBLIC`, stored procedure chạy với quyền owner, wildcard IAM và đường assume role. Những đường gián tiếp này có thể làm quyền thực rộng hơn dự kiến.

### 21.2. Chặn sai lệch giữa test và production

Nếu staging dùng DB khác policy, một negative test ở staging chưa chứng minh quyền production. Nên có policy-as-code diff và kiểm chứng runtime với principal/role và dữ liệu giả ở môi trường tương đương hoặc production theo quy trình an toàn. Ghi kết quả theo commit, bản policy, image, thời điểm, môi trường và owner; không tạo lệnh thử phá hoại trên dữ liệu thật.

## 22. Kế hoạch ứng cứu khi credential chung bị lộ trong lúc chuyển đổi

Trường hợp secret chung bị nghi lộ **không giống** một đợt rotation thường lệ. Ưu tiên giảm tác động và bảo toàn bằng chứng trước việc hoàn thành lộ trình kỹ thuật đẹp.

1. **Phân loại sự cố:** credential nào, quyền nào, nguồn lộ có thể ở đâu, thời gian có thể đã bị lạm dụng và tài sản nào bị ảnh hưởng?
2. **Giới hạn sử dụng:** chặn nguồn hoặc khả năng dùng credential theo cơ chế được duyệt; cân nhắc revoke ngay khi hậu quả giữ credential lớn hơn gián đoạn.
3. **Giữ audit độc lập:** bằng chứng đăng nhập, DB audit, IAM, egress, thay đổi policy, các kết nối còn mở; không đổ secret vào ticket.
4. **Cấp identity thay thế có kiểm soát:** nếu cần khôi phục chức năng, cấp quyền riêng/hẹp cho workload hợp lệ; không tạo một superuser chung khác.
5. **Xử lý session/token:** revoke hoặc hết hạn theo khả năng hệ thống, đóng kết nối đáng ngờ, kiểm tra quyền ở nơi dùng credential.
6. **Điều tra tác động:** dữ liệu đã đọc/xuất, lệnh đã thực hiện, tài nguyên đã sửa, credential thứ cấp có thể đã bị lấy.
7. **Khôi phục theo từng chức năng:** xác minh worker và API hợp lệ, quota, audit, lỗi nghiệp vụ; tránh phục hồi bí mật bị nghi lộ.
8. **Hậu kiểm:** bổ sung test, cập nhật inventory, điều kiện cảnh báo, runbook và kế hoạch loại bỏ shared principal còn lại.

Với hệ thống cực kỳ quan trọng, có thể cần phối hợp pháp lý, bảo mật thông tin, vận hành và nhóm xử lý dữ liệu theo trách nhiệm áp dụng. Không khẳng định một lần đổi password là đã kết thúc sự cố: kẻ tấn công có thể đã tạo credential phụ, đọc dữ liệu hoặc giữ một phiên hợp lệ.

## 23. Mẫu hồ sơ cutover và điều kiện đóng

Để mỗi consumer có thể được bàn giao, dùng một bảng kiểm chứng nhỏ thay vì đánh dấu chung “đã migrate”:

```yaml
# Metadata ví dụ. Không lưu password/key/token ở đây.
consumer: invoice-worker
legacy_principal: legacy_orders_rw
new_principal: invoice_worker
owner: billing-team
environment: production
intended_permissions:
  - order.read_for_invoice
  - invoice_status.write
expected_denials:
  - database.ddl
  - other_tenant.read
  - secret.other_workload.read
test_evidence:
  positive: CRED-01-equivalent
  negative: [CRED-03, CRED-05, CRED-06]
runtime_principal_verified: true
legacy_usage_verified_absent: true
release_gate: approved
```

Ví dụ này minh họa cấu trúc hồ sơ; các giá trị `true` chỉ được điền khi thực sự có bằng chứng. Trong quy trình thực tế, ghi thêm version/image/policy, thời gian quan sát, kết quả xác minh phiên cũ, người phê duyệt, open risk và liên kết tới audit được bảo vệ.

### 23.1. Điều kiện hoàn tất toàn bộ shared identity

Một migration chỉ nên được đánh dấu **closed** khi:

- Mọi consumer có owner và cách xác minh được điều tra; dependency chưa rõ đã được xử lý hoặc chuyển thành rủi ro có quyết định đúng thẩm quyền.
- Principal riêng có quyền thật theo nhu cầu; negative tests vượt quyền đạt.
- Mọi consumer hợp lệ đã chuyển và quan sát được danh tính mới tại đích.
- Quyền đọc secret chung đã bị gỡ khỏi CI, runtime, support tools và các nơi không còn cần.
- Legacy credential đã bị thu hồi/vô hiệu ở hệ thống đích, không chỉ xóa biến môi trường.
- Các phiên/token/key cũ được xử lý theo hợp đồng; thử xác thực mới bằng credential cũ bị từ chối.
- Không có fallback ẩn sang credential quá quyền; incident runbook và rotation owner được cập nhật.
- Các trường hợp chưa giải quyết được ghi rõ hậu quả, hạn chót và phê duyệt rủi ro; không bị đánh đồng với trạng thái hoàn tất.

## 24. Những sai lầm thường gặp khi refactor

| Sai lầm | Vì sao chưa an toàn | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ đổi tên biến `DB_PASSWORD` thành `SERVICE_PASSWORD` | Vẫn dùng một secret cho mọi service | Tạo danh tính và policy riêng |
| Copy secret chung sang các đường vault riêng | Giá trị và quyền phía đích không đổi | Mỗi workload một principal/key được scope |
| Có key riêng nhưng mọi key đều là admin | Blast radius vẫn lớn | Giảm quyền hữu hiệu từng principal |
| Xác thực bằng key mới nhưng tự fallback sang key cũ | Lỗi thành đường tăng quyền | Không fail open; dừng/hoãn chức năng nhạy cảm |
| Chỉ xem login success để nghiệm thu | Không phát hiện quyền quá rộng | Thử truy cập ngoài phạm vi phải bị từ chối |
| Không xét job thưa và tool recovery | Cắt nhầm consumer ẩn | Inventory owner, lịch job, test theo đợt |
| Chỉ xóa secret khỏi source code | Key cũ vẫn được phía đích chấp nhận | Revoke và xử lý session/token |
| Đổi mật khẩu nhưng không drain pool | Session vẫn dùng principal cũ | Xác minh principal thực và quản lý kết nối |
| Dùng một service identity cho tất cả microservice | Không truy vết và thu hồi độc lập | Phân tách identity/workload theo rủi ro |
| Chuyển quyền quản trị sang broker nhưng broker làm proxy mù | Confused deputy vẫn có thể thao tác trái scope | Contract nghiệp vụ hẹp, kiểm tra quyền tại broker |
| Không tách quyền CI và runtime | Dependency build có thể truy cập production | Chia giai đoạn build/deploy, token ngắn hạn |
| Quay về superuser khi rollback | Khôi phục lỗ hổng đã xử lý | Rollback mã trên identity hẹp hoặc giảm chức năng |
| Log đầy đủ connection string khi debug | Tạo bản sao bí mật ngoài kiểm soát | Redaction, rotation/revoke khi đã lộ |
| Đánh dấu hoàn tất khi secret cũ “không thấy traffic” | Không biết session còn sống, job hiếm hoặc key vẫn valid | Revoke thực tế, negative test và thời gian quan sát phù hợp |

## 25. Bài tập thực hành

### Tình huống

Một doanh nghiệp vận hành nền tảng thương mại đa tenant với API, worker gửi hóa đơn, job xuất dữ liệu tháng, công cụ hỗ trợ và pipeline deploy. Mọi thành phần dùng tài khoản DB `business_admin`. Password được lưu trong một biến CI, một secret manager path chung và file cấu hình trên máy chạy job cũ. Tài khoản có quyền `SELECT/UPDATE/DELETE` toàn bộ bảng và DDL. Đội vận hành muốn thay bằng danh tính riêng nhưng lo downtime; một đối tác thanh toán chỉ hỗ trợ một API key cho cả công ty. Có một job chưa xác định owner chạy vào cuối quý.

**Yêu cầu:**

1. Lập inventory ít nhất **sáu consumer/điểm lưu** và đánh dấu mức tin cậy của bằng chứng.
2. Vẽ luồng credential cũ và kiến trúc đích, nêu rõ nơi có trust boundary và nơi dữ liệu/secret có thể bị lộ.
3. Viết ma trận principal mới, action/resource, môi trường và quyền bị cấm; phân biệt user cuối với workload identity.
4. Nêu ít nhất tám bất biến bảo mật, gồm không dùng admin trong runtime, không đọc chéo tenant và không fallback sang key cũ.
5. Đề xuất lộ trình cutover từng bước cho API, worker, job quý, migration và support; chỉ ra blocker của job không có owner.
6. Thiết kế rotation khi DB cho phép đồng thời hai user, khi chỉ cho một password và khi có connection pool giữ session lâu.
7. Đề xuất broker cho API key thanh toán dùng chung: authentication, authorization theo action/tenant, hạn mức, audit và giới hạn rủi ro.
8. Soạn ít nhất mười negative tests; kiểm tra policy ở DB/IAM/secret manager và chứng minh credential cũ không còn dùng được.
9. Đề xuất guardrail/metric để dừng rollout, phát hiện consumer chưa chuyển hoặc quyền mới quá rộng.
10. Viết hai runbook ngắn: lỗi cấp quyền ở canary và nghi lộ password chung giữa migration.
11. Xác định điều kiện đóng hoàn toàn, nêu rõ những điều chưa thể chứng minh và phương án xử lý ngoại lệ.

### Gợi ý đối chiếu

Trọng tâm là tách `business_admin` thành principal cho API, hóa đơn, báo cáo, migration và hỗ trợ, với quyền theo nhiệm vụ và không có wildcard admin. Nguồn password chung ở CI và máy job cũ phải được xử lý; chỉ chuyển vault path mà giữ key gốc không đạt yêu cầu. Job cuối quý là dependency chưa kiểm chứng, nên không tự đánh dấu migration hoàn tất. Đối tác một-key cần broker có policy theo caller, không trao key cho mọi service. Cần có test tích cực để bảo đảm luồng hợp lệ, test tiêu cực để chứng minh quyền ngoài scope thất bại, audit phân biệt principal và bằng chứng revoke credential cũ tại DB. Khi sự cố lộ key, ưu tiên chặn lạm dụng và bảo vệ dữ liệu hơn mục tiêu không downtime bằng mọi giá.

## 26. Checklist review trước và sau cutover

- [ ] Đã xác định tất cả consumer trực tiếp, job hiếm, operator và nơi lưu shared credential.
- [ ] Không lưu plaintext secret trong tài liệu, repository, ticket hoặc log.
- [ ] Đã liệt kê quyền hữu hiệu tại đích, kể cả role kế thừa, PUBLIC, wildcard và quyền ngầm.
- [ ] Có mô hình đe dọa cho việc lộ một credential và đường leo thang quyền.
- [ ] Mỗi workload có owner, identity riêng và scope theo action/resource/tenant khi phù hợp.
- [ ] Người dùng và nhân viên vận hành có danh tính cá nhân, không dùng service account chung.
- [ ] CI build không tiếp cận secret production nếu không thực sự cần; deploy dùng quyền riêng.
- [ ] Worker runtime không giữ credential migration/admin hoặc secret không liên quan.
- [ ] Secret manager kiểm soát ai được đọc và có audit các lần truy cập nhạy cảm.
- [ ] Có kế hoạch rotation/revoke của từng identity và token/session tồn tại sau thay đổi.
- [ ] Có bước kiểm tra credential mới bằng cả positive và negative tests trước khi canary.
- [ ] Có bằng chứng principal thực tế ở DB/API đích, không chỉ môi trường ứng dụng.
- [ ] Connection pool, long-running job, replica và lịch chạy thưa được xét trong cutover.
- [ ] Không có fallback âm thầm sang shared superuser khi authn/authz gặp lỗi.
- [ ] Mỗi bước rollout có guardrail, owner, điểm dừng và rollback không mở quyền.
- [ ] Nếu hệ thống đích chỉ hỗ trợ một key, broker/adapter có policy hẹp và giới hạn được ghi rõ.
- [ ] Có test người dùng/tenant không thể vượt quyền sau khi refactor.
- [ ] Có audit theo principal, action, resource, outcome và correlation ID ở ranh giới đáng tin.
- [ ] Những vùng chưa tách hết được ghi thành rủi ro có hạn, không tuyên bố đã hoàn tất.
- [ ] Shared credential cũ đã bị revoke tại đích và thử sử dụng lại thất bại.
- [ ] Sau khi revoke, các consumer hợp lệ vẫn làm việc đúng theo policy, không có tác động dữ liệu ngoài ý muốn.
- [ ] Quy trình onboarding, rotate, incident và decommission được cập nhật để không tái tạo shared account.

## 27. Ghi nhớ

**Refactor shared credential** là thay một điểm tin cậy quá rộng bằng các danh tính có thể kiểm chứng, quyền nhỏ nhất và vòng đời cấp/thu hồi độc lập. Nhiều secret reference không đồng nghĩa nhiều danh tính, và nhiều danh tính không đồng nghĩa least privilege nếu quyền đích vẫn là admin. Bắt đầu bằng inventory đầy đủ, mô hình đe dọa và bất biến bảo mật; sau đó thiết kế identity riêng, giới hạn quyền, di chuyển từng consumer, kiểm tra cả đường hợp lệ và đường vượt quyền, đo principal thực ở hệ thống đích rồi **revoke credential cũ có bằng chứng**.

Đối với hệ thống legacy chưa hỗ trợ nhiều tài khoản, broker có quyền giới hạn là cách giảm phân phối bí mật nhưng phải thừa nhận rủi ro chung còn tồn tại. Một quá trình chuyển đổi an toàn không vì áp lực downtime mà mặc định quay về superuser; nó có runbook, rollback được kiểm soát, audit và tiêu chí đóng rõ ràng. Kết quả quan trọng không chỉ là ứng dụng vẫn chạy, mà còn là **một consumer bị xâm nhập không còn đương nhiên sở hữu quyền của mọi consumer khác**.
