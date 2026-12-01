# Xử lý dữ liệu trùng, chủ sở hữu thiếu và thông tin đã lỗi thời

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, service catalog giúp lập trình viên khám phá dịch vụ, tìm đúng nhóm chịu trách nhiệm, hiểu quan hệ phụ thuộc và truy cập tài liệu vận hành. Catalog chỉ có thể thực hiện vai trò đó khi dữ liệu chính xác và được duy trì. Ba vấn đề thường gặp là **bản ghi trùng**, **dịch vụ không có chủ sở hữu rõ ràng** và **metadata đã lỗi thời**.

Những vấn đề này thường xuất hiện cùng nhau. Một dịch vụ được đăng ký hai lần có thể có hai owner khác nhau; một team đã giải thể có thể khiến nhiều service trở thành orphan; một repository đã đổi tên hoặc bị lưu trữ có thể làm catalog tiếp tục hiển thị liên kết cũ. Nếu không có quy trình quản lý chất lượng dữ liệu, catalog sẽ dần mất độ tin cậy và các chức năng dựa trên nó như tìm kiếm, policy, routing cảnh báo và phân tích tác động cũng suy giảm.

Mục tiêu quản trị catalog không phải là làm cho mọi trường đều luôn có giá trị bằng cách tự điền phỏng đoán. Mục tiêu là nhận diện dữ liệu không đáng tin cậy, xác định nguồn có thẩm quyền, xử lý xung đột có kiểm soát và cho người dùng biết thông tin nào đã được xác minh, thông tin nào cần hành động.

## 1. Ba nhóm vấn đề về chất lượng catalog

### Bản ghi trùng

Bản ghi trùng xảy ra khi cùng một service hoặc component được biểu diễn bằng nhiều entity trong catalog. Nguyên nhân thường gặp:

- Một service được đăng ký thủ công rồi lại được đồng bộ tự động từ repository.
- Cùng một hệ thống được nhận diện bằng tên khác nhau, ví dụ `orders-api`, `orders` và `order-service`.
- Entity được tạo lại sau khi đổi tên repository hoặc di chuyển sang nhóm khác.
- Hai nguồn dữ liệu dùng ID khác nhau cho cùng một tài nguyên.
- Một lần import dữ liệu được chạy lại mà không có khóa idempotency.
- Môi trường hoặc bản triển khai bị nhầm thành các service độc lập.

Bản ghi trùng làm kết quả tìm kiếm khó hiểu, phân tán lịch sử, tạo nhiều owner và khiến số liệu về số lượng service bị phóng đại. Nếu policy hoặc hệ thống cảnh báo tham chiếu một entity khác với entity mà team đang quản lý, hành động có thể được gửi sai nơi.

### Thiếu chủ sở hữu

Một entity thiếu owner hoặc tham chiếu tới team không còn tồn tại được gọi là orphan hoặc owner-invalid. Tình trạng này có thể xảy ra khi:

- Team giải thể, đổi tên hoặc sáp nhập nhưng catalog chưa được cập nhật.
- Người tạo service rời tổ chức và metadata chỉ lưu tài khoản cá nhân đó.
- Template cho phép tạo service mà không yêu cầu owner.
- Repository được import mà không có thông tin team chịu trách nhiệm.
- Owner được ghi dưới dạng chuỗi tự do, không thể đối chiếu với directory.
- Quy trình chuyển giao service không cập nhật ownership.

Thiếu owner khiến người dùng không biết hỏi ai, cảnh báo không có nơi tiếp nhận và các quyết định lifecycle hoặc bảo mật bị trì hoãn. Việc gán một team bất kỳ chỉ để làm trường owner không rỗng có thể tạo ra cảm giác an toàn giả.

### Metadata lỗi thời

Metadata lỗi thời là thông tin không còn phản ánh trạng thái hiện tại của hệ thống hoặc tổ chức. Ví dụ:

- Repository URL đã đổi nhưng catalog vẫn trỏ đến địa chỉ cũ.
- Service đã ngừng hoạt động nhưng lifecycle vẫn là `production`.
- Owner đã thay đổi nhưng catalog vẫn gán cho team cũ.
- Deployment hoặc môi trường đã bị xóa nhưng catalog vẫn hiển thị đang hoạt động.
- Quan hệ phụ thuộc đã thay đổi nhưng sơ đồ catalog chưa được đồng bộ.
- Runbook, dashboard hoặc liên kết cảnh báo không còn truy cập được.

