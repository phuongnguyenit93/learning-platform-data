# Dữ liệu tổng hợp và mất thông tin

> **Chương:** Pseudonymization và anonymization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dữ liệu tổng hợp nhân tạo** (*synthetic data*), **số liệu tổng hợp theo nhóm** (*aggregated data*), **giả danh hóa** (*pseudonymization*) và **ẩn danh hóa** (*anonymization*).
2. Giải thích vì sao giảm độ chi tiết có thể tăng bảo vệ riêng tư nhưng làm mất khả năng trả lời một số câu hỏi phân tích.
3. Nhận diện rủi ro tái nhận dạng qua nhóm nhỏ, truy vấn chênh lệch, liên kết dữ liệu và mô hình sinh dữ liệu ghi nhớ bản ghi gốc.
4. Chọn phép biến đổi phù hợp với mục đích sử dụng và đánh giá **cả giá trị sử dụng lẫn rủi ro tiết lộ** trước khi chia sẻ dữ liệu.
5. Đưa ra quyết định về giới hạn truy cập, minh bạch, lưu giữ, xóa và đánh giá tác động quyền riêng tư trong một quy trình Privacy by Design.

## 2. “Dữ liệu tổng hợp” đang nói đến loại nào?

Trong tiếng Việt, “dữ liệu tổng hợp” có thể được dùng cho **hai khái niệm khác nhau**. Phải làm rõ nghĩa này ngay từ đầu để không đánh giá sai rủi ro:

- **Dữ liệu tổng hợp nhân tạo (*synthetic data*):** các bản ghi được tạo mới bằng quy tắc, mô phỏng hoặc mô hình học từ dữ liệu thật. Chúng có thể mang cấu trúc và phân phối giống dữ liệu gốc, nhưng không nên được hiểu là bản ghi của những người thật.
- **Số liệu tổng hợp theo nhóm (*aggregated data*):** kết quả tính toán trên nhiều bản ghi thật, chẳng hạn số đơn hàng mỗi tuần, mức chi tiêu trung bình theo nhóm tuổi hoặc số bệnh nhân theo quận. Đầu ra thường là các chỉ số cho từng nhóm, thay vì các dòng dữ liệu của từng người.

Hai kỹ thuật này đều có thể hỗ trợ giảm lộ thông tin, nhưng **không mặc nhiên tạo ra dữ liệu đã ẩn danh**. Dữ liệu giả danh hóa, ẩn danh hóa và tổng hợp khác nhau ở cơ chế và mức rủi ro còn lại.

| Khái niệm | Cách tạo | Giá trị sử dụng điển hình | Rủi ro còn lại |
|---|---|---|---|
| **Giả danh hóa** (*pseudonymization*) | Thay tên/ID trực tiếp bằng mã, tách bảng ánh xạ hoặc khóa | Theo dõi cùng một cá nhân qua nhiều thời điểm khi có quyền phù hợp | Có thể khôi phục danh tính bằng bảng ánh xạ, thông tin phụ hoặc liên kết dữ liệu |
| **Tổng hợp theo nhóm** (*aggregation*) | Tính tổng, đếm, trung bình, phân vị... theo nhóm | Dashboard, báo cáo xu hướng và thống kê vận hành | Nhóm ít người, truy vấn chênh lệch hoặc nhiều bảng công bố có thể tiết lộ cá nhân |
| **Tổng hợp nhân tạo** (*synthetic data*) | Sinh bản ghi mới theo ràng buộc hoặc mô hình học từ dữ liệu | Kiểm thử, trình diễn, mô phỏng, thử nghiệm mô hình | Mô hình có thể ghi nhớ, lặp lại hoặc để lộ thuộc tính của dữ liệu huấn luyện |
| **Ẩn danh hóa** (*anonymization*) | Áp dụng các biện pháp khiến việc xác định lại cá nhân trở nên không khả thi một cách hợp lý trong bối cảnh sử dụng | Phân tích hoặc chia sẻ dữ liệu với rủi ro nhận dạng đã được kiểm soát | Rủi ro thay đổi theo dữ liệu bổ trợ, công nghệ, người nhận và thời gian; phải đánh giá lại |

