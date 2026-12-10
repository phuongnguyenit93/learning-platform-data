# Phân loại tác động khi mất dịch vụ, chậm xử lý hoặc sai dữ liệu

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (*reliability testing*), một hệ thống có thể vẫn trả về HTTP 200 nhưng đã không còn đáng tin cậy: yêu cầu xử lý quá chậm, trạng thái dữ liệu không đúng, hoặc các dịch vụ phụ thuộc đã lỗi một phần. Vì vậy, đánh giá độ tin cậy không thể chỉ dựa vào việc tiến trình còn chạy hay máy chủ còn phản hồi.

Sau bài học, bạn có thể:

- Phân biệt tác động do mất khả năng phục vụ, suy giảm tốc độ xử lý và sai lệch dữ liệu.
- Đánh giá phạm vi, thời lượng, mức độ nghiêm trọng và khả năng khôi phục của một lỗi.
- Liên kết từng loại tác động với SLI/SLO và bằng chứng kiểm thử phù hợp.
- Xây dựng kịch bản cho lỗi phụ thuộc, quá tải, chạy dài hạn, failover và phục hồi dữ liệu.
- Xác minh thời gian khôi phục (RTO) và điểm khôi phục dữ liệu (RPO) bằng kết quả đo được.

## 1. Vì sao phải phân loại tác động?

Một lỗi kỹ thuật chỉ có ý nghĩa vận hành khi ta hiểu nó ảnh hưởng thế nào đến người dùng, dữ liệu và các luồng nghiệp vụ. Cùng một nguyên nhân, chẳng hạn cơ sở dữ liệu phản hồi chậm, có thể tạo ra nhiều hậu quả:

1. API hết thời gian chờ và người dùng không thể hoàn thành thao tác.
2. Hàng đợi yêu cầu tăng lên, thời gian xử lý kéo dài và các thao tác tiếp theo bị trì hoãn.
3. Ứng dụng thử lại yêu cầu nhưng không kiểm soát tính lặp, khiến một thao tác được ghi nhận nhiều lần.
4. Dữ liệu được ghi ở một dịch vụ nhưng chưa được truyền sang dịch vụ khác, làm các màn hình hiển thị trạng thái không nhất quán.

Nếu chỉ ghi nhận “dịch vụ bị chậm”, nhóm kiểm thử sẽ bỏ sót rủi ro trùng dữ liệu hoặc sai trạng thái. Nếu chỉ đo tỷ lệ phản hồi thành công, hệ thống có thể đạt chỉ số khả dụng trong khi vẫn trả về kết quả sai. Phân loại tác động giúp chọn đúng chỉ số, cách gây lỗi, tiêu chí dừng và bằng chứng cần thu thập.

## 2. Ba nhóm tác động chính

### 2.1. Mất khả năng phục vụ

Mất khả năng phục vụ (*availability failure*) xảy ra khi người dùng hoặc hệ thống gọi không thể hoàn thành chức năng cần thiết trong điều kiện đã cam kết. Biểu hiện thường gặp:

- Kết nối bị từ chối, DNS không phân giải được hoặc cổng dịch vụ không phản hồi.
- API trả về lỗi 5xx liên tục, đóng kết nối hoặc hết thời gian chờ.
- Một thành phần thiết yếu như xác thực, cơ sở dữ liệu hay dịch vụ thanh toán không thể truy cập.
- Chỉ một vùng, một nhóm người dùng hoặc một chức năng bị gián đoạn, trong khi phần còn lại vẫn hoạt động.

Không phải mọi phản hồi HTTP 200 đều có nghĩa là dịch vụ sẵn sàng. Ví dụ, một endpoint trả về trang thông báo bảo trì với mã 200 nhưng không thực hiện được thao tác nghiệp vụ thì chức năng đó vẫn không khả dụng theo góc nhìn người dùng.

Khi đánh giá, cần ghi rõ chức năng nào không dùng được, nhóm người dùng nào bị ảnh hưởng, tỷ lệ yêu cầu thất bại, thời gian gián đoạn và liệu có đường xử lý thay thế hay không.

### 2.2. Suy giảm hiệu năng hoặc chậm xử lý

Suy giảm hiệu năng (*performance degradation*) xảy ra khi hệ thống vẫn xử lý được yêu cầu nhưng thời gian phản hồi, thông lượng hoặc độ trễ hoàn tất công việc vượt mức chấp nhận.

