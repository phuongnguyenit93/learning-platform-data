# Lựa chọn báo cáo định kỳ, báo cáo ngoại lệ hoặc báo cáo tương tác

> **Chương:** Thiết kế báo cáo  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Một giám đốc muốn biết kết quả doanh thu đã chốt mỗi tháng; trưởng vùng cần được báo khi tỷ lệ hủy đơn vượt ngưỡng; nhà phân tích muốn tự lọc theo cửa hàng, sản phẩm và kênh để tìm nguyên nhân. Cả ba đều cần BI nhưng **không nhất thiết cần cùng một kiểu báo cáo**.

Nếu gửi báo cáo 50 trang hằng ngày khi người nhận chỉ cần hành động với ba trường hợp bất thường, họ dễ bỏ qua tín hiệu quan trọng. Ngược lại, nếu chỉ gửi cảnh báo mà không có bản tổng kết định kỳ, lãnh đạo có thể mất cái nhìn về toàn bộ kết quả. Dashboard tương tác cho phép khám phá, nhưng không tự bảo đảm rằng một vấn đề khẩn cấp sẽ được ai đó phát hiện và xử lý.

**Quy tắc chọn:** thiết kế hình thức báo cáo theo **quyết định, thời điểm cần quyết định, sự thay đổi của câu hỏi và hành động tiếp theo**; sau đó mới chọn biểu đồ và công cụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **báo cáo định kỳ**, **báo cáo ngoại lệ** và **báo cáo tương tác** theo mục đích, người dùng, độ mới và cách sử dụng.
2. Lựa chọn một hoặc phối hợp nhiều loại báo cáo dựa trên nhịp ra quyết định, ngưỡng rủi ro, nhu cầu phân tích nguyên nhân và điều kiện vận hành.
3. Viết đặc tả báo cáo gồm KPI, phạm vi, kỳ dữ liệu, hành động, chủ sở hữu, lịch phát hành, quyền và tiêu chí nghiệm thu.
4. Thiết kế quy tắc ngoại lệ có **ngưỡng, mẫu số tối thiểu, quản lý dữ liệu thiếu, chống cảnh báo lặp và cơ chế tiếp nhận**.
5. Thiết kế luồng khám phá tương tác không làm sai định nghĩa KPI hoặc vượt quyền dữ liệu.
6. Kiểm tra tính nhất quán giữa báo cáo định kỳ, bảng ngoại lệ và dashboard khi dùng cùng snapshot, bộ lọc và semantic layer.

## 2. Ba loại báo cáo giải quyết ba nhu cầu khác nhau

| Loại | Câu hỏi chính | Cách người dùng nhận/xem | Ví dụ |
|---|---|---|---|
| **Định kỳ (scheduled/recurring)** | “Kết quả của một kỳ đã xác định là gì, so với kế hoạch và kỳ trước ra sao?” | Bản chuẩn được phát hành theo lịch: ngày, tuần, tháng, quý | Báo cáo doanh thu tháng gửi sau khóa sổ |
| **Ngoại lệ (exception/alert-driven)** | “Điều gì vừa vượt ngưỡng cần chú ý hoặc can thiệp?” | Tín hiệu chỉ xuất hiện khi điều kiện được kiểm chứng là đúng | Cảnh báo tỷ lệ hủy đơn vượt 8% ở cửa hàng đủ mẫu |
| **Tương tác (interactive/self-service)** | “Vì sao xảy ra khác biệt, nếu đổi bộ lọc hoặc đi sâu vào nhóm này thì sao?” | Dashboard/Explore/PivotTable có filter, drill-down, drill-through, so sánh | Phân tích tỷ lệ hủy theo kênh, nhóm sản phẩm, cửa hàng |

Ba hình thức không loại trừ lẫn nhau. Một hệ thống tốt có thể tạo **bản tổng kết định kỳ**, **phát tín hiệu ngoại lệ** và cung cấp **màn hình tương tác để điều tra**, tất cả dựa trên chỉ số được định nghĩa thống nhất.

### 2.1. Báo cáo định kỳ: một nhịp kiểm điểm có thể dự đoán

Báo cáo định kỳ phù hợp khi người nhận có cuộc họp hoặc trách nhiệm quản trị theo chu kỳ ổn định. Nội dung thường cần **so với kỳ trước, so với kế hoạch, xu hướng, giải trình và việc cần làm**. Người dùng không phải mở một dashboard mỗi ngày để tìm xem báo cáo đã sẵn sàng hay chưa.

Một báo cáo “định kỳ” không có nghĩa gửi tệp bất kể chất lượng: cần biết dữ liệu đã đủ và đã được duyệt theo yêu cầu chưa. Nếu nguồn làm mới lỗi, nên ghi rõ **chưa phát hành, số liệu tạm thời hoặc kỳ trước còn hiệu lực**, thay vì tự gửi một tệp sai mà không đánh dấu.

### 2.2. Báo cáo ngoại lệ: tín hiệu có người nhận và có hành động

Báo cáo ngoại lệ chỉ hữu ích khi có thể trả lời: **điều kiện nào cần chú ý, quan trọng đến đâu, ai chịu trách nhiệm, hành động gì, trong bao lâu, và khi nào coi là đã xử lý?**

“Doanh thu giảm” chưa phải quy tắc đủ rõ. Cần định nghĩa so với kỳ nào, ngưỡng giảm bao nhiêu, dữ liệu cần đủ đến mức nào và điều kiện nào chỉ là nhiễu. Cảnh báo không nên là một số đỏ trên màn hình mà **không có chủ sở hữu hoặc luồng phản hồi**.

### 2.3. Báo cáo tương tác: công cụ trả lời nhiều câu hỏi tiếp nối

Báo cáo tương tác phù hợp khi người dùng cần tự phân rã KPI: thay cửa hàng, khoảng thời gian, kênh bán, sản phẩm hoặc nhóm khách, rồi xem đóng góp của từng nhóm. Tương tác phải dựa trên **chiều phân tích được phê duyệt**, quan hệ dữ liệu đúng hạt và cơ chế phân quyền ở tầng dữ liệu.

Tương tác **không** đồng nghĩa cấp quyền tải tất cả dòng giao dịch hoặc tự sửa công thức KPI. Một dashboard có thể cho phép người dùng lựa chọn mà vẫn khóa định nghĩa chỉ số, ghi rõ mốc dữ liệu và hạn chế truy cập theo vai trò.

## 3. Bắt đầu từ quyết định, không bắt đầu từ biểu đồ

Hãy điền các câu sau trước khi xây bất kỳ trang báo cáo nào:

