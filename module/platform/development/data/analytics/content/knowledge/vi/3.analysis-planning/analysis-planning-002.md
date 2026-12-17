# Lập analysis plan với dữ liệu, phương pháp, đầu ra và thời hạn

Trong **DATA_ANALYTICS**, việc chuyển một câu hỏi kinh doanh thành câu trả lời có căn cứ đòi hỏi nhiều hơn việc mở Python hoặc R và chạy một phép kiểm định. Trước khi phân tích, nhóm cần thống nhất **câu hỏi nào sẽ được giải quyết, dữ liệu nào đủ dùng, phương pháp nào phù hợp, sản phẩm bàn giao là gì và khi nào phải có kết quả**. Tài liệu thống nhất những điều đó gọi là **analysis plan — kế hoạch phân tích**.

Trong chương **Kế hoạch phân tích**, bài này hướng dẫn xây dựng một kế hoạch có thể thực thi, kiểm tra và điều chỉnh. Ví dụ xuyên suốt là tình huống **giả định** của một nền tảng kết nối khách thuê với nơi cho thuê. Mọi tên bảng, sự kiện, vai trò, thời hạn và số liệu dùng trong ví dụ chỉ nhằm minh họa; khi áp dụng thực tế phải thay bằng thông tin đã được xác nhận.

## 1. Analysis plan là gì và dùng để làm gì?

**Analysis plan** là bản cam kết làm việc giữa người yêu cầu và người thực hiện phân tích. Nó mô tả đường đi từ **quyết định kinh doanh** đến **bằng chứng và sản phẩm bàn giao**, đồng thời ghi rõ phạm vi, giả định, ràng buộc và cách xử lý khi dữ liệu không đáp ứng kỳ vọng.

Một kế hoạch tốt giúp trả lời trước khi bắt đầu:

1. **Mục tiêu:** Người ra quyết định cần chọn hành động nào? Phát hiện nào làm thay đổi lựa chọn đó?
2. **Dữ liệu:** Nguồn ở đâu, ai được phép truy cập, các trường nào cần thiết, dữ liệu có đủ độ tin cậy và độ mới không?
3. **Phương pháp:** Phân tích mô tả, phân khúc, kiểm định, mô hình, thử nghiệm hay dự báo; tại sao phương pháp ấy giải đáp được câu hỏi?
4. **Đầu ra:** Bảng số liệu, biểu đồ, notebook Python/R, báo cáo, khuyến nghị, tài liệu định nghĩa chỉ số… phải đáp ứng tiêu chí nghiệm thu nào?
5. **Thời hạn:** Bao giờ phải có từng kết quả trung gian và kết luận cuối cùng; việc nào phụ thuộc vào việc nào?
6. **Trách nhiệm và rủi ro:** Ai sở hữu dữ liệu, ai kiểm tra kết quả, ai ra quyết định và khi điều kiện thay đổi sẽ xử lý thế nào?

Không nên nhầm analysis plan với **báo cáo kết quả**. Kế hoạch được viết **trước** khi biết kết quả cuối cùng; nó có thể nêu giả thuyết, nhưng không được ghi một kết luận mong muốn như thể đã được dữ liệu chứng minh. Báo cáo là đầu ra sau khi thực hiện kế hoạch và kiểm tra bằng chứng.

## 2. Bắt đầu từ quyết định, không bắt đầu từ bảng dữ liệu

Giả sử người phụ trách sản phẩm nêu: **“Tỷ lệ khách mới tạo yêu cầu liên hệ đang giảm; hãy xem nguyên nhân và đề xuất cách cải thiện.”** Đây là khởi đầu tốt cho trao đổi nhưng chưa phải đề bài phân tích đủ rõ. Từ “khách mới”, “tạo yêu cầu” và “giảm” đều cần định nghĩa, còn từ “nguyên nhân” đặt ra yêu cầu bằng chứng mạnh hơn so với mô tả xu hướng.

Hãy hỏi những câu sau trong buổi xác định phạm vi:

| Điều cần làm rõ | Câu hỏi làm việc | Ví dụ chốt trong kế hoạch |
| --- | --- | --- |
| **Quyết định** | Kết quả dùng để quyết định điều gì? | Ưu tiên cải thiện onboarding hay xem lại chất lượng các kênh thu hút khách mới. |
| **Đối tượng** | “Khách mới” là người nào? | Người dùng tạo tài khoản lần đầu, không phải lượt truy cập hay tài khoản kích hoạt lại. |
| **Chỉ số** | Hành động thành công đo ra sao? | Có ít nhất một yêu cầu liên hệ hợp lệ trong 7 ngày kể từ đăng ký. |
| **So sánh** | So với giai đoạn và nhóm nào? | Hai nhóm đăng ký thuộc hai khoảng 4 tuần liên tiếp, có đủ 7 ngày theo dõi. |
| **Phạm vi** | Kênh, thiết bị, khu vực và phiên bản nào? | Các nguồn có tracking đáng tin cậy; phân tách theo kênh và nền tảng nếu đủ mẫu. |
| **Mức kết luận** | Cần biết *điều gì đang diễn ra* hay *điều gì gây ra*? | Giai đoạn đầu: mô tả, định lượng chênh lệch và nêu giả thuyết; đánh giá nhân quả cần thiết kế bổ sung. |
| **Thời điểm quyết định** | Khi nào người phụ trách cần kết quả? | Cuối ngày làm việc thứ 10 sau khi được cấp quyền và duyệt phạm vi. |

