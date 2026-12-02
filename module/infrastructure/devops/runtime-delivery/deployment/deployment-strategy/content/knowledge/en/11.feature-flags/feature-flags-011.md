# Phân biệt tắt cờ với quay lui artifact hoặc hoàn tác dữ liệu đã ghi

> **Phạm vi bài học:** Cờ tính năng (Feature Flags) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học giúp phân biệt ba thao tác thường bị gọi chung là rollback: tắt hành vi bằng feature flag, quay lại artifact ứng dụng đã biết tốt và phục hồi dữ liệu đã thay đổi. Trọng tâm là chọn đúng biện pháp theo nguyên nhân sự cố, hiểu giới hạn của từng biện pháp và phối hợp an toàn trên Kubernetes hoặc cloud.

## 1. Vì sao cần phân biệt ba loại rollback?

Khi phiên bản mới gây sự cố, đội vận hành thường muốn đưa hệ thống về trạng thái trước phát hành càng nhanh càng tốt. Tuy nhiên, một release có thể thay đổi đồng thời code, cấu hình cờ, schema database, dữ liệu nghiệp vụ, message trong queue và trạng thái ở dịch vụ bên ngoài. Một thao tác đơn lẻ hiếm khi đảo ngược được tất cả những thay đổi đó.

Có ba nhóm hành động cần phân biệt:

1. **Tắt feature flag:** ngừng một hành vi hoặc nhánh code được điều khiển bởi cờ. Artifact đang chạy có thể vẫn là phiên bản mới.
2. **Rollback artifact:** đưa ứng dụng về image/package/revision trước đó. Cấu hình cờ có thể vẫn giữ nguyên; dữ liệu và side effect đã phát sinh cũng không tự biến mất.
3. **Phục hồi hoặc bù trừ dữ liệu:** sửa, khôi phục hoặc tạo giao dịch bù để xử lý những thay đổi dữ liệu đã ghi. Thao tác này có thể cần database restore, point-in-time recovery, migration ngược đã kiểm thử hoặc quy trình compensation riêng.

Ví dụ dịch vụ checkout phát hành v2 có tính năng tính phí mới:

- Nếu thuật toán mới sai nhưng code v1/v2 đều chạy ổn, tắt cờ có thể đưa request về logic cũ ngay mà không cần đổi image.
- Nếu v2 còn có lỗi ở authentication middleware hoặc connection handling, tắt cờ tính phí không sửa được lỗi nền; cần rollback artifact hoặc forward fix.
- Nếu v2 đã ghi sai tổng tiền vào các đơn hàng, tắt cờ chỉ ngừng tạo thêm dữ liệu sai. Nó không sửa các đơn đã ghi.
- Nếu v2 đã phát message thanh toán hoặc gọi đối tác bên ngoài, rollback image cũng không thu hồi được message hay giao dịch đã gửi.

~~~text
                    PHÁT HIỆN SỰ CỐ
                          |
                          v
                 Xác định phạm vi lỗi
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
     Hành vi mới      Code/runtime       Dữ liệu hoặc
     do feature flag  lỗi ngoài flag     side effect sai
          |               |                |
          v               v                v
       TẮT CỜ        ROLLBACK ARTIFACT   DATA REPAIR /
          |               |             COMPENSATION /
          |               |             RESTORE
          +---------------+----------------+
                          |
                          v
                 Xác minh hệ thống
                 và dữ liệu ổn định
~~~

**Tắt cờ, rollback artifact và phục hồi dữ liệu là ba quyết định riêng.** Chúng có thể cần phối hợp trong cùng một incident, nhưng không thay thế lẫn nhau.

## 2. Feature flag kiểm soát điều gì?

Feature flag là một điều kiện cấu hình cho phép ứng dụng chọn hành vi tại thời điểm chạy. Cờ có thể bật/tắt một tính năng, chọn implementation, giới hạn người dùng tiếp cận hoặc điều khiển chế độ vận hành.

Ví dụ:

~~~text
Request
  |
  v
Ứng dụng v2
  |
  +---- checkout.new-pricing = OFF ---> Logic tính giá cũ
  |
  +---- checkout.new-pricing = ON ----> Logic tính giá mới
~~~

Cùng một artifact có thể thực thi hai nhánh code khác nhau tùy kết quả đánh giá flag. Điều này tạo khả năng giảm tác động nhanh mà không cần build hoặc deploy lại, nếu hệ thống flag hỗ trợ cập nhật runtime và ứng dụng nhận được thay đổi.

### 2.1. Các loại flag thường gặp

