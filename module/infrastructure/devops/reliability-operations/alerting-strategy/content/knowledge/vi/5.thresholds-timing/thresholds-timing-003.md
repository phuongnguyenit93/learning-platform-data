# Chọn khoảng thời gian đánh giá và thời gian duy trì điều kiện

Một điều kiện cảnh báo có thể đúng trong vài giây vì một đợt tăng tải ngắn, một lần scrape bị trễ hoặc một lỗi thực sự đang lan rộng. Nếu cảnh báo phản ứng với mọi dao động, đội trực sẽ nhận nhiều thông báo không cần thiết. Nếu chờ quá lâu để xác nhận, người dùng có thể chịu ảnh hưởng trong thời gian dài trước khi có người phản hồi. Vì vậy, thiết kế cảnh báo cần chọn đúng **khoảng thời gian đánh giá** và **thời gian duy trì điều kiện** cho từng loại rủi ro.

Trong module **DEVOPS_ALERTING_STRATEGY**, thời gian là một phần của chất lượng cảnh báo. Ngưỡng chỉ có ý nghĩa khi đi cùng cửa sổ dữ liệu, chu kỳ đánh giá, thời gian chờ xác nhận và mục tiêu phản hồi. Các lựa chọn này cần phù hợp với tín hiệu sức khỏe dịch vụ, SLI/SLO, mức độ ảnh hưởng tới người dùng và khả năng hành động của đội trực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cửa sổ dữ liệu, chu kỳ đánh giá, thời gian duy trì điều kiện và thời gian gửi thông báo.
2. Chọn khoảng thời gian đủ dài để dữ liệu ổn định nhưng đủ ngắn để phát hiện sự cố kịp thời.
3. Dùng thời gian duy trì (`for`) để lọc dao động ngắn và hiểu ảnh hưởng tới độ trễ phát hiện.
4. Thiết kế thời gian phục hồi và xử lý cảnh báo chập chờn (flapping).
5. Liên hệ các lựa chọn thời gian với SLO, burn rate và mục tiêu phản hồi.
6. Kiểm thử hành vi thời gian của rule, bao gồm dữ liệu thưa, thiếu dữ liệu và điều kiện chỉ đúng thoáng qua.

## 1. Bốn khái niệm thời gian cần phân biệt

Một hệ thống cảnh báo thường có nhiều mốc thời gian. Chúng giải quyết những việc khác nhau và không nên gộp thành một thông số duy nhất.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Cửa sổ dữ liệu (range/query window)** | Khoảng dữ liệu được dùng để tính giá trị hoặc xu hướng tại một lần đánh giá | Tính tỷ lệ lỗi từ 5 phút dữ liệu gần nhất |
| **Chu kỳ đánh giá (evaluation interval)** | Tần suất rule được chạy để kiểm tra điều kiện | Đánh giá rule mỗi 30 giây |
| **Thời gian duy trì (pending/`for`)** | Khoảng thời gian điều kiện phải tiếp tục đúng trước khi cảnh báo chuyển sang firing | Điều kiện phải đúng liên tục 3 phút |
| **Thời gian gửi và lặp thông báo** | Thời gian chờ gom nhóm, gửi cập nhật hoặc nhắc lại sau khi alert đã firing | Chờ 30 giây để gom nhóm trước lần gửi đầu |

Ví dụ, rule tính tỷ lệ lỗi trong 5 phút, chạy mỗi 30 giây và yêu cầu điều kiện duy trì 3 phút. Cửa sổ 5 phút làm mượt phép đo; chu kỳ 30 giây quyết định tần suất kiểm tra; `for: 3m` lọc các lần vượt ngưỡng ngắn. Sau khi alert firing, hệ thống quản lý thông báo có thể còn chờ `group_wait` trước khi gửi. Bốn khoảng thời gian này có tác dụng khác nhau.

## 2. Chọn cửa sổ dữ liệu

Cửa sổ dữ liệu quyết định phần lịch sử gần nhất được dùng để tính tín hiệu. Ví dụ, `rate(request_errors_total[5m])` ước tính tốc độ tăng counter dựa trên mẫu trong năm phút gần nhất. Cửa sổ càng ngắn thì phép đo càng phản ứng nhanh với thay đổi mới, nhưng cũng dễ dao động hơn. Cửa sổ càng dài thì kết quả thường ổn định hơn, nhưng một sự cố mới có thể bị pha loãng bởi dữ liệu tốt trước đó.

### Cửa sổ ngắn

Phù hợp khi:

- Dịch vụ có lưu lượng đủ cao để tạo nhiều mẫu trong một khoảng ngắn.
- Sự cố có thể gây tác động nhanh và cần phát hiện sớm.
- Tín hiệu ít nhiễu hoặc có cách xác nhận bổ sung.

Rủi ro là một vài lỗi đơn lẻ có thể làm tỷ lệ tăng mạnh, đặc biệt với lưu lượng thấp. Nếu scrape interval là 30 giây mà cửa sổ chỉ dài 30 giây, phép tính có thể thiếu mẫu hoặc nhạy với thời điểm scrape. Cần có đủ số mẫu để phép tính rate hoặc phân vị đáng tin cậy.

### Cửa sổ dài

Phù hợp khi:

- Lưu lượng thấp hoặc biến động theo chu kỳ.
- Muốn theo dõi xu hướng bền vững và giảm ảnh hưởng của một đột biến ngắn.
- Tín hiệu có tính mùa vụ hoặc có độ trễ tự nhiên.

Rủi ro là lỗi nghiêm trọng mới xảy ra có thể bị trung bình hóa với dữ liệu tốt trước đó. Một cửa sổ dài cũng có thể làm cảnh báo tiếp tục đúng sau khi tình trạng thực tế đã bắt đầu hồi phục.

### Chọn cửa sổ theo bản chất tín hiệu

Không nên chọn một cửa sổ duy nhất cho mọi metric. Hãy xét tần suất phát dữ liệu, scrape interval, lưu lượng, thời gian phản hồi mục tiêu và tốc độ mà tác động tăng lên. Với request rate cao, cửa sổ ngắn có thể vẫn có nhiều mẫu. Với tác vụ chạy mỗi giờ, cửa sổ một phút không thể chứng minh tác vụ đã hoàn thành hay thất bại; cần theo dõi lịch chạy, thời điểm hoàn tất và độ trễ so với lịch.

Đối với histogram latency, cần hiểu cách backend tính phân vị và số lượng quan sát trong cửa sổ. Với event bất đồng bộ, cần xét event time và arrival time. Nếu sự kiện đến trễ, cửa sổ dựa trên thời điểm nhận có thể tạo ra hình ảnh khác với cửa sổ dựa trên thời điểm sự kiện xảy ra.

## 3. Chu kỳ đánh giá rule

**Evaluation interval** là khoảng cách giữa hai lần hệ thống chạy rule. Chu kỳ ngắn giúp nhận ra thay đổi sớm hơn, nhưng tăng số lần truy vấn và tải lên hệ thống giám sát. Chu kỳ dài giảm chi phí đánh giá nhưng làm tăng độ trễ phát hiện và có thể bỏ qua những điều kiện chỉ tồn tại trong thời gian ngắn.

Ví dụ, nếu rule được đánh giá mỗi 30 giây, sau khi dữ liệu đủ điều kiện, lần đánh giá kế tiếp có thể phát hiện trạng thái mới trong khoảng gần 0 đến 30 giây, chưa tính độ trễ thu thập và xử lý. Đây là độ trễ lấy mẫu của rule, không phải thời gian duy trì điều kiện.

Khi chọn evaluation interval, cần xem xét:

- Chu kỳ scrape hoặc phát sự kiện của nguồn dữ liệu.
- Độ trễ vận chuyển và xử lý dữ liệu.
- Cửa sổ truy vấn và mức độ thay đổi của tín hiệu.
- Mục tiêu thời gian phát hiện và số rule cần đánh giá.
- Khả năng tải của Prometheus hoặc hệ thống rule evaluation tương ứng.

Chu kỳ đánh giá thường nên ngắn hơn đáng kể so với thời gian phản hồi mong muốn, nhưng không cần nhanh hơn độ phân giải thực tế của nguồn. Chạy rule mỗi giây không giúp phát hiện tốt hơn nếu metric chỉ được scrape mỗi phút và pipeline thường trễ hai phút.

## 4. Dùng thời gian duy trì điều kiện (`for`)

Trong Prometheus alerting rules, thuộc tính `for` quy định điều kiện phải tiếp tục đúng trong bao lâu trước khi alert chuyển từ trạng thái pending sang firing. Nếu điều kiện chỉ đúng trong một hoặc hai lần đánh giá rồi trở về bình thường, alert chưa firing sẽ không gửi page.

Ví dụ:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout:error_ratio:rate5m > 0.05
        for: 3m
        labels:
          severity: page
          team: commerce-platform
        annotations:
          summary: "Tỷ lệ lỗi checkout duy trì trên 5%"
          runbook: "<checkout-runbook-reference>"
