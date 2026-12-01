# Kiểm tra khả năng gỡ hoặc thay thế nhà cung cấp mà không mất dữ liệu

Một hệ thống có thể tích hợp rất nhanh với nhà cung cấp cloud, database, SaaS, identity provider, artifact registry hoặc dịch vụ quan sát. Nhưng khi dịch vụ đã trở thành một phần của sản phẩm, việc rời khỏi nhà cung cấp có thể khó hơn nhiều so với lúc bắt đầu. Dữ liệu nằm trong định dạng riêng, API có hành vi đặc thù, workflow phụ thuộc vào tính năng độc quyền, khóa mã hóa do nhà cung cấp quản lý và chi phí xuất dữ liệu có thể khiến việc thay thế trở nên tốn kém hoặc rủi ro.

Internal Developer Platform (IDP) cần giúp các nhóm đánh giá khả năng thoát khỏi một dịch vụ trước khi phụ thuộc sâu vào nó. Điều này không có nghĩa mọi thành phần phải có thể thay thế ngay lập tức. Mục tiêu là biết dữ liệu thuộc về ai, có thể xuất bằng cách nào, phụ thuộc nào cần thay đổi, thời gian chuyển đổi là bao lâu và điều kiện nào chứng minh dữ liệu đã được chuyển đầy đủ.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, khả năng rời nhà cung cấp (exit readiness) cần được xem là một thuộc tính của tích hợp và dịch vụ trong catalog. Bài học này trình bày cách đánh giá portability, chuẩn bị dữ liệu và hợp đồng tích hợp, lập kế hoạch migration, thực hiện cutover và xác minh việc kết thúc dịch vụ mà không mất dữ liệu hoặc để sót quyền truy cập.

## 1. Vì sao cần kiểm tra khả năng rời nhà cung cấp?

Một nhà cung cấp có thể phù hợp ở thời điểm lựa chọn nhưng không còn phù hợp sau này vì chi phí, yêu cầu bảo mật, vị trí dữ liệu, hiệu năng, thay đổi chiến lược hoặc chất lượng dịch vụ. Tổ chức cũng có thể cần chuyển từ một SaaS sang hệ thống tự vận hành, từ một cloud region sang region khác hoặc hợp nhất nhiều nền tảng.

Nếu không chuẩn bị từ đầu, việc thay thế có thể gặp các vấn đề:

- Không xuất được toàn bộ dữ liệu hoặc metadata qua API.
- Dữ liệu được lưu theo định dạng độc quyền, khó chuyển sang hệ thống khác.
- API export bị giới hạn tốc độ hoặc không hỗ trợ snapshot nhất quán.
- Không thể chuyển khóa mã hóa, secret, identity hoặc quyền truy cập.
- Workflow phụ thuộc vào tính năng riêng mà hệ thống thay thế không có.
- Các ứng dụng phụ thuộc endpoint, event schema hoặc hành vi retry đặc thù.
- Chi phí egress, license hoặc hỗ trợ migration cao hơn dự kiến.
- Thời gian dual-run kéo dài, tạo dữ liệu phân kỳ giữa hai hệ thống.
- Không thể xác minh dữ liệu đã được chuyển đầy đủ hoặc xóa an toàn ở nguồn cũ.

Kiểm tra exit readiness giúp phát hiện những rủi ro này trước khi xảy ra nhu cầu chuyển đổi. Khi đã biết giới hạn, đội nền tảng có thể chọn cách giảm phụ thuộc, giữ bản sao dữ liệu, chuẩn hóa giao diện hoặc chấp nhận lock-in có chủ đích với kế hoạch rõ ràng.

## 2. Phân biệt portability, interoperability và replaceability

Ba khái niệm liên quan nhưng không giống nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Portability | Khả năng di chuyển dữ liệu, cấu hình hoặc workload sang môi trường khác | Export database thành định dạng có thể import ở hệ quản trị khác |
| Interoperability | Khả năng các hệ thống khác nhau trao đổi dữ liệu và phối hợp | Hai dịch vụ trao đổi event theo schema đã công bố |
| Replaceability | Khả năng thay một provider bằng provider khác với mức thay đổi và gián đoạn có thể kiểm soát | Thay SaaS ticketing mà ứng dụng vẫn dùng adapter và contract ổn định |

Một hệ thống có API tốt chưa chắc có portability. API có thể cho phép đọc từng record nhưng không cung cấp export đầy đủ, lịch sử, attachment hoặc audit metadata. Một định dạng mở cũng chưa chắc giúp thay thế dễ dàng nếu ứng dụng phụ thuộc sâu vào transaction, query hoặc workflow riêng của provider.

Vì vậy, cần đánh giá cả dữ liệu, API, hành vi, vận hành, bảo mật và hợp đồng. Exit readiness không chỉ là câu hỏi “có nút export hay không”.

## 3. Xác định phạm vi cần có khả năng di chuyển

Trước khi đánh giá một provider, hãy xác định những gì cần được giữ lại hoặc tái tạo khi rời dịch vụ.

### 3.1. Dữ liệu nghiệp vụ

Bao gồm record chính, quan hệ, trạng thái, lịch sử, attachment, file và metadata cần để tiếp tục hoạt động. Ví dụ, khi thay SaaS quản lý ticket, không chỉ export ticket hiện tại mà còn cần comment, trạng thái, người phụ trách, liên kết, attachment và lịch sử thay đổi nếu quy trình nghiệp vụ yêu cầu.

### 3.2. Cấu hình và metadata

Bao gồm schema, index, constraint, retention, routing, dashboard, alert, automation rule, template, workflow và cấu hình tenant. Một bản export chỉ chứa dữ liệu mà không có cấu hình cần thiết có thể không tái tạo được hành vi cũ.

### 3.3. Danh tính và quyền

