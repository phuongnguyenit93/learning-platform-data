# Đánh giá năng lực vận hành, nguồn lực và ngân sách

Một kiến trúc dữ liệu có thể đáp ứng tốt trên bản thiết kế nhưng không phù hợp với nhóm phải vận hành nó. Hệ thống cần được theo dõi, cập nhật, khôi phục, xử lý dữ liệu đến muộn và hỗ trợ người dùng. Những công việc này tiếp tục tồn tại sau khi pipeline đầu tiên chạy thành công.

Đánh giá nguồn lực và ngân sách vì thế cần trả lời đồng thời ba câu hỏi: tổ chức có thể vận hành mức phức tạp nào, có đủ công suất con người và hệ thống cho nhu cầu dự kiến không, và tổng chi phí có nằm trong phạm vi được chấp nhận không. Đây là cơ sở để chọn kho dữ liệu, lakehouse, luồng theo lô hoặc liên tục, dbt, Spark và các công cụ DataOps phù hợp.

Sau bài học, bạn có thể:

- Đánh giá năng lực vận hành bằng bằng chứng và các tình huống thực tế.
- Phân biệt số người danh nghĩa với công suất khả dụng để phát triển sản phẩm.
- Ước lượng tài nguyên từ tải công việc và mục tiêu phục vụ.
- Lập mô hình tổng chi phí, tránh bỏ sót hoặc tính trùng khoản mục.
- Phân tích kịch bản tăng tải, chạy lại và sự cố.
- Chuyển kết quả đánh giá thành phạm vi triển khai cùng điều kiện vận hành rõ ràng.

## 1. Đánh giá trước khi cam kết mức phục vụ

Giả sử người dùng muốn một dashboard cập nhật trong năm phút, sẵn sàng mọi ngày và có lịch sử 24 tháng. Nhóm hiện có thể chỉ đủ kinh nghiệm với pipeline theo lô, chưa có lịch trực ngoài giờ và chưa thử phục hồi một luồng liên tục.

Yêu cầu có thể tạo ra giá trị, nhưng chưa thể được xem là một cam kết vận hành khả thi. Cần làm rõ:

- Mức độ nhanh và sẵn sàng đó hỗ trợ quyết định nào?
- Sự cố lúc nửa đêm có cần xử lý ngay không?
- Dữ liệu và trạng thái xử lý có thể đọc lại hoặc khôi phục ra sao?
- Ai chịu trách nhiệm khi người dùng không nhận được kết quả?
- Tổ chức có sẵn sàng đầu tư vào con người, công cụ và vận hành cần thiết không?

Nếu chưa có câu trả lời, các phương án có thể gồm giảm phạm vi ban đầu, thay đổi mức phục vụ, dùng dịch vụ được quản lý phù hợp, đào tạo hoặc bổ sung năng lực. Việc chọn cần dựa trên giá trị của yêu cầu và bằng chứng về khả năng thực hiện.

## 2. Phân biệt bốn loại nguồn lực

| Loại nguồn lực | Nội dung | Câu hỏi đánh giá |
| --- | --- | --- |
| Con người | Kỹ năng, thời gian, người thay thế, quyền quyết định | Có ai làm được và có thời gian thực hiện không? |
| Hạ tầng | Tính toán, bộ nhớ, lưu trữ, mạng, môi trường | Có đủ tài nguyên trong tải bình thường và tải cao điểm không? |
| Năng lực tổ chức | Quy trình thay đổi, hỗ trợ, quản trị, phối hợp với nguồn | Có thể đưa thay đổi vào sử dụng và xử lý sự cố có kiểm soát không? |
| Ngân sách | Xây dựng ban đầu, chi phí định kỳ, dự phòng | Có đủ tiền cho cả tạo mới lẫn vận hành vòng đời không? |

Các loại nguồn lực ảnh hưởng lẫn nhau. Giảm chi phí hạ tầng bằng một giải pháp tự quản có thể làm tăng công việc vận hành. Dùng dịch vụ được quản lý có thể giảm một số nhiệm vụ nhưng vẫn cần thiết kế dữ liệu, quyền, quan sát và kiểm soát chi phí.

Không nên dùng một con số ngân sách để che lấp thiếu hụt kỹ năng hoặc một danh sách kỹ năng để bỏ qua công suất thực tế của đội ngũ.

## 3. Khảo sát mô hình vận hành hiện tại

Trước khi đánh giá công nghệ mới, hãy mô tả cách nền tảng đang được vận hành:

- Ai sở hữu từng pipeline, bảng phục vụ và công cụ dùng chung?
- Hỗ trợ trong giờ làm việc hay có phản ứng ngoài giờ?
- Người dùng báo vấn đề qua đâu và ai phân loại?
- Ai có quyền triển khai, thay đổi cấu hình và phục hồi?
- Khi nguồn đổi schema hoặc giao dữ liệu chậm, nhóm nào phối hợp?
- Có lịch sử sự cố, thời gian phục hồi và khối lượng công việc thủ công không?
- Có quy trình kiểm tra và phê duyệt thay đổi phù hợp với phạm vi hệ thống không?

Nên dùng những hiện vật có thể kiểm tra: danh sách chủ sở hữu, runbook, lịch trực, nhật ký sự cố, cấu hình giám sát, lịch sử triển khai và kết quả thử phục hồi. Phát biểu “nhóm có thể xử lý” cần được đối chiếu với việc nhóm đã từng thực hiện hoặc có kế hoạch thực hiện cụ thể.

### 3.1. Mức hỗ trợ cần được tách khỏi mức sẵn sàng

Một hệ thống có thể chạy liên tục nhưng nhóm chỉ hỗ trợ trong giờ làm việc. Điều này khác với cam kết có người phản ứng ngay khi xảy ra lỗi ngoài giờ.

Cũng cần phân biệt:

- **Thời gian phản ứng:** bao lâu thì có người tiếp nhận và xử lý vấn đề?
- **Thời gian khôi phục:** bao lâu thì chức năng hoặc dữ liệu cần thiết được phục hồi trong phạm vi cam kết?
- **Mức sẵn sàng của giao diện:** người dùng có truy cập được dịch vụ không?
- **Mức sẵn sàng của dữ liệu:** kết quả có đủ mới, đầy đủ và dùng được không?

Một dashboard vẫn mở được trong lúc pipeline ngừng cập nhật không có nghĩa là nhu cầu dữ liệu đã được đáp ứng.

## 4. Lập ma trận năng lực theo công việc cần làm

Không nên đánh giá nhóm chỉ bằng số năm kinh nghiệm hoặc danh sách công cụ đã sử dụng. Nên đánh giá từng năng lực bằng nhiệm vụ thực tế.

Có thể dùng thang tham khảo:

- **0 — chưa có:** chưa có người hoặc chưa có bằng chứng thực hiện.
- **1 — có hỗ trợ:** thực hiện được khi có hướng dẫn hoặc người hỗ trợ.
- **2 — độc lập:** thực hiện được công việc thông thường và xử lý tình huống đã biết.
- **3 — làm chủ:** thiết kế, xử lý tình huống phức tạp và hướng dẫn người khác.

Đây là thang nội bộ minh họa, không phải chuẩn chứng nhận nghề nghiệp.

| Năng lực | Bằng chứng cần xem | Rủi ro nếu thiếu |
| --- | --- | --- |
| Thu thập theo lô hoặc tăng dần | Lần nạp, checkpoint, xử lý đọc lại | Mất hoặc trùng dữ liệu |
| Xử lý CDC hoặc luồng liên tục | Phục hồi trạng thái, xử lý phiên bản, dữ liệu đến muộn | Sai trạng thái và khó khôi phục |
| Kho dữ liệu hoặc lakehouse | Thiết kế bảng, tối ưu truy cập, quản lý dữ liệu | Chi phí cao, dữ liệu khó sử dụng |
| Mô hình và kiểm tra dữ liệu | Grain, định nghĩa, kiểm thử, đối soát | Kết quả sai nhưng tác vụ vẫn thành công |
| Điều phối và triển khai | Phụ thuộc, thử lại, quản lý phiên bản, môi trường | Thay đổi thiếu kiểm soát |
| Bảo mật và quản trị | Phân quyền, quản lý bí mật, metadata | Truy cập không phù hợp, thiếu trách nhiệm |
| Quan sát và xử lý sự cố | Cảnh báo có người nhận, runbook, lịch sử khôi phục | Phát hiện muộn, phụ thuộc một cá nhân |
| Quản lý chi phí | Theo dõi sử dụng, gắn chi phí, xử lý bất thường | Vượt ngân sách khó giải thích |

### 4.1. Xem cả độ phủ người thay thế

