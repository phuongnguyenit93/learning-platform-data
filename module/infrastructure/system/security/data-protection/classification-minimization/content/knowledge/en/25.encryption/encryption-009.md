# Key rotation: Xoay vòng khóa mã hóa an toàn theo vòng đời dữ liệu

Một nền tảng đặt lịch lưu hồ sơ khách hàng trong PostgreSQL, tệp đính kèm trên object storage, bản sao lưu dài hạn và dữ liệu dẫn xuất trong hệ thống tìm kiếm. Các tài sản nhạy cảm được mã hóa bằng khóa do dịch vụ quản lý khóa cung cấp. Sau một đợt rà soát, nhóm bảo mật yêu cầu thay khóa. Kỹ sư lập tức tạo khóa mới và chuyển alias `booking-current-key` sang khóa đó, rồi báo cáo: “Đã rotate toàn bộ dữ liệu”.

Tuyên bố này có thể sai: **alias chỉ ảnh hưởng cách hệ thống chọn khóa cho một số thao tác mới**, còn ciphertext, data keys, envelope metadata và backup cũ có thể vẫn phụ thuộc khóa trước. Nếu khóa cũ bị vô hiệu hóa quá sớm, hệ thống có thể không giải mã được dữ liệu; nếu khóa cũ bị lộ, việc đổi alias không tự làm các bản ciphertext đã bị sao chép trở nên an toàn. Đó là lý do **key rotation phải được thiết kế như một quá trình thay đổi mật mã có kiểm chứng**, không phải một nút bấm đổi tên.

**Key rotation** là hoạt động đưa khóa hoặc **phiên bản vật liệu khóa** mới vào sử dụng, chuyển những hoạt động phù hợp sang khóa mới, quản lý việc truy cập dữ liệu hoặc chữ ký được tạo bằng khóa cũ và cuối cùng **giới hạn, ngừng dùng hoặc hủy khóa cũ khi đã thỏa các điều kiện an toàn**. Mức độ di chuyển ciphertext phụ thuộc loại khóa, kiến trúc mã hóa, yêu cầu bảo mật và tình trạng nghi ngờ bị lộ khóa.

Bài thuộc chương **Encryption** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào phân loại dữ liệu, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu cùng việc bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Key rotation là một lớp trong chiến lược đó: nó **bảo vệ vật liệu mật mã** nhưng không thay thế giới hạn xử lý hoặc xóa dữ liệu quá hạn.

Sau bài học, người học có thể:

- Phân biệt **key rotation, key replacement, rewrapping, data re-encryption, revocation, key destruction** và secret/certificate rotation.
- Giải thích vòng đời **DEK–KEK, envelope encryption, key ID/version, KMS/HSM**, crypto period và các phụ thuộc cần giữ để giải mã.
- Thiết kế lịch xoay vòng theo rủi ro, mục đích, phân loại, volume, nguồn khóa, khả năng khôi phục và tình huống nghi ngờ lộ khóa.
- Triển khai chiến lược **new writes dùng khóa mới, reads dùng key reference đúng, chuyển ciphertext theo batch, đối soát và retire an toàn**.
- Nhận biết vì sao **rotation không mặc định mã hóa lại dữ liệu cũ** và không thể khắc phục hoàn toàn một bản ciphertext đã bị kẻ tấn công sao chép cùng vật liệu giải mã.
- Quản lý khóa trên database, object storage, queue, export, vendor, logs, backup, AI/RAG và test.
- Xây policy YAML, metadata schema, pseudocode, sơ đồ Mermaid, runbook, negative tests và KPI để chứng minh thay đổi an toàn.

> **Giới hạn:** Ví dụ chỉ minh họa kiến trúc; hành vi rotation phụ thuộc cụ thể sản phẩm KMS, chế độ khóa, thuật toán, region và phiên bản SDK. Không tự suy ra tần suất xoay vòng bắt buộc hoặc hạn pháp lý chung. Với mã hóa thật, ưu tiên thư viện và KMS được thẩm định, không tự triển khai nguyên thủy mật mã chỉ từ pseudocode trong bài.

## 1. Vì sao phải xoay vòng khóa?

Một khóa mật mã có thể được sử dụng cho nhiều thao tác qua thời gian. Nếu không có vòng đời và quy trình kiểm soát, khóa có thể:

- Tiếp tục được dùng quá lâu, tăng phạm vi dữ liệu ảnh hưởng nếu bị lộ.
- Bị chia sẻ giữa quá nhiều workload hoặc môi trường.
- Nằm trong script, file cấu hình, log, CI artifact hoặc bản sao lưu.
- Được cấp quyền sử dụng cho người đã chuyển nhóm hoặc rời tổ chức.
- Không còn phù hợp với chính sách, thuật toán hoặc phân cấp quản lý hiện tại.
- Bị nghi ngờ lộ qua hệ thống, credential, tài khoản dịch vụ hoặc quyền KMS.
- Không được thay thế đúng khi đổi vendor, tenant, region hoặc kiến trúc.

**Mục tiêu rotation không phải “luôn mã hóa lại mọi byte mỗi tháng”**, mà là quản lý tuổi và phạm vi sử dụng khóa, giảm rủi ro tiếp diễn, giữ khả năng truy cập dữ liệu hợp lệ và có phương án ứng phó khi vật liệu khóa hoặc quyền sử dụng bị xâm phạm.

### 1.1. Không nên dùng rotation để biện minh cho dữ liệu thừa

Nếu một dataset chứa email đã hết mục đích, việc đổi từ KEK phiên bản A sang B **không làm việc lưu email trở nên cần thiết**. Thứ tự tư duy đúng:

1. Dữ liệu này có còn mục đích hoặc nghĩa vụ giữ hợp lệ không?
2. Nếu còn giữ, có thể giảm field, precision, số bản sao và người nhận không?
3. Những tài sản còn lại cần mã hóa và quyền quản lý khóa ở mức nào?
4. Key rotation nào phù hợp cho các tài sản phải tiếp tục bảo vệ?
5. Khi dữ liệu hết vòng đời, xóa/giảm dữ liệu cùng bản sao và quản lý khóa đúng thiết kế.

Mã hóa và rotation là kiểm soát **bảo mật dữ liệu tồn tại**, không thay cho collection/storage/processing minimization.

## 2. Các khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Cryptographic key** | Vật liệu khóa dùng cho thao tác mật mã cụ thể | AES encryption key, signing private key |
| **Key reference / key ID** | Định danh/đường dẫn tới khóa, không nhất thiết là chính khóa | `kms/booking/kek-v3` |
| **Key version** | Phiên bản vật liệu hoặc khóa theo cơ chế quản lý | `version=3` |
| **Key rotation** | Chuyển sang khóa/vật liệu mới và quản lý phiên bản cũ | V3 dùng cho encrypt mới |
| **Key replacement** | Thay khóa/định danh bằng khóa khác | Cấp tài nguyên KMS mới, chuyển consumers |
| **Rewrap (rewrapping)** | Giải bọc DEK cũ và bọc lại bằng KEK khác | Giữ ciphertext dữ liệu, đổi wrapped DEK |
| **Re-encryption** | Giải mã dữ liệu rồi mã hóa lại theo khóa/chế độ mới | Đổi DEK và tạo ciphertext mới |
| **Revocation/disable** | Chặn một số hoặc mọi thao tác dùng khóa | Chặn encrypt mới; sau đó có thể chặn decrypt |
| **Key destruction** | Hủy vật liệu khóa theo quy trình | Không còn khả năng giải mã các bản chỉ phụ thuộc khóa đó |
| **Key escrow/backup** | Bảo vệ bản sao khóa phục vụ nhu cầu được duyệt | Key backup trong quy trình DR |
| **Crypto period** | Khoảng thời gian khóa được cho phép sử dụng vào thao tác nhất định | Thời gian dùng để tạo ciphertext mới |
| **Retention** | Điều kiện/thời hạn giữ dữ liệu | Giữ hồ sơ vì mục đích còn hiệu lực |
| **Secret rotation** | Thay credential/token/password khác | Đổi API key hoặc DB password |

**Quan trọng:** Việc ngừng dùng khóa để **mã hóa dữ liệu mới** không giống ngừng dùng để **giải mã dữ liệu cũ**. Một khóa có thể không còn được dùng cho encrypt nhưng vẫn phải được bảo vệ và dùng hạn chế cho decrypt cho đến khi dữ liệu phụ thuộc đã chuyển hoặc hết mục đích.

### 2.1. Khóa mã hóa không đồng nhất với password hoặc token

Đổi password của tài khoản KMS không nhất thiết làm thay vật liệu mã hóa. Đổi access token cấp quyền gọi KMS cũng không đổi KEK. Ngược lại, tạo KEK mới không có nghĩa quyền truy cập của một principal đã bị thu hồi. Cần quản lý **hai vòng đời độc lập nhưng liên quan**: quyền sử dụng khóa và vật liệu khóa.

## 3. Kiến trúc khóa: DEK, KEK và envelope encryption

**Data Encryption Key (DEK)** là khóa dùng trực tiếp để mã hóa nội dung dữ liệu. **Key Encryption Key (KEK)** là khóa dùng để mã hóa/bọc DEK. Với **envelope encryption**, dữ liệu được mã hóa bằng DEK; DEK được bảo vệ bởi KEK hoặc hệ thống quản lý khóa.

~~~mermaid
flowchart TD
    A["Ứng dụng đã xác thực"] --> B["Sinh DEK bằng cơ chế đáng tin"]
    B --> C["Mã hóa dữ liệu bằng AEAD"]
    C --> D["Ciphertext + nonce + auth tag"]
    B --> E["Bọc DEK bởi KEK trong KMS/HSM"]
    E --> F["Wrapped DEK + KEK reference/version"]
    D --> G["Encrypted envelope theo asset"]
    F --> G
    G --> H["Lưu object/database trong scope"]
~~~

### 3.1. Vì sao phân cấp khóa?

Không nên dùng một khóa bí mật tĩnh nằm trong environment variable để mã hóa trực tiếp mọi record trong mọi môi trường. Một kiến trúc phân cấp có thể giúp:

- Tách quản lý KEK khỏi hệ thống lưu dữ liệu.
- Hạn chế vật liệu khóa đi qua application.
- Xoay vòng KEK mà không cần mã hóa lại toàn bộ nội dung nếu có cơ chế rewrap phù hợp.
- Phân quyền theo tenant, purpose, data class hoặc workload.
- Giới hạn phạm vi dữ liệu bị ảnh hưởng khi một DEK cụ thể gặp sự cố.
- Theo dõi key usage, version, rotation và điều kiện retirement.

**Phân cấp có cái giá riêng:** tăng metadata, API calls, điều phối, phụ thuộc KMS và yêu cầu backup/khôi phục. Không phải mọi ứng dụng cần tự sinh DEK cho từng record; các mức **per-object, per-file, per-tenant, per-dataset, per-time-window** phải được đánh giá theo rủi ro và chi phí.

### 3.2. DEK và KEK có thể có nhiều lớp

Một hệ thống có thể dùng:

~~~text
Root/Platform key (HSM/KMS-managed)
    └── Tenant/domain KEK
          ├── DEK for object A
          ├── DEK for object B
          └── DEK for database segment
                └── ciphertext blocks
~~~

Tên gọi và số lớp không cố định. Điều quan trọng là biết **mỗi khóa bảo vệ những asset nào**, key scope, nguồn quản lý, quyền và vòng đời. Một KEK chung cho mọi tenant có blast radius khác một cấu trúc KEK theo tenant, nhưng phân tách quá nhỏ cũng tăng chi phí và độ phức tạp.