| Loại flag | Mục đích | Vòng đời và rủi ro |
| --- | --- | --- |
| **Release flag** | Giấu tính năng mới khi code đã deploy nhưng chưa phát hành | Nên có ngày hết hạn và được dọn sau khi ổn định |
| **Operational / kill switch** | Tắt một hành vi gây tải, lỗi hoặc side effect | Cần hoạt động nhanh, đáng tin cậy và có đường thao tác dự phòng |
| **Experiment flag** | Chia cohort để thử nghiệm hành vi | Cần giữ phân nhóm ổn định và kiểm soát phân tích |
| **Permission / entitlement flag** | Kiểm soát quyền hoặc gói tính năng | Phải thiết kế an toàn; không dùng flag client-side làm ranh giới bảo mật duy nhất |
| **Migration flag** | Chọn nguồn đọc/ghi hoặc implementation trong quá trình chuyển đổi | Cần kiểm soát consistency và kế hoạch loại bỏ |
| **Configuration flag** | Điều chỉnh tham số vận hành | Cần validation, audit và giới hạn giá trị hợp lệ |

Không phải mọi flag đều phù hợp làm kill switch. Một flag bật tính năng thanh toán, quyền truy cập hoặc kiểm soát bảo mật cần quy tắc fail-safe rõ ràng. Nếu hệ thống không đọc được cấu hình, hành vi mặc định phải phù hợp với rủi ro; ví dụ kiểm tra quyền nên fail closed thay vì cho phép truy cập.

### 2.2. Flag không xóa code mới khỏi artifact

Khi flag OFF, code nhánh mới vẫn nằm trong binary/container image và vẫn được deploy. Nó có thể tiếp tục:

- Khởi tạo dependency hoặc connection pool.
- Nạp schema hoặc cấu hình mới.
- Chạy background worker nếu worker không kiểm tra cùng flag.
- Tạo metric, log hoặc cache mới.
- Thực thi một phần code trước điểm kiểm tra flag.
- Giữ lỗi ở các thành phần không được flag bao phủ.

Vì vậy, cần xác định flag đặt ở đâu trong luồng xử lý và toàn bộ thành phần nào phụ thuộc vào nó.

## 3. Tắt flag không phải rollback artifact

### 3.1. Tắt flag: thay đổi hành vi tại runtime

Tắt flag thường phù hợp khi:

- Sự cố chỉ xuất hiện trong một tính năng có ranh giới rõ.
- Nhánh code cũ vẫn tồn tại và đã được kiểm thử.
- Cả hai nhánh tương thích với schema, API và dữ liệu hiện tại.
- Flag được đánh giá ở server/backend và có thể cập nhật đủ nhanh.
- Side effect của tính năng có thể dừng mà không cần restart toàn bộ dịch vụ.

Ví dụ cấu hình:

~~~yaml
featureFlags:
  checkout:
    newPricing:
      enabled: false
      reason: "Incident INC-2041: price calculation mismatch"
      updatedBy: "release-operator"
~~~

Đây là cấu hình minh họa, không phải schema chung của một nhà cung cấp flag. Hệ thống thực tế có thể lưu flag trong control plane, database cấu hình hoặc dịch vụ chuyên dụng.

### 3.2. Rollback artifact: thay phiên bản ứng dụng

Rollback artifact phù hợp khi lỗi nằm trong code hoặc cấu hình đóng gói của bản mới, không thể xử lý đầy đủ bằng cách tắt flag.

Ví dụ:

- Middleware gây lỗi xác thực cho mọi endpoint.
- Runtime mới gây memory leak.
- Dependency version có bug.
- Pod startup hoặc shutdown không đúng.
- Flag evaluator hoặc bootstrap code bị lỗi trước khi flag có thể được đọc.
- Nhiều nhánh code cùng bị ảnh hưởng bởi một thay đổi nền.

Rollback artifact có thể được thực hiện bằng cách đưa Deployment về image/revision trước, chuyển Blue-Green route về môi trường cũ hoặc phát hành lại package đã biết tốt.

### 3.3. So sánh tác động

| Tiêu chí | Tắt flag | Rollback artifact |
| --- | --- | --- |
| Thay đổi code đang chạy | Không nhất thiết | Có |
| Cần build image mới | Thường không | Không nếu dùng artifact cũ; có thể cần pipeline deploy lại |
| Thời gian tác động | Có thể nhanh nếu config propagate tốt | Phụ thuộc rollout, startup, route và drain |
| Phạm vi | Nhánh hành vi được flag kiểm soát | Toàn bộ artifact/revision được thay |
| Có sửa dữ liệu đã ghi? | Không | Không |
| Có sửa lỗi ngoài nhánh flag? | Không | Có thể, nếu lỗi thuộc artifact mới |
| Rủi ro | Flag không tới mọi instance hoặc không bao phủ mọi side effect | Schema/config mới có thể không tương thích artifact cũ |
| Điều kiện quan trọng | Nhánh cũ còn an toàn và dữ liệu tương thích | Artifact cũ còn khả dụng và đọc được state hiện tại |

