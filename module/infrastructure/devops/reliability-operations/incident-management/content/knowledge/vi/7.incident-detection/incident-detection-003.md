# Phát hiện sự cố từ hỗ trợ khách hàng, đối tác và phản ánh của người dùng

> **Chương:** Phát hiện sự cố  
> **Phạm vi:** DEVOPS_INCIDENT_MANAGEMENT — học cách chuyển những tín hiệu do con người và bên ngoài hệ thống gửi tới thành quy trình phát hiện, phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông và cải tiến runbook.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết khi nào **ticket hỗ trợ**, thông báo từ **đối tác** hoặc **phản ánh của người dùng** là tín hiệu sớm của một sự cố dịch vụ, ngay cả khi dashboard kỹ thuật vẫn xanh.
2. Thiết kế quy trình tiếp nhận đa kênh, chuẩn hóa thông tin, phân loại, gộp trùng và định tuyến đến người trực phù hợp.
3. Phân biệt **phản ánh chưa kiểm chứng**, **tác động đã xác minh** và **nguy cơ đáng tin cậy cần hành động khẩn**; tránh dựa vào số lượng ticket hay cảm xúc để quyết định severity.
4. Liên kết tín hiệu bên ngoài với SLI, metrics, logs, traces, synthetic monitoring và dữ liệu nghiệp vụ để xác minh phạm vi ảnh hưởng và bằng chứng khôi phục.
5. Phối hợp đội hỗ trợ, nhóm quan hệ đối tác và Incident Commander trong việc cập nhật trạng thái, truyền thông nhất quán, bảo vệ dữ liệu, viết postmortem không đổ lỗi và tổ chức diễn tập.

## 2. Vì sao sự cố có thể được người dùng phát hiện trước hệ thống giám sát?

Hãy hình dung một cổng thanh toán trả HTTP 200 và thời gian phản hồi dưới 200 ms, nhưng hóa đơn của một số khách hàng không được ghi nhận vì một lỗi mapping trạng thái. CPU, RAM và tỷ lệ HTTP 5xx đều bình thường. Người dùng gửi ticket: “Tôi đã thanh toán nhưng đơn vẫn chờ xử lý”; đối tác thanh toán gửi cảnh báo về chênh lệch đối soát. Đây có thể là tín hiệu sự cố sớm hơn cả cảnh báo kỹ thuật.

Một hệ thống quan sát tốt vẫn có **điểm mù**:

- Một thao tác trả kết quả kỹ thuật “thành công” nhưng **sai nghiệp vụ** hoặc thiếu dữ liệu.
- Một lỗi chỉ xuất hiện với nhóm nhỏ: phiên bản ứng dụng cũ, thiết bị cụ thể, một tenant, vùng mạng hoặc phương thức thanh toán hiếm.
- Hệ đo chỉ quan sát nội bộ; vấn đề nằm ở DNS, ISP, thiết bị người dùng, SDK, email/SMS hoặc hệ thống của đối tác.
- Telemetry đến trễ, bị sampling, mất dữ liệu hoặc chưa được instrument ở đoạn quan trọng.
- Lỗi mới chưa có SLI hoặc quy tắc cảnh báo tương ứng.
- Sự cố có tác động rất lớn với **một giao dịch quan trọng** nhưng lượng request quá ít để tỷ lệ trung bình thay đổi đáng kể.

Phản ánh của con người bổ sung góc nhìn **“người dùng thực sự không hoàn tất được việc gì?”** cho metrics, logs và traces. Tuy nhiên, **một ticket không tự động chứng minh sự cố diện rộng**: nguyên nhân cũng có thể là cách sử dụng, quyền truy cập, cấu hình riêng, thiết bị cá nhân hoặc một yêu cầu không hợp lệ. Cần quy trình kiểm chứng đủ nhanh, không loại bỏ tín hiệu sớm chỉ vì chưa có bằng chứng kỹ thuật.

### 2.1. Phân biệt ba lớp thông tin

| Lớp | Ví dụ | Ý nghĩa vận hành |
| --- | --- | --- |
| **Báo cáo / observation** | “Ứng dụng cứ quay vòng khi đăng nhập” | Một tín hiệu cần tiếp nhận, ghi thời gian và kiểm chứng |
| **Tác động / impact** | “Tài khoản hợp lệ trên iOS 18, app v4.2 không tạo được session” | Triệu chứng đã được xác minh trên một hành trình và nhóm người dùng |
| **Sự cố / incident** | “Lỗi đăng nhập ảnh hưởng đáng kể đến nhiều khách hàng, đang được điều phối ứng phó” | Quyết định vận hành về việc mở incident, phân công vai trò, giảm thiểu và truyền thông |

Quyết định mở incident phải dựa trên **tác động, rủi ro và mức độ khẩn cấp** theo chính sách đơn vị. Có trường hợp cần kích hoạt ứng phó ngay khi nguy cơ đáng tin cậy nhưng chưa xác minh hết phạm vi, ví dụ nghi ngờ giao dịch trùng, mất dữ liệu hoặc không thể sử dụng một chức năng an toàn quan trọng.

## 3. Những nguồn tín hiệu bên ngoài cần lắng nghe

