# Rà soát quyền định kỳ và thu hồi quyền không còn cần thiết

Trong một nền tảng dữ liệu, tài khoản đã chuyển nhóm vẫn có thể đọc bảng khách hàng; service account của pipeline cũ có thể còn quyền ghi vào khu vực dữ liệu nhạy cảm; hoặc một người đã bị thu hồi quyền trực tiếp nhưng vẫn truy cập được thông qua nhóm IAM. Các quyền tồn đọng này làm tăng khả năng lộ lọt dữ liệu, thay đổi nhầm dữ liệu và lạm dụng tài khoản bị chiếm đoạt.

Vì vậy, **bảo mật dữ liệu** không kết thúc khi cấp quyền đúng ở ngày đầu. Một hệ thống Data Engineering cần **rà soát quyền truy cập định kỳ (access recertification/access review)** và **thu hồi những quyền không còn mục đích sử dụng hợp lệ (access revocation)**, đồng thời chứng minh rằng việc thu hồi đã có hiệu lực trên tất cả đường truy cập liên quan.

Bài học áp dụng cho **data warehouse, lakehouse, pipeline batch/streaming, dbt, Spark, công cụ điều phối, catalog và DataOps**. Trọng tâm là kiểm soát quyền trong suốt vòng đời người dùng, nhóm, tài khoản dịch vụ và tài sản dữ liệu.

## 1. Mục tiêu và nguyên tắc nền tảng

Sau bài này, người học có thể:

1. Giải thích vì sao quyền đã cấp cần được kiểm tra lại theo thời gian và sự kiện thay đổi.
2. Xác định **quyền hiệu lực** khi truy cập đến từ nhiều nguồn: cấp trực tiếp, nhóm, vai trò, chính sách thuộc tính hoặc thông tin định danh liên kết.
3. Lập một chiến dịch rà soát có chủ sở hữu, tiêu chí, thời hạn và bằng chứng.
4. Phân biệt **giữ**, **giảm phạm vi**, **thu hồi**, **tạm đình chỉ** và **cấp lại có thời hạn**.
5. Thực hiện và xác minh thu hồi quyền mà vẫn bảo vệ dữ liệu, pipeline và khả năng kiểm toán.

| Khái niệm | Ý nghĩa trong kỹ thuật dữ liệu |
| --- | --- |
| **Least privilege** | Chỉ cấp mức truy cập nhỏ nhất đủ để hoàn thành công việc được phê duyệt. |
| **Need to know / purpose limitation** | Truy cập phải gắn với nhu cầu, mục đích và phạm vi dữ liệu cụ thể. |
| **Principal** | Chủ thể có thể được cấp quyền: người dùng, nhóm, service account, workload identity hoặc vai trò. |
| **Entitlement** | Quyền cụ thể đối với tài nguyên và hành động, chẳng hạn **SELECT** một bảng, **WRITE** một bucket, hoặc **RUN** một job. |
| **Effective access** | Quyền truy cập thực sự có hiệu lực sau khi tổng hợp mọi cấp quyền, nhóm lồng nhau, vai trò, deny/policy, session và đường truy cập khác. |
| **Access review** | Quy trình xác nhận người/ứng dụng còn cần quyền nào với mục đích gì, dựa trên bằng chứng hiện tại. |
| **Revocation** | Hành động gỡ hoặc vô hiệu hóa một hay nhiều đường cấp quyền, thông tin xác thực hoặc phiên truy cập. |
| **Orphaned access** | Quyền không còn người/chủ sở hữu hay mục đích rõ ràng, ví dụ service account thuộc một dự án đã đóng. |

**Cốt lõi:** quyết định “không còn cần quyền” chỉ là bước đầu. Hoàn thành thu hồi đòi hỏi **kiểm chứng quyền hiệu lực sau thay đổi** và lưu dấu vết để chứng minh kết quả.

## 2. Quyền truy cập tồn tại ở những lớp nào?

Một nhóm kỹ thuật có thể thu hồi quyền trên warehouse nhưng vẫn để đường truy cập tương đương ở object storage hoặc BI export. Vì vậy, kiểm kê phải đi qua **toàn bộ các lớp dùng để đọc, xuất, sửa hoặc vận hành dữ liệu**:

| Lớp | Loại quyền cần xem xét | Ví dụ rủi ro |
| --- | --- | --- |
| Identity provider / IAM | Thành viên nhóm, role assumption, workload identity, tài khoản cũ, quyền quản trị. | Nhân viên đã chuyển nhóm còn trong nhóm có quyền truy cập dữ liệu nhạy cảm. |
| Warehouse / lakehouse catalog | Quyền catalog/schema/table/view; chính sách row/column; quyền tạo bảng, chia sẻ dữ liệu. | Chỉ gỡ SELECT ở một bảng nhưng vẫn có quyền qua view hoặc role cấp cao. |
| Object storage | Đọc/ghi/xóa object, bucket policy, access point, URL chia sẻ, bản sao dữ liệu. | Người dùng bị chặn ở SQL nhưng vẫn tải file Parquet từ storage. |
| Pipeline / orchestration | Quyền xem log, sửa job, chạy lại, kết nối, đọc biến và secrets. | Người có quyền sửa job có thể khiến workload được đặc quyền đọc hộ dữ liệu. |
| Compute / notebook / Spark | Quyền submit job, impersonation, đọc volume/mount, cluster identity. | Notebook chạy dưới một service identity có quyền cao hơn người dùng. |
| dbt / ELT | Tài khoản triển khai, environment credentials, quyền sửa model hoặc chạy jobs. | Người cũ vẫn có thể dùng tài khoản build để ghi đè bảng mart. |
| BI / API / chia sẻ ngoài | Quyền dashboard, dataset, extract, token/API key và đường xuất. | Thu hồi ở kho chính nhưng extract và token còn hoạt động. |
| Sao lưu / thử nghiệm | Snapshot, bản sao ở dev/staging, tệp export, backup phù hợp chính sách. | Dữ liệu đã bảo vệ ở prod nhưng bản sao dev mở rộng quyền. |

