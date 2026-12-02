# Rủi ro tái nhận diện trong pseudonymization và anonymization

> **Chương:** Pseudonymization và anonymization  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **tái nhận diện (re-identification)** là gì và vì sao việc xóa tên, thay mã định danh hoặc làm mờ một số trường dữ liệu chưa đủ bảo đảm ẩn danh.
- Phân biệt dữ liệu **được giả danh (pseudonymized)** với dữ liệu **được ẩn danh (anonymized)**, đặc biệt về khả năng liên kết trở lại một cá nhân.
- Nhận diện các cách tấn công phổ biến: liên kết tập dữ liệu, phân biệt một người trong đám đông, suy luận thuộc tính, suy luận việc tham gia tập dữ liệu và tấn công bằng nhiều lần truy vấn.
- Đánh giá rủi ro theo dữ liệu, bối cảnh công bố, khả năng của bên nhận và nguồn dữ liệu phụ trợ; lựa chọn biện pháp giảm thiểu phù hợp.
- Đưa việc đánh giá tái nhận diện vào Privacy by Design và các quyết định thu thập, phân tích, chia sẻ, lưu giữ và xóa dữ liệu.

## 2. Khái niệm cốt lõi: xóa tên không có nghĩa là không thể nhận diện

**Tái nhận diện** là quá trình xác định hoặc liên kết một bản ghi từng được che giấu danh tính với một cá nhân cụ thể, thông qua chính bản ghi đó, các bản ghi khác, thông tin bổ sung hoặc kết hợp nhiều nguồn. Bên tấn công không nhất thiết phải tìm lại được họ tên: chỉ cần phân biệt được một người, gắn hồ sơ của người đó qua nhiều lần xuất hiện, hoặc suy ra thông tin cá nhân nhạy cảm cũng có thể gây rủi ro quyền riêng tư.

Ba loại trường thường gặp trong một bộ dữ liệu:

| Loại thông tin | Ví dụ minh họa | Rủi ro |
|---|---|---|
| **Định danh trực tiếp** | Họ tên, email, số điện thoại, số định danh | Thường có thể xác định cá nhân ngay khi nhìn thấy. |
| **Định danh gián tiếp / gần định danh (quasi-identifier)** | Nhóm tuổi, khu vực sinh sống, nghề nghiệp, thời điểm, tuyến di chuyển | Từng trường có thể bình thường, nhưng tổ hợp nhiều trường có thể chỉ còn đúng một người. |
| **Thuộc tính cần bảo vệ** | Thông tin sức khỏe, tình trạng tài chính, đánh giá nhân sự, hành vi sử dụng dịch vụ | Có thể bị suy ra khi một bản ghi được liên kết với một người. |

Hai kỹ thuật phải được hiểu khác nhau:

- **Pseudonymization (giả danh hóa):** Thay thông tin định danh bằng mã, token hoặc định danh thay thế; muốn gắn dữ liệu về một người cụ thể cần có thông tin bổ sung được quản lý riêng. Chẳng hạn bảng phân tích dùng mã KH-482 trong khi bảng ánh xạ mã với khách hàng nằm ở hệ thống khác. Dữ liệu thường **vẫn là dữ liệu cá nhân** vì khả năng liên kết hoặc nhận diện có thể còn tồn tại.
- **Anonymization (ẩn danh hóa):** Xử lý nhằm làm cho người liên quan không còn khả năng được nhận diện bằng các phương tiện có thể được sử dụng một cách hợp lý, xét cả bối cảnh và khả năng có thông tin bổ sung. Đây là **kết quả phải đánh giá**, không phải nhãn có thể gắn đơn giản sau một thao tác kỹ thuật.

Theo cách tiếp cận của GDPR (Điều 4(5) và Cân nhắc 26), dữ liệu được giả danh vẫn có thể thuộc phạm vi dữ liệu cá nhân; việc đánh giá khả năng nhận diện cần xét các phương tiện mà bên kiểm soát dữ liệu hoặc người khác có khả năng sử dụng hợp lý, gồm chi phí, thời gian, công nghệ và diễn biến công nghệ. Khi áp dụng thực tế, phải kiểm tra quy định pháp luật có hiệu lực tại nơi xử lý dữ liệu.

