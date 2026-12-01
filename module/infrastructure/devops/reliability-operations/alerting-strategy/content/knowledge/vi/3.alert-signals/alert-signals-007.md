# Kết hợp tín hiệu kỹ thuật với chỉ số nghiệp vụ

Một dịch vụ có thể trông khỏe mạnh trên dashboard hạ tầng trong khi người dùng vẫn gặp lỗi. CPU, bộ nhớ và số lượng pod đều nằm trong giới hạn, nhưng khách hàng không thanh toán được vì cổng thanh toán từ chối giao dịch. Chiều ngược lại cũng có thể xảy ra: CPU tăng cao trong vài phút nhưng tỷ lệ hoàn tất đơn hàng vẫn ổn định và hệ thống còn đủ khả năng phục vụ.

Thiết kế cảnh báo vận hành có thể hành động cần nhìn cả hai phía: **tín hiệu kỹ thuật** cho biết hệ thống đang hoạt động như thế nào, còn **chỉ số nghiệp vụ** cho biết hoạt động quan trọng đối với người dùng và tổ chức có đạt kết quả mong muốn hay không. Kết hợp đúng cách giúp đội trực nhận ra tác động sớm, định tuyến đúng người và điều tra nhanh hơn. Kết hợp sai cách có thể tạo cảnh báo trùng lặp, bỏ sót sự cố hoặc khiến một biến động kinh doanh bình thường bị hiểu nhầm là lỗi hệ thống.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tín hiệu sức khỏe kỹ thuật, chỉ số trải nghiệm người dùng và chỉ số kết quả nghiệp vụ.
- Chọn chỉ số nghiệp vụ có định nghĩa, mẫu số, phạm vi và chủ sở hữu rõ ràng để dùng trong cảnh báo.
- Kết hợp tín hiệu kỹ thuật và nghiệp vụ theo các mẫu phù hợp mà không che khuất tác động thực tế.
- Đặt ngưỡng có xét tới tỷ lệ, số lượng mẫu, thời gian duy trì và đường cơ sở.
- Thiết kế nội dung, định tuyến, runbook và phép thử cho một cảnh báo phản ánh tác động tới người dùng.

## 1. Ba lớp tín hiệu cần quan sát

Không phải mọi metric đều trả lời cùng một câu hỏi. Khi xây dựng chiến lược cảnh báo, hãy phân biệt ba lớp tín hiệu sau.

| Lớp tín hiệu | Câu hỏi trả lời | Ví dụ | Giá trị khi xử lý sự cố |
|---|---|---|---|
| Sức khỏe kỹ thuật | Thành phần có hoạt động đúng và còn đủ tài nguyên không? | CPU, bộ nhớ, độ bão hòa connection pool, queue depth, HTTP 5xx, p95 latency | Phát hiện nguyên nhân tiềm tàng, nút thắt và rủi ro hạ tầng |
| Trải nghiệm người dùng | Người dùng có hoàn thành tác vụ với chất lượng mong muốn không? | Tỷ lệ đăng nhập thành công, tỷ lệ thanh toán thành công, thời gian hoàn tất checkout | Đo triệu chứng gần với điều người dùng thực sự cảm nhận |
| Kết quả nghiệp vụ | Hoạt động tạo ra kết quả mà tổ chức cần không? | Số đơn hàng hoàn tất, giá trị giao dịch, tỷ lệ chuyển đổi, số lượt đặt lịch thành công | Ước lượng quy mô và mức độ ảnh hưởng của vấn đề |

Ba lớp có liên hệ nhưng không thể thay thế lẫn nhau. CPU cao không đồng nghĩa doanh thu đang giảm. Doanh thu giảm cũng không tự chứng minh hệ thống bị lỗi. Một chỉ số trải nghiệm như tỷ lệ thanh toán thành công thường là cầu nối hữu ích: nó liên quan trực tiếp đến người dùng, có thể đo gần thời gian thực và giúp diễn giải tác động nghiệp vụ.

Trong một hành trình người dùng, có thể mô tả quan hệ như sau:

```text
Tín hiệu kỹ thuật
  latency, lỗi 5xx, queue lag, connection pool
              |
              v
Khả năng phục vụ của dịch vụ
              |
              v
Trải nghiệm người dùng
  đăng nhập, tìm kiếm, checkout, thanh toán thành công
              |
              v
Kết quả nghiệp vụ
  đơn hàng hoàn tất, giao dịch, đặt lịch, doanh thu
```

