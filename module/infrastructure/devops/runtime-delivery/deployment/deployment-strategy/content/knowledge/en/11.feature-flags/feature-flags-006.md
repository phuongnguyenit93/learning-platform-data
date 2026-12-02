# Sử dụng kill switch để tắt hành vi mới khi có sự cố

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, feature flag cho phép bật hoặc tắt một hành vi mà không cần phát hành lại toàn bộ ứng dụng. Kill switch là loại cờ được thiết kế cho tình huống khẩn cấp: khi tính năng mới gây lỗi, tăng tải, làm sai dữ liệu hoặc ảnh hưởng người dùng, người có quyền có thể tắt nhanh hành vi đó trong khi dịch vụ tiếp tục chạy bằng đường xử lý ổn định.

Kill switch bổ sung một lớp kiểm soát trong các chiến lược Recreate, Rolling Update, Blue-Green và Canary. Nhóm có thể dừng hành vi mới ở tầng ứng dụng trong khi điều tra bản phát hành, giảm tác động trong lúc chuẩn bị rollback hoặc giữ nguyên phiên bản đang chạy nếu chỉ một chức năng cần được vô hiệu hóa. Tuy nhiên, kill switch chỉ hữu ích khi được thiết kế, kiểm thử, phân quyền và quan sát trước khi xảy ra sự cố.

## 1. Kill switch là gì và giải quyết vấn đề nào?

Kill switch là feature flag có khả năng vô hiệu hóa nhanh một hành vi cụ thể. Ứng dụng kiểm tra giá trị flag tại điểm thực thi tính năng; khi flag tắt, ứng dụng bỏ qua nhánh mới và chuyển sang hành vi an toàn đã được xác định.

Ví dụ, dịch vụ checkout vừa phát hành luồng tính giá mới. Sau khi bật cho một phần người dùng, nhóm phát hiện một số đơn hàng được tính sai phí vận chuyển. Nếu luồng tính giá mới được bảo vệ bằng `checkout_new_pricing_enabled`, người vận hành có thể tắt flag để ứng dụng quay về logic tính giá ổn định đã giữ lại trong phiên bản hiện tại.

Kill switch hữu ích khi:

- Hành vi mới gây lỗi nghiệp vụ nhưng tiến trình ứng dụng và hạ tầng vẫn hoạt động.
- Một tích hợp bên ngoài bị lỗi hoặc có nguy cơ tạo side effect lặp.
- Một thuật toán mới làm tăng CPU, memory, latency hoặc tải database.
- Một nhóm người dùng hoặc một khu vực bị ảnh hưởng và cần giới hạn phạm vi.
- Nhóm cần thời gian điều tra trước khi quyết định rollback toàn bộ phiên bản.

Kill switch không thay thế rollback. Nó chỉ tắt hành vi được bảo vệ bởi flag; nếu bản phát hành còn thay đổi schema database, thư viện nền, API hoặc các luồng khác, tắt một tính năng có thể chưa đủ để khôi phục dịch vụ.

## 2. Phân biệt kill switch với các loại feature flag khác

Không phải mọi feature flag đều có mục tiêu và thời gian tồn tại giống nhau.

| Loại flag | Mục đích | Ví dụ | Cách quản lý |
|---|---|---|---|
| Release flag | Phát hành tính năng khi mã đã được triển khai nhưng chưa muốn bật cho người dùng | Bật trang checkout mới sau khi kiểm thử | Có kế hoạch loại bỏ sau khi phát hành hoàn tất |
| Experiment flag | Chia nhóm để so sánh kết quả hoặc A/B test | Hiển thị hai biến thể giao diện | Có thời hạn, nhóm thử nghiệm và tiêu chí kết thúc |
| Ops / Kill switch | Tắt hành vi khi có sự cố hoặc khi cần giảm tải | Tắt tính năng đề xuất gây quá tải database | Phải có người sở hữu, quyền khẩn cấp và quy trình diễn tập |
| Permission flag | Kiểm soát quyền hoặc khả năng sử dụng theo gói/tài khoản | Bật báo cáo nâng cao cho khách hàng được cấp phép | Cần gắn với mô hình phân quyền, không dùng thay authorization kiểm tra bảo mật |

Kill switch nên có tên thể hiện rõ hành vi có thể tắt, ví dụ `checkout_new_pricing_enabled` hoặc `recommendation_engine_enabled`. Tránh tên mơ hồ như `new_mode`, `flag_17` hoặc `temporary_switch` vì người trực sự cố cần hiểu ngay tác động của thao tác.

## 3. Thiết kế đường xử lý an toàn khi flag tắt