### 3.3. Envelope metadata cần giữ

Một envelope có thể chứa:

| Trường | Công dụng | Lưu ý |
|---|---|---|
| `encryption_schema_version` | Chọn decoder và định dạng | Không tự đoán khi thiếu |
| `algorithm_suite` | Xác định thuật toán/chế độ đã dùng | Chính sách phải giới hạn suite được phép |
| `kek_ref` | Biết khóa/vùng có thể un-wrap DEK | Reference không phải bản thân secret |
| `kek_version` | Xác định phiên bản vật liệu khi cần | Semantics phụ thuộc KMS |
| `wrapped_dek` | DEK đã được bọc | Không coi là text vô hại vì có thể bị kết hợp để tấn công |
| `nonce` hoặc `iv` | Giá trị cần cho chế độ mã hóa | Tính duy nhất/phạm vi phụ thuộc thuật toán |
| `ciphertext` và `auth_tag` | Nội dung và kiểm tra tính xác thực | Không bỏ qua verify authentication |
| `aad_context` / reference | Ràng buộc context được xác thực | Cần tái tạo đúng khi giải mã |
| `asset_id/source_version` | Lineage và kiểm soát dữ liệu | Có thể là metadata nhạy cảm |
| `classification/purpose_ref` | Hỗ trợ chọn policy truy cập | Không được tin metadata do client tùy ý sửa |

Một bản encrypted blob thiếu metadata để chọn khóa **có thể không thể giải mã** dù vật liệu khóa vẫn tồn tại.

## 4. Rotation khác rewrap và re-encryption ở điểm nào?

Đây là phân biệt quan trọng nhất của bài.

### 4.1. Chỉ đổi khóa dùng cho ghi mới

Ví dụ service bắt đầu mã hóa record mới bằng KEK V2. Record cũ vẫn có wrapped DEK bảo vệ bởi KEK V1. Đó có thể là một bước rotation hợp lệ, nhưng **dữ liệu cũ chưa chuyển**.

### 4.2. Rewrap DEK

Khi có quyền truy cập an toàn, hệ thống có thể lấy DEK đã bọc bởi KEK V1, dùng dịch vụ hoặc quá trình đáng tin để bọc lại bằng KEK V2 và thay `wrapped_dek`/reference tương ứng.

- **Dữ liệu ciphertext không đổi** nếu DEK không đổi.
- Chi phí chuyển đổi có thể nhỏ hơn re-encrypt toàn bộ blob.
- Metadata và sự nhất quán giữa wrapped DEK với ciphertext phải được bảo vệ.
- Có thể dùng chức năng re-encrypt/rewrap native của KMS nếu sản phẩm hỗ trợ; không giả định mọi KMS có cùng API.
- Nếu KEK V1 bị lộ và kẻ tấn công đã có wrapped DEK cũ cùng khả năng giải bọc, **rewrap không thu hồi những bản DEK/ciphertext đã bị sao chép**.

### 4.3. Re-encrypt dữ liệu bằng DEK mới

Trong trường hợp muốn thay chính DEK hoặc thuật toán, cần giải mã nội dung bằng khóa hợp lệ rồi mã hóa lại bằng DEK mới, thường tạo nonce/IV và authentication tag mới.

- Có thể tốn I/O/CPU và tạo bản ciphertext tạm.
- Cần bảo vệ plaintext tại ranh giới xử lý.
- Phải quản lý concurrency, version, atomic swap và rollback đúng điều kiện.
- Cần xem lại backup, snapshots, replicas và bản đã export.
- Nếu khóa cũ đã bị lộ và kẻ tấn công đã lấy ciphertext cũ, **re-encrypt hiện tại không làm họ mất khả năng đọc bản đã lấy**.

### 4.4. Bảng chọn chiến lược

| Tình huống | Hướng phù hợp để đánh giá | Điều không được khẳng định |
|---|---|---|
| Rotation định kỳ của KEK | Tạo vật liệu/phiên bản mới; rewrap theo mô hình và KMS | Mọi ciphertext đã được mã hóa lại |
| Thay KEK quản lý bởi vendor khác | Rewrap/decrypt–encrypt với luồng chuyển kiểm soát | Có thể đổi alias là xong |
| Đổi DEK hoặc suite mã hóa | Re-encrypt dữ liệu có kiểm soát | Chỉ sửa `key_version` |
| Nghi ngờ lộ KEK | Thu hồi quyền, điều tra, cô lập, quyết định rewrap/re-encrypt theo bằng chứng | Rewrap luôn khắc phục hoàn toàn |
| Nghi ngờ lộ DEK | Giới hạn dữ liệu phụ thuộc, thay DEK và re-encrypt khi cần | Đổi KEK đủ bảo vệ ciphertext cũ |
| Chỉ muốn thay API credential của KMS | Secret/identity rotation, quyền và audit | Đã rotate vật liệu mã hóa |
| Hết vòng đời dữ liệu | Xóa/giảm dữ liệu, bản sao theo retention và policy | Key rotation thay được deletion |
| Mục tiêu cryptographic erasure | Đánh giá hủy khóa riêng theo blast radius, backup và nghĩa vụ | Xóa alias có nghĩa khóa bị hủy |

## 5. KMS và HSM đóng vai trò gì?

**Key Management Service (KMS)** cung cấp cơ chế quản lý khóa, policy, cryptographic operations, logs và vòng đời theo sản phẩm. **Hardware Security Module (HSM)** có thể cung cấp ranh giới bảo vệ vật liệu khóa và thao tác mật mã, tùy cấu hình/chứng nhận. Hai khái niệm liên quan nhưng không đồng nhất.

Lợi ích khi dùng dịch vụ quản lý khóa đáng tin:

- Sinh và bảo vệ vật liệu khóa theo khả năng được cung cấp.
- Giới hạn principal có thể encrypt, decrypt, rewrap, disable, schedule deletion.
- Cung cấp audit sự kiện sử dụng khóa phù hợp.
- Quản lý rotation hoặc key version theo cơ chế sản phẩm.
- Hỗ trợ phân chia quyền và giảm nhu cầu lưu KEK dạng plaintext trong ứng dụng.

### 5.1. Đừng tự suy đoán về automatic rotation

Một số dịch vụ có thể xoay **backing key material** cho một logical key và vẫn hỗ trợ giải mã ciphertext cũ; một số yêu cầu tạo key resource mới, đổi alias và tự di chuyển dữ liệu. Có sản phẩm chỉ xoay các loại khóa/chế độ nhất định.

Vì vậy, trước khi bật automatic rotation cần xác nhận bằng tài liệu và thử nghiệm:

1. Rotated là **vật liệu nội bộ, key resource, alias hay credential**?
2. Ciphertext cũ có tự đổi không?
3. Decrypt cũ hoạt động dựa trên version metadata nào?
4. Có giới hạn loại khóa, region, thuật toán hoặc nguồn key material?
5. KMS có giữ phiên bản khóa cũ để giải mã không?
6. Có chức năng rewrap/re-encrypt không và quyền nào cần?
7. Nếu disable/delete logical key, dữ liệu cũ ảnh hưởng ra sao?
8. Backup/restore/cross-region replication có dùng key reference nào?

**Automatic rotation không chứng minh rằng mọi object và backup cũ đã được re-encrypt.**

### 5.2. KMS không thay thế data authorization

Một service có quyền gọi KMS `Decrypt` vẫn phải bị giới hạn **actor, purpose, data asset, tenant, field, operation và recipient**. Nếu một workload có thể lấy ciphertext của tenant khác và được KMS cho decrypt, chỉ IAM cấp quyền dùng khóa có thể chưa đủ.

Cần kiểm soát ở API, repository, object permissions và encryption context/AAD theo thiết kế.

## 6. Phân loại dữ liệu và quyết định rotation

Thời gian sử dụng khóa cần dựa trên rủi ro và điều kiện thực tế, không chỉ nhãn.

| Yếu tố | Ảnh hưởng đến rotation |
|---|---|
| Classification: CONFIDENTIAL/SECRET | Cần đánh giá mức bảo vệ, quyền và tác động khi lộ khóa |
| Data category | Credentials, contact, health/financial hoặc free text có rủi ro riêng |
| Volume và tập dữ liệu phụ thuộc | Một KEK bảo vệ bao nhiêu đối tượng |
| Access patterns | Tần suất decrypt, principal, location, purpose |
| Tuổi và nguồn vật liệu khóa | Có import bên ngoài, key version, mức bảo vệ phần cứng |
| Retention | Dữ liệu còn tồn lâu hay sẽ sớm được disposal hợp lệ |
| Crypto suite | Thuật toán/chế độ có còn phù hợp với policy không |
| Business availability | Tác động nếu khóa bị disable nhầm |
| Dữ liệu đã chia sẻ | Vendor/backup/offline copies có nằm trong miền kiểm soát không |
| Threat/incident | Có dấu hiệu lộ key, credential hoặc export trái phép không |

**Không có công thức “SECRET xoay sau N ngày, INTERNAL sau M ngày” áp dụng cho mọi tổ chức.** Lịch phải được phê duyệt theo hệ thống, mô hình đe dọa, yêu cầu hợp đồng/tiêu chuẩn áp dụng và khả năng kiểm thử.

### 6.1. Rotation giới hạn phạm vi ảnh hưởng

Ví dụ mỗi tenant có KEK riêng: lộ quyền của một tenant có thể được khoanh vùng dễ hơn so với dùng một key cho toàn bộ hệ thống, **nếu** chính sách truy cập, đường đi dữ liệu và bản sao cũng được phân tách. Chỉ chia khóa thành nhiều key ID mà vẫn dùng cùng quyền `decrypt_all` có thể không giảm blast radius như mong đợi.

## 7. Trigger: khi nào cần xoay vòng?

### 7.1. Theo kế hoạch

- Đến hạn theo cryptoperiod/policy đã phê duyệt.
- Chuyển cấu trúc khóa hoặc KMS provider.
- Chuyển thuật toán/suite hoặc thay chính sách quản lý khóa.
- Thay đổi quan hệ tenant, vendor, vùng xử lý hoặc phân cấp dữ liệu.
- Dọn dẹp khóa lịch sử, giảm quyền dùng khóa lâu ngày.
- Yêu cầu review từ audit hoặc tiêu chuẩn có hiệu lực.

### 7.2. Theo sự kiện bất thường

- Nghi ngờ hoặc xác nhận lộ vật liệu khóa.
- Truy cập KMS trái quyền hoặc khả năng KMS credential bị đánh cắp.
- Lộ backup, config, memory dump hoặc CI artifact có chứa key.
- Principal có quyền cao bị xâm phạm.
- Có lỗ hổng ảnh hưởng cryptographic implementation.
- Nhân sự/đối tác rời phạm vi được trao quyền và không thể khẳng định key material chưa bị sao chép.

**Không gộp rotation định kỳ và incident response thành cùng một runbook.** Khi nghi ngờ compromise, cần khoanh vùng, bảo toàn bằng chứng, thu hồi quyền, đánh giá ciphertext/copy đã bị truy cập và lựa chọn cách thay khóa; việc chỉ chạy lịch rotation bình thường có thể không đủ.

## 8. Vòng đời khóa: trạng thái và quyền thao tác

Một state model có thể gồm:

| State | Mục đích | Encrypt mới | Decrypt cũ | Điều kiện chuyển |
|---|---|---|---|---|
| **PLANNED** | Chuẩn bị cấp khóa | Không | Không | Owner, scope, approvals |
| **GENERATED** | Vật liệu khóa được tạo an toàn | Chưa | Có thể chưa | Validate policy/IAM và audit |
| **ACTIVE** | Dùng cho thao tác mới | Có | Có | Được phê duyệt và vận hành |
| **DECRYPT_ONLY** | Ngừng tạo ciphertext mới | Không | Có trong phạm vi còn cần | Ghi mới đã chuyển |
| **MIGRATING** | Chuyển wrapped DEK/ciphertext phụ thuộc | Theo policy | Có giới hạn | Batching, verification |
| **RETIRED** | Không còn được dùng cho công việc mới | Không | Không hoặc chỉ recovery được phê duyệt | Không còn phụ thuộc đã kiểm chứng |
| **DISABLED** | Chặn các thao tác theo khả năng KMS | Không | Không | Đánh giá tác động/rollback |
| **PENDING_DESTRUCTION** | Chờ hủy có kiểm soát | Không | Không | Approvals, hold/dependencies |
| **DESTROYED** | Vật liệu không còn khả dụng | Không | Không | Không thể rollback bằng alias |

Đây là **mô hình quản trị**, không phải toàn bộ trạng thái API của mọi KMS. Một sản phẩm có thể không hỗ trợ `DECRYPT_ONLY` ở mức key policy riêng; phải thực thi bằng quyền ứng dụng, key selection và các ràng buộc có thể kiểm chứng.

### 8.1. Không disable/delete chỉ vì khóa “cũ”

Một khóa không còn dùng để encrypt mới vẫn có thể cần thiết để:

- Giải mã ciphertext cũ chưa di chuyển.
- Khôi phục snapshot đang có nghĩa vụ giữ.
- Đọc file export hợp lệ hoặc bản dẫn xuất có liên quan.
- Verify chữ ký/token còn hiệu lực (đối với signing keys).
- Hỗ trợ điều tra hoặc recovery có thẩm quyền.

Mốc kết thúc **crypto period cho thao tác tạo mới** khác với mốc **hết mọi phụ thuộc và có thể hủy khóa**.

## 9. Inventory và dependency graph trước khi rotate

Không thể lập kế hoạch rotation an toàn nếu không biết khóa đang bảo vệ dữ liệu nào.

### 9.1. Key inventory tối thiểu

| Metadata | Ví dụ |
|---|---|
| `key_ref` | `kms/booking/tenant-kek-v2` |
| `owner` | Booking security owner |
| `key_type` | Symmetric KEK / signing key |
| `protection_boundary` | KMS logical key / HSM scope |
| `purpose` | Wrap DEKs cho booking attachments |
| `classifications` | CONFIDENTIAL, theo data catalog |
| `tenants/regions` | Tenant tập hợp đã phê duyệt, vùng lưu cụ thể |
| `crypto_suite` | Thuật toán/suite theo policy |
| `effective_policy_version` | Key policy và IAM version |
| `status/next_review` | ACTIVE, kỳ review |
| `allowed_principals` | Workload và admin đã xác minh |
| `dependent_asset_count` | Số envelope/objects theo metadata |
| `backup_dependencies` | Backup nào dùng key |
| `rotation_runbook_ref` | Quy trình, kiểm thử và rollback |
| `hold/retention_context` | Nghĩa vụ ảnh hưởng đến destruction |

### 9.2. Bản đồ dữ liệu phụ thuộc khóa

~~~mermaid
flowchart TD
    A["KMS/KEK v1"] --> B["Wrapped DEK v1: DB fields"]
    A --> C["Wrapped DEK v1: attachments"]
    A --> D["Snapshot/backup manifests"]
    B --> E["Primary DB + replicas"]
    C --> F["Object versions + CDN/cache"]
    B --> G["ETL/export đã được duyệt"]
    C --> H["Search/OCR/chunks"]
    G --> I["Vendor/recipient"]
    E --> J["Rotation inventory"]
    F --> J
    D --> J
    H --> J
    I --> J
~~~

Một nguồn không nằm trong sơ đồ không có nghĩa không có bản sao. Khi không xác minh đủ dependency, phải ghi **coverage gap** và hạn chế quyết định hủy khóa, không đánh dấu mọi asset đã chuyển.

### 9.3. Tối thiểu hóa cả inventory

Metadata key và asset ID có thể tiết lộ tenant, quan hệ khách hàng hoặc kiến trúc bảo mật. Không cần dump ciphertext/PII vào spreadsheet để quản lý rotation. Ưu tiên **key reference, asset reference, version, counts và phạm vi** với quyền và retention riêng.

## 10. Mẫu kiến trúc: read-old / write-new

Một migration thường dùng mô hình:

1. Tạo và xác minh khóa/phiên bản mới.
2. Cấu hình **encrypt mới** luôn chọn khóa mới.
3. **Decrypt** đọc envelope metadata để chọn đúng khóa/phiên bản đang bảo vệ từng record.
4. Chuyển dữ liệu cũ bằng rewrap hoặc re-encrypt phù hợp.
5. Kiểm chứng bản đã chuyển, ghi provenance và kết quả.
6. Chỉ ngừng decrypt bằng khóa cũ khi phụ thuộc đã được xử lý đúng phạm vi.

~~~mermaid
flowchart TD
    A["Key inventory + risk/purpose review"] --> B["Provision KEK v2, verify IAM/KMS"]
    B --> C["Deploy dual-read theo metadata"]
    C --> D["Switch encrypt mới sang v2"]
    D --> E["Batch rewrap/re-encrypt dữ liệu v1"]
    E --> F["Verify integrity, version, counts, access"]
    F --> G{"Còn object phụ thuộc v1?"}
    G -- "Có hoặc chưa rõ" --> H["Giữ quyền decrypt v1 hạn chế; reconcile"]
    H --> E
    G -- "Không, đã kiểm chứng" --> I["Review backup/vendor/holds"]
    I --> J{"Đủ điều kiện retire/hủy?"}
    J -- "Chưa" --> K["RETAIN_RESTRICTED + review"]
    J -- "Đủ" --> L["Retire/disable theo runbook"]
    L --> M["Monitor, audit, verify recovery plan"]
~~~

**Chú ý:** khả năng đọc cả V1/V2 là **hỗ trợ chuyển tiếp có giới hạn**, không có nghĩa cấp mọi workload quyền decrypt cả hai khóa vĩnh viễn.

## 11. Chuẩn bị trước thay đổi production

Một preflight kỹ thuật cần xác nhận:

- **Purpose và assets:** dữ liệu thật sự còn cần giữ và bảo vệ, không giữ thừa chỉ vì rotation.
- **Current key status:** khóa cũ còn hoạt động, quyền và usage có thể kiểm tra.
- **Algorithms và compatibility:** phiên bản thư viện, KMS, cipher mode và metadata.
- **Kế hoạch migration:** rewrap hay re-encrypt, units, batch, checkpoint.
- **KMS limits:** quota, latency, cost và cơ chế retry/backoff.
- **Object versions:** cập nhật metadata có cần tạo phiên bản object mới không.
- **Concurrency:** record đang được người dùng cập nhật có thể bị ghi đè không.
- **Key version semantics:** alias thay đổi và old reference có được giải mã không.
- **Backup/DR:** còn khôi phục được những snapshot bắt buộc không.
- **Recipient:** vendor có key dependency và hợp đồng riêng không.
- **Identity/permissions:** principal nào được encrypt/decrypt/rewrap/admin.
- **Monitoring:** tỷ lệ lỗi, số object còn V1, read latency, checksum/AEAD verification.
- **Fallback:** cách dừng migration, duy trì đọc mà không hạ policy.
- **Approvals:** data owner, key owner, security và người vận hành được ủy quyền.

Không đưa key material vào chat, ticket, commit, log hoặc file CSV để “kiểm tra trước”. Dùng KMS audit và dữ liệu giả lập.

## 12. Thuật toán, nonce và authentication khi rotation

**Key rotation không cứu được một triển khai mật mã sai.** Cần dùng cơ chế mã hóa xác thực (**Authenticated Encryption with Associated Data – AEAD**) thích hợp thay vì các chế độ không xác thực nếu hệ thống cho phép.

### 12.1. Nonce/IV phải theo đúng yêu cầu của suite

Với AES-GCM, **không được dùng lại nonce với cùng một khóa**. Lặp nonce trong cùng key có thể gây hậu quả nghiêm trọng về bí mật và tính toàn vẹn. Cơ chế tạo nonce/IV và độ dài phải tuân theo hướng dẫn của thư viện/suite được chọn.

Khi **re-encrypt bằng DEK mới**, tạo nonce mới theo thuật toán. Khi **rewrap** mà giữ DEK và ciphertext không đổi, không tự chỉnh nonce/ciphertext chỉ để đánh dấu đã rotation.

### 12.2. AAD và encryption context

AAD có thể xác thực những trường không cần mã hóa như **tenant, object ID, schema/purpose hoặc version**, giúp ràng buộc ciphertext với bối cảnh đã chọn.

Một ví dụ khái niệm:

~~~text
AAD = canonical_encode(
    tenant_id,
    immutable_asset_id,
    encryption_schema_version,
    approved_context_version
)
~~~

Nếu các trường này thay đổi hoặc mã hóa không nhất quán, decrypt có thể thất bại. Không nên dùng dữ liệu thay đổi thường xuyên làm AAD mà không thiết kế migration/version tương ứng. Encryption context của KMS có thể có semantics riêng; phải đối chiếu với sản phẩm.

### 12.3. Metadata không phải nguồn quyền duy nhất

Nếu client gửi `classification=PUBLIC` hoặc `tenant_id=B` trong envelope, backend không được tự tin vào đó. Quyền phải được xác minh từ identity, catalog và nguồn thông tin đáng tin. AAD bảo vệ một context đã gắn với ciphertext nhưng **không tự chứng minh business authorization**.

## 13. Chính sách YAML: vòng đời và rotation scope

YAML sau là **schema minh họa** cho bài học, không phải cấu hình của một sản phẩm KMS cụ thể. Giá trị ID và điều kiện phải được thay bằng thông tin có thẩm quyền khi áp dụng.

~~~yaml
policy_id: BOOKING_ENCRYPTION_ROTATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-key-owner
policy_state: APPROVED_EXAMPLE

key_group:
  id: booking-attachments-kek
  purpose: WRAP_DATA_ENCRYPTION_KEYS
  algorithm_policy_ref: APPROVED_AEAD_AND_KEY_WRAP_V2
  protection_boundary: APPROVED_KMS
  logical_scope:
    - booking/attachments
    - booking/selected-sensitive-fields
  classification_registry_ref: BOOKING_DATA_LABELS_V3

versions:
  current_encrypt_key_ref: kms/booking/kek-v2
  previous_key_refs:
    - kms/booking/kek-v1
  read_old_version_policy: CONTROLLED_DURING_MIGRATION
  data_envelope_schema_version: 3
  key_metadata_required: true

rotation:
  trigger:
    scheduled_policy_ref: KEY_LIFECYCLE_REVIEW_V2
    on_credential_compromise: INCIDENT_REVIEW
    on_key_material_compromise: EMERGENCY_RESPONSE
    on_algorithm_policy_change: SECURITY_REVIEW
  strategy: REWRAP_WHEN_SAFE_AND_SUPPORTED
  reencrypt_when:
    - data_key_compromised
    - cryptographic_suite_migration
    - incident_impact_review_requires
  new_writes_use_current_ref: true
  migration:
    batch_scope: VERIFIED_ASSET_AND_TENANT
    concurrency_mode: VERSIONED_COMPARE_AND_SWAP
    idempotent: true
    dry_run_required: true
    checkpoint_required: true
    integrity_validation_required: true
    prohibit_plaintext_in_logs: true

