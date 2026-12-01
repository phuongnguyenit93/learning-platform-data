# Phân biệt dữ kiện quan sát được với giả thuyết nguyên nhân

Một thông báo cảnh báo cần giúp người trực hiểu điều gì đã được quan sát và nên kiểm tra gì tiếp theo. Khi thông báo viết “database bị lỗi” trong khi dữ liệu mới chỉ cho thấy request timeout tăng, người nhận có thể đi theo một hướng điều tra sai và bỏ qua nguyên nhân khác. Một thông báo tốt tách biệt **dữ kiện có bằng chứng** với **giả thuyết cần xác minh**. Cách viết này giữ cho phản ứng sự cố chính xác, minh bạch và dễ phối hợp giữa các đội.

Trong **DEVOPS_ALERTING_STRATEGY**, nội dung thông báo là một phần của cảnh báo có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Thông báo cần nêu triệu chứng, phạm vi, thời điểm, cửa sổ đo, giá trị quan sát, ngưỡng và hành động đầu tiên. Nếu có khả năng về nguyên nhân, hãy ghi rõ đó là giả thuyết, nêu bằng chứng hỗ trợ và cách kiểm tra. Không biến suy đoán thành kết luận chỉ để thông báo nghe có vẻ chắc chắn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ kiện quan sát, diễn giải tác động, giả thuyết nguyên nhân và nguyên nhân đã xác nhận.
2. Viết nội dung cảnh báo dựa trên metric, SLI/SLO, logs, traces và kiểm tra tổng hợp.
3. Ghi rõ phạm vi, thời điểm, cửa sổ đánh giá, giá trị hiện tại và nguồn bằng chứng.
4. Trình bày giả thuyết một cách có điều kiện, kèm bước xác minh có thể thực hiện.
5. Tránh các câu khẳng định nguyên nhân hoặc tác động vượt quá dữ liệu đang có.
6. Kiểm thử template thông báo để bảo đảm thông tin đúng, hữu ích và không gây hiểu nhầm.

## 1. Bốn lớp thông tin trong một thông báo

Khi đọc một alert, người trực cần phân biệt bốn lớp thông tin sau:

| Lớp thông tin | Ý nghĩa | Ví dụ |
|---|---|---|
| **Dữ kiện quan sát (observed fact)** | Giá trị hoặc sự kiện được telemetry hay phép kiểm tra ghi nhận trực tiếp | Tỷ lệ HTTP 5xx là 4,2% trong cửa sổ 5 phút; synthetic checkout từ region A thất bại 3 lần liên tiếp |
| **Diễn giải/tác động (interpretation/impact)** | Ý nghĩa có thể suy ra từ dữ kiện và định nghĩa dịch vụ | Tỷ lệ lỗi đang vượt ngưỡng SLO; người dùng gửi request checkout qua region A có thể gặp lỗi |
| **Giả thuyết nguyên nhân (cause hypothesis)** | Một lời giải thích có thể đúng nhưng chưa được xác minh | Một thay đổi gần đây ở payment adapter có thể liên quan đến timeout tăng |
| **Nguyên nhân đã xác nhận (confirmed cause)** | Kết luận có bằng chứng điều tra đủ mạnh và được người xử lý xác nhận | Trace và log cho thấy các request lỗi đều chờ quá thời hạn ở payment adapter sau bản phát hành cụ thể |

Không phải mọi cảnh báo đều cần nêu giả thuyết. Dữ kiện và tác động thường đủ để người trực bắt đầu. Nếu đưa giả thuyết vào, cần gắn nhãn như “khả năng cần kiểm tra”, “giả thuyết ban đầu” hoặc “chưa xác nhận”. Chỉ dùng cụm “nguyên nhân đã xác nhận” sau khi điều tra có bằng chứng hỗ trợ.

## 2. Dữ kiện quan sát phải kiểm chứng được

Một dữ kiện tốt cho biết điều gì đã được đo, đo ở đâu và trong khoảng thời gian nào. Ví dụ “latency tăng cao” quá mơ hồ. Một câu có thể kiểm tra được là:

> p95 của `checkout_submit` tại production/region-a là 820 ms trong cửa sổ 5 phút kết thúc lúc 10:42 UTC; ngưỡng SLO là 300 ms.

Câu này cho biết:

- Chỉ số: p95 latency.
- Operation: `checkout_submit`.
- Môi trường và phạm vi: production, region-a.
- Cửa sổ: 5 phút.
- Thời điểm kết thúc: 10:42 UTC.
- Giá trị và ngưỡng: 820 ms so với 300 ms.

Người nhận có thể mở đúng dashboard và xác minh con số. Nếu dùng tỷ lệ request chậm hoặc burn rate, hãy nêu định nghĩa tương ứng, ví dụ “2,4% request vượt 300 ms; allowed bad ratio của SLO là 1%; burn rate trong cửa sổ 5 phút là 2,4x”.

### Các thành phần nên có của một dữ kiện

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tên tín hiệu | Đang đo metric, SLI hoặc sự kiện nào? |
| Giá trị | Giá trị hiện tại và đơn vị là gì? |
| Điều kiện so sánh | Ngưỡng, baseline hoặc mục tiêu nào bị vượt? |
| Phạm vi | Service, environment, region, operation hoặc version nào? |
| Cửa sổ | Dữ liệu được tổng hợp trong bao lâu? |
| Thời điểm | Khi nào điều kiện bắt đầu hoặc lần cuối được quan sát? |
| Nguồn | Dashboard, truy vấn, synthetic check, log hoặc trace nào xác minh được? |

Không phải trường nào cũng cần xuất hiện trong tiêu đề. Tuy nhiên, phần mô tả hoặc liên kết cần cung cấp đủ thông tin để người trực xác minh mà không phải đoán.

## 3. Tách dữ kiện khỏi diễn giải tác động

Dữ kiện kỹ thuật không phải lúc nào cũng chứng minh trực tiếp tác động tới người dùng. Ví dụ CPU 95% là dữ kiện về tài nguyên. Nó có thể là dấu hiệu rủi ro, nhưng chưa đủ để kết luận người dùng đang gặp lỗi. Ngược lại, tỷ lệ giao dịch thất bại là tín hiệu gần với trải nghiệm người dùng hơn nếu SLI đã định nghĩa đúng giao dịch hợp lệ.

Hãy dùng cách diễn đạt tương xứng với bằng chứng:

| Dữ kiện | Diễn giải phù hợp | Kết luận vượt quá bằng chứng |
|---|---|---|
| CPU của một pod ở mức 95% trong 3 phút | Pod đang dùng CPU cao; cần kiểm tra throttling và độ trễ liên quan | “Toàn bộ người dùng không thể sử dụng dịch vụ” |
| Tỷ lệ HTTP 5xx tăng từ 0,2% lên 4,2% | Một phần request đang thất bại nhiều hơn mức nền | “Database đã hỏng” |
| p95 latency tăng lên 820 ms, SLO là 300 ms | Độ trễ của nhóm request được đo đang vượt mục tiêu | “Payment provider là nguyên nhân” |
| Synthetic check thất bại từ region A | Hành trình được kiểm tra không hoàn tất từ điểm kiểm tra region A | “Tất cả khách hàng ở region A đều bị ảnh hưởng” |
| Queue age cao hơn 10 phút | Công việc đang chờ xử lý lâu hơn mục tiêu | “Worker đã dừng” nếu chưa kiểm tra trạng thái worker |

Khi có SLI đại diện cho hành trình người dùng, có thể mô tả tác động theo đúng phạm vi SLI. Nếu chỉ có telemetry hạ tầng, hãy nêu rủi ro hoặc triệu chứng và nói rõ tác động người dùng chưa được xác nhận.

## 4. Không biến tương quan thành nguyên nhân

Một số tín hiệu có thể thay đổi cùng thời điểm mà không có quan hệ nhân quả. Database latency tăng cùng lúc với API error rate không tự chứng minh database gây ra lỗi API. Một deployment vừa diễn ra trước sự cố là đầu mối điều tra hữu ích, nhưng thứ tự thời gian không đủ để kết luận bản phát hành gây lỗi.

Các câu sau thể hiện mức độ chắc chắn khác nhau:

- **Dữ kiện:** “Error rate tăng lên 4,2% sau 10:35 UTC.”
- **Quan sát tương quan:** “Error rate tăng trong cùng khoảng thời gian với deployment phiên bản 2.8.1.”
- **Giả thuyết:** “Deployment 2.8.1 có thể liên quan; cần so sánh error rate theo version và kiểm tra trace.”
- **Kết luận đã xác nhận:** “Sau khi rollback 2.8.1, error rate trở về baseline; trace và log của phiên bản này cho thấy lỗi parse cấu hình. Đội checkout xác nhận đây là nguyên nhân.”