Liệt kê user, group, service account, workload identity, role mapping, permission, API client và trust relationship. Không phải mọi credential đều có thể export hoặc nên chuyển nguyên trạng. Thông thường cần tạo identity mới ở provider đích, ánh xạ quyền và thu hồi credential cũ sau cutover.

### 3.4. Tích hợp và sự kiện

Bao gồm API consumer, webhook, event subscription, queue, scheduled job, callback, DNS, certificate, network rule và connector. Các tích hợp này có thể tiếp tục gửi dữ liệu tới provider cũ ngay cả khi ứng dụng chính đã chuyển.

### 3.5. Bằng chứng và dữ liệu vận hành

Xác định log, audit event, metric, trace, backup, snapshot, SBOM, provenance và báo cáo cần lưu theo mục đích. Có thể không cần chuyển toàn bộ telemetry thô, nhưng phải xác định thời hạn và nơi lưu bằng chứng cần thiết.

### 3.6. Những gì không thể hoặc không nên chuyển

Một số dữ liệu có thể được tái tạo, hết hạn hoặc không có giá trị sau khi rời provider. Một số secret cần rotate thay vì export. Cần ghi rõ phạm vi loại trừ, lý do và người phê duyệt để không nhầm “không chuyển” với “bị bỏ sót”.

## 4. Xây dựng inventory và dependency map

Exit plan cần biết provider đang phục vụ những dịch vụ nào và dữ liệu đi qua đâu. IDP có thể dùng service catalog và dependency registry để tập hợp thông tin này.

Inventory nên ghi:

- Provider, product/service, tenant/account và region.
- Owner kỹ thuật, owner nghiệp vụ và nhóm chịu chi phí.
- Service ID, environment và mức độ quan trọng.
- Data classification, retention và residency requirement.
- API, endpoint, event topic, webhook và credential liên quan.
- Volume dữ liệu, tốc độ tăng trưởng và mức thay đổi.
- Tính năng độc quyền đang được sử dụng.
- Backup/export mechanism và lần kiểm thử restore gần nhất.
- Contract renewal, notice period, egress cost và ngày hết hạn nếu có.
- Hệ thống downstream và upstream bị ảnh hưởng.

### 4.1. Dependency trực tiếp và gián tiếp

Dependency trực tiếp là ứng dụng gọi API hoặc kết nối database của provider. Dependency gián tiếp có thể là pipeline đọc artifact từ registry, dashboard lấy metric từ dịch vụ quan sát, automation dùng webhook hoặc một provider khác nhận event từ dịch vụ cần thay thế.

Không nên chỉ tìm endpoint trong source code. Cần kết hợp catalog, cấu hình runtime, network flow, API audit, DNS, secret inventory và trao đổi với owner. Những nguồn này có thể không đầy đủ nên cần ghi nhận độ tin cậy của dependency map.

### 4.2. Xác định nguồn dữ liệu có thẩm quyền

Với mỗi loại dữ liệu, xác định hệ thống nào là source of truth. Trong giai đoạn migration, cả hệ thống cũ và mới có thể chứa bản sao; nếu không chỉ rõ nguồn có thẩm quyền tại từng thời điểm, hai bên có thể ghi đè dữ liệu của nhau.

### 4.3. Ưu tiên theo blast radius

Provider dùng chung cho nhiều dịch vụ cần exit plan có mức ưu tiên cao hơn một công cụ thử nghiệm đơn lẻ. Xếp hạng theo số consumer, độ nhạy dữ liệu, mức độ quan trọng, khả năng thay thế và thời gian phục hồi.

## 5. Đánh giá khả năng export dữ liệu

Khả năng export cần được kiểm tra bằng một lần thực hành, không chỉ dựa vào tài liệu marketing hoặc cam kết chung.

### 5.1. Độ đầy đủ

Kiểm tra export có bao gồm:

- Toàn bộ record đang hoạt động và record đã lưu trữ cần giữ.
- Quan hệ giữa record và định danh tham chiếu.
- Attachment, object và file lớn.
- Lịch sử, version, comment và audit metadata nếu cần.
- Timestamp, timezone, trạng thái và owner.
- Schema, custom field và cấu hình nghiệp vụ.
- Dữ liệu theo tenant hoặc partition.
- Metadata về encryption, classification và retention ở mức có thể tái tạo.

### 5.2. Tính nhất quán

Một export kéo dài nhiều giờ có thể tạo ra snapshot không nhất quán nếu dữ liệu vẫn thay đổi. Hãy kiểm tra provider hỗ trợ snapshot, export cursor, change log, CDC hoặc watermark để thu thập thay đổi phát sinh trong lúc export.

### 5.3. Định dạng và khả năng đọc

Ưu tiên định dạng có đặc tả công khai và công cụ xử lý phổ biến như JSON, CSV, Parquet, SQL dump hoặc định dạng chuẩn của ngành khi phù hợp. Tuy nhiên, định dạng mở vẫn cần schema, encoding, timezone, null semantics và quy tắc mapping rõ ràng.

### 5.4. Giới hạn và chi phí

Kiểm tra API rate limit, pagination, export job concurrency, kích thước file tối đa, thời gian lưu export, chi phí egress và khả năng tải lại khi job thất bại. Ước tính thời gian export từ volume thực tế và tốc độ có thể đạt, có dự phòng cho retry.

### 5.5. Kiểm thử bằng dữ liệu đại diện

Thực hiện export một tập dữ liệu có đủ trường hợp: record mới/cũ, Unicode, attachment lớn, dữ liệu null, quan hệ nhiều cấp, record đã xóa mềm và dữ liệu tenant khác nhau. Import thử vào môi trường đích và so sánh kết quả.

## 6. Định dạng mở và hợp đồng dữ liệu

Định dạng mở giúp giảm phụ thuộc vào công cụ riêng, nhưng cần hợp đồng dữ liệu để bảo toàn ý nghĩa.