Thông tin lỗi thời đặc biệt nguy hiểm khi được dùng để quyết định quyền, đánh giá phạm vi tác động hoặc điều phối incident. Catalog cần cho biết dữ liệu được cập nhật từ đâu và lần cuối được xác minh khi nào.

## 2. Xây dựng mô hình chất lượng dữ liệu

Trước khi tự động xử lý lỗi, nhóm nền tảng cần thống nhất một số khái niệm và quy tắc cho entity.

### Định danh ổn định và khóa nhận diện

Mỗi entity nên có một ID ổn định do catalog quản lý hoặc được ánh xạ từ ID có thẩm quyền của hệ thống nguồn. Tên hiển thị, repository URL và đường dẫn có thể thay đổi; chúng không nên là định danh duy nhất nếu có thể đổi theo thời gian.

Một mô hình nhận diện service có thể dùng:

- `entityId`: ID ổn định trong catalog.
- `sourceSystem`: hệ thống nguồn, ví dụ source control hoặc deployment platform.
- `sourceId`: ID ổn định của entity trong nguồn đó.
- `namespace` hoặc tổ chức sở hữu: phạm vi phân biệt tên.
- `canonicalName`: tên chuẩn dùng để hiển thị và tra cứu.
- `aliases`: tên cũ hoặc tên thay thế đã được xác nhận.

Khóa duy nhất có thể là cặp `(sourceSystem, sourceId)` hoặc một định danh chuẩn được tổ chức quy định. Không nên chỉ dựa vào tên hiển thị vì hai service ở hai team có thể cùng tên, trong khi một service có thể đổi tên mà vẫn là cùng một entity.

### Nguồn có thẩm quyền theo từng trường

Không có một nguồn duy nhất luôn đúng cho mọi thuộc tính. Ví dụ, source control có thể là nguồn tốt nhất cho repository URL; directory của tổ chức là nguồn cho danh tính và nhóm; hệ thống triển khai là nguồn cho trạng thái deployment; catalog có thể là nguồn cho mô tả và quan hệ ownership đã được xác nhận.

| Thuộc tính | Nguồn có thẩm quyền thường dùng | Kiểm tra chất lượng |
|---|---|---|
| Entity ID trong catalog | Catalog | Không trùng và không thay đổi tùy tiện |
| Source ID và repository URL | Source control | ID tồn tại, URL truy cập được và khớp repository |
| Owner team | Directory / hệ thống quản lý nhóm hoặc quy trình ownership | Team tồn tại, có trạng thái hoạt động và có thành viên chịu trách nhiệm |
| Lifecycle | Owner service cùng quy trình phát hành/ngừng dịch vụ | Giá trị hợp lệ và có lần xác nhận gần nhất |
| Deployment reference | CI/CD hoặc control plane | Tài nguyên còn tồn tại và được ánh xạ đúng service |
| Dependency | Khai báo service, cấu hình runtime hoặc dữ liệu quan sát đã kiểm chứng | Quan hệ có nguồn và thời điểm cập nhật |
| Runbook / dashboard | Hệ thống tài liệu và quan sát | Liên kết truy cập được và phù hợp với entity |

Mỗi trường nên có quy tắc ghi rõ ai được sửa, nguồn nào được ưu tiên khi có xung đột và cách xử lý khi nguồn đó không khả dụng. Nếu hai nguồn cùng được phép cập nhật một trường, cần có quy tắc hợp nhất hoặc quy trình giải quyết xung đột.

### Trạng thái chất lượng riêng với lifecycle

Không nên dùng lifecycle của service để thể hiện chất lượng metadata. Một service vẫn có thể đang chạy production nhưng owner chưa được xác minh hoặc repository link đã lỗi thời. Nên giữ trạng thái chất lượng riêng, ví dụ:

| Trạng thái chất lượng | Ý nghĩa |
|---|---|
| `verified` | Dữ liệu bắt buộc đã được kiểm tra và còn trong thời hạn xác minh |
| `needs_review` | Có dấu hiệu xung đột, thay đổi hoặc thiếu bằng chứng |
| `stale` | Quá thời hạn freshness hoặc nguồn không được đồng bộ |
| `orphaned` | Không tìm thấy owner hợp lệ |
| `duplicate_candidate` | Có entity khác có khả năng đại diện cùng service |
| `invalid` | Dữ liệu vi phạm schema hoặc tham chiếu không hợp lệ |