### 2.1. Phân biệt quyền trực tiếp và quyền kế thừa

Giả sử **analyst_binh** có hai đường đến bảng **mart.revenue_daily**:

- Quyền **SELECT** trực tiếp cho **analyst_binh**.
- Thành viên nhóm **revenue_readers**, trong khi nhóm này cũng có **SELECT** trên bảng.

Khi chỉ thu hồi grant trực tiếp, **analyst_binh vẫn có thể SELECT** qua nhóm. Tương tự, thu hồi vai trò SQL chưa chắc vô hiệu hóa một object storage credential có thể đọc các tệp dữ liệu gốc.

~~~mermaid
flowchart LR
    A["analyst_binh"] --> B["Grant SELECT trực tiếp"]
    A --> C["Nhóm revenue_readers"]
    C --> D["Role doanh thu"]
    B --> E["mart.revenue_daily"]
    D --> E
    A --> F["Token hoặc phiên hiện có"]
    F --> G["API / bản sao dữ liệu"]
~~~

Sơ đồ cho thấy **nhiều cạnh có thể tạo ra quyền hiệu lực**. Cần kiểm tra chính sách thực tế của engine: một số hệ thống kết hợp grant theo phép hợp; một số áp dụng deny ưu tiên, điều kiện ABAC, row-level policy, session policy hoặc quyền được ủy quyền. Không suy luận kết quả chỉ từ danh sách grant chưa được giải quyết.

### 2.2. Quyền đọc gián tiếp cũng là quyền truy cập

Một người không có SELECT bảng **raw.customer_profile** nhưng lại có quyền:

1. Chạy notebook dưới service account có SELECT bảng này.
2. Sửa DAG rồi kích hoạt job xuất dữ liệu ra vị trí mà họ đọc được.
3. Đọc logs, metadata, sample records, notebook output hoặc artifact chứa dữ liệu.

Đây là các đường **truy cập gián tiếp**. Trong mô hình phân quyền, phải xét cả quyền **EXECUTE/RUN**, **IMPERSONATE**, **ASSUME ROLE**, **MANAGE CONNECTIONS**, **READ SECRETS** và **WRITE JOB CONFIG**. Rà soát quyền chỉ theo tên bảng thường bỏ sót những đường này.

## 3. Khi nào rà soát và ai chịu trách nhiệm?

### 3.1. Rà soát định kỳ kết hợp rà soát theo sự kiện

Chu kỳ cần được lựa chọn theo **độ nhạy dữ liệu, mức đặc quyền, môi trường và chính sách tổ chức**. Ví dụ tham khảo để thiết kế, không phải một yêu cầu pháp lý chung:

| Nhóm quyền | Chu kỳ ví dụ | Sự kiện phải rà soát sớm |
| --- | --- | --- |
| Quyền quản trị, xuất dữ liệu nhạy cảm, cấp quyền cho người khác | 30–90 ngày | Đổi vai trò, sự cố bảo mật, thay đổi chủ tài sản hoặc quyền admin. |
| Quyền đọc dữ liệu nhạy cảm phục vụ nghiệp vụ | Mỗi quý | Chuyển bộ phận, đổi dự án, kết thúc hợp đồng, đổi mục đích sử dụng. |
| Quyền đọc dữ liệu nội bộ ít nhạy cảm | 3–6 tháng | Nghỉ việc, đổi nhóm, dừng dự án. |
| Service account và workload có quyền cao | Theo mức rủi ro và mỗi lần thay đổi triển khai/owner | Ngừng pipeline, đổi môi trường, đổi runtime identity, lộ thông tin xác thực. |
| Quyền cấp khẩn cấp (break-glass) | Ngay sau khi sử dụng và khi hết thời hạn | Kết thúc sự cố, hết TTL, phát hiện phiên truy cập bất thường. |

Các sự kiện **joiner–mover–leaver** cần có xử lý kịp thời qua quy trình nhân sự/IAM, **không chờ tới kỳ review tiếp theo**. Rà soát định kỳ là lớp kiểm soát bổ sung để phát hiện các quyền bị bỏ sót.

**Định kỳ không có nghĩa tất cả quyền được duyệt lại bằng một cú nhấp.** Với tài sản nhạy cảm, owner phải hiểu chính xác **ai**, **đang làm gì**, **tại sao cần**, **trên tài nguyên nào** và **quyền có thời hạn hay không**.

