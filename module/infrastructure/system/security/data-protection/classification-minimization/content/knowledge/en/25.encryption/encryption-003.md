# Encryption at rest – Mã hóa dữ liệu khi lưu trữ và bảo vệ khóa xuyên vòng đời

**Encryption at rest (mã hóa dữ liệu khi lưu trữ)** là việc biến thông tin ở dạng đọc được (plaintext) thành dữ liệu mã hóa (ciphertext) khi nó được ghi lên phương tiện lưu trữ: ổ đĩa, volume, bảng database, object storage, bản sao lưu, snapshot, file tạm hoặc một số bản dẫn xuất. Chỉ những thành phần có quyền và có vật liệu khóa phù hợp mới có thể giải mã để sử dụng thông tin.

Ví dụ, nền tảng thương mại điện tử lưu ticket hỗ trợ có tên người dùng, số liên hệ, nội dung khiếu nại và ảnh giấy tờ. Nếu ổ đĩa hoặc bản snapshot của hệ thống bị lấy trái phép, encryption at rest có thể ngăn bên không có khóa đọc được nội dung. Tuy nhiên, **một service có quyền truy vấn và giải mã hợp lệ vẫn có thể trả dữ liệu thừa ra API, đưa plaintext vào log hoặc gửi toàn bộ file cho bên thứ ba**. Mã hóa lưu trữ bảo vệ một ranh giới nhất định, không thay thế phân quyền, giới hạn mục đích và tối thiểu hóa dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bài thuộc chương **Encryption** và gắn việc mã hóa với các quyết định **kiểm kê, phân loại nhạy cảm, tối thiểu hóa thu thập/xử lý/lưu trữ/truy cập/chia sẻ, masking, retention, xóa, bảo vệ log, backup, bản sao và dữ liệu kiểm thử**. Câu hỏi cốt lõi không chỉ là “database có bật mã hóa chưa?” mà còn là **dữ liệu nào được mã hóa ở lớp nào, ai có thể giải mã, khóa được quản lý ra sao và những bản copy nào còn có thể bị đọc**.

> **Nguyên tắc trung tâm:** encryption at rest là một **biện pháp bảo vệ tính bí mật khi dữ liệu đang được lưu**, không tự biến dữ liệu cá nhân thành dữ liệu ẩn danh, không chứng minh việc thu thập là cần thiết và không tự hoàn thành nghĩa vụ retention/xóa. Mức bảo vệ phụ thuộc vào **threat model, ranh giới giải mã, vòng đời khóa, quyền truy cập và phạm vi bản sao thực tế**.

## 1. Encryption at rest giải quyết vấn đề nào?

Khi dữ liệu lưu dưới dạng plaintext, người lấy được bản sao file/database/disk có thể đọc nội dung mà không cần thông qua API của ứng dụng. Mã hóa khi lưu tạo thêm một rào chắn: **bản ciphertext không đủ để khôi phục plaintext nếu không có vật liệu khóa cần thiết và không thể lợi dụng đường giải mã khác**.

### Tình huống minh họa

| Tình huống | Encryption at rest giúp gì? | Điều nó không tự ngăn được |
| --- | --- | --- |
| Ổ đĩa bị tháo và đọc ngoại tuyến | Full-disk/volume encryption có thể bảo vệ nội dung nếu khóa không bị lộ | Khóa nằm cùng ổ hoặc thiết bị đang mở khóa với đặc quyền truy cập. |
| Snapshot database rơi vào tay người không có khóa | TDE/storage encryption có thể khiến snapshot không thể đọc trực tiếp | Người lấy được cả quyền KMS/decrypt hoặc snapshot đã giải mã. |
| File object bị copy khỏi storage | SSE hoặc client-side encryption có thể bảo vệ ciphertext | Quyền tải object đi kèm quyền gọi giải mã hợp lệ. |
| Một developer có quyền SELECT toàn bảng đang chạy | Field-level encryption có thể giảm khả năng xem một số trường nếu tách khóa | Nếu developer cũng có quyền gọi service giải mã hoặc xem plaintext từ log. |
| Bản sao lưu bị đánh cắp | Backup encryption hạn chế đọc dữ liệu | Key backup, export plaintext, restore service và cache có quyền rộng. |
| Attacker chiếm tài khoản ứng dụng có quyền đọc dữ liệu | Có thể giới hạn tác động nếu khóa/giải mã được tách và cấp theo scope | Mã hóa disk/TDE thường không chặn SELECT/đường API hợp lệ. |
| Dữ liệu ghi vào log debug dưới dạng plaintext | Mã hóa lưu log bảo vệ ổ lưu | Người đọc log có quyền hợp lệ vẫn thấy giá trị; log vẫn là bản sao ngoài mục đích. |

**Đầu tiên phải xác định đối thủ có thể kiểm soát những gì:** bản sao ổ đĩa, bucket object, backup, tài khoản database, service identity, quyền KMS, tiến trình đang chạy hay chính ứng dụng. Với mỗi mối đe dọa, hiệu quả của mã hóa có thể rất khác.

## 2. Phân biệt at rest, in transit và in use

Ba giai đoạn xử lý thường cần các biện pháp khác nhau:

| Giai đoạn | Dữ liệu ở đâu? | Biện pháp điển hình |
| --- | --- | --- |
| **At rest** | Disk, object, DB file, backup, archive, snapshot | Storage/TDE/file/application-level encryption, quản lý khóa. |
| **In transit** | Kết nối service, API, queue, replication network | TLS/mTLS, xác thực endpoint, integrity, chống gửi nhầm đích. |
| **In use** | Bộ nhớ tiến trình, CPU, query engine, UI/API response | IAM, authorization, process isolation, minimization, logging controls; kỹ thuật bảo vệ bộ nhớ chuyên biệt nếu phù hợp. |

Một hệ thống dùng TLS và mã hóa volume **vẫn cần giải mã** để xử lý nghiệp vụ. Khi ứng dụng gọi SELECT, đọc file OCR, chạy mô hình AI hoặc gửi SMS, plaintext có thể tồn tại trong RAM, serialization buffer, trace hoặc response. **Encryption at rest không bảo vệ toàn bộ giai đoạn in use**.

Ví dụ cụ thể:

~~~text
Browser --TLS--> support-api --authorized read--> storage ciphertext
                           |
                           +-- decrypt trong vùng xử lý được phép
                           +-- field projection / policy / masking
                           +-- response tối thiểu qua TLS

Nếu support-api log plaintext hoặc gửi toàn bộ dữ liệu cho analytics:
  encryption at rest không ngăn được lỗi chia sẻ thừa.
~~~

Không nên nói “mã hóa đầu cuối” nếu ứng dụng trung gian chủ động giải mã và có thể đọc nội dung. Thuật ngữ end-to-end encryption chỉ phù hợp khi đã xác định đúng **ai là hai đầu có khóa và ai không thể đọc nội dung ở giữa**.

## 3. Những lớp triển khai encryption at rest

Mã hóa có thể được thực hiện ở nhiều tầng. Chọn lớp nào phụ thuộc đối thủ cần chống, kiến trúc xử lý và quyền vận hành.

| Lớp | Đơn vị bảo vệ | Ưu điểm | Giới hạn chính |
| --- | --- | --- | --- |
| **Full-disk/volume encryption** | Thiết bị hoặc volume/block | Bảo vệ khi mất thiết bị/volume ngoại tuyến, thường minh bạch cho ứng dụng | Khi volume đã được mở và tiến trình có quyền đọc, dữ liệu xuất hiện dưới dạng plaintext. |
| **File-level encryption** | Một file hoặc tập file | Có thể tách quyền/khóa theo file hoặc thư mục | Cần quản lý metadata, rename/copy, key và plaintext temp. |
| **Database TDE** | Datafiles, tablespace, log/backup tùy hệ quản trị | Ứng dụng SQL ít cần thay đổi, chống truy cập trực tiếp file DB | DB engine và user query có quyền vẫn đọc plaintext; phạm vi logs/temp/exports tùy sản phẩm. |
| **Storage server-side encryption (SSE)** | Object/blob do dịch vụ lưu trữ mã hóa | Tích hợp storage, có thể dùng key management dịch vụ | Storage có thể giải mã khi request được cho phép; quyền GET và decrypt rất quan trọng. |
| **Application/field-level encryption** | Cột/field/payload trước khi lưu | Có thể tách plaintext khỏi DB operators và cấp khóa hẹp theo purpose | Phức tạp truy vấn/index, vòng đời khóa, schema, service decrypt và search. |
| **Client-side encryption** | Payload được mã hóa trước khi tới storage/provider | Có thể giảm nhà cung cấp có thể đọc nội dung nếu không giữ khóa | Ứng dụng/client phải quản lý khóa; khả năng xử lý, chia sẻ và khôi phục khó hơn. |
| **Backup/archive encryption** | Snapshot, dump, file lưu trữ dài hạn | Giảm rủi ro bản sao ngoại tuyến | Chỉ an toàn nếu khóa/restore permissions cũng được quản trị. |

**Bật hai lớp mã hóa không nhất thiết tăng gấp đôi hiệu quả** nếu cùng một actor có thể đọc plaintext ở cả hai hoặc cùng kiểm soát khóa. Điều quan trọng là lớp bảo vệ có tạo **ranh giới quyền thực sự khác nhau** đối với threat model hay không.

### Ví dụ khác nhau về ranh giới tin cậy

- Database TDE giúp bảo vệ disk/snapshot của DB nhưng **người có quyền query SELECT vẫn thấy giá trị đọc được**.
- App-level field encryption giúp DB operator chỉ nhìn ciphertext của trường nhạy cảm **nếu app không lưu DEK và quyền decrypt cùng nơi**, và không để plaintext lộ ở query logs.
- Client-side encryption có thể giúp storage provider không nhìn được nội dung **nếu provider không sở hữu khóa hoặc đường giải mã**, nhưng việc mất khóa có thể khiến dữ liệu không thể phục hồi.

## 4. Threat modeling trước khi chọn lớp mã hóa

Đặt câu hỏi “tài sản nào bị lấy, khóa ở đâu và người tấn công có quyền gì?”.

