# Bảo vệ bản sao lưu bằng tài khoản và quyền riêng

Bản sao lưu chỉ thực sự có giá trị khi doanh nghiệp **vẫn đọc và khôi phục được nó sau khi môi trường production bị xâm nhập**. Trong một hệ thống chạy trên Alibaba Cloud, kẻ tấn công có quyền quản trị ở tài khoản ứng dụng có thể xóa dữ liệu trên ECS, sửa bucket OSS, xóa database hoặc cố gắng vô hiệu hóa các cơ chế sao lưu. Nếu cùng danh tính đó cũng có quyền xóa backup vault và khóa KMS, toàn bộ kế hoạch khôi phục có thể thất bại.

Bài học thuộc chương **Sao lưu và khôi phục** của module `CLOUD_PROVIDERS_ALIBABA`. Trong bối cảnh triển khai ứng dụng Spring Boot trên ECS/ACK, lưu đối tượng trong OSS, dữ liệu giao dịch ở ApsaraDB RDS và quản trị qua RAM, chúng ta thiết kế **ranh giới tài khoản, quyền hạn và khóa mã hóa riêng** cho bản sao lưu. Giải pháp cần đảm bảo hạ tầng an toàn, khả năng khôi phục khi có sự cố, kiểm soát chi phí và chứng minh được việc phân quyền bằng kiểm thử.

Trên Alibaba Cloud, các khái niệm thường liên quan gồm:

- **Cloud Backup** (tên cũ Hybrid Backup Recovery, nên nhiều RAM action và role vẫn mang tiền tố `hbr`): sao lưu các nguồn dữ liệu được hỗ trợ vào backup vault, định nghĩa lịch/chính sách và phục hồi.
- **Resource Directory:** tổ chức và quản lý nhiều Alibaba Cloud accounts, tạo ranh giới cô lập ở **cấp tài khoản**.
- **RAM:** quản lý identity, role, policy và ủy quyền theo nguyên tắc **quyền tối thiểu**.
- **STS:** cấp credential tạm thời cho vai trò truy cập thay cho AccessKey Secret cố định trong mã nguồn.
- **KMS:** quản lý khóa mã hóa và phân quyền sử dụng key khi lựa chọn vault dùng customer-managed key.
- **ActionTrail, CloudMonitor và các cảnh báo Cloud Backup:** quan sát hoạt động quản lý, công việc backup, bất thường về quyền và khả năng phục hồi.

> **Nguyên tắc cốt lõi:** tài khoản vận hành ứng dụng không nên tự có quyền hủy các bản backup cần thiết để khôi phục ứng dụng đó; người có quyền xem dữ liệu backup không mặc nhiên được xóa backup; người tạo backup không mặc nhiên được quản lý hoặc xóa khóa mã hóa.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân tích vì sao backup nằm cùng tài khoản, cùng quyền và cùng khóa có thể bị xóa hoặc làm vô hiệu trong một sự cố chiếm quyền production.
2. Phân biệt **cross-account backup được quản lý tập trung** với **replication backup vault giữa các tài khoản/region** và các giới hạn khôi phục tương ứng.
3. Thiết kế RAM roles và quyền cho **backup operator, restore operator, auditor, security admin, KMS custodian và break-glass**.
4. Thiết lập Cloud Backup với **Resource Directory hoặc RAM role assumption**, giới hạn trust policy và kiểm tra authorization.
5. Chọn chính sách vault encryption, immutable backup, retention, replication và restore drill phù hợp RPO/RTO.
6. Xác minh rằng production identity không có quyền xóa backup, tác vụ backup chạy được, và một restore có kiểm soát thành công.
7. Nhận biết rủi ro vận hành: mất KMS key, gián đoạn cross-account trust, backup job trễ, lỗi replication, chi phí lưu trữ và quyền truy cập tồn lưu.

## 1. Bối cảnh: bản sao lưu cũng cần được bảo vệ

Một hệ thống bán hàng giả định gồm:

- `production-account` chứa VPC, ECS/ACK, OSS và dữ liệu nghiệp vụ; application service accounts có quyền thực thi workload.
- `backup-account` được giao điều phối Cloud Backup và giữ dữ liệu backup trong vault; chỉ đội backup/DR được cấp quyền có điều kiện.
- `security/audit-account` hoặc các vai trò audit độc lập được phép xem trạng thái, cảnh báo và nhật ký sự kiện mà không được xóa dữ liệu.
- Hệ thống identity/CloudSSO/RAM role riêng cho **restore khẩn cấp** khi production đã mất quyền kiểm soát.

### 1.1. Các tình huống cần chống chịu

| Sự cố | Nếu dùng cùng một tài khoản/quyền rộng | Mục tiêu của phương án tách biệt |
|---|---|---|
| AccessKey của ứng dụng bị lộ | Attacker có thể thao tác tài nguyên và backup nếu principal có quyền quá lớn. | AccessKey của ứng dụng không có `hbr:*`, quyền xóa vault hoặc quyền KMS cần cho backup. |
| Tài khoản production bị chiếm quyền | Có thể xóa nguồn dữ liệu, snapshot, lịch backup, service-linked role hoặc cấu hình DR. | Bản backup quản lý ở tài khoản khác có quyền/trust độc lập và công việc khôi phục đã diễn tập. |
| Ransomware sửa/xóa dữ liệu | Bản backup trên cùng đường quản trị cũng có thể bị xóa trước khi phát hiện. | Sao lưu ở vault khác và dùng immutable backup nếu được hỗ trợ. |
| KMS key bị disable/delete | Vault mã hóa bằng key đó có thể không đọc hoặc ghi được. | KMS key có custodian riêng, quản lý lifecycle và khả năng truy cập trong tình huống DR. |
| Sai thao tác vận hành | Một operator nhầm account/region và xóa dữ liệu backup. | Tách quyền create/backup, restore, delete; phê duyệt và cảnh báo thao tác rủi ro. |
| Sự cố region/AZ | Backup chỉ nằm cùng region có thể không đáp ứng mục tiêu DR. | Replication sang region khác khi data source và loại vault hỗ trợ, có RPO đo được. |
| Mất monitoring hoặc backup job lỗi | Không ai phát hiện bản sao lưu đã cũ quá lâu. | Alert job failure/no-new-backup và restore drill định kỳ. |

**Tài khoản khác** cải thiện ranh giới bảo mật nhưng không tạo ra miễn nhiễm tuyệt đối. Nếu người tấn công chiếm được identity quản trị Resource Directory, tài khoản backup, KMS custodian hoặc quyền assume role quá rộng, bản backup vẫn có thể bị ảnh hưởng. Vì vậy cần **separation of duties**, giới hạn trust, MFA/SSO, immutability và kiểm chứng.

### 1.2. RPO, RTO và khả năng khôi phục

- **RPO (Recovery Point Objective):** lượng dữ liệu có thể mất tính theo thời gian. Ví dụ RPO 4 giờ có nghĩa trong trường hợp xấu có thể chấp nhận phải khôi phục từ điểm cách sự cố tối đa 4 giờ.
- **RTO (Recovery Time Objective):** thời gian tối đa mong muốn để dịch vụ quan trọng hoạt động lại sau sự cố.
- **Retention:** thời gian giữ bản backup; phải đủ dài để phát hiện dữ liệu bị sửa âm thầm hoặc sự cố an ninh được phát hiện muộn.
- **Backup success ≠ restore success:** một job báo thành công không đảm bảo backup còn đủ dữ liệu ứng dụng, đúng database schema, được giải mã và khôi phục kịp trong RTO.