Sau buổi trao đổi, viết một **analysis brief** ngắn:

> **Câu hỏi phân tích:** Tỷ lệ người dùng đăng ký mới có ít nhất một yêu cầu liên hệ hợp lệ trong 7 ngày đã thay đổi thế nào giữa hai cohort đăng ký bốn tuần liên tiếp? Sự thay đổi tập trung ở kênh, thiết bị hoặc phiên bản nào?  
> **Quyết định hỗ trợ:** Xác định nhóm cần kiểm tra sâu hơn và chọn ưu tiên điều tra sản phẩm hoặc chất lượng thu hút người dùng.  
> **Giới hạn:** Phân tích quan sát; chưa được phép nói thay đổi sản phẩm hoặc kênh là nguyên nhân nếu chưa có thiết kế nhân quả thích hợp.  
> **Thời hạn:** 10 ngày làm việc từ lúc đầu vào và quyền truy cập được xác nhận.

Brief cần được người yêu cầu **đồng ý bằng văn bản hoặc qua hệ thống quản lý công việc**. Nếu người yêu cầu thực sự cần chứng minh một thay đổi giao diện *gây ra* mức giảm, phải xem liệu có lịch sử A/B test hoặc thiết kế nhân quả khả thi, rồi cập nhật phạm vi trước khi hứa giao kết luận.

## 3. Chốt định nghĩa KPI và ranh giới phân tích

Một kế hoạch chưa định nghĩa rõ chỉ số rất dễ tạo ra kết quả không thống nhất giữa dashboard, SQL và notebook.

Trong ví dụ, định nghĩa chỉ số chính như sau:

\[
\text{Activation}_{7d} =
\frac{\text{Số người dùng mới có ít nhất một yêu cầu liên hệ hợp lệ trong 7 ngày}}{\text{Tổng số người dùng đăng ký mới đủ 7 ngày theo dõi}}\times 100\%.
\]

**Các điều kiện đi kèm KPI:**

- **Đơn vị phân tích:** một `user_id` duy nhất, không phải số lần mở ứng dụng hay số yêu cầu.
- **Điểm bắt đầu:** thời điểm hoàn tất đăng ký lần đầu `registered_at_utc`.
- **Sự kiện đích:** `contact_request_submitted` được xác nhận là một yêu cầu liên hệ hợp lệ; tên sự kiện chỉ là minh họa và phải đối chiếu định nghĩa sản phẩm thực tế.
- **Cửa sổ:** kể từ thời điểm đăng ký, tính cả thời điểm bắt đầu và **không tính thời điểm đúng 7 × 24 giờ sau đó**, tức khoảng `[registered_at, registered_at + 7 ngày)`.
- **Cohort:** nhóm người dùng theo thời điểm đăng ký, không theo thời điểm gửi yêu cầu; hai khoảng bốn tuần liền nhau không chồng lấn.
- **Mốc chốt dữ liệu:** chỉ đưa người dùng vào mẫu số khi dữ liệu đã bao phủ trọn cửa sổ 7 ngày và xử lý xong độ trễ ghi nhận. Người đăng ký gần thời điểm trích xuất chưa đủ điều kiện quan sát phải tạm loại khỏi phân tích cohort đã hoàn tất.
- **Loại trừ:** tài khoản thử nghiệm, bot và bản ghi không hợp lệ theo tiêu chí được chốt trước; không được loại người dùng chỉ vì họ chưa gửi yêu cầu.
- **Múi giờ:** lưu và so sánh timestamp theo UTC; nếu báo cáo theo lịch ngày của thị trường thì ghi rõ múi giờ quy đổi.

Ngoài KPI chính, nên có **chỉ số bổ trợ** để hiểu đường đi: tỷ lệ hoàn thành hồ sơ, tỷ lệ xem tin, tỷ lệ bắt đầu gửi yêu cầu, tỷ lệ lỗi gửi yêu cầu và số yêu cầu trung bình trên mỗi người. Mỗi chỉ số phụ cần định nghĩa riêng, tránh dùng chúng thay chỉ số chính sau khi đã nhìn thấy kết quả.

**Phạm vi ngoài kế hoạch** cũng phải rõ. Trong ví dụ 10 ngày, không bao gồm xây dựng hệ thống tracking mới, triển khai A/B test mới, phân tích doanh thu dài hạn hay dự báo tăng trưởng nhiều quý. Những việc này có thể trở thành giai đoạn tiếp theo nếu kết quả hiện tại cho thấy cần thiết.

## 4. Lập kế hoạch dữ liệu: nguồn, hạt dữ liệu và khả năng sử dụng

Một danh sách tên bảng chưa đủ. Mỗi nguồn cần có: mục đích, đơn vị mỗi dòng (**grain**), trường và khóa cần dùng, khoảng thời gian, độ trễ, người sở hữu và điểm cần kiểm tra.

### 4.1. Bảng kiểm kê nguồn dữ liệu

