# Tỷ lệ lỗi, tần suất sự cố và thời gian không phục vụ

Một hệ thống có thể có tỷ lệ request lỗi thấp nhưng vẫn gặp những sự cố nghiêm trọng, hoặc có nhiều lỗi nhỏ nhưng thời gian không phục vụ tổng cộng rất ngắn. Ba cách nhìn **tỷ lệ lỗi**, **tần suất sự cố** và **thời gian không phục vụ** mô tả các khía cạnh khác nhau của độ tin cậy. Nếu gộp chúng thành một con số, nhóm có thể bỏ qua mức độ ảnh hưởng, thời gian phục hồi hoặc xu hướng sự cố đang tăng.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, các chỉ số này giúp xác định SLI/SLO, đánh giá tác động của lỗi dependency và quá tải, theo dõi kết quả chạy dài hạn, kiểm tra failover và xác minh phục hồi theo RTO/RPO. Bài học này trình bày cách định nghĩa, tính toán và sử dụng từng chỉ số trong kịch bản reliability test.

## 1. Ba câu hỏi đo lường khác nhau

Ba nhóm chỉ số trả lời ba câu hỏi:

- **Tỷ lệ lỗi (error rate):** Trong số thao tác hoặc request thuộc phạm vi đo, có bao nhiêu thao tác không đáp ứng hợp đồng?
- **Tần suất sự cố (incident frequency):** Trong một khoảng thời gian, có bao nhiêu sự kiện vận hành cần điều tra hoặc xử lý?
- **Thời gian không phục vụ (downtime):** Người dùng hoặc một nhóm người dùng không thể sử dụng dịch vụ trong bao lâu?

Chúng có liên hệ nhưng không thể thay thế cho nhau. Một incident có thể làm hàng nghìn request thất bại; một incident khác chỉ làm một số ít request chậm. Một dịch vụ có thể phát sinh lỗi rải rác mà không tạo incident lớn. Ngược lại, một vùng có thể mất dịch vụ hoàn toàn trong thời gian ngắn dù tỷ lệ lỗi tổng thể trong cả tháng vẫn thấp.

| Chỉ số | Đơn vị thường dùng | Cho biết | Không tự cho biết |
|---|---|---|---|
| Error rate | %, số lỗi/request, lỗi/transaction | Tỷ lệ thao tác không đạt hợp đồng | Sự cố bắt đầu khi nào, kéo dài bao lâu, có bao nhiêu incident |
| Incident frequency | Incident/ngày, tuần, tháng | Sự cố xuất hiện thường xuyên đến mức nào | Mỗi incident ảnh hưởng bao nhiêu người hoặc kéo dài bao lâu |
| Downtime | Giây, phút, giờ hoặc % thời gian | Tổng thời gian dịch vụ không đáp ứng tiêu chí | Số lần sự cố và số request bị ảnh hưởng nếu thiếu dữ liệu lưu lượng |

Để đánh giá đúng, cần đọc các chỉ số cùng phạm vi, cửa sổ thời gian và định nghĩa thành công. Không so sánh error rate theo request với downtime theo phút nếu chưa xác định cùng hành trình, tenant, vùng và tiêu chí dịch vụ.

## 2. Định nghĩa và tính tỷ lệ lỗi

Tỷ lệ lỗi thường được tính theo công thức:

\[
\text{Error rate} = \frac{\text{Số thao tác không đạt}}{\text{Tổng số thao tác hợp lệ được đo}} \times 100\%
\]

Điểm quan trọng là xác định **thao tác không đạt** và **tổng số thao tác hợp lệ**. Với API, một request có thể được coi là lỗi khi timeout, trả mã thuộc nhóm lỗi theo hợp đồng, hoặc hoàn tất nhưng kết quả nghiệp vụ sai. Với luồng thanh toán, HTTP 200 chưa đủ để tính thành công nếu đơn hàng và giao dịch không khớp. Với tác vụ bất đồng bộ, cần xác định một công việc được coi là hoàn tất khi nào và cách tính công việc hết hạn hoặc bị dead-letter.

