# Xác định mục đích và nhóm người dùng của dashboard

Một doanh nghiệp có thể đầu tư nhiều thời gian xây dựng dashboard với hàng chục biểu đồ nhưng vẫn không biết phải làm gì sau khi mở báo cáo. Lý do thường không nằm ở màu sắc hay công cụ: nhóm triển khai bắt đầu từ câu hỏi **“Nên đưa những biểu đồ nào lên trang?”** thay vì **“Ai cần quyết định điều gì, vào thời điểm nào, dựa trên thông tin nào?”**.

Trong chương **Bảng điều khiển** của mô-đun **Business Intelligence (BI)**, bài này hướng dẫn xác định **mục đích, nhóm người dùng, quyết định cần hỗ trợ và tiêu chí thành công của dashboard** trước khi thiết kế giao diện. Đây là nền tảng để chuẩn hóa KPI, chọn mô hình dữ liệu, xác định quyền truy cập và tổ chức làm mới báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** Dashboard không phải bộ sưu tập biểu đồ. Đó là một **giao diện thông tin phục vụ một hoặc một nhóm quyết định có liên quan**, dành cho những người dùng xác định, trong bối cảnh và tần suất sử dụng cụ thể.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Viết một **tuyên bố mục đích dashboard** gắn với quyết định và hành động cụ thể, không chỉ nêu chủ đề chung.
2. Phân biệt dashboard **chiến lược**, **chiến thuật/quản lý** và **vận hành** theo người ra quyết định, nhịp sử dụng và mức chi tiết.
3. Xác định **người dùng chính, người dùng phụ, người phê duyệt KPI và người chịu trách nhiệm dữ liệu**.
4. Chuyển câu hỏi kinh doanh thành **nhiệm vụ người dùng, KPI, bộ lọc, quyền truy cập và yêu cầu độ mới dữ liệu**.
5. Tạo bản **dashboard brief** đủ rõ để triển khai, thử nghiệm với người dùng và kiểm tra kết quả sau phát hành.

## 2. Dashboard phục vụ quyết định nào?

**Dashboard** là một cách trình bày thông tin để người dùng theo dõi trạng thái, phát hiện bất thường, hiểu nguyên nhân và quyết định hành động. Không phải mọi dashboard đều cần thực hiện cả bốn vai trò trên cùng một trang.

| Mục đích | Câu hỏi trung tâm | Ví dụ hành động | Loại thông tin thường cần |
|---|---|---|---|
| **Giám sát (monitor)** | Điều gì đang xảy ra? Có vượt ngưỡng không? | Xác nhận hiệu suất theo ngày có đạt mức cam kết. | KPI hiện tại, mục tiêu, xu hướng, trạng thái cập nhật. |
| **Phát hiện ngoại lệ (detect)** | Phần nào đang lệch so với kỳ vọng? | Chuyển một điểm bán có tỷ lệ hủy cao vào danh sách theo dõi. | Ngưỡng, chênh lệch, phân nhóm, cảnh báo có ngữ cảnh. |
| **Chẩn đoán (diagnose)** | Lệch xảy ra ở đâu và có thể liên quan yếu tố nào? | Khoanh vùng theo kênh, địa bàn, nhóm sản phẩm. | Phân rã theo chiều, so sánh kỳ, chi tiết có thể truy vết. |
| **Hỗ trợ hành động (act)** | Ai cần làm gì tiếp theo? | Giao quản lý kho kiểm tra tuyến giao trễ. | Danh sách ưu tiên, chủ sở hữu, thời hạn, đường tới quy trình xử lý. |

**Ví dụ mục đích quá mơ hồ:** “Xây dashboard doanh thu đẹp, trực quan, đầy đủ số liệu”.

**Ví dụ mục đích rõ hơn:** “Giúp quản lý kinh doanh vùng xác định trong buổi họp đầu tuần **vùng/kênh nào không đạt kế hoạch doanh số của tuần trước**, khoanh vùng nhóm sản phẩm đóng góp vào chênh lệch và giao việc điều tra cho người phụ trách”.

Mô tả thứ hai trả lời được **ai sử dụng, khi nào, quyết định gì và cần thông tin đến mức nào**. Nhóm thiết kế có thể từ đó lựa chọn chỉ số và giao diện tối thiểu.

### 2.1. Phân biệt dashboard và báo cáo tra cứu chi tiết

Một dashboard thường ưu tiên **bức tranh tổng, tín hiệu cần chú ý và thao tác điều tra**, trong khi một báo cáo chi tiết có thể ưu tiên **danh sách giao dịch, cột dữ liệu và khả năng xuất tệp**. Hai loại sản phẩm hỗ trợ nhau; không cần cố nhét mọi dòng giao dịch vào trang tổng quan.

Ví dụ: thẻ **“Tỷ lệ giao đúng hẹn 88,33%”** dùng để phát hiện vấn đề; từ đó người được phép có thể mở bảng theo kho, đơn vị vận chuyển và mã vận đơn để xử lý. Bảng chi tiết phải có quyền phù hợp, nhưng không nhất thiết hiển thị toàn bộ trên trang mở đầu.

## 3. Ba cấp độ dashboard thường gặp

Phân loại dưới đây giúp thiết kế đúng nhu cầu, không phải một sơ đồ tổ chức bắt buộc. Một người quản lý có thể dùng cả ba cấp tùy quyết định.

| Đặc điểm | **Chiến lược** | **Chiến thuật/quản lý** | **Vận hành** |
|---|---|---|---|
| **Người dùng điển hình** | Ban điều hành, giám đốc chức năng. | Quản lý vùng, trưởng bộ phận, người phụ trách KPI. | Trưởng ca, điều phối, nhân viên xử lý ngoại lệ. |
| **Quyết định** | Điều chỉnh ưu tiên, ngân sách, mục tiêu. | Phân bổ nguồn lực giữa khu vực/kênh, theo dõi kế hoạch. | Xử lý đơn, tuyến giao hoặc công việc đang trễ. |
| **Nhịp sử dụng** | Tháng/quý, theo lịch quản trị. | Ngày/tuần, theo cuộc họp quản lý. | Nhiều lần trong ngày hoặc theo ca, tùy quy trình. |
| **Mức chi tiết** | Tổng hợp, xu hướng, so kế hoạch. | Kênh, vùng, nhóm sản phẩm, người phụ trách. | Đơn, kho, sự kiện, thời hạn, trạng thái xử lý. |
| **Độ mới cần thiết** | Đủ mới cho kỳ quyết định và số liệu đã chốt. | Đủ mới cho nhịp điều hành; có thể là ngày/tuần. | Phù hợp SLA vận hành, có thể cần cập nhật thường xuyên. |
| **Rủi ro nếu sai** | Quyết định chiến lược trên số không nhất quán. | Phân bổ sai nguồn lực. | Bỏ lỡ trường hợp cần xử lý hoặc thao tác lặp. |

**Không suy luận rằng lãnh đạo luôn cần thời gian thực**. Báo cáo quyết định ngân sách quý có thể ưu tiên số liệu đã đối soát, ổn định và giải thích được hơn số liệu mới từng phút. Ngược lại, theo dõi đơn sắp quá hạn trong ca cần cập nhật phù hợp với thời gian xử lý thực tế.

### 3.1. Khi nào nên tách thành nhiều dashboard?

Nếu hai nhóm cần **đưa ra quyết định khác nhau, cập nhật theo nhịp khác nhau hoặc có quyền xem khác nhau**, thường nên cung cấp **hai góc nhìn rõ ràng** dùng chung nguồn KPI, thay vì một trang có quá nhiều bộ lọc và bảng.

