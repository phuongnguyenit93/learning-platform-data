# Backup và recovery của key

Một công ty SaaS mã hóa tài liệu khách hàng bằng khóa dữ liệu riêng cho mỗi tài liệu, rồi dùng một khóa trong hệ thống quản lý khóa để bảo vệ các khóa dữ liệu đó. Dữ liệu được sao lưu hàng ngày ở hai vùng. Một ngày, nhóm vận hành khôi phục database và object storage thành công sau sự cố nhưng không thể giải mã tài liệu: phiên bản khóa dùng để bọc khóa dữ liệu đã bị xóa từ trước, còn bản sao dữ liệu không chứa thông tin đủ để tìm đúng khóa. Sao lưu dữ liệu thành công **không đồng nghĩa khôi phục được dữ liệu đã mã hóa**.

Ở chiều ngược lại, việc tạo bản sao khóa bí mật không kiểm soát có thể phá hủy toàn bộ mô hình bảo mật: một người có quyền đọc backup đồng thời có thể lấy được khóa giải mã mọi bản sao dữ liệu. Backup của khóa vì vậy là một quyết định kiến trúc về **khả năng khôi phục**, **đặc quyền tối thiểu**, **phân tách nhiệm vụ** và **phạm vi ảnh hưởng nếu bị lộ**, không chỉ là một thao tác sao chép file.

Trong chương **Case study secrets** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, bài **Backup và recovery của key** tập trung vào khóa mật mã, metadata, key hierarchy và quy trình ứng cứu thực tế. Mục tiêu là vận dụng nguyên tắc thiết kế an toàn: quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, nhận diện ranh giới tin cậy và giảm bề mặt tấn công trước khi đưa hệ thống vào production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt sao lưu dữ liệu, sao lưu secret, bảo vệ khóa mật mã và khôi phục năng lực sử dụng khóa mà không cần xuất khóa dạng thô.
2. Phân tích vai trò của data encryption key (DEK), key-encryption key (KEK), root/master key, khóa ký, chứng chỉ và các phiên bản khóa trong một thiết kế.
3. Xác định tài sản, đối tượng tấn công, ranh giới tin cậy và bất biến cần giữ khi sao lưu hoặc khôi phục key.
4. Lựa chọn giữa key replication, key wrapping, KMS/HSM managed recovery, backup được mã hóa hoặc escrow với kiểm soát nhiều người tùy tính năng và rủi ro.
5. Xây runbook khôi phục cho mất vùng, xóa nhầm, lỗi cấu hình, thất lạc khóa và nghi khóa bị lộ mà không nhầm recovery với việc tiếp tục tin khóa đã bị xâm phạm.
6. Định nghĩa RPO/RTO và điều kiện phục hồi của cả dữ liệu, khóa, metadata và chính sách; kiểm thử restore trong môi trường cô lập.
7. Thiết kế kiểm soát IAM, approval, audit, lưu giữ, rotation, hủy khóa và chứng minh recovery thực hiện được trước khi sự cố xảy ra.

## 2. Trước tiên: đang nói đến loại khóa nào?

Từ “key” có thể chỉ một đối tượng mật mã, API key, password, token hoặc SSH private key. Bài học trọng tâm là **cryptographic key phục vụ mã hóa, giải mã, ký và kiểm chứng**, đồng thời chỉ ra những điểm khác biệt khi phục hồi credential.

| Loại | Dùng để làm gì? | Nếu mất | Nếu lộ |
| --- | --- | --- | --- |
| **DEK** | Mã hóa nội dung một đối tượng/tập dữ liệu | Có thể không giải mã được dữ liệu đó nếu không còn bản DEK khả dụng | Lộ dữ liệu trong phạm vi DEK |
| **KEK** | Mã hóa/bọc DEK hoặc key material khác | Nhiều DEK có thể không mở được | Có thể mở các DEK được bọc bằng KEK |
| **Root/master key** | Gốc một hệ phân cấp khóa hoặc điều khiển một vùng khóa | Có thể mất nhiều cấp khóa phụ thuộc | Blast radius rất lớn; cần kiểm soát mạnh |
| **Signing private key** | Tạo chữ ký cho artifact, token hoặc giao dịch | Không thể ký mới bằng cùng identity | Có thể giả chữ ký trong phạm vi tin cậy hiện có |
| **Public verification key/certificate** | Kiểm tra chữ ký/xác thực bên phát hành | Có thể gây lỗi xác minh nếu thiếu key cũ | Public key vốn không cần bí mật; vẫn cần chống thay thế trái phép |
| **API key/password** | Xác thực với dịch vụ | Thường có thể cấp credential mới qua quy trình ủy quyền | Bị dùng trái phép; ưu tiên revoke và cấp lại |
| **HSM/KMS key handle** | Tham chiếu đến khóa bảo vệ trong nền tảng | Mất handle/metadata có thể làm thất lạc cách tìm khóa | Bản thân handle không nhất thiết là khóa thô, nhưng cần kiểm tra quyền sử dụng |

**Đừng áp một quy trình chung cho mọi key.** Một encryption key phục vụ dữ liệu lịch sử có thể phải được giữ để giải mã backup cũ dù ngừng dùng để mã hóa mới. Ngược lại, một signing key bị lộ thường phải bị loại khỏi vùng tin cậy cho hoạt động ký mới và cần quy trình xử lý chữ ký cũ, không chỉ khôi phục từ backup.

### 2.1. Mất khóa và lộ khóa là hai tình huống khác nhau

**Mất khả dụng:** Không còn cách dùng khóa đúng để giải mã/kiểm chứng. Mục tiêu recovery là khôi phục **năng lực hợp lệ** dưới chính sách an toàn.

**Nghi lộ hoặc bị chiếm:** Có thể có bên trái phép biết hoặc sử dụng khóa. Mục tiêu ứng cứu là **giới hạn/thu hồi khả năng sử dụng, điều tra hậu quả và thiết lập tin cậy mới**. Lấy một bản backup của chính khóa bị nghi lộ rồi đưa vào production không giải quyết việc kẻ tấn công đã biết khóa.

## 3. Key hierarchy và mối liên hệ với backup dữ liệu

Một thiết kế phổ biến dùng envelope encryption: sinh DEK để mã hóa dữ liệu, sau đó bọc DEK bằng KEK do KMS/HSM quản lý. Dữ liệu lưu kèm metadata để biết DEK được bọc bởi khóa nào và phiên bản nào.

```mermaid
flowchart TD
    A[Ứng dụng cần lưu dữ liệu] --> D[DEK riêng cho đối tượng/phạm vi]
    D --> C[Mã hóa nội dung dữ liệu]
    C --> OBJ[(Ciphertext + metadata)]
    D --> W[Wrap DEK bằng KEK]
    K[KMS/HSM: KEK] --> W
    W --> ED[(Wrapped DEK + key reference)]
    ED --> OBJ
    B[(Data backup)] -. chứa ciphertext và wrapped DEK .-> OBJ
    M[(Metadata/version backup)] -. tham chiếu khóa .-> ED
    K --> R[Khả năng recover/replicate KEK có kiểm soát]
```

Khi khôi phục, cần đủ **bốn điều kiện**: ciphertext đúng, wrapped DEK đúng, KEK/phiên bản tương ứng còn sử dụng được, và policy/identity cho phép đường giải mã hợp lệ. Nếu bất kỳ điều kiện nào thiếu, restore có thể “đủ file” mà vẫn thất bại.

### 3.1. Không trộn lẫn thuật ngữ “backup key”

Một nhà cung cấp có thể gọi một bản sao khóa trong vùng DR là **replica**, một bản export đã được bọc là **wrapped key backup**, hoặc một cơ chế nội bộ bảo vệ khả năng phục hồi là **managed durability**. Các cơ chế có ranh giới khác nhau:

- **Replication:** hệ thống khóa hỗ trợ bản sao/khả năng sử dụng ở vùng khác; quyền và vòng đời có thể liên hệ chặt chẽ.
- **Managed recovery:** nhà cung cấp duy trì khả năng khôi phục theo cam kết dịch vụ; khách hàng không nhất thiết có khóa thô.
- **Key export/import:** chuyển key material, nếu chính sách và loại khóa cho phép; làm tăng bề mặt tiếp xúc key.
- **Escrow:** lưu khả năng phục hồi do bên có thẩm quyền quản lý theo điều kiện được quy định.

Phải đọc hợp đồng và khả năng của loại khóa thực tế. Nhiều khóa HSM/KMS được tạo theo chế độ **non-exportable**; không thể và không nên giả định có một lệnh `export private key` để sao lưu.

## 4. Những security invariants của backup và recovery

Trước khi chọn công cụ, viết điều kiện phải luôn đúng:

```text
INV-01. Không một cá nhân hoặc workload thông thường nào có quyền
        đồng thời xuất/đọc key backup và dùng nó để giải mã mọi dữ liệu.
INV-02. Mỗi backup có nguồn, key ID, version, purpose và metadata
        xác thực được để tránh khôi phục nhầm khóa.
INV-03. Bản key backup không tồn tại dạng plaintext ngoài boundary
        được thiết kế và không được đưa vào log, ticket hoặc CI artifact.
INV-04. Chỉ identity recovery được phê duyệt mới có thể yêu cầu restore;
        quyền này không tự bao gồm quyền đọc dữ liệu khách hàng.
INV-05. Recovery không tự bật lại một key đã bị revoke do compromise.
INV-06. Data backup chỉ được coi là recoverable khi key/metadata/policy
        tương ứng đã được kiểm chứng qua restore test.
INV-07. Thao tác restore/unwrap/import có audit với actor, approval,
        tài nguyên, môi trường, lý do và outcome đáng tin.
INV-08. Khi thiếu key/version hoặc không xác minh được approval,
        hệ thống không thử key bất kỳ hay hạ cấp mã hóa để tiếp tục.
INV-09. Bản sao/backup cũ có retention và quyền tối thiểu,
        không giữ bí mật mãi sau khi không còn dữ liệu cần giải mã.
INV-10. DR vẫn duy trì tenant isolation và policy tối thiểu,
        không dùng shared superuser làm lối tắt.
```