Các giá trị này là ví dụ cho mô hình nội bộ. Tên trạng thái có thể khác nhau, nhưng nên phân biệt “service đang ở vòng đời nào” với “catalog có đáng tin cậy đến mức nào”.

## 3. Phát hiện và xử lý bản ghi trùng

Deduplication cần có hai bước: phát hiện các entity có khả năng trùng và quyết định cách hợp nhất. Phát hiện có thể tự động; hợp nhất chỉ nên tự động khi bằng chứng đủ mạnh và quy tắc không gây mất dữ liệu.

### Các tín hiệu phát hiện

Nhóm nền tảng có thể kết hợp nhiều tín hiệu:

- Cùng `sourceSystem` và `sourceId`.
- Cùng repository ID hoặc URL chuẩn hóa.
- Cùng định danh tài nguyên ở provider.
- Cùng namespace và canonical name.
- Cùng owner, loại entity và tập hợp liên kết.
- Tên gần giống hoặc alias đã đăng ký.

Tín hiệu chính xác như cùng source ID thường đủ mạnh để tự động ngăn tạo entity thứ hai. Tên gần giống chỉ là gợi ý; hai service có tên gần nhau vẫn có thể là hai sản phẩm độc lập.

### Chuẩn hóa trước khi so sánh

Trước khi so khớp, hệ thống cần chuẩn hóa các trường phù hợp:

- Loại bỏ khoảng trắng thừa và chuẩn hóa chữ hoa/chữ thường theo quy ước.
- Chuẩn hóa URL, hostname và dấu `/` cuối nếu hệ thống nguồn coi chúng tương đương.
- Phân biệt ID repository với URL hiển thị.
- Chuẩn hóa alias đã xác nhận về canonical entity.
- Giữ nguyên các trường có phân biệt hoa thường hoặc có ý nghĩa kỹ thuật.

Không nên xóa dấu chấm, gạch ngang hoặc thay đổi chuỗi một cách tùy tiện. Việc chuẩn hóa quá mức có thể khiến hai entity khác nhau trở thành một.

### Quyết định tự động hay cần con người

| Bằng chứng | Hành động phù hợp |
|---|---|
| Cùng source system và source ID duy nhất | Chặn tạo mới và cập nhật entity đã ánh xạ |
| Cùng provider resource ID | Ánh xạ về entity hiện có sau khi kiểm tra loại và phạm vi |
| Cùng repository ID nhưng khác canonical name | Tạo duplicate candidate hoặc cập nhật alias theo quy tắc đã công bố |
| Tên gần giống, owner khác hoặc dependency khác | Đưa vào hàng chờ review, không tự merge |
| Nhiều ứng viên đều có bằng chứng mạnh | Yêu cầu owner hoặc catalog steward xác nhận |

### Quy trình hợp nhất an toàn

Khi xác nhận hai entity là một, quy trình merge cần:

1. Chọn entity chuẩn (survivor) dựa trên ID ổn định, lịch sử và nguồn có thẩm quyền.
2. Kiểm tra owner, lifecycle, repository, dependency, deployment reference và audit history của cả hai.
3. Xác định giá trị nào được giữ, giá trị nào cần xác minh và nguồn nào có quyền ghi.
4. Chuyển các quan hệ và liên kết từ entity bị gộp sang entity chuẩn.
5. Lưu alias hoặc redirect từ ID cũ để các liên kết và tích hợp không bị đứt.
6. Đánh dấu entity cũ là `merged` hoặc tombstone, ghi entity đích và lý do.
7. Ghi audit record gồm người thực hiện, thời điểm, bằng chứng và các trường đã thay đổi.
8. Kiểm tra lại tìm kiếm, dependency graph, policy và các consumer sử dụng entity ID.

Không nên xóa vật lý entity trùng ngay sau khi merge nếu các hệ thống khác còn tham chiếu ID cũ. Alias hoặc tombstone giúp xử lý tương thích và hỗ trợ điều tra lịch sử.

### Ví dụ phát hiện trùng

Hai bản ghi được nhập từ hai nguồn:

```yaml
- entityId: svc-102
  sourceSystem: git-platform
  sourceId: repo-8841
  name: orders-api
  owner: team-commerce

- entityId: svc-391
  sourceSystem: git-platform
  sourceId: repo-8841
  name: orders-service
  owner: team-commerce
```