Ví dụ, ban điều hành cần **doanh số theo tháng và mức đạt kế hoạch**, còn điều phối giao hàng cần **danh sách đơn có nguy cơ quá hạn trong hai giờ tới**. Dashboard vận hành không thể thay bằng một thẻ doanh số tháng; dashboard lãnh đạo cũng không cần danh sách hàng nghìn vận đơn.

## 4. Xác định người dùng: không chỉ hỏi ai yêu cầu xây báo cáo

**Người tài trợ dự án**, **người quản lý KPI** và **người sử dụng thường xuyên** có thể là ba người khác nhau. Nếu chỉ trao đổi với người đặt hàng, dashboard dễ đáp ứng mong muốn trình bày của người phê duyệt nhưng không giúp người dùng trực tiếp hoàn thành công việc.

| Vai trò liên quan | Trách nhiệm/câu hỏi cần làm rõ |
|---|---|
| **Business sponsor** | Vì sao đầu tư vào dashboard, kỳ vọng tác động kinh doanh nào? |
| **Primary user – người dùng chính** | Ai thực sự mở báo cáo và dựa vào đó quyết định/triển khai hành động? |
| **Secondary user – người dùng phụ** | Ai xem lại kết quả, cần mức chi tiết hoặc hình thức trình bày khác? |
| **KPI owner** | Ai phê duyệt định nghĩa, tử số/mẫu số, ngưỡng và thay đổi cách tính? |
| **Data owner/steward** | Ai xác nhận nguồn, chất lượng, phạm vi và quy tắc dữ liệu? |
| **BI developer/analyst** | Ai thiết kế mô hình, truy vấn, measure, báo cáo và kiểm tra số liệu? |
| **Access/security owner** | Ai phê duyệt quyền theo vùng, vai trò và dữ liệu nhạy cảm? |
| **Người ra hành động/đầu mối vận hành** | Ai tiếp nhận vấn đề mà dashboard phát hiện và báo lại kết quả? |

### 4.1. Chọn một nhóm người dùng chính khi phạm vi còn nhỏ

Một phiên bản dashboard đầu tiên nên có **nhóm người dùng chính được mô tả đủ cụ thể**. Có thể phục vụ thêm nhóm phụ, nhưng tránh mục tiêu “dành cho tất cả mọi người” nếu nhu cầu giữa các nhóm xung đột.

Ví dụ: **người dùng chính là quản lý kinh doanh vùng**, họ mở dashboard vào sáng thứ Hai để xem kết quả tuần trước, chọn vùng mình quản lý, xác định ba vấn đề ưu tiên và giao người phụ trách. **Giám đốc kinh doanh** là người dùng phụ cần nhìn tổng các vùng, trong khi **nhân viên phân tích** cần đi sâu bảng giao dịch để kiểm chứng.

Nếu người dùng chính không có quyền quyết định hoặc quyền giao việc, cần sửa mục tiêu: họ có thể **phát hiện và đề xuất**, còn người phê duyệt hành động là vai trò khác.

### 4.2. Persona cần thông tin gì?

**Persona** trong BI là mô tả ngắn về **vai trò, mục tiêu và bối cảnh sử dụng**, không phải hồ sơ nhân khẩu học chi tiết.

| Thuộc tính persona | Câu hỏi cần trả lời |
|---|---|
| **Vai trò và trách nhiệm** | Người này chịu trách nhiệm KPI, đội nhóm hoặc phạm vi nào? |
| **Quyết định có quyền đưa ra** | Có thể giao việc, điều chỉnh ngân sách, xác minh số hay chỉ theo dõi? |
| **Tác vụ quan trọng** | Ba câu hỏi cần trả lời ở mỗi lần mở dashboard là gì? |
| **Tần suất và thời hạn** | Dùng trong họp tuần, đầu ca hay chốt tháng? Cần câu trả lời nhanh đến mức nào? |
| **Trình độ dữ liệu** | Có hiểu KPI và thuật ngữ chuyên môn không? Cần định nghĩa ngay trên giao diện? |
| **Thiết bị và phương thức dùng** | Desktop, điện thoại, màn hình trình chiếu, bảng tính, bàn phím? |
| **Phạm vi được phép xem** | Tất cả vùng hay chỉ vùng phụ trách? Có được xem chi tiết khách/đơn không? |
| **Điểm vướng hiện tại** | Mỗi tuần phải gộp nhiều file, hỏi lại số, kiểm tra lệch nguồn hay lọc nhiều lần? |
| **Kênh hành động sau khi xem** | Giao việc qua hệ thống nào, liên hệ ai, có thể xem trạng thái xử lý ở đâu? |

Tránh thêm những đặc điểm cá nhân không giúp quyết định thiết kế. Thông tin cần ưu tiên là **công việc, quyền, cách tiếp nhận thông tin và nhu cầu hỗ trợ**.

## 5. Tìm hiểu nhu cầu bằng phỏng vấn và quan sát công việc

Một buổi phỏng vấn hiệu quả bắt đầu từ **quyết định đã xảy ra**, không chỉ yêu cầu liệt kê biểu đồ mong muốn.

### 5.1. Những câu hỏi khám phá có giá trị

1. **Lần gần nhất** bạn phải đưa ra quyết định dựa trên báo cáo là khi nào, và quyết định đó là gì?
2. Khi bắt đầu buổi họp/ca làm việc, bạn muốn biết **ba điều đầu tiên**?
3. Hiện bạn xem thông tin từ những nguồn nào? Những bước tổng hợp hoặc đối chiếu nào làm mất thời gian?
4. Khi một KPI lệch mục tiêu, bạn cần chia dữ liệu theo **những chiều nào** để xác định người hoặc đơn vị xử lý?
5. Chênh lệch bao nhiêu là **đủ lớn để hành động**, và ai phê duyệt ngưỡng?
6. Bạn có thể làm gì sau khi phát hiện một vấn đề? Cần link chi tiết, danh sách đối tượng hay báo cáo xuất?
7. Dữ liệu cần mới đến mức nào để còn kịp hành động? Nếu hôm nay thiếu dữ liệu, bạn xử lý thế nào?
8. Những số liệu nào hiện thường **không khớp** giữa các phòng ban, và định nghĩa nào đang tranh cãi?
9. Bạn dùng dashboard qua thiết bị nào? Có khó khăn với bộ lọc, cỡ chữ, màu, bàn phím hoặc trình đọc màn hình?
10. Khi nào bạn sẽ nói “dashboard này thực sự giúp ích”, và có cách nào đo được kết quả?

**Không hỏi dẫn dắt:** “Anh/chị có muốn bản đồ nhiệt và thêm biểu đồ donut không?”. Nên hỏi “Khi muốn so khu vực, anh/chị đang làm thế nào và cần biết chính xác điều gì?”. Loại biểu đồ được chọn sau khi hiểu nhiệm vụ.

### 5.2. Quan sát và xác minh

Nghe người dùng mô tả thôi có thể chưa đủ. Nếu được phép, quan sát họ giải quyết một vấn đề bằng báo cáo hiện tại, ghi lại chuỗi thao tác: **mở file → lọc vùng → đối chiếu số → sao chép danh sách → giao việc**.

Sau buổi trao đổi, viết tóm tắt **mục đích, câu hỏi, KPI, đối tượng, hành động, rủi ro** và xác nhận lại với người dùng. Các yêu cầu phát sinh nên có trạng thái **đã xác nhận/chưa xác nhận**, tránh ghi giả định của nhóm phát triển thành quy tắc nghiệp vụ.

## 6. Từ nhu cầu đến câu chuyện người dùng và tiêu chí chấp nhận