Các biểu hiện gồm:

- Độ trễ p95 hoặc p99 tăng mạnh dù độ trễ trung bình vẫn có vẻ bình thường.
- Thông lượng giảm, hàng đợi tăng hoặc số tác vụ đang xử lý không ngừng tích lũy.
- Một số yêu cầu bị timeout ở phía người gọi nhưng vẫn tiếp tục chạy ở phía máy chủ.
- Retry, timeout và kết nối chờ làm tăng tải, tạo vòng lặp khuếch đại quá tải.
- Tác vụ nền hoàn tất muộn, khiến dữ liệu hoặc thông báo đến sau thời điểm nghiệp vụ cần.

Độ trễ trung bình có thể che giấu một nhóm nhỏ yêu cầu rất chậm. Vì vậy, nên đo phân vị (chẳng hạn p50, p95, p99), thông lượng, độ dài hàng đợi và thời gian hoàn tất đầu-cuối. Với tác vụ bất đồng bộ, cần đo cả thời gian chờ trong hàng đợi lẫn thời gian thực thi.

### 2.3. Sai dữ liệu hoặc vi phạm tính nhất quán

Lỗi tính đúng đắn dữ liệu (*data correctness/integrity failure*) xảy ra khi hệ thống lưu, đọc, truyền hoặc tổng hợp dữ liệu không phản ánh đúng thao tác đã được chấp nhận.

Ví dụ:

- Mất bản ghi sau khi API đã xác nhận thành công.
- Một yêu cầu được xử lý hai lần và tạo hai giao dịch hoặc hai đơn hàng.
- Cập nhật mới bị ghi đè bởi một bản cập nhật cũ đến muộn.
- Dữ liệu ở dịch vụ chính đã đổi nhưng bản sao, chỉ mục tìm kiếm hoặc báo cáo vẫn giữ trạng thái cũ quá lâu.
- Sự kiện bị mất, phát lại sai thứ tự hoặc xử lý lặp mà không có cơ chế chống trùng.
- Sau failover, một số giao dịch đã xác nhận biến mất hoặc trạng thái giữa các thành phần không thể đối soát.

Lỗi dữ liệu có thể không làm dịch vụ ngừng hoạt động. Hệ thống vẫn trả lời nhanh và đúng mã trạng thái nhưng kết quả nghiệp vụ sai. Do đó, kiểm thử cần xác minh hậu điều kiện, tính duy nhất, tính toàn vẹn tham chiếu, thứ tự cập nhật và khả năng đối soát dữ liệu sau phục hồi.

### 2.4. Lỗi một phần và lỗi dây chuyền

Trong hệ thống phân tán, lỗi thường không xuất hiện đồng loạt. Một dịch vụ phụ thuộc có thể chỉ lỗi ở một vùng, một nhóm kết nối hoặc một tỷ lệ yêu cầu. Đây là *partial failure*. Nếu dịch vụ gọi tiếp tục retry không giới hạn, giữ kết nối quá lâu hoặc không giới hạn hàng đợi, lỗi cục bộ có thể lan thành lỗi dây chuyền (*cascading failure*).

Khi phân loại, cần mô tả riêng:

- Thành phần khởi phát lỗi và các thành phần chịu ảnh hưởng.
- Tỷ lệ yêu cầu bị tác động và phần chức năng còn hoạt động.
- Cơ chế cô lập lỗi: timeout, circuit breaker, bulkhead, giới hạn retry hoặc hàng đợi có giới hạn.
- Tác động còn lại sau khi phụ thuộc hồi phục, chẳng hạn backlog, dữ liệu chưa đồng bộ hoặc yêu cầu cần xử lý lại.

## 3. Đánh giá mức độ tác động và rủi ro

Không nên gán mức độ nghiêm trọng chỉ dựa trên tên lỗi hoặc số lượng máy chủ gặp sự cố. Hãy đánh giá ít nhất các chiều sau:

| Chiều đánh giá | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Phạm vi | Bao nhiêu người dùng, tenant, vùng hoặc chức năng bị ảnh hưởng? | Tỷ lệ yêu cầu lỗi theo vùng và theo chức năng |
| Mức độ nghiệp vụ | Người dùng có thể tiếp tục quy trình quan trọng không? | Tỷ lệ giao dịch không hoàn tất, bước nghiệp vụ bị chặn |
| Thời lượng | Lỗi kéo dài bao lâu và có tái diễn không? | Thời điểm bắt đầu, thời điểm phục hồi, số lần tái phát |
| Hiệu năng | Yêu cầu chậm đến mức nào, backlog tăng ra sao? | p95/p99, throughput, queue depth, timeout rate |
| Tính đúng đắn dữ liệu | Có mất, trùng, sai thứ tự hoặc sai trạng thái không? | Đối soát trước/sau, bản ghi thiếu hoặc trùng, checksum |
| Khả năng phát hiện | Hệ thống cảnh báo có nhận ra lỗi kịp thời không? | Thời gian phát hiện, cảnh báo bị bỏ lỡ, log và trace |
| Khả năng phục hồi | Có thể tự hồi phục, chuyển vùng hoặc khôi phục dữ liệu không? | RTO, RPO, thời gian drain backlog, kết quả kiểm tra nhất quán |

### 3.1. Phân cấp mức độ nghiêm trọng

Có thể dùng thang mức độ dưới đây làm ví dụ ban đầu. Mỗi tổ chức cần điều chỉnh định nghĩa, ngưỡng và quy trình ứng phó theo mức độ quan trọng của dịch vụ.

| Mức | Đặc điểm tác động | Ví dụ |
|---|---|---|
| SEV1 – Nghiêm trọng | Chức năng thiết yếu ngừng trên diện rộng, có mất dữ liệu hoặc sai dữ liệu nghiêm trọng, không có phương án thay thế an toàn. | Không thể ghi nhận giao dịch; dữ liệu đã xác nhận bị mất sau chuyển vùng. |
| SEV2 – Cao | Một chức năng quan trọng hoặc một nhóm lớn người dùng bị ảnh hưởng; hiệu năng hoặc tính nhất quán không đạt cam kết; cần can thiệp để phục hồi. | Tỷ lệ timeout tăng cao; trạng thái giao dịch giữa hai dịch vụ lệch kéo dài. |
| SEV3 – Trung bình | Ảnh hưởng giới hạn, có cách xử lý thay thế; hệ thống vẫn duy trì phần lớn chức năng. | Một vùng đọc chậm, người dùng có thể chuyển sang vùng khác. |
| SEV4 – Thấp | Tác động nhỏ, ngắn hạn hoặc chủ yếu ảnh hưởng tác vụ không trọng yếu. | Báo cáo nền cập nhật trễ nhưng không ảnh hưởng giao dịch trực tiếp. |

Khi gán mức, hãy nêu rõ dữ kiện hỗ trợ và mức độ chắc chắn. Không hạ mức chỉ vì chưa có khiếu nại nếu telemetry cho thấy lỗi đang xảy ra. Ngược lại, không nâng mức chỉ vì một chỉ số kỹ thuật tăng nếu chưa xác định được tác động thực tế.

### 3.2. Đánh giá rủi ro trước khi kiểm thử

Rủi ro có thể được ước lượng bằng khả năng xảy ra và mức độ hậu quả. Một thang điểm đơn giản là:

\[
\text{Risk Score} = \text{Likelihood} \times \text{Impact}
\]

Trong đó mỗi thành phần có thể chấm từ 1 đến 5 theo quy ước của nhóm. Điểm số chỉ hỗ trợ sắp xếp ưu tiên; cần ghi kèm giả định, phạm vi và lý do chấm điểm. Với lỗi dữ liệu, phải xem xét khả năng phát hiện và khả năng khôi phục riêng, vì hậu quả có thể xuất hiện muộn và khó đảo ngược.

Ví dụ: mất kết nối đến dịch vụ tra cứu có thể có khả năng xảy ra trung bình và tác động thấp nếu có cache hợp lệ. Mất kết nối đến nơi ghi nhận giao dịch có thể có tác động cao hơn nhiều. Cùng một lỗi mạng nhưng rủi ro phụ thuộc vào vai trò của dịch vụ, chính sách retry, tính idempotent và khả năng đối soát.

## 4. Chuyển tác động thành SLI và SLO