**Điểm cần nhớ:** Không còn cột “họ tên” chỉ cho thấy **đã bỏ một định danh trực tiếp**; điều đó chưa chứng minh một người không thể bị nhận diện lại.

## 3. Ví dụ: một bảng “không có tên” vẫn tiết lộ người tham gia

Giả sử nhóm nghiên cứu sản phẩm muốn chia sẻ phản hồi người dùng. Tên, email và số điện thoại đã bị xóa; dữ liệu sau đây chỉ là **tình huống hư cấu**:

| Mã bản ghi | Nhóm tuổi | Khu vực | Tuần tham gia | Chủ đề phản hồi |
|---|---|---|---|---|
| R-101 | 25–29 | A | 40 | Khó khăn tài chính |
| R-102 | 30–34 | A | 40 | Chất lượng dịch vụ |
| R-103 | 25–29 | B | 41 | Sức khỏe |
| R-104 | 40–44 | A | 41 | Chất lượng dịch vụ |
| R-105 | 30–34 | B | 42 | Khó khăn tài chính |

Trong bảng nhỏ này, tổ hợp **nhóm tuổi + khu vực + tuần tham gia** của mỗi hàng chỉ xuất hiện một lần. Nếu một người ngoài biết đồng nghiệp của họ 25–29 tuổi, sống ở khu vực B và đã công khai chuyện tham gia khảo sát tuần 41, họ có thể liên kết người đó với R-103 và suy đoán chủ đề phản hồi “Sức khỏe”.

Các vấn đề xuất hiện dù không ai có bảng ánh xạ R-103 với họ tên:

1. **Tính duy nhất:** Tổ hợp đặc trưng làm một hàng trở nên nổi bật.
2. **Dữ liệu phụ trợ:** Bài đăng mạng xã hội, danh sách sự kiện, hồ sơ công khai hoặc dữ liệu bị lộ có thể bổ sung manh mối.
3. **Tiết lộ thuộc tính:** Sau khi liên kết bản ghi, người ngoài biết hoặc suy ra một thông tin mà cá nhân không chủ đích công khai.
4. **Ngữ cảnh thay đổi:** Một bảng hiện được xem là ít rủi ro có thể trở nên nguy hiểm khi nguồn dữ liệu phụ trợ mới xuất hiện.

Ví dụ chỉ minh họa cơ chế; trên thực tế mức độ chắc chắn của phép liên kết còn phụ thuộc chất lượng thông tin phụ trợ, số người trong quần thể, sai số dữ liệu và quyền truy cập.

## 4. Những con đường dẫn đến tái nhận diện

| Cơ chế | Cách xảy ra | Dấu hiệu cần kiểm tra |
|---|---|---|
| **Liên kết dữ liệu (linkage attack)** | Ghép các trường chung giữa hai hoặc nhiều tập dữ liệu: khu vực, thời gian, độ tuổi, thiết bị, lịch sử hoạt động. | Có trường trùng với dữ liệu công khai, dữ liệu đối tác hoặc dữ liệu nội bộ khác. |
| **Phân biệt cá thể (singling out)** | Một tổ hợp hiếm xác định một hàng hoặc chuỗi hoạt động duy nhất, dù chưa biết tên thật. | Nhóm có rất ít bản ghi; lộ hành trình, chuỗi thời gian hoặc biến cố hiếm. |
| **Suy luận thuộc tính (attribute inference)** | Từ nhóm hoặc quan hệ liên kết suy ra thông tin chưa được công bố. | Tất cả bản ghi trong một nhóm đều mang cùng thuộc tính nhạy cảm. |
| **Suy luận thành viên (membership inference)** | Suy đoán một người có nằm trong tập dữ liệu huấn luyện, khảo sát hoặc danh sách khách hàng hay không. | Việc thuộc tập dữ liệu đã tiết lộ điều riêng tư, chẳng hạn tham gia một chương trình đặc thù. |
| **Sai khác giữa các truy vấn (differencing)** | So sánh kết quả hai truy vấn hoặc hai phiên bản báo cáo chỉ khác một người/nhóm nhỏ. | Cho phép lọc linh hoạt, lặp lại xuất dữ liệu hoặc so sánh nhiều báo cáo có nhóm chồng lấn. |
| **Liên kết theo thời gian (longitudinal linkage)** | Theo dõi mã ổn định, dấu vết vị trí hoặc thời điểm trên nhiều kỳ để nối các bản ghi. | Một mã giả danh được dùng lâu dài ở nhiều sản phẩm hoặc nhiều đối tác. |
| **Rò rỉ từ mô hình và dữ liệu tổng hợp** | Mô hình học máy hoặc dữ liệu tổng hợp vô tình ghi nhớ, tái tạo ví dụ hiếm. | Đầu ra rất chi tiết; có thể truy vấn mô hình nhiều lần; chưa kiểm định rò rỉ. |

