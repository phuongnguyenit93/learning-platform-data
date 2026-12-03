# Thiết kế rollback an toàn

Trong hệ thống đang phục vụ người dùng, một bản phát hành lỗi có thể làm tăng tỷ lệ lỗi, làm sai dữ liệu hoặc vô tình mở rộng quyền truy cập. Rollback là khả năng đưa **hành vi của hệ thống** trở về một trạng thái đã được xác minh để hạn chế tác động. Tuy nhiên, việc đưa mã nguồn về phiên bản cũ không tự động đưa cơ sở dữ liệu, cấu hình, hàng đợi, phiên đăng nhập hay các giao dịch bên ngoài về trạng thái cũ.

Thiết kế rollback an toàn là một phần của **resilience và recovery**: hệ thống cần dừng được thay đổi nguy hiểm, khôi phục dịch vụ trong giới hạn thời gian cho phép, bảo toàn dữ liệu và tiếp tục tuân thủ chính sách bảo mật. Thiết kế này cũng vận dụng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **phân định ranh giới tin cậy** và **giảm bề mặt tấn công** trước khi triển khai.

> Quy tắc cốt lõi: chỉ quay về trạng thái **được biết là an toàn, tương thích và có thể kiểm chứng**. Một phiên bản cũ có thể hoạt động ổn định nhưng vẫn không an toàn nếu chứa lỗ hổng, đọc sai schema hiện tại hoặc làm mất bản ghi phát sinh sau khi phát hành.

## 1. Mục tiêu học tập và phạm vi

Sau bài này, người học có thể:

1. Phân biệt rollback mã ứng dụng, cấu hình, lưu lượng, dữ liệu và thao tác nghiệp vụ; chọn cơ chế phù hợp cho từng loại thay đổi.
2. Xác định các bất biến cần giữ nguyên khi rollback: tính toàn vẹn, quyền truy cập, khả năng truy vết, quan hệ tham chiếu và tác dụng nghiệp vụ đã hoàn tất.
3. Thiết kế đường quay lui trước khi phát hành, gồm phiên bản mục tiêu, giới hạn tương thích, tín hiệu kích hoạt, người phê duyệt và cách kiểm tra.
4. Áp dụng triển khai tăng dần, feature flag, mẫu expand–migrate–contract, idempotency và thao tác bù trừ để giới hạn phạm vi lỗi.
5. Xây dựng runbook có điểm dừng, cơ chế chống thao tác đồng thời, bằng chứng kiểm toán và tiêu chí tuyên bố khôi phục thành công.

**Phạm vi ví dụ xuyên suốt:** một dịch vụ checkout xử lý đơn hàng, gọi nhà cung cấp thanh toán, ghi cơ sở dữ liệu quan hệ, phát sự kiện cho dịch vụ kho và sử dụng cấu hình do hệ thống triển khai quản lý. Hệ thống giả định có ít nhất hai vùng triển khai hoặc nhiều nhóm máy, có kiểm tra sức khỏe độc lập và có bản phát hành đã được đánh dấu an toàn. Mọi ngưỡng số trong ví dụ chỉ để minh họa; khi vận hành phải lấy từ SLO, tải và rủi ro thực tế.

## 2. Rollback thực sự quay lại điều gì?

### 2.1. Phân biệt các lớp trạng thái

Một bản phát hành có thể đồng thời thay đổi nhiều lớp, và mỗi lớp có một vòng đời khác nhau:

| Lớp | Ví dụ | Có thể quay lui bằng cách nào? | Rủi ro cần kiểm tra |
|---|---|---|---|
| Lưu lượng | Chuyển 10% request sang bản mới | Định tuyến về nhóm cũ đã kiểm tra | Session, kết nối lâu, cache và yêu cầu đang xử lý |
| Mã ứng dụng | Checkout v42 → v41 | Triển khai lại artifact v41 theo digest cố định | v41 có đọc được dữ liệu do v42 tạo không? |
| Cấu hình và cờ tính năng | Bật quy tắc tính phí mới | Tắt cờ hoặc áp dụng cấu hình phiên bản trước | Cờ có vô tình vô hiệu hóa kiểm soát bảo mật? |
| Hạ tầng | Thay policy mạng, IAM, gateway | Áp dụng khai báo hạ tầng đã kiểm chứng | Quyền cũ có quá rộng hay tài nguyên mới đã phát sinh? |
| Schema dữ liệu | Thêm cột, đổi kiểu, xóa bảng | Ưu tiên schema tương thích ngược; phục hồi có kiểm soát khi bắt buộc | Dữ liệu mới có bị mất hoặc đọc sai không? |
| Dữ liệu nghiệp vụ | Tạo đơn, ghi sổ, hoàn tiền | Sửa tiến hoặc nghiệp vụ bù trừ có kiểm toán | Không thể coi thao tác bên ngoài là chưa từng xảy ra |
| Sự kiện/hàng đợi | Thông điệp đã được gửi và xử lý | Deduplication, replay có kiểm soát, bù trừ | Xử lý hai lần, đảo thứ tự hoặc phát lại độc hại |
| Khóa và phiên | Đổi khóa ký token, rotation secret | Bộ khóa theo phiên bản và quy trình chuyển đổi | Token cũ, rò rỉ khóa và hiệu lực thu hồi |

Có ba khái niệm cần tách biệt:

- **Rollback:** đưa một thành phần hoặc hành vi về phiên bản đã kiểm chứng.
- **Roll forward:** phát hành bản sửa mới tương thích với trạng thái dữ liệu hiện tại; đôi khi đây là lựa chọn duy nhất an toàn.
- **Restore/recovery:** khôi phục dữ liệu hoặc năng lực hệ thống từ bản sao lưu, bản sao khác hoặc nhật ký; có thể liên quan đến mất dữ liệu trong phạm vi RPO.

Một thao tác rollback thành công về mặt kỹ thuật vẫn có thể gây sự cố nếu làm phát sinh sai lệch ở lớp khác.

### 2.2. RTO, RPO và điểm dừng

**RTO (Recovery Time Objective)** là mục tiêu thời gian khôi phục năng lực dịch vụ. **RPO (Recovery Point Objective)** là giới hạn mất dữ liệu có thể chấp nhận khi thực hiện khôi phục dữ liệu. Chúng không phải là cùng một đại lượng và không có nghĩa rollback nào cũng được phép mất dữ liệu.

Ví dụ, checkout có RTO 15 phút và RPO gần bằng 0 đối với giao dịch đã xác nhận. Trong tình huống này, chuyển lưu lượng về bản ứng dụng tương thích có thể đáp ứng mục tiêu, nhưng khôi phục toàn bộ database từ snapshot 10 phút trước có thể làm mất bản ghi đơn hàng và vi phạm RPO.