Đối với hệ thống quản lý khóa cho chữ ký phần mềm, cần bổ sung invariant về artifact provenance, xác minh khóa công khai và danh sách khóa đã bị thu hồi. Với dữ liệu chịu nghĩa vụ lưu giữ/xóa, cần thêm yêu cầu retention và cryptographic erasure.

## 5. Threat model: ai có thể chiếm key backup?

Backup của key thường ít được dùng hàng ngày và đôi khi bị bỏ qua trong threat modeling. Những tác nhân và đường tấn công quan trọng gồm:

| Tác nhân/điểm yếu | Đường rủi ro | Hậu quả |
| --- | --- | --- |
| Attacker chiếm service runtime | Đọc file backup hoặc dùng role export quá rộng | Lộ key giải mã nhiều tenant |
| Operator nội bộ có quyền cao | Tự restore/export để truy cập dữ liệu | Lạm dụng vượt nhiệm vụ |
| Tài khoản CI/CD bị chiếm | Lấy bản key backup trong artifact/build secret | Lộ khóa qua supply chain |
| Backup operator | Có cả dữ liệu và key bản sao | Phá phân tách nhiệm vụ |
| Cloud/KMS policy bị cấu hình sai | Role được phép `Decrypt/Unwrap/Restore` trên mọi key | Mở rộng phạm vi một sự cố |
| Attacker sửa bản backup | Thay key version, metadata hoặc wrapped DEK | Khôi phục lỗi, giải mã sai hoặc hạ cấp policy |
| Compromise control plane | Đổi người phê duyệt, khóa đích hoặc retention | Thực hiện recovery không hợp lệ |
| Ransomware | Xóa/corrupt dữ liệu và bản backup khóa | Mất khả năng phục hồi |
| Mất toàn bộ region | Không còn KMS/metadata cần thiết | RTO/RPO thực tế dài hoặc không thể phục hồi |
| Xóa key do thao tác nhầm | Bản data backup vẫn còn nhưng không giải mã được | Mất dữ liệu lâu dài nếu không có cơ chế recovery |

Mục tiêu không phải “bản key backup càng nhiều càng tốt” mà là **đủ đường phục hồi hợp lệ với số bản sao và quyền tiếp cận ít nhất**. Mỗi nơi lưu mới tạo thêm địa điểm cần bảo vệ, giám sát, thu hồi và xóa đúng vòng đời.

## 6. Phân loại theo yêu cầu khả năng phục hồi

Không phải key nào cũng cần cùng mức dự phòng. Hãy lập inventory gắn với hậu quả:

| Tài sản/khóa | Nhu cầu chính | Kỳ vọng recovery |
| --- | --- | --- |
| KEK bọc DEK của dữ liệu khách hàng đang lưu | Giải mã hiện tại và backup lịch sử | Cần khôi phục theo RTO/RPO, không mất phiên bản cũ còn dữ liệu |
| DEK dùng cho một file tạm tự tái tạo được | Khả năng dùng lại ngắn hạn | Có thể sinh lại nếu dữ liệu không cần phục hồi |
| Signing key đang hoạt động | Ký artifact/token mới | Khi mất, thường cấp key mới và cập nhật trust theo quy trình |
| Verification key lịch sử | Xác minh chữ ký cũ | Cần giữ metadata tin cậy và chính sách xác minh phù hợp |
| Key phục vụ dữ liệu có retention đặc biệt | Giải mã đến hết hạn lưu | Cần retention tương thích quy định |
| Key đã bị lộ | Ngăn tiếp tục lạm dụng | Cần revoke/quarantine, không restore để tiếp tục tin |

### 6.1. Recovery objective không chỉ là “có file backup”

**RPO** là mức dữ liệu/trạng thái cho phép mất tính đến thời điểm khôi phục. **RTO** là khoảng thời gian mục tiêu để phục hồi chức năng. Với key, phải xác định cả **key state**: tạo phiên bản mới, thay policy, cập nhật grant, tạo alias, trạng thái bị vô hiệu, lịch sử rotation.

Ví dụ: data backup ở `t10` chứa DEK bọc bằng KEK version 6, nhưng bản backup metadata khóa gần nhất ở `t8` chỉ biết đến version 5. Dù cả hai backup đều hợp lệ riêng lẻ, **cặp backup không tương thích**. Test DR phải xác minh một điểm khôi phục nhất quán hoặc cách tra cứu bổ sung bản version 6 đáng tin.

## 7. Ranh giới tin cậy của phương án sao lưu khóa

```mermaid
flowchart LR
    APP[Service runtime / dữ liệu khách hàng] --> K[KMS/HSM: thao tác cryptographic được kiểm soát]
    K --> KM[(Key/version metadata)]
    K --> REPL[Managed replication hoặc protected wrapped backup]
    REPL --> VAULT[(DR key repository)]
    B[Data backup pipeline] --> DATA[(Encrypted data backups)]
    AR[Recovery approvers / quorum] --> CTRL[Recovery control plane]
    CTRL --> AUD[(Audit độc lập)]
    CTRL --> R[Isolated restore environment]
    VAULT --> R
    KM --> R
    DATA --> R
    R --> VAL[Test giải mã và bất biến phân quyền]
    VAL --> PROD[Promote theo điều kiện được phê duyệt]
```

Những trust boundaries cần đánh dấu rõ:

1. **Runtime → KMS/HSM:** service được sử dụng phép mã hóa/giải mã trong phạm vi, nhưng không mặc nhiên export key material.
2. **KMS/HSM → DR repository:** bản sao/khả năng recovery phải được bảo vệ; account, region, key và IAM của nơi lưu không nên phụ thuộc hoàn toàn một điểm hỏng.
3. **Backup data → restore:** có ciphertext và metadata không đồng nghĩa có quyền hoặc khả năng giải mã.
4. **Người vận hành → recovery control plane:** yêu cầu có authentication mạnh, quyền riêng, approval và lý do; không dựa vào một header `isEmergency=true`.
5. **Restore environment → production:** phải chứng minh integrity và policy trước promotion; không cấp quyền runtime rộng cho đội khôi phục chỉ để nhanh.
6. **Audit/monitoring:** người có quyền restore hoặc xóa key không nên có quyền xóa dấu vết của chính thao tác đó.

## 8. Thiết kế inventory và metadata của key

Không cần xuất key material để lập inventory. Trước khi triển khai backup/recovery, mỗi key phải có owner và hợp đồng vòng đời.

| Trường | Mục đích | Cảnh báo |
| --- | --- | --- |
| `key_id` / `key_version` | Liên kết ciphertext với key chính xác | Alias có thể đổi mục tiêu theo thời gian |
| Algorithm, length, purpose | Biết key dùng cho encrypt/decrypt/sign/verify | Không dùng sai thuật toán/mục đích khi recovery |
| Origin/protection | KMS managed, HSM, imported, application-generated | Khả năng export/restore khác nhau |
| Scope | Tenant, dataset, service, region, environment | Không gộp production/staging hoặc nhiều tenant trái thiết kế |
| Key status | Active, decrypt-only, disabled, compromised, pending deletion | Không tự active khi restore |
| Creation/rotation timeline | Xác định phiên bản dùng ở thời kỳ nào | Rotation không đồng nghĩa xóa phiên bản cũ |
| Ciphertext references | Những dữ liệu/backup còn cần key version nào | Không xóa key khi dữ liệu còn phụ thuộc |
| Recovery strategy | Replica, wrapped export, managed durability, escrow | Cần xác minh khả năng hỗ trợ thực tế |
| Owner/approver | Ai quyết định và ai thực thi recovery | Tách nhiệm vụ và quyền audit |
| Retention/deletion | Khi nào giữ/xóa key/backup | Phải khớp vòng đời dữ liệu và nghĩa vụ áp dụng |

### 8.1. Mẫu metadata an toàn

```yaml
# Hồ sơ thiết kế minh họa, không chứa key material.
key_reference: kms://production/customer-data/kek-main
key_version: 6
purpose: wrap_data_encryption_keys
protection: managed_hsm_key
exportable: false
tenant_scope: tenant-isolated-by-policy
allowed_operations:
  - wrap
  - unwrap_for_authorized_workload
recovery_method: provider_supported_replication_and_dr
recovery_owner: security-key-custodians
approval_policy: dual_control
retention_rule: keep_while_ciphertext_versions_depend_on_key
restore_test_status: pending_verification
```

Đây chỉ là hợp đồng đầu vào review. `key_reference` và metadata về hạ tầng có thể nhạy cảm về cấu trúc, nên cũng cần hạn chế quyền xem. Không đánh dấu `restore_test_status: passed` nếu chưa thử thật với bản backup, khóa và môi trường đại diện.

## 9. Các lựa chọn kiến trúc backup key và đánh đổi

| Phương án | Khi cân nhắc | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| KMS/HSM managed durability | Khóa không thể export, nhà cung cấp có cam kết thích hợp | Key material không đi qua ứng dụng | Phụ thuộc dịch vụ, chính sách xóa và khả năng vùng |
| Multi-region/multi-site key replication được hỗ trợ | DR khi một vùng mất khả năng phục vụ | Giảm phụ thuộc một vùng, latency phục hồi | Quyền và trạng thái alias/grant có thể không tự đồng bộ như mong muốn |
| Wrapped key backup bằng khóa recovery tách biệt | Key exportable theo policy và có yêu cầu backup độc lập | Có bản sao có thể kiểm soát, lưu offline | Key material đi qua nhiều ranh giới; quản lý recovery key rất quan trọng |
| HSM backup/restore theo nhà cung cấp | Thiết bị hoặc cluster HSM chuyên dụng | Quy trình key domain và bảo vệ phần cứng | Cần đúng domain, quorum, thiết bị/phiên bản tương thích |
| Escrow với kiểm soát nhiều người | Rủi ro mất khả năng phục hồi cao, có quyền giám sát | Không một cá nhân tự khôi phục nếu thiết kế đúng | Vận hành phức tạp, nguy cơ cấu kết và quản lý share |
| Re-encrypt/rewrap sang key mới | Key hiện còn dùng được và cần đổi key hierarchy | Giảm phụ thuộc key cũ theo lộ trình | Có thể tốn tài nguyên; dữ liệu/backup lịch sử vẫn cần xử lý |
| Không backup nhưng có thể tái tạo | Key cho dữ liệu hoàn toàn tạm và không cần phục hồi | Giảm bề mặt bí mật phải bảo vệ | Chỉ hợp lệ nếu chủ động chấp nhận mất dữ liệu/phụ thuộc |