access:
  encrypt_principals_ref: BOOKING_ENCRYPT_WORKLOADS_V2
  decrypt_principals_ref: BOOKING_DECRYPT_WORKLOADS_V2
  rewrap_principals_ref: BOOKING_ROTATION_EXECUTORS_V2
  key_admins_ref: SECURITY_KEY_ADMINS_V2
  separation_of_duties: true
  unknown_principal: DENY
  unknown_key_reference: DENY
  require_verified_tenant_and_purpose: true
  require_current_policy_at_read: true

dependencies:
  inventory_required: true
  primary_and_replicas: true
  object_versions_and_exports: true
  backups_and_restore_tests: true
  vendor_copy_review: true
  search_index_and_derived_data: true
  old_key_usage_must_be_measured: true

retirement:
  block_if_unverified_dependencies: true
  block_if_unresolved_restore_requirements: true
  hold_review_required: true
  require_security_approval: true
  require_recovery_verification: true
  default_on_unknown: RETAIN_RESTRICTED_AND_REVIEW
  irreversible_destruction_requires_separate_approval: true

observability:
  log_key_reference_only: true
  raw_key_material_logging: forbidden
  plaintext_data_logging: forbidden
  record_object_counts_and_version_distribution: true
  audit_metadata_only: true

governance:
  on_new_asset: REASSESS
  on_new_recipient: REASSESS
  on_new_region: REASSESS
  on_new_algorithm_suite: REASSESS
  on_retention_change: REASSESS
  on_key_incident: EMERGENCY_REVIEW
  policy_version: 1
~~~

### 13.1. Cần tách hai phiên bản

- **Policy version:** phiên bản quy định ai được làm gì, khi nào rotate, dữ liệu nào thuộc scope.
- **Cryptographic key/version:** phiên bản vật liệu thực dùng encrypt/wrap/sign.
- **Envelope schema version:** định dạng metadata và thuật toán để giải mã.
- **Source data version:** version của bản ghi/object để tránh ghi đè dữ liệu mới.

Không dùng duy nhất `version=2` cho cả bốn ý nghĩa; khi xảy ra lỗi sẽ khó khôi phục và audit.

## 14. Pseudocode: tạo envelope an toàn

Đây là **mã giả theo luồng**, không phải hướng dẫn triển khai thuật toán bằng tay. Các thao tác cryptographic phải do KMS/SDK/thư viện được thẩm định thực hiện.

~~~text
encryptNewObject(actor, asset, plaintextInTrustedBoundary):
    identity = authenticate(actor)
    metadata = dataCatalog.getVerified(asset)

    if not accessPolicy.allows(identity, metadata, "WRITE", purpose):
        deny("WRITE_NOT_APPROVED")

    if metadata.classification is unknown:
        denyOrRestrictForReview("UNKNOWN_CLASSIFICATION")

    activeKey = keyRegistry.getApprovedKeyForNewEncryption(
        asset = metadata.assetId,
        tenant = metadata.tenantId,
        purpose = purpose
    )

    if activeKey is missing or activeKey.status != ACTIVE:
        failSafely("NO_ACTIVE_ENCRYPTION_KEY")

    aad = canonicalizeTrustedContext(
        metadata.tenantId, metadata.immutableAssetId, ENVELOPE_SCHEMA_V3
    )

    dek = cryptoProvider.generateDataKeyWithApprovedEntropy()
    nonce = cryptoProvider.generateNonceForSuite(dek.suite)
    encrypted = cryptoProvider.aeadEncrypt(
        dek, nonce, aad, plaintextInTrustedBoundary
    )
    wrappedDek = cryptoProvider.wrapDataKeyInKms(dek, activeKey, aad)

    securelyReleasePlaintextKeyMaterial(dek)

    envelope = assembleVersionedEnvelope(
        ciphertext = encrypted.ciphertext,
        authTag = encrypted.tag,
        nonce = nonce,
        wrappedDek = wrappedDek,
        kekRef = activeKey.ref,
        algorithmSuite = encrypted.suite,
        aadContextRef = trustedContextRef,
        schemaVersion = ENVELOPE_SCHEMA_V3
    )

    storeAtomicallyWithAuthorization(envelope, metadata)
    auditMetadataOnly(identity, asset, activeKey.ref, "ENCRYPT_SUCCESS")
    return safeAssetReference()
~~~

**Ràng buộc quan trọng:** không log plaintext/key, không serialize DEK vào response, không tin context do client gửi, không giả định xóa biến trong garbage-collected runtime là có thể bảo đảm xóa sạch mọi bản sao bộ nhớ. Nhiều KMS/SDK cung cấp workflow sinh và bọc data key tích hợp; chọn cách giảm thời gian vật liệu khóa xuất hiện trong application.

## 15. Pseudocode: decrypt theo metadata, không thử khóa ngẫu nhiên

~~~text
decryptApprovedObject(actor, objectRef, purpose):
    identity = authenticate(actor)
    object = secureStore.readAuthorizationMetadata(objectRef)

    if object is missing:
        denyWithoutExposingOtherTenant()

    if not policy.allows(
        identity, object.tenant, object.classification,
        purpose, "READ_PLAINTEXT", object.assetId
    ):
        deny("NOT_AUTHORIZED")

    envelope = secureStore.readCiphertextOnly(objectRef)
    validateEnvelopeSchemaAndKeyRef(envelope)

    keyState = keyRegistry.getStatus(envelope.kekRef)
    if not keyState.allowsControlledDecrypt:
        failSafely("KEY_NOT_AVAILABLE_FOR_APPROVED_DECRYPT")

    aad = reconstructTrustedAad(object.assetId, object.tenant, envelope)
    dek = cryptoProvider.unwrapApprovedDek(
        envelope.wrappedDek, envelope.kekRef, aad
    )

    try:
        plaintext = cryptoProvider.aeadDecryptAndAuthenticate(
            dek, envelope.nonce, aad,
            envelope.ciphertext, envelope.authTag
        )
        return minimumApprovedProjectionOrUse(plaintext, purpose)
    finally:
        securelyReleaseKeyMaterialAsProviderSupports(dek)
        auditMetadataOnly(identity, objectRef, envelope.kekRef, "DECRYPT")
~~~

**Không fallback sang bất kỳ khóa nào decrypt được** nếu `key_ref` không hợp lệ: điều đó che lỗi metadata, tăng bề mặt tấn công và có thể vi phạm tenant isolation. Nếu decrypt fail, không gửi raw ciphertext/plaintext hoặc key vào exception logs.

### 15.1. Vì sao cần kiểm tra quyền trước khi decrypt?

Nếu một user không được phép xem document, không nên decrypt toàn bộ content rồi mới lọc trên UI. Chính sách theo **role, record, field, tenant, purpose và recipient** phải được thực thi tại ranh giới đáng tin; crypto chỉ bảo vệ dữ liệu khỏi những chủ thể không có khóa, không tự biểu diễn mọi điều kiện nghiệp vụ.

## 16. Pseudocode: rewrap DEK với kiểm soát version

~~~text
rewrapEnvelope(rotationJob, objectRef, oldKeyRef, newKeyRef):
    assertAuthorizedRotationExecutor(rotationJob)
    assertApprovedScopeAndTenant(rotationJob, objectRef)

    current = objectStore.readVersionedEncryptedEnvelope(objectRef)

    if current.kekRef == newKeyRef:
        return ALREADY_MIGRATED

    if current.kekRef != oldKeyRef:
        return SKIP_AND_RECONCILE("UNEXPECTED_KEY_VERSION")

    if not current.envelopeSchemaIsVerified:
        return QUARANTINE("UNKNOWN_ENVELOPE")

    if current.assetHasUnresolvedPolicyOrHoldConflict:
        return REVIEW("UNRESOLVED_CONDITIONS")

    wrappedDekV2 = kmsOrTrustedProvider.rewrapDataKey(
        oldWrappedDek = current.wrappedDek,
        sourceKey = oldKeyRef,
        targetKey = newKeyRef,
        trustedEncryptionContext = current.verifiedContext
    )

    proposed = current.withWrappedDekAndKeyRef(
        wrappedDekV2, newKeyRef
    )

    if not verifyCanDecryptInIsolatedApprovedTest(proposed):
        return FAILURE("REWRAP_VERIFICATION_FAILED")

    if not objectStore.compareAndSwap(
        objectRef, expectedObjectVersion = current.version,
        newEnvelope = proposed
    ):
        return RETRY_WITH_CURRENT_STATE

    auditMetadataOnly(rotationJob.id, objectRef, "REWRAPPED")
    return SUCCESS
~~~

Một rewrap hỗ trợ bởi KMS có thể tránh trả DEK plaintext cho ứng dụng; nếu SDK yêu cầu DEK xuất hiện trong tiến trình, phải tăng kiểm soát memory, quyền và log. **Không sao chép wrapped DEK mới vào record cũ mà chưa xác minh** vì một lỗi context/version có thể khiến dữ liệu không thể đọc.

### 16.1. Đồng thời có người dùng sửa record

Một object có thể được cập nhật từ phiên bản 41 sang 42 trong lúc job rewrap đang xử lý V1. Nếu job ghi đè toàn bộ object theo dữ liệu đọc ở version 41, nó có thể làm mất cập nhật mới.

Cần **compare-and-swap/ETag/conditional write**, transaction phù hợp hoặc locking có giới hạn. Khi xung đột, đọc lại state rồi xác định có còn cần rotation; không retry mù với bản cũ.

## 17. Re-encrypt bằng DEK mới: khi nào cần?

Re-encrypt nội dung khác rewrap và có thể cần khi:

- Chính DEK bị lộ hoặc có nghi ngờ bị lộ.
- Dùng chế độ/thuật toán cũ không còn phù hợp.
- Thiết kế phân cấp DEK cần thay đổi để giảm blast radius.
- Cần thay key boundary và không thể rewrap đúng cách.
- Một đánh giá incident xác định phải thay DEK của tập asset bị ảnh hưởng.

Một luồng có kiểm soát:

~~~text
1. Xác minh asset, scope, owner và điều kiện tiếp tục giữ dữ liệu.
2. Chuẩn bị key/suite mới và versioned envelope schema.
3. Đọc encrypted object và verify toàn vẹn bằng khóa cũ.
4. Giải mã trong trusted processing boundary.
5. Sinh DEK mới và nonce mới theo suite mới.
6. Mã hóa xác thực bằng AAD đã chuẩn hóa.
7. Bọc DEK mới dưới KEK mới, ghi metadata đầy đủ.
8. Verify decrypt nội dung mới và metadata/authorization.
9. Conditional atomic swap theo object/source version.
10. Đối soát bản cũ, snapshots, caches, exports, recipients.
11. Cập nhật coverage, audit metadata, giữ xử lý phần thất bại.
~~~

Không ghi plaintext tạm ra shared disk hay log. Nếu phải dùng temporary storage, nó phải được bảo vệ và xử lý lifecycle theo thiết kế; ưu tiên streaming/secure memory hoặc cơ chế cryptographic operation của nền tảng.

### 17.1. Chi phí và ảnh hưởng

Re-encrypt có thể gây:

- I/O nhiều lần và tăng latency trên database/object store.
- Số phiên bản object tăng nếu bật versioning.
- Phát sinh backup/snapshot mới chưa rõ retention.
- Cache invalidation và ETag thay đổi.
- Chi phí KMS/API calls, rate limits và retries.
- Không thống nhất nội dung nếu dữ liệu được sửa trong quá trình.

Phải lập kế hoạch batch, throttling, checkpoint, quota và backpressure; không chuyển đổi mọi tenant ở cùng một thời điểm mà thiếu kiểm soát.