### 3.2. Chủ sở hữu quyết định và người thực thi

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Xác nhận mục đích nghiệp vụ và người/nhóm nào được phép truy cập tài sản. |
| **Manager / project owner** | Xác nhận người hoặc workload còn tham gia nhiệm vụ, mối quan hệ công việc và thời hạn cần quyền. |
| **Security / governance** | Đặt chính sách, phân loại rủi ro, theo dõi quá hạn và kiểm tra bằng chứng; xử lý ngoại lệ chính sách. |
| **IAM / platform / database administrator** | Thu thập quyền hiệu lực, thực thi thay đổi ở hệ thống thích hợp và xác minh kỹ thuật. |
| **Pipeline owner / service owner** | Kiểm tra phụ thuộc của service account, bảo đảm luồng batch/streaming tiếp tục vận hành đúng. |
| **Auditor / kiểm soát nội bộ** | Đối chiếu tính đầy đủ, tính đúng hạn và dấu vết độc lập của quyết định/thực thi. |

Không nên để người tự cấp quyền cũng **tự duyệt tiếp tục giữ quyền nhạy cảm** mà không có kiểm soát bù trừ. Khi dùng RACI, đặt rõ một đầu mối chịu trách nhiệm cuối cho mỗi quyết định và thời hạn hoàn tất.

## 4. Chuẩn bị chiến dịch rà soát: kiểm kê quyền có thể chứng minh

Trước khi gửi danh sách cho người duyệt, nhóm vận hành phải tạo **ảnh chụp quyền tại thời điểm kiểm kê**, gắn với tài nguyên và chủ thể cụ thể. Không lấy duy nhất một bản CSV của tháng trước rồi coi là trạng thái hiện hành.

### 4.1. Trường metadata tối thiểu

| Trường | Nội dung cần ghi |
| --- | --- |
| **principal_id / principal_type** | ID chuẩn của người, nhóm, workload hoặc service account; tránh dựa vào tên hiển thị. |
| **resource_id** | Catalog/schema/table, bucket/prefix, job, API, secret hoặc quyền hệ thống. |
| **permission / scope** | SELECT, INSERT, MODIFY, MANAGE, ASSUME_ROLE, RUN_JOB; giới hạn môi trường và dữ liệu. |
| **grant_path** | Trực tiếp, nhóm lồng nhau, role, policy, token, chia sẻ hoặc đường truy cập gián tiếp. |
| **granted_by / granted_at** | Nguồn phê duyệt và thời điểm cấp, nếu có. |
| **data_classification** | Mức nhạy cảm của tài sản theo chính sách tổ chức. |
| **business_purpose / owner** | Lý do cần quyền, chủ thể phê duyệt và công việc đang hoạt động. |
| **last_observed_use** | Dấu hiệu sử dụng, kèm độ phủ log và cửa sổ quan sát; không mặc định là bằng chứng tuyệt đối. |
| **expires_at / identity_status** | Thời hạn, trạng thái lao động/dự án hoặc service lifecycle. |
| **review_id / decision** | Đợt rà soát, người duyệt, quyết định, thời điểm, lý do và ticket thực thi. |

**Một dòng “last_used = NULL” không chứng minh quyền không cần thiết.** Log có thể chưa bật, hết thời gian lưu, không ghi các lần truy cập bằng service identity, hoặc workload chỉ chạy cuối tháng. Ngược lại, quyền được dùng hôm qua cũng không chứng minh việc sử dụng còn được phê duyệt.

### 4.2. Đồ thị quyền hiệu lực và tình trạng owner

Đối với từng principal, cần giải quyết những quan hệ:

~~~text
Người dùng / workload
    ├── quyền cấp trực tiếp
    ├── nhóm (kể cả nhóm lồng nhau)
    ├── vai trò / assume-role / impersonation
    ├── chính sách điều kiện và deny
    ├── credential, API key, phiên truy cập
    └── quyền gián tiếp qua job, notebook, BI, export
             ↓
    Tài nguyên và hành động thực sự có thể thực hiện
~~~

Trong lakehouse, một principal có thể có quyền ở **catalog** nhưng không có quyền đọc **underlying object storage**, hoặc ngược lại. Hãy hiểu cơ chế thực thi của sản phẩm đang dùng trước khi kết luận một grant đã có hiệu lực; một số nền tảng sử dụng storage credential tập trung và không cấp trực tiếp quyền object cho người dùng cuối.

Để không thất lạc các quyền đáng chú ý, hệ thống review nên đánh dấu:

- Tài khoản nghỉ việc, bị vô hiệu hóa hoặc không còn dự án.
- Nhóm có quyền rộng như toàn bộ schema/bucket, wildcard resource hoặc admin.
- Principal chưa xác định owner, grant không có ticket, quyền quá hạn.
- Quyền đọc/xuất dữ liệu nhạy cảm, ghi/xóa dữ liệu sản xuất.
- Quyền tạo/sửa job, cấp quyền cho người khác, quản lý secrets hoặc impersonation.
- Quyền được nhân bản ở các tài nguyên cùng dữ liệu nhưng khác lớp: warehouse, storage, extract, BI.

## 5. Quy trình rà soát và thu hồi theo từng bước

~~~mermaid
flowchart TD
    A["Chốt phạm vi, ngày review và chủ sở hữu"] --> B["Thu thập danh tính, grant và đường truy cập hiệu lực"]
    B --> C["Đối chiếu nhu cầu, rủi ro và dữ liệu sử dụng"]
    C --> D{"Quyết định của owner"}
    D -- "Giữ có lý do và hạn" --> E["Xác nhận và đặt ngày review tiếp"]
    D -- "Thu hẹp hoặc cấp lại theo hạn" --> F["Lập thay đổi và kiểm tra tác động"]
    D -- "Thu hồi" --> F
    D -- "Chưa đủ bằng chứng" --> G["Tạm kiểm soát rủi ro và escalations"]
    F --> H["Thực thi ở tất cả đường cấp quyền"]
    H --> I["Kiểm tra lại quyền hiệu lực và hoạt động pipeline"]
    I --> J["Lưu bằng chứng, đóng ticket và theo dõi ngoại lệ"]
    G --> C