| Threat scenario | Biện pháp thích hợp | Rủi ro còn lại cần đánh giá |
| --- | --- | --- |
| Mất laptop của nhân viên | Full-disk encryption, khóa màn hình, quản lý thiết bị | Máy đang mở, credential, sync folder, key recovery. |
| Mất object snapshot | Storage encryption và tách quyền KMS | Credential có thể đọc/giải mã, metadata, bản plaintext khác. |
| DB admin không nên đọc trường đặc biệt nhạy cảm | App-level field encryption, key access tách khỏi DB role | App impersonation, privileged service logs, khả năng query gián tiếp. |
| Vendor chỉ cần xử lý một phần tài liệu | Data minimization + client/app-side encryption theo vùng cần thiết | Vendor nhận phần plaintext nào, mục đích, retention. |
| Backup repository bị compromise | Mã hóa backup với khóa/role tách biệt, hạn chế restore | Attacker có thể lấy backup key hoặc restore vào môi trường do họ kiểm soát. |
| Ransomware vào ứng dụng production | Backup bất biến/phân vùng, quyền tối thiểu, phát hiện bất thường | Data-at-rest encryption không ngăn tiến trình hợp lệ mã hóa/xóa thêm dữ liệu. |
| Debug logs chứa secret | Không ghi secret, redaction, structured logging | Mã hóa nơi lưu log không giảm khả năng người có quyền log xem plaintext. |
| Dữ liệu hết hạn retention còn trong cold archive | Quản trị retention, deletion và key lifecycle | Chỉ mã hóa không thay yêu cầu xử lý dữ liệu không còn cần. |

**Không chọn công nghệ chỉ bằng nhãn dữ liệu**. Hai dataset cùng CONFIDENTIAL nhưng khác luồng giải mã, người nhận, số lượng bản sao và nghĩa vụ có thể cần thiết kế khác nhau.

## 5. Cryptography cơ bản: plaintext, ciphertext, key và integrity

Một cơ chế mã hóa phù hợp cần ít nhất:

- **Plaintext:** dữ liệu trước mã hóa, có thể là một trường, file hoặc bản ghi.
- **Encryption key:** vật liệu bí mật điều khiển phép mã hóa/giải mã.
- **Ciphertext:** kết quả lưu trữ không nên đọc được nếu thiếu khóa.
- **Nonce/IV hoặc tweak:** giá trị phụ thuộc thuật toán/mode, phải tuân thủ yêu cầu cụ thể.
- **Authenticated additional data (AAD), nếu dùng AEAD:** metadata được xác thực nhưng không cần mã hóa.
- **Authentication tag, nếu dùng AEAD:** giúp phát hiện sửa ciphertext/AAD sai khóa hoặc giả mạo.
- **Algorithm/key version metadata:** cho biết định dạng và key reference đủ để giải mã đúng; không chứa secret.

### Confidentiality không đồng nghĩa integrity

Một số chế độ mã hóa chỉ cung cấp tính bí mật, không phát hiện mọi sửa đổi có chủ ý. Với **payload cấp ứng dụng**, nên ưu tiên **authenticated encryption with associated data (AEAD)** khi phù hợp, chẳng hạn AES-GCM hoặc cơ chế AEAD đã được tổ chức chuẩn hóa và thư viện hỗ trợ.

**AES-XTS** thường được dùng cho mã hóa sector/disk theo thiết kế lưu trữ, nhưng bản thân XTS không cung cấp kiểm tra toàn vẹn có xác thực cho từng bản ghi ứng dụng. Không thay AES-GCM bằng AES-XTS cho một JSON/file nhạy cảm chỉ vì đều có chữ AES.

### Những sai lầm mật mã cần tránh

1. Không tự thiết kế thuật toán mã hóa hoặc thay thư viện chuẩn bằng phép biến đổi tự chế.
2. Không dùng ECB cho dữ liệu chứa mẫu lặp; không dùng cơ chế mã hóa không có xác thực ở ngữ cảnh yêu cầu integrity mà không có lớp integrity phù hợp.
3. Không reuse nonce trong những AEAD có yêu cầu nonce duy nhất trên cùng một khóa, đặc biệt AES-GCM.
4. Không lưu khóa plaintext cùng ciphertext với quyền truy cập tương đương rồi tuyên bố đã tách ranh giới.
5. Không lấy mật khẩu người dùng làm AES key trực tiếp; nếu cần encryption dựa mật khẩu phải có KDF và threat model riêng.
6. Không đưa plaintext, secret hoặc khóa vào log, exception hay URL.
7. Không bỏ kiểm tra authentication tag để “cố đọc được dữ liệu” khi giải mã lỗi.
8. Không dùng encryption như chứng minh người gọi được quyền xử lý: **authorization vẫn cần thiết**.

## 6. Envelope encryption: DEK và KEK

**Envelope encryption** tách khóa mã hóa dữ liệu (**DEK – Data Encryption Key**) khỏi khóa dùng để bảo vệ DEK (**KEK – Key Encryption Key**, thường nằm trong KMS/HSM). Dữ liệu lớn được mã hóa bằng DEK, còn DEK được wrap/encrypt dưới KEK có quyền quản lý chặt hơn.

~~~text
KMS/HSM:
  KEK (key-encryption key) được quản lý và bảo vệ

Mỗi đối tượng hoặc phạm vi được duyệt:
  DEK -> mã hóa payload -> ciphertext
  KEK -> wrap DEK -> wrappedDEK

Object lưu:
  ciphertext
  nonce / tag / AAD metadata
  wrappedDEK
  keyRef / algorithmVersion

Không lưu plaintextDEK trong object.
~~~

### Luồng ghi

1. Ứng dụng đã được cấp quyền encrypt cho asset và purpose tương ứng.
2. Sinh DEK có chất lượng mật mã theo thư viện/KMS đáng tin; phạm vi DEK được xác định.
3. Mã hóa plaintext bằng thuật toán/mode đã được duyệt và nonce đúng yêu cầu.
4. Wrap DEK bằng KEK ở KMS/HSM với context phù hợp nếu nền tảng hỗ trợ.
5. Chỉ ghi ciphertext, wrappedDEK và metadata tối thiểu xuống storage.
6. Loại bỏ plaintext/DEK khỏi bộ đệm tạm trong khả năng của runtime; không ghi vào log.

### Luồng đọc

1. PEP xác minh principal, action, resource, tenant, purpose và label **trước khi decrypt**.
2. Lấy ciphertext và wrappedDEK theo quyền storage.
3. Service identity được cấp quyền unwrap/decrypt DEK đúng scope từ KMS.
4. Xác minh keyRef, AAD, nonce và authentication tag; khi không hợp lệ, **fail closed**.
5. Chỉ sử dụng plaintext trong vùng có quyền và thời gian cần thiết.
6. Áp dụng projection/masking trước khi trả dữ liệu; ghi audit tham chiếu, không ghi plaintext.

**Lưu ý:** một số mô hình dùng KMS tạo DEK và chỉ trả wrapped DEK hoặc dùng crypto service/HSM để tránh đưa khóa ra tiến trình ứng dụng. Thiết kế cụ thể cần theo khả năng sản phẩm và yêu cầu threat model.

## 7. Sơ đồ ranh giới đọc/ghi và quyền giải mã

~~~mermaid
flowchart TD
    U["Người dùng / service đã xác thực"] --> API["API + PEP: role, tenant, purpose, data label"]
    API --> PDP["Policy decision: ALLOW / DENY / UNKNOWN"]
    PDP -->|Không được phép| X["DENY + audit metadata"]
    PDP -->|ALLOW với obligations| APP["Application crypto boundary"]
    APP -->|Encrypt with DEK| ENC["Ciphertext + nonce/tag/AAD metadata"]
    APP -->|Wrap/unwrap DEK| KMS["KMS/HSM: KEK và key policy"]
    ENC --> STORE["DB / object / archive / backup"]
    STORE -->|Authorized read| APP
    APP --> MASK["Field allowlist + masking / action API"]
    MASK --> OUT["Chỉ dữ liệu cần thiết tới người nhận"]
    APP --> AUDIT["Log keyRef, decisionRef, outcome - không log plaintext"]
    STORE --> COPIES["Snapshot / replica / export"]
    COPIES --> REVIEW["Kiểm kê nhãn, quyền, khóa, retention"]
~~~

Trong mô hình này, **service có quyền decrypt** là một ranh giới bảo mật mạnh; nếu service bị chiếm quyền hoặc PEP bypass được, encryption at rest không tự ngăn việc đọc nội dung. Key access, workload identity, quyền truy cập DB/object và audit phải được kiểm tra **đồng thời**.

Không suy từ sơ đồ rằng mọi backup đều luôn chứa cùng ciphertext/DEK. Một số quy trình backup/restore, dump SQL hoặc export sẽ ghi **plaintext** nếu không được thiết kế rõ.

## 8. Chọn phạm vi DEK và giới hạn blast radius

Việc nhiều object dùng chung một DEK có thể đơn giản hóa vận hành nhưng mở rộng phạm vi ảnh hưởng nếu key bị lộ. Ngược lại, DEK theo từng object có thể tăng metadata, thao tác KMS và yêu cầu vận hành.

| Phạm vi khóa dữ liệu | Ưu điểm | Đánh đổi/rủi ro |
| --- | --- | --- |
| **Một khóa cho dataset lớn** | Ít metadata, dễ tích hợp | Lộ khóa ảnh hưởng phạm vi rộng, xóa theo khóa khó chọn lọc. |
| **Theo tenant** | Giảm phạm vi tác động giữa các tổ chức | Nhiều object cùng tenant vẫn phụ thuộc một DEK/KEK scope. |
| **Theo record/object** | Cách ly hơn, hỗ trợ lifecycle riêng | Nhiều wrapped keys và chi phí quản trị. |
| **Theo field/category** | Chính sách riêng cho contact/document/secret | Truy vấn phức tạp, nhiều đường giải mã và rotation. |
| **Theo purpose/recipient** | Có thể giới hạn khả năng đọc cho nhiệm vụ cụ thể | Cần giải quyết trường hợp nhiều purpose và chia sẻ legitimate. |

**Quyết định phụ thuộc threat model và nhu cầu retention/xóa.** Không áp số lượng khóa “chuẩn” cho mọi service. Với multi-tenant, việc dùng tenant-specific DEK/KEK hoặc encryption context có thể hỗ trợ cách ly, nhưng **tenant isolation vẫn phải được enforce ở IAM, DB, API và KMS**.

### KEK không phải luôn là khóa dùng trực tiếp để mã hóa mọi bản ghi

