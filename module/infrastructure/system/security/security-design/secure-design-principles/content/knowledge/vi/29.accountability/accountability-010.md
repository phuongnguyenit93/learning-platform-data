# Dùng audit trail cho điều tra

Khi phát hiện một tài khoản có quyền bất thường, một đợt tải xuống dữ liệu nhạy cảm hoặc một thay đổi cấu hình ngoài lịch, nhóm ứng cứu thường phải trả lời đồng thời ba câu hỏi: **điều gì đã xảy ra, ai hoặc thành phần nào đã thực hiện, và phạm vi ảnh hưởng thực tế đến đâu?** Một audit trail được thiết kế tốt giúp lần theo các bước dẫn tới thay đổi và kiểm chứng giả thuyết bằng dấu vết có cấu trúc.

**Audit trail** là chuỗi các sự kiện được ghi lại có thể liên kết để tái dựng lịch sử hành động, quyết định và thay đổi trạng thái. Một **audit event** là một phần tử của chuỗi đó. Điều tra bằng audit trail là quá trình thu thập, bảo toàn, đối chiếu và diễn giải những dấu vết này cùng bằng chứng từ các nguồn độc lập.

Trong phạm vi module **Security Design – Secure Design Principles**, điều tra không chỉ là kỹ thuật truy vấn log: nó phụ thuộc vào các quyết định kiến trúc trước khi triển khai, như **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, nhận diện **ranh giới tin cậy**, giảm **bề mặt tấn công** và xử lý lỗi theo hướng bảo vệ hệ thống. Nếu event được tạo từ dữ liệu không đáng tin, có thể bị xóa bởi chính tài khoản gây sự cố hoặc không phân biệt được yêu cầu với kết quả, thì chuỗi sự kiện dài đến đâu cũng không đủ bảo đảm kết luận chính xác.

> Nguyên tắc điều tra: coi audit trail là **nguồn bằng chứng có giới hạn**. Danh tính, timestamp và trạng thái phải được xác minh theo ngữ nghĩa và nguồn phát sinh; mọi kết luận cần chỉ rõ bằng chứng hỗ trợ, mức độ chắc chắn và phần chưa biết.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định câu hỏi điều tra, phạm vi dữ liệu và nguồn audit cần thu thập cho một sự cố bảo mật.
2. Bảo toàn audit trail với thông tin nguồn gốc, tính toàn vẹn, quyền truy cập và chuỗi bàn giao bằng chứng.
3. Tạo timeline có thể kiểm chứng qua nhiều dịch vụ, xử lý clock skew, sự kiện bất đồng bộ, retry và delivery trùng.
4. Lần theo mối quan hệ giữa actor, authenticated principal, executor, session, resource, authorization decision và kết quả commit.
5. Đối chiếu audit trail với bản ghi nghiệp vụ, trạng thái quyền, deployment, telemetry và nguồn độc lập để xác định tác động.
6. Phân biệt quan sát, suy luận và giả thuyết; phát hiện chỗ thiếu hoặc bị can thiệp trong chuỗi bằng chứng.
7. Thiết kế truy vấn điều tra có thể tái lập, bảo vệ dữ liệu nhạy cảm và báo cáo kết quả theo mức độ tin cậy.
8. Kiểm tra khả năng điều tra bằng diễn tập, tiêu chí coverage, tính đầy đủ và phương án khi audit pipeline gặp lỗi.

**Tình huống xuyên suốt:** một nền tảng SaaS nhiều tenant phát hiện tài khoản hỗ trợ có thể đã cấp role quản trị cho một tài khoản khác và sau đó dữ liệu bị xuất khỏi hệ thống. Các giá trị thời gian, ID, sự kiện và truy vấn được dùng để minh họa phương pháp; chúng không phải số liệu của một hệ thống cụ thể.

## 2. Audit trail có thể trả lời điều gì?

Audit trail có giá trị nhất khi câu hỏi điều tra gắn với những bất biến và quyết định cụ thể.

| Câu hỏi | Bằng chứng cần tìm | Điểm cần thận trọng |
|---|---|---|
| Ai yêu cầu thao tác? | Actor hoặc initiator lấy từ ngữ cảnh xác thực đã kiểm chứng | Tài khoản xác thực không tự chứng minh người thật đang dùng nó |
| Thành phần nào thực hiện? | Workload identity, executor, command ID | Tác vụ chạy dưới service account có thể được khởi tạo từ user khác |
| Quyền nào cho phép thao tác? | Authorization decision, policy version, scope, delegation grant | Decision cho phép chưa chứng minh tác vụ đã commit |
| Tài nguyên nào bị ảnh hưởng? | Resource ID, tenant, subject, entity version | Resource hiển thị có thể bị đổi tên; cần ID ổn định |
| Có thay đổi thực sự không? | Event committed, transaction reference, trạng thái hiện tại/phiên bản trước | Event requested hoặc HTTP 202 chưa chứng minh hoàn tất |
| Sự kiện nào xảy ra trước? | Transaction sequence, causal link, occurred_at, ingested_at | Timestamp của nhiều host không tạo thứ tự tuyệt đối |
| Dữ liệu có bị xem hoặc xuất không? | Audit truy vấn/đọc, export job, object access, download outcome | Job hoàn tất không luôn chứng minh người nhận đã tải nội dung |
| Có thiếu hoặc sửa audit không? | Outbox, monotonic sequence, integrity anchor, reconciliation | Chuỗi hash nguyên vẹn vẫn có thể thiếu event chưa được tạo |
| Tác động đã kết thúc chưa? | Revocation, session invalidation, kiểm thử quyền và truy cập sau khắc phục | Dừng thao tác hiện tại chưa chứng minh không còn bản sao dữ liệu |

**Audit event** phản ánh một mốc quan sát. **Audit trail** là mối liên kết có thứ tự/ngữ cảnh giữa nhiều mốc. **Kết luận điều tra** là suy luận dựa trên cả chuỗi, kèm đánh giá chất lượng và giới hạn của nguồn bằng chứng.

### 2.1. Ba mức khẳng định cần tách biệt

- **Quan sát được:** audit store chứa sự kiện access.role.granted với event_id E, actor_ref A và resource R, ghi lúc T.
- **Có thể kiểm chứng bằng đối chiếu:** transaction/role-binding version xác nhận quyền thực sự được cấp; auth service xác nhận principal A có phiên hợp lệ.
- **Chưa thể kết luận chỉ từ audit:** chủ tài khoản A đã tự mình thực hiện, mục đích của người đó, dữ liệu tải xuống đã được đọc hay truyền tiếp ra ngoài.

Báo cáo cần nói rõ mức nào đạt được. Việc nhầm lẫn quan sát với kết luận có thể dẫn đến quy trách nhiệm sai hoặc đánh giá thiếu phạm vi sự cố.

## 3. Nguồn bằng chứng và ranh giới tin cậy

Một hệ thống hiện đại có thể tạo nhiều loại dấu vết cho cùng một hành động:

~~~mermaid
flowchart LR
    U[Người dùng / Client] --> G[Gateway & AuthN]
    G --> A[Ứng dụng / AuthZ]
    A --> D[(Cơ sở dữ liệu)]
    A --> Q[Job / Queue]
    Q --> W[Worker]
    W --> D
    A --> O[Audit outbox]
    W --> O
    O --> C[Audit collector]
    C --> S[(Audit store)]
    G --> T[Telemetry độc lập]
    D --> R[DB changes / reconciliation]
    S --> I[Điều tra]
    T --> I
    R --> I
~~~

| Nguồn | Có thể giúp chứng minh | Độ tin cậy và hạn chế |
|---|---|---|
| Identity provider | Principal đã xác thực, loại xác thực, trạng thái phiên | Không bảo đảm chủ sở hữu tài khoản hiện diện |
| API gateway | Request và tuyến vào, kết quả ở ranh giới mạng | Request tới gateway chưa chắc xử lý thành công |
| Authorization service | Policy decision, effective role/scope | Policy allow chưa phải commit |
| Ứng dụng nghiệp vụ | Ý định, kiểm tra nghiệp vụ, kết quả do service biết | Producer bị xâm nhập có thể gửi dữ liệu sai |
| DB transaction/outbox | Mutation đã commit và ý định phát audit | Phụ thuộc quyền DB và độ tin cậy cấu hình |
| Queue/worker | Job thực thi, retry, executor, trạng thái cuối | Một command có thể phát nhiều attempt |
| Object store/export service | Object được tạo, tải hoặc bị xóa | Tùy cấu hình log và việc chia sẻ link bên ngoài |
| Control plane | Thay đổi IAM, secret, deployment, policy | Cần tách actor người thực hiện và workload |
| Audit store | Chuỗi event đã ingest và metadata integrity | Không tự chứng minh các event bị bỏ trước ingest |
| Dữ liệu hiện tại/snapshot | Trạng thái còn tồn tại sau sự cố | Trạng thái hiện tại không phản ánh toàn bộ lịch sử |
| Đồng hồ, trace, alert | Tương quan thời gian và đường truyền sự kiện | Clock skew, sampling hoặc lỗi telemetry có thể gây sai |

