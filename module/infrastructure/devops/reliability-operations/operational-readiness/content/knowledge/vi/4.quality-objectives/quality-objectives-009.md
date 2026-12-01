# Chuyển mục tiêu chất lượng thành điều kiện nghiệm thu có thể kiểm chứng

Một dịch vụ được xem là sẵn sàng vận hành khi nhóm có thể chứng minh rằng dịch vụ đáp ứng những kỳ vọng quan trọng của người dùng và tổ chức trong điều kiện sử dụng đã xác định. Các mục tiêu như “phải nhanh”, “luôn sẵn sàng”, “chịu được giờ cao điểm” hoặc “khôi phục nhanh” thể hiện mong muốn đúng hướng, nhưng chưa đủ để quyết định một bản phát hành có đạt yêu cầu hay không. Muốn dùng chúng trong Operational Readiness Review (ORR), nhóm phải chuyển chúng thành điều kiện nghiệm thu có phạm vi, cách đo, ngưỡng, phương pháp kiểm chứng và bằng chứng rõ ràng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu chất lượng liên kết kỳ vọng của người dùng với SLI/SLO, năng lực hệ thống, khả năng phục hồi, quan sát, cảnh báo và quy trình vận hành. Bài học này trình bày cách hình thành mục tiêu chất lượng, viết tiêu chí nghiệm thu có thể kiểm tra, chọn phép đo và thử nghiệm phù hợp, xử lý ngoại lệ, rồi đưa kết quả vào quyết định readiness trước production.

## 1. Từ mong muốn chất lượng đến điều kiện nghiệm thu

Mục tiêu chất lượng mô tả kết quả mà dịch vụ cần đạt. Điều kiện nghiệm thu mô tả cách xác định kết quả đó có đạt hay không trong một phạm vi và điều kiện xác định. Hai phần phải liên kết với nhau: nếu mục tiêu nói về trải nghiệm người dùng nhưng tiêu chí chỉ kiểm tra trạng thái tiến trình, phép kiểm tra không chứng minh được điều cần bảo vệ.

Ví dụ, câu “trang thanh toán phải nhanh” chưa nêu người dùng thực hiện hành động nào, thời gian được đo ở đâu, tải ra sao hoặc bao nhiêu phần trăm yêu cầu cần đạt. Có thể chuyển thành một tiêu chí như: “Trong bài kiểm thử tải đại diện cho giờ cao điểm đã thống nhất, ít nhất 95% yêu cầu checkout hợp lệ hoàn tất trong không quá 800 ms ở lớp API được đo; tỷ lệ lỗi kỹ thuật không vượt quá ngưỡng đã duyệt; không có hàng đợi tăng liên tục sau khi tải ổn định.” Con số trong ví dụ chỉ minh họa cách viết. Ngưỡng thực tế phải được xác định từ yêu cầu người dùng, dữ liệu nền và năng lực của dịch vụ.

Một tiêu chí có thể kiểm chứng thường trả lời được các câu hỏi sau:

- **Đối tượng:** dịch vụ, thành phần, hành trình hoặc nhóm người dùng nào được đánh giá?
- **Kết quả chất lượng:** người dùng cần nhận được điều gì hoặc hệ thống cần duy trì thuộc tính nào?
- **Chỉ số hoặc quan sát:** đo bằng SLI, phép thử, kiểm tra cấu hình hay bằng chứng vận hành nào?
- **Điều kiện đo:** môi trường, phiên bản, tải, vùng, khoảng thời gian và các giả định nào được áp dụng?
- **Ngưỡng chấp nhận:** giá trị hoặc trạng thái nào được xem là đạt?
- **Phương pháp xác minh:** ai chạy phép thử, dùng nguồn dữ liệu nào và lưu kết quả ở đâu?
- **Trách nhiệm:** ai sở hữu mục tiêu, ai kiểm tra và ai quyết định khi không đạt?

```mermaid
flowchart TD
    A[Nhu cầu người dùng và yêu cầu kinh doanh] --> B[Thuộc tính chất lượng cần bảo vệ]
    B --> C[Mục tiêu chất lượng]
    C --> D[SLI, ngưỡng và điều kiện đo]
    D --> E[Điều kiện nghiệm thu]
    E --> F[Chọn phép thử hoặc cách quan sát]
    F --> G[Thu thập kết quả và bằng chứng]
    G --> H{Đạt tiêu chí?}
    H -->|Có| I[Ghi nhận đạt trong phạm vi đã thử]
    H -->|Không| J[Finding, khắc phục hoặc đánh giá rủi ro]
    J --> F
    I --> K[Đưa vào hồ sơ ORR và quyết định readiness]
```

Điều kiện nghiệm thu chỉ có ý nghĩa trong phạm vi đã ghi. Một bài kiểm thử thành công ở staging với tải thấp không tự chứng minh dịch vụ production chịu được đỉnh tải. Một phép đo trong một giờ không tự chứng minh SLO của cửa sổ 30 ngày. Kết luận phải phản ánh đúng dữ liệu đã thu thập.

## 2. Phân biệt các khái niệm liên quan