1. **Ai** phải quyết định hoặc hành động? Người nhận là lãnh đạo, quản lý vận hành hay nhà phân tích?
2. **Họ cần quyết định điều gì?** Đánh giá kế hoạch, xử lý sự cố hay tìm nguyên nhân?
3. **Khi nào quyết định có giá trị?** Sau khóa sổ tháng, trong vòng hai giờ hay trong một buổi phân tích?
4. **Câu hỏi có cố định không?** Các KPI và chiều hiển thị có ổn định giữa các kỳ hay thay đổi theo phát hiện?
5. **Hành động có điều kiện kích hoạt rõ không?** Có ngưỡng, chủ sở hữu và chi phí không hành động?
6. **Nguồn dữ liệu có đáp ứng độ mới và chất lượng không?** Dữ liệu tạm thời có được phép dùng cho cảnh báo?
7. **Dữ liệu nào người dùng được phép xem?** Có giới hạn cửa hàng, nhóm khách, hợp đồng hoặc dữ liệu cá nhân?
8. **Điều gì chứng minh báo cáo thành công?** Được đọc đúng lịch, cảnh báo được giải quyết hay câu hỏi được giải thích bằng dữ liệu?

Từ câu trả lời, chọn hình thức **nhỏ nhất nhưng đủ để hỗ trợ quyết định**, không mặc định dashboard động là giải pháp cao cấp nhất.

### 3.1. Sơ đồ lựa chọn nhanh

~~~text
                      Bắt đầu: một quyết định cụ thể
                                   |
                  Có điều kiện kích hoạt rõ, cần hành động?
                            /                   \
                          Có                   Không
                          |                      |
               Báo cáo ngoại lệ          Câu hỏi/kỳ/định dạng
               + người nhận rõ           có lặp ổn định không?
                                            /       \
                                          Có         Không
                                          |           |
                                     Định kỳ       Tương tác
                                          \           /
                                           \         /
                                Có cần điều tra nguyên nhân?
                                             |
                                    Bổ sung trang tương tác
                                    khi có nhu cầu và quyền
~~~

Đây là **gợi ý khởi đầu**, không phải bộ luật cứng. Một cuộc họp định kỳ có thể cần dashboard tương tác ngay trong buổi họp; báo cáo ngoại lệ cũng cần trang chi tiết khi người nhận nhấp vào tín hiệu.

## 4. Ma trận lựa chọn có thể kiểm chứng

| Tiêu chí | Định kỳ | Ngoại lệ | Tương tác |
|---|---|---|---|
| **Nhịp quyết định** | Lặp theo lịch | Phát sinh khi vượt điều kiện | Theo câu hỏi của người dùng |
| **Câu hỏi** | Khá ổn định | Cụ thể, có ngưỡng | Mở rộng, cần phân tích tiếp |
| **Hành động chính** | Đánh giá, phân bổ nguồn lực, chốt kế hoạch | Phân công xử lý và theo dõi | So sánh, tìm nguyên nhân, kiểm tra giả thuyết |
| **Độ mới** | Phù hợp thời điểm phát hành; có thể cần số đã chốt | Phải đủ mới so với hạn phản ứng | Tùy ca sử dụng; hiển thị mốc refresh |
| **Đầu ra tối thiểu** | KPI, biến động, giải thích, quyết định | Quy tắc, mức độ, đối tượng, bằng chứng, owner | Bộ lọc, chiều phân tích, định nghĩa KPI, đường điều tra |
| **Rủi ro đặc thù** | Gửi số cũ/sai kỳ, quá nhiều trang | Alert fatigue, false positive, dữ liệu thiếu | Filter sai nghĩa, JOIN fanout, quá tải thông tin |
| **Tổ chức vận hành** | Lịch, người duyệt, danh sách nhận, phiên bản | SLA, người nhận, ACK, escalation, chống lặp | Semantic model, quyền, khả năng truy vấn, hướng dẫn |
| **Đo hiệu quả** | Đúng lịch, đúng số, hỗ trợ họp/ra quyết định | Độ đúng cảnh báo, thời gian phát hiện/khắc phục | Tỷ lệ trả lời được câu hỏi, số liệu nhất quán, thời gian phân tích |

### 4.1. Điều kiện bắt buộc trước khi lựa chọn

Không nên chọn hình thức chỉ vì nó trông hấp dẫn. Mỗi loại có điều kiện tối thiểu:

- **Định kỳ:** có định nghĩa kỳ và KPI ổn định, dữ liệu đủ/đã duyệt theo chính sách, danh sách người nhận và quy trình phát hành.
- **Ngoại lệ:** có ngưỡng được chủ nghiệp vụ đồng ý, nguồn đủ tin cậy ở thời điểm kiểm tra, người nhận thật và hành động/giới hạn phản hồi cụ thể.
- **Tương tác:** có mô hình dữ liệu bảo đảm phép lọc đúng, dữ liệu đủ chi tiết, quyền truy cập và phương án hiệu năng đáp ứng người dùng.

Nếu một điều kiện bắt buộc chưa đạt, giải quyết điều kiện đó trước; không dùng điểm số về tiện lợi để bỏ qua bảo mật hoặc phát tán một KPI chưa kiểm chứng.

### 4.2. Cách ưu tiên khi ngân sách và nhân lực hạn chế

Có thể đánh giá từng nhu cầu theo **mức ảnh hưởng khi chậm quyết định**, số người sử dụng, mức rõ của hành động, nhu cầu khám phá và chi phí duy trì. Một nhu cầu có rủi ro cao khi bỏ lỡ tín hiệu và có ngưỡng đáng tin nên được ưu tiên làm ngoại lệ. Một cuộc họp tháng lặp lại với năm KPI trọng tâm nên ưu tiên bản định kỳ chuẩn. Một nhóm phân tích đặt câu hỏi thay đổi mỗi ngày nên có không gian tương tác đã chứng nhận.

**Chọn cả ba** chỉ khi mỗi phần có mục đích rõ; không tạo thêm một cơ chế chỉ vì phần mềm có tính năng.

## 5. Thiết kế báo cáo định kỳ: một bản kết quả ổn định

Một bản tổng kết tốt thường có:

1. **Tiêu đề, kỳ, phạm vi và trạng thái số liệu:** ví dụ “Kết quả bán hàng 11/2026 — đã chốt ngày 06/12/2026”.
2. **KPI trọng tâm:** kết quả, kế hoạch, chênh lệch tuyệt đối/tương đối, xu hướng.
3. **Giải trình:** ba yếu tố chính tác động, phân biệt số liệu và giả thuyết.
4. **Ngoại lệ đáng chú ý:** liên kết tới sự việc/owner thay vì chép toàn bộ danh sách cảnh báo.
5. **Hành động đã thống nhất:** người chịu trách nhiệm, hạn xử lý, trạng thái cập nhật.
6. **Chú thích và nguồn:** định nghĩa KPI, version, snapshot, thời gian refresh, mức độ đầy đủ.

Một cấu trúc thực dụng có thể là:

~~~text
TRANG 1: Tóm tắt điều hành
 - KPI kết quả / mục tiêu / biến động / rủi ro nổi bật

TRANG 2: Chi tiết theo đơn vị hoặc chiều có ý nghĩa
 - Cửa hàng / khu vực / kênh, có subtotal và giải trình