Một nguồn được xem là **độc lập** nếu lỗi hoặc sự chiếm quyền của nguồn chính khó đồng thời kiểm soát và sửa được nguồn kia. Hai dashboard đọc cùng một bảng audit không trở thành hai bằng chứng độc lập.

### 3.1. Mô hình đe dọa cho điều tra

Cần xét ít nhất các khả năng: kẻ tấn công dùng token hợp lệ; client giả header actor; workload bị chiếm quyền phát event sai; người có đặc quyền sửa log; producer im lặng; event đến chậm hoặc trùng; clock lệch; collector drop do quá tải; operator xem trái phép audit của tenant khác; quy trình điều tra tự làm thay đổi trạng thái hoặc làm lộ dữ liệu nhạy cảm.

Những khả năng này quyết định việc **ưu tiên thu thập nguồn nào**, **cần đối chiếu gì** và **kết luận nào có thể tin cậy**.

## 4. Chuẩn bị khả năng điều tra từ trước khi có sự cố

Một hệ thống chỉ có thể điều tra được những điều đã chủ động ghi nhận và bảo vệ. Kiến trúc cần định nghĩa **investigation readiness** như một yêu cầu thiết kế.

### 4.1. Catalog sự kiện có ngữ nghĩa ổn định

Với mỗi action rủi ro cao, ghi rõ event type, producer, actor semantics, target/resource, outcome, trường liên kết, mức nhạy cảm, thời hạn lưu và cơ chế kiểm tra completeness.

Ví dụ hành động cấp quyền có các mốc khác nhau:

- access.role.grant.requested: có yêu cầu, chưa quyết định.
- access.role.grant.denied: bị từ chối bởi policy.
- access.role.grant.accepted: đã xếp lệnh vào job, chưa commit.
- access.role.granted: thay đổi quyền đã commit.
- access.role.grant.failed: tác vụ kết thúc lỗi mà không commit.
- access.role.revoked: quyền đã bị thu hồi bằng một thao tác khác.

Không thể kết luận “quyền đã cấp” từ requested hoặc accepted. Các schema phải được version hóa để truy vấn cũ không hiểu sai event sau nâng cấp.

### 4.2. Khả năng liên kết xuyên hệ thống

Mỗi request/command nên có ID không đoán từ trường nhạy cảm, với quan hệ rõ:

| Trường | Dùng để | Không nên suy ra |
|---|---|---|
| event_id | Nhận diện một event, loại trùng khi retry | Là actor ID |
| request_id | Nối xử lý trong một request | Chứng minh quyền hoặc kết quả commit |
| trace_id/span_id | Theo dõi lời gọi và đường đi | Thứ tự commit tuyệt đối |
| command_id/job_id | Nối ý định, worker và tác vụ bất đồng bộ | Một command chỉ có đúng một attempt |
| causation_id/parent_event_id | Biểu diễn quan hệ nguyên nhân | Đồng hồ của mọi service đã đồng bộ tuyệt đối |
| transaction_id/entity_version | Xác minh thứ tự thay đổi trạng thái | Lý do/người trực tiếp thao tác |
| actor_id/principal_id | Danh tính đã được xác minh theo nguồn | Ai là người thật phía sau tài khoản |
| executor_id | Workload thực thi | Người đã khởi tạo |
| tenant_id/resource_id | Giới hạn và lọc phạm vi | Tenant do client nhập là hợp lệ |

Cấu trúc liên kết tốt làm giảm phụ thuộc vào tìm kiếm chuỗi text, hạn chế suy luận sai do nhiều actor có tên tương tự.

### 4.3. Bảo vệ audit và quyền điều tra

Tách quyền vận hành ứng dụng khỏi quyền xóa/sửa audit. Dùng append-only, lưu trữ có cơ chế chống sửa đổi phù hợp, mã hóa, quản lý khóa, phân quyền đọc và xuất bằng chứng theo vai trò. Thay đổi retention, policy, khóa và bản ghi truy cập audit cũng cần dấu vết.

Bảo đảm chức năng điều tra vẫn hoạt động khi một dịch vụ ứng dụng bị cô lập. Nếu sự cố có thể xâm nhập cả collector, phải có nguồn độc lập như transaction log, control-plane audit hoặc anchor được quản lý tách biệt.

### 4.4. Tập dượt khả năng truy xuất

Trong diễn tập, yêu cầu nhóm điều tra tái dựng một chuỗi thao tác từ user đến DB mutation và kết quả job. Nếu thiếu actor, policy version hoặc command_id, đó là lỗi thiết kế quan sát cần được khắc phục trước production.

## 5. Quy trình điều tra từ lúc nhận cảnh báo

Quy trình tham khảo có thể tổ chức thành các giai đoạn có điểm giao tiếp rõ:

~~~mermaid
flowchart TD
    A[Tiếp nhận tín hiệu] --> B[Phân loại & lập phạm vi ban đầu]
    B --> C[Khoanh vùng và bảo toàn bằng chứng]
    C --> D[Đặt giả thuyết có thể kiểm chứng]
    D --> E[Truy vấn & nối chuỗi sự kiện]
    E --> F[Đối chiếu nguồn độc lập]
    F --> G{Đủ bằng chứng?}
    G -->|Chưa| H[Mở rộng có kiểm soát hoặc ghi giới hạn]
    H --> E
    G -->|Rồi| I[Đánh giá tác động và trách nhiệm kỹ thuật]
    I --> J[Khắc phục, xác minh và báo cáo]
    J --> K[Cập nhật phòng ngừa & diễn tập]
~~~

### Bước 1 — Tạo hồ sơ sự cố và phân loại ban đầu

Ghi nhận incident ID, alert ID, nguồn tín hiệu, môi trường, dịch vụ, tenant/resource nghi ngờ, thời điểm phát hiện, mức rủi ro, chủ sở hữu và chính sách xử lý khẩn. Phân loại đây là nghi ngờ truy cập trái phép, thay đổi cấu hình, truy cập dữ liệu, lạm dụng đặc quyền hay sai lệch nghiệp vụ.

Không vội ghi “tài khoản X tấn công” chỉ vì alert gắn X. Mô tả chính xác ban đầu: “Hệ thống ghi nhận principal X xuất hiện trong event cấp quyền ngoài lịch.”

### Bước 2 — Giới hạn tác động và giữ bằng chứng

Đối với rủi ro đang tiếp diễn, áp dụng thao tác khoanh vùng thích hợp như thu hồi session bị nghi xâm nhập, dừng job, tạm khóa credential, cô lập service hoặc chặn export theo quy trình ứng cứu. Ghi chính các thao tác này vào audit để phân biệt hành động tấn công và khắc phục.

Đồng thời, bảo toàn dữ liệu dễ mất: event trên queue có TTL ngắn, request/trace, log của instance sắp bị thay, danh sách session, object metadata, permission snapshot, bản cấu hình hoặc policy hiện hành. Không thực hiện thao tác phá hủy chứng cứ khi chưa cần thiết.

### Bước 3 — Xác định câu hỏi và phạm vi ban đầu

Ví dụ với cấp quyền bất thường:

1. Quyền nào được cấp, cho ai, ở tenant nào, tại phiên bản nào?
2. Những principal và workload nào xuất hiện trong chuỗi?
3. Có delegation, impersonation hoặc break-glass không?
4. Actor có được authorization cho phạm vi đó không?
5. Quyền mới đã được sử dụng để đọc, xuất hoặc thay đổi gì?
6. Có dấu hiệu mất/sửa log, session takeover hoặc cảnh báo sai không?
7. Khi nào quyền bị thu hồi và còn tác dụng bên ngoài nào?

Mỗi câu hỏi cần một hoặc vài phép kiểm tra cụ thể, không mở rộng thu thập tùy tiện.

