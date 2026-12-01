# Secret data: Dữ liệu cấp bí mật

Không phải mọi dữ liệu nội bộ đều có mức độ rủi ro như nhau. Một tài liệu hướng dẫn dùng trong công ty thường cần hạn chế chia sẻ ra ngoài, nhưng việc lộ **khóa riêng dùng để ký giao dịch**, **chiến lược kinh doanh tối mật** hoặc **bộ dữ liệu nhạy cảm quy mô lớn** có thể gây hậu quả nghiêm trọng hơn nhiều. Để tránh áp dụng cùng một chế độ bảo vệ cho tất cả thông tin, tổ chức cần phân loại và xác định cách xử lý **secret data** (dữ liệu cấp bí mật).

Bài học thuộc chương **Phân loại mức độ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể giải thích ý nghĩa của cấp phân loại `SECRET`; xác định khi nào một data asset hoặc trường dữ liệu cần cấp bảo vệ cao; phân biệt nhãn phân loại với loại bí mật kỹ thuật; mô tả các kiểm soát thu thập, truy cập, truyền, lưu trữ, chia sẻ, sử dụng và xóa; đồng thời kiểm tra xem nhãn và biện pháp bảo vệ có được duy trì qua hệ thống nguồn, bản sao, log, backup và môi trường test hay không.

## 1. Secret data là gì?

Trong quản trị dữ liệu, **secret data** thường chỉ thông tin được tổ chức xếp ở **cấp bảo mật rất cao**: nếu bị tiết lộ hoặc sử dụng sai, thông tin có thể gây thiệt hại nghiêm trọng cho tổ chức, khách hàng, đối tác hoặc các bên liên quan. Chỉ những người và hệ thống có nhu cầu công việc rõ ràng, được cấp quyền phù hợp mới được truy cập.

Một chính sách minh họa có thể dùng bốn mức:

| Mức | Ý nghĩa minh họa | Ví dụ |
|---|---|---|
| `PUBLIC` | Được phép công bố rộng rãi | Tài liệu sản phẩm đã được phát hành |
| `INTERNAL` | Phục vụ hoạt động nội bộ, không chủ động công khai | Quy trình làm việc không nhạy cảm |
| `CONFIDENTIAL` | Lộ lọt có thể gây thiệt hại đáng kể; chỉ chia sẻ có kiểm soát | Báo cáo doanh thu nội bộ, dữ liệu khách hàng cần bảo vệ |
| `SECRET` | Lộ lọt hoặc bị dùng sai có thể gây hậu quả nghiêm trọng; kiểm soát chặt nhất trong ví dụ này | Khóa riêng production, tài liệu thương vụ đặc biệt nhạy cảm |

**Đây không phải hệ phân loại bắt buộc hoặc thang mức thống nhất trên mọi tổ chức.** Có nơi dùng `RESTRICTED`, `HIGHLY_CONFIDENTIAL`, `TOP_SECRET` hoặc những mức khác thay cho, phía trên hoặc dưới `SECRET`. Tên nhãn chỉ có ý nghĩa khi chính sách nội bộ định nghĩa cụ thể tiêu chí, người có quyền phân loại, biện pháp bắt buộc và quy trình rà soát.

### 1.1. Không nhầm cấp `SECRET` với một “secret” kỹ thuật

Trong kỹ thuật phần mềm, từ *secret* còn chỉ **giá trị bí mật dùng để xác thực hoặc mã hóa**, như API key, mật khẩu, private key, token và connection credential. Hai cách dùng có liên quan nhưng không đồng nhất:

- **Cấp phân loại `SECRET`** cho biết mức độ cần bảo vệ của một tài sản dữ liệu theo chính sách. Một kế hoạch sáp nhập nhạy cảm có thể mang nhãn `SECRET` nhưng không chứa mật khẩu.
- **Secret kỹ thuật** là một loại dữ liệu có tính năng bảo mật đặc thù; nếu lộ có thể cho phép giả mạo danh tính hoặc truy cập trái phép. Nhiều tổ chức xếp chúng vào `SECRET` hoặc mức bảo vệ tương đương.
- **Dữ liệu cá nhân** là một nhóm dữ liệu theo bản chất và ngữ cảnh; có thể được phân loại `CONFIDENTIAL`, `SECRET` hoặc cấp khác dựa trên rủi ro và nghĩa vụ. Không tự kết luận mọi dữ liệu cá nhân đều mang nhãn `SECRET`, cũng không suy ra dữ liệu không phải cá nhân thì an toàn để công khai.

Bài học sử dụng **`SECRET` như một cấp phân loại** và có ví dụ về bí mật kỹ thuật vì đây là nhóm cần được kiểm soát đặc biệt.

## 2. Vì sao cần cấp bảo vệ `SECRET`?

Nếu một tổ chức chỉ có hai trạng thái “công khai” và “nội bộ”, những người có quyền đọc tài liệu thông thường có thể vô tình được tiếp cận cả thông tin nguy cơ rất cao. Một cấp `SECRET` giúp xác định **tập con cần kiểm soát nghiêm ngặt** hơn về quyền, nơi lưu, thiết bị, lưu vết và việc chia sẻ.

Ba khía cạnh ảnh hưởng cần xem xét:

| Khía cạnh | Câu hỏi đánh giá | Minh họa |
|---|---|---|
| **Confidentiality** — tính bí mật | Nếu thông tin bị lộ, ai có thể bị ảnh hưởng và mức thiệt hại thế nào? | Khóa riêng bị lộ có thể khiến kẻ khác giả mạo dịch vụ |
| **Integrity** — tính toàn vẹn | Nếu dữ liệu bị sửa, có thể gây quyết định hoặc hành động sai không? | Cấu hình bí mật bị thay đổi khiến ứng dụng kết nối tới hệ thống giả |
| **Availability** — tính sẵn sàng | Nếu dữ liệu/khóa không dùng được, dịch vụ có bị gián đoạn nghiêm trọng không? | Mất quyền truy cập khóa mã hóa có thể khiến hệ thống không giải mã được dữ liệu |

