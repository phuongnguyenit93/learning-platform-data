# Phân biệt vi phạm tức thời với tiêu thụ ngân sách lỗi

Một API có thể trả lỗi 5xx trong vài phút rồi tự phục hồi. Một dịch vụ khác có thể chỉ chậm hơn một chút trong nhiều giờ, nhưng tổng số yêu cầu bị ảnh hưởng tích lũy dần và đe dọa mục tiêu độ tin cậy của cả tháng. Nếu chỉ nhìn vào một ngưỡng tức thời, đội trực có thể phản ứng quá mức với dao động ngắn hoặc bỏ lỡ sự suy giảm âm thầm. Nếu chỉ nhìn ngân sách lỗi ở cuối kỳ, người vận hành có thể biết mình đã thất bại sau khi tác động đã xảy ra.

Thiết kế cảnh báo theo SLO cần phân biệt hai câu hỏi:

- **Dịch vụ có đang gặp triệu chứng nghiêm trọng ngay lúc này không?** Đây là câu hỏi về trạng thái trong một cửa sổ ngắn, chẳng hạn tỷ lệ lỗi 5xx hoặc latency vượt ngưỡng trong năm phút.
- **Dịch vụ đang tiêu thụ ngân sách lỗi nhanh đến mức nào so với kế hoạch?** Đây là câu hỏi về tốc độ tích lũy lỗi trong cửa sổ SLO, có tính tới lượng lỗi được phép trong toàn kỳ.

Hai góc nhìn bổ sung cho nhau. Cảnh báo tức thời giúp phát hiện tác động đang diễn ra; burn rate cho biết tốc độ suy giảm có đe dọa mục tiêu SLO hay không và đội ngũ còn bao nhiêu thời gian để hành động.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt một lần vượt ngưỡng trong cửa sổ ngắn với việc SLO không đạt trong cửa sổ tuân thủ.
- Giải thích SLI, SLO, ngân sách lỗi và burn rate bằng cùng một ví dụ.
- Tính tốc độ tiêu thụ ngân sách lỗi và ước lượng phần ngân sách đã dùng.
- Chọn cảnh báo nhanh, cảnh báo chậm và cảnh báo triệu chứng phù hợp với tác động người dùng.
- Thiết kế quy tắc nhiều cửa sổ thời gian, tránh cảnh báo nhiễu và kiểm thử hành vi khi dữ liệu ít hoặc bị thiếu.

## 1. SLI, SLO và ngân sách lỗi

Trước khi so sánh cảnh báo, cần thống nhất ba khái niệm.

- **SLI (Service Level Indicator):** chỉ số đo chất lượng dịch vụ từ góc nhìn đã xác định. Ví dụ: tỷ lệ yêu cầu hợp lệ thành công, tỷ lệ giao dịch thanh toán hoàn tất hoặc tỷ lệ yêu cầu có latency dưới một giới hạn.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một cửa sổ tuân thủ. Ví dụ: ít nhất 99,9% yêu cầu API hợp lệ phải thành công trong 30 ngày.
- **Ngân sách lỗi (error budget):** phần lỗi tối đa được phép trong cửa sổ đó trước khi SLO không đạt. Với mục tiêu availability 99,9%, tỷ lệ lỗi cho phép là 0,1%.

Với SLO dựa trên sự kiện, nếu có `N` yêu cầu hợp lệ trong kỳ và tỷ lệ tốt mục tiêu là `S`, ngân sách lỗi theo số sự kiện là:

\[
\text{Error budget} = N \times (1-S)
\]

Ví dụ, mục tiêu thành công 99,9% trên 1.000.000 yêu cầu hợp lệ cho phép tối đa:

\[
1.000.000 \times (1-0,999) = 1.000
\]

Tức là có thể có tối đa 1.000 yêu cầu không tốt trong kỳ mà vẫn đạt mục tiêu theo định nghĩa SLI đó.