Nhóm cần dùng thuật ngữ nhất quán để tránh nhầm lẫn giữa kỳ vọng, phép đo, mục tiêu và quyết định nghiệm thu.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Quality attribute / thuộc tính chất lượng** | Khía cạnh chất lượng mà hệ thống cần có. | Availability, latency, security, durability, recoverability, operability. |
| **Quality objective / mục tiêu chất lượng** | Kết quả mong muốn cho một thuộc tính chất lượng trong bối cảnh xác định. | Người dùng có thể hoàn tất checkout nhanh và ổn định trong giờ cao điểm. |
| **Metric / phép đo** | Giá trị được ghi nhận từ hệ thống hoặc phép thử. | Thời gian phản hồi, tỷ lệ lỗi, thông lượng, độ sâu hàng đợi. |
| **SLI (Service Level Indicator)** | Chỉ số phản ánh một khía cạnh chất lượng dịch vụ mà người dùng quan tâm. | Tỷ lệ yêu cầu checkout hợp lệ hoàn tất thành công. |
| **SLO (Service Level Objective)** | Mục tiêu định lượng cho một SLI trong cửa sổ đo. | 99,9% yêu cầu checkout hợp lệ thành công trong cửa sổ 30 ngày. |
| **SLA (Service Level Agreement)** | Thỏa thuận dịch vụ với khách hàng hoặc bên liên quan, có thể kèm hệ quả khi vi phạm. | Cam kết mức khả dụng và điều khoản xử lý khi không đạt. |
| **Acceptance criterion / điều kiện nghiệm thu** | Điều kiện cụ thể dùng để kết luận một yêu cầu hoặc thay đổi được chấp nhận. | Bài thử ở tải xác định phải đạt p95 latency dưới ngưỡng và tỷ lệ lỗi dưới ngưỡng. |
| **Guardrail / giới hạn bảo vệ** | Ngưỡng hoặc quy tắc ngăn thay đổi gây tác động không chấp nhận được. | Không phát hành nếu error budget đã cạn theo chính sách đã duyệt. |
| **Baseline / đường cơ sở** | Trạng thái đo hoặc cấu hình dùng làm mốc so sánh. | p95 latency hiện tại trong điều kiện tải và phiên bản được ghi rõ. |

Quality objective có thể bao gồm nhiều SLI và nhiều điều kiện nghiệm thu. Ví dụ mục tiêu “checkout đáng tin cậy trong giờ cao điểm” có thể cần kiểm tra tỷ lệ thành công, độ trễ, thông lượng, mức bão hòa và hành vi khi phụ thuộc thanh toán chậm. Một chỉ số đơn lẻ hiếm khi mô tả toàn bộ chất lượng của hành trình.

SLO thường dùng để quản lý độ tin cậy trong vận hành theo một cửa sổ đo. Điều kiện nghiệm thu trước một lần phát hành có thể kiểm tra khả năng đạt SLO bằng thử nghiệm đại diện, nhưng không nên diễn giải một bài test ngắn như thể đã chứng minh toàn bộ cửa sổ SLO dài hạn. SLA là thỏa thuận với khách hàng hoặc bên liên quan; tiêu chí nghiệm thu nội bộ cần tính đến cam kết đó nhưng không tự động thay thế SLA.

## 3. Bắt đầu từ hành trình người dùng và tác động kinh doanh

Mục tiêu chất lượng nên bắt đầu từ điều người dùng cần hoàn thành. Với một cửa hàng trực tuyến, người dùng quan tâm đến việc tìm sản phẩm, đặt hàng, thanh toán và nhận xác nhận. Chỉ số CPU hoặc số pod đang chạy có thể giúp chẩn đoán, nhưng không trực tiếp chứng minh người dùng hoàn tất đơn hàng.

Để xác định mục tiêu, nhóm có thể thực hiện các bước sau:

1. Liệt kê hành trình người dùng và hoạt động kinh doanh quan trọng.
2. Xác định kết quả mà người dùng xem là thành công, thất bại hoặc chậm trễ.
3. Đánh giá tác động nếu kết quả đó suy giảm: số người dùng bị ảnh hưởng, doanh thu, dữ liệu, nghĩa vụ hoặc hoạt động liên quan.
4. Xác định thời điểm, khu vực, nhóm người dùng và điều kiện tải cần bảo vệ.
5. Chọn thuộc tính chất lượng phản ánh trực tiếp tác động đó.
6. Thống nhất ưu tiên giữa các mục tiêu khi chúng có thể xung đột, ví dụ độ trễ, chi phí và tính nhất quán.

| Hành trình | Kết quả người dùng mong đợi | Thuộc tính chất lượng liên quan | Ví dụ chỉ số |
|---|---|---|---|
| Đăng nhập | Truy cập tài khoản hợp lệ an toàn và nhanh. | Availability, latency, security. | Tỷ lệ đăng nhập thành công, p95 latency, tỷ lệ xác thực lỗi bất thường. |
| Tìm kiếm | Nhận kết quả liên quan trong thời gian chấp nhận được. | Latency, correctness, capacity. | p95 thời gian tìm kiếm, tỷ lệ truy vấn lỗi, số truy vấn/giây. |
| Checkout | Đơn hàng được tạo và trạng thái được xác nhận chính xác. | Availability, correctness, durability, latency. | Tỷ lệ checkout hoàn tất, tỷ lệ đơn trùng, p95 latency. |
| Xử lý thanh toán | Giao dịch có trạng thái rõ ràng và không bị ghi nhận sai. | Correctness, consistency, recoverability. | Tỷ lệ giao dịch ở trạng thái không xác định, số giao dịch đối soát lệch. |
| Tra cứu đơn hàng | Người dùng xem được trạng thái mới nhất theo cam kết. | Availability, freshness, latency. | Tỷ lệ truy vấn thành công, độ trễ cập nhật trạng thái. |