Nếu chỉ một người biết phục hồi pipeline quan trọng, hệ thống có điểm phụ thuộc vào cá nhân đó. Trong một nhóm, mục tiêu tham khảo có thể là có ít nhất hai người đủ khả năng xử lý những nhiệm vụ quan trọng, nhưng mức cần thiết phải phù hợp phạm vi và mô hình hỗ trợ.

Không thể giải quyết thiếu người thay thế chỉ bằng một tài liệu chưa ai khác từng làm theo. Một bài diễn tập có người thứ hai thực hiện runbook thường cho bằng chứng rõ hơn về khả năng bàn giao.

### 4.2. Không cộng điểm để bỏ qua khoảng trống quan trọng

Một nhóm rất giỏi SQL nhưng chưa có khả năng phục hồi luồng trạng thái không thể được coi là sẵn sàng vận hành luồng chỉ nhờ điểm trung bình cao. Có những năng lực là điều kiện bắt buộc của kiến trúc hoặc mức phục vụ đã chọn.

Nên xác định năng lực tối thiểu cho từng phương án, sau đó ghi khoảng trống, hành động khắc phục, người phụ trách và thời điểm cần hoàn tất.

## 5. Tính công suất nhân sự khả dụng

Số lượng nhân sự không đồng nghĩa với lượng thời gian có thể dùng để xây tính năng. Cần tính cả công việc đang diễn ra, hỗ trợ người dùng, bảo trì, họp, nghỉ và dự phòng.

Một mô hình đơn giản:

```text
Công suất cho công việc mới
    = tổng thời gian được phân bổ
      - công việc phối hợp và quản lý
      - vận hành thường xuyên
      - nghĩa vụ khác đã cam kết
      - phần dự phòng được giữ lại
```

Các khoản phải được định nghĩa để không bị trừ hai lần. Nếu thời gian nghỉ đã được loại khỏi tổng thời gian được phân bổ, không trừ lại ở một mục khác.

### 5.1. Ví dụ công suất một tháng

Giả sử một nhóm có ba kỹ sư, mỗi người được phân bổ 160 giờ cho tháng kế hoạch. Đây là giả định tính toán, không phải chuẩn thời giờ làm việc áp dụng chung.

| Khoản mục | Giờ trong tháng |
| --- | ---: |
| Tổng thời gian được phân bổ: 3 × 160 | 480 |
| Phối hợp, họp và công việc quản lý | -80 |
| Vận hành thường xuyên, hỗ trợ và bảo trì | -120 |
| Dự phòng cho công việc phát sinh | -60 |
| Còn lại cho công việc phát triển đã lập kế hoạch | 220 |

Nếu phạm vi mới được ước lượng cần 300 giờ trong tháng đó, kế hoạch thiếu 80 giờ. Các lựa chọn gồm giảm phạm vi, dời lịch, giảm công việc khác bằng cải tiến có cơ sở hoặc bổ sung nguồn lực phù hợp. Không nên mặc định phần thiếu sẽ được giải quyết bằng làm thêm.

Ước lượng cũng cần phản ánh kỹ năng. 220 giờ của cả nhóm không có nghĩa là có 220 giờ của người duy nhất biết xử lý một nhiệm vụ chuyên sâu. Các nhiệm vụ phụ thuộc tuần tự và thời gian chờ từ nhóm nguồn cũng ảnh hưởng đến lịch hoàn thành.

### 5.2. Đánh giá công việc vận hành lặp lại

Hãy ghi các hoạt động như sửa tệp thủ công, chạy lại pipeline, cấp quyền, giải thích số liệu và xử lý cảnh báo không có giá trị. Đây là nguồn dữ liệu để quyết định đầu tư tự động hóa hoặc cải thiện mô hình.

Một công việc mất hai giờ mỗi ngày có thể đáng được ưu tiên giảm trước khi thêm một nền tảng mới. Tuy vậy, cần kiểm tra cả tần suất, mức độ gián đoạn và khả năng tự động hóa; không phải mọi việc lặp lại đều nên được tự động hóa ngay.

## 6. Đánh giá khả năng hỗ trợ ngoài giờ

Hỗ trợ liên tục cần mô hình phân ca hoặc trực phù hợp, người thay thế, quy trình chuyển cấp và cách bảo đảm người trực có quyền cùng thông tin để hành động. Không thể suy ra mô hình này chỉ từ việc có ba tài khoản quản trị.

Cần xác định:

- Loại sự cố nào thực sự cần phản ứng ngoài giờ.
- Sản phẩm nào quan trọng nhất và sản phẩm nào có thể chờ.
- Điều kiện cảnh báo, mức ưu tiên và đầu mối nhận.
- Hành động người trực được phép thực hiện.
- Khi nào cần nhóm nguồn, bảo mật hoặc bên cung cấp hỗ trợ.
- Cách bàn giao và ghi nhận thông tin sau sự cố.

Số giờ phủ một tuần là đầu vào cho kế hoạch nhân sự, nhưng không nên lấy số giờ chia cho giờ làm việc rồi coi đó là đủ số người. Còn phải xét nghỉ, đào tạo, dự phòng, tải sự cố và khác biệt giữa trực sẵn sàng với làm việc liên tục.

Đối với nhóm nhỏ chưa có độ phủ phù hợp, có thể giới hạn hỗ trợ cho những sản phẩm quan trọng nhất hoặc đặt rõ thời gian phản ứng. Cam kết phải tương ứng với mô hình đã được bố trí.

## 7. Ước lượng tài nguyên từ tải công việc

Trước khi tính giá, cần biết những đại lượng tạo ra chi phí. Đừng chỉ ghi “có nhiều dữ liệu”.

| Đại lượng tải | Ví dụ thông tin cần thu thập | Ảnh hưởng |
| --- | --- | --- |
| Khối lượng đầu vào | Bản ghi hoặc byte mỗi ngày, trung bình và cao điểm | Thu thập, truyền, lưu trữ, xử lý |
| Tốc độ thay đổi | Số cập nhật, xóa, sự kiện gửi lại | Chi phí ghi, duy trì trạng thái |
| Phạm vi lịch sử | Khoảng giữ dữ liệu ở từng lớp | Dung lượng, tái xử lý |
| Tính toán | Số tác vụ, thời lượng, quy mô tài nguyên | Chi phí xử lý và cửa sổ hoàn tất |
| Truy vấn | Kiểu truy vấn, mức đồng thời, dữ liệu đọc | Lớp cung cấp và khả năng đáp ứng |
| Dữ liệu đến muộn và backfill | Phạm vi thường phải tính lại | Công suất dự phòng và ghi lại dữ liệu |
| Quan sát và sao lưu | Khối lượng log, metric, snapshot, bản sao | Chi phí ngoài dữ liệu nghiệp vụ chính |
| Truyền dữ liệu | Hướng truyền, vị trí nguồn-đích, tần suất | Chi phí mạng và thời gian chuyển |

Các đại lượng cần có nguồn: đo từ hệ thống hiện tại, thử nghiệm đại diện hoặc giả định được ghi rõ. Một bài thử nhỏ không phản ánh đầy đủ dữ liệu lệch phân bố, truy vấn đồng thời hoặc tải phục hồi sau sự cố; nên kiểm tra những tình huống ảnh hưởng đến quyết định thiết kế.

### 7.1. Công suất phải bao gồm công việc bất thường có thể dự kiến

Ngoài tải thường ngày, có thể cần tài nguyên cho:

- Chạy lại sau lỗi nguồn hoặc lỗi mã.
- Nạp lịch sử ban đầu.
- Chuyển đổi schema hoặc mô hình.
- Tái tổ chức tệp và bảo trì bảng.
- Thử nghiệm và kiểm tra trước phát hành.
- Cao điểm kinh doanh hoặc tăng người dùng.

Nếu mọi tài nguyên đều đã dùng hết trong điều kiện bình thường, một backfill có thể làm trễ cả dữ liệu mới. Cần lựa chọn cơ chế chia tải, ưu tiên, cô lập hoặc tăng tài nguyên theo khả năng nền tảng và ngân sách.

## 8. Lập mô hình tổng chi phí sở hữu

Tổng chi phí sở hữu, hay TCO, bao gồm chi phí cần để xây dựng, vận hành và duy trì giải pháp trong một khoảng thời gian xác định. Cần nêu ranh giới tính để so sánh các phương án cùng phạm vi.

### 8.1. Các nhóm chi phí

| Nhóm | Ví dụ |
| --- | --- |
| Đầu tư hoặc chuyển đổi ban đầu | Thiết lập, di chuyển dữ liệu, nạp lịch sử, đào tạo ban đầu |
| Tính toán | Thu thập, biến đổi, truy vấn, xử lý liên tục, kiểm tra |
| Lưu trữ | Vùng gốc, chuẩn hóa, phục vụ, phiên bản, snapshot và bản sao cần thiết |
| Mạng và tích hợp | Truyền dữ liệu, kết nối, giao tiếp với nguồn hoặc đích |
| Công cụ và hỗ trợ | Điều phối, catalog, quan sát, giấy phép hoặc dịch vụ hỗ trợ |
| Nhân sự | Xây dựng, vận hành, hỗ trợ, quản trị và cải tiến |
| Chi phí của môi trường phụ trợ | Phát triển, kiểm tra, thử khôi phục, môi trường tạm |
| Dự phòng | Khoảng dành cho biến động và tình huống đã xác định |

