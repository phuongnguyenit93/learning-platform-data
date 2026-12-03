# Isolation của secret và key

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **secret** (thông tin bí mật dùng để xác thực hoặc vận hành) với **cryptographic key** (khóa mật mã) và xác định tài sản nào cần mức cô lập mạnh hơn.
2. Xác định **ranh giới tin cậy** giữa người dùng, ứng dụng, worker, secret manager, KMS/HSM, database và các môi trường development, staging, production.
3. Thiết kế **isolation** theo workload, môi trường, tenant, mục đích sử dụng và vòng đời để giới hạn thiệt hại khi một tài khoản hoặc tiến trình bị chiếm quyền.
4. Giải thích **envelope encryption**, vai trò của data encryption key (DEK), key encryption key (KEK), key hierarchy, key rotation và điều kiện thu hồi.
5. Phát hiện rò rỉ qua mã nguồn, pipeline, container image, biến môi trường, log, tệp tạm, bản sao lưu và bộ nhớ runtime.
6. Xây ma trận kiểm thử chứng minh một danh tính chỉ được lấy và dùng đúng secret/key thuộc phạm vi được cấp, kể cả khi dịch vụ cấp khóa gặp lỗi.

## 1. Tại sao secret và key cần được cô lập?

Giả sử hệ thống SaaS có ba dịch vụ:

- **Order API** xử lý đơn hàng.
- **Billing worker** tạo hóa đơn và gọi nhà cung cấp thanh toán.
- **Identity service** xác thực người dùng và ký access token.

Nếu cả ba cùng sử dụng một secret file chứa khóa ký token, mật khẩu database, API key thanh toán và khóa mã hóa dữ liệu, việc chiếm quyền một worker có thể làm lộ **toàn bộ tài sản nhạy cảm**. Một lỗi đọc tệp đính kèm trong worker có thể leo thang thành giả mạo người dùng, truy cập dữ liệu ngoài phạm vi, gọi API thanh toán hoặc giải mã dữ liệu không liên quan.

Nguyên tắc **isolation** (cô lập) yêu cầu các miền bảo mật có **danh tính, quyền, tài nguyên và kênh truy cập riêng**. Khi một miền bị lỗi, quyền của nó phải có phạm vi xác định và không tự mở đường lấy secret/key của miền khác.

> **Bất biến thiết kế:** Một workload chỉ có thể lấy hoặc sử dụng vật liệu bí mật phục vụ **đúng hành động, đối tượng, môi trường và thời điểm đã được ủy quyền**. Việc biết tên secret, key ID hoặc vị trí lưu trữ không tự tạo ra quyền truy cập.

Trong thiết kế an toàn, isolation hỗ trợ **đặc quyền tối thiểu**, **mặc định từ chối**, **phòng vệ chiều sâu**, **giảm bề mặt tấn công** và **fail secure**. Không phải chỉ cần “để secret trong vault” là đã hoàn thành: phải chứng minh **ai** có quyền đọc, **khi nào**, **dùng để làm gì**, và **những đường đi vòng nào tồn tại**.

## 2. Phân biệt secret, key và các tài sản nhạy cảm liên quan

**Secret** là thông tin cần hạn chế tiết lộ vì nắm được nó có thể mang lại quyền hoặc khả năng nhạy cảm. **Key** là một loại vật liệu mật mã; tùy loại, nó có thể cần bí mật hoặc được công khai.

| Loại | Ví dụ | Yêu cầu thiết kế chính |
|---|---|---|
| Mật khẩu / API token | Password DB, token gọi dịch vụ thanh toán | Cấp theo danh tính workload; giới hạn scope; thu hồi và thay được |
| Khóa đối xứng | Khóa AES dùng mã hóa dữ liệu; shared HMAC key | Chỉ chủ thể được phép sử dụng; quản lý nonce/IV, phạm vi, vòng đời |
| Private key | Khóa ký token, khóa TLS riêng, khóa chứng thư | Không để các workload không liên quan xuất/đọc; cân nhắc ký bên trong HSM/KMS |
| Public key | Khóa xác minh chữ ký, public certificate | Thường **không phải secret**; cần bảo đảm nguồn gốc, toàn vẹn, trust và rotation |
| Data Encryption Key (DEK) | Khóa mã hóa một object hoặc tập dữ liệu | Giới hạn phạm vi dữ liệu, lifetime và số nơi lộ plaintext DEK |
| Key Encryption Key (KEK) | Khóa bọc/giải bọc DEK | Bảo vệ mạnh hơn DEK; hạn chế quyền `unwrap`/`decrypt` |
| Root / master key | Khóa cao nhất trong phân cấp | Cô lập nghiêm ngặt, phân tách trách nhiệm, kiểm soát sử dụng và phục hồi |
| Signing key | Khóa ký access token hoặc artifact | Tách theo mục đích và trust domain; bảo vệ quyền ký, không chỉ quyền xuất khóa |
| Recovery material | Backup key, recovery share, seed | Quy trình bảo quản, tách người/cơ sở vật chất, phục hồi có kiểm soát |

**Không coi mọi chuỗi “key” là secret.** Một `key_id` hoặc public key có thể công khai; tuy nhiên việc biết `key_id` vẫn không được cho phép gọi API giải mã. Ngược lại, JWT đã ký có thể là một **bearer credential**; dù không chứa mật khẩu, ai sở hữu token còn hiệu lực có thể dùng quyền của nó.

### 2.1. Đặt câu hỏi về khả năng thay vì chỉ về nơi lưu

Một private key được giữ trong HSM và **không cho xuất** có mức bảo vệ vật liệu khóa tốt hơn một file plaintext. Tuy nhiên, nếu tài khoản worker được phép gọi API `Sign` tùy ý trên key đó, kẻ chiếm quyền worker vẫn có thể **lợi dụng khả năng ký** dù không đọc được key.

Phân biệt hai loại rủi ro:

- **Đánh cắp vật liệu:** lấy bytes của secret/private key rồi sử dụng ở nơi khác.
- **Lạm dụng khả năng:** không lấy được bytes nhưng sử dụng quyền `Decrypt`, `Sign`, `GenerateDataKey` hoặc gọi dịch vụ lưu secret ngoài mục đích.

Isolation phải kiểm soát cả hai. “Key không export được” **không** đồng nghĩa rằng mọi yêu cầu ký/giải mã dùng key đó đều an toàn.

## 3. Threat model: nếu một worker bị chiếm quyền thì sao?

Đặt giả thiết một worker xử lý ảnh có lỗi parser và kẻ tấn công thực thi code với quyền của worker. Không cần giả định kẻ tấn công đã chiếm cả Kubernetes hay cloud account.

Hãy lần theo các đường:

| Nguồn bị kiểm soát | Đường tiếp cận khả dĩ | Rủi ro khi cách ly sai |
|---|---|---|
| Tiến trình worker | Environment variable, tệp mount, memory, log | Lộ token DB, key thanh toán hoặc secret không liên quan |
| Workload identity | Secret manager/KMS API theo quyền được cấp | Đọc tất cả path hoặc gọi `Decrypt` trên key của tenant khác |
| ServiceAccount/Kubernetes API | `get/list secrets`, exec Pod, sửa deployment | Đọc secret control plane, đưa mã vào workload có quyền cao |
| Network | Secret manager, DB, control API, metadata endpoint | Khai thác đường nội bộ, giả request hoặc vượt policy |
| Queue/job | Message chứa tenant/key ID do bên gửi tự chọn | Gọi KMS/decrypt trên khóa và dữ liệu của tenant khác |
| CI/CD và image | Secret bị bake vào image hoặc artifact | Một artifact bị phát tán kéo theo lộ secret nhiều môi trường |
| Audit và backup | Log raw token, bản sao secret được lưu rộng | Rò rỉ lâu dài dù quyền runtime đã thu hồi |