**Điểm then chốt:** “Đã xóa tên” chỉ là một thao tác. “Đã sinh dữ liệu giả” cũng chỉ mô tả nguồn gốc bản ghi. Để kết luận mức độ bảo vệ, phải xem **kẻ có thể tiếp cận dữ liệu biết gì, có thể kết hợp nguồn nào và có thể suy ra điều gì**. Việc một bộ dữ liệu được xem là ẩn danh về mặt pháp lý còn phụ thuộc vào pháp luật và bối cảnh áp dụng.

## 3. Mất thông tin là gì và vì sao xảy ra?

Gọi `D` là tập dữ liệu gốc và `T(D)` là kết quả biến đổi. **Mất thông tin** xảy ra khi từ `T(D)` không còn suy ra được một số đặc điểm mà `D` có thể trả lời. Phần thông tin mất đi phụ thuộc vào **câu hỏi cần giải quyết**, không chỉ vào dung lượng tệp hay số cột bị xóa.

Các dạng thường gặp:

- **Khái quát hóa (*generalization*):** tuổi 27 thành nhóm 20–29; vị trí GPS thành quận; thời gian chính xác thành ngày. Mất độ chính xác chi tiết.
- **Loại bỏ hoặc che ô (*suppression*):** bỏ một cột, xóa bản ghi hiếm hoặc ẩn ô nhóm nhỏ. Mất khả năng tra cứu phần bị che.
- **Gộp nhóm (*aggregation*):** giữ số lượng, trung bình hay tổng thay cho từng bản ghi. Mất phân phối nội bộ, trình tự, tương quan ở cấp cá nhân hoặc khả năng truy vết.
- **Xáo trộn hoặc thêm nhiễu (*perturbation*):** thay đổi giá trị có kiểm soát. Có thể giảm độ chính xác thống kê và tác động không đều lên nhóm nhỏ.
- **Sinh dữ liệu nhân tạo:** giữ một số quy luật thống kê nhưng có thể mất ngoại lệ, quan hệ hiếm hoặc tương quan nhiều chiều; ngược lại, mô hình sinh quá sát dữ liệu gốc có thể làm tăng rủi ro riêng tư.

Không phải mọi mức mất thông tin đều gây hại. Nếu mục tiêu chỉ là ước lượng **tổng số đơn hàng theo tháng**, việc bỏ tên khách hàng và thời gian đến từng giây có thể gần như không làm giảm giá trị sử dụng. Nhưng nếu mục tiêu là phát hiện giao dịch bất thường theo giây, phép biến đổi đó có thể khiến kết quả vô dụng.

### 3.1. Ví dụ: giữ trung bình nhưng mất đặc điểm cá nhân

Dữ liệu minh họa hoàn toàn giả định:

| Mã người | Tuổi | Khu vực | Chi tiêu/tháng (triệu đồng) |
|---|---:|---|---:|
| P01 | 23 | A | 9 |
| P02 | 27 | A | 11 |
| P03 | 28 | A | 13 |
| P04 | 41 | B | 20 |
| P05 | 43 | B | 22 |
| P06 | 45 | B | 24 |

Sau khi gộp theo nhóm tuổi và khu vực:

| Nhóm tuổi | Khu vực | Số người | Chi tiêu trung bình (triệu đồng) |
|---|---|---:|---:|
| 20–29 | A | 3 | 11 |
| 40–49 | B | 3 | 22 |

Bảng gộp **giữ chính xác** số lượng và trung bình của từng nhóm. Tuy nhiên, nó không cho biết ai chi 9 hay 13 triệu, một người có tăng chi tiêu theo thời gian không, hoặc những yếu tố nào cùng xuất hiện ở cấp cá nhân. Nếu thay mọi giá trị trong nhóm A bằng 11, độ phân tán thực tế 9–11–13 cũng biến mất.

Đây là **mất thông tin có chủ đích**: phù hợp nếu chỉ cần báo cáo trung bình; không đủ cho phân tích hành vi từng cá nhân. Tuy nhiên, nhóm chỉ có ba người vẫn quá nhỏ để coi là an toàn trong nhiều bối cảnh.

### 3.2. Không thể đảo ngược phép gộp không đồng nghĩa với không thể suy ra cá nhân

Giả sử có đúng **hai** người trong một nhóm, mức chi tiêu trung bình là **17 triệu**. Nếu người xem đã biết một người chi **13 triệu**, họ suy ra người còn lại chi **21 triệu**:

`(13 + x) / 2 = 17 ⇒ x = 21.`