Các cơ chế có thể kết hợp. Ví dụ, kẻ tấn công phân biệt một chuỗi di chuyển rất hiếm, đối chiếu giờ làm việc công khai, rồi suy ra các địa điểm mà người đó ghé thăm.

### 4.1. Rủi ro từ mã băm và token

Giả sử một hệ thống thay email bằng **SHA-256(email)**. Email thường có thể đoán được từ các danh sách phổ biến hoặc dữ liệu công khai. Người khác có thể băm các email ứng viên để so sánh, nên việc băm đơn thuần **không tương đương ẩn danh hóa**. Nếu cùng một giá trị băm xuất hiện ở nhiều bộ dữ liệu, nó còn tạo khóa nối giữa các bộ dữ liệu đó.

Token ngẫu nhiên hoặc mã tạo bằng HMAC với khóa bí mật có thể giảm rủi ro dò ngược so với băm trực tiếp, nhưng vẫn cần kiểm soát bảng ánh xạ hoặc khóa, quyền truy cập và khả năng liên kết. Nếu token cố định trên nhiều lần chia sẻ, bên nhận có thể xây dựng hồ sơ xuyên thời gian ngay cả khi không biết tên cá nhân.

### 4.2. Rủi ro từ báo cáo tổng hợp

Không có dữ liệu cấp bản ghi cũng chưa chắc an toàn. Ví dụ, báo cáo A cho biết 12 người trong một phòng ban sử dụng dịch vụ; báo cáo B cho biết 11 người nếu loại trừ một vị trí công việc cụ thể. Nếu các điều kiện khác giữ nguyên, hiệu của hai báo cáo có thể tiết lộ thông tin của người thứ 12.

Quy định “không hiển thị ô có ít hơn 5 người” chỉ là một lớp bảo vệ: nhiều bảng có tổng hàng/cột và bộ lọc chồng lấn vẫn có thể làm lộ ô nhỏ. Cần kiểm tra cả **tổ hợp các đầu ra**, quyền chạy truy vấn và tần suất công bố.

## 5. Đánh giá rủi ro: nhìn vào người có thể tấn công và điều họ biết

Rủi ro tái nhận diện không phải một thuộc tính cố định của tập dữ liệu. Cùng một bộ dữ liệu có thể có rủi ro rất khác khi đặt trong môi trường nội bộ có kiểm soát, chia sẻ cho nhà cung cấp, hoặc tải công khai trên Internet.

Một đánh giá thực tế cần trả lời:

1. **Mục đích là gì?** Chỉ cần xu hướng tổng thể, hay thực sự phải theo dõi từng người qua các kỳ?
2. **Ai nhận được dữ liệu?** Nhóm nhân viên đã phân quyền, đối tác theo hợp đồng, nhà nghiên cứu độc lập hay toàn bộ công chúng?
3. **Ai có thể có thêm thông tin?** Người quản trị giữ bảng ánh xạ, đối tác có dữ liệu khách hàng, bên có dữ liệu công khai hoặc người trong cộng đồng nhỏ.
4. **Điều gì có thể bị kết hợp?** Khóa ổn định, dấu thời gian chính xác, vị trí chi tiết, danh mục hiếm, nhật ký hệ thống, metadata của tệp.
5. **Điều gì bị tiết lộ nếu liên kết thành công?** Sự tham gia vào bộ dữ liệu, thông tin nhạy cảm, khả năng theo dõi hành vi, phân biệt đối xử hoặc tổn hại danh tiếng.
6. **Cơ hội tấn công thay đổi ra sao?** Dữ liệu mới được công bố, lượng người ít hơn, công nghệ phân tích tốt hơn, có thêm bản phát hành theo thời gian.