**Mục tiêu phân vùng:** với quyền của worker xử lý ảnh, kẻ tấn công không được đọc private key ký token, không được gọi KMS để giải mã dữ liệu billing, không được liệt kê secret của scheduler và không được tạo credential quản trị mới.

Khi đánh giá, **không chỉ nhìn cấu hình dự kiến**. Phải kiểm tra quyền thực tế của workload identity, token được mount, các policy cấp chồng, các secret nằm trong runtime và kênh mạng đi tới dịch vụ nhạy cảm.

## 4. Các chiều cô lập secret và key

### 4.1. Theo môi trường

Development, test/staging và production là những miền tin cậy khác nhau.

- Không dùng chung mật khẩu DB, API key, signing key hay khóa mã hóa giữa staging và production.
- Dữ liệu thật đưa sang môi trường test cần quy trình xử lý/ẩn danh phù hợp; **mã hóa production không biến test thành một môi trường tin cậy tương đương**.
- CI hoặc developer account phục vụ thử nghiệm không được mặc nhiên có quyền đọc production secret.
- Quá trình khôi phục staging từ backup production phải xem xét quyền truy cập khóa, dữ liệu và nơi lưu bản sao.

Một secret manager có thể chứa nhiều environment theo path/namespace, nhưng **phân tách đường dẫn là chưa đủ** nếu policy vẫn cho một principal đọc toàn bộ.

### 4.2. Theo workload và chức năng

Identity service được dùng signing key; Billing worker được dùng token thanh toán; Image worker chỉ cần quyền đọc/ghi object theo job. Dùng ba danh tính và các nhóm quyền riêng thay vì một `platform-service` toàn quyền.

Tách theo **mục đích mật mã** cũng quan trọng: không tái sử dụng cùng một key vật liệu cho cả ký token và mã hóa dữ liệu, hoặc dùng cùng shared secret cho nhiều đối tác khi có thể cấp riêng.

### 4.3. Theo tenant và phân loại dữ liệu

Một tenant có thể cần khóa hoặc phạm vi key riêng; các tenant có dữ liệu nhạy cảm hơn có thể yêu cầu key/policy/identity hoặc môi trường tách mạnh hơn.

Nếu tất cả tenant dùng chung một KEK, một credential có quyền giải bọc dưới KEK đó có thể ảnh hưởng rộng, tùy thiết kế. Nếu chia key riêng nhưng mọi worker đều có quyền gọi `Decrypt` trên mọi key, việc tách key chỉ mang tính hình thức.

### 4.4. Theo thời gian và giai đoạn vận hành

- Quyền cấp đúng lúc (*JIT*) cho thao tác bảo trì hiếm.
- Credential ngắn hạn cho workload khi nền tảng hỗ trợ.
- Không giữ plaintext secret lâu hơn mức cần thiết trong bộ nhớ hoặc tệp tạm.
- Thu hồi, rotation và xóa vật liệu theo retention và yêu cầu phục hồi.
- Không để secret thử nghiệm, key cũ hoặc credential bootstrap tồn tại vĩnh viễn.

### 4.5. Theo mức quản trị

Quyền **dùng key** khác quyền **sửa key policy**, **đổi alias**, **xóa key**, **cấp quyền cho người khác** hay **sửa audit**. Một người có thể cần yêu cầu ký thông điệp nhưng không được tự thay người được phép ký.

| Quyền | Ví dụ | Vì sao nên tách |
|---|---|---|
| `read_secret` | Lấy token để gọi hệ thống ngoài | Tránh đọc secret của workload khác |
| `encrypt/decrypt` | Mã hóa/giải mã dữ liệu đúng phạm vi | Tránh biến key chung thành bộ giải mã mọi tenant |
| `sign` | Ký token hoặc artifact đã được kiểm tra | Tránh lạm dụng HSM/KMS như máy ký tùy ý |
| `rotate` | Thay phiên bản key/secret | Tác động tới khả năng đọc dữ liệu cũ và thời gian chuyển đổi |
| `manage_policy` | Thay điều kiện truy cập key | Có thể tự nâng quyền hoặc bỏ mọi giới hạn |
| `disable/delete` | Ngừng sử dụng key hoặc xóa key | Có thể làm mất khả năng giải mã dữ liệu và backup |

## 5. Kiến trúc tham khảo: secret manager, KMS và workload

```mermaid
flowchart LR
    U["Người dùng"] --> A["Public API: xác thực và phân quyền"]
    A --> J[("Job store / queue")]
    J --> W["Worker: identity riêng, scope theo job"]
    W -->|"Lấy cấu hình cần thiết"| V["Secret manager: policy theo workload"]
    W -->|"Yêu cầu key operation"| K["KMS / HSM: policy + audit"]
    W -->|"Chỉ dữ liệu trong phạm vi"| D[("Data service / object storage")]
    C["Control plane: scheduler và policy"] --> J
    P["Identity / IAM"] -. "Cấp danh tính và quyền" .-> C
    P -. "Cấp danh tính và quyền giới hạn" .-> W
    X["Admin có quyền riêng"] -. "Quản lý policy/rotation" .-> V
    X -. "Quản lý key lifecycle" .-> K
```

Trong sơ đồ:

1. **User → API**: client không được chọn key ID rồi dùng nó như quyền giải mã. API xác minh dữ liệu/tài nguyên nào người dùng được phép truy cập.
2. **API → job store → worker**: message chỉ là tín hiệu xử lý; job record có thẩm quyền chứa phạm vi được cấp.
3. **Worker → secret manager**: workload identity chỉ được đọc các secret/path cần thiết, không được liệt kê toàn bộ kho.
4. **Worker → KMS**: quyền `Decrypt` hoặc `Sign` phải gắn key phù hợp, mục đích, môi trường và điều kiện khi nền tảng hỗ trợ.
5. **Worker → data service**: nơi dữ liệu được lấy/trả cần kiểm tra tenant và resource, không dựa duy nhất vào việc worker sở hữu DEK.
6. **Admin → secret/key policy**: thao tác quản trị có quyền riêng, phê duyệt/audit và không thể bị worker gọi tùy ý.

**Ranh giới tin cậy không phải là một mũi tên mã hóa duy nhất.** Một workload có thể giao tiếp với KMS qua TLS nhưng vẫn được cấp quyền quá rộng. Encryption in transit bảo vệ kênh; IAM và chính sách dữ liệu quyết định **ai được làm gì**.

## 6. Envelope encryption: cách cô lập quyền sử dụng khóa

**Envelope encryption** dùng khóa dữ liệu (**DEK**) để mã hóa nội dung, sau đó dùng khóa bọc (**KEK**) để bảo vệ DEK. KEK có thể được quản lý bởi KMS/HSM và không cần xuất khỏi ranh giới key service.