Một hợp đồng nên định nghĩa:

- Tên field, kiểu dữ liệu và tính bắt buộc.
- Định danh ổn định và khóa quan hệ.
- Quy tắc timezone, timestamp và precision.
- Cách biểu diễn null, empty, deleted và archived.
- Encoding, compression và schema version.
- Cách biểu diễn enum, status và custom field.
- Quy tắc xử lý duplicate và idempotency.
- Mapping giữa ID của provider cũ và provider mới.
- Cách xử lý field không có tương đương ở đích.

### 6.1. Không chỉ chuyển bytes

Hai hệ thống có thể cùng hỗ trợ JSON nhưng diễn giải khác nhau. Ví dụ, một hệ thống lưu tiền dưới dạng decimal với currency riêng, hệ thống khác lưu integer theo minor unit. Nếu không định nghĩa mapping, dữ liệu có thể import thành công nhưng sai ý nghĩa.

### 6.2. Schema evolution

Ghi lại schema version và cách chuyển giữa các version. Trong thời gian migration, có thể cần hỗ trợ cả schema cũ và mới. Tránh thay đổi field hoặc enum không tương thích ngay trong lúc dual-run.

### 6.3. Custom field và dữ liệu mở rộng

SaaS thường cho phép người dùng thêm custom field hoặc workflow riêng. Inventory phải ghi các trường mở rộng nào đang được sử dụng, kiểu dữ liệu, ý nghĩa và consumer. Nếu provider mới không có tính năng tương đương, quyết định có thể là mapping, lưu extension riêng hoặc thay đổi quy trình nghiệp vụ.

## 7. Đánh giá API và hành vi của provider

API có thể khác nhau về pagination, filtering, consistency, rate limit, retry, webhook, transaction và error semantics. Một adapter giúp chuẩn hóa cách gọi nhưng không thể tự tạo ra semantics mà provider không hỗ trợ.

Các câu hỏi cần đánh giá:

- Có API export toàn bộ hoặc theo khoảng thời gian không?
- Pagination có cursor ổn định hay chỉ offset?
- Có thể truy vấn thay đổi kể từ watermark không?
- Có webhook/event để đồng bộ thay đổi không?
- Event có ordering, delivery guarantee và replay không?
- API có idempotency key cho thao tác ghi không?
- Có hỗ trợ bulk import/export không?
- Có giới hạn request, payload, concurrency và thời gian xử lý không?
- Có versioning, deprecation policy và thời gian thông báo không?
- Có thể lấy audit log và trạng thái job không?

### 7.1. Contract test

Tạo contract test cho các API mà IDP hoặc ứng dụng sử dụng. Test cần kiểm tra request/response schema, authentication, error code, pagination, timeout và các hành vi quan trọng. Khi thay provider, chạy cùng bộ test trên adapter mới để phát hiện khác biệt.

### 7.2. Idempotency và retry

Retry có thể gửi lại thao tác tạo hoặc cập nhật. Nếu API đích không hỗ trợ idempotency, adapter cần thiết kế cách tra cứu trạng thái trước khi retry. Không giả định HTTP 200 ở lần đầu hoặc timeout có nghĩa thao tác chỉ xảy ra đúng một lần.

### 7.3. Event và webhook

Webhook có thể bị gửi trùng, đến sai thứ tự hoặc thất lạc. Cần kiểm tra event ID, timestamp, replay mechanism và dead-letter strategy. Khi chuyển provider, có thể phải subscribe song song trong giai đoạn ngắn và đối soát event để không mất thay đổi.

## 8. Đo mức độ phụ thuộc vào tính năng độc quyền

Một provider có thể cung cấp tính năng rất hữu ích nhưng khó thay thế: query language riêng, workflow engine, proprietary event format, serverless trigger, identity model, policy syntax hoặc dashboard query.

Lập danh sách:

| Nhóm phụ thuộc | Ví dụ | Cách giảm phụ thuộc |
|---|---|---|
| Data model | Field hoặc relation riêng | Canonical model và mapping có version |
| API | Endpoint và error semantics độc quyền | Adapter, contract test và API boundary |
| Query | Ngôn ngữ query riêng | Lưu query quan trọng, chuẩn hóa logic hoặc chấp nhận chuyển đổi |
| Workflow | Trigger/action riêng của provider | Đưa logic nghiệp vụ vào service hoặc workflow layer độc lập |
| Identity | User/role mapping riêng | Federation, workload identity và role mapping chuẩn hóa |
| Event | Event schema hoặc delivery behavior riêng | Canonical event contract, schema registry và replay |
| Encryption | Key chỉ provider quản lý | Xác định key ownership, exportability và re-encryption plan |
| Operations | Monitoring/backup/restore riêng | Runbook, export telemetry và quy trình phục hồi độc lập |

Không phải mọi tính năng độc quyền đều cần loại bỏ. Cần ghi nhận mức độ quan trọng, chi phí thay thế và quyết định chấp nhận phụ thuộc có chủ đích.

## 9. Thiết kế abstraction và adapter có giới hạn

Adapter hoặc provider interface có thể giảm coupling giữa ứng dụng và nhà cung cấp. Ứng dụng gọi một contract nội bộ; adapter chuyển đổi request/response sang API của provider.

Ví dụ:

```text
Application
    |
    v
Internal service contract
    |
    +---- Provider adapter A ---- Vendor A API
    |
    +---- Provider adapter B ---- Vendor B API
```

Adapter hữu ích khi các provider có semantics tương đương ở mức nghiệp vụ. Không nên tạo abstraction quá chung khiến những khác biệt quan trọng bị che giấu. Ví dụ, một database hỗ trợ transaction isolation hoặc query capability khác database khác; interface “execute query” không làm hai hệ thống tương đương.

### 9.1. Canonical model

