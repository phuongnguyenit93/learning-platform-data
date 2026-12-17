# Chuyển câu hỏi kinh doanh thành mục tiêu và tiêu chí hoàn thành

Một yêu cầu như “Tỷ lệ đặt thuê giảm, hãy tìm nguyên nhân” cho biết doanh nghiệp đang quan tâm đến điều gì, nhưng chưa đủ để nhóm dữ liệu lập kế hoạch. Nhóm chưa biết phải phân tích đến mức nào, khi nào kết quả được xem là đủ, ai xác nhận kết quả và bằng chứng nào có thể hỗ trợ quyết định tiếp theo.

Trong **Data Analytics**, sau khi làm rõ quyết định kinh doanh, nhà phân tích cần biến nhu cầu ấy thành **mục tiêu phân tích có thể kiểm chứng** và **tiêu chí hoàn thành có thể nghiệm thu**. Đây là bước nối giữa câu hỏi kinh doanh với việc dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo nhằm đưa ra khuyến nghị có căn cứ.

Sau bài học, người học có thể:

- Phân biệt mục tiêu kinh doanh, mục tiêu phân tích, chỉ số kết quả và tiêu chí nghiệm thu công việc phân tích.
- Viết mục tiêu phân tích theo cấu trúc rõ đối tượng, kết quả cần biết, độ sâu, hạn hoàn thành và cách sử dụng.
- Chuyển một câu hỏi mở thành các câu hỏi con, chỉ số đo lường, sản phẩm bàn giao và tiêu chí kiểm tra.
- Xác định điều kiện **đủ dữ liệu, đủ bằng chứng, đủ tính tái lập và đủ khả năng ra quyết định**.
- Nhận diện các giới hạn khiến bài toán phải đổi phạm vi hoặc ghi nhận là chưa kết luận được.

## 1. Từ câu hỏi kinh doanh đến một cam kết phân tích

Câu hỏi kinh doanh thường được nêu bằng ngôn ngữ của người vận hành: “Vì sao khách không quay lại?”, “Kênh quảng cáo nào hiệu quả?”, “Có nên triển khai tính năng mới?”. Những câu hỏi này có ý nghĩa, nhưng độ rộng của chúng có thể vượt quá dữ liệu, thời gian hoặc quyền hạn của nhóm phân tích.

Muốn lập kế hoạch, trước tiên hãy xác định mối liên hệ:

**Quyết định cần hỗ trợ → Mục tiêu phân tích → Câu hỏi con → Phương pháp và dữ liệu → Kết quả bàn giao → Tiêu chí hoàn thành.**

Ví dụ, “Vì sao khách bỏ quy trình đặt thuê?” có thể chuyển thành:

- **Quyết định:** Có nên ưu tiên cải tiến bước xác nhận đặt thuê trên thiết bị di động trong quý tới?
- **Mục tiêu phân tích:** Đo tỷ lệ hoàn thành từng bước, so sánh các nhóm thiết bị và xác định các giả thuyết đáng thử nghiệm trước ngày ra quyết định.
- **Đầu ra:** Bảng định nghĩa chỉ số, phân tích phễu theo thiết bị, đánh giá giới hạn dữ liệu và khuyến nghị ưu tiên thử nghiệm.
- **Tiêu chí hoàn thành:** Người quyết định có thể xác định bước cần ưu tiên, biết độ chắc chắn của bằng chứng và hiểu các điều chưa thể kết luận.

Cần phân biệt **kết quả của công việc phân tích** với **kết quả kinh doanh sau khi triển khai**. Nhà phân tích có thể hoàn tất báo cáo đúng tiêu chuẩn mà doanh nghiệp chưa tăng được chuyển đổi, vì việc tăng chuyển đổi còn phụ thuộc vào lựa chọn, triển khai và phản ứng thực tế của người dùng.

## 2. Phân biệt bốn khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi cốt lõi | Ví dụ minh họa |
| --- | --- | --- |
| **Mục tiêu kinh doanh** | Tổ chức muốn cải thiện kết quả nào? | Nâng tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ từ 65% lên 70% sau khi có giải pháp phù hợp. |
| **Mục tiêu phân tích** | Nhóm dữ liệu cần làm rõ điều gì để hỗ trợ lựa chọn? | Ước lượng tỷ lệ hiện tại, phân khúc có vấn đề lớn và các giả thuyết can thiệp khả thi. |
| **Chỉ số đo lường** | Định nghĩa kết quả bằng dữ liệu ra sao? | Số yêu cầu hợp lệ xác nhận trong 24 giờ chia cho tổng số yêu cầu hợp lệ. |
| **Tiêu chí hoàn thành phân tích** | Khi nào có thể nghiệm thu công việc? | Có số liệu được kiểm tra, kết quả phân khúc, giải thích độ bất định, khuyến nghị có điều kiện và người phụ trách xác nhận. |

Những khái niệm trên liên quan chặt chẽ nhưng không thể thay thế nhau.

“Đạt 70% tỷ lệ xác nhận” thường là **mục tiêu vận hành sau can thiệp**. “Bàn giao phân tích trước ngày 20/04 để chọn phương án” là **mục tiêu của dự án phân tích**. Nếu hợp đồng phân tích ghi “chỉ được nghiệm thu khi tỷ lệ xác nhận tăng lên 70%”, nhóm có thể phải chịu trách nhiệm về một tác động mà họ không có quyền trực tiếp thực hiện.