Dự phòng là phần ngân sách giữ lại, không phải khoản chi đã phát sinh. Chi phí một lần cũng cần được tách khỏi chi phí định kỳ để người đọc không nhầm tháng đầu với mức vận hành lâu dài.

### 8.2. Tránh tính trùng và so sánh thiếu phạm vi

Nếu đơn giá dịch vụ đã bao gồm một loại lưu trữ, không cộng thêm chính phần đó lần nữa. Nếu đã tính toàn bộ chi phí nhân sự của nhóm, không cộng lại cùng số giờ vào một mục “chi phí vận hành” mà không giải thích cách phân bổ.

Khi so sánh tự quản với dịch vụ được quản lý, cần xét cùng nhu cầu, cùng mức hỗ trợ, cùng phạm vi dữ liệu và cùng khoảng thời gian. Một phương án có hóa đơn hạ tầng thấp nhưng đòi nhiều giờ vận hành không nhất thiết có tổng chi phí thấp hơn.

Với hạ tầng đã có sẵn, nên phân biệt chi phí tăng thêm do phương án mới và chi phí được phân bổ để hiểu tổng nguồn lực sử dụng. Chọn cách tính nào phụ thuộc mục đích quyết định, nhưng phải áp dụng nhất quán giữa các phương án.

## 9. Ví dụ lập ngân sách với đơn giá giả định

Ví dụ dưới đây chỉ minh họa phương pháp tính. Các đơn giá là dữ liệu giả định, không phải báo giá thị trường hay giá của nhà cung cấp cụ thể. “Giờ-đơn-vị tính toán” là đơn vị quy ước của bài; khi áp dụng thực tế phải dùng đúng đơn vị tính tiền của nền tảng.

Giả sử tháng kế hoạch có 30 ngày. Phạm vi tính đã bao gồm những môi trường và bản sao được nhóm thống nhất cho ví dụ.

| Khoản mục | Khối lượng giả định | Đơn giá giả định | Thành tiền VND |
| --- | ---: | ---: | ---: |
| Xử lý theo lô | 600 giờ-đơn-vị | 40.000/giờ-đơn-vị | 24.000.000 |
| Tính toán phục vụ truy vấn | 300 giờ-đơn-vị | 60.000/giờ-đơn-vị | 18.000.000 |
| Hai đơn vị xử lý liên tục | 2 × 24 × 30 = 1.440 giờ-đơn-vị | 20.000/giờ-đơn-vị | 28.800.000 |
| Dữ liệu được lưu | Trung bình 10 TiB trong tháng | 500.000/TiB-tháng | 5.000.000 |
| Log được lưu | Trung bình 2 TiB trong tháng | 800.000/TiB-tháng | 1.600.000 |
| Truyền dữ liệu thuộc diện tính phí | 1 TiB | 1.000.000/TiB | 1.000.000 |
| Công cụ và hỗ trợ | Gói cố định trong phạm vi ví dụ | 6.000.000/tháng | 6.000.000 |
| **Tổng công nghệ** | | | **84.400.000** |
| Nhân sự phân bổ cho toàn bộ phạm vi | Số kế toán giả lập của tháng | 120.000.000/tháng | 120.000.000 |
| **Tổng định kỳ cơ sở** | | | **204.400.000** |

Chi phí nhân sự trên là số giả lập để thực hành, không phải tham chiếu mức lương. Nó đã bao gồm phần công việc phát triển và vận hành của nhóm trong phạm vi ví dụ, nên không cộng lại 120 giờ vận hành thành một khoản nhân sự thứ hai.

Nếu giữ dự phòng bằng 10% tổng định kỳ cơ sở:

```text
Dự phòng = 204.400.000 × 10% = 20.440.000 VND
Ngân sách định kỳ có dự phòng
    = 204.400.000 + 20.440.000
    = 224.840.000 VND
```

Nếu tháng đầu có thêm 30.000.000 VND chi phí thiết lập một lần, ngân sách tháng đầu theo mô hình này là:

```text
224.840.000 + 30.000.000 = 254.840.000 VND
```

Cần ghi riêng chi phí cơ sở, dự phòng và chi phí một lần. Tổng chi thực tế không mặc nhiên bằng tổng ngân sách được dành ra.

### 9.1. Kiểm tra một kịch bản chạy lại

Giả sử tháng đó phát sinh một đợt backfill với mức tăng đã ước lượng:

| Khoản tăng | Cách tính | Chi phí tăng VND |
| --- | --- | ---: |
| Xử lý theo lô | 200 × 40.000 | 8.000.000 |
| Truy vấn kiểm tra | 100 × 60.000 | 6.000.000 |
| Truyền dữ liệu | 2 × 1.000.000 | 2.000.000 |
| **Tổng tăng** | | **16.000.000** |

Trong giả định các khoản khác không thay đổi, dự phòng 20.440.000 VND đủ bao phủ phần tăng này và còn 4.440.000 VND chưa dùng. Điều đó chỉ chứng minh kịch bản chi phí đã nêu nằm trong ngân sách; chưa chứng minh nhóm đủ thời gian hoặc hệ thống đủ công suất để chạy đúng hạn.

Nếu backfill cần thêm 40 giờ người, nó có thể nằm trong 60 giờ dự phòng của ví dụ nhân sự ở phần trước nếu phần dự phòng đó chưa được dùng. Nếu một sự cố khác cần 100 giờ, không thể coi vấn đề đã được giải quyết chỉ vì ngân sách công nghệ còn dư; nhóm phải điều chỉnh công việc hoặc bổ sung hỗ trợ phù hợp.

## 10. Phân tích độ nhạy thay vì chỉ dùng một con số

Một ước lượng cơ sở thường không thể hiện hết biến động. Nên lập các kịch bản có giả định rõ:

| Kịch bản | Điều thay đổi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Bình thường | Tải và số người dùng dự kiến | Chi phí và công suất vận hành thường xuyên là bao nhiêu? |
| Cao điểm | Tăng dữ liệu, đồng thời hoặc tần suất | Mục tiêu phục vụ có còn đạt không và chi phí tăng ở đâu? |
| Chạy lại | Tái xử lý một phạm vi lịch sử | Có ảnh hưởng dữ liệu mới và hết cửa sổ đầu vào không? |
| Sự cố nguồn | Thiếu dữ liệu rồi nhận bù | Nhóm có đủ người, thời gian và tài nguyên để bắt kịp không? |
| Tăng trưởng | Dữ liệu và phạm vi sử dụng tăng theo thời gian | Những khoản nào tăng tuyến tính, khoản nào tăng theo bậc? |

Không phải khoản nào cũng tỷ lệ thuận với số bản ghi. Lưu trữ phụ thuộc thời hạn và số bản sao; truy vấn phụ thuộc dữ liệu quét và cách tổ chức; nhân sự có thể tăng theo mức phức tạp và số sản phẩm hơn là theo dung lượng đơn thuần.

Nên chỉ rõ giả định nhạy nhất. Nếu giá trị ước lượng thay đổi mạnh theo số lần quét toàn bộ lịch sử, một thử nghiệm về phạm vi đọc có thể giúp giảm bất định hơn việc tiếp tục làm tròn các khoản chi nhỏ.

## 11. Chọn phương án phù hợp năng lực

| Hướng lựa chọn | Lợi ích có thể có | Công việc vẫn phải đánh giá |
| --- | --- | --- |
| Theo lô với mô hình đơn giản | Dễ tổ chức và quan sát nếu đáp ứng lịch sử dụng | Cửa sổ chạy, dữ liệu đến muộn, backfill |
| Xử lý liên tục | Hỗ trợ nhu cầu độ trễ thấp | Trạng thái, phục hồi, nguồn phát lại, hỗ trợ vận hành |
| Dịch vụ được quản lý | Giảm một số công việc quản lý hạ tầng | Mô hình dữ liệu, quyền, chi phí, giới hạn và tích hợp |
| Nền tảng tự quản | Tùy chỉnh và kiểm soát theo nhu cầu | Bảo trì, nâng cấp, quan sát, phục hồi và năng lực đội ngũ |
| Tận dụng công cụ hiện có | Giảm học mới và tích hợp trong một số trường hợp | Giới hạn kỹ thuật, chi phí mở rộng, phụ thuộc hiện tại |