Canonical model là mô hình dữ liệu nội bộ được định nghĩa để giảm sự phụ thuộc trực tiếp vào schema provider. Nó cần có owner, schema version, quy tắc mapping và cách mở rộng. Nếu canonical model quá nghèo, ứng dụng có thể mất các thuộc tính quan trọng; nếu quá rộng, nó trở thành bản sao phức tạp của mọi provider.

### 9.2. Anti-corruption layer

Anti-corruption layer chuyển đổi khái niệm và hành vi của provider thành mô hình nội bộ của tổ chức. Nó ngăn domain model của ứng dụng bị chi phối bởi thuật ngữ và quy tắc riêng của vendor.

### 9.3. Giữ ranh giới thực tế

Không nên xây adapter cho mọi API nếu chi phí duy trì cao hơn lợi ích. Với một dịch vụ ít quan trọng, tài liệu export và migration runbook có thể đủ. Với provider dùng chung và rủi ro lock-in lớn, adapter, canonical model và contract test có thể đáng đầu tư.

## 10. Lập kế hoạch migration không mất dữ liệu

Migration cần được thiết kế theo loại dữ liệu và khả năng thay đổi trong lúc chuyển. Một kế hoạch tổng thể thường gồm các giai đoạn:

```mermaid
flowchart TD
    A[Inventory dữ liệu và dependency] --> B[Chuẩn bị provider đích]
    B --> C[Export snapshot ban đầu]
    C --> D[Transform và import]
    D --> E[Reconciliation dữ liệu]
    E --> F[Đồng bộ delta / CDC]
    F --> G[Freeze writer và final sync]
    G --> H[Cutover consumer sang provider mới]
    H --> I[Kiểm tra nghiệp vụ và SLO]
    I -->|Đạt| J[Stabilize và theo dõi]
    I -->|Không đạt| K[Rollback hoặc forward fix theo data state]
    J --> L[Decommission provider cũ]
```

Sơ đồ mô tả luồng tổng quát. Chiến lược cụ thể có thể bỏ qua delta sync nếu chấp nhận downtime, hoặc dùng replication liên tục nếu cần giảm thời gian dừng ghi.

1. **Discover:** inventory dữ liệu, dependency, consumer, owner và constraint.
2. **Prepare target:** tạo tenant, schema, identity, policy, network và capacity ở provider mới.
3. **Initial export:** xuất dữ liệu nền từ nguồn cũ.
4. **Transform:** chuẩn hóa schema, encoding, ID và quan hệ.
5. **Initial import:** nạp dữ liệu vào hệ thống mới.
6. **Reconcile:** so sánh số lượng, checksum, quan hệ và trạng thái.
7. **Capture delta:** thu thập thay đổi phát sinh sau initial export.
8. **Cutover:** chuyển writer, consumer hoặc traffic theo trình tự đã định.
9. **Final reconciliation:** xác nhận không còn thay đổi chưa đồng bộ.
10. **Stabilize:** theo dõi hệ thống mới và xử lý sai lệch.
11. **Decommission:** ngừng dịch vụ cũ, thu hồi quyền và xử lý dữ liệu theo retention.

### 10.1. Xác định RPO và RTO

Recovery Point Objective (RPO) là mức mất dữ liệu tối đa có thể chấp nhận; Recovery Time Objective (RTO) là thời gian tối đa để khôi phục dịch vụ. Migration cần xác định mục tiêu này trước khi chọn snapshot, replication, CDC hoặc cửa sổ dừng ghi.

Nếu RPO bằng 0 trong cutover, cần cơ chế bảo đảm mọi thay đổi được đồng bộ trước khi chuyển writer. Nếu chấp nhận một khoảng dữ liệu mất, điều đó phải được đánh giá, phê duyệt và truyền thông rõ; không được để mặc định do giới hạn công cụ.

### 10.2. Backup trước migration

Tạo backup/snapshot độc lập trước khi thay đổi và kiểm thử restore. Backup cần có encryption key, metadata và quyền truy cập cần thiết. Không coi export file là backup có thể khôi phục nếu chưa thử import.

### 10.3. Data mapping và transform

Ghi rõ mapping field, enum, ID, timezone, precision, attachment, relation và trạng thái xóa. Transform cần có version, log lỗi và khả năng chạy lại idempotent. Record không thể chuyển tự động phải được đưa vào exception queue với owner và cách xử lý.

## 11. Chọn chiến lược đồng bộ và cutover

Chiến lược phụ thuộc vào volume dữ liệu, tốc độ thay đổi, yêu cầu downtime và khả năng đồng bộ của hai hệ thống.

### 11.1. Offline migration

Dừng ghi ở hệ thống cũ, export toàn bộ, import sang hệ thống mới, xác minh rồi mở dịch vụ mới. Cách này đơn giản và dễ kiểm soát nhưng cần downtime đủ dài.

### 11.2. Snapshot và delta export

Export một snapshot ban đầu, sau đó lấy các thay đổi kể từ watermark hoặc timestamp. Cách này giảm thời gian dừng nếu provider hỗ trợ change feed đáng tin cậy. Cần xác định semantics của delete, update cùng timestamp và thứ tự event.

### 11.3. Change Data Capture hoặc replication

Với database, CDC hoặc replication có thể chuyển thay đổi liên tục từ nguồn sang đích. Cần theo dõi replication lag, schema compatibility, transaction ordering và khả năng xử lý DDL. Cutover chỉ diễn ra khi lag về mức chấp nhận và nguồn ghi đã được kiểm soát.

### 11.4. Dual-run

Trong dual-run, hai hệ thống cùng hoạt động trong giai đoạn chuyển tiếp. Có thể cho một bên là writer chính và bên còn lại nhận bản sao; tránh để cả hai tự do ghi cùng dữ liệu nếu không có cơ chế conflict resolution rõ ràng.