Với SLO dựa trên thời gian, có thể tính ngân sách theo phần thời gian không đáp ứng điều kiện. Ví dụ, 99,9% availability trong một kỳ 30 ngày tương đương khoảng 0,1% của 30 ngày, tức khoảng 43,2 phút không khả dụng. Cách quy đổi này chỉ phù hợp khi SLI thực sự đo thời gian khả dụng. Không nên quy đổi một SLO dựa trên số yêu cầu thành số phút downtime nếu lưu lượng thay đổi theo thời gian.

Ngân sách lỗi là một giới hạn được xác định bởi SLO, không phải số lỗi tùy ý mà đội vận hành có thể chấp nhận. Cần định nghĩa rõ yêu cầu nào thuộc mẫu số, loại lỗi nào được tính là không tốt, cách xử lý retry, yêu cầu bị hủy, lưu lượng nội bộ và dữ liệu thiếu. Nếu định nghĩa SLI sai, mọi phép tính ngân sách và cảnh báo sau đó đều sai theo.

## 2. Vi phạm tức thời và vi phạm SLO chính thức khác nhau

Trong trao đổi vận hành, “vi phạm tức thời” thường chỉ việc một chỉ số trong cửa sổ ngắn vượt qua ngưỡng cảnh báo. Ví dụ, tỷ lệ 5xx tăng lên 8% trong năm phút hoặc p95 latency vượt 1 giây trong mười phút.

Đây là **triệu chứng ngắn hạn**. Nó có thể rất nghiêm trọng và cần người trực phản ứng ngay, nhưng không tự động có nghĩa SLO của cả kỳ đã không đạt. Nếu một spike chỉ kéo dài một phút rồi phục hồi, tỷ lệ tốt tổng hợp trong kỳ 30 ngày có thể vẫn cao hơn mục tiêu.

Ngược lại, **vi phạm SLO chính thức** được xác định bằng SLI tổng hợp trên cửa sổ tuân thủ đã công bố. Với SLO 99,9% trong 30 ngày, nếu tỷ lệ tốt của toàn cửa sổ giảm xuống dưới 99,9%, mục tiêu kỳ đó không đạt. Kết quả này có thể chỉ được xác nhận khi cửa sổ kết thúc; với cửa sổ rolling, trạng thái được cập nhật liên tục khi dữ liệu cũ đi ra và dữ liệu mới đi vào.

Do đó, cần phân biệt ba điều:

1. **Ngưỡng tức thời bị vượt:** một tín hiệu trong cửa sổ ngắn cho thấy tình trạng cần kiểm tra hoặc phản ứng.
2. **Ngân sách đang bị tiêu thụ:** lỗi đã được tính vào ngân sách và burn rate cho biết tốc độ tiêu thụ so với mức trung bình cần thiết để đạt SLO.
3. **SLO không đạt:** SLI tổng hợp trên cửa sổ tuân thủ thấp hơn mục tiêu.

Ba trạng thái có thể xuất hiện cùng lúc, nhưng không đồng nghĩa. Một spike có thể kích hoạt cảnh báo tức thời mà chỉ dùng một phần nhỏ ngân sách. Nhiều suy giảm nhỏ có thể không vượt ngưỡng tức thời nhưng cộng dồn làm ngân sách gần cạn. Khi ngân sách đã hết, SLO có thể vẫn đang trong kỳ đo nhưng mọi lỗi mới đều làm kết quả cuối kỳ xấu hơn mức mục tiêu cho phép.

## 3. Burn rate là gì?

**Burn rate (tốc độ tiêu thụ ngân sách lỗi)** so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi tối đa được phép theo SLO.

Với SLO dựa trên tỷ lệ yêu cầu tốt:

\[
\text{Burn rate} =
\frac{\text{Tỷ lệ yêu cầu lỗi quan sát được}}
{1-\text{Mục tiêu SLO}}
\]

Nếu SLO là 99,9%, tỷ lệ lỗi cho phép là 0,1%:

- Tỷ lệ lỗi quan sát 0,05% tương ứng burn rate 0,5x.
- Tỷ lệ lỗi quan sát 0,1% tương ứng burn rate 1x.
- Tỷ lệ lỗi quan sát 0,5% tương ứng burn rate 5x.
- Tỷ lệ lỗi quan sát 1,44% tương ứng burn rate 14,4x.

Ý nghĩa:

- **1x:** ngân sách đang được tiêu thụ đúng tốc độ trung bình cho phép nếu mức lỗi này kéo dài trong toàn kỳ.
- **Nhỏ hơn 1x:** ngân sách đang được dùng chậm hơn tốc độ cho phép.
- **Lớn hơn 1x:** ngân sách đang bị tiêu thụ nhanh hơn kế hoạch; nếu kéo dài, SLO có nguy cơ không đạt.

Burn rate không phải phần trăm ngân sách đã dùng. Nó là một tỷ số tốc độ. Để ước lượng phần ngân sách bị tiêu thụ trong một khoảng thời gian, với lưu lượng và tỷ lệ lỗi tương đối ổn định, có thể dùng:

\[
\text{Tỷ lệ ngân sách đã dùng trong khoảng đo}
\approx \text{Burn rate} \times
\frac{\text{Thời lượng khoảng đo}}{\text{Độ dài kỳ SLO}}
\]

Ví dụ, với kỳ SLO 30 ngày, nếu burn rate duy trì ở 14,4x trong một giờ:

\[
14,4 \times \frac{1}{30 \times 24} = 0,02 = 2\%
\]

Chỉ một giờ ở tốc độ 14,4x đã tiêu thụ xấp xỉ 2% ngân sách lỗi của kỳ 30 ngày. Nếu tốc độ này kéo dài, ngân sách sẽ cạn rất nhanh. Đây là lý do burn rate cao cần phản ứng nhanh dù cửa sổ SLO tổng thể vẫn còn nhiều ngày.

Phép ước lượng trên giả định cách đo SLI và lưu lượng nhất quán. Với SLO dựa trên số sự kiện, cần tính tỷ lệ lỗi trên đúng tập sự kiện hợp lệ. Với lưu lượng biến động mạnh, hãy dùng số lượng sự kiện tốt/xấu và cửa sổ đo phù hợp để tránh suy luận từ một tỷ lệ không đại diện.

## 4. Ví dụ so sánh hai tình huống

Giả sử API tìm kiếm có SLO 99,9% trong 30 ngày. Tỷ lệ lỗi được phép là 0,1%.

**Tình huống A — spike ngắn nhưng nghiêm trọng:** tỷ lệ lỗi tăng lên 10% trong hai phút do một lần triển khai lỗi, sau đó rollback và phục hồi. Cảnh báo triệu chứng cần paging ngay nếu người dùng không thể tìm kiếm. Tuy nhiên, hai phút lỗi không đồng nghĩa toàn bộ SLO 30 ngày đã không đạt. Burn rate trong cửa sổ hai phút rất cao, nhưng phần ngân sách tiêu thụ trong cả kỳ có thể vẫn nhỏ.

**Tình huống B — suy giảm nhẹ kéo dài:** tỷ lệ lỗi duy trì ở 0,3% trong nhiều giờ. Nếu SLO cho phép 0,1%, burn rate là 3x. Một ngưỡng tức thời đặt ở 5% sẽ không bao giờ kích hoạt, nhưng ngân sách vẫn bị tiêu thụ nhanh gấp ba lần tốc độ dự kiến. Cảnh báo burn rate có thể phát hiện vấn đề này trước khi ngân sách cạn.