Tên `SECRET` chủ yếu nhấn mạnh **tính bí mật**, nhưng thiết kế kiểm soát vẫn phải xét tính toàn vẹn và sẵn sàng. Chẳng hạn, mã hóa dữ liệu nhưng không có phương án quản lý/khôi phục khóa sẽ tạo nguy cơ mất dữ liệu; ngược lại, sao chép khóa rộng rãi để tiện khôi phục lại tăng nguy cơ lộ.

**Mục tiêu của phân loại** là đặt đúng mức bảo vệ dựa trên hậu quả có thể xảy ra, không phải gắn nhãn thật cao cho mọi dữ liệu. Gắn `SECRET` quá rộng có thể làm tăng chi phí, gây khó vận hành và khiến người dùng tìm cách né kiểm soát.

## 3. Khi nào dữ liệu nên được xếp ở mức `SECRET`?

Một data owner, phối hợp với security owner và những vai trò liên quan, nên đánh giá theo **kịch bản tác động**, không chỉ nhìn tên cột.

Những tín hiệu có thể dẫn tới mức `SECRET`:

1. **Có thể cấp quyền hoặc giả mạo khi bị lộ:** private key, credential đặc quyền, mã phục hồi nhạy cảm hoặc token có quyền rộng.
2. **Có thể làm lộ tập dữ liệu lớn hoặc nhạy cảm:** bản export toàn bộ hồ sơ người dùng, dữ liệu hợp nhất có khả năng gây tác động nghiêm trọng nếu bị truy cập sai.
3. **Có giá trị chiến lược đặc biệt:** bí mật thương mại, kế hoạch thương vụ hoặc nghiên cứu nội bộ có hậu quả lớn khi bị công bố trước thời điểm phù hợp.
4. **Có thể gây ảnh hưởng nghiêm trọng cho cá nhân:** dữ liệu có mức nhạy cảm cao và quy mô hoặc ngữ cảnh khiến lộ lọt gây nguy cơ đáng kể.
5. **Được ràng buộc bằng nghĩa vụ bảo mật cao:** hợp đồng, cam kết hoặc quy định yêu cầu chế độ bảo vệ nghiêm ngặt; cần xác định rõ nghĩa vụ áp dụng.
6. **Là thành phần nền tảng của hệ thống bảo vệ:** khóa ký, vật liệu khóa quan trọng, cấu hình nhạy cảm có thể làm vô hiệu hóa kiểm soát an ninh.

Quyết định phải xét **ngữ cảnh**. Một khóa API chỉ có quyền đọc dữ liệu giả lập trong môi trường test có tác động khác khóa production có thể thay đổi tài chính hoặc truy xuất toàn bộ hồ sơ người dùng. Tuy nhiên, khóa test cũng không được coi là công khai chỉ vì không hoạt động ở production.

### 3.1. Ví dụ và phản ví dụ

| Data asset hoặc trường | Phân loại sơ bộ có thể cân nhắc | Lý do / điểm cần kiểm tra |
|---|---|---|
| Private key ký token của hệ thống production | `SECRET` | Có khả năng làm giả hoặc chiếm quyền; cần quản lý khóa nghiêm ngặt |
| Token truy cập đặc quyền có hiệu lực | `SECRET` | Người có token có thể thực hiện thao tác nhạy cảm |
| Tài liệu chiến lược kinh doanh chưa công bố | `SECRET` nếu tác động lộ lọt nghiêm trọng | Chủ sở hữu phải xác nhận tác động và phạm vi người xem |
| Bản sao dữ liệu khách hàng quy mô lớn | `SECRET` hoặc mức bảo vệ nghiêm ngặt tương đương tùy tổ chức | Quy mô, độ nhạy cảm, khả năng suy luận và nghĩa vụ liên quan |
| Một email liên hệ khách hàng | Thường cần bảo vệ nhưng chưa đủ để mặc định `SECRET` | Phân loại dựa trên loại dữ liệu, mục đích, ngữ cảnh và nguy cơ |
| Hướng dẫn cài đặt công khai | `PUBLIC` nếu đã được phê duyệt công bố | Không tự tăng cấp chỉ vì là tài liệu kỹ thuật |
| Password đã được băm đúng cách | Vẫn cần bảo vệ nghiêm ngặt | Băm làm giảm nguy cơ lộ mật khẩu gốc nhưng không biến database thành dữ liệu công khai |
| Dữ liệu đã masking/tokenization | Cần đánh giá lại, chưa chắc hạ cấp | Có thể khôi phục, liên kết hoặc tái nhận diện qua nguồn khác |

Những giá trị trong bảng là ví dụ. Thang phân loại chính thức của tổ chức mới quyết định mức nhãn và biện pháp tương ứng.

## 4. Phân loại theo tài sản, trường và bản sao

Một đơn vị dữ liệu có thể chứa nhiều trường khác mức nhạy cảm:

| Tài sản | Trường | Mức minh họa | Cách quản lý |
|---|---|---|---|
| `deployment_config` | `service_name` | `INTERNAL` | Có thể chia sẻ trong nhóm vận hành |
| `deployment_config` | `prod_api_key` | `SECRET` | Không đưa vào config plain text hay log; lấy từ nơi quản lý secret |
| `orders` | `order_date` | `INTERNAL` hoặc cao hơn theo bối cảnh | Dùng cho báo cáo theo mục đích |
| `orders` | `payment_token` | Theo khả năng sử dụng, thường nhạy cảm cao | Cần giới hạn quyền và tránh export không cần thiết |
| `finance_strategy` | Toàn bộ tài liệu | `SECRET` nếu tác động cao | Kiểm soát ở cấp file/asset và phiên bản |