~~~

### Bước 1: Chọn phạm vi và khóa danh sách đối tượng

Ghi rõ kỳ đánh giá, các môi trường, loại principal, tập tài sản và mức độ nhạy cảm. Ví dụ đợt quý IV/2026 rà soát quyền **đọc/xuất dữ liệu khách hàng ở prod**, các nhóm IAM liên quan và runtime identities có thể truy cập trực tiếp hoặc gián tiếp.

Lưu **snapshot đầu kỳ** để chứng minh đã xét những quyền nào. Vì quyền có thể đổi khi review đang diễn ra, cần **đối chiếu lại trạng thái mới nhất trước khi thực thi** và kiểm tra quyền mới phát sinh sau snapshot. Nếu thiếu bước này, một grant mới có thể lọt ngoài kỳ rà soát.

### Bước 2: Phân bổ quyết định cho chủ tài sản và quản lý phù hợp

Mỗi quyền/nhóm quyền cần ít nhất một quyết định có thể kiểm tra:

- **RETAIN:** còn cần quyền; ghi mục đích, người duyệt, phạm vi và ngày cần rà soát lại.
- **REDUCE:** thay READ/WRITE rộng bằng READ ở bảng hoặc cột cần thiết; tách môi trường prod và dev.
- **REVOKE:** xóa đường cấp quyền khi không còn mục đích hợp lệ.
- **SUSPEND:** tạm vô hiệu hóa truy cập trong lúc điều tra; quy định điều kiện mở lại.
- **TIME_BOUND/JIT:** chỉ cấp khi có yêu cầu hợp lệ, tự hết hạn và có ghi log.
- **ESCALATE:** chưa thể quyết vì thiếu owner, dữ liệu hoặc có xung đột; giao người xử lý và thời hạn cụ thể.

Không tự động coi **không phản hồi** là chấp thuận giữ quyền. Với dữ liệu rủi ro cao và quyền quá hạn, phải áp dụng chính sách xử lý quá hạn đã được phê duyệt, bao gồm cơ chế giảm rủi ro tạm thời và việc escalations.

### Bước 3: Kiểm tra tác động và chuẩn bị thay đổi

Trước khi thu hồi, xác định grant đó có phục vụ:

1. Job sản xuất trong Airflow/điều phối khác, Spark, dbt hoặc streaming.
2. Dashboard định kỳ, API, dịch vụ báo cáo hoặc tích hợp bên ngoài.
3. Quy trình backup, đối soát, backfill, phục hồi sự cố hoặc nhiệm vụ chạy hiếm.

Với **tài khoản người dùng đã nghỉ**, đường xử lý ưu tiên là quy trình khóa tài khoản và phiên/credential theo chính sách ngay khi có sự kiện kết thúc truy cập; không lấy “sợ hỏng pipeline” làm lý do duy trì tài khoản cá nhân. Với **service account đang chạy**, có thể cần chuẩn bị identity thay thế, sửa chính sách và chạy smoke test trước khi bỏ quyền cũ.

### Bước 4: Thực thi thu hồi ở đúng nguồn quyền

Thu hồi theo **grant path** đã xác minh:

- Xóa grant trực tiếp, membership nhóm hoặc role binding nếu chính chúng cấp quyền.
- Điều chỉnh chính sách ABAC, row/column policy, storage policy hoặc phạm vi vai trò rộng khi phù hợp.
- Thu hồi token/API key, session, temporary credentials hoặc khóa truy cập còn giá trị theo khả năng của nền tảng.
- Gỡ quyền qua share, BI extract, notebook workspace hoặc job impersonation nếu đó là đường đi còn hiệu lực.
- Sửa **Infrastructure as Code (IaC)**, cấu hình IAM/role/SQL trong Git để lần triển khai kế tiếp không cấp lại quyền vừa thu hồi.

Thao tác xóa một IAM grant **không thu hồi dữ liệu đã được tải xuống trước đó**. Cần kết hợp với chính sách lưu trữ, khả năng hạn chế chia sẻ và quy trình xử lý bản sao/export theo mức độ rủi ro.

### Bước 5: Xác minh, lưu bằng chứng và đóng vòng

Sau thay đổi, kiểm tra:

1. Chủ thể không còn quyền hiệu lực đối với những tài nguyên và hành động bị thu hồi, kể cả đường nhóm, role hoặc phiên hiện hành.
2. Những quyền cần giữ vẫn hoạt động; các pipeline hợp lệ được smoke test bằng **đúng runtime identity**.
3. Không có IAM/IaC reconciliation, sync nhóm hoặc deploy tiếp theo khôi phục grant cũ.
4. Log và ticket cho biết rõ **ai quyết định**, **ai thực thi**, **thực thi lúc nào**, **bằng chứng trước/sau** và **ai xác nhận**.

Chỉ đánh dấu hoàn thành khi có xác minh; đổi trạng thái ticket thành “done” trước khi kiểm tra quyền thực sự là một lỗ hổng quy trình.