### Bước 4 — Thu thập có nguồn gốc và lập timeline

Trích xuất các sự kiện và snapshot theo quyền hạn, gắn tên hệ thống, thời điểm xuất, truy vấn, phạm vi lọc, người thực hiện và checksum. Tạo timeline kèm cả occurred_at và ingested_at. Các mốc chưa chắc chắn phải được đánh dấu.

### Bước 5 — Kiểm chứng và xác định mức ảnh hưởng

Đối chiếu thay đổi quyền với trạng thái DB, truy cập dữ liệu với object metadata, thao tác cấu hình với control plane, session với IdP, giao dịch với sổ cái hoặc đối tác. Phân biệt **ý định**, **quyết định**, **thay đổi thực tế** và **tác dụng sau cùng**.

### Bước 6 — Kết luận theo bằng chứng và chuyển giao

Tổng hợp những điều đã xác nhận, những điều có khả năng nhưng chưa đủ chứng cứ, khoảng thời gian, đối tượng ảnh hưởng, biện pháp đã thực hiện, rủi ro còn lại và hành động phòng ngừa. Lưu phiên bản truy vấn/bằng chứng để người có quyền độc lập kiểm chứng lại.

## 6. Bảo toàn bằng chứng số và chuỗi bàn giao

Audit data thường có thể truy vấn và thay đổi nhanh. Một bản chụp bằng chứng phải có **tính toàn vẹn**, **nguồn gốc** và **quy trình bàn giao** rõ ràng.

### 6.1. Tối thiểu một bộ hồ sơ evidence

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| case_id | INC-2026-1203-07 | Nối toàn bộ bằng chứng về một sự cố |
| evidence_id | EV-004 | Nhận diện một mục bằng chứng |
| source_system | audit-store-prod | Xác định hệ thống phát sinh |
| source_scope | tenant_042, 02:00–04:00 UTC | Biết chính xác phạm vi trích xuất |
| capture_time | 2026-12-03T04:20:00Z | Biết lúc thu thập, tách khỏi occurred_at |
| captured_by | responder identity | Trách nhiệm người/automation trích xuất |
| query_ref | query v3 và parameters | Cho phép tái lập |
| source_snapshot_ref | snapshot/version/read timestamp | Biết trạng thái nguồn khi trích xuất |
| file_hash | SHA-256 của file export | Phát hiện sửa đổi của bản sao đã thu |
| access_classification | restricted | Ngăn công bố dữ liệu nhạy cảm |
| retention/hold | case hold ID | Tránh xóa mất bằng chứng cần bảo toàn |

**Checksum của file xuất** chứng minh bản sao đang xem khớp bản sao đã băm tại thời điểm chụp; nó **không tự chứng minh** audit producer ban đầu trung thực hoặc không có event bị bỏ sót. Cần tách hai tuyên bố đó.

### 6.2. Chuỗi bàn giao bằng chứng

Ghi lại ai thu thập, ai đã truy cập/chuyển, thời điểm, mục đích, nơi lưu, checksum trước/sau chuyển và mọi biến đổi đã áp dụng (lọc, ẩn dữ liệu, chuẩn hóa timestamp). Tạo bản làm việc phục vụ phân tích, giữ nguyên bản gốc trong kho được phân quyền và bảo vệ toàn vẹn.

Việc đưa bằng chứng vào báo cáo có thể cần redaction; ghi rõ phiên bản bản trích dẫn và liên kết tới bản gốc có kiểm soát. Không chỉnh sửa bản gốc để che thông tin ngoài phạm vi truy cập.

### 6.3. Tái lập điều tra

Lưu **truy vấn và tham số thực tế**, snapshot reference, timezone, schema version, phiên bản công cụ xử lý và điều kiện lọc. Nếu event đến muộn hoặc retention thay đổi, truy vấn chạy lại hôm sau có thể cho kết quả khác. Do đó cần cả bản export đã chốt và cơ chế kiểm tra lại dữ liệu nguồn theo đúng mốc.

Nếu pháp luật hoặc chính sách nội bộ yêu cầu chuỗi bảo quản chứng cứ cụ thể, quy trình pháp chế và điều tra số có thẩm quyền quyết định các bước bổ sung; không mặc định rằng một checksum đủ tạo bằng chứng pháp lý hoàn chỉnh.

## 7. Đặt giả thuyết có thể bác bỏ

Điều tra dễ rơi vào thiên kiến xác nhận: tìm những event chứng minh ý tưởng ban đầu, bỏ qua các dấu vết mâu thuẫn. Hãy lập **hypothesis matrix**.

| Giả thuyết | Dấu vết ủng hộ | Dấu vết phản bác/cần kiểm tra |
|---|---|---|
| H1: Admin chủ động cấp quyền | Session và approval của admin, policy allow, change committed | Có dấu hiệu session bị đánh cắp, actor không nằm trong vùng hoạt động hợp lệ |
| H2: Tài khoản admin bị chiếm quyền | Đăng nhập bất thường, thay MFA, token reuse, pattern truy cập lạ | Đăng nhập có xác minh bổ sung; hành động đã được phê duyệt hợp lệ |
| H3: Support agent dùng delegation | Grant còn hiệu lực, actor support, on-behalf-of, reason | Không có grant hoặc vượt scope/thời hạn |
| H4: Service tự động cấp quyền nhầm | Job config/deploy thay đổi, executor workload, command ID | Có command do user khởi tạo hợp lệ |
| H5: Audit bị giả mạo hoặc thiếu | Mismatch transaction/outbox, source identity bất thường | DB state và nguồn độc lập xác nhận chuỗi |
| H6: Alert sai vì event duplicate | Cùng event_id từ retry, cùng transaction version | Có nhiều transaction ID và state version khác nhau |

Một kết luận mạnh cần **tìm được cả bằng chứng có khả năng bác bỏ giả thuyết**. Nếu không có nguồn kiểm tra độc lập, nêu giới hạn thay vì tự điền phần thiếu.

### 7.1. Mức độ tin cậy của kết luận

Có thể dùng thang nội bộ như:

- **Đã xác minh:** có bản ghi tác động trực tiếp và bằng chứng đối chiếu độc lập, tính toàn vẹn/nguồn gốc đạt kiểm tra.
- **Độ tin cậy cao:** nhiều nguồn nhất quán, nhưng còn giới hạn không ảnh hưởng nhận định chính.
- **Có khả năng:** nguồn phù hợp nhưng thiếu một phép xác minh quan trọng.
- **Chưa xác định:** bằng chứng thiếu, mâu thuẫn hoặc bị ảnh hưởng bởi lỗi nguồn.

Các mức này là cách tổ chức báo cáo, **không phải xác suất thống kê** và không mặc nhiên thay thế chuẩn chứng cứ của pháp chế hay cơ quan chuyên trách.

## 8. Dựng timeline chính xác trong hệ thống phân tán

### 8.1. Ba loại thời điểm thường bị nhầm

- **occurred_at:** thời điểm producer cho rằng sự kiện xảy ra.
- **committed_at hoặc transaction version:** thời điểm/thứ tự thay đổi được xác nhận tại nguồn có thẩm quyền, nếu có.
- **ingested_at:** thời điểm audit collector hoặc kho lưu nhận event.

Event có occurred_at sớm có thể đến storage sau vì queue bị nghẽn. Hai host lệch đồng hồ có thể khiến thứ tự timestamp đảo so với chuỗi nhân quả. Khi phân tích phải dùng UTC với timezone xác định, ghi offset nếu dùng giờ địa phương, và sử dụng transaction/version/causation khi có.

### 8.2. Ví dụ timeline có đến muộn

| Event | occurred_at (UTC) | ingested_at (UTC) | Quan hệ đáng tin hơn |
|---|---|---|---|
| e01: login succeeded | 03:00:00.200 | 03:00:00.420 | Session S được tạo |
| e02: role grant requested | 03:00:05.100 | 03:00:05.300 | Command C được tạo từ S |
| e03: role grant committed | 03:00:07.000 | 03:02:15.200 | Binding version đổi 8 → 9 |
| e04: export requested | 03:00:09.000 | 03:00:09.250 | Cùng principal, command E khác |
| e05: export completed | 03:01:10.000 | 03:01:11.000 | Job E hoàn tất |

Nếu chỉ sắp xếp theo ingested_at, e03 xuất hiện sau e05 và có thể dẫn tới kết luận sai. Kiểm tra DB version và quyền hiệu lực ở thời điểm request export; không mặc định mọi event trễ vẫn có occurred_at chính xác.