## 18. SQL: inventory và theo dõi migration key version

Một schema metadata minh họa cho PostgreSQL:

~~~sql
CREATE TABLE encrypted_asset_metadata (
    object_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    asset_type TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    envelope_schema_version INTEGER NOT NULL,
    encryption_suite TEXT NOT NULL,
    kek_ref TEXT NOT NULL,
    rotation_state TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

**Không lưu DEK plaintext hoặc full source payload trong bảng inventory.** `kek_ref`, `tenant_id` và `object_id` vẫn cần phân quyền vì có thể tiết lộ thông tin liên kết.

### 18.1. Đếm dữ liệu còn phụ thuộc khóa cũ

~~~sql
SELECT
    asset_type,
    kek_ref,
    rotation_state,
    COUNT(*) AS object_count
FROM encrypted_asset_metadata
WHERE tenant_id = :verified_tenant_id
GROUP BY asset_type, kek_ref, rotation_state
ORDER BY asset_type, kek_ref, rotation_state;
~~~

Đây chỉ là **inventory tại phạm vi metadata được quản lý**; không chứng minh backup, object version hoặc vendor đã chuyển nếu những bản sao đó không nằm trong bảng.

### 18.2. Lập candidate cho batch

~~~sql
SELECT object_id, source_version, kek_ref
FROM encrypted_asset_metadata
WHERE tenant_id = :verified_tenant_id
  AND kek_ref = :approved_old_key_ref
  AND rotation_state = 'PENDING'
ORDER BY object_id
LIMIT :approved_batch_limit;
~~~

Tham số phải đến từ context và policy đã xác minh. Khi thực thi phải recheck current version, purpose/retention và trạng thái khóa; **lệnh SELECT không phải phê duyệt để sửa**.

### 18.3. Không chuyển đổi bằng SQL mù

~~~sql
-- KHÔNG DÙNG: chỉ đổi metadata mà không rewrap ciphertext.
UPDATE encrypted_asset_metadata
SET kek_ref = 'kms/booking/kek-v2'
WHERE kek_ref = 'kms/booking/kek-v1';
~~~

Khi wrapped DEK vẫn dùng V1, thay key ref sang V2 có thể gây decrypt fail hoặc tạo hỏng dữ liệu có hệ thống. Việc **thay reference phải gắn với thao tác mật mã thành công, verify và atomic update**.

## 19. Signing keys, JWT và JWKS rotation

Không phải mọi khóa dùng để mã hóa dữ liệu. **Asymmetric signing private key** có thể ký token hoặc tài liệu, trong khi public key dùng verify. Rotation signing key có quy trình khác DEK/KEK.

### 19.1. JWT signing key rollover

Một quy trình thường xem xét:

1. Tạo key pair mới bằng công cụ/thiết bị đáng tin.
2. Đưa **public key mới** tới verifier qua kênh đáng tin/JWKS nếu kiến trúc dùng JWKS.
3. Đảm bảo verifier hỗ trợ đúng `kid`, thuật toán allowlist và key trust.
4. Chuyển signer dùng private key mới.
5. Giữ public key cũ để verify các token còn hiệu lực theo chính sách, trừ khi sự cố yêu cầu revoke sớm.
6. Sau khi token cũ hết hiệu lực và cache đã cập nhật, ngừng tin public key cũ.
7. Bảo vệ và xử lý private key cũ theo vòng đời được duyệt.

Ví dụ JWT header chỉ là metadata:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "auth-signing-v3"
}
~~~

`kid` không phải bằng chứng key đáng tin; verifier phải lấy key từ **trusted issuer/configuration**, không theo một URL tùy ý trong token hoặc lựa chọn thuật toán do attacker áp đặt. Không tự chấp nhận `alg=none` hay trộn thuật toán không phù hợp với key type.

### 19.2. Compromise thay đổi kế hoạch rollover

Nếu private signing key đã bị lộ, giữ verifier tin key cũ cho đến khi token tự hết hạn có thể cho phép token giả mạo tiếp tục được chấp nhận. Cần runbook revoke/disable nhanh hơn, đánh giá ảnh hưởng tới phiên đăng nhập hợp lệ, token cache và cơ chế invalidate.

**Rollover bình thường ưu tiên không gián đoạn; incident rotation ưu tiên ngăn tiếp tục bị lợi dụng**, với quyết định và đánh đổi được quản trị.

## 20. TLS certificates, API keys và HMAC secrets

Các loại vật liệu khác cần workflow riêng:

| Loại | Rotation thường liên quan | Không nên nhầm |
|---|---|---|
| TLS certificate/private key | Cấp chứng chỉ/key pair mới, deploy, verify chain/SAN, thu hồi khi cần | Chứng chỉ mới không mã hóa lại dữ liệu at rest |
| API key/client secret | Cấp secret mới, cập nhật caller, vô hiệu hóa secret cũ | Secret mới không tự thay KEK |
| HMAC secret | Thay key, quản lý version để verify dữ liệu/token cũ theo policy | Hash cũ có thể không tự chuyển được |
| Password/DB credential | Rotate credential và connection pool | Không có nghĩa rotation encryption key |
| Database TDE master key | Cơ chế quản lý khóa database cụ thể | Vendor có thể thực hiện key wrapping khác application encryption |
| Disk encryption key | Được quản lý ở volume/storage | Không tự giải quyết field/record authorization |
| Application DEK/KEK | Cần envelope/re-encrypt/rewrap và dependency map | Không chỉ đổi endpoint/alias |

### 20.1. HMAC và deterministic fingerprints

Nếu HMAC được dùng tạo identifier hoặc integrity tag ổn định, thay key sẽ làm đầu ra khác. Cần thiết kế phiên bản, giai đoạn verify cũ nếu được phép và khả năng migrate dữ liệu phụ thuộc; không chạy `HMAC(newKey, oldHmac)` rồi gọi đó là tái tạo từ plaintext gốc.

Một HMAC của email vẫn có thể là **định danh có thể liên kết**; không mặc định là anonymous data. Phải quản lý key rotation và vòng đời theo purpose, tránh dùng cùng secret cho những mục đích không liên quan.

## 21. Đặc thù rotation khi dữ liệu được mã hóa bởi nền tảng

Không phải đội ứng dụng tự quản envelope cho mọi tài sản. Các nền tảng có cơ chế riêng:

### 21.1. Database encryption at rest

Có thể database hoặc cloud storage mã hóa ở tầng disk/page/snapshot. Khi rotate master key, một số hệ thống chỉ thay lớp bảo vệ key, không đọc/ghi lại mọi row. Cần xác minh **cơ chế và phạm vi thực tế** của sản phẩm.

**At-rest encryption không thay thế** column-level authorization, purpose checks hoặc bảo vệ plaintext trong memory/query/log.

### 21.2. Object storage

Các object có thể được mã hóa bởi key được chọn khi upload hoặc theo policy bucket. Khi key mặc định của bucket đổi, **object cũ có thể vẫn dùng key trước**. Cần xem object metadata, versioning, copy/rewrite và replication.

Việc copy object để re-encrypt có thể tạo version mới; version cũ vẫn tồn cho tới khi lifecycle xử lý. Không báo hoàn tất nếu chỉ metadata phiên bản mới đã chuyển.

### 21.3. Backup và snapshots

Backup cần khả năng khôi phục với key material đã dùng tại thời điểm snapshot. Trước khi disable/delete khóa cũ cần:

- Xác định backup set và key dependencies.
- Chọn hướng giữ key cũ có kiểm soát hoặc migrate snapshot khi được hỗ trợ và có căn cứ.
- Test restore trong môi trường cách ly.
- Đảm bảo quyền/retention/deletion decisions hiện hành được áp lại trước khi mở phục vụ.
- Không copy DEK/KEK plaintext sang backup test cho dễ vận hành.

## 22. Rotation và lưu giữ dữ liệu theo purpose

Một record có thể đang ở:

| Trạng thái dữ liệu | Ảnh hưởng tới rotation |
|---|---|
| **ACTIVE** | Cần bảo vệ và decrypt theo purpose/quyền hiện hành |
| **RETENTION_ONLY** | Vẫn mã hóa, nhưng không tự mở quyền dùng cho marketing/analytics |
| **PENDING_DELETION** | Đánh giá ưu tiên xử lý deletion thay vì tốn công re-encrypt, nếu hợp lệ |
| **LEGAL_HOLD / PRESERVATION** | Có thể cần bảo toàn và giữ khả năng khôi phục; quyền rất hẹp |
| **DERIVED/AGGREGATE** | Xác định key và retention riêng theo nội dung đầu ra |
| **UNKNOWN_OWNER/PURPOSE** | Không tự hủy key hoặc cấp quyền; chuyển review |
| **DELETED_VERIFIED** | Có thể không còn dependency đang hoạt động, nhưng còn phải kiểm tra backup/retained copies |

### 22.1. Không xoay khóa vô ích cho dữ liệu phải xóa

Nếu một file export tạm đã hết mục đích, **xử lý nó đúng retention** thường hợp lý hơn re-encrypt và tiếp tục giữ. Nhưng không được tự xóa hồ sơ khi có nghĩa vụ/hold chưa xác minh. Key rotation và lifecycle decisions cần chung inventory nhưng có **quy trình phê duyệt khác nhau**.

### 22.2. Crypto-shredding có giới hạn

**Cryptographic erasure** có thể làm dữ liệu không thể giải mã bằng cách hủy vật liệu khóa thiết yếu, nếu không còn bản copy của key hoặc plaintext và tất cả dữ liệu liên quan đúng phạm vi. Nhưng điều kiện thực tế rất chặt:

- Một key có thể bảo vệ **nhiều asset vẫn phải giữ**, không thể hủy riêng một record.
- Key backup, HSM replication và escrow có thể còn.
- Plaintext có thể tồn trong cache, log, exports hoặc vendor.
- Key material hoặc dữ liệu đã bị attacker sao chép trước đó không bị “thu hồi” bởi thao tác hủy.
- Việc hủy là **khó/không thể đảo ngược** và có thể xung đột nghĩa vụ giữ.
- Xóa logical alias hoặc disable một key không đồng nghĩa đã hủy vật liệu.

Vì vậy, không khẳng định crypto-shredding đã hoàn tất nếu chưa có **thiết kế phân tách khóa, inventory, chứng cứ hủy và kiểm tra các bản sao**.

## 23. Key rotation với logs, cache, queue và bản export

Ngay cả khi primary database được chuyển thành công, vòng đời key còn phụ thuộc hệ thống khác.

| Nơi chứa dữ liệu | Rủi ro | Kiểm tra khi rotation |
|---|---|---|
| Application logs | Ciphertext/secret/key reference bị log không đúng | Không có raw key/plaintext, policy log riêng |
| Cache | Plaintext hoặc ciphertext phiên bản cũ còn tồn | TTL/invalidation và quyền truy cập |
| Queue/DLQ | Message mã hóa còn phụ thuộc key cũ | Consumer compatibility, retry, retention |
| CDC/ETL | Event chứa field không cần hoặc không giữ key ref | Projection/purpose và schema contract |
| BI/warehouse | Bản sao data cần key hoặc đã thành plaintext | Lineage, classification, quyền và retention |
| Object versions | Version cũ dùng key trước | Tổng số version phụ thuộc và lifecycle |
| Export tạm | Bản đã chuyển cho recipient | Key ownership, expiry và xóa/return |
| Vendor/subprocessor | Có thể dùng key/material riêng | DSA, trách nhiệm rotation và evidence |
| Staging/test | Dùng key production sai phạm vi | Tách key và ưu tiên synthetic data |
| AI/RAG | OCR/chunks/embedding/prompt cache có bản dẫn xuất | Source refs, ACL, deletion, encryption riêng |
| Backup | Snapshot giữ ciphertext/key dependency | Restore test trước key retirement |