| Tiêu chí | Spike ngắn | Suy giảm kéo dài |
|---|---|---|
| Dạng tín hiệu | Tỷ lệ lỗi tức thời tăng rất cao | Tỷ lệ lỗi chỉ tăng nhẹ nhưng tồn tại lâu |
| Ngưỡng triệu chứng | Có thể vượt mạnh | Có thể không vượt |
| Burn rate | Rất cao trong thời gian ngắn | Cao vừa phải trong thời gian dài |
| Ngân sách bị tiêu thụ | Có thể nhỏ nếu thời gian ngắn | Có thể lớn do tích lũy |
| Phản ứng | Điều tra và giảm thiểu tác động ngay | Đánh giá xu hướng, sửa nguyên nhân và bảo vệ phần ngân sách còn lại |

Hai tình huống đều có thể quan trọng. Mức độ phản ứng còn phụ thuộc chức năng bị ảnh hưởng, số người dùng, thời gian chịu đựng và chính sách ưu tiên của tổ chức.

## 5. Chọn loại cảnh báo theo mục đích

Một chiến lược SLO thường cần nhiều lớp cảnh báo, mỗi lớp trả lời một câu hỏi khác nhau.

| Loại cảnh báo | Điều kiện điển hình | Mục đích | Hành động thường mong đợi |
|---|---|---|---|
| Cảnh báo triệu chứng tức thời | Tỷ lệ lỗi, latency hoặc lỗi tác vụ vượt ngưỡng trong cửa sổ ngắn | Phát hiện tác động rõ ràng đang xảy ra | Xác minh phạm vi, giảm thiểu, rollback hoặc khôi phục |
| Burn rate nhanh | Ngân sách bị tiêu thụ nhanh hơn nhiều lần mức kế hoạch trong cửa sổ ngắn và dài cùng lúc | Phát hiện sự cố có thể làm mất đáng kể ngân sách trong thời gian ngắn | Paging đội trực và xử lý ưu tiên cao |
| Burn rate chậm | Tốc độ tiêu thụ cao hơn mức cho phép trong nhiều giờ | Phát hiện suy giảm âm ỉ, tích lũy | Tạo cảnh báo cho đội sở hữu, điều tra và lập kế hoạch sửa chữa sớm |
| Theo dõi ngân sách còn lại | Phần ngân sách đã dùng hoặc còn lại đạt mốc quản trị | Hỗ trợ quyết định phát hành, thay đổi rủi ro và ưu tiên độ tin cậy | Rà soát kế hoạch phát hành hoặc áp dụng chính sách quản trị đã thống nhất |
| Cảnh báo dữ liệu SLI | Không có dữ liệu, lưu lượng bằng không bất thường hoặc pipeline bị trễ | Phát hiện không thể tin cậy phép đo SLO | Kiểm tra instrument, pipeline và nguồn dữ liệu |

Không nên thay thế mọi cảnh báo triệu chứng bằng burn rate. Một sự cố nghiêm trọng ở một hành trình trọng yếu có thể cần paging ngay cả khi phần ngân sách bị tiêu thụ trong kỳ còn nhỏ. Tương tự, không nên chỉ dùng ngưỡng tức thời: nó có thể bỏ qua một suy giảm nhỏ nhưng kéo dài.

## 6. Cảnh báo nhiều cửa sổ và nhiều burn rate

Một cửa sổ đơn lẻ dễ bị ảnh hưởng bởi nhiễu. Cửa sổ ngắn phản ứng nhanh nhưng có thể nhạy với một đợt spike ngắn. Cửa sổ dài ổn định hơn nhưng có thể phản ứng chậm. Kỹ thuật **multi-window, multi-burn-rate** kết hợp hai cửa sổ và một ngưỡng burn rate để cân bằng tốc độ với độ tin cậy.

Một cảnh báo nhanh có thể yêu cầu:

- Burn rate trong 5 phút lớn hơn 14,4x.
- Đồng thời burn rate trong 1 giờ cũng lớn hơn 14,4x.

Điều kiện trên giúp tránh paging do một spike rất ngắn chỉ xuất hiện ở cửa sổ 5 phút. Khi cả cửa sổ ngắn và dài đều vượt ngưỡng, có bằng chứng rằng tốc độ tiêu thụ ngân sách cao đang kéo dài.