TRANG 3: Hành động và chất lượng dữ liệu
 - Vấn đề, owner, hạn xử lý; nguồn và phiên bản số liệu
~~~

**Thiết kế phân phối:** xác định xem người nhận đọc bản PDF/Excel cố định, mở dashboard liên kết hay nhận email có tóm tắt. Bản xuất phải có **ID phát hành, kỳ, mốc chốt, bộ lọc và phạm vi quyền**. Không nên dùng “bản Excel mới sửa nhất” làm đại diện cho số đã được phê duyệt.

### 5.1. KPI nên ưu tiên so với kế hoạch như thế nào?

Phải ghi rõ:

\[
\text{Chênh lệch tiền}=\text{Thực tế}-\text{Kế hoạch}
\]

\[
\text{Chênh lệch tương đối}=
\frac{\text{Thực tế}-\text{Kế hoạch}}{\text{Kế hoạch}}
\quad(\text{khi kế hoạch}\ne 0)
\]

Đừng dùng màu đỏ cho mọi số âm: chênh lệch âm của **chi phí** có thể tốt, còn chênh lệch âm của **doanh thu** thường cần xem xét. Diễn giải phải dựa vào chiều tốt/xấu và ngưỡng được phê duyệt, không dựa riêng vào dấu.

## 6. Thiết kế báo cáo ngoại lệ: từ điều kiện đến hành động

Một quy tắc ngoại lệ tối thiểu gồm:

| Thành phần | Câu hỏi thiết kế |
|---|---|
| **Đối tượng** | Cửa hàng, đơn hàng, kho, tuyến vận chuyển hay tập khách hàng nào? |
| **KPI và mẫu số** | Tỷ lệ hủy = đơn hủy / đơn đã kết thúc xử lý, hay một định nghĩa khác? |
| **Ngưỡng kích hoạt** | Lớn hơn 8%, lớn hơn hoặc bằng 8%, hay lệch hơn 3 điểm phần trăm so với chuẩn? |
| **Điều kiện mẫu** | Có đủ số lượng để tỷ lệ đáng tin; ngoại lệ khi mẫu quá nhỏ được xử lý thế nào? |
| **Khoảng thời gian** | Ngày vừa qua, 7 ngày trượt, tuần đã khóa hay tháng đã chốt? |
| **Độ mới dữ liệu** | Refresh thành công cách đây bao lâu; nếu trễ phải làm gì? |
| **Mức nghiêm trọng** | Cảnh báo, sự cố lớn, cần escalated ngay hay chỉ đưa vào tổng kết? |
| **Người chịu trách nhiệm** | Chủ cửa hàng, trưởng vùng hay bộ phận vận hành nào nhận và phản hồi? |
| **Phản hồi và đóng** | Ai ACK, khi nào xử lý, tiêu chí đóng, có lưu nguyên nhân và bằng chứng không? |
| **Chống lặp** | Cùng một sự cố có được gửi lại liên tục mỗi lần refresh không? |

### 6.1. Ngưỡng không phải toàn bộ quy tắc

Ví dụ “tỷ lệ hủy đơn vượt 8%” cần thêm:

- **Mẫu số:** chỉ những đơn đã kết thúc bằng `COMPLETED` hoặc `CANCELLED` trong kỳ; đơn đang chờ xử lý không nằm trong mẫu.
- **Mẫu tối thiểu:** chỉ đánh dấu vi phạm khi có ít nhất **50 đơn kết thúc xử lý**.
- **So sánh:** `>` 8%, không phải `>=` 8%; bằng đúng 8% chưa kích hoạt.
- **Trạng thái dữ liệu:** không tự cho qua nếu số đơn = 0 hoặc có trường bắt buộc bị thiếu; đánh dấu `LOW_SAMPLE` hoặc `DATA_ERROR`.
- **Thẩm quyền:** ngưỡng và mức mẫu do nghiệp vụ duyệt; các giá trị 8%/50 trong bài chỉ là **giả định đào tạo**.

Khi dữ liệu nhiều dao động, có thể thêm **hysteresis** (ngưỡng mở và đóng khác nhau), số lần liên tiếp vượt ngưỡng hoặc đánh giá so với nhóm tương đồng để giảm cảnh báo lặp. Những điều kiện này phải được ghi trong hợp đồng và kiểm tra; không tự thay đổi để làm dashboard bớt đỏ.

### 6.2. Vòng đời một ngoại lệ

~~~text
Kiểm tra dữ liệu mới
        |
  Đủ dữ liệu và hợp lệ? -- Không --> DATA_ERROR / LOW_SAMPLE
        |
       Có
        |
   Vi phạm ngưỡng? ----- Không --> OK / cập nhật trạng thái
        |
       Có
        |
  Tạo hoặc cập nhật incident có ID ổn định
        |
  Gán owner + mức độ + bằng chứng + hạn phản hồi
        |
    ACK -> Điều tra -> Khắc phục -> Xác minh -> Đóng
        |
   Chỉ gửi nhắc/escalate theo quy tắc, không spam mỗi lần refresh
~~~

Một bản ghi sự cố có thể mang `rule_id`, `entity_id`, `period_or_window`, `snapshot_id`, `detected_at`, `severity`, `owner`, `status` và `last_notification_at`. **Trạng thái sự cố** và **trạng thái KPI** là hai thứ khác nhau: số liệu có thể đã xuống dưới ngưỡng nhưng điều tra chưa hoàn tất; ngược lại một sự cố đã đóng cần giữ lịch sử.

## 7. Thiết kế báo cáo tương tác: tự khám phá nhưng không tự đổi KPI

Một trang tương tác tốt không phải tập hợp thật nhiều slicer. Hãy bắt đầu bằng **hành trình phân tích**:

~~~text
KPI toàn phạm vi (có kỳ, đơn vị, mốc dữ liệu)
             |
       Chọn cửa hàng/khu vực
             |
      So theo thời gian/kênh
             |
     Chọn nhóm đóng góp lớn
             |
   Drill-through sang chi tiết được cấp quyền
             |
   Ghi nhận giả thuyết / quyết định / hành động
~~~

Những thành phần nên được đặc tả:

- **Bộ lọc:** thời gian, cửa hàng, vùng, kênh, sản phẩm; giá trị mặc định hợp lý và hiển thị những bộ lọc đang áp dụng.
- **Chiều phân tích:** những dimension được phép kết hợp mà không làm nhân số đo.
- **Tương tác:** drill-down, cross-filter, tooltip, xem định nghĩa KPI, reset filter và xuất dữ liệu có kiểm soát.
- **Tổng và tỷ lệ:** khi lọc, tử số/mẫu số phải thay đổi đúng ngữ cảnh; không cộng các tỷ lệ nhóm.
- **Trạng thái không có dữ liệu:** phân biệt không phát sinh, thiếu dữ liệu, bị giới hạn quyền và lỗi refresh.
- **Hiệu năng:** thời gian phản hồi mục tiêu, số chiều và mức chi tiết được phép mở; dùng pre-aggregation khi cần.
- **Quyền:** kiểm soát trên dataset/truy vấn, không chỉ ẩn trang hoặc ẩn bộ lọc trong giao diện.
- **Hỗ trợ người dùng:** văn bản mô tả biểu đồ, nhãn rõ, màu không phải tín hiệu duy nhất, khả năng đọc trên màn hình nhỏ.