| Nguồn minh họa | Grain, khóa và trường cần thiết | Mục đích | Rủi ro/điều cần xác nhận |
| --- | --- | --- | --- |
| `users` | 1 dòng / người dùng sau xử lý trùng; `user_id`, `registered_at_utc`, `is_test` | Xác định cohort, mẫu số, cửa sổ 7 ngày | Tài khoản tạo lại, nhập dữ liệu cũ, dấu thời gian thay đổi. |
| `product_events` | 1 dòng / sự kiện; `event_id`, `user_id`, `event_at_utc`, `event_name`, `app_version`, `platform` | Xác định yêu cầu liên hệ và các bước hành trình | Event mất/ghi đôi, khác phiên bản, mất `user_id`, event thất bại bị ghi như thành công. |
| `acquisition_attribution` | Có thể nhiều dòng / người dùng; `user_id`, `channel`, `attributed_at` | Phân tích phân khúc theo kênh thu hút | Khác quy tắc gán kênh; nối trực tiếp sẽ nhân bản người dùng. |
| `request_transactions` | 1 dòng / yêu cầu; `request_id`, `user_id`, `created_at`, `status` | Đối soát event với yêu cầu thực tế | Yêu cầu bị hủy hoặc trạng thái cập nhật muộn. |

Tên bảng và trường trên là **giả định**, không xác nhận có sẵn trong hệ thống nào. Người phân tích phải kiểm tra schema, dictionary và truy cập thật trước khi ấn định câu truy vấn.

Với mỗi nguồn, ghi lại ba loại thời gian: **thời điểm sự kiện**, **thời điểm nạp vào kho** và **mốc dữ liệu được coi là đã hoàn tất**. Ví dụ, nếu trạng thái yêu cầu chỉ cập nhật đầy đủ sau một ngày, mốc chốt dữ liệu cho KPI cần lùi phù hợp; nếu không, cohort mới có thể trông kém hơn chỉ vì dữ liệu đến trễ.

### 4.2. Kế hoạch nối bảng và kiểm soát mẫu số

Sơ đồ luồng có thể mô tả ngắn gọn:

```mermaid
flowchart LR
    A[Người dùng và ngày đăng ký] --> B[Lọc cohort đủ 7 ngày]
    C[Sự kiện và giao dịch yêu cầu] --> D[Kiểm tra sự kiện hợp lệ]
    B --> E[Ghép theo user_id]
    D --> E
    E --> F[Đánh dấu chuyển đổi một lần mỗi người]
    F --> G[Tính KPI và phân khúc]
    G --> H[Kiểm tra và báo cáo]
```

Chú ý những lỗi phổ biến:

- Nếu một người có năm sự kiện yêu cầu, nối `users` với `product_events` tạo năm hàng. **Không** dùng số hàng sau nối làm mẫu số. Phải trở về **một hàng/người dùng** trước khi tính KPI.
- Một người có nhiều dòng attribution có thể bị đếm nhiều lần; cần thống nhất quy tắc chọn kênh (chẳng hạn nguồn được gán tại thời điểm đăng ký) trước khi nối.
- Nếu `event_at_utc` trước thời điểm đăng ký, hoặc thiếu khóa, phải kiểm tra bản ghi và quy tắc xử lý; không tự xem đó là chuyển đổi trong cửa sổ.
- Nếu event tracking và bảng giao dịch không khớp, cần đối soát tỷ lệ sai lệch theo ngày, nền tảng và phiên bản, ghi nhận kết quả trong log chất lượng dữ liệu.

### 4.3. Tiêu chí dữ liệu sẵn sàng (data readiness)

Trước khi phân tích thống kê, thiết lập một **cổng kiểm tra đầu vào**:

| Kiểm tra | Cách xác minh | Phản ứng nếu không đạt |
| --- | --- | --- |
| Có quyền truy cập hợp lệ | Người phụ trách dữ liệu phê duyệt đúng phạm vi trường cần thiết | Dừng truy cập; xin quyền hoặc thống nhất nguồn thay thế. |
| Khóa định danh và grain đúng | Kiểm tra `user_id` duy nhất trong tập đăng ký; phát hiện khóa rỗng/trùng và kết quả số hàng sau nối | Sửa logic nguồn/nối; không dùng mẫu số bị nhân bản. |
| Độ phủ và thời điểm đầy đủ | So sánh số lượng bản ghi theo ngày/kênh/phiên bản, độ trễ nạp và ngày có dữ liệu | Lùi mốc chốt hoặc loại cohort chưa quan sát đủ; ghi rõ phạm vi. |
| Định nghĩa sự kiện ổn định | Đối chiếu log event với giao dịch và các thay đổi tracking | Phân kỳ theo thời điểm thay đổi định nghĩa hoặc thu hẹp phạm vi. |
| Tỷ lệ thiếu và ngoại lệ được đánh giá | Báo tỷ lệ thiếu `user_id`, channel, timestamp; đối chiếu nhóm thiếu với nhóm còn lại | Nêu rủi ro thiên lệch, đánh giá độ nhạy hoặc chặn suy luận thiếu căn cứ. |
| Bảo vệ dữ liệu | Trích xuất tối thiểu, kiểm soát quyền, xử lý đầu ra có nhóm quá nhỏ | Chỉ xuất tập tổng hợp phù hợp và hạn chế thông tin định danh. |