## 6. Ví dụ đối chiếu quyền bằng SQL và script kiểm kê

Trong thực tế mỗi warehouse/lakehouse có cách liệt kê quyền khác nhau, chẳng hạn GRANTS/SHOW GRANTS, system catalog, IAM API hoặc policy export. Ví dụ SQL dưới đây **giả định tổ chức đã chuẩn hóa dữ liệu inventory** vào hai bảng kiểm kê riêng. **Tên bảng và cột là minh họa**, không phải schema hệ thống của dbt/Spark hay một cloud cụ thể.

~~~sql
-- governance.access_grants: các grant đã chuẩn hóa từ nguồn IAM/catalog
-- governance.identity_registry: trạng thái và mục đích của principal
-- Tìm grant trực tiếp còn tồn tại cho identity đã ngừng hoạt động.
SELECT
    g.principal_id,
    g.resource_id,
    g.permission_name,
    g.grant_source,
    g.grant_id,
    i.identity_status,
    i.owner_team
FROM governance.access_grants AS g
JOIN governance.identity_registry AS i
  ON g.principal_id = i.principal_id
WHERE i.identity_status IN ('TERMINATED', 'DISABLED')
  AND g.is_active = TRUE
ORDER BY g.principal_id, g.resource_id;
~~~

Truy vấn này là **bước phát hiện grant trực tiếp trên inventory**. Nó chưa tìm được tất cả đường kế thừa qua nhóm hoặc role nếu bảng **access_grants** chưa được mở rộng thành **effective permissions**. Để kiểm tra quyền thực sự, cần dùng API/engine hỗ trợ resolve membership và policy hoặc xây thuật toán theo cấu trúc IAM thực tế.

Một ví dụ thao tác SQL **để hiểu cơ chế**, cú pháp có thể khác giữa các hệ quản trị:

~~~sql
-- Ví dụ: grant trực tiếp đã được xác định là không còn hợp lệ.
-- Thực hiện trong quy trình thay đổi có phê duyệt, trên đúng môi trường.
REVOKE SELECT ON TABLE raw.customer_profile FROM analyst_binh;
~~~

Lệnh này **chỉ loại grant tương ứng** nếu hệ thống có hỗ trợ cú pháp và có grant đó. Người dùng vẫn có thể đọc dữ liệu qua role hoặc nhóm khác. Sau khi thực thi, cần kiểm tra resolved/effective access bằng tài khoản kiểm thử và policy metadata; không suy kết quả chỉ từ việc lệnh REVOKE trả thành công.

### 6.1. Cơ sở dữ liệu audit không thay thế bằng chứng thời gian thực

Các bảng kiểm kê có thể trễ do đồng bộ từng giờ hoặc quyền được cấp ngoài quy trình. Do đó:

- Ghi mốc thời gian lấy snapshot và độ trễ đồng bộ.
- Với quyền đặc biệt nhạy cảm, xác minh trực tiếp từ hệ thống cấp quyền trước và sau thay đổi.
- Giữ **before/after evidence** cùng version của chính sách/IaC.
- Tránh lưu dữ liệu cá nhân nhạy cảm hoặc secret nguyên văn vào báo cáo review; chỉ dùng ID, metadata được phép và tham chiếu có phân quyền.

## 7. Thu hồi quyền của service account và pipeline mà không gây gián đoạn

Tài khoản dịch vụ không có quản lý trực tiếp như nhân viên, vì vậy dễ trở thành **orphaned identity**. Với Data Engineering, một service account có thể phục vụ nhiều job Spark/dbt/Airflow; lần sử dụng cuối không phản ánh đầy đủ nhu cầu nếu job chỉ chạy lúc cuối quý.

### 7.1. Xác định chủ sở hữu và phụ thuộc

Mỗi service principal nên có:

| Thuộc tính | Ví dụ và mục đích |
| --- | --- |
| **service_principal_id** | **svc_dbt_revenue_prod**, định danh kỹ thuật ổn định. |
| **owner_team** | **revenue-data**, nhóm chịu trách nhiệm quyền và vòng đời. |
| **workloads** | **dbt-revenue-prod**, **daily-revenue-backfill**. |
| **environment / scopes** | Prod; chỉ đọc **stg.orders**, ghi **mart.revenue_daily**. |
| **authentication_method** | Workload identity/managed identity ưu tiên khi nền tảng hỗ trợ; không lưu secret trong source code. |
| **grant_reference / expiry** | Ticket phê duyệt, điều kiện tiếp tục sử dụng, thời hạn hoặc ngày rà soát tiếp. |
| **run evidence** | Run ID, lịch chạy, lịch sử lỗi, truy vết truy cập và bản deploy tương ứng. |

Khi một job đã dừng hoạt động, cần kiểm tra cả lịch sử và **lịch chạy tương lai**, tác vụ dự phòng, backfill, lịch theo tháng/quý và khả năng dịch vụ khác đang dùng cùng danh tính. Với account dùng chung nhiều job, giảm phạm vi bằng cách **tách identity theo workload** thường giúp thu hồi chính xác hơn.

### 7.2. Trình tự chuyển identity có kiểm soát

~~~mermaid
flowchart LR
    A["Xác định identity cũ và jobs phụ thuộc"] --> B["Tạo identity mới với quyền tối thiểu"]
    B --> C["Cập nhật cấu hình dưới quản lý phiên bản"]
    C --> D["Chạy kiểm thử, quan sát và xác nhận hoạt động"]
    D --> E["Ngắt identity cũ / thu hồi credential và grant"]
    E --> F["Kiểm tra không còn quyền hiệu lực, ghi bằng chứng"]