Nếu một tài sản chứa trường `SECRET` mà nền tảng **không thể áp dụng chính sách theo cột**, thường phải bảo vệ cả tài sản ở mức phù hợp hoặc thiết kế lại để tách trường nhạy cảm. Một nhãn chung `INTERNAL` cho bảng có khóa bí mật là dấu hiệu sai phân loại.

Ngược lại, không nên **hạ cấp tự động** đầu ra chỉ vì dữ liệu được chuyển sang JSON, CSV, backup hoặc object storage. Dữ liệu vẫn có độ nhạy cảm theo nội dung và khả năng sử dụng. Nếu tạo bản thống kê chỉ chứa số đếm tổng hợp, phải đánh giá tác động và nguy cơ suy luận trước khi cấp nhãn thấp hơn.

### 4.1. Quy tắc kế thừa nhãn

- **Sao chép nguyên vẹn:** nhãn và nghĩa vụ xử lý của nguồn phải theo bản sao hoặc được tái lập bằng metadata đáng tin.
- **Join dữ liệu:** đánh giá kết quả theo nguồn nhạy cảm nhất có liên quan và khả năng tạo ra thông tin nhạy cảm mới. Nếu nhiều mục đích không tương thích, việc ghép dữ liệu có thể phải bị chặn.
- **Masking và pseudonymization:** dữ liệu có thể vẫn liên kết được với cá nhân hoặc khóa gốc; không tự động đổi nhãn thành `PUBLIC`.
- **Anonymization hoặc tổng hợp:** chỉ hạ cấp nếu phương pháp và rủi ro được kiểm chứng, có người phê duyệt và lưu bằng chứng.
- **Thiếu nhãn hoặc nguồn gốc:** với hệ thống xử lý dữ liệu nhạy cảm, ưu tiên từ chối, cô lập hoặc yêu cầu phân loại lại; không mặc định là dữ liệu công khai.

**Persistent label** là khả năng duy trì liên kết dữ liệu với phân loại trong quá trình xử lý. Nó khác việc ghi một nhãn vào tài liệu rồi để mọi hệ thống downstream tự quyết định có tuân thủ hay không.

## 5. Metadata của tài sản `SECRET`

Một nhãn chỉ chứa chuỗi `SECRET` chưa đủ để thiết kế kiểm soát và truy vết. Bản ghi inventory nên liên kết nhãn với owner, mục đích, nơi lưu, bên nhận, policy và lịch rà soát.

Ví dụ một bản ghi **chỉ chứa metadata minh họa**:

```yaml
asset_id: identity-platform/token-signing-key
display_name: Production token signing private key
asset_type: cryptographic_key
environment: production

classification:
  level: SECRET
  data_category: CRYPTOGRAPHIC_KEY_MATERIAL
  policy_id: DATA_CLASSIFICATION_V3
  label_version: 4
  classified_by: identity-security-owner

ownership:
  data_owner: identity-platform-owner
  security_owner: security-architecture
  technical_custodian: platform-operations

purposes:
  - sign_issued_tokens
authorized_consumers:
  - token-issuer-service

storage:
  location_ref: managed-key-service/key-alias
  exportable_as_plaintext: false

controls:
  access: workload_identity_least_privilege
  encryption: managed_by_key_service
  log_key_material: false
  production_to_test_copy: forbidden
  rotation_policy_ref: TOKEN_SIGNING_KEY_LIFECYCLE_V2
  audit_metadata_only: true

lifecycle:
  retention_policy_ref: TOKEN_KEY_RETENTION_V2
  compromise_response_ref: TOKEN_KEY_COMPROMISE_RUNBOOK_V1

review:
  last_reviewed_on: "2026-11-30"
  review_on_scope_change: true
```

Ở ví dụ này, `location_ref` là **định danh tham chiếu**, không phải khóa riêng. Không lưu giá trị private key, mật khẩu, token, mã khôi phục hay chuỗi kết nối thật trong catalog, trong hồ sơ review hoặc trong tài liệu học tập.

Các policy ID và cách đặt tên chỉ là đề xuất mô tả; công nghệ thực tế có thể quản lý khóa trong HSM, KMS hoặc hệ thống chuyên dụng phù hợp.

### 5.1. Phân biệt classification với các nhãn khác

Một asset có thể đồng thời mang nhiều chiều metadata:

- `classification: SECRET` — mức bảo vệ về độ nhạy cảm.
- `category: PERSONAL_DATA` hoặc `CRYPTOGRAPHIC_KEY_MATERIAL` — loại dữ liệu.
- `allowed_purposes` — mục đích xử lý được phê duyệt.
- `retention_policy_ref` — quy tắc giữ và xóa.
- `legal_hold` hoặc `restricted_export` — trạng thái/điều kiện kiểm soát có căn cứ.

Không dùng mức `SECRET` để suy ra **thời hạn retention** hoặc **căn cứ pháp lý** một cách tự động. Dữ liệu có cùng mức nhạy cảm nhưng phục vụ mục đích khác nhau có thể cần chính sách thời hạn và xử lý riêng.

## 6. Kiểm soát bắt buộc trong vòng đời secret data

Một chính sách phân loại chỉ có giá trị khi các hệ thống thực thi phù hợp. Các nhóm kiểm soát tiêu biểu:

| Giai đoạn | Câu hỏi kiểm tra | Kiểm soát tham khảo |
|---|---|---|
| **Thu thập** | Có thật sự phải nhận giá trị `SECRET` không? | Hạn chế trường và nguồn; không yêu cầu credential thừa; xác minh nguồn |
| **Tạo/sinh ra** | Giá trị được tạo an toàn và ở đâu? | Cơ chế sinh secret/key chuyên dụng; không đưa vào mã nguồn hoặc artifact không được bảo vệ |
| **Gắn nhãn** | Ai xác định nhãn và cấp quyền? | Data owner và security owner rà soát; metadata có phiên bản |
| **Lưu trữ** | Giá trị có được bảo vệ khi lưu không? | Mã hóa, quản lý khóa, phân quyền ở cấp dịch vụ, tách môi trường |
| **Truy cập** | Ai được đọc và để làm việc gì? | Xác thực mạnh, least privilege, chỉ cấp quyền theo nhu cầu; tài khoản máy được quản lý |
| **Truyền** | Giá trị qua những ranh giới nào? | Kênh truyền bảo vệ, xác thực hai phía khi phù hợp; không đưa vào URL/query hay sự kiện không cần |
| **Xử lý** | Giá trị có bị sao chép sang bộ nhớ, tiến trình hoặc bản tạm? | Hạn chế giải mã, tránh in debug, không tạo file tạm không kiểm soát |
| **Chia sẻ/xuất** | Người nhận có mục đích và khả năng bảo vệ? | Phê duyệt theo mục đích, kiểm soát export, mã hóa/chuyển giao phù hợp và audit |
| **Giám sát** | Có thể phát hiện truy cập trái phép hoặc lộ lọt? | Audit metadata, cảnh báo bất thường, quét secret theo quy trình được duyệt |
| **Duy trì/xóa** | Khi nào không còn cần và còn bản sao nào? | Retention, thu hồi/rotation, xóa dữ liệu và khóa theo quy trình, backup lifecycle |

Những kiểm soát này cần được điều chỉnh theo loại `SECRET`. Một tài liệu chiến lược cần kiểm soát người xem, bản xuất và lịch hủy; một private key lại cần kiểm soát tạo khóa, xuất khóa, vòng quay, quyền sử dụng và cơ chế thu hồi rất đặc thù.

### 6.1. Least privilege và need-to-know

**Least privilege** nghĩa là chủ thể chỉ có những quyền tối thiểu cần thực hiện tác vụ. **Need-to-know** bổ sung rằng kể cả một nhân viên thuộc tổ chức, việc truy cập dữ liệu `SECRET` vẫn cần nhu cầu công việc cụ thể và được phê duyệt.

Ví dụ: dịch vụ `token-issuer` chỉ cần thao tác ký bằng khóa. Nếu nền tảng hỗ trợ, dịch vụ nên gọi API ký của KMS/HSM **mà không xuất private key ra ứng dụng**. Bộ phận phân tích hoặc dịch vụ báo cáo không có lý do nhận khóa, dù cùng sử dụng dữ liệu xác thực.

Các quyền đặc biệt hoặc quyền truy cập khẩn cấp phải được kiểm soát: có lý do, giới hạn thời gian, ghi dấu vết và được rà soát. Không dùng một tài khoản kỹ thuật chung có quyền đọc toàn bộ secret cho nhiều dịch vụ không liên quan.

### 6.2. Không lưu secret vào mã nguồn và cấu hình công khai

Đối với bí mật kỹ thuật:

- Không hardcode private key, API key, mật khẩu hoặc token trong repository, tài liệu hướng dẫn, Docker image hay template CI.
- Tránh truyền qua CLI argument, URL, query string hoặc biến debug có thể bị thu thập bởi công cụ khác; chọn cơ chế cấp phát bí mật an toàn phù hợp nền tảng.
- Dùng secret manager hoặc giải pháp quản lý khóa có phân quyền, audit và cơ chế luân chuyển.
- Hạn chế đọc giá trị gốc; ưu tiên quyền “sử dụng khóa” qua API thay vì quyền “xuất khóa”.
- Nếu secret bị lộ, cần thu hồi/luân chuyển và đánh giá phạm vi truy cập; **xóa commit chứa secret không làm secret đã lộ trở nên an toàn trở lại**.

Các biện pháp này đặc biệt cần thiết khi dữ liệu loại bí mật kỹ thuật được xếp vào cấp `SECRET`; tuy nhiên không phải mọi asset `SECRET` đều có cơ chế rotation như mật khẩu hay khóa API.

## 7. Luồng dữ liệu và các điểm dễ mất bảo vệ

```mermaid
flowchart LR
    A["Nguồn bí mật / owner"] --> B["Phân loại SECRET và gắn metadata"]
    B --> C["Kho lưu có kiểm soát"]
    C --> D["Dịch vụ được cấp quyền theo mục đích"]
    D --> E{"Có cần xuất / chia sẻ?"}
    E -- "Không" --> F["Chỉ thực hiện xử lý được phép"]
    E -- "Có" --> G["Kiểm tra người nhận và policy"]
    G -- "Đạt" --> H["Chuyển an toàn + giữ nhãn"]
    G -- "Không" --> I["Từ chối / cách ly"]
    F --> J["Retention, thu hồi và xóa"]
    H --> J
    C -. "Kiểm soát bản sao" .-> K["Backup / replica"]
    D -. "Không log giá trị SECRET" .-> L["Log metadata tối thiểu"]
```

Sơ đồ cho thấy dữ liệu có thể được dùng để hoàn thành một thao tác mà **không cần tiết lộ giá trị gốc cho mọi bước downstream**. Rủi ro thường xuất hiện khi hệ thống dùng bản sao không có nhãn hoặc không có cùng biện pháp bảo vệ.

### 7.1. Log, trace và giám sát

Một hệ thống được mã hóa ở database vẫn có thể làm lộ `SECRET` trong log nếu ghi request body, exception, HTTP header, môi trường chạy hoặc thông báo lỗi.

Một log an toàn thường chỉ cần:

- Định danh dịch vụ/actor hoặc correlation ID đã kiểm soát.
- Thao tác, trạng thái cho phép hoặc từ chối.
- Tham chiếu tài sản và phiên bản policy khi cần kiểm toán.
- Thời điểm và mã lỗi không chứa secret.

