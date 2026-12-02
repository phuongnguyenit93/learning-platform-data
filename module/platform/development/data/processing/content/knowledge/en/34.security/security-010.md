# Kiểm soát quyền chạy lại, sửa quy tắc và công bố kết quả

> **Chương: Bảo mật — module `DATA_PROCESSING`.** Pipeline xử lý dữ liệu có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, sau đó ghi kết quả cho báo cáo hoặc hệ thống khác sử dụng. Khi được phép **chạy lại dữ liệu (replay/backfill)**, **thay đổi quy tắc xử lý** hoặc **công bố kết quả**, người vận hành có khả năng làm thay đổi dữ liệu nghiệp vụ trên phạm vi lớn. Vì vậy, cần kiểm soát ai được thực hiện, thực hiện trên dữ liệu nào, theo phiên bản quy tắc nào, bằng những điều kiện phê duyệt nào và có thể truy vết/khôi phục ra sao. Bài áp dụng cho batch, streaming và xử lý phân tán, đồng thời liên hệ với state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng tính đúng đắn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ba quyền nhạy cảm: **khởi chạy lại**, **soạn/sửa quy tắc**, **công bố/đổi phiên bản kết quả đang phục vụ**.
2. Áp dụng nguyên tắc **ít quyền nhất (least privilege)**, phân tách nhiệm vụ (*separation of duties*) và từ chối mặc định khi thiết kế quyền của người dùng, dịch vụ và worker.
3. Thiết kế luồng phê duyệt có ràng buộc đối với **phạm vi dữ liệu, phiên bản quy tắc, mốc nguồn, candidate kết quả và thời hạn**.
4. Kiểm soát tính bất biến, khả năng tái hiện và tính toàn vẹn của cấu hình, output, checkpoint, lịch sử thay đổi và nhật ký kiểm toán.
5. Viết phép kiểm tra quyền ở backend và kiểm thử các trường hợp vượt quyền, chạy lại nhầm tenant, phát lại yêu cầu hoặc thay đổi dữ liệu sau khi phê duyệt.

## 2. Tình huống xuyên suốt: sửa cách tính doanh thu

Một pipeline đọc sự kiện đơn hàng, chuẩn hóa `customerId`, lọc trạng thái `PAID`, join dữ liệu khách hàng rồi tổng hợp doanh thu theo ngày. Một lỗi nghiệp vụ được phát hiện: một số đơn `REFUNDED` trước đây bị tính như đơn đã thanh toán. Nhóm dữ liệu muốn sửa quy tắc, chạy lại 90 ngày và đưa báo cáo mới vào sử dụng.

Các câu hỏi về **bảo mật và tính toàn vẹn** xuất hiện ngay cả khi code Java tính toán đúng:

- Người có quyền chạy job hằng ngày có được phép xử lý lại 90 ngày và ghi đè bảng báo cáo hiện hành không?
- Người sửa predicate `status == PAID` có được tự phê duyệt và công bố kết quả do chính mình tạo không?
- Một yêu cầu phê duyệt cho khách hàng/tenant A có thể bị dùng lại để chạy dữ liệu của tenant B không?
- Quy tắc đã duyệt có bị sửa giữa lúc tạo candidate và lúc publish không?
- Nếu job chết giữa chừng hoặc publish lỗi, người đọc có nhìn thấy một nửa dữ liệu cũ và một nửa mới không?
- Nếu kết quả được công bố nhưng sai, có thể xác định ai làm gì, dùng input và rule nào, rồi quay lại phiên bản trước không?

Vấn đề có thể do thao tác nhầm, cấu hình yếu hoặc hành vi cố ý. Kiểm soát quyền cần thực thi ở **dịch vụ điều phối, kho cấu hình, nơi lưu state và nơi ghi kết quả**, không chỉ ở nút bấm trên giao diện.

## 3. Xác định tài sản, hành động và ranh giới tin cậy

| Tài sản cần bảo vệ | Ví dụ trong `DATA_PROCESSING` | Rủi ro nếu thiếu kiểm soát |
| --- | --- | --- |
| Dữ liệu nguồn | Sự kiện, CDC log, file batch, snapshot, offset | Chạy sai phạm vi, đọc dữ liệu ngoài tenant, dữ liệu bị sửa/xóa |
| Quy tắc xử lý | Normalize, filter, mapping, join, window, aggregation, schema | Lén thay quy tắc để làm lệch báo cáo hoặc lộ dữ liệu |
| Trạng thái và checkpoint | Tổng theo khóa, cửa sổ, dedup ID, vị trí nguồn | Replay gây mất/trùng dữ liệu, khôi phục sai phiên bản |
| Job và cấu hình chạy | Khoảng thời gian backfill, batch size, concurrency, sink | Chiếm tài nguyên, quá tải, ghi nhầm nơi đích |
| Candidate kết quả | Bảng tạm, file/object theo version, manifest | Bị thay thế giữa kiểm thử và công bố |
| Con trỏ phiên bản công bố | `active_version`, view hoặc manifest pointer | Người đọc thấy dữ liệu chưa kiểm chứng hoặc pha trộn nhiều phiên bản |
| Nhật ký kiểm toán | Ai yêu cầu, ai phê duyệt, phiên bản và checksum nào | Không thể quy trách nhiệm hoặc xác minh sự kiện |
| Bí mật hệ thống | Credentials đọc nguồn, ghi sink, khóa ký | Escalation từ worker sang quyền quản trị toàn hệ thống |

Một quyết định cấp quyền nên xét đủ năm yếu tố:

| Thành phần | Câu hỏi |
| --- | --- |
| **Subject** | Ai đang gọi? Identity đã xác thực, tài khoản cá nhân hay service account, roles/scopes nào? |
| **Action** | Yêu cầu `RERUN`, tạo bản nháp rule, duyệt rule hay `PUBLISH`? |
| **Resource** | Tenant/dataset nào, môi trường thử nghiệm hay production, đích output nào? |
| **Context** | Input cut, rule version, operation digest, thời hạn, change ticket, trạng thái candidate, approval nào? |
| **Policy** | Quy tắc nào cho phép/không cho phép thao tác này ở thời điểm ra quyết định? |

