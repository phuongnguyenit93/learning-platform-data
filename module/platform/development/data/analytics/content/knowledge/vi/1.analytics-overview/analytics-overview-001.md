# Phân biệt Data Analytics, Business Intelligence, Data Science và báo cáo định kỳ

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mục đích, câu hỏi đặc trưng và sản phẩm đầu ra của **báo cáo định kỳ**, **Business Intelligence (BI)**, **Data Analytics** và **Data Science**.
2. Chọn cách tiếp cận phù hợp khi gặp một yêu cầu kinh doanh, thay vì chọn công cụ hoặc thuật toán trước.
3. Nhận ra điểm giao nhau giữa bốn hoạt động và cách chúng cùng hỗ trợ một quyết định.
4. Phân biệt quan sát một chỉ số thay đổi với việc có đủ bằng chứng về nguyên nhân hoặc tác động của một giải pháp.

## 1. Bốn khái niệm nhìn từ câu hỏi kinh doanh

Trong thực tế, cùng một bảng giao dịch có thể phục vụ cả bốn công việc. Sự khác nhau chủ yếu nằm ở **câu hỏi cần trả lời, quyết định được hỗ trợ, cách kiểm chứng và mức độ vận hành kết quả**. Chúng không phải bốn cấp bậc loại trừ lẫn nhau.

### 1.1. Báo cáo định kỳ (periodic reporting): Điều gì đã xảy ra trong kỳ?

Báo cáo định kỳ là việc **tổng hợp, trình bày và phân phối thông tin theo một lịch cố định**, chẳng hạn mỗi ngày, mỗi tuần hoặc mỗi tháng. Mục tiêu thường là tạo cái nhìn nhất quán về kết quả so với kỳ trước, mục tiêu hoặc ngân sách.

- **Đầu vào:** Dữ liệu đã được xác nhận, quy tắc tính chỉ số và kỳ báo cáo.
- **Đầu ra:** Bản báo cáo tuần/tháng, bảng KPI, email tổng kết hoặc bộ biểu đồ cố định.
- **Câu hỏi điển hình:** "Tuần này có bao nhiêu lượt đặt chỗ thành công?", "Doanh thu tháng này đạt bao nhiêu phần trăm kế hoạch?"
- **Tiêu chí tốt:** Đúng số, đúng định nghĩa, đúng thời điểm, dễ đối chiếu giữa các kỳ.

Ví dụ, mỗi sáng thứ Hai đội vận hành nhận bảng gồm số phiên truy cập, số phiên tạo đơn thành công, tỷ lệ chuyển đổi và mức thay đổi so với tuần trước. Báo cáo giúp phát hiện bất thường nhưng **việc nhìn thấy một biến động chưa tự giải thích nguyên nhân của biến động đó**.

"Báo cáo định kỳ" mô tả **hình thức và nhịp phân phối thông tin**, không phải một ngành kỹ thuật độc lập ngang hàng với phân tích hay khoa học dữ liệu. Báo cáo có thể được xây dựng bằng Excel, SQL, công cụ BI, Python hoặc R.

### 1.2. Business Intelligence (BI): Hoạt động kinh doanh đang diễn biến ra sao, ở đâu?

**Business Intelligence** là tập hợp quy trình, mô hình dữ liệu và công cụ giúp tổ chức **theo dõi, tra cứu và khám phá chỉ số kinh doanh một cách nhất quán**, thường qua dashboard và khả năng lọc hoặc đi sâu theo chiều dữ liệu (drill-down).

