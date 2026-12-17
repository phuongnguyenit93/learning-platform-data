# Xác định người sử dụng và quyết định cần được hỗ trợ

## 1. Tại sao phải bắt đầu từ quyết định?

Trong **Business Intelligence (BI)**, mục tiêu của báo cáo không chỉ là trình bày số liệu mà là giúp một người hoặc một nhóm **ra quyết định đúng lúc, với đủ căn cứ và biết phải làm gì tiếp theo**. Một bảng điều khiển có nhiều biểu đồ vẫn có thể thất bại nếu người xem không tìm thấy thông tin cần thiết trước thời điểm phải quyết định.

Chẳng hạn, yêu cầu “làm dashboard doanh thu” có thể xuất phát từ những nhu cầu rất khác nhau:

- Tổng giám đốc cần quyết định **tăng đầu tư vào khu vực nào** trong quý tới; họ quan tâm xu hướng doanh thu, lợi nhuận và mức độ đóng góp của từng khu vực.
- Trưởng vùng cần quyết định **cửa hàng nào phải được hỗ trợ trong tuần này**; họ cần phát hiện ngoại lệ và tìm nguyên nhân chênh lệch so với kế hoạch.
- Quản lý cửa hàng cần quyết định **đặt thêm hoặc điều chuyển mặt hàng nào trong ngày**; họ cần dữ liệu ở cấp cửa hàng – mã hàng, cập nhật gần thời điểm hành động.

Cả ba có thể cùng sử dụng dữ liệu bán hàng nhưng **quyết định, độ chi tiết, nhịp sử dụng và hành động** khác nhau. Nếu chỉ hỏi “muốn xem biểu đồ gì?”, nhóm BI rất dễ tạo ra sản phẩm được mở xem nhưng ít được dùng để làm việc.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt người yêu cầu, người sử dụng, người ra quyết định, người thực hiện và người sở hữu dữ liệu.
2. Phỏng vấn các bên liên quan để tìm **quyết định thực tế** đằng sau một yêu cầu báo cáo còn mơ hồ.
3. Mô tả một quyết định bằng bối cảnh, lựa chọn, thông tin cần có, thời hạn và hành động tiếp nối.
4. Chuyển mô tả đó thành yêu cầu báo cáo có thể kiểm chứng và thống nhất thứ tự ưu tiên.

## 2. Từ mục tiêu kinh doanh đến báo cáo có thể hành động

Các khái niệm dưới đây có quan hệ với nhau nhưng không đồng nghĩa:

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong bán lẻ |
|---|---|---|
| Mục tiêu kinh doanh | Doanh nghiệp muốn cải thiện kết quả gì? | Giảm số lần hết hàng ở các cửa hàng. |
| Quyết định | Ai cần lựa chọn giữa những phương án nào? | Trưởng vùng chọn mã hàng và cửa hàng cần đề xuất điều chuyển. |
| Câu hỏi phân tích | Cần biết điều gì trước khi chọn? | Mã nào có nguy cơ hết trong vài ngày tới? Cửa hàng nào còn dư? |
| Tín hiệu/chỉ số | Bằng chứng nào giúp so sánh phương án? | Tồn khả dụng, tốc độ bán, số ngày phủ hàng, thời điểm cập nhật. |
| Báo cáo/giao diện | Người dùng tiếp cận bằng chứng thế nào? | Danh sách rủi ro theo cửa hàng – mã hàng, có lọc và xem chi tiết. |
| Hành động | Sau khi xem, ai làm gì, trong bao lâu? | Trưởng vùng gửi đề xuất; bộ phận kho kiểm tra và duyệt điều chuyển. |
| Kết quả | Làm sao biết quyết định có ích? | Thời gian phát hiện và xử lý rủi ro giảm; tỷ lệ hết hàng được theo dõi. |

Một báo cáo BI thường trả lời các câu hỏi **điều gì đã xảy ra**, **vì sao xảy ra**, hoặc **điều gì có khả năng xảy ra**. Nhưng để hỗ trợ quyết định, nhóm triển khai còn phải xác định **người xem có thể làm gì khác đi nhờ câu trả lời đó**. Dự báo hoặc gợi ý tự động chỉ nên được đưa vào phạm vi khi có dữ liệu, quy trình và trách nhiệm kiểm soát phù hợp.

Có thể dùng chuỗi kiểm tra sau để truy vết mọi yêu cầu:

```mermaid
flowchart LR
    A["Mục tiêu kinh doanh"] --> B["Người chịu trách nhiệm và quyết định"]
    B --> C["Câu hỏi cần trả lời"]
    C --> D["Dữ liệu và chỉ số cần dùng"]
    D --> E["Báo cáo tại thời điểm cần"]
    E --> F["Hành động và người thực hiện"]
    F --> G["Kết quả và phản hồi"]
    G -. "Điều chỉnh nhu cầu" .-> B
```

Nếu không thể nối một thành phần của báo cáo với câu hỏi, quyết định hoặc yêu cầu kiểm soát cụ thể, cần xem lại giá trị của thành phần đó.

## 3. Xác định đúng người sử dụng và các bên liên quan

### 3.1. Một yêu cầu có nhiều vai trò

Người gửi yêu cầu chưa chắc là người sẽ dùng báo cáo hằng ngày. Trong một dự án BI, tối thiểu cần nhận diện các vai trò sau:

| Vai trò | Trách nhiệm đối với yêu cầu | Điều cần xác minh |
|---|---|---|
| **Nhà tài trợ/chủ yêu cầu** (*sponsor*) | Xác nhận mục tiêu kinh doanh, nguồn lực và mức ưu tiên. | Kết quả kinh doanh nào khiến dự án đáng đầu tư? |
| **Chủ quyết định** (*decision owner*) | Chịu trách nhiệm chọn phương án hoặc phê duyệt phương án. | Quyết định cụ thể là gì, khi nào diễn ra và giới hạn thẩm quyền ở đâu? |
| **Người sử dụng trực tiếp** (*report consumer*) | Đọc, lọc, phân tích hoặc nhận báo cáo định kỳ. | Họ tìm thông tin theo thứ tự nào, trong tình huống nào? |
| **Người thực hiện** (*action owner*) | Thực hiện việc phát sinh sau quyết định. | Họ cần đầu ra gì để bắt đầu và báo hoàn tất? |
| **Chuyên gia nghiệp vụ** (*subject-matter expert*) | Giải thích thuật ngữ, ngoại lệ và quy trình thực tế. | Có quy tắc hay trường hợp ngoại lệ nào báo cáo phải phản ánh? |
| **Chủ sở hữu/quản trị dữ liệu** (*data owner/steward*) | Xác nhận ý nghĩa, chất lượng, nguồn và quyền sử dụng dữ liệu. | Chỉ số được định nghĩa thế nào, ai xử lý sai lệch? |
| **Nhóm BI/kỹ thuật** | Chuyển nhu cầu thành mô hình dữ liệu, báo cáo và cơ chế cập nhật. | Giải pháp có khả thi với dữ liệu và hạ tầng đang có không? |

Một người có thể giữ nhiều vai trò, nhưng **phê duyệt quyết định** và **thực hiện hành động** phải được ghi rõ nếu thuộc hai người khác nhau. Ví dụ, trưởng vùng được quyền đề xuất chuyển hàng, còn quản lý kho phải duyệt và thực hiện; dashboard không được ngầm hiểu người xem có quyền tự chuyển hàng.

### 3.2. Phân nhóm theo công việc, không theo chức danh đơn thuần

Chức danh là điểm bắt đầu, chưa đủ để thiết kế trải nghiệm sử dụng. Hai quản lý cùng cấp có thể phụ trách khu vực, mục tiêu hoặc quyền truy cập khác nhau. Nên lập **hồ sơ nhóm người sử dụng** từ nhiệm vụ thực tế:

| Nhóm sử dụng | Quyết định điển hình | Nhịp quyết định | Độ chi tiết thường cần | Cách tiếp nhận phù hợp |
|---|---|---|---|---|
| Ban điều hành | Điều chỉnh trọng tâm đầu tư hoặc phân bổ ngân sách. | Tháng/quý | Công ty, khu vực, ngành hàng, xu hướng. | Tổng quan có giải thích biến động và khả năng đi sâu. |
| Trưởng vùng kinh doanh | Chọn cửa hàng/mặt hàng cần can thiệp. | Tuần hoặc khi có ngoại lệ | Vùng → cửa hàng → mã hàng. | Danh sách ưu tiên, so sánh và bộ lọc theo vùng. |
| Quản lý cửa hàng | Đặt hàng, kiểm tra tồn và xử lý thiếu hàng. | Hằng ngày | Cửa hàng, mã hàng, thời điểm gần nhất. | Bảng tác nghiệp hoặc cảnh báo cô đọng. |
| Chuyên viên phân tích | Kiểm tra nguyên nhân, đối soát, đề xuất cải tiến. | Theo đợt phân tích | Dữ liệu có thể phân rã và truy vết. | Chi tiết định nghĩa, xuất dữ liệu được phép và dấu thời gian. |

Đây là ví dụ minh họa, không phải cấu hình chuẩn cho mọi doanh nghiệp. Cần xác nhận lại với người làm công việc đó. Một số người chỉ **nhận thông tin**, số khác có **quyền quyết định**; không nên xây cùng một màn hình cho tất cả chỉ vì họ có thể truy cập chung một hệ thống.

### 3.3. Chọn đúng người để khảo sát và xác nhận

Để tránh chỉ nghe góc nhìn của người tài trợ, nên tiếp cận:

1. Người có quyền quyết định hoặc phê duyệt kết quả.
2. Người sẽ mở báo cáo ở thời điểm ra quyết định, gồm cả người làm việc trực tiếp tại hiện trường.
3. Người thực thi sau quyết định để kiểm tra đầu ra có sử dụng được không.
4. Người hiểu dữ liệu nguồn, ngoại lệ nghiệp vụ và quyền truy cập.

Với mỗi nhóm, ghi số người đại diện đã trao đổi, phạm vi họ phụ trách và các khác biệt quan sát được. Tránh suy luận rằng ý kiến của một quản lý đại diện cho toàn bộ mạng lưới cửa hàng. Nếu hai nhóm yêu cầu trái nhau, ghi rõ mâu thuẫn và người có trách nhiệm chốt; đừng âm thầm chọn một cách hiểu.

## 4. Khai thác quyết định thực tế từ cuộc trao đổi