Không phương án nào “luôn an toàn nhất”. Đối với khóa **non-exportable**, hãy dựa trên tài liệu tính năng và quy trình backup/replication được hỗ trợ của KMS/HSM, không tìm cách lấy raw key bằng debug dump. Đối với khóa **exportable**, phải đánh giá quyền export, wrap algorithm, xác thực integrity và nơi decrypt/unwrap.

## 10. Envelope encryption: giữ đồng bộ ciphertext, wrapped DEK và KEK

Giả sử một đối tượng `document-42` được mã hóa bằng DEK riêng, sau đó DEK được bọc bởi KEK version `v6`. Để có thể khôi phục đối tượng, dữ liệu backup cần gắn chính xác các thành phần:

```json
{
  "object_ref": "document_ref_42",
  "ciphertext_ref": "backup://set_2026_12_03/document_42",
  "encryption_scheme": "authenticated-encryption-example",
  "wrapped_dek_ref": "protected-metadata://set_17/wrapped_dek_42",
  "wrapping_key_ref": "key_ref_customer_data",
  "wrapping_key_version": "v6",
  "encryption_context_ref": "trusted-context-ref_42",
  "backup_set_id": "backup_set_17",
  "integrity_record_ref": "manifest_ref_17"
}
```

Đây là metadata **minh họa**, không phải một định dạng chuẩn hay hướng dẫn lựa chọn thuật toán cho mọi ứng dụng. Dữ liệu mã hóa còn có thể cần nonce/IV, authentication tag, phiên bản format, AAD và các tham số khác theo cơ chế được thiết kế. Nếu bỏ mất authentication tag hoặc encryption context cần thiết, dữ liệu có thể không giải mã được dù còn đúng key.

### 10.1. Ba lỗi phổ biến khi phục hồi

1. **Mất wrapped DEK:** có ciphertext và KEK nhưng không còn giá trị DEK được bọc; không thể suy ra ngẫu nhiên DEK ban đầu từ ciphertext.
2. **Thiếu phiên bản KEK:** data backup chứa DEK được bọc bằng v6, nhưng kho recovery chỉ có v7; không thể giả định v7 mở được ciphertext của v6.
3. **Mất ngữ cảnh ràng buộc:** cơ chế mã hóa sử dụng AAD/encryption context theo tenant/resource; khôi phục thiếu hoặc sai context có thể dẫn đến lỗi xác thực và phải được xử lý như lỗi bảo vệ, không được bỏ kiểm tra.

### 10.2. Encryption context vừa là bảo vệ vừa là dependency

Nếu key unwrap được ràng buộc với tenant ID hoặc resource class, recovery phải dựng lại đúng thông tin được xác thực. Nhưng không nên cho operator gõ tùy ý `tenant_id` rồi coi đó là bằng chứng. Context phải đến từ manifest và nguồn metadata đáng tin, có cơ chế ngăn dùng context của tenant A để giải mã dữ liệu B.

### 10.3. Không nên dùng alias làm bằng chứng duy nhất

Alias như `customer-key-current` có thể được chuyển sang version mới sau rotation. Các bản backup lịch sử nên lưu reference bất biến hoặc đủ metadata để tìm đúng key version. Nếu chỉ lưu alias động, lúc restore có thể trỏ tới khóa không tương thích; key ID và version cần được giữ xuyên vòng đời backup.

## 11. Managed KMS và HSM: backup đúng capability thực

KMS/HSM thường được dùng để giữ khóa trong boundary chuyên dụng. Thiết kế recovery cần bắt đầu từ **những gì dịch vụ thực sự cam kết**: replication, multi-region, recoverable deletion window, import key material, backup domain, quản lý alias, trạng thái key, policy và những giới hạn của loại key.

### 11.1. Không thể export không đồng nghĩa không thể phục hồi

Một key có thể non-exportable nhưng nhà cung cấp có replication hoặc khả năng phục hồi nội bộ trong cùng nền tảng. Khả năng phục hồi khi mất một máy HSM **khác** khả năng phục hồi khi xóa nhầm key ở cấp control plane; tính bền vững của nền tảng **khác** backup độc lập khỏi tài khoản bị chiếm. Cần hỏi:

- Provider bảo vệ sự cố thiết bị, cluster, region và tài khoản ở mức nào?
- Khóa đã bị schedule deletion hoặc delete có cơ chế khôi phục và giới hạn thời gian ra sao?
- Có thể dùng key ở vùng DR không, hay chỉ có bản sao ciphertext?
- Key policy, grant, IAM, alias và audit configuration có được sao chép cùng key material không?
- Khóa nhập từ bên ngoài có khác khóa do nền tảng sinh về chính sách backup/restore không?
- Những loại khóa bất đối xứng, HMAC hay signing có điều kiện phục hồi khác nhau không?

Những câu hỏi này phải được xác nhận bằng tài liệu và **diễn tập có bằng chứng của hệ thống sử dụng**, không chỉ suy từ tên dịch vụ. Bài học không mặc định một KMS cụ thể hỗ trợ cùng một khả năng ở mọi vùng, phiên bản hoặc key type.

### 11.2. HSM backup và security domain

Một số HSM có cơ chế backup được mã hóa và ràng buộc với security domain hoặc một nhóm khóa phục hồi. Điều này tạo dependency mới: muốn phục hồi key, còn cần vật liệu xác thực/authorization của domain, đúng phiên bản/thiết bị tương thích và quy trình có quorum. Backup blob hợp lệ nhưng mất mọi thành phần kích hoạt domain vẫn có thể không sử dụng được.

Do đó, **DR exercise phải kiểm thử toàn chuỗi**, không chỉ xác nhận file backup còn trên đĩa. Không đưa HSM master secret, operator card hay recovery share vào repository, wiki hoặc cùng kho backup ứng dụng.

### 11.3. Cloud IAM và quyền thực tế

Quyền `kms:Decrypt` hoặc một quyền tương đương có thể cho phép sử dụng key để giải mã mà **không cần xuất key material**. Vì vậy, chặn `ExportKey` chưa đủ nếu workload bị chiếm có thể gọi decrypt trên mọi ciphertext. Cần giới hạn principal, resource, encryption context, grant, network/source conditions khi có ích và kiểm chứng quyền hữu hiệu bằng negative tests.

## 12. Backup key exportable: wrapping, integrity và phân tách nhiệm vụ

Nếu chính sách cho phép export key material, bản backup nên được bảo vệ bằng một cơ chế key wrapping được thẩm định phù hợp, có xác thực tính toàn vẹn và ràng buộc metadata. Tránh lưu plaintext trong file nén “được bảo vệ bằng mật khẩu” nhưng ai cũng biết mật khẩu, hoặc tự thiết kế thuật toán không qua review.

Một luồng khái niệm:

```mermaid
sequenceDiagram
    participant O as Recovery operator
    participant C as Approval/control plane
    participant K as KMS/HSM
    participant R as Protected backup repository
    participant A as Independent audit
    O->>C: Yêu cầu backup phiên bản key cụ thể
    C->>C: Xác thực owner, scope, quorum và policy
    C->>A: Audit yêu cầu/approval
    C->>K: Authorized export/wrap nếu được hỗ trợ
    K-->>C: Wrapped key blob + metadata bảo vệ
    C->>R: Lưu blob, manifest và integrity record
    R-->>C: Xác nhận lưu bền theo contract
    C->>A: Audit kết quả, tham chiếu bản backup
```

Quy trình không nên để ứng dụng nghiệp vụ nhận raw key rồi gọi một thư viện mã hóa tự tạo trong bộ nhớ chung. Nơi có thể thao tác với plaintext key material phải được xem là boundary nhạy cảm: quyền hạn chế, thời gian tồn tại tối thiểu, kiểm soát memory/log/dump, cô lập quy trình và bằng chứng audit.

### 12.1. Recovery key bảo vệ key backup cũng cần recovery

Nếu tất cả backup KEK được bọc bằng một **recovery wrapping key**, mất khóa đó có thể khiến mọi bản backup không thể sử dụng. Ngược lại, lộ nó có thể mở nhiều backup. Cần thiết kế vòng đời recovery key, lưu trữ độc lập, quyền/quorum, rotation và phục hồi có kiểm chứng, tránh chuỗi phụ thuộc vô hạn không có điểm dừng rõ ràng.

### 12.2. Phân biệt tính toàn vẹn và tính bí mật

Mã hóa bản backup bảo vệ bí mật nhưng không nhất thiết phát hiện thay metadata. Một hash lưu ngay cạnh bản backup có thể bị thay cùng bản backup nếu attacker kiểm soát cả hai. Có thể dùng authenticated encryption/key wrapping có integrity, manifest được ký/niêm phong và một bản anchor hoặc kho metadata có quyền độc lập. Test cần chứng minh sửa một byte hoặc đổi key ID/version khiến restore từ chối.

## 13. Quorum, dual control và recovery escrow

Quyền khôi phục root key có ảnh hưởng lớn, vì vậy một số hệ thống dùng **dual control** (cần hai vai trò độc lập) hoặc **M-of-N quorum** (ít nhất M trong N người/thiết bị cùng tham gia). Mục tiêu là một operator bị chiếm hoặc lạm dụng không tự giải mã được key backup.