Trong Power BI, Tableau hoặc Looker, chức năng drill và filter khác nhau, nhưng các yêu cầu nghiệp vụ giống nhau. Excel có thể đáp ứng phân tích tương tác vừa phải bằng **PivotTable, slicer và Power Query/Data Model**. Không cần chuyển mọi nhu cầu tự khám phá sang một nền tảng mới nếu công cụ đang có đáp ứng đúng và được quản trị tốt.

### 7.1. Cẩn trọng với “tổng” của những nhóm chồng lấn

Nếu một đơn thuộc nhiều chiến dịch, tổng số đơn theo từng chiến dịch **không nhất thiết cộng được** thành tổng đơn toàn hệ thống. Với doanh thu phân bổ phải có trọng số được phê duyệt; với số đơn liên quan phải tính `COUNT(DISTINCT order_id)` ở đúng phạm vi. Dashboard tương tác dễ làm lộ lỗi này khi người dùng kéo một dimension mới vào biểu đồ.

## 8. Ví dụ xuyên suốt: chọn báo cáo cho chuỗi bốn cửa hàng

**Dữ liệu giả lập độc lập** để học lựa chọn thiết kế. Doanh nghiệp bán lẻ có bốn cửa hàng; số liệu trong bảng là **tháng 11/2026 đã được chốt** trong một snapshot hợp lệ, cùng phạm vi VND chưa VAT. `finalized_orders` gồm đơn đã kết thúc bằng `COMPLETED` hoặc `CANCELLED`; `canceled_orders` là tập con của số đơn đã kết thúc. `net_revenue_vnd` chỉ phản ánh các đơn đủ điều kiện ghi nhận theo định nghĩa đã duyệt; không suy doanh thu trực tiếp từ số đơn.

| Cửa hàng | Đơn kết thúc | Đơn hủy | Đơn hoàn tất | Doanh thu thuần (triệu VND) | Kế hoạch (triệu VND) |
|---|---:|---:|---:|---:|---:|
| CH-A | 200 | 10 | 190 | 380 | 360 |
| CH-B | 120 | 15 | 105 | 210 | 240 |
| CH-C | 40 | 6 | 34 | 68 | 80 |
| CH-D | 150 | 12 | 138 | 276 | 270 |
| **Tổng** | **510** | **43** | **467** | **934** | **950** |

Các phép đối soát độc lập:

\[
\text{Tỷ lệ hủy toàn hệ thống}
=\frac{43}{510}\approx\boxed{8,43\%}
\]

\[
\text{Chênh lệch doanh thu}
=934-950=\boxed{-16\ \text{triệu VND}}
\]

\[
\text{Chênh lệch doanh thu tương đối}
=\frac{-16}{950}\times100\%\approx\boxed{-1,68\%}
\]

**Không** lấy trung bình đơn giản của bốn tỷ lệ hủy (5%; 12,5%; 15%; 8%) làm tỷ lệ chung: trung bình đó là **10,125%**, trả lời một câu hỏi khác vì quy mô cửa hàng không giống nhau. Tổng đúng phải là **tổng đơn hủy / tổng đơn kết thúc** nếu các tập đơn không chồng lấn.

### 8.1. Chọn báo cáo định kỳ cho ban điều hành

**Câu hỏi:** “Tháng 11 so với kế hoạch ra sao, cửa hàng nào đóng góp chênh lệch?”  
**Chọn:** báo cáo định kỳ **tháng**, phát hành sau khi số được phê duyệt; số trong bài dùng snapshot đã chốt.

| Cửa hàng | Thực tế (triệu VND) | Kế hoạch | Chênh lệch | Chênh lệch % |
|---|---:|---:|---:|---:|
| CH-A | 380 | 360 | **+20** | +5,56% |
| CH-B | 210 | 240 | **−30** | −12,50% |
| CH-C | 68 | 80 | **−12** | −15,00% |
| CH-D | 276 | 270 | **+6** | +2,22% |
| **Tổng** | **934** | **950** | **−16** | **−1,68%** |

Nhận định đúng là: **CH-B góp phần âm lớn nhất (−30 triệu)**; CH-C cũng hụt kế hoạch nhưng có doanh thu nhỏ hơn. Không kết luận nguyên nhân chỉ từ bảng: muốn biết do lưu lượng, giá, khuyến mại hay hủy đơn cần thêm dữ liệu và phân tích.

Báo cáo tháng có thể kèm ba câu hỏi hành động: (1) cửa hàng nào cần hỗ trợ, (2) nguyên nhân nào đã được xác minh, (3) ai chịu trách nhiệm và mốc rà soát tiếp theo.

### 8.2. Chọn báo cáo ngoại lệ cho quản lý vận hành

**Câu hỏi:** “Cửa hàng nào có tỷ lệ hủy vượt mức chấp nhận trong kỳ chốt và đủ mẫu?”  
**Quy tắc giả lập:** `finalized_orders >= 50` **và** `canceled_orders / finalized_orders > 8%`.

| Cửa hàng | Phép tính | Tỷ lệ hủy | Kiểm tra mẫu | Kết luận |
|---|---|---:|---|---|
| CH-A | 10/200 | **5,00%** | 200 ≥ 50 | `OK` |
| CH-B | 15/120 | **12,50%** | 120 ≥ 50 | **`BREACH` — kích hoạt ngoại lệ** |
| CH-C | 6/40 | **15,00%** | **40 < 50** | `LOW_SAMPLE` — chưa đủ mẫu, cần theo dõi |
| CH-D | 12/150 | **8,00%** | 150 ≥ 50 | `OK` vì **bằng ngưỡng**, không phải lớn hơn |

**Chỉ CH-B là ngoại lệ chính thức theo quy tắc này.** CH-C vẫn đáng chú ý vì tỷ lệ cao, nhưng phải được diễn giải là **mẫu nhỏ**, không nhầm thành “an toàn” hoặc tự động đưa vào danh sách vi phạm 8%.

Tín hiệu CH-B nên chứa: `rule_id`, cửa hàng, kỳ, tỷ lệ 12,50%, ngưỡng 8%, số đơn 15/120, snapshot, người nhận, hạn ACK và liên kết tới trang phân tích chi tiết. Không gửi một email chỉ ghi “CH-B xấu”.

**Giới hạn của ví dụ:** đây là ngoại lệ trên **tháng đã chốt**; nó hỗ trợ đánh giá và hành động cải tiến sau kỳ. Nếu người quản lý cần **phản ứng trong ngày**, phải thiết kế riêng phép kiểm tra trên cửa sổ thời gian phù hợp (ví dụ 7 ngày trượt), nguồn vận hành đủ mới và SLA tương ứng. Không lấy snapshot tháng đã khóa làm cảnh báo tức thời.