### 3.1. Bảo vệ đúng ranh giới hành vi

Đặt kiểm tra flag ở vị trí có thể ngăn hành vi nguy hiểm trước khi tạo side effect. Ví dụ, nếu tính năng mới gọi cổng thanh toán, kiểm tra flag trước khi tạo payment intent hoặc gửi lệnh capture. Tắt flag sau khi giao dịch đã được gửi đi không thể tự thu hồi giao dịch đó.

Đường xử lý khi flag tắt cần được xác định trước:

- Chuyển về logic ổn định cũ đã được giữ trong ứng dụng.
- Bỏ qua tính năng tùy chọn và tiếp tục luồng chính.
- Trả thông báo có kiểm soát nếu chức năng không thể thay thế an toàn.
- Từ chối một thao tác nguy hiểm nếu không có fallback đúng đắn.

Không nên để nhánh `else` rỗng hoặc trả về dữ liệu mặc định không hợp lệ. Nếu tắt tính năng tìm kiếm nâng cao, ứng dụng có thể dùng tìm kiếm cơ bản; nếu tắt một bước xác thực quan trọng, không được tự động bỏ qua kiểm tra bảo mật.

### 3.2. Ví dụ kiểm tra flag trong ứng dụng

Ví dụ TypeScript đơn giản:

```typescript
async function calculateCheckout(input: CheckoutInput) {
  const enabled = await flags.getBoolean(
    "checkout_new_pricing_enabled",
    { tenantId: input.tenantId },
    false
  );

  if (!enabled) {
    return calculateCheckoutLegacy(input);
  }

  return calculateCheckoutV2(input);
}
```

Giá trị mặc định `false` giúp ứng dụng khởi động theo đường ổn định khi chưa lấy được cấu hình. Trong hệ thống thực tế, client flag thường dùng cache cục bộ để không phải gọi dịch vụ flag trên từng request. Cần định nghĩa rõ cache, thời gian cập nhật và hành vi khi nguồn cấu hình không truy cập được.

Nếu việc đọc flag bất đồng bộ làm tăng latency, có thể dùng snapshot cấu hình đã xác thực và cập nhật nền. Tuy nhiên, kill switch cần thời gian truyền thay đổi có giới hạn và có thể đo được; cache quá lâu khiến người vận hành tưởng đã tắt nhưng instance vẫn chạy tính năng mới.

### 3.3. Không dùng flag thay cho kiểm tra quyền

Feature flag trả lời câu hỏi “hành vi có đang được bật không?”. Authorization trả lời “người gọi này có được phép thực hiện hành động không?”. Hai kiểm tra có mục tiêu khác nhau.

Ví dụ, flag `admin_export_enabled` không thể thay thế kiểm tra người dùng có quyền export dữ liệu của tenant đó. Nếu flag bị bật nhầm, authorization vẫn phải ngăn người dùng trái phép. Ngược lại, tắt kill switch không nên làm thay đổi quyền truy cập của người dùng vào các chức năng khác.

## 4. Chọn phạm vi tắt phù hợp

Kill switch có thể áp dụng ở nhiều phạm vi. Phạm vi càng rộng thì khả năng giảm tác động càng lớn, nhưng cũng có thể làm gián đoạn nhiều người dùng hơn mức cần thiết.

| Phạm vi | Khi sử dụng | Ví dụ |
|---|---|---|
| Global | Sự cố nghiêm trọng ảnh hưởng toàn bộ dịch vụ | Tắt thuật toán tính giá mới trên mọi request |
| Region / zone | Sự cố chỉ xảy ra ở một khu vực hoặc failure domain | Tắt xử lý ảnh mới tại một region |
| Tenant / customer | Một nhóm khách hàng hoặc tenant bị ảnh hưởng | Tắt tích hợp mới cho tenant gặp lỗi |
| Cohort / percentage | Muốn giảm dần phạm vi hoặc dừng thử nghiệm theo nhóm | Tắt với nhóm canary 10% người dùng |
| Request / operation | Một loại thao tác cụ thể gây lỗi | Tắt xuất báo cáo định dạng mới nhưng giữ các API khác |

Thiết kế nên hỗ trợ cả thao tác khẩn cấp global và phạm vi hẹp khi có thể. Cần định nghĩa thứ tự ưu tiên giữa các rule. Ví dụ, global off phải luôn thắng tenant on; không để một cấu hình cấp tenant vô tình bật lại hành vi đã bị tắt khẩn cấp toàn hệ thống.

## 5. Giá trị mặc định và hành vi khi dịch vụ flag gặp lỗi

Một kill switch cần quy định rõ cách xử lý khi ứng dụng không thể đọc cấu hình.