Dual-write từ ứng dụng có rủi ro một lần ghi thành công ở hệ thống A nhưng thất bại ở B. Nếu phải dual-write, cần outbox, idempotency, retry, reconciliation và quy tắc xử lý conflict. Không nên xem hai lần gọi API độc lập là một transaction nguyên tử.

### 11.5. Cutover có kiểm soát

Một cutover plan nên quy định:

- Thời điểm freeze thay đổi hoặc dừng writer.
- Watermark cuối cùng và trạng thái đồng bộ.
- Thứ tự đổi endpoint, DNS, credential và consumer.
- Kiểm tra health, nghiệp vụ và dữ liệu.
- Người có quyền quyết định tiếp tục hoặc abort.
- Điều kiện rollback và giới hạn dữ liệu có thể mất.
- Thời gian giữ hệ thống cũ ở trạng thái read-only nếu phù hợp.

## 12. Reconciliation và chứng minh không mất dữ liệu

Import thành công không chứng minh dữ liệu đầy đủ. Cần đối soát bằng nhiều phương pháp phù hợp với loại dữ liệu.

### 12.1. Đếm record

So sánh số lượng theo bảng, loại record, tenant, partition hoặc khoảng thời gian. Count giống nhau là tín hiệu cần thiết nhưng chưa đủ vì một record bị mất và một record bị trùng vẫn có thể cho cùng tổng số.

### 12.2. Checksum và hash

Với file hoặc object, so sánh checksum của nội dung. Với database, có thể tạo hash theo partition hoặc batch đã chuẩn hóa. Cần thống nhất canonical serialization, thứ tự field, encoding và cách xử lý giá trị null trước khi tính hash.

### 12.3. Quan hệ và constraint

Kiểm tra foreign key, parent-child relation, reference ID, unique constraint và attachment link. Dữ liệu có thể đầy đủ về số lượng nhưng quan hệ bị đứt hoặc trỏ tới ID sai.

### 12.4. Business invariant

Kiểm tra quy tắc nghiệp vụ: tổng tiền, số dư, trạng thái workflow, số lượng hóa đơn theo kỳ hoặc số ticket theo trạng thái. Invariant giúp phát hiện lỗi mapping mà checksum ở cấp file không giải thích được.

### 12.5. Delta và late-arriving changes

Sau cutover, kiểm tra thay đổi đến trễ, event retry, webhook tồn đọng và record bị cập nhật trong lúc export. Cần xác định watermark, độ trễ tối đa và cách xử lý event đến sau khi nguồn đã chuyển read-only.

### 12.6. Báo cáo reconciliation

Lưu kết quả theo từng loại dữ liệu:

- Tổng record nguồn và đích.
- Record đã chuyển thành công.
- Record bị bỏ qua có lý do.
- Record trùng hoặc xung đột.
- Quan hệ hoặc attachment không hợp lệ.
- Checksum mismatch.
- Delta còn tồn đọng.
- Business invariant không đạt.
- Owner và quyết định xử lý từng exception.

Không nên đánh dấu migration hoàn tất khi còn sai lệch chưa được giải thích. Nếu một phần dữ liệu được phép loại trừ, cần có danh sách, lý do, owner và approval.

## 13. Bảo vệ dữ liệu trong quá trình chuyển

Migration có thể tạo thêm bản sao dữ liệu ở export storage, staging bucket, migration runner và provider đích. Mỗi bản sao đều cần được bảo vệ.

- Mã hóa dữ liệu khi truyền và khi lưu.
- Giới hạn quyền đọc export theo nhóm migration.
- Dùng credential ngắn hạn và workload identity.
- Không ghi payload hoặc secret vào log.
- Tách dữ liệu tenant và environment khi cần.
- Bảo vệ encryption key và xác định cách re-encrypt ở đích.
- Quản lý temporary bucket, snapshot và staging file theo TTL.
- Ghi audit ai export, import, tải hoặc xóa dữ liệu.
- Kiểm soát data residency và vị trí xử lý.
- Có quy trình xử lý dữ liệu nhạy cảm hoặc dữ liệu thuộc phạm vi lưu giữ bắt buộc.

### 13.1. Encryption key và KMS

Nếu dữ liệu được mã hóa bằng key do provider quản lý, cần xác định khả năng export plaintext qua API, chuyển key hay re-encrypt bằng key mới. Không nên giả định key có thể export. Một kế hoạch phổ biến là đọc dữ liệu qua quyền hợp lệ, giải mã trong môi trường kiểm soát và mã hóa lại bằng key do tổ chức/provider đích quản lý.

### 13.2. Secrets và credential

Không nên copy nguyên credential cũ sang provider mới nếu có thể tạo credential mới. Cấp identity và secret mới, cập nhật consumer, xác minh kết nối rồi revoke credential cũ. Điều này giảm nguy cơ credential đã lộ tiếp tục được dùng.

### 13.3. Audit và chain of custody

Ghi request ID, dataset, source, destination, thời gian, tool/version, executor identity, số lượng và checksum. Với dữ liệu nhạy cảm, giới hạn quyền xem log migration và không lưu nội dung record trong audit.

## 14. Đánh giá chi phí và điều khoản rời nhà cung cấp

Exit readiness cần tính cả chi phí kỹ thuật và điều kiện thương mại. Các yếu tố cần xem xét:

- Egress charge hoặc phí export dữ liệu.
- Chi phí API, snapshot, backup restore và temporary storage.
- License hoặc phí chấm dứt/renewal.
- Notice period và thời gian hỗ trợ migration.
- Thời gian dữ liệu còn khả dụng sau khi chấm dứt dịch vụ.
- Quyền truy cập audit/export sau khi hợp đồng kết thúc.
- Dịch vụ có hỗ trợ bulk export, professional service hoặc migration tooling không.
- Điều kiện xử lý dữ liệu và xác nhận xóa sau khi kết thúc.
- Chi phí dual-run và vận hành song song.