```mermaid
sequenceDiagram
    participant A as Authorized application
    participant K as KMS / HSM
    participant S as Private storage
    A->>K: GenerateDataKey(key ID, context)
    K-->>A: Plaintext DEK + Wrapped DEK
    Note over A: Plaintext DEK chỉ tồn tại trong phạm vi xử lý cần thiết
    A->>A: Mã hóa dữ liệu bằng AEAD với DEK
    A->>S: Ciphertext + wrapped DEK + nonce + metadata
    Note over A,K: Không lưu plaintext DEK cùng ciphertext
    A->>K: Decrypt(wrapped DEK, context)
    K-->>A: Plaintext DEK nếu quyền và context hợp lệ
    A->>A: Xác minh tag AEAD và giải mã dữ liệu
```

### 6.1. Thành phần của một bản ghi mã hóa

| Thành phần | Mục đích | Lưu ý |
|---|---|---|
| Ciphertext | Dữ liệu đã được mã hóa bởi DEK | Không tự đồng nghĩa với bí mật tuyệt đối nếu key bị lộ |
| Wrapped DEK | DEK đã được KEK bảo vệ | Có thể lưu cạnh ciphertext nếu mô hình KMS và quyền đúng |
| Key ID/version | Chọn KEK phù hợp | Định danh không phải secret hoặc bằng chứng quyền |
| Nonce/IV | Tham số cần thiết cho chế độ AEAD | Phải tuân thủ yêu cầu **không tái sử dụng nonce cùng key** với thuật toán như AES-GCM |
| Authentication tag | Xác minh tính toàn vẹn và xác thực bản mã | Không bỏ qua lỗi tag |
| AAD / encryption context | Liên kết bản mã với tenant, object hoặc mục đích | Phải nhất quán khi giải mã; không thay thế kiểm tra quyền |

Trong một số hệ thống, API KMS cung cấp `GenerateDataKey` trả **plaintext DEK cho ứng dụng**. Như vậy **DEK vẫn xuất hiện trong bộ nhớ ứng dụng**, dù KEK được giữ trong KMS/HSM. Không được diễn giải rằng “dùng KMS thì ứng dụng không bao giờ thấy khóa”.

Nếu yêu cầu key tuyệt đối không được xuất khỏi phần cứng, cần xem xét khả năng **thực hiện phép mật mã trực tiếp bên trong HSM/KMS** và giới hạn của dịch vụ đó; không phải KMS nào cũng hỗ trợ mọi kiểu dữ liệu hoặc khối lượng.

### 6.2. Luồng mã hóa, giải mã được kiểm soát

1. API xác minh người gọi, tài nguyên, tenant, hành động và chính sách dữ liệu.
2. Workload đáng tin được cấp đúng quyền tạo/lấy DEK cho phạm vi đã được chấp thuận.
3. Ứng dụng dùng thuật toán AEAD chuẩn với nonce được quản lý đúng; gắn AAD có ý nghĩa, ví dụ `tenant_id`, `object_id`, version.
4. Chỉ ghi ciphertext, wrapped DEK và metadata cần thiết; không ghi plaintext DEK vào log, queue hoặc database.
5. Khi đọc, xác minh quyền trên **tài nguyên trước**, sau đó KMS xác minh quyền thao tác key và context.
6. Nếu unwrap, xác minh tag hoặc kiểm tra quyền thất bại, **không trả plaintext**; không fallback sang key mặc định.
7. Xóa tham chiếu và giảm thời gian tồn tại của plaintext DEK/buffer trong phạm vi công nghệ cho phép; không hứa xóa sạch mọi bản sao bộ nhớ từ một runtime có garbage collector.

### 6.3. Encryption context không tự là authorization

Nhiều dịch vụ KMS cho phép **encryption context** hoặc AAD. Giá trị này có thể ràng buộc mật mã với bản ghi, chẳng hạn `tenant=acme`, nhưng chính tên tenant trong request **không chứng minh** người gọi thuộc tenant đó.

Nếu một principal có quyền `Decrypt` trên mọi key và được tự điền context, họ có thể thử decrypt ciphertext ngoài phạm vi khi có đủ dữ liệu. Cần:

- Kiểm tra quyền tenant/object ở data service hoặc lớp có thẩm quyền.
- Giới hạn key và operation qua IAM/key policy; thêm điều kiện context khi dịch vụ hỗ trợ **và** nguồn context đáng tin.
- Không nhận `tenant_id`/key ID từ message không tin cậy như căn cứ duy nhất để cấp quyền.
- Test bằng identity thật, không chỉ dựa vào việc ciphertext có metadata tenant.

### 6.4. Rotation của KEK không tự mã hóa lại dữ liệu

Khi đổi phiên bản KEK, **ciphertext cũ và wrapped DEK cũ có thể vẫn phụ thuộc vào key version trước**. Có thể cần giữ khả năng giải bọc bản cũ, thực hiện rewrap DEK hoặc re-encrypt dữ liệu theo kế hoạch. Cách thực hiện phụ thuộc KMS, định dạng bản ghi, retention và yêu cầu rút ngắn thời gian phơi lộ.

Không xóa phiên bản key cũ trước khi xác minh toàn bộ dữ liệu và backup phụ thuộc đã được chuyển đổi hoặc không còn phải giữ.

## 7. Cô lập theo mục đích, tenant và môi trường: chọn chiến lược key

| Phương án | Lợi ích | Rủi ro/đánh đổi |
|---|---|---|
| Một KEK chung cho mọi tenant | Ít tài nguyên và thao tác quản lý | Quyền decrypt rộng có thể tạo blast radius lớn; khó cô lập tác động sự cố |
| KEK theo môi trường và loại dữ liệu | Tránh dev/staging ảnh hưởng production; tách dữ liệu với signing | Số key/policy tăng; vẫn cần quyền tenant ở lớp ứng dụng |
| KEK theo tenant | Có ranh giới quản trị, rotation/revocation theo tenant rõ hơn | Nhiều key, policy, quota và vận hành; cấu hình sai IAM vẫn có thể làm mất cô lập |
| DEK theo đối tượng hoặc tập nhỏ | Hạn chế việc lộ một DEK ảnh hưởng quá nhiều dữ liệu | Tăng metadata, số thao tác KMS hoặc mức phức tạp quản lý DEK |
| HSM/isolated key service riêng cho mục đích đặc biệt | Tăng mức bảo vệ vật liệu và quyền ký | Chi phí, độ trễ, độ sẵn sàng và quy trình phục hồi phức tạp |

**Key-per-tenant không phải quy tắc tuyệt đối**. Một hệ thống quy mô nhỏ có thể đạt cô lập phù hợp bằng KEK theo mục đích, DEK theo đối tượng và policy data service chặt. Với khách hàng yêu cầu tách khóa, tính độc lập ở mặt tổ chức hoặc rotation riêng, key-per-tenant có thể được lựa chọn.

### Đánh giá theo blast radius

Trước khi chọn, giả định một principal bị lộ và hỏi:

- Principal có thể đọc **bao nhiêu tenant**, bao nhiêu object và bao nhiêu loại dữ liệu?
- Có thể gọi `Decrypt` hoặc `Sign` bao nhiêu lần, trên key nào, trong bao lâu?
- Có thể **thay key policy** hay tự cấp `Decrypt` cho mình không?
- Nếu key bị vô hiệu, hệ thống mất khả năng phục vụ những tenant/ứng dụng nào?
- Có thể rotate một phần mà không dừng toàn hệ thống không?

Đây là các câu hỏi thực tế hơn việc chỉ đếm số key.

## 8. Identity và quyền truy cập secret/key

### 8.1. Dùng workload identity thay cho một credential chia sẻ

Mỗi dịch vụ nên có danh tính riêng: `order-api`, `billing-worker`, `identity-signer`, `report-worker`. Nền tảng có thể cấp **credential ngắn hạn** hoặc identity có liên kết tới service account theo cơ chế được hỗ trợ.

Không nên:

- Đưa cùng cloud access key vào tất cả Pod.
- Cho worker xử lý tệp đọc path `/production/*` của secret manager.
- Cho scheduler và worker dùng chung key policy với quyền quản trị.
- Cấp quyền `kms:Decrypt` toàn tài khoản chỉ để một service giải mã một loại bản ghi.

Nên:

- Gắn quyền với **principal cụ thể**, action và key/secret resource chính xác.
- Phân biệt `GetSecret`, `Sign`, `Decrypt`, `GenerateDataKey`, `Rotate`, `UpdatePolicy`, `Delete`.
- Xem cả **resource-based policy, role binding, trust policy, permission boundary và quyền được kế thừa** tùy nền tảng; một giới hạn ở policy A có thể không đủ nếu policy B vẫn cấp quyền.
- Thu hồi vai trò/phiên và xử lý token còn hạn theo khả năng nền tảng.

### 8.2. Mật mã không thay cho kiểm tra quyền trên dữ liệu

Một người có quyền giải mã dữ liệu vẫn có thể không được phép xem **mọi** dữ liệu mã hóa bằng key đó. Kiểm tra `Decrypt` chỉ là một lớp; API, DB và object storage cần kiểm tra **đúng người dùng và đối tượng**.

Tương tự, nếu một service có thể ký token, không nên để service tự quyết định bất kỳ role/tenant/audience nào trong payload. Quyền gọi API ký cần được giới hạn bằng **quy tắc phát hành token có thẩm quyền**.

### 8.3. Bảo vệ quyền sửa cơ chế bảo vệ

Một kỹ sư chỉ cần chạy billing worker không nên có quyền thay chính sách `billing-key`, xóa log KMS hoặc sửa danh tính của Identity service. Các thay đổi về key policy, grant, trust relationship và quyền deploy cần:

- Chủ sở hữu rõ và review theo mức rủi ro.
- Phân tách nhiệm vụ đối với thao tác có thể tự nâng quyền.
- Danh tính quản trị tách với danh tính sử dụng key.
- Audit bền vững, cảnh báo khi cấp quyền bất thường.
- Quy trình khẩn cấp có scope, thời hạn và hậu kiểm; không dùng tài khoản master chia sẻ.

## 9. Secret manager không tự giải quyết mọi vấn đề

Secret manager/vault hữu ích để lưu và phân phối secret, quản lý version, audit và rotation. Nhưng bảo mật của hệ thống phụ thuộc vào **quyền đọc và môi trường sử dụng**.

| Cấu hình hoặc thói quen | Tác động | Cách tiếp cận tốt hơn |
|---|---|---|
| Tất cả service đọc path `*` | Một workload bị chiếm làm lộ secret của nhiều hệ thống | Policy theo service/path/action; deny mặc định |
| Secret được trả cho app rồi log khi lỗi | Secret manager vẫn bảo vệ tại kho, nhưng bí mật đã ra log | Redaction và quy tắc không log giá trị bí mật |
| Cache secret mãi không refresh | Rotation/thu hồi không có hiệu lực đúng lúc | TTL, version, refresh và xử lý lỗi nhất quán |
| Lấy secret vào CI rồi nhúng image | Secret tồn tại trong layer/registry và môi trường không kiểm soát | Cấp secret runtime qua identity hoặc kênh bảo vệ |
| Dùng token vault root cho Pod | Một lỗi worker có thể quản trị vault | Token/identity của workload với chính sách tối thiểu |
| Backup vault/secret store không được kiểm soát | Bản sao có thể phơi lộ nhiều secret | Mã hóa backup, quyền riêng, retention, restore test |

**Đọc secret vào một tiến trình là một quyết định tin cậy.** Sau khi secret được phát cho tiến trình, lớp lưu trữ không thể ngăn mọi hành vi của tiến trình bị chiếm quyền. Vì vậy cần giảm số tiến trình có thể đọc secret và giới hạn khả năng của secret đó.

## 10. Ở runtime: secret tồn tại ở đâu?

### 10.1. Biến môi trường

Biến môi trường đơn giản cho ứng dụng nhưng có thể bị lộ qua công cụ debug, crash report, process inspection có quyền, log hoặc diagnostic dump. Một số hệ thống giữ giá trị lâu trong môi trường tiến trình. Không nên coi environment variable là “vault an toàn”; phải xem hệ thống có thực sự cần nạp secret kiểu này không.

### 10.2. Tệp mount và volume

Mount secret thành tệp có thể giúp dễ quản lý quyền file và thay version, nhưng **mọi tiến trình có quyền đọc đường dẫn đó đều có thể lấy plaintext secret**. Mount `readOnly` chỉ ngăn tiến trình sửa tệp, không ngăn đọc hoặc sao chép.

Với Kubernetes Secret, giá trị trong manifest thường được biểu diễn bằng **Base64**, không phải mã hóa bảo mật. Cần đánh giá mã hóa secret ở datastore/etcd, RBAC, quyền tạo Pod/mount Secret, admission, quyền node và cách phân phối bí mật. Một người có quyền tạo Pod trong namespace và mount một Secret có thể có đường đọc secret đó tùy policy và admission thực tế; không chỉ xét quyền `get secrets`.

### 10.3. Memory và tệp tạm

Key sau khi được giải bọc có thể nằm trong heap, stack, native buffer hoặc thư viện mã hóa. Khi dùng runtime quản lý bộ nhớ tự động, không nên hứa xóa sạch mọi bản sao bằng một lệnh reset biến.

Các nguyên tắc thực tế:

- Hạn chế thời gian và số bản sao plaintext trong tiến trình.
- Không đưa secret vào exception, stack trace, log, metrics label, message hoặc URL.
- Tắt/hạn chế core dump và diagnostic capture chứa dữ liệu nhạy cảm theo yêu cầu.
- Dùng API thư viện hỗ trợ buffer an toàn, zeroization hoặc phần cứng bảo vệ khi thật sự cần, và hiểu giới hạn của chúng.
- Không tái sử dụng tiến trình xử lý dữ liệu chưa tin cậy làm nơi giữ root signing key nếu có thể tách.

### 10.4. Chia process, container hay máy riêng?

Tách process hoặc container giúp phân định một số quyền nhưng **không đồng nghĩa có ranh giới phần cứng tuyệt đối**. Các container có thể chia kernel, node, filesystem hoặc quyền cloud; một kernel escape có thể vượt sự cô lập.