Tắt flag có thể là biện pháp containment đầu tiên, sau đó rollback artifact. Nhưng nếu flag service đang lỗi hoặc code không đọc được flag, không được phụ thuộc duy nhất vào kill switch.

## 4. Phục hồi dữ liệu là một bài toán khác

### 4.1. Vì sao dữ liệu không tự quay lại?

Giả sử v2 thay đổi cách tính tổng tiền và ghi kết quả vào database. Sau 15 phút mới phát hiện lỗi. Tắt flag ngừng tính theo công thức mới; rollback image đưa code về v1. Nhưng các đơn hàng đã ghi tổng tiền sai vẫn tồn tại.

Database chứa trạng thái đã commit, không tự biết rằng một release trước đó là nguyên nhân gây sai lệch. Tương tự, message đã publish, email đã gửi, webhook đã gọi và giao dịch thanh toán đã thực hiện đều có vòng đời riêng.

~~~text
Trước release:
DB: order-100 = 100.000 VND

v2 + flag ON:
DB: order-101 = 120.000 VND (đúng)
DB: order-102 = 150.000 VND (sai do bug)

Tắt flag:
Request mới dùng logic cũ
DB order-102 vẫn là 150.000 VND

Rollback artifact:
Ứng dụng chạy v1
DB order-102 vẫn chưa được sửa

Data repair / compensation:
Đối soát, xác định giá đúng, tạo điều chỉnh có audit
DB và ledger được đưa về trạng thái nghiệp vụ hợp lệ
~~~

### 4.2. Các phương án xử lý dữ liệu

| Phương án | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| **Forward fix** | Code mới cần sửa nhưng schema/dữ liệu đã tiến xa, rollback ứng dụng không an toàn | Phát hành bản sửa tương thích với state hiện tại |
| **Compensating transaction** | Có side effect hoặc giao dịch cần điều chỉnh bằng nghiệp vụ đối ứng | Phải idempotent, audit được và được owner nghiệp vụ phê duyệt |
| **Data repair script** | Tập bản ghi sai đã xác định, quy tắc sửa rõ ràng | Có dry-run, backup, batch, checkpoint và kiểm tra sau sửa |
| **Point-in-time recovery (PITR)** | Cần phục hồi database về thời điểm trước sự cố | Có thể mất các giao dịch hợp lệ sau thời điểm đó; cần kế hoạch replay/merge |
| **Restore backup** | Hư hỏng dữ liệu diện rộng và phương án khác không phù hợp | Tính RPO/RTO, kiểm tra consistency và hệ thống phụ thuộc |
| **Reverse migration** | Migration được thiết kế đảo ngược và đã kiểm thử | Không phải mọi migration đều có thể đảo ngược an toàn |

Không dùng một lệnh rollback migration tự viết trong lúc incident nếu chưa xác định dữ liệu mới đã phát sinh. Reverse migration có thể làm mất dữ liệu, cắt cụt giá trị hoặc phá vỡ các consumer khác.

### 4.3. Phân biệt database rollback và application rollback

Application rollback thay code/image. Database recovery thay đổi trạng thái lưu trữ. Hai thao tác có thể diễn ra độc lập và cần thứ tự riêng.

Ví dụ, nếu v2 đã thêm cột mới nhưng v1 vẫn tương thích, có thể rollback ứng dụng mà giữ schema mở rộng. Đây là cách an toàn hơn so với xóa cột ngay. Nếu v2 đã ghi format mới mà v1 không hiểu, cần forward fix hoặc chuyển đổi dữ liệu trước khi quay về v1.

## 5. Phân loại sự cố để chọn hành động

Trước khi thao tác, xác định lỗi thuộc lớp nào và có tác động dữ liệu không.

| Tình huống | Tắt flag | Rollback artifact | Phục hồi dữ liệu |
| --- | --- | --- | --- |
| Tính năng mới hiển thị sai UI, dữ liệu không thay đổi | Thường đủ | Có thể không cần | Không |
| Thuật toán mới tính sai giá cho request mới | Dừng phát sinh qua flag; kiểm tra mọi đường ghi | Có thể cần nếu code nền cũng lỗi | Sửa các giao dịch đã ghi sai |
| Middleware v2 làm lỗi toàn bộ API | Không đủ nếu flag không bao phủ middleware | Thường cần | Tùy tác động |
| v2 ghi schema mới nhưng v1 không đọc được | Có thể dừng ghi mới | Chỉ khi tương thích hoặc đã chuyển dữ liệu | Có thể cần forward migration/repair |
| Worker mới gửi message trùng | Tắt worker flag/consumer và chặn producer | Có thể rollback worker | Đối soát message và side effect đã xử lý |
| v2 gọi payment provider hai lần | Kill switch để ngăn giao dịch mới | Có thể rollback code | Đối soát/refund/compensation giao dịch trùng |
| Feature flag service mất kết nối | Dùng fallback đã thiết kế; không giả định flag đã tắt | Nếu cần, rollback theo runbook | Theo tác động thực tế |
| Lỗi security ở code path dùng chung | Tắt flag có thể không đủ | Rollback hoặc hotfix khẩn cấp | Xử lý dữ liệu/quyền đã bị ảnh hưởng |