Nên xác định những điều kiện này trước khi ký hoặc gia hạn hợp đồng. Khi đánh giá nhà cung cấp mới, hãy đưa khả năng export, tiêu chuẩn định dạng, API, egress cost và hỗ trợ exit vào tiêu chí lựa chọn.

### 14.1. Ước tính thời gian và chi phí chuyển đổi

Ước tính dựa trên volume dữ liệu, throughput export/import, số dependency, số consumer, thời gian test, thời gian dual-run và cửa sổ cutover. Thêm buffer cho API throttling, retry, dữ liệu lỗi và approval. Không chỉ tính chi phí chuyển dữ liệu; cần tính cả việc sửa ứng dụng, pipeline, dashboard, runbook và đào tạo người vận hành.

### 14.2. Chấp nhận lock-in có chủ đích

Một tính năng độc quyền có thể mang lại lợi ích lớn hơn chi phí thay thế. Tổ chức có thể chấp nhận phụ thuộc đó nếu ghi rõ lý do, rủi ro, owner, chi phí exit ước tính và trigger để xem xét lại. Quyết định có chủ đích tốt hơn việc vô tình phụ thuộc mà không biết.

## 15. Decommission nhà cung cấp cũ

Chỉ nên kết thúc dịch vụ cũ sau khi dữ liệu, consumer, credential và nghĩa vụ lưu giữ đã được xử lý.

Một checklist decommission gồm:

1. Xác nhận hệ thống mới là source of truth.
2. Xác nhận mọi consumer đã chuyển hoặc có ngoại lệ được owner chấp thuận.
3. Đặt hệ thống cũ read-only hoặc dừng nhận thay đổi mới.
4. Hoàn tất delta sync và reconciliation cuối.
5. Export audit/bằng chứng cần lưu.
6. Thu hồi user, service account, API token, certificate và integration credential.
7. Gỡ webhook, scheduled job, DNS, network rule và connector không còn cần.
8. Xóa hoặc archive dữ liệu theo retention và legal hold.
9. Yêu cầu provider xác nhận xóa dữ liệu khi hợp đồng/policy yêu cầu.
10. Xác minh billing, subscription và resource phụ đã kết thúc.
11. Cập nhật service catalog, dependency map, runbook và owner.
12. Đóng change/incident với bằng chứng và bài học.

### 15.1. Retention và legal hold

Không phải mọi dữ liệu đều được xóa ngay khi rời provider. Một số dữ liệu cần lưu theo chính sách hoặc nghĩa vụ pháp lý. Cần phân biệt dữ liệu được archive, dữ liệu được giữ do legal hold và dữ liệu phải xóa. Xác định ai có quyền truy cập archive và khi nào được phép xóa cuối cùng.

### 15.2. Xác minh xóa dữ liệu

Nếu provider cam kết xóa dữ liệu, cần biết phạm vi bao gồm primary storage, replica, backup, cache và log. Có thể cần deletion certificate hoặc xác nhận theo hợp đồng. Nếu backup có retention không thể xóa ngay, cần ghi thời hạn tự hết hạn và biện pháp ngăn truy cập.

### 15.3. Không để orphan integration

Một service có thể đã chuyển nhưng webhook hoặc scheduled export vẫn gửi dữ liệu tới provider cũ. Sau decommission, rà soát network flow, secret usage, API audit và DNS để phát hiện integration còn hoạt động.

## 16. Exit readiness scorecard

Có thể đánh giá mức độ sẵn sàng theo các chiều sau:

| Chiều đánh giá | Câu hỏi | Bằng chứng mong đợi |
|---|---|---|
| Data ownership | Tổ chức có quyền lấy toàn bộ dữ liệu cần thiết không? | Data inventory, export right và owner |
| Export completeness | Export có đủ record, relation, attachment và metadata không? | Export test và reconciliation report |
| Format portability | Định dạng và schema có thể đọc/import ở hệ thống khác không? | Schema contract, sample export và importer test |
| API portability | Consumer có bị gắn chặt với API riêng không? | API inventory, adapter và contract tests |
| Dependency visibility | Có biết mọi consumer và integration không? | Catalog, dependency graph, network/API evidence |
| Identity portability | Có thể tái tạo identity và mapping quyền không? | Role mapping, workload identity plan và revoke procedure |
| Operational portability | Có runbook, monitoring và restore plan không? | Runbook, dashboards, SLO và restore test |
| Cost transparency | Biết egress, dual-run và exit cost không? | Cost estimate, contract terms và timeline |
| Deletion assurance | Có thể kết thúc và xác minh xóa dữ liệu không? | Retention plan, provider confirmation và audit |

Có thể chấm mỗi chiều theo thang 0-3:

- `0`: Chưa biết hoặc không có bằng chứng.
- `1`: Có tài liệu nhưng chưa kiểm thử.
- `2`: Đã thử một phần với dữ liệu hoặc consumer đại diện.
- `3`: Đã diễn tập end-to-end, có kết quả đo và owner xác nhận.

Điểm số giúp so sánh và ưu tiên, không thay thế đánh giá rủi ro. Một điểm 0 ở data export hoặc key access có thể là blocker dù tổng điểm cao.

## 17. Gắn exit readiness vào service catalog và golden path

Service catalog nên ghi nhận thông tin cần thiết để nhóm biết cách rời provider khi cần.

Một metadata record minh họa:

```yaml
provider:
  name: managed-data-service
  service_id: svc-invoice-data
  owner_team: team-finance
  environment: production
exit_readiness:
  data_export_supported: true
  export_format: jsonl
  export_api: bulk-export-v2
  export_tested_at: "2026-10-15"
  restore_tested: true
  portability_score: 2
  known_vendor_specific_features:
    - proprietary-search-index
  egress_cost_reviewed: true
  exit_runbook: docs/exit/managed-data-service.md
  owner: team-finance
```