Không ghi giá trị private key, access token, mật khẩu hay thông tin nhạy cảm không cần thiết. Đừng chỉ dựa vào một biểu thức redaction đơn giản; cần kiểm thử những đường đi khác nhau: lỗi validation, retry, debug, proxy, trace, APM và crash report.

### 7.2. Backup, replica và snapshot

Bản backup chứa `SECRET` thường phải được bảo vệ ở mức tương ứng: phân quyền, mã hóa, tách trách nhiệm, quản lý khóa và kiểm soát nơi lưu. Một số dữ liệu bí mật kỹ thuật còn có yêu cầu riêng về backup khóa và khả năng khôi phục.

Cần định nghĩa thời gian giữ bản backup và cách xử lý dữ liệu đã hết hạn khi restore. Không tuyên bố một bản ghi đã bị xóa hoàn toàn nếu vẫn còn bản snapshot có thể khôi phục mà chưa được kiểm soát hoặc xử lý theo chính sách.

### 7.3. Development, staging và test

Không sao chép nguyên bộ dữ liệu `SECRET` từ production sang test chỉ để thuận tiện. Ưu tiên dữ liệu giả lập, token thử riêng, khóa được tạo cho môi trường test và dữ liệu được tổng hợp hoặc giảm nhạy cảm phù hợp.

Nếu một tình huống đặc biệt thật sự cần dùng dữ liệu production, phải đánh giá và phê duyệt mục đích, phạm vi, nơi nhận, bảo vệ, retention và xóa; đồng thời kiểm thử để bảo đảm các hệ thống ghi log, CI artifact và backup của môi trường test không tạo đường rò rỉ.

## 8. Secret data và tối thiểu hóa dữ liệu

Phân loại `SECRET` xác định **mức bảo vệ**, còn tối thiểu hóa xác định **có nên thu thập, tạo, lưu hoặc chia sẻ thông tin đó hay không**. Mã hóa tốt không làm cho việc giữ dữ liệu thừa trở nên cần thiết.

Một số cách giảm rủi ro từ gốc:

| Nhu cầu nghiệp vụ | Cách làm dễ tạo dữ liệu thừa | Hướng giảm thu thập và chia sẻ |
|---|---|---|
| Ký token | Mọi dịch vụ cùng có bản private key | Chỉ một dịch vụ hoặc KMS/HSM thực hiện thao tác ký |
| Kiểm tra mật khẩu | Lưu mật khẩu gốc để so sánh | Dùng cơ chế password hashing phù hợp, không lưu mật khẩu gốc |
| Đo doanh thu | Sao chép toàn bộ đơn hàng cùng thông tin liên hệ | Tổng hợp chỉ số cần thiết trước khi chuyển sang analytics |
| Điều tra sự cố | Log toàn bộ request và credential | Ghi event metadata, mã lỗi và dấu vết tối thiểu |
| Tạo môi trường test | Dùng bản dump production đầy đủ | Dữ liệu tổng hợp/giả lập; secret test riêng |
| Chia sẻ hồ sơ | Xuất nguyên bảng chứa nhiều cột không liên quan | Chọn tối thiểu các trường và bản ghi theo mục đích đã duyệt |

Ví dụ: dashboard cần đếm số người dùng đăng nhập thất bại. Không có lý do giữ token gốc hoặc password được nhập vào log chỉ để tạo một chỉ số `failed_login_count`.

### 8.1. Giữ đúng mục đích, không sử dụng lại tùy ý

Một tài sản được phân loại `SECRET` có thể phục vụ **một mục đích cụ thể**, chẳng hạn ký token hoặc triển khai một thương vụ nội bộ. Việc cấp quyền dựa trên phân loại **chưa đủ** nếu người nhận muốn dùng dữ liệu cho mục đích khác.

Khi có đề xuất mới (ví dụ đưa tài liệu bí mật vào công cụ AI ngoài hệ thống hoặc dùng dữ liệu khách hàng cho phân tích mới), cần kiểm tra compatibility của mục đích, điều kiện xử lý, quyền chia sẻ, khả năng lưu dữ liệu của bên nhận và các kiểm soát cần thiết. Chưa đủ căn cứ thì dừng hoặc chuyển thẩm định.

## 9. Retention, rotation, thu hồi và xóa

Giữ dữ liệu `SECRET` lâu hơn nhu cầu làm tăng phạm vi rủi ro. Tuy nhiên, **thời hạn lưu** phải xuất phát từ mục đích, nghĩa vụ và vòng đời cụ thể, không có một con số áp dụng chung cho mọi tài sản `SECRET`.

| Loại tài sản | Điểm kích hoạt vòng đời | Hành động cần xem xét |
|---|---|---|
| Token truy cập ngắn hạn | Hết hạn/thu hồi | Ngừng chấp nhận token, hạn chế lưu bản sao/log và xóa theo policy |
| API credential | Thay đổi quyền, hết mục đích, nghi bị lộ | Thu hồi, thay credential, cập nhật bên dùng và xử lý bản cũ |
| Private key ký | Hết vòng đời khóa hoặc bị nghi compromise | Chuyển khóa, cập nhật verifier theo thiết kế, thu hồi quyền dùng; giữ/xóa khóa cũ có kiểm soát |
| Tài liệu chiến lược | Công bố có phê duyệt hoặc hết giá trị sử dụng | Rà soát phân loại, lưu/xóa theo nhu cầu và nghĩa vụ |
| Dataset nhạy cảm | Kết thúc mục đích hoặc điều kiện xóa có hiệu lực | Xóa hoặc chuyển dạng phù hợp, xử lý bản sao và lineage |

**Rotation** là thay secret/key còn được dùng bằng giá trị mới để giảm rủi ro từ giá trị cũ. **Revocation** là chấm dứt hiệu lực hoặc quyền sử dụng giá trị; **deletion** là xử lý các bản sao lưu trữ. Ba hoạt động có quan hệ nhưng **không thay thế nhau**. Xóa một token khỏi database không vô hiệu hóa token còn được backend chấp nhận; thu hồi credential cũng không tự động xóa các bản copy đã bị ghi log.