- **Đầu vào:** Dữ liệu tích hợp từ các hệ thống, mô hình chỉ số chung, các chiều phân tích như thời gian, khu vực, thiết bị, kênh thu hút.
- **Đầu ra:** Dashboard tự cập nhật, báo cáo tương tác, lớp chỉ số dùng chung, cảnh báo theo ngưỡng.
- **Câu hỏi điển hình:** "Khu vực nào đang giảm tỷ lệ chuyển đổi?", "Xu hướng 8 tuần qua khác nhau giữa ứng dụng và website thế nào?"
- **Tiêu chí tốt:** Người dùng tìm được câu trả lời thường gặp nhanh, các nhóm nhìn cùng một định nghĩa chỉ số, dữ liệu được cập nhật và có thể kiểm tra nguồn gốc.

Ví dụ, quản lý mở dashboard để lọc theo tuần, kênh quảng cáo và loại thiết bị. Họ nhận thấy mức giảm tập trung ở một nhóm phiên nhất định và quyết định yêu cầu điều tra sâu hơn.

BI **không chỉ là vẽ biểu đồ**: chất lượng của BI phụ thuộc nhiều vào việc làm sạch, tích hợp dữ liệu, kiểm soát quyền truy cập và thống nhất cách tính KPI. BI cũng có thể hỗ trợ khám phá dữ liệu và phân tích chẩn đoán; ranh giới với Data Analytics vì thế có phần giao nhau.

### 1.3. Data Analytics: Vì sao chỉ số thay đổi và nên hành động thế nào?

**Data Analytics (phân tích dữ liệu)** chuyển câu hỏi kinh doanh thành **kế hoạch đo lường và kiểm chứng bằng dữ liệu**. Công việc có thể bao gồm khám phá dữ liệu, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm, đánh giá tác động, dự báo và đề xuất hành động. SQL, Python hoặc R thường được sử dụng khi cần phân tích linh hoạt hoặc tái lập được.

- **Đầu vào:** Một quyết định cần hỗ trợ, giả thuyết hoặc vấn đề cụ thể, dữ liệu phù hợp và các giả định có thể kiểm tra.
- **Đầu ra:** Báo cáo điều tra nguyên nhân, phân tích phân khúc, kết quả A/B test, ước lượng tác động, dự báo kèm độ bất định và khuyến nghị có điều kiện.
- **Câu hỏi điển hình:** "Tỷ lệ chuyển đổi giảm vì cơ cấu nguồn truy cập thay đổi hay vì lỗi ở bước thanh toán?", "Thay đổi giao diện có cải thiện kết quả thực sự không?"
- **Tiêu chí tốt:** Câu hỏi được định nghĩa rõ, phương pháp phù hợp, kết luận được bằng chứng hỗ trợ, giới hạn được nêu minh bạch và khuyến nghị có thể kiểm chứng sau khi triển khai.

Điểm quan trọng là **phân tích không đồng nghĩa với tìm một biểu đồ có vẻ giải thích được số liệu**. Người phân tích cần kiểm tra chất lượng dữ liệu, tính hợp lý của mẫu, yếu tố gây nhiễu và mức độ chắc chắn của kết luận. Ví dụ, tỷ lệ chuyển đổi giảm cùng lúc với một thay đổi giao diện **không đủ chứng minh** thay đổi giao diện là nguyên nhân.

### 1.4. Data Science: Có thể dự đoán, tối ưu hoặc hỗ trợ quyết định trên từng trường hợp không?

**Data Science (khoa học dữ liệu)** kết hợp thống kê, lập trình, hiểu biết lĩnh vực và các phương pháp mô hình hóa để rút ra tri thức hoặc xây dựng hệ thống ra quyết định từ dữ liệu. Trong môi trường sản phẩm, kết quả thường gặp là **mô hình dự đoán, xếp hạng, phân loại, tối ưu hóa hoặc hệ thống thử nghiệm và đánh giá mô hình**.