Ngược lại, tiêu chí “đã tạo 10 biểu đồ” quá dễ đạt nhưng không chứng minh rằng báo cáo trả lời đúng câu hỏi. Một sản phẩm hoàn thành về mặt kỹ thuật chưa chắc giúp người có thẩm quyền chọn hành động.

## 3. Làm rõ yêu cầu trước khi viết mục tiêu

Một cuộc trao đổi ngắn với người yêu cầu và người ra quyết định nên trả lời được các câu hỏi sau:

| Nhóm câu hỏi | Cần làm rõ | Ví dụ cách hỏi |
| --- | --- | --- |
| Quyết định | Các phương án thực tế và người phê duyệt | “Sau khi đọc kết quả, anh/chị sẽ chọn giữa những phương án nào?” |
| Đối tượng | Người dùng, nhà cung cấp, sản phẩm, thị trường | “Phạm vi bao gồm người dùng mới hay tất cả người dùng?” |
| Kết quả | Điều gì cần được giải thích, đo, dự báo hoặc kiểm định | “Anh/chị cần thấy nơi phát sinh vấn đề hay cần chứng minh giải pháp tạo ra thay đổi?” |
| Mốc thời gian | Giai đoạn lịch sử, thời điểm dữ liệu đủ chín, hạn chốt | “Cuộc họp quyết định diễn ra khi nào?” |
| Mức chi tiết | Nhóm ưu tiên, kỳ so sánh, ngưỡng có ý nghĩa | “Chênh lệch bao nhiêu điểm phần trăm mới đáng cân nhắc đầu tư?” |
| Giới hạn | Dữ liệu, ngân sách, quyền truy cập, nguồn lực | “Có nhóm đối chứng, lịch sử thay đổi sản phẩm hoặc dữ liệu chi phí không?” |
| Sử dụng kết quả | Báo cáo, notebook, dashboard, khuyến nghị và người nghiệm thu | “Ai sẽ xác nhận kết quả đủ để ra quyết định?” |

Đặc biệt, cần phân biệt yêu cầu **mô tả** và yêu cầu **nhân quả**:

- “Nhóm nào có tỷ lệ chuyển đổi thấp?” là câu hỏi mô tả, thường có thể trả lời bằng thống kê và phân khúc.
- “Giao diện mới có làm tăng tỷ lệ chuyển đổi?” là câu hỏi về tác động, cần thiết kế kiểm định phù hợp như thử nghiệm ngẫu nhiên hoặc một phương pháp nhân quả có giả định được kiểm tra.
- “Tháng tới cần bao nhiêu nhân sự?” là câu hỏi dự báo và lập kế hoạch năng lực, cần đánh giá sai số dự báo cùng các kịch bản.
- “Nên ưu tiên phương án nào trong ngân sách giới hạn?” đòi hỏi gắn kết hiệu quả ước tính với chi phí, rủi ro và ràng buộc.

Nếu câu hỏi yêu cầu kết luận nhân quả nhưng chỉ có dữ liệu quan sát chưa đủ khả năng nhận diện tác động, mục tiêu phân tích phải phản ánh giới hạn đó. Không được lặng lẽ thay “xác định nguyên nhân” bằng “tìm tương quan” rồi trình bày như cùng một kết quả.

## 4. Viết mục tiêu phân tích theo nguyên tắc SMART

SMART là khung thực dụng để kiểm tra mục tiêu: **Specific** (cụ thể), **Measurable** (đo được), **Achievable** (khả thi), **Relevant** (phù hợp quyết định) và **Time-bound** (có hạn).

Thay vì viết:

> Phân tích hiệu quả vận hành để giúp tăng chất lượng dịch vụ.

Hãy viết:

> Trước ngày 20/04/2027, đo tỷ lệ xác nhận yêu cầu thuê hợp lệ trong 24 giờ cho giai đoạn 01–28/03/2027; so sánh theo thiết bị và quy mô nhà cung cấp; đánh giá chất lượng dữ liệu và các giả thuyết về điểm nghẽn; bàn giao báo cáo cùng khuyến nghị những can thiệp cần thử nghiệm để Trưởng bộ phận Vận hành lựa chọn ưu tiên.

Điểm mạnh của phiên bản thứ hai:

- **Cụ thể:** Nêu đúng hành vi và các nhóm cần so sánh.
- **Đo được:** Có chỉ số, giai đoạn quan sát và kết quả cần bàn giao.
- **Khả thi:** Có thể xác minh nguồn dữ liệu có đủ hay không trước khi cam kết.
- **Phù hợp:** Liên hệ trực tiếp với việc chọn ưu tiên cải tiến.
- **Có hạn:** Nêu hạn bàn giao gắn với thời điểm quyết định.

SMART không đòi hỏi gán một con số tùy ý cho mọi câu hỏi. Với điều tra khám phá, một mục tiêu hợp lệ có thể là **liệt kê và xếp hạng các giả thuyết có bằng chứng**, kèm tiêu chuẩn đánh giá và điều kiện cần bổ sung dữ liệu. Không nên cam kết “tìm đúng ba nguyên nhân” khi chưa biết sự thật có bao nhiêu nguyên nhân.