Không dùng KEK gốc để AES-GCM mọi payload nếu thiết kế envelope đã chọn DEK. Một KEK có thể được quản trị và rotate khác với DEK; **rotation KEK** và **re-encryption payload bằng DEK mới** là hai hoạt động khác nhau.

## 9. Quản lý khóa: nguồn, quyền, lưu trữ và trách nhiệm

**Key management** thường quyết định liệu encryption at rest có thật sự bảo vệ được dữ liệu khi hệ thống bị xâm nhập.

| Quyết định | Câu hỏi triển khai |
| --- | --- |
| **Key generation** | Khóa có được tạo bởi CSPRNG/KMS đúng độ mạnh và thuật toán không? |
| **Key custody** | KMS/HSM hay app giữ khóa? Có bản plaintext nào trong config/secret store/log? |
| **Key owner** | Ai quản lý key policy và phê duyệt thay đổi? |
| **Key separation** | Ai có quyền encrypt, decrypt, rotate, schedule deletion, restore? |
| **Access binding** | Workload identity và tenant/purpose/resource được ràng buộc thế nào? |
| **Key versioning** | Khi rotate có thể giải mã ciphertext cũ đúng phiên bản không? |
| **Key region/location** | Bản sao/backup và các luồng chuyển vùng cần key ở đâu? |
| **Availability** | Nếu KMS không sẵn sàng, hệ thống fail-safe hay giữ bản cache? |
| **Auditing** | Có log request decrypt/unwrap bằng metadata tối thiểu không? |
| **Retention and destruction** | Khóa nào được giữ vì hồ sơ hoặc backup còn nghĩa vụ; lúc nào được hủy? |
| **Incident response** | Khi nghi lộ khóa, cô lập identity, điều tra scope và thay khóa thế nào? |

Một tài khoản service đọc storage và cũng có quyền decrypt nhiều tenant trở thành **điểm tập trung rủi ro**. Cần giảm quyền service identity theo tác vụ, tách môi trường production/test, hạn chế thao tác quản trị khóa và kiểm soát các đặc quyền đặc biệt.

### Tách quyền KMS

- **Encrypt/wrap** không nhất thiết cần quyền decrypt tất cả đối tượng đã có.
- **Decrypt/unwrap** cần kiểm tra mục đích và resource scope phù hợp với thiết kế.
- **Rotate key** không mặc định cần quyền tải toàn bộ dữ liệu gốc ra.
- **Disable/delete key** là thao tác có thể làm dữ liệu không thể phục hồi, cần phê duyệt và kiểm tra hold/backup.
- **Admin IAM/KMS** nên tách khỏi người dùng bình thường có quyền đọc dữ liệu nghiệp vụ khi khả thi.

IAM, key policy, grants và cấu hình runtime cần được audit như một phần của data protection, không chỉ kiểm tra cờ encrypted=true trong storage.

## 10. AEAD và Additional Authenticated Data (AAD)

Với field/object encryption ở tầng ứng dụng, **AAD** có thể gắn ciphertext với metadata mà không phải mã hóa metadata đó, nhằm phát hiện ciphertext bị chuyển nhầm hoặc bị thay đổi không hợp lệ.

Ví dụ AAD có thể chứa:

~~~json
{
  "tenantRef": "tenant-8",
  "recordRef": "ticket-204",
  "fieldRef": "customerMessage",
  "cryptoFormatVersion": 2,
  "purposeScopeRef": "SUPPORT_CASE_RESOLUTION"
}
~~~

Khi giải mã, ứng dụng phải tái tạo **đúng bytes AAD đã xác thực** theo một quy tắc serialization ổn định. Nếu người dùng đổi thứ tự key hoặc encoding mà không có canonicalization, việc so sánh AAD có thể thất bại. AAD **không được bảo mật bởi cơ chế mã hóa**; không đưa thông tin cá nhân nhạy cảm thừa vào AAD chỉ vì nó không nằm trong ciphertext.

### Rủi ro ciphertext swapping

Giả sử hai ticket chứa trường contact riêng. Nếu hệ thống không gắn ciphertext với tenant/record/field, một attacker có quyền ghi database nhưng không có khóa có thể thử đổi chỗ ciphertext; ứng dụng có thể giải mã được chuỗi hợp lệ ở context sai. AAD ràng buộc phù hợp và kiểm tra authorization giảm loại rủi ro này.

**Không dựa vào AAD thay cho row-level authorization.** AAD giúp phát hiện sự không khớp mật mã giữa ciphertext và context đã xác thực; nó không quyết định user có quyền xem dữ liệu.

### Nonce của AES-GCM

AES-GCM yêu cầu **không dùng lại cặp khóa–nonce**. Một lựa chọn phổ biến là nonce 96 bit theo hướng dẫn của triển khai, được sinh đúng cách hoặc quản lý bằng counter không trùng trên cùng khóa. Với khối lượng lớn, cần thiết kế quản trị nonce/key lifetime phù hợp; **sinh ngẫu nhiên không phải bằng chứng tuyệt đối rằng collision không thể xảy ra**.

Không tự viết hàm nonce từ timestamp, recordId hoặc Random thông thường. Không tái sử dụng nonce khi retry mã hóa cùng DEK nếu không tuân thủ thiết kế chuẩn của mode.

## 11. Định dạng ciphertext có version và metadata tối thiểu

Không nên lưu ciphertext như một chuỗi bí ẩn thiếu thông tin thuật toán, key version hoặc authentication metadata. Một envelope có thể trông như sau:

~~~json
{
  "cryptoFormatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyRef": "kms-key-ref-7",
  "wrappedDek": "<base64-wrapped-dek>",
  "nonce": "<base64-nonce>",
  "ciphertextAndTag": "<base64-ciphertext-and-tag>",
  "aadSchemaRef": "SUPPORT_FIELD_AAD@2",
  "sourceClassificationRef": "CONFIDENTIAL",
  "recordRef": "ticket-204"
}
~~~

Các giá trị chỉ minh họa; không phải hợp đồng API mặc định. **keyRef là tham chiếu, không phải plaintext key**. Việc lưu cùng lúc wrapped DEK và ciphertext phù hợp với envelope encryption nhưng phải kiểm tra khả năng bypass qua key grants.

### Những yếu tố version phải quản trị

- Crypto format và serialization version.
- Thuật toán/mode cùng tham số bắt buộc.
- Key reference/version và chính sách sử dụng.
- AAD schema và quy tắc canonicalization.
- Data label và handling policy version.
- Record/source revision, tenant và mục đích đã được phê duyệt.
- Migration/rotation status để biết payload nào cần xử lý tiếp.

Một migration định dạng không được đọc ghi plaintext vào file staging không kiểm soát, và rollback ứng dụng cũ không nên khiến ciphertext mới bị giải mã theo mode không phù hợp.

## 12. Pseudocode mã hóa và giải mã đúng ranh giới

~~~text
function encryptSensitiveField(actor, resource, fieldRef, plaintext):
    assertAuthorized(actor, "WRITE_FIELD", resource, fieldRef)
    classification = trustedLabels.resolve(resource, fieldRef)
    purpose = trustedWorkflow.resolveApprovedPurpose(actor, resource)
    assertProcessingAndStorageAllowed(classification, purpose)

    cryptoPolicy = approvedCryptoPolicy.forCategory(classification)
    dek = trustedCryptoService.generateDataKey(cryptoPolicy)
    aad = canonicalizeTrustedContext(
        resource.tenantRef, resource.reference, fieldRef,
        cryptoPolicy.formatVersion, purpose
    )
    nonce = generateNonceAccordingToApprovedAlgorithm(dek, cryptoPolicy)
    sealed = approvedAead.encrypt(dek.plaintext, nonce, aad, plaintext)
    wrappedDek = trustedKms.wrap(dek, cryptoPolicy.kekRef, aadPolicyContext)

    secureStorage.writeAtomically(
        resource.reference, fieldRef,
        ciphertext = sealed.ciphertextAndTag,
        nonce = nonce,
        wrappedDek = wrappedDek,
        keyRef = cryptoPolicy.kekRef,
        aadSchemaRef = cryptoPolicy.aadSchemaRef
    )
    bestEffortClearTemporarySecrets(dek, plaintext)
    auditMetadataOnly("FIELD_ENCRYPTED", resource.reference, fieldRef)


function readSensitiveField(actor, resourceRef, fieldRef, purposeRef):
    decision = trustedPolicyEngine.evaluateCurrent(
        actor, resourceRef, "READ_PLAINTEXT_FIELD", purposeRef
    )
    if decision != "PERMIT":
        deny()

    envelope = secureStorage.readCiphertext(resourceRef, fieldRef)
    assertEnvelopeFormatAndPolicySupported(envelope)
    assertNoRevokedOrExpiredDataUse(envelope, actor, purposeRef)
    aad = rebuildCanonicalAadFromTrustedMetadata(envelope, resourceRef, fieldRef)

    dek = trustedKms.unwrapWithScopedWorkloadIdentity(
        envelope.keyRef, envelope.wrappedDek, trustedKmsContext(envelope)
    )
    plaintext = approvedAead.decryptAndVerify(
        dek, envelope.nonce, aad, envelope.ciphertextAndTag
    )
    if authenticationTagInvalid:
        denyAndAlertWithoutPlaintext()

    return applyMandatoryProjectionMaskingOrAction(
        plaintext, decision.obligations
    )
~~~

**Quan trọng:** đây là mã giả chính sách; một ứng dụng thật phải giải quyết giao dịch khi ciphertext/key metadata ghi dở, lỗi KMS, giới hạn RAM, zeroization best-effort và nguồn chính xác của AAD. Nếu quyền chỉ cho phép MASKED_READ, **không dùng READ_PLAINTEXT_FIELD như đường chung rồi bỏ qua obligation**; chỉ decrypt trong vùng xử lý được phép và trả output đúng scope.

Khi giải mã thất bại, **không thử bỏ authentication tag, dùng khóa dự phòng rộng hơn hoặc ghi plaintext vào log**. Trạng thái cần phân biệt tampering/corruption, wrong key version, policy deny và KMS unavailable để xử lý sự cố mà không tiết lộ chi tiết cho người không có quyền.

## 13. Ví dụ Java AES-GCM ở mức hàm mật mã