~~~

Nếu phát hiện service account bị lộ khóa hoặc bị lạm dụng, ưu tiên các bước ứng phó sự cố như **cô lập và vô hiệu hóa credential khẩn cấp** theo quy trình, không trì hoãn chỉ để hoàn tất bài kiểm thử nghiệp vụ. Sau đó phục hồi dịch vụ qua identity an toàn.

### 7.3. Điều kiện cụ thể với Spark, dbt và Airflow

- **Spark/lakehouse:** xác định quyền của driver/executor hoặc workload identity khi đọc object/table, vai trò cluster và các mount/secret; không dựa vào tài khoản người nhấn nút submit nếu job thực thi dưới identity khác.
- **dbt:** kiểm tra quyền của deployment credential trên source và target schema, các jobs tự động, môi trường development/production; hạn chế quyền DDL/DML rộng ngoài phạm vi model.
- **Airflow/orchestrator:** phân biệt quyền vào UI, quyền sửa DAG, quyền đọc connection/secrets và identity mà task thực sự sử dụng; tránh cấp quyền cao cho mọi DAG dùng chung.
- **Streaming:** khi thay đổi ACL topic hoặc service identity, kiểm tra consumer group, producer, checkpoint và chính sách read/write; các phiên kết nối cũ có thể có độ trễ hiệu lực cần được kiểm chứng.

## 8. Xử lý ngoại lệ, quyền khẩn cấp và rủi ro của việc thu hồi

Có những tình huống quyền tạm thời vẫn cần tồn tại: xử lý sự cố production, chạy backfill đặc biệt, cung cấp báo cáo đối soát hoặc hỗ trợ kiểm toán. Không nên chuyển quyền tạm thời thành một grant vĩnh viễn chỉ vì người dùng “có thể cần lần nữa”.

**Quyền JIT (just-in-time)** hoặc **time-bound access** nên có:

1. Mục đích rõ, tài sản và hành động được cấp, thời gian bắt đầu/kết thúc.
2. Phê duyệt đúng thẩm quyền và kiểm soát tách vai trò khi cần.
3. Credential/ngữ cảnh thực thi riêng; ghi nhận ai dùng và dùng để làm gì.
4. Cơ chế tự hết hạn và xác minh đã hết quyền.
5. Rà soát hậu sự kiện, nhất là đối với break-glass.

**Ngoại lệ có thời hạn** phải ghi mức rủi ro còn lại, người chấp thuận, kiểm soát bù trừ và ngày đóng. Với quyền không rõ owner hoặc mức rủi ro cao, không cho phép giữ mãi chỉ vì “chưa ai phản đối”.

### 8.1. Tránh thu hồi nhầm dẫn đến hỏng sản xuất

Các rủi ro thường gặp và cách giảm:

| Rủi ro | Cách giảm và bằng chứng |
| --- | --- |
| Bỏ quyền của service account đang chạy batch cuối tháng | Xem DAG/scheduler, owner, lịch backfill; thử identity thay thế và giám sát lần chạy. |
| Thu hồi grant trực tiếp nhưng nhóm vẫn cấp quyền | Resolve mọi grant path và kiểm tra effective access sau thay đổi. |
| Thay IAM thủ công nhưng IaC tự cấp lại | Cập nhật chính sách/cấu hình trong repository và kiểm tra sau reconcile/deploy. |
| Ngắt credential nhưng phiên đang hoạt động tiếp tục truy cập | Theo dõi cơ chế session/token/TTL của nền tảng, chấm dứt phiên nếu được hỗ trợ, xác minh thời điểm quyền thực sự hết hiệu lực. |
| Xóa account khiến không còn lịch sử ai đã làm gì | Vô hiệu hóa/thu hồi theo chính sách nhưng giữ audit trail và định danh phục vụ điều tra, không xóa chứng cứ. |
| Người dùng mất SQL access nhưng còn file export | Kiểm kê các bản sao, API tokens, chia sẻ và đường đọc object/storage liên quan; xử lý theo chính sách lưu trữ. |

**Thu hồi an toàn không đồng nghĩa giữ quyền vô thời hạn.** Với tài khoản đã hết tính hợp lệ, phải giảm thiểu rủi ro ngay theo chính sách, sau đó sửa phụ thuộc kỹ thuật ở nơi cần thiết.

## 9. Đo lường hiệu quả và bằng chứng kiểm toán

Một chương trình rà soát định kỳ nên đo được cả **độ phủ** và **kết quả thực tế**:

| Chỉ số | Cách tính | Lưu ý |
| --- | --- | --- |
| **Review coverage** | Số entitlement trong phạm vi có quyết định hợp lệ / tổng entitlement trong phạm vi. | Không tính quyết định mặc định hoặc không có reviewer hợp lệ. |
| **On-time completion** | Số quyết định/thực thi hoàn tất trước hạn / tổng mục đến hạn. | Tách việc duyệt và việc thực thi thu hồi. |
| **Revocation closure rate** | Số quyền cần thu hồi đã được xác minh mất hiệu lực / tổng số quyền có quyết định thu hồi. | Không dùng số ticket đã đóng thay cho xác minh kỹ thuật. |
| **Orphaned access backlog** | Số grant còn hoạt động không xác định được owner hoặc mục đích. | Cần theo dõi tuổi tồn đọng và mức độ nhạy cảm. |
| **Time to revoke** | Thời gian từ thời điểm sự kiện/định danh hết hợp lệ đến khi effective access chấm dứt. | Báo cáo theo nhóm rủi ro, không chỉ trung bình. |
| **Regrant/drift events** | Số quyền đã thu hồi nhưng xuất hiện lại trái quy trình. | Tìm nguyên nhân trong nhóm đồng bộ, IaC, custom script hoặc quyền kế thừa. |

