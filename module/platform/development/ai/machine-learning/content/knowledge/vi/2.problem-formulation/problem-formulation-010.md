# Viết problem brief cùng giả định, giới hạn và tiêu chí thành công

Trong một dự án AI hoặc Machine Learning (ML), câu “Hãy xây một mô hình thông minh để cải thiện kết quả” chưa đủ để bắt đầu huấn luyện. Nhóm thực hiện cần biết **ai gặp vấn đề, quyết định nào cần hỗ trợ, dữ liệu nào có sẵn tại thời điểm ra quyết định, giới hạn thực tế là gì và căn cứ nào để kết luận dự án thành công**.

**Problem brief** là bản mô tả ngắn gọn, đủ chính xác để người phụ trách nghiệp vụ, dữ liệu và kỹ thuật thống nhất vấn đề trước khi chọn phương pháp. Tài liệu này thuộc chương **Mô hình hóa bài toán** của module **AI_MACHINE_LEARNING**, nơi người học thực hành chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa.

Một problem brief tốt không cần hứa trước thuật toán nào sẽ đạt độ chính xác bao nhiêu. Nó cần nêu các **giả định có thể kiểm chứng**, **ranh giới triển khai**, **tiêu chí chấp nhận có số đo** và **điều kiện dừng hoặc điều chỉnh**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển một yêu cầu mơ hồ thành phát biểu vấn đề cụ thể, có đối tượng và quyết định rõ ràng.
2. Viết problem brief cho bài toán tìm kiếm, suy luận theo luật hoặc học máy mà không mặc định phải dùng ML.
3. Phân biệt giả định, giới hạn phạm vi, ràng buộc và rủi ro; nêu cách kiểm chứng từng giả định quan trọng.
4. Xác định đơn vị quan sát, thời điểm dự đoán, biến mục tiêu, đầu vào được phép sử dụng và phương án đánh giá.
5. Thiết kế tiêu chí thành công ở mức nghiệp vụ, kỹ thuật, vận hành và an toàn; so sánh được với phương án hiện tại.
6. Biết lúc nào cần dừng để thu thập thêm dữ liệu hoặc sửa định nghĩa vấn đề.

## 2. Problem brief trả lời những câu hỏi nào?

Một câu mô tả bài toán có thể đi theo cấu trúc:

> **Đối với [đối tượng], vào [thời điểm], cần [dự đoán/tìm kiếm/suy luận/lựa chọn] [đầu ra] để [hỗ trợ quyết định hoặc hành động], nhằm cải thiện [kết quả đo được], dưới [các ràng buộc quan trọng].**

Ví dụ:

> Vào cuối ngày học thứ 7, bộ phận hỗ trợ muốn xếp hạng học viên theo nguy cơ không hoàn thành tối thiểu 70% bài tập bắt buộc trước hết ngày thứ 21, để ưu tiên tối đa 300 lời mời hỗ trợ mỗi tuần, nhằm cải thiện tỷ lệ hoàn thành với ngân sách và quyền riêng tư được bảo đảm.

Câu này chưa phải toàn bộ brief, nhưng đã cụ thể hơn yêu cầu “dùng AI để giảm bỏ học”. Nó làm rõ đối tượng, mốc thời gian, kết quả cần ước lượng, cách sử dụng đầu ra và nguồn lực có hạn.

### 2.1. Các thành phần tối thiểu

| Thành phần | Câu hỏi phải trả lời | Ví dụ nội dung |
| --- | --- | --- |
| **Bối cảnh và vấn đề** | Điều gì đang xảy ra? Bằng chứng hiện có là gì? | Nhiều học viên chậm hoàn thành bài tập; hỗ trợ thủ công không đủ công suất. |
| **Người dùng và người quyết định** | Ai nhận đầu ra, ai chịu trách nhiệm hành động? | Điều phối viên hỗ trợ học tập quyết định danh sách liên hệ. |
| **Mục tiêu nghiệp vụ** | Chỉ số nào cần cải thiện, trong phạm vi nào? | Tăng tỷ lệ hoàn thành bài tập đúng hạn. |
| **Tác vụ kỹ thuật** | Cần tìm kiếm, suy luận, phân loại, hồi quy, dự báo hay tối ưu? | Xếp hạng nguy cơ không hoàn thành bài tập. |
| **Đơn vị và thời điểm** | Mỗi bản ghi đại diện cho ai/cái gì, tại lúc nào? | Một học viên trong một khóa học, ở cuối ngày thứ 7. |
| **Đầu vào và đầu ra** | Hệ thống biết gì khi vận hành và cần trả về gì? | Tiến độ ngày 1–7; xác suất nguy cơ và danh sách ưu tiên. |
| **Phương án hiện tại (baseline)** | Nếu không xây hệ thống mới, tổ chức đang làm gì? | Quy tắc ưu tiên học viên đăng nhập ít. |
| **Giả định** | Điều gì đang được coi là đúng nhưng cần xác minh? | Dữ liệu hành vi đủ sớm và đủ ổn định để dự đoán. |
| **Ranh giới và ràng buộc** | Giải pháp không làm gì; bị giới hạn bởi những gì? | Chỉ hỗ trợ tự nguyện; tối đa 300 lời mời/tuần. |
| **Tiêu chí thành công** | Khi nào quyết định tiếp tục, điều chỉnh hoặc dừng? | Cải thiện precision@300 và không vi phạm các điều kiện vận hành. |
| **Kiểm chứng và trách nhiệm** | Ai đo, đo bằng dữ liệu nào, khi nào duyệt? | Đánh giá trên khóa học theo thời gian, có nghiệp vụ ký duyệt. |

Problem brief nên đủ ngắn để đọc và phản biện, nhưng phải đủ thông tin để **hai nhóm độc lập có thể hiểu cùng một bài toán**. Chi tiết triển khai hạ tầng, toàn bộ danh sách đặc trưng hoặc mã huấn luyện có thể nằm trong tài liệu chuyên sâu sau đó.

## 3. Bắt đầu từ vấn đề và quyết định, không bắt đầu từ thuật toán

### 3.1. Chuỗi liên kết từ nhu cầu tới cách đo