Đoạn Java dưới đây minh họa **API mã hóa/giải mã một payload** với SecretKey AES do tầng key management cung cấp. Nó **không** giải quyết KMS, lưu wrapped DEK, key rotation, ủy quyền, nonce lifecycle ở quy mô lớn, audit hoặc retention. Chỉ dùng làm building block khi đã có thư viện/chính sách mật mã được duyệt.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Sealed(byte[] nonce, byte[] ciphertextAndTag) {}

    public static Sealed encrypt(
            SecretKey dek, byte[] plaintext, byte[] aad
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Sealed(nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey dek, Sealed sealed, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, sealed.nonce())
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(sealed.ciphertextAndTag());
    }
}
~~~

### Giới hạn quan trọng của ví dụ

1. **DEK phải do tầng key management cung cấp**, không hardcode hoặc nhúng vào source/repository.
2. Nonce ngẫu nhiên 96 bit phải được đánh giá theo **số lần mã hóa trên cùng DEK** và mức chịu rủi ro collision; production phải có chiến lược uniqueness phù hợp.
3. AAD phải được lấy từ **metadata có thẩm quyền**, serialize thống nhất và kiểm tra đúng scope.
4. Record Sealed chứa byte array có thể sửa, caller cần tránh thay đổi ngầm và xác minh định dạng/độ dài khi đọc input không đáng tin.
5. Runtime Java có thể giữ nhiều bản sao plaintext/DEK trong heap hoặc GC; zeroization chỉ best-effort, không bảo đảm xóa khỏi mọi bản sao bộ nhớ.
6. Không tiếp tục dùng plaintext sau khi quyền đã hết hiệu lực; kiểm soát authorization ở service/API.
7. Giải mã sai khóa/AAD/tag phải thất bại; lỗi không được biến thành kết quả cho phép truy cập.
8. Không dùng đoạn mã để tự xây hệ thống quản lý khóa hoặc thay một SDK được vendor/KMS hỗ trợ.

Để kiểm chứng unit-level, tạo DEK test không chứa secret thật, cùng AAD cho vòng encrypt/decrypt, rồi thử sửa một byte ciphertext, tag và AAD: hệ thống phải **không trả plaintext** khi integrity verification thất bại.

## 14. Mã hóa mức database và Transparent Data Encryption (TDE)

**TDE** có thể mã hóa datafiles, một số log hoặc backup ở lớp database engine. Nó có lợi khi muốn bảo vệ dữ liệu bị lấy trực tiếp từ thiết bị lưu hoặc snapshot mà không phải thay đổi nhiều SQL.

### Những gì cần xác minh với sản phẩm cụ thể

- Datafiles, temporary tablespace, redo/transaction logs và replication files có được bảo vệ không?
- Backup native, logical dump, CSV export và database snapshots có cùng cơ chế không?
- Master key/keystore nằm đâu, backup key và quyền unlock thuộc về ai?
- Khi database startup, engine truy cập KEK thế nào; người có quyền SELECT nhìn thấy plaintext ra sao?
- Full-text index, materialized view, CDC connector và query result cache có chứa plaintext không?
- Rotation có gây downtime, ảnh hưởng replica/restore hoặc migration không?
- Người có quyền database administrator hoặc service DBA có thể bypass những ranh giới nào?

**TDE không thay row-level access control hoặc field-level encryption** nếu yêu cầu là “DB operator không được thấy một số trường”. Khi DB engine trả giá trị giải mã theo SELECT, quyền truy vấn và logging của query layer vẫn quyết định dữ liệu lộ tới đâu.

### Khác biệt giữa disk encryption và TDE

Disk encryption mã hóa volume/block, TDE mã hóa dữ liệu ở phạm vi DB engine hoặc storage của DB theo cơ chế sản phẩm. Cả hai có thể bảo vệ trước việc lấy file ngoại tuyến nhưng **không có cùng cách quản trị khóa, khả năng tích hợp backup và hành vi khi instance đang hoạt động**. Không dựa trên tên tính năng để khẳng định mức bảo vệ; cần kiểm tra tài liệu và cấu hình của DB/cloud version thực tế.

## 15. Field-level encryption và schema lưu ciphertext

Khi cần hạn chế ai có thể đọc số liên hệ hoặc nội dung giấy tờ, có thể mã hóa tại tầng ứng dụng **trước khi ghi vào database**.

~~~sql
-- PostgreSQL: bảng minh họa chỉ lưu ciphertext envelope và metadata.
-- Mã hóa/giải mã diễn ra trong crypto boundary được phân quyền.
CREATE TABLE protected_ticket_field (
    ticket_ref          text NOT NULL,
    tenant_ref          text NOT NULL,
    field_ref           text NOT NULL,
    crypto_format_ver   integer NOT NULL,
    key_ref             text NOT NULL,
    wrapped_dek         bytea NOT NULL,
    nonce               bytea NOT NULL,
    ciphertext_and_tag  bytea NOT NULL,
    aad_schema_ref      text NOT NULL,
    source_revision     bigint NOT NULL,
    PRIMARY KEY (ticket_ref, field_ref)
);
~~~

Schema này giảm khả năng DB operator đọc trực tiếp plaintext **nếu họ không có quyền decrypt tương ứng**. Nhưng:

- ticket_ref, tenant_ref và field_ref cũng có thể là metadata nhận diện hoặc liên kết cá nhân.
- wrapped_dek chưa đủ để giải mã nếu KEK được bảo vệ, nhưng key grants và crypto boundary phải tách thật.
- Index, full-text search, report và JOIN trên dữ liệu được mã hóa có thể bị hạn chế.
- Một đối tượng có nhiều bản sao/phiên bản có thể có key envelope khác; retention phải xét tất cả.
- Backup SQL dump có thể lưu ciphertext của bảng này, nhưng tables/columns khác vẫn có plaintext.
- Nếu application decrypt rồi in debug logs hoặc gửi toàn bộ entity sang AI vendor, lợi ích field-level encryption bị giảm đáng kể.

**Không đưa PII vào tên cột phụ, log, filename hoặc object key một cách không cần thiết**; mã hóa nội dung không tự bảo vệ metadata.

## 16. Object storage: server-side và client-side encryption

Object storage thường hỗ trợ nhiều cách bảo vệ dữ liệu khi lưu:

| Phương án | Khóa do ai quản trị? | Lưu ý |
| --- | --- | --- |
| **SSE với khóa do dịch vụ quản lý** | Provider/storage service theo mô hình sản phẩm | Dễ vận hành; mức kiểm soát và audit khóa phụ thuộc dịch vụ. |
| **SSE với customer-managed key** | Tổ chức quản trị một phần key policy/lifecycle qua KMS | Quyền storage + KMS, rotation, key region và backup cần review. |
| **Client-side/application encryption** | Ứng dụng mã hóa trước khi gửi object | Provider có thể chỉ nhận ciphertext; tổ chức phải quản trị wrapped DEK và decrypt path. |
| **Kết hợp nhiều lớp** | Có thể có cả client-side và storage encryption | Không chứng minh hiệu quả nếu plaintext còn ở temp/log hoặc app có quyền rộng. |

### Bucket/object policy

Một bucket dùng SSE **vẫn phải** giới hạn read/write/list, cấm public exposure theo yêu cầu, kiểm soát cross-account, credential, pre-signed URLs, object versions và lifecycle. Khi dùng KMS, đánh giá **key policy, grants, identity, encryption context** và quyền tạo/copy snapshot.

### Một ví dụ dễ bỏ sót

Ứng dụng upload file vào bucket mã hóa, sau đó tải về, OCR rồi lưu kết quả dạng plaintext vào log hoặc object staging riêng. Việc object gốc đã encrypted=true **không bảo vệ các bản dẫn xuất**. Data map phải bao gồm OCR text, thumbnail, cached preview, index, worker temp và backup.

## 17. Encryption at rest và phân loại, tối thiểu hóa dữ liệu

Mã hóa nên được chọn theo **data category, sensitivity, purpose, threat model và ranh giới người nhận**, không chỉ một flag dùng cho toàn hệ thống.

| Nhóm dữ liệu | Câu hỏi minimization | Cân nhắc mã hóa |
| --- | --- | --- |
| **Contact data** | Có thực sự cần lưu plaintext, hay chỉ relay reference? | Encrypt source và nơi tạm có quyền; tokenization/relay giảm số nơi phải decrypt. |
| **Identity document** | Có cần lưu cả ảnh sau xác minh không? | File/object encryption mạnh; quyền decrypt hẹp; retention file và thumbnail. |
| **Support free text** | Có thể chứa dữ liệu nhạy cảm bất ngờ không? | Storage + field/file protection; redaction/logging restrictions. |
| **Payment/transaction metadata** | Field nào cần cho nghiệp vụ, đối soát? | Bảo vệ theo quy tắc phù hợp; không gửi raw sang dashboard chỉ để COUNT. |
| **Authentication secrets** | Có thể tránh lưu plaintext hoặc dùng secret vault? | Không dùng encryption chung làm lý do lưu mật khẩu; password verification cần one-way hashing được thiết kế riêng. |
| **Audit logs** | Có cần raw body hay chỉ metadata? | Loại raw payload; log storage encryption và access/retention riêng. |
| **Aggregated metrics** | Có nhóm nhỏ hoặc khả năng suy luận cá nhân? | Classification riêng; at-rest protection phù hợp dù không chứa ID trực tiếp. |
| **Test dataset** | Có thể dùng synthetic? | Không nhân bản production PII chỉ vì môi trường test có mã hóa. |
| **Backups/snapshots** | Có cần giữ bản này, ai được restore? | Backup encryption với quyền key/restore tách và vòng đời rõ. |

**Encryption là một lớp bảo vệ cho dữ liệu cần giữ**, không phải lý do để **thu thập hoặc giữ nhiều hơn**. Khi mục đích chỉ cần số đơn theo tuần, nên tạo aggregate gần nguồn thay vì cấp khóa giải mã toàn bộ khách hàng cho BI.

## 18. Encryption so với masking, hashing, tokenization và anonymization