### 8.3. Chọn báo cáo tương tác để điều tra

Khi thấy CH-B hụt doanh thu **30 triệu** và tỷ lệ hủy **12,5%**, người phân tích có thể hỏi: “Tỷ lệ hủy cao tập trung ở kênh nào, loại sản phẩm nào, ngày nào?”. Một dashboard tương tác nên cho phép:

1. Chọn kỳ tháng 11 và cửa hàng CH-B, giữ cùng phiên bản dữ liệu khi đối soát.
2. Xem tử số/mẫu số của tỷ lệ hủy theo ngày, kênh, loại sản phẩm.
3. So CH-B với cửa hàng đồng hạng quy mô hoặc với chính CH-B các kỳ trước, có cảnh báo khi mẫu nhỏ.
4. Drill-through tới các nhóm đơn được phép xem để xác minh giả thuyết.
5. Ghi nguyên nhân được xác nhận, đầu việc, người chịu trách nhiệm và tác động kỳ tiếp theo.

Bảng tổng hợp ở trên **không chứa kênh/sản phẩm**. Vì vậy **không được tự kết luận** kênh nào gây vấn đề chỉ từ dữ liệu mẫu. Dashboard phải lấy nguồn chi tiết được quản trị với khóa và quan hệ đúng, không nhân đôi đơn sau JOIN.

## 9. Ví dụ SQL: cùng nguồn chuẩn, ba cách tiêu thụ

Giả sử có bảng `monthly_store_certified` ở mức **một dòng / cửa hàng / tháng / snapshot đã công nhận**, gồm:

`report_month`, `snapshot_id`, `store_id`, `finalized_orders`, `canceled_orders`, `net_revenue_vnd`, `budget_vnd`.

Người vận hành phải xác minh **khóa ghép duy nhất**, đủ bốn cửa hàng dự kiến, không có giá trị âm hoặc số đơn hủy lớn hơn số đơn kết thúc, cùng tiền tệ, cùng kỳ và `snapshot_id` đã được phê duyệt. Dưới đây là SQL **minh họa**; `DATE 'YYYY-MM-DD'` và tham số `:approved_snapshot_id` có thể cần đổi theo hệ quản trị.

### 9.1. Truy vấn định kỳ: kết quả theo cửa hàng và chênh lệch

~~~sql
WITH scope AS (
    SELECT
        store_id,
        finalized_orders,
        canceled_orders,
        net_revenue_vnd,
        budget_vnd
    FROM monthly_store_certified
    WHERE report_month = DATE '2026-11-01'
      AND snapshot_id = :approved_snapshot_id
),
store_kpi AS (
    SELECT
        store_id,
        finalized_orders,
        canceled_orders,
        net_revenue_vnd,
        budget_vnd,
        net_revenue_vnd - budget_vnd AS variance_vnd,
        1.0 * (net_revenue_vnd - budget_vnd)
            / NULLIF(budget_vnd, 0) AS variance_rate,
        1.0 * canceled_orders
            / NULLIF(finalized_orders, 0) AS cancellation_rate
    FROM scope
)
SELECT *
FROM store_kpi
ORDER BY variance_vnd ASC, store_id;
~~~

**Đáp án:** CH-B có chênh lệch thấp nhất **−30 triệu VND**. Đối với dòng tổng, cần tính `SUM(net_revenue_vnd) - SUM(budget_vnd)` và `SUM(canceled_orders) / SUM(finalized_orders)` trên cùng phạm vi; **không cộng hoặc lấy trung bình các tỷ lệ cửa hàng**.

Ví dụ kiểm tra tổng trên cùng snapshot:

~~~sql
SELECT
    SUM(finalized_orders) AS finalized_orders,
    SUM(canceled_orders) AS canceled_orders,
    SUM(net_revenue_vnd) AS net_revenue_vnd,
    SUM(budget_vnd) AS budget_vnd,
    1.0 * SUM(canceled_orders)
        / NULLIF(SUM(finalized_orders), 0) AS cancellation_rate,
    1.0 * (SUM(net_revenue_vnd) - SUM(budget_vnd))
        / NULLIF(SUM(budget_vnd), 0) AS revenue_variance_rate
FROM monthly_store_certified
WHERE report_month = DATE '2026-11-01'
  AND snapshot_id = :approved_snapshot_id;
-- 510; 43; 934.000.000; 950.000.000; ~0.084314; ~-0.016842
~~~

### 9.2. Truy vấn ngoại lệ: trả cả trạng thái dữ liệu chưa đủ mẫu

~~~sql
WITH scope AS (
    SELECT
        store_id,
        finalized_orders,
        canceled_orders
    FROM monthly_store_certified
    WHERE report_month = DATE '2026-11-01'
      AND snapshot_id = :approved_snapshot_id
),
evaluated AS (
    SELECT
        store_id,
        finalized_orders,
        canceled_orders,
        CASE
            WHEN finalized_orders IS NULL
              OR canceled_orders IS NULL
              OR finalized_orders < 0
              OR canceled_orders < 0
              OR canceled_orders > finalized_orders
                THEN 'DATA_ERROR'
            WHEN finalized_orders < 50
                THEN 'LOW_SAMPLE'
            WHEN 1.0 * canceled_orders
                 / NULLIF(finalized_orders, 0) > 0.08
                THEN 'BREACH'
            ELSE 'OK'
        END AS evaluation_status
    FROM scope
)
SELECT *
FROM evaluated
ORDER BY store_id;
-- CH-A OK; CH-B BREACH; CH-C LOW_SAMPLE; CH-D OK
~~~

**Chỉ tạo việc cần xử lý từ `BREACH` theo chính sách**; `DATA_ERROR` phải có luồng xử lý chất lượng dữ liệu riêng, `LOW_SAMPLE` có thể được đưa vào danh sách theo dõi. Truy vấn này **chưa tự gửi thông báo** và chưa xử lý vòng đời incident; hệ thống điều phối cần chống gửi lặp, quản lý ACK, người nhận và escalation. Nếu snapshot bị thiếu cả một cửa hàng, CTE sẽ không sinh hàng `DATA_ERROR`; phải kiểm tra **đầy đủ danh sách cửa hàng mong đợi** trước khi chấp nhận kết quả.

### 9.3. Tương tác: truy vấn ở hạt chi tiết, không lấy số mẫu tổng rồi đoán nguyên nhân

Với nguồn đơn hàng chi tiết hợp lệ, truy vấn minh họa tỷ lệ hủy theo kênh có thể như sau:

~~~sql
-- fact_order_status được chuẩn hóa một dòng/đơn ở snapshot được chọn.
-- Quyền cửa hàng phải được áp dụng tại lớp dữ liệu/truy vấn.
WITH eligible_finalized AS (
    SELECT
        order_id,
        channel_id,
        status
    FROM fact_order_status
    WHERE report_month = :report_month
      AND snapshot_id = :snapshot_id
      AND status IN ('COMPLETED', 'CANCELLED')
)
SELECT
    channel_id,
    COUNT(*) AS finalized_orders,
    SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
        AS canceled_orders,
    1.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS cancellation_rate