Thông báo cảnh báo ban đầu thường chỉ có dữ kiện và một hoặc hai hướng kiểm tra. Kết luận nguyên nhân thuộc về quá trình điều tra và cập nhật incident, không phải điều kiện bắt buộc để phát alert.

## 5. Trình bày giả thuyết một cách hữu ích

Một giả thuyết chỉ có ích khi giúp người trực chọn bước kiểm tra tiếp theo. Tránh danh sách dài những nguyên nhân có thể xảy ra nhưng không có bằng chứng hoặc thứ tự ưu tiên.

Một giả thuyết nên có ba phần:

1. **Khả năng:** điều gì có thể giải thích triệu chứng?
2. **Bằng chứng hỗ trợ:** dữ liệu nào khiến khả năng này đáng kiểm tra?
3. **Bước xác minh:** truy vấn, dashboard, log, trace hoặc kiểm tra nào có thể xác nhận hay bác bỏ giả thuyết?

Ví dụ:

> Giả thuyết cần xác minh: timeout có thể liên quan đến payment adapter. Trong cùng cửa sổ, tỷ lệ timeout ở dependency này tăng từ 0,3% lên 6,1%. Kiểm tra trace của request lỗi và dashboard dependency trước khi quyết định rollback hoặc chuyển cấp.

Đây là cách trình bày tốt hơn câu “Payment adapter đang hỏng”. Nó nêu lý do cần kiểm tra mà không khẳng định điều chưa được chứng minh.

Nếu chưa có bằng chứng gợi ý nguyên nhân, hãy ghi “Chưa xác định nguyên nhân; bắt đầu bằng runbook kiểm tra SLI, deployment gần nhất và dependency”. Một thông báo trung thực về điều chưa biết vẫn có thể rất hữu ích nếu chỉ rõ bước tiếp theo.

## 6. Cấu trúc thông báo có thể hành động

Một thông báo page nên giúp người trực trả lời nhanh các câu hỏi: chuyện gì xảy ra, ở đâu, từ khi nào, mức độ nào, bằng chứng nào và cần bắt đầu ở đâu.

Có thể dùng cấu trúc sau:

| Trường | Nội dung |
|---|---|
| `summary` | Triệu chứng chính, service và phạm vi ngắn gọn |
| `severity` | Mức phản hồi được quyết định bởi rule/policy |
| `observed` | Giá trị đo, ngưỡng và đơn vị |
| `window` | Cửa sổ đánh giá và thời điểm kết thúc |
| `scope` | Environment, region, operation, version hoặc nhóm bị ảnh hưởng |
| `impact` | Tác động đã xác nhận hoặc rủi ro có thể xảy ra, ghi rõ mức chắc chắn |
| `hypothesis` | Giả thuyết ban đầu, nếu có, kèm bằng chứng và cách xác minh |
| `next_action` | Bước đầu tiên người trực nên thực hiện |
| `links` | Dashboard, truy vấn, runbook và incident nếu đã có |

Không cần nhồi toàn bộ trường vào một tiêu đề dài. Hãy đặt tóm tắt ngắn ở đầu, các chi tiết trong description hoặc phần mở rộng của notification. Thông tin quan trọng nhất cần hiển thị rõ trên thiết bị di động và trong kênh trực.

## 7. Ví dụ thông báo chưa tốt và phiên bản cải thiện

### Ví dụ 1: khẳng định nguyên nhân quá sớm

**Chưa tốt**

> Database bị lỗi khiến checkout ngừng hoạt động. Hãy restart database ngay.

Vấn đề: dữ kiện ban đầu có thể chỉ là tỷ lệ timeout tăng. Câu này kết luận nguyên nhân và đề xuất thao tác có rủi ro khi chưa xác minh.

**Tốt hơn**

> **Checkout: tỷ lệ request timeout tăng.** Trong production/region-a, 4,2% request checkout timeout trong 5 phút gần nhất, so với baseline 0,3%. Tác động tới giao dịch đang được kiểm tra. Giả thuyết cần xác minh: database connection wait có thể tăng. Mở dashboard connection pool và trace của request lỗi theo runbook trước khi thay đổi hệ thống.

### Ví dụ 2: chỉ nêu chỉ số, không có phạm vi

**Chưa tốt**

> Latency cao: 2.1.

