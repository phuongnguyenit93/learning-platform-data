# Tách bật tính năng khỏi triển khai mã bằng cờ tính năng (feature flag)

Một phiên bản ứng dụng có thể được triển khai lên production nhưng tính năng mới bên trong vẫn chưa được bật cho người dùng. **Feature flag** (cờ tính năng) là cơ chế điều khiển hành vi của ứng dụng bằng một giá trị cấu hình có thể thay đổi độc lập với việc build và deploy mã. Nhờ đó, nhóm có thể đưa mã mới lên môi trường, kiểm tra trong phạm vi nhỏ, bật theo nhóm người dùng hoặc tắt nhanh khi có sự cố mà không cần tạo một bản build mới cho mỗi lần thay đổi trạng thái tính năng.

Bài học này thuộc chương **Cờ tính năng** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module giúp người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung tập trung vào cách tách triển khai mã khỏi phát hành tính năng, lựa chọn loại flag, đánh giá người dùng, quản lý cấu hình và vòng đời flag, kết hợp feature flag với chiến lược deployment và thực hành bật/tắt tính năng an toàn trên Kubernetes hoặc cloud.

## 1. Phân biệt deploy mã và bật tính năng

Trong quy trình truyền thống, một lần deploy thường đồng thời đưa mã mới vào production và làm cho hành vi mới xuất hiện với mọi người dùng. Cách này khiến thời điểm phát hành và thời điểm kích hoạt gắn chặt với nhau. Nếu tính năng có lỗi, nhóm có thể phải rollback cả ứng dụng dù phần lớn thay đổi khác trong release vẫn tốt.

Feature flag tạo ra một lớp điều khiển giữa mã đã triển khai và hành vi được thực thi:

```text
Build và deploy mã v2
          |
          v
Mã mới có mặt trong production
          |
          v
Đọc trạng thái feature flag
          |
     +----+----+
     |         |
   OFF        ON
     |         |
     v         v
Hành vi cũ   Hành vi mới
```

Ví dụ, nhóm triển khai `checkout-api:v2` có cả logic tính phí vận chuyển mới và logic cũ. Ban đầu flag `new_shipping_pricing` ở trạng thái `false`, vì vậy người dùng tiếp tục thấy kết quả từ logic cũ. Sau khi kiểm thử và xác nhận, nhóm bật flag cho nhân viên nội bộ, sau đó một nhóm khách hàng nhỏ rồi mở rộng.

| Hoạt động | Điều thay đổi | Cần deploy lại mã? |
| --- | --- | --- |
| Build/deploy | Artifact, image, Pod hoặc instance được thay đổi | Có |
| Bật/tắt feature flag | Hành vi được chọn trong mã đã triển khai | Thường không, nếu ứng dụng hỗ trợ cập nhật flag động |
| Thay đổi cấu hình hạ tầng | Replica, CPU/RAM, route, network policy hoặc storage | Tùy thay đổi |
| Rollback ứng dụng | Phiên bản artifact hoặc cấu hình triển khai quay về bản trước | Có thao tác triển khai lại/đổi revision |

Feature flag không thay thế deployment strategy. Rolling Update vẫn quyết định cách thay Pod; Blue-Green vẫn quyết định cách chuyển môi trường; Canary vẫn điều khiển phạm vi traffic. Flag quyết định đoạn hành vi nào được chạy bên trong phiên bản đang nhận request.

## 2. Các lợi ích và giới hạn của feature flag

Feature flag hữu ích khi nhóm cần:

- Triển khai mã trước khi tính năng sẵn sàng cho toàn bộ người dùng.
- Tách lịch deploy khỏi lịch phát hành sản phẩm.
- Bật tính năng cho nhân viên, beta tester, tenant hoặc tỷ lệ người dùng được chọn.
- Tắt nhanh một hành vi lỗi bằng kill switch trong khi giữ ứng dụng hoạt động.
- Chạy thử nghiệm A/B với các biến thể có kiểm soát.
- Thực hiện migration theo nhiều bước, chẳng hạn chuyển dần từ service cũ sang service mới.
- Giảm rủi ro khi kết hợp Canary hoặc Blue-Green với các thay đổi hành vi.