*Service Level Indicator (SLI)* là chỉ số đo trải nghiệm hoặc kết quả của dịch vụ. *Service Level Objective (SLO)* là mục tiêu đặt ra cho chỉ số đó trong một cửa sổ thời gian xác định. Cần chọn SLI phù hợp với cả ba nhóm tác động.

| Nhóm tác động | SLI nên theo dõi | Ví dụ mục tiêu minh họa |
|---|---|---|
| Khả dụng | Tỷ lệ yêu cầu nghiệp vụ hợp lệ hoàn tất thành công | Ít nhất 99,9% trong cửa sổ 30 ngày |
| Độ trễ | Phân vị độ trễ đầu-cuối của yêu cầu quan trọng | p95 không vượt 500 ms trong điều kiện tải đã xác định |
| Thông lượng | Số yêu cầu hoặc tác vụ hoàn tất mỗi giây/phút | Duy trì mức tải dự kiến mà không tích lũy backlog |
| Tính đúng đắn | Tỷ lệ thao tác có kết quả đúng và không trùng | Không có giao dịch bị mất hoặc ghi nhận trùng trong tập kiểm thử |
| Tính nhất quán | Thời gian hội tụ giữa các bản sao hoặc dịch vụ | Dữ liệu hội tụ trong giới hạn đã thỏa thuận |
| Khả năng phục hồi | Thời gian khôi phục chức năng và lượng dữ liệu có thể mất | RTO và RPO nằm trong mục tiêu đã phê duyệt |

Các con số trong bảng chỉ là ví dụ. Mục tiêu thực tế phải xuất phát từ yêu cầu nghiệp vụ, đặc tính tải, kiến trúc và cam kết dịch vụ. Không dùng một SLI duy nhất để đại diện cho toàn bộ độ tin cậy. Đặc biệt, SLI khả dụng cần định nghĩa “thành công” theo kết quả nghiệp vụ; phản hồi nhanh nhưng sai dữ liệu không nên được tính là thành công.

Một mô tả mục tiêu kiểm thử có thể được ghi như sau:

```yaml
service: order-api
window: 30d
slos:
  availability:
    indicator: successful_valid_business_requests / eligible_requests
    target: 99.9%
  latency:
    indicator: end_to_end_request_latency
    percentile: p95
    target: <= 500ms
  correctness:
    indicator: lost_or_duplicate_committed_operations
    target: 0
recovery:
  rto: 15m
  rpo: 1m
```

Đây là cấu hình minh họa, không phải mặc định cho mọi hệ thống. Trước khi dùng, cần thống nhất cách loại trừ yêu cầu không hợp lệ, cách tính mẫu số, cửa sổ đo, nguồn dữ liệu và điều kiện xác nhận một thao tác đã commit.

## 5. Thiết kế kiểm thử để làm lộ tác động

Mỗi kịch bản nên bắt đầu từ một giả thuyết rủi ro và kết thúc bằng bằng chứng có thể kiểm tra. Một kịch bản tối thiểu cần có: trạng thái ban đầu, tải nền, lỗi được đưa vào, thời lượng, phạm vi tác động, chỉ số quan sát, điều kiện dừng và tiêu chí phục hồi.

### 5.1. Kiểm thử lỗi phụ thuộc

Mục đích là xác minh hành vi khi một dịch vụ bên ngoài hoặc thành phần nội bộ bị chậm, mất kết nối hoặc trả lỗi.

Các biến thể có thể kiểm thử:

- Phụ thuộc từ chối kết nối hoặc trả lỗi có kiểm soát.
- Phụ thuộc phản hồi chậm hơn timeout của bên gọi.
- Kết nối chập chờn, chỉ một tỷ lệ yêu cầu thất bại.
- Một vùng hoặc một replica không truy cập được.
- Phụ thuộc hồi phục nhưng còn backlog hoặc kết quả xử lý dở dang.

Tiêu chí đạt gồm: timeout có giới hạn, retry có backoff và giới hạn số lần, circuit breaker hoạt động đúng, tài nguyên không bị giữ vô hạn, lỗi được báo rõ, và dữ liệu không bị ghi lặp hoặc mất. Sau khi phụ thuộc trở lại, cần kiểm tra backlog được xử lý hết và trạng thái nghiệp vụ được đối soát.

### 5.2. Kiểm thử quá tải