Vì `sourceSystem` và `sourceId` giống nhau, đây là bằng chứng mạnh rằng hai bản ghi cùng đại diện một repository. Hệ thống có thể ngăn import tạo entity mới và ánh xạ về `svc-102` nếu đó là entity chuẩn đã được xác nhận. Nếu chỉ có tên gần giống nhưng source ID khác, hệ thống nên tạo candidate để review thay vì tự động hợp nhất.

## 4. Phát hiện và khắc phục owner thiếu

Ownership là dữ liệu quan trọng vì nó định tuyến câu hỏi, cảnh báo, phê duyệt và trách nhiệm vận hành. Owner nên là một tham chiếu có thể xác thực tới team hoặc nhóm chịu trách nhiệm, không chỉ là chuỗi tên tự do.

### Kiểm tra owner hợp lệ

Một owner hợp lệ cần đáp ứng các điều kiện phù hợp với chính sách tổ chức:

- Định danh team tồn tại trong directory hoặc hệ thống quản lý nhóm.
- Team đang hoạt động hoặc có trạng thái kế thừa rõ ràng.
- Có ít nhất một người hoặc vai trò chịu trách nhiệm tiếp nhận yêu cầu.
- Team có quyền và phạm vi sở hữu phù hợp với service.
- Kênh liên hệ hoặc quy trình escalation có thể sử dụng.

Không nên tự thay owner bằng người tạo service. Người tạo có thể đã rời nhóm, chỉ là người import dữ liệu hoặc không có trách nhiệm vận hành lâu dài.

### Quy trình xử lý orphan

Một quy trình xử lý owner thiếu có thể gồm:

1. Phát hiện entity thiếu owner, owner không tồn tại hoặc team đã ngừng hoạt động.
2. Kiểm tra các nguồn tin cậy như directory, repository permission, team mapping và lịch sử thay đổi.
3. Tạo ticket hoặc yêu cầu xác nhận tới catalog steward, quản lý nhóm hoặc nhóm chịu trách nhiệm chuyển giao.
4. Đặt trạng thái `orphaned` hoặc `needs_review` và hiển thị rõ trên catalog.
5. Gán owner mới sau khi có xác nhận; ghi lại người xác nhận, lý do và thời điểm.
6. Kiểm tra các policy, cảnh báo, dashboard và quy trình hỗ trợ đang tham chiếu owner cũ.

Nếu chưa xác định được owner, catalog nên hiển thị “Chưa xác định” cùng trạng thái cần xử lý và nhóm điều phối tạm thời nếu tổ chức có quy định. Nhóm điều phối tạm thời chỉ tiếp nhận việc định tuyến, không tự động trở thành owner kỹ thuật của service.

### Phòng ngừa owner thiếu

- Yêu cầu owner hợp lệ khi tạo service hoặc import entity.
- Dùng team ID ổn định thay vì tên team dạng tự do.
- Khi team bị giải thể hoặc đổi tên, kích hoạt workflow chuyển ownership.
- Định kỳ rà soát service không có hoạt động hoặc không có xác nhận owner.
- Hiển thị danh sách orphan cho team và catalog steward có trách nhiệm.
- Đưa owner completeness vào dashboard chất lượng catalog.

### Ví dụ metadata owner

```yaml
ownership:
  teamId: team-commerce
  teamName: Commerce
  verifiedAt: "2026-11-30T10:00:00Z"
  verifiedBy: catalog-steward
  supportChannel: "#team-commerce-support"
  status: verified
```

Trong hệ thống thực tế, `teamId` là khóa tham chiếu tới directory; `teamName` và kênh hỗ trợ có thể được đồng bộ hoặc hiển thị từ nguồn phù hợp. Không nên dùng metadata này như bằng chứng quyền duy nhất nếu directory hoặc authorization service là nguồn có thẩm quyền.

## 5. Phát hiện và xử lý metadata lỗi thời

Freshness là mức độ mới của dữ liệu so với nguồn có thẩm quyền và mục đích sử dụng. Không phải mọi trường đều cần cập nhật cùng tần suất. Repository URL có thể thay đổi ít; trạng thái deployment có thể thay đổi nhiều lần trong ngày; owner cần được kiểm tra khi có thay đổi tổ chức và theo chu kỳ.

### Theo dõi thời điểm và nguồn cập nhật

Mỗi trường hoặc nhóm trường quan trọng nên có thông tin về:

- `sourceSystem`: nguồn đã cung cấp dữ liệu.
- `sourceId`: định danh bản ghi tại nguồn.
- `lastSyncedAt`: lần cuối catalog đồng bộ thành công.
- `lastVerifiedAt`: lần cuối dữ liệu được xác minh theo quy tắc.
- `freshnessPolicy`: thời hạn hoặc điều kiện cần làm mới.
- `syncStatus`: kết quả đồng bộ gần nhất và lỗi nếu có.

Ví dụ:

```yaml
metadataFreshness:
  repository:
    sourceSystem: git-platform
    lastSyncedAt: "2026-12-01T08:30:00Z"
    status: fresh
  ownership:
    sourceSystem: team-directory
    lastVerifiedAt: "2026-11-30T10:00:00Z"
    status: fresh
  dependencies:
    sourceSystem: service-manifest
    lastSyncedAt: "2026-11-20T12:00:00Z"
    status: stale
```

Đây là cấu trúc minh họa. Một số hệ thống lưu freshness ở cấp entity, một số lưu theo từng trường hoặc nguồn dữ liệu. Nếu các trường có chu kỳ cập nhật khác nhau, freshness cấp entity duy nhất có thể che giấu một trường đã lỗi thời.

### Đặt freshness theo mục đích

Ví dụ về chính sách freshness:

| Loại dữ liệu | Cách làm mới phù hợp | Khi nào cần đánh dấu stale |
|---|---|---|
| Owner team | Event từ directory và rà soát định kỳ | Team không còn tồn tại hoặc quá hạn xác minh |
| Repository reference | Webhook/event và kiểm tra định kỳ | Repository bị chuyển, archive hoặc không truy cập được |
| Deployment state | Event từ CI/CD/control plane và polling dự phòng | Không nhận được cập nhật trong ngưỡng đã định |
| Dependency | Đồng bộ từ manifest, catalog relation hoặc nguồn quan sát đã xác minh | Quá hạn cập nhật hoặc phát hiện quan hệ mâu thuẫn |
| Runbook/dashboard | Kiểm tra link định kỳ và owner review | Link lỗi hoặc lần xác nhận vượt chu kỳ |
| Lifecycle | Thay đổi từ owner hoặc quy trình release/decommission | Không có xác nhận theo lịch rà soát |

Ngưỡng freshness cần dựa trên tốc độ thay đổi và mức độ rủi ro. Không nên dùng một TTL giống nhau cho mọi loại metadata. Một deployment state cũ vài giờ có thể cần cảnh báo; mô tả service không đổi trong vài tháng có thể vẫn hợp lệ.

### Event-driven sync kết hợp kiểm tra định kỳ

Webhook hoặc event giúp catalog cập nhật nhanh khi source thay đổi. Tuy nhiên, event có thể bị mất, gửi lặp hoặc đến sai thứ tự. Vì vậy, nên kết hợp event-driven sync với reconciliation định kỳ để phát hiện những thay đổi chưa được đồng bộ.

Một chu trình đồng bộ có thể là:

1. Nhận event có source ID và event ID.
2. Xác minh nguồn gửi và quyền cập nhật.
3. Kiểm tra event chưa được xử lý hoặc đã cũ hơn phiên bản hiện tại.
4. Đọc dữ liệu mới nhất từ nguồn có thẩm quyền khi cần.
5. Cập nhật trường do nguồn đó sở hữu, giữ nguyên trường do nguồn khác quản lý.
6. Ghi thời điểm đồng bộ, phiên bản nguồn và kết quả.
7. Chạy kiểm tra chất lượng và phát cảnh báo nếu có xung đột hoặc thiếu dữ liệu.

Kiểm tra định kỳ có thể đối chiếu số lượng entity, source ID, owner, trạng thái archive và các liên kết. Nó giúp phát hiện webhook bị mất hoặc tích hợp ngừng hoạt động.

### Không xóa entity chỉ vì không thấy trong một lần đồng bộ

Một nguồn dữ liệu tạm thời không khả dụng hoặc một lần đồng bộ thiếu dữ liệu không chứng minh entity đã bị xóa. Trước khi chuyển lifecycle hoặc xóa entity, hệ thống nên xác nhận qua nguồn có thẩm quyền, áp dụng ngưỡng retry và lưu bằng chứng. Với entity đã được xác nhận xóa, có thể dùng tombstone để giữ lịch sử, quan hệ và xử lý tham chiếu còn tồn tại.