| Kỹ thuật | Mục tiêu | Có thể khôi phục dữ liệu gốc? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Encryption** | Che nội dung với người không có khóa | Có, nếu có khóa/quyền giải mã | Plaintext tồn tại trong lúc xử lý; key access rất quan trọng. |
| **Masking/redaction** | Hạn chế nội dung người xem/consumer nhận | Tùy thiết kế; bản nguồn có thể vẫn còn | UI masking không ngăn API gửi plaintext. |
| **Tokenization/pseudonymization** | Thay giá trị bằng mã tham chiếu | Có thể qua vault/mapping, hoặc không tùy mô hình | Token ổn định có thể liên kết người qua nhiều hệ thống. |
| **Password hashing** | Kiểm tra mật khẩu mà không cần giải mã mật khẩu đã lưu | Không theo thiết kế một chiều | Cần password hashing chuyên dụng với salt và tham số phù hợp. |
| **Cryptographic hash** | Fingerprint/integrity hoặc định danh dẫn xuất trong ngữ cảnh đúng | Không giải mã trực tiếp, nhưng có thể đoán/tra cứu với miền nhỏ | Hash email/số điện thoại không tự ẩn danh. |
| **Aggregation** | Giảm chi tiết thành số liệu nhóm | Không trả từng raw record theo đầu ra thông thường | Nhóm nhỏ và differencing vẫn có thể suy luận. |
| **Anonymization** | Giảm khả năng xác định cá nhân theo tiêu chí áp dụng | Tùy ngữ cảnh và đánh giá rủi ro | Mã hóa có thể đảo ngược bằng khóa nên không mặc nhiên ẩn danh. |

Một ciphertext được mã hóa có thể vẫn là **dữ liệu cá nhân được bảo vệ** nếu tổ chức hoặc bên liên quan có đường giải mã/liên kết hợp lệ. Không tự hạ classification thành PUBLIC hoặc loại khỏi data map vì đã bật encryption.

## 19. Truy vấn, tìm kiếm và phân tích trên field đã mã hóa

Field-level encryption thường làm mất khả năng dùng các thao tác dữ liệu thông thường ở database:

- **Equality search:** so sánh plaintext không còn trực tiếp nếu ciphertext randomized.
- **Range query và sort:** việc sắp xếp ciphertext không phản ánh giá trị gốc.
- **Full-text search:** index thường cần plaintext hoặc dẫn xuất có thiết kế riêng.
- **Aggregation:** SUM/AVG/COUNT(DISTINCT) trên dữ liệu nhạy cảm không tự chạy như trước.
- **JOIN:** khó nối dữ liệu theo thuộc tính mã hóa nếu không dùng tham chiếu hoặc mô hình xử lý chuyên biệt.

### Giải pháp thiết kế phù hợp

1. **Không cần truy vấn trường nhạy cảm:** lưu ciphertext và xử lý theo identifier không nhạy cảm khi được phép.
2. **API task/relay:** người dùng chỉ gọi hành động, hệ thống có quyền giải mã trong vùng bảo vệ.
3. **Projection hoặc aggregate tại nguồn:** không decrypt toàn dataset ở BI hay search.
4. **Chỉ mục dẫn xuất có policy riêng:** nếu cần, đánh giá khả năng liên kết, dictionary attack, mã hóa và retention của chỉ mục.
5. **Tìm kiếm được thiết kế chuyên biệt:** có thể xem xét kỹ thuật mật mã chuyên dụng khi thực sự cần, với threat model và đánh giá leakage; không tự khẳng định encrypted search không làm lộ gì.

**Mã hóa xác định (deterministic encryption)** có thể để lộ tính bằng nhau và phân bố, nhất là miền giá trị nhỏ như mã vùng hoặc trạng thái. Không chọn deterministic encryption chỉ vì “dễ query” mà bỏ qua leakage; không tự dùng nó cho dữ liệu có độ đoán cao nếu thiếu đánh giá đầy đủ.

### Tránh decrypt hàng loạt để tìm một bản ghi

Thay vì tải cả triệu ciphertext sang ứng dụng rồi decrypt từng giá trị để lọc theo phone, cần xem lại mục đích tìm kiếm, chọn reference khác, dùng workflow có quyền hẹp hoặc giải pháp chỉ mục đã được phê duyệt. Bulk decryption vừa tốn tài nguyên vừa mở rộng bề mặt plaintext.

## 20. Các bản sao ít được chú ý: WAL, temp, cache, log và index

Một dữ liệu nhạy cảm có thể xuất hiện ngoài bảng chính:

| Vị trí | Nguy cơ | Biện pháp |
| --- | --- | --- |
| **DB transaction logs/WAL** | Có thể chứa giá trị hoặc bản dữ liệu ảnh hưởng bởi thao tác ghi | Xác minh encryption/backup của log theo DB product. |
| **Temporary tables/sort spills** | Query engine ghi intermediate data ra disk | Bảo vệ storage, hạn chế query và plaintext staging. |
| **Application temp files** | OCR/convert/upload ghi file plaintext | Xử lý trong vùng được phép, TTL, cleanup và quyền. |
| **Operating-system swap/crash dump** | Nội dung RAM có thể được ghi xuống disk | Hardening, kiểm soát dump, disk protection và vận hành. |
| **Search index** | Snippet/text được tạo từ plaintext sau decrypt | Index encryption, query-time ACL, delete propagation. |
| **Object thumbnails/previews** | Bản dẫn xuất có thể chứa ảnh định danh | Cùng category/classification và lifecycle review. |
| **Logs/traces/error tracker** | Payload, exception, request headers có PII/secret | Không ghi raw; structured metadata và scrub tại nguồn. |
| **Queue/DLQ** | Message chờ xử lý có field raw | Payload tối thiểu, TTL, quyền, kiểm tra retry sau revoke. |
| **Browser/offline cache** | Frontend giữ response sau logout | Cache-control, device security, không trả field thừa. |
| **BI export/notebook** | Người dùng tải ciphertext đã giải mã thành CSV | Export grant, data minimization, file/backup encryption và expiry. |

Một câu trả lời “database có TDE” **không đủ chứng minh các tài sản này được bảo vệ**. Cần kiểm kê từng asset, loại dữ liệu, nơi lưu và quyền truy cập. Nếu có các đường tạo plaintext mới, phải giảm số lượng và thời gian tồn tại của chúng.

## 21. Backup, snapshot, replica và disaster recovery

Backup tồn tại lâu và thường có quyền phục hồi đặc biệt. **TDE của database chính không bảo đảm một logical dump hoặc export CSV cũng ở dạng ciphertext**.

### Những câu hỏi bắt buộc cho backup

1. Backup là **physical snapshot**, native backup hay logical dump? Dữ liệu trong từng loại có được mã hóa ra sao?
2. Khóa mã hóa backup **khác hay cùng** khóa của production? Điều đó tạo ranh giới quyền nào?
3. Ai có quyền **list, download, restore, decrypt** và thay key policy?
4. Restore ở region/account/environment khác có cần grants bổ sung không?
5. Backup object có version, immutability, retention và điều kiện xóa riêng không?
6. Khi xoay khóa hoặc revoke, snapshot cũ dùng **key version nào**?
7. Một bản dữ liệu đã bị xóa/correction ở nguồn có thể **hồi sinh sau restore** không?
8. Có test restore thực tế để chứng minh tính sẵn sàng mà không mở plaintext cho sai actor?

### Restore cần đối soát policy hiện hành

~~~text
1. Restore snapshot vào vùng cách ly, đúng quyền và key scope.
2. Xác thực tính toàn vẹn của backup và format/phiên bản khóa.
3. Đối chiếu các correction/revocation/deletion kể từ thời điểm snapshot.
4. Reapply retention, legal hold, ACL và data labels hiện hành.
5. Kiểm tra index/cache/derived copies được rebuild đúng scope.
6. Chỉ cho phép truy cập production sau khi review và xác minh.
~~~

**Không xóa khóa backup tùy tiện để giảm retention** nếu vẫn có hồ sơ đang có nghĩa vụ giữ, restore requirement hoặc incident response hold. Ngược lại, không giữ mọi khóa vô hạn chỉ vì từng dùng cho backup; chính sách giữ và destruction phải có owner và phạm vi rõ.

## 22. Rotation: rewrap KEK khác re-encrypt bằng DEK mới

**Key rotation** không phải một thao tác duy nhất. Có ít nhất ba dạng cần phân biệt:

| Hoạt động | Thay đổi gì? | Hạn chế/lưu ý |
| --- | --- | --- |
| **KEK rotation** | Key version dùng để wrap DEK mới hoặc vật liệu KEK được thay | Payload cũ có thể vẫn cần old KEK/version để unwrap. |
| **DEK rewrapping** | Cùng DEK được wrap lại dưới KEK/version mới | Ciphertext payload không đổi; lộ plaintext DEK trước đó vẫn là rủi ro. |
| **DEK rotation/re-encryption** | Payload được mã hóa lại bằng DEK/nonce mới | Tốn tài nguyên, cần consistency, bảo vệ plaintext tạm và quản lý phiên bản. |
| **Access grant revocation** | Thu hồi quyền một principal/workload dùng key | Không biến bản plaintext đã xuất trước đó thành không thể đọc. |
| **Key destruction** | Không còn khả năng unwrap/decrypt trong phạm vi đã xác định | Có thể gây mất dữ liệu vĩnh viễn; phải xem hold/backup/alternate copies. |

### Khi rotate để ứng phó lộ khóa

Nếu một DEK có khả năng bị lộ, chỉ wrap lại DEK **không làm biến mất rủi ro từ bản DEK cũ**. Có thể cần phát hành DEK mới, re-encrypt payload, thu hồi grants, kiểm tra ciphertext/exports/backups và đánh giá dữ liệu đã bị truy cập.

Nếu chỉ thay KEK do chu kỳ quản trị, khả năng phải re-encrypt toàn bộ payload phụ thuộc thiết kế; không mặc định luôn cần hoặc luôn không cần.

### Migration an toàn

1. Inventory keys, data objects, wrapped DEKs và người có quyền.
2. Xác định phạm vi và chính sách phê duyệt.
3. Đảm bảo phiên bản khóa/format mới được hỗ trợ và có rollback không làm hạ an toàn.
4. Rewrap/re-encrypt trong vùng tin cậy, không xuất plaintext ra staging ngoài scope.
5. Kiểm tra giải mã bằng đường hợp lệ, integrity tag và policy after migration.
6. Chuyển traffic có canary/monitoring khi phù hợp.
7. Chỉ disable/destroy old key khi không còn bản hợp lệ cần nó hoặc đã có quyết định xử lý đúng.

## 23. Retention và crypto-erasure: giới hạn quan trọng