| Kênh / nguồn | Tín hiệu thường gặp | Điểm mạnh | Điểm mù, thiên lệch cần lưu ý |
| --- | --- | --- | --- |
| **Hệ thống ticket hỗ trợ** (email, chat, hotline, help desk) | Người dùng nêu thao tác thất bại, mã lỗi, thời điểm, ảnh chụp | Mô tả trực tiếp tình huống, có thể hỏi thêm để tái hiện | Chậm so với thời điểm lỗi; nhiều ticket trùng; đa số người gặp lỗi không mở ticket |
| **Customer Success / quản lý khách hàng** | Một khách hàng doanh nghiệp hoặc luồng tích hợp quan trọng bị chặn | Nhận biết tác động tới quy trình kinh doanh, batch hoặc tenant riêng | Nhóm khách hàng có người quản lý được phản ánh nhanh hơn nhóm khác |
| **Đối tác kỹ thuật / nghiệp vụ** | Callback lỗi, webhook bị từ chối, chênh lệch đối soát, API bất thường | Quan sát ở ranh giới liên hệ giữa hai hệ thống; có thể có mã giao dịch, mốc thời gian | Đối tác có thể báo lỗi nội bộ chưa gây ảnh hưởng, hoặc thông báo chậm |
| **Trang trạng thái / thông báo của nhà cung cấp** | Đối tác xác nhận outage, suy giảm vùng hoặc API | Xác minh biến cố upstream, hỗ trợ dự báo nguy cơ | Không chắc dịch vụ mình chịu tác động nếu có fallback hoặc chưa dùng chức năng đó |
| **Đánh giá ứng dụng, cộng đồng, mạng xã hội** | Nhiều người nêu cùng triệu chứng và mốc cập nhật | Có thể phát hiện lỗi ở người dùng chưa liên hệ hỗ trợ | Chưa xác minh danh tính, thời gian; dễ bị khuếch đại hoặc lặp lại nội dung |
| **Báo cáo nội bộ của tuyến đầu** | Nhân viên vận hành, sales, cửa hàng báo luồng thực tế không dùng được | Thấy tác động tại địa điểm hoặc quy trình cụ thể | Cần phân biệt lỗi thiết bị, kết nối, thao tác và lỗi nền tảng |
| **Phản hồi trong sản phẩm** | “Gửi lỗi”, khảo sát thất bại, nút báo sự cố | Gắn trực tiếp ngữ cảnh màn hình, phiên bản và bước bị lỗi | Có thể mất luôn kênh phản hồi khi ứng dụng không tải được |

**Bộ thu tín hiệu cần đa kênh nhưng có một điểm tổng hợp chung.** Đội hỗ trợ khách hàng, đối tác và vận hành có thể dùng công cụ khác nhau, nhưng phải có tuyến rõ ràng để chuyển một báo cáo đáng ngờ thành **incident candidate** mà on-call nhìn thấy.

### 3.1. Báo cáo nhiều không đồng nghĩa tác động lớn

Số ticket là một **chỉ báo có thiên lệch**, không phải mẫu ngẫu nhiên của người dùng:

- 200 ticket có thể đến từ 10 người liên tục hỏi tiến độ hoặc từ một outage lớn.
- Một ticket từ đối tác xử lý hàng triệu giao dịch có thể đại diện cho ảnh hưởng rất rộng.
- Người dùng có thể im lặng vì không biết kênh liên hệ, rời bỏ sản phẩm hoặc chờ tự khôi phục.
- Chiến dịch truyền thông về sự cố có thể làm lượng ticket tăng **sau khi** tác động đã giảm.
- Một lỗi bảo mật, sai số dư hoặc mất dữ liệu có thể nghiêm trọng dù chỉ có một bằng chứng ban đầu.

Vì vậy cần quan sát **số người/đơn vị bị ảnh hưởng ước tính, hành trình bị chặn, mức độ nghiêm trọng, thời gian kéo dài và bằng chứng độc lập**, đồng thời ghi nhận mức độ chắc chắn của mọi ước lượng.

## 4. Thiết kế quy trình tiếp nhận và chuẩn hóa báo cáo

Mục tiêu của quy trình intake là để người tiếp nhận **không cần chẩn đoán nguyên nhân mới báo được nghi vấn sự cố**. Khách hàng và nhân viên hỗ trợ có thể không biết service name hay trace ID; biểu mẫu phải giúp họ ghi **triệu chứng** và **bằng chứng** trước.

### 4.1. Dữ liệu tối thiểu nên thu thập

| Nhóm dữ liệu | Trường gợi ý | Mục đích |
| --- | --- | --- |
| Nguồn và thời gian | `source`, `report_id`, `reported_at`, `first_observed_at` | Tìm lại báo cáo và dựng timeline; phân biệt thời điểm bắt đầu với thời điểm nhận |
| Hành trình và triệu chứng | `journey`, `user_visible_symptom`, `expected_result`, `actual_result` | Xác định người dùng không hoàn tất được việc gì |
| Phạm vi sơ bộ | sản phẩm, vùng, nền tảng, phiên bản, tenant/nhóm bị ảnh hưởng (nếu biết) | Khoanh vùng, phát hiện nhóm nhỏ bị lỗi |
| Dữ liệu chẩn đoán | mã lỗi đã làm sạch, request/correlation ID, thời điểm, bước tái hiện | Liên kết tới metrics, logs, traces |
| Tác động | số người hoặc giao dịch bị ảnh hưởng **ước tính**, mức gián đoạn, khả năng workaround | Hỗ trợ đánh giá severity |
| Tình trạng kiểm chứng | `unverified`, `reproduced`, `corroborated`; nguồn xác minh | Tránh biến phỏng đoán thành kết luận |
| Người chịu trách nhiệm | owner intake, service owner, on-call, incident ID nếu đã mở | Ngăn báo cáo thất lạc khi chuyển ca |
| Theo dõi phản hồi | thời điểm xác nhận tiếp nhận, lần cập nhật tiếp theo, liên kết ticket gốc | Đảm bảo thông tin được phản hồi nhất quán |

**Không bắt khách hàng cung cấp dữ liệu nhạy cảm để chứng minh sự cố.** Nếu cần bằng chứng, hướng dẫn gửi qua kênh được bảo vệ và chỉ lấy phần tối thiểu. Trong bản tổng hợp chung, sử dụng mã ticket, vùng, loại lỗi và ID tương quan đã kiểm soát quyền thay cho tên, email, số điện thoại, thông tin thanh toán hoặc nội dung giao dịch.

### 4.2. Mẫu ghi nhận sự cố nghi vấn

Ví dụ JSON **đã ẩn thông tin cá nhân** để minh họa cấu trúc. Các giá trị là giả định:

```json
{
  "report_id": "SUP-2026-1042",
  "source": "support_chat",
  "reported_at": "2026-12-01T03:08:00Z",
  "first_observed_at": "2026-12-01T02:55:00Z",
  "first_observed_at_confidence": "reported_by_user",
  "journey": "checkout_confirmation",
  "symptom": "Đã xác nhận thanh toán nhưng đơn vẫn ở trạng thái chờ",
  "expected_result": "Đơn hoàn tất trong 2 phút",
  "observed_result": "Chờ hơn 8 phút",
  "scope": {
    "region": "region-a",
    "platform": "mobile_web",
    "app_version": null
  },
  "diagnostic_reference": "CORR-REDACTED-01",
  "affected_operations_estimate": null,
  "evidence_state": "unverified",
  "suspected_incident": true,
  "intake_owner": "customer_support_on_duty",
  "related_incident_id": null,
  "next_update_due_at": null
}
```