Vấn đề: không có đơn vị, percentile, service, cửa sổ hoặc mục tiêu so sánh.

**Tốt hơn**

> **Checkout API p95 vượt mục tiêu.** p95 là 2,1 giây trong cửa sổ 5 phút kết thúc lúc 10:42 UTC; SLO của `checkout_submit` là 300 ms. Phạm vi: production, region-b. Mở dashboard latency và trace mẫu chậm; kiểm tra dependency và thay đổi triển khai gần nhất.

### Ví dụ 3: diễn giải tác động quá rộng

**Chưa tốt**

> Tất cả khách hàng không thể thanh toán.

Vấn đề: rule chỉ đo synthetic check từ một region nên không thể kết luận tất cả khách hàng đều bị ảnh hưởng.

**Tốt hơn**

> **Synthetic checkout thất bại từ region-a.** Ba lần kiểm tra liên tiếp không hoàn tất hành trình thanh toán trong 2 phút gần nhất. Phạm vi khách hàng thực tế chưa được xác nhận. Kiểm tra SLI checkout theo region và so sánh với synthetic check từ region-b.

## 8. Ví dụ Prometheus: annotation ghi dữ kiện, không khẳng định nguyên nhân

Prometheus alert rule có thể đưa các giá trị quan sát vào annotations bằng template. Labels giữ các thuộc tính định danh và định tuyến; annotations mô tả điều kiện đã xảy ra.

```yaml
groups:
  - name: checkout-notifications
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment, region) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production"
            }[5m])
          ) > 0.02
        for: 3m
        labels:
          team: commerce-platform
          service: checkout
          environment: production
          severity: page
        annotations:
          summary: "Tỷ lệ request lỗi checkout vượt 2% tại {{ $labels.region }}"
          description: >-
            Dữ kiện: error ratio là {{ $value | humanizePercentage }}
            trong cửa sổ 5 phút; điều kiện đã duy trì ít nhất 3 phút.
            Phạm vi: service={{ $labels.service }},
            environment={{ $labels.environment }}, region={{ $labels.region }}.
            Nguyên nhân chưa được xác nhận. Kiểm tra dashboard SLI,
            trace của request lỗi và dependency theo runbook.
          runbook_url: "<checkout-error-runbook>"
          dashboard_url: "<checkout-sli-dashboard>"
```

Trong ví dụ, biểu thức xác định tỷ lệ request lỗi. Annotation nêu giá trị do rule tính và phạm vi từ labels. Nội dung nói rõ nguyên nhân chưa được xác nhận và hướng dẫn điều tra. Không thêm label kiểu `suspected_cause="database"` nếu đó chỉ là suy đoán; thông tin như vậy thuộc phần mô tả và cần có căn cứ.

Đây là ví dụ cấu hình. Cần bảo đảm metric `outcome` phân loại đúng request, phép tổng hợp giữ đúng nhãn, route tới `commerce-platform` tồn tại và liên kết runbook/dashboard được thay bằng tài nguyên thực tế.

## 9. Dữ kiện thay đổi theo thời gian và thông báo được gửi lại

Giá trị metric trong annotation có thể thay đổi qua các lần đánh giá. Ví dụ error ratio tăng từ 2,1% lên 4,8% trong khi alert vẫn firing. Đây là cập nhật dữ kiện của cùng một điều kiện, không phải bằng chứng rằng nguyên nhân đã thay đổi.

Khi dùng Alertmanager, cần hiểu grouping và notification timing. Một notification group có thể chứa nhiều alert liên quan; nội dung template nên trình bày rõ alert nào đang firing, service/region nào bị ảnh hưởng và giá trị nào tương ứng với từng alert. Không gộp nhiều giá trị vào một câu khiến người nhận không biết số liệu thuộc instance nào.

Các nguyên tắc thực hành:

- Dùng labels ổn định để xác định service, environment, team và severity.
- Dùng annotations cho giá trị quan sát, thời điểm, mô tả và liên kết.
- Khi gửi nhóm nhiều alert, lặp qua từng alert và hiển thị labels/annotations của đúng alert đó.
- Không coi việc một alert cùng xuất hiện trong một group là bằng chứng các alert có chung nguyên nhân.
- Khi có cập nhật, phân biệt dữ kiện mới với giả thuyết mới; không tự nâng giả thuyết thành kết luận.

## 10. Viết tác động theo đúng mức bằng chứng