~~~mermaid
flowchart TD
    A["Vấn đề quan sát được"] --> B["Người dùng và quyết định thực tế"]
    B --> C["Đầu ra cần thiết tại thời điểm quyết định"]
    C --> D["Loại bài toán và phương án nền"]
    D --> E["Dữ liệu, giả định và giới hạn"]
    E --> F["Tiêu chí chấp nhận, cách kiểm chứng"]
    F --> G["Thử nghiệm, đánh giá và quyết định triển khai"]
~~~

Mỗi mắt xích phải có lý do. Nếu bộ phận hỗ trợ không có nguồn lực hoặc quyền thực hiện hành động nào dựa trên mô hình, một dự đoán tốt về mặt kỹ thuật chưa chắc tạo được giá trị.

### 3.2. Chọn đúng dạng bài toán

Không phải mọi vấn đề có dữ liệu đều cần ML:

| Nhu cầu thực sự | Hướng tiếp cận ban đầu | Câu hỏi cần làm rõ trước |
| --- | --- | --- |
| Tìm đúng tài liệu, hồ sơ hoặc bản ghi | Tìm kiếm, lọc, truy vấn, xếp hạng | Điều kiện khớp là gì? Có cần gần đúng hoặc tìm kiếm ngữ nghĩa không? |
| Áp dụng quy định ổn định và tường minh | Luật nghiệp vụ, suy luận theo luật | Quy tắc có đầy đủ, nhất quán và kiểm thử được không? |
| Ước lượng một kết quả chưa biết từ dữ liệu | Hồi quy, phân loại, dự báo bằng ML | Có nhãn hợp lệ và dữ liệu ở thời điểm sử dụng không? |
| Chọn phương án tốt nhất trong giới hạn tài nguyên | Tối ưu hóa, lập lịch, tìm kiếm tổ hợp | Mục tiêu, chi phí, ràng buộc và hậu quả của mỗi lựa chọn là gì? |
| Đánh giá liệu một can thiệp có tạo ra thay đổi | Thử nghiệm hoặc suy luận nhân quả | Có đối chứng hay một chiến lược nhận dạng tác động đáng tin cậy không? |

Ví dụ: Nếu mọi học viên chưa nộp một bài bắt buộc đều phải được nhắc trước hạn, chỉ cần **quy tắc truy vấn trạng thái nộp bài**. Nếu chỉ có 300 suất tư vấn trong hàng nghìn học viên, việc xếp hạng nguy cơ có thể giúp ưu tiên. Nếu mục tiêu cuối cùng là **tăng số bài hoàn thành nhờ tư vấn**, cần thêm bằng chứng về tác động của tư vấn; mô hình rủi ro không tự cung cấp bằng chứng đó.

### 3.3. Biến mục tiêu phải quan sát và đo được

Những cụm từ như “khách hàng hài lòng”, “học viên yếu”, “đơn hàng xấu” thường chưa thể dùng trực tiếp làm nhãn.

Viết rõ:

- **Đơn vị quan sát:** một học viên–khóa học, một đơn hàng, một phiên giao dịch, một yêu cầu hỗ trợ…
- **Thời điểm chốt thông tin (prediction/index time):** khi nào phải đưa ra đầu ra?
- **Cửa sổ kết quả (outcome window):** kết quả được đo trong khoảng nào sau thời điểm chốt?
- **Định nghĩa nhãn:** quy tắc cụ thể cho trường hợp dương, âm, không xác định hoặc bị thiếu.
- **Quy tắc loại trừ:** bản ghi lỗi, hủy hợp lệ, khóa học không còn hoạt động hoặc trường hợp không thể biết kết quả.
- **Cách sử dụng đầu ra:** ai xem, quyết định gì, có thể can thiệp hay chỉ giám sát?

Ví dụ: “Y=1 nếu học viên hoàn thành dưới 70% số bài tập bắt buộc của khóa học tính đến cuối ngày thứ 21 sau ghi danh; Y=0 nếu đạt từ 70% trở lên”. Phải thống nhất cách xử lý học viên rút khóa học hoặc khóa học thay đổi số bài bắt buộc, vì thay đổi đó có thể làm nhãn không còn nhất quán.

## 4. Phân biệt giả định, giới hạn, ràng buộc và rủi ro

Bốn khái niệm này liên quan nhưng có ý nghĩa và cách xử lý khác nhau:

| Loại | Ý nghĩa | Ví dụ | Cách quản lý |
| --- | --- | --- | --- |
| **Giả định (assumption)** | Điều tạm cho là đúng để bài toán có thể giải. | Dữ liệu đăng nhập ngày 1–7 phản ánh hành vi học trong tương lai. | Ghi chủ sở hữu, cách kiểm chứng, hậu quả nếu sai. |
| **Giới hạn phạm vi (scope boundary)** | Điều bài toán sẽ hoặc sẽ không xử lý. | Chỉ hỗ trợ người học khóa trực tuyến trong một chương trình thí điểm. | Ghi rõ trong/phạm vi ngoài; kiểm soát yêu cầu mở rộng. |
| **Ràng buộc (constraint)** | Điều kiện bắt buộc khi xây hoặc vận hành giải pháp. | Tối đa 300 liên hệ/tuần; không dùng dữ liệu sau ngày thứ 7. | Đưa vào thiết kế, kiểm thử và điều kiện chấp nhận. |
| **Rủi ro (risk)** | Sự kiện có thể xảy ra, gây hại hoặc làm giảm hiệu quả. | Dữ liệu hành vi thay đổi khi chương trình học được thiết kế lại. | Ghi xác suất/tác động tương đối, chỉ báo, biện pháp giảm thiểu. |

### 4.1. Viết giả định theo cách có thể bác bỏ

Đừng viết “Dữ liệu tốt” hoặc “Mô hình sẽ hoạt động”. Hãy viết một giả định có kiểm chứng:

> A1 — Ít nhất 98% sự kiện hoàn thành bài tập trong bảy ngày đầu có mốc thời gian được lưu và truy vấn chính xác trước thời điểm chốt dự đoán. **Cách kiểm chứng:** đối soát bản ghi sự kiện với sổ giao bài và thời gian ghi nhận trên mẫu các khóa. **Nếu sai:** dừng dùng đặc trưng hoàn thành bài tập, sửa pipeline dữ liệu rồi đánh giá lại.

Một bảng giả định hữu ích:

| Mã | Giả định cần kiểm chứng | Dấu hiệu/bằng chứng | Phụ trách | Nếu sai thì sao? |
| --- | --- | --- | --- | --- |
| A1 | Có đủ dữ liệu trước thời điểm quyết định. | Tỷ lệ hiện diện và thời gian phát sinh sự kiện. | Data engineer | Bổ sung thu thập; chưa huấn luyện. |
| A2 | Nhãn có cùng ý nghĩa qua các khóa. | Đối chiếu quy tắc chấm và phiên bản khóa học. | Chuyên gia đào tạo | Chuẩn hóa nhãn hoặc tách phạm vi. |
| A3 | Mẫu quá khứ tương đối đại diện cho nhóm sẽ triển khai. | So sánh phân phối theo khóa và thời gian. | Data scientist | Đánh giá theo phân nhóm, thu thập bổ sung. |
| A4 | Đội hỗ trợ thực sự xử lý được danh sách ưu tiên. | Thử nghiệm quy trình và số suất tối đa. | Điều phối vận hành | Giảm công suất hoặc đổi loại đầu ra. |

Giả định quan trọng phải đi cùng **cách chứng minh, người phụ trách và điều kiện xử lý nếu không đúng**. Giả định sai có thể khiến cả định nghĩa bài toán phải thay đổi.

### 4.2. Giới hạn không phải lời biện hộ cho sai lệch

Giới hạn hợp lệ giúp tránh mở rộng vô hạn, ví dụ:

- Phạm vi ban đầu chỉ gồm khóa có cấu trúc bài tập thống nhất và đã có dữ liệu ít nhất ba đợt học đủ thời gian quan sát.
- Không chấm điểm người mới chưa đủ bảy ngày.
- Không tự động thay đổi điểm số, quyền học hoặc kết quả đánh giá của học viên.
- Không đưa hiệu quả cho chương trình khác thành kết luận khi chưa kiểm chứng ngoài phạm vi.

Nếu một giới hạn làm loại bỏ một nhóm quan trọng, cần ghi rõ vì sao và tác động của quyết định đó. **Đánh giá ngoài phạm vi không thể được suy ra từ một tập kiểm thử trong phạm vi**.

### 4.3. Ràng buộc cần kiểm thử được

Viết “phải nhanh và bảo mật” chưa kiểm thử được. Cụ thể hơn:

| Ràng buộc mơ hồ | Cách viết kiểm thử được |
| --- | --- |
| “Mô hình nhanh.” | “95% yêu cầu chấm điểm hoàn tất trong tối đa 2 giây trên môi trường thí điểm được xác định.” |
| “Không tốn quá nhiều.” | “Tổng chi phí tính toán và vận hành theo tháng không vượt ngân sách được duyệt.” |
| “Không vi phạm riêng tư.” | “Chỉ dùng trường dữ liệu đã được phê duyệt cho mục đích hỗ trợ; chỉ vai trò điều phối viên được xem danh sách; ghi lại lịch sử truy cập theo chính sách hiện hành.” |
| “Dữ liệu phải chính xác.” | “Có kiểm tra schema, mốc thời gian, bản ghi trùng và tỷ lệ thiếu theo ngưỡng thống nhất trước khi chấm điểm.” |

Mỗi ràng buộc cần có cách đo hoặc cách kiểm tra tuân thủ. Ràng buộc về pháp lý, riêng tư và đạo đức cần được xác nhận theo bối cảnh thực tế; không tự coi việc có dữ liệu là có quyền dùng dữ liệu.

## 5. Thiết kế tiêu chí thành công theo nhiều tầng

Một mô hình có accuracy cao vẫn có thể không tạo ra cải thiện vì được đo trên dữ liệu sai thời điểm, phân bổ người hỗ trợ không phù hợp hoặc không được người dùng tin tưởng. Nên tách ít nhất bốn tầng:

| Tầng | Câu hỏi | Thước đo ví dụ |
| --- | --- | --- |
| **Nghiệp vụ/tác động** | Quy trình mới có tạo ra thay đổi mong muốn không? | Tỷ lệ hoàn thành tăng bao nhiêu nhờ chương trình hỗ trợ, chi phí cho mỗi ca hoàn thành tăng thêm. |
| **Kỹ thuật mô hình** | Hệ thống có dự đoán hoặc xếp hạng đủ tốt trên dữ liệu chưa thấy không? | Precision@K, recall@K, PR-AUC, Brier score, sai số theo nhóm. |
| **Vận hành** | Đầu ra có đúng lúc, dùng được và đủ ổn định không? | Độ trễ, tỷ lệ cung cấp danh sách đúng hạn, dữ liệu thiếu, tỷ lệ lỗi. |
| **Điều kiện bảo vệ** | Có tác hại hoặc vi phạm ràng buộc cần chặn không? | Quyền truy cập dữ liệu, tỷ lệ cảnh báo sai ở nhóm nhạy cảm, khiếu nại, khả năng rút khỏi chương trình. |

**Tiêu chí thành công cần có:** chỉ số; cách tính; giá trị hiện tại (baseline); mục tiêu; dữ liệu dùng đo; phạm vi/tần suất đo; chủ sở hữu; điều kiện đạt, không đạt hoặc chưa đủ bằng chứng.

### 5.1. Chọn metric khớp với quyết định

Với bài toán phân loại nhị phân:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Trong đó \(TP\) là số dương tính được phát hiện đúng, \(FP\) là số được báo dương nhưng thực tế âm, \(FN\) là số dương thực tế bị bỏ sót. Nếu đội hỗ trợ chỉ xử lý tối đa \(K\) hồ sơ, **precision@K** — tỷ lệ dương thực tế trong \(K\) hồ sơ đứng đầu — có thể gần với cách hệ thống được sử dụng hơn accuracy toàn tập.

\[
\operatorname{Precision@K}=\frac{\text{số trường hợp dương thực tế trong top-}K}{K}.
\]

Chẳng hạn, nếu chọn 300 học viên:

| Chỉ số trên cùng một tập kiểm thử minh họa | Quy tắc hiện tại | Mô hình đề xuất |
| --- | ---: | ---: |
| Tổng học viên trong tập | 10.000 | 10.000 |
| Số học viên có nhãn dương thật | 1.500 | 1.500 |
| Số học viên được chọn | 300 | 300 |
| Dương tính thật trong số được chọn | 105 | 135 |
| Precision@300 | 35% | 45% |
| Recall@300 | 7% | 9% |