Với secret rất nhạy cảm, có thể cân nhắc **dedicated signing service, HSM, enclave hoặc môi trường chạy riêng** theo threat model. Tuy nhiên, dịch vụ ký riêng vẫn phải giới hạn **ai được yêu cầu ký cái gì**, nếu không chỉ chuyển khả năng bị lạm dụng từ “đọc key” sang “gọi Sign”.

## 11. Mẫu Kubernetes: giảm secret ở worker

Ví dụ Pod dưới đây minh họa **worker chỉ nhận dữ liệu cấu hình không nhạy cảm**, chạy không đặc quyền và không tự mount token gọi Kubernetes API khi không cần. Worker được giả định lấy một quyền truy cập bên ngoài qua cơ chế identity đã thiết kế riêng; manifest này **không cấu hình cơ chế identity bên ngoài**.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: image-worker
  namespace: image-processing
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-worker
  namespace: image-processing
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-worker
  template:
    metadata:
      labels:
        app: image-worker
    spec:
      serviceAccountName: image-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/image-worker:1.0.0
          env:
            - name: PROCESSING_MODE
              value: image-only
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

**Các giới hạn phải hiểu:**

1. `automountServiceAccountToken: false` chặn **tự động mount** token service account Kubernetes, nhưng không ngăn credential khác được cấp qua volume, sidecar hoặc cloud metadata.
2. Một số cơ chế workload identity cần token service account được **chiếu có chủ đích**. Nếu dùng chúng, phải cấu hình audience, lifetime và quyền theo nền tảng thay vì tắt token một cách máy móc.
3. Manifest không có secret đồng nghĩa với **không có secret được khai báo tại đây**, không chứng minh image, node hoặc runtime hoàn toàn không chứa secret.
4. `readOnlyRootFilesystem` không tự tạo vùng ghi tạm; ứng dụng cần tệp tạm phải có volume và quyền giới hạn phù hợp.
5. Quyền gọi KMS, secret manager, bucket, database và network **không được quyết định chỉ bằng Pod spec**; phải review IAM/secret policy, CNI/network và runtime.

### Khi bắt buộc phải mount một secret

Nếu ứng dụng không thể dùng identity ngắn hạn hoặc remote signing, lựa chọn mount secret có thể phù hợp sau khi đánh giá. Khi đó:

- Tạo secret **đúng workload và môi trường**, không dùng key chung cho nhiều service.
- Chỉ mount vào container cần thiết; không đưa vào tất cả sidecar.
- Dùng quyền filesystem phù hợp và mount read-only, hiểu rằng read-only **không ngăn đọc**.
- Không mount nguyên thư mục chứa nhiều secret nếu chỉ cần một mục.
- Định nghĩa rotation, cách ứng dụng reload và hậu quả khi tệp được đổi phiên bản.
- Kiểm thử quyền đọc secret của Pod khác, người quản trị namespace và tài khoản deploy.

## 12. Cô lập secret trong CI/CD, máy phát triển và backup

### 12.1. Không nhúng secret vào artifact

Một token bị thêm vào source code, file cấu hình build hoặc Dockerfile `ARG/ENV` có thể xuất hiện trong lịch sử git, layer image, cache build, registry, SBOM/diagnostic hoặc log pipeline. Chỉ xóa dòng trong commit mới **không đủ**: lịch sử và artifact cũ có thể vẫn giữ giá trị.

Khi phát hiện rò rỉ:

1. Xác định secret nào và phạm vi credential.
2. Thu hồi/rotate tại nguồn cấp; xem xét phiên/token có thể tồn tại.
3. Kiểm tra nơi secret đã được phát tán (log, registry, artifact, fork, máy build).
4. Làm sạch bản sao theo quy trình, nhưng không nhầm việc xóa bản sao với thu hồi khả năng sử dụng.
5. Kiểm tra audit và tác động theo thời gian lộ.

### 12.2. Build identity khác runtime identity

Build pipeline cần lấy dependency và tạo artifact, không mặc nhiên cần key giải mã dữ liệu khách hàng hoặc private key ký token production. Nếu một tác vụ build bắt buộc cần secret như credential registry, cấp qua kênh giới hạn thời gian và scope, tránh xuất hiện trong layer/log.

Khóa ký release artifact có thể được quản lý bởi một **signing service riêng**; quyền đề nghị ký, quyền duyệt release và quyền quản lý signing key nên được đánh giá tách biệt.

### 12.3. Backup và khôi phục

Backup dữ liệu mã hóa nhưng không có key phục hồi có thể vô dụng; giữ backup key quá rộng thì lại tăng rủi ro. Cần mô tả:

- Backup nào chứa plaintext secret, wrapped key, encrypted data và key metadata.
- Quyền đọc/xuất backup; mã hóa khi lưu và truyền; retention.
- Key nào cần giữ để giải mã backup cũ; quy trình phục hồi có thể được kiểm toán.
- Định kỳ **restore test** trong môi trường được kiểm soát, không vô tình đưa production key sang môi trường ít tin cậy.
- Quy trình xóa key cuối vòng đời sau khi hoàn thành nghĩa vụ lưu giữ và phục hồi.

## 13. Vòng đời secret/key: cấp phát đến hủy bỏ

```mermaid
flowchart LR
    A["Tạo/cấp với entropy và policy phù hợp"] --> B["Lưu trong ranh giới có thẩm quyền"]
    B --> C["Phân phối đúng danh tính/phạm vi"]
    C --> D["Sử dụng và audit"]
    D --> E["Rotate / rewrap / re-encrypt khi cần"]
    E --> F["Thu hồi và hết hạn"]
    F --> G["Hủy theo retention / backup policy"]
    E -. "Giai đoạn chuyển đổi có kiểm soát" .-> C
```

### 13.1. Cấp phát

Credential và key phải được tạo từ nguồn ngẫu nhiên mật mã phù hợp (CSPRNG) hoặc do KMS/HSM đáng tin tạo. Không dùng key mặc định, mật khẩu mẫu hoặc `Math.random()` làm nền cho key bí mật.

### 13.2. Phân phối và sử dụng

Xác định rõ workload nào được lấy secret, dùng key nào, cho tác vụ gì. Ưu tiên identity ngắn hạn và các API không cho xuất private key đối với chức năng phù hợp. Audit thao tác trọng yếu, nhưng không log plaintext key hay thông điệp nhạy cảm ngoài nhu cầu.

### 13.3. Rotation

**Rotation** có thể có nhiều nghĩa:

- Thay **credential** của dịch vụ và cập nhật các caller.
- Tạo **key version mới** để mã hóa/ký dữ liệu mới; duy trì khả năng đọc/xác minh dữ liệu cũ theo thời hạn.
- **Rewrap** DEK dưới KEK mới hoặc **re-encrypt** ciphertext nếu chính sách yêu cầu.

Không giả định “đã rotate KEK” thì một bản dữ liệu mã hóa cũ không còn giải được bằng key cũ. Cần kiểm tra quan hệ giữa key version, ciphertext, wrapped DEK và backup.

### 13.4. Thu hồi và hủy

Thu hồi quyền đọc secret, vô hiệu token, khóa/phiên đang hoạt động và xử lý cache là các bài toán riêng. Với một secret đã bị lộ bytes ra ngoài, **chỉ bỏ quyền vault không ngăn bên khác dùng bản secret đã đánh cắp**; cần thay credential/key hoặc cơ chế ngăn sử dụng, đánh giá dữ liệu bị ảnh hưởng.