Ngưỡng chấp nhận cụ thể — ví dụ tỷ lệ event lệch so với giao dịch tối đa bao nhiêu — phải được **thỏa thuận trước với người sở hữu dữ liệu** dựa vào mục tiêu sử dụng. Không nên áp một ngưỡng phần trăm tùy ý rồi mặc định mọi nguồn đều đáng tin. Kết quả kiểm tra có thể là **PASS**, **PASS kèm giới hạn** hoặc **BLOCKED**; một phân tích bị chặn dữ liệu vẫn cần được thông báo trước hạn, không tự động chuyển thành kết luận chắc chắn.

## 5. Chọn phương pháp theo câu hỏi và mức bằng chứng cần có

Không có một kỹ thuật phù hợp cho mọi câu hỏi. Ghi rõ **câu hỏi nhỏ → phép phân tích → dữ liệu cần → cách kiểm tra → đầu ra** trong analysis plan.

| Câu hỏi phụ | Phương pháp dự kiến | Bằng chứng và đầu ra | Giới hạn cần nêu |
| --- | --- | --- | --- |
| KPI 7 ngày có thực sự giảm? | Tạo cohort, thống kê tử/mẫu số và xu hướng; ước lượng chênh lệch, khoảng tin cậy phù hợp | Bảng KPI mỗi cohort và biểu đồ xu hướng | Cần cohort đủ 7 ngày, định nghĩa thống nhất và đơn vị quan sát phù hợp. |
| Giảm tập trung ở đâu? | Phân khúc theo kênh, nền tảng, phiên bản; so sánh tỷ trọng và tỷ lệ trong nhóm | Bảng phân rã đóng góp; biểu đồ từng phân khúc | Cơ cấu kênh có thể làm thay đổi tỷ lệ gộp; nhóm nhỏ có bất định lớn. |
| Điểm nào trong hành trình thay đổi? | Phân tích funnel có định nghĩa từng bước và điều kiện thứ tự; kiểm tra lỗi thao tác | Funnel đăng ký → xem tin → bắt đầu yêu cầu → gửi thành công | Tracking không đồng đều có thể tạo điểm rơi giả. |
| Chênh lệch có còn sau khi xét các biến đo được? | Nếu phù hợp, mô hình hồi quy logistic hoặc chuẩn hóa theo cơ cấu đã định trước; kiểm tra độ nhạy | Ước lượng đã điều chỉnh kèm giả định và bất định | Liên hệ đã điều chỉnh **không tự chứng minh nhân quả**. |
| Thay đổi sản phẩm có *gây ra* giảm KPI? | Kiểm tra xem có thử nghiệm ngẫu nhiên hợp lệ; nếu không, thiết kế nghiên cứu nhân quả riêng | Đề xuất A/B test hoặc kế hoạch đánh giá tác động tiếp theo | Cần thiết kế, quyền hạn và thời gian riêng; không khẳng định nhân quả từ trước–sau đơn thuần. |

Đối với kiểm định, kế hoạch cần nói rõ **chỉ số chính**, nhóm và thời kỳ so sánh, giả thuyết, ngưỡng sai số hoặc khoảng tin cậy, giả định độc lập và cách xử lý nhiều phép thử nếu phân tích nhiều phân khúc. Đừng chỉ chọn phép kiểm sau khi xem kết quả mong muốn. Nếu mẫu quá nhỏ hoặc các giả định không phù hợp, có thể chuyển sang thống kê mô tả cùng khoảng bất định và ghi lý do.

Đối với **dự báo**, dù không nằm trong ví dụ chính, analysis plan cần bổ sung chân trời dự báo, thời điểm dự báo, biến sẵn có tại thời điểm đó, phân tách train/validation/test theo thời gian, thước đo sai số (MAE, RMSE hoặc chỉ số tương ứng bài toán), mô hình so sánh đơn giản và hình thức báo cáo khoảng dự báo. Đối với **A/B test**, cần thêm đơn vị ngẫu nhiên hóa, chỉ số chính và chỉ số bảo vệ, thời lượng, cỡ mẫu/hiệu ứng tối thiểu cần phát hiện, quy tắc dừng và kiểm tra triển khai. Các nhánh này phải có thời gian dự án tương ứng; không tự nhét toàn bộ vào kế hoạch 10 ngày của ví dụ.

## 6. Dùng Python hoặc R để hiện thực hóa kế hoạch một cách tái tạo được

Kế hoạch phải ghi cách thực thi và kiểm tra, không chỉ gọi tên công cụ. Một cấu trúc hợp lý gồm **trích xuất phiên bản dữ liệu → kiểm tra chất lượng → tạo tập người dùng/cohort → tính KPI → phân tích phân khúc và bất định → xuất bảng và biểu đồ → peer review**. SQL thường phục vụ trích xuất và tổng hợp trên kho; Python/pandas hoặc R/dplyr phù hợp cho biến đổi, khám phá, phân tích thống kê và tạo báo cáo. Công cụ có thể thay đổi nhưng định nghĩa chỉ số phải được giữ nguyên.

Đoạn Python **minh họa độc lập** dưới đây làm rõ hai chi tiết dễ sai: (1) chỉ đưa vào mẫu số người đã có đủ 7 ngày, (2) một người gửi nhiều yêu cầu vẫn chỉ tính một lần. Dữ liệu hoàn toàn giả lập; `as_of` là mốc mà dữ liệu được giả định đã hoàn tất, không phải thời điểm máy tính đang chạy.