Thiết kế phải chỉ rõ lúc nào cần **dừng thay đổi mới**, lúc nào tạm chuyển sang **chế độ suy giảm an toàn** (chẳng hạn cho phép đọc trạng thái đơn nhưng khóa thao tác thanh toán mới), và lúc nào buộc phải chuyển sang quy trình xử lý sự cố thay vì rollback tự động.

## 3. Mô hình đe dọa và ranh giới tin cậy của đường rollback

Rollback là một thao tác có đặc quyền cao: nó thay mã chạy, cấu hình, chính sách truy cập và đôi khi dữ liệu. Vì vậy, chính đường rollback cũng có thể trở thành mục tiêu tấn công.

Các tác nhân cần xét gồm người dùng cuối, dịch vụ đối tác, tiến trình ứng dụng bị chiếm quyền, tài khoản vận hành, pipeline CI/CD, hệ thống quản lý khóa, bộ điều khiển triển khai và nguồn dữ liệu quan sát. Tín hiệu cảnh báo từ ứng dụng là **đầu vào**, chưa phải lệnh đáng tin cậy để thay đổi production.

~~~mermaid
flowchart LR
    A[Người dùng và đối tác] --> B[Gateway / service đang phục vụ]
    B --> C[Cơ sở dữ liệu và event bus]
    B --> D[Telemetry]
    D --> E[Đánh giá tín hiệu và chính sách]
    O[Người vận hành được ủy quyền] --> F[Phê duyệt / break-glass]
    E --> G[Release controller]
    F --> G
    H[Kho artifact bất biến và đã xác minh] --> G
    G --> I[Thay đổi cấu hình / điều phối]
    I --> B
    G --> J[Audit log chống sửa đổi]
~~~

Các ranh giới cần chỉ rõ trong thiết kế:

1. **Ứng dụng → telemetry:** tiến trình đang lỗi hoặc bị xâm nhập có thể tạo số liệu giả. Kết hợp tín hiệu từ gateway, probe bên ngoài, giao dịch tổng hợp, cơ sở dữ liệu và ứng dụng; giới hạn tốc độ kích hoạt để tránh rollback liên tục.
2. **Telemetry → quyết định:** chỉ các điều kiện đã khai báo được phép kích hoạt rollback tự động. Các hành động rủi ro cao phải có phê duyệt của người được ủy quyền.
3. **Controller → artifact:** chỉ chọn phiên bản trong danh sách cho phép, xác minh chữ ký hoặc nguồn gốc và đối chiếu digest; không tải một nhãn mutable như latest mà không xác thực.
4. **Controller → production:** quyền triển khai tách khỏi quyền đọc dữ liệu nhạy cảm hoặc thay chính sách IAM. Dùng quyền tối thiểu, phạm vi dịch vụ rõ ràng và credential ngắn hạn.
5. **Production → audit:** bản ghi hành động phải đi tới nơi mà tài khoản triển khai không thể tự ý xóa hoặc sửa, có correlation ID và danh tính người/phần mềm kích hoạt.

**Các kịch bản tấn công:** kẻ tấn công làm giả cảnh báo để ép hệ thống quay về phiên bản có lỗ hổng; chiếm tài khoản CI/CD để thay digest; chạy hai rollback đồng thời làm cấu hình bị đảo qua lại; sửa feature flag để bỏ kiểm tra quyền; lợi dụng phục hồi dữ liệu để tái kích hoạt token đã bị thu hồi. Thiết kế phải chặn hoặc giảm thiểu từng đường đi này, thay vì mặc định rằng khôi phục luôn là hành động đáng tin cậy.

## 4. Bất biến cần bảo toàn trước và sau rollback

**Bất biến** là điều luôn phải đúng, kể cả trong lúc một phần hệ thống đang chạy bản mới và một phần chạy bản cũ. Đây là tiêu chuẩn đánh giá an toàn, cao hơn tiêu chí đơn giản “trang web đã lên lại”.

| Nhóm | Bất biến minh họa | Cách kiểm tra |
|---|---|---|
| Xác thực/ủy quyền | Không request nào được bỏ qua xác thực hoặc kiểm tra quyền | Negative test, policy probe, kiểm tra audit |
| Tiền và đơn hàng | Một lệnh thanh toán chỉ tạo tối đa một lần ghi nhận hợp lệ | So khớp idempotency key, gateway và sổ cái |
| Tính toàn vẹn | Tổng tiền, đơn vị tiền tệ, trạng thái đơn nhất quán giữa các dịch vụ | Reconciliation, ràng buộc DB, đối soát |
| Tính sẵn sàng | Chỉ định tuyến đến instance đã sẵn sàng và hợp lệ | Readiness, synthetic transaction, error budget |
| Truy vết | Mọi thay đổi production có chủ thể, thời điểm, phiên bản trước/sau | Audit log bất biến, release ID |
| Dữ liệu mới | Bản cũ không được xóa hoặc diễn giải sai dữ liệu mới | Compatibility test với dữ liệu thực tế được ẩn danh |
| Khả năng thu hồi | Tài khoản, token hoặc khóa đã bị thu hồi không có hiệu lực trở lại | Auth regression và kiểm tra revocation list |

Cần phân biệt hai bất biến thường bị nhầm: **“không ghi dữ liệu sai mới”** và **“dữ liệu đã ghi đều đúng”**. Rollback bản ứng dụng có thể đạt điều thứ nhất nhưng không sửa được dữ liệu đã bị ghi sai. Khi bất biến thứ hai đã bị phá vỡ, phải có bước đối soát và sửa dữ liệu riêng.

Đặt mục tiêu cho mỗi mức suy giảm: trong trường hợp không xác minh được tính toàn vẹn, hệ thống có thể đóng thao tác ghi mới, chuyển vào trạng thái chỉ đọc hoặc yêu cầu xét duyệt thủ công. Chính sách này thể hiện nguyên tắc mặc định an toàn; không được tự động bật một tuyến xử lý thiếu kiểm soát để duy trì lưu lượng.

## 5. Thiết kế đường quay lui trước khi phát hành

Không nên chờ sự cố mới xác định phiên bản “trước đó”. Mỗi release cần có **hợp đồng rollback** hoặc thông tin tương đương trong release manifest.

### 5.1. Hợp đồng rollback tối thiểu

~~~yaml
release_id: checkout-2026-12-03.42
service: checkout
artifact:
  digest: "sha256:<digest-cua-artifact-v42>"
  provenance_verified: true
previous_known_good:
  release_id: checkout-2026-11-27.41
  digest: "sha256:<digest-cua-artifact-v41>"
compatibility:
  schema_min: 17
  schema_max: 18
  data_format_min: 2
  event_contracts: ["order-created/v3", "payment-recorded/v2"]
  rollback_to_v41_verified_on_schema: 18
safety:
  security_baseline: "approved-baseline-2026-11"
  critical_revocation_state_preserved: true
  flags_must_remain_enabled: ["payment-authz", "audit-write"]