Một incident có thể cần cả ba hành động. Ví dụ: tắt flag để ngăn tạo thêm giao dịch lỗi, rollback artifact vì lỗi nền và chạy compensation cho giao dịch đã phát sinh.

## 6. Thiết kế kill switch đáng tin cậy

### 6.1. Kill switch cần có phạm vi rõ

Một kill switch tốt xác định:

- Hành vi nào được dừng.
- Những endpoint, worker, consumer và scheduled job nào chịu ảnh hưởng.
- Flag được đánh giá ở server hay client.
- Thời gian cấu hình propagate đến từng instance.
- Giá trị mặc định khi control plane không truy cập được.
- Ai có quyền bật/tắt và ai phê duyệt.
- Cách xác minh đã dừng hoàn toàn.

Ví dụ flag cho tính năng export:

~~~yaml
featureFlags:
  reports:
    asyncExport:
      enabled: true
      default: false
      owner: reporting-team
      expiresAt: "2026-12-31"
      killSwitch: reports.export.disabled
~~~

Đây là mô hình minh họa. Tránh đặt hai cờ có ý nghĩa mâu thuẫn mà không có thứ tự ưu tiên rõ. Một kill switch chuyên dụng thường nên có precedence cao hơn release flag hoặc experiment assignment.

### 6.2. Fail-safe và giá trị mặc định

Nếu flag provider mất kết nối, ứng dụng có thể:

- Dùng giá trị cache cuối cùng.
- Dùng giá trị mặc định được đóng gói.
- Fail closed cho hành vi nhạy cảm.
- Tạm dừng tính năng nếu không thể xác định trạng thái an toàn.

Không có một chính sách mặc định đúng cho mọi flag. Với tính năng không quan trọng, cache last-known-good có thể giữ trải nghiệm ổn định. Với quyền truy cập hoặc thao tác rủi ro, fail closed có thể phù hợp hơn. Kill switch cần được thiết kế để vẫn có đường điều khiển khi dependency flag chính gặp sự cố.

### 6.3. Thời gian propagate và cache

Tắt flag trong control plane không đảm bảo mọi instance thay đổi cùng lúc. Độ trễ có thể đến từ:

- Polling interval.
- Push/event stream bị ngắt.
- Cache TTL.
- Local SDK cache.
- Instance đang mất kết nối.
- Worker xử lý config theo batch.
- Client app giữ config cũ.

Cần đo thời gian từ lúc thao tác đến khi toàn bộ instance xác nhận trạng thái mới. Với kill switch khẩn cấp, nên có metric hoặc acknowledgment theo instance/region.

### 6.4. Flag không được chỉ kiểm tra ở UI

Ẩn nút trên frontend không ngăn client gọi API trực tiếp. Cần kiểm tra flag tại backend hoặc service thực hiện side effect. Với security/authorization, dùng authorization policy thực sự; feature flag chỉ điều khiển phát hành hành vi, không thay thế kiểm tra quyền.

## 7. Vị trí kiểm tra flag trong luồng xử lý

Một flag phải được kiểm tra trước điểm gây side effect. Ví dụ quy trình thanh toán:

~~~text
HTTP Request
    |
    v
Authentication / Authorization
    |
    v
Validate request
    |
    v
Evaluate kill switch
    |
    +---- OFF ----> Trả thông báo tạm ngừng / logic fallback
    |
    v
Calculate charge
    |
    v
Idempotency check
    |
    v
Call payment provider
    |
    v
Persist transaction + publish event
~~~

Nếu kiểm tra flag sau khi gọi payment provider, tắt cờ có thể không ngăn được giao dịch. Nếu một worker nhận message mà không đánh giá cùng chính sách, side effect vẫn tiếp tục sau khi API flag đã OFF.

Cần lập danh sách mọi điểm thực thi:

- HTTP/API handler.
- Background worker và queue consumer.
- CronJob/scheduler.
- Webhook handler.
- Event subscriber.
- Batch processing.
- Admin tool và internal API.
- Client app nếu có tính năng hiển thị.

## 8. Phối hợp feature flag với database migration

### 8.1. Expand – Migrate – Contract

Để flag OFF vẫn cho phép artifact cũ hoặc nhánh code cũ chạy an toàn, schema cần tương thích qua các giai đoạn:

1. **Expand:** thêm cột/bảng/index mới mà không xóa cấu trúc cũ.
2. **Deploy compatible code:** ứng dụng có thể đọc/ghi theo cách tương thích với schema cũ và mới.
3. **Enable flag gradually:** bật hành vi mới cho cohort nhỏ.
4. **Migrate/backfill:** chuyển dữ liệu có checkpoint, idempotency và kiểm tra consistency.
5. **Observe:** xác nhận dữ liệu cũ/mới khớp, mọi consumer hiểu schema.
6. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi hết thời hạn rollback và flag cũ đã được loại bỏ.

### 8.2. Flag OFF không đảo ngược migration

Ví dụ v2 thêm cột discount_rule và ghi dữ liệu vào đó. Khi flag OFF, code ngừng dùng rule mới, nhưng cột và dữ liệu vẫn còn. Đây thường là điều mong muốn: giữ schema mở rộng giúp rollback code dễ hơn.

Nếu migration đã drop cột cũ hoặc đổi kiểu dữ liệu không tương thích, việc tắt flag không khôi phục cấu trúc cũ. Cần restore hoặc forward migration có kiểm soát.

### 8.3. Hai nhánh code phải cùng hiểu state hiện tại

Trước khi dùng flag làm rollback nhanh, cần kiểm tra:

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Nhánh cũ có đọc schema sau migration không? | Tránh lỗi query/serialization khi flag OFF |
| Nhánh cũ có hiểu giá trị mới đã ghi không? | Tránh dữ liệu không tương thích |
| Worker cũ có đọc message mới không? | Tránh poison message hoặc queue backlog |
| Cache/session có được chia version không? | Tránh deserialize lỗi |
| Feature flag có tắt tất cả producer/consumer liên quan không? | Tránh dữ liệu mới tiếp tục được tạo |
| Có thể chạy cả hai nhánh trong thời gian chuyển đổi không? | Tránh race và inconsistency |

## 9. Phối hợp flag với Rolling Update, Blue-Green và Canary

### 9.1. Rolling Update

Trong Rolling Update, v1 và v2 có thể cùng nhận traffic. Flag phải có hành vi nhất quán giữa Pod hoặc được đánh giá theo cohort ổn định.

Nếu flag provider cập nhật chậm, một số Pod có thể dùng ON trong khi Pod khác đã OFF. Cần theo dõi flag version/config revision theo instance và thiết kế hành vi chuyển tiếp an toàn.

Tắt flag có thể dừng tính năng trên cả hai phiên bản nếu code hỗ trợ cùng key. Nhưng nếu v1 không biết flag đó hoặc v2 cache config riêng, kết quả có thể khác.

### 9.2. Blue-Green

Có thể deploy Green với flag OFF, smoke test, sau đó chuyển route và bật flag cho cohort nhỏ. Nếu phát hiện lỗi, tắt flag trước để dừng hành vi mới; nếu lỗi nằm ngoài flag, chuyển route về Blue.

Cần xác minh Blue tương thích với dữ liệu Green đã ghi trong thời gian active.

### 9.3. Canary

Canary quyết định tỷ lệ request được xử lý bởi phiên bản mới; feature flag quyết định nhánh hành vi được bật bên trong phiên bản. Hai lớp có thể tạo ma trận rollout:

| Phiên bản | Flag | Mục tiêu |
| --- | --- | --- |
| Stable v1 | OFF | Hành vi hiện tại |
| Canary v2 | OFF | Kiểm tra artifact mới mà chưa bật tính năng |
| Canary v2 | ON cho cohort nhỏ | Thử nghiệm hành vi mới |
| Stable v1 | ON | Chỉ khi code v1 hỗ trợ và đã xác minh tương thích |

Không bật flag trên toàn bộ người dùng chỉ vì Canary Pod khỏe. Cần guardrail theo cả version và flag cohort.

### 9.4. Traffic Mirroring

Shadow request có thể đi vào code mới nhưng cần flag hoặc chế độ shadow riêng để chặn side effect. Không giả định response bị bỏ qua đồng nghĩa với ghi dữ liệu bị bỏ qua. Flag OFF cho tính năng side effect có thể cần được áp dụng ở worker và external integration.

## 10. Ví dụ triển khai trên Kubernetes

### 10.1. Flag trong cấu hình ứng dụng

Một cách đơn giản cho lab là đưa flag vào ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-feature-flags
  namespace: demo-flags
data:
  flags.yaml: |
    checkout:
      newPricing:
        enabled: false
      paymentV2:
        enabled: false
~~~

Ứng dụng có thể mount file cấu hình:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo-flags
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          volumeMounts:
            - name: feature-flags
              mountPath: /etc/checkout/flags
              readOnly: true
      volumes:
        - name: feature-flags
          configMap:
            name: checkout-feature-flags
~~~