Kết quả mặc định là **DENY** nếu thiếu dữ liệu hoặc không đủ quyền. `ADMIN` không nên là lối tắt tùy tiện để vượt quy trình phê duyệt; quy trình khẩn cấp phải có phân quyền riêng, thời hạn ngắn và kiểm toán độc lập.

## 4. Thiết kế quyền theo vai trò và điều kiện

### 4.1. Ma trận trách nhiệm minh họa

| Vai trò | Đề xuất replay | Soạn rule nháp | Duyệt thay đổi | Publish kết quả |
| --- | --- | --- | --- | --- |
| Người xem dữ liệu (*viewer*) | Không | Không | Không | Không |
| Người vận hành (*operator*) | Có, trong phạm vi được giao | Không | Không | Không |
| Tác giả quy tắc (*rule author*) | Có thể đề nghị | Có | Không tự duyệt bản mình viết | Không mặc định |
| Người kiểm duyệt độc lập (*reviewer*) | Xét duyệt theo trách nhiệm | Chỉ nếu được giao riêng | Có, nếu độc lập với tác giả | Không mặc định |
| Người phát hành (*release manager*) | Không mặc định | Không mặc định | Không tự duyệt việc mình phát hành | Có sau đủ cổng kiểm soát |
| Service account của worker | Chỉ thực thi job được cấp token theo phạm vi | Không | Không | Chỉ ghi candidate ở sink được chỉ định |

Ma trận là **ví dụ tổ chức quyền**, không phải quy định cố định cho mọi công ty. Đơn vị nhỏ có thể gộp một số vai trò nhưng phải đánh giá nguy cơ tự phê duyệt, khả năng giám sát và quy trình ngoại lệ. Một người có nhiều role cũng không mặc nhiên được tự duyệt chính thay đổi của mình.

### 4.2. RBAC + ABAC: một role chưa đủ

**RBAC** quyết định nhóm hành động một vai trò có thể thực hiện. **ABAC** kiểm tra các thuộc tính của yêu cầu như `tenantId`, `datasetId`, `environment`, phạm vi ngày, độ nhạy dữ liệu, số bản ghi tối đa, trạng thái ứng viên và thời hạn approval. Ví dụ:

```text
ALLOW RERUN khi:
  actor có vai trò OPERATOR trên dataset tương ứng
  AND actor.tenant == job.tenant
  AND input_cut được chốt và lưu bền vững
  AND môi trường nằm trong quyền của actor
  AND (non-production hoặc approval hợp lệ cho chính phạm vi/job này)

ALLOW PUBLISH khi:
  actor có vai trò PUBLISHER trên dataset tương ứng
  AND candidate đã qua kiểm thử và đối soát
  AND candidate/rule/input không thay đổi sau lần duyệt
  AND approver là người hợp lệ, độc lập với tác giả và người publish
  AND approval chưa hết hạn/chưa thu hồi
```

Kiểm tra quyền phải được áp dụng **trước khi đưa lệnh vào hàng đợi** và **tại điểm thực thi thao tác nhạy cảm**. Việc đã qua kiểm tra khi tạo job không có nghĩa token vẫn hợp lệ khi job bắt đầu chạy nhiều giờ sau đó. Backend không được tin `role`, `tenantId`, `checksPassed` hoặc `approved=true` do client tùy ý gửi lên; các giá trị này phải lấy từ identity/authorization service và hệ thống lưu trạng thái đáng tin cậy.

### 4.3. Quyền của worker và máy xử lý

Orchestrator có thể đọc chính sách và tạo job, nhưng worker chỉ cần quyền tối thiểu: đọc đúng dataset/mốc nguồn, đọc rule version đã chốt, ghi vào vùng **candidate** của đúng job và ghi checkpoint ở namespace tương ứng. Worker không cần token cho phép sửa rule gốc, duyệt bản phát hành hay đổi `active_version`. Với pipeline nhiều tenant, namespace, encryption key, đường dẫn/object prefix, bảng và quyền DB phải ràng buộc tenant ở phía hệ thống lưu trữ, ngoài việc so sánh tenant trong code.

Định danh service account theo workload, cấp credential ngắn hạn khi khả thi, có cơ chế thu hồi và xoay vòng. Không dùng chung một tài khoản quản trị DB cho cả bước đọc nguồn, chạy transform và phát hành. Không ghi bí mật hoặc token vào log lỗi, checkpoint hay file output.

## 5. Kiểm soát quyền chạy lại (replay/backfill)

### 5.1. Xác định rõ yêu cầu chạy lại

Một yêu cầu replay nên có tài liệu bất biến chứa tối thiểu:

```yaml
operationId: rerun-sales-2026-11-29-01
tenantId: tenant-a
datasetId: daily-revenue
environment: production
inputCut: snapshot-2026-11-29-00
eventTimeRange: "2026-09-01T00:00:00Z/2026-11-29T00:00:00Z"
ruleVersion: revenue-rules-v14
target: candidates/rerun-sales-2026-11-29-01
reason: "Recompute after REFUNDED filtering correction"
```

Đây là ví dụ **thông tin yêu cầu**, không chứa thông tin xác thực. Trong môi trường thực tế nên bổ sung approver, định mức CPU/bộ nhớ, timeout, mức dữ liệu được phép truy cập, số partition tối đa, chính sách retry và mốc rollback. Tập trường được ký/phê duyệt phải được canonicalize và tính digest nhất quán; **không** duyệt một JSON/YAML rời rạc rồi cho phép worker tự thay `inputCut`, `ruleVersion` hoặc `target`.

### 5.2. Các cổng trước khi cho replay