- **Đầu vào:** Bài toán có biến mục tiêu hoặc mục tiêu tối ưu được xác định, dữ liệu huấn luyện/đánh giá, ràng buộc nghiệp vụ và cơ chế sử dụng kết quả.
- **Đầu ra:** Mô hình dự đoán khả năng hủy đơn, hệ thống gợi ý, điểm rủi ro, dự báo nhu cầu, mô phỏng hoặc chính sách tối ưu hóa.
- **Câu hỏi điển hình:** "Đơn nào có nguy cơ bị hủy cao?", "Nên ưu tiên gợi ý danh sách nào cho từng phiên truy cập?"
- **Tiêu chí tốt:** Kết quả hoạt động trên dữ liệu chưa thấy, ổn định theo thời gian, đáp ứng yêu cầu vận hành và tạo cải thiện kinh doanh được đo lường.

Không phải dự án Data Science nào cũng dùng machine learning (ML), cũng không phải Data Analytics không được dự báo hoặc xây mô hình. Hai lĩnh vực cùng sử dụng thống kê, thiết kế thử nghiệm và mã nguồn. Khác biệt hữu ích khi phân công công việc là **phạm vi sản phẩm cần tạo ra**: một phân tích để quyết định một lần hay một mô hình/quy trình cần được đánh giá và sử dụng lặp lại trong vận hành.

## 2. Bảng so sánh nhanh

| Tiêu chí | Báo cáo định kỳ | Business Intelligence | Data Analytics | Data Science |
|---|---|---|---|---|
| **Trọng tâm** | Tổng kết kết quả theo kỳ | Quan sát, tra cứu và giám sát hoạt động | Điều tra câu hỏi, kiểm chứng giả thuyết, khuyến nghị | Mô hình hóa, dự đoán, tối ưu hoặc tự động hỗ trợ quyết định |
| **Câu hỏi đặc trưng** | "Kỳ qua đạt bao nhiêu?" | "KPI thay đổi ở đâu, khi nào, với nhóm nào?" | "Vì sao? Ảnh hưởng bao lớn? Nên thử gì?" | "Trường hợp tiếp theo sẽ ra sao? Chọn hành động nào theo dữ liệu?" |
| **Đầu ra thường gặp** | Bảng KPI, báo cáo tuần/tháng | Dashboard, chỉ số dùng chung, cảnh báo | Phân tích chuyên đề, kết quả thử nghiệm, khuyến nghị | Mô hình, dự báo, hệ thống gợi ý/ra quyết định |
| **Nhịp hoạt động** | Theo lịch cố định | Liên tục hoặc theo tần suất cập nhật dữ liệu | Theo vấn đề, chiến dịch hoặc chu kỳ thí nghiệm | Theo vòng đời phát triển, triển khai và giám sát mô hình |
| **Kỹ thuật thường gặp** | Tổng hợp, so sánh kỳ và mục tiêu | Mô hình dữ liệu, SQL, trực quan, drill-down | EDA, phân khúc, thống kê, A/B test, dự báo | Thống kê, ML, tối ưu hóa, đánh giá ngoài mẫu |
| **Cách xác nhận giá trị** | Chính xác, kịp thời, nhất quán | Dễ sử dụng, tin cậy, hỗ trợ giám sát | Kết luận đúng mức bằng chứng, giúp ra quyết định | Chất lượng mô hình và tác động khi đưa vào sử dụng |

**Không nên phân loại dựa vào tên công cụ.** Power BI có thể xuất báo cáo định kỳ và hỗ trợ phân tích; Python có thể tạo báo cáo KPI; một nhà phân tích dữ liệu có thể xây mô hình dự báo. Hãy hỏi **sản phẩm cuối phục vụ quyết định gì** trước khi gọi tên công việc.

## 3. Tình huống xuyên suốt: Tỷ lệ chuyển đổi trên nền tảng cho thuê giảm

Giả sử một nền tảng cho thuê muốn hiểu hiệu quả luồng đặt chỗ. Nhóm sản phẩm thống nhất:

- **Phiên truy cập (session):** Một phiên có `session_id` duy nhất.
- **Phiên chuyển đổi:** Một phiên có ít nhất một đơn liên kết đã hoàn tất trong vòng **7 ngày kể từ lúc bắt đầu phiên**. Mỗi phiên chỉ được tính một lần, dù có nhiều đơn.
- **Tỷ lệ chuyển đổi phiên:** `Số phiên chuyển đổi / Tổng số phiên đủ điều kiện × 100%`.
- **Kỳ so sánh:** Tháng 10 và tháng 11 năm 2026, tính theo thời điểm bắt đầu phiên; dữ liệu tháng 11 phải được thu thập đủ đến hết ngày 7/12 để có cùng cửa sổ chuyển đổi 7 ngày.

**Dữ liệu sau đây là giả định nhằm minh họa cách suy luận, không phải số liệu thực của một doanh nghiệp.**

| Chỉ số | Tháng 10/2026 | Tháng 11/2026 | Thay đổi |
|---|---:|---:|---:|
| Tổng số phiên | 40.000 | 50.000 | +25% |
| Số phiên chuyển đổi | 2.000 | 2.250 | +12,5% |
| Tỷ lệ chuyển đổi | 5,0% | 4,5% | −0,5 điểm phần trăm |

Hai cách mô tả đều đúng: **số phiên chuyển đổi tăng 12,5%**, trong khi **tỷ lệ chuyển đổi giảm từ 5,0% xuống 4,5%**. Mức giảm tương đối của tỷ lệ là `(4,5% − 5,0%) / 5,0% = −10%`. Đừng nhầm **0,5 điểm phần trăm** với **0,5%**; chúng là hai đại lượng khác nhau.

### 3.1. Nếu yêu cầu là báo cáo định kỳ

Nhóm báo cáo đưa ba KPI trên vào báo cáo tháng, so sánh với tháng trước và mục tiêu đã phê duyệt. Phần ghi chú có thể nêu: "Lượng phiên tăng nhanh hơn lượng phiên chuyển đổi, khiến tỷ lệ chuyển đổi giảm 0,5 điểm phần trăm".

Đây là **mô tả đúng phép tính**, chưa phải lời giải thích tại sao lượng phiên tăng hay tỷ lệ giảm. Báo cáo hoàn thành nhiệm vụ khi số liệu có thể đối soát và được gửi đúng kỳ.

### 3.2. Nếu yêu cầu là BI

Nhóm BI tạo dashboard gồm chuỗi thời gian của phiên, phiên chuyển đổi, tỷ lệ chuyển đổi; bộ lọc theo **thiết bị, kênh thu hút, khu vực, nhóm người dùng mới/cũ**; và khả năng đi sâu từ tháng xuống tuần hoặc ngày. Dashboard dùng cùng định nghĩa "phiên chuyển đổi trong 7 ngày" ở mọi biểu đồ.

Quản lý có thể thấy mức giảm xuất hiện chủ yếu ở thiết bị di động hoặc tại một kênh mới. Đây là **đầu mối điều tra** hữu ích, nhưng nếu chỉ nhìn dashboard thì vẫn chưa đủ kết luận nguyên nhân.

### 3.3. Nếu yêu cầu là Data Analytics

Nhà phân tích chuyển câu hỏi chung thành các giả thuyết có thể kiểm tra:

1. **Thay đổi cơ cấu lưu lượng:** Tỷ trọng phiên từ kênh hoặc thiết bị có tỷ lệ chuyển đổi thấp tăng, khiến tỷ lệ chung giảm dù hiệu quả trong từng nhóm không đổi.
2. **Thay đổi hiệu quả trong nhóm:** Một hoặc nhiều nhóm người dùng thực sự chuyển đổi kém hơn do lỗi, thay đổi trải nghiệm, mức giá hoặc tình trạng còn chỗ.
3. **Sai lệch đo lường:** Thay đổi trong tracking, dữ liệu đơn đến muộn, định nghĩa "hoàn tất" hoặc phiên bị đếm trùng làm chỉ số bị lệch.