Có thể dùng mô hình làm việc **Rủi ro = Khả năng xảy ra × Mức độ tác động** để thảo luận và ưu tiên, nhưng đây chỉ là khung đánh giá định tính; nó không tạo ra xác suất chính xác hay chứng nhận “đã ẩn danh”.

| Môi trường chia sẻ | Ví dụ | Yêu cầu suy xét |
|---|---|---|
| Nội bộ, ít người được cấp quyền | Phân tích vận hành có mã giả danh | Tách bảng ánh xạ, phân quyền, nhật ký truy cập, hạn chế liên kết ngoài mục đích. |
| Đối tác theo hợp đồng | Nhà cung cấp tính toán thống kê | Giảm trường dữ liệu, hợp đồng về sử dụng/chia sẻ tiếp, kiểm soát truy cập và đầu ra. |
| Báo cáo công khai | Dashboard trên Internet | Nguy cơ liên kết với nguồn ngoài lớn hơn; cần tổng hợp, ngăn ô nhỏ và đánh giá chồng lấn giữa bản công bố. |
| Dữ liệu tải về công khai | File nghiên cứu cấp bản ghi | Rất khó thu hồi sau phát hành; đòi hỏi đánh giá kỹ trước công bố và cân nhắc giải pháp ít tiết lộ hơn. |

## 6. Các kỹ thuật đo lường: hữu ích nhưng không có một ngưỡng an toàn tuyệt đối

### 6.1. k-anonymity và tính duy nhất

Gọi **Q** là tập trường gần định danh đã chọn (ví dụ nhóm tuổi, khu vực, tuần). Các bản ghi có cùng giá trị Q tạo thành một *nhóm tương đương*. Bộ dữ liệu đạt **k-anonymity** theo Q nếu mọi nhóm tương đương có ít nhất k bản ghi.

\[
k(x)=\left|\{r\in D:Q(r)=Q(x)\}\right|
\]

Nếu k(x) = 1, bản ghi x là **duy nhất theo các trường Q** trong tập dữ liệu đang xét. Trong ví dụ ở Mục 3, mọi bản ghi đều có k(x) = 1.

Có thể dùng SQL để tìm các nhóm nhỏ trong dữ liệu **trước khi xuất**:

~~~sql
WITH nhom AS (
    SELECT
        age_band,
        area,
        activity_week,
        COUNT(*) AS group_size
    FROM survey_export
    GROUP BY age_band, area, activity_week
)
SELECT age_band, area, activity_week, group_size
FROM nhom
WHERE group_size < 5
ORDER BY group_size ASC;
~~~

Số **5** ở đây chỉ là **ngưỡng rà soát minh họa**, không phải tiêu chuẩn pháp lý hay cam kết không thể tái nhận diện. Việc chọn Q, xét phân bố ngoài tập dữ liệu, hiệu quả của nguồn phụ trợ và hình thức phát hành quan trọng không kém giá trị k. Ngoài ra, k-anonymity **không bảo đảm** ngăn suy luận thuộc tính: cả 10 người trong một nhóm có thể có cùng một kết quả nhạy cảm.

### 6.2. l-diversity và t-closeness

- **l-diversity** yêu cầu tính đa dạng phù hợp của thuộc tính cần bảo vệ trong từng nhóm tương đương. Nó giúp xử lý trường hợp một nhóm có nhiều người nhưng tất cả cùng mang một thuộc tính nhạy cảm. Một số định nghĩa l-diversity khác nhau về cách đo đa dạng và có các giới hạn riêng.
- **t-closeness** kiểm soát khoảng cách giữa phân bố thuộc tính nhạy cảm trong từng nhóm và phân bố của toàn bộ tập dữ liệu. Kỹ thuật này hướng tới giảm tiết lộ qua khác biệt phân bố, nhưng cần chọn thước đo khoảng cách và tham số phù hợp.

Cả hai không giải quyết hoàn toàn rủi ro theo chuỗi thời gian, dữ liệu phụ trợ ngoài dự kiến hoặc những lần xuất dữ liệu chồng lấn.

### 6.3. Differential privacy (quyền riêng tư vi sai)