1. **Phạm vi:** actor được phép đọc dữ liệu trong `tenantId`, `datasetId`, thời gian và môi trường yêu cầu; hạn chế replay toàn bộ lịch sử nếu chỉ cần một phần.
2. **Mục đích và ticket:** nêu nguyên nhân, nguồn phát hiện sai lệch, output cần sửa và người chịu trách nhiệm nghiệp vụ.
3. **Bản chụp/offset:** cố định snapshot hoặc vector offset theo partition; giữ nguyên input và phiên bản rule trong suốt job.
4. **Kế hoạch tài nguyên:** ước lượng record count, CPU, heap/state, mạng, sink capacity, batch size; dùng quota, rate limit, backpressure và lịch chạy tránh ảnh hưởng production.
5. **Khu vực ghi:** replay tạo `candidate` mới theo operation ID; không tự ghi đè kết quả đang phục vụ.
6. **Phê duyệt:** đối với phạm vi nhạy cảm/production, ghi rõ người duyệt, digest yêu cầu, TTL, ràng buộc một lần hoặc chính sách sử dụng lại.
7. **Tính an toàn khi chạy lại:** cùng một operation ID phải có idempotency, trạng thái job và retry/resume rõ ràng.

Không chỉ chặn ở API `POST /rerun`; phải chặn cả đường chạy qua scheduler, CLI nội bộ và worker queue. Một job được gửi trực tiếp vào queue nhưng thiếu bản ghi phê duyệt hợp lệ cũng phải bị từ chối.

### 5.3. Replay, state và lỗi giữa chừng

Khi xử lý tăng dần, việc chọn checkpoint phải nhất quán với input cut và rule version. Ví dụ một state tổng hợp theo khách hàng của rule v13 **không mặc nhiên tương thích** với rule v14 sửa cách lọc `REFUNDED`. Có thể cần dựng state mới từ snapshot ban đầu, chạy lại từ mốc sớm hơn hoặc có migration được kiểm chứng. Replay từ offset cũ trên state đã chứa phần dữ liệu đó có thể đếm trùng; rewind offset sau khi đổi rule không tự động sửa state trước đó.

**Chạy lại có quyền hạn** và **chạy lại đúng dữ liệu** là hai điều kiện độc lập. Quyền điều phối không thay thế kiểm thử dedup, exactly-once trong ranh giới cụ thể, transaction của sink, watermark, chính sách late event hoặc đối soát output với phép tính lại toàn bộ.

## 6. Kiểm soát quyền sửa quy tắc xử lý

Quy tắc có thể là Java code, cấu hình YAML/JSON, biểu thức filter, định nghĩa join, schema transformation hoặc SQL. Mọi thay đổi có thể làm thay đổi dữ liệu nguồn được chọn, trường bị loại, đơn vị tính, định nghĩa khóa, window và cả dữ liệu xuất ra. Quy trình an toàn nên tách **soạn bản nháp** và **kích hoạt bản dùng thật**.

### 6.1. Quy trình thay đổi có phiên bản

```mermaid
flowchart LR
    A[Đề xuất change] --> B[Phiên bản rule mới, bất biến]
    B --> C[Review code/chính sách]
    C --> D[Test với fixture và dữ liệu đại diện]
    D --> E[Build/sign digest + ghi lineage]
    E --> F[Tạo candidate qua replay hoặc incremental]
    F --> G[Đối soát độc lập]
    G --> H[Phê duyệt phát hành]
    H --> I[Đổi active version có điều kiện]
```

Nên lưu rule như artifact **có version và checksum/digest**, kèm tác giả, change request, thời điểm và bộ test/approval liên quan. Một bản đã được duyệt cần không thể sửa âm thầm: sửa một byte phải tạo phiên bản/digest mới và quay lại bước kiểm thử/phê duyệt cần thiết. Tùy hạ tầng có thể dùng Git, CI, kho artifact bất biến và chữ ký số để bảo đảm nguồn gốc.

### 6.2. Điều kiện kiểm tra trước khi duyệt rule

| Nhóm kiểm tra | Câu hỏi thực tế |
| --- | --- |
| Hợp đồng dữ liệu | Quy tắc xử lý `null`, kiểu số, timezone, dữ liệu lỗi, schema mới/cũ thế nào? |
| Kết quả nghiệp vụ | Tổng hợp theo khóa, tỷ lệ filter, số dòng output, duplicate, join cardinality có thay đổi dự kiến không? |
| Bảo mật dữ liệu | Rule có thể truy cập trường nhạy cảm, chuyển dữ liệu ra sink khác hoặc bỏ chính sách che dữ liệu không? |
| Hiệu năng | Rule mới có tạo join bùng nổ, state/TTL tăng vô hạn, thiếu backpressure hay vượt quota không? |
| Phục hồi | Rule mới có tương thích checkpoint/state, migration, dedup ID và replay không? |
| Kiểm toán | Có liên kết rule digest, source cut, test run ID, approver và lý do thay đổi không? |

Với “quy tắc” là biểu thức được người dùng cấu hình, không chạy mã Java/SQL tùy ý trong worker có quyền đọc mọi dữ liệu. Dùng ngôn ngữ quy tắc có cú pháp giới hạn, allowlist trường/hàm, kiểm tra schema, giới hạn thời gian/tài nguyên và kiểm tra quyền theo dataset. Đối với SQL, cần phân quyền bảng/cột, truy vấn tham số hóa và giới hạn việc ghi; parser hoặc sandbox tự làm không mặc nhiên an toàn khi xử lý dữ liệu nhạy cảm.

### 6.3. Khi nào cần backfill sau sửa rule?