Ví dụ: có **120 entitlement** thuộc đợt review; **114** có quyết định hợp lệ, thì **coverage = 114 / 120 = 95%**. Trong **18 entitlement** được quyết định thu hồi, chỉ **15** đã kiểm chứng mất quyền hiệu lực thì **revocation closure rate = 15 / 18 ≈ 83,3%**. Ba trường hợp còn lại vẫn là công việc mở, dù người duyệt đã chọn “REVOKE”.

### 9.1. Hồ sơ bằng chứng tối thiểu cho một quyết định

~~~yaml
# Bản ghi minh họa, không phải định dạng bắt buộc của công cụ IAM
review_id: AR-2026-Q4-PROD-01
review_snapshot_at: "2026-12-16T09:00:00+07:00"
principal_id: analyst_binh
resource_id: prod.raw.customer_profile
requested_permission: SELECT
grant_paths:
  - direct_grant:grant-204
decision: REVOKE
reviewer: customer_data_owner
decision_at: "2026-12-16T10:00:00+07:00"
reason: "Chuyển bộ phận, không còn mục đích truy cập được phê duyệt"
change_ticket: SEC-521
executor: iam_operator_02
executed_at: "2026-12-16T11:00:00+07:00"
verification:
  checked_at: "2026-12-16T11:10:00+07:00"
  method: "Effective access evaluation và kiểm tra đường truy cập liên quan"
  result: NO_ACCESS
next_review_due: null
~~~

Các mã và thời điểm trên là **ví dụ giả định**. Trước khi kết luận **NO_ACCESS**, người vận hành phải kiểm tra các đường quyền được cấp thực tế, không chỉ bản ghi grant-204. Nên lưu tham chiếu log, snapshot trước/sau và kết quả kiểm thử có phân quyền, không đưa mật khẩu, token hoặc dữ liệu cá nhân nguyên văn vào hồ sơ.

## 10. Bài thực hành: rà soát quý và xác minh thu hồi

Giả sử ngày đánh giá là **16/12/2026** theo giờ Việt Nam. Công ty có hai tài sản:

- **prod.raw.customer_profile**: dữ liệu khách hàng nhạy cảm; quyền SELECT cần có mục đích nghiệp vụ và phê duyệt của data owner.
- **prod.mart.revenue_daily**: bảng tổng hợp doanh thu nội bộ; nhóm **revenue_readers** được cấp SELECT để phục vụ dashboard.

Các quan hệ và trạng thái dưới đây là **dữ kiện giả định độc lập với hệ thống thật**:

| ID | Principal và nguồn quyền | Tài nguyên/quyền | Tình trạng hiện tại |
| --- | --- | --- | --- |
| G01 | **analyst_an**, qua nhóm **revenue_readers** | SELECT **prod.mart.revenue_daily** | Nhân viên nhóm Phân tích, còn duy trì dashboard, owner xác nhận nhu cầu; sử dụng ngày 10/12. |
| G02 | **analyst_binh**, grant trực tiếp | SELECT **prod.raw.customer_profile** | Đã chuyển khỏi nhóm xử lý khách hàng ngày 20/11; data owner xác nhận không còn cần. |
| G03 | **analyst_chi**, grant trực tiếp | SELECT **prod.mart.revenue_daily** | Không còn cần grant trực tiếp, nhưng vẫn thuộc nhóm **revenue_readers** đang hợp lệ. |
| G04 | **svc_dbt_revenue_prod**, qua role workload | SELECT **prod.mart.revenue_daily** | Job dbt production chạy hằng ngày, owner đang hoạt động và quyền này được job sử dụng. |
| G05 | **svc_legacy_export**, role legacy | SELECT **prod.raw.customer_profile** | Dự án export dừng từ tháng 3, không còn owner; credential vẫn hoạt động. |
| G06 | **break_glass_ops**, phiên khẩn cấp | SELECT **prod.raw.customer_profile** | Quyền khẩn cấp có thời hạn đến 15/12; hiện chưa có yêu cầu gia hạn. |

Giả định bổ sung:

- **revenue_readers** có SELECT trên **prod.mart.revenue_daily**.
- **analyst_chi** nhận SELECT từ **cả G03 và nhóm revenue_readers**; không có đường cấp quyền khác đến tài sản này.
- **analyst_binh** có **chỉ G02** để đọc **prod.raw.customer_profile**; không có nhóm, role hoặc đường gián tiếp nào khác đến bảng này.
- **svc_legacy_export** chỉ phục vụ dự án export đã kết thúc; không có workload còn hoạt động phụ thuộc vào identity này.
- Với **break_glass_ops**, nhà cung cấp có cơ chế chấm dứt phiên được sử dụng trong tình huống và có thể xác minh quyền sau đó.

**Yêu cầu:**