Không có một hướng luôn phù hợp nhất. Nếu nhu cầu chính là báo cáo trước cuộc họp sáng, luồng theo lô có thể đủ. Nếu một quyết định thực sự cần dữ liệu trong vài phút, nhóm phải đánh giá cả đường đi đầu cuối và mức vận hành tương ứng.

Trong hệ thống có nhiều biến đổi SQL, dbt có thể hỗ trợ tổ chức mô hình, kiểm thử và tài liệu. Khi cần tính toán phân tán phù hợp tải, Spark có thể là một lựa chọn. Dù dùng công cụ nào, vẫn cần năng lực quản lý phụ thuộc, chất lượng, lineage, quyền và xử lý sự cố.

## 12. Đưa ngân sách vào vận hành hằng ngày

Một bảng ước lượng ban đầu chỉ hữu ích khi được đối chiếu với sử dụng thực tế. Có thể tổ chức theo sản phẩm dữ liệu, môi trường, miền nghiệp vụ hoặc nhóm sở hữu, tùy khả năng đo và mục đích quản lý.

Các thực hành thường dùng gồm:

- Gắn chi phí với tác vụ, tài nguyên hoặc sản phẩm khi có thể.
- Theo dõi xu hướng và chênh lệch so với giả định.
- Phân biệt tải thường xuyên với thử nghiệm, backfill và sự cố.
- Đặt cảnh báo ngân sách có người tiếp nhận và hành động rõ.
- Kiểm tra tài nguyên không còn dùng hoặc lịch chạy không tạo giá trị.
- Theo dõi những tác vụ đọc hoặc ghi vượt phạm vi cần thiết.
- Xem lại thời hạn giữ dữ liệu, log, snapshot và môi trường tạm.

Ngưỡng cảnh báo cần đi kèm cách phản ứng. Dừng một tác vụ phát triển vượt phạm vi khác với dừng một sản phẩm đang phục vụ quyết định quan trọng. Cơ chế giới hạn phải phù hợp ưu tiên và trách nhiệm đã được thống nhất.

### 12.1. Dùng chỉ số chi phí có ý nghĩa

Có thể theo dõi chi phí cho mỗi lần công bố thành công, mỗi sản phẩm hoặc một lượng đầu vào đã xử lý. Tuy nhiên, cần hiểu mẫu số:

- Chi phí trên mỗi bản ghi có thể giảm khi tải tăng nhưng tổng chi vẫn tăng.
- Chi phí trên mỗi truy vấn có thể bị ảnh hưởng bởi cách đếm hoặc loại truy vấn.
- Chi phí thấp không phải là cải thiện nếu dữ liệu thiếu hoặc không đạt độ mới.
- Số tác vụ nhiều không chứng minh nền tảng tạo ra nhiều giá trị.

Nên kết hợp chi phí với chất lượng, độ mới và mức sử dụng thực tế của sản phẩm. Một tối ưu chỉ nên được xem là thành công khi vẫn đáp ứng yêu cầu đã được chấp nhận hoặc có thay đổi yêu cầu được thống nhất.

## 13. Hồ sơ đánh giá cần tạo ra

Kết quả đánh giá nên đủ cụ thể để người quyết định xem xét phạm vi và nguồn lực:

1. Danh sách sản phẩm, mức quan trọng và mục tiêu phục vụ.
2. Mô hình sở hữu, hỗ trợ, trực và chuyển cấp.
3. Ma trận năng lực, bằng chứng và khoảng trống cần khắc phục.
4. Công suất nhân sự thực tế, nghĩa vụ hiện có và phần dự phòng.
5. Hồ sơ tải công việc với nguồn số liệu hoặc giả định.
6. Ước lượng chi phí cơ sở, một lần, dự phòng và ranh giới tính.
7. Các kịch bản cao điểm, chạy lại, tăng trưởng và sự cố.
8. Phương án triển khai cùng những đánh đổi đã được làm rõ.
9. Điều kiện cần hoàn tất trước khi mở phạm vi hoặc nâng mức phục vụ.
10. Cách theo dõi sử dụng thực tế và thời điểm xem lại kế hoạch.

Một quyết định có thể được ghi như sau:

> Phiên bản đầu phục vụ báo cáo buổi sáng bằng xử lý theo lô trong phạm vi nguồn đã xác minh. Nhóm hỗ trợ theo khung giờ đã thống nhất. Trước khi bổ sung một sản phẩm cập nhật liên tục, cần hoàn tất diễn tập phục hồi, bố trí người thay thế và cập nhật mô hình chi phí theo tải thử nghiệm đại diện.