Differential privacy là một **bảo đảm toán học có điều kiện** về mức độ đầu ra thay đổi khi dữ liệu của một cá nhân được thêm hoặc bớt, theo định nghĩa quan hệ lân cận giữa các bộ dữ liệu. Nó thường được triển khai bằng cơ chế ngẫu nhiên có kiểm soát và quản lý **ngân sách riêng tư** (chẳng hạn tham số epsilon). Epsilon thấp thường cho bảo vệ mạnh hơn trong cùng một thiết lập, nhưng có thể làm giảm độ chính xác thống kê.

Differential privacy thích hợp cho nhiều bài toán công bố thống kê hoặc huấn luyện mô hình, song **không tự động bảo đảm an toàn** nếu chọn tham số tùy tiện, công bố quá nhiều truy vấn hoặc kết hợp với đầu ra không được bảo vệ. Cần hiểu đơn vị bảo vệ (người, tài khoản hay sự kiện), cách tính ngân sách qua nhiều lần phát hành và dữ liệu ngoài phạm vi cơ chế.

### 6.4. Kết luận khi dùng các thước đo

Đo k-anonymity, l-diversity, t-closeness hoặc dùng differential privacy là **bằng chứng hỗ trợ quyết định**, không thay thế phân tích bối cảnh, đánh giá tác động, quản trị truy cập và kiểm tra đầu ra. Không có con số k hay epsilon phổ quát đủ để tuyên bố mọi bộ dữ liệu là “ẩn danh”.

## 7. Giảm rủi ro bằng Privacy by Design

Chọn biện pháp từ lúc thiết kế, vì sau khi dữ liệu đã được chia sẻ công khai rất khó thu hồi.

| Biện pháp | Áp dụng khi nào | Giới hạn hoặc lưu ý |
|---|---|---|
| **Giảm thu thập (data minimization)** | Ngay khi định nghĩa mục đích và biểu mẫu | Nếu chỉ cần số liệu theo tháng, đừng thu thời điểm đến từng giây hoặc vị trí GPS chi tiết. |
| **Tổng hợp (aggregation)** | Báo cáo xu hướng, dashboard | Cần chặn ô nhỏ, sai khác qua truy vấn và kết hợp giữa nhiều báo cáo. |
| **Khái quát hóa (generalization)** | Dữ liệu cấp bản ghi phục vụ thống kê | Đổi tuổi chính xác thành nhóm tuổi, địa chỉ chi tiết thành vùng rộng, thời gian thành tuần/tháng; đánh giá lại các tổ hợp hiếm. |
| **Loại bỏ hoặc gộp giá trị hiếm (suppression/top-coding)** | Bản ghi hoặc danh mục có thể chỉ ra một người | Có thể làm mất tín hiệu phân tích, cần kiểm tra sai lệch mẫu. |
| **Token hóa, mã giả danh có khóa** | Cần nối thông tin qua các quy trình được phép | Tách khóa/bảng ánh xạ, phân quyền, luân chuyển khi thích hợp; mã ổn định vẫn cho phép theo dõi. |
| **Nhiễu thống kê có kiểm soát** | Công bố thống kê, kết quả truy vấn | Thiết kế cho độ chính xác và rủi ro; nên xem xét differential privacy khi phù hợp. |
| **Dữ liệu tổng hợp nhân tạo (synthetic data)** | Thử nghiệm, demo, một số nghiên cứu | Có thể ghi nhớ hoặc sao chép bản ghi hiếm; phải kiểm thử rò rỉ, không mặc nhiên coi là ẩn danh. |
| **Kiểm soát truy cập và chia sẻ** | Dữ liệu giả danh, đối tác và khu vực phân tích | Giảm cơ hội khai thác; không tự biến dữ liệu thành vô danh. |
| **Giới hạn lưu giữ và xóa** | Khi hoàn thành mục đích hoặc hết thời hạn phù hợp | Xử lý cả bản xuất, bản sao, log, bản dự phòng theo chính sách; kiểm soát dữ liệu đã chia sẻ cho bên nhận. |

### 7.1. Sơ đồ lựa chọn cách sử dụng dữ liệu