Không phải mọi thuộc tính đều cần một SLO riêng. Hãy ưu tiên các kết quả có tác động đáng kể và có thể đo hoặc xác minh. Các chỉ số kỹ thuật nội bộ vẫn hữu ích như tín hiệu chẩn đoán, nhưng cần liên kết chúng với kết quả người dùng hoặc rủi ro vận hành.

## 4. Viết mục tiêu chất lượng rõ ràng

Một mục tiêu tốt có đối tượng, kết quả, phạm vi và mức kỳ vọng đủ rõ để nhóm có thể chọn cách đo. Có thể dùng mẫu câu:

> Đối với **[dịch vụ/hành trình]**, trong **[điều kiện và phạm vi]**, hệ thống cần duy trì **[thuộc tính/kết quả chất lượng]** ở mức **[mục tiêu hoặc giới hạn]**, được đánh giá bằng **[chỉ số/phương pháp]** trong **[cửa sổ hoặc thời điểm]**.

Ví dụ:

- Đối với hành trình checkout hợp lệ, trong giờ cao điểm dự kiến, dịch vụ cần duy trì tỷ lệ giao dịch hoàn tất theo định nghĩa nghiệp vụ ở mức mục tiêu đã duyệt, đo trên telemetry production trong cửa sổ 30 ngày.
- Đối với API tra cứu đơn hàng, trong bài kiểm thử tải đại diện cho 1.500 yêu cầu/giây, p95 latency không vượt quá ngưỡng đã thống nhất và tỷ lệ lỗi kỹ thuật không vượt quá giới hạn.
- Đối với cơ sở dữ liệu đơn hàng, nhóm cần khôi phục dịch vụ trong RTO đã duyệt và giới hạn mất dữ liệu trong RPO đã duyệt, được chứng minh bằng restore test.

### Mục tiêu cần cụ thể nhưng không tạo độ chính xác giả

Đừng đặt con số chỉ vì nó dễ nhớ hoặc phổ biến trong một bài viết khác. Mục tiêu cần có căn cứ từ kỳ vọng người dùng, dữ liệu nền, kiến trúc, chi phí và mức độ rủi ro. Nếu chưa đủ dữ liệu để chọn ngưỡng, hãy ghi đây là giả định hoặc mục tiêu tạm thời, chỉ định người xác minh và xác định thời điểm cần hiệu chỉnh.

Một mục tiêu có thể là định lượng hoặc định tính có tiêu chí quan sát. Ví dụ, “không lưu token truy cập trong log” là điều kiện có thể xác minh bằng kiểm tra cấu hình logging và kiểm thử dữ liệu; không nhất thiết phải ép thành một tỷ lệ phần trăm. Với yêu cầu định tính, cần mô tả cách kiểm tra và tiêu chí kết luận.

### Xác định đơn vị, mẫu số và cửa sổ đo

Mỗi tỷ lệ phần trăm cần định nghĩa tử số và mẫu số. “99,9% thành công” phải trả lời: thành công của yêu cầu nào, yêu cầu không hợp lệ có bị loại trừ không, retry được tính ra sao, timeout từ bên ngoài được xử lý thế nào và khoảng thời gian đo là bao lâu. Nếu không thống nhất, các nhóm có thể tính ra những kết quả khác nhau từ cùng một hệ thống.

Với chỉ số độ trễ, cần nêu điểm bắt đầu và kết thúc của phép đo. Độ trễ từ gateway đến lúc trả response có thể khác độ trễ mà người dùng nhìn thấy trên trình duyệt. Với chỉ số dữ liệu, cần xác định thời điểm phát sinh, thời điểm ghi bền vững và thời điểm dữ liệu hiển thị cho người dùng.

## 5. Chọn chỉ số và ngưỡng phù hợp

Chỉ số cần phản ánh kết quả, có thể thu thập ổn định và có thể dẫn đến quyết định. Nhóm nên kết hợp các chỉ số người dùng với chỉ số hệ thống để vừa biết dịch vụ có đạt mục tiêu vừa hiểu nguyên nhân khi không đạt.