Ví dụ minh họa của một hệ thống thương mại điện tử:

| Tài sản | RPO mục tiêu | RTO mục tiêu | Phương án kiểm thử |
|---|---|---|---|
| Cấu hình ECS/ACK và app stateless | 24 giờ hoặc theo lần release | 2 giờ | Redeploy từ IaC/image sạch, xác minh secret/cert và endpoints. |
| Dữ liệu giao dịch RDS | 15 phút nếu hỗ trợ PITR hoặc log backup thích hợp | 2 giờ | Restore đến thời điểm thử nghiệm, đối chiếu dữ liệu, ứng dụng đọc/ghi. |
| OSS hóa đơn/tài liệu | 4 giờ | 6 giờ | Khôi phục tập object có checksum; thử quyền IAM tại đích. |
| Log audit và bằng chứng thay đổi | Theo chính sách compliance | 8 giờ | Kiểm tra lịch sử ActionTrail/SLS ở nơi lưu độc lập. |

Các giá trị này là **mục tiêu bài tập**, không phải cam kết dịch vụ của Alibaba Cloud. RPO thực tế phụ thuộc lịch backup, trạng thái job, replication lag và chức năng khôi phục của từng data source; RTO phụ thuộc băng thông, kích thước dữ liệu, hạ tầng đích và thời gian kiểm tra ứng dụng.

## 2. Kiến trúc phân tách tài khoản

~~~mermaid
flowchart LR
  subgraph P["Production account — dữ liệu nguồn"]
    APP[Ứng dụng ECS / ACK]
    DB[(RDS / OSS / NAS)]
    ROLE[RAM role được phép<br/>Cloud Backup truy cập nguồn]
    APP --> DB
    ROLE --> DB
  end

  subgraph B["Backup management account"]
    HBR[Cloud Backup policy / jobs]
    VAULT[(Backup vault / recovery points)]
    K[Quản lý key / quyền KMS]
    HBR --> VAULT
    K -. key access .-> VAULT
  end

  subgraph A["Security / audit"]
    AUD[Audit role<br/>read-only]
    LOG[ActionTrail / Alert]
    AUD --> LOG
  end

  HBR -->|Cross-account authorization<br/>Resource Directory hoặc RAM role| ROLE
  VAULT -. Job và cấu hình .-> LOG
  P -. Hoạt động thay đổi .-> LOG
~~~

Phía backup là **management account của Cloud Backup** theo cơ chế cross-account chính thức. Khi tổ chức sử dụng Resource Directory, tài khoản này có thể là **tài khoản quản lý directory hoặc delegated administrator được gán cho Cloud Backup**. Theo mô hình tổ chức, cân nhắc dùng delegated admin chuyên trách để giảm số người có quyền ở tài khoản quản lý tổng thể; phải xác minh vai trò được dịch vụ hỗ trợ và số lượng delegated admin tối đa được công bố.

**Mức cô lập quan trọng:**

- Account production không chứa credential/role có thể tự đăng nhập và xóa vault của account backup.
- Nhân sự vận hành source workload **không được** cấp cùng lúc quyền quản lý backup, xóa recovery point và quản lý customer-managed KMS key.
- Tài khoản hoặc role backup chỉ được assume vào production qua **trust policy đã giới hạn** và quyền RAM dành cho backup/restore; không dùng AdministratorAccess.
- Sử dụng MFA mạnh và CloudSSO/RAM role credentials tạm thời cho người thao tác, ghi audit hành động đặc quyền.
- Tách vị trí lưu log/audit khỏi nơi mà attacker ở production có thể sửa/xóa; cần bảo vệ cả retention và quyền xóa log.
- Đường khôi phục phải tồn tại khi production account bị khóa hoặc mất quyền: diễn tập đăng nhập từ identity được duyệt và xác minh role/KMS/cấu hình mạng thực tế.

### 2.1. Hai cơ chế dễ bị nhầm: quản lý backup xuyên tài khoản và replication

| Đặc điểm | **Cross-account backup** | **Cross-account backup vault replication** |
|---|---|---|
| Mục đích | Tài khoản quản lý Cloud Backup điều phối backup cho một/nhiều account nguồn. | Sao chép dữ liệu đã có trong **source backup vault** sang **replication target vault** của account khác. |
| Điểm khởi đầu | Tài khoản management add source account qua Resource Directory/RAM role assumption. | Tài khoản đích chia sẻ replication target vault qua Resource Directory/Resource Sharing theo cơ chế hỗ trợ. |
| Quyền sở hữu backup | Backup jobs và dữ liệu backup do management account quản lý. | Các account liên quan có vault tương ứng theo cấu hình sao chép. |
| Tình huống sử dụng | Backup governance tập trung, cô lập dữ liệu khỏi workload account. | Có bản sao dự phòng ở account khác và có thể ở region khác. |
| Rủi ro cần kiểm tra | Cross-account role bị xóa, delegated admin mất quyền, hỗ trợ restore khác nhau theo nguồn. | Hỏng replication, bản sao chưa đồng bộ, stop replication và lifecycle của bản sao, chi phí. |
| Kiểm thử | Chạy job từ account management, xem vault và restore tài nguyên nguồn. | Kiểm tra bản sao ở destination, thử restore theo nguồn/region được hỗ trợ. |

Theo tài liệu Cloud Backup cập nhật **22/09/2026**, với cross-account backup:
- **ECS instance backup:** điểm backup được quản lý ở management account nhưng **snapshot nằm ở source account**; **chỉ hỗ trợ restore về source account**, không hỗ trợ cross-account restore cho whole ECS instance.
- **Các nguồn khác được hỗ trợ** như ECS file, NAS, OSS, Tablestore, database backup và SAP HANA có thể khôi phục sang managed account theo phạm vi dịch vụ/loại nguồn; kiểm tra console và hạn chế cụ thể trước khi thiết kế DR.
- Tài khoản quản lý có thể áp backup policy cho nhiều account; account nguồn không tự được phép xem hoặc xóa backup vault nằm ở account quản lý.

**Hệ quả thiết kế:** nếu threat model giả định *source account hoàn toàn không thể dùng được*, đừng lấy việc “đã bật cross-account ECS instance backup” làm bằng chứng có thể khôi phục whole ECS instance vào account hoàn toàn mới. Cần phương án rebuild hạ tầng ở account sạch bằng IaC, sau đó khôi phục **dữ liệu hỗ trợ cross-account restore** hoặc dùng cơ chế DR riêng đã được xác minh.

### 2.2. Sao lưu không đồng nhất với replica

Replication thông thường có thể đồng bộ cả dữ liệu bị xóa/sửa do attacker nếu không có điểm khôi phục độc lập. Một replication target vault chứa **recovery points** theo chính sách lifecycle là cơ chế khác với đồng bộ live object/DB. Tuy nhiên nó vẫn chịu trễ replication, retention và phụ thuộc quyền quản trị.

Tài liệu Cloud Backup phân biệt:
- **Cross-region replication:** đồng bộ bất đồng bộ dữ liệu chuẩn ở source vault sang replication target vault ở region khác.
- **Cross-account replication:** vault đích ở account khác, có thể cùng region hoặc khác region khi phương án hỗ trợ.
- **Archive tier:** trong nhiều cấu hình replication, dữ liệu đã chuyển sang archive ở source **không được đồng bộ sang đích**, và khi nguồn chuyển khỏi standard tier thì dữ liệu tương ứng ở đích có thể bị xóa theo lifecycle.