FROM eligible_finalized
GROUP BY channel_id
ORDER BY finalized_orders DESC, channel_id;
~~~

Chỉ dùng `COUNT(*)` khi đã xác minh **mỗi đơn chỉ có một dòng trong snapshot**; nếu dữ liệu là lịch sử sự kiện, cần xác định trạng thái hiện hành trước. Bộ lọc của người dùng phải đi cùng cơ chế phân quyền thực thi trên truy vấn. Nếu kênh không xác định, hiển thị **Unknown/thiếu dữ liệu** theo quy tắc, không âm thầm loại khỏi tổng. Truy vấn trên là một **mẫu phân tích**, không có đáp án theo kênh từ bảng tháng giả lập.

## 10. Phối hợp ba loại báo cáo trong một luồng ra quyết định

Một cấu trúc BI nhất quán có thể như sau:

~~~text
Nguồn gốc + dữ liệu đã làm sạch
                |
       Fact/dimension đúng hạt
                |
      Semantic layer/KPI được duyệt
                |
       Snapshot + kiểm tra chất lượng
          /          |           \
         /           |            \
  ĐỊNH KỲ        NGOẠI LỆ        TƯƠNG TÁC
  Kết quả kỳ     Quy tắc kích hoạt  Điều tra nguyên nhân
  đã chốt        + người chịu trách nhiệm
         \           |            /
          \----------|-----------/
                     |
          Quyết định, hành động, kiểm tra lại
~~~

Ví dụ hành trình:

1. Ngày chốt tháng, hệ thống phát hành bản định kỳ `REPORT-2026-11-V1`.
2. Trên cùng snapshot, quy tắc `CANCEL-RATE-08` đánh dấu CH-B là vi phạm và tạo một incident cho kỳ đó.
3. Người phụ trách mở dashboard tương tác với **cửa hàng CH-B và cùng kỳ dữ liệu** để tìm phân khúc có vấn đề.
4. Người phụ trách ghi kết quả điều tra và biện pháp; báo cáo kỳ sau cho biết việc cải thiện có xảy ra không.

**Không được nhầm:** hệ thống cảnh báo vận hành **gần thời gian thực** có thể dùng nguồn và snapshot mới hơn báo cáo tháng đã khóa. Khi người dùng so hai số, giao diện phải chỉ rõ kỳ, thời điểm cập nhật, định nghĩa và trạng thái *provisional/approved*. Không thể hứa con số từ hai mốc khác nhau lúc nào cũng bằng nhau.

## 11. Đặc tả bàn giao: chọn đúng hình thức và chịu trách nhiệm vận hành

Một tài liệu thiết kế nên ghi **quyết định**, không chỉ “cần dashboard”. Mẫu:

| Trường đặc tả | Ví dụ báo cáo định kỳ | Ví dụ ngoại lệ | Ví dụ tương tác |
|---|---|---|---|
| **Mục đích** | Chốt kết quả doanh thu tháng | Xử lý cửa hàng có tỷ lệ hủy cao | Tìm nhóm đóng góp vào tỷ lệ hủy |
| **Người dùng** | Ban điều hành | Trưởng vùng/quản lý cửa hàng | Chuyên viên BI, vận hành được cấp quyền |
| **Quyết định** | Ưu tiên hỗ trợ cửa hàng | Mở điều tra và giao việc | Kiểm tra giả thuyết, đề xuất biện pháp |
| **KPI chuẩn** | Doanh thu thuần, kế hoạch, chênh lệch | Đơn hủy/đơn kết thúc | Tử số/mẫu số tỷ lệ hủy theo chiều |
| **Kỳ/cutoff** | Tháng đã khóa | Tháng chốt trong ví dụ; vận hành có thể dùng 7 ngày trượt | Kỳ và snapshot người dùng chọn hợp lệ |
| **Phát hành/cập nhật** | Sau khi đạt điều kiện chốt số | Khi đánh giá rule thành `BREACH` | Khi người dùng mở/lọc; hiển thị `last_refresh` |
| **Phạm vi & quyền** | Theo nhóm người nhận | Owner chỉ nhận các cửa hàng thuộc trách nhiệm | RLS và quyền drill/export |
| **Bằng chứng** | Tổng đối soát, ID phát hành | Ngưỡng, mẫu số, incident ID, log | Bộ lọc, truy vấn/metric version, kết quả |
| **Tiêu chí thành công** | Đúng lịch, đúng số, có hành động | ACK/giải quyết đúng hạn, ít báo giả | Trả lời được câu hỏi mà không làm KPI sai |

### 11.1. Ai sở hữu phần nào?

- **Business owner:** quyết định mục tiêu báo cáo, ý nghĩa KPI, ngưỡng ngoại lệ và hành động được kỳ vọng.
- **Data/BI owner:** thiết kế fact/dimension, tính KPI, kiểm thử số liệu, làm mới và phát hành.
- **Report owner:** tổ chức nội dung, cách diễn giải, trải nghiệm người dùng và danh sách người nhận.
- **Incident owner:** ACK, điều tra, cập nhật hành động và đóng ngoại lệ theo điều kiện nghiệp vụ.
- **Security/data governance:** quyền truy cập, dữ liệu nhạy cảm, xuất/định tuyến thông báo và lịch sử kiểm toán.

Đội nhỏ có thể một người kiêm nhiều vai trò, nhưng vẫn cần người được **chỉ định và chịu trách nhiệm**.

## 12. Vận hành: độ mới, dữ liệu thiếu, quyền và chi phí

### 12.1. Không đánh đồng lịch gửi với lịch dữ liệu

Một email được gửi **08:00 hằng ngày** không chứng minh dữ liệu đã được làm mới lúc 08:00. Cần phân biệt:

- `event_time`: thời điểm nghiệp vụ phát sinh.
- `last_successful_refresh`: lần tải/biến đổi dữ liệu thành công cuối.
- `snapshot_id` hoặc cutoff: tập dữ liệu nào được dùng để tính.
- `approved_at`: khi nào số liệu được công nhận nếu là báo cáo chốt.
- `published_at`: khi nào đầu ra được gửi hoặc cập nhật.

Ví dụ, báo cáo tháng gửi đúng lịch nhưng pipeline nguồn lỗi và giữ snapshot cũ **phải có trạng thái cảnh báo về độ mới**, không hiển thị như số liệu mới.

### 12.2. Quy tắc xử lý dữ liệu thiếu

