# Đặt người sở hữu, thời hạn và kế hoạch loại bỏ cờ không còn dùng

## 1. Vì sao feature flag cần người sở hữu và ngày kết thúc?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Feature flag (cờ tính năng) giúp tách việc triển khai code khỏi thời điểm bật hành vi mới. Nhóm có thể deploy code trước, bật tính năng cho một cohort sau, tăng dần mức tiếp xúc hoặc tắt nhanh khi có sự cố.

Nhưng mỗi cờ được thêm vào cũng tạo thêm một nhánh logic, cấu hình và trạng thái cần kiểm thử. Nếu không có người chịu trách nhiệm và thời hạn, cờ tạm thời có thể tồn tại nhiều năm. Những cờ cũ làm tăng số tổ hợp hành vi, che khuất code không còn chạy, gây khác biệt giữa môi trường và khiến rollback khó dự đoán.

Vì vậy, mỗi feature flag cần được quản lý như một thay đổi có vòng đời: **có mục đích, có owner, có ngày hết hạn hoặc ngày rà soát, có tiêu chí tắt, có kế hoạch xóa code và có bằng chứng hoàn tất**.

Sau bài học, bạn có thể:

- Phân loại cờ theo mục đích và mức độ rủi ro.
- Gán owner chịu trách nhiệm kỹ thuật và owner nghiệp vụ phù hợp.
- Đặt ngày hết hạn, ngày review và điều kiện loại bỏ ngay từ lúc tạo cờ.
- Lập kế hoạch chuyển cờ qua các trạng thái từ tạo mới đến xóa sạch.
- Xác định cách kiểm thử, quan sát, rollback và dọn dẹp cấu hình sau khi cờ hết tác dụng.
- Thiết lập quy trình rà soát cờ cũ để tránh tích lũy technical debt.

## 2. Phân biệt các loại feature flag

Không phải cờ nào cũng có cùng thời hạn. Cần phân loại để đặt mức kiểm soát và lịch dọn dẹp phù hợp.

| Loại cờ | Mục đích | Thời gian tồn tại thường gặp | Rủi ro nếu để lâu |
| --- | --- | --- | --- |
| Release flag | Deploy code trước, bật hành vi sau | Ngắn hạn, thường theo một release hoặc vài sprint | Nhánh code cũ/mới cùng tồn tại, tăng tổ hợp test |
| Experiment flag | Chia nhóm để đo tác động của biến thể | Theo thời gian thí nghiệm đã đăng ký | Kết quả phân tích sai nếu cohort/assignment thay đổi; nhánh thử nghiệm bị bỏ quên |
| Operational / kill switch | Tắt nhanh tính năng hoặc giảm tải khi sự cố | Có thể dài hạn nếu là cơ chế vận hành quan trọng; cần review định kỳ | Cờ không hoạt động khi khẩn cấp, hành vi fallback không được thử |
| Permission / entitlement flag | Điều khiển quyền hoặc gói dịch vụ | Có thể dài hạn, cần quản trị như policy | Cấu hình flag bị dùng thay cho hệ thống phân quyền chuẩn |
| Migration flag | Điều khiển đọc/ghi giữa schema hoặc backend cũ/mới | Có thời hạn theo kế hoạch migration | Dual path và dữ liệu hai định dạng tồn tại ngoài dự kiến |
| Configuration flag | Điều chỉnh hành vi hoặc ngưỡng runtime | Có thể dài hạn nếu có owner và quy trình | Giá trị cấu hình không rõ nguồn, không có kiểm soát thay đổi |

Release, experiment và migration flag thường là cờ tạm thời, cần có expiry cụ thể. Kill switch hoặc permission flag có thể cần tồn tại lâu hơn, nhưng phải có owner, tài liệu hành vi, kiểm thử định kỳ và lịch review. Không dùng nhãn “permanent” để miễn trừ quản trị.

## 3. Xác định người sở hữu

Một cờ không có owner sẽ dễ bị bỏ quên khi người tạo chuyển nhóm hoặc rời dự án. Owner phải là người hoặc nhóm có trách nhiệm duy trì quyết định về hành vi của cờ và đưa nó đến trạng thái cuối cùng.

### 3.1. Các vai trò cần phân biệt