### 4.1. Bắt đầu bằng một trường hợp đã xảy ra

Người dùng thường diễn đạt nhu cầu dưới dạng giải pháp: “Tôi cần biểu đồ tròn doanh thu”, “Hãy gửi Excel mỗi sáng”, hoặc “Cần dữ liệu thời gian thực”. Những phát biểu này là **đầu vào để tìm hiểu**, chưa phải đặc tả cuối cùng.

Thay vì hỏi ngay loại biểu đồ, hãy hỏi về **lần gần nhất họ phải ra quyết định**:

- “Tuần trước anh/chị đã phải quyết định điều gì liên quan đến chỉ tiêu này?”
- “Khi đó có những phương án nào? Ai chọn phương án cuối cùng?”
- “Anh/chị đã mở báo cáo nào, hỏi ai hoặc tự ghép dữ liệu gì?”
- “Thông tin nào đến quá muộn, thiếu chi tiết hoặc không đáng tin?”
- “Sau khi biết kết quả, ai đã hành động? Điều gì xảy ra nếu không hành động?”

Một trường hợp cụ thể giúp phân biệt nhu cầu thật với thói quen xem báo cáo. Ví dụ, người dùng đòi “theo dõi doanh thu theo giờ”, nhưng thực tế chỉ ra quyết định mỗi sáng trước 9 giờ. Khi đó, cập nhật đầy đủ trước 8 giờ có thể quan trọng hơn việc cố hiển thị biểu đồ mỗi phút.

### 4.2. Bộ câu hỏi phỏng vấn theo sáu nhóm

| Nhóm câu hỏi | Câu hỏi gợi mở | Thông tin đầu ra |
|---|---|---|
| **Bối cảnh và trách nhiệm** | “Anh/chị phụ trách kết quả nào? Ai đánh giá hoặc phê duyệt công việc?” | Người chịu trách nhiệm, phạm vi và quyền hạn. |
| **Quyết định và lựa chọn** | “Khi số liệu tăng/giảm, anh/chị chọn giữa những phương án gì? Có ngưỡng nào kích hoạt hành động?” | Phương án, điều kiện, quy tắc nghiệp vụ. |
| **Thời điểm sử dụng** | “Hạn chót của quyết định là lúc nào? Dữ liệu chậm bao lâu thì không còn dùng được?” | Nhịp quyết định, độ mới cần thiết và hạn bàn giao. |
| **Bằng chứng và mức chi tiết** | “Anh/chị so sánh theo vùng, cửa hàng, sản phẩm hay đơn hàng? Cần xem lại bao lâu?” | Chỉ số, chiều phân tích, độ hạt, lịch sử. |
| **Tin cậy và quyền truy cập** | “Chỉ số này hiện được tính ở đâu? Khi hai nguồn khác nhau, ai chốt? Ai không được xem chi tiết?” | Định nghĩa, nguồn, kiểm soát chất lượng, phân quyền. |
| **Hành động và hiệu quả** | “Ai nhận kết quả? Hành động mất bao lâu? Dấu hiệu nào chứng minh báo cáo đã giúp ích?” | Luồng công việc và tiêu chí thành công. |

Trong phỏng vấn, cần phân biệt **quyết định theo lịch** (ví dụ họp mỗi thứ Hai), **quyết định phát sinh theo sự kiện** (ví dụ tồn kho xuống dưới mức kiểm tra) và **tra cứu theo nhu cầu** (ví dụ giải thích biến động bất thường). Ba cách sử dụng này có yêu cầu phân phối thông tin khác nhau.

### 4.3. Đối chiếu lời kể với thực tế

Một vòng khảo sát hiệu quả không chỉ dựa vào phỏng vấn. Có thể:

- Xem báo cáo, bảng Excel, ảnh chụp màn hình hoặc email tổng hợp đang được dùng để hiểu cấu trúc công việc hiện tại.
- Quan sát ngắn một cuộc họp điều hành hoặc thao tác ra quyết định để nhận ra bước lọc, so sánh, hỏi lại số liệu.
- Đi ngược một quyết định đã xảy ra: dữ liệu có tại thời điểm đó, người nhận, thời gian xử lý và kết quả sau đó.
- Xác nhận với chủ dữ liệu xem chỉ số mong muốn có tồn tại, được cập nhật khi nào và có ngoại lệ gì.

Nếu không có bằng chứng cho một yêu cầu, đánh dấu đó là **giả định cần kiểm chứng**. Không biến giả định “chắc cần số liệu theo giờ” thành cam kết triển khai.

## 5. Đặc tả một quyết định rõ ràng

### 5.1. Mẫu câu quyết định

Một mô tả hữu ích có thể viết theo khuôn:

> **Khi** [thời điểm hoặc sự kiện], **[vai trò]** phải chọn **[phương án/hành động]** cho **[phạm vi]**, dựa trên **[thông tin và điều kiện]**, trước **[hạn chót]**, nhằm **[kết quả mong muốn]**. **[Vai trò khác, nếu có]** sẽ phê duyệt hoặc thực hiện bước tiếp theo.

Ví dụ:

> Mỗi sáng thứ Hai, trước 10 giờ, trưởng vùng kiểm tra các mã hàng có nguy cơ hết tại 20 cửa hàng, chọn những trường hợp cần **đề xuất điều chuyển** dựa trên tồn khả dụng, tốc độ bán 7 ngày và dữ liệu cập nhật trước 8 giờ. Đề xuất chuyển đến quản lý kho duyệt trong ngày, nhằm giảm tình trạng thiếu hàng mà không tạo tồn dư không cần thiết.

Mẫu trên buộc làm rõ sáu điểm: **ai**, **khi nào**, **chọn gì**, **dựa vào đâu**, **hành động tiếp theo là gì**, và **vì sao quyết định có giá trị**. Đây là căn cứ để yêu cầu thêm trường dữ liệu hoặc loại bỏ một biểu đồ không cần thiết.

### 5.2. Phân loại quyết định để xác định mức thông tin

| Loại quyết định | Ví dụ | Đặc điểm yêu cầu thông tin |
|---|---|---|
| **Chiến lược** | Chọn khu vực mở rộng trong năm tới. | Xu hướng dài hạn, nhiều nguồn, giả định và mức bất định được giải thích. |
| **Chiến thuật** | Phân bổ mục tiêu và nguồn lực giữa các vùng trong tháng. | So sánh hiệu quả, phân tích nguyên nhân, khả năng xem theo nhóm. |
| **Tác nghiệp** | Xử lý mã hàng có nguy cơ hết tại một cửa hàng hôm nay. | Chi tiết đủ để thực hiện, dữ liệu cập nhật đúng hạn, người nhận rõ ràng. |
| **Theo ngoại lệ/sự kiện** | Kiểm tra đơn hàng giao trễ vượt ngưỡng đã thống nhất. | Định nghĩa ngưỡng, điều kiện loại trừ, cơ chế báo cho đúng người. |

Tần suất xem báo cáo **không tự động bằng** tần suất cập nhật dữ liệu. Báo cáo được xem hằng tuần có thể cần dữ liệu chốt hằng ngày; ngược lại, màn hình mở liên tục không có nghĩa mọi chỉ số phải làm mới theo giây. Hãy xác định thời điểm chốt quyết định trước rồi mới thỏa thuận độ trễ chấp nhận được.

### 5.3. Kiểm tra một quyết định có đủ cụ thể hay chưa

Thử hỏi năm câu:

1. Có nêu được **hai hoặc nhiều phương án thực tế**, kể cả “không can thiệp”, mà người ra quyết định phải cân nhắc không?
2. Có biết **cấp dữ liệu** nào giúp phân biệt các phương án không?
3. Có thời điểm mà thông tin phải sẵn sàng và thời điểm sau đó thông tin trở nên quá muộn không?
4. Có thể nói **ai thực hiện việc gì** sau khi nhìn thấy tín hiệu không?
5. Có cách nhận biết quyết định hoặc quy trình đã được cải thiện không?

Nếu vẫn chỉ có câu “để lãnh đạo nắm tình hình”, hãy tiếp tục tìm hiểu. Theo dõi tình hình có thể hữu ích, nhưng cần xác định tình huống nào khiến người nhận đổi hành động hoặc yêu cầu phân tích sâu hơn.

## 6. Chuyển quyết định thành yêu cầu báo cáo

Khi đã xác định được quyết định, nhóm BI có thể đi từ **câu hỏi nghiệp vụ** đến thông số của báo cáo. Không bắt đầu bằng việc chọn Excel, Power BI, Tableau hay Looker; những công cụ này chỉ là phương tiện triển khai sau khi hiểu nội dung và cách sử dụng.

### 6.1. Bản đồ truy vết yêu cầu

| Cần đặc tả | Nội dung phải ghi rõ | Ví dụ cho quyết định điều chuyển hàng |
|---|---|---|
| Người dùng và quyền hạn | Ai xem, ai quyết định, ai phê duyệt, phạm vi dữ liệu được xem. | Trưởng vùng xem cửa hàng thuộc vùng; quản lý kho duyệt đề xuất. |
| Câu hỏi ưu tiên | Người dùng phải có được câu trả lời nào? | Mã nào sắp thiếu, thiếu ở đâu, nơi nào có khả năng hỗ trợ? |
| Chỉ số và định nghĩa | Tử số, mẫu số, kỳ tính, ngoại lệ, đơn vị. | Tồn khả dụng, lượng bán ròng 7 ngày, số ngày phủ hàng ước tính. |
| Chiều và độ hạt | Mức chi tiết thấp nhất để quyết định. | Cửa hàng – mã hàng – ngày; tổng hợp theo vùng khi cần. |
| Thời gian | Kỳ quan sát, thời điểm cập nhật, hạn sử dụng. | Bán 7 ngày gần nhất; ảnh chụp tồn trước 8 giờ thứ Hai. |
| Điều kiện và ngoại lệ | Ngưỡng nào kích hoạt kiểm tra? Trường hợp nào không kết luận được? | Đề nghị kiểm tra khi phủ hàng dưới 3 ngày; bán bằng 0 phải hiển thị riêng. |
| Đầu ra và hành động | Cần bảng, chỉ báo, bộ lọc, danh sách giao việc hay file xuất? | Danh sách cần xem xét, có chủ xử lý và dấu thời gian dữ liệu. |
| Chấp nhận và đo hiệu quả | Kịch bản kiểm tra, độ tin cậy tối thiểu và kết quả kỳ vọng. | Tính đúng ví dụ mẫu, nêu dữ liệu thiếu, hỗ trợ xử lý đúng hạn. |