Đây là một chuỗi quan hệ để đặt câu hỏi điều tra, không phải bằng chứng rằng mọi thay đổi ở lớp trên đều do lớp dưới gây ra. Ví dụ, tỷ lệ chuyển đổi giảm có thể xuất phát từ thay đổi giá, chiến dịch quảng cáo, tồn kho, hành vi mùa vụ hoặc một vấn đề của sản phẩm. Cần dùng dữ liệu và thời điểm xảy ra để kiểm chứng nguyên nhân.

## 2. Chọn chỉ số nghiệp vụ có thể dùng trong cảnh báo

Một chỉ số nghiệp vụ chỉ hữu ích cho cảnh báo khi người nhận hiểu chính xác nó đo gì và có thể hành động dựa trên nó. Trước khi chọn metric, hãy trả lời các câu hỏi sau:

1. **Sự kiện nào được tính?** Ví dụ “thanh toán thành công” là giao dịch được cổng thanh toán chấp thuận, đơn hàng được ghi nhận, hay tiền đã được đối soát? Các định nghĩa này có thể xảy ra ở những thời điểm khác nhau.
2. **Mẫu số là gì?** Tỷ lệ thành công phải chia cho đúng tập giao dịch được thử trong cùng phạm vi. Không trộn số lần retry với số đơn hàng duy nhất nếu mục tiêu là đo tỷ lệ đơn hàng thành công.
3. **Phạm vi nào được tính?** Xác định dịch vụ, thị trường, kênh, loại giao dịch và môi trường. Không trộn dữ liệu production với staging hoặc các nhóm có hành vi khác nhau.
4. **Dữ liệu đến trễ bao lâu?** Sự kiện thanh toán có thể gần thời gian thực, trong khi doanh thu đã đối soát có thể cập nhật chậm. Độ trễ quyết định metric có thích hợp cho paging hay chỉ phù hợp cho báo cáo.
5. **Ai sở hữu chỉ số và có thể hành động?** Cần xác định đội dịch vụ, đội sản phẩm, vận hành thanh toán hoặc đối tác chịu trách nhiệm khi chỉ số suy giảm.

Những chỉ số thường hữu ích gồm:

- **Tỷ lệ thành công của tác vụ:** số lần hoàn tất chia cho số lần thử hợp lệ, chẳng hạn đăng nhập hoặc thanh toán thành công trên tổng số lần thử.
- **Tỷ lệ chuyển đổi giữa các bước:** số người hoặc phiên hoàn thành bước tiếp theo chia cho số người hoặc phiên đủ điều kiện ở bước trước. Cần giữ cùng định nghĩa phiên và khoảng thời gian.
- **Tỷ lệ giao dịch bị từ chối hoặc thất bại:** cần phân biệt lỗi kỹ thuật, từ chối hợp lệ do chính sách, người dùng hủy và lỗi từ bên cung cấp.
- **Số lượng tuyệt đối bị ảnh hưởng:** số giao dịch thất bại, đơn hàng không tạo được hoặc lượt đặt lịch bị gián đoạn. Số lượng giúp hiểu quy mô khi tỷ lệ thay đổi trên mẫu nhỏ.
- **Giá trị nghiệp vụ bị ảnh hưởng:** giá trị giao dịch hoặc số đơn hàng có nguy cơ. Dùng như thông tin về tác động, có xét tới quy tắc tiền tệ, hoàn tiền và thời điểm ghi nhận.

Không nên dùng doanh thu thô làm tín hiệu duy nhất để đánh thức người trực. Doanh thu phụ thuộc lưu lượng truy cập, thời điểm trong ngày, ngày lễ, khuyến mại, tồn kho và nhiều yếu tố ngoài sức khỏe dịch vụ. Với cảnh báo vận hành, tỷ lệ hoàn tất một hành trình quan trọng hoặc tỷ lệ giao dịch lỗi thường dễ diễn giải và hành động hơn.

## 3. Chuẩn hóa cách tính trước khi đặt ngưỡng

Một tỷ lệ chỉ có ý nghĩa khi tử số và mẫu số cùng mô tả một tập đối tượng. Ví dụ, tỷ lệ thanh toán thành công trong một cửa sổ năm phút có thể được định nghĩa như sau:

\[
\text{Tỷ lệ thành công} =
\frac{\text{Số lần thử thanh toán thành công}}
{\text{Tổng số lần thử thanh toán hợp lệ}} \times 100\%
\]