Tương tự, nếu một báo cáo công bố tổng cho tất cả người và một báo cáo khác công bố tổng của chính nhóm đó **trừ một người**, phép trừ hai kết quả có thể tiết lộ giá trị của người bị loại. Đây là **tấn công truy vấn chênh lệch (*differencing attack*)**. Nó có thể xảy ra ngay cả khi mỗi bảng riêng lẻ có vẻ đã được gộp đủ rộng.

Vì thế, cần đánh giá **tập hợp các kết quả được công bố**, quyền truy vấn, dữ liệu công khai sẵn có và cách các nhóm giao nhau; không chỉ xem một bảng ở thời điểm xuất dữ liệu.

## 4. Các đánh đổi giữa riêng tư và giá trị sử dụng

Mục tiêu của thiết kế riêng tư không phải làm mất nhiều thông tin nhất. Mục tiêu là **giữ đủ thông tin cần cho mục đích hợp lệ, đồng thời giảm rủi ro nhận dạng hoặc tiết lộ thuộc tính xuống mức chấp nhận được**.

| Phép biến đổi | Thông tin thường giữ được | Thông tin thường mất hoặc biến dạng | Câu hỏi cần kiểm tra |
|---|---|---|---|
| Tuổi chính xác → khoảng tuổi | Xu hướng theo thế hệ/nhóm tuổi | Chênh lệch giữa các tuổi trong cùng khoảng | Quyết định có cần chính xác theo từng tuổi không? |
| Vị trí cụ thể → khu vực rộng | Phân bố theo vùng | Phân tích ở cấp tuyến phố, tọa độ | Khu vực đó còn bao nhiêu người? |
| Hàng giao dịch → tổng theo tháng | Tổng doanh thu và mùa vụ theo tháng | Chuỗi sự kiện, đột biến trong ngày, liên kết từng người | Có cần phát hiện bất thường ngắn hạn không? |
| Loại bỏ nhóm hiếm | Xu hướng nhóm phổ biến | Ngoại lệ, sự kiện hiếm, dữ liệu về nhóm thiểu số | Việc che có gây thiên lệch hoặc bỏ sót rủi ro không? |
| Sinh dữ liệu nhân tạo | Lược đồ, quy luật đã học, một số tương quan | Quan hệ hiếm, bản ghi đặc biệt, thống kê chính xác | Mô hình sinh có ghi nhớ dữ liệu huấn luyện không? |
| Thống kê có nhiễu được thiết kế cho differential privacy | Ước lượng tổng thể có sai số đo được | Một phần độ chính xác; đặc biệt rõ ở nhóm nhỏ | Ngân sách riêng tư và độ sai lệch có phù hợp không? |

Một phép biến đổi có thể mang lại **giá trị sử dụng cao ở báo cáo tổng thể** nhưng **giá trị thấp cho điều tra trường hợp hiếm**. Do đó, không thể gán một nhãn chung “mất 10% thông tin” mà không nêu mục tiêu và cách đo.

### 4.1. Đánh đổi trên một đường biên, không phải một ngưỡng cố định

Có thể hình dung nhiều cấu hình biến đổi: nhóm tuổi 5 năm/10 năm/20 năm; thống kê theo ngày/tuần/tháng; mức nhiễu thấp/cao. Với mỗi cấu hình, đo:

- **Utility:** độ đúng của các thống kê hoặc tác vụ cần thực hiện.
- **Privacy risk:** khả năng một đối tượng có kiến thức phụ suy ra danh tính, thuộc tính hoặc việc một người có nằm trong dữ liệu gốc hay không.

Một cấu hình đáng chọn khi tăng độ chi tiết không còn mang lại lợi ích đủ lớn so với rủi ro phát sinh. Điểm đánh đổi phụ thuộc vào mục đích, người nhận và tính nhạy cảm của dữ liệu; không có một cấu hình tốt nhất cho mọi tình huống.

## 5. Dữ liệu tổng hợp nhân tạo: cơ chế, lợi ích và giới hạn

Dữ liệu tổng hợp nhân tạo có thể được tạo bằng nhiều cách:

1. **Theo quy tắc hoặc kịch bản:** tạo khách hàng/đơn hàng giả với giá trị và quan hệ được thiết kế trước. Rất thích hợp cho demo, unit test và kiểm tra dữ liệu đầu vào; có thể không phản ánh phân phối ngoài thực tế.
2. **Theo mô hình thống kê:** lấy mẫu từ phân phối ước lượng của dữ liệu thật. Có thể giữ xu hướng biên nhưng dễ làm mất tương quan phức tạp.
3. **Theo mô hình học máy:** học quan hệ nhiều chiều rồi sinh các bản ghi mới. Có thể giữ nhiều đặc điểm phục vụ huấn luyện/kiểm thử, nhưng cần đặc biệt kiểm tra hiện tượng ghi nhớ và lộ thông tin.

Ví dụ, một bảng dữ liệu nhân tạo phục vụ thử nghiệm ứng dụng thương mại có thể có các cột `customer_id`, `age_bucket`, `region`, `order_value`; bản ghi được sinh để thể hiện các mức chi tiêu và tần suất đơn hàng hợp lý. Việc có các cột giống hệ thống thật **không bắt buộc** phải sử dụng dữ liệu cá nhân thật: nếu chỉ kiểm tra giao diện và ràng buộc nghiệp vụ, tạo dữ liệu theo quy tắc thường đủ.

### 5.1. Vì sao dữ liệu nhân tạo vẫn có thể tiết lộ thông tin thật?

Một mô hình được huấn luyện trên ít bản ghi, đặc biệt có giá trị hiếm, có thể **nhớ gần như nguyên vẹn** một dòng dữ liệu thật. Những hình thức rủi ro điển hình gồm:

- **Memorization/replication:** bản ghi sinh ra trùng hoặc cực kỳ giống bản ghi huấn luyện; dữ liệu văn bản còn có thể lặp lại email, số điện thoại, chuỗi tự do.
- **Membership inference:** từ mô hình hoặc đầu ra, kẻ tấn công suy đoán một người có góp mặt trong tập huấn luyện hay không.
- **Attribute inference:** biết một số thuộc tính công khai rồi suy ra một thuộc tính nhạy cảm.
- **Linkage:** kết hợp bản ghi nhân tạo hoặc thống kê với nguồn bên ngoài để làm nổi bật trường hợp hiếm.

Giữ khoảng cách với từng bản ghi huấn luyện là một tín hiệu kiểm tra hữu ích, nhưng **không đủ để chứng minh an toàn**: khoảng cách lớn vẫn có thể đi kèm rò rỉ thuộc tính hoặc khả năng suy ra thành viên. Ngược lại, những bản ghi hợp lệ có thể tự nhiên giống nhau mà không chứa dữ liệu riêng của ai.

### 5.2. Differential privacy hỗ trợ như thế nào?

**Differential privacy (DP)** là một bảo đảm toán học cho **cơ chế ngẫu nhiên**: đầu ra của cơ chế không thay đổi quá nhiều khi thêm hoặc bỏ đóng góp của một cá nhân, theo định nghĩa và tham số đã chọn. DP có thể được áp dụng khi công bố thống kê hoặc khi huấn luyện bộ sinh dữ liệu nhân tạo.

Cần phân biệt rõ:

- **Thêm nhiễu tùy ý không tự động là DP.** Cần cơ chế, giới hạn đóng góp/độ nhạy, tham số riêng tư và cách hạch toán phù hợp.
- Các tham số `ε` (epsilon) và, với một số cơ chế, `δ` (delta) mô tả bảo đảm riêng tư của thiết kế. Không tồn tại một giá trị `ε` duy nhất phù hợp với mọi trường hợp.
- Việc huấn luyện, truy vấn hoặc công bố nhiều lần có thể **tiêu hao ngân sách riêng tư cộng dồn**; không nên đánh giá riêng từng lần xuất dữ liệu.
- DP giúp định lượng giới hạn ảnh hưởng của một cá nhân lên đầu ra, nhưng **không bảo đảm dữ liệu có đủ chất lượng**, cũng không tự động quyết định bộ dữ liệu có phải dữ liệu ẩn danh theo pháp luật hay không.

Chọn DP cho thống kê hoặc bộ sinh là một quyết định kiến trúc cần đi kèm **đo sai số, đánh giá nguy cơ và quản lý lần công bố**.

## 6. Đo mất thông tin và rủi ro tiết lộ

Không thể kết luận “dữ liệu an toàn và hữu ích” chỉ bằng nhìn vài dòng mẫu. Nên có hai bộ kiểm tra độc lập nhưng được đánh giá chung.

### 6.1. Đo giá trị sử dụng (*utility*)