Tăng tải theo từng bước để xác định điểm hệ thống bắt đầu suy giảm và cách hệ thống bảo vệ các chức năng quan trọng. Theo dõi đồng thời:

- Tỷ lệ thành công, timeout và lỗi theo loại yêu cầu.
- p50, p95, p99 và thời gian xử lý đầu-cuối.
- CPU, bộ nhớ, kết nối, thread/worker pool và I/O.
- Độ dài hàng đợi, tuổi của tác vụ cũ nhất và tốc độ tiêu thụ backlog.
- Tỷ lệ retry, số yêu cầu bị từ chối có chủ đích và khả năng phục hồi sau khi giảm tải.

Hệ thống đạt yêu cầu khi có hành vi suy giảm có kiểm soát: giới hạn tải, từ chối sớm hoặc ưu tiên chức năng quan trọng; không tạo lỗi dây chuyền; không làm hỏng dữ liệu; và trở lại trạng thái ổn định sau khi tải giảm. Chỉ quan sát CPU thấp không đủ để kết luận hệ thống còn dư năng lực, vì điểm nghẽn có thể nằm ở kết nối, khóa, dịch vụ phụ thuộc hoặc hàng đợi.

### 5.3. Kiểm thử chạy dài hạn (soak test)

Soak test duy trì tải đại diện trong thời gian dài để phát hiện lỗi tích lũy mà bài kiểm thử ngắn khó bộc lộ, chẳng hạn rò rỉ bộ nhớ, cạn kết nối, tăng kích thước hàng đợi, suy giảm hiệu năng hoặc tác vụ định kỳ bị chồng lấn.

Kịch bản cần xác định tải ổn định, thời lượng, nhịp tác vụ nền, chu kỳ tăng/giảm tải và ngưỡng dừng an toàn. Ghi lại xu hướng tài nguyên và độ trễ theo thời gian, thay vì chỉ lưu giá trị trung bình toàn bài. Sau khi kết thúc, kiểm tra số tác vụ đã nhận so với số tác vụ hoàn tất, số bản ghi tạo ra, lỗi trùng/mất và trạng thái hàng đợi.

### 5.4. Fault injection và failover

Fault injection đưa một lỗi có chủ đích vào môi trường kiểm thử được kiểm soát để quan sát khả năng phát hiện, cô lập và phục hồi. Có thể mô phỏng mất kết nối mạng, dừng một replica, tăng độ trễ, làm gián đoạn một phụ thuộc hoặc khiến một vùng không sẵn sàng.

Failover kiểm tra việc chuyển tải sang thành phần dự phòng. Cần xác minh:

1. Hệ thống phát hiện lỗi trong thời gian dự kiến.
2. Thành phần dự phòng nhận tải và chức năng quan trọng tiếp tục hoạt động.
3. Không có hai bên cùng nhận quyền ghi trái phép (*split brain*).
4. Giao dịch đang xử lý có kết quả xác định: hoàn tất, được thử lại an toàn hoặc được đưa vào quy trình đối soát.
5. Khi thành phần cũ quay lại, việc đồng bộ và chuyển tải trở lại không làm mất hoặc nhân đôi dữ liệu.

Không chỉ đo thời gian chuyển vùng. Cần chạy truy vấn kiểm tra dữ liệu trước, trong và sau failover, đồng thời đối chiếu số lượng giao dịch đã xác nhận với dữ liệu thực tế.

## 6. Xác minh RTO, RPO và bằng chứng phục hồi

Hai mục tiêu phục hồi trả lời hai câu hỏi khác nhau:

- **RTO (Recovery Time Objective):** thời gian gián đoạn tối đa mà nghiệp vụ chấp nhận trước khi dịch vụ phải được khôi phục.
- **RPO (Recovery Point Objective):** khoảng thời gian dữ liệu tối đa có thể bị mất, tính theo thời điểm dữ liệu có thể khôi phục được.

Ví dụ, RTO 15 phút nghĩa là chức năng phải được phục hồi trong vòng 15 phút theo điểm bắt đầu đo đã thống nhất. RPO 1 phút nghĩa là điểm dữ liệu khôi phục không được lùi xa hơn 1 phút so với mốc sự cố theo cách đo đã quy định. Hai mục tiêu này cần được xác định theo yêu cầu nghiệp vụ; không suy ra từ tốc độ sao lưu hoặc cấu hình hạ tầng.