**Crypto-erasure (cryptographic erasure)** là phương án làm dữ liệu mã hóa không còn giải mã được bằng cách **hủy vật liệu khóa không thể thay thế** với giả định ranh giới mã hóa và các bản sao được quản trị đúng. Nó có thể hỗ trợ disposition, nhưng **không tự tương đương mọi yêu cầu xóa dữ liệu**.

### Điều kiện cần xem xét

- Ciphertext của đối tượng có thể được giải mã bằng **những key/wrapped DEK/backup key nào**?
- Có bản plaintext tại DB dump, log, email, đối tác, test, RAM snapshot hoặc export không?
- Có DEK được cache, copy sang service khác hoặc backup từ key manager không?
- Một KEK có bảo vệ nhiều object với **retention khác nhau** không?
- Có legal hold hoặc mục đích được phê duyệt vẫn cần giữ một phần dữ liệu không?
- Việc destroy key có được xác nhận tại mọi nơi cần thiết và theo lifecycle KMS/HSM không?
- Có cần giữ bằng chứng metadata tối thiểu sau disposition nhưng không giữ dữ liệu đã hết purpose?

### Ví dụ rủi ro của hủy khóa chung

~~~text
KEK-A bảo vệ DEK của:
  ticket-1: đã đủ điều kiện xóa
  ticket-2: còn nghĩa vụ recordkeeping
  ticket-3: đang trong valid legal hold

Hủy KEK-A để xóa ticket-1:
  có thể làm ticket-2 và ticket-3 không thể phục hồi.

Giải pháp phải xét khả năng cách ly theo per-object DEK
và các khóa/phiên bản liên quan, không hủy chung tùy tiện.
~~~

Ngược lại, xóa một wrappedDEK trong object không chứng minh **không còn bản wrappedDEK ở backup** hoặc plaintext đã được export. Các hành động disposition phải dựa **retention trigger, purpose, hold, classification và copy lineage**, không dựa duy nhất vào cờ encrypted=true.

### Đừng nhầm revocation với deletion

Thu hồi một principal khỏi KMS có thể chặn yêu cầu decrypt mới; nhưng nếu họ đã tải plaintext hoặc DEK trước đó, revocation **không thể xóa những bản đã lấy**. Xử lý sự cố hoặc yêu cầu xóa cần đánh giá cả dữ liệu đã được nhận ở bên ngoài và các bản cache/backup.

## 24. Bảo vệ secrets, password và token trong storage

Không phải mọi dữ liệu bí mật đều cần cùng một mô hình mã hóa.

| Dữ liệu | Phương án thường phù hợp | Lưu ý |
| --- | --- | --- |
| **Mật khẩu để đăng nhập** | Password hashing chuyên dụng với salt và tham số phù hợp | Không lưu mật khẩu có thể giải mã như dữ liệu nghiệp vụ thông thường. |
| **API key/credential có thể phải sử dụng lại** | Secret manager/vault, encryption và quyền service hẹp | Rotation, expiry, audit và ngăn log. |
| **Token ngắn hạn** | Có thể lưu hash/metadata hoặc chỉ trạng thái khi đủ | Không giữ plaintext token quá hạn, chống replay. |
| **Encryption key** | KMS/HSM theo key policy | Không hardcode vào app.yml, source code, container image. |
| **Contact phone cần sử dụng có điều kiện** | Field encryption + contact relay/tokenization | Hạn chế số service phải xem giá trị gốc. |
| **Dữ liệu nghiệp vụ cần kiểm toán lịch sử** | Mã hóa phù hợp + version + retention | Không xóa indiscriminately khi có nghĩa vụ hợp lệ. |

**Không lưu AES key dưới dạng biến môi trường plaintext rồi coi đó là an toàn tuyệt đối.** Biến môi trường/secret mount có thể là biện pháp cung cấp secrets trong một số kiến trúc nhưng phải xét quyền process, crash dumps, debug/admin, secret rotation và khả năng key bị lộ. Với dữ liệu nhạy cảm, ưu tiên key management chuyên biệt theo thiết kế đã phê duyệt.

## 25. Multi-tenant và bên thứ ba: ranh giới khóa phải khớp ranh giới dữ liệu

Trong hệ thống nhiều tenant hoặc chia sẻ với partner, một lỗi nghiêm trọng là **grant decrypt quá rộng**.

### Điều kiện cần kiểm tra trước decrypt

| Điều kiện | Ví dụ |
| --- | --- |
| **Principal identity** | Service đã xác thực, tài khoản active và workload được phê duyệt. |
| **Tenant binding** | Tenant của resource khớp scope của principal. |
| **Purpose** | DELIVERY_CONTACT, SUPPORT_RESOLUTION, không phải reuse không duyệt. |
| **Resource/action** | Được xem field nào, đọc hay chỉ dùng qua relay, có được export không? |
| **Sensitivity/category** | Label hiện hành và handling policy tương ứng. |
| **Recipient** | Có được gửi tới vendor cụ thể không; output có need-to-know? |
| **Time and context** | Assignment còn hiệu lực; token/grant chưa hết hạn. |
| **Lifecycle** | Record chưa bị hạn chế/xử lý theo quyết định đang có hiệu lực. |

Một key policy ở KMS **không phải lúc nào có thể kiểm tra toàn bộ điều kiện nghiệp vụ** như ticket assignment hay purpose. Vì vậy cần kết hợp PEP/PDP của ứng dụng, key grants/cryptographic context và các biện pháp chống bypass. Đừng cho rằng KMS biết chính xác một decrypt call phục vụ ticket nào nếu ứng dụng không chứng minh/ràng buộc được.

### Third-party data sharing

Nếu đối tác chỉ cần gửi thông báo, **contact relay API** có thể tốt hơn việc trao ciphertext cùng quyền decrypt. Nếu đối tác cần xử lý ảnh, đánh giá phần nội dung thực sự cần, nơi giải mã, subprocessor và retention của họ. Gửi ciphertext nhưng cũng cung cấp khóa cho đối tác **vẫn là chia sẻ dữ liệu có thể đọc được**, không được coi đã ngăn họ xử lý ngoài mục đích.

### Customer-managed keys

Cho khách hàng quản trị một phần key policy có thể tạo quyền kiểm soát bổ sung, nhưng cần làm rõ ai có thể disable, restore, rotate, export và giữ bản plaintext. Nếu người quản trị khóa làm mất key, dữ liệu có thể không phục hồi; kiến trúc cần quy trình phê duyệt và hỗ trợ khôi phục phù hợp thỏa thuận.

## 26. Availability, hiệu năng và chi phí vận hành

Encryption at rest mang đến các đánh đổi cần được tính trước:

| Yếu tố | Vấn đề | Biện pháp xem xét |
| --- | --- | --- |
| **KMS latency** | Unwrap mỗi object/request có thể tạo độ trễ và chi phí | Thiết kế cache DEK có scope/thời hạn chặt, batching có giới hạn, không mở rộng quyền. |
| **KMS outage** | Ứng dụng không giải mã được | Safe fallback, alert, phương án DR và kiểm thử rủi ro. |
| **Ciphertext expansion** | Nonce, tag, wrapped DEK tăng dung lượng | Capacity planning và metadata version. |
| **CPU** | Mã hóa/giải mã tốn tài nguyên | Dùng thư viện tối ưu, đo trên workload thật. |
| **Search/index** | Field encryption hạn chế query | Điều chỉnh mô hình dữ liệu và use case, không decrypt hàng loạt. |
| **Key rotation** | Re-encrypt nhiều object gây tải | Migration theo lô, canary, checkpoint/idempotency. |
| **Data corruption** | Tag mismatch làm thất bại decrypt | Incident handling, redundancy và restore hợp lệ. |
| **Key loss** | Dữ liệu có thể mất vĩnh viễn | Key lifecycle và DR plan có phân quyền. |
| **Snapshot copies** | Nhiều object versions dùng khóa cũ | Inventory và retention/key version mapping. |

**Không đặt plaintext DEK vào cache dài hạn chỉ để giảm độ trễ**. Nếu bắt buộc cache DEK, cần giới hạn scope, TTL, quyền process, khả năng thu hồi và mô hình rủi ro của memory exposure. Không dùng KMS outage như lý do chuyển từ encrypt sang lưu plaintext không kiểm soát.

## 27. Policy-as-data cho encryption at rest

YAML dưới đây là **mẫu logic để review**, không phải cấu hình chuẩn của một cloud KMS, database hoặc encryption library. Giá trị APPROVED và keyRef phải được kiểm chứng qua quản trị và môi trường thực tế.

~~~yaml
encryptionAtRestPolicy:
  policyId: SENSITIVE_RECORD_AT_REST
  version: "3.0"
  ownerRole: data_security
  dataOwnerRole: support_data_owner
  approvalStatus: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  purposeRegistryRef: TRUSTED_PURPOSE_REGISTRY

  protectedAssets:
    - assetRef: support-ticket-attachments
      classificationRef: RESTRICTED
      purposeRef: SUPPORT_CASE_RESOLUTION
      storageRef: approved-document-store
      encryptionLayers:
        - STORAGE_ENCRYPTION
        - APPLICATION_OBJECT_AEAD
      dekScopeRef: DOCUMENT_OBJECT_SCOPE
      kekRef: KMS_SUPPORT_DOCUMENTS
      cryptoFormatRef: SUPPORT_OBJECT_CIPHER@2
      aadSchemaRef: DOCUMENT_SCOPE_AAD@2
      copyLineageRef: SUPPORT_ATTACHMENT_DERIVED_COPIES
      retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION

    - assetRef: support-contact-field
      classificationRef: CONFIDENTIAL
      purposeRef: SUPPORT_CONTACT
      storageRef: support-database
      encryptionLayers:
        - DATABASE_STORAGE_ENCRYPTION
        - APPLICATION_FIELD_AEAD
      dekScopeRef: CONTACT_PER_RECORD_SCOPE
      kekRef: KMS_SUPPORT_CONTACT
      cryptoFormatRef: CONTACT_FIELD_CIPHER@2
      aadSchemaRef: CONTACT_FIELD_AAD@2
      copyLineageRef: SUPPORT_CONTACT_COPIES
      retentionPolicyRef: SUPPORT_CONTACT_RETENTION

  keyControls:
    keyAdministrationRoleRef: CRYPTO_KEY_ADMIN
    encryptWorkloadPolicyRef: APPROVED_WRITER
    decryptWorkloadPolicyRef: SCOPED_AUTHORIZED_READER
    requireIndependentKeyAccessAudit: true
    noPlaintextKeyInAppConfig: true
    rotateAccordingToApprovedKeyLifecycle: true
    destroyOnlyAfterRetentionAndHoldReview: true

  runtimeControls:
    defaultUnknownAction: DENY_AND_REVIEW
    enforceAuthorizationBeforeDecrypt: true
    failOnAeadTagMismatch: true
    rejectUnsupportedCryptoFormat: true
    prohibitRawPayloadLogging: true
    prohibitPlaintextTemporaryExport: true
    requiredFieldProjectionRef: APPROVED_SENSITIVE_FIELD_VIEW

  lifecycle:
    backupEncryptionPolicyRef: BACKUP_KEY_SEPARATION
    restoreReconciliationRef: RESTORE_POLICY_REAPPLY
    keyVersionInventoryRef: KEY_CIPHERTEXT_DEPENDENCY_MAP
    deletionAndHoldPolicyRef: APPROVED_DATA_DISPOSITION
    verificationRef: ENCRYPTION_AT_REST_CONTROLS

  reapprovalTriggers:
    - new_data_category_or_sensitive_field
    - new_storage_copy_or_region
    - new_decrypting_service_or_recipient
    - kek_or_dek_scope_change
    - crypto_algorithm_or_format_change
    - export_and_backup_change
    - key_incident_or_rotation_failure
    - retention_or_legal_hold_change