Vì vậy phải thiết kế **rủi ro tài khoản, rủi ro region và retention** cùng nhau; không giả định bản sao ở tài khoản/region khác có thời gian giữ dài hơn nguồn nếu chưa kiểm tra policy.

## 3. Phân tách nhiệm vụ bằng RAM và STS

Một người biết username/password của production không nên đồng thời là “chìa khóa vạn năng” cho các bản backup. Định nghĩa **công việc** trước, sau đó mới cấp action.

### 3.1. Ma trận trách nhiệm và quyền hạn

| Vai trò | Được phép | Không được phép |
|---|---|---|
| **App runtime** (production) | Truy cập đúng ECS/OSS/RDS cần cho nghiệp vụ. | Quản lý Cloud Backup vault, sửa retention, xóa backup, disable KMS key. |
| **Backup job/service role** | Đọc dữ liệu nguồn theo authorization chính thức; chạy kế hoạch backup. | Tự ý xóa toàn bộ vault/đổi chính sách IAM ngoài phạm vi. |
| **Backup operator** | Xem trạng thái, chạy backup/điều chỉnh lịch đã phê duyệt. | Hủy immutable protection, xóa vault hoặc toàn bộ recovery points. |
| **Restore operator** | Xem catalog, thử restore vào đích cách ly, kiểm chứng checksum. | Thay backup policy, xóa lịch sử hoặc chỉnh key lifecycle. |
| **Backup policy owner** | Tạo/duyệt lịch, retention, replication, vùng dữ liệu. | Đơn phương xóa dữ liệu backup hoặc quản lý key gốc. |
| **Security auditor** | Đọc cấu hình, sự kiện, kết quả job/restore và log. | Thay cấu hình, xóa backup hoặc sửa bản ghi chứng cứ. |
| **KMS custodian** | Quản lý lifecycle và quyền key theo quy trình, giám sát key health. | Đọc trọn dữ liệu nghiệp vụ hoặc tự trigger destructive restore. |
| **Break-glass DR** | Được cấp quyền cao có thời hạn sau xác minh và phê duyệt. | Giữ quyền vĩnh viễn hoặc dùng cho vận hành thường ngày. |

Đây là mô hình **separation of duties**: ít nhất quyền xóa/giảm retention và quyền chỉnh KMS nên tách khỏi người bảo trì app. Với tổ chức nhỏ, có thể chỉ có một người trực nhưng phải dùng role khác nhau, MFA, workflow phê duyệt và audit trail.

### 3.2. System policy và hạn chế khi cấp quyền

RAM cung cấp các policy hệ thống cho Cloud Backup:

- `AliyunHBRReadOnlyAccess`: xem tài nguyên Cloud Backup, không được tạo/sửa/xóa; phù hợp vai trò kiểm tra trạng thái.
- `AliyunHBRFullAccess`: quyền rộng trên Cloud Backup, bao gồm hành động quản lý và xóa; chỉ dùng khi thật cần với thủ tục kiểm soát, không cấp mặc định cho app hoặc operator thường ngày.
- `AliyunHBRRolePolicy`: tài liệu cross-account backup hướng dẫn gắn vào RAM role ở source account khi dùng role assumption; **không dùng `AdministratorAccess`** để thay thế tiện lợi.

Cloud Backup khai báo action trong RAM với tiền tố `hbr:`. Một số API chỉ hỗ trợ phân quyền ở mức **operation** chứ không có resource-level ARN. Vì vậy khi thiết kế custom policy, phải đối chiếu bảng **Action, Resource, Condition và Dependent action** của từng API: với action chỉ hỗ trợ `Resource: "*"`, không thể khẳng định đã giới hạn được vào một vault chỉ bằng ARN hẹp.

**Minh họa quy trình cấp quyền ở dạng YAML thiết kế** (không phải định dạng RAM policy thực thi):

~~~yaml
principal_design:
  backup_reader:
    account: backup-management
    approved_policy: AliyunHBRReadOnlyAccess
    session: temporary_STS
    can_delete_backup_vault: false
  backup_operator:
    account: backup-management
    allowed_operations:
      - view_backup_jobs
      - run_approved_backup_jobs
      - inspect_recovery_points
    prohibited_operations:
      - delete_backup_vault
      - remove_immutable_backup
      - change_kms_key_state
    policy_type: custom_RAM_policy_verified_against_API_reference
  restore_operator:
    account: backup-management
    session: JIT_with_MFA_and_approval
    approved_restore_target: isolated_lab_or_preapproved_account
    can_modify_retention: false
~~~

Trong thực tế, những cờ như `can_delete_backup_vault: false` là **mục tiêu của thiết kế**, **không tự thực thi bằng YAML**. IAM administrator phải tạo RAM policy JSON đúng action, resource và condition được dịch vụ hỗ trợ, xác minh effective permissions bằng test với principal thực tế.

### 3.3. Trust policy và assume-role

Khi một RAM role ở source account cho phép account quản lý Cloud Backup sử dụng:

1. Xác định **management account ID** được tổ chức phê duyệt, không nhận account ID từ đầu vào không tin cậy.
2. Tạo RAM role ở source account cho đúng mục đích backup, dùng trust policy chỉ định principal phù hợp với service-linked role chính thức ở management account.
3. Gắn quyền nguồn theo hướng dẫn Cloud Backup; giới hạn những permission và loại dữ liệu thật cần thiết.
4. Nếu dùng **RAM role assumption** theo tài liệu Alibaba Cloud, quản lý account tạo service-linked role `AliyunServiceRoleForHbrCrossAccountBackup`, sau đó assume role source theo trust policy.
5. Chạy **Check Permissions** trong Cloud Backup console; lỗi phải sửa bằng cách kiểm tra trust, quyền phụ thuộc và region, không cấp `AdministratorAccess` để qua nhanh.
6. Ghi audit sự kiện `sts:AssumeRole` và thay đổi trust/policy; giám sát unauthorized principal, thay đổi ngoài change window.

Nếu tổ chức dùng Resource Directory, Cloud Backup hỗ trợ cơ chế riêng, với service-linked role `AliyunServiceRoleForHbrRd` ở source account. **Không trộn các role/service-linked role** của hai cơ chế trong hướng dẫn vận hành khi chưa hiểu quan hệ quyền.

> **Giới hạn cần nhớ:** quyền cross-account backup phải tiếp tục tồn tại trong suốt vòng đời công việc. Xóa source RAM role, service-linked role hoặc làm mất delegated admin có thể làm các job mới thất bại. Tài liệu Alibaba Cloud cho biết **dữ liệu backup đã có vẫn được giữ**, nhưng điều này không bảo đảm restore thành công nếu sau đó thiếu quyền hoặc key.

## 4. Triển khai cross-account backup trong Cloud Backup

Có hai con đường cấu hình chính thức; chọn **một phương án phù hợp tổ chức**. Trước khi thao tác, chuẩn bị danh sách data source, account ID, region, RPO/RTO, backup window, retention, ngân sách và người có quyền phê duyệt.

### 4.1. Phương án A: Resource Directory và delegated administrator

Dùng khi production và backup thuộc cùng Resource Directory.