~~~mermaid
flowchart TD
    A["Xác định mục đích, cơ sở xử lý và dữ liệu tối thiểu"] --> B{"Cần dữ liệu cấp cá nhân?"}
    B -->|Không| C["Tổng hợp hoặc đầu ra thống kê"]
    B -->|Có| D["Giả danh hóa; tách thông tin bổ sung"]
    C --> E["Kiểm tra ô nhỏ, truy vấn chồng lấn, dữ liệu phụ trợ"]
    D --> F["Giới hạn trường, quyền truy cập, thời hạn lưu giữ"]
    E --> G{"Đánh giá rủi ro tái nhận diện đạt yêu cầu?"}
    F --> G
    G -->|Chưa| H["Giảm chi tiết / đổi phương án chia sẻ / ngừng phát hành"]
    H --> E
    G -->|Đạt| I["Phê duyệt theo mục đích và bối cảnh"]
    I --> J["Theo dõi, đánh giá lại khi thay đổi dữ liệu hoặc bên nhận"]
~~~

Sơ đồ chỉ mô tả quy trình ra quyết định. Nhánh “đạt” là kết quả đánh giá theo tiêu chí và mức chấp nhận rủi ro của tổ chức, **không phải chứng minh tuyệt đối rằng không thể tái nhận diện**.

### 7.2. Riêng đối với dữ liệu giả danh

Hãy coi bảng ánh xạ, khóa token, khóa HMAC và quyền kết hợp dữ liệu là tài sản nhạy cảm. Biện pháp tối thiểu thường gồm tách hệ thống lưu thông tin bổ sung, giới hạn người có thể truy cập, quản lý khóa, ghi nhật ký, định nghĩa quy trình tái liên kết hợp lệ và kiểm tra truy cập của đối tác. Mã giả danh không phải một cách né tránh yêu cầu về minh bạch, quyền của chủ thể dữ liệu hoặc quy định lưu giữ áp dụng cho dữ liệu cá nhân.

### 7.3. Riêng đối với dữ liệu dự kiến công khai

Không chỉ đánh giá file hiện tại. Cần xem **các file đã công bố**, bộ lọc của dashboard, nguồn công khai dễ tìm, các bản phát hành định kỳ và việc công chúng có thể sao chép dữ liệu vô hạn. Nếu công bố cấp bản ghi là không cần thiết, ưu tiên báo cáo tổng hợp, môi trường truy cập có kiểm soát hoặc cơ chế hỏi đáp đã hạn chế rủi ro.

## 8. Quy trình đánh giá trước khi chia sẻ hoặc công bố

Một quy trình thực hành có thể gồm tám bước:

1. **Định nghĩa mục đích và đơn vị bảo vệ.** Dữ liệu phục vụ quyết định nào? Bảo vệ một cá nhân, tài khoản hay một sự kiện? Xác nhận cơ sở xử lý và nghĩa vụ thông báo.
2. **Kiểm kê dữ liệu và luồng truyền.** Liệt kê trường trực tiếp, gần định danh, nhạy cảm; nơi chứa thông tin bổ sung; những người và hệ thống có thể truy cập; cả tệp xuất và metadata.
3. **Mô tả kịch bản đối thủ.** Bên nhận hợp lệ nhưng lạm dụng, nhân viên có quyền rộng, người ngoài với nguồn công khai, người truy vấn báo cáo nhiều lần.
4. **Tìm đường liên kết.** Kiểm tra tổ hợp gần định danh hiếm, khóa ổn định, địa điểm và thời gian chính xác, quan hệ qua các kỳ, biến nhạy cảm, tổng hàng/cột.
5. **Đánh giá khả năng và hậu quả.** Xét dữ liệu bổ trợ có thể tiếp cận, chi phí và kỹ năng hợp lý của đối thủ, tác động đến cá nhân, độ dài thời gian dữ liệu còn hữu ích.
6. **Thiết kế và thử biện pháp.** Giảm trường, tổng hợp, làm thô thời gian/vị trí, xóa nhóm hiếm, dùng đầu ra có bảo đảm thống kê phù hợp hoặc giới hạn nơi truy cập.
7. **Tài liệu hóa và phê duyệt.** Lưu giả định, phiên bản dữ liệu, phương pháp đánh giá, rủi ro còn lại, biện pháp kiểm soát, người chịu trách nhiệm và điều kiện được phát hành. Nếu xử lý có khả năng gây rủi ro cao, xác định có cần đánh giá tác động quyền riêng tư/dữ liệu theo quy định áp dụng hay không.
8. **Giám sát và đánh giá lại.** Thực hiện khi thêm trường, đổi đối tác, công bố lần tiếp theo, xuất hiện nguồn phụ trợ mới hoặc thay đổi công nghệ. Định kỳ kiểm tra quyền truy cập, thời hạn lưu giữ và việc xóa.