1. Đối với G01–G06, chọn **RETAIN**, **REDUCE**, **REVOKE** hoặc **điều tra khẩn cấp**, kèm lý do và người chịu trách nhiệm.
2. Với G03, sau khi gỡ grant trực tiếp, **analyst_chi** còn đọc được **prod.mart.revenue_daily** không? Phải kiểm tra gì để chứng minh quyết định đã được thực hiện đúng?
3. Nêu các bước thu hồi đối với **svc_legacy_export**, bao gồm xử lý credential và việc tái cấp quyền do cấu hình cũ.
4. Phân biệt trách nhiệm **data owner**, **manager**, **platform/IAM** và **pipeline owner** khi xử lý G05.
5. Giả sử sau khi quyết định REVOKE có **4 quyền cần thu hồi**, nhưng chỉ **3 quyền đã được kiểm chứng mất hiệu lực**: tính **revocation closure rate** và xác định trạng thái đúng của quyền còn lại.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** G01 **RETAIN** trong phạm vi nhóm, owner xác nhận và gắn ngày review tiếp. G02 **REVOKE** grant trực tiếp do mục đích không còn, data owner quyết định và IAM thực thi. G03 **REDUCE/REVOKE grant trực tiếp** vì có đường cấp qua nhóm hợp lệ; nếu mục tiêu chỉ là bỏ cấp quyền dư thừa thì giữ quyền qua nhóm. G04 **RETAIN** role workload với scope tối thiểu, do pipeline owner và data owner phê duyệt theo phạm vi. G05 **REVOKE hoặc vô hiệu hóa ngay theo chính sách orphaned identity**, security/IAM phối hợp xác nhận không còn workload; xử lý credential và cấu hình. G06 **điều tra và thu hồi quyền khẩn cấp đã hết hạn**, xác minh phiên đã chấm dứt, security/IAM chịu trách nhiệm kỹ thuật theo quy trình.

**Câu 2.** **Có**. Khi gỡ grant trực tiếp G03, analyst_chi vẫn có SELECT qua nhóm **revenue_readers**. Xác minh grant trực tiếp đã được gỡ nhưng **effective access** qua nhóm vẫn đúng với quyết định duy trì nhu cầu nhóm. Nếu mục tiêu là chặn hoàn toàn việc đọc bảng, phải xử lý cả membership/role hoặc chính sách liên quan và kiểm tra lại.

**Câu 3.** Xác minh workload không còn phụ thuộc; vô hiệu hóa **svc_legacy_export**, thu hồi role/grant và credential/token, kiểm tra các session còn hiệu lực; sửa cấu hình IaC hoặc script đồng bộ để không cấp lại; đối chiếu direct/inherited access, lưu before/after metadata, log và ticket xác minh.

**Câu 4.** Data owner xác nhận không còn nhu cầu đọc dữ liệu khách hàng. Manager/project owner xác nhận dự án đã kết thúc. Pipeline owner chứng minh không còn job phụ thuộc hoặc đề xuất identity thay thế nếu thông tin thay đổi. IAM/platform kiểm tra đường quyền, thực thi thu hồi, kiểm tra hiệu lực; security/governance xử lý ngoại lệ và giám sát chứng cứ.

**Câu 5.** **3 / 4 = 75%**. Một quyền chưa được xác minh vẫn **OPEN/INCOMPLETE**, cần điều tra và kiểm chứng; không được coi đã hoàn thành chỉ vì lệnh thu hồi đã chạy hoặc ticket đã có quyết định.

</details>

## 11. Checklist áp dụng vào DataOps

Trước khi đóng một kỳ rà soát, xác nhận:

- [ ] Mỗi tài sản và quyền trong phạm vi đều có snapshot, classification, owner và ngày review.
- [ ] Quyền trực tiếp, nhóm, role, ABAC/IAM, service identity và quyền gián tiếp đều được xem xét.
- [ ] Danh sách nhân sự nghỉ/chuyển nhóm và workload đã dừng được đối chiếu với nguồn đáng tin cậy.
- [ ] Quyết định có lý do, người phê duyệt phù hợp, thời hạn và trạng thái escalations rõ ràng.
- [ ] Các quyền cần thu hồi có ticket và hành động kỹ thuật theo đúng grant path.
- [ ] Credential, token, phiên truy cập, bản sao và đường xuất dữ liệu liên quan đã được đánh giá.
- [ ] Cấu hình IaC/đồng bộ được cập nhật để quyền cũ không xuất hiện lại.
- [ ] Quyền hiệu lực sau thay đổi đã được xác minh; pipeline hợp lệ được kiểm thử bằng runtime identity thật.
- [ ] Kết quả và ngoại lệ còn mở có người phụ trách và hạn xử lý, được báo cáo minh bạch.
- [ ] Đã lưu được bằng chứng kiểm toán có phân quyền mà không làm lộ dữ liệu hoặc secrets.

**Ghi nhớ:** trong bảo mật dữ liệu, vòng đời quyền không dừng ở **GRANT**. Nó bao gồm **nhu cầu → phê duyệt → cấp quyền → theo dõi sử dụng → rà soát → thu hẹp/thu hồi → xác minh**. Đối với warehouse và lakehouse, phải nối các bước này với metadata, lineage, CI/IaC, hệ thống điều phối và log vận hành; chỉ như vậy tổ chức mới kiểm soát được ai thực sự còn khả năng truy cập dữ liệu.