1. Xác nhận Resource Directory hoạt động, mỗi tài khoản nguồn nằm trong directory và mô hình quản trị phù hợp với tiêu chuẩn nội bộ.
2. Chọn **management account** hoặc **delegated administrator của Cloud Backup** đã được công bố hỗ trợ; kiểm tra vai trò và giới hạn số delegated admin.
3. Từ Cloud Backup console của tài khoản quản lý, chọn **Backup → Cross-Account Backup**, chọn **đúng region có nguồn dữ liệu**.
4. Thêm các tài khoản nguồn bằng phương thức **Resource Directory**, kiểm tra danh sách account và các service-linked roles được Cloud Backup tạo theo quy trình chính thức.
5. Áp backup policy từ tài khoản quản lý tới ECS file, NAS, OSS, Tablestore, database hoặc ECS instance phù hợp; chạy thử một job và xem recovery point trong management account.
6. Kiểm tra quyền **không được phép** ở source account: người vận hành app không xem/xóa được backup vault của account quản lý.
7. Tạo alert cho thất bại job, thiếu recovery point mới, thay đổi authorization và trạng thái của vault.

**Rủi ro của mô hình directory:** nếu tài khoản quản lý Resource Directory hoặc delegated admin mất quyền, hoặc source member bị tách ra khỏi directory, các công việc mới có thể thất bại. Mô hình quản trị tài khoản cần change review riêng, tránh để nhóm triển khai ứng dụng có quyền thay delegated admin.

### 4.2. Phương án B: RAM role assumption

Dùng khi không sử dụng Resource Directory hoặc có yêu cầu ủy quyền theo tài khoản cho từng nguồn.

1. Đăng nhập tài khoản **backup management** và khởi tạo cấu hình Cloud Backup **Cross-Account Backup → RAM Role Assumption**, theo hướng dẫn chính thức; bước này chuẩn bị service-linked role `AliyunServiceRoleForHbrCrossAccountBackup` nếu chưa có.
2. Trong **source account**, tạo RAM role dành riêng cho backup, ví dụ `hbrcrossrole`. Principal tin cậy phải là service-linked role backup ở management account (không cho `root` account bất kỳ assume).
3. Gắn quyền mà Cloud Backup yêu cầu; tài liệu hướng dẫn sử dụng `AliyunHBRRolePolicy`, đồng thời cần rà phạm vi dữ liệu và quyền phát sinh theo nguyên tắc tối thiểu.
4. Trong **RAM → Roles → hbrcrossrole → Trust Policy**, cấu hình trust phù hợp mẫu chính thức. Ví dụ JSON cấu trúc:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::<MANAGEMENT_ACCOUNT_ID>:role/AliyunServiceRoleForHbrCrossAccountBackup"
        ]
      }
    }
  ]
}
~~~

Giá trị `<MANAGEMENT_ACCOUNT_ID>` là placeholder, phải thay bằng account ID **đã được xác minh**, không giữ dấu ngoặc nhọn hoặc dùng account ID ngẫu nhiên. Đây là **trust policy**, không phải **permission policy** cấp quyền backup cho role. Trước triển khai thật, đối chiếu cấu trúc và tên principal với tài liệu Alibaba Cloud hiện hành và policy evaluator.

5. Quay về tài khoản quản lý, thêm source account ID và role name vào Cloud Backup, dùng **Check Permissions** để xác minh authorization.
6. Chuyển sang nguồn dữ liệu của source account từ account selector, tạo backup policy, chọn vault được quản lý, chạy thử backup và kiểm tra recovery point.
7. Dùng một RAM identity production **không phải role backup** thử các quyền đọc/xóa vault; thao tác không được cấp quyền phải trả từ chối. Không dùng một identity AdministratorAccess để “chứng minh” policy least privilege.

**Các lỗi thường gặp:**

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không nhìn thấy nguồn ECS/OSS/NAS | Chọn sai region, source chưa add, quyền read data source thiếu. | Đối chiếu region của nguồn và cross-account config. |
| `Check Permissions` thất bại | Sai principal/trust, chưa có service-linked role, source role thiếu permission. | Xem trust policy, role name, policy, dependency permissions. |
| Job từng chạy rồi dừng | Source role/service-linked role bị xóa hoặc thay policy, account rời directory. | Kiểm tra ActionTrail/change history và quyền đang hiệu lực. |
| Thấy backup point nhưng restore lỗi | Hạn chế restore của loại nguồn, thiếu quyền đích, KMS key inaccessible. | Xác minh quyền, key health, loại backup và đích được hỗ trợ. |
| Backup point ECS có nhưng cần restore sang account khác | **Whole ECS instance restore không hỗ trợ cross-account** trong cơ chế này. | Xây dựng đường rebuild account sạch và restore dữ liệu theo công cụ được hỗ trợ. |

### 4.3. Xác nhận account isolation bằng kiểm thử âm tính

Kiểm thử quan trọng nhất là **chứng minh thao tác bị cấm thất bại**. Trong môi trường lab, dùng ba danh tính:

- `production-app-role`: chỉ có quyền ECS/OSS theo ứng dụng.
- `backup-readonly-role`: quyền xem job/vault trong account quản lý.
- `restore-approved-role`: quyền restore đã được duyệt vào môi trường thử nghiệm.

Giữ bản ghi evidence:

~~~text
Test ID       Principal                 Operation                  Expected
DENY-001      production-app-role       Delete backup vault        AccessDenied
DENY-002      production-app-role       Disable backup KMS key     AccessDenied
DENY-003      backup-readonly-role      Delete recovery point      AccessDenied
ALLOW-001     backup-readonly-role      List backup jobs           Success
ALLOW-002     restore-approved-role     Restore to isolated lab    Success
DENY-004      restore-approved-role     Change retention policy    AccessDenied
~~~

Không thực hiện một lệnh xóa phá hủy thật chỉ để kiểm tra phản hồi AccessDenied. Dùng policy simulator/effective permission check nếu có, hoặc thử trên **vault/test backup disposable** không chứa dữ liệu production. Cần lưu request ID, thời gian và identity; không cần ghi AccessKey Secret.

## 5. Lớp bảo vệ bổ sung: immutable backup, retention, replication và KMS

Tách tài khoản chỉ ngăn được một nhóm đường tấn công. Nếu người xấu chiếm được tài khoản backup hoặc được cấp nhầm FullAccess, họ có thể cố ý xóa recovery point. Cloud Backup cung cấp cơ chế **Immutable Backup** dựa trên nguyên tắc **WORM (write once, read many)** với phạm vi hỗ trợ nhất định.

### 5.1. Immutable Backup và Immutable Archive

Theo tài liệu Cloud Backup cập nhật **21/06/2026**:

- Khi đã bật **Immutable Backup** hoặc **Immutable Archive**, dữ liệu được bảo vệ không thể bị sửa hoặc xóa trong retention, **kể cả người có quyền thao tác**; khi hết retention, dữ liệu có thể bị xóa theo lifecycle.
- **Không thể tắt** một khi đã bật. Trước khi bật ở production, phải thử ở lab và thống nhất thời hạn lưu.
- Với **general backup vault** và **database backup vault** loại được hỗ trợ, bật tại vault hoặc general backup policy có hiệu lực với **recovery points đang có và mới**.
- Với **ECS Instance Backup Policy**, tính năng chỉ bảo vệ **recovery points tạo mới sau khi bật**, những backup points cũ không tự được khóa.
- Không phải mọi loại vault đều hỗ trợ: ví dụ vault **NAS Backup (Free for 30 days)**, **OSS Backup (Free for 30 days)** và **Tablestore Backup (Free for 30 days)** được tài liệu liệt kê là không hỗ trợ immutable backup.
- **Immutable Archive** dành cho archive vault với retention **không phải vĩnh viễn**, có cơ chế cấu hình riêng.
- Nếu có cross-region replication phù hợp, tài liệu mô tả recovery points được replicate cũng có thể được khóa theo quy tắc của loại backup.