- **Flag owner:** chịu trách nhiệm chính về mục đích, trạng thái, ngày hết hạn, review và kế hoạch loại bỏ. Thường là tech lead, service owner hoặc người phụ trách tính năng.
- **Business owner / product owner:** xác nhận ý nghĩa nghiệp vụ, cohort, kết quả thí nghiệm và thời điểm tính năng được bật rộng hoặc kết thúc.
- **Operational owner:** xác nhận cách sử dụng cờ trong sự cố, kill switch, cảnh báo, runbook và kiểm thử fallback.
- **Code owner:** chịu trách nhiệm sửa và xóa nhánh code, test, cấu hình cùng các phụ thuộc kỹ thuật.

Với nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, hồ sơ vẫn phải chỉ rõ ai chịu trách nhiệm cuối cùng. Không nên chỉ ghi tên người tạo flag; người tạo có thể không còn phụ trách service sau vài tháng.

### 3.2. Trách nhiệm tối thiểu của flag owner

Flag owner phải:

1. Giải thích cờ dùng để làm gì và hành vi mặc định là gì.
2. Xác định cờ ảnh hưởng service, route, tenant, client hoặc dữ liệu nào.
3. Chọn loại cờ, ngày hết hạn và ngày review.
4. Xác nhận tiêu chí bật rộng, tắt hoặc rollback.
5. Theo dõi trạng thái và xử lý cảnh báo cờ sắp hết hạn.
6. Phối hợp xóa code/config khi cờ không còn cần thiết.
7. Cập nhật hồ sơ, liên kết PR và bằng chứng kiểm tra sau khi cleanup.

Nếu owner không còn phụ trách, phải chuyển ownership cho một người/nhóm mới trước khi đóng ticket hoặc thay đổi quyền truy cập. Một flag có owner là nhóm vẫn cần một người liên hệ rõ ràng.

## 4. Đặt thời hạn và lịch rà soát ngay khi tạo cờ

Ngày hết hạn (expiry date) là mốc mà owner phải đưa ra quyết định kết thúc cờ hoặc xin gia hạn có lý do. Ngày review có thể sớm hơn expiry để nhóm đủ thời gian chuẩn bị cleanup.

Ví dụ chính sách tham khảo:

| Loại cờ | Thời hạn mặc định gợi ý | Rà soát |
| --- | --- | --- |
| Release flag | 14–30 ngày sau khi bắt đầu rollout | Mỗi tuần cho đến khi xóa |
| Experiment flag | Kết thúc khi đủ mẫu hoặc hết thời gian thí nghiệm đã đăng ký | Theo mốc phân tích đã thống nhất |
| Migration flag | Hết giai đoạn migration và xác nhận dữ liệu tương thích | Mỗi tuần trong thời gian dual path |
| Operational kill switch | Không nhất thiết có expiry ngắn | Ít nhất mỗi quý và sau mỗi lần kích hoạt |
| Permission/entitlement flag | Theo chính sách quyền và hợp đồng dịch vụ | Theo chu kỳ review access/policy |
| Configuration flag | Theo vòng đời cấu hình | Mỗi quý hoặc khi service thay đổi lớn |

Các mốc trên là gợi ý để xây dựng chính sách nội bộ, không phải chuẩn chung bắt buộc. Tổ chức cần điều chỉnh theo chu kỳ release, mức độ quan trọng, yêu cầu pháp lý và khả năng vận hành.

### 4.1. Chọn expiry có thể hành động

Không đặt ngày hết hạn chung chung như “sau này”, “khi ổn định” hoặc “cuối năm”. Hãy gắn expiry với một điều kiện và thời điểm cụ thể:

- Ngày rollout dự kiến hoàn tất cộng thêm cửa sổ quan sát.
- Ngày kết thúc experiment đã đăng ký.
- Ngày migration contract được phép chạy sau khi đã xác nhận không còn client cũ.
- Ngày review kill switch và diễn tập fallback tiếp theo.

Nếu điều kiện phụ thuộc một sự kiện chưa có ngày chắc chắn, đặt ngày review gần nhất và một expiry dự phòng. Owner phải cập nhật lại khi lịch release thay đổi.

### 4.2. Gia hạn cần có lý do

Gia hạn không nên chỉ là đổi ngày để tắt cảnh báo. Yêu cầu owner ghi:

- Lý do chưa thể xóa hoặc bật rộng.
- Rủi ro của việc giữ cờ và nhánh code hiện tại.
- Công việc còn lại, owner thực hiện và ngày hoàn tất mới.
- Bằng chứng cần đạt trước khi đóng cờ.
- Người phê duyệt nếu cờ có rủi ro cao hoặc đã quá hạn nhiều lần.

Nếu một cờ liên tục được gia hạn, cần xem lại thiết kế. Có thể cờ đang điều khiển một policy dài hạn, một migration chưa có chủ sở hữu hoặc một tính năng chưa có quyết định sản phẩm.

## 5. Metadata tối thiểu của một feature flag

Hồ sơ flag cần đủ thông tin để người khác hiểu mục đích và xử lý khi owner vắng mặt.

| Trường | Nội dung |
| --- | --- |
| `key` | Tên duy nhất, ổn định và có quy ước đặt tên |
| `description` | Hành vi được điều khiển và lý do tồn tại |
| `type` | release, experiment, operational, permission, migration hoặc configuration |
| `owner` | Cá nhân/nhóm chịu trách nhiệm chính, kèm kênh liên hệ nội bộ |
| `business_owner` | Người xác nhận kết quả nghiệp vụ nếu khác flag owner |
| `created_at` | Thời điểm tạo |
| `review_at` | Ngày phải rà soát |
| `expires_at` | Ngày hết hạn hoặc mốc phải đưa ra quyết định |
| `default_value` | Hành vi khi flag provider không truy cập được hoặc chưa có cấu hình |
| `scope` | Service, môi trường, route, tenant, cohort hoặc client bị ảnh hưởng |
| `success_criteria` | Điều kiện bật rộng hoặc kết thúc experiment |
| `rollback_plan` | Cách tắt/khôi phục và điều kiện kích hoạt |
| `cleanup_plan` | Code, test, config, dashboard và resource phải xóa |
| `ticket` | Liên kết công việc/decision record |

Ví dụ record YAML minh họa:

```yaml
key: checkout.new-shipping-pricing
description: "Dùng thuật toán tính phí vận chuyển mới cho checkout"
type: release
owner: checkout-service-team
business_owner: commerce-product-owner
created_at: "2026-11-30"
review_at: "2026-12-07"
expires_at: "2026-12-21"
default_value: false
scope:
  service: checkout-api
  environments: [staging, production]
  cohort: internal-then-progressive
success_criteria:
  - "Tỷ lệ tính phí đúng đạt yêu cầu"
  - "Không vi phạm SLO thanh toán hoặc checkout"
rollback_plan: "Tắt flag, giữ thuật toán cũ; kiểm tra giao dịch đã tạo"
cleanup_plan: "Xóa nhánh cũ, flag config, test obsolete và dashboard tạm"
ticket: CHG-12345
```

Ví dụ trên là metadata minh họa, không phải schema bắt buộc của một flag provider. Tên trường, định dạng ngày và cách lưu owner cần thống nhất với công cụ nội bộ. Không lưu secret hoặc thông tin nhạy cảm trong description/metadata.

## 6. Vòng đời của feature flag

Một vòng đời đơn giản có thể mô tả bằng các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: Owner, expiry, plan đã có
    Active --> RollingOut: Bắt đầu bật theo cohort
    RollingOut --> Active: Hold để quan sát hoặc điều chỉnh
    RollingOut --> Completed: Đạt tiêu chí bật rộng
    RollingOut --> Disabled: Rollback / dừng thử nghiệm
    Completed --> Cleanup: Chốt hành vi cuối và tạo PR xóa cờ
    Disabled --> Cleanup: Xác nhận nhánh cờ không còn cần
    Cleanup --> Removed: Code, config, test và dashboard đã dọn
    Removed --> [*]