Một yêu cầu như “xem doanh số theo vùng” còn thiếu ngữ cảnh. Có thể viết dạng **job story**:

> **Khi** chuẩn bị cuộc họp kinh doanh đầu tuần, **tôi là quản lý vùng** muốn xem doanh số thực tế so với kế hoạch theo kênh trong tuần trước, **để** quyết định kênh nào cần điều tra và giao người phụ trách.

Sau đó tách thành các yêu cầu kiểm chứng được.

| Thành phần | Đặc tả rõ hơn |
|---|---|
| **Điều kiện bắt đầu** | Báo cáo đã làm mới đủ kỳ; người xem có quyền truy cập vùng phụ trách. |
| **Đầu ra bắt buộc** | Tiền bán thực tế, mục tiêu, tỷ lệ đạt, số tiền lệch và biểu đồ theo kênh. |
| **Phạm vi lọc** | Tuần nghiệp vụ, vùng được phép xem, kênh, nhóm sản phẩm nếu nguồn hỗ trợ. |
| **Đường điều tra** | Từ tổng vùng xuống kênh; nếu cần, mở bảng tổng theo sản phẩm. |
| **Cách nhận biết vấn đề** | Các nhóm dưới ngưỡng có **nhãn và giá trị**, không chỉ màu. |
| **Hành động** | Người xem có thể ghi nhận nhóm cần xử lý và giao đầu mối qua quy trình hiện có. |
| **Kiểm chứng** | Với bộ dữ liệu chuẩn, kết quả lọc và tổng khớp số đã đối soát. |

### 6.1. Tiêu chí chấp nhận phải đo được

“Dashboard dễ dùng” là yêu cầu tốt nhưng chưa kiểm tra được. Ví dụ tiêu chí cụ thể hơn:

- Quản lý vùng tìm được **tỷ lệ đạt mục tiêu của vùng mình** và xác định kênh có chênh lệch âm lớn nhất **trong một nhiệm vụ thử không cần hướng dẫn**.
- Khi chọn `Vùng = Trung`, tất cả KPI có định nghĩa áp dụng cho vùng phải đổi theo bộ lọc và **hiển thị rõ vùng đang chọn**.
- Khi dữ liệu chưa đủ kỳ, báo cáo phải **cảnh báo trạng thái** thay vì hiển thị 0 như số đã chốt.
- Người dùng chỉ thấy những dòng dữ liệu trong **phạm vi quyền** được phê duyệt; báo cáo tổng không vô tình mở dữ liệu chi tiết nhạy cảm.

Thời gian hoàn thành nhiệm vụ có thể được chọn làm tiêu chí tùy bối cảnh, nhưng không nên dùng một giới hạn thời gian cứng làm thước đo duy nhất cho mọi người dùng, đặc biệt với người dùng công nghệ hỗ trợ.

## 7. Xác định KPI từ quyết định, không chọn vì dữ liệu sẵn có

Một chỉ số xứng đáng lên dashboard khi nó giúp **mô tả trạng thái liên quan đến quyết định**, có chủ sở hữu định nghĩa và người dùng biết cần làm gì khi giá trị thay đổi.

### 7.1. Bảng nối từ mục đích đến KPI

| Quyết định | Câu hỏi | KPI/thông tin cần | Ngưỡng/hành động có thể dùng |
|---|---|---|---|
| Điều chỉnh ưu tiên kinh doanh | Vùng nào không đạt kế hoạch? | Tiền bán thực tế, mục tiêu, chênh lệch và tỷ lệ đạt. | Vùng dưới ngưỡng được chủ KPI thống nhất sẽ được xem xét. |
| Phân bổ nguồn lực giao hàng | Nơi nào giao hàng chậm hơn cam kết? | Tỷ lệ đơn giao đúng hẹn, số đơn trễ, phân rã theo kho/tuyến. | Điều phối kiểm tra nhóm đang quá ngưỡng trễ. |
| Đánh giá chất lượng kênh | Kênh nào có nhiều đơn hủy bất thường? | Đơn hủy/đơn đủ điều kiện và số đơn tương ứng. | Kiểm tra nguyên nhân theo kênh, thiết bị, kỳ. |
| Kiểm soát tính tin cậy số | Dữ liệu hiện đã đủ để ra quyết định chưa? | Lần cập nhật, độ trễ, mức đầy đủ, số ngoại lệ. | Cảnh báo/chưa công bố khi chưa đáp ứng yêu cầu. |

**Đừng dùng “có dữ liệu là đưa lên dashboard”.** Một số trường nên nằm trong bảng chi tiết hoặc tài liệu nghiệp vụ, không phải KPI đầu trang.

### 7.2. Hợp đồng định nghĩa KPI

Mỗi KPI quan trọng nên có tối thiểu:

| Trường định nghĩa | Ví dụ đối với tỷ lệ giao đúng hẹn |
|---|---|
| **Tên rõ nghĩa** | Tỷ lệ đơn giao đúng hẹn trong kỳ. |
| **Mục đích** | Theo dõi chất lượng thực hiện giao hàng so với cam kết. |
| **Tử số** | Số đơn đủ điều kiện có thời điểm giao thực tế **không muộn hơn** thời hạn hứa giao. |
| **Mẫu số** | Tất cả đơn đủ điều kiện **đã giao** trong kỳ được đo. |
| **Khóa đếm** | Mã đơn duy nhất theo phạm vi hệ thống; không phải số dòng sản phẩm. |
| **Ngày nghiệp vụ** | Ngày giao thực tế theo múi giờ đã quy định. |
| **Loại trừ** | Đơn chưa giao, đơn thử nghiệm hoặc những loại ngoài phạm vi được duyệt. |
| **Độ hạt/kỳ** | Tổng theo vùng/kho/ngày hoặc tháng; tỷ lệ tính từ số đơn. |
| **Nguồn có thẩm quyền** | Hệ thống giao nhận/đơn hàng đã được data owner xác nhận. |
| **Độ mới và chất lượng** | Mốc cập nhật, độ trễ chấp nhận, ngoại lệ thời hạn hứa giao bị thiếu. |
| **KPI owner** | Người phê duyệt công thức và mục tiêu/điều kiện cảnh báo. |

**Công thức:**

\[
\text{Tỷ lệ giao đúng hẹn (\%)} =
\frac{\text{Số đơn giao đúng hẹn đủ điều kiện}}
{\text{Tổng số đơn đã giao đủ điều kiện}} \times 100\%.
\]

Nếu không có đơn đủ điều kiện trong kỳ, **mẫu số bằng 0** và tỷ lệ phải hiện **N/A hoặc không xác định**, không tự coi bằng 0%. Khi tổng hợp nhiều vùng, phải cộng **tử số và mẫu số** trước rồi mới chia, không lấy trung bình đơn giản các tỷ lệ vùng.

## 8. Ví dụ xuyên suốt: ba nhóm người dùng cùng một doanh nghiệp

Doanh nghiệp bán lẻ giả định **Minh An** có ba vùng **Bắc, Trung, Nam**. Thông tin sau là **dữ liệu minh họa**, không phải số liệu tổ chức thực. Người dùng muốn đánh giá tháng **11/2026**; các số được giả định đã chốt đủ kỳ lúc **07:00 ngày 02/12/2026 (GMT+7)**.

**Tiền bán** ở ví dụ là **tiền hàng của đơn hoàn tất sau giảm giá, chưa trừ hoàn trả**, đã chuẩn hóa về **triệu VND**. **Tỷ lệ giao đúng hẹn** dùng số **đơn đã giao đủ điều kiện trong tháng 11** và số đơn giao đúng hẹn trong tập đó. Hai KPI đo **hai phạm vi nghiệp vụ khác nhau**, không được suy diễn rằng một đơn bán trong tháng nhất thiết là một đơn đã giao trong tháng.