Đây là một quyết định gắn phạm vi với điều kiện vận hành, có thể được xem lại khi dữ liệu hoặc năng lực thay đổi.

## 14. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ tính giá lưu trữ và xử lý | Bỏ sót người, công cụ, mạng, môi trường và phục hồi | Xác định ranh giới TCO và kiểm tra từng nhóm |
| Dùng toàn bộ giờ danh nghĩa cho phát triển | Không còn thời gian hỗ trợ và xử lý sự cố | Tính công suất khả dụng cùng phần dự phòng |
| Coi có một chuyên gia là đủ độ phủ | Rủi ro khi người đó không có mặt | Đào tạo, runbook và kiểm tra người thay thế |
| Cam kết hỗ trợ liên tục vì hệ thống chạy liên tục | Không có người phản ứng khi cần | Chốt mô hình hỗ trợ và chuyển cấp |
| Đánh giá chỉ bằng tải trung bình | Trễ ở cao điểm hoặc khi chạy lại | Kiểm tra kịch bản ảnh hưởng đến quyết định |
| Dùng dịch vụ được quản lý rồi bỏ quản lý chi phí và dữ liệu | Vẫn có thể sai mô hình, quyền hoặc vượt ngân sách | Phân công trách nhiệm còn lại rõ ràng |
| Cắt chi phí mà không xem chất lượng | Giá giảm nhưng sản phẩm không còn dùng được | Theo dõi chi phí cùng mức phục vụ |
| Coi dự phòng là tiền chắc chắn sẽ chi | Hiểu sai ngân sách và thực tế | Báo cáo riêng cơ sở, dự phòng và phát sinh |

## 15. Bài tập tự đánh giá

Một nhóm có bốn kỹ sư, mỗi người được phân bổ 150 giờ trong tháng kế hoạch. Nhóm dự kiến dùng 90 giờ cho phối hợp, 180 giờ cho vận hành thường xuyên và giữ 70 giờ dự phòng. Phạm vi phát triển mới được ước lượng cần 300 giờ.

Chi phí công nghệ cơ sở giả định là 50.000.000 VND/tháng, nhân sự phân bổ là 140.000.000 VND/tháng và dự phòng ngân sách được đặt ở mức 10% tổng định kỳ cơ sở. Một đợt nạp lịch sử có thể làm tăng 12.000.000 VND công nghệ và cần thêm 50 giờ người. Toàn bộ số liệu chỉ dùng cho bài tập.

Hãy trả lời:

1. Công suất còn lại cho phát triển đã lập kế hoạch là bao nhiêu giờ? Có đủ cho phạm vi mới không?
2. Ngân sách định kỳ có dự phòng là bao nhiêu?
3. Đợt nạp lịch sử có nằm trong dự phòng tiền và giờ không nếu chưa có phát sinh nào khác?
4. Vì sao câu trả lời ở câu 3 chưa đủ để cam kết hoàn thành đúng hạn?
5. Cần xác minh những năng lực và phụ thuộc nào trước khi triển khai?

**Gợi ý tự đối chiếu:**

- Tổng thời gian là `4 × 150 = 600 giờ`. Công suất phát triển là `600 - 90 - 180 - 70 = 260 giờ`, thiếu 40 giờ so với phạm vi 300 giờ.
- Tổng định kỳ cơ sở là `50.000.000 + 140.000.000 = 190.000.000 VND`. Dự phòng 10% là 19.000.000 VND; ngân sách định kỳ có dự phòng là 209.000.000 VND.
- Phần tăng 12.000.000 VND nằm trong 19.000.000 VND dự phòng tiền. Phần 50 giờ nằm trong 70 giờ dự phòng người, nếu khoản này chưa được dùng và người có kỹ năng phù hợp thực sự khả dụng.
- Dự phòng cho nạp lịch sử không tự giải quyết phần thiếu 40 giờ của phạm vi phát triển đã lập kế hoạch. Vẫn phải kiểm tra thứ tự công việc, thời gian chờ, tải hệ thống, kỹ năng, cửa sổ nguồn và mục tiêu hoàn tất.
- Trước triển khai cần xác minh khả năng nạp và chạy lại, tính đầy đủ dữ liệu, kiểm tra chất lượng, công bố đầu ra, quan sát, phục hồi và trách nhiệm hỗ trợ. Một ngân sách có vẻ đủ không thay thế những điều kiện này.