~~~

**Policy-as-data không thay thế enforcement.** YAML ghi APPLICATION_OBJECT_AEAD nhưng adapter vẫn upload plaintext thì kiểm soát chưa đạt. Cần test thực tế định dạng object và quyền KMS/PEP, không chỉ rà config.

## 28. Audit và observability không tiết lộ plaintext

Audit nên chứng minh những thao tác nhạy cảm đã xảy ra và có đúng thẩm quyền không:

~~~json
{
  "event": "protected_object_decrypt_attempt",
  "principalRef": "support-service-workload",
  "assetRef": "ticket-attachment-ref",
  "tenantRef": "tenant-8",
  "action": "READ_APPROVED_ATTACHMENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "policyRef": "SENSITIVE_RECORD_AT_REST@3.0",
  "keyRef": "KMS_SUPPORT_DOCUMENTS",
  "cryptoFormatRef": "SUPPORT_OBJECT_CIPHER@2",
  "decision": "DENY",
  "reasonCode": "MISSING_RESOURCE_ASSIGNMENT",
  "correlationRef": "req-opaque-15"
}
~~~

Không ghi plaintext, DEK, KEK, full AAD chứa thông tin cá nhân hoặc raw document vào audit. **Metadata như tenantRef, assetRef và purposeRef vẫn có thể liên kết đến cá nhân hoặc tiết lộ hoạt động**, phải áp dụng classification, access control và retention phù hợp.

### Những chỉ số quan trọng

| Metric | Điều phản ánh |
| --- | --- |
| **Encryption coverage** | Tỷ lệ asset/storage/object versions được mã hóa theo policy. |
| **Unencrypted copy findings** | Số file tạm/log/export/backup chứa plaintext ngoài scope. |
| **Key policy exceptions** | Grants decrypt hoặc key administration quá rộng. |
| **Unusual decrypt volume** | Tăng đột biến số lần unwrap/decrypt theo service/purpose. |
| **Decrypt denied by purpose/tenant** | Những lần thử ngoài phạm vi được chặn. |
| **AEAD tag failure rate** | Lỗi integrity/corruption cần điều tra. |
| **Unsupported crypto format count** | Client/worker không hiểu version đang lưu. |
| **Key rotation backlog** | Số ciphertext vẫn phụ thuộc key/version cần xử lý. |
| **Old key dependencies** | Bản lưu/backup cần old key, lý do và retention. |
| **KMS availability/error rate** | Lỗi khóa làm ảnh hưởng nghiệp vụ và safe fallback. |
| **Restore verification coverage** | Tỷ lệ backup có test decrypt/restore theo quyền. |
| **Deletion/crypto-erasure evidence** | Tỷ lệ scope được xử lý và xác minh, ngoại lệ cần review. |
| **Field plaintext exposure** | Số service/actor thực sự được phép xem giá trị gốc. |

**Encryption coverage 100% không đồng nghĩa minimization đạt 100%.** Một dataset có thể mã hóa mọi bản sao nhưng vẫn được thu thập thừa, giữ quá hạn hoặc cho quá nhiều service được phép giải mã.

## 29. Bộ kiểm thử encryption at rest

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đọc trực tiếp data file/object khi không có khóa | Không thu được plaintext từ ciphertext hợp lệ. |
| Backup logical dump được tạo | Không xuất raw dữ liệu nhạy cảm mà thiếu biện pháp được duyệt. |
| DB user có SELECT nhưng không có key grant app-level | Không đọc được plaintext của field đã bảo vệ theo kiến trúc. |
| Service khác tenant dùng ciphertext và keyRef | Không decrypt ngoài tenant; IAM/PEP/AAD scope được kiểm tra. |
| Gắn ciphertext của record A cho record B | AEAD/AAD hoặc rule khác phát hiện và chặn sử dụng sai context. |
| Một byte ciphertext hoặc authentication tag bị sửa | Giải mã thất bại, không trả dữ liệu. |
| AAD/schema version không khớp | Không bỏ kiểm tra tag hoặc fallback insecure. |
| Hai lần encrypt cùng plaintext trong randomized AEAD | Không mặc định trùng ciphertext; nonce rules phải được tuân thủ. |
| Nonce lifecycle/large-scale encryption | Không reuse cặp key–nonce; có kiểm thử và monitoring theo thiết kế. |
| KMS grant bị thu hồi | Request decrypt mới không sử dụng quyền cũ ngoài policy; cache scope được xem xét. |
| KMS unavailable | Không tự lưu plaintext hay cho phép truy cập không kiểm soát. |
| Policy/label mới nâng sensitivity | Đường decrypt cũ không tự nới quyền. |
| Chỉ có READ_MASKED permission | Response không chứa plaintext dù storage có thể decrypt. |
| Export CSV/report | Chỉ dữ liệu được phép, file export mã hóa và TTL/recipient theo policy. |
| OCR và thumbnail | Bản dẫn xuất được mã hóa/giới hạn và có lifecycle. |
| Queue/DLQ chứa message liên quan PII | Payload tối thiểu, retention và storage protection được xác minh. |
| Debug logs/error tracker | Không thấy DEK, raw PII, ciphertext keys hoặc sensitive exception details. |
| Rotation KEK | Old/new wrapped DEK giải mã theo policy, không mất dữ liệu vô ý. |
| Re-encrypt DEK | Plaintext không lộ ra staging, object versions và key mapping được đối soát. |
| Xóa một record có legal hold khác áp dụng | Không phá hủy key dùng chung làm mất hồ sơ phải giữ. |
| Crypto-erasure được đề xuất | Kiểm kê đủ alternate keys/copies/plaintext và nghĩa vụ, không khẳng định quá mức. |
| Restore snapshot cũ | Khóa hợp lệ, reapply corrections/ACL/retention/deletions trước khi phục vụ. |
| Dev/test environment | Không tự dùng production key hoặc dump dữ liệu thật; ưu tiên synthetic. |
| Một bên thứ ba có ciphertext nhưng không có key | Không thể đọc bằng đường decrypt không được cấp; có kiểm soát metadata và sharing. |

### Kiểm thử không cần dữ liệu cá nhân thật

Dùng synthetic ticket, phone giả và file test có nội dung không nhạy cảm. Cấp service test có key riêng; thử sửa byte, thiếu AAD, sai tenant và missing key. **Không chuyển production DEK hoặc secret sang test** chỉ để chứng minh thuật toán AES hoạt động.

## 30. Bài tập tình huống: bảo vệ ticket, file OCR và backup

Một nền tảng bán hàng vận hành:

~~~text
support-service:
  ticketRef, accountRef, contactPhone, customerMessage,
  attachmentRefs, issueType, dataLabel

document-service:
  stores uploaded PDF/image, preview, thumbnail and OCR text

support-database:
  disk encryption enabled; privileged SQL users can SELECT raw fields

object-storage:
  server-side encryption enabled for original PDFs
  shared staging bucket stores plaintext OCR exports temporarily

analytics:
  nightly raw ticket CSV export to a BI vendor

ai-provider:
  receives full support ticket and attachment for summarization

backups:
  native encrypted snapshot plus weekly SQL logical dump
  restore team has broad shared KMS decrypt grant

key-management:
  one broad key shared by documents from multiple tenants
  application environment contains a long-lived decrypt credential

operational-issues:
  debug logging includes request body and OCR text
  retention trigger for completed tickets was defined
  old OCR previews, exports and test dataset remain after closure
~~~

Nhóm phát triển khẳng định hệ thống đã có **encryption at rest** vì database và object storage đều bật encryption. Data owner muốn kiểm chứng mức bảo vệ của dữ liệu thực tế và giảm phạm vi plaintext/khóa, không chỉ thêm một biểu tượng ổ khóa vào dashboard.

### Nhiệm vụ

1. Xác định **threat model** cho disk snapshot, DB operator, app compromise, vendor, backup và KMS admin.
2. Vẽ sơ đồ **nơi plaintext có thể tồn tại**: DB query, OCR, preview, CSV, AI request, log, backup và test.
3. Chọn **lớp mã hóa** cho database fields, document objects, staging, snapshots và logical dumps; giải thích giới hạn của mỗi lớp.
4. Thiết kế **DEK/KEK envelope** và key access theo tenant/purpose, nói rõ ai có thể unwrap.
5. Xác định **AAD binding**, crypto format, version và rotation/restore lifecycle cho attachment.
6. Đề xuất cách thay **raw export cho BI** bằng aggregate và thay contact plaintext bằng relay khi đủ nhu cầu.
7. Thiết kế **key rotation và xử lý lộ khóa** mà không ngộ nhận rằng chỉ rewrap DEK là đủ.
8. Đánh giá **crypto-erasure** cùng retention trigger, legal hold, copies, backup và export đã phát hành.
9. Đưa ra **test matrix, metrics và bằng chứng** chứng minh giảm nguy cơ và giảm bản sao dữ liệu thừa.

### Hướng giải tham khảo