**Bước cấu hình cơ bản:** vào **Cloud Backup → Storage Vaults → chọn general/database vault → More → Modify Backup Vault → Immutable Backup**; hoặc bật trong mục **Data Security** của backup policy được hỗ trợ. Kiểm tra hiển thị trạng thái `Locked` và retention. Với ECS instance backup policy, thử tạo backup point mới và xác minh lock thực tế.

Không coi “immutable” là **không thể mất dữ liệu vì mọi lý do**. Nó không tự khôi phục nguồn bị hỏng trước thời điểm sao lưu, không thay kiểm tra dữ liệu được backup, không bảo đảm KMS key còn sử dụng được và không tự giải quyết thời gian restore.

### 5.2. Retention và lịch backup theo RPO

Cần chọn lịch và retention từ mục tiêu kinh doanh. Ví dụ:

~~~yaml
backup_protection_design: # Mẫu thiết kế, KHÔNG phải Cloud Backup API config
  source: "shop-production-account/oss-invoices"
  management_account: "shop-backup-account"
  source_region: "<selected-region>"
  schedule: "every_4_hours"           # RPO mục tiêu minh họa
  retain_daily_points_for_days: 30
  retain_monthly_points_for_months: 12
  immutable_backup_required: true
  restore_drill_frequency: "monthly"
  account_isolation_test_frequency: "quarterly"
  alerts:
    - "backup_job_failed"
    - "no_successful_backup_in_8_hours"
    - "vault_permission_or_retention_changed"
    - "kms_key_disabled"
    - "replication_lag_above_target"
~~~

Đây là **policy yêu cầu** để thiết kế, không phải các field hợp lệ của cấu hình Cloud Backup. Giá trị `every_4_hours` chưa bảo đảm RPO ≤ 4 giờ: nếu job trễ, backup chưa hoàn thành hoặc replication lag kéo dài, **actual recovery point age** có thể lớn hơn. Luôn đo `latest_recoverable_point_at` thay vì chỉ kiểm tra lịch.

Một số lớp retention có thể được tự động archive. Trước khi chọn, xác minh **khả năng restore, thời gian retrieval, chi phí và ảnh hưởng tới replication**. Đối với ECS instance backup policy, tài liệu policy hiện hành nêu retention không được đặt **permanent**; do đó không dùng cấu hình vĩnh viễn cho mọi loại nguồn.

### 5.3. KMS: tách người giữ khóa và người vận hành backup

Cloud Backup cho phép lựa chọn **service-managed encryption** mặc định hoặc **customer-managed KMS key** khi tạo vault được hỗ trợ.

Nếu dùng KMS:

1. Chọn key và region phù hợp, giới hạn người có quyền `kms:Decrypt`/các operation cần thiết theo API/key policy thực tế.
2. Phân công **KMS custodian** có quyền quản trị key lifecycle; backup operator **không có quyền disable hoặc schedule deletion** key.
3. Backup/restore services có những quyền dùng key cụ thể cần thiết; kiểm tra cả **RAM policy và KMS key policy**, đặc biệt khi thao tác xuyên account.
4. Đặt cảnh báo về key state, policy change, key deletion và lỗi không thể giải mã recovery point.
5. Thử khôi phục trong môi trường cô lập bằng identity được duyệt **trước khi** chọn customer-managed key cho môi trường quan trọng.

Tài liệu quản lý Cloud Backup vault nêu rõ: sau khi vault được mã hóa bằng một KMS key, **không thể đổi key** của vault đó bằng thao tác đơn giản; nếu key bị vô hiệu hóa hoặc xóa, **backup/restore có thể không hoạt động**. Vì vậy, backup chứa nhiều dữ liệu nhưng key đã mất cũng có thể vô dụng.

Đối với **cross-account KMS access**, tài liệu KMS yêu cầu **cả key policy của chủ sở hữu key và RAM policy của principal bên ngoài** đều cho phép quyền phù hợp. Tránh cấp quyền `kms:*` rộng hoặc cho phép principal của tài khoản production tự xóa key thuộc account backup.

### 5.4. Replication sang account/region khác

Nếu RPO/RTO, nghĩa vụ tuân thủ hoặc threat model yêu cầu thêm bản sao ngoài account management:

1. Xác định **source backup vault** và **replication target vault**.
2. Kiểm tra data source, region và vault type có hỗ trợ replication.
3. Tạo vault đích ở account hoặc region theo thiết kế. Với **cross-account backup vault replication**, tài liệu yêu cầu **Resource Directory và Resource Sharing** để share replication target vault.
4. Đảm bảo encryption method tương thích với source vault; nếu dùng KMS, xác minh key ở target region/account và quyền restore.
5. Bật replication theo chính sách; theo dõi trạng thái và độ trễ đồng bộ, đặc biệt khi mới tạo target vault có historical data lớn.
6. Diễn tập restore **từ chính destination vault** dưới identity và account được cho phép; ghi RPO/RTO thực tế.
7. Trước khi dừng replication, hiểu rõ hành vi lifecycle và quyền quản lý bản sao đích. Việc **Stop Vault Replication** có thể không đảo ngược được quan hệ replication cũ; không xem đây là thao tác thay đổi cấu hình vô hại.

**Chú ý:** replication target vault **không phải nơi tạo backup trực tiếp**. Trong nhiều trường hợp nó chỉ nhận và phục hồi dữ liệu đã đồng bộ. Không dùng trạng thái “replication configured” làm bằng chứng tất cả backup points đã được copy; phải kiểm tra dữ liệu và restore thử.

## 6. Giám sát quyền truy cập, sự kiện và khả năng khôi phục

Sao lưu có chính sách chuẩn nhưng **không có cảnh báo** vẫn có thể thất bại nhiều ngày trước khi doanh nghiệp nhận ra. Đối với hệ thống quan trọng, theo dõi ít nhất ba nhóm: **độ mới của backup**, **thay đổi quyền bảo vệ backup**, và **khả năng restore**.

### 6.1. Cảnh báo tối thiểu

| Tín hiệu | Cách phát hiện | Phản ứng |
|---|---|---|
| Backup job `Failed` / `Partial Completion` | Cloud Backup jobs; CloudMonitor Event Center đối với nguồn được hỗ trợ. | Kiểm tra policy, data source, client, role, network, quota; chạy lại theo hướng dẫn nguồn. |
| Backup client disconnected | Cảnh báo Cloud Backup / logs của agent. | Xác minh instance/agent/credential và kết nối mạng; không xóa client để hết cảnh báo. |
| Không có recovery point mới | So sánh thời điểm backup **thành công có thể restore** gần nhất với RPO. | Nâng severity khi `recovery_point_age` vượt ngưỡng; điều tra lịch và job kéo dài. |
| Thay policy hoặc cross-account role | ActionTrail và lịch sử thay đổi RAM/Cloud Backup. | Xác minh change request/owner; khôi phục quyền theo baseline nếu ngoài kế hoạch. |
| Xóa/giảm retention/thay quyền vault | Audit control plane và cảnh báo cấu hình bất thường. | Đánh giá nguy cơ xóa backup; chuyển security response khi không có phê duyệt. |
| KMS key disabled / scheduled deletion | KMS/ActionTrail và hệ thống theo dõi lifecycle. | Bảo vệ khả năng phục hồi bằng cách xử lý key state qua custodian có quyền. |
| Replication lag, target vault không đồng bộ | Trạng thái vault, số điểm backup và thời điểm replicated point gần nhất. | Xác minh network/service state, replication config và target quota/permission. |
| Restore drill không đạt RTO/validation | Báo cáo test định kỳ. | Không đóng ticket bằng “backup success”; lập remediation và thử lại. |