guardrails:
  max_initial_traffic_percent: 5
  require_validated_health: true
  automatic_actions: ["stop-rollout", "route-traffic-back"]
  manual_approval_for: ["data-restore", "schema-down-migration"]
references:
  runbook: "internal://runbooks/checkout-rollback"
  rehearsal: "drill-checkout-v41-v42"
~~~

Đây là **ví dụ định dạng minh họa**, không phải cấu hình chuẩn của một công cụ cụ thể. Giá trị digest, version, contract và tham chiếu phải được hệ thống phát hành ghi từ bằng chứng thực; không được tự khai là verified chỉ vì người viết manifest muốn thế.

Hợp đồng tối thiểu cần trả lời được:

- Phiên bản mục tiêu cụ thể là artifact nào, đến từ đâu, có bị thu hồi vì lỗ hổng không?
- Version/schema/data contract nào bản cũ đọc và ghi an toàn?
- Những quyền, cờ bảo mật, chứng chỉ và khóa nào phải được giữ nguyên?
- Tín hiệu nào cho phép tự động dừng rollout hoặc chuyển lưu lượng; tín hiệu nào đòi hỏi phê duyệt?
- Bằng chứng nào cho phép tuyên bố hệ thống đã khôi phục, và ai nhận trách nhiệm đối soát dữ liệu?

### 5.2. Version pinning và lưu giữ bản an toàn

Lưu artifact theo digest bất biến; duy trì tối thiểu một bản **known good** đã qua kiểm tra tương thích và quét bảo mật. Không đồng nhất “release trước” với “release an toàn”: bản trước có thể đã hết hỗ trợ, vi phạm chính sách mới hoặc vẫn phụ thuộc vào khóa bị thu hồi.

Phải bảo đảm còn khả năng truy xuất image/binary, cấu hình có phiên bản, migration history, các secret reference hợp lệ và metadata kiểm thử. Khả năng khôi phục chỉ tồn tại khi toàn bộ chuỗi phụ thuộc còn hoạt động, không chỉ khi image cũ còn trong registry.

### 5.3. Cửa sổ tương thích

Gọi N là bản hiện tại và N−1 là bản quay lui. Nếu N tạo dữ liệu mà N−1 không đọc được, rollback ứng dụng có thể làm lỗi trầm trọng hơn. Cần kiểm tra tối thiểu:

| Tình huống | N−1 có đọc được? | N−1 có ghi an toàn? | Hành động phù hợp |
|---|---|---|---|
| N chỉ thêm cột nullable, N−1 bỏ qua | Có | Có | Rollback ứng dụng khả thi |
| N ghi giá trị enum mới, N−1 không nhận biết | Không chắc | Không chắc | Chặn giá trị mới hoặc phát hành bản tương thích |
| N đã xóa cột N−1 bắt buộc | Không | Không | Roll forward hoặc phục hồi schema có kiểm soát |
| N đã ghi giao dịch bên ngoài | Không thể “hoàn tác” bằng mã cũ | Phụ thuộc idempotency | Bù trừ và đối soát nghiệp vụ |
| N thay cách ký/kiểm token | Phụ thuộc key rotation | Phụ thuộc chính sách thu hồi | Chọn bản tương thích hoặc sửa tiến |

Chỉ xác nhận compatibility bằng test thực tế; hai phiên bản chạy được trên một schema không đủ chứng minh việc đọc/ghi song song an toàn.

## 6. Giới hạn tác động bằng phát hành tăng dần

Thiết kế rollout tốt làm giảm lượng việc phải rollback và giúp quyết định ít mơ hồ hơn. Trình tự tham khảo:

1. Kiểm tra artifact, nguồn gốc, chữ ký, policy và mức tương thích; chụp trạng thái release hiện hành.
2. Chạy test tự động trên môi trường tương đương, đặc biệt negative security test và kịch bản rollback.
3. Triển khai canary nhỏ, chỉ nhận lưu lượng và nhóm dữ liệu phù hợp; quan sát cả chỉ số bảo mật và tính đúng nghiệp vụ.
4. Mở rộng dần đến 10%, 25%, 50%, 100% **chỉ khi** đủ số lượng request và cửa sổ quan sát; các tỷ lệ là ví dụ, không phải khuyến nghị cố định.
5. Giữ đủ năng lực phục vụ của nhóm known-good trong thời gian rollback window; không xóa ngay hạ tầng cũ.
6. Chỉ contract schema hoặc xóa đường tương thích khi hết cửa sổ quay lui và có bằng chứng không còn consumer cũ.

**Canary** phù hợp khi các request tương đối độc lập và dữ liệu chịu được nhiều phiên bản cùng vận hành. **Blue/green** phù hợp khi cần chuyển traffic nguyên nhóm, nhưng vẫn phải xử lý session, cache và cơ sở dữ liệu chung. **Feature flag** phù hợp với thay đổi hành vi độc lập khỏi binary; cờ cần có owner, ngày hết hạn và được kiểm thử ở cả hai giá trị.

Tách riêng **cờ sản phẩm** khỏi **cờ kiểm soát bảo mật**. Không cho rollback tự động tắt authentication, authorization, audit hoặc giới hạn chống lạm dụng. Nếu tính năng mới không hoạt động được khi bật các kiểm soát đó, cần dừng tính năng thay vì nới policy.

### 6.1. Thứ tự chuyển traffic có kiểm soát

Một cơ chế định tuyến cần bảo đảm các instance nhận request đã qua readiness và kiểm tra hợp đồng phụ thuộc; đồng thời ngừng đưa request mới vào canary lỗi, cho xử lý đang chạy hoàn tất trong thời hạn an toàn, rồi mới thu hồi instance. Đối với request thanh toán, tránh retry mù khi chưa biết kết quả phía nhà cung cấp.

Các phiên hoặc request dài phải có chính sách drain, retry và idempotency; chỉ nhìn tỷ lệ HTTP 200 tại load balancer có thể bỏ sót giao dịch đang hoàn tất bất đồng bộ.

## 7. Rollback cơ sở dữ liệu: expand–migrate–contract

Schema dữ liệu thường sống lâu hơn tiến trình ứng dụng. Vì vậy, thiết kế các migration **tiến hóa tương thích** ngay từ đầu. Không đặt kỳ vọng rằng có thể đảo ngược mọi câu lệnh DDL một cách an toàn.

### 7.1. Bốn giai đoạn

Giả sử bảng đơn hàng đang dùng cột status; phiên bản mới muốn dùng payment_state để diễn đạt trạng thái thanh toán rõ ràng hơn.

**Giai đoạn A — Expand:** thêm cấu trúc mới nhưng giữ nguyên cấu trúc mà bản cũ cần.