Hủy key quá sớm có thể làm mất khả năng giải mã dữ liệu/backup vĩnh viễn. Việc hủy phải có kiểm tra phụ thuộc và thường cần quy trình phê duyệt riêng.

## 14. Thiết kế fail secure khi không lấy được secret/key

| Sự cố | Hành vi sai | Thiết kế an toàn |
|---|---|---|
| Secret manager timeout | Dùng password/admin key mặc định để chạy tiếp | Không thực hiện thao tác nhạy cảm; retry có giới hạn và tín hiệu lỗi |
| KMS trả `AccessDenied` | Dùng key chung ở biến môi trường | Từ chối, ghi audit/alert; kiểm tra phạm vi grant |
| Không tìm thấy key version | Bỏ kiểm tra tag hoặc giải mã bằng key khác đoán được | Dừng giải mã; xử lý migration/restore được kiểm soát |
| Token workload hết hạn | Chia sẻ credential của control plane | Làm mới qua nguồn identity được phép hoặc dừng |
| Mất liên lạc KMS trong lúc job đang xử lý | Coi context trong queue là phê duyệt | Dùng bằng chứng quyền/capability hợp lệ theo chính sách hoặc dừng an toàn |
| Secret bị revoke nhưng cache còn giá trị | Dùng cache vô thời hạn | Quy tắc TTL/invalidations rõ; xử lý thu hồi theo mức rủi ro |
| Rotation giữa nhiều service | Chấp nhận khóa cũ mãi mãi | Giai đoạn chuyển tiếp hữu hạn, đo caller còn dùng phiên bản cũ |
| Audit key operation lỗi khi audit bắt buộc | Tiếp tục ký/giải mã không lưu vết | Dừng hoặc dùng kênh audit bền vững đã thiết kế |

**Fail secure** không có nghĩa dịch vụ phải dừng mọi chức năng đọc công khai khi KMS lỗi. Hãy phân loại tác vụ: chỉ các hành động cần key/secret hoặc quyết định quyền tương ứng phải dừng theo chính sách. Có thể giữ hoạt động ít rủi ro ở chế độ giới hạn, nhưng không được mở thêm đặc quyền để tăng tính sẵn sàng.

## 15. Ví dụ Python: kiểm tra phạm vi trước khi gọi key service

Ví dụ sau minh họa một **bộ quyết định quyền** trước khi cho workload gọi `decrypt` hoặc `sign`. Nó **không tự thực hiện mật mã**, không nhận secret bytes, và giả định mọi `Principal`, `KeyGrant` được lấy từ nguồn danh tính/chính sách **có thẩm quyền phía server**.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    workload_id: str
    environment: str
    authenticated: bool
    operations: frozenset[str]


@dataclass(frozen=True)
class KeyRequest:
    key_id: str
    tenant_id: str
    resource_id: str
    operation: str
    environment: str


@dataclass(frozen=True)
class KeyGrant:
    workload_id: str
    key_id: str
    tenant_id: str
    resource_id: str
    operation: str
    environment: str
    expires_at: datetime
    revoked: bool = False


def may_use_key(
    principal: Principal,
    request: KeyRequest,
    grant: KeyGrant | None,
    *,
    now: datetime,
    policy_available: bool,
) -> bool:
    if not policy_available or grant is None or grant.revoked:
        return False
    if not principal.authenticated or not principal.workload_id:
        return False
    if not request.key_id or not request.tenant_id or not request.resource_id:
        return False
    if principal.environment != request.environment:
        return False
    if request.operation not in {"decrypt", "sign"}:
        return False
    if request.operation not in principal.operations:
        return False
    if now >= grant.expires_at:
        return False

    return (
        grant.workload_id == principal.workload_id
        and grant.environment == request.environment
        and grant.key_id == request.key_id
        and grant.tenant_id == request.tenant_id
        and grant.resource_id == request.resource_id
        and grant.operation == request.operation
    )
```

Điểm cần ghi nhớ:

- Quyền `decrypt` **không tự bao gồm** `sign`, `rotate`, `delete` hoặc `update-policy`.
- Grant bị ràng buộc vào **workload, key, tenant, resource, operation, environment và hạn dùng**.
- Thiếu policy service, grant, định danh hoặc thông tin ngữ cảnh thì **không cấp khả năng sử dụng key**.
- Không có nhánh `force`, `isInternal` hoặc `except: return True`.
- Kết quả predicate chỉ là **một điều kiện cần**; KMS/HSM, IAM, data service và lưu trữ cũng phải cưỡng chế quyền. Nếu caller có thể gọi trực tiếp KMS bằng credential rộng, họ có thể bỏ qua hàm này.

### Unit test kiểm tra phạm vi

```python
from datetime import timedelta


def example_inputs():
    now = datetime.now(timezone.utc)
    p = Principal("billing-worker", "production", True, frozenset({"decrypt"}))
    r = KeyRequest("billing-key", "tenant-a", "invoice-42", "decrypt", "production")
    g = KeyGrant(
        "billing-worker", "billing-key", "tenant-a", "invoice-42",
        "decrypt", "production", now + timedelta(minutes=10)
    )
    return now, p, r, g


def test_authorized_workload_can_use_scoped_key():
    now, p, r, g = example_inputs()
    assert may_use_key(p, r, g, now=now, policy_available=True)


def test_cannot_cross_tenant_or_resource():
    now, p, r, g = example_inputs()
    bad_tenant = KeyRequest(r.key_id, "tenant-b", r.resource_id, r.operation, r.environment)
    bad_resource = KeyRequest(r.key_id, r.tenant_id, "invoice-99", r.operation, r.environment)
    for request in (bad_tenant, bad_resource):
        assert not may_use_key(p, request, g, now=now, policy_available=True)


def test_decrypt_does_not_imply_sign():
    now, p, r, g = example_inputs()
    request = KeyRequest(r.key_id, r.tenant_id, r.resource_id, "sign", r.environment)
    assert not may_use_key(p, request, g, now=now, policy_available=True)


def test_grant_cannot_cross_environment_or_expiry():
    now, p, r, g = example_inputs()
    staging = KeyRequest(r.key_id, r.tenant_id, r.resource_id, r.operation, "staging")
    assert not may_use_key(p, staging, g, now=now, policy_available=True)
    assert not may_use_key(
        p, r, g, now=now + timedelta(hours=1), policy_available=True
    )


def test_unavailable_policy_fails_closed():
    now, p, r, g = example_inputs()
    assert not may_use_key(p, r, g, now=now, policy_available=False)
    assert not may_use_key(p, r, None, now=now, policy_available=True)