Ngưỡng **3 ngày** ở ví dụ chỉ là giả định dùng để thiết kế; ngưỡng thực tế cần được người có trách nhiệm phê duyệt theo thời gian nhập hàng, nhu cầu và khả năng điều chuyển. Một dashboard không nên tự biến ngưỡng minh họa thành chính sách vận hành.

### 6.2. Đi sâu đến độ hạt, ngữ cảnh và định nghĩa

Giả sử có dữ liệu minh họa của một mã hàng A tại hai cửa hàng, trong cùng một thời điểm chốt:

| Cửa hàng | Tồn khả dụng | Số lượng bán ròng 7 ngày | Bán trung bình/ngày | Số ngày phủ hàng ước tính |
|---|---:|---:|---:|---:|
| C01 | 12 sản phẩm | 60 sản phẩm | 60 / 7 ≈ 8,57 | 12 / (60 / 7) = **1,4 ngày** |
| C02 | 80 sản phẩm | 35 sản phẩm | 35 / 7 = 5 | 80 / 5 = **16 ngày** |

Trong cách tính minh họa:

```text
Bán trung bình/ngày = Số lượng bán ròng trong 7 ngày / 7
Số ngày phủ hàng ước tính = Tồn khả dụng / Bán trung bình/ngày
```

Các phép tính trên giả định **7 ngày đều là ngày bán hợp lệ**, hàng trả lại đã được xử lý nhất quán, số tồn cùng thời điểm chốt và không có biến động khuyến mãi đáng kể. Trong dự án thật cần thống nhất cách tính tồn khả dụng, cách xử lý ngày đóng cửa, hàng đặt trước, đơn hủy, hàng đang chuyển và những ngày thiếu dữ liệu. Nếu mẫu số bằng 0 hoặc dữ liệu thiếu, báo cáo phải thể hiện “không xác định/chưa đủ dữ liệu” theo quy tắc đã phê duyệt, thay vì mặc định là 0 ngày.

Với ngưỡng kiểm tra giả định dưới 3 ngày, C01 cần được xem xét. Tuy nhiên, **1,4 ngày không đủ để tự quyết định chuyển hàng**: người có trách nhiệm còn phải xác nhận tồn thực tế, thời gian giao, nhu cầu sắp tới, hàng đang về, khả năng xuất ở C02 và quy định phê duyệt. Vai trò của BI ở bước này là chỉ đúng trường hợp cần xem xét và cung cấp chứng cứ đủ rõ.

Một bảng chỉ có “tồn kho toàn vùng = 92 sản phẩm” sẽ không hỗ trợ tốt quyết định này: số tổng có thể che mất việc C01 sắp hết hàng trong khi C02 tồn nhiều. Đó là lý do **mức chi tiết** phải đi từ quyết định, không đi từ thói quen trình bày.

### 6.3. Phân biệt yêu cầu chức năng và điều kiện sử dụng được

**Yêu cầu chức năng** mô tả người dùng có thể làm gì với báo cáo:

- Lọc danh sách theo vùng, cửa hàng, mã hàng và mức rủi ro.
- Xem giá trị chỉ số, đơn vị, kỳ tính, số liệu so sánh và lý do một dòng được gắn cờ.
- Mở chi tiết để xem tốc độ bán và diễn biến tồn trong khoảng thời gian cần thiết.
- Tải danh sách được phép sử dụng hoặc chuyển tiếp cho người thực hiện theo quy trình hiện có.

**Điều kiện sử dụng được** mô tả giới hạn mà nếu thiếu, báo cáo không còn đáng tin hoặc không đến kịp:

- **Độ mới:** dữ liệu phải sẵn sàng trước thời điểm quyết định; hiển thị thời điểm cập nhật cuối.
- **Độ đầy đủ và chính xác:** các nguồn dữ liệu quan trọng phải được đối soát; phần thiếu hoặc chậm phải được gắn nhãn.
- **Quyền truy cập:** người dùng chỉ được xem phạm vi được phép, nhất là thông tin khách hàng, nhân sự hoặc dữ liệu nhạy cảm.
- **Khả năng sử dụng:** số liệu, định nghĩa và trạng thái ngoại lệ phải dễ hiểu với nhóm công việc mục tiêu.
- **Vận hành:** xác định người theo dõi lỗi cập nhật, kênh thông báo và cách xử lý khi báo cáo không khả dụng.

Các ngưỡng chất lượng như tỷ lệ đầy đủ, thời gian chờ hay thời điểm hoàn thành phải được **thống nhất theo tác động nghiệp vụ và đo thử trên dữ liệu thật**, không chọn tùy ý chỉ vì công cụ có thể đạt được.

## 7. Tình huống xuyên suốt: biến “dashboard tồn kho” thành quyết định cụ thể

Một doanh nghiệp bán lẻ giả định có **20 cửa hàng**. Trưởng vùng yêu cầu: “Cần dashboard tồn kho để biết tình hình.” Nhóm BI tổ chức trao đổi với trưởng vùng, quản lý hai cửa hàng, quản lý kho và người phụ trách dữ liệu bán hàng.

### 7.1. Kết quả khảo sát