Kế hoạch phân tích nên bắt đầu bằng **kiểm tra tính đầy đủ và nhất quán của dữ liệu**. Tiếp đó, tính tỷ lệ theo các phân khúc với cùng mẫu số, so sánh cơ cấu lưu lượng giữa hai kỳ, kiểm tra log lỗi và các mốc thay đổi sản phẩm. Có thể phân rã mức thay đổi chung thành phần do **tỷ trọng các nhóm** và phần do **tỷ lệ trong từng nhóm**; cần kiểm tra cỡ mẫu và độ bất định trước khi diễn giải các khác biệt nhỏ.

Nếu giả thuyết liên quan đến một tính năng hoặc luồng mới, ưu tiên thiết kế thử nghiệm A/B khi khả thi: xác định trước chỉ số chính, đối tượng được phân nhóm ngẫu nhiên, thời gian theo dõi, chỉ số bảo vệ (guardrail) và quy tắc ra quyết định. Nếu chỉ có dữ liệu quan sát, cần xem xét các yếu tố gây nhiễu như mùa vụ, chương trình khuyến mãi, chất lượng nguồn truy cập và thay đổi nguồn cung. **Tương quan thời gian không tự chứng minh quan hệ nhân quả.**

Đầu ra phù hợp có thể là: "Sau khi chuẩn hóa cơ cấu thiết bị và kênh, phần lớn mức giảm nằm ở nhóm X; log cho thấy tỷ lệ lỗi bước xác nhận tăng. Đề xuất xác minh lỗi, khắc phục có kiểm soát và theo dõi tỷ lệ chuyển đổi cùng tỷ lệ lỗi trong hai tuần". Chỉ viết kết luận như vậy **nếu dữ liệu thực sự ủng hộ từng vế**; trong ví dụ hiện tại, đó vẫn là giả thuyết cần kiểm chứng.

### 3.4. Nếu yêu cầu là Data Science

Giả sử doanh nghiệp có một vấn đề lặp lại: cần nhận diện sớm các phiên có nguy cơ **bỏ dở quy trình đặt chỗ** để đưa hỗ trợ phù hợp. Một dự án Data Science có thể:

1. Xác định biến mục tiêu: phiên có chuyển đổi trong 7 ngày hay không; chỉ dùng đặc trưng đã biết **tại thời điểm cần dự đoán**.
2. Tạo dữ liệu huấn luyện và đánh giá theo thời gian, tránh dùng thông tin tương lai hoặc kết quả hoàn tất đơn làm đầu vào (rò rỉ dữ liệu).
3. So sánh mô hình với cách đơn giản như quy tắc theo kênh/thiết bị; đánh giá khả năng phân biệt, hiệu chỉnh xác suất và sai lệch giữa các phân khúc.
4. Xác định cách sử dụng điểm dự đoán, chi phí can thiệp, giới hạn bảo mật dữ liệu, rồi thử nghiệm xem chính sách can thiệp có thực sự cải thiện chuyển đổi hay không.
5. Nếu triển khai, giám sát chất lượng dữ liệu, độ trễ, độ ổn định của dự đoán và kết quả kinh doanh; cập nhật mô hình khi cần.

**Dự đoán ai có nguy cơ bỏ dở không có nghĩa là biết can thiệp nào khiến họ hoàn tất đơn.** Tác động của tin nhắn hỗ trợ hoặc ưu đãi cần được đánh giá riêng, chẳng hạn bằng thử nghiệm ngẫu nhiên. Nếu mô hình không vượt cách làm đơn giản hoặc không tạo giá trị đo được, không nhất thiết phải triển khai ML.

### 3.5. Một đoạn SQL có thể phục vụ cả báo cáo, BI và phân tích

Giả sử có bảng `sessions(session_id, started_at)` và `bookings(booking_id, session_id, status, completed_at)`. Câu lệnh PostgreSQL sau tính **cùng một định nghĩa KPI ở cấp phiên** trước khi tổng hợp theo tháng:

```sql
WITH phien AS (
    SELECT
        DATE_TRUNC('month', s.started_at)::date AS thang,
        s.session_id,
        MAX(
            CASE
                WHEN b.status = 'completed'
                 AND b.completed_at >= s.started_at
                 AND b.completed_at < s.started_at + INTERVAL '7 days'
                THEN 1 ELSE 0
            END
        ) AS da_chuyen_doi
    FROM sessions AS s
    LEFT JOIN bookings AS b
        ON b.session_id = s.session_id
    WHERE s.started_at >= DATE '2026-10-01'
      AND s.started_at < DATE '2026-12-01'
    GROUP BY 1, 2
)
SELECT
    thang,
    COUNT(*) AS so_phien,
    SUM(da_chuyen_doi) AS so_phien_chuyen_doi,
    ROUND(
        100.0 * SUM(da_chuyen_doi) / NULLIF(COUNT(*), 0),
        2
    ) AS ty_le_chuyen_doi_pct
FROM phien
GROUP BY thang
ORDER BY thang;
```

Ở đây, `MAX` bảo đảm mỗi phiên chỉ nhận giá trị 0 hoặc 1, kể cả khi nối với nhiều đơn. `NULLIF` tránh chia cho 0. Trong thực tế còn phải xác nhận múi giờ của `started_at`, ý nghĩa nghiệp vụ của trạng thái `completed`, cách gắn đơn với phiên, dữ liệu phiên không hợp lệ và việc dữ liệu đã đủ **7 ngày theo dõi**. Nếu một lượt đặt chỗ được tính là chuyển đổi ngay khi tạo đơn, hãy **đổi định nghĩa và mã tính chỉ số đồng bộ**, không trộn lẫn hai cách tính.

Câu lệnh này là **nền tảng đo lường**, tự nó không phải một phân tích nguyên nhân. Báo cáo có thể dùng kết quả để gửi tháng; BI dùng chỉ số làm dashboard; Data Analytics tiếp tục phân khúc, đặt giả thuyết và kiểm định; Data Science có thể sử dụng dữ liệu ở mức phiên làm một phần quy trình phát triển mô hình.

## 4. Chúng phối hợp với nhau ra sao?

```mermaid
flowchart TD
    A["Dữ liệu sự kiện, đơn hàng, vận hành"] --> B["Kiểm tra chất lượng và thống nhất định nghĩa KPI"]
    B --> C["Báo cáo định kỳ: kết quả mỗi kỳ"]
    B --> D["BI: dashboard và theo dõi"]
    B --> E["Data Analytics: giả thuyết, kiểm chứng, khuyến nghị"]
    B --> F["Data Science: dự đoán, tối ưu, mô hình"]
    C --> G["Quyết định và hành động"]
    D --> G
    E --> G
    F --> G
    G --> H["Đo tác động và giám sát"]
    H --> B
```

Sơ đồ minh họa **sự phối hợp, không phải thứ tự bắt buộc**. Một thay đổi nhỏ có thể chỉ cần báo cáo và BI; một câu hỏi chưa rõ nguyên nhân có thể cần Data Analytics; một quyết định lặp lại ở quy mô lớn có thể cần Data Science. Kết quả phân tích cũng có thể dẫn đến một chỉ số mới trong BI, còn mô hình Data Science cần được giám sát bằng báo cáo và dashboard.

Một luồng làm việc hợp lý với ví dụ chuyển đổi là:

1. **Báo cáo** xác nhận tỷ lệ giảm 0,5 điểm phần trăm.
2. **BI** cho thấy mức giảm xuất hiện ở những phân khúc và thời điểm nào.
3. **Data Analytics** xác định giả thuyết, kiểm tra bằng chứng và đánh giá thử nghiệm hoặc phương án xử lý.
4. **Data Science**, nếu có nhu cầu dự đoán theo từng phiên ở quy mô lớn, xây dựng và đánh giá một mô hình phù hợp.
5. **BI/báo cáo** tiếp tục đo kết quả sau hành động; phân tích lại nếu kết quả khác kỳ vọng.