Tỷ lệ thất bại có thể được tính bằng số lần thử thất bại chia cho tổng số lần thử hợp lệ. Hãy quy định rõ cách xử lý timeout, retry, giao dịch bị người dùng hủy, giao dịch bị từ chối hợp lệ và giao dịch trùng lặp. Nếu một lần thử tạo ra nhiều retry, đếm tất cả retry như giao dịch độc lập có thể phóng đại quy mô ảnh hưởng.

Ví dụ, một dịch vụ ghi nhận 1.000 lần thử thanh toán trong năm phút, trong đó 40 lần thất bại:

\[
\text{Tỷ lệ thất bại} = \frac{40}{1000} = 4\%
\]

Nếu ngưỡng cảnh báo là 3% và lưu lượng đủ lớn, đây là tín hiệu cần điều tra. Nhưng nếu chỉ có 2 lần thử và 1 lần thất bại, tỷ lệ là 50% trong khi số lượng quá nhỏ để kết luận rằng toàn bộ dịch vụ đang gặp sự cố. Vì vậy, hãy kết hợp tỷ lệ với **ngưỡng lưu lượng tối thiểu** hoặc số lượng mẫu tối thiểu.

Một số nguyên tắc khi chuẩn hóa:

- Dùng cùng cửa sổ thời gian cho tử số và mẫu số.
- Dùng cùng đơn vị đếm: người dùng, phiên, đơn hàng hay lần thử giao dịch.
- Xử lý rõ các sự kiện đến muộn và sự kiện được cập nhật trạng thái nhiều lần.
- Tránh đưa dữ liệu bot, kiểm thử hoặc giao dịch nội bộ vào mẫu số nếu mục tiêu là đo trải nghiệm khách hàng thực.
- Ghi lại phiên bản định nghĩa metric. Thay đổi cách tính có thể làm đường cơ sở thay đổi dù hệ thống không đổi.

## 4. Kết hợp tín hiệu theo mục đích cảnh báo

Không có một công thức kết hợp phù hợp với mọi tình huống. Hãy chọn cách kết hợp theo câu hỏi mà cảnh báo cần trả lời.

### 4.1. Tín hiệu nghiệp vụ làm điều kiện phát cảnh báo

Khi chỉ số nghiệp vụ đo trực tiếp tác vụ người dùng và dữ liệu đủ tin cậy, có thể dùng nó làm điều kiện chính. Ví dụ: tỷ lệ thanh toán thành công giảm dưới ngưỡng trong một khoảng thời gian, đồng thời số giao dịch đủ lớn.

Trong trường hợp này, tín hiệu kỹ thuật được đính kèm để giúp điều tra: tỷ lệ HTTP 5xx, latency, độ bão hòa connection pool, queue lag và lỗi từ nhà cung cấp thanh toán. Không cần đợi tất cả tín hiệu kỹ thuật cùng vượt ngưỡng mới phát cảnh báo nếu người dùng đã thực sự không thể thanh toán.

### 4.2. Tín hiệu kỹ thuật báo trước rủi ro nghiệp vụ

Một số tín hiệu kỹ thuật xuất hiện trước khi chỉ số nghiệp vụ suy giảm. Ví dụ, hàng đợi xử lý thanh toán tăng nhanh và độ trễ xử lý tăng, trong khi tỷ lệ hoàn tất đơn hàng vẫn đang bình thường. Đây có thể là cảnh báo sớm để đội trực kiểm tra năng lực xử lý trước khi hàng đợi gây chậm trễ cho người dùng.

Mức phản ứng nên phụ thuộc tốc độ tăng, thời gian còn lại trước khi hàng đợi chạm giới hạn, SLO và khả năng xử lý. Nếu rủi ro còn xa và có thể giải quyết trong giờ làm việc, tạo cảnh báo mức thấp hoặc công việc theo dõi. Nếu dự báo cho thấy dịch vụ sẽ vi phạm SLO trong thời gian ngắn, định tuyến tới đội trực.

### 4.3. Hai tín hiệu cùng tăng độ tin cậy khi chẩn đoán

Khi tỷ lệ thanh toán thất bại và HTTP 5xx cùng tăng trong một khoảng thời gian, khả năng có vấn đề trong dịch vụ hoặc đường tích hợp kỹ thuật cao hơn. Đây là bằng chứng tốt để ưu tiên kiểm tra thành phần liên quan.