| Thuộc tính | Ví dụ SLI hoặc phép đo | Điều kiện cần định nghĩa |
|---|---|---|
| Availability | Tỷ lệ yêu cầu hợp lệ hoàn tất thành công. | Định nghĩa yêu cầu hợp lệ, thành công, lỗi và cửa sổ đo. |
| Latency | p50, p95 hoặc p99 thời gian phản hồi. | Điểm đo, loại yêu cầu, phân vị, tải và khoảng thời gian. |
| Throughput | Số yêu cầu hoặc giao dịch hoàn tất mỗi giây. | Đơn vị, loại công việc, mức tải và giới hạn phụ thuộc. |
| Correctness | Tỷ lệ kết quả nghiệp vụ đúng hoặc số sai lệch. | Quy tắc đúng, nguồn đối chiếu và cách xử lý trạng thái không xác định. |
| Durability | Tỷ lệ dữ liệu được ghi và đọc lại đúng theo yêu cầu. | Phạm vi dữ liệu, xác nhận ghi bền vững và kịch bản mất mát. |
| Freshness | Độ trễ từ khi dữ liệu phát sinh đến khi có thể sử dụng. | Mốc thời gian, độ trễ cho phép và cách xử lý dữ liệu đến muộn. |
| Capacity / saturation | CPU, bộ nhớ, connection pool, queue depth, tỷ lệ sử dụng giới hạn. | Tài nguyên, giới hạn, tải, thời gian duy trì và headroom. |
| Recoverability | Thời gian khôi phục và lượng dữ liệu có thể mất. | RTO, RPO, phạm vi phục hồi và kết quả diễn tập. |
| Operability | Khả năng phát hiện, chẩn đoán và thao tác an toàn. | Kiểm thử cảnh báo, quyền truy cập, runbook và thời gian thực hiện. |
| Security | Kết quả kiểm tra kiểm soát bảo mật có liên quan. | Mối đe dọa, phạm vi kiểm tra, mức nghiêm trọng và điều kiện ngoại lệ. |

### Ngưỡng mục tiêu, ngưỡng cảnh báo và ngưỡng nghiệm thu

Ba loại ngưỡng có thể liên quan nhưng không nhất thiết giống nhau:

- **Ngưỡng mục tiêu:** mức chất lượng mà dịch vụ hướng đến trong điều kiện hoạt động đã xác định, ví dụ SLO.
- **Ngưỡng cảnh báo:** điều kiện kích hoạt thông báo hoặc hành động khi chất lượng suy giảm hoặc có nguy cơ vi phạm mục tiêu.
- **Ngưỡng nghiệm thu:** điều kiện dùng để chấp nhận một thay đổi hoặc kết quả thử nghiệm trước khi chuyển giai đoạn.

Ví dụ, SLO có thể đánh giá tỷ lệ thành công trong 30 ngày; cảnh báo có thể phát hiện burn rate cao trong một cửa sổ ngắn; bài kiểm thử phát hành có thể yêu cầu tỷ lệ lỗi dưới một giới hạn trong một tải và thời gian thử xác định. Không nên dùng một bài test ngắn để tuyên bố SLO dài hạn đã được chứng minh.

### Dùng phân vị cho độ trễ

Độ trễ thường có phân bố lệch: phần lớn yêu cầu nhanh nhưng một nhóm nhỏ rất chậm. Giá trị trung bình có thể che khuất trải nghiệm của nhóm yêu cầu chậm. p95 là giá trị mà 95% quan sát không vượt quá; p99 mô tả phần đuôi chậm hơn. Khi đặt tiêu chí, cần chọn phân vị phù hợp với hành trình, cỡ mẫu và mức độ quan trọng của phần đuôi.

Ví dụ: “p95 dưới 700 ms” cần nêu rõ loại request, điểm đo, khoảng thời gian và tải. Nếu chỉ có vài chục mẫu, phân vị p99 có thể không ổn định. Kết quả cần kèm số lượng mẫu để reviewer hiểu mức tin cậy.

### Cân nhắc cỡ mẫu và tính đại diện

Một tỷ lệ cao trên số lượng rất ít yêu cầu có thể gây hiểu nhầm. Khi báo cáo tỷ lệ thành công, hãy ghi số yêu cầu thành công và tổng số yêu cầu được tính. Bài thử nghiệm cần đủ thời gian và số mẫu để quan sát hành vi, bao gồm giai đoạn khởi động, tải ổn định và giai đoạn giảm tải nếu có liên quan.

## 6. Chuyển mục tiêu thành điều kiện nghiệm thu

Một acceptance criterion tốt có thể được kiểm tra bởi người khác và cho kết luận nhất quán. Cần viết rõ điều kiện đầu vào, hành động hoặc tải được áp dụng, kết quả quan sát, ngưỡng đạt và cách lưu bằng chứng.

Mẫu tổng quát:

> **Trong [phạm vi/môi trường/phiên bản]**, khi **[điều kiện tải hoặc kịch bản]**, phép đo **[SLI/thuộc tính]** phải đạt **[ngưỡng]** trong **[thời gian/cửa sổ]**. Kết quả được lấy từ **[nguồn]**, thực hiện bởi **[owner]**, và được reviewer xác minh bằng **[bằng chứng]**. Nếu không đạt, **[hành động hoặc trạng thái]** được áp dụng.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Phạm vi | Đang kiểm tra phiên bản và môi trường nào? | Release candidate 2 của checkout trên staging có cấu hình tương đương production. |
| Điều kiện | Hệ thống được đặt trong tình huống nào? | Tải ổn định 1.000 yêu cầu checkout hợp lệ mỗi giây trong 30 phút. |
| Chỉ số | Đo điều gì và tại đâu? | p95 latency tại API gateway; tỷ lệ giao dịch hoàn tất theo kết quả nghiệp vụ. |
| Ngưỡng | Điều kiện đạt là gì? | p95 không vượt 700 ms; tỷ lệ lỗi kỹ thuật dưới giới hạn được phê duyệt. |
| Bằng chứng | Lưu gì để người khác kiểm tra? | Báo cáo load test, truy vấn metrics, cấu hình phiên bản và log lỗi đã che dữ liệu nhạy cảm. |
| Trách nhiệm | Ai thực hiện và ai xác nhận? | Performance test owner thực hiện; service owner và reviewer xác nhận. |
| Ngoại lệ | Khi nào phải dừng hoặc mở finding? | Vượt ngưỡng, thiếu dữ liệu, phụ thuộc lỗi hoặc môi trường không đại diện. |