Flag cũng tạo thêm độ phức tạp. Mỗi flag có thể tạo ra nhiều nhánh hành vi, nhiều tổ hợp cần kiểm thử và nhiều cấu hình có thể lệch giữa môi trường. Flag tồn tại lâu có thể trở thành mã chết hoặc làm cho logic khó hiểu. Nếu không có chủ sở hữu, ngày hết hạn và quy trình dọn dẹp, hệ thống sẽ tích lũy nhiều flag không còn ai biết trạng thái mong muốn.

Flag không sửa được một lỗi trong mã đã triển khai nếu lỗi xảy ra trước khi kiểm tra flag, nằm ở khởi tạo ứng dụng hoặc ở dependency chung. Flag cũng không tự đảo ngược dữ liệu đã ghi, migration phá hủy hay message đã phát. Cần xác định phạm vi tác động của từng flag và cách phục hồi dữ liệu riêng.

## 3. Phân loại feature flag theo mục đích

Không phải flag nào cũng có vòng đời hoặc yêu cầu vận hành giống nhau. Phân loại giúp chọn cách đặt tên, quyền thay đổi, thời hạn và chiến lược kiểm thử.

| Loại flag | Mục đích | Ví dụ | Vòng đời thường gặp |
| --- | --- | --- | --- |
| **Release flag** | Ẩn tính năng chưa phát hành hoặc mở dần theo kế hoạch | `new_checkout_flow` | Tạm thời; xóa sau khi tính năng ổn định |
| **Operational flag / kill switch** | Bật/tắt hành vi để bảo vệ dịch vụ khi có sự cố | `disable_recommendation_enrichment` | Có thể dài hạn; cần chủ sở hữu và runbook |
| **Experiment flag** | Chia người dùng vào các biến thể để đo kết quả | `checkout_button_variant` | Theo thời gian thử nghiệm; xóa sau khi kết luận |
| **Permission flag** | Kiểm soát tính năng theo quyền, gói dịch vụ hoặc hợp đồng | `advanced_export_enabled` | Có thể dài hạn; phải phối hợp authorization |
| **Migration flag** | Điều khiển chuyển dần giữa hai implementation hoặc dependency | `read_from_new_catalog` | Tạm thời; xóa sau khi chuyển đổi hoàn tất |

Không dùng feature flag làm cơ chế phân quyền duy nhất. Flag có thể quyết định tính năng được hiển thị hoặc đường xử lý được chọn, nhưng API vẫn phải xác thực người dùng và kiểm tra quyền ở server. Một client sửa JavaScript hoặc gửi request trực tiếp không được phép vượt qua kiểm soát truy cập.

### Chọn đúng loại flag

- Dùng release flag khi mã đã deploy nhưng sản phẩm chưa muốn công bố tính năng.
- Dùng kill switch cho một khả năng có thể cần tắt nhanh để bảo vệ SLO hoặc dependency.
- Dùng experiment flag khi cần gán cohort ổn định và đo kết quả theo giả thuyết.
- Dùng permission flag để phản ánh quyền sử dụng đã được xác định từ hệ thống entitlement/authorization.
- Dùng migration flag để kiểm soát việc đọc/ghi qua hệ thống cũ và mới trong thời gian chuyển đổi.

Nếu một flag đang đảm nhiệm nhiều mục đích, ví dụ vừa kiểm soát quyền truy cập vừa làm kill switch, nên tách các quyết định đó để tránh người vận hành tắt nhầm quyền nghiệp vụ khi chỉ muốn giảm tải một dependency.

## 4. Thiết kế flag và quy tắc đặt tên

Tên flag nên mô tả hành vi hoặc mục tiêu, không gắn cứng với số phiên bản triển khai. Tên như `use_v2` nhanh chóng mất ý nghĩa khi có `v3`; tên như `new_shipping_pricing` mô tả được hành vi được điều khiển.

Một quy ước hữu ích:

- Dùng tên ngắn, rõ và theo một kiểu chữ thống nhất, ví dụ `new_checkout_flow`.
- Tránh tên mơ hồ như `enable_feature`, `test_flag` hoặc `temporary`.
- Đặt flag ở phạm vi dịch vụ hoặc domain phù hợp để tránh trùng tên.
- Ghi mô tả, loại flag, owner, ngày tạo, mục tiêu, ngày xem xét và điều kiện xóa.
- Phân biệt giá trị mặc định khi không đọc được hệ thống flag với giá trị đang cấu hình trong control plane.

Ví dụ metadata cho một flag:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Key | `new_shipping_pricing` |
| Service | `checkout-api` |
| Type | Release flag |
| Owner | Nhóm Checkout |
| Default | `false` |
| Rollout | Nội bộ → 5% → 25% → 100% |
| Created | Ngày tạo flag |
| Review / expiry | Ngày đánh giá hoặc xóa dự kiến |
| Rollback behavior | Tắt flag để quay về logic cũ nếu dữ liệu tương thích |

Tên flag không nên tiết lộ dữ liệu cá nhân, tên khách hàng hoặc thông tin bảo mật. Giá trị flag cũng không phải nơi lưu secret, token hoặc dữ liệu nghiệp vụ.

## 5. Đọc và đánh giá flag trong ứng dụng

Ứng dụng cần một cách truy xuất trạng thái flag. Có thể dùng cấu hình tĩnh theo môi trường, service quản lý flag tập trung hoặc SDK hỗ trợ đánh giá flag theo user/tenant. Lựa chọn phụ thuộc yêu cầu cập nhật động, số lượng service, độ trễ, tính sẵn sàng và khả năng audit.

Ví dụ logic đơn giản:

```javascript
async function calculateShipping(order, context) {
  const enabled = await flags.evaluateBoolean(
    "new_shipping_pricing",
    context,
    false
  );

  if (enabled) {
    return calculateShippingV2(order);
  }

  return calculateShippingV1(order);
}
```

Giá trị `false` ở đây là fallback nếu SDK không có giá trị hoặc không đánh giá được flag. Với flag điều khiển tính năng mới có rủi ro cao, fallback thường nên giữ hành vi đã biết là ổn định. Với kill switch, fallback cần được chọn theo hậu quả của việc bật hay tắt; không có một mặc định phù hợp cho mọi loại flag.

### Tránh gọi flag service trên mọi request nếu không cần

SDK thường duy trì cache cục bộ hoặc nhận cập nhật cấu hình theo streaming/polling. Điều này giảm độ trễ và tránh làm mỗi request phụ thuộc vào một network call tới flag service. Tuy nhiên, cache có thể cũ trong một khoảng thời gian. Cần hiểu:

- Cấu hình được cập nhật theo push hay polling.
- Thời gian tối đa một instance có thể giữ giá trị cũ.
- Hành vi khi SDK mất kết nối hoặc khởi động lần đầu chưa tải được cấu hình.
- Cách xác minh tất cả replica đã nhận cùng một phiên bản cấu hình.
- Cách ghi nhận flag key, variant và configuration version vào telemetry.

Với quyết định cần nhất quán trong một workflow, nên đánh giá flag một lần ở ranh giới phù hợp và truyền kết quả/variant theo context đáng tin cậy. Nếu mỗi service tự đánh giá với cache khác nhau, một workflow có thể dùng nhiều biến thể ngoài dự kiến.

## 6. Đánh giá flag theo user, tenant hoặc thuộc tính

Flag có thể áp dụng cho tất cả người dùng hoặc chỉ một nhóm. Bộ đánh giá thường nhận một context gồm các thuộc tính cần thiết, ví dụ:

```json
{
  "userKey": "user-123",
  "tenantKey": "tenant-42",
  "environment": "production",
  "region": "ap-southeast-1",
  "plan": "business"
}
```

Đây là dữ liệu minh họa. Chỉ truyền những thuộc tính thực sự cần cho rule; không đưa email, số điện thoại hoặc thông tin nhạy cảm vào context nếu không có cơ sở cần thiết. Có thể dùng ID nội bộ hoặc khóa giả danh để phân nhóm.

Ví dụ rule:

| Điều kiện | Kết quả flag |
| --- | --- |
| Môi trường development | Bật cho nhóm phát triển |
| User thuộc nhóm nhân viên nội bộ | Bật |
| Tenant nằm trong danh sách beta | Bật |
| 5% user được chọn ổn định | Bật cho cohort Canary |
| Các trường hợp còn lại | Tắt |

Để cohort ổn định, hệ thống thường dùng hashing hoặc persistent assignment theo khóa user/tenant. Nếu tỷ lệ rollout thay đổi, cần quyết định có giữ nhóm đã được gán trước đó hay phân nhóm lại. Với tenant, cần đánh giá phân phối tải vì một tenant lớn có thể tạo lượng request vượt xa tỷ lệ dự kiến.

Không tin thuộc tính do client tự khai báo nếu nó quyết định quyền hoặc cohort đặc biệt. Gateway hoặc backend cần lấy user/tenant từ identity đã xác thực và loại bỏ các header giả mạo.

## 7. Kết hợp feature flag với Rolling Update, Blue-Green và Canary

Feature flag điều khiển hành vi trong mã; deployment strategy điều khiển cách phiên bản được đưa vào cluster hoặc nhận traffic. Kết hợp đúng giúp giảm rủi ro, nhưng cũng tạo thêm trạng thái cần kiểm soát.

| Chiến lược triển khai | Vai trò của feature flag | Ví dụ |
| --- | --- | --- |
| Recreate | Giữ hành vi mới tắt khi Pod mới khởi động; bật sau khi kiểm tra | Deploy `v2` trong cửa sổ bảo trì, sau đó bật tính năng mới |
| Rolling Update | Cho phép Pod cũ/mới cùng chạy nhưng chỉ bật hành vi mới khi tương thích | `v2` deploy trước với flag OFF; bật sau khi mọi Pod hỗ trợ flag |
| Blue-Green | Kiểm tra Green khi flag OFF, sau đó bật flag cho Green trước hoặc sau cutover theo kế hoạch | Green được smoke test với code mới nhưng hành vi cũ, rồi kích hoạt tính năng |
| Canary | Kết hợp traffic cohort và flag cohort để giới hạn người dùng thử | Chỉ user thuộc beta cohort nhận hành vi mới dù request đã tới `v2` |

Không nên dùng flag như một cách giả lập routing nếu mục tiêu là kiểm tra hạ tầng hoặc network path. Một request vẫn có thể vào cùng Pod nhưng flag chọn hành vi khác; điều này khác với việc định tuyến request tới hai phiên bản độc lập.

### Tránh trạng thái không tương thích giữa Pod

Trong Rolling Update, có thể có Pod `v1` chưa biết flag key và Pod `v2` có code mới. Nếu flag service bật flag ngay lập tức, một số request có thể chạy code mới trong Pod không hỗ trợ. Vì vậy, dùng trình tự:

1. Deploy code có khả năng hiểu flag nhưng giữ flag OFF.
2. Chờ mọi Pod/worker liên quan đã chạy phiên bản hỗ trợ flag.
3. Xác minh metric theo release và readiness.
4. Bật flag theo cohort hoặc tỷ lệ đã định.
5. Theo dõi và có thể tắt flag nếu cần.

Nếu không thể bảo đảm các phiên bản cùng hiểu flag hoặc cùng schema, cần giữ flag OFF cho tới khi rollout hoàn tất hoặc thiết kế tương thích giữa các phiên bản.

## 8. Dùng flag làm kill switch

Kill switch là flag vận hành cho phép vô hiệu hóa một tính năng hoặc đường xử lý khi có sự cố. Ví dụ, nếu hệ thống gợi ý sản phẩm gọi một dependency đang quá tải, nhóm có thể tắt `recommendation_enrichment` để API chính tiếp tục phục vụ.

Một kill switch cần có:

- Hành vi OFF được định nghĩa rõ: bỏ qua dependency, dùng fallback hay trả kết quả tối giản.
- Giá trị fallback an toàn nếu flag service không khả dụng.
- Người/nhóm có quyền thay đổi và audit log.
- Dashboard thể hiện trạng thái flag và số request đi qua từng nhánh.
- Runbook ghi điều kiện kích hoạt, người quyết định và cách xác nhận sau khi tắt.
- Kiểm thử định kỳ để bảo đảm flag vẫn có tác dụng và không bị mã mới bỏ qua.

Kill switch không nên là nút tắt chung cho toàn ứng dụng nếu chỉ một dependency hoặc một chức năng có vấn đề. Chia nhỏ phạm vi giúp giảm tác động tới các luồng không liên quan.

Không đặt thao tác tắt flag sau một đường xử lý đã bị treo hoặc phụ thuộc vào chính dependency đang lỗi. Flag cần được đánh giá đủ sớm và có đường cập nhật không phụ thuộc vào thành phần cần vô hiệu hóa.

## 9. Quản lý cấu hình và quyền thay đổi flag

Flag có thể ảnh hưởng trực tiếp tới hành vi production, vì vậy thay đổi flag cũng là một thay đổi vận hành cần kiểm soát. Hệ thống quản lý flag nên hỗ trợ phân quyền, môi trường, audit và lịch sử cấu hình.

Các nguyên tắc nên áp dụng:

- **Tách môi trường:** development, staging và production có cấu hình riêng; không tự động sao chép trạng thái production sang môi trường khác.
- **Least privilege:** người dùng chỉ được thay đổi flag trong phạm vi dịch vụ/môi trường được giao.
- **Audit:** ghi ai thay đổi, thời điểm, giá trị trước/sau và lý do.
- **Review:** flag ảnh hưởng tới thanh toán, dữ liệu hoặc quyền truy cập cần có quy trình phê duyệt phù hợp.
- **Change history:** có thể xem và khôi phục cấu hình trước đó.
- **Validation:** kiểm tra rule, context và giá trị mặc định trước khi áp dụng.
- **Secret management:** không lưu credential hoặc khóa bí mật trong flag value.

Với flag có tác động lớn, nên có giới hạn tỷ lệ hoặc phạm vi bật tối đa để tránh một thao tác nhầm mở tính năng cho toàn bộ người dùng. Cần có quy trình khẩn cấp riêng nhưng vẫn ghi audit sau khi thực hiện.

## 10. Tương thích dữ liệu khi bật hoặc tắt flag

Tắt flag chỉ chuyển luồng xử lý trong mã. Nó không tự hoàn tác dữ liệu đã được ghi khi flag bật.

Ví dụ, `new_shipping_pricing` đã ghi thêm cột `pricing_version` hoặc phát event mới. Nếu sau đó tắt flag và quay về logic cũ, hệ thống cũ vẫn phải đọc được bản ghi và event đã được tạo. Cần kiểm tra:

- Flag OFF có đọc được dữ liệu do flag ON tạo ra không?
- Có cần giữ cả cột/schema cũ và mới trong cửa sổ rollback không?
- Có thao tác ghi nào không thể đảo ngược như charge tiền, gửi email hoặc phát webhook không?
- Event mới có tương thích với consumer cũ không?
- Nếu bật lại flag, trạng thái dữ liệu có nhất quán không?
- Có cần backfill, đối soát hoặc migration riêng khi kết thúc rollout không?

Với thay đổi schema, tiếp tục dùng **expand → migrate → contract**. Thêm cấu trúc mới theo cách tương thích, triển khai code có thể đọc cả hai dạng, backfill và đối soát, rồi chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback và không còn consumer phụ thuộc.

Không dùng feature flag để che một migration phá hủy đã chạy. Nếu dữ liệu mới không thể đọc bởi code cũ, cần roll forward hoặc phương án phục hồi dữ liệu có kiểm soát.

## 11. Kiểm thử các trạng thái flag

Một flag làm tăng số nhánh có thể chạy trong ứng dụng. Với một flag boolean đơn giản, đã có hai trạng thái; với nhiều flag, số tổ hợp có thể tăng nhanh. Không phải tổ hợp nào cũng hợp lệ, vì vậy cần xác định ma trận kiểm thử theo rủi ro.