- Nếu sửa cách chuẩn hóa khóa, dữ liệu lịch sử có thể đang được nhóm dưới khóa cũ, phải tính lại hoặc migration state có đối soát.
- Nếu sửa filter, dữ liệu trước đây bị đưa vào sai hoặc bỏ sót phải được tái tính trong phạm vi ảnh hưởng.
- Nếu sửa window/late-event policy, cần xác định những cửa sổ lịch sử chịu tác động và thời điểm được xem là final.
- Nếu sửa join với bảng tham chiếu, phải chốt phiên bản bảng lookup/as-of time khi tính lại.
- Nếu chỉ đổi cách trình bày báo cáo nhưng giữ nguyên hợp đồng dữ liệu có thể không cần chạy lại nguồn; vẫn phải kiểm thử đường publish.

Một bản rule mới **không** được tự động làm thay đổi kết quả đã công bố mà không có bước tạo candidate, đối soát và phát hành tương ứng.

## 7. Kiểm soát quyền công bố kết quả

**Công bố (publish)** là thời điểm người tiêu thụ bắt đầu nhìn thấy một phiên bản kết quả. Đây là thao tác quan trọng hơn việc worker đã ghi xong file/bảng, vì có thể khiến nhiều dashboard, dịch vụ hoặc quyết định nghiệp vụ thay đổi.

### 7.1. Đường đi của một candidate

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> RUNNING: replay đã được ủy quyền
    RUNNING --> CANDIDATE: hoàn tất xử lý
    CANDIDATE --> VERIFIED: kiểm thử + đối soát đạt
    VERIFIED --> APPROVED: reviewer độc lập duyệt digest
    APPROVED --> PUBLISHED: publisher đổi pointer có điều kiện
    CANDIDATE --> REJECTED: kiểm chứng lỗi
    VERIFIED --> REJECTED: phát hiện sai lệch
    APPROVED --> REJECTED: approval hết hạn/thu hồi
    PUBLISHED --> SUPERSEDED: công bố phiên bản khác
```

Giữ kết quả ở địa chỉ **bất biến**, ví dụ `reports/daily-revenue/versions/v14-run-025/`. File/object hoặc bảng candidate được kiểm tra checksum, số bản ghi, số khóa, tổng theo từng nhóm, dữ liệu lỗi, freshness và lineage. Bản đã duyệt không được chỉnh sửa tại chỗ; nếu phải sửa candidate thì sinh digest mới và cần phê duyệt lại.

### 7.2. Cổng công bố tối thiểu

1. Xác nhận candidate xuất phát từ **input cut** và **rule digest** đã được chốt.
2. Kiểm tra kết quả đã hoàn tất, không có partition/file còn dang dở; state và checkpoint đạt trạng thái yêu cầu.
3. Đối soát với oracle/baseline hoặc phiên bản trước; ghi rõ sai lệch có chủ đích và ngưỡng chấp nhận được.
4. Kiểm tra chính sách dữ liệu: vùng truy cập, trường nhạy cảm, retention, mã hóa, quyền đọc và quyền chia sẻ của output.
5. Xác minh phê duyệt độc lập dành cho đúng `tenantId`, `datasetId`, `candidateDigest`, rule version và thời hạn.
6. Đảm bảo publisher có quyền hiện tại; kiểm tra lại quyền ngay trước khi thay đổi con trỏ phát hành.
7. Publish bằng thao tác **nguyên tử hoặc có điều kiện** (ví dụ transaction DB, compare-and-swap của pointer) để người đọc thấy một phiên bản hoàn chỉnh.
8. Ghi audit về phiên bản trước/sau và hỗ trợ rollback sang bản đã kiểm chứng nếu cần.

Một pattern phổ biến: job chỉ ghi `candidate v14`, quá trình kiểm chứng đánh dấu v14 đạt, rồi publish transaction cập nhật `active_version` từ `v13` sang `v14` **với điều kiện** active vẫn là v13. Nếu một đợt phát hành khác đã thay pointer, thao tác phải thất bại có kiểm soát và cần đánh giá lại. Điều này tránh hai publisher đồng thời vô tình ghi đè quyết định của nhau (*lost update*).

Rollback pointer có thể phục hồi nội dung mà truy vấn mới nhìn thấy, nhưng **không tự thu hồi** các email, API calls hay export downstream đã dùng dữ liệu của phiên bản sai. Cần lưu phiên bản theo từng lần phát dữ liệu và có quy trình sửa/đối soát với hệ thống tiêu thụ.

## 8. Java 17: ví dụ kiểm tra quyền ở backend

Mẫu sau minh họa **policy quyết định quyền**, độc lập với controller và DB. Quyền không được suy đoán từ dữ liệu request do người dùng gửi. Trong hệ thống thật, `Principal` phải được tạo từ thông tin xác thực đã kiểm chứng, còn `Approval`, kết quả đối soát và trạng thái `inputPinned` được đọc từ kho trạng thái/approval service có quyền bảo vệ.

```java
package example.processing.security;