### 23.1. Không ghi DEK hoặc plaintext vào audit để “chứng minh”

Một audit event rotation có thể lưu `job_ref`, `asset_ref`, `old_kek_ref`, `new_kek_ref`, `count`, `policy_version`, `result` và `verification_status`. Không cần giữ plaintext, raw wrapped key cùng dữ liệu gốc hoặc secret mới trong ticket.

## 24. Vendor, multi-region và multi-tenant

### 24.1. Dữ liệu chia sẻ ra ngoài

Một nhà cung cấp có thể nhận:

- Dữ liệu đã được giải mã qua API.
- File mã hóa bằng public key của recipient.
- Ciphertext cùng wrapped DEK và quyền KMS riêng.
- Một báo cáo tổng hợp không cần định danh.

Mỗi luồng có **key ownership, recipient policy, retention và khả năng revoke** khác nhau. Nếu vendor đã nhận plaintext, rotation khóa nguồn **không làm bản copy đó mất hiệu lực**. Cần quy trình chia sẻ tối thiểu và quản lý downstream theo thỏa thuận.

### 24.2. Cross-region replication

Không tự giả định một key reference ở vùng A có thể dùng ở vùng B. KMS regional, key replication, IAM, account boundaries và hỗ trợ cryptographic operations phải được xác minh trước khi chuyển dữ liệu.

### 24.3. Tenant-specific rotation

Nếu cần giảm blast radius theo tenant, có thể tách key hoặc DEK domain theo tenant. Nhưng cần đánh giá:

- Một object có thuộc nhiều tenant hoặc được chia sẻ hợp lệ không?
- Tenant nào có quyền trigger/approve rotation?
- Các user/workload nào có decrypt permission?
- Có shared analytics aggregate tách khỏi dữ liệu nguồn không?
- Khóa tenant có liên quan backup và cross-tenant support tools không?

**Không dùng client-supplied tenant ID để chọn KMS key và bỏ qua authorization.**

## 25. IAM, Separation of Duties và kiểm soát đặc quyền

Key rotation làm thay đổi khả năng truy cập dữ liệu. Quyền quản trị khóa phải tách khỏi quyền đọc hàng loạt dữ liệu khi có thể.

| Vai trò | Quyền cần cân nhắc | Không mặc định cần |
|---|---|---|
| **Data owner** | Phê duyệt asset/purpose và ảnh hưởng retention | Trực tiếp lấy key material |
| **Security/key owner** | Policy, rotation plan, review, trạng thái khóa | Export toàn bộ plaintext |
| **Key administrator** | Tạo/quản lý key theo thẩm quyền | Tự decrypt mọi hồ sơ |
| **Application workload** | Encrypt/decrypt trong scope phục vụ nghiệp vụ | Disable/delete key |
| **Rotation executor** | Rewrap/re-encrypt theo manifest đã duyệt | Quản lý tất cả key ngoài scope |
| **Auditor** | Xem decision/audit metadata | Nhận key material hoặc ciphertext thô |
| **Incident responder** | Quyền điều tra tạm có phê duyệt | Quyền break-glass vô thời hạn |
| **Backup/DR operator** | Restore theo workflow | Quyền dùng backup cho BI/marketing |
| **Vendor owner** | Đối soát key dependencies bên nhận | Dùng chung KMS admin credential |

### 25.1. Least privilege theo thao tác KMS

Những thao tác như **Encrypt, Decrypt, GenerateDataKey, ReEncrypt, CreateKey, DisableKey, ScheduleKeyDeletion, UpdatePolicy** (tên thực tế tùy KMS) có tác động khác nhau và nên được cấp theo nhu cầu.

Đặc biệt, quyền **ScheduleKeyDeletion/Destroy** có thể gây mất dữ liệu diện rộng; cần reviewer độc lập, danh sách phụ thuộc, cảnh báo và cơ chế chờ/ủy quyền nếu hệ thống hỗ trợ.

### 25.2. Break-glass

Quyền khẩn cấp cần:

1. Mục đích incident cụ thể.
2. Danh tính mạnh và scope rõ.
3. Thời hạn ngắn.
4. Audit và giám sát độc lập.
5. Phê duyệt/hậu kiểm thích hợp.
6. Thu hồi session/credential sau khi kết thúc.
7. Không bypass các hạn chế về dữ liệu ngoài nhiệm vụ nếu không có căn cứ.

Break-glass là cách ứng phó có quản trị, không phải tài khoản dùng thường ngày.

## 26. Runbook: rotation theo kế hoạch

**Mục tiêu:** chuyển KEK của attachment booking từ V1 sang V2 khi không có bằng chứng compromise, bảo đảm ứng dụng không ngừng đọc dữ liệu.

### Giai đoạn A — Chuẩn bị

1. Xác nhận owner, purpose, assets, classification và retention.
2. Lập key inventory và số envelope theo version, gồm các nguồn/bản sao có thể kiểm tra.
3. Quyết định automatic key-material rotation, rewrap hay re-encrypt theo **cơ chế thực của KMS**.
4. Xác nhận IAM, encryption context, algorithm suite và key availability.
5. Chạy restore test/canary với dữ liệu giả.
6. Đặt SLO về số migration failures, tăng latency và khả năng rollback.
7. Duyệt manifest, change window và phương án dừng.

### Giai đoạn B — Chuyển ghi mới

1. Provision key/phiên bản mới.
2. Triển khai khả năng decrypt đúng nhiều version.
3. Canary encrypt–decrypt với key mới.
4. Chuyển writer sang key mới theo cấu hình có version.
5. Kiểm tra **key ref ở ciphertext mới**, không chỉ trạng thái alias.
6. Monitor failures và độ trễ.

### Giai đoạn C — Chuyển dữ liệu cũ

1. Đọc candidate từ inventory đã duyệt.
2. Rewrap hoặc re-encrypt theo từng batch.
3. Atomic update theo source/object version.
4. Verify DEK/ciphertext và metadata bằng thao tác giải mã có kiểm soát.
5. Ghi checkpoint, counts, lỗi và các phần bỏ qua.
6. Throttle để không quá tải KMS/storage.
7. Đối soát tất cả loại asset trong scope.

### Giai đoạn D — Retirement

1. Xác minh không còn **new writes dùng V1**.
2. Xác minh candidate V1 đã chuyển hoặc có ngoại lệ có căn cứ.
3. Kiểm tra object versions, DR/backup, vendor và offline dependencies.
4. Xác nhận policy/IAM không cấp quyền rộng cho decrypt V1.
5. Tách bước **ngừng dùng V1** khỏi bước **hủy vật liệu V1**.
6. Chỉ disable/delete khi đủ điều kiện và có phê duyệt riêng.
7. Monitor sau thay đổi, thử đọc/hồi phục theo runbook phù hợp.

**Không dùng tiêu chí duy nhất “KMS API gọi thành công” để đánh dấu hoàn tất.** Phải kiểm tra **các bản ciphertext và phụ thuộc thực tế**.

## 27. Runbook: nghi ngờ key compromise

Một tình huống khác hẳn rotation định kỳ: hệ thống phát hiện principal KMS bất thường hoặc bản sao key bị tải khỏi môi trường đáng tin.

### 27.1. Bước xử lý theo hướng rủi ro

1. **Triage:** xác định loại key, source, tenant, principal, thời gian và dấu hiệu.
2. **Contain:** giới hạn IAM/credential/session/endpoint liên quan; cân nhắc disable tùy khả năng giữ dịch vụ và rủi ro.
3. **Preserve evidence:** bảo toàn log/audit metadata phù hợp, không dump key hoặc plaintext vào ticket.
4. **Scope impact:** xác định ciphertext, wrapped DEKs, backup và vendor copies có thể bị tiếp cận.
5. **Rekey decision:** xác định chỉ quyền bị lộ, KEK bị lộ, DEK bị lộ, signing key hay secret bị lộ.
6. **Migration:** tạo key mới, chuyển new writes và rewrap/re-encrypt theo ảnh hưởng thực.
7. **Revocation:** cập nhật quyền, key states, token/JWKS và recipients trong phạm vi.
8. **Downstream:** đánh giá cache, exports, file đã tải, vendor/subprocessor.
9. **Verify:** kiểm tra phát sinh mới, các bản còn phụ thuộc khóa cũ, quyền và restore.
10. **Legal/security review:** đánh giá nghĩa vụ và thông báo theo bối cảnh pháp lý, không tự dùng một thời hạn chung.
11. **Post-incident:** sửa lỗ hổng nguồn và nâng monitoring, SoD, key scope.

### 27.2. Bốn tình huống phải phân biệt

| Sự kiện | Cần hiểu gì? | Chú ý |
|---|---|---|
| Credential có quyền KMS bị lộ | Attacker có thể gọi decrypt trong khoảng thời gian nào? | Thu hồi principal/credential, kiểm tra lịch sử và data access |
| KEK material bị lộ | Wrapped DEKs và ciphertext nào có thể bị giải bọc? | Rewrap chưa xử lý những bản đã bị sao chép |
| DEK material bị lộ | Ciphertext nào mã hóa bằng DEK đó? | Cần thay DEK/re-encrypt trong scope; bản cũ đã bị lấy vẫn rủi ro |
| Signing private key bị lộ | Token/chữ ký giả mạo còn được verify không? | Có thể phải revoke cũ sớm, không chờ overlap bình thường |

### 27.3. Không hứa rotation “xóa dấu vết” lộ dữ liệu

Nếu attacker đã đọc plaintext hoặc giữ ciphertext cùng key material cũ, **không có thao tác rotation nào thu hồi tri thức hoặc bản sao đó**. Rotation giúp ngăn tiếp diễn và giảm rủi ro đối với dữ liệu/phát sinh tương lai; incident response còn cần đánh giá tác động và kiểm soát dữ liệu đã ra ngoài.

## 28. Thất bại và phục hồi an toàn

| Lỗi | Dấu hiệu | Phản ứng an toàn |
|---|---|---|
| Writer còn dùng key cũ | Số ciphertext V1 vẫn tăng | Sửa cấu hình writer, không retire V1 |
| Metadata key ref sai | Decrypt failures tăng sau migration | Quarantine/correct theo version; không “try all keys” |
| AAD/encryption context sai | Authentication failure | Kiểm tra canonical context và schema |
| Record thay đổi trong batch | CAS/ETag conflict | Đọc lại version hiện hành, retry đúng scope |
| KMS throttling | Latency/timeout tăng | Exponential backoff, batch throttle |
| KMS unavailable | Encrypt/decrypt lỗi | Fail safely; không downgrade sang plaintext |
| Key mới thiếu permission | Một số workload không giải mã được | Validate IAM/role theo workload, không cấp wildcard tạm |
| Object storage versioning | V1 version còn tồn | Inventory tất cả versions và lifecycle |
| Backup phụ thuộc V1 | Restore fails khi disable V1 | Chưa retire; test và thiết kế lại |
| Policy cache stale | Writer dùng alias cũ | Invalidate/versioned config và kiểm tra envelope |
| Partial re-encrypt | Một số object V2, phần khác V1 | Dual-read có thời hạn, checkpoint và reconciliation |
| DLQ chứa ciphertext cũ | Retry lâu sau rotation | Consumer decrypt đúng version và retention |
| Vendor không xác nhận | Bản sao ngoài miền kiểm soát | Ghi open issue, không báo VERIFIED |
| Old key bị delete nhầm | Không decrypt data cũ | Escalate recovery; không hứa có thể rollback |
| Restore làm hồi sinh dữ liệu đã xóa | Snapshot có record cũ | Cách ly, áp lại deletion/permissions trước phục vụ |
| Logging plaintext khi lỗi | Log chứa dữ liệu/key | Dừng phát sinh, incident workflow, xử lý bản sao/rotation phù hợp |