| Vùng | Tiền bán thực tế (triệu VND) | Kế hoạch (triệu VND) | Đơn đã giao đủ điều kiện | Đơn giao đúng hẹn |
|---|---:|---:|---:|---:|
| **Bắc** | 1.200 | 1.100 | 500 | 460 |
| **Trung** | 800 | 900 | 300 | 250 |
| **Nam** | 1.000 | 1.100 | 400 | 350 |
| **Toàn doanh nghiệp** | **3.000** | **3.100** | **1.200** | **1.060** |

Trong ví dụ, mục tiêu minh họa là **đạt 100% kế hoạch tiền bán** và **tỷ lệ giao đúng hẹn ít nhất 90%**. Đây là ngưỡng học tập, không phải mục tiêu phổ quát.

### 8.1. Những phép tính cần thống nhất

**Tỷ lệ đạt kế hoạch tiền bán = Tiền bán thực tế / Kế hoạch × 100%.**

| Vùng | Chênh lệch tiền bán (triệu VND) | Tỷ lệ đạt kế hoạch | Tỷ lệ giao đúng hẹn |
|---|---:|---:|---:|
| Bắc | **+100** | 1.200/1.100 ≈ **109,09%** | 460/500 = **92%** |
| Trung | **−100** | 800/900 ≈ **88,89%** | 250/300 ≈ **83,33%** |
| Nam | **−100** | 1.000/1.100 ≈ **90,91%** | 350/400 = **87,50%** |
| **Tổng** | **−100** | 3.000/3.100 ≈ **96,77%** | 1.060/1.200 ≈ **88,33%** |

**Phép đối soát:**

- Tiền bán toàn công ty: `1.200 + 800 + 1.000 = 3.000 triệu VND`.
- Kế hoạch toàn công ty: `1.100 + 900 + 1.100 = 3.100 triệu VND`.
- Khoảng hụt tiền bán: `3.000 − 3.100 = −100 triệu VND`.
- Đơn giao đúng hẹn: `460 + 250 + 350 = 1.060`; tổng đơn giao: `500 + 300 + 400 = 1.200`.
- Tỷ lệ giao đúng hẹn toàn công ty: `1.060 / 1.200 ≈ 88,33%`, **thấp hơn mục tiêu 90% khoảng 1,67 điểm phần trăm**.

Tỷ lệ tổng **không phải trung bình ba tỷ lệ vùng**, vì số đơn giao của các vùng khác nhau.

### 8.2. Cùng dữ liệu, ba quyết định khác nhau

| Người dùng | Kết luận ban đầu có căn cứ | Quyết định tiếp theo | Điều **chưa** kết luận được |
|---|---|---|---|
| **Giám đốc kinh doanh (xem tháng)** | Toàn doanh nghiệp đạt khoảng **96,77% kế hoạch**, hụt **100 triệu VND**. | Yêu cầu quản lý Trung và Nam giải thích khoản hụt; xem xét ưu tiên hỗ trợ. | Chưa biết nguyên nhân do giá, sản lượng, cơ cấu sản phẩm hay thiếu dữ liệu chi tiết. |
| **Quản lý vùng (xem tuần/tháng)** | Trung đạt **88,89% kế hoạch**, thấp nhất trong ba vùng; Bắc vượt kế hoạch. | Phân rã Trung theo kênh, sản phẩm và tuần để xác định khu vực cần hỗ trợ. | Chưa thể giao đúng người xử lý khi chưa có dữ liệu cấp kênh/đầu mối. |
| **Điều phối giao hàng (xem ngày/ca)** | Trung giao đúng hẹn **83,33%** trong tháng, thấp nhất; Nam cũng dưới 90%. | Yêu cầu xem danh sách tuyến/kho/đơn trễ theo ngày để điều phối. | Bảng số tháng không cho biết **đơn nào đang sắp trễ trong ca hiện tại**. |

**Phát hiện quan trọng:** Cùng một bảng tổng hợp tháng **đủ hỗ trợ phát hiện vùng có vấn đề**, nhưng **không đủ làm dashboard vận hành theo thời gian thực**. Muốn giao nhiệm vụ trong ca, cần dữ liệu chi tiết có thời hạn, trạng thái hiện tại và độ mới phù hợp. Không nên hứa tính năng này chỉ vì đã có KPI theo tháng.

### 8.3. Chuyển ba nhóm thành ba dashboard brief khác nhau

**A. Dashboard lãnh đạo – kết quả kinh doanh tháng**

- **Người dùng chính:** giám đốc kinh doanh; người dùng phụ: ban điều hành.
- **Mục đích:** đánh giá đạt kế hoạch và xác định hai vùng cần ưu tiên giải trình trong cuộc họp tháng.
- **KPI chính:** tiền bán thực tế, mục tiêu, tỷ lệ đạt, chênh lệch; có thể kèm tín hiệu chất lượng giao hàng nếu chiến lược cần.
- **Chiều phân tích:** kỳ, vùng, kênh; thêm xu hướng các tháng nếu dữ liệu so sánh đồng nhất.
- **Độ mới:** số liệu đã chốt và đối soát theo lịch họp tháng, kèm trạng thái điều chỉnh lại kỳ cũ.
- **Đầu ra hành động:** danh sách vùng có chênh lệch và đầu mối trình bày nguyên nhân.

**B. Dashboard quản lý vùng – theo dõi kế hoạch tuần**

- **Người dùng chính:** quản lý vùng, trưởng nhóm bán hàng.
- **Mục đích:** phát hiện kênh/nhóm sản phẩm hụt kế hoạch và quyết định hỗ trợ trong tuần kế tiếp.
- **KPI:** tiền bán theo kênh, tỷ lệ đạt kế hoạch, chênh lệch, số đơn đủ điều kiện; kèm cơ chế so với tuần trước khi đúng định nghĩa.
- **Chiều phân tích:** tuần, vùng, kênh, nhóm sản phẩm, đơn vị phụ trách; chỉ dùng chiều có dữ liệu đáng tin.
- **Độ mới:** phù hợp cuộc họp tuần; cần biết dữ liệu cuối tuần đã hoàn tất chưa.
- **Quyền:** mỗi quản lý có thể chỉ được xem vùng phụ trách; cần xem xét giao diện so sánh toàn công ty theo quyền được duyệt.

**C. Dashboard vận hành giao hàng – ngoại lệ trong ca**

- **Người dùng chính:** điều phối giao hàng và trưởng ca.
- **Mục đích:** xác định những đơn có nguy cơ quá hạn, ưu tiên xử lý và theo dõi kết quả.
- **KPI:** số đơn sắp quá hạn, số đơn trễ, số đơn đã xử lý; tỷ lệ đúng hẹn theo khoảng quan sát phù hợp.
- **Chiều:** kho/tuyến, nhóm phụ trách, mốc thời hạn, trạng thái.
- **Độ mới:** phải đáp ứng thời hạn hành động của ca, có cảnh báo nếu nguồn không cập nhật.
- **Quyền:** chỉ các đơn/kho được giao, không lộ thông tin khách ngoài phạm vi.

Ba góc nhìn có thể dùng **một từ điển KPI, một mô hình dữ liệu chuẩn** cho các đại lượng chung, nhưng không nhất thiết chung một trang hay cùng mức chi tiết.

## 9. Chuyển quyết định thành bản đồ thông tin dashboard

Một dashboard nên đi theo **đường đi của quyết định**:

~~~mermaid
flowchart TD
    A["Người dùng và nhiệm vụ"] --> B["Quyết định cần đưa ra"]
    B --> C["Câu hỏi kinh doanh và KPI"]
    C --> D["Chiều phân tích và bộ lọc"]
    D --> E["Nguồn dữ liệu, định nghĩa, độ mới và quyền"]
    E --> F["Bố cục và tương tác cần thiết"]
    F --> G["Kiểm thử nhiệm vụ với người dùng"]
    G --> H["Đo kết quả và cải tiến"]
~~~

### 9.1. Một trang nên giúp người dùng trả lời theo thứ tự nào?

Ví dụ với quản lý vùng:

1. **Trạng thái:** vùng có đạt kế hoạch trong kỳ không?
2. **Mức độ:** hụt bao nhiêu triệu VND, tương ứng bao nhiêu phần trăm?
3. **Vị trí:** kênh hoặc nhóm sản phẩm nào đóng góp vào khoản hụt?
4. **Ngữ cảnh:** so với kỳ trước hoặc kế hoạch đã phê duyệt thế nào?
5. **Hành động:** ai chịu trách nhiệm tìm nguyên nhân, ở đâu xem dữ liệu chi tiết?

Vì vậy, trang mở đầu có thể đặt **KPI tổng và mục tiêu** ở phía trên, **chênh lệch theo kênh** ở giữa, **bảng nhóm cần chú ý** và đường mở chi tiết ở dưới. Không cần một biểu đồ cho mọi cột dữ liệu có sẵn.

### 9.2. Bộ lọc phải bắt nguồn từ nhiệm vụ

| Bộ lọc | Ai cần? | Vì sao cần? | Điều kiện kiểm soát |
|---|---|---|---|
| **Kỳ tháng/tuần** | Lãnh đạo, quản lý vùng. | Đổi kỳ theo cuộc họp. | Cùng lịch và ngày nghiệp vụ cho KPI. |
| **Vùng** | Lãnh đạo, quản lý vùng. | So sánh và khoanh vùng. | Phù hợp RLS và định nghĩa vùng. |
| **Kênh** | Quản lý vùng. | Xác định nguồn hụt kế hoạch. | Một đơn thuộc kênh nào theo quy tắc rõ ràng. |
| **Kho/tuyến** | Điều phối giao hàng. | Tìm đơn có nguy cơ trễ. | Dữ liệu trạng thái hiện tại đủ mới. |
| **Ngày chốt số liệu** | Người kiểm tra, người xem số quan trọng. | Hiểu tính kịp thời và tính hoàn tất. | Không nhầm ngày tải với ngày nghiệp vụ. |

**Bộ lọc không phải càng nhiều càng tốt.** Mỗi bộ lọc tăng chi phí thao tác và rủi ro tạo ngữ cảnh khó hiểu. Chỉ giữ những lựa chọn hỗ trợ quyết định có chủ đích; những trường ít dùng có thể đưa vào trang điều tra.

## 10. Quyền truy cập và phạm vi theo nhóm người dùng

Một dashboard không được phép biến việc “dễ phân tích” thành quyền xem dữ liệu không phù hợp. Phân loại quyền từ đầu:

| Nhóm | Phạm vi dữ liệu minh họa | Chức năng phù hợp |
|---|---|---|
| Ban điều hành | Tổng doanh nghiệp, một số chi tiết đã phê duyệt. | So vùng, xem KPI tổng hợp. |
| Quản lý vùng | Vùng được phân công; quyền so tổng công ty nếu được duyệt. | Theo dõi vùng, phân rã kênh, xuất bảng tổng được phép. |
| Điều phối kho | Kho/tuyến và các đơn trong phạm vi xử lý. | Xem ngoại lệ đơn và trạng thái thực hiện. |
| Chuyên viên BI | Quyền dữ liệu phục vụ kiểm thử, đối soát theo chính sách. | Kiểm tra mô hình, mẫu số, dòng bất thường. |

**Row-level security (RLS)** có thể được dùng để giới hạn bản ghi theo vùng/kho hoặc vai trò, nhưng phải được kiểm thử bằng **tài khoản/role thực tế**, kể cả chức năng drill, chia sẻ và xuất. Một KPI toàn công ty hiển thị cho quản lý vùng khi model thực tế chỉ chứa vùng của họ có thể gây hiểu nhầm; tên chỉ số phải phản ánh **phạm vi sau phân quyền**.

Nếu một phân khúc có quá ít người hoặc đơn và dữ liệu nhạy cảm, cân nhắc **ẩn/giới hạn mức chi tiết** theo chính sách. Không đưa thông tin cá nhân lên dashboard chỉ vì nguồn có sẵn cột đó.

### 10.1. Nhu cầu tiếp cận cũng là yêu cầu người dùng

Phỏng vấn nên ghi nhận môi trường và phương thức sử dụng: bàn phím, màn hình nhỏ, phóng to chữ, hỗ trợ đọc màn hình, xuất Excel/PDF. Một dashboard mà người dùng chính không thể thao tác hoặc hiểu đúng bộ lọc **không đạt mục đích**, dù các KPI được tính chính xác. Các phương thức sử dụng cần được kiểm thử trên sản phẩm đã xuất bản.

## 11. Yêu cầu dữ liệu và mức cập nhật phải xuất phát từ quyết định

Với mỗi câu hỏi, kiểm tra có nguồn dữ liệu phù hợp hay không:

| Yêu cầu | Cần xác nhận trước khi cam kết |
|---|---|
| Tiền bán theo vùng/tháng | Định nghĩa đơn hoàn tất, tiền sau giảm giá, cách loại/ghi hoàn trả, ngày nghiệp vụ và quy đổi tiền. |
| So với kế hoạch | Kế hoạch đúng cấp vùng/kỳ, cùng đơn vị và phạm vi, phiên bản mục tiêu đã phê duyệt. |
| Giao đúng hẹn | Thời hạn hứa giao, giao thực tế, khóa đơn, tập đủ điều kiện và quy tắc trễ. |
| Phân rã theo kênh | Mỗi giao dịch gắn kênh theo quy tắc; danh mục và ánh xạ kênh dùng chung. |
| Cảnh báo đơn sắp trễ | Trạng thái gần hiện tại, mốc hẹn, người phụ trách, độ trễ nguồn và đường hành động. |
| Đối soát khi số thay đổi | Batch/run ID, ngày làm mới, phiên bản số liệu, nguồn có thẩm quyền và lịch sử điều chỉnh. |

### 11.1. Tính mới không đồng nghĩa tính đúng

Có thể nạp dữ liệu mỗi 15 phút nhưng trong nguồn vẫn thiếu một số đơn; báo cáo nhanh mà sai không tốt hơn báo cáo cập nhật theo ngày đã đối soát khi quyết định không đòi hỏi phản ứng tức thời.

Các yêu cầu phải được tách:

- **Tần suất refresh:** bao lâu thực hiện một lần làm mới?
- **Độ trễ end-to-end:** sự kiện ở nguồn mất bao lâu để xuất hiện trên dashboard?
- **Tính đầy đủ:** mọi nguồn/đơn vị của kỳ đã gửi dữ liệu hay chưa?
- **Tình trạng chốt kỳ:** số liệu đang tạm tính hay đã xác nhận?
- **Khả năng điều chỉnh lại:** nếu dữ liệu tháng trước thay đổi, người dùng sẽ được thông báo thế nào?

Chỉ số KPI quan trọng nên đi cùng **thời gian cập nhật và trạng thái dữ liệu**. Nếu thiếu dữ liệu, cần hiện cảnh báo có nghĩa, không tự biến thiếu thành **0**.

