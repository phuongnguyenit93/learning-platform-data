# Phân biệt cảnh báo theo triệu chứng và theo nguyên nhân

Trong chiến lược cảnh báo vận hành, một cảnh báo tốt phải giúp đội trực hiểu dịch vụ đang gặp vấn đề gì và cần làm gì tiếp theo. Với `DEVOPS_ALERTING_STRATEGY`, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, trước khi chọn ngưỡng hoặc kênh thông báo, cần phân biệt hai câu hỏi:

- **Triệu chứng:** Người dùng hoặc luồng nghiệp vụ đang gặp vấn đề gì?
- **Nguyên nhân:** Thành phần nào hoặc điều kiện kỹ thuật nào có thể đang gây ra vấn đề đó?

Hai góc nhìn bổ sung cho nhau. Cảnh báo theo triệu chứng cho biết mức độ ảnh hưởng và giúp quyết định có cần phản ứng khẩn cấp hay không. Cảnh báo theo nguyên nhân giúp khoanh vùng, chẩn đoán và xử lý nguồn gây lỗi. Thiết kế tốt thường dùng cả hai, nhưng giao cho chúng vai trò và mức độ ưu tiên khác nhau.

## 1. Cảnh báo theo triệu chứng

Cảnh báo theo triệu chứng (symptom-based alert) được kích hoạt khi hành vi quan sát được của dịch vụ suy giảm. Tín hiệu thường xuất phát từ góc nhìn của người dùng hoặc từ các chỉ số cấp dịch vụ (SLI), chẳng hạn:

- Tỷ lệ yêu cầu thất bại hoặc giao dịch không hoàn tất tăng.
- Độ trễ p95 hoặc p99 vượt mục tiêu trong một khoảng thời gian đủ dài.
- Tỷ lệ yêu cầu thành công giảm dưới ngưỡng SLO.
- Một luồng nghiệp vụ quan trọng, như đăng nhập hoặc thanh toán, không thể hoàn tất.
- Mức tiêu thụ error budget tăng nhanh đến mức có nguy cơ làm dịch vụ vi phạm SLO.

Loại cảnh báo này trả lời câu hỏi **“dịch vụ có đang làm tốt điều người dùng cần hay không?”**. Nó không cần biết trước nguyên nhân. Một dịch vụ có thể trả lỗi vì cơ sở dữ liệu chậm, một lần triển khai lỗi, mạng không ổn định hoặc một phụ thuộc bên ngoài gặp sự cố. Dù nguyên nhân là gì, nếu người dùng đang chịu ảnh hưởng thì triệu chứng vẫn cần được phát hiện.

Do gắn trực tiếp với tác động, cảnh báo theo triệu chứng thường là cơ sở phù hợp nhất để đánh thức đội trực (page). Mức độ nghiêm trọng nên phản ánh phạm vi người dùng, mức suy giảm SLI, tốc độ tiêu thụ error budget và thời gian còn lại trước khi tác động trở nên đáng kể.

Ví dụ: dịch vụ checkout có tỷ lệ phản hồi HTTP 5xx vượt 2% trong ít nhất 5 phút, với lưu lượng đủ lớn để tỷ lệ này có ý nghĩa. Cảnh báo này nói rằng quá trình thanh toán đang thất bại nhiều hơn mức chấp nhận được; nó chưa kết luận cơ sở dữ liệu hay ứng dụng là thủ phạm.

## 2. Cảnh báo theo nguyên nhân

Cảnh báo theo nguyên nhân (cause-based alert) theo dõi trạng thái nội bộ của dịch vụ, hạ tầng hoặc các phụ thuộc có thể dẫn đến suy giảm. Các tín hiệu thường gặp gồm:

- CPU hoặc bộ nhớ của một nhóm máy chủ tiến gần giới hạn.
- Connection pool của cơ sở dữ liệu gần cạn.
- Độ trễ hoặc số lượng thông điệp tồn đọng trong hàng đợi tăng.
- Số lần khởi động lại container tăng bất thường.
- Dung lượng đĩa sắp hết hoặc chứng chỉ sắp hết hạn.
- Một phụ thuộc quan trọng có tỷ lệ timeout tăng.

Loại cảnh báo này trả lời câu hỏi **“điều kiện kỹ thuật nào đang bất thường và có thể giải thích sự cố?”**. Nó hữu ích cho điều tra, bảo trì phòng ngừa và phát hiện rủi ro trước khi người dùng nhận thấy ảnh hưởng.