Tác động nên được diễn đạt theo ba mức:

| Mức | Cách diễn đạt | Ví dụ |
|---|---|---|
| Đã xác nhận qua SLI hoặc kiểm tra người dùng | Dùng câu khẳng định trong phạm vi đã đo | “1,8% request checkout hợp lệ thất bại trong 5 phút” |
| Có dấu hiệu gián tiếp | Dùng “có thể”, “nguy cơ”, “đang được xác minh” | “Queue age tăng có thể làm chậm xác nhận đơn” |
| Chưa có bằng chứng về trải nghiệm người dùng | Nêu triệu chứng kỹ thuật và phần chưa biết | “CPU worker đạt 95%; chưa xác nhận ảnh hưởng tới SLI” |

Tránh dùng những từ tuyệt đối như “toàn bộ”, “ngừng hoàn toàn”, “mất dữ liệu” nếu dữ liệu không chứng minh phạm vi đó. Nếu một phép kiểm tra chỉ chạy từ một vị trí, thông báo cần nói rõ vị trí. Nếu dashboard chỉ có số liệu toàn service, không kết luận một nhóm người dùng cụ thể bị ảnh hưởng.

## 11. Quản lý giả thuyết trong quá trình điều tra

Giả thuyết ban đầu có thể thay đổi khi có thêm bằng chứng. Nên ghi lại trạng thái và nguồn xác minh trong incident timeline hoặc hệ thống quản lý sự cố.

Một bảng theo dõi đơn giản:

| Giả thuyết | Bằng chứng hiện có | Bằng chứng cần tìm | Trạng thái |
|---|---|---|---|
| Payment adapter timeout | Timeout theo dependency tăng cùng thời điểm với API errors | Trace span và dashboard provider theo region | Chưa xác minh |
| Deployment mới gây lỗi | Lỗi bắt đầu sau khi một version được triển khai | So sánh error ratio theo version; thử rollback theo quy trình | Đang kiểm tra |
| Database connection pool cạn | Connection wait tăng trong cùng cửa sổ | Pool saturation, rejected connection và trace query | Chưa xác minh |

Chỉ chuyển sang “đã xác nhận” khi bằng chứng đủ mạnh, chẳng hạn tái hiện được, cô lập được thành phần gây lỗi, hoặc hành động khắc phục có kiểm soát làm triệu chứng biến mất và các dữ liệu độc lập hỗ trợ kết luận. Một tương quan đơn lẻ hoặc một hành động rollback trùng thời điểm hồi phục chưa chắc đủ để kết luận.

Alert notification không cần chứa toàn bộ bảng giả thuyết. Có thể chỉ nêu giả thuyết ưu tiên và liên kết tới incident timeline nơi các nhóm cập nhật bằng chứng.

## 12. Nội dung khác nhau theo mức độ cảnh báo

Mức độ khẩn cấp quyết định độ dài và chi tiết cần thiết, nhưng không thay đổi yêu cầu phân biệt dữ kiện với giả thuyết.

| Loại thông báo | Nội dung ưu tiên |
|---|---|
| **Page** | Triệu chứng, phạm vi, giá trị/ngưỡng, thời điểm, tác động đã biết, hành động đầu tiên và runbook |
| **Ticket** | Xu hướng, khoảng thời gian, baseline, rủi ro nếu tiếp tục, owner và hạn xử lý |
| **Dashboard/event** | Dữ liệu chi tiết, phân đoạn, nguồn và ngữ cảnh phục vụ phân tích |
| **Incident update** | Dữ kiện mới, tác động đã xác minh, giả thuyết đang kiểm tra, quyết định và bước tiếp theo |

Page cần ngắn để người trực có thể hành động nhanh. Ticket có thể chứa thêm xu hướng và lý do ưu tiên. Incident update cần thể hiện rõ điều gì mới thay đổi kể từ lần cập nhật trước.

## 13. Những lỗi nội dung thường gặp