### 11.2. Tính khả thi: có thể chỉ nên hứa phát hiện vấn đề

Nếu hiện mới có bảng tổng theo tháng, có thể cung cấp dashboard xác định vùng có tỷ lệ giao đúng hẹn thấp. Không thể hứa “chỉ ra chuyến giao nào cần gọi tài xế trong 30 phút tới” nếu không có trạng thái đơn, mốc hẹn, người thực hiện và cập nhật đủ nhanh.

**Công bố rõ giới hạn** là một phần của đặc tả mục đích. Khi thiếu dữ liệu phục vụ hành động, có thể ghi chức năng là **giai đoạn sau khi hoàn thiện nguồn**, không thay bằng ước đoán thiếu cơ sở.

## 12. Mẫu dashboard brief có thể bàn giao

Dashboard brief là **bản mô tả nhu cầu và điều kiện chấp nhận**, được chủ nghiệp vụ, owner KPI và nhóm phát triển xác nhận trước khi triển khai.

| Mục | Mẫu nội dung cho dashboard quản lý vùng |
|---|---|
| **Tên và phiên bản** | Theo dõi hoàn thành kế hoạch kinh doanh vùng – bản 1.0. |
| **Vấn đề** | Quản lý cần ghép nhiều báo cáo để biết vùng/kênh nào hụt chỉ tiêu. |
| **Người dùng chính** | Quản lý kinh doanh vùng. |
| **Người dùng phụ** | Giám đốc kinh doanh, nhà phân tích được cấp quyền. |
| **Quyết định cần hỗ trợ** | Mỗi tuần chọn kênh/nhóm sản phẩm cần điều tra và giao đầu mối theo dõi. |
| **Nhịp sử dụng** | Họp tuần, có số kỳ trước được chốt và trạng thái dữ liệu. |
| **Ba câu hỏi chính** | Đạt kế hoạch bao nhiêu? Khoản hụt tập trung ở đâu? Ai cần xử lý? |
| **KPI bắt buộc** | Tiền bán, kế hoạch, chênh lệch, tỷ lệ đạt, số đơn theo quy tắc phê duyệt. |
| **Chiều và bộ lọc** | Tuần, vùng, kênh, nhóm sản phẩm; chỉ hiện mức chi tiết có dữ liệu đáng tin. |
| **Quyền dữ liệu** | Vùng phụ trách theo quyền; quyền xem tổng công ty xác định riêng. |
| **Nguồn và owner** | Fact bán hàng và bảng kế hoạch; data owner xác nhận phạm vi và mapping. |
| **Yêu cầu độ mới** | Đủ cho cuộc họp tuần; hiện mốc chốt, refresh và cảnh báo thiếu nguồn. |
| **Tương tác** | Lọc kênh, xem phân rã, quay về phạm vi mặc định, mở bảng tổng chi tiết. |
| **Điều không làm ở bản 1** | Không theo dõi đơn giao theo phút nếu chưa có nguồn vận hành. |
| **Tiêu chí chấp nhận** | Kết quả khớp nguồn chuẩn ở các ca kiểm thử; quản lý hoàn thành tác vụ chính. |
| **Đo hiệu quả sau ra mắt** | Số cuộc họp dùng dashboard, thời gian đối soát, tỷ lệ nhiệm vụ hoàn tất và số quyết định có ghi nhận hành động. |

Một brief tốt không cần dài vô hạn, nhưng phải đủ để người triển khai và người duyệt **không hiểu khác nhau về mục đích, số liệu và đối tượng**.

## 13. Ưu tiên nội dung cho phiên bản tối thiểu hữu dụng