~~~sql
-- Ví dụ PostgreSQL; thực thi qua migration được quản lý.
ALTER TABLE orders
  ADD COLUMN IF NOT EXISTS payment_state TEXT NULL;

-- Tạo ràng buộc phù hợp từng hệ thống sau khi khảo sát dữ liệu hiện hữu.
-- Không DROP cột status tại giai đoạn này.
~~~

**Giai đoạn B — Migrate:** backfill theo lô nhỏ, có checkpoint và giám sát khóa/IO; bảo đảm xử lý được trường hợp có ghi đồng thời. Có thể dùng cách đọc mới với fallback hoặc chiến lược dual-write được thiết kế có đối soát. Dual-write không tự bảo đảm atomicity giữa các hệ thống.

~~~text
for each bounded_batch of orders missing payment_state:
    compute value from authoritative status using versioned mapping
    update only rows satisfying expected state/version
    record progress and conflicting rows
    reconcile before advancing
~~~

**Giai đoạn C — Switch:** khi dữ liệu đủ và các consumer mới tương thích, chuyển dần đọc sang trường mới. Trong cửa sổ quay lui, bản cũ phải tiếp tục đọc được và không bị dữ liệu mới làm sai nghĩa.

**Giai đoạn D — Contract:** chỉ xóa status và đường tương thích sau khi xác minh không còn bản cũ hoặc consumer nào cần, thời gian quay lui đã hết và kế hoạch recovery đã được phê duyệt. Đây là điểm **không thể rollback ứng dụng tùy ý** về trước.

### 7.2. Down migration nguy hiểm ở đâu?

Việc đảo ALTER TABLE ADD COLUMN bằng DROP COLUMN có thể hợp lệ với cột chưa sử dụng; nhưng nếu đã chứa dữ liệu quan trọng, DROP làm mất dữ liệu. Việc đổi tên cột, sửa kiểu, gộp bảng, mã hóa lại, thay enum và xóa ràng buộc có thể không đảo được hoàn toàn hoặc làm mất ngữ nghĩa.

Vì vậy:

- Mỗi migration có phân loại **reversible**, **conditionally reversible** hoặc **irreversible** cùng điều kiện rõ ràng.
- DDL được kiểm tra khóa, transaction, thời gian thực thi và tính chất riêng của DB engine; không mặc định mọi DDL đều atomic.
- Nếu cần restore từ backup, trước hết phục hồi trong **môi trường cô lập** để kiểm tra và chọn dữ liệu; không chép đè production khi còn giao dịch mới.
- Với sai lệch logic, ưu tiên sửa tiến và đối soát từng bản ghi, có ghi nhận vết sửa, hơn là đảo toàn bộ dữ liệu.

### 7.3. Kiểm tra tương thích hai chiều

Thực hiện bộ kiểm thử ít nhất bốn trường hợp:

| Trường hợp | Câu hỏi cần chứng minh |
|---|---|
| Bản cũ đọc dữ liệu bản cũ tạo | Đường hiện tại còn đúng không? |
| Bản mới đọc dữ liệu bản cũ tạo | Có đọc được dữ liệu chưa backfill không? |
| Bản cũ đọc dữ liệu bản mới tạo | Sau rollback có lỗi hoặc diễn giải sai không? |
| Hai bản ghi xen kẽ | Dữ liệu có nhất quán và migration có an toàn không? |

Các kiểm thử này cần bao phủ dữ liệu rỗng, ngoại lệ, enum lạ, unicode, giá trị lớn, timestamp, phiên bản API và trường hợp tranh chấp ghi; dữ liệu kiểm thử phải được khử nhạy cảm.

## 8. Trạng thái phân tán và tác dụng bên ngoài

### 8.1. Không thể đảo một giao dịch đã hoàn thành chỉ bằng rollback code

Sau khi checkout v42 đã gửi yêu cầu thu tiền đến cổng thanh toán, bản v41 không thể xóa sự kiện đó khỏi thế giới bên ngoài. Nếu retry lại chỉ vì ứng dụng chưa nhận response, người mua có nguy cơ bị thu hai lần.

Dùng **idempotency key** ổn định theo *lệnh nghiệp vụ*, không tạo khóa mới mỗi lần retry. Bên nhận cần lưu kết quả đã xử lý; khi client gửi lại cùng khóa và cùng nội dung, trả cùng kết quả hoặc trạng thái đã biết. Một khóa với payload khác phải bị phát hiện và từ chối theo contract.

~~~text
function requestPayment(order, commandId):
    requireAuthorized(order.customer, order)
    assert(order.amount and order.currency are validated)

    existing = paymentCommandStore.find(commandId)
    if existing exists:
        assert(existing.fingerprint == fingerprint(order))
        return existing.storedOrPendingResult

    reserveCommandIdAtomically(commandId, fingerprint(order))
    enqueuePaymentRequestUsingTransactionalOutbox(commandId, order)
    return PENDING

worker:
    sendToProvider(commandId, order)
    persistConfirmedProviderResult(commandId, providerReference)
    publishPaymentRecordedEventOnceLogically(commandId)
~~~

Mẫu trên là **pseudocode kiến trúc**. Chỉ lưu idempotency key trong bộ nhớ tiến trình không đủ; cần lưu bền vững, ràng buộc duy nhất và xử lý crash giữa các bước. “Publish once logically” nghĩa là consumer có thể nhận sự kiện nhiều lần nhưng xử lý hiệu ứng nghiệp vụ một lần bằng deduplication; mạng phân tán không bảo đảm tự nhiên exactly-once xuyên mọi dịch vụ.

### 8.2. Outbox, inbox, replay và bù trừ

- **Transactional outbox:** ghi dữ liệu nghiệp vụ và ý định phát sự kiện trong cùng transaction DB; worker chuyển tiếp từ outbox với cơ chế retry và quan sát backlog.
- **Inbox/deduplication:** consumer lưu event ID đã xử lý, áp dụng unique constraint hoặc state machine có version để chống phát lại.
- **Ordering:** chỉ áp dụng cập nhật khi version hoặc sequence hợp lệ; không nhận sự kiện cũ ghi đè trạng thái mới.
- **Compensation/saga:** nếu nghiệp vụ cần hủy một hiệu ứng đã xảy ra, thực hiện lệnh bù trừ riêng (ví dụ yêu cầu hoàn tiền) với quyền hạn, giới hạn và kiểm toán tương ứng. Bù trừ không luôn khôi phục chính xác tình trạng ban đầu: hoàn tiền có thể mất phí và cần xác nhận của đối tác.

Không xóa hàng đợi để “làm sạch lỗi” nếu chưa đánh giá có lệnh nghiệp vụ hợp lệ chưa được xử lý; thay vào đó kiểm kê message, phân loại, cách ly poison message, xử lý lại theo khóa định danh và đối soát.

### 8.3. Cache, session và client