### Cấu trúc viết mục tiêu dễ tái sử dụng

**Đến [thời hạn], nhóm phân tích sẽ [động từ kiểm chứng được] [đại lượng/vấn đề] cho [đối tượng/phạm vi/thời gian dữ liệu], bằng [kiểu bằng chứng phù hợp], để [người quyết định] có thể [lựa chọn/hành động].**

Động từ hữu ích: đo lường, mô tả, đối chiếu, ước lượng, phân khúc, kiểm định, dự báo, định lượng độ bất định, so sánh chi phí–lợi ích, xếp hạng ưu tiên.

Nên thận trọng với các động từ quá rộng như “tối ưu toàn diện”, “đảm bảo thành công”, “tìm chính xác mọi nguyên nhân” khi chưa có định nghĩa kiểm chứng.

## 5. Tách mục tiêu tổng quát thành câu hỏi phân tích có thể thực hiện

Một mục tiêu tổng quát thường cần nhiều câu hỏi con nhưng tất cả phải đóng góp cho cùng quyết định.

| Mục tiêu con | Câu hỏi cụ thể | Dữ liệu tối thiểu | Kết quả mong đợi |
| --- | --- | --- | --- |
| **Xác định đường cơ sở** | Tỷ lệ xác nhận 24 giờ hiện tại và xu hướng gần đây là bao nhiêu? | Mã yêu cầu, thời điểm tạo/xác nhận, trạng thái hợp lệ | Tỷ lệ, mẫu số, khoảng thời gian, xu hướng |
| **Khoanh vùng khác biệt** | Nhóm thiết bị hoặc quy mô nhà cung cấp nào khác nhau đáng kể? | Dữ liệu nền và thuộc tính nhóm tại thời điểm yêu cầu được tạo | Bảng phân khúc, kích thước mẫu, độ bất định |
| **Khám phá giả thuyết** | Khác biệt có đi cùng thời gian phản hồi, nguồn truy cập hay trạng thái quy trình không? | Sự kiện quy trình và lịch sử thay đổi sản phẩm | Giả thuyết ưu tiên, bằng chứng ủng hộ và điểm còn thiếu |
| **Đánh giá can thiệp** | Cần kiểm định tác động của phương án cải tiến như thế nào? | Khả năng tạo nhóm đối chứng, dữ liệu chi phí và chỉ số bảo vệ | Đề xuất thiết kế thử nghiệm hoặc giới hạn kết luận |
| **Hỗ trợ lựa chọn** | Phương án nào nên thử trước, với điều kiện nào? | Kết quả các bước trên, ràng buộc nguồn lực | Khuyến nghị, rủi ro, điều kiện mở rộng/dừng |

Từng mục tiêu con cần có sản phẩm kiểm tra được. “Đã phân tích khách hàng” không rõ khi nào hoàn thành; “đã tạo bảng so sánh năm nhóm khách hàng, có số quan sát và cách xác định nhóm” rõ hơn nhiều.

Không nhất thiết dùng mọi kỹ thuật Python hoặc R. Chọn phương pháp đủ để trả lời từng câu hỏi; bổ sung kiểm định hoặc dự báo chỉ khi chúng thực sự thay đổi quyết định.

## 6. Định nghĩa chỉ số để tiêu chí có thể đo được

Một chỉ số không được xác định chỉ bằng tên. Cùng cụm từ “tỷ lệ xác nhận” có thể tạo ra các con số khác nhau nếu mẫu số, thời điểm hoặc quy tắc loại trừ khác nhau.

Với tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ:

**Tỷ lệ xác nhận 24 giờ = (Số yêu cầu hợp lệ được xác nhận không muộn hơn 24 giờ kể từ lúc tạo / Tổng số yêu cầu hợp lệ được tạo trong kỳ) × 100%.**

Phải thống nhất trước ít nhất:

1. **Đơn vị phân tích:** Mỗi yêu cầu thuê hợp lệ, có khóa định danh duy nhất. Không lấy số lần gửi thông báo làm mẫu số.
2. **Thời điểm bắt đầu:** Thời điểm yêu cầu được tạo; dùng cùng quy tắc múi giờ và đồng hồ hệ thống.
3. **Sự kiện kết thúc:** Trạng thái xác nhận hợp lệ đầu tiên sau khi tạo; không tính sự kiện trước khi tạo.
4. **Quy tắc loại trừ:** Chẳng hạn loại dữ liệu thử nghiệm và spam theo tiêu chí xác định trước; không tùy tiện bỏ yêu cầu hủy chỉ vì kết quả kém.
5. **Độ chín dữ liệu:** Chỉ đánh giá những yêu cầu đã có đủ 24 giờ quan sát và thời gian trễ ghi nhận sự kiện.
6. **Mức phân nhóm:** Thiết bị, kênh, nhà cung cấp hoặc khu vực phải có định nghĩa và thời điểm gắn nhóm nhất quán.

Ngoài tên chỉ số và công thức, kế hoạch cần nêu **nguồn dữ liệu**, **chủ sở hữu dữ liệu**, **tần suất cập nhật**, **đơn vị hiển thị**, **định nghĩa thay thế nếu thiếu dữ liệu** và **ảnh hưởng của việc thiếu dữ liệu đến kết luận**.