### 8.3. Thứ tự từng đối tượng và thứ tự toàn cục

Một bảng audit có thể chứa sequence tăng theo resource hoặc per-producer, nhưng **không bảo đảm total order toàn hệ thống**. Dùng entity_version để xác định thứ tự trạng thái cho một role binding, command_id cho chuỗi job, transaction ID khi có, và parent/causation ID để nhận diện quan hệ nhân quả.

Đối với thao tác xuyên dịch vụ, diễn đạt chính xác: “export request nhận sau khi binding version 9 đã commit theo nguồn DB”, thay vì suy từ hai wall-clock timestamp khác host.

### 8.4. Độ chính xác thời gian và cửa sổ tìm kiếm

Bắt đầu từ alert ± cửa sổ đủ rộng để bắt sự kiện nguyên nhân và tác dụng trễ; sau đó thu hẹp theo ID đáng tin. Ghi thời điểm bằng định dạng chuẩn UTC và đơn vị nhất quán. Nếu có clock skew, trình bày dưới dạng khoảng thời gian có độ bất định.

Không cắt bỏ sự kiện ở đúng mốc thời gian phát hiện nếu cần điều tra hành động chuẩn bị trước đó hoặc kết quả xảy ra sau đó.

## 9. Chiến lược truy vấn audit trail

Một truy vấn tốt vừa tìm được dấu vết cần thiết vừa hạn chế dữ liệu không liên quan. Nên đi từ **mỏ neo đáng tin** như event_id, resource ID, command ID hoặc transaction ID, rồi mở rộng dần theo quan hệ.

### 9.1. Thứ tự truy vấn khuyến nghị

1. Tìm event làm phát sinh cảnh báo, xác định schema version, producer, tenant, request/command/resource.
2. Tra cứu các event cùng command_id và causation_id để thấy mạch xử lý.
3. Tra cứu trước/sau theo resource ID, entity version để biết trạng thái biến đổi.
4. Tra cứu theo principal/session/delegation ID để biết hoạt động khác của cùng actor.
5. Kiểm tra transaction/outbox/authorization và trạng thái nguồn độc lập.
6. Mở rộng các export, token, policy, deployment liên quan bằng phép nối được phép.
7. Kiểm tra các khoảng trống, duplicate, event đến muộn và diễn giải khác.

### 9.2. Ví dụ SQL có giới hạn phạm vi

Giả sử hệ thống có bảng audit_events với các cột đã tách từ payload: event_id, tenant_id, occurred_at, ingested_at, event_type, actor_id, resource_id, command_id, outcome, payload. Chỉ người có scope điều tra được xác minh mới được chạy truy vấn.

~~~sql
-- Ví dụ PostgreSQL: tham số do ứng dụng điều tra kiểm soát.
SELECT
    event_id,
    occurred_at,
    ingested_at,
    event_type,
    actor_id,
    resource_id,
    command_id,
    outcome
FROM audit_events
WHERE tenant_id = :authorized_tenant_id
  AND occurred_at >= :window_start_utc
  AND occurred_at <  :window_end_utc
  AND event_type IN (
    'access.role.grant.requested',
    'access.role.grant.denied',
    'access.role.granted',
    'access.role.revoked'
  )
ORDER BY occurred_at, event_id
LIMIT :authorized_row_limit;
~~~

**Lưu ý:** ORDER BY occurred_at dùng để trình bày sơ bộ, không tự chứng minh causal order. Nếu nguồn có transaction/entity version thì dùng phiên bản đó để lập mạch trạng thái. Điều kiện tenant phải đến từ authorization context được kiểm chứng, không lấy nguyên giá trị tenant do người dùng nhập.

### 9.3. Pivot theo command ID

~~~sql
SELECT
    event_id, event_type, occurred_at, ingested_at,
    actor_id, command_id, resource_id, outcome
FROM audit_events
WHERE tenant_id = :authorized_tenant_id
  AND command_id = :verified_command_id
ORDER BY occurred_at, event_id;
~~~

Kết quả có thể gồm requested, accepted, committed, side_effect và compensated. Phân nhóm theo event_id để loại bản sao do retry; **không** loại các lần thử thực tế khác nhau chỉ vì cùng command_id.

### 9.4. Pivot theo actor và hiệu lực quyền

~~~sql
SELECT
    event_id, occurred_at, event_type,
    actor_id, resource_id, outcome
FROM audit_events
WHERE tenant_id = :authorized_tenant_id
  AND actor_id = :verified_actor_id
  AND occurred_at >= :scope_start
  AND occurred_at <  :scope_end
  AND event_type IN (
    'session.created',
    'privilege.elevation.started',
    'access.role.granted',
    'data.export.requested',
    'data.export.completed'
  )
ORDER BY occurred_at;
~~~

Từ kết quả, lấy session reference, authorization policy, delegation và object reference bằng truy vấn có quyền. Tránh suy luận rằng hai sự kiện cùng actor_id chắc chắn do cùng một người thực hiện: session/credential có thể khác nhau hoặc đã bị chiếm đoạt.

### 9.5. Phát hiện event trùng hoặc thứ tự bất thường

~~~sql
-- Đếm bản ghi trùng event_id trong vùng ingest để kiểm tra pipeline.
SELECT event_id, COUNT(*) AS copies
FROM audit_events
WHERE tenant_id = :authorized_tenant_id
  AND ingested_at >= :start_utc
  AND ingested_at <  :end_utc
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Đây là phép kiểm tra ingest. Nếu storage đã tự deduplicate, cần tra metrics của consumer và outbox để xem retries. Đếm event có payload giống nhau không đủ phân biệt trùng với hai hành động hợp lệ.

### 9.6. Kiểm tra thiếu event không chỉ bằng SQL audit

Nếu chỉ query bảng audit_events, bạn khó chứng minh những hành động **không hề có event**. Cần nguồn transaction/role binding/outbox riêng:

~~~text
for each committed_sensitive_change in authoritative_changes:
    expected = audit_index.findByTransactionIdAndVersion(change.tx, change.version)
    if expected is missing after allowed_ingest_lag:
        raise INVESTIGATION_GAP(change.reference)
    else:
        verify actor/source/policy/outcome are consistent
~~~

Pseudocode không thay thế kiểm tra thực tế: phải xử lý retention, migration, các transaction không thuộc catalog audit và event eventual consistency. Đánh giá missing-event sau khi xét ingestion lag đã khai báo, đồng thời cảnh báo nếu delay vượt giới hạn.

## 10. Bằng chứng về actor: ai khởi tạo và ai thực thi?

### 10.1. Kiểm tra danh tính theo từng ranh giới

Khi thấy actor_id=user_17, đừng dừng ở tên người. Hỏi:

- Producer nào đã điền actor_id? Có được phép khai báo loại event đó không?
- Actor lấy từ session/token đã được xác minh hay từ request body/header client?
- Auth method và assurance level có phù hợp thao tác nhạy cảm không?
- Principal thực được ủy quyền ở scope nào, dưới policy version nào?
- Có grant hoặc impersonation time-bound không?
- Worker dùng workload identity nào để thực thi, và command nào liên kết với user?
- Session hoặc credential có dấu hiệu bất thường, đã bị thu hồi hay hết hạn chưa?

Một event có actor do client tự khai phải được coi là dữ liệu không đủ độ tin cậy để quy trách nhiệm.

### 10.2. Chuỗi delegated action

Giả sử support_09 dùng quyền hỗ trợ để đọc tài khoản customer_31. Một chuỗi audit hợp lý bao gồm:

~~~text
delegation.granted
  grant=DG-71, approved_by=manager_04, scope=customer_31:read, expiry=T

support.session.authenticated
  principal=support_09, session=S

delegation.used
  actor=support_09, grant=DG-71, on_behalf_of=customer_31

customer_record.read
  initiator=support_09, executor=support-api, subject=customer_31
  decision=allow, outcome=completed, command=C

delegation.expired_or_revoked
  grant=DG-71, time=T2
~~~

Không ghi customer_31 là người thực hiện thao tác. Nếu grant hết hạn trước customer_record.read, cần kiểm tra service xác minh delegation vào thời điểm nào và policy có được thực thi lại ở điểm xử lý cuối cùng hay không.

### 10.3. Service account và automation