- **Fail safe / default off:** hành vi mới được tắt nếu không có cấu hình đáng tin cậy. Phù hợp với tính năng mới, rủi ro cao hoặc có fallback ổn định.
- **Fail open:** tiếp tục hành vi hiện tại hoặc dùng giá trị cache khi nguồn flag lỗi. Chỉ phù hợp nếu hành vi đó đã được đánh giá an toàn và việc tắt có thể gây hậu quả lớn hơn.
- **Last known good:** dùng snapshot hợp lệ gần nhất trong thời gian giới hạn, đồng thời cảnh báo cấu hình đã cũ.

Không có một chính sách duy nhất cho mọi flag. Ví dụ, kill switch bảo vệ một thuật toán mới có thể mặc định tắt khi không đọc được cấu hình. Nhưng một flag điều khiển đường xử lý thiết yếu cần được thiết kế để tránh làm dịch vụ mất khả năng phục vụ khi flag provider gặp sự cố. Quyết định phải dựa trên rủi ro nghiệp vụ, không chọn fail-open hoặc fail-closed theo thói quen.

Với flag liên quan đến an toàn hoặc bảo mật, không được để mất kết nối đến flag provider làm ứng dụng bỏ qua kiểm tra bắt buộc. Những kiểm tra bảo mật cốt lõi phải được thực thi độc lập với release flag.

## 6. Truyền thay đổi flag đến mọi instance

Khi người vận hành tắt flag, thay đổi phải đến được tất cả instance đang xử lý request. Một số cách phân phối thường gặp:

- **Polling:** SDK hỏi flag provider theo chu kỳ. Dễ triển khai nhưng độ trễ cập nhật phụ thuộc chu kỳ polling.
- **Push / streaming:** provider gửi sự kiện thay đổi đến SDK. Có thể cập nhật nhanh hơn nhưng cần xử lý mất kết nối, reconnect và đồng bộ lại.
- **Local cache / snapshot:** instance dùng cấu hình lưu cục bộ để giảm độ trễ và phụ thuộc mạng. Cần TTL, version và cơ chế refresh.
- **Environment/config file:** tiến trình đọc cấu hình khi khởi động hoặc reload. Cập nhật có thể cần restart/reload và không phù hợp cho kill switch yêu cầu phản ứng rất nhanh nếu chưa có cơ chế hot reload.

Đặt một mục tiêu thời gian truyền cấu hình, ví dụ tất cả instance nhận thay đổi trong tối đa 30 giây. Đây chỉ là ví dụ; dịch vụ quan trọng có thể cần mục tiêu ngắn hơn. Cần đo thời gian từ lúc người vận hành xác nhận tắt đến lúc request cuối cùng không còn chạy nhánh mới.

Các yếu tố cần tính đến:

- Poll interval và cache TTL.
- Thời gian reconnect khi SDK mất kết nối.
- Số instance, region và zone cần cập nhật.
- Cấu hình cũ còn tồn tại trong bộ nhớ của instance không?
- Instance mới khởi động có tải snapshot mới nhất không?
- Có xác nhận version/config revision từ từng instance không?
- Nếu một instance không cập nhật, có cơ chế cảnh báo, drain hoặc cô lập instance đó không?

Không chỉ dựa vào thông báo “flag đã tắt” ở giao diện quản trị. Hệ thống cần cung cấp trạng thái áp dụng, revision và thời điểm cập nhật để xác minh instance nào đã nhận cấu hình.

## 7. Quyền khẩn cấp, bảo vệ thao tác và audit

Kill switch có thể ảnh hưởng trực tiếp đến dịch vụ nên quyền thao tác phải rõ ràng. Không nên để mọi developer hoặc người dùng dashboard đều có thể tắt/bật flag production.

Một mô hình quyền phù hợp có thể gồm:

| Vai trò | Quyền |
|---|---|
| Viewer / Observer | Xem trạng thái flag, lịch sử thay đổi và metric; không sửa cấu hình |
| Feature Owner | Tạo, chỉnh sửa và bật/tắt flag trong phạm vi dịch vụ được giao |
| On-call / Incident Responder | Tắt kill switch khẩn cấp theo runbook, có audit bắt buộc |
| Approver | Phê duyệt thay đổi có tác động rộng hoặc bật lại sau sự cố |
| Platform / Security Admin | Quản lý quyền, policy, provider và khóa xác thực |

Với thao tác khẩn cấp, có thể cho phép on-call tắt ngay mà không chờ phê duyệt trước, nhưng phải ghi nhận lý do và thông báo sau thao tác theo quy trình. Việc bật lại sau sự cố thường cần review vì có thể tái kích hoạt nguyên nhân gây lỗi.