Đối với KPI có chiều hướng “tốt lên”, phải viết rõ tăng/giảm bao nhiêu là có giá trị. Ví dụ, tăng từ 65% lên 70% là **5 điểm phần trăm**, tương ứng mức tăng tương đối khoảng **7,69%** so với 65%. Không được dùng lẫn “5%” và “5 điểm phần trăm”.

## 7. Thiết kế tiêu chí hoàn thành: đủ bằng chứng để sử dụng

Nghiệm thu bài phân tích nên bao gồm nhiều chiều, bởi một tệp báo cáo tồn tại không có nghĩa quyết định được hỗ trợ đúng cách.

| Nhóm tiêu chí | Câu hỏi nghiệm thu | Ví dụ tiêu chí cụ thể |
| --- | --- | --- |
| **Đúng phạm vi** | Đã trả lời đúng mục tiêu và nhóm đối tượng thống nhất chưa? | Bao gồm đường cơ sở, phân tích theo thiết bị và các giả thuyết ưu tiên cho kỳ đã chốt. |
| **Chất lượng dữ liệu** | Dữ liệu có đủ tin cậy để trả lời không? | Có báo cáo thiếu dữ liệu, trùng khóa, giá trị thời gian bất hợp lệ và độ bao phủ. |
| **Đúng phương pháp** | Phương pháp có phù hợp với câu hỏi không? | Kết quả mô tả được gọi đúng là mô tả; khuyến nghị nhân quả có thiết kế kiểm định hoặc nêu rõ giả định. |
| **Tính tái lập** | Người khác có thể chạy lại và kiểm tra kết quả không? | Có định nghĩa chỉ số, truy vấn/notebook Python hoặc R, nguồn dữ liệu và quy tắc lọc được ghi lại. |
| **Đủ để ra quyết định** | Người quyết định có hiểu lựa chọn, đánh đổi và phần chưa chắc chắn không? | Báo cáo nêu phương án, lợi ích dự kiến, rủi ro, độ bất định và khuyến nghị có điều kiện. |
| **Bàn giao và xác nhận** | Đã giao đúng đầu ra và người có thẩm quyền xác nhận chưa? | Bản tóm tắt, bảng chỉ số, phụ lục kỹ thuật được giao trước hạn; người nhận phản hồi nghiệm thu. |

Cần viết tiêu chí theo cách **kiểm tra được bằng bằng chứng**. Ví dụ:

- Chưa đủ rõ: “Dữ liệu sạch.”
- Kiểm tra được: “Báo cáo tỷ lệ thiếu mã yêu cầu, tỷ lệ trùng mã và tỷ lệ thiếu thời điểm; lỗi có ảnh hưởng đến KPI được xử lý hoặc nêu tác động, người phụ trách chấp nhận giới hạn còn lại.”
- Chưa đủ rõ: “Insight hữu ích.”
- Kiểm tra được: “Mỗi phát hiện ưu tiên có chỉ số, quy mô mẫu, kỳ so sánh, một giả thuyết hành động và giới hạn suy luận.”
- Chưa đủ rõ: “Mô hình dự báo tốt.”
- Kiểm tra được: “Đánh giá trên giai đoạn chưa dùng để huấn luyện, so với đường cơ sở dự báo và ngưỡng sai số được thống nhất trước khi xem kết quả.”

### Tiêu chí tối thiểu, tiêu chí chất lượng và tiêu chí quyết định

Có thể chia thành ba lớp:

- **Bắt buộc để nhận đầu ra:** Đủ phạm vi, định nghĩa chỉ số, nguồn dữ liệu, quyền truy cập hợp lệ, nội dung giải đáp và bàn giao đúng hạn.
- **Bắt buộc để tin cậy:** Chất lượng dữ liệu, kiểm tra sai lệch, phương pháp phù hợp, độ bất định, khả năng tái lập.
- **Bắt buộc để hành động:** Người có thẩm quyền xem xét phương án, biết chi phí/rủi ro, nắm rõ điều kiện triển khai hoặc thu thập thêm bằng chứng.

**Hoàn thành phân tích** và **quyết định triển khai** là hai mốc khác nhau. Nếu bằng chứng không đủ, một đầu ra tốt vẫn có thể là khuyến nghị “chưa triển khai, cần thử nghiệm thêm”, miễn là việc này được dự kiến trong điều kiện nghiệm thu và lý do được chứng minh.

## 8. Tình huống xuyên suốt: Kế hoạch phân tích tỷ lệ xác nhận

Tình huống và tất cả số liệu dưới đây **chỉ là dữ liệu giả định phục vụ học tập**, không phản ánh một doanh nghiệp thực tế.

### 8.1. Từ yêu cầu ban đầu đến quyết định

Người quản lý nói: “Khách tạo yêu cầu thuê nhưng xác nhận rất chậm. Hãy phân tích rồi cho biết nên cải tiến ở đâu.”

Qua trao đổi, nhóm xác nhận:

- **Người quyết định:** Trưởng bộ phận Vận hành, có quyền chọn ưu tiên sử dụng hai đợt phát triển sản phẩm.
- **Các phương án:** A — giữ nguyên và tiếp tục theo dõi; B — thử cải tiến trải nghiệm trên di động; C — thử cơ chế nhắc nhà cung cấp xác nhận.
- **Thời hạn chốt:** Ngày 20/04/2027.
- **Mục tiêu kinh doanh sau can thiệp:** Hướng tới nâng tỷ lệ xác nhận trong 24 giờ từ khoảng 65% lên ít nhất 70% trong giai đoạn theo dõi sau triển khai, đồng thời không làm tăng tỷ lệ khiếu nại vượt ngưỡng được duyệt.
- **Công việc phân tích:** Thu thập bằng chứng hiện trạng, xác định phân khúc ưu tiên, kiểm tra khả năng thử nghiệm để chọn phương án cần kiểm định trước.

Mục tiêu phân tích viết lại:

> Đến ngày 16/04/2027, xác định tỷ lệ xác nhận trong 24 giờ của các yêu cầu thuê hợp lệ tạo từ 01–28/03/2027, so sánh theo nhóm thiết bị và quy mô nhà cung cấp, kiểm tra chất lượng dữ liệu và xây dựng tối đa ba giả thuyết can thiệp có thể kiểm định, để Trưởng bộ phận Vận hành lựa chọn kế hoạch thử nghiệm tại cuộc họp ngày 20/04/2027.

Chú ý: “Chọn kế hoạch thử nghiệm” là quyết định phù hợp với bằng chứng quan sát. Kế hoạch không hứa chứng minh ngay một giải pháp làm tăng tỷ lệ xác nhận nếu chưa có thiết kế thử nghiệm phù hợp.

### 8.2. Ví dụ cách tính và diễn giải chỉ số

Giả sử dữ liệu đã được làm sạch theo quy tắc thống nhất và có đủ thời gian quan sát:

| Nhóm thiết bị khi tạo yêu cầu | Yêu cầu hợp lệ | Xác nhận trong 24 giờ | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Di động | 12.000 | 7.200 | 60,0% |
| Máy tính | 8.000 | 5.800 | 72,5% |
| **Tổng** | **20.000** | **13.000** | **65,0%** |

Kiểm tra số học: 12.000 + 8.000 = 20.000; 7.200 + 5.800 = 13.000; 13.000 / 20.000 × 100% = 65,0%.

Chênh lệch giữa máy tính và di động là **12,5 điểm phần trăm**. Phát hiện này giúp **ưu tiên khảo sát nguyên nhân khác biệt**, nhưng **chưa chứng minh** trải nghiệm di động gây ra tỷ lệ xác nhận thấp: hai nhóm có thể khác nhau về hành vi, loại tài sản, nhà cung cấp hoặc thời điểm giao dịch.

Để suy ra tác động của một thay đổi, cần thêm thiết kế thử nghiệm hoặc phân tích nhân quả phù hợp. Báo cáo phải giữ ranh giới này ngay cả khi người yêu cầu muốn một kết luận nhanh.

### 8.3. Kế hoạch và tiêu chí hoàn thành mẫu

| Mục tiêu con | Công việc và đầu ra | Tiêu chí nghiệm thu minh họa |
| --- | --- | --- |
| O1 — Thiết lập chỉ số | Định nghĩa và tính tỷ lệ xác nhận 24 giờ | Công thức, mẫu số, quy tắc loại trừ và kỳ quan sát được người phụ trách nghiệp vụ xác nhận; số tổng hợp đối chiếu được với dữ liệu nguồn. |
| O2 — Xác nhận độ tin cậy | Kiểm tra trường bắt buộc, trùng khóa, thời điểm và độ trễ | Có bảng kiểm chất lượng; ngưỡng thiếu ID/thời điểm tối đa **1%** được thống nhất trước; lỗi còn lại được giải thích tác động. |
| O3 — Xác định nhóm cần ưu tiên | So sánh thiết bị và quy mô nhà cung cấp | Có số yêu cầu, tỷ lệ, chênh lệch, quy mô mẫu và giới hạn diễn giải cho từng nhóm. |
| O4 — Đề xuất kiểm định tiếp theo | Tài liệu giả thuyết và phương án thử nghiệm | Tối đa ba giả thuyết, mỗi giả thuyết có tín hiệu quan sát, cách kiểm định, chỉ số mục tiêu và chỉ số bảo vệ. |
| O5 — Hỗ trợ quyết định | Bản tóm tắt một đến hai trang, phụ lục kỹ thuật và cuộc họp bàn giao | Giao trước **16/04/2027**; nêu rõ phương án A/B/C, mức chứng cứ hiện có, rủi ro và bước tiếp; Trưởng bộ phận Vận hành xác nhận đã nhận và hiểu giới hạn. |

Các ngưỡng trong bảng là **giả định để minh họa cách viết tiêu chí**, cần được các bên phê duyệt và xem xét theo rủi ro thực tế. Không có quy tắc rằng “thiếu dưới 1% luôn tốt”: thiếu 0,5% vẫn có thể tạo thiên lệch nghiêm trọng nếu tập trung ở một nhóm quan trọng.

### 8.4. Chọn cách đánh giá việc đạt tiêu chí

Trước khi bàn giao, nhóm kiểm tra các câu hỏi:

1. Có thể tái tính kết quả 65% từ bảng dữ liệu đã định nghĩa không?
2. Sự kiện cuối kỳ đã có đủ 24 giờ theo dõi và độ trễ cập nhật chưa?
3. Mọi phân khúc đã nêu đủ mẫu số, tránh so sánh chỉ bằng phần trăm chưa?
4. Nhận định về nguyên nhân có được đánh dấu là giả thuyết khi chưa kiểm định tác động chưa?
5. Nếu khuyến nghị thử nghiệm, đã xác định chỉ số chính, chỉ số bảo vệ, đơn vị phân nhóm và điều kiện dừng chưa?
6. Người có quyền chốt đã nhận thông tin trước ngày 20/04/2027 và biết những phần chưa đủ bằng chứng chưa?

Nếu một kiểm tra quan trọng không đạt, cần ghi nhận **không đạt tiêu chí nào, ảnh hưởng đến kết luận ra sao, ai xử lý và thời điểm xử lý**. Đó là kết quả quản trị phạm vi, không phải lý do để che giấu thiếu sót.

## 9. Xử lý khi dữ liệu hoặc thời gian không đáp ứng mục tiêu

Không phải mọi câu hỏi kinh doanh đều có thể trả lời với dữ liệu hiện có. Khả thi cần được đánh giá **trước khi cam kết tiêu chí**, không chờ đến ngày bàn giao.

| Tình huống | Hệ quả đối với mục tiêu | Cách điều chỉnh có trách nhiệm |
| --- | --- | --- |
| Thiếu thời điểm xác nhận đáng tin cậy | Không tính chính xác tỷ lệ xác nhận 24 giờ. | Kiểm tra log thay thế; nếu không đủ, đổi phạm vi sang chỉ số đo được và báo rõ phần bỏ ngỏ. |
| Không có nhóm đối chứng | Không đủ cơ sở suy ra tác động của tính năng. | Chỉ mô tả hiện trạng; đề xuất thiết kế thử nghiệm cho giai đoạn sau. |
| Dữ liệu mới phát sinh có độ trễ bảy ngày | Kết quả gần hiện tại chưa đầy đủ. | Chốt kỳ dữ liệu đủ chín hoặc dùng chỉ số sớm với cảnh báo; đổi lịch nếu cần. |
| Phân khúc quá ít quan sát | Ước lượng biến động và thiếu ổn định. | Gộp nhóm có lý do nghiệp vụ, mở rộng cửa sổ hợp lệ hoặc đánh dấu chưa kết luận. |
| Người ra quyết định thay đổi câu hỏi giữa dự án | Tiêu chí cũ có thể không còn đáp ứng mục đích. | Ghi nhận yêu cầu thay đổi, đánh giá công sức/độ trễ và xác nhận mục tiêu mới. |
| Hạn chốt sớm hơn thời gian thu thập đủ bằng chứng | Không thể hoàn thành mục tiêu ban đầu đáng tin cậy. | Đưa kết quả sơ bộ, nêu độ bất định và đề xuất quyết định giới hạn hoặc trì hoãn. |

Việc điều chỉnh phạm vi phải được người chịu trách nhiệm chấp thuận. Không được tự biến “kiểm định tác động” thành “so sánh hai nhóm” mà không báo người nhận rằng sức mạnh suy luận đã giảm.

## 10. Viết tiêu chí theo cách có thể kiểm tra và có người nghiệm thu

Tiêu chí nên dùng cấu trúc:

**Đầu ra / kết quả quan sát + cách kiểm tra + ngưỡng hoặc điều kiện đạt + người xác nhận + hạn hoàn thành.**

Ví dụ:

> **Đầu ra:** Bảng chỉ số theo thiết bị. **Kiểm tra:** Chạy lại truy vấn từ nguồn đã ghi trong tài liệu và đối chiếu tổng số yêu cầu. **Điều kiện đạt:** Tổng theo phân khúc bằng tổng toàn bộ tập hợp lệ; chênh lệch do làm tròn được giải thích; mỗi phân khúc có mẫu số. **Người xác nhận:** Data Lead và đại diện Vận hành. **Hạn:** 14/04/2027.

Một tiêu chí hoàn thành đúng nghĩa cần trả lời được cả “**đã làm gì?**” và “**dựa vào đâu nói là đạt?**”. Nên thỏa thuận ai ký nhận, vì người thực hiện không nên là đầu mối duy nhất tự xác nhận kết quả phục vụ quyết định kinh doanh.

### Phân biệt Definition of Done và ngưỡng quyết định

- **Definition of Done (DoD) cho phân tích:** Các điều kiện để kết luận phần việc phân tích đã hoàn tất, như định nghĩa chỉ số, kiểm tra dữ liệu, phụ lục tái lập, báo cáo giới hạn và bàn giao.
- **Ngưỡng quyết định kinh doanh:** Điều kiện để chọn hành động, như tác động dự kiến ít nhất 5 điểm phần trăm và chi phí trên đơn tăng thêm không vượt ngân sách.
- **Thước đo thành công sau triển khai:** Kết quả thực sự khi sản phẩm hoặc quy trình đã thay đổi, chẳng hạn tỷ lệ xác nhận 24 giờ quan sát trong các tuần sau triển khai.

Ba nhóm này nên xuất hiện trong một kế hoạch thống nhất nhưng được đánh dấu riêng. **Đạt DoD không bảo đảm đạt KPI kinh doanh**; **KPI tăng không chứng minh DoD phân tích đã được tuân thủ**.

## 11. Mẫu một trang để chuyển yêu cầu thành kế hoạch phân tích