| Nhóm kiểm tra | Gợi ý chỉ số | Cách đọc kết quả |
|---|---|---|
| Thống kê nền | Sai số đếm, tổng, trung bình, trung vị, các phân vị | Có trả lời đúng báo cáo nghiệp vụ đã định không? |
| Phân phối | Chênh lệch tỷ lệ giữa các nhóm, sai khác phân phối | Có bỏ mất đuôi phân phối hoặc nhóm hiếm không? |
| Quan hệ nhiều chiều | Ma trận tương quan, bảng chéo, xu hướng theo thời gian | Các quan hệ quan trọng có bị tạo giả hoặc xóa đi không? |
| Hiệu quả tác vụ | Chỉ số của mô hình/thuật toán trên tập đánh giá thật được bảo vệ | Dữ liệu sau biến đổi có dùng được cho tác vụ không? |
| Công bằng và độ bao phủ | Sai số phân theo nhóm, mức hiện diện của nhóm thiểu số | Nhóm nào mất nhiều giá trị sử dụng hơn nhóm khác? |

Nếu dùng dữ liệu nhân tạo để huấn luyện mô hình, có thể thử **Train on Synthetic, Test on Real (TSTR)**: huấn luyện trên dữ liệu nhân tạo, đánh giá trên một tập dữ liệu thật giữ riêng và được bảo vệ. Tập đánh giá không được để rò rỉ vào quá trình huấn luyện bộ sinh. TSTR chỉ đo chất lượng mô hình cho tác vụ đó; không chứng minh riêng tư.

Với số liệu công bố theo nhóm, có thể đo sai số tuyệt đối của trung bình: `|giá trị công bố − giá trị gốc|`. Nếu dùng sai số phần trăm, phải xử lý riêng trường hợp mẫu số bằng 0 hoặc quá nhỏ.

### 6.2. Đo nguy cơ riêng tư (*privacy*)

Đặt mình vào góc nhìn của **người nhận dữ liệu** hoặc người có khả năng truy vấn, với cả nguồn thông tin họ có thể tìm từ bên ngoài:

- **Nhóm nhỏ và tính duy nhất:** người có bộ thuộc tính gần như duy nhất; ô thống kê có rất ít người.
- **Liên kết/tái nhận dạng:** thử ghép trường dữ liệu còn lại với nguồn bổ trợ hợp lý.
- **Chênh lệch giữa các kết quả:** liệu nhiều bộ lọc, phiên bản báo cáo hoặc tổng theo vùng có cho phép suy ra cá nhân?
- **Dữ liệu nhân tạo:** tìm bản ghi trùng/lân cận, thử membership inference và attribute inference theo mô hình đe dọa cụ thể.
- **Rủi ro theo vòng đời:** bản xuất tạm, log, tệp cache, bản sao, mô hình huấn luyện, quyền truy cập và thời gian lưu giữ.

Các kỹ thuật như **k-anonymity** (mỗi tổ hợp thuộc tính gần nhận dạng xuất hiện ít nhất `k` lần), **l-diversity** và **t-closeness** giúp kiểm tra những dạng rủi ro cụ thể. Nhưng đạt một giá trị `k` nào đó không đồng nghĩa an toàn tuyệt đối: một nhóm có thể đồng nhất về thuộc tính nhạy cảm, bị liên kết với nguồn khác hoặc chịu tấn công qua nhiều truy vấn. Ngưỡng như `k = 5` hay `n ≥ 10` chỉ nên xem là **ví dụ minh họa**, không phải tiêu chuẩn áp dụng chung.

**Tiêu chí ra quyết định:** công bố khi các chỉ số giá trị sử dụng đạt yêu cầu đã xác định, các kịch bản tấn công quan trọng được kiểm tra và rủi ro còn lại được người có thẩm quyền chấp nhận trong đúng bối cảnh người nhận, mục đích và thời gian lưu trữ.

## 7. Ví dụ kỹ thuật: công bố thống kê theo nhóm

Giả sử nhóm phân tích cần báo cáo **chi phí dịch vụ trung bình theo nhóm tuổi và khu vực**, không cần dữ liệu từng khách hàng. Đây là ví dụ SQL minh họa cho việc làm thô độ tuổi và **ẩn nhóm nhỏ**:

```sql
WITH prepared AS (
    SELECT
        CASE
            WHEN age BETWEEN 18 AND 29 THEN '18-29'
            WHEN age BETWEEN 30 AND 49 THEN '30-49'
            WHEN age >= 50 THEN '50+'
            ELSE 'unknown'
        END AS age_band,
        region,
        cost
    FROM private_service_records
),
summarized AS (
    SELECT
        age_band,
        region,
        COUNT(*) AS person_count,
        AVG(cost) AS mean_cost
    FROM prepared
    GROUP BY age_band, region
)
SELECT
    age_band,
    region,
    person_count,
    ROUND(mean_cost, 2) AS mean_cost
FROM summarized
WHERE person_count >= 10;
```

**Điều ví dụ làm được:** loại bỏ ID và dòng dữ liệu cá nhân khỏi kết quả; chỉ trả chỉ số của các nhóm đạt ngưỡng minh họa 10 bản ghi.

**Điều ví dụ chưa bảo đảm:** nếu một người có nhiều bản ghi, `COUNT(*)` là số dòng **không phải số người**; cần đếm theo định danh nội bộ được kiểm soát trước khi xuất. Truy vấn còn cần xử lý giới hạn đóng góp, nhóm giao nhau, kết quả từ lần công bố trước và **che bổ sung (*complementary suppression*)** để không suy ra ô bị ẩn bằng cách trừ tổng. Nếu có nhiều bộ lọc tùy ý, nên cân nhắc truy vấn được kiểm soát hoặc cơ chế DP được thiết kế đúng. Ngưỡng 10 là con số học tập, không phải chứng nhận ẩn danh.

Đối với kết quả thống kê nhạy cảm, cũng cần rà soát các cột phân nhóm tự do. Một `region` chứa mã địa điểm rất nhỏ có thể làm hỏng mục đích khái quát hóa dù cột tuổi đã gộp.

## 8. Quy trình tạo dữ liệu nhân tạo có kiểm soát

Một quy trình tham khảo cho việc dùng dữ liệu thật để tạo bộ dữ liệu phục vụ phân tích hoặc kiểm thử:

```mermaid
flowchart TD
    A["Xác định mục đích và dữ liệu tối thiểu"] --> B["Phân loại dữ liệu, xác định người nhận và nguy cơ"]
    B --> C{"Cần quy luật của dữ liệu thật?"}
    C -- "Không" --> D["Sinh dữ liệu giả theo quy tắc"]
    C -- "Có" --> E["Chuẩn bị, giới hạn đóng góp và tách tập đánh giá"]
    E --> F["Huấn luyện bộ sinh có kiểm soát; cân nhắc DP"]
    D --> G["Đánh giá utility và rò rỉ riêng tư"]
    F --> G
    G --> H{"Đạt tiêu chí?"}
    H -- "Chưa" --> I["Điều chỉnh biến đổi, mục tiêu hoặc phạm vi chia sẻ"]
    I --> G
    H -- "Đạt" --> J["Phê duyệt, gắn điều kiện sử dụng và công bố"]
    J --> K["Giám sát, lưu giữ, xóa và đánh giá lại"]
```

Các bước triển khai:

1. **Chốt mục đích và mức tối thiểu:** nếu chỉ cần kiểm tra bộ lọc giao diện, tự tạo dữ liệu giả theo quy tắc thay vì đưa dữ liệu khách hàng vào mô hình sinh.
2. **Xác định phạm vi tin cậy:** người vận hành, nhóm phân tích nội bộ, đối tác nhận dữ liệu và người ngoài có quyền khác nhau; tài nguyên, tập dữ liệu và đầu ra cần được phân quyền theo đó.
3. **Chuẩn bị và huấn luyện:** loại bỏ trường không cần thiết, kiểm soát bản sao và chuỗi tự do; tách tập đánh giá, tránh rò rỉ giữa các tập; giới hạn đóng góp cá nhân nếu cần DP.
4. **Đánh giá utility và tấn công:** đo thống kê theo mục đích, kiểm tra nhóm hiếm và các kịch bản ghi nhớ/liên kết/suy ra thành viên. Đừng đánh đồng việc “không có dòng nào trùng hệt” với riêng tư an toàn.
5. **Quyết định chia sẻ:** ghi rõ phiên bản, tập thuộc tính, mục đích được phép, thời hạn lưu giữ, yêu cầu không liên kết dữ liệu ngoài, kênh trao đổi và quyền truy cập.
6. **Theo dõi vòng đời:** lưu quyết định và kết quả đánh giá; quản lý mô hình sinh, dữ liệu gốc, bản xuất thử, log và bản sao; xóa khi hết mục đích hoặc theo lịch/chính sách hiện hành; đánh giá lại nếu có thêm dữ liệu bổ trợ hoặc người nhận mới.