Tuy nhiên, một chỉ số tài nguyên bất thường chưa chắc đồng nghĩa dịch vụ đang hỏng. CPU cao trong thời gian ngắn có thể là tải bình thường; bộ nhớ sử dụng nhiều có thể phù hợp với cách runtime quản lý heap; queue lag có thể tăng trong một đợt xử lý đã dự kiến. Nếu không gắn với hành động cụ thể, cảnh báo nguyên nhân dễ tạo nhiễu và làm đội trực mất tập trung.

Chỉ nên gửi cảnh báo nguyên nhân tới đội trực khi có đủ căn cứ rằng tình trạng đó sắp gây ảnh hưởng nghiêm trọng, có thời gian phản ứng hữu ích và có hành động giảm thiểu rõ ràng. Những tín hiệu còn lại có thể được gửi dưới dạng cảnh báo mức thấp, tạo ticket hoặc hiển thị trên dashboard.

## 3. So sánh hai loại cảnh báo

| Tiêu chí | Theo triệu chứng | Theo nguyên nhân |
|---|---|---|
| Câu hỏi chính | Người dùng đang bị ảnh hưởng ra sao? | Thành phần hoặc điều kiện nào bất thường? |
| Phạm vi tín hiệu | SLI, luồng nghiệp vụ, kết quả yêu cầu, độ trễ | Tài nguyên, tiến trình, phụ thuộc, hàng đợi, kết nối |
| Thời điểm phát hiện | Khi chất lượng dịch vụ suy giảm hoặc SLO có nguy cơ bị vi phạm | Khi một yếu tố kỹ thuật bất thường, có thể trước hoặc sau triệu chứng |
| Vai trò chính | Xác nhận tác động và quyết định mức độ phản ứng | Khoanh vùng, chẩn đoán và phòng ngừa |
| Định tuyến thường gặp | Đội sở hữu dịch vụ hoặc đội trực chịu trách nhiệm tác động | Đội sở hữu thành phần, nền tảng hoặc phụ thuộc liên quan |
| Mức ưu tiên | Thường cao khi tác động tới người dùng đáng kể | Tùy khả năng hành động và mức rủi ro; không mặc định là page |
| Ví dụ | Tỷ lệ thanh toán thất bại vượt ngưỡng | Connection pool cơ sở dữ liệu gần cạn |

Không nên đồng nhất hai loại này với cách đo black-box và white-box. Cảnh báo triệu chứng có thể được tính từ metric nội bộ đã tổng hợp thành SLI; cảnh báo nguyên nhân có thể dựa trên probe bên ngoài nếu probe đó đo một điều kiện kỹ thuật cụ thể. Điểm phân biệt nằm ở **ý nghĩa của điều kiện cảnh báo**: nó mô tả tác động của dịch vụ hay mô tả yếu tố có thể gây ra tác động.

## 4. Ví dụ: checkout trả lỗi do connection pool cạn

Giả sử người dùng bắt đầu gặp lỗi khi thanh toán. Dashboard cho thấy tỷ lệ HTTP 5xx tăng; cùng thời điểm, metric của cơ sở dữ liệu cho thấy connection pool gần đạt giới hạn.

Ta có thể tạo hai cảnh báo riêng biệt. Ví dụ Prometheus dưới đây chỉ minh họa cấu trúc; tên metric, label, ngưỡng và thời gian phải được điều chỉnh theo instrumentation, lưu lượng và SLO thực tế của từng dịch vụ.

```yaml
groups:
  - name: checkout-symptoms
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          alert_class: symptom
          severity: page
          team: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout đang cao"
          description: "Tỷ lệ HTTP 5xx vượt 2% trong khi lưu lượng lớn hơn 1 yêu cầu/giây."
          runbook: "/runbooks/checkout/high-error-rate"

  - name: checkout-causes
    rules:
      - alert: CheckoutDatabasePoolNearlyExhausted
        expr: |
          max by (service) (
            db_pool_active_connections{service="checkout"}
            /
            db_pool_max_connections{service="checkout"}
          ) > 0.9
        for: 10m
        labels:
          alert_class: cause
          severity: warning
          team: database
        annotations:
          summary: "Connection pool của checkout gần cạn"
          description: "Tỷ lệ kết nối đang sử dụng vượt 90% trong 10 phút."
          runbook: "/runbooks/database/connection-pool"
```

Trong ví dụ:

1. `CheckoutHighErrorRate` là cảnh báo triệu chứng. Nó phản ánh kết quả mà người dùng nhận được và có thể được định tuyến tới đội trực checkout.
2. `CheckoutDatabasePoolNearlyExhausted` là cảnh báo nguyên nhân tiềm năng. Nó giúp đội điều tra kiểm tra giới hạn kết nối, truy vấn chậm, rò rỉ kết nối hoặc tải tăng đột biến.
3. Hai cảnh báo có thể cùng xuất hiện, nhưng cảnh báo pool cạn không chứng minh đó là nguyên nhân duy nhất. Cần kiểm tra tương quan thời gian, log, trace và các phụ thuộc khác trước khi kết luận.

Điều kiện lưu lượng tối thiểu trong ví dụ giúp tránh tỷ lệ lỗi dao động mạnh khi chỉ có rất ít yêu cầu. Ngưỡng `1` yêu cầu/giây chỉ là giá trị minh họa. Với dịch vụ ít lưu lượng, có thể cần cửa sổ dài hơn, đếm số lỗi tuyệt đối, kiểm tra tổng hợp (synthetic check) hoặc một SLI phù hợp hơn. Không nên để điều kiện lưu lượng tối thiểu che khuất một luồng nghiệp vụ quan trọng vốn có tần suất thấp.

## 5. Kết hợp hai loại để điều tra và phản ứng

Một mô hình vận hành thực tế là để cảnh báo triệu chứng xác nhận tác động, còn cảnh báo nguyên nhân cung cấp manh mối. Khi sự cố xảy ra, đội trực có thể đi theo trình tự sau:

1. **Xác nhận tác động:** kiểm tra SLI, SLO, lưu lượng bị ảnh hưởng, khu vực hoặc nhóm người dùng liên quan.
2. **Xác định phạm vi:** xem dịch vụ, endpoint hoặc luồng nghiệp vụ nào bị suy giảm; xác định thời điểm bắt đầu.
3. **Tìm manh mối nguyên nhân:** đối chiếu cảnh báo tài nguyên, phụ thuộc, queue, lần triển khai gần đây, log và trace.
4. **Thực hiện hành động:** dùng runbook phù hợp để rollback, giảm tải, tăng capacity, khôi phục phụ thuộc hoặc xử lý cấu hình.
5. **Xác minh phục hồi:** theo dõi cảnh báo triệu chứng và SLI cho đến khi chất lượng dịch vụ trở lại mức mục tiêu.

Khi cấu hình Alertmanager, nên dùng các label nhất quán như `service`, `team`, `environment` và `cluster` để grouping những cảnh báo thuộc cùng một sự cố. Có thể dùng inhibition để giảm thông báo mức thấp khi một cảnh báo tác động nghiêm trọng của cùng dịch vụ đang hoạt động. Quy tắc inhibition cần giới hạn theo đúng phạm vi dịch vụ hoặc môi trường; nếu quá rộng, nó có thể che mất cảnh báo độc lập. Alertmanager chỉ giảm hoặc ngăn gửi thông báo theo quy tắc, không thay thế việc giữ metric, log, trace và trạng thái alert để điều tra.

Runbook của cảnh báo triệu chứng nên bắt đầu bằng cách xác minh tác động và chỉ ra dashboard SLI/SLO, sau đó hướng dẫn các nhánh điều tra thường gặp. Runbook của cảnh báo nguyên nhân nên mô tả cách kiểm tra thành phần cụ thể, điều kiện an toàn trước khi thay đổi và cách xác nhận đã xử lý. Mỗi cảnh báo cần có owner rõ ràng; cảnh báo được gửi tới đúng đội nhưng không có bước hành động vẫn chưa phải cảnh báo hữu ích.

## 6. Cách quyết định một tín hiệu thuộc loại nào và có nên page

Khi thiết kế một quy tắc mới, hãy trả lời lần lượt các câu hỏi:

1. Điều kiện này mô tả chất lượng dịch vụ mà người dùng nhận được, hay mô tả trạng thái của một thành phần? Nếu là chất lượng dịch vụ, hãy phân loại là triệu chứng. Nếu là trạng thái thành phần, hãy phân loại là nguyên nhân hoặc tín hiệu rủi ro.
2. Có thể liên hệ điều kiện này với SLI, SLO, luồng nghiệp vụ hoặc một rủi ro vận hành cụ thể không? Nếu không, có thể nó chỉ nên là metric trên dashboard.
3. Khi cảnh báo kích hoạt, người nhận có hành động cụ thể nào? Ai sở hữu hành động đó và runbook ở đâu?
4. Có đủ bằng chứng về mức độ ảnh hưởng, thời gian duy trì và lưu lượng để tránh báo động do dao động ngắn không?
5. Nếu đây là cảnh báo nguyên nhân, nó có báo trước đủ lâu để đội xử lý trước khi người dùng bị ảnh hưởng không? Nếu không, nên hạ mức ưu tiên hoặc chỉ dùng nó làm dữ liệu chẩn đoán.
6. Cảnh báo này có tạo thông báo trùng với cảnh báo khác không? Có thể grouping hoặc inhibition theo cùng dịch vụ và mức độ ảnh hưởng không?