Tuy nhiên, không nên biến mọi cảnh báo thành điều kiện AND bắt buộc giữa tín hiệu nghiệp vụ và kỹ thuật. Một đối tác thanh toán có thể từ chối hoặc timeout mà hệ thống nội bộ không phát ra HTTP 5xx; người dùng vẫn bị ảnh hưởng. Nếu chỉ phát cảnh báo khi cả hai metric cùng vượt ngưỡng, sự cố đó có thể bị bỏ sót. Hãy để tín hiệu tác động trực tiếp tới người dùng có đường cảnh báo riêng, còn tín hiệu kỹ thuật hỗ trợ phân loại và chẩn đoán.

### 4.4. Chỉ số nghiệp vụ bất thường nhưng kỹ thuật bình thường

Nếu tỷ lệ chuyển đổi giảm trong khi latency, lỗi và tài nguyên đều bình thường, đừng tự động kết luận hạ tầng có lỗi. Kiểm tra thay đổi sản phẩm, giá, tồn kho, nội dung, chiến dịch, phân khúc người dùng và chất lượng dữ liệu. Định tuyến tới chủ sở hữu phù hợp, có thể là đội sản phẩm hoặc nghiệp vụ, tùy theo định nghĩa chỉ số.

### 4.5. Kỹ thuật bất thường nhưng chưa có tác động rõ ràng

CPU tăng hoặc một pod khởi động lại không nhất thiết cần paging nếu dịch vụ vẫn đáp ứng SLO và không có tác động tới hành trình người dùng. Có thể theo dõi trên dashboard, dùng cảnh báo dự báo rủi ro hoặc tạo công việc kiểm tra khi tín hiệu kéo dài. Nếu có dấu hiệu bão hòa sắp xảy ra hoặc lỗi đang lan rộng, nâng mức phản ứng dựa trên thời gian còn lại và khả năng phục hồi.

## 5. Ví dụ: cảnh báo cho hành trình thanh toán

Giả sử một nền tảng thương mại điện tử có hành trình:

1. Người dùng thêm sản phẩm vào giỏ hàng.
2. Dịch vụ checkout tạo đơn hàng chờ thanh toán.
3. Dịch vụ thanh toán gửi yêu cầu tới cổng thanh toán.
4. Cổng thanh toán trả kết quả và đơn hàng được cập nhật.

Các tín hiệu có thể thu thập:

| Tín hiệu | Loại | Điều nó cho biết |
|---|---|---|
| p95 latency của API checkout | Kỹ thuật | Thời gian phản hồi của một thành phần |
| Tỷ lệ HTTP 5xx của checkout | Kỹ thuật | Tỷ lệ phản hồi lỗi máy chủ |
| Độ trễ hàng đợi cập nhật đơn hàng | Kỹ thuật | Mức chậm của xử lý bất đồng bộ |
| Tỷ lệ thanh toán thành công | Trải nghiệm/nghiệp vụ | Người dùng có hoàn tất thanh toán hay không |
| Số đơn hàng không hoàn tất thanh toán | Nghiệp vụ | Quy mô giao dịch bị ảnh hưởng |
| Giá trị giao dịch có nguy cơ | Nghiệp vụ | Ước lượng mức tác động tài chính |

Hãy xem ba tình huống:

**Tình huống A — lỗi kỹ thuật và tác động cùng xuất hiện.** Tỷ lệ HTTP 5xx tăng, p95 latency tăng và tỷ lệ thanh toán thành công giảm trong cùng khu vực triển khai. Cảnh báo khẩn cấp nên được gửi tới đội sở hữu checkout hoặc thanh toán. Dashboard cần cho phép xem theo phiên bản triển khai, khu vực và nhà cung cấp. Runbook bắt đầu bằng việc xác định thành phần gây lỗi, kiểm tra thay đổi gần đây và đánh giá khả năng rollback hoặc chuyển tuyến.

**Tình huống B — nghiệp vụ suy giảm, metric nội bộ bình thường.** Tỷ lệ thanh toán thành công giảm nhưng checkout không có 5xx và latency vẫn ổn định. Kiểm tra tỷ lệ từ chối, timeout và phản hồi theo từng nhà cung cấp. Nếu lỗi tập trung ở một cổng thanh toán bên ngoài, đội tích hợp thanh toán cần phối hợp với nhà cung cấp hoặc chuyển sang tuyến dự phòng theo quy trình. Một dashboard chỉ hiển thị sức khỏe máy chủ sẽ không đủ để nhận ra vấn đề này.