Phép tính: \(105/300=35\%\), \(135/300=45\%\), \(105/1500=7\%\), \(135/1500=9\%\). Mô hình mới phát hiện thêm **30 học viên có nguy cơ thực tế** trong 300 vị trí của ví dụ. Đây là dữ liệu **giả định**, dùng để minh họa cách định nghĩa và kiểm tra tiêu chí, không phải kết quả thí nghiệm.

Điểm số này **không chứng minh** 30 học viên sẽ được cứu khỏi bỏ học nhờ tư vấn. Muốn đo hiệu quả can thiệp, phải có thiết kế phù hợp, chẳng hạn thử nghiệm ngẫu nhiên so sánh chính sách liên hệ và đối chứng, đồng thời chú ý quy trình thực tế.

### 5.2. Viết tiêu chí SMART nhưng không cứng nhắc

Một tiêu chí cần:

1. **Cụ thể:** “precision@300” thay cho “độ chính xác tốt”.
2. **Đo được:** có công thức, cách lấy mẫu và thời điểm đánh giá.
3. **Có cơ sở khả thi:** so với baseline và thực trạng nguồn lực.
4. **Liên quan mục tiêu:** phản ánh chất lượng xếp hạng phục vụ danh sách 300 suất.
5. **Có thời hạn hoặc giai đoạn nghiệm thu:** trước khi thí điểm, sau một số đợt học đủ kết quả, theo chu kỳ vận hành.

Tuy vậy, một mục tiêu số nếu chưa có dữ liệu để ước lượng nên được ghi là **mục tiêu đề xuất, chờ xác nhận baseline**, thay vì đưa thành cam kết chắc chắn. Cũng không nên chọn ngưỡng chỉ để vừa khớp điểm trên tập kiểm thử: tập kiểm thử cuối cần được giữ riêng, còn việc chọn ngưỡng nên dựa vào tập xác thực hoặc quy trình được thiết kế trước.

### 5.3. Định nghĩa điều kiện đạt và dừng

Ví dụ các “cổng” ra quyết định:

- **G0 — Khả thi dữ liệu:** nhãn và đặc trưng hợp lệ, đủ số mẫu có kết quả, các thời điểm không bị rò rỉ. Chưa đạt thì sửa dữ liệu trước khi huấn luyện.
- **G1 — Đạt kỹ thuật:** trên các khóa chưa thấy theo thứ tự thời gian, precision@300 vượt baseline theo mức cải thiện đã thống nhất; kiểm tra sai số và bất định.
- **G2 — Sẵn sàng vận hành:** danh sách xuất đúng thời điểm, trong công suất, có người nhận trách nhiệm và phương án quay lại quy tắc hiện tại.
- **G3 — Có ích thực tế:** qua thí điểm có thiết kế kiểm chứng, việc sử dụng danh sách giúp cải thiện mục tiêu nghiệp vụ mà không phá vỡ điều kiện bảo vệ.

Một dự án có thể qua G1 nhưng chưa qua G3. Khi đó có thể kết luận “mô hình xếp hạng được nguy cơ tốt hơn baseline”, nhưng chưa kết luận “mô hình làm tăng tỷ lệ hoàn thành”.

## 6. Quy trình viết problem brief trong thực tế

### Bước 1 — Thu thập phát biểu từ các bên liên quan

Trao đổi với người vận hành, chuyên gia nghiệp vụ, người dùng đầu ra, kỹ sư dữ liệu và chủ sở hữu hệ thống. Hỏi:

- Điều gì đang gây khó khăn, hậu quả đo được là gì?
- Quyết định nào đang được đưa ra, ai thực hiện và với tần suất nào?
- Nếu có kết quả tốt, người đó sẽ **làm khác đi** điều gì?
- Khi nào cần kết quả? Trễ vài giây, một giờ hay một ngày có tác động gì?
- Những sai lầm nào gây thiệt hại lớn nhất? Có nhóm đối tượng dễ bị ảnh hưởng đặc biệt không?

Nên ghi nhận bất đồng, thay vì gộp các mục tiêu trái nhau thành câu chung chung. Một bộ phận có thể muốn tăng số lượt liên hệ, trong khi bộ phận khác muốn giảm liên hệ không cần thiết.

### Bước 2 — Xác định đơn vị, đầu ra và “mốc thông tin”

Tạo một dòng dữ liệu minh họa:

| Trường | Giá trị minh họa | Có biết vào cuối ngày 7 không? |
| --- | --- | --- |
| Mã học viên–khóa học | C123–K04 | Có |
| Ngày ghi danh | 01/03 | Có |
| Số bài tập đã hoàn thành tới hết ngày 7 | 2/5 | Có |
| Số lần mở hệ thống tới hết ngày 7 | 3 | Có |
| Điểm cuối khóa | Chưa có | **Không** |
| Đã hoàn thành tối thiểu 70% trước hết ngày 21 | Chưa xác định | **Không** — đây là nhãn trong tương lai |

Tập đặc trưng \(X(t)\) chỉ được dùng thông tin khả dụng tại thời điểm \(t\); nhãn \(Y(t+h)\) chỉ phục vụ huấn luyện và đánh giá khi kết quả đã xảy ra và được ghi nhận. Không đưa điểm cuối khóa, trạng thái hoàn thành trong tương lai hay dữ liệu liên hệ sau ngày 7 vào đầu vào ở ngày 7. Đây là cách kiểm soát **rò rỉ dữ liệu (data leakage)** ngay từ lúc viết brief.

### Bước 3 — Kiểm tra có đủ căn cứ và dữ liệu để làm không

Trước khi hứa huấn luyện:

- Nguồn dữ liệu có người phụ trách, quyền sử dụng và lịch cập nhật rõ không?
- Có đủ các trường và mốc thời gian để tái tạo trạng thái của từng đối tượng ở thời điểm dự đoán không?
- Kết quả cần dự đoán có được ghi nhận nhất quán; có bao nhiêu mẫu dương và âm?
- Dữ liệu lịch sử có đổi quy định, đổi trải nghiệm hoặc chịu ảnh hưởng can thiệp cũ không?
- Có thể chia dữ liệu kiểm thử theo thời gian hoặc nhóm để mô phỏng triển khai thật không?
- Các kết quả cần suy luận nhân quả có thiết kế thu thập thích hợp không?