Ví dụ: trong một cửa sổ 10 phút, hệ thống nhận 20.000 request hợp lệ; 120 request timeout, 40 request trả lỗi server và 20 request trả kết quả sai đã được xác minh. Nếu các nhóm này không chồng lặp, tổng số thao tác không đạt là 180 và error rate là 0,9%. Nếu request trả lỗi và kết quả sai có thể trùng nhau, cần khử trùng theo request ID trước khi tính; không cộng các bộ đếm riêng một cách máy móc.

Các quyết định định nghĩa cần được ghi rõ:

- **Mẫu số:** request hợp lệ, giao dịch bắt đầu, event được chấp nhận hay công việc đến hạn? Request bị từ chối do người dùng gửi dữ liệu không hợp lệ có thuộc SLI dịch vụ không?
- **Mã phản hồi:** mã 4xx do đầu vào không hợp lệ thường khác với 5xx do dịch vụ; tuy nhiên, cần theo hợp đồng thực tế thay vì mặc định loại bỏ mọi 4xx.
- **Timeout và cancellation:** request hết deadline là kết quả không đạt đối với hành trình đã cam kết, kể cả khi server không ghi exception.
- **Retry:** cần phân biệt lỗi ở lần thử đầu với kết quả cuối của hành trình. Retry thành công có thể làm tăng latency và tải dù giao dịch cuối cùng hoàn tất.
- **Partial success:** một phản hồi chỉ có một phần dữ liệu có thể là thành công cho chức năng này nhưng là lỗi cho chức năng khác. Định nghĩa theo hợp đồng người dùng.
- **Dữ liệu sai:** kết quả sai về nghiệp vụ cần được tính là failure dù giao thức trả thành công.

Nên theo dõi cả số lượng tuyệt đối và tỷ lệ. Error rate 10% trên 10 request chỉ tương ứng một lỗi, trong khi 0,1% trên 10 triệu request vẫn là 10.000 lỗi. Tỷ lệ giúp so sánh giữa các mức tải; số lượng giúp hiểu quy mô tác động.

## 3. Tần suất sự cố và cách đếm incident

Incident frequency là số incident được xác nhận trong một khoảng thời gian xác định. Trước khi đếm, nhóm phải thống nhất thế nào là một incident. Nếu một dependency mất kết nối làm năm service cùng phát cảnh báo, đó có thể là một incident gốc với nhiều biểu hiện, không nhất thiết là năm incident độc lập. Nếu cùng một nguyên nhân tái phát sau khi đã khôi phục và đóng sự cố, tổ chức có thể ghi nhận một incident mới theo quy tắc quản lý sự cố.

Một quy tắc đếm nên nêu:

1. **Điều kiện mở incident:** vi phạm SLO, hành trình quan trọng mất khả dụng, dữ liệu sai hoặc sự kiện cần can thiệp vận hành.
2. **Điều kiện gộp:** các cảnh báo có cùng nguyên nhân, cùng phạm vi và cùng khoảng thời gian có được gộp thành một incident không?
3. **Điều kiện đóng:** dịch vụ đã trở lại tiêu chí nào, dữ liệu đã được đối soát chưa, và ai xác nhận kết thúc?
4. **Quy tắc tái phát:** sự cố lặp lại sau một khoảng ổn định được tính là incident mới hay phần tiếp diễn của incident cũ?
5. **Mức độ nghiêm trọng:** phân loại theo phạm vi, thời lượng, hành trình và tác động dữ liệu để không xem mọi incident ngang nhau.

Tần suất có thể được biểu diễn bằng số incident mỗi tuần/tháng hoặc số incident trên một lượng thời gian vận hành. Khi so sánh các hệ thống có quy mô khác nhau, cần cân nhắc chuẩn hóa theo số service, số node, traffic hoặc thời gian phơi nhiễm rủi ro. Chọn mẫu số chuẩn hóa phải có ý nghĩa và giữ nhất quán qua các kỳ.