Dữ liệu thật phải tuân thủ chính sách phân quyền, retention và quy định bảo vệ dữ liệu của tổ chức; ví dụ trên không thiết lập mẫu JSON bắt buộc cho mọi công cụ.

### 4.3. Đặt thời điểm đúng để tránh sai lệch timeline

Một báo cáo thường có nhiều mốc:

1. **Thời điểm người dùng quan sát lỗi** (`first_observed_at`): có thể là ước lượng, phải ghi nguồn và độ chắc chắn.
2. **Thời điểm người dùng gửi báo cáo** (`reported_at`): có thể xảy ra sau lỗi vài giờ.
3. **Thời điểm kênh hỗ trợ tiếp nhận hoặc phát hiện mẫu bất thường** (`intake_detected_at`).
4. **Thời điểm người trực xác nhận và mở incident** (`acknowledged_at`, `incident_opened_at`).
5. **Thời điểm thực tế bắt đầu tác động** (`impact_start_at`): có thể xác định lại khi điều tra telemetry và timeline.

Không tự suy `impact_start_at = reported_at`. Việc phân biệt các mốc giúp đánh giá chậm trễ phát hiện mà không đổ lỗi sai cho nhân viên hỗ trợ hoặc người dùng.

## 5. Từ nhiều báo cáo thành một tín hiệu có thể hành động

### 5.1. Phân loại theo triệu chứng và hành trình

Một taxonomy đơn giản, dễ hiểu với cả hỗ trợ và vận hành, có thể gồm:

- **Không truy cập được:** lỗi tải trang, đăng nhập, DNS, kết nối.
- **Không thể hoàn tất hành trình:** thanh toán, đặt đơn, gửi yêu cầu, xuất báo cáo.
- **Kết quả sai:** dữ liệu không nhất quán, sai số dư, sai trạng thái, lỗi phân quyền.
- **Chậm bất thường:** timeout, thao tác kéo dài, đồng bộ chậm, queue tồn.
- **Gián đoạn tích hợp:** webhook/callback không nhận hoặc xử lý sai, API đối tác thay đổi.
- **Tính an toàn và bảo mật:** nghi ngờ mất dữ liệu, lộ thông tin, truy cập trái phép; cần chuyển theo **quy trình security riêng** nếu có.

Các nhãn này không thay thế định nghĩa severity. Chúng giúp gộp các phản ánh có triệu chứng tương tự dù người báo dùng từ khác nhau.

### 5.2. Gộp trùng (deduplication) đúng cách

Các ticket sau có thể cùng một incident:

- “Đã thanh toán nhưng đơn vẫn pending.”
- “Đơn không cập nhật sau khi ngân hàng báo trừ tiền.”
- “Callback success từ cổng thanh toán không làm order chuyển completed.”

Gợi ý nhóm theo **hành trình + triệu chứng + thời gian + vùng + phiên bản + dependency** và người chịu trách nhiệm xác nhận. Giữ liên kết từng báo cáo để hỗ trợ có thể trả lời riêng, không đóng hoặc xóa ticket gốc chỉ vì đã gộp.

Cẩn trọng với hai lỗi đối nghịch:

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Gộp mọi lỗi “thanh toán thất bại” thành một | Che hai nguyên nhân độc lập, ví dụ timeout ngân hàng và lỗi UI | So sánh thời điểm, vùng, bước lỗi, provider, phiên bản, trace và đối soát |
| Không gộp phản ánh cùng nguyên nhân | Nhiều page lặp, đội trực xử lý trùng, thông điệp thiếu nhất quán | Dùng mã incident chung, nhóm triệu chứng, một người điều phối, cross-link các ticket |

**Cảnh báo phân cụm tự động là đầu mối điều tra, không phải bằng chứng cuối cùng.** Với phản ánh qua mạng xã hội hoặc công cụ AI phân loại nội dung, cần xem tính xác thực và xuất xứ; không coi việc nhiều bài đăng giống nhau là nhiều người dùng độc lập.

### 5.3. Phát hiện mẫu bất thường mà không làm mất tín hiệu hiếm

Có thể đặt quy tắc minh họa:

- **Nhiều báo cáo tương tự trong cửa sổ ngắn** từ các khách hàng/điểm tiếp nhận khác nhau.
- **Đối tác xác nhận hàng loạt webhook lỗi** hoặc chênh lệch đối soát đáng kể.
- **Một phản ánh nguy cơ cao** như nghi ngờ thanh toán trùng, mất dữ liệu, sai phân quyền, chức năng thiết yếu hoàn toàn không hoạt động.
- **Phản ánh có thể tái hiện** và được synthetic hoặc telemetry độc lập xác nhận.
- **Một phiên bản mới** có tỷ lệ ticket/hoạt động tăng so với chính nhóm đó trước khi phát hành.

Ngưỡng theo số ticket phải hiệu chỉnh theo lưu lượng, đặc thù sản phẩm và giờ làm việc; không có quy tắc phổ quát kiểu “5 ticket trong 10 phút thì luôn SEV1”. Hệ thống ngoài giờ phải có tuyến escalation để không bỏ sót dấu hiệu nghiêm trọng vì không có người ở ca hỗ trợ.

## 6. Triage: kiểm chứng nhanh mà không chờ đủ bằng chứng mới hành động

Sau khi nhận báo cáo đáng nghi, người trực cần trả lời lần lượt:

1. **Triệu chứng là gì?** Ghi lại thao tác, kết quả mong đợi và kết quả thực tế; tránh nhảy thẳng tới kết luận “database lỗi”.
2. **Đã có ai xác nhận chưa?** Kiểm tra nhiều báo cáo độc lập, tái hiện có kiểm soát, SLI, RUM, synthetic, logs/traces, kết quả nghiệp vụ hoặc dữ liệu đối tác.
3. **Ai và cái gì bị ảnh hưởng?** Hành trình thiết yếu, số thao tác hoặc khách hàng ước tính, vùng, nền tảng, tenant, khoảng thời gian.
4. **Tác động đang diễn ra hay đã dừng?** Kiểm tra xu hướng và thời điểm gần nhất; không coi ticket cũ là bằng chứng outage còn kéo dài.
5. **Nếu đúng, rủi ro của việc chờ là gì?** Tổn thất không đảo ngược, sai dữ liệu, giao dịch trùng, chức năng khẩn cấp bị chặn hay nghĩa vụ báo cáo.
6. **Có cần mở incident/escalate ngay không?** Ghi rõ quyết định, người phụ trách, mốc kiểm tra lại và đường chuyển tình huống.

```mermaid
flowchart TD
    A[Báo cáo từ hỗ trợ / đối tác / người dùng] --> B[Ghi nhận nguồn, thời điểm, triệu chứng]
    B --> C[Nhóm báo cáo và tìm incident liên quan]
    C --> D{Có dấu hiệu rủi ro cao?}
    D -- Có --> E[Escalate ngay theo quy trình phù hợp]
    D -- Chưa rõ --> F[Kiểm chứng bằng telemetry, đối tác và tái hiện an toàn]
    F --> G{Có tác động hoặc nguy cơ đáng tin cậy?}
    G -- Có --> E
    G -- Chưa đủ bằng chứng --> H[Giao owner theo dõi, lấy thêm dữ liệu, ấn định kiểm tra lại]
    E --> I[Đánh giá severity và kích hoạt Incident Command khi cần]
    I --> J[Giảm thiểu và cập nhật truyền thông]
    J --> K[Đối chiếu trải nghiệm người dùng và kết quả nghiệp vụ]
    K --> L[Khôi phục, hậu kiểm và cải tiến nguồn phát hiện]
    H --> F
```

Một phản ánh **chưa được xác minh** không nên bị xóa hoặc để trôi. Cần owner, thời điểm kiểm tra lại và điều kiện kích hoạt escalation. Ngược lại, đối với dấu hiệu gây mất dữ liệu hoặc ảnh hưởng nghiêm trọng đến tính an toàn, điều phối ứng phó có thể bắt đầu trong khi vẫn tiếp tục kiểm chứng.

### 6.1. Khi dashboard xanh nhưng khách hàng báo lỗi

Điều tra theo thứ tự thực tế:

| Giả thuyết | Cách kiểm tra | Bằng chứng giúp bác bỏ hoặc củng cố |
| --- | --- | --- |
| Lỗi chỉ ở cohort nhỏ | Lọc SLI/RUM theo vùng, tenant, phiên bản, thiết bị | Tỷ lệ lỗi tăng trong cohort nhưng metric toàn cục ổn |
| HTTP thành công nhưng nghiệp vụ thất bại | Đối chiếu trạng thái cuối, event và giao dịch được xác nhận | HTTP 200/202 nhiều nhưng completion giảm |
| Lỗi tại mạng/điểm truy cập ngoài hệ thống | Synthetic từ nhiều vùng/mạng, client telemetry, CDN/DNS | Chỉ một số ISP/vùng bị timeout |
| Đối tác xử lý chậm hoặc sai | Kiểm tra status chính thức, thông báo partner, timeout/retry và đối soát | Queue age tăng, webhook backlog, mã lỗi đối tác |
| Chính telemetry bị thiếu | Kiểm tra ingestion, scrape, heartbeat của exporter/probe | Không có mẫu trong khi người dùng vẫn báo tác động |
| Phản ánh xuất phát từ lỗi cục bộ/tài khoản | Tái hiện bằng tài khoản kiểm thử, xem cấu hình/quyền đã xác minh | Không có tín hiệu mở rộng; lỗi giới hạn vào một điều kiện riêng |

Không yêu cầu khách hàng gửi mật khẩu, OTP, token, dữ liệu thẻ hoặc nội dung nhạy cảm; không đăng ảnh chụp chứa PII lên kênh incident công khai. Nếu cần tra cứu giao dịch cá nhân, sử dụng luồng hỗ trợ được phân quyền và chỉ đưa **kết luận tổng hợp** vào timeline chung.

### 6.2. Sơ đồ bằng chứng và mức độ chắc chắn

Nên ghi nhận riêng **điều đã quan sát** và **giả thuyết**:

```text
Quan sát:
- 12 báo cáo checkout pending từ 3 kênh tiếp nhận trong 15 phút
- 2 vùng có tỷ lệ completion giảm (dashboard SLI)
- Đối tác xác nhận callback success đã được gửi
- Consumer logs xuất hiện "schema_validation_failed" từ sau deploy

Giả thuyết (chưa xác nhận):
- Consumer phiên bản mới từ chối payload callback

Thử nghiệm / bằng chứng tiếp theo:
- So sánh payload schema và log giữa phiên bản trước/sau
- Chạy giao dịch synthetic kiểm soát, đối chiếu trạng thái cuối

Quyết định:
- Mở incident vì hành trình trọng yếu suy giảm
- Phân công kỹ sư consumer điều tra và người phụ trách hỗ trợ cập nhật
```

Cấu trúc này giúp Incident Commander cập nhật tình hình mà không phải khẳng định nguyên nhân quá sớm.

## 7. Đánh giá mức độ nghiêm trọng từ tác động, không phải số ticket

Severity theo quy định của tổ chức; các tiêu chí thường cần xét cùng nhau:

- **Chức năng bị ảnh hưởng:** đăng nhập, thanh toán, truy cập dữ liệu thiết yếu, xuất báo cáo, tích hợp đối tác.
- **Mức gián đoạn:** hoàn toàn không dùng được, suy giảm tỷ lệ thành công, chậm nhưng vẫn có workaround.
- **Phạm vi:** số và nhóm người dùng, tỷ trọng giao dịch, vùng, tenant, hệ thống phụ thuộc.
- **Tính kéo dài và xu hướng:** đang mở rộng, ổn định hay đã giảm.
- **Nguy cơ tổn thất:** giao dịch tài chính trùng, mất/sai dữ liệu, vi phạm ranh giới truy cập, ảnh hưởng pháp lý hoặc an toàn.
- **Khả năng phục hồi:** rollback, failover, workaround, mất bao lâu để xử lý backlog và hậu quả tồn đọng.