| Trường hợp | Mục tiêu kiểm tra |
| --- | --- |
| Flag OFF | Hành vi cũ vẫn hoạt động và không gọi đường xử lý mới |
| Flag ON | Hành vi mới chạy đúng với dữ liệu hợp lệ và trường hợp biên |
| Flag không tồn tại | Ứng dụng dùng fallback đã định nghĩa |
| Flag service mất kết nối | Request tiếp tục theo chính sách cache/fallback; không treo vô hạn |
| Cấu hình cập nhật giữa lúc chạy | Các instance hội tụ trong thời gian chấp nhận được |
| User/tenant đổi context | Không áp dụng nhầm cohort hoặc rò rỉ trạng thái giữa tenant |
| Kill switch được bật | Đường xử lý nguy hiểm dừng và fallback hoạt động |
| Rollback code | Phiên bản cũ xử lý được dữ liệu đã tạo khi flag ON |

Nên có unit test cho cả nhánh ON/OFF, integration test với SDK/config provider và smoke test cho các luồng nghiệp vụ. Đối với flag theo cohort, kiểm tra cả user thuộc và không thuộc cohort, cũng như trường hợp thiếu identity.

Không nhất thiết chạy toàn bộ tổ hợp của mọi flag nếu số lượng lớn. Có thể phân loại flag theo mức độ ảnh hưởng, chọn các tổ hợp quan trọng và tự động phát hiện flag đã hết hạn để dọn dẹp.

## 12. Quan sát flag trong production

Metric ứng dụng nên thể hiện phiên bản mã và trạng thái flag/variant liên quan. Nếu chỉ ghi `release=v2`, nhóm có thể không biết request đang chạy nhánh mới hay cũ.

Các thông tin hữu ích gồm:

- `service`, `release_id`, `environment`.
- `flag_key` và `variant` hoặc trạng thái ON/OFF.
- Cohort hoặc nhóm tenant ở dạng định danh giả danh, không phải thông tin cá nhân rõ.
- Request count, error rate và latency theo nhánh.
- Kết quả nghiệp vụ: đơn thành công, giao dịch thất bại, tỷ lệ hoàn tất workflow.
- Lỗi đánh giá flag, thời gian cache và phiên bản cấu hình.

Tránh đưa user ID, email, token hoặc giá trị context nhạy cảm vào metric label vì có thể tạo cardinality cao và rò rỉ dữ liệu. Dùng trace/log có kiểm soát hoặc ID giả danh khi cần điều tra.

Khi bật flag, quan sát cả nhánh ON lẫn OFF và so sánh với baseline. Nếu chỉ nhìn tổng metric, lỗi trong một cohort nhỏ có thể bị che khuất bởi lưu lượng còn lại.

## 13. Vòng đời flag và dọn dẹp

Flag không nên tồn tại vô thời hạn nếu nó chỉ phục vụ một đợt phát hành. Mỗi flag cần vòng đời và người chịu trách nhiệm.

```text
Đề xuất flag
     |
     v
Tạo key, owner, loại và ngày xem xét
     |
     v
Deploy code với trạng thái OFF
     |
     v
Kiểm thử và mở theo cohort
     |
     v
Đánh giá / mở rộng / tắt
     |
     v
Chốt hành vi mặc định
     |
     v
Xóa nhánh cũ và flag khỏi code/config
     |
     v
Kiểm thử, deploy và cập nhật tài liệu
```

Quy trình kết thúc flag:

1. Xác nhận tính năng đã được phát hành hoàn toàn hoặc thử nghiệm đã kết thúc.
2. Chọn hành vi mặc định cuối cùng và cập nhật cấu hình.
3. Xóa nhánh code không còn dùng, SDK evaluation và rule không còn cần thiết.
4. Xóa flag khỏi control plane sau khi các phiên bản ứng dụng không còn tham chiếu.
5. Chạy test và deploy để bảo đảm mã không còn phụ thuộc flag.
6. Cập nhật owner/status trong danh mục flag hoặc release record.