Khi ConfigMap được cập nhật, file mount dạng volume có thể được kubelet cập nhật sau một khoảng trễ. Tuy nhiên, ứng dụng phải chủ động theo dõi/reload file để đọc giá trị mới. File được mount qua subPath không nhận cập nhật theo cơ chế này. Biến môi trường lấy từ ConfigMap không tự thay đổi trong process đang chạy; thường cần rollout Pod mới.

Vì vậy, ví dụ ConfigMap phù hợp cho cấu hình lab hoặc thay đổi cần restart có kiểm soát. Với kill switch cần phản ứng nhanh, thường cần flag SDK/control plane có push/polling, local cache và cơ chế xác nhận trạng thái.

### 10.2. Cập nhật ConfigMap trong lab

~~~bash
kubectl -n demo-flags get configmap checkout-feature-flags -o yaml

kubectl -n demo-flags patch configmap checkout-feature-flags \
  --type merge \
  -p '{"data":{"flags.yaml":"checkout:\n  newPricing:\n    enabled: false\n  paymentV2:\n    enabled: false\n"}}'

kubectl -n demo-flags get pods -l app=checkout
~~~

Lệnh patch thay đổi ConfigMap. Nó không tự bảo đảm ứng dụng đã reload hoặc mọi request đã đi theo trạng thái OFF. Cần kiểm tra log/config revision của từng Pod và gửi request kiểm chứng.

### 10.3. Rollback artifact độc lập với flag

Nếu lỗi nằm trong code nền, có thể đưa Deployment về revision cũ:

~~~bash
kubectl -n demo-flags rollout history deployment/checkout
kubectl -n demo-flags rollout undo deployment/checkout
kubectl -n demo-flags rollout status deployment/checkout --timeout=300s
~~~

Lệnh undo thay Pod template về revision trước theo lịch sử Deployment. Nó không tự đặt lại ConfigMap, feature flag ở control plane, database migration hoặc dữ liệu nghiệp vụ. Sau rollback phải kiểm tra flag vẫn có giá trị phù hợp và Pod v1 đọc được cấu hình/schema hiện tại.

## 11. Quy trình ứng phó sự cố: chọn đúng thứ tự

Một runbook tốt bắt đầu bằng containment, sau đó xác định artifact và dữ liệu.

### Bước 1 — Đánh giá tác động

- Feature/flag nào đang ON?
- Version nào đang phục vụ?
- Tỷ lệ request, tenant và region bị ảnh hưởng?
- Có giao dịch, message hoặc dữ liệu đã ghi không?
- Có side effect ở đối tác bên ngoài không?
- Lỗi nằm trong nhánh flag hay thành phần dùng chung?

### Bước 2 — Dừng phát sinh thêm

Nếu lỗi gắn với hành vi có flag và nhánh fallback an toàn:

1. Tắt flag ở control plane.
2. Xác minh config đã tới mọi instance/worker.
3. Kiểm tra request mới không còn vào nhánh lỗi.
4. Chặn job/consumer/producer liên quan nếu chúng không được điều khiển bởi flag.
5. Theo dõi error rate và side effect.

Nếu flag không đáng tin cậy, lỗi xảy ra trước khi evaluate flag hoặc có nguy cơ bảo mật, dùng biện pháp containment khác như route về backend ổn định, maintenance, scale worker về 0 hoặc rollback artifact theo runbook.

### Bước 3 — Quyết định artifact

Rollback artifact khi:

- Lỗi nền vẫn còn sau khi flag OFF.
- Flag không bao phủ mọi code path.
- Runtime/dependency của phiên bản mới không ổn định.
- Không thể tin cậy cơ chế flag hoặc config propagation.
- Có artifact cũ tương thích với dữ liệu hiện tại.

Trước rollback, xác nhận image/config/revision, schema, event và cache tương thích. Nếu không tương thích, cân nhắc forward fix.

### Bước 4 — Đánh giá dữ liệu đã ghi

- Xác định khoảng thời gian flag ON và các instance đã áp dụng.
- Truy vấn các bản ghi được tạo/cập nhật trong khoảng ảnh hưởng.
- Ghép request ID, transaction ID, event ID và audit log.
- Đối soát với ledger hoặc nguồn dữ liệu chuẩn.
- Xác định duplicate, missing, malformed hoặc giá trị sai.
- Phân loại dữ liệu cần repair, compensation hoặc restore.

### Bước 5 — Phục hồi và xác minh

- Thực hiện data repair/compensation theo change record đã duyệt.
- Kiểm tra tính idempotent và kết quả dry-run.
- Chạy đối soát sau thao tác.
- Kiểm tra request mới, SLI, queue và downstream.
- Giữ flag OFF cho đến khi bản sửa được kiểm thử.
- Ghi nhận owner và quyết định mở lại tính năng.

## 12. Mẫu ma trận quyết định