| Lỗi | Vì sao gây hại | Cách cải thiện |
|---|---|---|
| Gọi giả thuyết là root cause | Dẫn dắt điều tra sai và làm giảm độ tin cậy | Gắn nhãn giả thuyết, nêu bằng chứng và bước xác minh |
| Chỉ ghi “metric vượt ngưỡng” | Người trực không biết giá trị, cửa sổ hoặc phạm vi | Hiển thị current value, threshold, unit và time window |
| Khẳng định mọi người dùng bị ảnh hưởng từ một synthetic check | Phóng đại phạm vi sự cố | Nêu vị trí check và xác minh bằng SLI phân đoạn |
| Đưa CPU cao thành kết luận gián đoạn dịch vụ | Metric hạ tầng chưa chứng minh tác động người dùng | Nêu rủi ro và kiểm tra SLI/latency/error |
| Liệt kê nhiều nguyên nhân không có căn cứ | Tạo nhiễu và làm chậm bước đầu tiên | Chỉ nêu giả thuyết có bằng chứng hỗ trợ, hoặc không nêu giả thuyết |
| Không có hành động đầu tiên | Người nhận phải tự tìm cách bắt đầu | Gắn runbook và một bước xác minh rõ |
| Dùng thời điểm không có múi giờ | Khó đối chiếu log và timeline giữa hệ thống | Dùng UTC hoặc nêu rõ timezone |
| Gộp alert thành một thông báo rồi kết luận chung nguyên nhân | Grouping chỉ là cách trình bày, không chứng minh quan hệ nhân quả | Giữ ngữ cảnh theo từng alert và xác minh quan hệ bằng telemetry |

## 14. Kiểm thử nội dung thông báo

Kiểm thử rule chỉ xác nhận điều kiện kích hoạt; cần kiểm tra cả nội dung được gửi tới người trực. Với mỗi loại alert, hãy thử:

1. Giá trị đúng ngưỡng, vượt ngưỡng và thay đổi khi alert vẫn firing.
2. Labels có đủ service, environment, team, severity và phạm vi cần thiết không.
3. Annotation có hiển thị đúng `$value`, đơn vị, cửa sổ và timestamp không.
4. Summary không khẳng định nguyên nhân khi chỉ có triệu chứng.
5. Hypothesis, nếu có, được ghi rõ là chưa xác nhận và có bước kiểm tra.
6. Tác động không vượt quá phạm vi của SLI hoặc phép kiểm tra.
7. Dashboard và runbook mở được, đúng service và đúng môi trường.
8. Notification group có nhiều alert vẫn hiển thị dữ kiện của từng alert chính xác.
9. Template không đưa token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào kênh thông báo.
10. Người trực có thể xác định bước đầu tiên mà không cần hỏi lại tác giả rule.

Có thể dùng dữ liệu thử nghiệm hoặc test rule để kích hoạt các giá trị đại diện. Sau đó kiểm tra bản notification thực tế trong kênh thử nghiệm, email hoặc giao diện Alertmanager. Không chỉ xem YAML template; cần xem nội dung cuối cùng sau khi hệ thống render.

## 15. Checklist trước khi phát hành thông báo

- [ ] Summary mô tả triệu chứng quan sát được, không khẳng định nguyên nhân chưa xác minh.
- [ ] Giá trị, đơn vị, ngưỡng, cửa sổ và thời điểm có thể kiểm chứng.
- [ ] Service, environment, region/operation và phạm vi được nêu rõ.
- [ ] Tác động được diễn đạt đúng mức bằng chứng.
- [ ] Giả thuyết được đánh dấu rõ, có bằng chứng hỗ trợ và bước xác minh.
- [ ] Nếu chưa biết nguyên nhân, thông báo nói rõ chưa xác định và chỉ dẫn bước điều tra đầu tiên.
- [ ] Có owner, route, dashboard và runbook phù hợp.
- [ ] Thông báo nhóm không làm lẫn dữ kiện giữa nhiều alert.
- [ ] Template được kiểm thử với giá trị thực tế và không lộ dữ liệu nhạy cảm.
- [ ] Người trực có thể bắt đầu xử lý từ thông tin trong thông báo.

## Kết luận

Thông báo cảnh báo cần phân biệt điều telemetry đã chứng minh với điều đội vận hành đang suy đoán. Dữ kiện phải có giá trị, đơn vị, phạm vi, cửa sổ, thời điểm và nguồn kiểm chứng. Diễn giải tác động phải nằm trong phạm vi SLI hoặc phép kiểm tra. Giả thuyết nguyên nhân cần được đánh dấu là chưa xác nhận, kèm bằng chứng và bước kiểm tra. Khi nội dung trung thực, có ngữ cảnh và chỉ rõ hành động đầu tiên, cảnh báo giúp người trực điều tra nhanh mà không bị dẫn dắt bởi kết luận thiếu căn cứ.