**Câu 1 – Threat model.** Disk/storage encryption có thể chống lấy file ngoại tuyến; với SQL operator có SELECT plaintext, TDE không bảo vệ ranh giới người vận hành DB. Nếu app bị chiếm quyền và có KMS decrypt grant rộng, dữ liệu vẫn bị đọc qua đường hợp lệ. Cần phân vai key administration và decrypt, không coi encryption là firewall.

**Câu 2 – Data map.** Liệt kê original PDF, OCR text, preview, temp, index, database, CSV, log, trace, AI provider, snapshots, weekly logical dump và test. Mỗi bản copy có owner, purpose, sensitivity, protection, access, retention và khả năng xóa.

**Câu 3 – Các lớp.** Tiếp tục mã hóa volume/TDE và object storage nhưng loại plaintext staging không cần; cân nhắc app-level field encryption cho những trường DB operators không cần đọc; bảo vệ dump theo policy hoặc tránh tạo raw dump thừa. Đối với AI/BI, không gửi toàn bộ hồ sơ chỉ vì dữ liệu được bảo vệ khi lưu.

**Câu 4 – Khóa.** Dùng DEK theo phạm vi object/tenant được phê duyệt, wrap dưới KEK trong KMS, xác định grants theo workload/purpose và tách environment. Không đặt decrypt key dài hạn trong config chung; audit key access và kiểm tra blast radius.

**Câu 5 – AAD và version.** Gắn ciphertext với tenant, ticketRef, field/objectRef và format version bằng AAD được canonicalize. Dùng AEAD phù hợp; không reuse nonce cùng key. Lưu keyRef/wrappedDEK và migration state để restore/rotation an toàn.

**Câu 6 – Minimization.** BI nhận approved aggregate theo tuần và issueType, có kiểm tra nhóm nhỏ; support chỉ thấy masked fields nếu đủ; notification dùng relay thay số gốc. Vendor AI nhận tài liệu/đoạn tối thiểu đã được đánh giá, không reuse trái purpose.

**Câu 7 – Rotation/incident.** Revoke grants, xác định key material có khả năng lộ, cân nhắc re-encrypt bằng DEK mới nếu cần; không xem KEK rewrap là sửa được việc plaintext DEK đã bị lộ. Xem xét snapshot/key dependencies và dữ liệu đã xuất.

**Câu 8 – Lifecycle.** Đối soát retention trigger và hold trước dispose. Kiểm kê alternate DEKs/keys, cached plaintext, backups, đối tác và temp artifacts trước khi kết luận crypto-erasure đủ cho scope. Không hủy KEK dùng chung làm mất object phải giữ.

**Câu 9 – Evidence.** Test truy cập cross-tenant, DB SELECT vs app field ciphertext, KMS deny, tag/AAD tamper, raw export scanner, staging cleanup, restore reapply policy, crypto format version và key migration. Theo dõi encrypted asset coverage nhưng ưu tiên **plaintext exposure, unencrypted copies và số service có decrypt grants**.

## 31. Sai lầm thường gặp

| Sai lầm | Vì sao không đủ hoặc nguy hiểm | Hướng cải thiện |
| --- | --- | --- |
| Database bật TDE nên mọi người không đọc được dữ liệu | DB engine vẫn trả plaintext cho user/service có SELECT | Access control và field encryption nếu cần ranh giới riêng. |
| Mã hóa dữ liệu là ẩn danh | Có thể giải mã với khóa và liên kết metadata | Không hạ nhãn hoặc bỏ khỏi data inventory. |
| Có encryption thì được thu thập/giữ thêm dữ liệu | Mã hóa không làm dữ liệu thừa trở nên cần thiết | Data minimization và retention độc lập. |
| Dùng cùng key cho mọi tenant và purpose | Lộ khóa ảnh hưởng phạm vi lớn | Thiết kế key hierarchy/scope và IAM. |
| Lưu khóa cùng ciphertext, cùng quyền | Attacker có thể lấy cả hai | KMS/HSM, quyền và identity tách thật. |
| Dùng một mật khẩu hay chuỗi hardcode làm AES key | Thiếu lifecycle, độ mạnh và rotation an toàn | KMS-generated keys, CSPRNG và vault. |
| AES-GCM reuse cùng key–nonce | Có thể phá vỡ bảo mật mode | Nonce strategy được thiết kế và kiểm chứng. |
| Không kiểm tra tag khi decrypt lỗi | Mất bảo đảm integrity/anti-tamper | AEAD tag verification bắt buộc. |
| Dùng AES-XTS như authenticated file encryption | XTS không cung cấp AEAD integrity | Chọn mode/thiết kế phù hợp tầng. |
| AAD chứa PII và được coi như đã mã hóa | AAD được xác thực, không được giấu | AAD metadata tối thiểu, canonicalized. |
| Chỉ mã hóa file gốc | OCR preview, temp, index, dump/log vẫn plaintext | Inventory và protection cho mọi bản dẫn xuất. |
| Bật SSE thì mọi đối tác không đọc được object | GET + KMS decrypt có thể trả plaintext | Recipient/field/purpose scope và grants. |
| Permission READ đồng nghĩa DETOKENIZE/EXPORT | Tác vụ có bề mặt rủi ro riêng | Action-specific authorization. |
| Encrypt dữ liệu nhưng log raw để debug | Log là bản sao nhạy cảm mới | Audit metadata, redaction tại nguồn. |
| Bật deterministic encryption cho mọi field để tìm kiếm | Có thể lộ equality/frequency và liên kết | Threat model và query design riêng. |
| Rewrap DEK là xử lý xong key compromise | DEK cũ bị lộ vẫn giải mã payload | Re-encrypt nếu phù hợp, điều tra scope. |
| Xóa wrapped DEK là đã xóa mọi dữ liệu | Backup/keys/plaintext/export khác có thể còn | Copy lineage, key dependency và verification. |
| Hủy KEK chung để xóa một hồ sơ | Có thể mất hồ sơ khác còn nghĩa vụ hoặc hold | Key scope nhỏ hơn và approval. |
| Rotation mọi key lập tức luôn an toàn | Có thể mất khả năng restore/cause outage | Inventory dependency, migration và test. |
| KMS unavailable thì fallback lưu plaintext | Tạo lỗ hổng mới | Safe failure, alert và DR có phê duyệt. |
| Backup encrypted nên restore không cần review | Có thể khôi phục quyền cũ và dữ liệu đã xóa | Restore reconciliation và reapply policy. |
| Mã hóa đồng nghĩa chống ransomware | Tiến trình có quyền vẫn có thể phá dữ liệu | Backup bất biến, least privilege và incident response. |
| AES performance tốt nên decrypt toàn bảng để query | Mở rộng plaintext exposure và chi phí | Thay query model/aggregate hoặc task API. |
| Test dùng production key và dump | Tạo bản sao bí mật nguy hiểm | Synthetic data, test keys, quyền môi trường riêng. |

## 32. Checklist tự đánh giá

- Tôi định nghĩa đúng **encryption at rest** và phân biệt với in transit/in use?
- Tôi giải thích được **threat model** và những hành vi mã hóa lưu trữ không tự chặn được?
- Tôi biết khác nhau giữa **full-disk, file-level, DB TDE, SSE, application field encryption và client-side encryption**?
- Tôi phân biệt **confidentiality, integrity** và lý do sử dụng **AEAD** cho payload cấp ứng dụng khi phù hợp?
- Tôi hiểu **AES-GCM nonce không được lặp trên cùng key** và vì sao XTS không là AEAD?
- Tôi thiết kế được **DEK, KEK, envelope encryption và key reference**?
- Ai có quyền **encrypt, decrypt, unwrap, rotate, disable và destroy** đã được xác định rõ?
- Có tách **workload identity, tenant, purpose và key scope** để giảm blast radius?
- Tôi biết **AAD xác thực context nhưng không che nội dung AAD**, và cần canonicalization?
- Ciphertext có **format/key version, nonce/tag và policy metadata** đủ để quản lý vòng đời?
- Có **authorization tại điểm decrypt**, không coi khả năng gọi KMS là quyền đọc mọi hồ sơ?
- Nếu chỉ cần masked view/action API, hệ thống có tránh trả plaintext ra caller không?
- Tôi đã kiểm kê **WAL/temp/swap, OCR/thumbnail/index, queue/DLQ, log và cache**?
- Backup, snapshot, replica và logical dump có **threat model và chính sách khóa/restore** riêng?
- Một bên thứ ba có nhận ciphertext cùng khả năng decrypt không, và scope đã được phê duyệt chưa?
- Với BI/report, tôi có ưu tiên **aggregate tại nguồn** thay raw export không?
- Tôi phân biệt **KEK rotation, DEK rewrap, DEK re-encryption, grant revocation và key destruction**?
- Khi nghi lộ khóa, tôi không coi **rewrap cùng DEK** là khắc phục mọi tình huống?
- Crypto-erasure có đánh giá **alternate keys, plaintext copies, backup, legal hold và retention**?
- Khi dữ liệu đến hạn, có **eligibility evaluation và copy reconciliation** trước khi tuyên bố đã xóa?
- Khi restore, có áp lại **các quyết định sửa/xóa, ACL, policy và key restrictions** hiện hành?
- Có kiểm thử **tamper tag/AAD, cross-tenant, key deny, rotation, restore và decrypt grant drift**?
- Audit có ghi **outcome, policyRef, keyRef, reasonCode** mà không lưu plaintext/keys?
- Metrics có kiểm soát **unencrypted copies, số người/service có decrypt permission và key dependencies**, không chỉ cờ encrypted=true?
- Development/test dùng **synthetic datasets và khóa riêng**, tránh copy production dump hoặc secret?
- Tôi có thể chứng minh **mã hóa, phân quyền, minimization và retention** phối hợp theo cùng một data map?

**Kết quả học tập mong đợi:** người học có thể đánh giá ranh giới thực của encryption at rest, lựa chọn mức mã hóa phù hợp với data category, sensitivity và threat model, thiết kế envelope encryption với DEK/KEK và KMS/HSM, bảo vệ nonce/AAD/key lifecycle, áp dụng quyền giải mã theo tenant/purpose/action, kiểm soát dữ liệu gốc và các bản sao ở database, object storage, log, backup, export và test; đồng thời thực hiện rotation, restore, retention và crypto-erasure một cách có bằng chứng, không coi mã hóa là sự thay thế cho tối thiểu hóa, masking, phân quyền và xóa dữ liệu đúng phạm vi.