| Phát hiện | Ý nghĩa với thiết kế |
|---|---|
| Trưởng vùng họp rà soát vào 10 giờ sáng thứ Hai. | Danh sách ưu tiên phải có trước cuộc họp, không cần mặc định cập nhật từng phút. |
| Quyết định chính là **đề xuất điều chuyển** các mã có nguy cơ thiếu, trước khi đặt bổ sung. | Cần phân biệt đề xuất với quyền phê duyệt của kho. |
| Hai báo cáo hiện tại dùng cách tính tồn khác nhau. | Phải thống nhất định nghĩa “tồn khả dụng” với chủ dữ liệu trước khi dùng. |
| Người dùng thường mở chi tiết mã hàng khi thấy cảnh báo. | Cần xem tới mức cửa hàng – mã hàng, kèm dữ liệu để giải thích cờ rủi ro. |
| Một số cửa hàng gửi dữ liệu bán hàng chậm. | Phải hiển thị độ mới và không xếp hạng bằng dữ liệu lỗi như thể đã đầy đủ. |
| Quản lý kho cần kiểm tra khả năng chuyển và lịch vận chuyển. | Báo cáo cung cấp đầu vào để kiểm tra; chưa kết luận lệnh chuyển tự động. |

### 7.2. Bản yêu cầu quyết định đã làm rõ

| Trường | Nội dung chốt thử nghiệm |
|---|---|
| **Mục tiêu** | Giảm trường hợp thiếu hàng không được phát hiện kịp, đồng thời tránh điều chuyển gây thiếu ở nơi xuất. |
| **Người ra quyết định** | Trưởng vùng chọn danh sách **đề xuất**; quản lý kho phê duyệt khả năng điều chuyển. |
| **Người sử dụng chính** | Trưởng vùng; người dùng hỗ trợ là quản lý cửa hàng và kho theo quyền tương ứng. |
| **Quyết định** | Mỗi thứ Hai chọn mã hàng/cửa hàng cần kiểm tra và đề xuất điều chuyển trong tuần. |
| **Câu hỏi** | Điểm bán nào nguy cơ thiếu? Vì sao? Có điểm bán tiềm năng để chuyển không? |
| **Dữ liệu cần thiết** | Tồn khả dụng theo mã/cửa hàng tại mốc chốt; bán ròng 7 ngày; lịch cập nhật; thông tin hàng đang về nếu nguồn hỗ trợ. |
| **Quy tắc ban đầu** | Gắn cờ **cần kiểm tra** nếu số ngày phủ dưới 3; kiểm tra thủ công trước khi đưa ra đề xuất. |
| **Thời điểm** | Dữ liệu sẵn sàng trước 8 giờ thứ Hai; trưởng vùng rà soát trước 10 giờ. |
| **Đầu ra tối thiểu** | Danh sách mã/cửa hàng ưu tiên, số liệu giải thích, bộ lọc vùng và dấu thời gian cập nhật. |
| **Giới hạn quyền** | Trưởng vùng chỉ xem dữ liệu các cửa hàng được phân công; phê duyệt chuyển hàng vẫn thuộc quy trình kho. |
| **Điều kiện cần kiểm chứng** | Định nghĩa tồn, ngưỡng 3 ngày, độ đầy đủ của nguồn và khả năng xem lịch hàng về. |
| **Kết quả đo lường** | Thời gian phát hiện đến lúc lập đề xuất; tỷ lệ trường hợp thiếu hàng được ghi nhận theo kỳ. |

Đây là **bản yêu cầu thử nghiệm**, chưa phải lời hứa rằng ngưỡng hay dữ liệu nguồn đã được xác nhận. Nhóm BI cần dùng mẫu dữ liệu và tình huống thực tế để kiểm chứng từng dòng trước khi chốt phạm vi triển khai.

### 7.3. Viết tiêu chí nghiệm thu từ quyết định

Thay vì tiêu chí “dashboard đẹp, hiển thị nhanh”, có thể đặt các tình huống kiểm tra cụ thể:

1. **Kịch bản tính toán:** Khi C01 có 12 sản phẩm tồn khả dụng và bán ròng 60 sản phẩm trong 7 ngày hợp lệ, báo cáo hiển thị khoảng **1,4 ngày phủ hàng** và gắn cờ “cần kiểm tra” nếu ngưỡng đã được duyệt là dưới 3 ngày.
2. **Kịch bản giải thích:** Khi trưởng vùng chọn một dòng cảnh báo, họ xem được giá trị đầu vào, kỳ tính và thời điểm chốt để giải thích lý do gắn cờ.
3. **Kịch bản dữ liệu lỗi:** Nếu một cửa hàng chưa gửi dữ liệu đủ cho kỳ tính, hệ thống đánh dấu chưa đủ dữ liệu theo quy tắc đã thống nhất, không đưa ra kết luận rủi ro như thể dữ liệu đầy đủ.
4. **Kịch bản đúng hạn:** Trước thời điểm rà soát đã thỏa thuận, người dùng thấy bản cập nhật hợp lệ; nếu cập nhật lỗi, báo cáo hiển thị trạng thái lỗi hoặc độ trễ đủ rõ để tránh quyết định nhầm.
5. **Kịch bản quyền hạn:** Trưởng vùng chỉ truy cập các cửa hàng thuộc phạm vi được cấp và không bị hiểu nhầm là đã có quyền phê duyệt lệnh chuyển.