## 5. Chọn phương pháp từ nhu cầu quyết định

| Yêu cầu của bên kinh doanh | Điểm bắt đầu phù hợp | Lý do |
|---|---|---|
| "Cứ thứ Hai gửi tỷ lệ hoàn tất đơn theo tuần" | **Báo cáo định kỳ** | Chỉ số và lịch gửi đã rõ; cần sự ổn định, đối soát. |
| "Tôi muốn tự lọc tỷ lệ hoàn tất theo kênh và khu vực bất cứ lúc nào" | **BI** | Cần tra cứu tương tác và một nguồn chỉ số dùng chung. |
| "Tháng này chuyển đổi giảm; nguyên nhân nào có khả năng nhất?" | **Data Analytics** | Cần kiểm tra phân khúc, giả thuyết và bằng chứng. |
| "Thay đổi trang thanh toán có làm tăng số phiên chuyển đổi không?" | **Data Analytics / thử nghiệm** | Cần ước lượng tác động, ưu tiên phân nhóm ngẫu nhiên khi có thể. |
| "Mỗi phiên nên hiển thị gợi ý nào để tăng xác suất đặt chỗ?" | **Data Science**, có thử nghiệm đo hiệu quả | Có quyết định cá nhân hóa lặp lại, cần mô hình hoặc phương pháp tối ưu. |
| "Dự báo lượng đơn để bố trí đội hỗ trợ tháng tới" | **Data Analytics hoặc Data Science** | Chọn theo độ phức tạp, mức tự động hóa và yêu cầu vận hành; không mặc định cần ML. |

Trước khi bắt đầu một yêu cầu mới, nên xác nhận năm câu hỏi:

1. **Ai sẽ quyết định điều gì?** Nếu không có quyết định hoặc mục đích sử dụng cụ thể, rất khó đánh giá giá trị đầu ra.
2. **Câu hỏi là mô tả, giám sát, giải thích, đánh giá tác động hay dự đoán?** Một câu hỏi có thể cần nhiều bước.
3. **Chỉ số và đơn vị quan sát được định nghĩa ra sao?** Ví dụ: số đơn, số người dùng hay số phiên là các mẫu số khác nhau.
4. **Bằng chứng nào đủ để hành động?** Xu hướng trên dashboard, kiểm định thống kê, A/B test và đánh giá mô hình trả lời những câu hỏi khác nhau.
5. **Kết quả cần một lần hay dùng lặp lại?** Quyết định này ảnh hưởng đến mức tự động hóa, tài liệu hóa, bảo trì và giám sát.

## 6. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| "Có dashboard tức là đã phân tích nguyên nhân" | Dashboard giúp phát hiện mẫu hình và đặt câu hỏi; khẳng định nguyên nhân cần kiểm chứng thêm. |
| "Data Analytics chỉ làm số liệu quá khứ" | Phân tích dữ liệu còn bao gồm dự báo, kiểm định, thử nghiệm và hỗ trợ lựa chọn hành động. |
| "Data Science luôn tốt hơn BI vì dùng thuật toán phức tạp" | Giá trị phụ thuộc bài toán. Một dashboard đáng tin có thể giải quyết nhu cầu tốt hơn mô hình phức tạp. |
| "Dùng Python là Data Science, dùng Excel là reporting" | Công cụ không xác định bản chất công việc; mục tiêu, phương pháp và sản phẩm đầu ra mới quyết định. |
| "Tỷ lệ tăng/giảm chứng minh một thay đổi sản phẩm có tác động" | Có thể có thay đổi cơ cấu người dùng, mùa vụ, tracking hoặc yếu tố khác; cần thiết kế đánh giá phù hợp. |
| "Dự đoán chính xác tức là can thiệp sẽ hiệu quả" | Khả năng dự đoán khác với hiệu quả nhân quả của hành động; phải đo tác động can thiệp. |
| "Báo cáo và BI là hai hệ thống hoàn toàn riêng" | BI thường tạo và phân phối báo cáo; báo cáo định kỳ là một cách tiêu thụ thông tin có thể nằm trong hệ thống BI. |