Audit record nên ghi:

- Tên flag, giá trị trước và sau, phạm vi áp dụng.
- Người hoặc service account thực hiện.
- Thời điểm, môi trường, revision cấu hình.
- Lý do hoặc incident/change ID.
- Kết quả phân phối đến instance và trạng thái xác nhận.
- Người phê duyệt hoặc người xác nhận bật lại.

Tránh ghi token hoặc dữ liệu nhạy cảm trong phần lý do. Bảo vệ audit log khỏi chỉnh sửa trái phép và giữ theo chính sách lưu trữ của tổ chức.

## 8. Quan sát hiệu quả của kill switch

Sau khi tắt flag, nhóm cần xác nhận hành vi mới thực sự ngừng chạy và dịch vụ trở lại trạng thái chấp nhận được. Theo dõi ít nhất:

- Số instance đã nhận revision mới và số instance còn dùng cấu hình cũ.
- Số request đi qua nhánh mới so với nhánh fallback.
- Error rate, latency p95/p99, throughput và tỷ lệ timeout.
- CPU, memory, connection pool, queue lag và tải dependency.
- Chỉ số nghiệp vụ như tỷ lệ thanh toán thành công, đơn hàng hợp lệ hoặc tác vụ hoàn tất.
- Cảnh báo về flag provider, cache stale, instance không đồng bộ hoặc lỗi fallback.

Một kill switch có thể được đánh giá là đã tắt khi mọi instance cần thiết đã nhận cấu hình, metric cho thấy nhánh mới không còn được gọi, và các chỉ số phục hồi. Nếu request vẫn chạy nhánh mới sau thời hạn dự kiến, hãy kiểm tra instance bị mất kết nối, cache không refresh, đường code không đọc flag hoặc request đã bắt đầu trước khi flag đổi.

## 9. Kill switch phối hợp với các chiến lược triển khai

| Chiến lược | Vai trò của kill switch | Hành động khi có sự cố |
|---|---|---|
| Recreate | Tắt hành vi mới trong phiên bản đang chạy nếu code có fallback | Giảm tác động trước hoặc trong lúc chuẩn bị triển khai lại phiên bản cũ |
| Rolling Update | Tắt nhánh mới trên các Pod đã cập nhật mà không nhất thiết phải dừng toàn bộ rollout | Dừng tăng batch, tắt flag, quan sát rồi quyết định tiếp tục hoặc rollback |
| Blue-Green | Tắt tính năng mới trong môi trường active hoặc trước khi chuyển traffic | Tắt flag trên môi trường mới; nếu không đủ, chuyển route về môi trường cũ |
| Canary | Tắt tính năng trong nhóm canary hoặc toàn hệ thống | Tắt flag hoặc đưa weight canary về 0; xác minh cả traffic và nhánh code |

Kill switch và traffic routing điều khiển hai việc khác nhau. Đưa Canary về 0% traffic ngăn request mới đến phiên bản canary nhưng không nhất thiết tắt hành vi mới ở stable. Tắt feature flag trên toàn hệ thống có thể giữ nguyên phiên bản và traffic nhưng chuyển tất cả request sang đường xử lý cũ. Trong sự cố, đôi khi cần thực hiện cả hai.

## 10. Ví dụ thực hành: tắt luồng tính giá mới trên Kubernetes

Giả sử dịch vụ checkout chạy sáu Pod và đã bật `checkout_new_pricing_enabled` cho 10% người dùng. Dashboard phát hiện tỷ lệ đơn hàng có phí vận chuyển sai tăng vượt ngưỡng. Nhóm trực sự cố cần tắt tính năng nhanh.

**Bước 1 — Xác nhận phạm vi.** Observer kiểm tra metric theo version, tenant và cohort; xác định lỗi gắn với nhánh tính giá mới, không phải sự cố database chung.

**Bước 2 — Tắt flag.** On-call có quyền khẩn cấp đổi `checkout_new_pricing_enabled` thành `false` ở phạm vi global hoặc cohort bị ảnh hưởng theo runbook. Hệ thống ghi audit record và phát hành revision cấu hình mới.

**Bước 3 — Xác minh phân phối.** Kiểm tra các Pod đã nhận revision mới. Nếu SDK polling mỗi 10 giây, chờ quá thời gian propagation đã định và kiểm tra metric nhánh `calculateCheckoutV2` giảm về 0. Không chỉ dựa vào trạng thái flag trên dashboard.