Rollback một API có thể gặp client mới giữ field hoặc token mà bản cũ không hiểu. Cần phiên bản hóa API/event, kiểm tra cache invalidation theo key namespace và TTL, lập kế hoạch session drain. Không reset toàn bộ session hay khóa ký vô điều kiện khi rollback; cũng không cho phép key cũ đã bị thu hồi hoạt động trở lại.

## 9. Chính sách quyết định: dừng, rollback hay roll forward?

Không mọi tín hiệu xấu đều dẫn tới cùng một hành động. Cần xác định **mức rủi ro**, **tính đảo ngược** và **bằng chứng hiện có** trước khi điều khiển production.

| Tình huống | Phản ứng đầu tiên | Hướng xử lý khả thi |
|---|---|---|
| Canary tăng lỗi HTTP, chưa ghi dữ liệu mới | Dừng tăng traffic, xác nhận probe | Chuyển traffic về known-good, đánh giá nguyên nhân |
| Feature mới sai kết quả nhưng kiểm soát bảo mật vẫn ổn | Tắt cờ tính năng đã kiểm thử | Đối soát dữ liệu, sau đó sửa tiến |
| Bản mới đã ghi enum mà bản cũ không hiểu | Dừng ghi loại dữ liệu mới | Roll forward bản tương thích hoặc rollback có điều kiện |
| Phát hiện lỗ hổng ở bản đang chạy | Cô lập và đánh giá mức khai thác | Chọn bản đã vá/known-safe, thu hồi thông tin xác thực nếu cần |
| Bản cũ chứa lỗ hổng nghiêm trọng đã biết | Không chọn bản cũ làm đích | Feature kill switch, sửa tiến, chế độ suy giảm an toàn |
| Dữ liệu bị xóa hoặc mã hóa sai | Dừng thao tác phá hủy, giữ chứng cứ | Recovery có RPO/đối soát, không auto restore |
| Telemetry thiếu hoặc mâu thuẫn | Đóng băng rollout | Xác minh độc lập; áp dụng chính sách bảo vệ đã định |
| Cảnh báo thất thường gây chuyển đi/chuyển lại | Khóa thao tác release và điều tra | Hysteresis/cooldown, canary mới sau xác minh |

**Ưu tiên:** bảo toàn dữ liệu và kiểm soát bảo mật; giới hạn tác động; khôi phục luồng phục vụ thích hợp; rồi mới tối ưu hóa thời gian. Nếu rollback tạo rủi ro lớn hơn, chế độ chỉ đọc hay bản sửa tiến có thể là phương án an toàn hơn.

## 10. Bộ điều khiển rollback như một state machine

Một hệ thống tự động cần quản lý trạng thái rõ ràng, tránh hai tác nhân thực hiện thao tác xung đột. Ví dụ state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Deploying: phê duyệt release
    Deploying --> Observing: canary đạt readiness
    Observing --> Promoted: đủ bằng chứng
    Observing --> Paused: vượt ngưỡng/thiếu tín hiệu
    Paused --> RollingBack: target hợp lệ, đủ quyền
    Paused --> Mitigating: rollback không tương thích
    RollingBack --> Verifying: chuyển traffic hoàn tất
    Verifying --> Recovered: bất biến và SLI đạt
    Verifying --> Mitigating: không đạt kiểm tra
    Mitigating --> Verifying: sửa tiến hoặc khôi phục
    Promoted --> [*]
    Recovered --> [*]
~~~

Mỗi chuyển trạng thái phải ghi **release ID, generation/fencing token, actor, lý do, bằng chứng, thời điểm và kết quả**. Phát hành và rollback cùng một dịch vụ cần khóa điều phối hoặc điều kiện compare-and-swap để tránh người thứ hai triển khai chồng lên. Có thể có nhiều request rollback, nhưng phải chỉ có một quyết định cuối cùng hợp lệ cho một generation.

~~~text
onIncident(signalBundle, service):
    snapshot = releaseController.readObservedState(service)
    if not policy.isAuthorizedTrigger(signalBundle):
        recordRejectedDecision(reason="untrusted-or-insufficient-signal")
        return HOLD

    lock = acquireFencedLease(service, expectedGeneration=snapshot.generation)
    if lock.failed:
        return RETRY_AFTER_RECONCILIATION

    try:
        freezePromotionAndNewWritesIfRequired(service)
        target = catalog.lookupApprovedKnownGood(service)
        assert verifySignatureAndDigest(target)
        assert target.securityBaselineIsAcceptable
        assert compatible(target, currentSchema, eventContracts, keyState)

        risk = classifyStateAndExternalSideEffects()
        if risk.requiresHumanApproval:
            return PAUSED_FOR_APPROVAL_WITH_SAFE_GUARDS

        routeAwayFromFaultyInstances()
        deployOrSelectTarget(target, fencedLease=lock)
        verifyReadinessAndSecurityInvariants()
        verifyBusinessTransactionsAndDependencies()
        if not allRequiredChecksPass():
            enterPredefinedSafeMode()
            escalateIncident()
            return MITIGATING

        recordRecoveredWithEvidence()
        return RECOVERED
    finally:
        releaseLeaseIfOwner(lock)
~~~

Đây là ví dụ logic. Việc dừng ghi, quyền duyệt, timeout, kiểm tra trạng thái thực tế và giải quyết rollback bị gián đoạn phải được cụ thể hóa theo nền tảng. **Không được** ghi trạng thái RECOVERED chỉ vì API đổi image thành công; cần bằng chứng ở bước verification.

### 10.1. Chống rollback loop

Khi lỗi quan sát dao động quanh ngưỡng, hệ thống có thể lặp lại rollout và rollback, gây mất ổn định. Dùng khoảng quan sát tối thiểu, đủ volume, hysteresis, cooldown, giới hạn số hành động trong một khoảng thời gian và yêu cầu điều tra trước khi triển khai lại bản đã thất bại.

Khi mất controller hoặc mất khóa lease, đối tượng đang thi hành cần dừng thao tác mới, để reconciling controller xác nhận desired state/observed state và fencing token. Cơ chế “cứ retry lệnh cũ” có thể ghi đè một quyết định mới hơn.

## 11. Tín hiệu và tiêu chí xác minh

Chỉ số phải vừa phản ánh **khả dụng**, vừa phản ánh **tính đúng và an toàn**. Không cho một đường sức khỏe duy nhất quyết định khôi phục.