### Điều kiện nghiệm thu theo Given–When–Then

Với hành vi có thể mô tả theo kịch bản, có thể dùng cấu trúc:

- **Given:** trạng thái ban đầu, cấu hình, phiên bản và dữ liệu thử.
- **When:** hành động, tải hoặc sự kiện được áp dụng.
- **Then:** kết quả quan sát được và ngưỡng cần đạt.

Ví dụ:

> **Given:** checkout chạy phiên bản RC trong môi trường kiểm thử có cấu hình phụ thuộc tương đương production theo các thuộc tính đã liệt kê.  
> **When:** bộ tải phát sinh lưu lượng đại diện cho giờ cao điểm đã thống nhất trong 30 phút ổn định.  
> **Then:** p95 latency không vượt ngưỡng nghiệm thu, tỷ lệ giao dịch hợp lệ hoàn tất đạt mục tiêu của bài test, hàng đợi không tăng liên tục và không có giao dịch trùng được ghi nhận.

Kịch bản cần mô tả dữ liệu và cách xác định giao dịch trùng. Cụm từ “tương đương production” phải được giải thích bằng cấu hình hoặc khác biệt cụ thể; không được dùng như một giả định không có bằng chứng.

## 7. Phương pháp kiểm chứng theo loại mục tiêu

Không có một phép thử duy nhất xác minh được mọi thuộc tính chất lượng. Chọn phương pháp phù hợp với câu hỏi, đồng thời ghi rõ phép thử chứng minh được điều gì và còn giới hạn nào.

| Mục tiêu | Phương pháp kiểm chứng | Bằng chứng đầu ra |
|---|---|---|
| Availability | Kiểm tra hành trình đầu-cuối, thử lỗi có kiểm soát, phân tích dữ liệu vận hành. | Tỷ lệ thành công, thời điểm lỗi, phạm vi và kết quả phục hồi. |
| Latency | Load test, kiểm thử theo hành trình, phân tích phân vị và trace. | Phân bố độ trễ, cỡ mẫu, tải, cấu hình và trace đại diện. |
| Throughput/capacity | Load test, stress test, soak test và kiểm tra giới hạn phụ thuộc. | Thông lượng đạt được, điểm bão hòa, lỗi, headroom và thời gian ổn định. |
| Correctness | Kiểm thử nghiệp vụ, đối soát dữ liệu, kiểm tra invariant và idempotency. | Kết quả so sánh, số sai lệch, cách xử lý trường hợp lỗi hoặc retry. |
| Durability | Kiểm tra ghi/đọc, failover, phục hồi và xác minh tính toàn vẹn. | Bản ghi kiểm thử, kết quả đối chiếu và phạm vi dữ liệu. |
| Recoverability | Restore test, diễn tập failover, thử quy trình khôi phục. | RTO/RPO thực tế, bước thao tác, vấn đề phát hiện và kết quả kiểm tra dữ liệu. |
| Observability | Tạo tình huống suy giảm có kiểm soát, truy vết và kiểm tra dashboard. | Alert delivery, metrics/logs/traces và khả năng chẩn đoán của người trực. |
| Operability | Diễn tập runbook, kiểm tra quyền truy cập và quy trình escalation. | Biên bản diễn tập, thời gian thực hiện, lỗi hướng dẫn và xác nhận owner. |
| Security | Kiểm thử kiểm soát, rà soát cấu hình và xác minh phát hiện theo phạm vi được duyệt. | Báo cáo, mức độ, ngoại lệ và bằng chứng khắc phục. |

### Kiểm thử tải và năng lực

Load test kiểm tra hệ thống dưới mức tải dự kiến hoặc mục tiêu. Stress test tìm giới hạn và cách suy giảm khi vượt tải. Soak test duy trì tải trong thời gian dài để phát hiện vấn đề tích lũy như rò rỉ bộ nhớ hoặc hàng đợi tăng. Các bài thử cần ghi rõ loại tải, phân bố request, dữ liệu, thời lượng, số người dùng hoặc tốc độ request, cấu hình tài nguyên và trạng thái phụ thuộc.

Kết quả không chỉ gồm thông lượng tối đa. Cần xem latency, error rate, saturation, queue depth, connection pool, tài nguyên và thời gian phục hồi sau khi giảm tải. Một hệ thống đạt throughput nhưng độ trễ tăng mất kiểm soát hoặc queue không giảm có thể chưa đạt mục tiêu vận hành.

### Kiểm chứng khả năng phục hồi

RTO (Recovery Time Objective) là mục tiêu thời gian khôi phục; RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian. Tiêu chí nghiệm thu cần ghi rõ điểm bắt đầu và kết thúc khi đo RTO, cách xác định điểm dữ liệu cuối cùng có thể khôi phục, loại lỗi được thử và phạm vi dữ liệu.