Khi đã có nhiều ý tưởng, ưu tiên theo **giá trị với quyết định**, **tần suất/rủi ro**, **mức độ khả thi của dữ liệu** và **nỗ lực triển khai**. Có thể dùng MoSCoW (Must/Should/Could/Won't for now) hoặc một ma trận đơn giản; không cần cho điểm giả chính xác đến hai chữ số.

Ví dụ với dashboard quản lý vùng:

| Yêu cầu | Mức ưu tiên đề xuất | Lý do |
|---|---|---|
| Tiền bán, mục tiêu và chênh lệch theo vùng/tuần | **Must** | Trả lời trực tiếp câu hỏi trọng tâm. |
| Bộ lọc vùng/kênh, hiển thị phạm vi lọc | **Must** | Không thể khoanh vùng hoặc dễ đọc sai tổng. |
| Lần cập nhật, trạng thái chốt dữ liệu và đơn vị | **Must** | Bảo vệ quyết định dựa trên số liệu. |
| Phân rã theo nhóm sản phẩm | **Should** | Hữu ích để điều tra nếu danh mục đã được chuẩn hóa. |
| Xuất bảng tổng theo quyền | **Should** | Hỗ trợ đối soát/giao việc, không phải lúc nào cũng ở trang chính. |
| Bản đồ tương tác và hiệu ứng động | **Could** | Chỉ thêm nếu giúp hoàn thành tác vụ đã xác nhận. |
| Cảnh báo vận đơn sắp trễ theo phút | **Won't for now** | Không thuộc mục đích hiện tại; phụ thuộc nguồn và quy trình khác. |

**MVP không phải dashboard thiếu định nghĩa và thiếu kiểm tra**. Cắt số lượng tính năng, không cắt **độ tin cậy số liệu, quyền truy cập, trạng thái lọc và đường hoàn thành tác vụ quan trọng**.

## 14. Từ brief đến phác thảo thông tin và thử nghiệm

Một wireframe sơ bộ cho quản lý vùng có thể là:

~~~text
KẾT QUẢ KINH DOANH VÙNG – TUẦN ĐƯỢC CHỌN
Kỳ: [Tuần]  Vùng: [Vùng được phép]  Kênh: [Tất cả]  [Đặt lại]
Dữ liệu: Đã chốt đến ... | Nguồn: ...

[Tiền bán]    [Kế hoạch]    [Tỷ lệ đạt]    [Chênh lệch]

Chênh lệch so với kế hoạch theo kênh
[Biểu đồ thanh có giá trị, đơn vị, tên kênh]

Nhóm sản phẩm cần điều tra
[Bảng: nhóm, thực tế, kế hoạch, chênh lệch, người phụ trách]

[Xem định nghĩa KPI]  [Mở bảng chi tiết trong quyền]
~~~

Đây là **phác thảo cấu trúc**, không phải mẫu giao diện chuẩn cho mọi tổ chức. Có thể thay biểu đồ bằng bảng nếu người dùng cần số chính xác; biểu đồ phải có nhãn dễ hiểu, không phụ thuộc duy nhất màu và có đường xem dữ liệu tương đương khi cần.

### 14.1. Kiểm tra theo nhiệm vụ thay vì hỏi “Bạn thấy đẹp không?”

Trước phát hành, đưa những nhiệm vụ cụ thể cho người dùng chính:

1. “Trong kỳ đã chọn, vùng mình đạt bao nhiêu phần trăm kế hoạch? Đang vượt hay hụt bao nhiêu triệu VND?”
2. “Chọn kênh cần điều tra và giải thích vì sao bạn chọn nó; dữ liệu đang lọc theo phạm vi nào?”
3. “Đặt lại bộ lọc, xác nhận kết quả tổng đã về đúng trạng thái mặc định.”
4. “Nếu dữ liệu chưa được cập nhật cho một kênh, bạn nhận biết bằng cách nào?”
5. “Bạn có thể tìm và dùng được bảng chi tiết bằng phương thức tương tác của mình không?”

Ghi lại **hoàn thành đúng hay sai, nhầm đơn vị/phạm vi, phải nhờ hỗ trợ, lỗi thao tác và phản hồi**. Tính tỷ lệ hoàn thành với mẫu số rõ ràng, ví dụ 18 nhiệm vụ hoàn thành đúng trong 20 lượt thử đủ điều kiện là **90%**. Các ngưỡng đạt phải được nhóm dự án thống nhất theo rủi ro, không mặc định một tỷ lệ mẫu nhỏ đủ đại diện cho mọi người dùng.

### 14.2. Tác vụ thành công chưa đủ nếu số liệu sai

Thử nghiệm usability phải đi cùng **đối soát nguồn**. Nếu người dùng nhanh chóng tìm thấy một con số sai, dashboard không đạt mục tiêu. Ngược lại, KPI đúng nhưng không thể lọc vùng hoặc bị giấu đơn vị cũng không đáp ứng nhu cầu quyết định.

Trong các công cụ BI, kiểm tra **filter context** của measure, hướng lọc qua quan hệ, quyền RLS, bản xuất và lần refresh. Một tiêu chí chấp nhận nên có **bảng dữ liệu kiểm thử với đáp án**, để người phát triển và người dùng cùng xác minh.

## 15. Đo hiệu quả sau khi dashboard được phát hành

Lượt mở trang có thể phản ánh mức sử dụng, nhưng **không chứng minh dashboard tạo giá trị**. Cần chọn chỉ số gắn với công việc:

| Mục đích | Chỉ số theo dõi có thể dùng | Diễn giải thận trọng |
|---|---|---|
| Giảm thời gian làm báo cáo | Thời gian chuẩn bị họp/đối soát trước và sau, theo cách đo thống nhất. | Cần biết thay đổi khối lượng công việc, không quy hết tác động cho dashboard. |
| Tăng khả năng phát hiện vấn đề | Tỷ lệ nhiệm vụ phát hiện đúng nhóm lệch trong kiểm thử hoặc cuộc họp. | Không đồng nghĩa đã xử lý thành công nguyên nhân. |
| Giúp hành động nhanh hơn | Thời gian từ khi phát hiện ngoại lệ đến lúc giao người xử lý. | Cần quy trình giao việc và timestamp đáng tin. |
| Tăng niềm tin vào số | Số lần tranh cãi số liệu, số sự cố KPI không đối soát được. | Cần cơ chế ghi nhận; ít sự cố được báo có thể do người dùng ngừng phản hồi. |
| Sử dụng đều đặn | Tỷ lệ người dùng mục tiêu thực hiện tác vụ trên dashboard theo kỳ. | Không nên khuyến khích mở trang chỉ để tăng lượt truy cập. |
| Bảo vệ quyền và chất lượng | Số lỗi quyền, lần refresh thất bại, dữ liệu thiếu nguồn. | Những lỗi nghiêm trọng phải xử lý theo SLA dù tần suất thấp. |

Thiết lập **mốc trước triển khai**, thời gian đo và người chịu trách nhiệm. Dashboard có thể giúp tìm vấn đề nhanh hơn, nhưng thay đổi doanh số hoặc tỷ lệ giao trễ còn phụ thuộc nhiều yếu tố; không tuyên bố quan hệ nhân quả nếu chưa đánh giá thích hợp.

## 16. Quản lý thay đổi nhóm người dùng và mục đích

Theo thời gian, nhóm sử dụng có thể mở rộng: giám đốc muốn xem chỉ số tài chính mới, nhóm vận hành muốn theo dõi đơn thời gian thực, quản lý vùng yêu cầu thêm nhiều chiều phân tích. Khi ấy cần:

1. **Ghi nhận yêu cầu mới** theo người dùng, quyết định và hành động cần hỗ trợ.
2. **Kiểm tra có phù hợp mục đích hiện tại không** hay nên tạo một góc nhìn/tính năng riêng.
3. **Đánh giá tác động tới KPI, nguồn, độ mới, quyền và hiệu năng** trước khi triển khai.
4. **Xác nhận với KPI owner/data owner** khi thay công thức, phạm vi, mẫu số hoặc lịch chốt.
5. **Quản lý phiên bản và thông báo** nếu số lịch sử thay đổi do cập nhật nguồn/định nghĩa.
6. **Kiểm thử hồi quy theo các persona chính**, tránh đáp ứng nhóm mới mà làm hỏng tác vụ cũ.

**Thay đổi mục đích** lớn hơn thay đổi giao diện. Chuyển từ “xem tổng tháng” sang “can thiệp đơn giao từng phút” có thể yêu cầu nguồn dữ liệu, kiến trúc và quyền khác; không nên coi đó là việc “thêm một biểu đồ”.

## 17. Sai lầm thường gặp khi xác định yêu cầu dashboard

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Bắt đầu từ những biểu đồ trông ấn tượng | Có nhiều hình nhưng không hỗ trợ quyết định. | Phỏng vấn theo quyết định, hành động và nhiệm vụ. |
| Gộp mọi người vào một persona | Một trang quá nhiều KPI hoặc quá nhiều độ chi tiết. | Chọn primary user; tách góc nhìn nếu nhịp/quyền khác nhau. |
| Nhầm người duyệt ngân sách với người dùng hằng ngày | Người trực tiếp không thể hoàn thành công việc. | Quan sát/tái hiện quy trình với primary user. |
| Chọn KPI chỉ vì có sẵn trong nguồn | Chỉ số không liên quan hành động hoặc thiếu định nghĩa. | Ánh xạ quyết định → câu hỏi → KPI → nguồn. |
| Không chốt kỳ và trạng thái dữ liệu | So số đang tạm tính với mục tiêu của kỳ đã chốt. | Ghi thời gian, độ mới, tính đầy đủ và lịch chốt. |
| Gọi mọi tỷ lệ là “tỷ lệ trung bình” | Dễ dùng trung bình tỷ lệ thay vì tổng tử/tổng mẫu. | Xác nhận công thức và grain; đối soát ở tổng. |
| Thêm bộ lọc nhưng không hiển thị ngữ cảnh | Người xem nhầm doanh số vùng thành tổng công ty. | Hiển thị trạng thái lọc và thao tác reset rõ. |
| Không xét quyền dữ liệu sớm | Giai đoạn cuối mới phát hiện người dùng không xem được hoặc lộ chi tiết. | Định nghĩa và kiểm tra RLS cùng brief. |
| Hứa cập nhật theo phút khi nguồn theo ngày | Dashboard luôn “cũ” so với yêu cầu vận hành. | Chọn chức năng theo dữ liệu khả thi và SLA đã xác nhận. |
| Lấy lượt mở trang làm thước đo giá trị duy nhất | Tối ưu mức truy cập thay vì quyết định đúng. | Theo dõi hoàn thành nhiệm vụ, thời gian xử lý, số liệu đúng và hành động. |

## 18. Bài thực hành: xác định đúng dashboard cần xây

Sử dụng **bộ dữ liệu giả định ở mục 8**, với tháng 11/2026 đã chốt đủ kỳ. Doanh nghiệp nhận ba đề nghị:

- **Đề nghị A – Giám đốc kinh doanh:** “Trong cuộc họp tháng, tôi cần biết tình hình đạt kế hoạch và vùng nào cần giải trình”.
- **Đề nghị B – Quản lý vùng Trung:** “Mỗi sáng thứ Hai, tôi cần biết kênh nào làm hụt kế hoạch tuần trước để giao người phụ trách”. Dữ liệu hiện tại mới có bảng **tổng tháng theo vùng**, chưa có doanh số/kế hoạch theo tuần và kênh.
- **Đề nghị C – Trưởng ca giao hàng:** “Trong ca, tôi cần danh sách đơn có nguy cơ trễ trong hai giờ tới”. Nguồn hiện tại mới có số giao đúng hẹn **tổng tháng**, chưa có thời hạn và trạng thái hiện thời từng đơn.

**Yêu cầu:**

1. Phân loại A, B, C theo **mục đích, primary user, nhịp sử dụng** và quyết định cần hỗ trợ. Có nên đặt cả ba trên một trang không?
2. Với số liệu sẵn có, tính tỷ lệ đạt kế hoạch tiền bán và tỷ lệ giao đúng hẹn **toàn doanh nghiệp**; xác định vùng có **tỷ lệ đạt kế hoạch thấp nhất** và vùng có **tỷ lệ giao đúng hẹn thấp nhất**.
3. Nêu **hai dữ liệu bổ sung bắt buộc** để phục vụ đề nghị B và **hai dữ liệu bổ sung bắt buộc** cho C. Giải thích vì sao không thể hứa đáp ứng ngay chỉ bằng bảng tổng tháng.
4. Viết một **job story** và **ba tiêu chí chấp nhận kiểm tra được** cho đề nghị A.
5. Đề xuất một chỉ số **đo thành công sau phát hành** cho dashboard A và một rủi ro về **quyền hoặc chất lượng dữ liệu** cần kiểm thử.

### Đáp án tự đối chiếu

**1. Nhóm sử dụng:**

| Đề nghị | Mục đích | Primary user và nhịp | Quyết định |
|---|---|---|---|
| **A** | Chiến lược/quản trị kết quả tháng. | Giám đốc kinh doanh, hàng tháng. | Vùng nào cần giải trình và hỗ trợ. |
| **B** | Chiến thuật quản lý kế hoạch. | Quản lý vùng Trung, mỗi tuần. | Kênh nào cần điều tra, giao việc cho ai. |
| **C** | Vận hành theo ca. | Trưởng ca giao hàng, nhiều lần trong ngày. | Đơn nào cần can thiệp trước hạn. |

Không nên ép cả ba vào cùng trang vì **quyết định, thời hạn, độ hạt dữ liệu và quyền khác nhau**. Có thể thống nhất từ điển KPI, nhưng cần các góc nhìn/sản phẩm phù hợp.

**2. Đáp án số:**

- Tỷ lệ đạt kế hoạch toàn doanh nghiệp: `3.000 / 3.100 ≈ 96,77%`; chênh lệch **−100 triệu VND**.
- Tỷ lệ giao đúng hẹn toàn doanh nghiệp: `1.060 / 1.200 ≈ 88,33%`; thấp hơn ngưỡng 90% khoảng **1,67 điểm phần trăm**.
- **Trung** đạt kế hoạch thấp nhất: `800 / 900 ≈ 88,89%`.
- **Trung** cũng có tỷ lệ giao đúng hẹn thấp nhất: `250 / 300 ≈ 83,33%`. Điều này **không chứng minh** giao trễ là nguyên nhân doanh số thấp; hai tập KPI còn có phạm vi thời gian/đơn khác nhau.

**3. Dữ liệu thiếu:**

- **B:** cần **doanh số đủ điều kiện theo tuần và kênh** và **kế hoạch đúng tuần/kênh**; thêm ánh xạ kênh và người phụ trách nếu muốn giao việc. Bảng tổng tháng không thể suy ra kênh nào hụt.
- **C:** cần **thời hạn hứa giao từng đơn** và **trạng thái/thời điểm cập nhật gần hiện tại của từng đơn**; thêm kho/tuyến/đơn vị chịu trách nhiệm để thực sự điều phối. Tỷ lệ tổng tháng không xác định được đơn nào sẽ quá hạn trong hai giờ tới.

**4. Job story minh họa:** “Khi chuẩn bị cuộc họp tháng, tôi là giám đốc kinh doanh muốn xem tiền bán thực tế so với kế hoạch theo vùng, để xác định vùng cần giải trình và ưu tiên hỗ trợ”.

Ba tiêu chí chấp nhận có thể kiểm chứng:

1. Trong dữ liệu kiểm thử, thẻ toàn doanh nghiệp hiển thị **3.000 triệu VND** thực tế, **3.100 triệu VND** kế hoạch, **96,77%** đạt và chênh **−100 triệu VND**, với đơn vị/kỳ rõ.
2. Phân rã theo vùng hiển thị **Trung 88,89%** là vùng có tỷ lệ đạt thấp nhất; người dùng đọc được giá trị mà không cần phân biệt màu.
3. Khi chọn vùng Trung rồi đặt lại bộ lọc, lần lượt thấy **800 triệu / 900 triệu VND** rồi trở về **3.000 / 3.100 triệu VND**; phạm vi lọc được hiển thị và kết quả khớp số đã đối soát.

**5. Đo thành công:** tỷ lệ người dùng chủ chốt xác định đúng vùng cần giải trình trong một nhiệm vụ thử, hoặc thời gian chuẩn bị phần tổng hợp tháng trước/sau khi dùng dashboard theo phương pháp đo nhất quán. **Rủi ro cần kiểm thử:** dữ liệu chưa chốt kỳ bị trình bày như số hoàn tất; hoặc người chỉ có quyền một vùng lại nhìn thấy chi tiết vùng khác sau drill/export.

## 19. Checklist trước khi duyệt yêu cầu dashboard

- [ ] Mục đích viết thành **quyết định/hành động**, không chỉ là tên chủ đề hoặc danh sách biểu đồ.
- [ ] Có **người dùng chính** được xác định, người dùng phụ và người phê duyệt KPI.
- [ ] Đã ghi **vai trò, quyền quyết định, nhịp sử dụng, thiết bị và nhu cầu tiếp cận** của các persona quan trọng.
- [ ] Mỗi câu hỏi chính ánh xạ tới KPI, mức chi tiết, bộ lọc và đường hành động.
- [ ] Công thức KPI, đơn vị, kỳ, mẫu số/tử số, dữ liệu nguồn và owner đã được xác nhận.
- [ ] Độ mới, tình trạng chốt kỳ và tính đầy đủ dữ liệu phù hợp thời điểm ra quyết định.
- [ ] Đã kiểm tra **khả thi** của những yêu cầu chi tiết hoặc theo thời gian thực; hạn chế được ghi rõ.
- [ ] Phạm vi quyền xem, RLS, drill và xuất dữ liệu được đưa vào yêu cầu ngay từ đầu.
- [ ] Có dashboard brief, ưu tiên MVP và danh sách **không làm trong phiên bản hiện tại**.
- [ ] Phác thảo bố cục đi theo **trạng thái → khoanh vùng → điều tra → hành động** khi phù hợp.
- [ ] Có nhiệm vụ người dùng cùng đáp án/tiêu chí chấp nhận để kiểm thử trước phát hành.
- [ ] Có kế hoạch **đối soát KPI**, theo dõi hiệu quả sử dụng và quy trình thay đổi sau phát hành.

**Kết luận:** Xác định mục đích và nhóm người dùng là bước biến “chúng ta có nhiều dữ liệu” thành “người đúng có thể đưa ra quyết định đúng vào thời điểm cần thiết”. Một dashboard BI hiệu quả bắt đầu bằng **người dùng, quyết định, câu hỏi và hành động**, rồi mới đến **KPI, mô hình dữ liệu, độ mới, quyền truy cập và cách trình bày**. Khi những yếu tố này được làm rõ và kiểm chứng, Excel, Power BI, Tableau hoặc Looker mới thực sự trở thành công cụ hỗ trợ kinh doanh, thay vì chỉ là nơi hiển thị các biểu đồ.