### 28.1. Rollback khác khôi phục vật liệu khóa

Nếu deployment writer có lỗi, có thể rollback code để tiếp tục **đọc dữ liệu theo metadata**; không nhất thiết phải quay lại mã hóa dữ liệu mới bằng key cũ. Nếu vật liệu khóa cũ đã bị hủy, rollback code không tái tạo được nó.

Kế hoạch tốt cần chỉ rõ:

- Thành phần nào có thể rollback.
- Key states và permissions nào không được tự mở lại.
- Những object đã re-encrypt có cần/muốn đảo không.
- Điều kiện ngừng thay đổi mà vẫn giữ đọc an toàn.
- Recovery/DR được kiểm thử trước khi có thao tác không thể đảo ngược.

## 29. Kiểm thử key rotation end-to-end

Một test chỉ gọi `KMS.Encrypt` và `KMS.Decrypt` thành công là chưa đủ. Cần test metadata, policy, rollout, concurrency, bản sao và điểm truy cập thật.

| Nhóm test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Tạo key mới** | Provision trong môi trường cách ly | Đúng protection boundary, role, tags, owner |
| **KMS permissions** | Workload không được phê duyệt gọi decrypt | Deny |
| **Key admin separation** | Key admin cố export plaintext dữ liệu | Không tự có quyền |
| **New writes** | Sau switch writer tạo object | Envelope ghi đúng ref/version mới |
| **Old reads** | Đọc ciphertext V1 trong giai đoạn chuyển | Thành công nếu actor/purpose được phép |
| **Unknown key ref** | Envelope chứa key ID lạ | Fail closed, không thử các khóa khác |
| **Missing metadata** | Envelope thiếu schema/version | Quarantine/review, không đoán |
| **Rewrap** | Wrapped DEK V1 → V2 | Nội dung giải mã đúng, ciphertext data không đổi |
| **Re-encrypt** | DEK V1 → DEK mới | Ciphertext/nonce thay theo suite, nội dung đúng |
| **Wrong AAD** | Đổi tenant/asset context | Authentication fail |
| **Nonce handling** | Mã hóa nhiều object | Thỏa yêu cầu unique/nonce policy của suite |
| **Tamper detection** | Sửa ciphertext/auth tag | Decrypt xác thực thất bại |
| **Trùng task** | Rotation job chạy lại | Idempotent, không phá envelope |
| **Concurrent write** | Người dùng sửa cùng object | CAS bảo vệ update mới |
| **Interrupted batch** | Dừng giữa chừng | Checkpoint/resume đúng, không bỏ sót |
| **KMS throttling** | Limit API calls | Backoff và xử lý PARTIAL |
| **KMS outage** | Service quản lý khóa không sẵn | Không lưu plaintext hoặc bypass |
| **Role revocation** | Actor mất quyền khi ciphertext còn tồn | Không decrypt dù key tồn tại |
| **Cross-tenant** | Tenant A yêu cầu object B | Authorization chặn trước decrypt |
| **Purpose limitation** | Analytics thử decrypt data notification | Deny nếu purpose không hợp lệ |
| **Field minimization** | Support chỉ cần summary | API không trả full payload sau decrypt |
| **New field/schema** | Event thêm contact field | Không tự được xuất sang consumer |
| **Writer drift** | Một worker vẫn dùng V1 | Metric/canary phát hiện |
| **Reader drift** | Một version app chưa hỗ trợ envelope V2 | Kiểm tra compatibility trước rollout |
| **Object versioning** | Re-encrypt tạo version mới | Version cũ được kiểm kê và có lifecycle |
| **Database backup** | Restore snapshot mã hóa với V1 | Khả năng khôi phục theo plan được duyệt |
| **Key disable test** | Mô phỏng V1 unavailable | Không có asset cần đọc bị bỏ sót |
| **Key deletion guard** | Còn dependency không xác minh | Chặn irreversible destruction |
| **Logs/traces** | Rotation fail có canary giả | Không ghi key/plaintext vào observability |
| **DLQ/retry** | Message dùng key V1 đến muộn | Đọc đúng version hoặc xử lý lỗi an toàn |
| **Vendor export** | Recipient có bản cũ | Policy và evidence theo agreement |
| **Derived data** | Search/OCR/RAG copy theo source | Giữ label, ACL, retention và key scope |
| **RAG authorization** | Actor hỏi document tenant khác | Không đưa chunk trái quyền vào prompt |
| **Retention-only** | Dữ liệu giữ vì nghĩa vụ | Không mở lại purpose cũ dù decrypt được |
| **Deletion** | Object đã hết vòng đời | Xử lý bản sao theo policy, không chỉ rotate |
| **Crypto erase claim** | Hủy key với nhiều assets | Có kiểm tra blast radius và backup; chặn nếu chưa đủ |
| **Signing rollover** | Verify token cũ/mới theo kế hoạch | Đúng khoảng overlap và trusted `kid` |
| **Signing compromise** | Thu hồi key cũ sớm | Không chấp nhận token giả ký bằng key cũ |
| **Clock/time window** | KMS/policy/version đổi gần mốc | Hành vi nhất quán theo effective state |
| **Rollback** | Quay lại binary cũ | Không âm thầm tạo ciphertext không phù hợp |
| **Audit metadata** | Truy vấn lịch sử rotation | Có job/key refs/policy/count, không raw DEK |
| **Partial failures** | DB xong, object store lỗi | Trạng thái PARTIAL và plan xử lý |
| **Restore-after-deletion** | Backup chứa dữ liệu/quyền bị xóa | Áp lại deletion/policy trước mở dịch vụ |

### 29.1. Kiểm thử bằng dữ liệu giả, không dùng khóa thật

Dùng fixtures sinh trong test KMS/account, ciphertext canary giả lập và principal có quyền mô phỏng production. Không copy private key, credential production hoặc bản rõ dữ liệu khách hàng vào test. Kết quả CI không được đính kèm raw plaintext, secret hay exception có chứa key.

### 29.2. Kiểm thử restore là bắt buộc trước retirement có tính phá hủy

Một hệ thống có thể chạy bình thường sau rotation, nhưng **không khôi phục được backup cũ** khi cần disaster recovery. Trước khi hủy key cũ, phải có kiểm chứng khả năng khôi phục trong phạm vi dữ liệu đang được phép/bắt buộc giữ hoặc một phương án chuyển backup được xác nhận.

## 30. Audit và telemetry trong chương trình rotation

Một audit event có thể ghi metadata:

~~~json
{
  "event": "key_rotation_batch_verified",
  "job_ref": "rotation-demo-2026-31",
  "asset_class_ref": "booking/attachments",
  "tenant_scope_ref": "approved-tenant-batch",
  "old_key_ref": "kms/booking/kek-v1",
  "new_key_ref": "kms/booking/kek-v2",
  "strategy": "REWRAP",
  "expected_objects": 1500,
  "processed_objects": 1494,
  "failed_objects": 6,
  "verification_state": "PARTIAL",
  "policy_version": 3,
  "event_time": "2026-11-30T09:20:00Z"
}
~~~

Đây là **ví dụ giả lập**, không phải sự kiện thật. Các key references, counts và asset IDs có thể bộc lộ kiến trúc; cần quyền đọc và retention riêng. Vì còn 6 đối tượng thất bại, kết quả là **PARTIAL**, không được báo COMPLETED.

### 30.1. KPI/SLO gợi ý

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ key có owner/purpose/asset mapping | Chất lượng inventory |
| Tỷ lệ key có policy rotation và review state | Bao phủ vòng đời |
| Số encryption mới còn dùng key cũ sau switch | Writer drift |
| Số envelope/object còn phụ thuộc version cũ | Migration backlog |
| Tỷ lệ rewrap/re-encrypt verify thành công | Hiệu lực cryptographic migration |
| KMS decrypt errors theo key version | Phát hiện không tương thích hoặc mất key |
| Thời gian propagation cấu hình writer | Kiểm soát rollout |
| Số key cũ có decrypt usage không giải thích được | Quyền/consumer chưa kiểm kê |
| Số key có quyền `decrypt_all` hoặc `delete_key` quá rộng | Risk of privilege escalation/data loss |
| Tỷ lệ backup restore được test với key version cũ | Khả năng phục hồi |
| Số key chờ retirement vì unknown dependencies | Mức thiếu bằng chứng |
| Số incident key compromise có xử lý downstream | Chất lượng incident response |
| Số bản export/vendor chưa xác minh key ownership | Rủi ro chia sẻ |
| Số trường hợp plaintext/secret lọt log test | Chất lượng observability |
| Key destruction không có approval/dependency check | Nguy cơ không thể phục hồi |

**Không tối ưu rotation bằng cách đếm số key mới tạo.** Một tổ chức có thể rotate hàng nghìn keys nhưng vẫn dùng shared DB admin credential và log plaintext; các điểm rủi ro cốt lõi chưa được xử lý.

## 31. Quản trị thay đổi: khi nào phải review lại thiết kế?

- Thêm nhóm dữ liệu CONFIDENTIAL/SECRET hoặc nhóm category nhạy cảm mới.
- Thay thuật toán, AAD, envelope format hoặc KMS provider.
- Thêm tenant/region hoặc đổi chiến lược phân tách key.
- Thêm service account, vendor/subprocessor hoặc recipient.
- Chuyển một pipeline từ plaintext sang encrypt-at-rest.
- Tạo search index/RAG corpus hoặc bản export mới.
- Thay retention, legal hold, backup/object versioning.
- Thêm cơ chế BYOK/HYOK/imported key material nếu có.
- Phát hiện quyền `Decrypt` hoặc `ScheduleKeyDeletion` quá rộng.
- Có sự cố key misuse, credential compromise, data exfiltration.
- Deploy phiên bản SDK/DB/KMS thay đổi hành vi rotation.
- Chuẩn bị retire dữ liệu hoặc thay backup/DR policy.

Mỗi thay đổi cần **owner, impact assessment, version, testcase, approval và rollback/recovery criteria** phù hợp. Đặc biệt, migration ký tự khóa hoặc định dạng có thể làm một client/mobile/worker cũ không đọc được dữ liệu; cần quản lý compatibility.

## 32. Sai lầm phổ biến