Có thể sử dụng mẫu dưới đây trong ticket hoặc biên bản khởi động. Các ô chưa có câu trả lời cần được đánh dấu “chờ xác nhận”, kèm người phụ trách.

| Trường | Nội dung cần điền |
| --- | --- |
| Câu hỏi ban đầu | Người yêu cầu đang băn khoăn điều gì? |
| Quyết định kinh doanh | Ai sẽ chọn hành động gì, giữa các phương án nào, trước khi nào? |
| Mục tiêu kinh doanh | KPI hoặc kết quả kinh doanh muốn cải thiện sau hành động, kèm thời gian đánh giá. |
| Mục tiêu phân tích | Bằng chứng cần có, đối tượng, phạm vi, kỳ dữ liệu và hạn hoàn thành. |
| Các câu hỏi con | Mục tiêu cụ thể O1, O2, O3... và mức bằng chứng cần thiết. |
| Chỉ số và định nghĩa | Tử số, mẫu số, đơn vị, mốc thời gian, loại trừ, phân khúc. |
| Dữ liệu và giới hạn | Nguồn, quyền truy cập, độ trễ, kiểm tra chất lượng, nguy cơ thiên lệch. |
| Phương pháp | Mô tả, phân khúc, kiểm định giả thuyết, thử nghiệm, mô hình dự báo... |
| Đầu ra | Bảng, notebook Python/R, dashboard, báo cáo, khuyến nghị, phụ lục. |
| Tiêu chí hoàn thành | Kiểm tra được cho phạm vi, dữ liệu, suy luận, tái lập và bàn giao. |
| Tiêu chí ra quyết định | Ngưỡng hiệu quả, giới hạn chi phí, rủi ro, chỉ số bảo vệ. |
| Trách nhiệm và thời hạn | Người làm, người cung cấp dữ liệu, người nghiệm thu, lịch bàn giao. |
| Ngoài phạm vi | Các kết luận hoặc sản phẩm sẽ không được cam kết trong lượt này. |
| Giả định và phương án dự phòng | Nếu dữ liệu thiếu hoặc bằng chứng chưa đủ, sẽ xử lý thế nào? |

Sau cuộc họp xác nhận, mỗi thay đổi mục tiêu hay ngưỡng nghiệm thu nên được lưu lại với **ngày, lý do, tác động tiến độ và người đồng ý**. Điều này đặc biệt cần thiết khi đã xem kết quả sơ bộ, vì thay đổi ngưỡng theo kết quả quan sát có thể khiến kết luận bị thiên lệch.

## 12. Những lỗi thường gặp khi chuyển câu hỏi thành mục tiêu

| Cách viết chưa tốt | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| “Phân tích toàn diện hành vi khách hàng.” | Không giới hạn đối tượng, vấn đề, thời hạn và cách nghiệm thu. | Chỉ rõ hành vi cần đo, phân khúc quan trọng, kỳ dữ liệu và lựa chọn cần hỗ trợ. |
| “Tăng doanh thu 15% bằng phân tích.” | Lẫn kết quả sau hành động với trách nhiệm của nhà phân tích. | Tách mục tiêu doanh thu khỏi việc ước lượng cơ hội và đề xuất lựa chọn. |
| “Tìm nguyên nhân thực sự chỉ từ dữ liệu lịch sử.” | Dễ nhầm tương quan với quan hệ nhân quả. | Xác định giả thuyết; ghi cần thử nghiệm hoặc điều kiện nhận diện nhân quả. |
| “Bàn giao dashboard có đủ 20 biểu đồ.” | Đo số lượng đầu ra thay vì khả năng hỗ trợ quyết định. | Nghiệm thu theo câu hỏi được trả lời, định nghĩa chỉ số và quyết định có thể đưa ra. |
| “Dữ liệu chính xác tuyệt đối.” | Không có kiểm tra khả thi hoặc ngưỡng rủi ro được thống nhất. | Định nghĩa phép kiểm tra chất lượng, mức ảnh hưởng chấp nhận và cách xử lý lỗi. |
| “Cứ p < 0,05 thì triển khai.” | Bỏ qua độ lớn tác động, độ bất định, chi phí và chỉ số bảo vệ. | Kết hợp bằng chứng thống kê với ngưỡng giá trị kinh doanh và quyết định của người phụ trách. |
| “Không cần tiêu chí, làm xong rồi xem.” | Gây đổi phạm vi và tranh cãi nghiệm thu. | Chốt DoD, phương án khi dữ liệu thiếu và người nghiệm thu trước khi chạy phân tích. |

## 13. Bài tập áp dụng

**Tình huống giả định:** Một ứng dụng cho thuê ghi nhận 10.000 người dùng mới bắt đầu đăng ký trong tháng. Có 6.000 người hoàn thành đăng ký. Trong đó, 3.000 người dùng mới hoàn thành đơn thuê đầu tiên trong vòng 14 ngày. Trưởng bộ phận Tăng trưởng hỏi: “Tại sao người dùng mới bỏ đi nhiều? Hãy làm dashboard để tăng chuyển đổi”. Giám đốc Sản phẩm là người quyết định ưu tiên phát triển trong tháng sau. Dữ liệu nguồn có thời điểm bắt đầu và hoàn thành đăng ký, cùng thời điểm hoàn thành đơn thuê; một số người đăng ký cuối tháng chưa có đủ 14 ngày theo dõi.