Các thao tác tự động cần gắn job owner, cấu hình, release hoặc trigger. Actor là workload thực nếu job tự chạy; nếu lệnh do người khởi tạo, cần lưu initiator được xác minh và executor của worker. Một service account dùng chung cho nhiều job làm giảm khả năng xác định phạm vi trách nhiệm; nên áp dụng workload identity riêng với đặc quyền tối thiểu.

### 10.4. Hạn chế của nguồn mạng

IP address, user-agent, geolocation, thiết bị hoặc ASN là tín hiệu hỗ trợ, không phải bằng chứng tuyệt đối về cá nhân: NAT, proxy, VPN, roaming và các môi trường dùng chung có thể tạo dấu hiệu tương tự nhau. Khi dùng chúng trong kết luận, nêu nguồn, mức chắc chắn và khả năng ngoại lệ.

## 11. Điều tra theo resource và hiệu ứng nghiệp vụ

Truy vấn actor cho biết ai bị nghi liên quan; truy vấn **resource** cho biết điều gì thực sự thay đổi. Hai hướng này phải gặp nhau ở transaction hoặc state version.

### 11.1. Khôi phục chuỗi trạng thái

Với một role binding:

~~~text
entity_version 07: role absent
event G1: grant requested by user_17, policy P7
entity_version 08: role granted, tx=TX-100
event G2: role revoked by security_service, tx=TX-119
entity_version 09: role absent
~~~

Đọc trạng thái hiện tại absent không chứng minh quyền chưa từng được cấp. Audit trail cần cho biết khoảng hiệu lực giữa TX-100 và TX-119 và những lệnh nào có thể sử dụng quyền trong khoảng này.

### 11.2. Đối chiếu outcome

| Loại event | Cần kiểm tra thêm |
|---|---|
| role.granted | Binding version, permission cache invalidation, chính sách có hiệu lực |
| file.read | Access result, object/version, loại quyền và nguồn cấp truy cập |
| export.completed | Object đã tạo, byte count, location reference, access logs |
| payment.refunded | Transaction ID, provider confirmation, số tiền, chống trùng |
| secret.accessed | Kênh truy cập, key reference, quyền workload, dấu hiệu sử dụng |
| release.rolled_back | Artifact digest, service hiện chạy gì, security baseline và dữ liệu |
| user.disabled | Session/token còn hiệu lực hay không, đồng bộ sang service khác |

Một sự kiện “completed” phải được giải thích theo semantics của producer, không tự đồng nhất với mọi tác dụng bên ngoài. Ví dụ export.completed có thể nghĩa là file đã tạo xong, còn việc file đã được tải bởi người khác phải tra access log hoặc external destination.

### 11.3. Phạm vi ảnh hưởng

Phân loại đối tượng theo **xác nhận bị tác động**, **có khả năng bị tác động** và **chưa đủ dữ liệu để xác định**. Đừng tuyên bố “không có dữ liệu nào bị lộ” chỉ vì audit không có sự kiện download nếu hệ thống tồn tại đường truy cập ngoài audit coverage hoặc event bị mất.

## 12. Ví dụ xuyên suốt: cấp quyền trái phép và xuất dữ liệu

Giả sử 03:15 UTC, hệ thống báo một service-support account bất ngờ sử dụng role admin và một export job được chạy trên tenant_042. Nhóm điều tra cần xác định mạch sự kiện và phạm vi.

### 12.1. Dữ liệu ban đầu

| ID | Sự kiện quan sát | Mốc xảy ra UTC | Ghi chú |
|---|---|---|---|
| E01 | auth.session.created cho support_09 | 03:02:10 | Auth method M; session S9 |
| E02 | delegation.grant.used | 03:04:01 | Grant DG71, on_behalf_of customer_31 |
| E03 | access.role.grant.requested | 03:05:12 | Actor support_09, subject user_52, command C55 |
| E04 | authz.decision.allowed | 03:05:13 | Policy P7, scope tenant_042 |
| E05 | access.role.granted | 03:05:14 | Resource binding RB81, entity_version 9 |
| E06 | data.export.requested | 03:07:26 | Actor user_52, command EX12 |
| E07 | data.export.completed | 03:09:48 | Executor export-worker; object O991 |
| E08 | object.downloaded | 03:11:09 | Credential/session reference khác E06 |
| E09 | access.role.revoked | 03:18:00 | Security operator rollback quyền |

Dữ liệu trên là **mẫu bài tập**, không chứng minh một sự cố có thật.

### 12.2. Câu hỏi phải làm rõ

**Ai cấp quyền?** E03 cho thấy initiator support_09 theo source. E05 chứng minh service đã commit thay đổi. Cần xác minh principal gắn session S9 bằng IdP; xác minh DG71 có cho phép cấp role admin hay chỉ đọc tài khoản. Nếu DG71 chỉ cho đọc, E04 là dấu hiệu sai chính sách hoặc sai cách thực thi, dù audit ghi allowed.

**Quyền nào có hiệu lực?** So sánh policy P7 tại thời điểm E04, điều kiện role grant, phạm vi tenant_042 và binding version 9. Một tên role trong event không đủ nếu định nghĩa role thay đổi theo thời gian; cần policy snapshot hoặc phiên bản cấu hình có thể truy xuất.

**Ai export?** E06 gắn actor user_52, nhưng cần xác thực session/token thực hiện và xem có liên quan E05. E07 cho biết worker hoàn tất tạo object; E08 có credential/session reference khác nên phải điều tra người nhận và cơ chế chia sẻ. Không suy E08 do user_52 thực hiện chỉ vì object được tạo từ yêu cầu E06.

**Dữ liệu nào chịu tác động?** Kiểm tra export manifest/object metadata, số lượng và sensitivity class. Nếu hệ thống không ghi record-level IDs vì lý do riêng tư, có thể dùng dataset version, query template, authorized job spec và thống kê tối thiểu. Nếu thiếu, ghi độ bất định về phạm vi.

**Khi nào sự cố kết thúc?** E09 xác nhận thu quyền ở một nguồn; cần kiểm tra cache invalidation, session/token của user_52 và signed download URLs đã phát hành. Thu hồi role không tự động xóa bản export hoặc link còn hiệu lực.

### 12.3. Giả thuyết cạnh tranh

- H1: support_09 bị chiếm session và dùng quyền vượt scope.
- H2: permission model có lỗi, cho phép support_09 cấp quyền mà không cần grant phù hợp.
- H3: một quy trình đã được phê duyệt nhưng audit thiếu approval/ref hoặc user_52 thực thi export hợp lệ.
- H4: event E03/E05 có dữ liệu giả do producer bị chiếm quyền, thực tế binding không đổi.
- H5: E06–E08 thuộc luồng khác chỉ cùng tenant và gần thời gian, không có liên hệ nhân quả.

Đối chiếu session S9, grant DG71, policy P7, transaction RB81, session của user_52, object O991 và network/object access logs để loại trừ hoặc củng cố từng giả thuyết.

### 12.4. Timeline được xây lại

~~~mermaid
sequenceDiagram
    participant S as support_09
    participant API as Admin API
    participant DB as Role DB
    participant U as user_52
    participant EX as Export worker
    participant OS as Object storage
    S->>API: C55 grant role
    API->>API: AuthZ với policy P7
    API->>DB: Commit RB81 version 9 + audit outbox
    U->>API: EX12 export request
    API->>EX: Queue EX12
    EX->>OS: Tạo object O991
    OS-->>API: Export completed
    Note over OS: Có sự kiện download cần kiểm tra credential
    API->>DB: Security revoke RB81 version 10
~~~

Sơ đồ này là **một giả thuyết làm việc được xây từ các event**. Chỉ giữ các mũi tên đã có bằng chứng; nếu không chứng minh được user_52 sử dụng role vừa cấp, cần ghi quan hệ gần thời gian thay vì khẳng định nhân quả.

### 12.5. Kết luận mẫu theo chứng cứ

> Đã xác minh rằng RB81 được tạo bởi transaction có command C55 và quyền tồn tại trong một khoảng thời gian trước khi bị thu hồi. Audit gắn yêu cầu với principal support_09, nhưng cần xác minh tính hợp lệ của delegation DG71 và tính toàn vẹn của nguồn audit. Export EX12 đã tạo object O991; log object storage cho thấy có một lần download liên quan O991, nhưng danh tính người nhận và việc chia sẻ tiếp chưa được xác định. Nhóm ứng cứu đã khóa quyền, thu hồi các URL/credential liên quan và bắt đầu đối soát phạm vi dữ liệu.