Ví dụ, “khôi phục trong 60 phút” phải xác định thời điểm bắt đầu tính khi nào: khi lỗi được phát hiện, khi quyết định kích hoạt phục hồi hay khi hệ thống ngừng cung cấp chức năng. Cần xác định thời điểm dịch vụ được xem là phục hồi: tiến trình đã chạy, health check thành công hay hành trình người dùng đã hoạt động và dữ liệu được xác minh. Nếu không định nghĩa, kết quả RTO không thể so sánh.

### Kiểm chứng vận hành

Runbook và cảnh báo có thể được nghiệm thu bằng diễn tập. Tạo một tình huống có kiểm soát, xác nhận cảnh báo đến đúng người, người trực mở được dashboard, tìm được runbook, có quyền thực hiện bước cần thiết và xác minh kết quả. Ghi lại thời gian, điểm bị chặn, quyền còn thiếu và nội dung hướng dẫn cần sửa.

## 8. Ví dụ xuyên suốt: chuyển mục tiêu checkout thành tiêu chí nghiệm thu

Giả sử một dịch vụ thương mại điện tử chuẩn bị đưa phiên bản mới của checkout vào production. Mục tiêu kinh doanh là người dùng có thể tạo đơn hàng trong giờ cao điểm, trạng thái đơn chính xác và giao dịch không bị ghi nhận trùng khi nhà cung cấp thanh toán phản hồi chậm.

### Bước 1: Xác định mục tiêu

Nhóm thống nhất ba kết quả quan trọng:

- Người dùng hợp lệ có thể hoàn tất checkout.
- Phần lớn yêu cầu phản hồi trong thời gian chấp nhận được ở tải cao điểm.
- Khi nhà cung cấp thanh toán chậm hoặc timeout, hệ thống giữ trạng thái giao dịch nhất quán và không tạo đơn hoặc giao dịch trùng.

### Bước 2: Chọn chỉ số và điều kiện đo

| Mục tiêu | SLI / phép đo | Điều kiện đo cần ghi |
|---|---|---|
| Hoàn tất checkout | Tỷ lệ yêu cầu checkout hợp lệ dẫn đến đơn hàng được ghi nhận thành công. | Định nghĩa hợp lệ, thành công, retry, timeout và cửa sổ đo. |
| Phản hồi nhanh | p95 latency của API checkout và thời gian hoàn tất hành trình. | Điểm bắt đầu/kết thúc, loại request, tải và cỡ mẫu. |
| Không tạo giao dịch trùng | Số đơn/giao dịch trùng trong bộ tình huống retry và timeout. | Khóa idempotency, dữ liệu thử, cách đối soát và điều kiện xác định trùng. |
| Chịu được giờ cao điểm | Throughput, error rate, saturation và queue depth. | Mẫu tải, thời lượng, cấu hình, phụ thuộc và headroom. |
| Có thể xử lý suy giảm | Thời gian phát hiện, định tuyến cảnh báo và khả năng làm theo runbook. | Kịch bản lỗi, lịch trực, quyền truy cập và kết quả diễn tập. |

### Bước 3: Viết tiêu chí nghiệm thu mẫu

| ID | Điều kiện nghiệm thu | Phương pháp và bằng chứng |
|---|---|---|
| AC-CHK-01 | Trong bài test với tải và cấu hình đã duyệt, tỷ lệ checkout hợp lệ hoàn tất phải đạt ngưỡng nghiệm thu đã thống nhất. | Báo cáo load test, định nghĩa SLI, dữ liệu request và kết quả nghiệp vụ. |
| AC-CHK-02 | p95 latency tại điểm đo đã xác định không vượt ngưỡng trong giai đoạn tải ổn định. | Phân bố latency, cỡ mẫu, cấu hình và metrics/traces. |
| AC-CHK-03 | Khi gửi lại cùng yêu cầu với cùng idempotency key sau timeout, hệ thống không tạo thêm đơn hoặc giao dịch thứ hai. | Bộ kiểm thử retry/timeout, dữ liệu đối soát và log đã che thông tin nhạy cảm. |
| AC-CHK-04 | Khi phụ thuộc thanh toán chậm, queue depth và retry rate vẫn trong giới hạn; hệ thống trả trạng thái có thể hiểu và có cách xử lý tiếp theo. | Fault injection có kiểm soát, dashboard, kết quả thử và mô tả giới hạn. |
| AC-CHK-05 | Cảnh báo về suy giảm checkout đến đúng lịch trực; người trực có thể theo runbook đến bước xác minh trạng thái giao dịch. | Bản ghi alert test, lịch trực, runbook và biên bản diễn tập. |

Các tiêu chí trên cần được hoàn thiện bằng ngưỡng số đã được chủ sở hữu và reviewer phê duyệt. Nếu chưa có ngưỡng, nhóm phải xác định dữ liệu nền và người quyết định trước khi dùng tiêu chí làm cổng nghiệm thu. Không tự điền các giá trị mẫu vào production như một chuẩn mặc định.

### Bước 4: Đánh giá kết quả và giới hạn