Một bộ sinh đã kiểm tra tốt hôm nay vẫn cần được kiểm tra lại khi **tập huấn luyện, mô hình, mục đích, người nhận hoặc hình thức công bố thay đổi**.

## 9. Tình huống thực hành: chia sẻ dữ liệu hỗ trợ khách hàng

**Bối cảnh:** một nhóm sản phẩm muốn gửi dữ liệu các yêu cầu hỗ trợ cho nhà cung cấp bên ngoài để kiểm thử tính năng phân loại chủ đề. Bản ghi gốc có nội dung tự do, thời gian gửi, mã tài khoản và các thông tin có thể xác định khách hàng.

**Lựa chọn A — bỏ tên, giữ nguyên nội dung:** thay mã tài khoản bằng `USER_001` nhưng giữ nguyên câu “Tôi vừa thanh toán đơn ... theo số điện thoại ...”. Đây vẫn có thể là **dữ liệu cá nhân giả danh hóa**, vì nội dung và thông tin phụ có thể xác định người gửi. Tách bảng ánh xạ là cần thiết khi có nhu cầu liên kết trong nội bộ, nhưng chưa giải quyết rủi ro xuất dữ liệu ra ngoài.

**Lựa chọn B — chỉ chia sẻ báo cáo theo chủ đề:** bảng “chủ đề × tuần × số lượng” giúp đo xu hướng hỗ trợ, nhưng **không chứa câu văn chi tiết** để kiểm thử bộ phân loại. Ô có một yêu cầu hiếm cần được xem xét trước khi công bố, kể cả khi tổng các tuần rất lớn.

**Lựa chọn C — sinh yêu cầu nhân tạo:** tạo câu văn giả và gắn nhãn chủ đề theo kịch bản để kiểm tra pipeline. Khi cần giữ ngôn ngữ tự nhiên giống thực tế, có thể huấn luyện hoặc hiệu chỉnh bộ sinh trong vùng dữ liệu được kiểm soát, sau đó kiểm tra khả năng lặp lại dữ liệu nhạy cảm. Nếu chỉ kiểm thử luồng kỹ thuật, dùng mẫu do người viết hoặc dữ liệu sinh theo quy tắc thường phù hợp hơn.

Một quyết định hợp lý có thể là **dùng dữ liệu nhân tạo để kiểm thử**, báo cáo tổng hợp để theo dõi tần suất và giữ dữ liệu gốc trong môi trường hạn chế cho phần đánh giá độ chính xác nội bộ. Không có lý do nghiệp vụ để đưa toàn bộ nội dung gốc cho đối tác chỉ vì dữ liệu đã được thay ID.

Trước khi chia sẻ, chủ dữ liệu và tổ chức còn cần được xử lý theo cơ sở pháp lý, thông báo minh bạch, chính sách lưu giữ/xóa, hợp đồng hoặc điều kiện xử lý dữ liệu áp dụng. Với hoạt động có rủi ro cao, thực hiện **đánh giá tác động quyền riêng tư** theo quy trình và yêu cầu pháp lý phù hợp; đây là một phần của **Privacy by Design**, không chỉ là bước xử lý kỹ thuật cuối cùng.

## 10. Những ngộ nhận dễ gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Bỏ tên là ẩn danh.” | Tuổi, địa điểm, nghề nghiệp, thời gian và dữ liệu ngoài vẫn có thể xác định một người. |
| “Dữ liệu nhân tạo không liên quan ai thật nên luôn an toàn.” | Dữ liệu huấn luyện có thể bị ghi nhớ hoặc suy ra qua đầu ra của bộ sinh. |
| “Gộp thành trung bình là không thể lộ ai.” | Nhóm nhỏ, tổng công khai và truy vấn chênh lệch có thể tiết lộ giá trị cá nhân. |
| “Chỉ cần đặt `k` đủ lớn là xong.” | `k` không bao phủ mọi kiểu tấn công, thuộc tính nhạy cảm hay nguồn bổ trợ. |
| “Càng mất nhiều thông tin càng tốt.” | Mục tiêu là giảm dữ liệu không cần thiết và quản lý rủi ro mà vẫn giữ đủ giá trị sử dụng cho mục đích đã xác định. |
| “Dùng differential privacy thì không cần kiểm soát gì khác.” | Vẫn phải bảo vệ dữ liệu đầu vào, khóa, mô hình, truy cập, ngân sách công bố và vòng đời dữ liệu. |
| “Đã ẩn danh một lần thì mãi mãi ẩn danh.” | Nguồn dữ liệu bên ngoài, khả năng phân tích và hoàn cảnh chia sẻ có thể thay đổi. |