Kết luận mẫu này tránh nhầm lẫn giữa danh tính đã xác thực, người thật, trạng thái nghiệp vụ và phạm vi rò rỉ.

## 13. Điều tra dấu vết thiếu hoặc bị thao túng

Một trail nhìn có vẻ liên tục không bảo đảm đầy đủ. Kẻ tấn công có thể chặn event ngay tại producer, hoặc collector mất event trong khi storage giữ nguyên mọi record nhận được.

### 13.1. Kiểm tra integrity

1. Xác minh source identity và permission của từng producer.
2. Kiểm tra schema signature/định dạng event, event ID và source release version.
3. Kiểm tra checksum/chữ ký/hash chain hoặc Merkle proof nếu nền tảng hỗ trợ, đối chiếu anchor được bảo vệ độc lập.
4. Kiểm tra thay đổi policy, retention, storage IAM, key và ingestion configuration trong khoảng sự cố.
5. Đối chiếu transaction log, outbox, DB state, control-plane audit và audit store theo cùng khoảng thời gian.
6. Kiểm tra sequence gap, heartbeat mất, outbox lag, queue dead-letter, retry và sự kiện đến muộn.

**Hash chain không phát hiện sự kiện chưa bao giờ được đưa vào chuỗi.** Completeness phải được kiểm tra bằng nguồn có thẩm quyền và các bất biến liên hệ, chẳng hạn “mỗi sensitive mutation đã commit phải có một audit event committed hợp lệ sau thời hạn ingest cho phép”.

### 13.2. Chỉ báo có thể bị mất event

| Hiện tượng | Giả thuyết có thể | Kiểm tra |
|---|---|---|
| Binding version tăng nhưng không có event | Producer bỏ ghi; collector mất; audit chưa ingest | DB change stream, outbox, lag, status |
| Sequence của producer nhảy số | Event drop hoặc numbering không liên tục có chủ đích | Semantics sequence và queue metrics |
| Không có event trong lúc deployment mới | Instrumentation lỗi hoặc cấu hình tắt audit | Release diff, health, traffic độc lập |
| Tất cả event bị cùng timestamp | Clock/source bug hoặc synthetic replay | Producer version, ingest time, trace |
| Có nhiều event cùng event_id | Retry ingest/dedup lỗi | Outbox IDs, consumer checkpoints |
| Event gắn principal không tồn tại | ID mapping lỗi, actor spoofing, đã xóa user | IdP snapshot, directory history |
| Log bị cắt đột ngột trước cleanup | Retention hoặc xóa có chủ đích | Audit admin changes, object versions, legal hold |

Từng tín hiệu là **chỉ báo cần điều tra**, không tự động là bằng chứng tấn công.

### 13.3. Tránh phá hủy bằng chứng khi khắc phục

Khi phải xoay khóa, rollback release hoặc thu hồi tài khoản, chụp trạng thái cần thiết, lưu event và ghi lại chính hành động ứng cứu. Không trì hoãn biện pháp bảo vệ khẩn cấp nếu việc trì hoãn làm tăng rủi ro; thay vào đó dùng quy trình vừa khoanh vùng vừa bảo toàn chứng cứ theo ưu tiên sự cố.

## 14. Quyền truy cập bằng chứng và quyền riêng tư

Điều tra có thể đòi hỏi dữ liệu rất nhạy cảm. Người điều tra không vì mục đích bảo mật mà tự động có quyền truy xuất mọi tenant, tài khoản và trường dữ liệu.

### 14.1. Đặc quyền tối thiểu cho investigation

- Phân vai người duyệt phạm vi, người trích xuất, người phân tích, người quản lý kho chứng cứ và người rà soát độc lập.
- Cấp quyền theo case ID, tenant, event type, khoảng thời gian và sensitivity class; quyền có thời hạn.
- Áp dụng policy tại backend/query layer; không chỉ lọc ở UI.
- Audit các lần truy vấn, export bằng chứng, mở rộng phạm vi và sử dụng break-glass.
- Tách tài khoản tra cứu audit khỏi quyền thay đổi sản xuất hoặc xóa audit.

Nếu một incident liên quan nhiều tenant, việc mở rộng scope phải theo quy trình rõ ràng với căn cứ và owner.

### 14.2. Giảm dữ liệu và redaction

Ưu tiên ID ổn định và metadata; không đưa password, token, secret, raw session cookie, full request body hoặc nội dung tài liệu nhạy cảm vào bản phân tích khi không cần. Dùng opaque reference, classification label, số lượng bản ghi và kết quả truy vấn aggregate nếu đủ trả lời câu hỏi.

Khi phải chia sẻ báo cáo ngoài nhóm xử lý, tạo phiên bản đã redaction, kiểm soát danh tính người nhận và bảo toàn bản gốc. Redaction phải được ghi nhận như một phép biến đổi, để người rà soát biết trường nào không được hiển thị.

### 14.3. Retention và legal hold

Thời hạn lưu phụ thuộc nghĩa vụ thực tế và mức rủi ro; không có một con số chung cho mọi tổ chức. Cần xác định ai được đặt/giải tỏa legal hold, dữ liệu nào được giữ, khi nào hết hạn và cách xóa/khử nhận dạng sau khi nghĩa vụ kết thúc. Không mặc định “điều tra” cho phép giữ dữ liệu vô thời hạn.

Bản sao bằng chứng và export từ hệ thống audit cũng phải chịu chính sách lưu trữ, truy cập và xóa tương ứng.

## 15. Những loại điều tra thường gặp và đường pivot

### 15.1. Nghi ngờ account takeover

Bắt đầu từ session/credential, nối login succeeded/failed, MFA change, token mint/refresh/revocation, privilege elevation, thiết bị và endpoint truy cập. Kiểm tra credential có bị sử dụng đồng thời từ nhiều ngữ cảnh, nhưng không suy ra người thật chỉ từ IP.

**Kết quả cần:** session nào được xác minh, hành động nào thực hiện từ session đó, tài nguyên nào bị ảnh hưởng, token nào còn hiệu lực sau khi chặn.

### 15.2. Thay đổi quyền hoặc policy ngoài quy trình

Pivot từ resource version và transaction, tới actor, principal, approval, delegation, policy version, deployment/control plane. Kiểm tra mọi lần sử dụng quyền trong khoảng quyền có hiệu lực và những cache/service có thể duy trì quyền lâu hơn.

**Kết quả cần:** thay đổi có thực, căn cứ cho phép, đường thay đổi, thời gian hiệu lực, tác dụng đã phát sinh.

### 15.3. Truy cập hoặc xuất dữ liệu nhạy cảm

Bắt đầu với export job/object ID; đối chiếu query template, dataset version, object access log, signed URL, service account, encryption/key event và retention. Phân biệt job được tạo, file được ghi, link được phát hành và dữ liệu thực sự được tải.

**Kết quả cần:** tập dữ liệu/phân loại nào, số record/byte ước lượng có căn cứ, ai được cấp quyền và có bằng chứng download hay không.

### 15.4. Thay đổi cấu hình hoặc triển khai dẫn đến bypass

Pivot từ release/config/policy digest, người hoặc automation triển khai, phê duyệt, thời gian rollout, các request được xử lý dưới policy mới, bản rollback và trạng thái security baseline. Nếu artifact cũ chứa lỗ hổng, không quay về chỉ để thử tái hiện mà không có môi trường cô lập.

**Kết quả cần:** cấu hình nào có hiệu lực lúc sự cố, actor triển khai, đường bypass, khoảng thời gian và phạm vi endpoint bị ảnh hưởng.

### 15.5. Giao dịch bị lặp hoặc sai tài chính

Pivot theo business command/idempotency key, transaction ID, ledger, provider reference, retry, queue và compensation. Các event HTTP 200 không chứng minh giao dịch ở đối tác thành công hay thất bại.

**Kết quả cần:** hiệu ứng nghiệp vụ thực sự đã xảy ra bao nhiêu lần, phần nào đã được bù trừ và nguồn độc lập nào xác nhận.

## 16. Các sai lầm suy luận phổ biến