Không xóa flag ở control plane trước khi mọi instance đã ngừng tham chiếu nếu SDK có thể trả về fallback ngoài dự kiến. Ngược lại, không giữ nhánh code cũ mãi sau khi flag luôn ON; nhánh thừa làm tăng chi phí bảo trì và số trạng thái cần kiểm thử.

Operational flag hoặc permission flag có thể cần tồn tại dài hạn, nhưng vẫn cần owner, review định kỳ và tài liệu về hành vi khi ON/OFF.

## 14. Ví dụ triển khai flag trên Kubernetes

Kubernetes ConfigMap có thể cung cấp giá trị cấu hình đơn giản cho ứng dụng. Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-feature-flags
  namespace: checkout
data:
  NEW_SHIPPING_PRICING: "false"
```

Deployment có thể đọc giá trị qua biến môi trường:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          env:
            - name: NEW_SHIPPING_PRICING
              valueFrom:
                configMapKeyRef:
                  name: checkout-feature-flags
                  key: NEW_SHIPPING_PRICING
```

Ví dụ trên dùng ConfigMap để minh họa. Biến môi trường trong container thường được đọc khi process khởi động; sửa ConfigMap không tự cập nhật biến môi trường của process đang chạy. Có thể cần restart Pod hoặc dùng cơ chế reload cấu hình riêng. Nếu cần bật/tắt nhanh mà không restart, dùng flag service/SDK hoặc ứng dụng theo dõi file/config update với semantics được kiểm thử.

ConfigMap không phải kho secret và không cung cấp đầy đủ tính năng phân nhóm, audit hay rollout theo user. Với flag production cần thay đổi thường xuyên, hãy cân nhắc hệ thống quản lý feature flag chuyên dụng hoặc control plane cấu hình có phân quyền.

### Tách flag theo môi trường

Không dùng chung một ConfigMap hoặc project flag cho development và production nếu điều đó có thể khiến thao tác thử nghiệm ảnh hưởng production. Mỗi môi trường nên có cấu hình riêng, tên/ID môi trường rõ ràng và quyền truy cập tương ứng. Trước khi bật flag production, xác minh đúng service, project và environment.

## 15. Quy trình bật tính năng an toàn

Một quy trình có thể áp dụng cho release flag:

1. **Chuẩn bị:** xác định owner, mục tiêu, nhóm người dùng, ngưỡng thành công và điều kiện tắt.
2. **Deploy:** triển khai mã có nhánh ON/OFF; giữ flag OFF mặc định.
3. **Xác minh nền:** kiểm tra mọi Pod/worker hỗ trợ flag và có cùng schema/cấu hình cần thiết.
4. **Internal enablement:** bật cho nhân viên hoặc nhóm kiểm thử được chọn.
5. **Canary enablement:** mở cho cohort nhỏ; theo dõi lỗi, latency, tài nguyên và kết quả nghiệp vụ theo flag variant.
6. **Progressive rollout:** tăng phạm vi theo từng chặng khi đủ mẫu và mọi ngưỡng đạt.
7. **Full release:** bật cho toàn bộ đối tượng đủ điều kiện và tiếp tục quan sát sau khi mở rộng.
8. **Cleanup:** chốt hành vi mặc định, xóa nhánh cũ và flag tạm thời sau thời hạn đã định.

Nếu phát hiện lỗi, tắt flag theo runbook, xác minh nhánh cũ hoạt động và kiểm tra dữ liệu do nhánh mới đã tạo. Nếu lỗi nằm trong code dùng chung hoặc khởi tạo process, cần rollback ứng dụng hoặc phát hành bản sửa; tắt flag có thể không đủ.

## 16. Thực hành: tách triển khai và phát hành tính năng tính phí vận chuyển

**Bối cảnh:** `checkout-api:v1` đang tính phí theo quy tắc hiện tại. Nhóm phát triển `v2` với thuật toán mới và thêm flag `new_shipping_pricing`. Ứng dụng chạy ba replica trên Kubernetes; database được dùng chung và cần tương thích với cả hai nhánh.

### Phần A — Thiết kế flag