Thông thường, hãy ưu tiên page cho triệu chứng có tác động rõ ràng hoặc có tốc độ tiêu thụ error budget đáng lo ngại. Cảnh báo nguyên nhân có thể page khi nó báo một nguy cơ sắp xảy ra với hậu quả nghiêm trọng và có hành động khẩn cấp đã được xác định, chẳng hạn dung lượng đĩa của thành phần ghi dữ liệu sắp cạn. Ngược lại, CPU cao trong vài phút mà chưa có dấu hiệu suy giảm và không có hành động cấp thiết thường phù hợp với mức warning hoặc dashboard hơn.

Không nên gộp điều kiện triệu chứng và nguyên nhân thành một biểu thức bắt buộc cả hai cùng đúng mới phát cảnh báo. Nếu triệu chứng đã xuất hiện nhưng metric nguyên nhân bị thiếu, sai hoặc chưa được instrument, cảnh báo quan trọng có thể bị bỏ lỡ. Hãy phát hiện hai tín hiệu độc lập, gắn nhãn để tương quan và dùng grouping/inhibition để quản lý lượng thông báo.

## 7. Những sai lầm thường gặp

- **Chỉ cảnh báo tài nguyên:** CPU, RAM hoặc số kết nối tăng không tự chứng minh người dùng bị ảnh hưởng. Hãy bổ sung SLI hoặc quy tắc dự báo có hành động rõ ràng.
- **Chỉ cảnh báo triệu chứng mà thiếu manh mối:** đội trực biết dịch vụ lỗi nhưng không có dashboard, label, trace hoặc runbook để khoanh vùng. Hãy liên kết tín hiệu chẩn đoán và hướng dẫn điều tra.
- **Page mọi bất thường nội bộ:** quá nhiều cảnh báo mức cao làm giảm khả năng nhận ra sự cố thật. Chỉ page khi có tác động đáng kể hoặc rủi ro gần kề cần con người xử lý ngay.
- **Dùng ngưỡng mà không xét thời gian và lưu lượng:** một đỉnh ngắn hoặc một vài yêu cầu lỗi ở lưu lượng thấp có thể tạo cảnh báo giả. Chọn cửa sổ, `for`, điều kiện lưu lượng và cách đo phù hợp.
- **Đồng nhất tương quan với nguyên nhân:** hai metric tăng cùng lúc chỉ là manh mối. Xác minh bằng log, trace, sự kiện triển khai và kiểm tra thành phần trước khi kết luận.
- **Để nhiều cảnh báo gửi riêng lẻ:** grouping, inhibition và định tuyến theo owner giúp đội trực nhận được một nhóm thông tin có ngữ cảnh thay vì nhiều thông báo rời rạc.

## 8. Tự kiểm tra trước khi đưa cảnh báo vào vận hành

Với mỗi quy tắc, hãy có thể giải thích rõ:

- Nó là cảnh báo triệu chứng hay cảnh báo nguyên nhân?
- Tín hiệu và ngưỡng đại diện cho điều gì; liên hệ với SLO hoặc rủi ro nào?
- Khi kích hoạt, ai nhận thông báo và họ cần làm gì đầu tiên?
- Cửa sổ đánh giá, thời gian duy trì và điều kiện lưu lượng có phù hợp không?
- Dashboard, log, trace và runbook nào giúp xác minh hoặc xử lý?
- Cảnh báo có được kiểm thử từ lúc điều kiện kích hoạt đến khi thông báo tới đúng đích không?

Một hệ thống cảnh báo đáng tin cậy cần cả hai góc nhìn: triệu chứng để ưu tiên theo tác động tới người dùng, nguyên nhân để giúp đội vận hành tìm và xử lý vấn đề. Khi mỗi cảnh báo có ý nghĩa rõ ràng, owner, ngưỡng hợp lý và hướng dẫn hành động, đội trực có thể phản ứng nhanh mà không bị chìm trong những bất thường không cần thiết.