Với dữ liệu bí mật không phải credential, rotation thường không có ý nghĩa. Cần áp dụng thời hạn retention và quy trình rà soát, hủy hoặc giải mật nếu phù hợp.

### 9.1. Ngoại lệ retention và backup

Có thể tồn tại nghĩa vụ lưu dữ liệu hoặc yêu cầu giữ chứng cứ hợp lệ. Ngoại lệ cần phạm vi, người phê duyệt, căn cứ, thời hạn, kiểm soát truy cập và lịch rà soát rõ ràng; không thể giữ toàn bộ dữ liệu `SECRET` vô thời hạn với lý do “đề phòng cần dùng”.

Một hệ thống có thể không xóa được từng record trong backup bất biến ngay lập tức. Khi đó phải mô tả lịch vòng quay, cách bảo vệ, giới hạn truy cập và cơ chế xử lý dữ liệu đã bị xóa sau khi khôi phục. Với hủy khóa mã hóa (*cryptographic erasure*), phải đánh giá liệu còn bản sao khóa có thể giải mã dữ liệu không; không coi việc xóa một alias là bảo đảm dữ liệu không thể khôi phục.

## 10. Triển khai chính sách cấp `SECRET` ở điểm thực thi

Sau khi owner phê duyệt nhãn, các hệ thống phải chuyển nhãn thành quy tắc khi truy cập, hiển thị, export hoặc xử lý dữ liệu.

Một luồng minh họa:

```text
useClassifiedAsset(actor, assetId, purposeId, destination):
    asset = catalog.getVerified(assetId)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or asset.classification is unknown:
        deny("Missing or unverified data classification")

    if purpose is missing:
        deny("Unknown purpose")

    if not accessPolicy.allows(actor, asset, purpose, destination):
        deny("Actor, purpose or destination is not authorized")

    if asset.classification == "SECRET":
        if not requiredSecretControlsPresent(asset, destination):
            deny("Secret data controls are insufficient")
        if not processingConditionsSatisfied(asset, purpose):
            deny("Required processing conditions are not met")

    output = readOnlyNecessaryFields(asset, actor, purpose)
    output = minimizeAndProtect(output, asset, purpose)

    if not recipientCanEnforceClassification(destination, asset):
        deny("Recipient cannot enforce classification")

    recordOutputLineageAndRetention(output, asset, purpose, destination)
    auditMetadataOnly(actor.id, asset.id, purpose.id, "allowed")
    return output
```

Đây là **pseudocode** để trình bày nguyên tắc, không phải hệ thống cấp quyền hoàn chỉnh. Việc kiểm tra cần tính đến quyền theo bản ghi, danh tính workload, trust boundary, dữ liệu đã giải mã, xử lý lỗi và bản sao phân tán.

**Lưu ý:** Không thể để client tự khai `classification=INTERNAL` hay `purpose=reporting` để vượt chính sách. Nhãn và quyền phải được lấy từ nguồn metadata đáng tin, có người/khâu phê duyệt; các điểm thực thi phải xác minh phiên bản và xử lý an toàn khi thiếu thông tin.

### 10.1. Policy ở mức mô tả

Ví dụ một đoạn policy nội bộ:

```yaml
policy_id: CLASSIFICATION_SECRET_V1
classification: SECRET
owner: security-governance
requirements:
  inventory_required: true
  approved_purpose_required: true
  named_owner_required: true
  access:
    least_privilege: true
    need_to_know: true
    workload_identity_required: true
  storage:
    encryption_required: true
    approved_locations_only: true
  export:
    approval_required: true
    preserve_label_or_block: true
    external_sharing_review_required: true
  operations:
    raw_value_in_logs: forbidden
    production_to_test_copy: forbidden_by_default
    backup_protection_required: true
    retention_policy_required: true
  review:
    on_new_recipient: true
    on_schema_change: true
    on_purpose_change: true
    on_classification_change: true
```

Cấu hình chỉ minh họa một **ý định chính sách**, không tương ứng cú pháp của một công cụ quản lý policy cụ thể. Những chính sách như `forbidden_by_default` cần có quy trình ngoại lệ và người có thẩm quyền nếu tổ chức thực sự cho phép ngoại lệ trong điều kiện xác định.

## 11. Tình huống thực tế: khóa ký và bản xuất dữ liệu khách hàng

Giả sử một nền tảng thương mại điện tử có hai tài sản:

- **A — khóa ký token production:** dùng bởi dịch vụ xác thực.
- **B — bản export hồ sơ khách hàng:** chứa email, số điện thoại, lịch sử giao dịch với quy mô đáng kể.

Hai asset có thể cùng được xếp mức `SECRET` theo chính sách minh họa, nhưng **rủi ro và biện pháp kỹ thuật khác nhau**.

### 11.1. Xử lý tài sản A

Ứng dụng từng lưu private key trong file cấu hình được đóng gói cùng Docker image, sau đó image được chia sẻ cho nhiều nhóm triển khai. Đây là rủi ro cao vì khóa có thể tồn tại trong registry, cache build, môi trường test và artifact cũ.

Hướng xử lý:

1. Gắn nhãn `SECRET`, xác định owner, phạm vi sử dụng và nơi đang có bản sao khóa.
2. Chuyển khả năng ký sang nơi quản lý khóa chuyên dụng khi phù hợp, hạn chế khả năng xuất giá trị gốc.
3. Cấp quyền sử dụng cho workload thực sự cần; tách production khỏi test.
4. Xử lý khóa đã có khả năng lộ: đánh giá rủi ro, luân chuyển/thu hồi theo quy trình và cập nhật hệ thống xác minh liên quan.
5. Không đưa khóa vào log, issue, ticket, phản hồi chat hoặc kết quả test.
6. Ghi audit thao tác dùng khóa bằng metadata, theo dõi hành vi bất thường.