### 13.1. Dual control không phải hai nút “Approve”

Hai bản ghi phê duyệt trong cùng một tài khoản admin không tạo ra tách biệt thực sự. Hệ thống cần xác thực hai danh tính độc lập theo chính sách, chống tự phê duyệt, giới hạn thời hạn yêu cầu và ràng buộc approval với **đúng key ID, phiên bản, mục đích, môi trường, nguồn backup, đích khôi phục**.

### 13.2. Secret sharing khi phù hợp

Một cơ chế như **Shamir's Secret Sharing** có thể dùng để phân chia một bí mật phục hồi thành nhiều phần sao cho cần đủ số phần mới tái tạo được. Tuy nhiên:

- Share phải sinh bằng triển khai mật mã tin cậy và random source phù hợp; không tự chế phép tách chuỗi.
- Việc tái tạo bí mật phải diễn ra trong boundary kiểm soát; không ghép share vào clipboard/chat.
- Mỗi share có custodian và nơi cất giữ độc lập, không để mọi share trong một kho cloud/account.
- Mất quá nhiều share có thể khiến phục hồi không khả thi; quy trình thay custodian phải được thử.
- Quorum không tự hạn chế quyền **sử dụng key trong KMS**; IAM và policy runtime vẫn cần thiết.
- Nếu bí mật đã bị lộ trước khi tách share, việc chia lại không khiến bản cũ trở nên an toàn.

Không phải mọi hệ thống đều cần secret sharing. Nếu KMS/HSM có cơ chế quorum/backup được hỗ trợ và đáp ứng threat model, nên sử dụng khả năng được kiểm định đó thay vì tự triển khai một tầng chia khóa mới.

### 13.3. Break-glass có rào chắn

Khi sự cố kéo dài, có thể cần lối truy cập khẩn cấp. Break-glass phải có danh tính mạnh, phạm vi hẹp, phê duyệt/giám sát phù hợp, thời hạn rõ, audit ở nơi độc lập và review sau khi dùng. Không để một “emergency master password” cố định trong mã nguồn hoặc runbook như một đường tắt qua mọi policy.

## 14. Phân tách nhiệm vụ giữa backup, restore và decrypt

Một thiết kế kém an toàn cấp cho `backup-admin` ba quyền cùng lúc: đọc toàn bộ ciphertext, export KEK và gọi decrypt với mọi context. Khi tài khoản này bị chiếm, kẻ tấn công có thể lấy cả dữ liệu và phương tiện giải mã.

| Vai trò | Việc được làm | Việc phải bị cấm trong trạng thái thường |
| --- | --- | --- |
| Data backup worker | Sao lưu ciphertext và metadata được phép | Export key material hoặc decrypt tùy tiện |
| Key backup custodian | Quản lý blob/replica backup đã bảo vệ | Đọc dữ liệu khách hàng hoặc tự restore vào production |
| Recovery approver | Xem xét yêu cầu có scope và mục đích | Một mình dùng khóa giải mã hàng loạt |
| Recovery executor | Thực hiện thao tác qua workflow đã phê duyệt | Tự đổi approval hoặc quyền đọc audit |
| Application workload | Gọi cryptographic operation đúng mục đích | Export root/KEK, thao tác key ngoài tenant |
| Security auditor | Đọc event phục vụ kiểm tra theo vai trò | Khôi phục/giải mã dữ liệu do audit đơn thuần |
| Platform operator | Quản trị hạ tầng trong phạm vi | Mặc nhiên dùng key production để đọc dữ liệu |

Trong tổ chức nhỏ, không phải luôn có đủ người cho từng vai trò, nhưng các quyền phải được **tách logic, xác minh độc lập và giám sát** theo rủi ro. Khi một nhân sự kiêm nhiều vai, cần nêu rủi ro còn lại và biện pháp bù trừ; không giả định IAM label khác nhau đủ tạo phòng vệ.

### 14.1. Test quyền hữu hiệu

Đọc policy bằng mắt chưa đủ. Trong môi trường test, dùng identity thật của backup worker thử export/decrypt và xác nhận bị từ chối; dùng identity recovery chưa được phê duyệt thử import/restore và xác nhận không thể tạo key active. Kiểm tra role inheritance, wildcard, grant delegation, khả năng thay policy và quyền qua control plane.

## 15. Chống xóa nhầm, ransomware và thao tác rollback nguy hiểm

Backup key cũng có nguy cơ bị xóa hoặc thay đổi cùng các bản backup dữ liệu. Nếu toàn bộ hệ thống recovery nằm trong một account với quyền admin chung, ransomware hoặc credential bị chiếm có thể phá cả production lẫn DR.

Các biện pháp thiết kế có thể kết hợp:

- **Administrative isolation:** tách account/project/identity và quyền xóa của kho recovery khỏi runtime production.
- **Immutability hoặc retention lock:** áp dụng tại kho có hỗ trợ, kèm chính sách lifecycle đã review.
- **Versioning:** giữ manifest và phiên bản backup/key reference; không ghi đè bản backup tốt bằng bản lỗi.
- **Protected offline/off-site copy** khi threat model yêu cầu, với custody và kiểm chứng nguyên vẹn.
- **Deletion protection:** approval/quorum và thời gian chờ trước khi xóa key có hậu quả lớn.
- **Audit thay đổi control plane:** cảnh báo khi policy, grant, retention, alias, scheduled deletion hoặc recovery destination bị sửa.
- **Restore exercise:** thử khả năng phục hồi khi account hoặc vùng chính không truy cập được, không chỉ thử tải file trong cùng vùng.

Không thể đảm bảo bất biến chỉ bằng một bucket có versioning nếu chính principal dùng để viết còn có quyền xóa mọi phiên bản. Cần kiểm tra quyền hữu hiệu và khả năng chống xóa/corrupt của **cả data backup và key recovery**.

## 16. RPO/RTO và dependency graph của recovery

Để phục hồi dữ liệu đã mã hóa, những thành phần có thể phải sẵn sàng theo thứ tự:

```mermaid
flowchart TD
    A[Authentication và authority recovery] --> B[Approval, key metadata, trusted manifests]
    B --> C[KMS/HSM hoặc backup recovery material]
    C --> D[Key version và policy/grant phù hợp]
    D --> E[Wrapped DEK / encryption context]
    E --> F[Encrypted data backup]
    F --> G[Test decrypt + integrity + tenant isolation]
    G --> H[Đưa dịch vụ trở lại phục vụ có kiểm soát]
```

Một bảng kiểm mục tiêu nên có:

| Thành phần | RPO/RTO hoặc điều kiện | Câu hỏi |
| --- | --- | --- |
| Data backup | Điểm khôi phục theo nghiệp vụ | Tệp/bảng backup tương ứng version nào? |
| Wrapped DEK/manifest | Khớp với data backup | Có bị tách rời hoặc restore bản cũ không? |
| KEK/key versions | Giữ các version còn phụ thuộc | V6 của backup còn dùng được không? |
| Identity/IAM | Khôi phục quyền tối thiểu | Có phải tạm cấp admin toàn vùng không? |
| KMS/HSM backend | Khả dụng ở DR site theo contract | Mất vùng chính có ảnh hưởng tới key call không? |
| Audit/approval | Có bằng chứng khôi phục hợp lệ | Có kênh audit dự phòng khi vùng chính chết không? |
| Restore validation | Giải mã và integrity pass | Có sai tenant hoặc phục hồi nhầm dữ liệu không? |

**RTO thực tế** là thời gian cả chuỗi phụ thuộc trở lại hoạt động, không phải chỉ thời gian restore object storage. **RPO key metadata** không thể được chọn độc lập với RPO dữ liệu nếu tạo/rotate DEK liên tục. Có thể thiết kế checkpoint/manifest nhất quán hoặc cơ chế lưu bất biến để ghép đúng cặp.

### 16.1. “Backup cuối cùng thành công” chưa đủ

Một dashboard báo `backup_status=success` có thể chỉ xác nhận việc lưu ciphertext. Cần chỉ số **restore success**: với bản backup tương ứng, service ở DR environment có thể giải mã các đối tượng thử và kiểm tra integrity bằng key/metadata đúng, dưới policy không vượt quyền.

## 17. Rotation, rewrap và tương thích các bản backup cũ

**Key rotation** thay key được dùng cho thao tác mới theo chính sách. **Rewrap** thay cách bọc DEK bằng KEK khác mà không nhất thiết mã hóa lại toàn bộ dữ liệu gốc. **Re-encryption** giải mã dữ liệu rồi mã hóa lại với DEK/thuật toán mới; có chi phí và ranh giới riêng.

Một thiết kế có thể có:

```text
Ngày 1: Object A -> DEK A -> wrapped under KEK v1
Ngày 2: Rotate active KEK to v2
Ngày 3: Object B -> DEK B -> wrapped under KEK v2

Backup ngày 1 vẫn cần v1 để unwrap DEK A nếu chưa rewrap.
Backup ngày 3 cần v2.
```

Đừng xóa v1 ngay khi v2 được tạo nếu object/backup lịch sử vẫn phụ thuộc. Một key cũ có thể được đưa vào trạng thái **decrypt/unwrap-only** theo khả năng hệ thống, không còn dùng để bảo vệ dữ liệu mới; nhưng nếu key bị compromise thì cần kế hoạch mạnh hơn chỉ đổi trạng thái active.

### 17.1. Rewrap phải có migration journal

Nếu rewrap hàng triệu wrapped DEK, một số đối tượng sẽ hoàn tất trước khi sự cố xảy ra. Cần ghi trạng thái theo đối tượng/version, dùng thao tác idempotent, giữ bản backup an toàn và không xóa key cũ cho đến khi xác nhận mọi bản cần thiết đã chuyển hoặc không còn dữ liệu phụ thuộc. Restore test phải gồm **đối tượng chưa chuyển, đã chuyển và đang chuyển**.