Giả sử load test đạt throughput yêu cầu và p95 latency trong ngưỡng, nhưng thử timeout cho thấy một số giao dịch rơi vào trạng thái không xác định. Nhóm không thể kết luận toàn bộ mục tiêu checkout đã đạt chỉ dựa trên kết quả tải. Cần làm rõ trạng thái giao dịch, cơ chế đối soát và hành động khi phản hồi từ nhà cung cấp không đến. Nếu không có bằng chứng rằng retry an toàn, đây là khoảng trống ảnh hưởng đến tính đúng đắn nghiệp vụ và cần được xử lý như finding hoặc rủi ro có thẩm quyền chấp nhận.

## 9. Xử lý khi tiêu chí không đạt hoặc chưa thể đo

Kết quả nghiệm thu có thể thuộc một trong các trạng thái sau:

- **Pass:** phép kiểm tra phù hợp đã được thực hiện, bằng chứng đầy đủ và ngưỡng được đáp ứng trong phạm vi xác định.
- **Fail:** kết quả vi phạm ngưỡng hoặc hành vi yêu cầu; cần ghi finding và hành động khắc phục.
- **Inconclusive:** thiếu mẫu, dữ liệu, quyền truy cập, điều kiện thử hoặc kết quả nhất quán để đưa ra kết luận.
- **Not applicable:** tiêu chí không áp dụng với dịch vụ trong phạm vi đã thống nhất và có lý do cùng người xác nhận.
- **Accepted risk / exception:** có rủi ro hoặc ngoại lệ được người có thẩm quyền chấp nhận theo phạm vi, thời hạn và biện pháp giảm thiểu cụ thể.

`Inconclusive` không đồng nghĩa với `Pass`. Nếu phép thử không đủ đại diện hoặc dữ liệu thiếu, cần ghi rõ điều chưa thể kết luận và cách bổ sung. `Not applicable` cũng cần có lý do; không nên dùng để loại bỏ tiêu chí khó đáp ứng.

### Ghi nhận kết quả không đạt

Một finding nên nêu:

1. Mã tiêu chí và mục tiêu chất lượng liên quan.
2. Kết quả thực tế, ngưỡng yêu cầu và bằng chứng nguồn.
3. Phạm vi, môi trường, phiên bản, tải và giới hạn của phép thử.
4. Tác động có thể xảy ra đối với người dùng hoặc vận hành.
5. Mức độ ưu tiên và lý do đánh giá.
6. Hành động khắc phục, owner và thời hạn.
7. Phép thử lại hoặc bằng chứng cần có để đóng.
8. Quyết định chấp nhận rủi ro nếu tiếp tục trong khi finding còn mở.

Nếu mục tiêu chất lượng không thể đo vì thiếu telemetry, đó là vấn đề về khả năng quan sát và cần được xử lý. Nếu không có cách đo trực tiếp nhưng có thể kiểm chứng qua thử nghiệm hoặc kiểm tra thủ công, hãy ghi rõ phương pháp và tần suất. Nếu mục tiêu chưa có cơ sở để đặt ngưỡng, cần đánh dấu là giả định cần xác minh thay vì tạo ra con số tùy ý.

### Thay đổi mục tiêu hoặc ngưỡng

Ngưỡng có thể được điều chỉnh khi có dữ liệu mới, kiến trúc thay đổi hoặc nhu cầu kinh doanh thay đổi. Mọi thay đổi cần ghi lý do, người phê duyệt, ngày hiệu lực, tác động đến SLI/SLO, cảnh báo, kiểm thử và cam kết với khách hàng. Không nên nới ngưỡng sau khi một bài test thất bại chỉ để đổi kết quả sang Pass mà không có phân tích và phê duyệt.

## 10. Đưa điều kiện nghiệm thu vào ORR

Trước ORR, service owner và facilitator nên tổng hợp mục tiêu, điều kiện nghiệm thu, phương pháp kiểm tra và kết quả thành một ma trận truy vết. Reviewer phải có thể đi từ mục tiêu đến chỉ số, từ chỉ số đến bằng chứng, rồi từ kết quả đến finding hoặc quyết định.

| Quality objective ID | Điều kiện nghiệm thu ID | SLI / phương pháp | Bằng chứng | Kết quả | Owner / finding |
|---|---|---|---|---|---|
| QO-AV-01 | AC-AV-01 | Tỷ lệ yêu cầu hợp lệ thành công | Dashboard và truy vấn | Pass / Fail / Inconclusive | SLO owner; mã finding nếu có |
| QO-LAT-01 | AC-LAT-01 | p95 latency trong load test | Báo cáo và metrics | Pass / Fail / Inconclusive | Performance owner |
| QO-REC-01 | AC-REC-01 | Restore test so với RTO/RPO | Biên bản diễn tập | Pass / Fail / Inconclusive | Recovery owner |
| QO-OPS-01 | AC-OPS-01 | Alert routing và runbook exercise | Alert test và biên bản | Pass / Fail / Inconclusive | Operations owner |

Ma trận cần liên kết tới nguồn bằng chứng cụ thể, không chỉ ghi “dashboard” hoặc “test report”. Reviewer cần biết dashboard nào, truy vấn nào, khoảng thời gian nào, báo cáo của phiên bản nào và ai xác minh. Khi có ngoại lệ, ghi người chấp nhận và điều kiện xem xét lại.

### Cổng quyết định

Tổ chức có thể định nghĩa các trạng thái readiness riêng. Một cách phân loại tham khảo:

- **Ready:** các tiêu chí trọng yếu đạt và có bằng chứng đủ tin cậy; trách nhiệm vận hành đã rõ.
- **Ready with actions:** còn hành động có giới hạn, đã có owner, hạn, biện pháp giảm thiểu và quyết định chấp nhận phù hợp.
- **Not ready:** còn tiêu chí trọng yếu không đạt hoặc chưa thể kết luận, có thể gây rủi ro không chấp nhận được.

Quyết định cuối cùng thuộc người có thẩm quyền theo quy trình của tổ chức. Một mục tiêu đạt trong bài test không tự động bảo đảm phát hành an toàn nếu còn finding trọng yếu về bảo mật, dữ liệu, phụ thuộc hoặc ứng phó sự cố. Ngược lại, không phải mọi sai lệch nhỏ đều buộc phải dừng; cần xem tác động, phạm vi, biện pháp giảm thiểu và thẩm quyền chấp nhận.

## 11. Những lỗi thường gặp khi đặt mục tiêu và tiêu chí

**Mục tiêu dùng từ mơ hồ.** “Nhanh”, “ổn định”, “an toàn” hoặc “đủ tải” không cho biết cách nghiệm thu. Hãy nêu kết quả, phạm vi và phương pháp kiểm tra.

**Chọn chỉ số dễ đo nhưng không phản ánh người dùng.** CPU thấp hoặc health check xanh không chứng minh giao dịch hoàn tất. Hãy bắt đầu từ hành trình người dùng rồi chọn chỉ số tương ứng.

**Không định nghĩa tử số, mẫu số hoặc điểm đo.** Hai dashboard có thể báo tỷ lệ khác nhau. Hãy định nghĩa phép đo, ngoại lệ, retry và nguồn dữ liệu.

**Chỉ dùng giá trị trung bình cho độ trễ.** Trung bình có thể che giấu phần đuôi chậm. Hãy xem phân vị và cỡ mẫu phù hợp.

**Dùng một bài test ngắn để khẳng định SLO dài hạn.** Thử nghiệm trước phát hành chứng minh hành vi trong điều kiện thử. SLO dài hạn cần dữ liệu trong cửa sổ tương ứng.

**Không ghi điều kiện thử.** Kết quả tải không có cấu hình, thời lượng, mẫu tải hoặc phiên bản sẽ khó tái lập và khó so sánh.

**Đặt ngưỡng theo thói quen hoặc sao chép dịch vụ khác.** Ngưỡng phải dựa trên nhu cầu, dữ liệu nền, kiến trúc và mức độ rủi ro của dịch vụ.

**Bỏ qua chỉ số đúng đắn dữ liệu.** Tỷ lệ request thành công cao vẫn có thể đi kèm đơn hàng trùng hoặc trạng thái giao dịch sai. Cần kiểm tra kết quả nghiệp vụ và đối soát.

**Không định nghĩa điều kiện đóng finding.** “Đã sửa” không đủ. Cần phép thử lại hoặc bằng chứng xác nhận tiêu chí đã đạt.

**Điều chỉnh tiêu chí sau khi thất bại mà không lưu quyết định.** Thay đổi ngưỡng cần lý do, phân tích tác động và người phê duyệt.

## 12. Checklist thực hành

Trước khi đưa một mục tiêu chất lượng vào hồ sơ ORR, hãy kiểm tra:

- [ ] Mục tiêu bắt nguồn từ hành trình người dùng hoặc rủi ro kinh doanh cụ thể.
- [ ] Thuộc tính chất lượng và kết quả mong đợi đã được mô tả rõ.
- [ ] SLI hoặc phương pháp kiểm tra phản ánh đúng kết quả cần bảo vệ.
- [ ] Định nghĩa chỉ số, đơn vị, tử số/mẫu số và điểm đo đã thống nhất.
- [ ] Phạm vi, phiên bản, môi trường, tải, vùng và cửa sổ đo đã ghi rõ.
- [ ] Ngưỡng nghiệm thu có căn cứ và có người phê duyệt.
- [ ] Phương pháp thử hoặc quan sát phù hợp với mục tiêu.
- [ ] Bằng chứng có nguồn, thời điểm, cỡ mẫu và giới hạn cần thiết.
- [ ] Có owner thực hiện, reviewer xác minh và decision owner khi cần.
- [ ] Kết quả Pass/Fail/Inconclusive/Not applicable được phân biệt rõ.
- [ ] Finding có tác động, owner, hạn và điều kiện đóng.
- [ ] Ngoại lệ hoặc risk acceptance có thẩm quyền, phạm vi và thời hạn xem xét.

Khi áp dụng checklist, hãy giữ mối liên hệ xuyên suốt từ mục tiêu chất lượng đến bằng chứng và quyết định. Mục tiêu chỉ trở thành công cụ quản lý readiness khi mọi người hiểu cùng một điều cần đạt, biết cách kiểm chứng và có thể giải thích kết quả bằng dữ liệu. Khi dịch vụ thay đổi về kiến trúc, tải, hành trình người dùng hoặc phụ thuộc, nhóm cần xem lại mục tiêu và tiêu chí liên quan để chúng tiếp tục đại diện cho chất lượng mà dịch vụ phải cung cấp.