**Tình huống C — kỹ thuật xấu đi nhưng người dùng chưa bị ảnh hưởng.** Queue lag tăng, nhưng các giao dịch vẫn hoàn tất trong thời hạn SLO. Đây có thể là cảnh báo sớm cho đội vận hành. Theo dõi tốc độ tăng hàng đợi, tốc độ xử lý và thời gian dự kiến chạm ngưỡng. Nếu hàng đợi bắt đầu đe dọa thời hạn hoàn tất, nâng cấp cảnh báo trước khi người dùng thấy giao dịch bị treo.

## 6. Đặt ngưỡng và giảm cảnh báo sai

Ngưỡng cần phản ánh mức suy giảm có ý nghĩa với dịch vụ. Không nên chọn một tỷ lệ đẹp hoặc sao chép ngưỡng của dịch vụ khác mà không xét tới lưu lượng, SLO và hành vi thực tế.

Khi thiết kế ngưỡng, hãy cân nhắc:

- **Mức nền:** tỷ lệ lỗi hoặc chuyển đổi bình thường thay đổi theo giờ, ngày trong tuần, mùa vụ và chiến dịch. So sánh các giai đoạn tương đương khi phù hợp.
- **Thời gian duy trì:** một mẫu đo đơn lẻ có thể là nhiễu. Dùng cửa sổ trượt hoặc thời gian `for` để xác nhận tình trạng kéo dài, nhưng đừng làm trễ cảnh báo tới mức bỏ lỡ thời gian phản ứng.
- **Lưu lượng tối thiểu:** chỉ đánh giá tỷ lệ khi có đủ số lần thử. Khi lưu lượng thấp, dùng số lượng tuyệt đối, cửa sổ dài hơn hoặc quy tắc theo dõi riêng.
- **Mức tác động:** tỷ lệ lỗi 2% trên một chức năng trọng yếu có thể quan trọng hơn 10% trên một chức năng phụ ít người dùng.
- **SLO và ngân sách lỗi:** kết hợp tỷ lệ lỗi với tốc độ tiêu hao ngân sách lỗi để phân biệt một dao động ngắn với tình huống có nguy cơ vi phạm mục tiêu dịch vụ.
- **Độ trễ dữ liệu:** metric tổng hợp từ kho dữ liệu có thể đến muộn. Không dùng nó làm tín hiệu paging thời gian thực nếu độ trễ không đáp ứng thời hạn phản ứng.

Ví dụ biểu thức PromQL minh họa cho tỷ lệ thanh toán thất bại theo dịch vụ:

```promql
(
  sum by (service) (
    rate(checkout_attempts_total{outcome="failed"}[5m])
  )
  /
  sum by (service) (
    rate(checkout_attempts_total[5m])
  )
) > 0.03
and on (service)
sum by (service) (rate(checkout_attempts_total[5m])) > 0.2
```

Trong ví dụ này, tỷ lệ thất bại phải vượt 3% và lưu lượng phải vượt 0,2 lần thử mỗi giây trong cửa sổ năm phút. Đây chỉ là ngưỡng minh họa; cần hiệu chỉnh theo SLO, lưu lượng thực tế và cách instrument metric của dịch vụ. Metric `checkout_attempts_total` được giả định là counter tăng một lần cho mỗi lần thử hợp lệ và có nhãn `outcome` nhất quán. Nếu hệ thống đếm retry như lần thử mới, định nghĩa này phải được xem xét trước khi dùng kết quả để ước lượng số đơn hàng bị ảnh hưởng.

Một cảnh báo hoàn chỉnh cần có điều kiện duy trì, nhãn định tuyến và nội dung hành động. Ví dụ, trong cấu hình rule có thể bổ sung `severity`, `service`, `team`, `journey` và liên kết runbook. Hãy dùng nhãn có số lượng giá trị hữu hạn như dịch vụ, khu vực hoặc nhà cung cấp đã chuẩn hóa. Không đưa user ID, order ID hoặc transaction ID vào nhãn metric vì cardinality cao và có thể làm lộ dữ liệu nhạy cảm. ID cụ thể nên nằm trong log hoặc trace có kiểm soát truy cập.

## 7. Tương quan tín hiệu mà không suy diễn sai nguyên nhân

Kết hợp metric cần giữ được bối cảnh để người trực xác định điều gì xảy ra trước và sau. Một số thực hành hữu ích:

- Dùng chung các chiều dữ liệu có ý nghĩa như `service`, `region`, `environment`, `provider`, `release` hoặc `journey` để đối chiếu tín hiệu. Chỉ thêm chiều nếu có thể định tuyến hoặc điều tra dựa trên nó.
- Đồng bộ dấu thời gian và kiểm tra độ lệch đồng hồ giữa dịch vụ, hệ thống event và pipeline phân tích.
- So sánh các cửa sổ đủ gần nhau để phản ánh cùng một sự kiện, đồng thời tính đến độ trễ xử lý nghiệp vụ.
- Đánh dấu thời điểm triển khai, thay đổi cấu hình, thay đổi giá hoặc chiến dịch để phân biệt tương quan với nguyên nhân.
- Xem xét phân khúc: khu vực, ứng dụng, phiên bản, nhà cung cấp hoặc loại giao dịch. Một tỷ lệ toàn hệ thống có thể che khuất lỗi chỉ xảy ra với một nhóm nhỏ nhưng quan trọng.
- Dùng trace và log để nối một giao dịch mẫu qua các dịch vụ; metric tổng hợp cho biết phạm vi, còn trace/log giúp điều tra đường đi cụ thể.

Không nên gom mọi metric vào một biểu thức lớn khó hiểu. Có thể tạo các recording rule hoặc dashboard cho chỉ số dẫn xuất như tỷ lệ thất bại, tỷ lệ thành công và tốc độ tiêu hao ngân sách lỗi. Cách đặt tên cần thể hiện rõ đơn vị, cửa sổ thời gian và phạm vi tổng hợp để tránh so sánh nhầm.

## 8. Định tuyến và nội dung cảnh báo có thể hành động

Chủ sở hữu cảnh báo nên được xác định theo hành trình và khả năng khắc phục. Ví dụ, tỷ lệ đăng nhập thành công suy giảm có thể định tuyến tới đội identity; tỷ lệ thanh toán thành công giảm do timeout của nhà cung cấp có thể cần đội payment integration; chỉ số chuyển đổi giảm nhưng tín hiệu kỹ thuật ổn định có thể cần đội sản phẩm hoặc phân tích nghiệp vụ.

Nội dung cảnh báo nên trình bày:

- **Điều gì đang giảm:** tên chỉ số và định nghĩa ngắn, chẳng hạn tỷ lệ thanh toán thành công.
- **Giảm ở đâu và khi nào:** dịch vụ, khu vực, nhà cung cấp, phiên bản và thời điểm bắt đầu.
- **Mức độ ảnh hưởng:** tỷ lệ hiện tại so với mức nền, số lượng giao dịch bị ảnh hưởng và SLO liên quan.
- **Tín hiệu kỹ thuật liên quan:** latency, 5xx, queue lag hoặc lỗi từ đối tác trong cùng cửa sổ.
- **Hành động đầu tiên:** dashboard cần mở, bước xác minh trong runbook và đội chịu trách nhiệm.
- **Điều kiện hồi phục:** tiêu chí để xác nhận chỉ số đã trở lại bình thường và ngừng paging.

Ví dụ tiêu đề: `SEV2: Tỷ lệ thanh toán thành công giảm tại khu vực APAC`. Phần mô tả có thể ghi: tỷ lệ trong 5 phút gần nhất, mức nền cùng khung giờ, số lần thử, số giao dịch thất bại, nhà cung cấp bị ảnh hưởng, biểu đồ HTTP 5xx/latency và liên kết runbook. Không nên chỉ gửi một dòng “business metric below threshold” vì người trực phải tự tìm mọi ngữ cảnh.

Grouping có thể gom các cảnh báo cùng dịch vụ, hành trình và khu vực thành một sự kiện để tránh gửi nhiều trang cho cùng một vấn đề. Inhibition có thể tạm ngăn cảnh báo triệu chứng cấp thấp khi đã có cảnh báo sự cố cấp cao hơn bao trùm cùng phạm vi. Tuy nhiên, quy tắc inhibition không được che mất cảnh báo tác động nghiệp vụ độc lập hoặc một khu vực khác chưa được xử lý. Hãy thử nghiệm các quy tắc này với tình huống thực tế trước khi bật trong production.

## 9. Runbook và kiểm thử đường truyền cảnh báo

Runbook cho cảnh báo kết hợp kỹ thuật và nghiệp vụ cần hướng dẫn người trực đi từ tác động tới phạm vi và nguyên nhân có thể:

1. Xác minh metric nghiệp vụ: kiểm tra độ mới của dữ liệu, mẫu số, số lượng mẫu, phân khúc và việc có thay đổi định nghĩa hay không.
2. Xác định phạm vi: toàn hệ thống hay chỉ một khu vực, phiên bản, nhà cung cấp hoặc loại giao dịch.
3. Đối chiếu tín hiệu kỹ thuật: latency, lỗi, queue, tài nguyên, trace và log trong cùng khoảng thời gian.
4. Kiểm tra thay đổi gần đây: triển khai, cấu hình, thay đổi sản phẩm, giá, tồn kho hoặc chính sách đối tác.
5. Chọn hành động giảm thiểu: rollback, giảm tải, chuyển tuyến dự phòng, tắt tính năng có kiểm soát hoặc phối hợp với nhà cung cấp theo quy trình đã phê duyệt.
6. Xác nhận phục hồi bằng cả tín hiệu kỹ thuật và chỉ số trải nghiệm/nghiệp vụ. Đảm bảo hàng đợi được xử lý và giao dịch không bị mất hoặc ghi nhận trùng.
7. Ghi lại mốc thời gian, số người dùng/giao dịch bị ảnh hưởng và nguyên nhân đã xác minh để cải thiện ngưỡng sau sự cố.

Kiểm thử cần xác minh toàn bộ đường truyền từ metric tới người nhận, không chỉ kiểm tra biểu thức truy vấn:

- Tạo tình huống giả lập an toàn trong staging hoặc môi trường kiểm thử, chẳng hạn tăng timeout của cổng thanh toán giả lập.
- Xác nhận counter kỹ thuật và sự kiện nghiệp vụ được ghi nhận đúng, có cùng phạm vi và dấu thời gian.
- Kiểm tra tỷ lệ, số lượng mẫu tối thiểu và thời gian duy trì hoạt động như dự kiến.
- Xác nhận alert được tạo, grouping/inhibition không làm mất tín hiệu quan trọng và route tới đúng đội.
- Kiểm tra nội dung cảnh báo, liên kết dashboard/runbook và cơ chế xác nhận/escalation.
- Khôi phục điều kiện bình thường, xác nhận alert resolve và chỉ số nghiệp vụ trở lại mức hợp lý.
- Thử trường hợp dữ liệu đến trễ, thiếu mẫu, lưu lượng thấp và chỉ số nghiệp vụ suy giảm trong khi metric kỹ thuật vẫn bình thường.

Không tạo giao dịch giả trên production hoặc gây ảnh hưởng khách hàng để thử cảnh báo nếu chưa có quy trình kiểm thử được phê duyệt. Có thể dùng dữ liệu tổng hợp, bộ phát sự kiện trong staging hoặc cơ chế diễn tập an toàn.

## 10. Những lỗi thường gặp

- **Chỉ theo dõi hạ tầng:** CPU và bộ nhớ bình thường khiến đội trực bỏ lỡ lỗi từ nhà cung cấp hoặc lỗi logic nghiệp vụ. Bổ sung SLI gắn với hành trình quan trọng.
- **Dùng chỉ số doanh thu thô làm paging:** biến động nhu cầu, mùa vụ và khuyến mại tạo nhiễu. Ưu tiên tỷ lệ tác vụ thành công, số lượng mẫu và dữ liệu về tác động.
- **Không thống nhất định nghĩa:** đội kỹ thuật đếm lần thử, đội nghiệp vụ đếm đơn hàng, dẫn đến hai tỷ lệ không thể so sánh. Viết rõ sự kiện, mẫu số và quy tắc retry.
- **Chỉ phát cảnh báo khi hai metric cùng lỗi:** điều kiện AND có thể che mất tác động thực nếu một nguồn tín hiệu bị thiếu hoặc nguyên nhân nằm ngoài hệ thống nội bộ. Giữ đường cảnh báo cho triệu chứng người dùng.
- **Bỏ qua lưu lượng thấp:** tỷ lệ rất cao trên vài mẫu tạo paging sai. Dùng điều kiện mẫu tối thiểu hoặc xử lý riêng cho dịch vụ có lưu lượng thấp.
- **Gộp toàn bộ người dùng thành một tỷ lệ:** một khu vực hoặc nhà cung cấp có thể lỗi nặng nhưng bị phần còn lại che lấp. Phân tích theo chiều có ý nghĩa và giới hạn cardinality.
- **Dùng dữ liệu đến trễ cho phản ứng thời gian thực:** cảnh báo xuất hiện sau khi sự cố đã qua. Đo độ trễ pipeline và chọn nguồn gần thời gian thực cho paging.
- **Không có owner nghiệp vụ:** đội trực nhìn thấy doanh thu hoặc chuyển đổi giảm nhưng không biết ai có thể kiểm tra giá, tồn kho hay quy trình sản phẩm. Xác định người chịu trách nhiệm trước khi bật rule.
- **Không kiểm tra điều kiện hồi phục:** metric dao động quanh ngưỡng làm alert liên tục mở và đóng. Dùng thời gian duy trì, ngưỡng phục hồi hoặc hysteresis phù hợp.