### 17.2. Khi đổi thuật toán hoặc định dạng

Một backup có thể chứa ciphertext từ thuật toán hoặc metadata schema đời cũ. Recovery phải giữ decoder/format support đáng tin đủ cho vòng đời dữ liệu hoặc có kế hoạch migration. Không nên giữ một thư viện parser crypto cũ không được bảo trì trong production với quyền rộng; có thể cô lập đường migration có kiểm soát, rồi chuyển dữ liệu sang format mới.

## 18. Crypto-shredding và xung đột với yêu cầu backup

**Cryptographic erasure** có thể dùng việc phá hủy khả năng giải mã (ví dụ loại bỏ key material cần thiết) như một phần chiến lược xóa dữ liệu, khi threat model và cơ chế mã hóa hỗ trợ. Điều này xung đột tự nhiên với việc lưu backup khóa vô hạn: nếu bản sao key vẫn có thể phục hồi, dữ liệu tương ứng có thể vẫn giải mã được.

Thiết kế cần nêu rõ:

1. Khi nào key backup phải được giữ vì dữ liệu đang trong thời hạn lưu hợp lệ?
2. Khi nào có thể phá hủy key mà không vi phạm nhu cầu khôi phục hoặc nghĩa vụ khác?
3. Những bản sao offline/DR, wrapped DEK, escrow share và HSM backup nào phải được xử lý khi key hết vòng đời?
4. Có trường hợp dữ liệu chia sẻ một KEK nhưng yêu cầu xóa ở cấp tenant/tài liệu khác nhau không?
5. Có thể chứng minh tất cả đường giải mã còn lại đã bị vô hiệu trong phạm vi kiểm soát không?

Không tuyên bố “đã xóa dữ liệu” chỉ vì xóa một key alias hoặc xóa key ở một vùng trong khi key material còn hoạt động ở replica, backup hoặc escrow. Ngược lại, nếu dùng một KEK chung cho quá nhiều tenant, xóa key của một tenant có thể ảnh hưởng dữ liệu nhiều tenant khác. **Granularity của key hierarchy ảnh hưởng khả năng xóa và recovery độc lập.**

## 19. Runbook A: khôi phục sau khi mất một vùng

### 19.1. Bối cảnh

Region A chứa API và KMS/key replica đang phục vụ, còn dữ liệu backup đã được đưa sang Region B. Một sự cố khiến Region A không còn truy cập được. Mục tiêu là chuyển các tác vụ được phép sang vùng DR mà vẫn bảo đảm key material, metadata, quyền và tenant isolation.

### 19.2. Trình tự recovery có kiểm soát

1. **Kích hoạt incident/DR theo thẩm quyền:** xác định tác động, phạm vi vùng, RTO/RPO và người quyết định.
2. **Đóng băng hành động nguy hiểm:** không tự tạo một key mới cùng alias rồi giả định giải mã được dữ liệu cũ; ngăn job xóa/rotate không cần thiết trong tình trạng chưa rõ.
3. **Xác minh danh tính recovery:** sử dụng kênh identity/approval có thể hoạt động khi vùng chính mất; kiểm tra quorum và ghi bằng chứng.
4. **Chọn data backup và manifest tương ứng:** kiểm tra integrity, version, ciphertext và wrapped DEK.
5. **Kiểm tra key capability ở vùng DR:** key replica hoặc cơ chế restore được hỗ trợ có đúng key/version và chính sách sử dụng không?
6. **Cấp quyền tối thiểu cho DR workload:** không copy một role admin production sang toàn vùng; giới hạn decrypt/unwrap theo scope được duyệt.
7. **Khôi phục vào môi trường cô lập:** trước tiên test trên dữ liệu tổng hợp hoặc mẫu đã được phê duyệt; kiểm tra tenant và integrity.
8. **Đối soát state:** xác định những giao dịch/key rotations xảy ra sau backup RPO; không trình bày dữ liệu cũ là dữ liệu hiện hành nếu chưa đối soát.
9. **Promote có điều kiện:** chỉ chuyển traffic sau khi quyền, audit, health và giải mã nghiệp vụ đạt.
10. **Hậu kiểm:** đo RTO/RPO thực tế, lỗi giải mã, key version mismatch, các grant tạm đã cấp, sau đó thu hồi quyền recovery và cập nhật runbook.

### 19.3. Không được coi “có key ở vùng DR” là đã đủ

Key replica có thể tồn tại nhưng workload thiếu policy/grant hoặc encryption context không được phục hồi. Ngược lại, nếu DR role được cấp `decrypt all keys` để nhanh, recovery có thể thành công kỹ thuật nhưng phá bất biến đặc quyền tối thiểu. Cả **khả năng đọc dữ liệu hợp lệ** và **khả năng từ chối dữ liệu trái quyền** phải được thử.

## 20. Runbook B: xóa nhầm hoặc làm mất khả năng sử dụng key

### 20.1. Phân biệt xóa alias, disable, scheduled deletion và destructive deletion

Đầu tiên xác định nguyên nhân:

| Triệu chứng | Khả năng | Hành động kiểm tra |
| --- | --- | --- |
| API không tìm thấy alias | Alias bị đổi/xóa, key còn tồn tại | Tra key ID/version có thẩm quyền |
| KMS từ chối thao tác | Key bị disable, grant sai hoặc policy thay đổi | Kiểm tra state và quyền thực |
| Key đang chờ xóa | Có thể có cửa sổ khôi phục theo provider | Xác minh điều kiện và quyết định khẩn cấp |
| Key đã xóa vĩnh viễn | Không còn material tại authority | Kiểm tra backup/replication thực sự còn khả dụng |
| Import key material hết hạn | Bản import không còn dùng được | Kiểm tra restore contract và key origin |
| Wrapped DEK bị mất | Không còn đường truy cập DEK | Khôi phục manifest/DEK tương ứng |

Không dùng `create new key with same name` như giải pháp cho ciphertext cũ. Khóa mới có vật liệu khác, việc cùng alias hoặc tên không khiến nó giải mã được dữ liệu đã mã hóa với khóa cũ.

### 20.2. Các bước ứng cứu

1. Dừng tự động hóa rotation/deletion đang tạo tác động, giữ audit và xác định key ID/version.
2. Phân loại mức độ: chỉ lỗi alias/policy hay key material thực sự không còn?
3. Xác định backup sets, tenants, DEKs và dữ liệu bị ảnh hưởng.
4. Nếu nền tảng có cơ chế recover key được hỗ trợ, kích hoạt qua approval và đúng thời hạn; không tìm đường export trái chính sách.
5. Nếu dùng wrapped backup hoặc HSM recovery, thực hiện trong môi trường cô lập, kiểm tra integrity/metadata và quyền.
6. Thử giải mã bộ mẫu và kiểm tra dữ liệu thực theo quy trình bảo vệ quyền riêng tư.
7. Phục hồi quyền tối thiểu, đưa hệ thống trở lại phục vụ theo các điều kiện đã phê duyệt.
8. Kiểm tra toàn bộ automation đã tạo xóa nhầm; thêm deletion guardrails, cảnh báo, review và diễn tập.

**Giới hạn:** nếu key material đã bị xóa không thể phục hồi và không tồn tại bản backup/replica hợp lệ, có thể **không còn đường giải mã ciphertext**. Không nên hứa sẽ “khôi phục bằng brute force” hoặc bằng việc tạo một key mới. Báo cáo sự cố phải trung thực về khả năng mất dữ liệu.

## 21. Runbook C: nghi key đã bị lộ hoặc sử dụng trái phép

Khi có bằng chứng một key có thể bị lộ, bài toán không phải “lấy backup tốt nhất rồi restore”. Bản backup của **cùng key material** vẫn mang nguy cơ nếu attacker đã biết key hoặc có khả năng dùng nó.

### 21.1. Chuỗi quyết định ứng cứu

1. **Khoanh vùng:** loại khóa, scope, version, thời gian nghi lộ, hệ thống dùng key và dữ liệu phụ thuộc.
2. **Giữ bằng chứng:** KMS/HSM audit, IAM/control-plane events, service logs đã giảm dữ liệu, request correlation, các thay đổi grant.
3. **Giới hạn lạm dụng:** thu hồi principal, grant, session hoặc quyền sử dụng; cân nhắc disable/quarantine key theo hậu quả vận hành.
4. **Tách use cases:** ngăn ký mới bằng signing key bị nghi lộ; giải mã dữ liệu lịch sử có thể cần đường chuyển đổi được bảo vệ chặt.
5. **Tạo key material mới qua authority tin cậy:** thiết kế rotation/rewrap hoặc re-encrypt có kiểm soát, không tái dùng bản bị lộ.
6. **Xác định phạm vi dữ liệu có thể đã bị đọc hoặc chữ ký có thể bị giả:** việc thay key không thu hồi những gì attacker đã biết/lấy được.
7. **Thay đổi trust phía người xác minh:** với signing key, có thể cần cập nhật trust store, danh sách key hợp lệ, kiểm tra chữ ký lịch sử và cơ chế revoke.
8. **Kiểm chứng sau ứng cứu:** key cũ không còn dùng cho thao tác mới trái policy, key mới được phân quyền hẹp, dữ liệu cần thiết còn giải mã được qua đường chuyển tiếp.
9. **Hậu kiểm:** vì sao key bị lộ, backup nào có thể bị ảnh hưởng, cần rotate recovery wrapping key hay đổi thiết kế quyền không?

### 21.2. Với signing key, recovery có thể là một key khác

Mất signing key nhưng không nghi lộ khác hẳn signing key bị chiếm. Nếu chỉ mất, có thể khôi phục đúng key theo chính sách nếu cần tính liên tục và tin cậy. Nếu bị chiếm, **khôi phục để ký tiếp bằng cùng key không an toàn**; cần thay thế identity khóa, cập nhật trust, phối hợp với verifier và cân nhắc hậu quả của chữ ký giả trước đó.

### 21.3. Với encryption key, đổi key không xóa dữ liệu đã lộ