| Dấu hiệu | Hành động đầu tiên | Hành động tiếp theo | Không được giả định |
| --- | --- | --- | --- |
| Lỗi chỉ ở tính năng mới, fallback an toàn | Tắt flag | Quan sát và điều tra | Dữ liệu cũ đã được sửa |
| Lỗi toàn bộ process hoặc middleware | Containment/rollback artifact | Forward fix nếu cần | Flag OFF sẽ chữa lỗi nền |
| Flag OFF nhưng một số Pod vẫn xử lý tính năng | Xác minh propagation/cache | Restart/reload hoặc biện pháp routing theo runbook | Control plane đã cập nhật là mọi instance đã nhận |
| Dữ liệu đã ghi sai | Dừng phát sinh thêm | Repair/compensation/restore | Rollback image sẽ đảo dữ liệu |
| Schema mới không tương thích code cũ | Dừng ghi hoặc forward fix | Migration tương thích/phục hồi có kiểm soát | Có thể undo code ngay |
| Giao dịch ngoài hệ thống đã gửi | Kill switch/containment | Đối soát và compensation với owner | Không trả response nghĩa là chưa có side effect |
| Flag provider mất kết nối | Áp dụng fallback đã thiết kế | Khôi phục control plane và xác minh instance | Giá trị flag OFF đã tới runtime |
| Lỗi bảo mật | Dừng đường truy cập bị ảnh hưởng | Hotfix/rollback, rotate secret, audit | Release flag thay thế authorization |

## 13. Bài thực hành: xử lý một release có feature flag

### Mục tiêu

- Deploy v2 với tính năng mới đang OFF.
- Bật flag cho cohort thử nghiệm.
- Mô phỏng lỗi tính năng và tắt flag.
- Mô phỏng lỗi nền cần rollback artifact.
- Tạo dữ liệu thử sai và thực hiện repair/compensation.
- Xác minh từng thao tác có tác động khác nhau.

### Điều kiện lab

- Kubernetes cluster thử nghiệm và kubectl.
- Namespace demo-flags.
- Ứng dụng checkout v1/v2 hỗ trợ feature flag server-side.
- ConfigMap hoặc flag provider giả lập.
- Database sandbox có audit log.
- Payment/email provider giả lập, không dùng hệ thống thật.
- Dashboard phân tách version và flag cohort.

### Thực hành A — Tắt flag mà không rollback image

1. Deploy v2 với newPricing OFF.
2. Xác nhận image v2 đang chạy và response vẫn dùng logic cũ.
3. Bật newPricing ON cho một cohort lab.
4. Gửi request đại diện và ghi lại version, flag evaluation và kết quả.
5. Mô phỏng lỗi tính giá trong nhánh mới.
6. Tắt flag.
7. Xác nhận tất cả Pod/worker nhận trạng thái OFF và request mới quay về logic cũ.
8. Kiểm tra image vẫn là v2; không có rollout mới chỉ vì flag đổi.

**Kết quả cần ghi:** thời gian từ thao tác OFF đến khi toàn bộ instance xác nhận, request nào đã vào nhánh mới và dữ liệu nào đã phát sinh.

### Thực hành B — Rollback artifact

1. Giữ flag OFF.
2. Mô phỏng lỗi nền ở v2, ví dụ middleware làm hỏng endpoint health.
3. Xác nhận tắt flag không sửa lỗi.
4. Kiểm tra revision v1 còn tương thích schema/config hiện tại.
5. Rollback Deployment về v1.
6. Kiểm tra rollout status, endpoint và request thật.
7. Xác minh trạng thái flag sau rollback.

**Kết quả cần ghi:** artifact trước/sau, revision, thời gian phục hồi và trạng thái flag.

### Thực hành C — Data repair

1. Trong sandbox, bật flag và tạo một số bản ghi có lỗi tính toán có chủ đích.
2. Tắt flag để ngăn phát sinh thêm.
3. Truy vấn các bản ghi trong khoảng ảnh hưởng theo release ID/time range.
4. Chạy dry-run script để tính giá trị cần điều chỉnh.
5. Kiểm tra số lượng, tổng tiền và idempotency key.
6. Chạy compensation hoặc repair trong sandbox.
7. Đối soát kết quả và lưu audit record.

**Kết quả cần ghi:** số bản ghi bị ảnh hưởng, số bản ghi đã sửa, tổng chênh lệch trước/sau và bằng chứng thao tác có thể truy vết.

### Thực hành D — Flag provider mất kết nối

1. Tắt kết nối đến flag provider trong lab.
2. Quan sát ứng dụng dùng last-known-good hoặc default đã cấu hình.
3. Kiểm tra flag nhạy cảm có fail closed như policy không.
4. Khôi phục provider và xác nhận config revision đồng bộ.
5. Ghi nhận thời gian propagation và cảnh báo.

### Nhật ký lab