Không đủ dữ liệu để xác định nhãn là **vấn đề định nghĩa hoặc thu thập dữ liệu**, không phải lý do tự tạo nhãn tùy ý rồi huấn luyện.

### Bước 4 — Đặt baseline trước khi định mục tiêu cải thiện

Baseline có thể là quy tắc nghiệp vụ, thống kê lịch sử, dự báo ngây thơ hoặc mô hình đơn giản, chẳng hạn hồi quy logistic. Phải so sánh trên **cùng tập dữ liệu, cùng mốc thông tin, cùng cách tính và cùng năng lực vận hành**.

Nếu quy tắc hiện tại chỉ chọn 300 người để liên hệ, cần so sánh với top-300 của mô hình mới; việc so accuracy trên toàn bộ 10.000 người có thể không phản ánh cải thiện của quyết định. Khi chưa có kết quả baseline hợp lệ, ghi mục “cần đo trong giai đoạn khám phá” và chỉ định người phụ trách.

### Bước 5 — Ghi giả định, rủi ro và các điểm phải quyết định

Cho từng giả định quan trọng, xác định bằng chứng sẽ kiểm tra. Với rủi ro, ghi cách phát hiện, mức ảnh hưởng và phương án ứng phó. Cần nêu rõ những câu hỏi chưa đóng (ví dụ ai được quyền xem danh sách, quy tắc xử lý người học rút khóa hợp lệ) để người có thẩm quyền ra quyết định trước khi triển khai.

### Bước 6 — Chốt tiêu chí nghiệm thu và cách bàn giao

Chỉ định người duyệt ở các mức: phạm vi nghiệp vụ, định nghĩa dữ liệu/nhãn, nghiệm thu kỹ thuật, vận hành và điều kiện bảo vệ. Ghi trạng thái từng tiêu chí: **đã có số liệu**, **đề xuất chờ kiểm chứng**, hoặc **chưa xác định**. Khi có thay đổi lớn về nhãn, nguồn dữ liệu hoặc mục tiêu, cập nhật phiên bản brief để mọi bên đánh giá cùng một yêu cầu.

## 7. Problem brief mẫu hoàn chỉnh

> **Lưu ý:** Toàn bộ số liệu, mốc thời gian, vai trò và ngưỡng dưới đây đều là **giả định phục vụ học tập**. Chúng minh họa cách viết một brief có thể đánh giá, chưa phải cam kết hiệu năng hay bằng chứng về người học thực tế.

### 7.1. Thông tin và vấn đề

**Tên:** Xếp hạng học viên có nguy cơ không hoàn thành bài tập để hỗ trợ sớm.

**Mã/phiên bản:** PB-ML-01 / v0.1 (bản đề xuất). **Đơn vị sử dụng:** bộ phận hỗ trợ học tập. **Chủ sở hữu nghiệp vụ:** trưởng nhóm vận hành học viên. **Đầu mối kỹ thuật:** nhóm dữ liệu/ML. **Trạng thái:** cần xác minh baseline, dữ liệu và các ngưỡng trước khi phê duyệt.

**Hiện trạng giả định:** một chương trình có khoảng 10.000 lượt ghi danh đủ điều kiện trong một đợt; lịch sử giả định cho thấy khoảng 15% không đạt 70% bài tập bắt buộc vào cuối ngày 21. Đội hỗ trợ có khả năng gửi và theo dõi tối đa 300 lời mời tư vấn mỗi tuần. Cách ưu tiên hiện tại dựa trên số lần đăng nhập và cần được tái đánh giá bằng dữ liệu có nhãn.

**Mục tiêu:** chọn danh sách 300 học viên để đề xuất tư vấn tự nguyện đúng thời điểm; sau khi chứng minh hiệu quả của việc liên hệ, hướng đến tăng tỷ lệ hoàn thành.

**Ngoài phạm vi:** dự đoán điểm thi cuối khóa, thay đổi kết quả học tập, tự động cắt quyền truy cập, ép học viên tham gia tư vấn hoặc mở rộng kết quả sang mọi chương trình khác.

### 7.2. Phát biểu tác vụ và sử dụng đầu ra

| Trường | Định nghĩa trong brief mẫu |
| --- | --- |
| Loại bài toán | Phân loại nhị phân để **xếp hạng nguy cơ**. |
| Đơn vị quan sát | Một cặp học viên–khóa học đủ điều kiện. |
| Thời điểm \(t_0\) | Kết thúc ngày thứ 7 kể từ ghi danh. |
| Nhãn \(Y=1\) | Hoàn thành **dưới 70%** số bài tập bắt buộc áp dụng cho học viên đó vào hết ngày thứ 21. |
| Nhãn \(Y=0\) | Hoàn thành **ít nhất 70%** vào hết ngày thứ 21. |
| Cửa sổ kết quả | Sau ngày 7 tới hết ngày 21; chỉ gán nhãn sau khi có kết quả đủ thời gian. |
| Đầu vào dự kiến | Lịch sử truy cập, tiến độ bài tập, kết quả kiểm tra đầu vào nếu có, thông tin khóa học **đã tồn tại ở ngày 7**. |
| Đầu ra | Điểm nguy cơ/xác suất, thời điểm tính và mã phiên bản mô hình; chọn top 300 trường hợp đủ điều kiện. |
| Hành động | Điều phối viên rà soát danh sách rồi mời hỗ trợ **tự nguyện**; học viên có thể từ chối. |
| Quy tắc chưa rõ | Học viên chuyển/rút khóa hợp lệ; khóa thay đổi số bài tập; nhiều lượt ghi danh cùng một học viên. |

**Ràng buộc dữ liệu:** không dùng kết quả sau ngày 7 để tạo đặc trưng. Đối với một học viên có nhiều lượt ghi danh, phải cân nhắc tránh cùng người xuất hiện ở cả train và test nếu việc đó làm đánh giá lạc quan; ưu tiên một thiết kế chia tách theo thời gian và nhóm phù hợp với tình huống triển khai.

**Đường chuẩn:** quy tắc chọn 300 học viên ít đăng nhập nhất trong số đủ điều kiện tại ngày 7. Nếu bằng điểm, áp dụng quy tắc phụ đã chốt trước khi đánh giá. Đây là baseline giả định; cần đo lại trên dữ liệu có nhãn thật.