Tần suất sự cố cao có thể chỉ ra thay đổi thiếu ổn định, cấu hình yếu hoặc thiếu khả năng cô lập lỗi. Tuy nhiên, số incident tăng cũng có thể phản ánh detector tốt hơn và quy trình ghi nhận đầy đủ hơn. Vì vậy, hãy đọc tần suất cùng mức độ nghiêm trọng, error rate, downtime và chất lượng phát hiện.

## 4. Thời gian không phục vụ và availability

Downtime là khoảng thời gian dịch vụ không đáp ứng tiêu chí sử dụng đã định. Tiêu chí đó phải gắn với hành trình người dùng, phạm vi và mức chất lượng. Một API vẫn trả lời nhưng p99 vượt ngưỡng nghiêm trọng hoặc kết quả nghiệp vụ sai có thể được xem là suy giảm hoặc không khả dụng theo SLI đã thống nhất.

Với một cửa sổ đo có tổng thời gian dịch vụ được cam kết là (T), và tổng downtime là (D), availability theo thời gian có thể được tính:

\[
\text{Availability} = \frac{T-D}{T} \times 100\%
\]

Ví dụ, trong một tháng giả định 30 ngày, tổng thời gian là 43.200 phút. Nếu downtime là 30 phút thì availability theo thời gian là khoảng 99,9306%. Cần ghi rõ tháng 30 ngày chỉ là giả định tính toán; cửa sổ thực tế có thể là tháng lịch, 28/29/30/31 ngày hoặc một rolling window.

Availability theo thời gian khác với tỷ lệ request thành công. Nếu một vùng ngừng phục vụ trong 10 phút lúc traffic rất thấp, downtime theo thời gian vẫn là 10 phút nhưng số request thất bại có thể ít. Nếu một endpoint có error rate cao trong giờ cao điểm nhưng các endpoint khác vẫn khỏe, availability tổng hợp theo thời gian có thể che tác động lên hành trình đó.

Đối với dịch vụ nhiều tenant hoặc nhiều vùng, nên tính downtime theo từng phạm vi trước khi tổng hợp. Một outage chỉ ảnh hưởng một tenant không nhất thiết làm toàn dịch vụ mất khả dụng. Có thể báo cáo thêm **user-minutes impacted** hoặc số giao dịch bị ảnh hưởng để phản ánh quy mô người dùng, nhưng phải mô tả cách tính và tránh cộng trùng người dùng qua nhiều khoảng thời gian.

### Phân biệt downtime toàn phần và suy giảm

- **Outage toàn phần:** hành trình hoặc dịch vụ không thể sử dụng trong phạm vi đã xác định.
- **Partial outage:** chỉ một số endpoint, tenant, vùng hoặc loại giao dịch không sử dụng được.
- **Degraded service:** dịch vụ vẫn hoạt động nhưng độ trễ, độ mới dữ liệu hoặc chất lượng thấp hơn mục tiêu.
- **Planned maintenance:** thời gian bảo trì dự kiến. Việc có loại khỏi SLO hay không phải được định nghĩa trước trong hợp đồng đo; không được loại bỏ sau khi xảy ra chỉ để cải thiện kết quả báo cáo.

Đối với degraded service, có thể định nghĩa SLI theo request hoặc hành trình để đo số thao tác bị ảnh hưởng thay vì coi toàn bộ khoảng thời gian là downtime. Cần tránh đếm một phút là hoàn toàn không phục vụ nếu chỉ 5% request không đạt, trừ khi hợp đồng dịch vụ quy định ngưỡng theo thời gian.

## 5. Quan hệ giữa incident frequency, MTBF, MTTR và availability

Hai chỉ số vận hành thường được dùng để phân tích tần suất và thời gian phục hồi:

- **MTBF (Mean Time Between Failures):** thời gian vận hành trung bình giữa các failure đối với hệ thống có thể sửa chữa và tiếp tục vận hành. Cần quy định rõ thời điểm một failure được tính và khoảng thời gian vận hành dùng làm mẫu số.
- **MTTR (Mean Time To Repair/Restore/Recover):** thời gian trung bình để sửa chữa hoặc khôi phục. Từ viết tắt MTTR có nhiều cách mở rộng; báo cáo phải nêu rõ đang đo từ lúc failure bắt đầu, lúc phát hiện hay lúc incident được mở, và kết thúc ở lúc sửa xong hay dịch vụ trở lại tiêu chí người dùng.