| Kịch bản minh họa | Vì sao đáng chú ý | Hành động đề xuất |
| --- | --- | --- |
| Một người dùng báo “đã bị trừ tiền hai lần”, có bằng chứng đối soát | Có nguy cơ sai giao dịch khó đảo ngược dù ít ticket | Escalate khẩn, xác minh độc lập, hạn chế rủi ro lặp; áp dụng chính sách incident phù hợp |
| Hàng trăm bình luận chê giao diện nhưng không có lỗi chức năng xác nhận được | Lượng phản hồi lớn nhưng chưa rõ có incident vận hành | Phân loại với sản phẩm/hỗ trợ, theo dõi; chỉ mở incident nếu phát hiện suy giảm chức năng |
| Đối tác gửi cảnh báo lỗi API nhưng fallback giữ SLI bình thường | Nguy cơ năng lực dự phòng suy giảm, chưa chắc người dùng đang lỗi | Kiểm tra dự phòng, capacity và khả năng lan rộng; quyết định mức phản ứng theo rủi ro |
| Một tenant doanh nghiệp không truy cập được dữ liệu báo cáo trọng yếu | Nhóm bị ảnh hưởng nhỏ nhưng tác động nghiệp vụ lớn | Triage theo cam kết dịch vụ và mức ảnh hưởng cụ thể; không loại bỏ chỉ vì lỗi không diện rộng |
| Phản ánh rò rỉ dữ liệu hoặc sai phân quyền | Rủi ro bảo mật, riêng tư và có thể có nghĩa vụ xử lý riêng | Kích hoạt tuyến security/incident thích hợp, bảo vệ bằng chứng và hạn chế chia sẻ dữ liệu |

**Không được tự ấn định “SEV1/SEV2” cho các ví dụ trên** vì tên và ngưỡng severity là quy ước riêng. Điều quan trọng là có chính sách, người quyết định cuối, tuyến escalation và tiêu chí tái đánh giá rõ ràng.

## 8. Phối hợp giữa hỗ trợ, đối tác và Incident Command

Cần một quy trình thống nhất để người tuyến đầu có thể gửi tín hiệu và nhận được kết quả. Một cách phân vai tham khảo:

| Vai trò | Trách nhiệm chính trong phát hiện và ứng phó |
| --- | --- |
| **Support / Customer Success** | Ghi triệu chứng và thời điểm; nhận diện mẫu bất thường; tổng hợp cohort; bảo vệ thông tin khách hàng; tiếp nhận/cập nhật ticket |
| **Partner manager / integration owner** | Xác minh thông báo, phạm vi ảnh hưởng từ đối tác, điều kiện API/hợp đồng; bảo đảm có một đầu mối liên hệ |
| **On-call / service owner** | Đối chiếu telemetry, tái hiện an toàn, đánh giá tác động và ngưỡng kích hoạt incident; đưa ra các giả thuyết kỹ thuật |
| **Incident Commander (IC)** | Điều phối sự cố đã kích hoạt: thống nhất mức độ, owner, ưu tiên, lịch cập nhật, quyết định giảm thiểu và điều kiện khôi phục |
| **Technical lead / operations** | Điều tra log/trace/config/deploy, thực hiện biện pháp được điều phối và kiểm chứng kỹ thuật |
| **Communications lead** (nếu được chỉ định) | Đồng bộ thông báo nội bộ, hỗ trợ, đối tác và trang trạng thái theo dữ kiện đã xác nhận |

Với tổ chức nhỏ, một người có thể giữ nhiều vai trò, nhưng **quyền ra quyết định và người cập nhật thông tin phải rõ ràng**. Cần tránh hai rủi ro thường gặp: support tin kỹ thuật đã nhận nhưng không ai sở hữu; kỹ thuật khắc phục nhưng không báo support, khiến người dùng tiếp tục nhận thông tin cũ.

### 8.1. Luồng chuyển giao từ ticket thành incident

```text
Support/Partner intake
  → ghi triệu chứng, thời điểm, nguồn và bằng chứng tối thiểu
  → kiểm tra incident đang mở, liên kết ticket cùng triệu chứng
  → gửi incident candidate tới kênh on-call đã quy định
  → người trực xác nhận đã nhận và quyết định kiểm chứng/escalate
  → nếu mở incident: tạo incident ID và liên kết mọi ticket liên quan
  → IC chỉ định người điều tra và đầu mối truyền thông
  → cập nhật tiến độ cho support/partner theo một nguồn sự thật chung
  → sau khôi phục: theo dõi trường hợp tồn đọng và phản hồi từng ticket
```

**Handoff tối thiểu** gồm: hiện tượng, chức năng bị ảnh hưởng, mốc thời gian, số báo cáo và độ tin cậy, cohort, rủi ro nổi bật, liên kết bằng chứng đã được che dữ liệu, incident liên quan nếu có, owner và việc cần làm tiếp. Không ép bộ phận hỗ trợ chẩn đoán root cause trước khi được chuyển tuyến.

### 8.2. Quản lý báo cáo từ đối tác

Đối với cổng thanh toán, nhà cung cấp email/SMS, IdP, kho dữ liệu hoặc hệ thống bên ngoài, cần có:

1. **Danh bạ vận hành:** kênh liên hệ sự cố, tuyến khẩn và người dự phòng; kiểm tra định kỳ.
2. **Thông tin tích hợp:** API/webhook nào quan trọng, phụ thuộc nào có fallback, tiêu chí lỗi và dashboard liên quan.
3. **Lộ trình xác minh:** phân biệt đối tác báo toàn hệ thống hỏng với việc luồng của mình thực sự bị ảnh hưởng; đối chiếu thông báo, callback, business events.
4. **Quản lý thay đổi:** ghi thời điểm đối tác đổi API, certificate, schema, rate limit, IP allowlist hoặc lịch bảo trì nếu có.
5. **Đối soát sau khôi phục:** đảm bảo không còn giao dịch, message, webhook bị bỏ sót hoặc xử lý trùng.