| Sai lầm | Vì sao sai | Cách cải thiện |
|---|---|---|
| “Có actor_id nên biết ai là người thực hiện” | Principal có thể bị chiếm quyền hoặc do client khai | Kiểm tra xác thực, session, nguồn actor và giới hạn kết luận |
| “HTTP 200 nghĩa là thay đổi đã commit” | Response có thể trả trước job hoặc side effect | Tra transaction/outcome và trạng thái nguồn |
| “Không thấy download thì không có rò rỉ” | Audit coverage có thể thiếu, link chia sẻ có thể ngoài phạm vi | Kiểm tra coverage, object access, nguồn độc lập |
| “Timestamp cho thứ tự tuyệt đối” | Clock skew và async delivery | Causation, transaction version, occurred/ingested time |
| “Hai event gần nhau nên liên quan” | Trùng thời gian không tạo quan hệ nhân quả | Command/session/resource link và kiểm chứng |
| “Hash chain đúng nên không thiếu log” | Event có thể không vào chain | Reconciliation và completeness monitoring |
| “Event duplicate là hai hành động” | At-least-once delivery, retry | Stable event ID, unique tx/version |
| “Current state đủ để biết lịch sử” | Quyền có thể cấp rồi thu hồi | Audit history và snapshot/version |
| “Một dashboard là nguồn độc lập” | Có thể đọc cùng datastore | Truy vấn nguồn khác trust boundary |
| “Tất cả event allow đều hợp pháp” | Policy có thể sai hoặc scope bị lạm dụng | Kiểm tra policy version, approval và business rule |
| “Khắc phục sự cố xong là hoàn tất điều tra” | Có thể còn dữ liệu đã xuất, token hoặc tác dụng khác | Đối soát impact và kế hoạch xử lý tồn đọng |

### 16.1. Chú ý dữ liệu và sự kiện không đầy đủ

Một số log bị sampling để tiết kiệm chi phí hoặc retention ngắn hơn khoảng điều tra. Hãy ghi rõ loại log nào có sampling, sự kiện nào bắt buộc không sampling, độ trễ ingest, khoảng mất dữ liệu, số producer bị thiếu và khả năng tái dựng.

Sự vắng mặt của bằng chứng chỉ có ý nghĩa phản bác khi **nguồn đáng ra phải ghi sự kiện**, pipeline được chứng minh hoạt động và dữ liệu còn nằm trong phạm vi lưu giữ. Nếu không, phải viết “chưa tìm thấy bằng chứng” thay vì “không xảy ra”.

## 17. Biến kết quả điều tra thành phát hiện và cảnh báo

Audit trail không chỉ phục vụ xem lại quá khứ. Sau điều tra, có thể xây correlation rule và phát hiện bất thường dựa trên dấu hiệu đã kiểm chứng.

Ví dụ:

- Một actor vừa nâng quyền, sau đó khởi tạo export nhạy cảm trong khoảng thời gian ngắn.
- Có grant role admin ngoài lịch thay đổi và không có approval_ref hợp lệ.
- Workload đột ngột phát event type chưa được phép hoặc không còn gửi heartbeat.
- Thay đổi retention, audit config hoặc access policy gần thời điểm thiếu event.
- Một secret được truy cập rồi workload bắt đầu gọi endpoint ngoài pattern thông thường.
- Số mutation nhạy cảm đã commit lớn hơn số audit committed sau khi tính ingestion lag.

Các quy tắc này cần baseline theo dịch vụ, tenant, giờ hoạt động, lịch triển khai và hành vi hợp lệ. Alert là **tín hiệu điều tra**, không phải phán quyết; phải thử false positive, false negative và độ ổn định khi schema thay đổi.

### 17.1. Từ giả thuyết sang detection logic

Một detection tốt chỉ rõ dữ kiện bắt buộc, thứ tự/quan hệ, giới hạn thời gian, đối tượng, mức rủi ro và ngoại lệ hợp lệ. Ví dụ:

~~~text
when role_grant.committed is observed:
    link actor, subject, tenant, tx and policy_version

    if role is high_privilege:
        require valid approval evidence within defined scope
        check prior actor session and delegation state

    if related export completes within bounded window:
        enrich with export object metadata and download access
        raise investigation alert with evidence references

    never conclude data exfiltration from alert alone
~~~

Nên dùng event ID/command ID để tránh phát cảnh báo trùng do at-least-once ingestion. Cần kiểm thử với dữ liệu thiếu, event đến muộn và thời gian hệ thống lệch.

## 18. Báo cáo điều tra rõ ràng và có thể kiểm chứng

Một báo cáo cần phục vụ cả người vận hành và người ra quyết định mà không trình bày quá mức chắc chắn.

### 18.1. Cấu trúc báo cáo khuyến nghị

1. **Mô tả sự cố:** điều gì bị nghi ngờ, vì sao điều tra và khoảng thời gian.
2. **Phạm vi:** dịch vụ, tenant, tài nguyên, nguồn dữ liệu được phép thu và những phần ngoài phạm vi.
3. **Bằng chứng chính:** event/transaction ID, snapshot, nguồn, thời điểm thu, kiểm tra integrity, truy vấn tham chiếu.
4. **Timeline:** các mốc đã kiểm chứng, mức bất định về thứ tự và độ trễ.
5. **Kết quả:** thay đổi đã commit, hành động có ảnh hưởng, actor/principal và executor tương ứng.
6. **Giả thuyết:** giả thuyết được củng cố/bác bỏ, các điểm còn nghi vấn.
7. **Tác động:** đối tượng chắc chắn/có khả năng bị ảnh hưởng, dữ liệu hoặc quyền còn hiệu lực.
8. **Biện pháp:** đã khoanh vùng, thu hồi, khôi phục gì; kết quả xác minh sau khắc phục.
9. **Giới hạn:** nguồn không có, retention, clock skew, sự kiện thiếu hoặc không thể kiểm chứng.
10. **Hành động tiếp theo:** owner, thời hạn, kiểm thử/phòng ngừa và tiêu chí hoàn tất.

### 18.2. Phân biệt kết luận theo chất lượng bằng chứng

Nên sử dụng các động từ chính xác:

- **“Đã xác nhận”** khi có transaction/source đủ tin cậy và phép đối chiếu độc lập.
- **“Audit ghi nhận”** khi đây chỉ là thông tin từ producer hoặc kho.
- **“Phù hợp với giả thuyết”** khi chuỗi dấu vết ủng hộ nhưng thiếu mắt xích.
- **“Không xác định được”** khi bằng chứng thiếu hoặc bị mâu thuẫn.
- **“Không tìm thấy trong nguồn đã truy vấn”** thay vì khẳng định sự kiện không từng xảy ra.

Không đưa raw token, dữ liệu nhạy cảm hoặc danh tính ngoài phạm vi cần biết vào báo cáo rộng rãi.

### 18.3. Ví dụ đoạn báo cáo

> Trong khoảng 03:05–03:18 UTC, role binding RB81 của tenant_042 chuyển từ version 8 lên 9 rồi bị thu hồi. Transaction từ DB xác nhận giai đoạn role có hiệu lực; các audit event liên quan gắn lệnh với principal support_09 và command C55. Export job EX12 tạo object O991 sau lần grant, nhưng chưa có bằng chứng đủ để khẳng định export sử dụng chính quyền mới. Có một sự kiện tải xuống object O991; danh tính người nhận vẫn đang đối chiếu với nguồn access logs. Session bị nghi ngờ đã được thu hồi và việc cấp quyền nhạy cảm tiếp theo đã được giới hạn theo quy trình ứng cứu. Audit evidence đã được chụp và kiểm tra checksum tại thời điểm thu thập.

Báo cáo này tách rõ timeline, chứng cứ, quan hệ nhân quả chưa xác nhận và trạng thái khắc phục.

## 19. Đo khả năng điều tra bằng chỉ số

Khả năng điều tra có thể được đo và cải thiện tương tự tính sẵn sàng hoặc bảo mật khác.

| Chỉ số | Cách hiểu | Thận trọng |
|---|---|---|
| Audit coverage | Tỷ lệ sensitive mutation có audit đúng semantics | Cần đối chiếu nguồn transaction, không chỉ đếm event |
| Actor completeness | Tỷ lệ sự kiện bắt buộc có principal/initiator tin cậy | actor=unknown không được tự tính đạt |
| Correlation completeness | Tỷ lệ event có command/resource/causation link đủ để nối | Trace ID đơn lẻ có thể không đủ |
| Ingestion lag | Độ trễ từ commit đến event truy vấn được | Phân biệt clock skew và queue delay |
| Integrity verification | Tỷ lệ evidence/export được kiểm tra nguồn và toàn vẹn | Hash chỉ bảo vệ bản đã ghi |
| Investigation lead time | Thời gian từ cảnh báo tới xác định actor/resource/impact | Nên đo với kịch bản rõ |
| Evidence gap rate | Số mutation có event thiếu sau hạn ingest | Phân loại gap hợp lệ, lỗi instrumentation và tampering |
| Cross-tenant denial | Kiểm thử quyền điều tra trái scope bị từ chối | Không được lộ dữ liệu qua metadata |
| Reproducibility | Người khác chạy lại truy vấn trên snapshot thu được | Ghi version/schema/scope/parameters |