Tiêu chí phải kiểm tra được bằng dữ liệu mẫu, thời điểm thực và tài khoản thử nghiệm phù hợp. Các mục phụ thuộc vào thống nhất nghiệp vụ cần ghi **chưa duyệt**, thay vì âm thầm coi là đã được chấp nhận.

## 8. Ưu tiên yêu cầu theo giá trị quyết định

Sau khảo sát, danh sách mong muốn thường dài hơn nguồn lực triển khai. Hãy ưu tiên **trường hợp ra quyết định** trước khi ưu tiên từng biểu đồ. Có thể chấm mỗi nhu cầu theo bốn tiêu chí với thang 1–5, thống nhất ý nghĩa điểm trước khi chấm:

| Tiêu chí | Câu hỏi hướng dẫn | Điểm cao có nghĩa là |
|---|---|---|
| Tác động kinh doanh | Nếu quyết định được cải thiện, tác động dự kiến ra sao? | Ảnh hưởng đáng kể đến mục tiêu quan trọng. |
| Tính cấp thiết | Thời điểm bỏ lỡ quyết định có tạo tổn thất rõ rệt không? | Phải xử lý sớm, có hạn chót thực tế. |
| Khả năng hành động | Có người và quy trình có thể sử dụng kết quả không? | Có chủ quyết định, phương án và bước tiếp theo rõ ràng. |
| Khả thi về dữ liệu | Dữ liệu cần có, định nghĩa thống nhất và cập nhật đúng hạn không? | Có thể chứng minh tính khả thi bằng nguồn hiện tại. |

Không cộng điểm một cách máy móc nếu một nhu cầu có rủi ro dữ liệu nghiêm trọng: nhu cầu tác động cao nhưng dữ liệu chưa tin cậy có thể cần **giai đoạn làm sạch/định nghĩa dữ liệu** trước khi đưa vào vận hành. Ngược lại, một báo cáo rất dễ làm nhưng không gắn với hành động rõ ràng không nên được ưu tiên chỉ vì triển khai nhanh.

Với ví dụ 20 cửa hàng, phạm vi tối thiểu hợp lý có thể gồm danh sách rủi ro, chỉ số giải thích, kiểm tra độ mới và phân quyền. Các tính năng như tự dự báo nhu cầu, đề xuất điều chuyển tối ưu hay thiết kế bản trình bày cho toàn công ty cần được đánh giá riêng về giá trị, dữ liệu và trách nhiệm vận hành.

## 9. Thống nhất yêu cầu giữa nghiệp vụ, dữ liệu và nhóm BI

Việc “người dùng đồng ý với giao diện” chưa đủ để coi yêu cầu hoàn chỉnh. Nên tổ chức một vòng rà soát ngắn với ba loại xác nhận:

1. **Nghiệp vụ xác nhận quyết định:** ai chịu trách nhiệm, lựa chọn, ngưỡng, ngoại lệ, thời hạn và hành động sau báo cáo.
2. **Chủ dữ liệu xác nhận căn cứ:** định nghĩa chỉ số, nguồn, quy tắc đối soát, khả năng cập nhật và phạm vi được phép truy cập.
3. **Nhóm BI xác nhận cách đáp ứng:** mức dữ liệu, các trường/bộ lọc, cách biểu diễn, điều kiện vận hành và kịch bản kiểm thử.

Buổi rà soát nên dùng **hai hoặc ba tình huống gần với thực tế**: một trường hợp bình thường, một trường hợp cần can thiệp và một trường hợp dữ liệu lỗi. Hỏi người dùng: “Với thông tin này, anh/chị quyết định gì? Có cần gọi ai để làm rõ không?” Nếu người dùng vẫn phải ghép thủ công nhiều nguồn hoặc hỏi lại ý nghĩa chỉ số, yêu cầu chưa được làm rõ đủ.

Khi quyết định, vai trò hoặc quy tắc thay đổi, cập nhật lại bản yêu cầu cùng người phê duyệt và lý do thay đổi. Điều này giúp phân biệt **thay đổi nhu cầu kinh doanh** với **lỗi của báo cáo** sau triển khai.

### Mẫu phiếu thu thập yêu cầu có thể sử dụng lại

```text
Mã yêu cầu:
Mục tiêu kinh doanh / vấn đề đang gặp:
Nhóm sử dụng trực tiếp và phạm vi trách nhiệm:
Chủ quyết định / người phê duyệt / người thực hiện:
Quyết định phải đưa ra (các phương án):
Tình huống kích hoạt và hạn chót:
Câu hỏi cần trả lời trước khi quyết định:
Chỉ số cần có, đơn vị và định nghĩa dự kiến:
Mức chi tiết / chiều lọc / kỳ lịch sử:
Nguồn dữ liệu, chủ dữ liệu và giả định cần xác minh:
Độ mới, độ đầy đủ và ngoại lệ chấp nhận được:
Giới hạn quyền truy cập:
Đầu ra mong muốn và bước hành động tiếp theo:
Cách kiểm tra đúng/sai bằng tình huống mẫu:
Chỉ dấu đo hiệu quả và cách lấy số liệu gốc (baseline):
Mức ưu tiên, phụ thuộc và vấn đề còn mở:
Người xác nhận nghiệp vụ / dữ liệu / BI, ngày xác nhận:
```