Ngoài ra, cần tránh **so sánh chỉ số chưa thống nhất định nghĩa**: đơn tạo thành công khác đơn hoàn tất; người dùng khác phiên; tỷ lệ trong từng nhóm khác tỷ lệ gộp; chênh lệch phần trăm khác chênh lệch điểm phần trăm. Những lỗi này có thể khiến cả báo cáo, BI, phân tích và mô hình cùng đưa ra thông điệp sai.

## 7. Tự kiểm tra

**Câu 1.** Mỗi sáng phòng kinh doanh muốn nhận một bảng cố định gồm số đơn thành công hôm qua và mức tăng giảm so với hôm trước. Nhu cầu chính là gì?

**Câu 2.** Quản lý muốn chọn bất kỳ khoảng ngày, thành phố và kênh tiếp thị để xem xu hướng chuyển đổi mà không phải yêu cầu người khác viết báo cáo mới. Nhu cầu chính là gì?

**Câu 3.** Sau khi BI chỉ ra tỷ lệ chuyển đổi giảm ở người dùng di động, nhóm sản phẩm muốn biết bản cập nhật giao diện có gây ra thay đổi đó không. Cần thêm bước nào?

**Câu 4.** Một công ty muốn tự động dự đoán rủi ro hủy của từng đơn và dùng điểm đó trong quy trình chăm sóc. Tại sao cần đánh giá cả mô hình lẫn tác động của quy trình?

**Câu 5.** Tỷ lệ chuyển đổi giảm từ 5,0% xuống 4,5%. Chênh lệch là bao nhiêu điểm phần trăm và mức thay đổi tương đối là bao nhiêu?

<details>
<summary>Đáp án gợi ý và giải thích</summary>

1. **Báo cáo định kỳ:** Cần số liệu cố định, đúng định nghĩa và phát hành theo lịch.
2. **BI:** Cần dashboard tương tác, lọc theo các chiều và cập nhật dữ liệu nhất quán.
3. **Data Analytics với thiết kế đánh giá tác động:** Kiểm tra đo lường và yếu tố gây nhiễu; nếu có thể, dùng thử nghiệm A/B để kiểm tra tác động của giao diện. Việc giảm trùng thời gian với phát hành chưa đủ để kết luận nguyên nhân.
4. **Data Science:** Mô hình cần dự đoán tốt trên dữ liệu mới, nhưng quy trình chăm sóc cũng phải chứng minh đem lại lợi ích thực tế. Điểm rủi ro có thể chính xác mà can thiệp vẫn không hiệu quả hoặc tốn chi phí hơn lợi ích.
5. **Giảm 0,5 điểm phần trăm** và **giảm tương đối 10%** so với mức ban đầu: `(4,5 − 5,0) / 5,0 = −0,10`.

</details>

## Ghi nhớ

**Báo cáo định kỳ** bảo đảm tổ chức nhận kết quả nhất quán theo lịch; **BI** giúp quan sát và tra cứu hoạt động; **Data Analytics** biến vấn đề kinh doanh thành giả thuyết, bằng chứng và khuyến nghị; **Data Science** mở rộng việc mô hình hóa, dự đoán và tối ưu, đặc biệt khi kết quả phải được dùng lặp lại. Các nhóm có thể chia sẻ dữ liệu, công cụ và phương pháp. Bắt đầu từ **quyết định cần hỗ trợ**, rồi chọn sản phẩm và mức bằng chứng tương ứng.