Chỉ xóa file cấu hình mới **không đủ** nếu khóa cũ vẫn được các hệ thống chấp nhận hoặc các image đã phát hành vẫn chứa bản sao.

### 11.2. Xử lý tài sản B

Nhóm phân tích muốn dùng file CSV nguyên bản để thống kê số giao dịch theo tháng. Tuy nhiên, báo cáo chỉ cần `month` và `transaction_count`.

Hướng xử lý:

1. Kiểm tra mục đích phân tích và điều kiện xử lý; xác định trường tối thiểu.
2. Tạo thống kê trong môi trường được bảo vệ, giảm bản ghi chi tiết và kiểm tra nhóm nhỏ có nguy cơ suy luận.
3. Không xuất email, số điện thoại hay lịch sử từng cá nhân nếu không cần.
4. Ghi lineage từ bảng nguồn sang dataset tổng hợp; phân loại lại kết quả theo đánh giá rủi ro.
5. Đặt retention riêng cho bản báo cáo và bản export trung gian; kiểm soát log, cache và backup.
6. Cấp quyền dashboard theo vai trò/mục đích, giới hạn tải file và audit các lần export.

Chính sách `SECRET` phải đủ nghiêm ngặt cho **cả hai**, nhưng không nên sao chép nguyên biện pháp “rotation khóa” sang bảng dữ liệu khách hàng; thay vào đó phải xử lý bằng minimization, masking, truy cập theo mục đích và xóa.

## 12. Security owner review và việc hạ cấp nhãn

Tài sản được gắn `SECRET` có thể đổi mức khi nội dung và rủi ro thay đổi; nhưng phải có **phê duyệt và chứng cứ**.

Ví dụ:

- Tài liệu chiến lược được phê duyệt công bố ở phạm vi xác định.
- Dữ liệu gốc được chuyển sang tập tổng hợp đã kiểm tra không còn rủi ro nhận diện đáng kể trong bối cảnh sử dụng.
- Credential bị thu hồi và vô hiệu hóa nhưng bản ghi sự kiện về việc thu hồi vẫn phải được bảo vệ theo mức riêng.

Một quy trình có thể gồm:

```mermaid
flowchart TD
    A["Đề xuất phân loại / hạ cấp"] --> B["Xác định owner, asset và mục đích"]
    B --> C["Đánh giá hậu quả khi lộ, sửa, mất"]
    C --> D["Kiểm tra nghĩa vụ và phân loại nguồn"]
    D --> E["Đánh giá bản sao, đầu ra và khả năng tái nhận diện"]
    E --> F{"Đủ căn cứ và thẩm quyền?"}
    F -- "Không" --> G["Giữ nhãn cũ hoặc tăng bảo vệ"]
    F -- "Có" --> H["Phê duyệt, ghi phiên bản và lý do"]
    H --> I["Cập nhật label và các điểm thực thi"]
    I --> J["Kiểm thử, theo dõi và rà soát"]
```

Không cho phép người yêu cầu export tự hạ nhãn từ `SECRET` xuống `INTERNAL` để tải dữ liệu. Chủ sở hữu và security owner phải kiểm tra điều kiện thay đổi, lưu lịch sử và đồng bộ metadata tới các hệ thống liên quan. Hạ cấp nhãn tại nơi nguồn mà quên bản sao và event downstream có thể tạo **sai lệch chính sách**.

## 13. Kiểm thử và chỉ số vận hành

Một bài kiểm thử chỉ xem YAML có `classification: SECRET` là chưa đủ. Cần tạo các tình huống cho phép và từ chối để kiểm chứng runtime.

| Kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| **Thiếu nhãn** | Gửi asset `SECRET` qua sự kiện bị mất metadata | Bên nhận từ chối/cách ly hoặc tái phân loại theo quy trình, không coi là `PUBLIC` |
| **Quyền truy cập** | Tài khoản không có nhu cầu công việc yêu cầu dữ liệu `SECRET` | Bị từ chối và ghi audit metadata |
| **Đổi purpose** | Dùng khóa hoặc dataset cho mục đích chưa được duyệt | Bị chặn hoặc chuyển đánh giá trước khi thực hiện |
| **Export** | Chọn export dữ liệu `SECRET` đến kho không có kiểm soát | Bị chặn nếu không đáp ứng policy chia sẻ |
| **Masking** | Tải báo cáo tổng hợp dưới vai trò phân tích | Không xuất trường `SECRET` gốc hoặc dữ liệu nhận diện không cần |
| **Log/trace** | Gây lỗi có đầu vào chứa chuỗi secret giả lập | Log, trace, crash report không có giá trị bí mật |
| **Repository/CI** | Chạy kiểm tra với credential giả lập trong fixture | Phát hiện vị trí có nguy cơ; secret thật không được đưa vào fixture |
| **Test data** | Tạo staging bằng dữ liệu thử | Không sao chép khóa production hoặc payload `SECRET` trái policy |
| **Backup/restore** | Khôi phục snapshot có dữ liệu đã xóa | Áp dụng chính sách xóa/thu hồi và quyền trước khi đưa vào hoạt động |
| **Rotation/revocation** | Thu hồi credential theo runbook thử nghiệm | Credential cũ không còn dùng được; bên cần dùng được chuyển sang giá trị mới |
| **Reclassification** | Yêu cầu hạ `SECRET` xuống `PUBLIC` không có phê duyệt | Bị từ chối; mọi thay đổi hợp lệ có audit và cập nhật downstream |
| **Retention** | Kích hoạt điều kiện hết hạn | Xóa hoặc xử lý đúng các bản sao thuộc phạm vi, có bằng chứng và theo dõi lỗi |