| Nhóm | Tín hiệu cụ thể | Giới hạn |
|---|---|---|
| Availability | Tỷ lệ lỗi 5xx, timeout, p95/p99 latency | Có thể bình thường dù nghiệp vụ ghi sai |
| Business correctness | Tỷ lệ đơn bị lệch tổng, thanh toán trùng, giao dịch pending quá hạn | Thường cần đối soát bất đồng bộ |
| Security | Tỷ lệ từ chối quyền, probe chống truy cập chéo tenant, policy drift | Phải kiểm tra cả trường hợp đáng lẽ bị từ chối |
| Data integrity | Constraint violations, checksum theo tập mẫu, event lag, reconciliation difference | Không chỉ đếm số record |
| Dependency | Cổng thanh toán, DB, cache, queue, secret provider | Phân biệt sự cố toàn hệ thống với canary |
| Control plane | Audit event, signature verification, generation mismatch | Có thể xác định thao tác giả mạo hoặc triển khai chồng |

Ví dụ guardrail: trong canary đạt đủ lượng giao dịch, nếu tỷ lệ thanh toán lỗi cao hơn baseline một mức đã được định nghĩa và synthetic payment xác nhận lỗi, controller dừng tăng traffic. Điều kiện chuyển traffic về bản cũ chỉ chạy khi compatibility và security gate của target đều đạt. Ngưỡng và cách kết hợp tín hiệu phải được duyệt theo SLO thật, tránh quy tắc sai do sample nhỏ.

Cần có ba bộ kiểm tra độc lập:

1. **Trước rollback:** phiên bản đích và schema tương thích; đủ khả năng phục vụ; audit và quyền điều khiển sẵn sàng; có đường xử lý giao dịch đang chạy.
2. **Trong rollback:** không có request mới đi vào instance đã cách ly; hàng đợi và retry được giám sát; không xuất hiện sai lệch dữ liệu hay policy; controller không chồng generation.
3. **Sau rollback:** synthetic transaction và negative authorization test đạt; chỉ số phục hồi ổn định qua cửa sổ quan sát; đối soát các đơn phát sinh trong thời điểm chuyển đổi; nhật ký ghi đầy đủ.

Khi các kiểm tra chưa đầy đủ, trạng thái phải là **mitigating/monitoring**, không tuyên bố đã hồi phục hoàn toàn.

## 12. Runbook thực thi trong sự cố

Runbook phải có người sở hữu, phạm vi áp dụng, lối vào an toàn và điểm dừng. Một cấu trúc có thể triển khai cho checkout:

### Bước 0 — Phát hiện và phân loại

Ghi incident ID, release ID, mốc phát sinh, dịch vụ chịu ảnh hưởng, tỉ lệ lỗi, tính đúng dữ liệu và bằng chứng từ nhiều nguồn. Phân biệt lỗi của release với lỗi dịch vụ phụ thuộc. Bảo toàn log và trace cần thiết; tuân thủ chính sách dữ liệu nhạy cảm.

### Bước 1 — Khoanh vùng và đóng băng

Dừng promotion, khóa release generation hiện tại, đặt giới hạn traffic cho canary, ngừng các thao tác ghi có nguy cơ gây hỏng thêm. Duy trì các kiểm soát authz, audit, rate limit và chống gian lận. Xác nhận người chịu trách nhiệm incident và người vận hành rollback.

### Bước 2 — Đánh giá điều kiện quay lui

Đọc hợp đồng rollback, đối chiếu schema, event contract, key rotation và security baseline. Kiểm tra artifact target theo digest và chữ ký; đối chiếu revocation/sự cố đã biết. Nếu có thao tác dữ liệu hoặc hạ tầng khó đảo, cần phê duyệt theo mức rủi ro.

### Bước 3 — Thực hiện thay đổi nhỏ nhất

Ưu tiên dừng feature flag hoặc chuyển traffic ra khỏi canary nếu đủ giảm thiểu rủi ro. Khi phải đổi artifact, áp dụng đúng phiên bản và cấu hình đã kiểm chứng; tránh khôi phục tùy tiện IAM, khóa hoặc database. Thực hiện drain và xử lý request đang bay theo policy.

### Bước 4 — Kiểm tra đa lớp

Kiểm tra health, transaction tổng hợp, đường lỗi/đường từ chối quyền, backlog, trạng thái thanh toán và data reconciliation. Theo dõi trong cửa sổ đủ dài để phát hiện lỗi trễ hoặc consumer chạy bất đồng bộ.

### Bước 5 — Đóng sự cố có điều kiện

Chỉ chuyển sang RECOVERED khi các điều kiện đã khai báo đạt. Nếu còn đơn cần đối soát, ghi rõ trạng thái **dịch vụ đã ổn định nhưng còn công việc khắc phục dữ liệu**. Giữ đủ audit trail và phiên bản triển khai thực tế để phục vụ điều tra.

### Bước 6 — Học từ sự cố

Lập post-incident review với thời điểm phát hiện, thời gian đến quyết định, tổng thời gian khôi phục, tác động dữ liệu, nguyên nhân, điểm thiếu của kiểm thử và thay đổi cần bổ sung vào release contract hoặc runbook. Rèn luyện bằng drill định kỳ.

**Phân quyền khuyến nghị theo chức năng:** bộ điều khiển có thể tạm dừng promotion và chuyển traffic theo policy; on-call được phép rollback ứng dụng đã được duyệt; thay đổi dữ liệu, IAM và recovery quy mô lớn cần vai trò chuyên trách cùng phê duyệt phù hợp. Cơ chế break-glass phải có thời hạn, lý do, kiểm toán riêng và rà soát sau sử dụng.

## 13. Cấu hình, hạ tầng và bí mật khi quay lui

Rollback có thể thất bại khi mã cũ và cấu hình hiện hành bị lệch. Ví dụ, ứng dụng v41 dùng endpoint API cũ hoặc yêu cầu credential đã bị xoay vòng. Vì vậy cấu hình cần có version hoặc contract và được kiểm tra cùng release.

### 13.1. Infrastructure as Code

Thay đổi hạ tầng có thể tạo tài nguyên hoặc thay trạng thái ngoài quản lý khai báo. Quay lại một commit IaC không có nghĩa trạng thái cloud tự trở về tương ứng: state, drift, dữ liệu trên volume, tài nguyên tạo mới và quyền cấp cho hệ thống khác vẫn tồn tại.

Trước khi áp dụng hạ tầng cũ, kiểm tra plan/diff, tác động xóa dữ liệu, security group/firewall, IAM bindings, DNS TTL và các thay đổi không thể đảo. Không chấp nhận plan có lệnh xóa tài nguyên chứa dữ liệu chỉ để đưa code về trạng thái cũ.

### 13.2. Secret và khóa mật mã

Phải phân biệt quay lui **tham chiếu khóa đang được phép dùng** với tái kích hoạt **khóa đã bị thu hồi**. Đối với token ký theo key ID, xác minh thời hạn chấp nhận chữ ký cũ, kho khóa và danh sách thu hồi. Không copy secret dạng plaintext vào manifest, log hoặc runbook. Nếu sự cố có khả năng lộ khóa, áp dụng incident response và rotation tương ứng, không quay lại dùng khóa đã lộ.