import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class ProcessingPolicy {
    private ProcessingPolicy() {}

    public enum Role { OPERATOR, RULE_AUTHOR, PUBLISHER }
    public enum Action { RERUN, EDIT_RULE_DRAFT, PUBLISH }

    public record Principal(String userId, String tenantId, Set<Role> roles) {
        public Principal {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (userId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Identity must not be blank");
            }
            roles = Set.copyOf(Objects.requireNonNull(roles, "roles"));
        }

        public boolean has(Role role) { return roles.contains(role); }
    }

    public record Resource(String tenantId, String datasetId,
                           boolean production) {}

    // Được tạo/lưu bởi approval service đáng tin cậy, không nhận trực tiếp
    // từ request body. operationDigest ràng buộc cả phạm vi và nội dung.
    public record Approval(Action action, String tenantId,
                           String datasetId, String operationDigest,
                           String approverId, Instant expiresAt) {}

    public record Command(Action action, Resource resource,
                          String operationDigest, String initiatedBy,
                          boolean inputPinned, boolean verified,
                          Approval approval) {}

    public static boolean allowed(Principal actor, Command cmd, Instant now) {
        if (actor == null || cmd == null || now == null
                || cmd.action() == null || cmd.resource() == null) {
            return false; // mặc định từ chối
        }
        Resource resource = cmd.resource();
        if (!Objects.equals(actor.tenantId(), resource.tenantId())
                || resource.tenantId() == null
                || resource.tenantId().isBlank()
                || resource.datasetId() == null
                || resource.datasetId().isBlank()
                || cmd.initiatedBy() == null
                || cmd.initiatedBy().isBlank()
                || cmd.operationDigest() == null
                || cmd.operationDigest().isBlank()) {
            return false;
        }

        return switch (cmd.action()) {
            case EDIT_RULE_DRAFT -> actor.has(Role.RULE_AUTHOR)
                    && actor.userId().equals(cmd.initiatedBy());

            case RERUN -> actor.has(Role.OPERATOR)
                    && cmd.inputPinned()
                    && (!resource.production()
                        || validApproval(actor, cmd, now));

            case PUBLISH -> actor.has(Role.PUBLISHER)
                    && cmd.inputPinned()
                    && cmd.verified()
                    && !actor.userId().equals(cmd.initiatedBy())
                    && validApproval(actor, cmd, now);
        };
    }

    private static boolean validApproval(
            Principal actor, Command cmd, Instant now) {
        Approval approval = cmd.approval();
        Resource resource = cmd.resource();
        return approval != null
                && approval.action() == cmd.action()
                && Objects.equals(approval.tenantId(), resource.tenantId())
                && Objects.equals(approval.datasetId(), resource.datasetId())
                && cmd.operationDigest() != null
                && !cmd.operationDigest().isBlank()
                && Objects.equals(approval.operationDigest(), cmd.operationDigest())
                && approval.approverId() != null
                && !approval.approverId().isBlank()
                && approval.expiresAt() != null
                && approval.expiresAt().isAfter(now)
                && !approval.approverId().equals(cmd.initiatedBy())
                && !approval.approverId().equals(actor.userId());
    }
}
```

Các chủ đích bảo vệ trong ví dụ:

- `EDIT_RULE_DRAFT` chỉ cho phép tạo/sửa **bản nháp** do tác giả khởi tạo; việc kích hoạt rule dùng cho production phải qua review, build và luồng phát hành riêng.
- `RERUN` trên production yêu cầu operator, input đã chốt và approval gắn đúng digest/phạm vi; môi trường ngoài production vẫn phải cùng tenant và có input cut.
- `PUBLISH` yêu cầu role riêng, candidate đã được kiểm chứng và approval độc lập với cả người tạo thay đổi và người phát hành.
- Hết hạn approval, sai tenant/dataset, digest khác hoặc thiếu trường dẫn đến từ chối.

**Đây là ví dụ sư phạm, không phải một hệ thống IAM hoàn chỉnh.** Code chưa kiểm tra role/scope của reviewer tại thời điểm approval được cấp, chưa xác minh chữ ký/revocation/reuse của approval, chưa hạn chế môi trường/dataset theo ACL chi tiết, và chưa giải quyết cạnh tranh publish. Việc đó thuộc dịch vụ ủy quyền, DB và quy trình phát hành. `operationDigest` phải được tạo từ biểu diễn canonical của **toàn bộ** tham số nhạy cảm, bao gồm action, tenant, dataset, rule digest, input cut, candidate digest, target và hạn mức; một hash chỉ chứa tên job không đủ. Mọi trường `verified`, `inputPinned`, `approval` phải được backend tự truy xuất/tính toán từ nguồn tin cậy ở thời điểm thực thi; cờ boolean do client gửi không có giá trị bảo mật.

## 9. Kiểm thử những quyết định cấp quyền quan trọng

Tạo các unit test JUnit 5 dưới đây để minh họa kiểm tra quyền. Ở hệ thống thật cần thêm integration test qua API, scheduler và worker queue nhằm chắc chắn policy được gọi trên **mọi** đường thực thi.

```java
package example.processing.security;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;
import example.processing.security.ProcessingPolicy.*;

class ProcessingPolicyTest {
    private static final Instant NOW = Instant.parse("2026-11-29T03:00:00Z");
    private static final Resource PROD =
            new Resource("tenant-a", "daily-revenue", true);

    private static Principal person(String id, String tenant, Role role) {
        return new Principal(id, tenant, Set.of(role));
    }

    private static Approval approval(Action action, String digest) {
        return new Approval(action, "tenant-a", "daily-revenue",
                digest, "reviewer-1", NOW.plusSeconds(3600));
    }