**Quyết định dừng:** Nếu không thể chứng minh mức rủi ro còn lại phù hợp với mục đích và bối cảnh, không phát hành theo phương án đang xét. Có thể thay bằng chỉ số tổng hợp, truy cập trong môi trường kiểm soát hoặc thu hẹp đối tượng nhận.

## 9. Tình huống áp dụng: chia sẻ số liệu nghiên cứu với đối tác

Một doanh nghiệp muốn phân tích tỷ lệ rời bỏ dịch vụ theo khu vực, nhóm tuổi và tháng sử dụng. Đề xuất ban đầu gửi cho đối tác bảng cấp người gồm mã khách hàng đã băm, ngày đăng ký chính xác, mã bưu chính chi tiết, lịch sử từng giao dịch và trạng thái rời bỏ.

**Phân tích rủi ro:**

- Mã băm từ email có thể bị dò bằng danh sách email ứng viên; mã cố định còn có thể được nối với dữ liệu khác.
- Ngày đăng ký, địa bàn và hành vi giao dịch tạo tổ hợp rất hiếm; lịch sử qua nhiều tháng có thể đủ phân biệt một cá nhân.
- Nếu đối tác có tập khách hàng riêng, họ có thể thử ghép các đặc trưng hoặc tần suất sử dụng.
- Trạng thái rời bỏ có thể được suy ra từ một nhóm rất nhỏ, ngay cả khi đã loại cột định danh.

**Phương án phù hợp hơn với mục đích:** Trước tiên cân nhắc gửi bảng thống kê theo **nhóm tuổi rộng × khu vực rộng × tháng**, kết hợp ngưỡng kiểm soát ô nhỏ và kiểm tra suy luận từ nhiều bảng. Nếu cần mô hình dự báo cấp người, làm rõ điều kiện xử lý và chỉ chia sẻ những đặc trưng thực sự cần thiết trong môi trường có kiểm soát; dùng token được quản lý riêng và giới hạn truy cập/khả năng tái liên kết. Đánh giá lại đầu ra mô hình trước khi xuất.

**Điểm quyết định:** Mục đích “biết xu hướng rời bỏ theo nhóm” không mặc nhiên đòi hỏi bên nhận có đủ lịch sử giao dịch để phân biệt từng khách hàng.

## 10. Lồng ghép vào toàn bộ vòng đời dữ liệu

| Giai đoạn | Quyết định giảm rủi ro tái nhận diện |
|---|---|
| **Xác định mục đích và thông báo** | Nêu rõ vì sao cần xử lý, trường nào cần thiết, dự kiến chia sẻ với ai và mức độ chi tiết phải dùng. |
| **Thu thập** | Tránh giữ định danh, vị trí và dấu thời gian chi tiết khi mục đích không yêu cầu; dùng nhóm giá trị khi phù hợp. |
| **Lưu trữ và xử lý** | Tách bảng ánh xạ, khóa và môi trường phân tích; giới hạn đặc quyền, ghi nhận truy cập và hạn chế sao chép. |
| **Phân tích và huấn luyện mô hình** | Xem xét rủi ro từ đặc trưng hiếm, mô hình ghi nhớ và các phép nối giữa nguồn dữ liệu. |
| **Chia sẻ/công bố** | Kiểm tra tấn công liên kết, ô nhỏ, sai khác giữa truy vấn, lịch sử công bố và khả năng bên nhận có dữ liệu phụ trợ. |
| **Lưu giữ và xóa** | Đặt thời hạn cho dữ liệu gốc, dữ liệu giả danh, bảng ánh xạ, bản xuất và bản dự phòng; theo dõi nghĩa vụ của bên nhận. |
| **Thực hiện quyền của chủ thể dữ liệu** | Xác định cách tìm dữ liệu liên quan khi vẫn có khả năng tái liên kết hợp lệ; không tự coi dữ liệu giả danh là nằm ngoài phạm vi quyền. |
| **Đánh giá tác động và kiểm toán** | Lưu bằng chứng đánh giá rủi ro còn lại, thay đổi tập dữ liệu, giả định và trách nhiệm phê duyệt. |