```

### Proposed — đề xuất

Ghi mục đích, loại cờ, owner, phạm vi, default, expiry, tiêu chí thành công và rollback. Không tạo cờ mà chưa biết ai sẽ đóng nó.

### Active — đang tồn tại

Cờ đã được tạo trong provider/config và code đã đọc cờ. Owner kiểm tra flag được cấu hình đúng ở từng môi trường, có metric/trace cần thiết và fallback phù hợp khi provider lỗi.

### RollingOut — đang mở dần

Thay đổi tỷ lệ hoặc cohort theo kế hoạch. Ghi lại thời điểm, tỷ lệ, guardrail, quyết định promote/hold/rollback. Không để nhiều người thay đổi targeting đồng thời mà không có audit.

### Completed — hành vi cuối đã được chọn

Tính năng đã bật rộng hoặc experiment đã kết thúc. Owner xác định giá trị cuối cùng của cờ và tạo công việc xóa nhánh không còn cần thiết. “Bật 100%” chưa đồng nghĩa flag đã được cleanup.

### Disabled — tính năng đã tắt

Cờ đã được tắt do rollback hoặc kết thúc. Cần xác nhận hành vi mặc định hoạt động đúng, dữ liệu và side effect đã được xử lý. Cờ tắt vẫn có thể còn code, config và nhánh test cần dọn.

### Cleanup / Removed — dọn dẹp và xóa

Xóa điều kiện flag khỏi code, xóa cấu hình và targeting khỏi provider, bỏ test chỉ dành cho nhánh cũ, cập nhật dashboard/alert và tài liệu. Sau khi xác minh không còn tham chiếu, đánh dấu Removed và lưu bằng chứng.

## 7. Lập kế hoạch loại bỏ ngay từ lúc tạo cờ

Một cleanup plan tốt xác định trước các phần sẽ phải thay đổi khi cờ hết tác dụng. Tối thiểu cần xem xét:

1. **Code:** nhánh `if/else`, helper, wrapper, fallback implementation và dependency chỉ phục vụ hành vi cũ.
2. **Tests:** test của nhánh cũ, test matrix, fixture và mock không còn cần thiết; giữ lại test cho hành vi cuối cùng.
3. **Flag provider/config:** targeting rule, segment, percentage rollout, environment value, SDK key reference và metadata.
4. **Data/schema:** field, enum, cache key, event version hoặc migration tạm thời liên quan đến nhánh cũ.
5. **Observability:** dashboard, alert, metric label, log filter và trace attribute chỉ phục vụ cờ.
6. **Documentation/runbook:** hướng dẫn bật/tắt cờ, change record, troubleshooting và sơ đồ kiến trúc.
7. **Automation:** pipeline condition, scheduled job, script và policy kiểm tra flag stale.

Không xóa dashboard hoặc metric quan trọng nếu chúng còn dùng cho vận hành lâu dài. Cleanup nghĩa là bỏ phần chỉ phục vụ cờ đã kết thúc và giữ lại tín hiệu cần thiết để theo dõi service.

### 7.1. Xác định giá trị cuối cùng

Trước khi xóa cờ, phải quyết định nhánh nào trở thành hành vi chính:

- Nếu rollout thành công: giữ nhánh mới, xóa nhánh cũ.
- Nếu experiment kết thúc và chọn biến thể A: giữ A, xóa B và assignment logic.
- Nếu rollback và hủy tính năng: giữ hành vi an toàn cũ, xóa code mới chưa phát hành nếu không còn kế hoạch dùng.
- Nếu cờ là kill switch dài hạn: giữ cờ nhưng chuyển sang nhóm operational flags, đặt owner, review và test định kỳ; không xóa chỉ vì đã lâu.

### 7.2. Không xóa cờ trước khi hết nhu cầu rollback

Nếu xóa cờ ngay sau khi bật 100%, nhóm có thể mất cách tắt nhanh khi lỗi trễ xuất hiện. Xác định cửa sổ quan sát sau rollout, bao gồm tác vụ batch, queue, đối soát và client cũ. Chỉ cleanup khi:

- Không còn guardrail xấu và các chỉ báo nghiệp vụ đã ổn định.
- Đã qua chu kỳ quan sát cần thiết.
- Không còn yêu cầu quay về nhánh cũ bằng flag.
- Dữ liệu/schema tương thích với hành vi cuối.
- Owner và reviewer đồng ý chuyển sang cleanup.

## 8. Quy trình cleanup an toàn

Một quy trình có thể áp dụng cho release flag:

1. **Xác nhận trạng thái cuối:** kiểm tra flag đã bật 100% hoặc đã tắt theo quyết định; targeting không còn thay đổi.
2. **Kiểm tra phụ thuộc:** tìm mọi nơi đọc key, SDK wrapper, config, test, dashboard, pipeline và job.
3. **Chọn nhánh giữ lại:** quyết định hành vi mới hay cũ là mặc định sau cleanup.
4. **Sửa code:** thay điều kiện flag bằng hành vi cuối; xóa nhánh không còn dùng và helper liên quan.
5. **Cập nhật test:** bỏ tổ hợp test cũ không còn khả thi; giữ unit/integration/contract test cho hành vi cuối.
6. **Kiểm tra data compatibility:** xác nhận schema, cache, event và client không còn cần nhánh cũ; migration contract thực hiện riêng nếu cần.
7. **Xóa cấu hình flag:** xóa key, targeting, segment và environment value khỏi provider sau khi code không còn đọc.
8. **Dọn observability/tài liệu:** bỏ dashboard/alert tạm, cập nhật runbook và decision record.
9. **Kiểm chứng:** build/test, tìm kiếm tham chiếu còn sót, kiểm tra log runtime và xác nhận provider không còn lượt đọc key.
10. **Đóng hồ sơ:** ghi PR, thời điểm xóa, người xác nhận và bằng chứng cleanup; chuyển flag sang Removed.

Thứ tự code/config cần tuân theo cơ chế provider và cách triển khai. Thông thường, deploy code đã bỏ tham chiếu trước, xác nhận runtime không còn đọc flag, rồi mới xóa key trong provider. Nếu xóa key trước trong khi code vẫn đọc, SDK có thể trả default hoặc fallback không mong muốn.

## 9. Ví dụ trước và sau khi loại bỏ cờ

Trước cleanup:

```typescript
function calculateShipping(order: Order, flags: FlagClient): Money {
  if (flags.enabled("checkout.new-shipping-pricing", order)) {
    return calculateNewShipping(order);
  }

  return calculateLegacyShipping(order);
}
```

Sau khi rollout thành công, hành vi mới được chọn làm mặc định:

```typescript
function calculateShipping(order: Order): Money {
  return calculateNewShipping(order);
}
```

Cleanup cần xem cả nơi gọi `calculateShipping`, unit test của thuật toán cũ, fixture, mock flag client, dashboard theo flag và cấu hình provider. Không chỉ xóa một dòng `if` rồi tuyên bố hoàn tất.

Nếu flag là kill switch được giữ lâu dài, có thể giữ cấu trúc flag nhưng phải làm rõ default và fallback:

```typescript
function enableNewCheckout(flags: FlagClient): boolean {
  // Kill switch: false means use the safe fallback path.
  return flags.enabled("checkout.kill-switch-disabled") === false;
}
```

Ví dụ này chỉ minh họa ý tưởng. Trong code thực tế, tên flag nên diễn đạt rõ trạng thái bật/tắt, tránh phủ định kép như `kill-switch-disabled`; cần chọn một quy ước boolean dễ hiểu và test rõ cả hai nhánh. Một kill switch dài hạn phải có runbook, metric cho biết trạng thái hiện tại và bài diễn tập để chứng minh nó hoạt động.

## 10. Quản lý cờ theo môi trường và targeting

Một flag có thể có giá trị khác nhau ở development, staging và production. Cần quản lý sự khác biệt đó có chủ đích:

- Ghi default value trong code và xác định hành vi khi provider timeout, không kết nối hoặc trả về giá trị không hợp lệ.
- Đồng bộ key và metadata giữa môi trường; targeting production phải được audit.
- Không dùng cùng một key cho hai mục đích khác nhau hoặc tái sử dụng key cũ sau khi xóa.
- Giới hạn ai có quyền thay đổi targeting, đặc biệt với permission/entitlement và kill switch.
- Lưu lịch sử thay đổi, người thay đổi, thời điểm, giá trị trước/sau và lý do.
- Kiểm tra cache/config propagation để biết thay đổi flag có hiệu lực sau bao lâu.

Nếu provider không truy cập được, ứng dụng phải có fallback phù hợp với mức rủi ro. Với tính năng thanh toán hoặc quyền truy cập, lựa chọn fail-open/fail-closed cần được quyết định rõ theo yêu cầu nghiệp vụ và bảo mật; không có một mặc định an toàn cho mọi loại cờ.

## 11. Phát hiện cờ quá hạn hoặc không còn được sử dụng

Nhóm có thể kết hợp metadata provider, tìm kiếm code và telemetry để tìm cờ stale.

Các dấu hiệu cần rà soát:

- `expires_at` đã qua nhưng flag vẫn active.
- Owner không còn tồn tại hoặc không phản hồi.
- Flag luôn bật 100% trong thời gian dài nhưng code vẫn giữ cả hai nhánh.
- Flag luôn tắt và không có kế hoạch phát hành lại.
- Không có evaluation event hoặc lượt đọc trong thời gian dài.
- Flag không còn nằm trong release plan, experiment hoặc migration hiện hành.
- Nhiều cờ chồng lấn điều khiển cùng một hành vi.
- Key tồn tại trong provider nhưng không còn tham chiếu trong repository.

Không tự động xóa chỉ dựa trên việc không thấy lượt đọc. Cờ có thể chỉ được evaluate theo một route ít dùng, trong job theo lịch hoặc khi có sự cố. Kiểm tra code, lịch chạy và runbook trước khi kết luận.

### 11.1. Báo cáo cờ stale

Một báo cáo định kỳ có thể gồm:

| Flag | Owner | Type | Expiry | Lần review gần nhất | Dấu hiệu | Hành động |
| --- | --- | --- | --- | --- | --- | --- |
| `checkout.new-shipping-pricing` | checkout team | release | Quá hạn 10 ngày | 2 tuần trước | Bật 100%, vẫn có nhánh cũ | Tạo cleanup PR |
| `search.rank-experiment` | search team | experiment | Quá hạn 3 ngày | Hôm qua | Experiment đã kết thúc | Chốt biến thể và xóa assignment |
| `payments.safe-mode` | payments on-call | operational | Không expiry ngắn | Tháng này | Kill switch đang được dùng | Giữ lại, diễn tập định kỳ |
| `orders.new-schema-write` | orders team | migration | Còn 7 ngày | Hôm nay | Dual-write vẫn bật | Xác minh backfill và lập contract plan |

Bảng chỉ minh họa cách báo cáo. Trạng thái “quá hạn” nên tạo task cho owner và cảnh báo theo chính sách; không nhất thiết tự động tắt flag vì có thể gây thay đổi hành vi production.

## 12. Tự động hóa governance mà không tự ý thay đổi production

Có thể tự động hóa các bước kiểm tra và nhắc việc:

- Khi tạo flag, yêu cầu metadata owner, type, expiry, review date, default và cleanup plan.
- CI kiểm tra flag mới có metadata đầy đủ và tên key theo quy ước.
- Scheduled report liệt kê cờ sắp hết hạn, quá hạn, thiếu owner hoặc không có review.
- Static search/AST scan phát hiện key trong code nhưng không có metadata, hoặc metadata không còn tham chiếu.
- Pull request cleanup yêu cầu reviewer là owner/service owner.
- Sau deploy, kiểm tra runtime evaluation và provider usage trước khi xóa key.

Tự động hóa nên ưu tiên phát hiện và tạo cảnh báo/ticket. Không tự động tắt hoặc xóa một flag production chỉ vì expiry đã qua, trừ khi tổ chức có policy cụ thể, đã đánh giá rủi ro và có cơ chế khôi phục. Ngày hết hạn là mốc bắt buộc review, không phải bằng chứng rằng hành vi có thể bị thay đổi không cần kiểm tra.

## 13. Bài thực hành: dọn feature flag checkout

Một service `checkout-api` có ba flag:

| Flag | Trạng thái | Owner hiện tại | Tình huống |
| --- | --- | --- | --- |
| `checkout.new-shipping-pricing` | Bật 100% production trong 21 ngày | Kỹ sư đã chuyển nhóm | Rollout thành công, nhánh tính phí cũ vẫn còn |
| `checkout.payment-safe-mode` | Tắt ở production, bật trong staging | Payments on-call | Kill switch dùng khi payment provider gặp sự cố |
| `checkout.tax-experiment` | 50/50 | Product analyst | Experiment đã đủ mẫu nhưng chưa có quyết định chọn biến thể |

Hãy thực hiện:

1. Xác định flag nào có thể chuyển sang cleanup, flag nào cần giữ và flag nào phải chờ quyết định.
2. Chỉ định owner mới cho `checkout.new-shipping-pricing` và người xác nhận kết quả nghiệp vụ.
3. Đặt review/expiry cho từng flag theo loại và rủi ro.
4. Lập danh sách code, test, config, dashboard và tài liệu cần xóa cho release flag.
5. Xác định các bài test cần giữ lại sau khi bỏ nhánh tính phí cũ.
6. Với kill switch, viết cách diễn tập và metric chứng minh fallback hoạt động.
7. Với experiment, ghi rõ người có quyền chốt biến thể và bằng chứng thống kê cần xem trước cleanup.
8. Tạo báo cáo stale flag và quy trình gia hạn có lý do.

### Hướng xử lý tham khảo

`checkout.new-shipping-pricing` đã bật 100% trong 21 ngày nhưng owner cũ đã chuyển nhóm. Trước tiên chuyển ownership cho checkout service team và product owner xác nhận hành vi mới là mặc định. Kiểm tra dữ liệu, SLO, rollback window và các client cũ; sau đó tạo PR xóa nhánh cũ, test obsolete và cấu hình flag. Deploy code không còn đọc key, xác nhận runtime/provider không còn evaluation, rồi xóa key và cập nhật hồ sơ.

`checkout.payment-safe-mode` là operational kill switch, nên giữ lại nếu còn cần cho vận hành. Gán owner payments on-call, mô tả trigger, default/fallback, quyền thay đổi, dashboard và lịch diễn tập. Không xóa chỉ vì flag hiện đang tắt.

`checkout.tax-experiment` chưa được cleanup trước khi product analyst hoặc product owner chốt biến thể. Cần kiểm tra assignment, sample size, metric mục tiêu, guardrail và kết quả thống kê. Sau khi chọn biến thể, xóa nhánh không được chọn và assignment logic; lưu decision record để giải thích lựa chọn.

## 14. Checklist quản trị feature flag

### Khi tạo cờ

- [ ] Có mục đích rõ ràng và loại cờ.
- [ ] Có flag owner và business/operational owner khi cần.
- [ ] Có default value và hành vi khi provider lỗi.
- [ ] Có scope theo service, môi trường, cohort hoặc client.
- [ ] Có ngày review và expiry cụ thể.
- [ ] Có success criteria, rollback plan và cleanup plan.
- [ ] Có ticket/decision record và kiểm soát quyền thay đổi.

### Khi rollout hoặc sử dụng

- [ ] Targeting thay đổi có audit và người chịu trách nhiệm.
- [ ] Dashboard tách metric theo trạng thái flag/cohort phù hợp.
- [ ] Có thể tắt hoặc giảm exposure theo runbook.
- [ ] Owner rà soát đúng lịch và xử lý cờ sắp hết hạn.
- [ ] Dữ liệu/schema/client tương thích trong thời gian hai nhánh cùng tồn tại.

### Khi loại bỏ

- [ ] Đã chốt hành vi cuối cùng và hết nhu cầu rollback qua flag.
- [ ] Đã kiểm tra mọi tham chiếu code, test, config, job và pipeline.
- [ ] Đã xóa nhánh không còn dùng và cập nhật test.
- [ ] Đã kiểm tra schema, cache, event và client compatibility.
- [ ] Đã deploy code không còn đọc flag trước khi xóa key provider theo quy trình.
- [ ] Đã dọn targeting, segment, dashboard/alert tạm và tài liệu cũ.
- [ ] Đã xác minh không còn evaluation/reference và lưu bằng chứng cleanup.
- [ ] Đã chuyển trạng thái hồ sơ sang Removed và đóng ticket.

Feature flag giúp triển khai linh hoạt khi có owner và vòng đời rõ ràng. Mỗi cờ cần một người chịu trách nhiệm, một ngày phải rà soát, một điều kiện kết thúc và kế hoạch loại bỏ cụ thể. Khi rollout hoàn tất, hãy chốt hành vi cuối, xóa nhánh code không còn dùng, cập nhật test và cấu hình, rồi xác minh không còn tham chiếu trước khi đóng hồ sơ. Chỉ giữ lâu dài những cờ có giá trị vận hành hoặc policy rõ ràng, có owner và được kiểm tra định kỳ.