```python
import pandas as pd

users = pd.DataFrame([
    ("u1", "2026-10-01T00:00:00Z", "organic"),
    ("u2", "2026-10-01T00:00:00Z", "paid"),
    ("u3", "2026-10-05T00:00:00Z", "organic"),
    ("u4", "2026-10-05T00:00:00Z", "paid"),
    ("u5", "2026-10-15T00:00:00Z", "organic"),
], columns=["user_id", "registered_at", "channel"])

requests = pd.DataFrame([
    ("u1", "2026-10-02T00:00:00Z"),
    ("u1", "2026-10-04T00:00:00Z"),  # Nhiều yêu cầu, chỉ tính một người.
    ("u2", "2026-10-10T00:00:00Z"),  # Ngoài cửa sổ 7 ngày.
    ("u3", "2026-10-06T00:00:00Z"),
    ("u5", "2026-10-16T00:00:00Z"),  # Người này chưa đủ ngày theo dõi.
], columns=["user_id", "requested_at"])

users["registered_at"] = pd.to_datetime(users["registered_at"], utc=True)
requests["requested_at"] = pd.to_datetime(requests["requested_at"], utc=True)
as_of = pd.Timestamp("2026-10-20T00:00:00Z")
window = pd.Timedelta(days=7)

assert users["user_id"].is_unique, "Phải xử lý trùng user_id trước"
eligible = users.loc[users["registered_at"] + window <= as_of].copy()
joined = eligible[["user_id", "registered_at"]].merge(
    requests, on="user_id", how="left", validate="one_to_many"
)
in_window = (
    joined["requested_at"].ge(joined["registered_at"])
    & joined["requested_at"].lt(joined["registered_at"] + window)
)
converted_ids = joined.loc[in_window, "user_id"].unique()
eligible["activated_7d"] = eligible["user_id"].isin(converted_ids)

eligible_users = len(eligible)
activated_users = int(eligible["activated_7d"].sum())
rate = activated_users / eligible_users if eligible_users else float("nan")
print({"eligible_users": eligible_users, "activated_users": activated_users},
      f"rate={rate:.1%}")
# {'eligible_users': 4, 'activated_users': 2} rate=50.0%
```

Ví dụ 4 người đủ điều kiện là quá nhỏ để khái quát về quần thể; mục đích của code là **kiểm tra định nghĩa và logic tính toán**, không phải kiểm định giả thuyết. Trong dự án thật, cần thêm kiểm tra phân phối theo cohort, trùng lặp `event_id`, độ lệch thời gian, sai số phân khúc và đối soát kết quả SQL với Python/R. Lưu phiên bản code, snapshot hoặc mốc trích xuất, phiên bản thư viện, hạt dữ liệu và định nghĩa KPI để người khác chạy lại được.

## 7. Thiết kế đầu ra trước khi viết phân tích

Một lời hứa “sẽ có dashboard” không đủ để nghiệm thu. Mỗi deliverable cần mô tả **nội dung, định dạng, người sử dụng và tiêu chí hoàn thành**.

| Đầu ra | Nội dung tối thiểu | Người nhận / tiêu chí nghiệm thu |
| --- | --- | --- |
| **Analysis brief đã chốt** | Câu hỏi, quyết định, KPI, cohort, giới hạn, người duyệt, thời hạn | Product owner xác nhận đúng quyết định cần hỗ trợ và định nghĩa chỉ số. |
| **Data inventory & quality log** | Nguồn, trường, grain, quyền, độ mới, số liệu kiểm tra thiếu/trùng/đối soát, giới hạn còn tồn tại | Data owner xác nhận nguồn được dùng phù hợp; mọi vấn đề ảnh hưởng kết luận được ghi rõ. |
| **Tập dữ liệu phân tích đã kiểm tra** | Mỗi người dùng một dòng, cohort, kênh, chỉ báo chuyển đổi 7 ngày, dấu mốc xuất dữ liệu | Analyst và người review đối chiếu tử số/mẫu số với quy tắc đã chốt. |
| **Notebook/SQL có thể chạy lại** | Các bước biến đổi, kiểm tra, tính KPI, phương pháp, tham số và chú giải | Người review có thể đọc logic, tái tạo các bảng kết quả trên cùng snapshot. |
| **Báo cáo kết quả** | KPI tổng, bảng phân khúc, đồ thị, quy mô chênh lệch, bất định và giới hạn | Người ra quyết định phân biệt được phát hiện, giả thuyết và điều chưa chứng minh. |
| **Decision memo / buổi bàn giao** | 2–3 lựa chọn hành động, bằng chứng hỗ trợ, rủi ro, đề xuất bước tiếp theo và người sở hữu | Có kết luận rõ ràng, câu hỏi mở, hành động và mốc kiểm tra tiếp theo. |

Ví dụ, biểu đồ tỷ lệ theo kênh cần hiển thị **tử số và mẫu số** hoặc cho người đọc truy cập bảng chi tiết; riêng một thanh tỷ lệ 80% không nói được kết quả đến từ 5 hay 50.000 người. Nên thống nhất từ đầu định dạng xuất (Markdown/PDF, bảng CSV hay dashboard), ngôn ngữ, mức dữ liệu chi tiết và quyền truy cập để tránh làm lại vào ngày cuối.

## 8. Lên lịch bằng công việc, phụ thuộc và cổng duyệt