Một cảnh báo chậm có thể dùng:

- Burn rate trong 30 phút lớn hơn 6x.
- Đồng thời burn rate trong 6 giờ cũng lớn hơn 6x.

Các cặp 14,4x/1 giờ và 6x/6 giờ thường được dùng làm điểm khởi đầu minh họa cho SLO 30 ngày. Chúng không phải ngưỡng bắt buộc. Hãy hiệu chỉnh theo độ dài kỳ SLO, mức độ quan trọng của hành trình, lưu lượng, thời gian phản ứng và tỷ lệ ngân sách mà tổ chức sẵn sàng dành cho mỗi lần cảnh báo.

Với kỳ 30 ngày, burn rate 14,4x trong một giờ tương ứng khoảng 2% ngân sách; burn rate 6x trong sáu giờ tương ứng khoảng 5% ngân sách. Các con số này giúp đội ngũ hiểu vì sao ngưỡng được chọn, nhưng quyết định paging vẫn cần xét tác động thực tế và khả năng xử lý.

## 7. Tính burn rate bằng PromQL

Giả sử Prometheus thu thập counter `http_requests_total` với nhãn `service` và `code`. Yêu cầu có mã trạng thái 5xx được xem là lỗi theo định nghĩa SLI của ví dụ. SLO mục tiêu là 99,9%, vì vậy tỷ lệ lỗi cho phép là 0,001.

Tỷ lệ lỗi trong cửa sổ năm phút:

```promql
sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="search-api"}[5m]))
```

Burn rate trong cửa sổ năm phút:

```promql
(
  sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{service="search-api"}[5m]))
) / 0.001
```

Điều kiện burn rate nhanh, yêu cầu cả cửa sổ ngắn và dài cùng vượt ngưỡng:

```promql
(
  (
    sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="search-api"}[5m]))
  ) / 0.001 > 14.4
)
and
(
  (
    sum(rate(http_requests_total{service="search-api", code=~"5.."}[1h]))
    /
    sum(rate(http_requests_total{service="search-api"}[1h]))
  ) / 0.001 > 14.4
)
```

Đây là ví dụ rút gọn cho một dịch vụ và một SLI. Trong production cần bổ sung điều kiện lưu lượng tối thiểu, nhãn môi trường, xử lý khi mẫu số bằng không, `for` hoặc logic duy trì phù hợp và cấu hình định tuyến. Nếu dùng nhiều dịch vụ hoặc nhiều SLO, hãy giữ nhãn nhận diện nhất quán để phép `and` ghép đúng chuỗi thời gian. Nên tạo recording rule cho tỷ lệ lỗi và burn rate để biểu thức cảnh báo dễ đọc, dễ tái sử dụng.

Không phải mọi mã 5xx đều nhất thiết là lỗi SLI, và không phải mọi lỗi SLI đều mang mã 5xx. Ví dụ, timeout ở phía client, phản hồi sai nghiệp vụ hoặc giao dịch không hoàn tất sau khi API trả 200 có thể vẫn là trải nghiệm không tốt. Hãy dùng sự kiện tốt/xấu theo định nghĩa SLI thực tế của hành trình, thay vì sao chép biểu thức HTTP cho mọi dịch vụ.

## 8. Xử lý lưu lượng thấp, dữ liệu thiếu và nhiễu

Burn rate là tỷ số. Khi mẫu số nhỏ, một hoặc hai lỗi có thể làm tỷ lệ tăng rất cao. Khi không có yêu cầu, phép chia có thể không có dữ liệu hoặc tạo kết quả không có ý nghĩa. Vì vậy:

- Đặt ngưỡng lưu lượng tối thiểu hoặc số mẫu tối thiểu cho cảnh báo dựa trên tỷ lệ.
- Với dịch vụ có lưu lượng thấp, cân nhắc cửa sổ dài hơn, số lượng lỗi tuyệt đối hoặc synthetic check cho hành trình quan trọng.
- Phân biệt “không có lỗi” với “không có dữ liệu”. Nếu metric biến mất do exporter hoặc pipeline hỏng, không được coi đó là availability 100%.
- Theo dõi riêng độ mới của dữ liệu, trạng thái scrape, lỗi truy vấn và độ trễ xử lý sự kiện.
- Không loại bỏ lỗi hợp lệ chỉ để làm đẹp SLI. Các ngoại lệ như yêu cầu người dùng hủy hoặc lỗi do đầu vào không hợp lệ phải được định nghĩa trước và áp dụng nhất quán.
- Tránh chia nhỏ SLI thành quá nhiều phân đoạn có lưu lượng ít, khiến tỷ lệ dao động và tạo nhiều cảnh báo không ổn định.

Nếu cảnh báo burn rate dùng dữ liệu trễ vài chục phút, nó có thể không đáp ứng mục tiêu phản ứng nhanh. Hãy đo độ trễ pipeline và chọn nguồn dữ liệu gần thời gian thực cho paging. Dữ liệu tổng hợp chậm vẫn có thể hữu ích cho báo cáo SLO hoặc phân tích xu hướng.

## 9. Định tuyến, nội dung cảnh báo và chính sách ngân sách

Cảnh báo burn rate nhanh thường cần định tuyến tới đội trực chịu trách nhiệm cho SLO hoặc hành trình liên quan. Cảnh báo chậm có thể tạo ticket hoặc gửi tới kênh theo dõi của đội sở hữu, tùy mức độ và thời gian còn lại. Một cảnh báo triệu chứng nghiêm trọng vẫn cần đường paging riêng nếu tác động đòi hỏi phản ứng ngay.

Thông báo cần nêu rõ:

- SLO nào bị ảnh hưởng, mục tiêu và cửa sổ tuân thủ.
- SLI hiện tại, tỷ lệ lỗi cho phép và burn rate theo từng cửa sổ.
- Ước lượng phần ngân sách đã tiêu thụ trong khoảng đo và phần ngân sách còn lại nếu dữ liệu đủ tin cậy.
- Phạm vi người dùng, khu vực, endpoint hoặc hành trình bị ảnh hưởng.
- Thời điểm bắt đầu, biểu đồ ngắn hạn/dài hạn và các thay đổi gần đây.
- Hành động đầu tiên, owner, dashboard và runbook.
- Điều kiện resolve và tiêu chí xác nhận phục hồi.

Ví dụ tiêu đề: `SEV2: Search API burn rate 14.4x — SLO availability 99.9%`. Phần mô tả nên cho biết burn rate ở cửa sổ 5 phút và 1 giờ, tỷ lệ 5xx, lưu lượng, số yêu cầu lỗi, khu vực và liên kết runbook. Tránh chỉ gửi “SLO budget low” vì người trực cần biết tốc độ tiêu thụ và tác động hiện tại.

Ngân sách lỗi còn lại cũng có thể hỗ trợ quản trị phát hành. Khi ngân sách gần cạn hoặc đã hết, tổ chức có thể yêu cầu giảm thay đổi rủi ro, hoãn phát hành không thiết yếu hoặc ưu tiên sửa lỗi độ tin cậy. Đây là chính sách cần được thống nhất trước giữa đội sản phẩm và vận hành. Không nên tự động đóng băng mọi phát hành chỉ vì một ngưỡng burn rate bị vượt trong vài phút; cần xem xét ngân sách còn lại, tác động, ngoại lệ khẩn cấp và quy trình phê duyệt.

## 10. Runbook và kiểm thử

Runbook cho cảnh báo SLO cần giúp người trực trả lời theo thứ tự:

1. Cảnh báo đến từ SLI nào và định nghĩa tốt/xấu là gì?
2. Cửa sổ ngắn và dài có cùng vượt ngưỡng không? Burn rate hiện tại là bao nhiêu?
3. Có bao nhiêu sự kiện hoặc người dùng bị ảnh hưởng? Lưu lượng và dữ liệu có đủ tin cậy không?
4. Tác động tập trung ở endpoint, khu vực, phiên bản hoặc nhà cung cấp nào?
5. Có thay đổi triển khai, cấu hình, dependency hoặc lưu lượng nào ngay trước khi suy giảm không?
6. Hành động giảm thiểu nào có thể phục hồi SLI nhanh nhất và rủi ro của hành động đó là gì?
7. Sau khi xử lý, SLI và burn rate đã trở về mức an toàn chưa? Cần theo dõi bao lâu trước khi đóng sự cố?

Kiểm thử cần bao phủ cả tình huống và đường truyền:

- **Spike ngắn:** tạo lỗi trong môi trường kiểm thử đủ để vượt ngưỡng tức thời, rồi phục hồi nhanh. Xác nhận cảnh báo triệu chứng hoạt động và burn alert nhiều cửa sổ không paging ngoài dự kiến.
- **Fast burn kéo dài:** mô phỏng tỷ lệ lỗi đủ cao trong cả cửa sổ ngắn và dài. Xác nhận cảnh báo nhanh được kích hoạt và định tuyến đúng.
- **Slow burn:** mô phỏng lỗi thấp hơn ngưỡng triệu chứng nhưng kéo dài. Xác nhận cảnh báo chậm phát hiện việc ngân sách bị tiêu thụ dần.
- **Lưu lượng thấp hoặc bằng không:** xác nhận phép tính không tạo burn rate giả và cảnh báo dữ liệu thiếu hoạt động riêng.
- **Phục hồi:** đưa hệ thống về bình thường, xác nhận alert resolve đúng và không tiếp tục paging do cửa sổ dài còn giữ dữ liệu lỗi cũ ngoài dự kiến.
- **Định tuyến và runbook:** xác nhận người nhận, mức độ, liên kết dashboard, hướng dẫn và cơ chế xác nhận/escalation.

Thực hiện diễn tập trong staging hoặc môi trường kiểm thử được kiểm soát. Không gây lỗi trên production chỉ để xác nhận cảnh báo nếu chưa có kế hoạch và phê duyệt phù hợp.

## 11. Những lỗi thiết kế thường gặp

- **Đồng nhất spike với vi phạm SLO:** một cửa sổ năm phút vượt ngưỡng không chứng minh toàn bộ kỳ 30 ngày đã không đạt. Ghi rõ đó là cảnh báo triệu chứng hay cảnh báo SLO.
- **Chỉ đo SLI cuối kỳ:** đội ngũ biết ngân sách đã hết sau khi sự cố tích lũy. Bổ sung cảnh báo burn rate trong kỳ.
- **Chỉ dùng ngưỡng lỗi tuyệt đối:** ngưỡng 5xx 5% có thể bỏ lỡ mức lỗi 0,3% kéo dài trong khi SLO chỉ cho phép 0,1%. Theo dõi burn rate.
- **Chỉ dùng burn rate:** một lỗi nghiêm trọng ở luồng trọng yếu có thể cần phản ứng ngay dù chưa tiêu thụ nhiều ngân sách. Duy trì cảnh báo triệu chứng có ý nghĩa.
- **Dùng một cửa sổ duy nhất:** cửa sổ ngắn nhạy với nhiễu; cửa sổ dài phản ứng chậm. Kết hợp nhiều cửa sổ và kiểm tra lưu lượng.
- **Nhầm burn rate với phần ngân sách đã dùng:** 10x là tốc độ, không phải đã dùng 10% ngân sách. Muốn tính phần đã dùng cần xét thời lượng và độ dài kỳ SLO.
- **Không chuẩn hóa mẫu số:** retry, bot, giao dịch bị hủy hoặc sự kiện đến trễ làm sai tỷ lệ lỗi và ngân sách.
- **Không cảnh báo dữ liệu bị mất:** không có mẫu không đồng nghĩa không có lỗi. Giám sát pipeline và nguồn đo SLI.
- **Đóng băng phát hành thiếu chính sách:** quyết định thay đổi rủi ro cần quy tắc đã thống nhất, có ngoại lệ và người phê duyệt.