Re-encrypt dữ liệu lưu trong hệ thống giảm phụ thuộc tương lai vào key cũ, nhưng không thể khiến ciphertext hoặc plaintext mà attacker đã tải trước đó biến mất. Vì vậy, bảo mật backup còn cần kiểm soát ai có thể đọc **cả data backup lẫn key backup**, không chỉ rotation.

## 22. Key recovery khác khôi phục credential truy cập

API key và password phần lớn phục vụ **xác thực**, không phải giải mã dữ liệu lịch sử. Khi một API key bị mất hoặc nghi lộ, hành động phù hợp thường là **revoke và tạo key mới theo principal/scope**, không cố lưu plaintext của mọi API key để “recovery”.

| Loại bí mật | Khôi phục phù hợp | Điều không nên làm |
| --- | --- | --- |
| Password người dùng | Reset/khôi phục tài khoản theo quy trình xác thực | Lưu password dạng plaintext có thể lấy lại |
| API key tích hợp | Rotate/reissue, cập nhật client có kiểm soát | Gửi key cũ trong ticket/email |
| Service account token | Nhận token mới từ identity system hoặc rotate credential | Dùng một token admin chung làm fallback |
| SSH private key | Cấp keypair mới hoặc phục hồi theo trust policy đặc thù | Phục hồi key bị nghi lộ rồi tiếp tục tin không đánh giá |
| Encryption key của dữ liệu lưu lâu dài | Backup/replication/rewrap để giữ khả năng decrypt | Xóa key trước khi xử lý dữ liệu phụ thuộc |
| Signing private key | Phân biệt lost với compromised, đảm bảo trust transitions | Phục hồi khóa đã bị chiếm để ký tiếp |

Không nên trộn quy trình “quên password” của người dùng với phục hồi root key HSM. Mức thẩm quyền, số người phê duyệt, kiểm thử và khả năng hậu kiểm là hoàn toàn khác.

## 23. Case study xuyên suốt: nền tảng lưu hồ sơ đã mã hóa

### 23.1. Kiến trúc ban đầu

Hệ thống quản lý hồ sơ khám chữa bệnh giả định (dùng dữ liệu tổng hợp trong bài tập) lưu ciphertext vào object storage, metadata trong database và KEK trong KMS. Mỗi hồ sơ được mã hóa bằng DEK. Backup data sao chép sang region B, nhưng đội vận hành chưa có bài diễn tập khôi phục key. Một nhân viên có quyền `backup-admin` đồng thời có quyền `kms.decrypt` trên mọi key của các tenant và có thể đọc mọi backup.

**Vấn đề A — khả dụng:** khi vùng chính bị mất, dữ liệu ở B còn nhưng KMS key/grants có thể không còn dùng được. **Vấn đề B — bí mật:** backup-admin bị chiếm có thể kết hợp ciphertext và quyền decrypt để đọc nhiều tenant. **Vấn đề C — lifecycle:** khi rotate KEK, nhóm định xóa version cũ vì “đã có key mới”, dù backup cũ còn wrapped DEK dùng version trước.

### 23.2. Mục tiêu kiến trúc

- Mỗi tenant/object có scope khóa phù hợp, tránh một key làm lộ toàn nền tảng nếu threat model yêu cầu phân tách mạnh.
- Data backup và key recovery có boundary IAM/control plane độc lập.
- Key version, wrapped DEK, encryption context và manifest được lưu/khôi phục đúng cặp.
- Key material không được xuất plaintext cho backup worker; nếu dùng HSM/KMS managed replication phải xác nhận hỗ trợ thực.
- Recovery có phê duyệt nhiều người cho thao tác quyền cao, mỗi action có audit ở nơi không dễ bị chính operator xóa.
- DR được kiểm thử bằng giải mã dữ liệu thử và negative tests chéo tenant.
- Rotation không xóa phiên bản vẫn cần cho dữ liệu/backup lịch sử; deletion cần dependency review.

### 23.3. Thiết kế đề xuất

```mermaid
flowchart LR
    U[User với quyền theo tenant] --> API[Document API / PEP]
    API --> K[KMS/HSM KEK theo policy]
    API --> DB[(Metadata + wrapped DEK)]
    API --> OBJ[(Ciphertext)]
    DB --> BDATA[(DR metadata backup)]
    OBJ --> BDATA
    K --> BKEY[Managed key replica / recovery capability]
    BKEY --> DRK[DR key boundary]
    BDATA --> R[Isolated DR restore]
    DRK --> R
    AR[Approver quorum] --> CTRL[Recovery control plane]
    CTRL --> R
    R --> T[Decrypt + integrity + tenant tests]
    CTRL --> AUD[(Independent audit)]
    T --> AUD
```

Mấu chốt là **“có bản sao độc lập” không đồng nghĩa “có thể giải mã”**; và **“có thể giải mã” không đồng nghĩa “đúng actor được phép”**. Runbook phải kiểm chứng cả hai thuộc tính.

### 23.4. Tình huống DR tại thời điểm cụ thể

| Mốc | Sự kiện | Rủi ro |
| --- | --- | --- |
| T0 | Tài liệu A được mã hóa, wrapped DEK gắn KEK v2 | Recovery cần v2 |
| T1 | Backup `set-17` được lưu ở B | Chỉ data/ciphertext chưa đủ |
| T2 | KEK được rotate sang v3 | Không được xóa v2 khi backup còn phụ thuộc |
| T3 | Tài liệu B được mã hóa với KEK v3 | Recovery cần v3 |
| T4 | Backup `set-18` được lưu | Cần metadata của cả v2/v3 nếu phục hồi cả A và B |
| T5 | Region A không khả dụng | DR cần key capability và policy ở B |
| T6 | Operator chọn restore `set-18` | Phải kiểm tra manifest và version trước promote |
| T7 | DR test đọc A và B | Chỉ pass nếu đúng phiên bản, context và IAM |

Nếu một key đang chờ xóa hoặc đã bị báo compromised ở T6, **không** khôi phục về trạng thái active chỉ để các phép test màu xanh. Cần quyết định xử lý theo nguyên nhân, yêu cầu bảo mật và quyền được duyệt.

### 23.5. Ma trận quyết định của nhóm review

| Quyết định | Phương án đề xuất | Bằng chứng cần có |
| --- | --- | --- |
| Nơi lưu KEK | KMS/HSM có recovery capability được xác minh | Hợp đồng key type, thử DR khi mất vùng |
| Dữ liệu backup và key replica | Ranh giới quyền và tài khoản phù hợp | IAM negative tests và test mất account/vùng |
| Xử lý version cũ | Giữ khi ciphertext/backup còn phụ thuộc | Dependency inventory và restore test lịch sử |
| Recovery approval | Dual control cho khôi phục quyền cao | Test tự approve và giả mạo approval bị chặn |
| Đường giải mã trong DR | Workload identity hẹp theo tenant/scope | Positive và cross-tenant negative tests |
| Audit recovery | Sink độc lập, có integrity/retention | Test operator không xóa audit |
| Lỗi KMS tại DR | Không fallback plaintext hoặc key tùy ý | Fault injection và runbook hoãn phục vụ |

## 24. Verification: kiểm tra backup có thật sự khôi phục được hay không

Một test đơn giản như “backup blob tồn tại” chỉ kiểm tra lưu trữ. Đối với key recovery, cần ít nhất:

1. **Completeness:** dữ liệu, wrapped DEK, manifest, encryption context và key version đủ.
2. **Integrity:** ciphertext, metadata và backup không bị thay trái phép.
3. **Confidentiality:** key backup không lộ plaintext cho role sai.
4. **Availability:** mất vùng chính vẫn có đường sử dụng key được hỗ trợ.
5. **Correct authorization:** chỉ principal đúng scope mới giải mã được.
6. **Lifecycle:** old versions còn dùng được theo retention, revoked/compromised keys không được tự active.
7. **Operational readiness:** procedure, quorum, audit, RTO/RPO và rollback đã được thử.

### 24.1. Ma trận negative/positive tests

| Test ID | Tình huống | Oracle |
| --- | --- | --- |
| KEY-01 | Dữ liệu backup + correct key/version/context | Dữ liệu test giải mã và integrity hợp lệ |
| KEY-02 | Restore backup không có wrapped DEK | Không trả plaintext; báo thiếu dependency |
| KEY-03 | Dùng KEK version sai | Unwrap thất bại có kiểm soát |
| KEY-04 | Thay encryption context sang tenant B | Authenticated decryption/authorization từ chối |
| KEY-05 | Operator đơn lẻ yêu cầu restore root key | Không vượt quorum/approval policy |
| KEY-06 | Người phê duyệt tự phê duyệt lần hai | Workflow từ chối theo dual control |
| KEY-07 | Backup worker cố export key material | KMS/HSM/IAM từ chối |
| KEY-08 | Backup worker thử decrypt dữ liệu tenant khác | Từ chối tại point of use |
| KEY-09 | Sửa metadata version trong manifest | Integrity validation phát hiện hoặc restore bị từ chối |
| KEY-10 | Kho recovery có backup blob bị sửa | Kiểm tra bảo vệ phát hiện, không promote |
| KEY-11 | Mất vùng chính | DR test giải mã được mẫu theo RTO/RPO đã duyệt |
| KEY-12 | Policy/grant tại DR thiếu hoặc quá rộng | Không mở admin bypass; test IAM bắt sai lệch |
| KEY-13 | Key version cũ vẫn được backup lịch sử dùng | Restore backup cũ thành công theo retention |
| KEY-14 | Key bị compromised được yêu cầu active lại | Workflow từ chối/quarantine theo incident policy |
| KEY-15 | Token recovery đã hết hạn | Control plane từ chối; không dùng token cũ |
| KEY-16 | Service runtime thử gọi restore/export | Bị từ chối; vẫn thực hiện decrypt hợp lệ có scope |
| KEY-17 | Xóa sai alias nhưng key còn | Recovery khôi phục mapping có review, không sinh key material khác giả |
| KEY-18 | Đường phục hồi audit sink lỗi | Có bằng chứng dự phòng đã phê duyệt hoặc hoãn hành động phù hợp |
| KEY-19 | Khôi phục dữ liệu của tenant A với identity B | Không đọc/công bố plaintext A |
| KEY-20 | Kết quả restore bị đưa vào vùng phục vụ trước validation | Release gate không cho promote |
| KEY-21 | Rewrap bị dừng giữa chừng | Dữ liệu đã/chưa chuyển đều còn đọc đúng theo version |
| KEY-22 | Quy trình crypto-shredding yêu cầu xóa | Các bản key backup/replica được xử lý theo chính sách và phạm vi chứng minh |
| KEY-23 | Backup đã hỏng cùng lúc vùng chính mất | DR phát hiện lỗi trước promotion; không dùng dữ liệu không xác minh |
| KEY-24 | Người có quyền restore cố xóa audit | Bị từ chối ở audit storage/control plane |