Đây là metadata minh họa, không phải schema bắt buộc. Catalog không nên lưu dữ liệu nhạy cảm hoặc credential; chỉ lưu trạng thái, tham chiếu, owner và bằng chứng kiểm thử.

### 17.1. Template tích hợp provider

Khi một team thêm dependency mới qua golden path, template có thể yêu cầu khai báo data owner, export mechanism, schema, retention, backup, API contract và exit owner. Với provider có mức lock-in cao, yêu cầu review bổ sung trước production.

### 17.2. Kiểm thử định kỳ

Exit plan có thể lỗi thời khi provider đổi API, giá hoặc điều khoản. Định kỳ kiểm tra export, restore, credential rotation và dependency inventory. Với hệ thống critical, thực hiện migration rehearsal hoặc tabletop exercise.

### 17.3. Trigger đánh giá lại

Đánh giá lại khi:

- Chi phí tăng vượt ngưỡng.
- Provider thay đổi API, pricing hoặc contract.
- Có incident bảo mật hoặc thay đổi trust.
- Dữ liệu hoặc volume tăng mạnh.
- Dịch vụ không còn đáp ứng SLO.
- Tổ chức thay đổi yêu cầu residency, retention hoặc compliance.
- Một provider khác được chọn làm nền tảng chuẩn.

## 18. Ví dụ: thay managed database mà không mất dữ liệu

Giả sử `invoice-api` đang dùng managed PostgreSQL của provider A và tổ chức muốn chuyển sang provider B.

**Khảo sát.** Nhóm kiểm kê schema, extension, stored procedure, index, role, database size, backup, replication, connection string và consumer. Đánh giá extension nào chỉ có ở provider A và có tương đương ở provider B không.

**Chuẩn bị đích.** Tạo database ở provider B với encryption, network, backup, monitoring và role mapping. Kiểm tra version compatibility và import schema thử.

**Export/import ban đầu.** Dùng snapshot hoặc logical dump theo khả năng của nguồn. Chuyển schema và dữ liệu; transform các kiểu dữ liệu hoặc extension nếu cần. Ghi lại watermark và số liệu đối soát.

**Đồng bộ thay đổi.** Nếu downtime thấp, dùng logical replication hoặc CDC phù hợp. Theo dõi lag, DDL compatibility và lỗi apply. Không cho hai database tự do nhận ghi nếu chưa có conflict strategy.

**Diễn tập cutover.** Thực hiện trên staging hoặc bản sao production đã được bảo vệ. Đo thời gian freeze, delta sync, validation và đổi connection. Xác định rollback criteria.

**Cutover.** Dừng ghi ở nguồn A, chờ replication lag về 0 hoặc mức đã chấp thuận, chạy final reconciliation, đổi secret/endpoint sang B và mở traffic. Kiểm tra query, transaction, business invariant và SLO.

**Ổn định.** Giữ nguồn A read-only trong cửa sổ rollback được định nghĩa nếu policy cho phép. Theo dõi lỗi, latency, replication-independent backup và chi phí.

**Decommission.** Sau khi owner xác nhận, export audit cần giữ, thu hồi credential A, gỡ network rule, xử lý backup/retention và yêu cầu provider xác nhận xóa theo policy.

Nếu phát hiện sai lệch sau cutover, quyết định rollback phụ thuộc việc provider B đã nhận ghi mới hay chưa. Nếu có ghi mới, cần đồng bộ ngược hoặc forward fix có kiểm soát; không thể đơn giản chuyển endpoint về A mà không xử lý dữ liệu phát sinh ở B.

## 19. Ví dụ: thay SaaS quản lý công việc

Một tổ chức muốn chuyển từ SaaS A sang SaaS B. Dữ liệu cần giữ gồm project, task, comment, attachment, user mapping, status history và automation rule.

1. Inventory project, custom field, workflow, webhook và user/group.
2. Export dữ liệu theo project, giữ ID nguồn và mapping sang ID đích.
3. Tải attachment và xác minh checksum.
4. Map user/group, role và trạng thái sang mô hình mới.
5. Tạo project đích và import dữ liệu thử.
6. Đối soát count, relation, comment, attachment và trạng thái.
7. Đồng bộ delta trong thời gian hai hệ thống còn hoạt động.
8. Freeze thay đổi, chuyển webhook/API consumer và thông báo người dùng.
9. Xác minh quy trình nghiệp vụ trên SaaS B.
10. Giữ dữ liệu A read-only trong thời gian được phép, sau đó decommission theo retention.

Automation rule có thể không có bản tương đương trực tiếp. Cần phân loại rule nào phải viết lại, rule nào được thay bằng workflow IDP và rule nào có thể bỏ sau khi owner xác nhận. Không nên đánh dấu migration thành công chỉ vì số task hai bên bằng nhau.

## 20. Đo lường khả năng rời nhà cung cấp

Các chỉ số nên phản ánh khả năng export, chuyển đổi, xác minh và kết thúc dịch vụ.

| Chỉ số | Ý nghĩa |
|---|---|
| Exit inventory coverage | Tỷ lệ provider/service quan trọng có inventory và owner |
| Export test coverage | Tỷ lệ dataset quan trọng đã được export thử |
| Restore/import test success | Tỷ lệ export có thể import và sử dụng ở môi trường đích thử nghiệm |
| Data reconciliation pass rate | Tỷ lệ batch/dataset đạt đối soát |
| Consumer discovery coverage | Tỷ lệ dependency và consumer được xác định |
| Portability score | Mức sẵn sàng theo các chiều data, API, identity và operations |
| Estimated exit duration | Thời gian dự kiến từ quyết định tới cutover và decommission |
| Exit cost estimate | Chi phí egress, migration, dual-run và thay đổi ứng dụng |
| Migration data loss count | Số record/object hoặc event bị mất không giải thích được |
| Cutover rollback rate | Tỷ lệ migration phải rollback sau cutover |
| Orphan integration count | Số webhook, credential hoặc dependency còn trỏ tới provider cũ |
| Deletion verification coverage | Tỷ lệ hệ thống có bằng chứng xử lý/xóa dữ liệu theo yêu cầu |