| Tình huống | Hành vi nên có |
|---|---|
| Thiếu cửa hàng trong snapshot | Đánh dấu kiểm tra completeness thất bại; không coi cửa hàng vắng là doanh thu bằng 0 nếu chưa xác minh |
| Số đơn kết thúc = 0 | Tỷ lệ hủy **không xác định**; không tự gắn `OK` |
| Bản ghi trùng hoặc JOIN nhân tiền | Chặn/đối soát dữ liệu, không sửa tổng bằng một số bù tùy tiện |
| Refresh quá hạn | Hiển thị nhãn dữ liệu cũ và xử lý theo SLA; không tạo thông báo vi phạm KPI từ dữ liệu không đủ tin cậy |
| Dữ liệu muộn sau kỳ chốt | Áp dụng quy trình tái phát hành/điều chỉnh có phê duyệt, giữ lịch sử số đã công bố |
| Người dùng thiếu quyền xem nhóm | Duy trì giới hạn ở query/semantic model; không lộ nhóm bị ẩn trong tỷ trọng hoặc file xuất |

### 12.3. Chi phí sở hữu

Chi phí không chỉ là giờ xây giao diện:

- **Định kỳ:** kiểm tra chốt số, gửi bản, giải thích chênh lệch, quản lý người nhận, lưu phiên bản.
- **Ngoại lệ:** chọn ngưỡng, kiểm tra false positives/false negatives, trực xử lý, chống spam và theo dõi SLA.
- **Tương tác:** mô hình dùng chung, quyền chi tiết, hiệu năng truy vấn, đào tạo người dùng và hỗ trợ phát sinh.

Một dashboard tương tác nhiều tính năng có thể có **chi phí bảo trì lớn hơn** báo cáo định kỳ đơn giản. Nhưng báo cáo gửi thủ công lặp đi lặp lại cũng tốn nguồn lực và dễ lỗi; cần so cả chi phí xây dựng lẫn chi phí vận hành.

## 13. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Gửi cùng một bảng 50 trang mỗi sáng | Người dùng khó tìm việc cần làm | Đưa KPI cố định vào bản định kỳ, trường hợp vượt ngưỡng vào ngoại lệ |
| Cảnh báo mỗi khi tỷ lệ tăng nhẹ, không có điều kiện mẫu | Nhiễu, mất niềm tin | Định nghĩa ngưỡng, cỡ mẫu, mức độ và chính sách chống lặp |
| Cảnh báo không có owner | Không ai xử lý | Gán owner/SLA ngay trong thiết kế, theo dõi ACK và trạng thái |
| Dùng báo cáo tháng chốt như cảnh báo tức thời | Phát hiện quá muộn | Tạo pipeline/metric vận hành đủ mới, ghi rõ tính tạm thời |
| Chỉ làm dashboard rồi mong người dùng tự phát hiện sự cố | Tín hiệu có thể bị bỏ lỡ | Thêm ngoại lệ có điều kiện và trách nhiệm rõ |
| Thẻ KPI trên dashboard bị đổi nghĩa khi lọc | Hai báo cáo khó đối soát | Khóa metric contract, mô tả mẫu số và filter context |
| Nhiều nhóm có giá trị giống nhau bị cộng trùng | Tổng doanh thu/số đơn sai | Kiểm tra grain, JOIN, DISTINCT và phân bổ |
| Chỉ dùng màu đỏ/xanh để báo trạng thái | Khó tiếp cận, thiếu giải thích | Thêm nhãn trạng thái, giá trị, ngưỡng, lý do và văn bản |
| Mặc định mọi người đều xem cùng một dữ liệu | Rò rỉ thông tin | Phân quyền ở nguồn, kiểm tra drill/export/thông báo |
| Không lưu snapshot/version đã gửi | Không tái lập được quyết định cũ | Lưu ID phát hành, KPI version, kỳ, quyền và kết quả đối soát |

## 14. Bộ tiêu chí chấp nhận cho ba kiểu báo cáo

Với ví dụ cửa hàng mục 8, các tiêu chí kiểm thử có đáp án độc lập:

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Chọn kỳ 11/2026 và snapshot đã phê duyệt | Có đúng **4 cửa hàng**, mỗi cửa hàng một dòng; tổng không bị nhân |
| **AC-02** | Đối soát doanh thu, kế hoạch và số đơn | Thực tế **934 triệu**, kế hoạch **950 triệu**; **510** đơn kết thúc, **43** đơn hủy, **467** hoàn tất |
| **AC-03** | Tính tổng chênh lệch và tỷ lệ hủy | Doanh thu **−16 triệu** (khoảng **−1,68%**); tỷ lệ hủy **43/510 ≈ 8,43%** |
| **AC-04** | Kiểm tra tính cộng được của tỷ lệ | Không lấy trung bình đơn giản **10,125%** làm tỷ lệ hủy toàn hệ thống |
| **AC-05** | Tạo ngoại lệ với ngưỡng **> 8%**, mẫu **≥ 50** | **Chỉ CH-B** là `BREACH` (15/120 = 12,50%) |
| **AC-06** | Kiểm tra CH-C và CH-D | CH-C là `LOW_SAMPLE` dù tỷ lệ 15%; CH-D là `OK` do đúng 8,00%, không phải lớn hơn |
| **AC-07** | Nhập dữ liệu có thiếu số đơn hoặc số hủy vượt số kết thúc | Trạng thái `DATA_ERROR`; không phát hành tín hiệu KPI như đã xác minh |
| **AC-08** | Cố làm mới khi thiếu một cửa hàng dự kiến | Kiểm tra completeness thất bại; báo cáo không lặng lẽ giảm tổng hoặc cho `OK` |
| **AC-09** | Chạy kiểm tra ngoại lệ nhiều lần trên cùng sự cố đang mở | Không tạo thông báo trùng ngoài chính sách nhắc/escalate; incident có ID và lịch sử |
| **AC-10** | Phát hành bản tháng rồi chạy lại trên cùng snapshot | Kỳ, nguồn, tổng, chênh lệch và mã phiên bản khớp; bản chốt có thể tái lập |
| **AC-11** | Dùng dashboard tương tác lọc CH-B, nhóm theo kênh | Số liệu được cộng về **CH-B** theo đúng KPI và snapshot; không suy diễn từ bảng tổng khi thiếu dữ liệu kênh |
| **AC-12** | Tài khoản chỉ có quyền CH-A xuất báo cáo và mở chi tiết | Không xem/xuất số CH-B/C/D; mẫu số tỷ lệ không làm lộ vùng ngoài quyền |
| **AC-13** | Nguồn quá SLA hoặc lần refresh cuối bị lỗi | Hiển thị trạng thái dữ liệu cũ/lỗi; không tuyên bố báo cáo được cập nhật thành công |
| **AC-14** | Điều chỉnh ngưỡng ngoại lệ từ >8% sang một mức mới | Có phiên bản quy tắc, phê duyệt, kiểm thử hồi quy và nhật ký thay đổi; không sửa âm thầm cảnh báo cũ |

Với mỗi AC, lưu **đầu vào, snapshot, phiên bản KPI/rule, bộ lọc và quyền, kết quả mong đợi, kết quả thực tế, PASS/FAIL/BLOCKED và bằng chứng**. Một lỗi về quyền hoặc số liệu trọng yếu phải chặn phát hành dù màn hình đã thiết kế đẹp.