Trong mô hình đơn giản với các chu kỳ hoạt động và sửa chữa ổn định, availability gần đúng có thể được ước lượng:

\[
\text{Availability} \approx \frac{\text{MTBF}}{\text{MTBF}+\text{MTTR}}
\]

Công thức này giả định MTBF và MTTR được định nghĩa nhất quán, hệ thống có chu kỳ failure/repair phù hợp và các sự kiện được mô hình hóa tương đối ổn định. Không nên dùng nó thay cho phép đo availability thực tế từ SLI khi có partial outage, nhiều vùng, suy giảm chất lượng hoặc các failure chồng lấp.

Ví dụ, nếu MTBF là 500 giờ và MTTR là 2 giờ thì availability ước lượng là (500/(500+2) \approx 99,60\%\). Nếu MTBF không đổi nhưng MTTR giảm còn 1 giờ, availability ước lượng tăng lên khoảng 99,80%. Điều này cho thấy có thể cải thiện availability bằng cách giảm cả tần suất failure lẫn thời gian phục hồi.

Để phân tích một incident, nên tách các mốc thời gian:

| Mốc | Ý nghĩa |
|---|---|
| Failure start | Tác động bắt đầu theo dữ liệu hoặc hành trình người dùng |
| Detection | Detector hoặc người vận hành nhận biết |
| Acknowledgement | Người chịu trách nhiệm xác nhận và bắt đầu xử lý |
| Mitigation | Tác động được giảm hoặc cô lập, ví dụ traffic chuyển sang vùng khác |
| Service restore | Hành trình và SLI trở lại tiêu chí chấp nhận |
| Data recovery/verification | Dữ liệu được đối soát, queue được xử lý và invariant được xác nhận |

Khoảng từ failure start đến detection là detection latency; từ detection đến mitigation phản ánh thời gian phản ứng; từ failure start đến service restore là thời gian gián đoạn theo định nghĩa đã chọn. Data recovery có thể tiếp tục sau khi dịch vụ đã hoạt động lại, nên cần ghi riêng.

## 6. Liên hệ với SLI, SLO và error budget

SLI (Service Level Indicator) là phép đo chất lượng dịch vụ; SLO (Service Level Objective) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Ba nhóm chỉ số trong bài có thể hỗ trợ các SLI khác nhau:

| SLI | Cách đo | Ví dụ mục tiêu cần thống nhất |
|---|---|---|
| Request/transaction success | Thao tác hợp lệ hoàn tất đúng / tổng thao tác hợp lệ | Tỷ lệ tối thiểu trong cửa sổ đo |
| Incident frequency | Incident theo định nghĩa severity và phạm vi | Giới hạn số incident nghiêm trọng trong kỳ |
| Time-based availability | Thời gian đáp ứng tiêu chí / tổng thời gian cam kết | Availability tối thiểu theo tháng hoặc rolling window |
| Recovery duration | Thời gian từ failure start đến service restore | Mục tiêu phục hồi cho hành trình cụ thể |

Không phải tổ chức nào cũng dùng incident frequency làm SLI/SLO chính thức. Nhiều dịch vụ dùng request-based availability hoặc latency làm SLI, còn incident frequency là chỉ số vận hành để phân tích xu hướng. Điều quan trọng là định nghĩa và mục đích phải rõ.

**Error budget** là phần sai lệch SLO còn được phép trong cửa sổ đo. Nếu SLO availability là 99,9% trong tháng 30 ngày, ngân sách downtime tương ứng khoảng 43,2 phút theo phép đo thời gian. Nếu đã tiêu thụ 35 phút, phần ngân sách còn lại là khoảng 8,2 phút. Với SLO dựa trên request, error budget được tính từ tỷ lệ request không đạt chứ không trực tiếp quy đổi thành phút downtime.