## 11. Checklist quyết định trước khi xuất bản hoặc chia sẻ

- [ ] Đã xác định mục đích và ai thực sự cần dữ liệu; có lựa chọn dùng ít dữ liệu hơn không?
- [ ] Đã làm rõ đầu ra là **aggregated**, **synthetic**, **pseudonymized** hay đang có căn cứ để đánh giá **anonymized**?
- [ ] Đã xác định trường trực tiếp, trường gần nhận dạng, thuộc tính nhạy cảm và nguồn dữ liệu ngoài có thể liên kết?
- [ ] Đã đo các chỉ số utility quan trọng, bao gồm sai số và ảnh hưởng đến nhóm ít đại diện?
- [ ] Đã kiểm tra nhóm nhỏ, chênh lệch giữa nhiều báo cáo và tấn công phù hợp với mô hình đe dọa?
- [ ] Nếu dùng bộ sinh, đã kiểm tra ghi nhớ, suy ra thành viên, trùng lặp và quyền truy cập vào mô hình/đầu ra?
- [ ] Đã kiểm soát người nhận, phạm vi sử dụng, tần suất xuất, thời hạn lưu giữ, xóa dữ liệu và khả năng đánh giá lại?
- [ ] Đã ghi nhận quyết định, phê duyệt phù hợp và thực hiện thông báo/đánh giá tác động khi cần?

## 12. Tự kiểm tra

**Câu 1.** Một phòng ban chia sẻ bảng doanh thu theo quận, trong đó có quận chỉ có một khách hàng. Bảng đã xóa tên và số điện thoại. Có thể khẳng định đã ẩn danh chưa?

**Gợi ý:** Chưa. Trong quận chỉ có một khách hàng, số liệu có thể là chính giao dịch của người đó; người nhận có thể có thêm dữ liệu về khách hàng hoặc đối chiếu các báo cáo khác.

**Câu 2.** Để kiểm thử tính hợp lệ của biểu mẫu đăng ký gồm tuổi, mã vùng và trường lựa chọn, có cần huấn luyện một bộ sinh trên dữ liệu khách hàng thật không?

**Gợi ý:** Thường không. Tạo bản ghi giả theo ràng buộc đầu vào đã xác định có thể đủ mục đích, tránh tiếp xúc không cần thiết với dữ liệu cá nhân.

**Câu 3.** Một bộ dữ liệu nhân tạo tái tạo rất đúng các trung bình và tương quan, nhưng có vài bản ghi trùng hệt hồ sơ hiếm trong tập huấn luyện. Nên phát hành ngay không?

**Gợi ý:** Không. Utility tốt không thay thế đánh giá riêng tư. Phải kiểm tra nguy cơ ghi nhớ, liên kết, suy ra thành viên, điều chỉnh bộ sinh hoặc giới hạn phát hành theo rủi ro.

**Câu 4.** Vì sao hai báo cáo tổng hợp riêng lẻ đều có thể đáp ứng ngưỡng số lượng tối thiểu mà khi kết hợp lại vẫn lộ thông tin?

**Gợi ý:** Hai tập kết quả có thể khác nhau đúng một cá nhân; lấy hiệu tổng, số lượng hoặc trung bình có thể suy ra đóng góp của người đó.

### Ghi nhớ cốt lõi

**Pseudonymization** quản lý liên kết với danh tính; **aggregation** rút gọn dữ liệu thành thống kê; **synthetic data** tạo bản ghi mới; **anonymization** là kết quả giảm khả năng nhận dạng cần được đánh giá trong hoàn cảnh cụ thể. **Mất thông tin** là một cái giá có chủ đích và cần đo theo tác vụ. Một sản phẩm dữ liệu chỉ sẵn sàng chia sẻ khi đồng thời đạt mục tiêu sử dụng, kiểm soát rủi ro riêng tư và tuân thủ trách nhiệm trong toàn bộ vòng đời dữ liệu.