### 13.3. Thay đổi chính sách bảo mật

Một policy mới có thể chặn nhầm yêu cầu hợp lệ; rollback policy chỉ được phép trong giới hạn baseline đã chấp thuận. Nếu policy cũ cho phép truy cập chéo tenant hoặc bỏ xác thực, cần sửa policy theo hướng vẫn đáp ứng yêu cầu bảo vệ, không quay lại lỗ hổng cũ.

## 14. Ví dụ xuyên suốt: rollback checkout v42

### 14.1. Bối cảnh

- v41 là bản known-good có kiểm thử bảo mật, xử lý cột status và hỗ trợ schema 18.
- v42 thêm cách tính ưu đãi và ghi thêm payment_state, đã qua expand schema; schema 18 vẫn giữ status.
- Cờ new-discount-rule bật cho 5% traffic; payment gateway hỗ trợ idempotency key và lưu provider reference.
- Bản phát hành yêu cầu không thay đổi authentication, authorization, audit và cơ chế xác thực tiền thanh toán.

Sau 12 phút canary, tín hiệu từ gateway và hệ thống đối soát cho thấy một nhóm đơn nhận tổng tiền giảm khác so với tiền gửi tới payment provider. Tỷ lệ lỗi HTTP vẫn bình thường. Vì vậy chỉ xem HTTP 200 sẽ bỏ sót sự cố.

### 14.2. Quyết định và hành động

| Mốc | Thao tác | Mục đích và bằng chứng |
|---|---|---|
| T0 | Đánh dấu incident, đóng băng promotion | Không mở rộng phạm vi |
| T1 | Tắt new-discount-rule qua cờ đã kiểm thử | Dừng phát sinh kết quả sai mới, vẫn giữ authz/audit |
| T2 | Lấy danh sách order ID và payment reference bị ảnh hưởng | Chốt phạm vi đối soát, tránh truy vấn nhạy cảm không cần thiết |
| T3 | Kiểm tra v41 tương thích schema 18 và event format hiện hành | Xác minh đường rollback ứng dụng còn an toàn |
| T4 | Chuyển 5% traffic về v41, drain request v42 | Khôi phục hành vi known-good |
| T5 | Chạy synthetic checkout và negative authz test | Xác minh cả tính khả dụng và bảo mật |
| T6 | Đối soát order amount với provider capture amount | Xác định các bản ghi cần xử lý bù trừ |
| T7 | Phê duyệt refund/adjustment theo quy trình nghiệp vụ | Sửa hậu quả đã xảy ra có kiểm toán |
| T8 | Theo dõi SLI, event lag và reconciliation ổn định | Mới tuyên bố phần phục vụ đã recovered |

### 14.3. Tại sao không restore database trước canary?

Trong 12 phút canary, các request ở v41 vẫn tạo đơn hàng thật. Restore toàn bộ database về snapshot trước đó sẽ xóa đơn hợp lệ của cả hai nhóm. Nó cũng không đảo được khoản đã thu ở cổng thanh toán, tạo nguy cơ mất dấu giao dịch.

Đường an toàn là dừng logic sai, rollback ứng dụng tương thích, giữ dữ liệu đã phát sinh, xác định phần sai bằng query đối soát và xử lý bù trừ. Nếu thông tin dữ liệu bị hủy thật sự, khôi phục bản sao trong vùng cô lập để trích xuất từng record thiếu, có phê duyệt và đối chiếu với external system.

### 14.4. Điều kiện hoàn tất

Báo cáo sau sự cố cần tách: **(a) traffic an toàn**, **(b) hệ thống ghi mới chính xác**, và **(c) tất cả sai lệch dữ liệu cũ đã xử lý**. Có thể kết luận (a), (b) trước (c) nếu công việc đối soát kéo dài, nhưng phải nêu rõ số lượng đang chờ và owner của từng nhóm.

## 15. Các mẫu lỗi thường gặp và cách phòng tránh

| Lỗi thiết kế | Hậu quả | Biện pháp |
|---|---|---|
| Rollback về tag mutable hoặc latest | Chạy binary ngoài dự kiến hoặc bị sửa | Pin digest, verify provenance/chữ ký |
| “Bản trước luôn an toàn” | Khôi phục lỗ hổng đã vá | Security baseline và danh sách artifact được phép |
| Deploy code cũ rồi xóa cột mới | Mất dữ liệu hoặc làm hỏng consumer khác | Expand–migrate–contract, xác minh tương thích |
| Restore DB chung khi chỉ một feature lỗi | Mất giao dịch hợp lệ mới, RPO vượt giới hạn | Flag/traffic rollback, sửa dữ liệu chọn lọc |
| Tự động rollback từ một cảnh báo dễ giả | Kẻ tấn công gây dao động dịch vụ | Đa tín hiệu, policy, cooldown, authz |
| Tắt audit/authz để “phục hồi nhanh” | Bỏ kiểm soát quan trọng trong lúc sự cố | Fail-safe, tách feature flag và security policy |
| Cho hai controller ghi desired state | Race condition, trạng thái không xác định | Lease/fencing generation và reconciliation |
| Chỉ kiểm tra liveness | Bỏ sót lỗi logic và vi phạm quyền | Synthetic flow, negative test, đối soát |
| Retry payment với khóa khác | Thu tiền hoặc xuất kho hai lần | Idempotency bền vững, dedup, outbox |
| Xóa queue để hết backlog | Mất lệnh và dấu vết nghiệp vụ | Quarantine, replay có kiểm soát |
| Không lưu runbook/không diễn tập | Thao tác tùy hứng, vượt RTO | Game day, đo thời gian và gap |
| Đánh dấu khôi phục ngay khi image đổi | Sai lệch còn tồn tại không có owner | Gate phục hồi đa lớp và công việc follow-up |

## 16. Kiểm thử và diễn tập rollback trước production

Một kịch bản rollback chỉ đáng tin khi đã thực hiện được trong môi trường có đặc điểm tương đương và có kiểm soát. Nên có ít nhất các lớp kiểm chứng sau:

### 16.1. Kiểm thử hợp đồng

Kiểm tra N và N−1 trên schema phát hành thực tế, dữ liệu vắng mặt/mới sinh, API và event version, key rotation. Mỗi thay đổi schema không tương thích phải làm test rollback fail sớm hoặc yêu cầu cập nhật chiến lược phục hồi.

### 16.2. Kiểm thử lỗi trong quá trình chuyển đổi

Giả lập instance chết khi drain, controller mất kết nối giữa các bước, write timeout xảy ra sau khi provider đã thực hiện giao dịch, backlog tăng, health signal mất hoặc các phiên bản cùng xử lý một order. Xác nhận retry và reconciliation xử lý được mà không gây hiệu ứng nghiệp vụ lặp.

### 16.3. Kiểm thử bảo mật