## 15. Bài tập thực hành: chọn cơ chế báo cáo cho giao hàng

**Dữ liệu thực hành giả lập độc lập**, không cộng với bộ bán lẻ mục 8. Một doanh nghiệp theo dõi các chuyến giao hàng trong **cửa sổ 7 ngày kết thúc ngày 30/11/2026**. `total_deliveries` là chuyến đã kết thúc và có trạng thái đúng giờ/trễ; `late_deliveries` là tập con trễ, không có bản ghi trùng. Dữ liệu cùng snapshot đã đối soát.

| Khu vực | Tổng chuyến đã kết thúc | Chuyến trễ |
|---|---:|---:|
| Bắc | 160 | 12 |
| Tây | 80 | 10 |
| Đông | 30 | 6 |
| Nam | 100 | 5 |

Bộ phận điều hành có ba nhu cầu:

- **N1:** Tổng kết kết quả giao hàng mỗi tuần, so tỷ lệ đúng giờ với mục tiêu **95%** và thống nhất biện pháp trong cuộc họp.
- **N2:** Phát hiện khu vực có **tỷ lệ trễ > 10%** khi có **ít nhất 50 chuyến** trong cùng cửa sổ 7 ngày; mỗi khu vực vi phạm cần owner và hạn phản hồi. Quy tắc được nghiệp vụ phê duyệt.
- **N3:** Sau khi phát hiện vấn đề, người phân tích muốn tìm nguyên nhân theo đơn vị vận chuyển, tuyến đường và ngày; chỉ xem giao dịch thuộc quyền.

**Yêu cầu:**

1. Ghép N1, N2, N3 với một hoặc nhiều loại báo cáo phù hợp, nêu vì sao không dùng duy nhất một dashboard.
2. Tính tổng chuyến, chuyến trễ, chuyến đúng giờ, tỷ lệ trễ và tỷ lệ đúng giờ toàn mạng. So tỷ lệ đúng giờ với mục tiêu **95%** bằng **điểm phần trăm**.
3. Tính tỷ lệ trễ từng khu vực; xác định khu vực nào kích hoạt ngoại lệ, khu vực nào cần gắn nhãn mẫu nhỏ và khu vực nào đạt quy tắc.
4. Phác thảo một thông báo ngoại lệ tối thiểu cho khu vực vi phạm: KPI, tử số/mẫu số, ngưỡng, cửa sổ, snapshot, owner, hành động và cách xác nhận đã nhận việc.
5. Đề xuất ba bộ lọc/tương tác để điều tra; chỉ ra dữ liệu nào còn thiếu trong bảng tổng nên chưa thể kết luận nguyên nhân.
6. Viết hai tiêu chí nghiệm thu: một tiêu chí kiểm tra tỷ lệ tổng **không lấy trung bình các khu vực**, một tiêu chí kiểm tra không phát thông báo trùng cho cùng incident.

### Gợi ý tự đối chiếu

- **N1 → định kỳ**, **N2 → ngoại lệ**, **N3 → tương tác**; có thể liên kết từ cảnh báo sang trang điều tra và ghi lại kết quả trong báo cáo tuần.
- Tổng chuyến = **370**; trễ = **33**; đúng giờ = **337**. Tỷ lệ trễ \(33/370\approx8,92\%\); tỷ lệ đúng giờ \(337/370\approx91,08\%\). Chênh so mục tiêu 95% là **−3,92 điểm phần trăm** (xấp xỉ).
- **Bắc:** 12/160 = **7,50%** → `OK`; **Tây:** 10/80 = **12,50%** → **`BREACH`**; **Đông:** 6/30 = **20,00%** nhưng mẫu **30 < 50** → `LOW_SAMPLE`; **Nam:** 5/100 = **5,00%** → `OK`.
- Thông báo Tây phải nói rõ **10 chuyến trễ / 80 chuyến**, **>10%**, cửa sổ kết thúc 30/11/2026, owner được giao, hạn ACK và liên kết chi tiết. Không tự phát thông báo mới khi chỉ refresh lại cùng incident.
- Bộ lọc hữu ích: **đơn vị vận chuyển, tuyến đường và ngày**. Từ bảng tổng hiện có **chưa thể kết luận** nhà vận chuyển hoặc tuyến nào gây chậm.
- AC tốt cần bảo đảm tổng `33/370`, không lấy trung bình của 7,5%; 12,5%; 20%; 5%; và kiểm tra ID sự cố được dùng lại trong nhiều lần đánh giá cùng điều kiện.

## 16. Checklist cuối trước khi chọn và phát hành

- [ ] Đã xác định **người ra quyết định, hành động, thời điểm cần hành động** và hậu quả khi bỏ lỡ?
- [ ] Đã phân biệt câu hỏi **lặp theo lịch**, câu hỏi **kích hoạt theo điều kiện** và câu hỏi **phân tích khám phá**?
- [ ] Loại báo cáo chọn có điều kiện vận hành tối thiểu: số liệu chốt, ngưỡng và owner, hoặc mô hình tương tác đúng?
- [ ] KPI có định nghĩa, đơn vị, mức hạt, công thức tổng và xử lý `NULL`/mẫu số 0 được phê duyệt?
- [ ] Có mốc thời gian nghiệp vụ, refresh, snapshot, thời điểm phê duyệt và phát hành rõ ràng?
- [ ] Báo cáo định kỳ có nội dung, lịch, người nhận, chênh lệch, hành động và version?
- [ ] Quy tắc ngoại lệ có ngưỡng, chiều so sánh, mẫu tối thiểu, severity, owner, ACK, suppression và escalation?
- [ ] Dashboard tương tác có bộ lọc hữu ích, đường drill, reset, định nghĩa KPI, trạng thái dữ liệu và giới hạn hiệu năng?
- [ ] Đã kiểm tra completeness, trùng khóa/JOIN fanout, tỷ trọng/tỷ lệ tổng và sai lệch khi thay bộ lọc?
- [ ] Người dùng chỉ xem được dữ liệu thuộc quyền, kể cả mẫu số, liên kết chi tiết, file xuất và thông báo?
- [ ] Có tiêu chí nghiệm thu với đáp án độc lập, bộ thử lỗi dữ liệu, refresh chậm và xử lý ngoại lệ lặp?
- [ ] Có thể tái lập bản báo cáo từng được dùng để ra quyết định và truy vết người chịu trách nhiệm?

**Ghi nhớ:** Báo cáo **định kỳ** giúp tổ chức nhìn lại kết quả theo một nhịp thống nhất; báo cáo **ngoại lệ** giúp không bỏ lỡ tình huống cần can thiệp; báo cáo **tương tác** giúp tìm hiểu nguyên nhân và kiểm tra giả thuyết. Chọn hình thức theo **quyết định và hành động**, rồi sử dụng cùng định nghĩa KPI, nguồn dữ liệu đáng tin và quy trình kiểm chứng để ba loại bổ trợ nhau, thay vì tạo ba phiên bản sự thật.