**Yêu cầu:**

1. Viết một **mục tiêu kinh doanh** và một **mục tiêu phân tích** riêng biệt.
2. Nêu ít nhất ba câu hỏi con cần trả lời trước khi chọn điểm cải tiến.
3. Tính tỷ lệ hoàn thành đăng ký trên người bắt đầu đăng ký. Có thể dùng 3.000 / 10.000 để kết luận tỷ lệ hoàn thành đơn đầu trong 14 ngày của *toàn bộ cohort tháng* hay chưa? Vì sao?
4. Viết ít nhất bốn tiêu chí nghiệm thu cho phần phân tích, gồm chất lượng dữ liệu, khả năng tái lập và khuyến nghị.
5. Xác định ai cần xác nhận quyết định cuối cùng và điều gì không nên hứa trong phạm vi phân tích mô tả.

### Gợi ý tự đối chiếu

1. **Mục tiêu kinh doanh:** Tăng tỷ lệ người dùng mới hoàn thành đơn đầu trong một thời gian xác định sau khi triển khai cải tiến; ngưỡng cải thiện cần do người quyết định chốt. **Mục tiêu phân tích:** Trước thời hạn phê duyệt ưu tiên, xác định tỷ lệ chuyển đổi qua từng bước của cohort đủ thời gian quan sát, tìm phân khúc có điểm nghẽn, lập danh sách giả thuyết và khuyến nghị phép thử tiếp theo.
2. **Câu hỏi con:** Mất người dùng nhiều nhất ở bước nào; nhóm nào có tỷ lệ thấp và có quy mô đủ lớn; kết quả có thay đổi theo thiết bị/kênh/kỳ đăng ký; có dấu hiệu lỗi kỹ thuật hoặc thay đổi quy trình; cần thử nghiệm gì để đánh giá tác động?
3. **Tỷ lệ hoàn thành đăng ký:** 6.000 / 10.000 = **60%**, với giả định tập dữ liệu và định nghĩa người dùng đã hợp lệ. **Không thể kết luận chắc** tỷ lệ hoàn thành đơn đầu trong 14 ngày cho toàn bộ cohort bằng 3.000 / 10.000 = 30% khi một phần cohort chưa đủ 14 ngày theo dõi; số này là tỷ lệ ghi nhận tại thời điểm trích xuất và có thể thấp hơn tỷ lệ cuối cùng. Cần chốt cohort đã chín hoặc dùng phương pháp xử lý quan sát chưa hoàn tất phù hợp. Ngoài ra, cần kiểm tra 3.000 đơn đầu thuộc đúng tập 10.000 người và phép đo “đơn đầu” được định nghĩa thống nhất.
4. **Tiêu chí nghiệm thu:** Có định nghĩa các bước phễu và mốc thời gian; kiểm tra trùng ID và thiếu timestamp; tách cohort đủ 14 ngày; mỗi tỷ lệ có tử số, mẫu số; truy vấn hoặc notebook chạy lại được; báo cáo phân khúc có độ bất định; khuyến nghị phân biệt quan sát và giả thuyết nhân quả.
5. **Người quyết định:** Giám đốc Sản phẩm theo thẩm quyền được nêu, nhưng cần xác nhận ngân sách và phụ thuộc với nhóm Tăng trưởng. Không hứa rằng dashboard tự làm tăng chuyển đổi hoặc tìm được nguyên nhân nhân quả khi chưa có thiết kế đo tác động.

## 14. Checklist trước khi duyệt mục tiêu phân tích

- [ ] Quyết định kinh doanh, người có quyền chốt và hạn quyết định đã rõ.
- [ ] Mục tiêu kinh doanh và mục tiêu phân tích được tách riêng.
- [ ] Mục tiêu phân tích nêu cụ thể đối tượng, phạm vi, kỳ dữ liệu, bằng chứng và hạn.
- [ ] Các câu hỏi con có thể gắn với dữ liệu, phương pháp và đầu ra.
- [ ] Chỉ số có định nghĩa tử số, mẫu số, đơn vị, mốc thời gian và quy tắc loại trừ.
- [ ] Tiêu chí nghiệm thu kiểm tra được, có bằng chứng và người xác nhận.
- [ ] Đã kiểm tra tính khả thi, chất lượng, độ trễ và mức độ bất định của dữ liệu.
- [ ] Phạm vi mô tả, kiểm định nhân quả hoặc dự báo được phân biệt rõ.
- [ ] Có kế hoạch xử lý khi dữ liệu thiếu, bằng chứng không đủ hoặc mục tiêu thay đổi.
- [ ] Báo cáo cuối có thể tái lập và chỉ ra hành động tiếp theo cùng những giới hạn.

**Ghi nhớ:** Một kế hoạch phân tích tốt không chỉ nói **“sẽ phân tích gì”** mà còn chỉ rõ **“khi nào phân tích được xem là hoàn thành, ai kiểm tra và kết quả giúp chọn quyết định nào”**. Khi ba yếu tố này được thống nhất, các bước xử lý dữ liệu bằng Python hoặc R, kiểm định, phân khúc và dự báo mới có tiêu điểm và tiêu chuẩn đánh giá đáng tin cậy.