**Phương án kỹ thuật ứng viên:** hồi quy logistic làm mốc ML đơn giản; so sánh với cây quyết định, random forest hoặc gradient boosting nếu dữ liệu đủ và chi phí vận hành hợp lý. Chỉ chốt mô hình sau khi đánh giá ngoài mẫu.

### 7.3. Giả định và giới hạn

| Mã | Giả định / giới hạn | Cách xác minh hoặc xử lý |
| --- | --- | --- |
| A1 | Sự kiện đến hết ngày 7 có thời điểm phát sinh chính xác và sẵn sàng trước khi xếp hạng. | Đối chiếu log, thời điểm xử lý muộn và tỷ lệ thiếu; dừng sử dụng nguồn không tin cậy. |
| A2 | Quy tắc tính 70% ổn định trong những khóa thuộc phạm vi thử nghiệm. | Xác nhận với chủ sở hữu chương trình; lưu phiên bản bài tập bắt buộc. |
| A3 | Có đủ đợt học đã kết thúc ngày 21 để tạo tập đánh giá theo thời gian. | Kiểm tra số lượng, nhãn, tỷ lệ lớp dương và phân bố theo khóa. |
| A4 | Tổ chức có quyền dùng dữ liệu hành vi để hỗ trợ học viên theo mục đích đã thông báo. | Người phụ trách dữ liệu và nghiệp vụ xác nhận quyền, thời hạn lưu và phân quyền. |
| L1 | Chỉ thí điểm trên nhóm khóa trực tuyến có lịch và định nghĩa bài tập thống nhất. | Ngoài phạm vi cần đánh giá mới, không tự áp dụng. |
| L2 | Danh sách chỉ để hỗ trợ con người ra quyết định, không xử phạt hay loại trừ học viên. | Quy trình rà soát và quyền từ chối hỗ trợ. |

### 7.4. Tiêu chí thành công và quy tắc nghiệm thu

| Mã | Tầng | Tiêu chí đề xuất | Cách và lúc đo |
| --- | --- | --- | --- |
| S1 | Dữ liệu | Đạt ngưỡng đầy đủ mốc thời gian và độ nhất quán nhãn **do chủ dữ liệu phê duyệt** trước khi huấn luyện. | Đối soát hệ thống nguồn; báo cáo chất lượng theo khóa. |
| S2 | Mô hình | Trên một tập kiểm thử theo thời gian chưa dùng chọn mô hình, mục tiêu thử nghiệm **precision@300 ≥ 45%**, đồng thời cải thiện so với baseline giả định 35%. | Đóng băng định nghĩa và đánh giá khi đủ nhãn ngày 21; báo kèm độ bất định. |
| S3 | Phân tích sai số | Rà soát precision/recall, độ hiệu chuẩn và các nhóm khóa có đủ mẫu; không có suy giảm nghiêm trọng chưa được giải thích ở nhóm mục tiêu. | Báo cáo lỗi, kiểm tra nhóm và xem xét thủ công các trường hợp khó. |
| S4 | Vận hành | Mỗi tuần xuất danh sách đúng thời điểm; số lời mời **không vượt 300**; độ trễ chấm điểm và tỷ lệ thất bại trong ngưỡng được duyệt. | Log vận hành, thử nghiệm tải và bảng theo dõi công suất. |
| S5 | Quyền lợi và riêng tư | Không dùng trường ngoài danh sách phê duyệt; không làm mất quyền học; người học có thể từ chối. | Kiểm tra quyền truy cập, nhật ký sử dụng và quy trình phản hồi. |
| S6 | Tác động thực tế | Sau thí điểm đối chứng được thiết kế trước, có bằng chứng chương trình mời hỗ trợ **cải thiện tỷ lệ hoàn thành** so với cách hiện tại, với chi phí hợp lý. | Thử nghiệm chính sách, báo hiệu ứng và khoảng tin cậy; cỡ mẫu xác định trước. |

**Quy tắc quyết định:** Đạt S2 nhưng chưa kiểm chứng S6 chỉ cho phép kết luận “xếp hạng nguy cơ cải thiện so với baseline”. Không xem đó là chứng cứ tăng tỷ lệ hoàn thành. Trước khi triển khai rộng phải thỏa điều kiện dữ liệu, vận hành, quyền lợi và có quyết định của chủ sở hữu nghiệp vụ dựa trên kết quả thí điểm. Nếu không đủ mẫu hoặc hiệu ứng còn quá bất định, ghi “chưa đủ bằng chứng” thay vì “đạt”.

**Đánh giá mô hình:** chia train/validation/test sao cho test gồm đợt khóa đến sau, toàn bộ pipeline tiền xử lý và lựa chọn đặc trưng phải được fit trên dữ liệu huấn luyện, không nhìn nhãn test để chọn ngưỡng. Kiểm tra tính ổn định khi lịch học, chương trình hoặc hành vi thay đổi. Theo dõi riêng các trường hợp dữ liệu thiếu hoặc mô hình chưa từng thấy.

**Đánh giá tác động:** thiết kế so sánh chính sách gửi lời mời cần xem xét tính tự nguyện, tính công bằng và phương án đối chứng phù hợp. Cần phân biệt **tác động của việc được mời** với **tác động của việc thực sự nhận tư vấn**; không đồng nhất tương quan giữa điểm nguy cơ và kết quả với tác động của tư vấn.

**Quy trình dự phòng:** khi dữ liệu không đủ, việc xuất danh sách thất bại hoặc kiểm tra điều kiện bảo vệ không đạt, quay về quy tắc thủ công đã được duyệt và thông báo cho điều phối viên.

### 7.5. Rủi ro, người phụ trách và điểm cần chốt

| Rủi ro | Dấu hiệu theo dõi | Giảm thiểu / chủ sở hữu |
| --- | --- | --- |
| Rò rỉ thông tin sau ngày 7 | Metric thử nghiệm cao bất thường; đặc trưng có mốc thời gian sau \(t_0\). | Kiểm tra nguồn và thời gian từng đặc trưng; nhóm dữ liệu/ML. |
| Nhãn lệch theo thay đổi chương trình | Tỷ lệ nhãn thay đổi đột ngột theo phiên bản khóa. | Khóa định nghĩa, phân tầng đánh giá; chuyên gia đào tạo. |
| Nhắm mục tiêu rủi ro cao nhưng ít người thực sự hưởng lợi | Không thấy cải thiện hoàn thành khi mời hỗ trợ. | Thử nghiệm tác động và điều chỉnh chính sách; nghiệp vụ và phân tích. |
| Một số nhóm không được tiếp cận hỗ trợ hợp lý | Chênh lệch tỷ lệ được chọn hoặc sai số theo nhóm có đủ mẫu. | Rà soát công bằng, phân tích nguyên nhân, điều chỉnh chính sách; chủ sở hữu sản phẩm. |
| Không đủ công suất xử lý danh sách | Tồn danh sách chưa liên hệ, trễ thời gian. | Giới hạn top 300, ghi nhận năng lực thực; vận hành. |