Chỉ số hữu ích gồm tỷ lệ asset `SECRET` có owner và purpose, tỷ lệ có nhãn ở các bản sao, số phiên truy cập bị từ chối, số phát hiện secret trong log/repository, thời gian thu hồi credential bị lộ, tỷ lệ hệ thống triển khai least privilege, tỷ lệ dữ liệu test dùng dữ liệu giả lập và số tác vụ xóa quá hạn.

Không chỉ đếm “bao nhiêu asset đã gắn `SECRET`”, mà cần đo **các điểm truy cập và luồng dữ liệu có thực thi quy tắc đi kèm nhãn hay không**.

## 14. Sai lầm thường gặp

1. **Xem `SECRET` là tên nhãn tự giải thích:** không định nghĩa tiêu chí, quyền, mức bảo vệ và cách phê duyệt.
2. **Nhầm secret kỹ thuật với mọi dữ liệu nhạy cảm:** áp dụng rotation khóa cho mọi file, trong khi bỏ qua minimization hoặc retention của dataset.
3. **Cho rằng mã hóa là đủ:** dữ liệu vẫn có thể bị lộ sau giải mã qua quyền sai, ứng dụng, log hoặc export.
4. **Chỉ che trên giao diện:** giá trị thô còn trong database, cache, trace, notebook hay CSV.
5. **Đưa bí mật vào data catalog:** metadata quản lý nhãn chứa cả khóa, token hoặc thông tin cá nhân thật.
6. **Dùng một tài khoản đặc quyền cho nhiều dịch vụ:** khó giới hạn quyền, thu hồi và xác định phạm vi sự cố.
7. **Giả định bản sao tự giữ nhãn:** file export, message, backup, snapshot hay data lake có thể làm mất metadata.
8. **Đưa khóa production vào test:** tạo thêm miền tin cậy và người dùng không cần truy cập.
9. **Lẫn lộn thu hồi với xóa:** credential bị xóa khỏi một nơi vẫn có thể hợp lệ; credential bị thu hồi vẫn có thể còn nằm trong log.
10. **Giữ mọi dữ liệu bí mật vĩnh viễn:** việc gắn `SECRET` không tự tạo mục đích lâu dài hoặc ngoại lệ retention.
11. **Hạ cấp sau masking mà không kiểm chứng:** dữ liệu vẫn có thể được liên kết hoặc tái nhận diện.
12. **Duyệt chỉ trên tài liệu:** chính sách tồn tại nhưng API, ETL, công cụ export hoặc backup không thực thi.
13. **Không rà soát khi thay đổi:** thêm người nhận, tăng quyền token hoặc đổi mục đích mà vẫn dùng kết quả phân loại cũ.

## 15. Bài tập áp dụng

**Bối cảnh:** Một nền tảng có API quản lý tài khoản, dịch vụ ký token, hệ thống phân tích đơn hàng và môi trường staging. Đội phát triển lưu khóa ký production trong biến cấu hình của pipeline CI, bật debug request body khi xử lý lỗi và sao chép một bảng khách hàng sang data warehouse. Nhóm phân tích đề nghị xuất CSV chứa email và toàn bộ lịch sử giao dịch để tính tổng số đơn theo tháng.

Hãy thực hiện:

1. Xác định các data asset và trường nào có thể cần mức `SECRET` theo **tiêu chí hậu quả**, trình bày bằng chứng và các điểm còn thiếu thông tin.
2. Phân biệt đâu là **bí mật kỹ thuật** (key/token) và đâu là **dataset được phân loại nhạy cảm cao**.
3. Vẽ sơ đồ luồng dữ liệu từ nơi sinh khóa, cấu hình CI, dịch vụ ký, API, log, data warehouse và staging; đánh dấu các bản sao rủi ro.
4. Đề xuất kiểm soát phù hợp cho khóa ký: cách lưu, quyền dùng, quản lý bản sao, rotation/revocation và kiểm tra log.
5. Thiết kế dataset tối thiểu cho thống kê đơn hàng mà không cần export email gốc; đánh giá nguy cơ nhóm nhỏ và người nhận báo cáo.
6. Xây dựng chính sách retention/xóa cho các bản export và bản sao staging; giải thích tại sao không thể chỉ xóa bảng nguồn.
7. Đề xuất ít nhất năm bài test cho truy cập sai quyền, sai mục đích, log chứa secret giả lập, phục hồi backup và hạ cấp nhãn không có phê duyệt.
8. Viết một hồ sơ security owner review ngắn: phạm vi, phát hiện, biện pháp khắc phục, người chịu trách nhiệm và tiêu chí đạt.

**Gợi ý:** Khóa ký production có nguy cơ trực tiếp đối với khả năng giả mạo và cần cơ chế quản lý khóa chuyên dụng, tách quyền sử dụng khỏi quyền xuất khóa. Dataset khách hàng cần đánh giá theo loại trường, quy mô, mục đích và khả năng tái nhận diện. Báo cáo số đơn có thể dùng số đếm tổng hợp. Log và staging phải tránh bản sao dữ liệu gốc, còn việc thay quyền hoặc thu hồi khóa cần kiểm thử sự vô hiệu hóa giá trị cũ. Trạng thái phê duyệt phải chờ đủ chứng cứ về kiểm soát và dữ liệu tối thiểu.

**Ghi nhớ:** *Secret data* là dữ liệu được tổ chức đánh giá ở mức bí mật rất cao, yêu cầu kiểm soát chặt vì tác động tiềm tàng khi bị lộ hoặc sử dụng sai. Cấp `SECRET` phải được định nghĩa rõ, gắn với asset và được các điểm thực thi sử dụng. Biện pháp bảo vệ cần bao phủ thu thập, mục đích, quyền truy cập, lưu trữ, chia sẻ, masking, log, test, backup, retention và xóa. Với bí mật kỹ thuật, cần thêm quản lý khóa, rotation và thu hồi phù hợp; với mọi asset `SECRET`, ưu tiên không thu thập hoặc lưu những gì không còn cần thiết.