Theo tài liệu Cloud Backup (2026), **CloudMonitor Event Center chỉ phát một số system events** cho nguồn **NAS files, OSS objects, Tablestore tables và ECS files**, với các nhóm `Completion`, `Partial completion`, `Failure`, `Cancellation` và `Expiration`. Không mặc định mọi loại dữ liệu, chẳng hạn database backup chuyên biệt hoặc ECS whole-instance backup, đều có cùng một tập sự kiện CloudMonitor. Đối với nguồn không có event, truy vấn trạng thái Cloud Backup job/recovery point theo cơ chế hỗ trợ hoặc dùng alert riêng.

**Lưu ý thời gian:** cảnh báo backup mặc định qua email có thể đến **khoảng một giờ sau** job thất bại hoặc client disconnect trong một số workflow; nếu RPO vài phút, phải thiết kế thêm cơ chế quan sát chủ động, không chỉ dựa vào email mặc định. Kiểm tra notification contacts và on-call escalation thực tế.

### 6.2. Audit các hành vi có thể phá mất khả năng phục hồi

Cần chú ý những hành vi:

- Thêm/xóa nguồn trong **Cross-Account Backup**, thay management/delegated administrator hoặc tách source account khỏi Resource Directory.
- Sửa trust policy hoặc quyền của `hbrcrossrole`, xóa `AliyunServiceRoleForHbrRd` / `AliyunServiceRoleForHbrCrossAccountBackup`.
- Cấp `AliyunHBRFullAccess` cho người không có trách nhiệm, thay các chính sách custom hoặc thay role của restore operator.
- Sửa, disable, lên lịch xóa KMS key dùng cho vault, hoặc thêm một principal ngoại lai vào KMS key policy.
- Thay retention, stop replication, xóa vault, tắt backup policy hoặc thay target account/region.
- Sửa/xóa log audit, thay cấu hình cảnh báo và thay lịch trực khiến cảnh báo không có người nhận.

Có thể dùng **ActionTrail** để ghi nhận thao tác quản lý mà dịch vụ hỗ trợ, kết hợp Cloud Backup job history và log/alert system hiện hành. Đưa audit trail quan trọng đến nơi lưu có quyền riêng/retention phù hợp; **ActionTrail không thay thế kiểm thử restore** và không chứng minh data plane hoàn toàn chưa bị truy cập trái phép.

### 6.3. Đo RPO/RTO từ dữ liệu thực tế

Tại thời điểm \(t\), định nghĩa:

\[
\text{Backup Age} = t - \text{thời điểm recovery point mới nhất có thể restore}
\]

Nếu dùng replication, cần đo thêm:

\[
\text{Replica Age} = t - \text{thời điểm recovery point mới nhất đã đến đích}
\]

Hai con số này có thể khác nhau nhiều khi replication bị trễ; **RPO thực tế** khi phải khôi phục từ vault đích dựa trên `Replica Age` và tình trạng toàn vẹn dữ liệu ở điểm đó.

Ví dụ 14:00 đang có backup point source tại 13:45 nhưng replication target chỉ có điểm 11:00. Nếu mất hoàn toàn source account ở 14:00 và chỉ có thể phục hồi tại đích, **độ cũ điểm khôi phục là khoảng 3 giờ**, chứ không phải 15 phút. Đây là ví dụ mô phỏng, chưa xét dữ liệu ở transaction log/PITR.

RTO đo từ thời điểm kích hoạt disaster recovery đến **khi giao dịch nghiệp vụ được xác minh hoạt động**, bao gồm xác thực break-glass, provisioning hạ tầng, key access, restore dữ liệu, DNS/ALB/route, khởi động ứng dụng và kiểm tra nhất quán. Không lấy thời gian API `RestoreJobCompleted` làm toàn bộ RTO nếu dịch vụ chưa nhận được request thật.

## 7. Runbook: khi production account bị chiếm quyền hoặc bản backup bị đe dọa

**Trigger:** AccessKey hoặc role quản trị production bị lộ, phát hiện hành động xóa recovery points, sửa cross-account trust, KMS key thay đổi, ransomware hoặc nhiều job backup bất thường. **Owner:** Incident Commander, Cloud Security, IAM, Backup/DR và chủ dữ liệu.

### 7.1. Các bước ứng cứu ban đầu

1. **Xác minh alert và phân loại:** ghi account ID, region, principal, mốc thời gian, tài nguyên bị ảnh hưởng và event ID từ logs an toàn. Nếu có credential bị lộ, không đưa Secret vào ticket.
2. **Giảm tiếp tục sử dụng credential:** Security/IAM xử lý khóa/phiên nguy hiểm theo quyền và runbook incident. Không dùng chính identity bị nghi xâm nhập để thao tác vault.
3. **Bảo vệ account backup:** kiểm tra các IAM principals có quyền xóa, sửa retention hoặc quản lý KMS. Xác minh account production **không** có quyền xuyên sang backup vault. Siết/thu hồi trust bất thường nếu cần, nhưng **đánh giá ảnh hưởng tới backup/restore đang chạy**.
4. **Kiểm tra recovery points:** danh sách vault, thời điểm mới nhất, immutability status, replica target, KMS key health và khả năng giải mã. Đừng chỉ nhìn dashboard `Healthy`.
5. **Bảo toàn chứng cứ:** xuất danh sách event IDs, change history, policy diff, IAM trust và trạng thái job vào vùng audit riêng. Không xóa backup hay log được nghi là bằng chứng.
6. **Chọn điểm khôi phục sạch:** tìm mốc dữ liệu chưa bị sửa bởi attacker; nếu nghi nguồn đã chứa malware hoặc dữ liệu bị mã hóa trước backup, chọn recovery point trước thời điểm xâm nhập được suy đoán.
7. **Khôi phục trong môi trường cách ly:** dùng restore operator đã phê duyệt và tài nguyên đích mới/isolated VPC khi kịch bản hỗ trợ; kiểm tra virus, dữ liệu và ứng dụng trước khi mở traffic.
8. **Hoàn thiện quyền và tái vận hành:** rotate credentials và rà persistence (RAM users/roles/keys mới, KMS grants, SG/OSS policies); kiểm tra lại backup job, replication và cảnh báo.
9. **Đóng incident:** chỉ khi nguồn đã an toàn, recovery points còn sử dụng được, restoration đạt ngưỡng, IAM review xong và có người chịu trách nhiệm hậu kiểm.

### 7.2. Các tình huống phải dừng và escalate

- **Key KMS bị mất/disabled:** không thử xóa rồi tạo key mới với alias cũ; ciphertext của vault gắn với key cũ và có thể không phục hồi bằng một key hoàn toàn khác. Chuyển custodian xử lý theo key lifecycle và khả năng khôi phục của KMS.
- **Cần restore whole ECS instance sang account khác:** cơ chế cross-account backup tài liệu hiện hành không hỗ trợ trường hợp này. Escalate kiến trúc DR, dùng workflow rebuild ECS ở target account và khôi phục data source theo phương án được hỗ trợ.
- **Chỉ có backup point sau thời điểm mã hóa dữ liệu:** cần điều tra thời điểm ransomware đã hoạt động; không phục hồi máy có mã độc rồi kết nối thẳng production.
- **Mở quyền restore quá rộng:** không cấp `AdministratorAccess` toàn tổ chức chỉ để “khôi phục nhanh”; dùng break-glass được phê duyệt có thời hạn, audit và thu hồi sau sự cố.
- **Source account mất quyền quản trị hoặc Resource Directory bị sửa:** dùng đường quản trị tin cậy/CloudSSO và quy trình support của Alibaba Cloud, không giả định role cũ còn assume được.
- **RPO/RTO không thể đạt:** công bố mức ảnh hưởng và phương án bù đắp hợp lệ, không báo sai rằng DR đã hoàn tất chỉ vì một backup job có trạng thái thành công.