Thử tình huống thiếu quyền triển khai, artifact bị thay, signature sai, target đã bị thu hồi, identity của operator hết hạn, cảnh báo giả mạo và cờ cố tắt kiểm soát authz. Kỳ vọng hệ thống từ chối hành động không được phép, ghi audit và giữ trạng thái an toàn.

### 16.4. Diễn tập recovery dữ liệu

Thử restore backup/PITR trong môi trường cô lập, kiểm tra mốc khôi phục và mức mất dữ liệu, tái dựng dữ liệu từ log, đối chiếu với event/partner. Ghi lại RTO/RPO **đo được**, không chỉ tài liệu dự tính.

### 16.5. Tiêu chí pass/fail của drill

Một drill pass khi những điều sau được chứng minh bằng evidence:

- Quyết định rollback có policy và người/quyền thực thi rõ.
- Version target bất biến và hợp lệ; rollback không bỏ qua thay đổi bảo mật bắt buộc.
- Dữ liệu tạo trước, trong và sau chuyển đổi không bị mất hoặc ghi sai; trường hợp ngoài khả năng xử lý có quy trình bù trừ xác định.
- Lưu lượng phục hồi, synthetic flow và negative security test pass trong mục tiêu đã định.
- Audit trail đầy đủ; post-drill xác định được mọi transaction đã chịu tác động.

Nếu một bước cần operator nhập thao tác thủ công, runbook cần chỉ rõ precondition, dấu hiệu thành công, điểm dừng, bằng chứng cần lưu và cách escalation. Không biến “đã chạy lệnh” thành tiêu chí pass.

## 17. Checklist dùng khi review kiến trúc

### 17.1. Trước khi cho phép phát hành

- [ ] Xác định bất biến bảo mật/nghiệp vụ, SLO, RTO, RPO và trạng thái suy giảm an toàn.
- [ ] Có release target theo digest, đã kiểm tra provenance và mức vá bảo mật.
- [ ] Có compatibility matrix giữa application, schema, event, API, cache, secret/key và client.
- [ ] Migration chia giai đoạn; đã nêu rõ bước nào không thể đảo ngược.
- [ ] Canary/feature flag có owner, giới hạn traffic và quy tắc chuyển trạng thái.
- [ ] Controller có least privilege, xác minh policy, khóa phiên bản và audit.
- [ ] Có guardrail đa tín hiệu, điều kiện stop và cooldown để tránh rollback loop.
- [ ] Có chiến lược xử lý in-flight request, payment idempotency, outbox và replay.
- [ ] Có runbook khi auto rollback không còn an toàn.
- [ ] Đã chạy drill, ghi RTO/RPO đo được và kiểm tra negative authorization.

### 17.2. Trong hoặc sau sự cố

- [ ] Đã khoanh vùng release, customer impact, giao dịch bị ảnh hưởng và điều kiện kích hoạt.
- [ ] Có bằng chứng xác minh artifact/schema/secret trước khi rollback.
- [ ] Đã theo dõi data integrity và quyền truy cập xuyên suốt chuyển đổi.
- [ ] Đã phân loại giao dịch cần đối soát hoặc bù trừ, có owner và audit.
- [ ] Khôi phục hoàn tất theo tiêu chí được xác minh, không chỉ theo deployment status.
- [ ] Post-incident review đã cập nhật test, policy và runbook.

## 18. Câu hỏi ôn tập và bài tập tình huống

**Tình huống A — “Rollback thành công” nhưng đơn bị nhân đôi.** Một service giao hàng quay về v12 sau khi v13 timeout. Các request trước timeout đã được đối tác xử lý, nhưng v12 tự retry với ID mới. Hãy chỉ ra bất biến bị phá vỡ và thiết kế cách sửa.

**Gợi ý:** bất biến một yêu cầu nghiệp vụ chỉ tạo một tác dụng giao hàng bị phá vỡ. Dùng command ID/idempotency key bền vững, tra trạng thái đối tác trước retry, lưu kết quả, dedup event và đối soát những đơn đã gửi.

**Tình huống B — Schema đã contract.** Bản N đã xóa cột mà N−1 bắt buộc đọc. Cảnh báo tăng lỗi đột ngột; on-call muốn undo deployment ngay.

**Gợi ý:** artifact N−1 không tương thích với schema hiện hành. Đóng băng rollout, giảm tác động bằng feature flag hoặc chế độ suy giảm an toàn, sau đó phát hành bản sửa tương thích hoặc phục hồi schema theo kế hoạch đã kiểm tra. Không tự động chạy down migration phá dữ liệu.

**Tình huống C — Telemetry bị thao túng.** Một token của service chỉ có quyền ghi metric bị lộ. Kẻ tấn công phát metric lỗi để kích hoạt rollback về bản chứa lỗ hổng cũ.

**Gợi ý:** tách quyền ghi tín hiệu khỏi quyền ra lệnh triển khai; yêu cầu nhiều nguồn đo độc lập; xác minh known-good security baseline, nguồn gốc artifact, cooldown và phê duyệt với hành động rủi ro cao. Thu hồi token lộ và xem xét integrity của telemetry.

**Tình huống D — Ảnh hưởng do đổi khóa.** Bản mới đã xoay khóa vì khóa cũ bị lộ. Rollback sang bản trước cần khóa cũ để xử lý token.

**Gợi ý:** không tái sử dụng khóa đã lộ. Chọn bản tương thích với cơ chế xác minh token mới, roll forward bản vá, hoặc yêu cầu đăng nhập lại theo chính sách. Giữ nguyên revocation state và log sự kiện thu hồi.

**Câu hỏi phản biện:** Nếu RTO rất ngắn nhưng rollback yêu cầu cập nhật dữ liệu không đảo ngược, có nên tự động thực hiện? Vì sao? Hãy đề xuất một chế độ phục vụ tạm thời vẫn tôn trọng tính toàn vẹn và quyền truy cập.

## 19. Kết luận

Thiết kế rollback an toàn phải bắt đầu **trước khi phát hành**: có phiên bản mục tiêu bất biến, hiểu rõ lớp trạng thái nào có thể quay lui, bảo đảm tương thích, ghi định nghĩa bất biến và chuẩn bị đường vận hành được ủy quyền. Khi xảy ra sự cố, thao tác rollback cần hạn chế tác động, không mở lại lỗ hổng, không làm mất giao dịch mới và có bằng chứng xác minh dịch vụ đã khôi phục. Với dữ liệu hoặc tác dụng nghiệp vụ không thể đảo, hệ thống cần **roll forward, đối soát và bù trừ** theo quy trình có kiểm toán.

Một hệ thống có khả năng recovery tốt không chỉ quay lại nhanh; nó biết **khi nào không nên quay lại**, có trạng thái an toàn để dừng lại và có đủ bằng chứng để tiếp tục vận hành một cách đáng tin cậy.