**Bước 4 — Kiểm tra phục hồi.** Theo dõi tỷ lệ đơn hàng hợp lệ, error rate, latency và database load. Nếu các chỉ số trở lại ngưỡng, tiếp tục giữ flag tắt trong lúc điều tra nguyên nhân.

**Bước 5 — Đánh giá rollback.** Nếu lỗi không chỉ nằm ở hành vi được flag bảo vệ hoặc dữ liệu đã bị ghi sai, dừng rollout và cân nhắc rollback phiên bản. Tắt flag không tự sửa các đơn hàng đã tính sai; cần quy trình rà soát và điều chỉnh dữ liệu nghiệp vụ.

Một ConfigMap có thể chứa cấu hình flag đơn giản cho môi trường nội bộ, nhưng ConfigMap không tự cung cấp RBAC theo từng flag, audit workflow, phân phối tức thời hay xác nhận từng instance. Với kill switch production, nên dùng flag provider hoặc control plane có xác thực, phân quyền, audit, propagation và trạng thái áp dụng rõ ràng. Không lưu secret trong ConfigMap.

## 11. Kiểm thử kill switch trước khi cần dùng

Kill switch cần được kiểm tra như một phần của release readiness:

1. **Kiểm thử chức năng:** khi flag bật, nhánh mới chạy; khi tắt, fallback đúng và không mất dữ liệu.
2. **Kiểm thử propagation:** thay đổi đến tất cả instance trong thời gian mục tiêu ở nhiều zone/region.
3. **Kiểm thử mất kết nối provider:** xác minh default, last known good, cache TTL và cảnh báo hoạt động đúng.
4. **Kiểm thử tải:** tắt flag khi có traffic cao, bảo đảm không tạo spike hoặc restart hàng loạt.
5. **Kiểm thử quyền:** viewer không sửa được flag; on-call chỉ thao tác trong phạm vi được giao; thay đổi được audit.
6. **Diễn tập sự cố:** thực hiện tắt flag theo runbook, đo thời gian từ thao tác đến khi nhánh mới ngừng được gọi.
7. **Kiểm thử bật lại:** xác định điều kiện, phê duyệt và bước canary nhỏ trước khi bật lại toàn bộ.

## 12. Vòng đời và dọn dẹp flag

Flag tạm thời dễ bị quên và làm code phức tạp. Mỗi flag nên có:

- Owner chịu trách nhiệm.
- Mục đích và hành vi được kiểm soát.
- Giá trị mặc định và fallback.
- Phạm vi áp dụng và thứ tự ưu tiên rule.
- Ngưỡng hoặc điều kiện dùng kill switch.
- Ngày xem xét hoặc ngày dự kiến loại bỏ.
- Runbook, dashboard và quyền khẩn cấp liên quan.

Sau khi phát hành ổn định, nhóm cần quyết định giữ flag như một ops kill switch lâu dài hay loại bỏ nó. Nếu giữ lâu dài, tiếp tục kiểm tra quyền, audit, propagation và runbook. Nếu loại bỏ, xóa cả nhánh code cũ, cấu hình flag, rule, dashboard và tài liệu liên quan sau khi xác nhận không còn phụ thuộc.

## 13. Checklist sử dụng kill switch

- [ ] Hành vi nguy hiểm hoặc mới có flag riêng với tên rõ ràng.
- [ ] Flag được kiểm tra trước khi thực hiện side effect.
- [ ] Đường fallback khi flag tắt đã được xác định và kiểm thử.
- [ ] Giá trị mặc định và hành vi khi flag provider lỗi được ghi rõ.
- [ ] Có mục tiêu propagation và cách xác minh từng instance đã nhận cấu hình.
- [ ] Có thể tắt global và theo phạm vi hẹp khi phù hợp.
- [ ] Quyền viewer, owner, on-call và approver được tách biệt.
- [ ] Thao tác khẩn cấp có audit record và lý do.
- [ ] Dashboard theo dõi flag revision, nhánh code, error rate, latency và chỉ số nghiệp vụ.
- [ ] Có runbook phân biệt tắt flag, dừng rollout, chuyển traffic và rollback.
- [ ] Đã diễn tập tắt flag khi tải cao và khi flag provider mất kết nối.
- [ ] Có owner và lịch rà soát/xóa flag tạm thời.

Kill switch hiệu quả khi người trực có thể tắt đúng hành vi trong thời gian dự kiến, mọi instance nhận được thay đổi, fallback giữ được tính đúng đắn và các chỉ số xác nhận tác động đã dừng. Hãy chuẩn bị và diễn tập cơ chế này trước khi phát hành tính năng mới để nó thực sự giúp giảm rủi ro khi có sự cố.