Thông báo “đối tác đã khôi phục” chỉ là một bằng chứng. Dịch vụ của mình vẫn cần kiểm chứng lại **hành trình người dùng và dữ liệu đang tồn**.

## 9. Truyền thông trong tình huống chưa rõ nguyên nhân

Đội hỗ trợ và kỹ thuật cần phân biệt:

- **Đã xác nhận:** một số người dùng không hoàn tất checkout; từ khoảng 10:05 ghi nhận tăng thao tác pending; đội trực đang điều tra.
- **Chưa xác nhận:** nguyên nhân là đối tác, một deploy cụ thể hoặc mất dữ liệu.
- **Đã thực hiện:** tắt một tính năng, rollback, liên hệ đối tác, xử lý backlog.
- **Sắp thực hiện:** xác minh trạng thái giao dịch, đo SLI, cập nhật vào mốc được công bố.

Thông điệp tốt trả lời “người dùng đang gặp gì?”, “có cách xử lý tạm không?”, “đội vận hành đang làm gì?” và “khi nào có thông tin tiếp?”. Chỉ công bố thời điểm khôi phục dự kiến nếu có cơ sở đáng tin và được người điều phối phê duyệt.

### 9.1. Mẫu xác nhận báo cáo

```text
Chúng tôi đã ghi nhận phản ánh rằng [chức năng / hành trình]
đang gặp [triệu chứng đã biết]. Nhóm kỹ thuật đang kiểm tra
phạm vi và nguyên nhân. Mã tham chiếu của phản ánh là [ticket ID].

Trong khi kiểm tra, nếu bạn đã thực hiện thanh toán nhưng chưa
nhìn thấy kết quả cuối, vui lòng tránh gửi lại thao tác thanh toán
nhiều lần. Chúng tôi sẽ cập nhật tại [kênh] vào [mốc thời gian].
```

Mẫu trên phù hợp với tình huống checkout có **nguy cơ thanh toán trùng**; không phải thông điệp chung cho mọi loại sự cố. Lựa chọn workaround phải được kiểm tra là an toàn và phù hợp với hệ thống thực tế.

### 9.2. Mẫu chuyển tuyến nội bộ

```text
[INCIDENT CANDIDATE] checkout_confirmation

Người dùng gặp: thanh toán báo hoàn tất nhưng đơn vẫn pending.
Bắt đầu được báo: khoảng 10:05 (chưa xác minh thời điểm tác động đầu tiên).
Nguồn: 8 ticket từ 2 kênh + 1 thông báo đối tác.
Tác động: ít nhất 8 báo cáo độc lập; tổng số giao dịch bị ảnh hưởng chưa rõ.
Đã kiểm chứng: SLI completion giảm ở region-a; HTTP 5xx không tăng.
Chưa kiểm chứng: nguyên nhân từ callback schema sau deploy.
Rủi ro: retry có thể gây thanh toán trùng.
Liên kết: [dashboard], [ticket đã che dữ liệu], [runbook].
Owner intake: [hỗ trợ trực]; on-call được thông báo: [người trực].
Yêu cầu: xác minh mở incident và hướng dẫn xử lý giao dịch pending.
```

Không đính kèm thông tin thanh toán của khách hàng, secrets hay nội dung chat riêng tư vào kênh điều phối chung.

### 9.3. Nguồn thông tin chung

Khi incident đã mở, các kênh cần tham chiếu **một timeline, một bản tóm tắt tác động và một trạng thái hiện hành**. Tài liệu điều phối nên lưu:

- Incident ID, owner, severity hiện tại và sự thay đổi (nếu có).
- Triệu chứng, cohort và ảnh hưởng đã xác nhận, mức độ chắc chắn.
- Các biện pháp đã áp dụng, kết quả quan sát và nguy cơ còn lại.
- Mốc cập nhật nội bộ, cho support, đối tác và người dùng.
- Hướng dẫn xử lý những trường hợp chưa tự khôi phục.

Đặt lịch cập nhật dựa trên tính nghiêm trọng và khả năng phối hợp của đơn vị. **Không im lặng chỉ vì chưa có root cause**: có thể cập nhật phạm vi đã biết và những bước xác minh đang thực hiện.

## 10. Ví dụ xuyên suốt: đối tác thanh toán báo lỗi trước khi metric hạ tầng đổi màu

### 10.1. Bối cảnh giả định

Một nền tảng bán hàng nhận kết quả thanh toán qua callback từ đối tác. Sau khi nhóm ứng dụng thay đổi mapping trạng thái, phần lớn API vẫn trả 200/202, nhưng trạng thái đơn không được chuyển sang “đã thanh toán”. Thông báo đối tác và ticket xuất hiện trước khi quy tắc cảnh báo hiện tại được kích hoạt. Mọi mốc và số liệu dưới đây **chỉ để học tập**.

| Mốc | Nguồn phát hiện | Dữ liệu và quyết định |
| --- | --- | --- |
| **09:00** | Hệ thống vận hành | Tỷ lệ checkout hoàn tất đúng hạn khoảng 99,9%; synthetic đang xanh |
| **09:04** | Thay đổi dịch vụ | Triển khai mapping callback phiên bản mới |
| **09:09** | Đối tác | Thông báo một nhóm callback đã gửi thành công nhưng không thấy phản hồi trạng thái nghiệp vụ tương ứng |
| **09:11** | Hỗ trợ khách hàng | Ticket đầu tiên: “đã trừ tiền, đơn vẫn pending”; support ghi mốc xảy ra và phân loại `checkout_confirmation` |
| **09:14** | Kênh hỗ trợ khác | Bốn phản ánh tương tự, cùng vùng và phương thức thanh toán; chuyển incident candidate cho on-call |
| **09:16** | Kỹ thuật | HTTP 5xx vẫn thấp; kiểm tra SLI nghiệp vụ theo phương thức thanh toán thấy completion giảm còn 84% ở cohort liên quan |
| **09:18** | IC/on-call | Xác nhận tác động, mở incident theo quy trình, phân công điều tra và truyền thông |
| **09:23** | Logs/traces | Logs có `status_mapping_unknown`, trace cho thấy callback được nhận nhưng đơn không chuyển trạng thái |
| **09:28** | Giảm thiểu | Rollback mapping, chặn retry thiếu idempotency, bắt đầu đối soát các giao dịch tồn |
| **09:40** | Kiểm chứng | Synthetic và SLI cohort phục hồi; các giao dịch pending được phân loại, xử lý hoặc đưa vào danh sách theo dõi |
| **09:55** | Hỗ trợ / đối tác | Đồng bộ xác nhận tình trạng, phương án xử lý trường hợp còn tồn và mốc cập nhật cuối |