Để xác minh, ghi lại ít nhất:

| Bằng chứng | Cách xác minh |
|---|---|
| Mốc bắt đầu sự cố | Timestamp của hành động gây lỗi và thời điểm hệ thống bắt đầu không đáp ứng chức năng |
| Mốc phục hồi | Thời điểm giao dịch kiểm tra đầu-cuối thành công ổn định, không chỉ là lúc tiến trình khởi động |
| RTO thực tế | Thời gian từ mốc bắt đầu đã thống nhất đến mốc phục hồi đã thống nhất |
| Điểm dữ liệu phục hồi | Timestamp hoặc sequence cuối cùng được khôi phục đầy đủ và hợp lệ |
| RPO thực tế | Khoảng cách từ mốc dữ liệu tham chiếu đến điểm dữ liệu phục hồi |
| Tính toàn vẹn | Đối soát số lượng, khóa duy nhất, quan hệ tham chiếu, tổng kiểm tra hoặc nhật ký giao dịch |
| Ổn định sau phục hồi | Theo dõi lỗi, độ trễ, backlog và tính nhất quán trong một khoảng ổn định đã định trước |

Không kết luận phục hồi thành công chỉ vì health check trả về xanh. Một dịch vụ có thể đã nhận request nhưng vẫn chưa xử lý hết backlog, chưa đồng bộ replica hoặc còn dữ liệu sai. Bằng chứng phục hồi cần bao gồm giao dịch nghiệp vụ đầu-cuối và kiểm tra dữ liệu.

## 7. Ví dụ tổng hợp: dịch vụ ghi nhận đơn hàng

Giả sử một hệ thống có API nhận đơn hàng, cơ sở dữ liệu chính và một hàng đợi gửi sự kiện sang dịch vụ kho. Khi kiểm thử, nhóm có thể gặp các tình huống sau:

| Tình huống | Tác động cần phân loại | Chỉ số và bằng chứng | Tiêu chí kiểm thử |
|---|---|---|---|
| Cơ sở dữ liệu mất kết nối | Mất khả năng ghi đơn; có thể ảnh hưởng toàn bộ luồng đặt hàng | Tỷ lệ ghi thành công, thời gian gián đoạn, lỗi kết nối | Không xác nhận thành công giả; phục hồi trong RTO |
| Cơ sở dữ liệu phản hồi chậm | Độ trễ tăng, timeout và backlog; retry có thể khuếch đại tải | p95/p99, timeout, pool kết nối, queue depth | Tải được giới hạn; không có vòng retry vô hạn; backlog được xử lý sau phục hồi |
| Client gửi lại yêu cầu sau timeout | Nguy cơ tạo đơn trùng | Số lần xử lý theo idempotency key, số đơn duy nhất | Một thao tác nghiệp vụ chỉ tạo một đơn dù request được gửi lại |
| Hàng đợi bị gián đoạn | Dịch vụ nhận đơn vẫn hoạt động nhưng kho nhận trạng thái muộn | Tuổi sự kiện cũ nhất, số sự kiện chờ, thời gian hội tụ | Sự kiện không mất; trạng thái hội tụ trong giới hạn đã định |
| Failover sang replica | Có thể gián đoạn ngắn hoặc mất các giao dịch chưa sao chép | RTO, RPO, sequence giao dịch, đối soát dữ liệu | Không vượt RTO/RPO; không có bản ghi đã xác nhận bị mất hoặc trùng |

Ví dụ này cho thấy một sự cố có thể thuộc nhiều nhóm cùng lúc. Hãy ghi nhận tác động chính và tác động thứ cấp riêng biệt. Chẳng hạn, lỗi phụ thuộc là nguyên nhân; mất khả năng ghi đơn là tác động trực tiếp; retry gây đơn trùng là tác động dữ liệu thứ cấp.

## 8. Quy trình phân loại và lập kịch bản

Có thể áp dụng quy trình sau cho mỗi rủi ro:

1. **Xác định chức năng và cam kết:** chức năng nào quan trọng, SLI/SLO nào áp dụng, RTO/RPO nào đã được thống nhất?
2. **Mô tả chế độ lỗi:** dịch vụ ngừng, phản hồi chậm, trả kết quả sai, lỗi một phần hay lỗi dây chuyền?
3. **Xác định phạm vi:** người dùng, tenant, vùng, dữ liệu và luồng nghiệp vụ nào chịu ảnh hưởng?
4. **Ước lượng hậu quả:** thao tác bị chặn, trễ, mất, trùng hoặc không nhất quán; có cách xử lý thay thế không?
5. **Chọn phép đo:** availability, latency, throughput, correctness, consistency, backlog, RTO và RPO.
6. **Thiết kế kích thích lỗi:** lỗi phụ thuộc, quá tải, chạy dài hạn, fault injection hoặc failover; nêu rõ điều kiện dừng an toàn.
7. **Định nghĩa tiêu chí đạt:** ngưỡng đo, hành vi mong đợi, giới hạn phục hồi và cách kiểm tra dữ liệu.
8. **Thu thập bằng chứng:** log, metric, trace, timestamp, dữ liệu trước/sau, kết quả đối soát và báo cáo sự cố.
9. **Phân loại kết quả:** mức độ nghiêm trọng, rủi ro còn lại, nguyên nhân và hành động khắc phục cần thiết.

Mẫu ghi nhận ngắn:

```text
Rủi ro:
Chức năng bị ảnh hưởng:
Chế độ lỗi: availability | latency | correctness | consistency | partial failure
Phạm vi và người dùng bị ảnh hưởng:
Hậu quả nghiệp vụ:
SLI/SLO liên quan:
RTO/RPO mục tiêu:
Kịch bản gây lỗi:
Điều kiện dừng an toàn:
Tiêu chí đạt:
Bằng chứng cần lưu:
Mức độ nghiêm trọng và lý do:
Rủi ro còn lại:
```

## 9. Những sai lầm thường gặp

- **Chỉ đo uptime:** bỏ sót phản hồi chậm, dữ liệu sai hoặc tác vụ nền không hoàn tất.
- **Chỉ đo độ trễ trung bình:** che giấu nhóm yêu cầu p95/p99 rất chậm.
- **Coi HTTP 200 là thành công nghiệp vụ:** bỏ qua kết quả sai hoặc trạng thái chưa được commit.
- **Chỉ kiểm tra failover có chuyển vùng hay không:** không xác minh split brain, dữ liệu mất, giao dịch trùng và độ ổn định sau chuyển vùng.
- **Đo RTO từ thời điểm máy chủ khởi động:** bỏ qua thời gian đồng bộ, xử lý backlog và xác minh nghiệp vụ.
- **Bỏ qua trạng thái sau phục hồi:** dịch vụ có thể hoạt động trở lại nhưng dữ liệu vẫn chưa nhất quán.
- **Gây lỗi mà không có giới hạn an toàn:** có thể làm ảnh hưởng môi trường hoặc dữ liệu ngoài phạm vi kiểm thử.

## 10. Checklist hoàn thành

- [ ] Đã phân biệt rõ mất khả năng phục vụ, suy giảm hiệu năng và sai dữ liệu.
- [ ] Đã xác định phạm vi, thời lượng, hậu quả nghiệp vụ và mức độ nghiêm trọng.
- [ ] Mỗi nhóm tác động có SLI/SLO hoặc phép đo phù hợp.
- [ ] Kịch bản bao phủ lỗi phụ thuộc, quá tải hoặc chạy dài hạn khi phù hợp.
- [ ] Failover được kiểm tra cả khả năng phục vụ lẫn tính toàn vẹn dữ liệu.
- [ ] RTO/RPO được đo từ các mốc đã thống nhất và có bằng chứng.
- [ ] Sau phục hồi đã kiểm tra backlog, tính nhất quán và giao dịch đầu-cuối.
- [ ] Kết quả có log, metric, trace, timestamp và dữ liệu đối soát để người khác có thể xác minh.

Một bài kiểm thử độ tin cậy có giá trị khi chỉ ra được lỗi làm ảnh hưởng chức năng nào, mức độ ảnh hưởng ra sao, hệ thống phát hiện và phục hồi như thế nào, và dữ liệu sau phục hồi có còn đúng hay không. Phân loại tác động theo khả năng phục vụ, hiệu năng và tính đúng đắn dữ liệu là nền tảng để xây dựng những phép đo và kịch bản kiểm thử có thể chứng minh được.