## 11. Các hiểu nhầm cần tránh

- **“Đã xóa tên và email, vậy dữ liệu là ẩn danh.”** Sai: tổ hợp thông tin gần định danh vẫn có thể duy nhất hoặc được ghép với nguồn khác.
- **“Dùng mã băm là an toàn.”** Sai: giá trị dự đoán được có thể bị thử lại; mã băm ổn định tạo mối liên kết xuyên hệ thống.
- **“Nhóm có ít nhất 5 người thì không thể lộ dữ liệu.”** Sai: số lượng nhóm không ngăn mọi suy luận thuộc tính, sai khác giữa báo cáo hay nguồn phụ trợ.
- **“Dữ liệu tổng hợp và dữ liệu tổng hợp nhân tạo luôn vô hại.”** Sai: đầu ra chi tiết, nhiều truy vấn hoặc ví dụ được mô hình ghi nhớ vẫn có thể tiết lộ thông tin.
- **“Chỉ cần đánh giá một lần trước khi chia sẻ.”** Sai: người nhận, dữ liệu công khai, công nghệ và các lần phát hành tiếp theo làm thay đổi rủi ro.
- **“Giả danh hóa thì hết trách nhiệm với quyền riêng tư.”** Sai: khi dữ liệu còn có thể liên kết trở lại một cá nhân, các nghĩa vụ áp dụng cho dữ liệu cá nhân vẫn cần được xem xét và thực hiện.

## 12. Checklist trước khi phê duyệt

- [ ] Mục đích sử dụng được xác định; mỗi trường giữ lại đều có lý do.
- [ ] Đã phân loại định danh trực tiếp, gần định danh và thuộc tính cần bảo vệ.
- [ ] Đã xét tổ hợp hiếm, nguồn dữ liệu phụ trợ và lịch sử các lần chia sẻ/công bố.
- [ ] Đã thử các kịch bản liên kết, phân biệt một người, suy luận thuộc tính và sai khác truy vấn có liên quan.
- [ ] Đã chọn biện pháp kỹ thuật và quản trị phù hợp với bên nhận và cách họ truy cập.
- [ ] Đã kiểm soát khóa/bảng ánh xạ và quyền tái liên kết nếu dùng pseudonymization.
- [ ] Đã đánh giá rủi ro còn lại, hậu quả với cá nhân và điều kiện được phát hành.
- [ ] Đã ghi nhận người phê duyệt, thời hạn lưu giữ, kế hoạch xóa và thời điểm đánh giá lại.

## 13. Ghi nhớ

**Rủi ro tái nhận diện nằm ở khả năng liên kết dữ liệu với con người trong một bối cảnh cụ thể**, không chỉ ở việc tập tin còn họ tên hay không. Pseudonymization giúp hạn chế việc gắn định danh khi được thiết kế và quản lý đúng, nhưng thông thường vẫn cần bảo vệ như dữ liệu cá nhân. Anonymization đòi hỏi đánh giá cả khả năng phân biệt, liên kết và suy luận thông tin bằng các phương tiện có khả năng được sử dụng hợp lý. Một chương trình bảo vệ quyền riêng tư tốt cần tối thiểu hóa dữ liệu ngay từ đầu, kiểm định trước khi phát hành và đánh giá lại trong suốt vòng đời dữ liệu.

### Tài liệu tham khảo định hướng

- **Quy định (EU) 2016/679 (GDPR)**, Điều 4(1), Điều 4(5) và Cân nhắc 26: khái niệm dữ liệu cá nhân, giả danh hóa và yếu tố cần xét khi đánh giá khả năng nhận diện. https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **Article 29 Data Protection Working Party, Opinion 05/2014 on Anonymisation Techniques (WP216):** phân tích các tiêu chí *singling out*, *linkability*, *inference* và giới hạn của kỹ thuật ẩn danh.
- **NIST Special Publication 800-188, De-Identifying Government Datasets:** phương pháp và quản trị rủi ro khi khử định danh và chia sẻ dữ liệu. https://doi.org/10.6028/NIST.SP.800-188

Các tài liệu trên là nguồn tham khảo khái niệm và phương pháp; việc áp dụng cần đối chiếu nghĩa vụ pháp lý hiện hành tại khu vực và ngành nghề liên quan.