**Các quyết định cần đóng trước khi ký duyệt:** quy tắc cho rút/chuyển khóa; ngưỡng chất lượng dữ liệu; thời gian chạy hàng tuần; ngưỡng chi phí và độ trễ; quyền truy cập; tiêu chí nhóm để đánh giá công bằng; thiết kế và cỡ mẫu thí điểm tác động. Những mục chưa chốt phải được ghi “chờ quyết định”, không tự suy diễn thành chính sách.

**Người ký duyệt đề xuất:** chủ sở hữu nghiệp vụ phê duyệt quyết định và chi phí; người phụ trách dữ liệu phê duyệt nhãn, mốc thời gian và quyền sử dụng; phụ trách ML phê duyệt thiết kế đánh giá; phụ trách vận hành phê duyệt quy trình và dự phòng. Các vai trò có thể kiêm nhiệm tùy tổ chức, nhưng trách nhiệm cần tường minh.

## 8. Mẫu problem brief có thể tái sử dụng

Sao chép cấu trúc sau và điền bằng dữ kiện đã xác minh. Nếu một mục chưa có thông tin, ghi **“Chưa xác định – người chịu trách nhiệm – hạn cần chốt”**, không điền số liệu tưởng tượng như kết quả thực tế.

~~~markdown
# Problem brief: [tên vấn đề]

- Mã / phiên bản / ngày cập nhật:
- Chủ sở hữu nghiệp vụ:
- Người dùng đầu ra và người ra quyết định:
- Người phụ trách dữ liệu / mô hình / vận hành:
- Trạng thái: Nháp / Chờ xác minh / Đã duyệt

## 1. Bối cảnh và phát biểu vấn đề
- Hiện trạng có bằng chứng:
- Đối tượng bị ảnh hưởng:
- Quyết định hoặc hành động cần hỗ trợ:
- Mục tiêu nghiệp vụ và giá trị mong muốn:

## 2. Phạm vi và bài toán kỹ thuật
- Trong phạm vi / ngoài phạm vi:
- Loại bài toán: tìm kiếm / suy luận / ML / tối ưu / nhân quả
- Đơn vị quan sát, thời điểm và tần suất:
- Đầu vào được phép sử dụng tại thời điểm đó:
- Đầu ra và cách sử dụng:
- Nhãn/đáp án, cửa sổ đo và quy tắc ngoại lệ (nếu có):

## 3. Baseline và dữ liệu
- Quy trình hoặc quy tắc hiện tại:
- Chỉ số và cách đo baseline:
- Nguồn dữ liệu, chất lượng, quyền và lịch cập nhật:
- Cách chia dữ liệu và nguy cơ rò rỉ:

## 4. Giả định, ràng buộc, rủi ro
- Giả định: mã, cách kiểm chứng, người phụ trách, xử lý nếu sai:
- Giới hạn phạm vi:
- Ràng buộc về nguồn lực / thời gian / an toàn / quyền riêng tư:
- Rủi ro, chỉ báo và phương án dự phòng:

## 5. Tiêu chí thành công
- Nghiệp vụ: chỉ số, baseline, mục tiêu, cách xác minh:
- Kỹ thuật: metric, tập kiểm thử, ngưỡng chấp nhận:
- Vận hành: công suất, độ trễ, tỷ lệ lỗi:
- Điều kiện bảo vệ: quyền riêng tư, công bằng, an toàn:
- Khi đạt / không đạt / thiếu bằng chứng thì làm gì:

## 6. Kế hoạch kiểm chứng và quyết định
- Việc cần đo trước khi triển khai:
- Phương án thí điểm và phương pháp đánh giá:
- Những câu hỏi còn mở, chủ sở hữu và hạn chốt:
- Người duyệt và thời điểm quyết định:
~~~

Mẫu này là công cụ giao tiếp, không phải hợp đồng bất biến. Trong dự án chỉ cần tìm kiếm dữ liệu theo quy tắc, các mục nhãn huấn luyện có thể ghi “không áp dụng”; trong dự án suy luận nhân quả, phải bổ sung mô tả can thiệp, đối chứng và giả định nhận dạng. Trọng tâm là **đúng câu hỏi và đủ bằng chứng để lựa chọn giải pháp**, không phải điền cho đủ ô.

## 9. Phản biện brief trước khi bắt đầu xây dựng

Dùng các câu hỏi kiểm tra chất lượng sau trong buổi duyệt:

1. **Nếu mô hình hoàn hảo, ai sẽ làm gì khác?** Nếu không có quyết định sử dụng đầu ra, cần làm rõ giá trị sản phẩm.
2. **Nhãn có thực sự đại diện mục tiêu?** “Không đăng nhập” có thể khác “bỏ học”; “được liên hệ” khác “được giúp đỡ hiệu quả”.
3. **Có tái tạo được thông tin tại thời điểm quyết định không?** Nếu dùng thông tin chỉ có về sau, điểm thử nghiệm sẽ sai.
4. **Có phương án đơn giản hơn đủ tốt không?** Truy vấn, quy tắc nghiệp vụ hoặc một mô hình tuyến tính có thể đáp ứng với ít chi phí hơn.
5. **Tiêu chí có dẫn đến tối ưu sai hành vi không?** Tăng số lời mời có thể không tăng số học viên hoàn thành; chỉ số đại diện phải được kiểm soát.
6. **Đã tính lỗi và tác động lên người dùng chưa?** Dương tính giả khiến hỗ trợ không cần thiết; âm tính giả bỏ sót người cần giúp; cách xử lý có thể khác nhau.
7. **Đã đánh giá khả năng khái quát hóa chưa?** Kết quả trên dữ liệu cũ không đương nhiên giữ nguyên ở học kỳ, nhóm học hoặc khóa mới.
8. **Giả định nào có thể làm toàn bộ dự án không khả thi?** Cần kiểm chứng sớm nhất những giả định về quyền dữ liệu, nhãn, thời điểm và công suất.
9. **Thành công được ai xác nhận, bằng gì và khi nào?** Nếu chưa có số baseline, tiêu chí phải được đánh dấu chờ xác minh.
10. **Khi mô hình hỏng thì hệ thống xử lý thế nào?** Cần quy tắc dự phòng phù hợp với độ rủi ro của quyết định.