**Ngày bắt đầu** là ngày các điều kiện đầu vào được xác nhận, không nhất thiết là ngày nhận một tin nhắn yêu cầu. Lịch dưới đây là ví dụ **10 ngày làm việc (D1–D10)** cho một phân tích mô tả và phân khúc vừa phải, với giả định dữ liệu đã tồn tại và nhóm có đủ nguồn lực.

| Mốc | Việc thực hiện | Người chịu trách nhiệm chính | Điều kiện hoàn tất / bàn giao |
| --- | --- | --- | --- |
| **D1** | Chốt business brief, KPI, cohort, mức kết luận và tiêu chí nghiệm thu | Product owner + analyst | Brief được duyệt, phạm vi và người quyết định rõ ràng. |
| **D2–D3** | Xác nhận quyền, kiểm kê bảng, trích xuất, kiểm tra schema và join | Data owner/engineer + analyst | Có snapshot, mô tả nguồn, danh sách rủi ro ban đầu. |
| **D4** | Kiểm tra độ phủ, độ trễ, trùng lặp, đối soát event–giao dịch; quyết định data readiness | Analyst + data owner | Quyết định PASS/PASS kèm giới hạn/BLOCKED và log vấn đề. |
| **D5–D6** | Tạo cohort, KPI tổng và phân khúc, phân tích xu hướng, rà soát dấu hiệu lệch cơ cấu | Analyst | Bảng và hình chính, định nghĩa mẫu số được kiểm tra. |
| **D7–D8** | Ước lượng chênh lệch, phân tích độ nhạy, xem các giả thuyết và giới hạn | Analyst + reviewer | Kết quả có mức bất định, không vượt khả năng suy luận của dữ liệu. |
| **D9** | Peer review logic, số liệu, phương pháp; phản biện kết luận và dự thảo quyết định | Reviewer + analyst | Những sai lệch quan trọng được sửa hoặc được công khai rõ. |
| **D10** | Trình bày, bàn giao notebook/SQL, báo cáo và memo; chốt bước tiếp theo | Analyst + product owner | Người ra quyết định nhận được lựa chọn và điều kiện hành động. |

**Các phụ thuộc phải được viết thành điều kiện kiểm soát**, không chỉ ghi trong lịch: D4 không thể hoàn tất nếu D2–D3 chưa có dữ liệu đủ quyền và độ phủ; phần suy luận D7–D8 không được phát hành nếu D4 đang `BLOCKED`; bàn giao D10 cần đủ thời gian review D9. Nếu nguồn dữ liệu trễ, cần **báo tác động đến phạm vi hoặc ngày giao ngay khi phát hiện**, không giấu bằng việc bỏ kiểm định chất lượng.

Để theo dõi thực tế, mỗi đầu việc có thể thêm các cột `owner`, `start`, `due`, `dependency`, `status`, `blocker`, `evidence` và `next_action`. Với nhóm nhỏ, một bảng công việc đơn giản thường đủ; với dự án lớn, nên tạo sơ đồ phụ thuộc và dự phòng cho những khâu có nhiều bất định như truy cập dữ liệu, đối soát nguồn và review.

## 9. Ai quyết định, ai thực hiện, ai phê duyệt?

Mỗi công việc nên có **một người chịu trách nhiệm giao kết quả**; nhiều người cùng hỗ trợ vẫn có thể phối hợp. Ví dụ phân vai:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác nhận câu hỏi, mục tiêu, quyết định và tiêu chí nghiệm thu; quyết định đánh đổi phạm vi/thời hạn. |
| **Data analyst** | Viết kế hoạch, tính KPI, triển khai EDA/kiểm định, chuẩn bị bảng và kết luận, cập nhật tiến độ. |
| **Data owner / engineer** | Xác nhận định nghĩa nguồn, truy cập, độ mới, lỗi tracking và hỗ trợ đối soát. |
| **Reviewer** | Kiểm tra độc lập logic cohort, phép nối, phương pháp, số liệu chính và giới hạn suy luận. |
| **Người ra quyết định** | Xem bằng chứng, chấp nhận rủi ro và giao hành động tiếp theo; có thể trùng với product owner. |

Phân quyền cụ thể phụ thuộc tổ chức, nhưng cần tránh hai tình huống: **không ai chịu trách nhiệm quyết định khi data readiness thất bại**, và **người phân tích tự thay đổi câu hỏi để vừa một deadline**. Mọi thay đổi quan trọng về KPI, đối tượng, nguồn, phương pháp hoặc ngày giao nên có lịch sử ai yêu cầu, lý do và thời điểm duyệt.

## 10. Lập sổ rủi ro và phương án thay thế

Kế hoạch đáng tin cậy phải mô tả điều gì có thể khiến kết quả bị chặn hoặc lệch, với **tín hiệu phát hiện, tác động và phản ứng cụ thể**.