### 24.2. Positive test cần thực hiện thật

Không thể coi hệ thống đạt chỉ vì mọi ca truy cập sai đều bị từ chối. Phải chạy ít nhất một **recovery rehearsal từ bản backup thật trong vùng cô lập**, dùng dữ liệu tổng hợp hoặc mẫu được phê duyệt, kiểm tra thuật toán/phiên bản và quyền thực. Nếu chỉ mock `decrypt() => success`, chưa kiểm chứng được khả năng restore của KMS/HSM.

### 24.3. Tách kết quả “có key” khỏi “có quyền”

Test cần kiểm chứng hai phía:

```text
Given:  DR key capability được phục hồi và đã xác minh integrity.
When:   authorized DR workload decrypts approved test object.
Then:   decrypt succeeds with matching metadata and verified plaintext.

When:   unrelated tenant workload tries same object.
Then:   authorization and/or KMS policy denies the operation.
```

Nếu DR được khôi phục dưới một tài khoản root có quyền mọi tenant, test giải mã thành công chưa chứng minh chính sách production an toàn. Cần test bằng identity đại diện cho đường thực tế sau promotion.

## 25. Khả năng quan sát và bằng chứng audit của key recovery

Recovery là một hành động có quyền cao nên cần dấu vết về **ai yêu cầu**, **ai phê duyệt**, **key/version nào**, **môi trường đích**, **lý do**, **trạng thái** và **kết quả**. Tuy nhiên, audit không bao giờ được chứa plaintext key material, wrapped blob nhạy cảm không cần thiết hoặc recovery share.

### 25.1. Schema audit minh họa

```json
{
  "schema_version": 1,
  "event_type": "key_recovery.authorization_decision",
  "event_id": "audit_evt_72",
  "occurred_at": "2026-12-03T08:00:00Z",
  "recovery_operation_ref": "recovery_op_33",
  "requested_by": "operator_ref_6",
  "executed_by": "recovery_workload_ref_2",
  "key_ref": "customer_kek_ref",
  "key_version": "v6",
  "source_backup_ref": "backup_set_17",
  "target_environment": "isolated-dr",
  "approval_policy_ref": "dual_control_policy_v3",
  "approval_result": "allowed",
  "decision_source": "recovery-control-plane",
  "outcome": "authorization_only",
  "correlation_id": "corr_901"
}
```

Đây là dữ liệu giả. Một event `authorization_decision` không chứng minh key đã được import hoặc dữ liệu đã giải mã. Cần các event riêng cho `restore_started`, `restore_persisted`, `validation_passed/failed`, `promoted`, `access_grant_changed`, `key_disabled` và `key_destroyed` với ngữ nghĩa chính xác.

### 25.2. Những chỉ số nên theo dõi

| Chỉ số | Câu hỏi cần trả lời | Điểm cần thận trọng |
| --- | --- | --- |
| Backup/replication age | Bản key backup/replica có cập nhật đúng chiến lược? | Chỉ có timestamp không chứng minh restore thành công |
| Restore rehearsal age và tỷ lệ pass | Khi nào gần nhất đã thực sự giải mã? | Test trên bản giả khác policy production có giá trị hạn chế |
| Key version coverage | Bao nhiêu key version còn ciphertext phụ thuộc? | Phải xét backup dữ liệu lịch sử |
| Metadata/data backup mismatch | Có backup set thiếu wrapped DEK/manifest? | Cần đối chiếu nhất quán |
| Recovery approval anomalies | Có yêu cầu ngoài giờ, ngoài scope hoặc không đủ quorum? | Dấu hiệu cần điều tra, không kết luận tự động |
| Unauthorized decrypt/export attempts | Workload nào thử vượt quyền? | Không log key/plaintext để điều tra |
| KMS availability/latency | DR có khả năng gọi đúng key service? | KMS sẵn sàng không đồng nghĩa grants đúng |
| Key scheduled-deletion events | Có key quan trọng sắp bị xóa? | Cần dependency check và cảnh báo sớm |
| Audit pipeline gap | Có recovery action thiếu chứng cứ? | Truy vấn log rỗng chưa chứng minh không có action |
| RTO/RPO thực đo | Recovery hoàn tất đúng cam kết? | Phải gồm dữ liệu, key, policy và validation |

### 25.3. Audit của control plane là thành phần riêng

Ngoài audit từ ứng dụng recovery, phải giám sát các thay đổi IAM/grant, key policy, alias, trạng thái disable/delete, retention lock và quyền xóa audit. Nếu một operator có thể đổi quyền restore rồi xóa log quyết định, hệ thống mất khả năng quy trách nhiệm dù các thao tác unwrap đều được ghi đầy đủ trong application log.

## 26. Rollout, change management và deletion guardrails

Thêm tính năng backup key có thể tạo rủi ro lớn nếu rollout nhầm quyền hoặc vận chuyển key material tới một vùng kém bảo vệ. Nên thực hiện theo các giai đoạn có điều kiện:

1. **Inventory và impact analysis:** liệt kê key/data dependencies, chủ sở hữu, RPO/RTO và tính năng nền tảng thực sự hỗ trợ.
2. **Thiết kế và threat model:** xác định phương án phục hồi, trust boundaries, quyền, quorum và rủi ro một vùng/tài khoản bị chiếm.
3. **Security review:** xác nhận ràng buộc không export, chính sách wrapping, nơi lưu, audit, retention và các phương án đã loại bỏ.
4. **Synthetic rehearsal:** khôi phục bộ dữ liệu thử từ backup, kiểm tra cả positive và negative authorization.
5. **Restore dry run khi mất phụ thuộc:** mô phỏng không dùng region/control plane chính, quan sát RTO/RPO.
6. **Canary và giám sát:** bật policy cho nhóm key có phạm vi giới hạn; đánh giá quyền hữu hiệu và lag.
7. **Production rollout có approval:** cập nhật phiên bản policy, chủ sở hữu, runbook, cảnh báo và điều kiện dừng.
8. **Định kỳ diễn tập:** chạy lại khi đổi KMS/HSM, key type, region, IAM, metadata schema, backup tool hoặc nhân sự key custodian.

### 26.1. Cổng chặn đối với xóa key

Trước khi cho phép xóa vĩnh viễn một key có tác động lớn, workflow nên kiểm tra:

```text
request_delete(key_ref):
    require(verified_actor_and_delete_authority())
    require(approved_change_and_required_quorum())
    dependencies = authoritative_ciphertext_dependency_inventory(key_ref)

    if dependencies.unknown_or_nonempty():
        return BLOCKED("Dependent data or metadata not resolved")
    if active_recovery_or_incident_hold(key_ref):
        return BLOCKED("Recovery or incident hold")
    if retention_or_legal_policy_requires_key(key_ref):
        return BLOCKED("Retention obligations")

    schedule_delete_with_protection_and_audit(key_ref)
    return PENDING_DELETION
```

Đây là pseudocode thiết kế, không phải một API sẵn có. Danh sách dependencies có thể chưa hoàn hảo; phải chỉ rõ điều kiện “không biết” và cách xử lý. Không lấy việc một bảng ứng dụng trả `zero rows` làm bằng chứng an toàn để phá hủy key nếu backup offline còn cần nó.

### 26.2. Rollback của recovery

Nếu restore sai dữ liệu hoặc sai policy, rollback không có nghĩa copy toàn bộ key admin từ môi trường DR sang production. Cần giữ trạng thái `isolated` cho đến khi kiểm tra xong, có thể hủy phiên recovery, revoke các grant tạm, loại bỏ plaintext được tạo trong vùng thử theo chính sách và giữ bằng chứng audit. Với thay đổi đã gây tác động bên ngoài, rollback cần đánh giá lại hậu quả thay vì giả định đảo một thao tác là đủ.