    @Test
    void rerunRequiresScopePinnedInputAndProductionApproval() {
        Command job = new Command(Action.RERUN, PROD, "plan-abc",
                "author-1", true, false,
                approval(Action.RERUN, "plan-abc"));
        assertTrue(ProcessingPolicy.allowed(
                person("ops-1", "tenant-a", Role.OPERATOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("ops-1", "tenant-b", Role.OPERATOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("viewer-1", "tenant-a", Role.RULE_AUTHOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("ops-1", "tenant-a", Role.OPERATOR),
                new Command(Action.RERUN, PROD, "plan-abc",
                        "author-1", false, false, job.approval()), NOW));
    }

    @Test
    void publishRejectsSelfApprovalAndUnverifiedCandidate() {
        Principal publisher = person("publisher-1", "tenant-a", Role.PUBLISHER);
        Command good = new Command(Action.PUBLISH, PROD, "candidate-digest",
                "author-1", true, true,
                approval(Action.PUBLISH, "candidate-digest"));
        assertTrue(ProcessingPolicy.allowed(publisher, good, NOW));

        Approval self = new Approval(Action.PUBLISH, "tenant-a",
                "daily-revenue", "candidate-digest", "publisher-1",
                NOW.plusSeconds(3600));
        Command notVerified = new Command(Action.PUBLISH, PROD,
                "candidate-digest", "author-1", true, false, good.approval());
        Command selfApproved = new Command(Action.PUBLISH, PROD,
                "candidate-digest", "author-1", true, true, self);

        assertFalse(ProcessingPolicy.allowed(publisher, notVerified, NOW));
        assertFalse(ProcessingPolicy.allowed(publisher, selfApproved, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("author-1", "tenant-a", Role.PUBLISHER), good, NOW));
    }

    @Test
    void expiredOrWrongDigestApprovalIsRejected() {
        Principal publisher = person("publisher-1", "tenant-a", Role.PUBLISHER);
        Command wrongDigest = new Command(Action.PUBLISH, PROD, "new-result",
                "author-1", true, true,
                approval(Action.PUBLISH, "old-result"));
        assertFalse(ProcessingPolicy.allowed(publisher, wrongDigest, NOW));

        Command expired = new Command(Action.PUBLISH, PROD, "candidate-digest",
                "author-1", true, true,
                new Approval(Action.PUBLISH, "tenant-a", "daily-revenue",
                        "candidate-digest", "reviewer-1", NOW));
        assertFalse(ProcessingPolicy.allowed(publisher, expired, NOW));
    }

    @Test
    void ruleAuthorMayOnlyEditOwnDraft() {
        Principal author = person("author-1", "tenant-a", Role.RULE_AUTHOR);
        assertTrue(ProcessingPolicy.allowed(author,
                new Command(Action.EDIT_RULE_DRAFT, PROD, "draft-digest",
                        "author-1", false, false, null), NOW));
        assertFalse(ProcessingPolicy.allowed(author,
                new Command(Action.EDIT_RULE_DRAFT, PROD, "draft-digest",
                        "other-author", false, false, null), NOW));
    }
}
```

Unit test là bước đầu. Cần thêm test rằng API không tin `tenantId`/role/approval đến từ body request, scope trong token của worker không thể ghi `active_version`, và một job bị thu hồi quyền trước khi chạy sẽ bị từ chối ngay cả khi đã nằm trong queue.

## 10. Kiểm tra TOCTOU, chạy song song và phát lại yêu cầu

Một kiểm tra quyền thành công ở thời điểm **T1** có thể không còn đúng ở thời điểm **T2** khi job thực thi. Đây là rủi ro *time-of-check to time-of-use (TOCTOU)*. Ví dụ: rule đã duyệt ở T1 nhưng tác giả cập nhật lại file cấu hình trước khi worker đọc; hoặc publish được duyệt cho candidate A nhưng pointer đã đổi trước khi câu lệnh publish chạy.

Áp dụng các rào chắn:

1. **Đóng băng danh tính artifact:** gọi rule, source cut, candidate bằng version/digest bất biến, không tham chiếu tới đường dẫn `latest` có thể đổi nội dung.
2. **Re-authorize lúc thực thi:** kiểm tra token, scope, approval TTL/revocation và state của candidate ngay trước hành động nhạy cảm.
3. **Kiểm tra có điều kiện:** dùng database transaction và optimistic lock/compare-and-swap của `active_version`; không cho hai publish ghi đè quyết định của nhau.
4. **Idempotency:** mỗi lệnh có `operationId` ổn định; bảng job ghi trạng thái, digest và kết quả. Retry cùng operation không được tạo hai bản công bố hoặc hai lần tác động đến dữ liệu.
5. **Khóa phạm vi:** giới hạn một job có quyền thay đổi cùng dataset/window theo chính sách; với pipeline phân tán, chỉ worker có lease hợp lệ được ghi checkpoint/output cho partition.
6. **Chống sửa sau duyệt:** chỉ publish đúng checksum đã được reviewer duyệt; output thay đổi một byte phải invalidate approval.

Ví dụ pseudo-SQL cho việc đổi con trỏ theo phiên bản kỳ vọng:

```sql
-- Trong transaction có kiểm tra authorization và candidate VERIFIED.
UPDATE report_publications
SET active_version = :new_version,
    generation = generation + 1
WHERE tenant_id = :tenant_id
  AND dataset_id = :dataset_id
  AND active_version = :expected_old_version
  AND generation = :expected_generation;

-- Chỉ coi publish thành công nếu số dòng cập nhật = 1 và transaction commit.
```

Đây là minh họa nguyên lý, chưa phải transaction đầy đủ: hệ thống cần kiểm tra candidate tồn tại, checksum đúng, trạng thái `VERIFIED/APPROVED`, ACL và phiên bản approval **trong cùng ranh giới giao dịch có thể bảo đảm**, hoặc dùng cơ chế phối hợp tương đương khi lưu trên nhiều hệ thống. Không suy đoán publish thất bại chỉ vì client nhận timeout; cần truy vấn trạng thái theo `operationId` trước khi retry.

## 11. Audit, lineage và dấu vết không thể âm thầm thay đổi

Một bản ghi kiểm toán hữu ích nên trả lời được: **ai, làm gì, ở đâu, khi nào, với đầu vào/quy tắc/kết quả nào, được ai duyệt, quyết định cho phép hay từ chối, kết quả cuối ra sao**.

| Trường audit | Ví dụ / ý nghĩa |
| --- | --- |
| `eventId`, `operationId`, `correlationId` | Nối request, job, approval, checkpoint và lần publish |
| `actorId`, `serviceIdentity`, `roles/scopes` | Danh tính đã xác thực, thông tin quyền tại thời điểm quyết định |
| `action`, `decision`, `policyVersion` | `RERUN`/`EDIT_RULE_DRAFT`/`PUBLISH`, ALLOW/DENY và policy áp dụng |
| `tenantId`, `datasetId`, `environment` | Phạm vi tài nguyên bị tác động |
| `inputCut`, `ruleDigest`, `candidateDigest` | Có thể tái hiện output và phát hiện thay đổi sau phê duyệt |
| `approvalId`, `approverId`, `expiresAt` | Bằng chứng phê duyệt cho đúng hành động |
| `oldVersion`, `newVersion`, `result` | Đã đổi con trỏ nào, thành công/thất bại, rollback ra sao |
| `timestamp`, `reason`, `ticketId` | Thời điểm, lý do nghiệp vụ, dấu vết điều tra |

Phải ghi cả **yêu cầu bị từ chối** và **thất bại giữa chừng**; tránh chỉ ghi log khi publish thành công. Nhật ký cần gửi tới nơi lưu độc lập với quyền của worker và người publish, với retention/chống sửa phù hợp. Khóa định danh và digest thường đủ cho audit; hạn chế đưa payload chứa PII, thông tin đăng nhập, token hoặc toàn bộ bản ghi khách hàng vào log. `hash`/checksum giúp phát hiện sửa đổi khi được gắn với kênh lưu và quản lý khóa đáng tin cậy; chỉ thêm một trường checksum vào log có thể sửa được cùng lúc **không** tạo ra tính chống giả mạo.

**Lineage** nối dữ liệu đầu ra với nguồn, schema, rule version, mã triển khai và thao tác xử lý. Khi đối soát sai, lineage giúp xác định phiên bản nào bị ảnh hưởng và phạm vi cần backfill. Trong pipeline có nhiều bước, lưu các thông tin này ở mức job/batch/partition và candidate; không nhất thiết nhân bản toàn bộ dữ liệu thô trong mỗi log line.

## 12. Đặc thù batch, streaming và xử lý phân tán

| Kiểu pipeline | Điểm nhạy cảm | Biện pháp kiểm soát |
| --- | --- | --- |
| **Batch** | Chạy lại cả thư mục, ghi đè CSV/Parquet hoặc bảng báo cáo | Snapshot/manifest nguồn, prefix output bất biến, quota, phê duyệt theo khoảng dữ liệu, publish qua manifest/pointer |
| **Streaming** | Rewind offset, xóa state, đổi filter/window tại thời điểm chạy | Phê duyệt theo source cut/rule, checkpoint version, khôi phục nhất quán, cập nhật trạng thái và replay có idempotency |
| **Phân tán** | Worker xử lý nhiều tenant/partition, lease hết hạn, hot key | Isolate identity và state namespace, quyền theo partition, fencing token/lease, audit theo job và worker |
| **Join đa nguồn** | Bảng tham chiếu chứa dữ liệu nhạy cảm, phiên bản không đồng bộ | Khống chế ACL từng nguồn, cùng snapshot/as-of version, giới hạn cột xuất ra và lineage của join |
| **Window/late events** | Kết quả đã publish bị cập nhật sau watermark hoặc rule mới | Công bố rõ provisional/final, version cửa sổ, chính sách sửa/thu hồi và quyền phát hành lại |

Sự cố quá tải cũng có tác động bảo mật và tính sẵn sàng: một quyền replay quá rộng có thể tạo ra hàng triệu task, tăng bộ nhớ do buffer không giới hạn, gây backpressure và làm chậm pipeline đang hoạt động. Kết hợp **quota theo actor/tenant, giới hạn concurrency, rate limit, dry-run ước lượng và cảnh báo**. Việc đặt quyền truy cập đúng nhưng không giới hạn tài nguyên vẫn có thể làm hệ thống mất khả năng phục vụ.

Trong mọi trường hợp, kiểm tra kết quả đúng vẫn bắt buộc: đối soát theo khóa và thời gian, phát hiện output thiếu/trùng, kiểm tra số lượng record, tổng tiền và kết quả sau restart/replay. Một người được cấp quyền hợp lệ vẫn có thể chạy nhầm rule hoặc snapshot.

## 13. Ma trận kiểm thử bảo mật và quy trình phát hành

| Tình huống | Hành vi kỳ vọng | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Viewer yêu cầu replay production | DENY | API, queue và audit cùng từ chối |
| Operator tenant A yêu cầu replay tenant B | DENY | Không khởi tạo job, không đọc dữ liệu B |
| Replay production thiếu approval | DENY | Approval service không có bản hợp lệ |
| Approval đúng dataset nhưng sai `inputCut`/rule digest | DENY | Digest toàn bộ operation không khớp |
| Người sửa rule tự phê duyệt rule | DENY | Quy tắc phân tách nhiệm vụ được áp dụng |
| Publisher tự duyệt candidate của mình | DENY | Actor và reviewer không trùng |
| Candidate chưa đủ đối soát nhưng được gọi `publish` | DENY | Trạng thái candidate chưa VERIFIED |
| Rule/output bị sửa sau khi đã duyệt | DENY và cần duyệt lại | Checksum mới làm approval cũ không hợp lệ |
| Approval hết hạn hoặc bị thu hồi trước khi job chạy | DENY khi thực thi | Re-authorization ở worker/publisher |
| Hai publisher cùng đổi `active_version` | Tối đa một cập nhật thắng | CAS/transaction, audit trạng thái còn lại |
| Mất phản hồi sau transaction publish | Truy vấn lại trạng thái, retry idempotent | `operationId` không phát hành lặp |
| Worker bị chiếm quyền hoặc task giả trong queue | Không đổi rule/pointer, không truy cập tenant khác | Scope tài khoản, admission check, token/lease |
| Backfill lớn quá quota | Từ chối hoặc giới hạn theo chính sách | Quota, rate limit và metric backlog |
| Rollback sau công bố sai | Trở về version trước qua bước được ủy quyền | Audit old/new version, đối soát downstream |

Để kiểm thử end-to-end, tạo một dataset giả lập có ít nhất hai tenant và hai phiên bản rule cho cùng một nguồn sự kiện. Cho actor thực hiện các thao tác được phép và cố ý vi phạm scope, expiry, digest, reviewer independence. Sau đó đo: không có dữ liệu tenant khác bị truy cập, chỉ candidate được ghi, `active_version` không đổi khi DENY, audit đầy đủ và kết quả hợp lệ sau những lần retry/crash có kiểm soát.

## 14. Quy trình vận hành gợi ý khi cần sửa số liệu lịch sử

1. **Tạo yêu cầu:** nêu lỗi tính toán, tập dữ liệu bị ảnh hưởng, rule cũ/mới và người chịu trách nhiệm; không mở quyền rộng theo thói quen.
2. **Soạn bản nháp:** thay đổi rule dưới version mới, review, chạy unit test normalize/filter/join/group/window, test dữ liệu biên và kiểm tra truy cập trường nhạy cảm.
3. **Chốt kế hoạch replay:** snapshot/offset, partition, thời gian, resource quota, state migration, target candidate và digest của toàn bộ yêu cầu.
4. **Duyệt replay:** người có thẩm quyền xác nhận phạm vi, rủi ro, dữ liệu và tài nguyên; approval có thời hạn/phạm vi cụ thể.
5. **Thực thi có giới hạn:** worker dùng token theo job, ghi candidate bất biến, lưu checkpoint/idempotency/audit và metric tiến độ.
6. **Kiểm chứng độc lập:** so sánh candidate với oracle/full recomputation, phân tích chênh lệch theo khóa/window; kiểm tra completeness và các yêu cầu riêng tư.
7. **Duyệt phát hành:** reviewer độc lập xác nhận đúng rule/source/candidate digest, lưu phê duyệt và hạn dùng.
8. **Publish an toàn:** publisher kiểm tra lại quyền, trạng thái và digest, đổi con trỏ bằng transaction/CAS, ghi audit.
9. **Theo dõi và đối soát:** giám sát downstream, latency, lỗi, số liệu; rollback hoặc tạo bản sửa mới khi cần theo quy trình có kiểm soát.

Không xóa candidate, job history hay phiên bản cũ ngay khi thành công nếu chính sách retention, rollback hoặc kiểm toán còn yêu cầu giữ lại. Đồng thời, quyền giữ lại dữ liệu không đồng nghĩa được lưu vô hạn: phải tuân thủ quy tắc lưu giữ/xóa và quyền riêng tư của dữ liệu nguồn và output.

## 15. Bài tập và câu hỏi tự kiểm tra

**Bài 1 — Ma trận quyền.** Xây RBAC + ABAC cho ba dataset: báo cáo công khai, đơn hàng nội bộ và dữ liệu nhạy cảm. Viết bảng ai được replay, soạn rule, duyệt và publish ở môi trường thử nghiệm/production. Nêu cách xử lý người có nhiều vai trò.

**Bài 2 — Approval gắn với artifact.** Một operator được duyệt replay tenant A, snapshot S1, rule v3. Sau đó thay snapshot S2 hoặc thay output target sang bảng đang phục vụ. Hãy chỉ ra trường nào khiến approval phải bị vô hiệu và đề xuất operation digest.

**Bài 3 — Tấn công qua đường nội bộ.** API có kiểm tra role nhưng queue consumer không kiểm tra lại. Mô tả cách một message giả có thể vượt quyền và đề xuất admission policy tại điểm tiêu thụ, token service account và audit.

**Bài 4 — Phát hành đồng thời.** Hai publisher cùng đọc `active_version=v13`, sau đó muốn publish `v14` và `v15`. Viết điều kiện CAS và mô tả kết quả khi một publish thành công trước.

**Bài 5 — State và replay.** Rule v14 sửa filter `REFUNDED`, nhưng checkpoint đang lưu state của v13. Giải thích vì sao dùng lại checkpoint và chỉ rewind offset có thể tạo tổng sai; thiết kế kế hoạch rebuild, đối soát và publish.

**Bài 6 — Xử lý sự cố.** Candidate đã publish rồi bị phát hiện thiếu sự kiện đến muộn. Hãy mô tả quyền cần có để tạo phiên bản sửa, dữ liệu audit phải giữ và cách bảo đảm downstream biết bản nào đã được sử dụng.

## 16. Checklist triển khai

- [ ] Các thao tác replay, sửa rule nháp, duyệt và publish có **quyền riêng**, mặc định từ chối khi thiếu điều kiện.
- [ ] Quyền giới hạn theo tenant, dataset, environment, phạm vi lịch sử và độ nhạy dữ liệu.
- [ ] Người sửa quy tắc không tự duyệt hoặc tự phát hành thay đổi của mình theo chính sách phân tách nhiệm vụ.
- [ ] Replay trên production có input cut, rule version, target, quota, mục đích và approval được ràng buộc bằng digest.
- [ ] Rule và candidate đã duyệt là artifact bất biến hoặc được kiểm tra toàn vẹn trước lúc sử dụng.
- [ ] Backend và worker kiểm tra lại quyền, approval expiry/revocation và scope tại thời điểm thực thi.
- [ ] Service account của worker chỉ có quyền đọc/ghi tối thiểu; không có quyền đổi bản công bố đang hoạt động.
- [ ] Kiểm thử correctness, replay, checkpoint, window/join và đối soát đạt trước khi công bố kết quả.
- [ ] Publish dùng transaction/CAS/manifest phù hợp để độc giả thấy một phiên bản hoàn chỉnh, có rollback an toàn.
- [ ] Retry theo `operationId` không gây áp dụng trùng; job chạy song song không ghi đè state hoặc output của nhau.
- [ ] Audit và lineage ghi đầy đủ actor, approval, input cut, rule/candidate digest và kết quả, đồng thời bảo vệ dữ liệu nhạy cảm.
- [ ] Đã kiểm thử hành vi DENY, cross-tenant, approval hết hạn, artifact bị sửa, publish cạnh tranh và đường thực thi qua queue.

**Ghi nhớ:** Bảo vệ pipeline dữ liệu là kiểm soát **quyền quyết định thay đổi dữ liệu**, từ lúc chạy lại, sửa quy tắc đến lúc công bố một phiên bản kết quả. Phân quyền theo phạm vi, phê duyệt độc lập, version bất biến, xác minh đúng kết quả và audit có thể truy vết giúp quá trình xử lý dữ liệu vừa đáng tin cậy vừa có thể phục hồi khi xảy ra sai sót.