| Rủi ro | Dấu hiệu nhận biết | Tác động | Phương án trong kế hoạch |
| --- | --- | --- | --- |
| Event yêu cầu bị thiếu ở phiên bản mới | Số event giảm mạnh nhưng giao dịch không giảm tương ứng | KPI không còn so sánh được giữa các kỳ | Đối soát với nguồn giao dịch, chia phạm vi theo phiên bản hoặc hoãn kết luận nếu chưa khắc phục. |
| Quyền truy cập nguồn đến muộn | D2 chưa lấy được bảng/field cần thiết | Đẩy lùi mốc kiểm tra chất lượng và các bước sau | Báo blocker, chủ sở hữu xử lý quyền; thống nhất lại deadline hoặc giảm phạm vi có phê duyệt. |
| Kênh marketing thay đổi cơ cấu | Tỷ trọng kênh giữa hai cohort khác biệt lớn | Tỷ lệ gộp dễ gây ngộ nhận | Báo cả tỷ lệ trong từng kênh, xem chuẩn hóa theo cơ cấu tham chiếu và nêu giả định. |
| Cohort gần hiện tại chưa đủ 7 ngày | Ngày đăng ký mới có ít ngày theo dõi hơn | Đánh giá thấp chuyển đổi của cohort gần đây | Dùng cohort đóng, lùi mốc phân tích và giải thích dữ liệu bị loại. |
| Mẫu phân khúc nhỏ | Tử số/mẫu số thấp hoặc khoảng bất định rất rộng | Xếp hạng phân khúc thiếu tin cậy | Gộp nhóm phù hợp, nêu giới hạn, tránh quyết định dựa trên biến động nhỏ. |
| Kỳ vọng phải chứng minh “nguyên nhân” | Stakeholder yêu cầu khẳng định một thay đổi làm giảm KPI | Kết luận vượt sức dữ liệu quan sát | Thống nhất mức bằng chứng; đưa đề xuất A/B test hoặc nghiên cứu nhân quả thành giai đoạn riêng. |

**Quy tắc xử lý khi có blocker:** ghi nhận ngay, nêu ai chịu trách nhiệm giải quyết, hạn trả lời và phạm vi ảnh hưởng; gửi phương án thay thế có căn cứ để người sở hữu quyết định. Không tự chuyển dữ liệu không đáng tin thành báo cáo “đạt” vì áp lực tiến độ.

## 11. Mẫu analysis plan có thể sao chép

Dưới đây là mẫu ngắn dành cho dự án nhỏ hoặc buổi kickoff. Các mục trong dấu ngoặc vuông cần được điền bằng thông tin thật và xác nhận trước khi làm.

```markdown
# Analysis plan: [Tên câu hỏi / dự án]

## 1. Quyết định và bối cảnh
- Người yêu cầu / người ra quyết định: [vai trò]
- Quyết định cần hỗ trợ: [hành động có thể chọn]
- Thời điểm cần quyết định: [ngày, giờ và múi giờ]
- Câu hỏi chính: [câu hỏi đo lường được]
- Giả thuyết ban đầu: [giả thuyết; chưa phải kết luận]

## 2. Phạm vi và chỉ số
- Quần thể, cohort, khoảng thời gian: [...]
- Đơn vị phân tích: [người dùng/đơn/phiên/...]
- KPI chính: [công thức, tử, mẫu, định nghĩa thành công]
- Chỉ số phụ / chỉ số bảo vệ: [...]
- Phân khúc định trước: [...]
- Ngoài phạm vi: [...]

## 3. Dữ liệu và điều kiện sẵn sàng
| Nguồn | Grain/khóa/trường | Thời gian/độ trễ | Owner | Kiểm tra |
| --- | --- | --- | --- | --- |
| [...] | [...] | [...] | [...] | [...] |
- Quyền truy cập và bảo mật: [...]
- Quy tắc join, deduplicate, loại trừ: [...]
- Tiêu chí data readiness và phương án nếu không đạt: [...]

## 4. Phương pháp
- Câu hỏi phụ -> phương pháp -> đầu ra: [...]
- Kiểm định / mô hình / giả định (nếu có): [...]
- Cách xử lý thiếu dữ liệu, nhóm nhỏ, nhiều so sánh: [...]
- Giới hạn suy luận, đặc biệt về nhân quả: [...]

## 5. Deliverables và kiểm tra
- Bảng, biểu đồ, notebook/SQL, memo: [...]
- Định dạng, nơi lưu, quyền xem, phiên bản: [...]
- Reviewer, tiêu chí nghiệm thu và cách tái tạo: [...]

## 6. Lịch và trách nhiệm
| Việc | Owner | Bắt đầu | Hạn chót | Phụ thuộc | Bằng chứng hoàn tất |
| --- | --- | --- | --- | --- | --- |
| [...] | [...] | [...] | [...] | [...] | [...] |

## 7. Rủi ro, thay đổi và phê duyệt
- Rủi ro / tín hiệu / phản ứng: [...]
- Người quyết định đổi phạm vi hoặc lùi deadline: [...]
- Ngày cập nhật cuối, phiên bản và người xác nhận: [...]
```

### Rút gọn mà vẫn giữ được quyết định

Trong dự án rất nhỏ, kế hoạch có thể là **một trang** nếu vẫn trả lời đủ: *tại sao phân tích, dùng dữ liệu nào, đo như thế nào, bàn giao gì, hạn nào, ai duyệt và điều gì khiến kết luận không đáng tin*. Với dự án có nhiều nguồn, nhiều nhóm hoặc yêu cầu suy luận nhân quả, nên mở rộng phụ lục kỹ thuật để mô tả logic chi tiết. Độ dài kế hoạch phải theo độ phức tạp và hậu quả của quyết định, không theo số biểu đồ dự kiến tạo.

## 12. Đọc và đánh giá một analysis plan

Trước khi chốt, hãy kiểm tra kế hoạch qua ba góc nhìn:

**Góc nhìn người ra quyết định:** Câu hỏi và KPI có phản ánh lựa chọn thực tế không? Đầu ra có thể làm thay đổi quyết định hay chỉ là “báo cáo cho có”? Thời điểm giao có kịp kỳ ra quyết định?

**Góc nhìn người phân tích:** Có đủ dữ liệu và quyền để thực hiện? Định nghĩa tử/mẫu và grain có kiểm chứng được? Phương pháp có phù hợp với câu hỏi và mức bằng chứng? Kế hoạch có tính đến thời gian làm sạch, chất lượng dữ liệu và phản biện?

**Góc nhìn người review:** Có tái tạo được mỗi con số? Đã ghi giả định, rủi ro thiên lệch và mức bất định? Có trộn lẫn mô tả, dự đoán và nhân quả? Quy tắc thay đổi phạm vi và tiêu chí nghiệm thu có rõ?

Nếu một trong ba góc nhìn không trả lời được, kế hoạch cần sửa trước khi cam kết công việc.

## 13. Bài tập vận dụng

### Bài tập 1 — Viết brief từ yêu cầu mơ hồ

Một quản lý vận hành nói: **“Khách hay hủy yêu cầu; cần phân tích nhanh để giảm hủy.”** Hãy viết một brief tối đa 150 từ, có: quyết định cần hỗ trợ, định nghĩa thử cho tỷ lệ hủy, quần thể, khoảng thời gian, câu hỏi phân khúc, giới hạn nhân quả và một sản phẩm bàn giao. Không giả định rằng mọi yêu cầu bị hủy đều do cùng một nguyên nhân.

### Bài tập 2 — Chọn điều kiện chặn dữ liệu

Bạn đã có bảng người dùng và event, nhưng kiểm tra cho thấy: (a) một người có nhiều event thành công, (b) event trên một phiên bản ứng dụng không được gửi lên trong vài ngày, (c) một số cohort mới chỉ có ba ngày theo dõi. Hãy ghi hành động cho từng vấn đề, nêu vấn đề nào cần chặn báo cáo so sánh và dữ kiện nào phải báo cho người yêu cầu.

### Bài tập 3 — Chỉnh lịch và phạm vi

Người yêu cầu muốn nhận kết luận **trong ba ngày làm việc**, trong khi kế hoạch đầy đủ cần 10 ngày và nguồn giao dịch chưa được cấp quyền. Hãy đề xuất hai phương án được phép thảo luận với người sở hữu quyết định: (1) sản phẩm giới hạn có thể giao sớm với những gì đã được xác minh; (2) phân tích đầy đủ sau khi điều kiện dữ liệu được giải quyết. Với mỗi phương án, ghi rõ **đầu ra, hạn, điều kiện và điều không thể khẳng định**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Bài tập 1:** Chọn một quyết định cụ thể, chẳng hạn “ưu tiên xử lý lỗi hệ thống hay rà soát quy trình xác nhận yêu cầu”. Có thể định nghĩa tỷ lệ hủy = số yêu cầu hợp lệ được hủy trong khoảng quan sát / số yêu cầu hợp lệ đủ thời gian theo dõi; phải chốt liệu đo theo cohort tạo yêu cầu hay theo sự kiện hủy. Phân khúc theo thời điểm, thiết bị hoặc giai đoạn quy trình; chỉ trình bày mối liên hệ nếu dữ liệu không có thiết kế nhân quả.
2. **Bài tập 2:** (a) Chuyển về một hàng/người khi tính activation và đối soát bằng ID yêu cầu; (b) đánh dấu **BLOCKED hoặc thu hẹp phạm vi được duyệt** đối với so sánh liên quan phiên bản bị thiếu, kiểm tra nguồn giao dịch trước khi dùng; (c) loại các cohort chưa đủ cửa sổ khỏi KPI 7 ngày đã hoàn tất. Báo số lượng và phân khúc bị ảnh hưởng để người đọc hiểu giới hạn.
3. **Bài tập 3:** Phương án nhanh có thể chỉ giao inventory, thống kê đã được xác nhận và danh sách giả thuyết, **không** đưa ra kết luận hoàn chỉnh về xu hướng nếu dữ liệu tracking không đáng tin. Phương án đầy đủ giữ các cổng kiểm tra và review, đàm phán lại mốc giao tính từ khi có quyền truy cập. Cả hai phương án đều cần người ra quyết định chấp thuận phạm vi và giới hạn.

</details>

## 14. Ghi nhớ

Một analysis plan có chất lượng nối được **câu hỏi kinh doanh → định nghĩa chỉ số → dữ liệu và quyền truy cập → phương pháp → bằng chứng → đầu ra → lịch và trách nhiệm**. Định nghĩa phải đủ rõ để Python, R và SQL cho cùng kết quả trên cùng dữ liệu. Thời hạn phải chứa thời gian kiểm tra chất lượng, đánh giá giả định và review; đầu ra phải giúp người nhận **quyết định hoặc biết chính xác bước cần kiểm chứng tiếp theo**.

Quan trọng hơn, kế hoạch tốt làm rõ **điều gì sẽ khiến nhóm phải dừng, thu hẹp phạm vi hoặc đổi ngày giao**. Sự minh bạch đó giúp các bên quản lý kỳ vọng và bảo vệ chất lượng quyết định ngay cả khi dữ liệu chưa sẵn sàng.