Khi error budget cạn hoặc tiêu thụ nhanh, nhóm có thể hạn chế thay đổi rủi ro, tăng cường kiểm thử, ưu tiên khắc phục nguyên nhân lặp lại và rà soát khả năng phục hồi. Không nên dùng error budget như mục tiêu để cố tình sử dụng hết phần lỗi được phép; nó là giới hạn quản trị rủi ro.

## 7. Thiết kế reliability test để đo ba nhóm chỉ số

Một bài kiểm thử cần có baseline, điều kiện gây lỗi, định nghĩa đo và tiêu chí pass/fail. Trình tự tham khảo:

1. **Chọn hành trình và phạm vi:** xác định endpoint hoặc transaction, tenant/vùng, giờ hoạt động, loại request hợp lệ và SLO tương ứng.
2. **Chốt định nghĩa:** quy định request nào là lỗi, thế nào là incident, downtime bắt đầu/kết thúc ở mốc nào và partial outage được tính ra sao.
3. **Ghi baseline:** thu error rate, incident history trong kỳ tham chiếu, availability, latency, traffic, queue và trạng thái dữ liệu.
4. **Tạo fault có kiểm soát:** làm chậm hoặc ngắt dependency, dừng một instance, tạo tải vượt năng lực, làm replica lag hoặc gây lỗi mạng trong phạm vi thử nghiệm.
5. **Đo phản ứng:** ghi lỗi lần đầu, lỗi cuối sau retry, incident được phát hiện khi nào, thời gian cô lập, thời gian failover và thời gian dịch vụ trở lại tiêu chí.
6. **Kiểm tra dữ liệu:** đối chiếu các thao tác đã ACK, event đã nhận, giao dịch và trạng thái sau phục hồi; xác minh RPO.
7. **Đánh giá tổng thể:** so sánh error rate, số incident, downtime và recovery duration với SLO, RTO/RPO và tiêu chí nghiệp vụ.

Ví dụ, khi dừng một node trong cụm:

- Error rate theo request cho thấy bao nhiêu thao tác thất bại trong lúc chuyển traffic.
- Incident frequency ghi nhận đây là một incident trong kỳ thử nghiệm theo quy tắc đếm đã thống nhất.
- Downtime đo thời gian hành trình không đáp ứng SLI, từ khi bắt đầu tác động đến khi đạt lại ngưỡng.
- RTO đánh giá thời gian khôi phục dịch vụ theo mục tiêu; RPO đánh giá dữ liệu được phép mất và điểm dữ liệu phục hồi.
- Đối soát dữ liệu xác minh không mất ghi đã xác nhận, không tạo giao dịch trùng và replica đã hội tụ.

Một kịch bản có thể được ghi như sau:

```yaml
reliability_measurement:
  journey: checkout
  scope:
    region: test-region
    tenant: test-tenant
  definitions:
    failed_operation: timeout_or_invalid_business_result
    incident_rule: one_root_cause_within_one_impact_window
    downtime_start: first_user_visible_sli_breach
    downtime_end: sustained_sli_recovery
  injected_fault:
    component: payment-dependency
    condition: controlled_unavailability
  measurements:
    - request_error_rate
    - incident_count
    - user_visible_downtime
    - detection_latency
    - mitigation_time
    - service_restore_time
    - data_reconciliation_result
  recovery_targets:
    rto: approved_target
    rpo: approved_target
```

Các giá trị như cửa sổ ổn định, ngưỡng SLI, RTO và RPO phải được chủ dịch vụ phê duyệt. Không lấy ví dụ trong tài liệu làm mặc định cho hệ thống thật.

## 8. Ví dụ tính toán: cùng downtime nhưng khác kiểu sự cố

Giả sử hai dịch vụ đều có tổng downtime 40 phút trong một tháng:

- **Dịch vụ A:** gặp 4 incident, mỗi incident kéo dài 10 phút.
- **Dịch vụ B:** gặp 1 incident kéo dài 40 phút.