Phiếu này là công cụ trao đổi; không phải mọi trường đều được điền xong sau một cuộc họp. Các mục chưa biết phải được gắn chủ sở hữu và ngày cần xác nhận trước khi trở thành cam kết.

## 10. Các sai lầm thường gặp

| Dấu hiệu | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ hỏi “muốn biểu đồ nào?” | Có giao diện nhưng chưa rõ quyết định. | Hỏi về một tình huống ra quyết định đã xảy ra và lựa chọn thực tế. |
| Chỉ phỏng vấn người tài trợ | Bỏ lỡ thao tác và ngoại lệ của người dùng trực tiếp. | Gặp cả chủ quyết định, người thực hiện và chủ dữ liệu. |
| Coi mọi chức danh có cùng nhu cầu | Tổng hợp quá thô cho tác nghiệp hoặc quá chi tiết cho điều hành. | Xác định phạm vi công việc, nhịp và độ hạt của từng nhóm. |
| Gắn cờ chỉ dựa trên một chỉ số | Báo động giả hoặc đưa ra đề xuất không an toàn. | Ghi điều kiện, ngoại lệ, thời điểm dữ liệu và bước xác minh. |
| Không chốt định nghĩa chỉ số | Các phòng ban tranh luận về “số đúng”. | Giao chủ dữ liệu xác nhận công thức, nguồn và quy tắc đối soát. |
| Nhầm tần suất xem với tần suất cập nhật | Chi phí cao nhưng vẫn không đáp ứng hạn quyết định. | Xác định thời hạn ra quyết định và độ trễ chấp nhận được. |
| Không gắn báo cáo với người hành động | Cảnh báo xuất hiện nhưng không ai xử lý. | Chỉ định chủ quyết định, chủ thực hiện và luồng bàn giao. |
| Chỉ đo số lượt mở dashboard | Khó biết báo cáo có cải thiện công việc không. | Đo thêm thời gian ra quyết định, mức sử dụng trong quy trình và kết quả nghiệp vụ. |

## 11. Bài tập áp dụng và tự đối chiếu

**Tình huống.** Trưởng bộ phận marketing nói: “Tôi muốn một dashboard hiển thị thật nhiều chỉ số về chiến dịch quảng cáo, cập nhật liên tục.” Bộ phận này họp vào sáng thứ Tư để quyết định **tiếp tục, giảm hay tăng ngân sách** cho từng chiến dịch trong tuần. Dữ liệu chi tiêu quảng cáo có mỗi ngày; dữ liệu đơn hàng được đối soát vào sáng hôm sau.

**Yêu cầu thực hiện:**

1. Xác định ít nhất ba vai trò cần trao đổi trước khi chốt yêu cầu.
2. Viết một câu quyết định có người chịu trách nhiệm, các phương án, thời điểm và mục tiêu.
3. Nêu ít nhất bốn câu hỏi cần xác minh về chỉ số, độ trễ, phân đoạn hoặc hành động.
4. Đề xuất hai tiêu chí nghiệm thu giúp kiểm tra báo cáo thực sự hỗ trợ cuộc họp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Vai trò:** trưởng marketing là chủ quyết định; chuyên viên vận hành chiến dịch là người sử dụng/thực hiện; người phụ trách dữ liệu quảng cáo và đơn hàng xác nhận nguồn, định nghĩa và độ trễ. Nếu ngân sách cần cấp cao hơn phê duyệt, phải ghi thêm chủ phê duyệt.
- **Mô tả quyết định mẫu:** trước cuộc họp sáng thứ Tư, trưởng marketing chọn tăng, giữ hoặc giảm ngân sách từng chiến dịch, dựa trên chi phí và kết quả kinh doanh đã đối soát theo kỳ thống nhất, nhằm sử dụng ngân sách hiệu quả hơn; chuyên viên chiến dịch thực hiện thay đổi sau khi được duyệt.
- **Điều cần hỏi:** “Hiệu quả” đo bằng chỉ số nào và có tính hoàn/huỷ đơn không? Chiến dịch được ghép với đơn hàng ra sao? Cần dữ liệu tới hết ngày nào? Dữ liệu đối soát muộn có được gắn nhãn không? Có ngưỡng nào kích hoạt xem xét, và ai được tăng ngân sách tối đa bao nhiêu?
- **Tiêu chí nghiệm thu mẫu:** tại thời điểm họp, mỗi chiến dịch hiển thị dữ liệu của cùng kỳ và dấu thời gian chốt; khi một nguồn chưa đối soát, hệ thống cảnh báo rõ thay vì trình bày chỉ số hiệu quả như đã hoàn chỉnh.

</details>

**Điểm cốt lõi:** Một yêu cầu báo cáo BI chỉ đủ rõ khi có thể trả lời trọn vẹn: **ai sẽ sử dụng thông tin, để chọn việc gì, vào lúc nào, dựa trên bằng chứng nào, rồi ai hành động và kết quả được kiểm tra ra sao**. Các bước chuẩn hóa chỉ số, mô hình hóa dữ liệu và xây bảng điều khiển bằng Excel, Power BI, Tableau hoặc Looker sẽ hiệu quả hơn khi xuất phát từ chuỗi quyết định đã được xác nhận này.