## 11. Checklist trước khi bật cảnh báo

- [ ] Chỉ số kỹ thuật và chỉ số nghiệp vụ có định nghĩa, đơn vị và owner rõ ràng.
- [ ] Tử số, mẫu số, quy tắc retry/hủy và phạm vi dữ liệu được thống nhất.
- [ ] Độ trễ dữ liệu đáp ứng thời hạn phản ứng dự kiến.
- [ ] Ngưỡng có xét mức nền, SLO, mức ảnh hưởng và lưu lượng tối thiểu.
- [ ] Tín hiệu nghiệp vụ có đường cảnh báo khi tác động thật xảy ra, kể cả khi metric kỹ thuật không cùng vượt ngưỡng.
- [ ] Có chiều dữ liệu để phân vùng điều tra nhưng không tạo cardinality không kiểm soát.
- [ ] Cảnh báo có owner, mức độ, dashboard, runbook và hành động đầu tiên.
- [ ] Grouping và inhibition đã được kiểm tra để không che khuất tác động độc lập.
- [ ] Đã thử tình huống lỗi kỹ thuật, lỗi nghiệp vụ, dữ liệu trễ, lưu lượng thấp và điều kiện hồi phục.

### Bài tập vận dụng

Một dịch vụ đặt lịch có các số liệu trong cửa sổ 10 phút:

- Tỷ lệ yêu cầu HTTP 5xx: 0,2%, gần mức nền.
- p95 latency: 350 ms, trong SLO.
- Tỷ lệ đặt lịch thành công: giảm từ 96% xuống 72%.
- Tỷ lệ từ chối từ nhà cung cấp lịch: tăng mạnh ở một khu vực.
- Lưu lượng đủ lớn để kết quả có ý nghĩa.

Hãy trả lời:

1. Có nên bỏ qua tình huống vì metric HTTP và latency vẫn bình thường không?
2. Chỉ số nào nên làm điều kiện cảnh báo chính? Vì sao?
3. Đội nào nên nhận cảnh báo và dữ liệu nào cần đính kèm?
4. Cần kiểm tra những giả thuyết nào trước khi kết luận nguyên nhân?

**Gợi ý đáp án:** Không nên bỏ qua vì tỷ lệ đặt lịch thành công phản ánh trực tiếp tác động tới người dùng. Có thể dùng tỷ lệ thành công làm điều kiện cảnh báo chính, kèm lưu lượng tối thiểu và thời gian duy trì. Định tuyến tới đội sở hữu tích hợp nhà cung cấp lịch, đồng thời thông báo cho đội nghiệp vụ nếu cần. Đính kèm phân vùng khu vực, số lần thử, tỷ lệ từ chối, thời điểm bắt đầu và dashboard kỹ thuật. Kiểm tra độ mới dữ liệu, thay đổi cấu hình, trạng thái nhà cung cấp, quy tắc từ chối hợp lệ và khả năng lỗi chỉ giới hạn ở một khu vực trước khi kết luận.

## Kết luận

Tín hiệu kỹ thuật giải thích sức khỏe của các thành phần; chỉ số trải nghiệm và nghiệp vụ cho biết người dùng có hoàn thành công việc quan trọng hay không. Hãy chuẩn hóa định nghĩa metric, kết hợp tỷ lệ với số lượng mẫu, xét độ trễ và mức nền, rồi chọn cách kết hợp phù hợp với mục đích cảnh báo. Một cảnh báo tốt giữ được đường phản ứng khi tác động người dùng đã rõ, cung cấp tín hiệu kỹ thuật để điều tra và định tuyến tới đúng đội. Kiểm thử cả đường đi từ dữ liệu tới người trực và điều kiện hồi phục để bảo đảm cảnh báo thực sự có thể hành động.