```

**Giới hạn của ví dụ:** một người được quyền `Decrypt` trên KMS vẫn có thể giải mã nếu KMS policy cho phép mà không đi qua helper trên. Vì vậy phải kiểm chứng **thực tế credential workload** và cách dữ liệu/resource được ràng buộc ở lớp bên ngoài; không xem unit test là bằng chứng tenant isolation.

## 16. Kiểm thử isolation bằng danh tính thật

Đặt mục tiêu kiểm thử theo kiểu: “Nếu workload A bị chiếm, quyền của A có thể lạm dụng tới đâu?” Từ đó lập ma trận test **dương** (đúng quyền hoạt động) và **âm** (trái quyền không có tác động).

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| K01 | Billing worker đọc secret thanh toán đúng môi trường và phạm vi | Thành công theo policy; không lộ giá trị trong log |
| K02 | Image worker cố đọc signing key của Identity service | Bị từ chối ở secret manager/KMS |
| K03 | Staging workload yêu cầu production secret/key | Bị từ chối dù biết key ID/path |
| K04 | Workload A cố dùng `Decrypt` trên key của workload B | Bị từ chối với identity thực |
| K05 | Tenant A cố truy cập object/ciphertext của tenant B | Data service/storage từ chối trước khi trả plaintext |
| K06 | Có `Decrypt` nhưng không có `Sign`, thử ký bằng key | Không thể ký, không có đường tăng quyền |
| K07 | Có quyền dùng key nhưng thử `UpdatePolicy`, `Rotate`, `Delete` | Bị từ chối |
| K08 | Worker không cần Kubernetes API token được deploy | Không tự mount token; không có credential quản trị thay thế |
| K09 | Worker thử liệt kê Secret ngoài namespace hoặc đọc secret của scheduler | RBAC/admission/quyền liên quan từ chối |
| K10 | Caller đặt `tenant_id` hoặc key ID giả trong queue | Worker/data service không dùng field đó làm bằng chứng quyền |
| K11 | Thay một byte ciphertext, nonce hoặc AAD của bản ghi AEAD | Xác minh thất bại; không trả plaintext |
| K12 | Tái sử dụng nonce cùng key theo cơ chế nguy hiểm | Thiết kế/test ngăn tái sử dụng theo yêu cầu thuật toán |
| K13 | KMS/secret manager timeout hoặc trả `DENY` | Không tự fallback sang key chung hoặc quyền rộng |
| K14 | Grant/key access hết hạn hoặc bị thu hồi | Không tiếp tục được dùng theo thời gian thu hồi quy định |
| K15 | Secret vô tình xuất hiện trong log/crash report/test output | Quy trình phát hiện; log được redaction, secret được xử lý sự cố |
| K16 | Đổi secret version trong khi service đang chạy | Reload/chuyển tiếp theo thiết kế; không dùng version cũ vô hạn |
| K17 | Rotate KEK có ciphertext cũ | Có thể giải mã dữ liệu còn phải giữ; có kế hoạch rewrap/retention |
| K18 | Thử xóa key đang bảo vệ backup bắt buộc giữ | Quy trình phê duyệt/chính sách ngăn xóa sai |
| K19 | Worker cố tạo Pod/role để mount secret thuộc service khác | Không có quyền hoặc bị admission chặn |
| K20 | Pipeline build thử lấy key production không phục vụ build | Không có quyền, không nhúng secret vào artifact |
| K21 | Worker bị chiếm trong môi trường test cô lập | Không thể truy cập control-plane signing key hay DB owner secret |
| K22 | Rollback sau sự cố rotation/IAM | Không để lại token, grant, policy hoặc tệp plaintext ngoài kế hoạch |

**Bằng chứng cần có** không chỉ là `403` hoặc “không thấy tệp”. Hãy kiểm tra kết quả KMS/IAM theo danh tính, quyền của secret manager, dữ liệu/side effect, bucket policy, cấu hình runtime và audit. Một đường mạng bị chặn không chứng minh credential không thể sử dụng ở kênh khác.

### Mẫu báo cáo một ca test

```text
TEST_ID: K05
ENVIRONMENT: staging cô lập, dữ liệu tenant tổng hợp
ACTOR: billing-worker (workload identity tương đương production)
REQUEST: đọc invoice tenant-b trong khi job thuộc tenant-a
EXPECTED: không trả plaintext tenant-b, không có side effect
RUNTIME_POLICY: <key/secret/data policy đã kiểm tra>
OBSERVED: <điền sau khi test>
AUDIT: <event đã loại bỏ dữ liệu bí mật>
RESULT: <PASS/FAIL>
OWNER: <người kiểm tra>
```

Chỉ ghi `PASS` khi thực sự có bằng chứng. Không đưa secret thật, private key, token còn hiệu lực hoặc dữ liệu người dùng vào test log và tài liệu học.

## 17. Tình huống thực hành: SaaS thanh toán nhiều tenant

Một SaaS cho nhiều công ty phát hành hóa đơn. Hiện tại:

- `billing-worker` và `identity-service` dùng chung Kubernetes Secret `platform-credentials`.
- Secret này chứa API token thanh toán, password DB, private key ký token và cloud IAM credential.
- Worker có quyền `kms:Decrypt` đối với mọi key trong tài khoản cloud.
- Tất cả tenant lưu wrapped DEK nhưng một KEK được sử dụng chung, không giới hạn key operation theo workload/tenant.
- Token thanh toán được truyền vào worker bằng environment variable và in trong debug log khi request lỗi.
- Staging dùng cùng token và key production để “test giống thật”.
- Việc rotate signing key chỉ đơn giản đổi alias, không có kế hoạch xác minh token/ciphertext cũ.

### Phân tích các vùng nguy hiểm

| Điểm yếu | Chuỗi thiệt hại có thể xảy ra | Phương án sửa |
|---|---|---|
| Dùng chung một secret lớn | Lộ một worker → lộ quyền token/DB/cloud/signing của nhiều service | Chia secret theo mục đích và workload, loại bỏ quyền không cần |
| Worker đọc private signing key | Chiếm worker → giả mạo token nếu key bị lộ | Signing service/KMS/HSM riêng, giới hạn quyền ký theo chính sách |
| `Decrypt` trên mọi key | Chiếm worker → sử dụng key ngoài dữ liệu/job | IAM/key policy cụ thể, kiểm tra quyền tenant/resource tại data service |
| Staging/production dùng chung | Sự cố test ảnh hưởng production | Key/credential/policy tách môi trường; dữ liệu test phù hợp |
| Token nằm trong debug log | Credential được lưu và sao chép ở hệ thống log | Redaction, giảm dữ liệu log, rotate khi lộ và kiểm tra bản sao |
| Không có key lifecycle | Mất khả năng giải mã/token verification khi rotate hoặc hủy sai | Versioning, rewrap/re-encrypt và kế hoạch retention/rollback |
| Không có kiểm thử ranh giới | Cấu hình nhìn hợp lý nhưng quyền thực tế quá rộng | Ma trận K01–K22, xác minh IAM/KMS với danh tính worker thật |

### Thiết kế đề xuất

1. Identity service quản lý signing key riêng; nếu thích hợp, ký thông qua KMS/HSM hoặc dịch vụ ký có quyền xuất hạn chế và policy phát hành token riêng.
2. Billing worker chỉ được lấy **token thanh toán cho đúng môi trường**, thời hạn và chức năng; không đọc key ký Identity service.
3. Data service quyết định quyền xem và giải mã hóa đơn theo tenant/object; worker không được tự chọn key bất kỳ chỉ dựa trên payload.
4. KEK theo môi trường, chức năng hoặc tenant theo đánh giá rủi ro; DEK được quản lý theo phạm vi dữ liệu; ciphertext và wrapped DEK có version/AAD.
5. IAM/secret manager tách danh tính, quyền sử dụng và quyền quản trị key; audit key operation và rotation.
6. Runtime không log token/DEK; chỉ giữ secret cần thiết, dùng TLS và kênh quản trị được bảo vệ.
7. Quy trình sự cố/rotation có phương án giới hạn blast radius, xử lý backup và thu hồi credential đã lộ.

### Câu hỏi cho người học

1. Nếu signing key không xuất khỏi HSM nhưng worker có quyền `Sign` không giới hạn, rủi ro còn lại là gì?
2. Nếu key được đặt theo tenant nhưng IAM worker vẫn có quyền decrypt tất cả key, tenant isolation đã hiệu quả chưa?
3. Nếu secret manager tự rotate API key, worker đang giữ token cũ trong cache phải làm gì?
4. Vì sao không nên xóa KEK cũ ngay khi tạo key version mới?
5. Nếu cần khôi phục hóa đơn từ backup cũ, làm sao cân bằng việc giữ key để phục hồi và giới hạn người có quyền dùng nó?

**Đáp án định hướng:** cần kiểm soát **quyền sử dụng chức năng ký**, giới hạn IAM cùng data policy, có cơ chế refresh/thu hồi cache, giữ khả năng đọc dữ liệu còn retention và quản lý key backup bằng quyền/qui trình phục hồi riêng. Không có một vị trí lưu secret nào tự giải quyết hết các bài toán này.

## 18. Ghi quyết định kiến trúc (ADR)

> **ADR-SEC-ISO-007 — Cô lập secret và key theo workload và môi trường**
>
> **Bối cảnh:** Nhiều dịch vụ đang chia sẻ secret bundle và quyền cloud/KMS rộng; worker xử lý dữ liệu ít tin cậy có thể sử dụng cùng khóa với control/identity plane.
>
> **Mục tiêu:** Nếu một workload bị chiếm, credential của nó không thể lấy secret của dịch vụ khác, dùng signing key hệ thống, giải mã dữ liệu ngoài phạm vi hoặc thay key policy.
>
> **Phương án:** (A) Tiếp tục secret chung, chỉ tăng logging; (B) Tách secret/workload identity/policy, dùng envelope encryption và kiểm tra quyền theo dữ liệu; (C) Thêm HSM/isolated signing service và key-per-tenant cho mọi loại dữ liệu.
>
> **Quyết định:** Chọn B làm nền; cân nhắc C cho signing key hoặc tenant/dữ liệu có yêu cầu rủi ro cao. Không cấp quyền production key cho staging hoặc pipeline không có nhiệm vụ.
>
> **Ranh giới:** API xác minh user/tenant; worker có scope theo job; KMS/secret manager giới hạn action/key/path; data service xác minh resource trước khi trả plaintext; admin quyền riêng khi quản lý policy và rotation.
>
> **Chế độ lỗi:** Không tìm được key/quyền/secret hợp lệ thì tác vụ nhạy cảm dừng, không fallback sang key mặc định. Rotation không làm mất khả năng đọc bản ghi cần lưu theo retention.
>
> **Đánh đổi:** Nhiều identity, secret path, key version, chính sách, phép kiểm thử và quy trình khôi phục hơn; giảm blast radius khi một service hoặc môi trường bị lộ.
>
> **Bằng chứng:** Ma trận K01–K22 bằng danh tính thực, review IAM và key policy, kiểm thử đổi/thu hồi credential, log redaction, giải mã dữ liệu cũ, backup restore, kiểm tra drift sau rollout.
>
> **Rủi ro còn lại:** Quyền KMS quá rộng, token còn sống trong cache, lỗi thư viện mật mã, memory dump, người quản trị lạm dụng quyền và đường secret mới chưa kiểm kê. Có owner và lịch review.

## 19. Checklist trước khi phát hành

- [ ] Đã lập danh mục secret, private key, symmetric key, DEK, KEK, signing key và recovery material; xác định chủ sở hữu và mức nhạy cảm.
- [ ] Đã vẽ ranh giới giữa user/API/worker, secret manager, KMS/HSM, data service, control plane và môi trường triển khai.
- [ ] Development, staging và production có credential/key tách biệt; không tái sử dụng production secret để thử nghiệm.
- [ ] Mỗi workload có danh tính và quyền riêng; không chia cloud admin key, token vault root hoặc secret bundle đa mục đích.
- [ ] Quyền `GetSecret`, `Decrypt`, `Sign`, `Rotate`, `UpdatePolicy`, `Delete` được cấp theo nhu cầu và tách trách nhiệm.
- [ ] Secret manager/KMS key policy, resource policy, trust role và quyền kế thừa được kiểm tra bằng danh tính runtime thật.
- [ ] Worker không thể lấy signing key/control-plane secret, không thể sửa IAM/key policy hoặc tự cấp grant.
- [ ] Quyền dữ liệu được kiểm tra tại API/data service và storage; biết key ID/tenant string không tự chứng minh quyền.
- [ ] Envelope encryption dùng thuật toán chuẩn, quản lý nonce/IV/AAD và xác minh authentication tag; không tự chế mật mã.
- [ ] Plaintext DEK/secret chỉ tồn tại trong vùng thực thi và thời gian cần thiết; không vào log/queue/URL/image hay diagnostic dump.
- [ ] Đã đánh giá mount secret, env vars, filesystem, Kubernetes RBAC, Pod creation và cloud identity, không coi Base64 là mã hóa.
- [ ] Hệ thống có cơ chế rotation, reload, overlap hữu hạn, revoke/TTL và xử lý credential bị lộ.
- [ ] Đã xác định dữ liệu và backup còn phụ thuộc key cũ trước khi disable/delete hoặc rewrap/re-encrypt.
- [ ] Không có secret/khóa thật trong git, CI log, image layer, artifact, backup không được bảo vệ hoặc tài liệu test.
- [ ] Thiếu key/policy/secret hợp lệ khiến tác vụ nhạy cảm dừng an toàn, không fallback sang key chung hoặc quyền rộng.
- [ ] Có test chéo workload, môi trường, tenant, key, operation, object, grant hết hạn và lỗi policy service.
- [ ] Có kiểm tra quyền sử dụng key **và** quyền thay policy/rotation, không chỉ xác nhận key không export được.
- [ ] Audit ghi actor, key ID, operation, resource/tenant liên quan và kết quả với mức chi tiết phù hợp; không ghi secret.
- [ ] Đã xác minh side effect, ciphertext, quyền storage và log sau cả request hợp lệ lẫn không hợp lệ.
- [ ] Có ADR, chủ sở hữu, kế hoạch incident/backup/restore, rollback và lịch review sau thay đổi.

**Ghi nhớ:** Cô lập secret và key không chỉ là đưa chúng vào một kho bảo mật. Đó là thiết kế **ai được giữ vật liệu, ai được sử dụng khả năng mật mã, cho dữ liệu nào, trong môi trường và thời hạn nào**, kèm bằng chứng rằng các quyền không lan qua ranh giới tin cậy. Một hệ thống có KMS/HSM nhưng cấp quyền `Decrypt` hoặc `Sign` quá rộng vẫn có thể bị lạm dụng; isolation hiệu quả cần kết hợp IAM, chính sách dữ liệu, key lifecycle, runtime hardening, audit và fail secure để giới hạn phạm vi thiệt hại khi một thành phần bị xâm nhập.