### Những cách viết dễ gây hiểu lầm

| Phát biểu chưa đủ | Phiên bản nên có trong brief |
| --- | --- |
| “Xây AI phát hiện học viên yếu.” | “Vào cuối ngày 7, xếp hạng nguy cơ không đạt 70% bài tập đến hết ngày 21 để hỗ trợ 300 học viên đủ điều kiện.” |
| “Dữ liệu lịch sử đã có.” | “Nguồn A/B, giai đoạn X–Y, số lượng mẫu có nhãn, tỷ lệ thiếu, mốc phát sinh và quyền sử dụng cần được xác minh.” |
| “Mô hình chính xác trên 90%.” | “Đánh giá precision@K theo đúng công suất, so với baseline trên dữ liệu chưa thấy; kiểm tra độ hiệu chuẩn nếu sử dụng xác suất.” |
| “Thành công nếu giảm bỏ học.” | “Xác định chỉ số hoàn thành, nhóm đối chứng/chính sách so sánh, cửa sổ kết quả, mức thay đổi và độ bất định cần chấp nhận.” |
| “Không có giới hạn.” | “Nêu rõ phạm vi, ngân sách, thời gian cần kết quả, quyền sử dụng, nhóm người được ảnh hưởng và điều kiện dự phòng.” |

## 10. Thực hành tự kiểm tra

### Bài tập A — Viết lại yêu cầu mơ hồ

Một nhà quản lý nói: “Hãy dùng ML phân loại những yêu cầu hỗ trợ khó để nhân viên xử lý nhanh hơn”. Hãy viết một **phát biểu vấn đề 3–5 câu** và liệt kê năm thông tin cần xác minh trước khi chọn mô hình.

**Gợi ý đối chiếu:** Làm rõ “khó” nghĩa là quá thời hạn SLA, cần chuyển cấp hay phải xử lý nhiều lần; một quan sát là một phiếu hỗ trợ; thời điểm có đầu vào là khi phiếu mới đến; đầu ra dùng để phân luồng hay tăng nguồn lực; ai nhận quyết định và đo tốc độ giải quyết bằng metric nào. Cần hỏi thêm dữ liệu nhãn, chất lượng thời điểm, công suất nhóm, baseline và chi phí sai phân luồng.

### Bài tập B — Phân loại phát biểu

Xét bốn ý:

1. “Chỉ xử lý các khóa học trực tuyến có lịch bài tập cố định.”
2. “Sự kiện đăng nhập được ghi nhận trong vòng 5 phút từ lúc phát sinh.”
3. “Thời gian chấm điểm ở phân vị 95 không vượt 2 giây.”
4. “Khi chương trình đổi lịch, độ chính xác mô hình có thể suy giảm.”

**Gợi ý đối chiếu:** (1) giới hạn phạm vi; (2) giả định cần kiểm tra; (3) ràng buộc có thể kiểm thử; (4) rủi ro cần theo dõi và có phương án xử lý.

### Bài tập C — Kiểm tra mục tiêu và số liệu

Trên một tập kiểm thử gồm 10.000 học viên, có 1.500 trường hợp không đạt 70% bài tập theo định nghĩa nhãn. Quy tắc hiện tại chọn 300 người và đúng 105 trường hợp; mô hình mới chọn 300 và đúng 135 trường hợp. Hãy tính precision@300 và recall@300 của mỗi phương án. Có thể kết luận mô hình mới giúp 30 người hoàn thành bài tập hay không?

**Gợi ý đối chiếu:** Precision@300 là 35% và 45%; recall@300 là 7% và 9%. Mô hình mới **phát hiện thêm 30 trường hợp có nguy cơ**, nhưng không chứng minh sẽ có thêm 30 người hoàn thành sau khi tư vấn. Cần thiết kế đo tác động hành động.

### Bài tập D — Phát hiện lỗi trong brief

Một brief đề xuất: “Chấm điểm vào ngày 7 bằng tiến độ toàn khóa và kết quả ngày 21; huấn luyện trên dữ liệu từ nhiều năm; chia ngẫu nhiên bản ghi; đạt accuracy 98% là triển khai rộng”. Nêu ít nhất bốn điểm cần sửa.

**Gợi ý đối chiếu:** Đầu vào có thông tin từ tương lai; chưa xác định mục tiêu/nhãn, thời điểm và cách dùng đầu ra rõ; chia ngẫu nhiên có thể làm rò rỉ theo học viên và thời gian; accuracy có thể không phù hợp với chọn top-K; thiếu baseline, phân tích sai số, khả năng khái quát hóa, giới hạn, quyền dữ liệu, cách kiểm chứng tác động và phương án dự phòng.

## 11. Ghi nhớ

- **Problem brief đi trước lựa chọn thuật toán:** phải biết vấn đề, người quyết định, thời điểm, hành động và cách đo kết quả.
- **Giả định** cần chứng cứ và phương án xử lý nếu sai; **giới hạn** xác định phạm vi; **ràng buộc** phải kiểm thử được; **rủi ro** cần theo dõi và giảm thiểu.
- **Tiêu chí thành công** phải gắn với baseline và cách dùng thực tế; nên phân biệt hiệu năng mô hình, khả năng vận hành, tác động nghiệp vụ và điều kiện bảo vệ.
- **Đầu vào tại thời điểm sử dụng** và **kết quả ở tương lai** phải tách rõ để tránh rò rỉ dữ liệu.
- **Dự đoán tốt chưa đồng nghĩa can thiệp hiệu quả.** Việc khẳng định tác động cần cách kiểm chứng phù hợp.
- Brief hoàn chỉnh không có nghĩa mọi giả định đã đúng. Nó cho phép các bên **đồng ý chính xác điều gì cần xác minh, ai chịu trách nhiệm và kết quả nào đủ để đưa ra quyết định tiếp theo**.