1. Ghi mục đích, loại flag, owner, default, nhóm người dùng và ngày xem xét.
2. Xác định nhánh OFF tiếp tục dùng logic cũ và nhánh ON dùng logic mới.
3. Xác định các metric cần theo dõi: lỗi, p95, phí tính ra, đơn tạo thành công và chênh lệch đối soát.
4. Xác định điều kiện bật, tăng tỷ lệ, dừng và rollback.

### Phần B — Deploy mã khi flag OFF

1. Triển khai `checkout-api:v2` với flag OFF.
2. Xác minh tất cả Pod Ready và đang chạy cùng release hỗ trợ flag.
3. Gọi luồng checkout và xác nhận kết quả vẫn theo logic cũ.
4. Kiểm tra flag service/config provider; xác nhận fallback khi không đọc được cấu hình.

### Phần C — Bật theo cohort

1. Bật flag cho nhóm nhân viên nội bộ.
2. Kiểm tra tính phí trên bộ dữ liệu đại diện và so sánh với kết quả mong đợi.
3. Mở cho cohort nhỏ, ví dụ 5% user được gán ổn định.
4. Quan sát metric riêng cho nhánh ON/OFF và kiểm tra dữ liệu đã ghi.
5. Tăng phạm vi theo từng chặng khi đủ mẫu và ngưỡng đạt.

### Phần D — Thử kill switch

Trong môi trường thực hành, tạo một lỗi có kiểm soát ở nhánh ON, ví dụ kết quả tính phí vượt ngưỡng sai lệch đã định. Tắt flag và xác minh request mới quay về logic cũ. Kiểm tra request đang xử lý, cache flag, mọi replica và dữ liệu đã được ghi bởi nhánh mới.

### Phần E — Kết thúc vòng đời flag

Sau khi tính năng ổn định và được phát hành toàn bộ, chọn logic mới làm hành vi mặc định, xóa nhánh cũ và flag release khỏi code. Chạy test, deploy bản dọn dẹp và cập nhật danh mục flag. Nếu flag là kill switch dài hạn, giữ lại nhưng chuyển sang quy trình vận hành có owner và runbook.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Flag | Key, type, owner, default, environment và ngày review |
| Deploy | Release/image, số Pod hỗ trợ flag và thời điểm rollout |
| Trạng thái ban đầu | Flag OFF; hành vi cũ hoạt động |
| Cohort | User/tenant được bật, quy tắc gán và tỷ lệ |
| Chỉ số | Error rate, p95/p99, CPU/RAM và kết quả nghiệp vụ theo variant |
| Kill switch | Thời gian thay đổi, thời gian hội tụ và kết quả sau khi tắt |
| Dữ liệu | Schema, bản ghi/event đã tạo và khả năng tương thích khi OFF |
| Cleanup | Nhánh code, flag tạm thời và cấu hình đã dọn hoặc lý do giữ lại |

## 17. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích sự khác nhau giữa deploy mã và bật tính năng.
2. Phân loại release, operational, experiment, permission và migration flag.
3. Thiết kế key, default, owner, cohort, thời hạn và điều kiện tắt.
4. Triển khai mã với flag OFF rồi bật độc lập theo nhóm người dùng.
5. Kết hợp feature flag với Rolling Update, Blue-Green hoặc Canary mà không tạo trạng thái Pod không tương thích.
6. Dùng kill switch và xác minh hành vi fallback khi flag service mất kết nối.
7. Theo dõi metric theo release và flag variant; bảo vệ context và dữ liệu người dùng.
8. Giải thích vì sao tắt flag không tự hoàn tác dữ liệu hoặc side effect đã xảy ra.
9. Dọn release flag đúng thời điểm và duy trì owner/runbook cho operational flag.

Feature flag tách thời điểm mã được triển khai khỏi thời điểm hành vi mới được kích hoạt. Khi được thiết kế với fallback rõ ràng, cohort ổn định, telemetry theo nhánh và vòng đời có owner, flag giúp nhóm phát hành từng bước và phản ứng nhanh khi tính năng mới gây vấn đề. Hiệu quả đó chỉ đạt được khi nhóm vẫn kiểm soát tương thích dữ liệu, quyền thay đổi và việc dọn các flag đã hết mục đích.