### 7.3. Mẫu ghi nhận sự cố

~~~yaml
incident: "INC-BACKUP-LAB-01"
severity: "SEV2"               # Mức mẫu, đánh giá theo tác động thực
detected_at_utc: "2026-11-29T06:00:00Z"
source_account: "<source-account-reference>"
backup_account: "<backup-account-reference>"
region: "<approved-region>"
evidence:
  - "ActionTrail event IDs"
  - "Backup job/recovery point IDs"
  - "KMS key state and policy version"
  - "Cross-account authorization status"
last_good_recovery_point_utc: "<verified-timestamp>"
immutable_status: "<verified>"
restore_drill_target: "isolated-lab"
restore_verified: false
current_owner: "backup-oncall"
next_review_utc: "<agreed-time>"
~~~

Biên bản ví dụ dùng placeholder, không chứa ID thật, AccessKey Secret, password hoặc thông tin người dùng.

## 8. Diễn tập khôi phục để chứng minh ranh giới tài khoản có tác dụng

Backup security **không được chứng minh chỉ bằng một sơ đồ phân quyền**. Cần diễn tập quyền thao tác, sự tồn tại của recovery point và khả năng khôi phục khi identity production bị vô hiệu.

### 8.1. Kịch bản lab có thể thực hiện an toàn

Dùng **hai Alibaba Cloud accounts ở môi trường thử nghiệm**, hoặc hai member accounts trong Resource Directory đã được chủ sở hữu phê duyệt. Chỉ tạo dữ liệu **giả lập** trên ECS file/OSS/NAS nguồn được Cloud Backup hỗ trợ ở region đã chọn. Không dùng tài khoản production hoặc dữ liệu cá nhân thật trong bài.

**Tài khoản A — source/lab app:** chứa một bucket hoặc thư mục test và principal `lab-app-role` không có quyền Cloud Backup.

**Tài khoản B — backup management:** chứa vault, policy backup và các role `lab-backup-operator`, `lab-backup-readonly`, `lab-restore-operator`. Một role quản lý KMS được quản trị riêng nếu vault dùng customer-managed key.

Quy trình:

1. **Chuẩn bị:** ghi account/region, data source, ngân sách, owner, RPO/RTO và hậu điều kiện; xác nhận loại backup hỗ trợ cross-account.
2. **Cấp quyền:** dùng Resource Directory hoặc RAM role assumption chính thức để thêm account A vào Cloud Backup của B. Với RAM role, thử `Check Permissions`.
3. **Tạo vault/policy:** cấu hình lịch, retention, phương án encryption; thử backup **trước** khi bật immutable không thể tắt. Nếu dự kiến bật WORM, chọn vault lab riêng có lifecycle ngắn phù hợp.
4. **Gửi dữ liệu kiểm thử:** upload 2–3 file với nội dung định danh canary, tạo checksum SHA-256 ở máy test, không có PII thật.
5. **Chạy backup:** xem job hoàn thành thành công và xác minh recovery point thật sự nằm trong management account.
6. **Thử quyền âm tính:** với `lab-app-role` ở account A, xác minh không có quyền xóa vault B; với `lab-backup-readonly` thử permission check cho thao tác xóa/sửa policy và yêu cầu phải bị từ chối.
7. **Diễn tập mất production identity:** disable principal ứng dụng trong lab **mà không đụng service role phục vụ backup**; từ account B tiếp tục xem được backup và dùng `lab-restore-operator` để restore theo đích được hỗ trợ.
8. **Kiểm chứng nội dung:** đối chiếu checksum, metadata, permissions, dữ liệu mẫu và ứng dụng truy xuất test; đo thời gian từ khi bắt đầu restore tới kiểm tra hoàn tất.
9. **Kiểm thử tình huống lỗi phi phá hủy:** dùng mock hoặc policy evaluator để kiểm tra thiếu KMS permission, trust role bị hỏng và alert sau job fail; **không disable/xóa KMS key thật để thử**.
10. **Dọn lab:** dùng quy trình quản trị đã phê duyệt; không cố xóa vault đang WORM/retention còn hiệu lực. Ghi chi phí và lịch kết thúc retention.

### 8.2. Bảng kết quả yêu cầu

| Test | Danh tính | Kết quả kỳ vọng | Evidence |
|---|---|---|---|
| Tạo backup từ nguồn A | Cloud Backup management B qua role đã cấp | Job thành công | Job ID, data source, recovery point ID |
| Đọc catalog recovery points | Backup readonly B | Cho phép | Audit event, console screenshot đã che ID |
| Xóa vault B từ app role A | Production-like app role A | Bị từ chối | Policy check hoặc lab AccessDenied |
| Đổi retention bằng readonly | Backup readonly B | Bị từ chối | Effective permission result |
| Restore file từ backup B | Restore operator B | Thành công vào đích được hỗ trợ | Restore job ID, checksum, RTO |
| Tắt source application identity | Incident test A | Backup B vẫn truy cập được | Recovery point list/restore |
| KMS permission bị thiếu trong mô phỏng | Restore operator B | Từ chối giải mã, alert/escalate | Error code/mock evidence |
| Replica lag trong mô phỏng | Backup owner B | Cảnh báo khi vượt RPO | Dashboard/metric event |
| Kiểm tra bất biến | Role có quyền delete trong vault WORM lab | Không xóa được trước retention | Chính sách và trạng thái Locked |

**Lưu ý ECS:** nếu dùng whole-instance backup, diễn tập restore tại **source account** theo giới hạn Cloud Backup; nếu mục tiêu là restore sang account sạch khác, chọn loại data backup có cross-account restore được hỗ trợ và xây dựng hạ tầng máy độc lập bằng IaC.

### 8.3. Tiêu chí đạt

- Bản backup thực sự được quản lý ở account khác và app identity không có quyền phá hủy backup.
- RAM trust và quyền cấp rõ ràng theo **source/management account**, không gắn AdministratorAccess cho tiện.
- IAM audit chứng minh ai có thể backup, xem, restore, thay policy, xóa và quản lý key.
- Có recovery point thật, dữ liệu được khôi phục và kiểm chứng checksum/ứng dụng, đo RPO/RTO thực tế.
- Immutable/retention phù hợp data source và có thể chứng minh phạm vi bảo vệ, không giả định toàn bộ snapshot đều bất biến.
- Các lỗi mất quyền role, KMS, job và replication có cảnh báo hoặc tình huống diễn tập được xử lý.
- Dữ liệu lab được thu hồi an toàn, không gây chi phí vượt budget.

## 9. Chi phí, phân quyền hóa đơn và vòng đời

Tách account giúp phân định quyền và owner nhưng **không miễn phí**. Theo tài liệu Cloud Backup:

- Chức năng cross-account backup tự nó không thu phí riêng, nhưng **backup/restore/storage** và các dịch vụ nền liên quan vẫn phát sinh chi phí.
- Account management thường chịu chi phí Cloud Backup liên quan; với **ECS instance backup**, snapshot nằm trong account nguồn và chi phí snapshot được tính cho account nguồn.
- **Cross-region replication** có thể phát sinh chi phí storage tại đích và traffic liên vùng; archive, request và restore qua Internet cũng có thể phát sinh phí theo loại nguồn.
- Immutable retention dài có thể làm **không thể xóa backup để cắt chi phí trước hạn**, kể cả khi dữ liệu không còn được dùng.
- Customer-managed KMS key, logs, monitoring và test restore là những yếu tố cần tính trong ngân sách DR.

Đề xuất đo theo tag/owner/cost center, dung lượng được bảo vệ, số recovery points, retention, replication traffic, restore drill cost và **chi phí lưu dữ liệu sau khi ngừng dự án**. Không thiết kế shared backup vault cho nhiều account/tenant có độ nhạy cảm khác nhau nếu yêu cầu quyền và lifecycle xung đột.

## 10. Những sai lầm cần tránh

**“Tài khoản backup riêng thì không cần immutable.”** Nếu tài khoản backup hoặc principal của nó bị chiếm, attacker vẫn có thể thử xóa backup. Tách account, least privilege và immutability phục vụ các rủi ro khác nhau.

**“Gắn `AliyunHBRFullAccess` là an toàn vì chỉ dùng Cloud Backup.”** FullAccess bao gồm cả thao tác phá hủy trong Cloud Backup; phải tách job/restore/operator và quyền xóa.

**“Đã có snapshot ECS cross-account thì phục hồi toàn bộ ECS qua account mới.”** Tài liệu Cloud Backup nêu **whole ECS instance cross-account restore không hỗ trợ** trong cơ chế cross-account backup này; có thể cần rebuild ECS ở account mới và khôi phục riêng dữ liệu.

**“KMS vault đã mã hóa nghĩa là luôn restore được.”** Nếu key bị disable/xóa hoặc policy không cho principal DR dùng key, bản sao lưu có thể không còn khả dụng.

**“Một backup job thành công là đủ.”** Không chứng minh backup mới đủ dữ liệu hoặc ứng dụng có thể chạy; cần restore drill kiểm tra checksum, schema và workflow nghiệp vụ.

**“Chỉ cần replication, không cần kiểm tra điểm khôi phục.”** Replication bất đồng bộ có lag và có thể phụ thuộc lifecycle/archiving; backup point ở đích có thể cũ hơn nhiều so với nguồn.

**“Xóa source role làm backup cũ mất ngay.”** Cross-account role bị xóa có thể làm job mới và restore gặp lỗi; dữ liệu backup đã có có thể vẫn tồn tại trong management account. Cần đánh giá riêng **khả năng đọc, giải mã và restore**, tránh kết luận chung chung.

**“Dùng chung super-admin directory để làm mọi việc giúp DR nhanh hơn.”** Tài khoản có quyền tổ chức quá rộng làm tăng blast radius. Dùng CloudSSO/delegated admin hoặc identity chuyên trách khi phù hợp, giữ break-glass có thời hạn và audit.

## 11. Checklist triển khai thực tế

- [ ] Kiểm kê nguồn ECS/ACK/OSS/RDS/NAS, region và quyền sở hữu dữ liệu.
- [ ] Định nghĩa RPO, RTO, retention, nghĩa vụ dữ liệu và ngân sách rõ ràng.
- [ ] Chọn cross-account backup hay cross-account replication theo mục đích, tránh nhầm hai cơ chế.
- [ ] Tài khoản ứng dụng **không** có quyền xóa vault, đổi retention hoặc quản lý KMS key của backup.
- [ ] Tài khoản management hoặc delegated administrator Cloud Backup được xác minh trong Resource Directory.
- [ ] RAM role assumption hoặc Resource Directory authorization hoạt động, trust hạn chế đúng principal.
- [ ] Cấp RAM/STS quyền tối thiểu, tách backup operator, restore operator, auditor và KMS custodian.
- [ ] Kiểm chứng effective permissions, trong đó thao tác phá hủy bằng identity không được phép bị từ chối.
- [ ] Backup policy có lịch, retention, backup lock/immutable và encryption phù hợp loại vault/source.
- [ ] KMS key và quyền dùng key còn hoạt động, có key lifecycle review và cảnh báo disable/delete.
- [ ] Replication target được xác minh có điểm khôi phục mới, độ trễ trong RPO và restore được.
- [ ] Có alert backup job failure, no-recovery-point, role/trust/policy/key change và replication lag.
- [ ] Diễn tập restore thành công với checksum/ứng dụng thật ở môi trường cách ly, đo thời gian RTO.
- [ ] Có runbook khi tài khoản production bị chiếm hoặc vault/keys có nguy cơ bị phá hủy.
- [ ] Kiểm soát chi phí backup, snapshot, replication traffic, archive và retention đã khóa.

## 12. Tài liệu tham khảo chính thức

Các thông tin về hỗ trợ data source, region, quyền và lifecycle có thể thay đổi. Trước khi đưa quy trình vào production, đối chiếu tài liệu Alibaba Cloud hiện hành, phiên bản console và cấu hình của tenant:

1. [Alibaba Cloud Cloud Backup — Cross-account backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-data-sources-across-alibaba-cloud-accounts) (22/09/2026): Resource Directory, RAM role assumption, role service-linked, giới hạn restore whole ECS instance và trách nhiệm hai account.
2. [Alibaba Cloud Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) (21/06/2026): WORM, retention, phạm vi general/database vault và ECS instance policy, khác biệt immutable archive.
3. [Alibaba Cloud Cloud Backup — Manage storage vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) (09/10/2026): tạo vault, encryption/KMS, replication target vault, giới hạn khi dừng replication và cấp quyền vault.
4. [Alibaba Cloud Cloud Backup — Policy Center](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies) (09/10/2026): lịch, retention, backup lock, encryption, tag và replication.
5. [Alibaba Cloud Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) (28/08/2026): replication bất đồng bộ, hỗ trợ data sources, hạn chế archive và chi phí.
6. [Alibaba Cloud Cloud Backup — RAM authorization](https://www.alibabacloud.com/help/en/cloud-backup/developer-reference/api-hbr-2017-09-08-ram) (11/09/2026): bảng hbr action/resource/condition và dependent actions.
7. [Alibaba Cloud Cloud Backup — Permission error for RAM user](https://www.alibabacloud.com/help/en/cloud-backup/support/what-can-i-do-if-the-insufficient-permissions-error-occurs-when-i-use-a-ram-user-to-back-up-data-from-an-ecs-instance) (03/08/2026): `AliyunHBRReadOnlyAccess`, `AliyunHBRFullAccess` và custom policies.
8. [Alibaba Cloud Cloud Backup — Monitoring and alerting](https://www.alibabacloud.com/help/en/cloud-backup/security-and-compliance/monitoring-and-logging) (02/06/2026): phạm vi Event Center và cảnh báo backup.
9. [Alibaba Cloud Cloud Backup — Backup alerts](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/configure-a-backup-alert) (01/05/2026): notification contacts và độ trễ gửi cảnh báo.
10. [Alibaba Cloud Resource Management — Resource Directory, Resource Group and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services) (17/07/2026): mức cô lập tài khoản so với resource groups.
11. [Alibaba Cloud Resource Management — Members logon methods](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/how-do-members-log-on-to-the-alibaba-cloud-console) (23/09/2026): RAM roles, users và CloudSSO.
12. [Alibaba Cloud KMS — Key policy overview](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/overview-of-key-policies) (2026): quyền key nội bộ và cross-account.