### 10.2. Bài học rút ra

**Tín hiệu đầu tiên** đến từ đối tác và support, cho biết **kết quả nghiệp vụ thực tế** chứ không phải CPU. Metric toàn cục che nhóm bị ảnh hưởng; mở rộng SLI theo phương thức thanh toán giúp xác minh. Logs/traces dùng để tìm cơ chế gây lỗi; synthetic và đối soát dùng để chứng minh khôi phục.

Khi sự cố kết thúc, incident report nên nêu rõ:

- Lúc nào có **tác động thực tế**, **báo cáo đầu tiên**, **đội trực phát hiện**, **incident được mở** và **người dùng phục hồi**.
- Vì sao telemetry ban đầu không phát hiện (thiếu SLI nghiệp vụ hoặc cohort), chỗ nào chuyển tuyến chậm, chỗ nào xử lý tốt.
- Quy tắc thu thập ticket nào giúp phát hiện, kênh đối tác nào hiệu quả và cách bổ sung đào tạo support.
- Action item cụ thể: bổ sung cảnh báo callback completion, runbook chống retry trùng, bảng theo dõi báo cáo theo hành trình, bài diễn tập có owner và hạn xác nhận.

Postmortem **không đổ lỗi** xem xét thiết kế hệ thống, điểm mù đo lường và quá trình phối hợp; tránh quy trách nhiệm cá nhân vì “không nhìn thấy metric” khi metric cần thiết chưa được xây dựng.

## 11. Đo chất lượng quy trình phát hiện từ phản ánh

Cần đo liệu phản ánh có tới đúng người, được kiểm chứng kịp thời và giúp giảm thời gian người dùng chịu tác động hay không. Những chỉ số sau dùng để **cải tiến quy trình**, không nhằm đánh giá hiệu suất cá nhân theo số ticket.

| Chỉ số | Cách diễn giải | Rủi ro khi dùng sai |
| --- | --- | --- |
| **Time to intake** | Từ thời điểm người dùng gửi phản ánh đến lúc hệ thống/kênh hỗ trợ tiếp nhận | Phụ thuộc khả năng đo kênh và lịch làm việc |
| **Time to acknowledge / route** | Từ lúc intake đến lúc on-call hoặc owner xác nhận tiếp nhận | Có thể rất ngắn nhưng sau đó không ai tiếp tục xử lý |
| **Time to detect (TTD)** | Từ thời điểm bắt đầu tác động ước tính đến khi tổ chức nhận biết có sự cố | Thời điểm bắt đầu thường chưa chắc chắn; cần ghi nguồn và khoảng ước lượng |
| **Time to mitigate / recover** | Từ lúc bắt đầu tác động đến khi giảm ảnh hưởng/khôi phục được xác nhận | Cần tách mitigation khỏi recovery đầy đủ, kể cả backlog |
| **Tỷ lệ incident phát hiện qua support/partner** | Bao nhiêu incident có nguồn tín hiệu đầu tiên từ tuyến ngoài | Tỷ lệ tăng có thể cho thấy coverage hỗ trợ tốt **hoặc** telemetry đang thiếu |
| **Tỷ lệ báo cáo được liên kết incident đúng** | Mức chính xác của phân nhóm, cross-link và phân công | Gộp sai có thể che nguyên nhân thứ hai |
| **Tỷ lệ báo cáo quá hạn chưa có owner** | Bao nhiêu nghi vấn đang chờ mà không ai chịu trách nhiệm | Nếu chỉ đo số lượng, nhóm có thể đóng ticket vội vàng |
| **Tỷ lệ xác minh khôi phục từ phía người dùng** | Bao nhiêu incident có bằng chứng synthetic/SLI/domain outcome sau giảm thiểu | Không áp một nguồn đo cho mọi dịch vụ |

### 11.1. Ba loại thời gian không được nhập nhằng

```text
09:04  Bắt đầu tác động (được suy ra sau khi điều tra)
09:11  Ticket đầu tiên của người dùng được gửi
09:14  Support nhận ra nhiều báo cáo có cùng triệu chứng
09:16  On-call xác nhận có tác động, mở luồng ứng phó
09:40  SLI và synthetic phục hồi
09:55  Backlog/đối soát hoàn tất
```

Ví dụ này có thể báo cáo **thời gian từ lúc tác động đến lúc phát hiện** khoảng 12 phút (09:04→09:16), với điều kiện thời điểm tác động đáng tin cậy. **Thời gian đến khi khôi phục trải nghiệm** khoảng 36 phút (09:04→09:40), nhưng hoàn tất đối soát mất lâu hơn. Công bố chỉ số nào phải nêu rõ định nghĩa; không dùng mốc ticket đầu tiên thay cho mốc sự cố bắt đầu một cách mặc định.

### 11.2. Nâng cấp từ quy trình thủ công

Một lộ trình cải tiến thực tế:

1. Định nghĩa taxonomy triệu chứng và mẫu intake ngắn, dễ dùng cho support, partner manager và on-call.
2. Thiết lập kênh liên kết incident candidate, tuyến trực chính/dự phòng và nhịp chuyển giao ca.
3. Tự động gom báo cáo trùng theo dấu hiệu đã làm sạch, nhưng luôn cho phép người phụ trách tách hoặc chỉnh nhóm.
4. Liên kết ticket với dashboard SLI và tìm trace/log theo mã tương quan đã được kiểm soát.
5. Xây dựng trigger cho tình huống rủi ro cao và mất telemetry, không chỉ cho “số ticket vượt ngưỡng”.
6. Định kỳ xem lại các ca **khách hàng báo trước cảnh báo kỹ thuật**, tìm lỗ hổng SLI/synthetic và cập nhật runbook.
7. Diễn tập phản ánh đa kênh, outage đối tác, lỗi chỉ ở một cohort và tình huống “dashboard xanh giả”.