## 12. Checklist trước khi đưa cảnh báo SLO vào vận hành

- [ ] SLI, định nghĩa sự kiện tốt/xấu và mẫu số được ghi rõ.
- [ ] SLO có mục tiêu và cửa sổ tuân thủ rõ ràng.
- [ ] Ngân sách lỗi được tính đúng theo loại SLI (sự kiện hoặc thời gian).
- [ ] Cảnh báo triệu chứng được phân biệt với cảnh báo burn rate và trạng thái SLO không đạt.
- [ ] Burn rate được tính bằng tỷ lệ lỗi quan sát chia cho tỷ lệ lỗi cho phép.
- [ ] Ngưỡng nhiều cửa sổ được hiệu chỉnh theo kỳ SLO và thời gian phản ứng.
- [ ] Có điều kiện lưu lượng tối thiểu, dữ liệu thiếu và độ trễ pipeline.
- [ ] Cảnh báo có owner, mức độ, dashboard, runbook và hành động đầu tiên.
- [ ] Có điều kiện resolve, kiểm thử fast burn, slow burn, spike ngắn và phục hồi.
- [ ] Chính sách sử dụng ngân sách lỗi cho phát hành và ưu tiên công việc đã được thống nhất.

### Bài tập vận dụng

Một API có SLO 99,9% trong 30 ngày. Tỷ lệ lỗi cho phép là 0,1%. Trong một giờ gần nhất, tỷ lệ lỗi là 1,44%; trong năm phút gần nhất, tỷ lệ lỗi cũng là 1,44%. Lưu lượng đủ lớn và dữ liệu đo đáng tin cậy.

Hãy trả lời:

1. Burn rate trong hai cửa sổ là bao nhiêu?
2. Nếu mức lỗi đó duy trì trong một giờ, khoảng bao nhiêu phần trăm ngân sách lỗi 30 ngày đã bị tiêu thụ?
3. Đây có phải bằng chứng SLO 30 ngày đã chính thức không đạt không?
4. Đội trực nên nhận loại cảnh báo nào và cần kiểm tra điều gì trước?

**Gợi ý đáp án:** Burn rate là 1,44% / 0,1% = 14,4x ở cả hai cửa sổ. Trong một giờ, phần ngân sách bị tiêu thụ xấp xỉ 14,4 × 1/720 = 0,02 = 2% của ngân sách 30 ngày. Điều này chưa tự chứng minh SLO 30 ngày đã không đạt; nó cho thấy tốc độ tiêu thụ rất nhanh và có nguy cơ đáng kể nếu kéo dài. Cảnh báo burn rate nhanh nên paging đội trực. Người trực kiểm tra phạm vi endpoint/khu vực, số yêu cầu lỗi, thay đổi gần đây, dependency và runbook để giảm thiểu, sau đó xác nhận phục hồi qua cả SLI và tín hiệu kỹ thuật.

## Kết luận

Ngưỡng tức thời cho biết triệu chứng đang xảy ra trong một cửa sổ ngắn; burn rate cho biết ngân sách lỗi đang bị tiêu thụ nhanh hay chậm so với SLO; trạng thái SLO chính thức được xác định trên cửa sổ tuân thủ đã định nghĩa. Dùng cả cảnh báo triệu chứng và cảnh báo nhiều cửa sổ theo burn rate để vừa phản ứng với tác động nghiêm trọng, vừa phát hiện suy giảm tích lũy. Chuẩn hóa SLI, mẫu số, lưu lượng và dữ liệu trước khi đặt ngưỡng, rồi kiểm thử từ phép đo tới người trực và điều kiện phục hồi.