## 27. Các sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách thiết kế lại |
| --- | --- | --- |
| Chỉ backup encrypted database, không xét key | Dữ liệu còn mà không decrypt được | Backup manifest/DEK/version và recovery capability tương ứng |
| Lưu bản key plaintext trong cùng bucket dữ liệu | Một quyền đọc bucket làm lộ cả data và key | Wrapped backup/managed recovery, tách quyền và nơi lưu |
| Coi key ID hoặc alias là key material | Tạo key cùng tên không giải mã ciphertext cũ | Giữ đúng vật liệu/version và metadata bất biến |
| Backup status success = restore success | Chưa test đường giải mã | Rehearsal end-to-end trong môi trường cô lập |
| Một admin vừa export key vừa đọc mọi backup | Phá separation of duties | Dual control, quyền hẹp và audit độc lập |
| Đưa recovery share lên ticket/wiki | Tăng nguy cơ lộ và mất quorum thực | Custody riêng, hạn chế truy cập, quy trình có kiểm soát |
| Tự export key non-exportable bằng workaround | Phá boundary thiết kế và hỗ trợ nền tảng | Dùng replication/recovery do KMS/HSM hỗ trợ |
| Rotate KEK rồi xóa key cũ ngay | Backup và wrapped DEK lịch sử bị khóa | Dependency inventory, rewrap/migration, test phiên bản cũ |
| Khôi phục key đã nghi lộ rồi sử dụng tiếp | Kẻ tấn công vẫn có thể dùng bản cũ | Incident response, revoke/quarantine, cấp key mới |
| DR IAM cấp wildcard decrypt mọi tenant | Một sự cố DR lộ dữ liệu lớn | Policy theo scope, context và identity |
| Restore thiếu encryption context/AAD | Giải mã lỗi, dễ bị thúc ép bỏ xác thực | Backup metadata đầy đủ, fail secure |
| Không xét signing key hoặc trust store | Có key nhưng verifier không còn tin, hoặc tin key đã bị chiếm | Thiết kế key rollover/trust transition riêng |
| Backup key cùng account với production | Một lần chiếm account xóa cả hai | Administrative isolation, retention và bản sao phù hợp |
| Dựa vào hash bên cạnh backup không có anchor độc lập | Attacker thay cả blob và hash | Authenticated backup và integrity record được bảo vệ |
| Không đo RTO/RPO thực tế | DR tồn tại trên giấy nhưng không đạt thời gian khôi phục | Diễn tập đầy đủ toàn chuỗi dependency |
| Báo recovery hoàn tất khi key import thành công | Dữ liệu/permission/tenant có thể vẫn sai | Kiểm tra decrypt + integrity + negative authorization |
| Xóa key một vùng và coi như crypto-shredded | Replica/escrow vẫn phục hồi được | Quản lý lifecycle mọi đường giải mã, ghi giới hạn chứng minh |
| Dùng key backup cho cả staging/dev | Nhiều môi trường tăng blast radius | Tách key và quyền theo môi trường |

## 28. Bài tập thực hành: thiết kế backup/recovery cho hệ thống đa tenant

### 28.1. Tình huống

Một nền tảng SaaS mã hóa 4 triệu tài liệu của nhiều tenant. Mỗi tài liệu dùng một DEK; tất cả DEK được bọc bằng KEK tại KMS trong Region A. Object storage và database được backup sang Region B hàng đêm, nhưng không có diễn tập khôi phục key. Mỗi quý đội vận hành rotate KEK. Nhóm dự định xóa các phiên bản key cũ ngay khi key mới active để giảm chi phí. Một service account `backup-admin` có thể đọc toàn bộ data backup, gọi KMS decrypt, sửa IAM và xóa log. Các file backup metadata đôi khi không chứa wrapping key version. Một số khách hàng yêu cầu xóa dữ liệu sau thời hạn lưu; bên cạnh đó có yêu cầu RPO/RTO để bảo đảm khả năng phục vụ.

**Yêu cầu:**

1. Vẽ data-flow và trust boundaries của DEK, KEK, wrapped DEK, ciphertext, metadata, data backup, key recovery và audit.
2. Viết **tối thiểu tám security invariants** về secrecy, availability, tenant isolation, approval, integrity và lifecycle.
3. Liệt kê các phụ thuộc để khôi phục tài liệu từ `backup-set-X`; giải thích vì sao chỉ có ciphertext và KEK alias chưa đủ.
4. Phân tích ít nhất **sáu đường tấn công** liên quan `backup-admin`, CI, KMS policy, metadata, vùng DR và recovery shares.
5. So sánh managed KMS replication với wrapped key backup và HSM backup; nêu giả định nào cần xác minh từ provider.
6. Thiết kế ma trận quyền cho data backup worker, key custodian, approvers, recovery executor, application workload và auditor.
7. Đề xuất cách duy trì old key versions khi rotation, cách rewrap có journal và điều kiện xóa key an toàn.
8. Viết runbook mất Region A, runbook xóa nhầm key và runbook nghi khóa lộ. Chỉ rõ tình huống nào **không** được khôi phục key cũ về active.
9. Thiết kế **ít nhất 12 ca test**, gồm mất manifest, key version sai, context sai, restore chéo tenant, quorum giả, KMS outage, bản backup bị thay và key bị compromise.
10. Định nghĩa RPO/RTO của toàn chuỗi và cách đo bằng rehearsal, không chỉ bằng dashboard backup success.
11. Đề xuất chính sách lưu giữ key backup phục vụ data retention và crypto-shredding; nói rõ phần nào chưa chứng minh được.
12. Viết điều kiện release gate, bằng chứng audit và cách xử lý khi bước recovery không đủ điều kiện.

### 28.2. Gợi ý đối chiếu

Nhóm phải giữ khả năng truy cập **đúng key version** cho từng ciphertext, đồng thời bảo đảm runtime/backup operator không có quyền xuất hoặc giải mã toàn bộ dữ liệu. Cần inventory metadata và dependency graph trước khi xóa key cũ; nếu chưa biết backup nào phụ thuộc key thì không thể coi “xóa an toàn”. DR phải được thử với KMS/identity/policy thực tế hoặc tương đương đáng tin, bằng dữ liệu thử, đồng thời có negative test chéo tenant. Nếu key bị nghi lộ, việc restore cùng key không loại bỏ rủi ro; phải đi theo quy trình incident và thiết lập vật liệu tin cậy mới. Chính sách xóa dữ liệu và lưu backup khóa phải phù hợp: bản backup còn mở được dữ liệu thì không thể khẳng định đã hủy mọi đường giải mã.

## 29. Checklist review kiến trúc và vận hành

- [ ] Đã xác định loại key: DEK, KEK, root, signing, credential; không dùng một runbook chung cho tất cả.
- [ ] Có inventory key ID/version, purpose, scope, origin, protection, owner và data dependencies.
- [ ] Data backup lưu đủ wrapped DEK, metadata format, encryption context và manifest liên quan.
- [ ] Key recovery capability đã xác minh phù hợp key type, region, provider và chế độ non-exportable.
- [ ] Backup key không lộ plaintext ra workload, CI, ticket, log hoặc môi trường không được phép.
- [ ] Backup ciphertext và key recovery được phân tách quyền và failure domain theo threat model.
- [ ] Các quyền decrypt/unwrap/export/import/restore/delete ở IAM/KMS/HSM được review hiệu lực thật.
- [ ] Role backup thường không được tự khôi phục/decrypt mọi dữ liệu hoặc sửa audit.
- [ ] Quyền recovery có approval/quorum, xác thực identity mạnh và scope từng operation.
- [ ] Recovery share/custodian, nếu có, được bảo vệ và diễn tập với sự phân tách độc lập.
- [ ] Key version/alias policy không làm mất đường decrypt của data backup lịch sử.
- [ ] Có quy trình rewrap/re-encrypt và xác nhận trước khi xóa key cũ.
- [ ] Key đã compromised được phân loại riêng, không restore để tiếp tục tin tùy tiện.
- [ ] Signing key rollover/trust transitions được thiết kế riêng nếu hệ thống dùng chữ ký.
- [ ] Đã kiểm thử integrity của backup và metadata, chống thay manifest hoặc key version.
- [ ] Đã diễn tập mất region/account/metadata và khôi phục bằng nguồn DR thật phù hợp.
- [ ] Đã thử giải mã dữ liệu được phép và **từ chối** giải mã chéo tenant/vượt quyền.
- [ ] RPO/RTO được đo cho cả data, key, policy, approval, restore validation và traffic promotion.
- [ ] Có alert đối với key deletion, policy/grant thay đổi, backup lag, missing version và restore failure.
- [ ] Audit recovery xác thực producer, actor, approval, key/version, môi trường và kết quả; không chứa key material.
- [ ] Người restore/key custodian không thể xóa hoặc sửa audit theo quyền thông thường.
- [ ] Khi KMS/approver/metadata lỗi, hệ thống fail secure, không fallback plaintext hay superuser.
- [ ] Backup retention và key deletion phản ánh vòng đời dữ liệu cùng nghĩa vụ lưu/xóa áp dụng.
- [ ] Đã xem xét crypto-shredding đối với replica/offline/escrow, không khẳng định xóa khi key còn mở được.
- [ ] Có runbook riêng cho mất khả dụng, xóa nhầm và nghi compromise; owner và điều kiện kích hoạt rõ.
- [ ] Có release gate, kết quả rehearsal, limitations và lịch kiểm tra lại khi thay nhà cung cấp hoặc schema.

## 30. Ghi nhớ

**Backup của key chỉ có giá trị khi nó tạo ra khả năng recovery hợp lệ, có thể kiểm chứng mà không làm mất an toàn của khóa.** Một bản sao plaintext hoặc một quyền giải mã toàn cục có thể khiến backup trở thành đường tấn công nguy hiểm hơn cả hệ thống chính; ngược lại, ciphertext backup không thể cứu dữ liệu nếu mất đúng KEK/DEK, metadata, encryption context hoặc phiên bản cần thiết.

Thiết kế cần bắt đầu từ **key hierarchy, threat model, bất biến và các dependency của dữ liệu**, rồi chọn managed KMS/HSM recovery, replication, wrapped backup hoặc escrow đúng tính năng và hậu quả. Phân tách quyền backup, approve, restore và decrypt; bảo vệ integrity, audit và retention; kiểm thử mất vùng và khôi phục thật trong môi trường cô lập, bao gồm cả đường được phép và đường chéo tenant bị từ chối. Khi khóa bị nghi lộ, phục hồi bản cũ không phải giải pháp thay thế việc thu hồi và thiết lập tin cậy mới. Khi dữ liệu phải bị xóa, còn key backup phục hồi được cũng có thể là một giới hạn của tuyên bố đã xóa.

Kết quả cuối cùng cần chứng minh **dữ liệu hợp lệ có thể được khôi phục đúng thời hạn bởi đúng chủ thể, trong khi một người hoặc workload bị chiếm không thể biến kho recovery thành quyền giải mã mọi dữ liệu**. Đây là điểm giao của khả dụng, đặc quyền tối thiểu, phòng vệ chiều sâu và mặc định an toàn trong quản lý secrets.