Nếu chỉ nhìn availability theo thời gian trong tháng 30 ngày, cả hai đều có downtime 40 phút và availability xấp xỉ 99,9074%. Nhưng tần suất và hình thái rủi ro khác nhau. Dịch vụ A có thể có một lỗi lặp lại thường xuyên, gây gián đoạn ngắn và nhiều lần; dịch vụ B có thể có một sự cố nghiêm trọng kéo dài. Cách khắc phục cũng khác: A cần tìm nguyên nhân tái phát và cải thiện phát hiện/mitigation nhanh; B cần xem xét dự phòng, phạm vi ảnh hưởng và năng lực khôi phục.

Error rate cũng có thể khác nhau nếu thời điểm sự cố có lưu lượng khác nhau. Nếu một incident 10 phút xảy ra trong giờ cao điểm, số request thất bại có thể lớn hơn một incident 40 phút vào giờ ít traffic. Do đó cần giữ cả số phút downtime, số incident, số thao tác lỗi và số người dùng/giao dịch bị ảnh hưởng.

## 9. Phân biệt downtime với RTO và RPO

Downtime đo khoảng thời gian dịch vụ không đáp ứng tiêu chí đã định. RTO là mục tiêu thời gian phục hồi; RPO là giới hạn mất dữ liệu có thể chấp nhận. Ba khái niệm có liên quan nhưng không đồng nghĩa.

- Một dịch vụ có thể trở lại phục vụ sau 8 phút (downtime quan sát được) nhưng vẫn cần thêm 20 phút để xử lý queue và đối soát dữ liệu. Theo tiêu chí hành trình, service restore đã xảy ra; data recovery chưa hoàn tất.
- RTO phải xác định mức dịch vụ nào được xem là phục hồi. Nếu chỉ node đã khởi động mà p99 vẫn vượt SLO, không nên tuyên bố đã đạt RTO.
- RPO được xác minh bằng dữ liệu nhất quán cuối cùng sau khôi phục so với các thao tác đã xác nhận trước sự cố. Availability cao không chứng minh không mất dữ liệu.

Vì vậy, báo cáo reliability test nên nêu riêng thời gian gián đoạn, thời gian phục hồi dịch vụ, thời gian phục hồi dữ liệu và kết quả kiểm tra RPO.

## 10. Những sai lầm thường gặp khi đọc chỉ số

- **Chỉ báo cáo error rate.** Không biết lỗi tập trung trong một incident hay rải rác qua nhiều sự kiện.
- **Chỉ báo cáo số incident.** Không biết incident kéo dài bao lâu, ảnh hưởng bao nhiêu request và có severity nào.
- **Chỉ báo cáo downtime tổng.** Hai hệ thống có downtime bằng nhau có thể có tần suất và mức độ ảnh hưởng rất khác nhau.
- **Không định nghĩa mốc bắt đầu/kết thúc.** Các nhóm có thể tính downtime và MTTR khác nhau cho cùng một sự cố.
- **Đếm nhiều alert thành nhiều incident.** Cần nhóm theo nguyên nhân gốc và cửa sổ ảnh hưởng đã thống nhất.
- **Gộp partial outage với outage toàn phần.** Cần phân nhóm theo hành trình, tenant, vùng và endpoint trước khi tổng hợp.
- **Dùng MTTR mà không nói rõ chữ R.** Phải nêu repair, restore hay recovery và mốc thời gian đo.
- **Coi service restore là data recovery.** Phải đối soát ghi đã xác nhận, queue, replica và invariant sau failover.
- **Loại planned maintenance sau khi đã xảy ra.** Quy tắc loại trừ phải được công bố trước cửa sổ SLO.

Một báo cáo tốt đặt error rate, incident frequency và downtime cạnh nhau, đồng thời nêu phạm vi, cửa sổ đo, severity, lưu lượng, mốc thời gian và bằng chứng dữ liệu. Kết hợp các chỉ số này với SLI/SLO, fault injection, soak test, failover và xác minh RTO/RPO giúp nhóm hiểu cả tần suất xảy ra lỗi lẫn mức độ người dùng phải chịu ảnh hưởng, từ đó ưu tiên cải thiện đúng nguyên nhân.