Không cần triển khai AI để có quy trình tốt. Nếu dùng tự động phân loại, cần cơ chế kiểm tra độ chính xác, bảo vệ dữ liệu và khả năng để người trực ghi đè quyết định của công cụ.

## 12. Bài thực hành: “Người dùng báo đăng nhập quay vòng, dashboard vẫn xanh”

### 12.1. Tình huống

Một phiên bản ứng dụng di động mới bắt đầu phát hành từ 08:00. Đến 08:35, hỗ trợ nhận 3 ticket “đăng nhập xong lại quay về màn hình đăng nhập”. Lúc 08:38, quản lý một đối tác SSO báo nhiều phiên OAuth bị từ chối ở bước redirect callback. Dashboard chỉ theo dõi CPU, HTTP 5xx và availability của identity API, tất cả đang xanh.

Đến 08:45, có thêm 10 phản ánh, chủ yếu trên một nền tảng di động. Chưa biết có mất dữ liệu hay không. Tất cả dữ liệu trong bài tập là giả định.

**Yêu cầu:**

1. Soạn một incident candidate với nguồn, thời gian, triệu chứng, cohort sơ bộ, bằng chứng hiện có, điều chưa rõ và đề xuất xử lý.
2. Nêu ba phép kiểm chứng độc lập để biết đó là outage dịch vụ hay lỗi cấu hình của một nhóm người dùng.
3. Đánh giá yếu tố nào quyết định cần mở incident khẩn và yếu tố nào **không nên** dùng làm căn cứ duy nhất.
4. Mô tả trách nhiệm của support, đối tác SSO, on-call và Incident Commander nếu mở incident.
5. Đề xuất tiêu chí xác nhận khôi phục và nội dung cập nhật cho người dùng khi chưa biết nguyên nhân.
6. Chọn ba cải tiến để vấn đề tương tự được phát hiện sớm hơn ở lần sau.

### 12.2. Gợi ý lời giải

- **Incident candidate:** “Login loop trên ứng dụng di động sau bước SSO callback, báo cáo đầu tiên lúc 08:35, đối tác báo OAuth redirect rejection lúc 08:38; cohort nghi ngờ là phiên bản app mới; chưa biết tổng tỷ lệ ảnh hưởng.” Đính kèm liên kết ticket đã làm sạch và thông báo đối tác; không tuyên bố deploy là nguyên nhân khi chưa xác minh.
- **Kiểm chứng:** phân tích SLI hoàn tất đăng nhập theo `app_version/platform` và bước OAuth; synthetic login bằng tài khoản kiểm thử trên luồng tương ứng; tìm trace/log callback, status OAuth và cấu hình redirect URI; đối chiếu dữ liệu đối tác.
- **Triage:** nếu người dùng hợp lệ không thể đăng nhập trên cohort quan trọng, có tác động thật và khả năng lan rộng thì kích hoạt incident theo chính sách. **13 ticket** hoặc **CPU xanh** riêng lẻ đều không quyết định được severity.
- **Vai trò:** support tổng hợp, liên kết ticket và cập nhật; đối tác xác minh phản hồi và phạm vi từ IdP; on-call kiểm chứng/giảm thiểu; IC giữ timeline, điều phối rollback hoặc cấu hình nếu đã đủ bằng chứng, chốt truyền thông.
- **Khôi phục:** SLI login trên phiên bản liên quan trở lại ngưỡng, kiểm thử SSO end-to-end từ các nhóm thiết bị đại diện qua được, không còn vòng lặp tăng, ticket mới giảm và phiên đăng nhập dang dở được xử lý nếu cần.
- **Cải tiến:** thêm SLI thành công ở cuối hành trình đăng nhập, synthetic đa luồng SSO, liên kết kênh đối tác/support với on-call và trigger khi ticket cùng triệu chứng tăng bất thường.

### 12.3. Checklist áp dụng tại đơn vị

- [ ] Có kênh nhận tín hiệu từ support, Customer Success, đối tác và người dùng; biết rõ người trực theo từng khung giờ.
- [ ] Biểu mẫu intake ghi triệu chứng, mốc thời gian, phạm vi, nguồn bằng chứng và trạng thái xác minh, không yêu cầu PII quá mức.
- [ ] Có taxonomy triệu chứng và cơ chế gộp/liên kết báo cáo với incident; có thể tách nhóm khi khác nguyên nhân.
- [ ] Có tiêu chí escalation dựa trên tác động/rủi ro, bao gồm **một phản ánh nguy cơ cao** và tình huống ngoài giờ.
- [ ] Có lối đối chiếu với SLI, RUM, synthetic, logs/traces, business events và trạng thái đối tác.
- [ ] Incident Command có owner kỹ thuật, truyền thông và đầu mối support/partner; mọi kênh lấy thông tin từ trạng thái chung.
- [ ] Có quy tắc xử lý dữ liệu khách hàng, secrets và bằng chứng nhạy cảm trong ticket, log và kênh incident.
- [ ] Có tiêu chí kiểm chứng phục hồi từ góc nhìn người dùng, bao gồm giao dịch/backlog còn tồn.
- [ ] Postmortem xem xét khoảng trễ từ phản ánh đầu tiên tới quyết định ứng phó và cập nhật runbook/diễn tập.

## 13. Ghi nhớ

**Hỗ trợ khách hàng, đối tác và phản ánh của người dùng là một phần của hệ thống phát hiện sự cố.** Chúng cho thấy những thất bại mà metric hạ tầng hoặc HTTP status có thể không nhìn thấy. Hãy thu nhận có cấu trúc, gộp trùng có kiểm chứng, đánh giá dựa trên tác động và rủi ro, định tuyến tới người trực, rồi liên kết với telemetry để điều tra và xác nhận khôi phục. Quy trình tốt giữ được thông tin và niềm tin của người báo, cung cấp cho Incident Commander một bức tranh đáng tin cậy và biến những điểm mù thành hành động cải tiến có người chịu trách nhiệm.