1. **Đổi alias rồi báo đã re-encrypt mọi dữ liệu.** Alias không sửa ciphertext cũ một cách thần kỳ.
2. **Nhầm rewrap với re-encrypt.** Rewrap giữ DEK và data ciphertext nếu thiết kế như vậy.
3. **Nghi DEK bị lộ nhưng chỉ đổi KEK.** Các ciphertext dùng DEK cũ vẫn có rủi ro.
4. **Tin rotation xóa được dữ liệu attacker đã lấy.** Không thu hồi bản copy đã ra ngoài.
5. **Vô hiệu hóa key cũ khi còn backup cần khôi phục.**
6. **Hủy vật liệu khóa khi chưa biết blast radius và legal hold.**
7. **Lưu DEK hoặc KEK plaintext trong config, log, ticket, Git hoặc CI artifact.**
8. **Chỉ mã hóa ở disk nhưng API trả toàn bộ dữ liệu sai tenant.**
9. **Tự dùng encryption như lý do giữ dữ liệu quá hạn.**
10. **Cho mọi service dùng cùng KMS principal có quyền decrypt mọi tenant.**
11. **Dùng cùng key cho nhiều mục đích không có phân tách/đánh giá.**
12. **Không lưu key ID/version và thuật toán trong envelope.**
13. **Thay key reference mà không thay wrapped DEK thực tế.**
14. **Tự thử lần lượt mọi key khi decrypt lỗi**, che metadata corruption.
15. **Bỏ qua authentication tag hoặc AAD mismatch.**
16. **Tái sử dụng nonce với cùng khóa trong chế độ yêu cầu uniqueness.**
17. **Không bảo vệ plaintext trong luồng re-encrypt**, tạo file tạm.
18. **Không dùng CAS/ETag**, migration ghi đè cập nhật mới.
19. **Không có idempotency/checkpoint**, retry tạo trạng thái không nhất quán.
20. **Không kiểm tra quota và rate limit của KMS** trước rollout.
21. **Cho rằng automatic rotation của KMS có cùng semantics ở mọi sản phẩm.**
22. **Không xem object versions**, chỉ xác minh version hiện hành.
23. **Không kiểm tra queue/DLQ**, consumer không đọc được message mã hóa cũ.
24. **Không có key mapping cho vendor/export**, mất khả năng đối soát.
25. **Để signing key cũ còn được verifier tin sau compromise** mà không đánh giá khả năng giả mạo.
26. **Nhầm API key rotation với cryptographic key rotation.**
27. **Sửa JWKS `kid` tùy ý** mà không verify nguồn key và thuật toán.
28. **Chỉ kiểm thử encrypt mới, không thử decrypt dữ liệu cũ/backup.**
29. **Không xem dữ liệu retention-only**, nhầm khả năng decrypt với quyền dùng lại.
30. **Quên nguồn OCR, embeddings, AI output**, mất lineage và quyền.
31. **Tự tuyên bố crypto-erasure chỉ vì xóa alias hoặc disable key.**
32. **Không test access revocation**, role cũ tiếp tục decrypt.
33. **Đánh dấu rotation COMPLETE khi còn đối tượng thất bại.**
34. **Không có rollback/recovery plan** trước hành động không thể đảo ngược.
35. **Tạo security exception không thời hạn** để giữ quyền decrypt old key.
36. **Đánh giá thành công bằng số lượng khóa được rotate** thay vì coverage, quyền và khả năng khôi phục.

## 33. Bài tập thực hành: rotation khóa cho nền tảng đặt lịch

**Bối cảnh:** Một hệ thống có Spring Boot API, PostgreSQL, Redis, message broker, object storage, BI, log/trace, backup, vendor gửi thông báo và RAG chatbot. Dữ liệu được phân loại theo PUBLIC/INTERNAL/CONFIDENTIAL/SECRET, đồng thời gắn category, purpose, recipient và retention.

Hiện tại:

- Contact data được mã hóa bằng DEK trên application và KEK V1 trong KMS.
- Attachment PDF/ảnh được mã hóa bằng envelope tại object storage.
- Có bản backup định kỳ chứa ciphertext từ nhiều tháng trước.
- Một số worker chưa được cập nhật SDK, có thể chỉ biết key ref V1.
- Vendor đã nhận vài bản export có khóa hoặc cơ chế bảo vệ riêng.
- Search index lưu OCR/chunks dẫn xuất từ attachment.
- Một key admin có quyền vừa quản trị key vừa giải mã dữ liệu.
- Đội bảo mật yêu cầu thay KEK V1 bằng V2; không có bằng chứng compromise ban đầu.
- Một số record đã hết purpose và đang chờ deletion; một nhóm có legal hold cụ thể.
- Trong diễn tập, 2% object rewrap lỗi do metadata AAD và có 1 worker tiếp tục encrypt bằng V1.

### Nhiệm vụ 1 — Khái niệm và mô hình khóa

Vẽ cây Root/KEK/DEK và encrypted envelopes. Giải thích sự khác nhau giữa chuyển `current_encrypt_key`, rewrap DEK và re-encrypt data bằng DEK mới. Nêu lý do không được hủy V1 ngay.

### Nhiệm vụ 2 — Inventory

Lập bảng `key_ref`, owner, purpose, classification, algorithm suite, region, allowed principals, dependent assets, backup refs, state và policy version. Đánh dấu những bản sao chưa đủ bằng chứng.

### Nhiệm vụ 3 — Rotation policy

Thiết kế YAML có `key_group`, `rotation_strategy`, `new_writes`, `migration`, `read_old`, `retirement_conditions`, `approvals`, `retention_checks`, `audit`. Không tự đặt hạn pháp lý chung.

### Nhiệm vụ 4 — Luồng ghi và đọc

Viết pseudocode tạo envelope, lưu key ref, nonce, AAD, wrapped DEK, ciphertext và tag; luồng decrypt kiểm tra identity/purpose/record trước khi dùng KMS.

### Nhiệm vụ 5 — Migration an toàn

Thiết kế batch rewrap V1→V2 với compare-and-swap, checkpoint, idempotency, KMS throttling, verification và trạng thái PARTIAL khi lỗi. Mô tả cách xử lý worker còn encrypt V1.

### Nhiệm vụ 6 — Khi nào phải re-encrypt?

Giả lập tình huống phát hiện DEK của một tenant bị lộ. Giải thích vì sao rewrap dưới KEK V2 chưa đủ; thiết kế phạm vi re-encrypt, điều tra ciphertext đã bị lấy và cách xử lý incident.

### Nhiệm vụ 7 — Backup và data retention

Xác định bản backup còn phụ thuộc V1 và phương án bảo vệ/khôi phục. Phân biệt object đang ACTIVE, RETENTION_ONLY, PENDING_DELETION và LEGAL_HOLD. Nêu tại sao rotation không được dùng để giữ dữ liệu vô thời hạn.

### Nhiệm vụ 8 — Dữ liệu dẫn xuất và vendor

Tạo data map từ primary → object versions → queue → log → BI/export → vendor → OCR/chunks/index → backup. Với mỗi nơi, xác định key ownership, authorization, retention và evidence cần theo dõi.

### Nhiệm vụ 9 — IAM và SoD

Phân chia role application, key admin, rotation executor, auditor, incident responder và backup operator. Tách quyền create/rotate/decrypt/schedule deletion; đề xuất JIT và break-glass theo phạm vi.

### Nhiệm vụ 10 — JWT/TLS đối chiếu

Thiết kế rollover của signing key JWT với `kid`, trusted JWKS, khoảng overlap và phương án revoke khi compromise. Giải thích vì sao nó khác rotation KEK cho dữ liệu at rest.

### Nhiệm vụ 11 — Test suite

Lập ít nhất **15 tests**, bao gồm writer drift, V1 read, V2 write, AAD sai, tamper, key ref không biết, data race, CAS, KMS outage/throttling, backup restore, RAG ACL, vendor, log canary, retirement guard và compromise.

### Nhiệm vụ 12 — Sự cố và KPI

Viết runbook cho trường hợp 2% rewrap lỗi, worker V1 chưa cập nhật và một lần thử disable V1 làm backup restore fail. Đưa ra điều kiện dừng, khôi phục đọc an toàn, xác minh dependency và KPI về coverage, key usage, decrypt failures, old-key backlog.

### Gợi ý hướng giải

- **Key ref, wrapped DEK và data ciphertext là các phần khác nhau**, không chỉ sửa ref.
- Rewrap có thể phù hợp khi muốn đổi KEK mà giữ DEK, nhưng nếu **DEK bị lộ** cần xem re-encrypt bằng DEK mới.
- **New writes V2 + dual-read có thời hạn + migration + verification + retirement review** là mô hình hữu ích cho rotation định kỳ.
- Không disable/delete V1 khi còn backup, object versions hoặc recipients có phụ thuộc chưa kiểm tra.
- Không log plaintext/key, không cấp quyền `decrypt_all` để xử lý lỗi cho nhanh.
- Mã hóa không thay authorization, purpose minimization hoặc deletion.
- Khi không đủ bằng chứng, ghi **PARTIAL/PENDING_REVIEW**, không khai báo COMPLIANT.

## 34. Checklist nghiệm thu key rotation

- [ ] Key có owner, purpose, scope, classification và policy version.
- [ ] Đã phân biệt loại key: KEK, DEK, signing key, HMAC secret, TLS credential.
- [ ] Lịch/trigger rotation dựa trên rủi ro và yêu cầu được xác minh.
- [ ] Hiểu đúng behavior của KMS automatic/manual rotation theo sản phẩm.
- [ ] Có key dependency map tới primary, replicas, object versions, vendor và backup.
- [ ] Chọn chiến lược rewrap/re-encrypt phù hợp, không đồng nhất hai thao tác.
- [ ] New writes dùng key mới theo encryption metadata thực tế.
- [ ] Readers chọn key dựa trên verified envelope metadata và authorized scope.
- [ ] Có key/schema/source/policy versions riêng, không trộn lẫn.
- [ ] AEAD, nonce và AAD tuân suite/thư viện đáng tin.
- [ ] Không lộ DEK/KEK/plaintext trong source, CI, logs, traces hoặc incident artifacts.
- [ ] Có quyền IAM tối thiểu và tách key admin, executor, application, auditor.
- [ ] Actor, tenant, purpose, field, record và recipient được kiểm tra trước decrypt/share.
- [ ] Migration có dry run, batch, CAS/conditional writes, idempotency và checkpoints.
- [ ] Có tests old-read/new-write, tamper, AAD, schema drift và KMS outage.
- [ ] KMS throttling, latency và chi phí được giám sát khi chuyển đổi.
- [ ] Object versions, queue/DLQ, cache, ETL, vendor và dữ liệu dẫn xuất được xem xét.
- [ ] Retention và legal hold được kiểm tra, không hủy key làm mất dữ liệu phải giữ.
- [ ] Backup/restore được thử với key version đang phụ thuộc trước retirement.
- [ ] Signing/JWT/TLS/HMAC dùng quy trình riêng đúng loại khóa.
- [ ] Incident rotation khác lịch rotation định kỳ và có triage/containment.
- [ ] Đã xử lý quyền/credential liên quan khi khóa có dấu hiệu compromise.
- [ ] Key retirement/destruction có phê duyệt, dependency check và chứng cứ riêng.
- [ ] PARTIAL/UNKNOWN dependencies không tự được tính thành VERIFIED.
- [ ] Audit chỉ giữ metadata phù hợp, không copy key material hoặc raw payload.
- [ ] Có kế hoạch xử lý khi rollback code nhưng không thể rollback key destruction.
- [ ] Monitoring nhận diện writer dùng old key và decrypt usage không giải thích được.
- [ ] Sau rotation, vẫn thực thi minimization, deletion, classification và access control.

**Ghi nhớ:** *Key rotation* là **quản trị có kiểm chứng việc chuyển từ khóa/vật liệu khóa cũ sang mới và xử lý các phụ thuộc**. Đổi alias hoặc bật automatic rotation **không đồng nghĩa re-encrypt toàn bộ dữ liệu**. Cần phân biệt **KEK rewrap** với **DEK/data re-encryption**, dùng envelope metadata có version, giữ **old-read/new-write** có kiểm soát, kiểm tra đúng quyền trước decrypt và verify bản sao/backup trước key retirement. Nếu khóa từng bị lộ, rotation không thể thu hồi dữ liệu đã được sao chép hoặc đọc. Mã hóa và vòng đời khóa phải đi cùng **phân loại, mục đích xử lý, giới hạn chia sẻ, retention, xóa dữ liệu và kiểm chứng end-to-end**, không thay thế những kiểm soát ấy.