Đối với dữ liệu quan trọng, mục tiêu `Migration data loss count` là 0 đối với phạm vi dữ liệu phải bảo toàn. Các ngoại lệ được phê duyệt cần được thống kê riêng, không được ẩn trong tổng số thành công.

## 21. Những sai lầm thường gặp

**Chỉ kiểm tra có nút export.** Export có thể thiếu attachment, lịch sử hoặc custom field. Hãy thử với dữ liệu đại diện và đối soát.

**Chỉ so sánh tổng số record.** Count giống nhau không chứng minh quan hệ và nội dung đúng. Hãy kiểm tra checksum, relation và business invariant.

**Bỏ qua dependency gián tiếp.** Webhook, scheduled job, cache hoặc pipeline vẫn có thể dùng provider cũ. Hãy kiểm kê nhiều nguồn và xác minh với owner.

**Giả định định dạng mở bảo đảm portability.** JSON hoặc CSV không bảo toàn semantics nếu schema, timezone, ID và null mapping không rõ.

**Dual-write không có reconciliation.** Một hệ thống có thể ghi thành công trong khi hệ thống kia thất bại. Hãy dùng outbox, idempotency và đối soát.

**Cutover khi còn delta chưa đồng bộ.** Thay endpoint quá sớm có thể làm mất cập nhật cuối. Hãy freeze writer hoặc dùng CDC/watermark và final reconciliation.

**Rollback về nguồn cũ sau khi đích đã nhận ghi mới.** Dữ liệu có thể phân kỳ. Hãy có quy tắc đồng bộ ngược hoặc forward fix.

**Quên key và identity.** Dữ liệu export được nhưng không giải mã được hoặc consumer không thể xác thực ở đích. Hãy lập kế hoạch re-encryption và role mapping.

**Không tính egress và dual-run cost.** Chi phí chuyển đổi vượt dự toán. Hãy xem xét điều khoản, volume và thời gian chạy song song trước quyết định.

**Ngừng hợp đồng trước khi lưu bằng chứng.** Audit hoặc backup có thể không còn truy cập được. Hãy export và xác minh dữ liệu cần giữ trước khi chấm dứt.

**Không xác minh xóa ở provider cũ.** Replica, backup hoặc token có thể còn tồn tại. Hãy có tiêu chí và bằng chứng decommission.

## 22. Danh sách kiểm tra exit readiness

### Trước khi chọn provider

- [ ] Data ownership và quyền export được xác định.
- [ ] Export API, định dạng, giới hạn và chi phí được đánh giá.
- [ ] Data residency, retention và deletion terms được xem xét.
- [ ] API, event, identity và dependency được ghi nhận.
- [ ] Tính năng độc quyền và mức lock-in được đánh giá.
- [ ] Có owner, ước tính exit duration và exit cost.

### Trước migration

- [ ] Inventory dữ liệu và consumer đã đầy đủ trong phạm vi xác định.
- [ ] Source of truth ở từng giai đoạn được quy định.
- [ ] Backup và restore/import đã được kiểm thử.
- [ ] Schema mapping, ID mapping và transform có version.
- [ ] RPO, RTO và downtime được thống nhất.
- [ ] Credential, identity, encryption key và network plan đã sẵn sàng.
- [ ] Có delta sync/CDC hoặc cửa sổ freeze phù hợp.
- [ ] Reconciliation criteria và owner xử lý exception đã xác định.
- [ ] Cutover, rollback và communication plan được duyệt.

### Trước decommission

- [ ] Mọi consumer đã chuyển hoặc có ngoại lệ được chấp thuận.
- [ ] Final delta và reconciliation đã đạt.
- [ ] Audit/bằng chứng cần lưu đã export và xác minh.
- [ ] Credential, webhook, DNS, network rule và integration cũ đã xử lý.
- [ ] Retention/legal hold được kiểm tra.
- [ ] Provider deletion confirmation hoặc thời hạn xóa backup đã rõ.
- [ ] Billing, subscription và chi phí phụ đã được đối soát.
- [ ] Catalog, dependency map và runbook đã cập nhật.

## 23. Bài tập áp dụng

Chọn một dịch vụ đang được module IDP sử dụng, ví dụ managed database, artifact registry hoặc SaaS ticketing. Lập inventory dữ liệu, owner, consumer, API, identity, tính năng độc quyền và điều khoản export. Đánh giá exit readiness theo các chiều data ownership, export completeness, format, API, dependency, identity, operations, cost và deletion assurance.

Tiếp theo, thiết kế migration plan gồm initial export/import, delta sync, cutover, reconciliation và rollback. Nêu các phép kiểm tra chứng minh dữ liệu không mất: count, checksum, relation, business invariant và late-arriving changes. Cuối cùng, xác định bằng chứng cần lưu trước khi decommission và điều kiện để kết thúc provider cũ an toàn.

## Kết luận

Khả năng rời hoặc thay thế nhà cung cấp cần được chuẩn bị từ lúc thiết kế tích hợp. IDP cần biết dữ liệu thuộc về ai, export có đầy đủ và nhất quán không, ứng dụng phụ thuộc vào API/tính năng nào, chi phí chuyển đổi ra sao và ai chịu trách nhiệm. Khi migration có source of truth, backup/restore được thử, delta được đồng bộ, cutover có kiểm soát và reconciliation chứng minh dữ liệu đầy đủ, tổ chức có thể thay provider mà không đánh đổi tính toàn vẹn dữ liệu. Việc decommission chỉ hoàn tất sau khi consumer, credential, retention, billing và bằng chứng xóa dữ liệu đã được xử lý.