| Mốc | Artifact | Flag | Dữ liệu | Hành động | Bằng chứng |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | OFF | Hợp lệ | Baseline | Version/SLI |
| Deploy | v2 | OFF | Chưa đổi | Deploy | Image digest |
| Enable | v2 | ON cohort | Có bản ghi mới | Thử nghiệm | Flag revision |
| Incident | v2 | ON | Có dữ liệu sai | Phát hiện | Audit/diff |
| Containment | v2 | OFF | Dữ liệu cũ còn nguyên | Tắt flag | Mọi instance OFF |
| Artifact recovery | v1 | OFF | Schema tương thích | Rollback code | Rollout status |
| Data recovery | v1 | OFF | Đã repair | Compensation | Đối soát |
| Verify | v1 | OFF | Hợp lệ | Xác minh | SLI/audit |

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi tắt flag là rollback hoàn chỉnh | Code mới vẫn chạy và dữ liệu đã ghi vẫn còn | Xác định rõ phạm vi flag và kiểm tra artifact/data riêng |
| Coi rollback image sẽ đảo database | Code cũ có thể không đọc được state mới | Thiết kế migration tương thích và data recovery |
| Chỉ tắt flag ở frontend | Client vẫn có thể gọi API trực tiếp | Kiểm tra ở backend và service thực hiện side effect |
| Không kiểm tra worker/cron | Tác vụ nền tiếp tục tạo side effect | Lập inventory mọi consumer và scheduler |
| Flag provider mất kết nối nhưng không có default | Instance có thể dùng trạng thái không xác định | Thiết kế fail-safe, cache và fallback |
| Tắt flag nhưng không xác minh propagation | Một số Pod vẫn bật tính năng | Theo dõi config revision/ack theo instance |
| Bỏ qua dữ liệu đã phát sinh | Giao dịch sai tồn tại sau incident | Audit, đối soát và compensation |
| Reverse migration tùy tiện | Mất dữ liệu hoặc phá consumer | Chỉ reverse migration đã thiết kế và thử |
| Dùng flag thay authorization | Người dùng có thể gọi API trái quyền | Authorization phải kiểm tra độc lập phía server |
| Giữ flag tạm thời vô thời hạn | Tăng độ phức tạp và nhánh code chết | Owner, expiry date và cleanup task |
| Không ghi ai thay đổi flag | Khó điều tra và audit | RBAC, audit log và change record |
| Bật lại ngay sau incident | Lỗi có thể tái diễn | Chỉ mở lại sau fix, test, approval và rollout có kiểm soát |

## 15. Tự kiểm tra kiến thức

1. Khi tắt feature flag, image/container đang chạy có tự quay về phiên bản trước không?
2. Vì sao tắt flag không sửa được dữ liệu đã ghi sai?
3. Một lỗi middleware xuất hiện trước khi ứng dụng evaluate flag. Tắt flag có đủ không?
4. Khi nào nên tắt flag trước rồi mới rollback artifact?
5. Nếu v2 đã ghi schema mới mà v1 không đọc được, cần làm gì trước khi rollback?
6. Vì sao ConfigMap update không đồng nghĩa mọi process đã nhận giá trị mới?
7. Tại sao ẩn nút trên frontend không phải cơ chế kill switch an toàn?
8. Một worker không kiểm tra flag vẫn xử lý message mới. Cần bổ sung kiểm soát nào?
9. Khi nào dùng compensation thay vì restore toàn bộ database?
10. Những bằng chứng nào xác nhận incident đã được phục hồi hoàn toàn?

**Gợi ý đối chiếu:** (1) không, flag chỉ đổi nhánh hành vi; (2) dữ liệu đã commit không tự bị đảo; (3) không, cần containment hoặc rollback artifact; (4) khi nhánh tính năng gây lỗi và fallback an toàn, cần dừng phát sinh trước khi điều tra; (5) xác định data compatibility, forward fix/repair hoặc restore plan; (6) ứng dụng phải reload/watch file hoặc nhận config từ SDK; env var không tự đổi trong process đang chạy; (7) API vẫn có thể được gọi trực tiếp; (8) tắt consumer/producer, kiểm tra flag tại worker và kiểm soát queue; (9) khi giao dịch riêng lẻ có thể điều chỉnh theo nghiệp vụ mà không cần phục hồi toàn bộ DB; (10) flag propagation, artifact/version, request/SLI, dữ liệu, queue, side effect và audit đều được xác minh.

---

**Nguyên tắc vận hành:** tắt flag để ngừng một hành vi, rollback artifact để thay code đang chạy và phục hồi dữ liệu để sửa trạng thái đã ghi. Chọn hành động theo nguyên nhân, kiểm tra tính tương thích trước khi quay về phiên bản cũ và luôn xác minh side effect/dữ liệu sau khi hệ thống đã ổn định.