```

Ví dụ giả định recording rule `checkout:error_ratio:rate5m` đã tính đúng tỷ lệ lỗi trên cửa sổ 5 phút, có xử lý lưu lượng tối thiểu và chỉ dùng dữ liệu hợp lệ. Rule được đánh giá mỗi 30 giây; điều kiện cần tiếp tục đúng trong 3 phút mới firing. Giá trị `for` không thay thế cửa sổ truy vấn: một cửa sổ 5 phút vẫn được dùng ở mỗi lần đánh giá trong suốt thời gian pending.

`for` giúp lọc dao động ngắn, nhưng mọi thời gian chờ đều có chi phí. Nếu người dùng bắt đầu gặp lỗi ngay khi tỷ lệ vượt ngưỡng, `for: 15m` có thể làm chậm phản hồi quá mức. Với tín hiệu cần phản ứng tức thời, có thể dùng cửa sổ ngắn hơn, thời gian duy trì ngắn hoặc một rule riêng cho mức độ nghiêm trọng cao hơn.

## 5. Hiểu độ trễ phát hiện tổng thể

Thời gian từ khi sự cố bắt đầu đến khi người trực nhận thông báo gồm nhiều thành phần:

1. **Độ trễ nguồn:** thời gian để sự kiện xảy ra và được metric, log hoặc trace ghi nhận.
2. **Độ trễ thu thập:** thời gian scrape, batch, vận chuyển và lưu dữ liệu.
3. **Ảnh hưởng của cửa sổ:** tín hiệu cần đủ mẫu hoặc cần tích lũy đủ bằng chứng để vượt ngưỡng.
4. **Độ trễ đánh giá:** chờ đến lần chạy rule tiếp theo.
5. **Thời gian duy trì:** chờ điều kiện liên tục đúng đủ thời lượng `for`.
6. **Độ trễ thông báo:** grouping, routing và gửi qua kênh tới người trực.

Không phải mọi thành phần đều cộng tuyến tính trong mọi tình huống. Cửa sổ dữ liệu trượt được cập nhật ở mỗi lần đánh giá; ảnh hưởng thực tế phụ thuộc cách tín hiệu thay đổi, dữ liệu đến lúc nào và ngưỡng được vượt ra sao. Vì vậy, hãy đo độ trễ bằng thử nghiệm hoặc dữ liệu sự cố thực tế thay vì cộng máy móc toàn bộ độ dài cửa sổ.

Một cách lập ngân sách thời gian là xác định thời điểm muộn nhất người trực cần nhận page, rồi phân bổ phần thời gian cho nguồn, thu thập, đánh giá, xác nhận và thông báo. Tổng độ trễ phải nhỏ hơn thời gian mà dịch vụ có thể chịu ảnh hưởng trước khi hậu quả trở nên không chấp nhận được.

## 6. Chọn thời gian theo SLO và burn rate

SLO cung cấp căn cứ để quyết định một sự cố có thể chờ bao lâu. Với SLO 99,9%, error budget là 0,1% số request hợp lệ trong cửa sổ đánh giá. **Burn rate** so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi cho phép theo SLO. Burn rate cao nghĩa là error budget đang bị tiêu thụ nhanh.

Một cửa sổ ngắn có thể phát hiện fast burn, còn cửa sổ dài giúp xác nhận sự cố không chỉ là một đột biến. Cách tiếp cận multi-window, multi-burn-rate thường kiểm tra đồng thời một cửa sổ ngắn và một cửa sổ dài. Chỉ khi cả hai cùng vượt ngưỡng thì page mới kích hoạt; điều này cân bằng tốc độ và độ tin cậy của tín hiệu.

Ví dụ minh họa với SLO 99,9%:

- Tỷ lệ lỗi cho phép là 0,1%.
- Burn rate 14,4 tương ứng tỷ lệ lỗi 1,44% trong cửa sổ đang xét.
- Nhóm có thể kiểm tra burn rate 5 phút và 1 giờ cùng vượt 14,4 để nhận diện tình huống tiêu thụ error budget rất nhanh.

Ví dụ này chỉ minh họa cách tính và cấu trúc cửa sổ; ngưỡng thực tế cần dựa trên thời gian SLO, tỷ lệ ngân sách muốn cho phép tiêu thụ trước khi page, lưu lượng và mục tiêu phản hồi. Cửa sổ dài hơn có thể phù hợp cho burn rate chậm hơn và cảnh báo ticket. Không nên sao chép một ngưỡng mẫu cho mọi dịch vụ.

## 7. Kết hợp tỷ lệ lỗi với lưu lượng tối thiểu

Với dịch vụ có lưu lượng thấp, một hoặc hai lỗi có thể làm tỷ lệ lỗi tăng vọt. Ví dụ, nếu chỉ có 10 request trong cửa sổ và 1 request thất bại, error ratio là 10%. Tỷ lệ này cao nhưng chưa chắc phản ánh sự cố diện rộng.

Có thể yêu cầu cả hai điều kiện:

- Error ratio vượt ngưỡng.
- Số request hoặc tốc độ request đạt mức tối thiểu để tỷ lệ có ý nghĩa.

Một cách khác là dùng số lỗi tuyệt đối, synthetic checks hoặc phân tích nhiều cửa sổ. Với dịch vụ rất ít traffic, synthetic check có thể cung cấp bằng chứng độc lập rằng hành trình quan trọng đang thất bại. Cần tránh để ngưỡng traffic tối thiểu che mất lỗi ở một nhóm người dùng nhỏ nhưng quan trọng; khi cần, phân tách theo vùng hoặc chức năng và thiết kế kiểm tra riêng.

## 8. Xử lý phục hồi và cảnh báo chập chờn

Một điều kiện có thể liên tục vượt ngưỡng rồi trở lại bình thường trong thời gian ngắn. Hiện tượng này gọi là **flapping**. Nếu mỗi lần đổi trạng thái đều gửi thông báo, người trực có thể nhận nhiều page cho cùng một sự cố chưa ổn định.

Một số cách kiểm soát:

- Chọn cửa sổ dữ liệu phù hợp để giảm dao động không có ý nghĩa.
- Dùng `for` để yêu cầu điều kiện duy trì trước khi firing.
- Dùng `keep_firing_for` (nếu hệ thống và phiên bản hỗ trợ) để giữ alert ở trạng thái firing thêm một khoảng sau khi điều kiện không còn đúng, tránh đóng/mở liên tục.
- Chọn ngưỡng phục hồi có hysteresis nếu công cụ hỗ trợ, để ngưỡng bật và ngưỡng tắt khác nhau.
- Dùng grouping và chính sách thông báo để tránh gửi lặp quá dày cho cùng một nhóm sự cố.

Ví dụ `keep_firing_for: 2m` không làm chậm lần firing đầu tiên. Nó giữ cảnh báo đang firing thêm tối đa hai phút sau khi biểu thức không còn đúng, giúp xác nhận tình trạng phục hồi ổn định. Cần chọn thời gian vừa đủ để tránh flapping; thời gian quá dài có thể khiến cảnh báo vẫn hiển thị firing sau khi dịch vụ đã phục hồi.

Không nên dùng thời gian giữ firing để che giấu một rule sai hoặc ngưỡng quá nhạy. Nếu tín hiệu liên tục dao động, hãy kiểm tra chất lượng dữ liệu, lưu lượng, cách tính cửa sổ, ngưỡng và hành vi thực tế của dịch vụ.

## 9. Phân biệt thời gian phát hiện với thời gian thông báo

Sau khi rule chuyển sang firing, Alertmanager hoặc hệ thống thông báo có thể áp dụng các mốc thời gian riêng:

- **`group_wait`:** chờ trước lần thông báo đầu tiên để gom các alert liên quan cùng nhóm.
- **`group_interval`:** khoảng cách tối thiểu giữa các lần gửi cập nhật cho một nhóm đang thay đổi.
- **`repeat_interval`:** thời gian trước khi nhắc lại một nhóm alert vẫn còn firing.

Các mốc này ảnh hưởng thời điểm người trực nhận thông báo, không thay thế cửa sổ truy vấn hay `for`. Ví dụ, tăng `group_wait` có thể giúp gom nhiều cảnh báo của cùng một sự cố, nhưng cũng làm chậm lần thông báo đầu tiên. `repeat_interval` dài hơn giảm nhắc lại nhưng không thay thế cơ chế xác nhận hoặc escalation.

Hãy đặt thời gian thông báo theo mức độ khẩn cấp, cách grouping và yêu cầu bàn giao. Với page nghiêm trọng, cần bảo đảm thời gian gom nhóm không làm vượt mục tiêu phản hồi. Nếu không có xác nhận, escalation policy cần chuyển cấp độc lập với việc lặp thông báo.

## 10. Xử lý no-data và dữ liệu đến trễ

Một rule không vượt ngưỡng không có nghĩa là dịch vụ đang khỏe. Có thể không có dữ liệu vì exporter dừng, collector mất kết nối, scrape thất bại hoặc pipeline bị nghẽn. Vì vậy, cần thiết kế kiểm tra riêng cho:

- Target hoặc exporter không còn được scrape.
- Metric quan trọng không xuất hiện trong khoảng thời gian dự kiến.
- Timestamp quá cũ hoặc độ trễ pipeline vượt mục tiêu freshness.
- Số mẫu thấp bất thường so với traffic hoặc lịch hoạt động.
- Job định kỳ chưa chạy hoặc chưa hoàn tất trong thời gian cho phép.

Với dữ liệu đến trễ, cần phân biệt event time và ingestion time. Một job có thể hoàn thành đúng giờ nhưng sự kiện được chuyển tới backend muộn; hoặc dữ liệu đến đều nhưng bản thân công việc đã bị trễ. Hai trường hợp cần tín hiệu và cách xử lý khác nhau.

Không nên coi no-data luôn là lỗi dịch vụ. Một service có thể không có traffic vào ban đêm; cần biết lịch hoạt động hoặc dùng tín hiệu heartbeat để phân biệt “không có hoạt động dự kiến” với “pipeline ngừng thu thập”.

## 11. Kiểm thử lựa chọn thời gian

Trước khi bật page, hãy kiểm tra ít nhất các trường hợp:

1. Điều kiện vượt ngưỡng ngắn hơn `for`: alert không nên firing.
2. Điều kiện duy trì lâu hơn `for`: alert phải firing trong giới hạn độ trễ dự kiến.
3. Điều kiện dao động quanh ngưỡng: kiểm tra pending reset và flapping.
4. Điều kiện phục hồi: xác nhận `keep_firing_for` hoặc hysteresis hoạt động đúng.
5. Dữ liệu đến trễ hoặc thiếu: kiểm tra no-data và freshness alerts.
6. Lưu lượng thấp: xác nhận tỷ lệ lỗi không tạo page giả hoặc che khuất lỗi thực.
7. Nhiều alert cùng sự cố: xác nhận group wait và grouping không làm chậm page quá mức.
8. Không có xác nhận: kiểm tra escalation độc lập với repeat notification.

Đo thời gian từ lúc tạo tín hiệu thử nghiệm đến khi rule firing và đến khi thông báo được nhận. Lặp lại với các kiểu dữ liệu và mức tải khác nhau. Ghi lại kết quả trong runbook hoặc tài liệu rule để người bảo trì biết tại sao cửa sổ và thời gian duy trì được chọn như vậy.

## 12. Checklist chọn cửa sổ và thời gian duy trì

Với mỗi rule, hãy xác nhận:

1. Cửa sổ dữ liệu có đủ mẫu và phù hợp với tần suất phát dữ liệu không?
2. Cửa sổ có phản ứng đủ nhanh với tốc độ tăng của tác động không?
3. Evaluation interval có phù hợp với scrape interval và mục tiêu phát hiện không?
4. `for` có lọc dao động ngắn mà không làm trễ phản hồi quá mức không?
5. Có kiểm tra traffic tối thiểu hoặc synthetic signal cho dịch vụ ít lưu lượng không?
6. Có chiến lược no-data và dữ liệu đến trễ không?
7. Thời gian phục hồi có tránh flapping mà không giữ cảnh báo firing quá lâu không?
8. `group_wait`, `group_interval` và `repeat_interval` có được phân biệt với thời gian phát hiện không?
9. Tổng thời gian từ sự cố đến người trực nhận page có nằm trong mục tiêu phản hồi không?
10. Các trường hợp vượt ngưỡng ngắn, duy trì lâu, phục hồi và thiếu dữ liệu đã được kiểm thử chưa?

Nếu một cảnh báo chỉ hoạt động tốt khi dữ liệu hoàn hảo và lưu lượng ổn định, nó chưa đủ tin cậy cho production. Hãy kiểm tra hành vi với điều kiện thực tế và điều chỉnh thời gian dựa trên bằng chứng.

## Kết luận

Cửa sổ dữ liệu xác định phần lịch sử được dùng để tính tín hiệu; evaluation interval xác định tần suất kiểm tra; `for` yêu cầu điều kiện duy trì trước khi firing; còn các tham số grouping và notification điều khiển thời điểm gửi và nhắc lại. Cửa sổ ngắn tăng tốc độ phản ứng nhưng dễ nhiễu, cửa sổ dài ổn định hơn nhưng có thể làm chậm phát hiện. Khi chọn các mốc này dựa trên tần suất dữ liệu, lưu lượng, SLI/SLO, burn rate và thời gian phản hồi cần thiết, đội vận hành có thể giảm cảnh báo chập chờn mà vẫn phát hiện sự cố kịp thời.