Mỗi chỉ số cần mục tiêu và phương pháp đo phù hợp đặc điểm dịch vụ. Không nên tuyên bố 100% tính đầy đủ chỉ vì audit collector không báo lỗi.

### 19.1. Game day cho audit investigation

Trong môi trường thử nghiệm, mô phỏng chuỗi: user đổi quyền → worker phát event trễ → quyền được sử dụng → export job tạo object → một audit event bị drop → thu hồi quyền. Yêu cầu nhóm điều tra:

- Dựng được timeline và chỉ rõ nguồn nào xác nhận mỗi mốc.
- Phân biệt actor với executor, user bị tác động và người tải file.
- Tìm được event gap qua reconciliation.
- Chặn truy cập audit sai tenant/role.
- Lưu bằng chứng và tái chạy phép phân tích trên snapshot.
- Đưa ra kết luận với giới hạn rõ ràng.

Các lỗi phát hiện trong drill phải được ghi thành yêu cầu sửa kiến trúc: bổ sung event schema, provenance, chính sách bảo vệ storage, correlation IDs hoặc đường đo thiếu event.

## 20. Checklist dùng khi điều tra thực tế

### 20.1. Tiếp nhận và bảo toàn

- [ ] Tạo incident ID, owner, severity và nguồn alert.
- [ ] Xác định tenant/service/time window ban đầu; dùng UTC và ghi uncertainty.
- [ ] Khoanh vùng tác động đang diễn ra theo quy trình ứng cứu.
- [ ] Giữ bằng chứng dễ mất và snapshot cấu hình/permission/transaction cần thiết.
- [ ] Trích xuất bằng quyền được phê duyệt, ghi truy vấn, người thực hiện và checksum.
- [ ] Phân loại dữ liệu nhạy cảm, kiểm soát truy cập evidence và legal hold nếu áp dụng.

### 20.2. Tái dựng và kiểm chứng

- [ ] Xác định rõ semantics của event type và outcome.
- [ ] Kiểm chứng source identity, actor và ranh giới trust của từng producer.
- [ ] Tách initiator, authenticated principal, executor, subject và delegation.
- [ ] Nối event theo command/request/resource/transaction IDs.
- [ ] Phân biệt occurred_at, ingested_at, entity version và quan hệ nhân quả.
- [ ] Đối chiếu audit với nguồn DB, IdP, control plane hoặc object/partner độc lập.
- [ ] Kiểm tra duplicate, missing event, ingestion lag và dấu hiệu sửa audit.
- [ ] Ước lượng phạm vi tác động với bằng chứng và độ bất định.

### 20.3. Kết thúc và phòng ngừa

- [ ] Phân biệt các phát hiện đã xác minh, có khả năng và chưa xác định.
- [ ] Xác minh thu hồi quyền/phiên và tác dụng còn lại sau khoanh vùng.
- [ ] Báo cáo không chứa secret hoặc dữ liệu vượt quyền xem.
- [ ] Có owner và tiêu chí xử lý cho phần ảnh hưởng chưa khắc phục.
- [ ] Truy vấn, snapshot, phép biến đổi và chain of custody đủ tái lập.
- [ ] Cập nhật audit catalog, alert, kiểm thử và kiến trúc để khắc phục khoảng trống đã thấy.

## 21. Bài tập thực hành

### Bài tập A — Timeline sai vì event đến muộn

Một event role.granted có occurred_at 09:00, ingested_at 09:07; event export.completed có occurred_at 09:02, ingested_at 09:03. Dashboard sắp xếp theo thời điểm ingest và kết luận export xảy ra trước khi được cấp quyền.

**Yêu cầu:** chỉ ra sai sót, nguồn cần kiểm tra và cách viết kết luận đúng.

**Hướng giải:** timestamp ingest phản ánh lúc collector nhận dữ liệu, không phải thứ tự hành động. Đối chiếu transaction version/commit và quyền hiệu lực tại lúc export được authorization. Nếu không có đủ nguồn xác định thứ tự, báo cáo khoảng thời gian và mức bất định.

### Bài tập B — Event bị bỏ trước hash chain

DB transaction cho thấy 15 lần đổi permission, audit store có 14 event với hash chain hợp lệ và không có lỗi integrity.

**Yêu cầu:** làm sao phát hiện và xử lý mâu thuẫn?

**Hướng giải:** so khớp transaction/outbox theo ID/version, kiểm tra ingestion lag và retention, producer identity và queue; báo gap, giữ evidence và điều tra điểm drop. Hash chain chỉ xác nhận tính liên tục của những event đã tham gia, không chứng minh mọi mutation đều được ghi.

### Bài tập C — Quy nhầm actor

Audit của report.export.completed chỉ ghi actor=export-worker, trong khi request được tạo từ support agent thao tác thay khách hàng.

**Yêu cầu:** những trường nào phải có và cần xác minh ở đâu?

**Hướng giải:** ghi executor=export-worker, initiator=support agent đã xác thực, delegation grant/on-behalf-of, subject/resource, command_id, policy version và outcome; truyền ngữ cảnh qua queue với provenance đáng tin, không tin header hay payload do client tự khai.

### Bài tập D — Thiếu bằng chứng tải dữ liệu

Một export job hoàn tất và file object vẫn tồn tại, nhưng object access log đã hết retention. Incident team muốn công bố “không có dữ liệu rò rỉ”.

**Yêu cầu:** viết nhận định phù hợp.

**Hướng giải:** xác nhận file đã được tạo; không đủ bằng chứng để khẳng định đã tải hoặc chưa tải. Nêu nguồn mất, cửa sổ thiếu, cơ chế chia sẻ URL/credential và mức độ ảnh hưởng tiềm năng; đề xuất giữ access log dài hơn hoặc bổ sung audit tại nơi cấp quyền tải.

### Bài tập E — Điều tra vượt phạm vi tenant

Investigator có quyền tenant A chạy truy vấn audit với tenant_id=B bằng cách thay tham số trên API; backend dùng DB account toàn quyền.

**Yêu cầu:** chỉ ra ranh giới tin cậy bị vi phạm và biện pháp.

**Hướng giải:** không tin tenant_id từ client, áp dụng authorization trên principal/case/tenant tại backend và có thể row/field-level controls tại kho; giới hạn credential của query service, audit truy cập và test cross-tenant.

### Bài tập F — Khắc phục đã thu hồi role nhưng URL còn sống

Role trái phép bị thu hồi lúc 11:00, nhưng signed URL xuất dữ liệu có hiệu lực đến 12:00.

**Yêu cầu:** xác định vì sao role.revoke không đủ và cần kiểm tra gì.

**Hướng giải:** quyền truy cập đã được chuyển thành capability độc lập (signed URL). Cần thu hồi/invalidating URL hoặc object/key theo khả năng nền tảng, kiểm tra access log sau revoke, xác minh đối tượng đã nhận URL và ghi lại tác động còn lại.

## 22. Kết luận

Dùng audit trail để điều tra hiệu quả đòi hỏi nhiều hơn việc tìm một dòng log chứa user ID. Cần xác định câu hỏi, bảo toàn chứng cứ, hiểu ngữ nghĩa từng event, nối chuỗi hành động bằng ID đáng tin, kiểm tra thời gian và quan hệ nhân quả, rồi đối chiếu kết quả với trạng thái nguồn độc lập.

Trong thiết kế hệ thống an toàn, **accountability** chỉ vững khi các ranh giới tin cậy được giữ rõ, actor đến từ ngữ cảnh xác thực có kiểm chứng, audit pipeline có khả năng phát hiện mất/sửa sự kiện, quyền điều tra được giới hạn và thông tin nhạy cảm được bảo vệ. Kết quả điều tra đáng tin cậy là kết quả trình bày **cả những điều đã chứng minh được lẫn những điều chưa thể kết luận**, đủ rõ để người khác tái lập và đủ thực tế để cải thiện kiến trúc trước sự cố tiếp theo.