## 6. Quy trình quản trị chất lượng catalog đầu cuối

Ba nhóm vấn đề cần được quản lý trong cùng một vòng đời chất lượng dữ liệu:

```mermaid
flowchart TD
    INGEST["Import / API / Webhook"] --> NORMALIZE["Chuẩn hóa và xác thực schema"]
    NORMALIZE --> MATCH["Đối chiếu ID và phát hiện trùng"]
    MATCH --> OWNER["Kiểm tra ownership"]
    OWNER --> FRESH["Kiểm tra freshness và source"]
    FRESH --> QUALITY{"Chất lượng đạt?"}
    QUALITY -->|Có| PUBLISH["Publish / cập nhật catalog"]
    QUALITY -->|Không| QUEUE["Quality issue queue"]
    QUEUE --> REVIEW["Steward / owner review"]
    REVIEW --> FIX["Merge · Assign owner · Refresh · Quarantine"]
    FIX --> VERIFY["Kiểm tra lại và ghi audit"]
    VERIFY --> PUBLISH
    PUBLISH --> MONITOR["Metrics · Alerts · Periodic reconciliation"]
    MONITOR --> INGEST
```

Quy trình này có thể được triển khai bằng pipeline import, service backend và các job kiểm tra định kỳ. Mỗi lỗi nên trở thành một quality issue có ID, loại lỗi, entity liên quan, nguồn phát hiện, mức độ ưu tiên, owner xử lý, hạn hoàn thành và trạng thái.

### Phân loại và ưu tiên lỗi

Không phải lỗi nào cũng có cùng mức độ nghiêm trọng. Một bản ghi trùng của service thử nghiệm có thể ưu tiên thấp; owner thiếu của dịch vụ production quan trọng cần xử lý sớm hơn.

| Mức ưu tiên | Ví dụ | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Owner sai khiến incident production không được định tuyến; metadata sai ảnh hưởng quyết định bảo mật | Điều tra và sửa ngay theo quy trình incident hoặc security |
| Cao | Service production không có owner hợp lệ; dependency quan trọng lỗi thời | Giao steward/owner xử lý trong thời hạn ngắn |
| Trung bình | Duplicate candidate hoặc repository link lỗi của service đang hoạt động | Review và hợp nhất/cập nhật theo backlog chất lượng |
| Thấp | Mô tả cũ hoặc metadata không thiết yếu của service thử nghiệm | Đưa vào đợt rà soát định kỳ |

Mức ưu tiên cần xét criticality, môi trường, loại dữ liệu, mức ảnh hưởng và việc trường đó có đang được dùng trong quyết định tự động hay không.

## 7. Trách nhiệm và cơ chế quản trị

Chất lượng catalog cần có người chịu trách nhiệm. Có thể phân vai như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Xác nhận owner, lifecycle, mô tả và quan hệ của service mình sở hữu |
| Team owner / engineering manager | Xử lý thay đổi team, chuyển giao ownership và orphan |
| Catalog steward | Duy trì schema, quy tắc chất lượng, xử lý xung đột và theo dõi quality queue |
| Platform Engineering | Vận hành catalog, tích hợp nguồn, deduplication, freshness checks và công cụ hỗ trợ |
| Nhóm quản lý nguồn dữ liệu | Đảm bảo API, event và định danh nguồn có tính ổn định |
| Security / Governance | Xác định trường quan trọng cho policy, audit và retention |

Ở tổ chức nhỏ, một người có thể kiêm nhiều vai trò. Điều cần thiết là mỗi loại vấn đề có đường xử lý và người chịu trách nhiệm rõ ràng. Nhóm nền tảng không thể tự đoán owner cho hàng nghìn service nếu tổ chức không có cơ chế ownership và escalation.

Các thay đổi quan trọng như merge entity, chuyển owner, sửa lifecycle production và xóa entity nên có audit trail. Với thao tác rủi ro cao, yêu cầu hai người xác nhận hoặc approval từ owner có thể giúp giảm sai sót.

## 8. Đo lường chất lượng dữ liệu catalog

Một dashboard chất lượng có thể theo dõi:

| Chỉ số | Cách tính hoặc diễn giải |
|---|---|
| Duplicate rate | Tỷ lệ entity đang có duplicate candidate chưa giải quyết |
| Owner completeness | Tỷ lệ entity thuộc phạm vi yêu cầu có owner hợp lệ |
| Orphan count | Số entity không có owner hoặc owner không còn hợp lệ |
| Freshness compliance | Tỷ lệ trường metadata còn trong ngưỡng freshness |
| Source sync success | Tỷ lệ lần đồng bộ thành công theo từng nguồn |
| Broken reference rate | Tỷ lệ repository, dashboard hoặc runbook link không còn hợp lệ |
| Issue resolution time | Thời gian từ lúc phát hiện tới khi quality issue được đóng |
| Reopen rate | Tỷ lệ issue đã đóng nhưng xuất hiện lại |

Metric cần có phạm vi và mẫu số rõ ràng. Ví dụ, owner completeness nên tính trên những entity bắt buộc có owner, không nhất thiết trên mọi loại entity. Freshness compliance cần tính theo trường và quy tắc tương ứng. Nếu không, dashboard có thể cho số đẹp nhưng không phản ánh chất lượng thực tế.

Nên phân tích metric theo team, loại entity, môi trường và nguồn dữ liệu để tìm nguyên nhân. Nếu duplicate chủ yếu xuất phát từ import repository, cần sửa cơ chế idempotency ở connector. Nếu orphan tăng sau khi tổ chức đổi team, cần cải thiện workflow chuyển ownership trong directory và catalog.

## 9. Những lỗi xử lý thường gặp

| Cách làm chưa phù hợp | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Dùng tên hiển thị làm khóa duy nhất | Đổi tên gây entity mới hoặc hai service khác nhau bị gộp | Dùng ID ổn định và source identity |
| Tự merge chỉ vì tên gần giống | Có thể hợp nhất nhầm hai service khác nhau | Dùng bằng chứng mạnh, fuzzy match chỉ tạo candidate |
| Xóa entity cũ ngay sau khi merge | Liên kết, lịch sử và tích hợp có thể bị đứt | Giữ alias/tombstone và audit |
| Gán owner bằng người tạo record | Người tạo có thể không chịu trách nhiệm vận hành | Xác minh team owner qua directory hoặc quy trình |
| Chỉ kiểm tra owner có chuỗi khác rỗng | Team đã giải thể vẫn bị coi là hợp lệ | Kiểm tra team ID và trạng thái trong nguồn có thẩm quyền |
| Dùng một TTL cho mọi metadata | Dữ liệu quan trọng có thể stale quá lâu hoặc kiểm tra quá thường xuyên | Đặt freshness theo loại trường và rủi ro |
| Coi một lần sync thất bại là entity đã bị xóa | Catalog có thể đánh dấu nhầm service đang chạy là retired | Retry, xác nhận nguồn và dùng tombstone khi xóa thật |
| Ghi đè mọi trường bằng lần import mới nhất | Nguồn không có thẩm quyền có thể phá dữ liệu đã xác minh | Quản lý ownership theo trường và version |
| Không có owner cho quality issue | Lỗi tồn tại lâu và lặp lại | Gán steward, deadline và escalation |

## 10. Câu hỏi kiểm tra thiết kế

1. Catalog dùng khóa nào để nhận diện duy nhất một service qua nhiều nguồn?
2. Bằng chứng nào đủ mạnh để tự động chặn tạo duplicate, và trường hợp nào cần human review?
3. Quy trình merge entity giữ lại lịch sử, alias và các quan hệ cũ như thế nào?
4. Owner được tham chiếu tới nguồn nào, và làm sao phát hiện team đã giải thể hoặc không còn chịu trách nhiệm?
5. Nếu chưa xác định được owner, catalog hiển thị trạng thái gì và yêu cầu được định tuyến ra sao?
6. Mỗi trường metadata có source of truth và freshness policy nào?
7. Hệ thống phân biệt một lần sync lỗi với việc entity thực sự bị xóa như thế nào?
8. Ai xử lý quality issue và metric nào cho biết chất lượng catalog đang cải thiện?
9. Metadata nào được dùng cho policy hoặc incident routing và cần mức xác minh cao hơn?

Catalog đáng tin cậy cần định danh ổn định, ownership có thể xác minh và metadata có freshness rõ ràng. Khi duplicate được phát hiện bằng bằng chứng phù hợp, orphan được giao xử lý và dữ liệu cũ được đồng bộ từ nguồn có thẩm quyền, service catalog mới có thể hỗ trợ tìm kiếm, self-service, policy và vận hành mà không làm người dùng dựa vào thông tin sai lệch.
