# Lập data card với phạm vi đại diện và giới hạn của bộ dữ liệu

## Mục tiêu học tập

Trong chương **Dữ liệu và gán nhãn**, chất lượng của một hệ thống AI không bắt đầu từ thuật toán mà bắt đầu từ việc hiểu **dữ liệu nào đang được dùng, dữ liệu đó đại diện cho ai, nhãn mang ý nghĩa gì và kết luận nào được phép rút ra**.

Bài thuộc module **AI_MACHINE_LEARNING**, nơi người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. **Data card** là tài liệu giúp các bước ấy được kiểm chứng và không vượt quá phạm vi dữ liệu cho phép.

Sau bài học, bạn có thể:

1. Giải thích vai trò và thành phần của **data card** (thẻ mô tả dữ liệu) và phân biệt với README, data dictionary, model card.
2. Xác định rõ **đơn vị quan sát, quần thể mục tiêu, khung lấy mẫu, cách thu thập, khoảng thời gian, phạm vi địa lý/kênh và mục đích sử dụng** của dữ liệu.
3. Lượng hóa **độ bao phủ, mất cân bằng nhóm, tỷ lệ thiếu, chất lượng nhãn, trùng lặp và các khoảng trống đại diện** bằng đúng mẫu số.
4. Viết giới hạn một cách có thể hành động: dữ liệu **không bao gồm ai/cái gì**, kết luận **chưa được chứng minh**, tình huống cần kiểm tra trước khi triển khai.
5. Lập một **data card có phiên bản**, có trách nhiệm quản lý, xuất xứ, điều kiện sử dụng, yêu cầu quyền riêng tư và kế hoạch giám sát thay đổi.
6. Sử dụng data card để định hướng **chia train/validation/test**, đánh giá theo nhóm và quyết định có nên áp dụng mô hình trong một bối cảnh mới hay không.

**Thông điệp chính:** Một mô hình có điểm test cao trên mẫu đã thu thập không tự động hoạt động tốt trên **quần thể mà tổ chức muốn phục vụ**. Data card phải cho thấy khoảng cách giữa hai phạm vi đó, thay vì dùng từ «đại diện» như một lời khẳng định không có bằng chứng.

## 1. Data card là gì và giải quyết vấn đề nào?

**Data card** là tài liệu có cấu trúc mô tả **nguồn gốc, nội dung, phương pháp thu thập/gán nhãn, chất lượng, phạm vi đại diện, mục đích sử dụng và giới hạn** của một bộ dữ liệu hoặc một phiên bản dữ liệu. Nó phục vụ người xây dựng mô hình, người kiểm định, người chịu trách nhiệm dữ liệu và người ra quyết định triển khai.

Một bản data card hữu ích phải trả lời được:

- **Dữ liệu này mô tả đối tượng gì?** Một khách hàng, một phiếu yêu cầu, một lượt giao dịch, một thiết bị hay một chuỗi thời gian?
- **Dữ liệu đến từ đâu và khi nào?** Nguồn hệ thống, tiêu chí lấy mẫu, mốc thời gian, phiên bản chụp dữ liệu.
- **Ai hoặc tình huống nào được bao gồm/bị loại?** Người dùng ở kênh online có đại diện cho người dùng qua điện thoại không?
- **Nhãn do đâu mà có?** Chuyên gia gán nhãn, quy tắc nghiệp vụ, sự kiện đo được hay suy luận từ một trường sẵn có?
- **Cột nào có sẵn tại thời điểm dự đoán?** Có cột nào chỉ xuất hiện sau kết quả cần dự báo?
- **Chất lượng và sai lệch nào đã biết?** Thiếu theo nhóm, trùng lặp, nhãn không chắc chắn, thay đổi quy trình.
- **Có thể và không thể dùng dữ liệu để làm gì?** Những mục tiêu triển khai đã kiểm tra, mục tiêu chưa được hỗ trợ, các điều kiện pháp lý và quyền riêng tư.
- **Ai duy trì bản mô tả?** Khi nào phải xem xét/cập nhật lại nó?

### 1.1. Phân biệt các tài liệu liên quan

| Tài liệu | Trọng tâm | Data card bổ sung điều gì? |
| --- | --- | --- |
| **README của bộ dữ liệu** | Cách mở tệp, cấu trúc thư mục, hướng dẫn kỹ thuật | Ngữ cảnh tạo dữ liệu, phạm vi đại diện và giới hạn sử dụng. |
| **Data dictionary/schema** | Tên cột, kiểu, đơn vị, giá trị hợp lệ | Độ tin cậy của từng trường, thông tin thiếu, thời điểm sẵn có, nguồn và ý nghĩa nhãn. |
| **Data card / dataset documentation** | Toàn bộ vòng đời và điều kiện sử dụng dữ liệu | Liên kết các thông tin kỹ thuật với nguồn gốc, chất lượng, rủi ro và phạm vi áp dụng. |
| **Model card** | Mô hình cụ thể, cách đánh giá, hiệu năng, giới hạn | Data card mô tả **dữ liệu**, kể cả khi chưa huấn luyện mô hình hoặc nhiều mô hình dùng chung. |
| **Experiment log / run manifest** | Một lần chạy, seed, config, artifact và metrics | Data card mô tả phiên bản dữ liệu là đầu vào của các run. |

Không nhất thiết có một mẫu data card duy nhất cho mọi tổ chức. Tên trường có thể khác nhau; điều quan trọng là **các câu hỏi có tác động đến tính đúng đắn, khả năng khái quát hóa và quản trị dữ liệu được trả lời rõ ràng**.

### 1.2. Data card không phải giấy chứng nhận «dữ liệu tốt»

Một data card đầy đủ có thể mô tả **một bộ dữ liệu chưa phù hợp để huấn luyện**. Đó vẫn là kết quả hữu ích: nhóm dự án biết cần thu thập thêm, sửa nhãn, đổi mục tiêu hoặc hạn chế phạm vi sử dụng.

Tránh viết:

> «Bộ dữ liệu đầy đủ, đa dạng và đại diện cho mọi khách hàng.»

Trừ khi có **khung quần thể, cách lấy mẫu, số liệu kiểm tra và phạm vi cụ thể** hỗ trợ tuyên bố đó. Cách viết tốt hơn:

> «Bộ dữ liệu bao gồm các phiếu được ghi nhận trong hệ thống CRM của trung tâm A và B từ tháng 1 đến tháng 6; chưa có phiếu từ trung tâm C hoặc kênh điện thoại ghi ngoài CRM. Chưa đánh giá mức độ đại diện cho toàn bộ yêu cầu hỗ trợ.»

## 2. Bước đầu tiên: xác định bài toán và đơn vị dữ liệu

Trước khi mô tả cột hay làm sạch dữ liệu, hãy ghi **quyết định nào sẽ được hỗ trợ**.

Ví dụ xuyên suốt trong bài:

**Bài toán giả định:** Tại thời điểm một phiếu hỗ trợ được tạo ($t_0$), dự báo phiếu đó **chưa được giải quyết trong 48 giờ tiếp theo** để ưu tiên phân bổ nguồn lực.

Chúng ta gọi nhãn là `late48`:

\[
y_i=
\begin{cases}
1 & \text{nếu phiếu }i\text{ chưa được giải quyết tại }t_{0,i}+48\text{ giờ},\\
0 & \text{nếu phiếu }i\text{ đã được giải quyết tại hoặc trước mốc đó}.
\end{cases}
\]

Đây chỉ là **định nghĩa nhãn dùng cho ví dụ**; không mặc nhiên là định nghĩa trễ hạn của một tổ chức. Nếu chính sách SLA cho từng loại yêu cầu khác nhau, nhóm phải xác định lại nhãn hoặc giải thích rõ vì sao sử dụng ngưỡng 48 giờ chung.

### 2.1. Đơn vị quan sát

Đơn vị của bộ dữ liệu là **một phiếu hỗ trợ**, không phải một khách hàng và cũng không phải một lần liên hệ. Mỗi phiếu có:

- Một ID phiếu duy nhất.
- Thời gian tạo $t_0$.
- Dữ liệu đầu vào được biết **tại hoặc trước $t_0$**.
- Một nhãn xác định sau khi đã có đủ thời gian theo dõi.

Một khách hàng có thể tạo nhiều phiếu. Vì vậy, **10.000 phiếu không có nghĩa là 10.000 khách hàng độc lập**. Khi đánh giá khả năng khái quát hóa tới khách hàng mới, có thể cần chia tập theo `customer_id` (với cơ chế bảo vệ danh tính), hoặc kiểm tra phụ thuộc giữa các phiếu cùng khách hàng.

### 2.2. Các phạm vi thường bị nhầm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Target population** (quần thể mục tiêu) | Muốn áp dụng kết luận cho những ai/trường hợp nào? | Tất cả phiếu mới tại các trung tâm A, B, C từ tháng 7 trở đi. |
| **Sampling frame** (khung lấy mẫu) | Những trường hợp nào có cơ hội xuất hiện trong nguồn có thể lấy? | Phiếu được ghi nhận trong hệ thống CRM của A và B. |
| **Observed dataset** (dữ liệu quan sát được) | Những bản ghi nào thực sự có trong phiên bản dữ liệu? | Phiếu CRM đủ điều kiện từ tháng 1 đến hết tháng 6. |
| **Analysis/training subset** | Sau lọc, chia tập và loại trừ, những hàng nào được đưa vào phân tích? | Tập train giai đoạn tháng 1–4 với các cột được phê duyệt. |
| **Deployment population** | Mô hình thật sự sẽ nhận dữ liệu nào khi triển khai? | Phiếu mới của A, B và có thể C, gồm cả kênh chưa quan sát. |

**Phạm vi đại diện không phải thuộc tính chỉ có hoặc không có.** Một bộ dữ liệu có thể tương đối phù hợp cho câu hỏi về phiếu CRM ở trung tâm A trong giai đoạn tương tự, nhưng không đủ căn cứ cho phiếu điện thoại hay trung tâm C.

## 3. Nguồn gốc và cách tạo ra bộ dữ liệu

Một data card cần mô tả **quy trình tạo dữ liệu**, không chỉ tên tệp.

### 3.1. Bằng chứng về provenance (nguồn gốc)

Những thông tin cần ghi:

- Hệ thống nguồn và người/đơn vị chịu trách nhiệm.
- Điều kiện truy vấn, tiêu chí lọc và lý do loại trừ.
- Mốc thời gian sự kiện, mốc chụp dữ liệu (*snapshot*) và múi giờ.
- Quy tắc nối bảng, khóa định danh, chống trùng.
- Cách chuẩn hóa đơn vị, mã danh mục, xử lý thiếu và làm sạch.
- Thời điểm hoặc phiên bản của mã ETL/SQL.
- ID phiên bản dữ liệu, checksum/hash hoặc định danh bản snapshot bất biến nếu có thể.
- Các biến đổi được thực hiện **trước** và **sau** khi chia tập, đặc biệt những bước học tham số từ dữ liệu.

Ví dụ, cùng tên file `tickets.csv` không chứng minh dữ liệu là cùng một phiên bản. Nếu một ngày sau có phiếu bổ sung, nhãn được sửa hoặc hàng cũ bị xóa, kết quả huấn luyện có thể thay đổi. Một data card cần gắn với **phiên bản cụ thể**, không chỉ đường dẫn thay đổi theo thời gian.

### 3.2. Sơ đồ vòng đời dữ liệu

```mermaid
flowchart TD
    A["Nguồn nghiệp vụ và quy trình ghi nhận"] --> B["Khung lấy mẫu, truy vấn, mốc snapshot"]
    B --> C["Lọc điều kiện và loại trùng có ghi log"]
    C --> D["Xây nhãn theo định nghĩa và thời điểm"]
    D --> E["Kiểm tra chất lượng, bao phủ, thiếu và sai lệch"]
    E --> F["Chia train / validation / test đúng mục đích"]
    F --> G["Lập data card và gắn phiên bản bất biến"]
    G --> H["Đánh giá mô hình, nhóm và khả năng áp dụng"]
    H --> I["Giám sát dịch chuyển, sửa đổi và cập nhật data card"]
```

Không phải mọi thao tác trên sơ đồ đều nên chạy theo thứ tự cố định trong code. Ví dụ, những bước học thống kê để điền thiếu, chuẩn hóa hay chọn đặc trưng phải được **fit trên train**, dù data card có thể mô tả toàn bộ quá trình. Mục tiêu của sơ đồ là giữ dấu vết và tránh bỏ sót trách nhiệm.

### 3.3. Biến mất do quy trình ghi nhận, không phải do hành vi thực

Giả sử kênh điện thoại không tự động tạo phiếu trong CRM. Bộ dữ liệu có thể **không có** mọi yêu cầu qua điện thoại, kể cả khi chúng tồn tại ngoài đời. Đây không phải lỗi `null` có thể chữa bằng `fillna`: đó là **lỗ hổng bao phủ** ở mức khung lấy mẫu.

Cần phân biệt:

- **Missing values:** hàng đã có nhưng một trường bị thiếu.
- **Missing records:** trường hợp đáng ra nằm trong quần thể mục tiêu nhưng không xuất hiện trong dữ liệu.
- **Excluded records:** trường hợp có trong nguồn nhưng bị loại theo quy tắc.
- **Unobserved population:** nhóm hoặc kênh không nằm trong hệ thống thu thập.

Mỗi loại cần giải pháp khác nhau; một bảng tỷ lệ thiếu cột không đo được số phiếu ngoài CRM.

## 4. Phạm vi đại diện: phải so với quần thể mục tiêu

Để đánh giá *representativeness*, trước hết cần biết **quần thể nào** là chuẩn so sánh. Không thể nói «đại diện» chỉ vì có nhiều dòng.

### 4.1. Ví dụ số liệu giả định

Giả sử chúng ta có **10.000 phiếu** từ hai trung tâm trong hệ thống CRM, thời gian tạo từ **01/01 đến 30/06/2025**. Snapshot được chụp ngày **05/07/2025**, đủ sau 48 giờ kể từ cuối khoảng thu thập. Tất cả số liệu trong phần này là **giả định để luyện lập data card**, không phải dữ liệu doanh nghiệp thật.

| Nhóm | Số phiếu | Tỷ trọng trong dữ liệu | Phiếu có `late48=1` | Tỷ lệ `late48=1` trong nhóm |
| --- | ---: | ---: | ---: | ---: |
| Trung tâm A | 8.000 | 80% | 1.500 | 18,75% |
| Trung tâm B | 2.000 | 20% | 500 | 25,00% |
| Trung tâm C | **0** | **0%** | Không quan sát | **Không ước lượng được** |
| **A và B (tổng)** | **10.000** | **100%** | **2.000** | **20,00%** |

Các tỷ lệ đều sử dụng **mẫu số đúng nhóm**:

\[
P_{\mathrm{obs}}(y=1\mid A)
=\frac{1500}{8000}=18{,}75\%,
\]

\[
P_{\mathrm{obs}}(y=1\mid B)
=\frac{500}{2000}=25\%,
\]

\[
P_{\mathrm{obs}}(y=1)
=\frac{2000}{10000}=20\%.
\]

Tỷ lệ 20% của toàn bộ mẫu **không** tự động là tỷ lệ của mọi phiếu hỗ trợ trong thực tế. Nó là tỷ lệ **trong bộ dữ liệu đã thu thập**, theo định nghĩa nhãn và tiêu chí lọc của ví dụ.

### 4.2. Khác biệt giữa phân phối mẫu và phân phối sử dụng thực tế

Giả sử số liệu vận hành dự kiến cho giai đoạn triển khai có cơ cấu:

| Trung tâm | Tỷ trọng trong dữ liệu ví dụ | Tỷ trọng dự kiến của phiếu mới |
| --- | ---: | ---: |
| A | 80% | 50% |
| B | 20% | 30% |
| C | 0% | 20% |

Ta thấy hai vấn đề:

1. Trung tâm A chiếm 80% tập huấn luyện nhưng chỉ dự kiến chiếm 50% phiếu mới. Sự phân bố đã khác.
2. Trung tâm C chiếm 20% số phiếu mới nhưng **chưa có dữ liệu tương ứng**. Không thể tính hiệu năng hay tỷ lệ nhãn của C từ bộ dữ liệu này.

Nếu chỉ minh họa cách **tái trọng số mô tả** cho **phần A và B**, giả định tỷ lệ trễ nội bộ từng trung tâm chưa đổi, tỷ lệ dương ước lượng có trọng số trong phần A+B sẽ là:

\[
\frac{0{,}50\times0{,}1875
+0{,}30\times0{,}25}{0{,}50+0{,}30}
=\frac{0{,}16875}{0{,}80}
=0{,}2109375
\approx 21{,}09\%.
\]

**21,09% chỉ là con số có điều kiện trên A+B dưới một giả định mạnh.** Nó không phải dự báo đã được xác minh, và tuyệt đối không cho phép suy ra tỷ lệ dương tổng thể của A+B+C: trung tâm C không có số liệu. Muốn khái quát đến C cần khảo sát/thu thập thêm và kiểm định riêng.

### 4.3. Những chiều bao phủ nên kiểm tra

Tùy bài toán, data card có thể thống kê phân bố theo:

- Thời gian: tháng, ngày trong tuần, khung giờ, trước/sau thay đổi quy trình.
- Địa điểm hoặc đơn vị vận hành: trung tâm, chi nhánh, khu vực.
- Kênh tiếp nhận: web, ứng dụng, điện thoại, trực tiếp, qua đối tác.
- Loại yêu cầu, mức ưu tiên và ngôn ngữ.
- Thiết bị, phiên bản phần mềm, cấu hình hệ thống.
- Nhóm đối tượng quan trọng đối với khả năng áp dụng và công bằng, **nếu có cơ sở hợp pháp, đủ bảo mật và phù hợp mục đích xử lý**.
- Độ hiếm của các tình huống: nhóm sự kiện nghiêm trọng hoặc ít gặp nhưng có chi phí sai cao.

Không nhất thiết phải thu thập thêm thông tin nhạy cảm chỉ để tăng số cột trong data card. Khi cần đánh giá bất bình đẳng theo nhóm, phải cân nhắc tính cần thiết, căn cứ sử dụng, quyền truy cập, độ lớn mẫu và nguy cơ tái nhận diện.

### 4.4. Những thiên lệch thường gặp

| Nguồn sai lệch | Cơ chế | Cách phát hiện hoặc giảm |
| --- | --- | --- |
| **Coverage bias** | Một kênh/nhóm nằm ngoài khung thu thập | So nguồn dữ liệu với thống kê tổng từ vận hành; thu thập bổ sung. |
| **Selection bias** | Chỉ phiếu đã được nhập đủ thông tin mới được chọn | Ghi điều kiện lọc, phân bố trước/sau lọc và đặc điểm nhóm bị loại. |
| **Survivorship bias** | Chỉ có phiếu đã đóng, bỏ phiếu còn mở | Giữ quy tắc theo dõi đủ thời hạn, tránh loại các ca khó. |
| **Temporal bias** | Dữ liệu cũ không phản ánh quy trình mới | Chia và đánh giá theo thời gian, theo dõi thay đổi. |
| **Measurement bias** | Cùng một sự kiện được ghi khác nhau ở các trung tâm | Chuẩn hóa định nghĩa trường và kiểm toán từng nguồn. |
| **Annotation/label bias** | Nhãn phụ thuộc người gán hoặc quy trình | Rà hướng dẫn gán nhãn, lấy mẫu kiểm tra, đo bất đồng. |
| **Duplicate/entity leakage** | Một khách hàng/phiếu xuất hiện nhiều lần hoặc qua nhiều tập | Khử trùng có kiểm soát, chia theo nhóm/thời gian khi phù hợp. |

**Số liệu thống kê chỉ phát hiện dấu hiệu, không tự chứng minh nguyên nhân.** Ví dụ nhóm B có tỷ lệ trễ cao hơn có thể liên quan đến loại phiếu, cách đo, cơ cấu nhân sự hoặc chênh lệch khó khăn nghiệp vụ. Không nên suy diễn nguyên nhân chỉ từ một tỷ lệ chênh lệch.

## 5. Chất lượng dữ liệu: tỷ lệ thiếu, trùng lặp và tính hợp lệ

### 5.1. Không dừng ở phần trăm null toàn bộ

Giả sử trường `priority_at_creation` bị thiếu:

- Trung tâm A: 400/8.000 phiếu, tức **5%**.
- Trung tâm B: 600/2.000 phiếu, tức **30%**.
- Toàn bộ mẫu: 1.000/10.000 phiếu, tức **10%**.

| Nhóm | Thiếu trường priority | Tổng phiếu | Tỷ lệ thiếu |
| --- | ---: | ---: | ---: |
| A | 400 | 8.000 | 5% |
| B | 600 | 2.000 | 30% |
| **Tổng** | **1.000** | **10.000** | **10%** |

Nếu chỉ viết «priority thiếu 10%», người đọc sẽ không biết thiếu tập trung mạnh ở B. Việc điền thiếu bằng giá trị phổ biến của A có thể làm mất đặc điểm vận hành của B.

Dữ liệu có thể thiếu theo các cơ chế:

- **MCAR:** khả năng thiếu không phụ thuộc giá trị quan sát hoặc không quan sát.
- **MAR:** khả năng thiếu có thể được giải thích từ những biến đã quan sát, theo giả định mô hình.
- **MNAR:** khả năng thiếu phụ thuộc cả vào thông tin không quan sát hoặc giá trị bản thân trường bị thiếu.

**Không thể khẳng định MCAR, MAR hay MNAR chỉ bằng bảng tỷ lệ thiếu.** Chênh lệch 5%–30% chỉ cho thấy missingness liên quan tới nhóm trung tâm; phải kiểm tra cơ chế nghiệp vụ và các biến liên quan, nêu giả định khi dùng phương pháp điền thiếu.

### 5.2. Hồ sơ kiểm tra chất lượng theo trường

Một bảng ngắn trong data card có thể gồm:

| Trường | Kiểu/đơn vị | Kiểm tra | Phát hiện | Hành động |
| --- | --- | --- | --- | --- |
| `ticket_id` | Mã định danh | Duy nhất, không rỗng | Chưa có số đo trong ví dụ | Kiểm tra duplicate trước chia tập. |
| `created_at` | Timestamp, UTC hoặc múi giờ chuẩn | Không rỗng; trong khoảng thu thập | Cần xác minh | Chuẩn hóa múi giờ, kiểm tra sự kiện ngoài khoảng. |
| `center` | Danh mục | Thuộc A/B trong snapshot này | A 8.000, B 2.000 | Ghi C là ngoài phạm vi, không gán giá trị giả. |
| `priority_at_creation` | Danh mục | Mã hợp lệ, tỷ lệ thiếu theo nhóm | A thiếu 5%, B thiếu 30% | Điều tra quy trình ghi nhận và lựa chọn điền thiếu. |
| `resolved_at` | Timestamp/nullable | Nhất quán với `created_at` | Cần kiểm tra | Dùng để tạo nhãn, **không** đưa vào feature tại $t_0$. |
| `late48` | 0/1 | Dựng từ sự kiện theo quy tắc 48h | Dương 2.000/10.000 | Kiểm tra định nghĩa, thời hạn quan sát và nhãn ngoại lệ. |

Những mục «cần xác minh» là **thông tin còn thiếu** cần được giữ nguyên trong data card, không phải số đo được phép tự điền.

### 5.3. Trùng lặp phải được định nghĩa theo đơn vị

Hai hàng giống nhau có thể là:

- Bản ghi trùng của **cùng một phiếu**, do ETL lấy nhiều lần.
- Hai sự kiện cập nhật hợp lệ của cùng một phiếu, nếu nguồn ban đầu là event log.
- Hai phiếu khác nhau của cùng một khách hàng.
- Hai phiếu thật sự trùng nội dung nhưng khác ID.

Quy tắc xử lý phụ thuộc **đơn vị quan sát**. Chỉ chạy `drop_duplicates()` trên mọi cột có thể xóa các quan sát thật, còn giữ mọi bản ghi sự kiện có thể nhân một phiếu thành nhiều dòng. Data card cần nêu khóa deduplication và số hàng bị gộp/loại, nếu đã thực hiện.

## 6. Chất lượng nhãn: định nghĩa, thời điểm và bất định

### 6.1. Nhãn là kết quả của một quy trình

Trong bài toán trễ 48 giờ, nhãn `late48` được tạo từ trạng thái giải quyết tại $t_0+48$ giờ. Cần trả lời:

1. «Giải quyết» là lần đóng phiếu đầu tiên, đóng cuối cùng hay trạng thái được xác nhận?
2. Phiếu bị mở lại có được tính khác không?
3. Phiếu chuyển trung tâm có giữ cùng ID và thời điểm tạo ban đầu không?
4. Phiếu bị hủy, chuyển vào spam hoặc không hợp lệ xử lý ra sao?
5. Một phiếu còn mở sau 48 giờ nhưng chưa từng đóng có nhãn gì?
6. Bản ghi tạo trước snapshot **chưa đủ 48 giờ** có bị loại/để nhãn chưa xác định không?

Với ví dụ, quy tắc được chốt là: **nếu chưa có sự kiện đóng hợp lệ tại hoặc trước $t_0+48$ giờ thì `late48=1`**; các ngoại lệ bị hủy/mở lại cần định nghĩa riêng và hiện được ghi là **chưa đánh giá đầy đủ**. Không nên âm thầm gán mọi phiếu chưa có thời điểm đóng thành âm tính.

### 6.2. Label leakage khác việc dùng nhãn để đánh giá

Nhãn được tạo từ **tương lai** của thời điểm dự báo $t_0$, điều này **không sai**: đó là kết quả cần dự đoán. Sai lầm xảy ra khi đưa thông tin tương lai vào **đặc trưng đầu vào**.

| Trường | Có thể dùng làm feature tại thời điểm tạo phiếu? | Lý do |
| --- | --- | --- |
| Loại yêu cầu được ghi lúc $t_0$ | Có, nếu thực sự đã có tại $t_0$ | Thông tin đầu vào hợp lệ. |
| Mức ưu tiên tại $t_0$ | Có, nếu quy trình lưu lịch sử trạng thái | Phải tránh dùng giá trị ưu tiên đã được chỉnh về sau. |
| Thời gian chờ hiện tại ngay lúc tạo | Thường bằng 0 nếu định nghĩa đúng | Không nên dùng dữ liệu được tính sau khi tạo. |
| `resolved_at` | **Không** | Thời điểm giải quyết được biết sau $t_0$; dùng để tạo nhãn. |
| Số lần nhắc xử lý trong 24 giờ sau tạo | **Không** | Thông tin chỉ có trong tương lai. |
| Trạng thái «quá hạn» tính sau 48 giờ | **Không** | Gần như sao chép trực tiếp mục tiêu. |

Trong data card phải có mục **thời điểm sẵn có của từng trường** (*feature availability*). Nếu snapshot chỉ lưu trạng thái hiện tại của phiếu và ghi đè trạng thái khi cập nhật, có thể **không khôi phục được** mức ưu tiên tại thời điểm $t_0$; cần lịch sử sự kiện hoặc bản chụp thời điểm trước, không suy đoán.

### 6.3. Nhãn do người gán: tiêu chí khác với nhãn đo tự động

Nếu nhãn được gán bởi chuyên gia, data card nên ghi:

- Hướng dẫn gán nhãn (phiên bản, ví dụ dương/âm, cách xử lý trường hợp mơ hồ).
- Người gán, năng lực hoặc đào tạo; giới hạn truy cập dữ liệu.
- Số người gán mỗi mẫu, cách chọn mẫu kiểm toán và tỷ lệ được gán lại.
- Mức bất đồng; cách phân xử, quy tắc ưu tiên hoặc nhãn «không chắc chắn».
- Tỷ lệ nhãn chưa xác định và cách xử lý khi huấn luyện.
- Kiểm tra chất lượng theo **nhóm dữ liệu**, tránh chỉ một điểm tổng.

Khi tính tỷ lệ đồng thuận, cần nêu **đúng phương pháp** và số lượng mẫu được gán trùng. Ví dụ, đồng thuận thô không điều chỉnh sự đồng thuận do ngẫu nhiên; Cohen's kappa hay Krippendorff's alpha chỉ phù hợp khi các giả định về dạng nhãn/người gán và thiết kế kiểm tra được đáp ứng. Không có một ngưỡng «đủ tốt» áp dụng cho mọi nhiệm vụ.

Một **nhãn được tạo bằng quy tắc** cũng không bảo đảm đúng thực tế. Quy tắc tự động có thể phụ thuộc sai timestamp, sự kiện bị thiếu hoặc chính sách nghiệp vụ thay đổi.

## 7. Chia tập và giới hạn khái quát hóa phải được ghi trong data card

### 7.1. Vì sao chia ngẫu nhiên có thể gây ảo tưởng?

Nếu trộn toàn bộ 10.000 phiếu từ tháng 1–6 rồi chia ngẫu nhiên, tập test sẽ giống train về **giai đoạn thời gian và nhiều thực thể**. Điều đó hữu ích cho một số câu hỏi, nhưng không mô phỏng tốt việc dự báo phiếu mới sau tháng 6 nếu quy trình tiếp nhận thay đổi.

Một kế hoạch chia theo thời gian cho ví dụ:

| Tập | Khoảng thời gian tạo phiếu | Số phiếu giả định | Số `late48=1` giả định | Tỷ lệ dương |
| --- | --- | ---: | ---: | ---: |
| Train | 01/01–30/04/2025 | 6.200 | 1.220 | 19,68% |
| Validation | 01/05–31/05/2025 | 1.800 | 360 | 20,00% |
| Test | 01/06–30/06/2025 | 2.000 | 420 | 21,00% |
| **Tổng** | 01/01–30/06/2025 | **10.000** | **2.000** | **20,00%** |

Cột số lượng trong bảng là **dữ liệu giả định nhất quán** với ví dụ, không phải kết quả phân tách thực tế. Có thể cần thêm **khoảng cách thời gian bảo vệ** (embargo/gap) nếu nhãn có độ trễ dài, mẫu chồng cửa sổ hoặc đặc trưng sử dụng thông tin tổng hợp trong tương lai. Cách chia phải dựa vào thời điểm dự đoán và cách dữ liệu xuất hiện trong vận hành.

### 7.2. Những cảnh báo nên có trong data card

- Nếu cùng **khách hàng** xuất hiện ở train và test, kết quả có thể cao hơn so với bài toán khách hàng mới; cần nêu đánh giá đang đo cái gì.
- Nếu cùng **phiếu** có nhiều bản ghi tiến trình, phải tránh để các hàng của một phiếu nằm ở những tập khác nhau.
- Nếu dự báo theo thời gian, phải kiểm tra feature và nhãn không nhìn vào tương lai.
- Nếu chỉ đánh giá các trung tâm A/B, **không tự suy ra hiệu năng trên C**.
- Nếu tập test là tháng 6, nó chỉ kiểm tra một giai đoạn lịch sử; không thay thế giám sát tháng 7 và các đợt thay đổi quy trình sau này.
- Nếu có lớp hiếm, cần lưu số lượng từng lớp theo tập; một phần trăm có thể che giấu **số mẫu quá nhỏ** ở nhóm cần đánh giá.
- Nếu sử dụng dữ liệu để tối ưu nhiều siêu tham số, không dùng chính test cuối để lựa chọn mô hình.

**Data card không thay thế báo cáo đánh giá mô hình.** Nó nêu khả năng, giới hạn và điều kiện của dữ liệu; báo cáo mô hình mới kết luận các chỉ số đạt được trên từng tập và từng nhóm.

## 8. Phân tích theo nhóm và độ bất định

### 8.1. Đừng công bố tỷ lệ khi mẫu số không rõ

Mỗi số liệu nên đi kèm:

- **Tử số:** số hàng thỏa điều kiện.
- **Mẫu số:** số hàng có thể được đánh giá.
- **Khoảng thời gian và bộ lọc:** hàng nào được tính.
- **Định nghĩa biến:** thế nào là dương, thế nào là thiếu.
- **Kích thước mẫu:** có đủ để kết luận có ích không?
- **Khoảng bất định** khi cần suy luận từ mẫu ra quần thể.

Ví dụ «B có tỷ lệ dương 25%» phải đi kèm «**500/2.000 phiếu trong bộ dữ liệu ví dụ**». Tránh diễn đạt «25% khách hàng của B gặp sự cố» vì **đơn vị là phiếu**, không phải khách hàng.

### 8.2. Sai khác mô tả không chứng minh hiệu ứng

Chênh lệch tỷ lệ dương giữa B và A:

\[
25\%-18{,}75\%=6{,}25\text{ điểm phần trăm}.
\]

Đây là chênh lệch **mô tả trong bộ dữ liệu**. Để biết liệu chênh lệch có đáng tin khi tổng quát đến quần thể hay không, cần xét thiết kế lấy mẫu, trùng lặp khách hàng, thời gian, các yếu tố gây nhiễu và độ bất định. Không nên diễn giải nó như tác động **nhân quả** của việc thuộc trung tâm B.

Nếu dữ liệu là mẫu ngẫu nhiên độc lập phù hợp, có thể cân nhắc khoảng tin cậy cho tỷ lệ. Nhưng với dữ liệu ghi nhận theo quy trình, nhiều phiếu cùng khách hàng hoặc mẫu có lựa chọn, chỉ áp dụng công thức nhị thức đơn giản có thể đánh giá thấp độ bất định và **không chữa được selection bias**.

### 8.3. Nhóm nhỏ và quyền riêng tư

Trong data card công bố rộng, những ô có rất ít quan sát có thể gây rủi ro **tái nhận diện** hoặc cho kết quả thống kê thiếu ổn định. Cần:

- Chỉ công bố thống kê tổng hợp phù hợp với chính sách dữ liệu.
- Ẩn/gộp nhóm quá nhỏ khi cần và nêu quy tắc che số liệu.
- Không công bố ID cá nhân, văn bản tự do chứa thông tin riêng tư hoặc liên kết đến dữ liệu nguồn nhạy cảm.
- Nêu rõ thiếu khả năng đánh giá, không biến «không thể công bố» thành «nhóm đó không tồn tại».

Đánh giá theo nhóm cần tránh đồng thời hai sai lầm: **bỏ qua sự khác biệt thực tế** và **suy diễn quá mức từ một nhóm ít dữ liệu**.

## 9. Rủi ro quyền riêng tư, pháp lý và điều kiện sử dụng

Một data card có giá trị vận hành phải ghi rõ:

1. **Mục đích thu thập ban đầu** và cơ sở sử dụng cho mục đích mới (nếu có).
2. **Loại dữ liệu nhạy cảm** có thể tồn tại: thông tin liên hệ, nội dung phiếu, định danh, mã thiết bị hoặc thông tin đặc biệt khác.
3. **Biện pháp giảm thiểu:** tối thiểu hóa dữ liệu, loại định danh trực tiếp, kiểm soát quyền truy cập, mã hóa, giới hạn thời gian lưu giữ.
4. **Quyền sử dụng/chia sẻ:** nội bộ, đối tác hoặc công khai; giới hạn cấp phép và hợp đồng liên quan.
5. **Những mục đích bị cấm hoặc chưa được phê duyệt:** ví dụ chấm điểm cá nhân từ dữ liệu hỗ trợ chỉ được thu thập cho vận hành.
6. **Thời gian lưu và cơ chế xóa/cập nhật**, bao gồm cách xử lý bản snapshot đã lưu.
7. **Trách nhiệm quản lý và kênh báo lỗi**, yêu cầu rà soát khi có dữ liệu mới hoặc thay đổi mục đích.

**Khử định danh không đồng nghĩa loại bỏ mọi rủi ro riêng tư.** Dữ liệu kết hợp nhiều trường vẫn có thể cho phép tái nhận diện; bản data card công khai chỉ nên cung cấp thông tin phù hợp để hiểu giới hạn, không tiết lộ dữ liệu nhạy cảm.

Bài học này không thay thế tư vấn tuân thủ pháp luật cụ thể. Những yêu cầu hợp đồng và pháp lý phụ thuộc địa điểm, loại dữ liệu, tổ chức và mục đích xử lý; data card phải ghi **tình trạng kiểm tra thực tế**, không tự đánh dấu «đã hợp pháp» khi chưa được xác minh.

## 10. Mẫu data card thực hành

Dưới đây là mẫu có thể điều chỉnh cho nhiều bộ dữ liệu. Dấu `[cần điền]` biểu thị **chỗ chưa có thông tin**; không phải lời xác nhận rằng công việc đã hoàn thành.

```markdown
# DATA CARD: [Tên bộ dữ liệu] — [Phiên bản]

## A. Thông tin nhận dạng
- Dataset ID / Version: [cần điền]
- Chủ sở hữu / người phụ trách: [cần điền]
- Ngày chụp snapshot / ngày cập nhật: [cần điền]
- Nơi lưu nội bộ, định danh bất biến / checksum: [cần điền]
- Trạng thái: draft / reviewed / deprecated
- Người đánh giá / thời điểm đánh giá: [cần điền]

## B. Mục đích và phạm vi
- Bài toán dự kiến: [cần điền]
- Đơn vị quan sát: [cần điền]
- Quần thể mục tiêu / nơi dự kiến triển khai: [cần điền]
- Khung lấy mẫu và đơn vị thực sự được quan sát: [cần điền]
- Thời gian, địa điểm, kênh, hệ thống thu thập: [cần điền]
- Đối tượng/tình huống bị loại hoặc chưa thu thập: [cần điền]
- Cách sử dụng phù hợp và không phù hợp: [cần điền]

## C. Nguồn gốc và tạo dữ liệu
- Nguồn và quyền sử dụng: [cần điền]
- Tiêu chí lọc / truy vấn / ETL version: [cần điền]
- Cách kết hợp bảng, loại trùng, chính sách xử lý thiếu: [cần điền]
- Tần suất cập nhật, tính bất biến snapshot: [cần điền]
- Các thay đổi so với phiên bản trước: [cần điền]

## D. Cấu trúc và nhãn
- Số hàng, số đối tượng duy nhất, đơn vị đếm: [cần điền]
- Cột quan trọng, kiểu, đơn vị, ý nghĩa: [cần điền]
- Thời điểm các cột đầu vào sẵn có: [cần điền]
- Định nghĩa nhãn, quy tắc và thời điểm xác nhận: [cần điền]
- Nguồn nhãn / hướng dẫn gán nhãn / xử lý bất đồng: [cần điền]
- Nhãn thiếu, không chắc chắn, ngoại lệ: [cần điền]

## E. Chất lượng và đại diện
- Tỷ lệ lớp (tử số/mẫu số): [cần điền]
- Phân bố theo nhóm quan trọng và giai đoạn: [cần điền]
- Thống kê quần thể mục tiêu dùng để đối chiếu: [cần điền]
- Tỷ lệ thiếu theo cột và nhóm: [cần điền]
- Trùng lặp, ngoại lệ, lỗi logic/timestamp: [cần điền]
- Kiểm toán nhãn, sai lệch và bất định: [cần điền]
- Nhóm/kênh/thời kỳ chưa có dữ liệu: [cần điền]
- Những gì chưa thể kết luận: [cần điền]

## F. Đánh giá và điều kiện áp dụng
- Cách chia train/validation/test và lý do: [cần điền]
- Rủi ro leakage, group/time shift: [cần điền]
- Đánh giá bổ sung bắt buộc trước triển khai: [cần điền]
- Chỉ số giám sát khi dữ liệu thay đổi: [cần điền]
- Điều kiện dừng, thu thập thêm hoặc giới hạn triển khai: [cần điền]

## G. Quản trị và vòng đời
- Độ nhạy, quyền truy cập, điều kiện cấp phép: [cần điền]
- Biện pháp bảo vệ và thời gian lưu: [cần điền]
- Giới hạn chia sẻ và mục đích bị cấm: [cần điền]
- Kênh báo lỗi và người quyết định cập nhật: [cần điền]
- Lịch sử phiên bản và ngày rà soát tiếp theo: [cần điền]
```

### 10.1. Cách dùng mẫu mà không biến thành thủ tục hình thức

- **Bắt đầu từ những quyết định đã biết.** Chẳng hạn «chưa có dữ liệu trung tâm C» là một thông tin quan trọng, dù phần ước lượng hiệu năng trên C chưa thể điền.
- **Ghi nguồn của số liệu.** «8.000 phiếu tại A» cần xác định là thống kê từ snapshot nào và theo điều kiện lọc gì.
- **Không ép mọi câu trả lời thành một số.** Các câu hỏi như «có đại diện không?» phải có phạm vi, bằng chứng và giới hạn, không chỉ ô checkbox Có/Không.
- **Phân biệt đã kiểm chứng, suy luận và giả định.** Ví dụ cơ cấu dự kiến 50/30/20 cần được đánh dấu là **giả định dự báo vận hành** nếu chưa phải số liệu đo.
- **Đặt người chịu trách nhiệm cho mục còn thiếu.** «Chưa xác minh» nên đi kèm hành động tiếp theo, mốc rà soát và tác động đến việc sử dụng.
- **Gắn data card với chính phiên bản dữ liệu.** Khi logic nhãn/ETL thay đổi, cần cập nhật phiên bản và đánh giá lại tác động, thay vì ghi đè lịch sử.

## 11. Ví dụ data card đã điền một phần, có giới hạn rõ ràng

Đây là **bản minh họa giả định** cho bộ dữ liệu phiếu hỗ trợ nói trên. Tên trung tâm và số liệu A/B/C chỉ dùng để luyện tập, **không phải hồ sơ của tổ chức thật**.

### 11.1. Tóm tắt card

| Trường | Nội dung của bản minh họa |
| --- | --- |
| **ID phiên bản** | `tickets-late48-demo/v1` — tên ví dụ; chưa có checksum thực. |
| **Mục tiêu** | Dự báo từ thời điểm tạo phiếu liệu có chưa giải quyết sau 48 giờ hay không. |
| **Đơn vị** | Một phiếu CRM duy nhất sau khi áp dụng quy tắc chống trùng thích hợp. |
| **Nguồn** | CRM của trung tâm A và B; loại ngoài CRM chưa được đo. |
| **Thời gian tạo** | 01/01–30/06/2025; snapshot giả định 05/07/2025. |
| **Quy mô** | 10.000 phiếu (A 8.000, B 2.000); số khách hàng duy nhất **chưa biết**. |
| **Nhãn** | `late48=1` nếu chưa giải quyết tại $t_0+48$ giờ; dương 2.000/10.000 (20%). |
| **Nhóm** | A: 1.500/8.000 dương (18,75%); B: 500/2.000 (25%). |
| **Chất lượng minh họa** | `priority_at_creation` thiếu 400/8.000 ở A, 600/2.000 ở B. |
| **Chia tập minh họa** | Train tháng 1–4: 6.200; validation tháng 5: 1.800; test tháng 6: 2.000. |
| **Đích triển khai dự kiến** | Phiếu mới từ A/B/C; cơ cấu 50%/30%/20% **chỉ là giả định**. |
| **Khoảng trống lớn** | Không có dữ liệu C; kênh ngoài CRM chưa được định lượng; chưa đo duplicate theo khách hàng. |
| **Quyền riêng tư** | Không công bố văn bản phiếu, ID hoặc dữ liệu cá nhân; tình trạng kiểm tra quyền sử dụng cần xác nhận. |
| **Tình trạng** | Draft minh họa; **chưa đủ cơ sở phê duyệt triển khai trên C**. |

### 11.2. Những câu giới hạn nên viết nguyên văn

**Phạm vi và đại diện.** Bộ dữ liệu mô tả các phiếu CRM của trung tâm A và B trong sáu tháng được xét. Nó **không có** quan sát từ C và chưa lượng hóa số phiếu ngoài CRM; vì vậy **không đủ bằng chứng về tính đại diện cho A+B+C**.

**Thời gian.** Nhãn được tính theo ngưỡng 48 giờ, với snapshot sau khi cửa sổ quan sát khép lại. Dữ liệu chưa kiểm tra các thay đổi quy trình từ tháng 7/2025 trở đi.

**Chất lượng.** Trường mức ưu tiên lúc tạo thiếu ở B nhiều hơn A; cần xác minh nguyên nhân và cách dùng đặc trưng này, thay vì mặc định điền thiếu dựa trên toàn bộ dữ liệu.

**Đánh giá.** Chia theo thời gian được đề xuất để kiểm tra phiếu tương lai, nhưng chưa có kết quả mô hình hoặc kiểm định theo nhóm. Không được diễn giải tỷ lệ dương 20% là **hiệu năng mô hình**.

**Điều kiện sử dụng.** Có thể dùng bản minh họa để thử quy trình làm sạch, chia tập và huấn luyện trong phạm vi đã xác định. Trước khi triển khai với C, cần thu thập/đánh giá dữ liệu C và các kênh liên quan, đồng thời xác minh tính hợp lệ của nhãn, chính sách quyền riêng tư và điều kiện vận hành.

### 11.3. Những hạng mục chưa được phép tự kết luận

Bản card này **không tự xác nhận**:

- Tỷ lệ trễ thực tế của toàn bộ tổ chức.
- Độ chính xác, recall hay calibration của bất kỳ mô hình nào.
- Mức độ phân bố khách hàng duy nhất giữa train/validation/test.
- Mức sai lệch của phiếu ngoài CRM.
- Khả năng đáp ứng của hệ thống với trung tâm C.
- Tình trạng chấp thuận sử dụng dữ liệu, quyền được chia sẻ và mức độ bảo mật thực tế.

Data card tốt là tài liệu **minh bạch về những điều chưa biết**, không phải bản điền cho đủ tất cả ô.

## 12. Quy trình kiểm tra số liệu và tự động hóa một phần data card

Một phần card có thể được tạo tự động từ dữ liệu đã được cho phép truy cập: tổng số hàng, tỷ lệ nhãn, tỷ lệ thiếu và phân bố theo nhóm. Phần **nguồn gốc, quyết định lọc, mục tiêu sử dụng, lý do giới hạn và phê duyệt** vẫn cần con người xác nhận.

Ví dụ sử dụng `pandas` với một DataFrame `df` đã được chuẩn bị **đúng một dòng mỗi phiếu**, có các cột `ticket_id`, `center`, `late48` và `priority_at_creation`:

```python
import pandas as pd


def summarize_for_data_card(df: pd.DataFrame) -> pd.DataFrame:
    required = {
        "ticket_id", "center", "late48", "priority_at_creation"
    }
    missing_columns = required - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    if df["ticket_id"].isna().any():
        raise ValueError("ticket_id contains missing values")
    if df["ticket_id"].duplicated().any():
        raise ValueError("Expected one row per unique ticket_id")
    if not df["late48"].isin([0, 1]).all():
        raise ValueError("late48 must be fully labeled as 0/1")

    result = (
        df.groupby("center", dropna=False)
          .agg(
              n_tickets=("ticket_id", "size"),
              n_late48=("late48", "sum"),
              n_missing_priority=(
                  "priority_at_creation",
                  lambda s: s.isna().sum()
              ),
          )
    )

    result["late48_rate"] = (
        result["n_late48"] / result["n_tickets"]
    )
    result["missing_priority_rate"] = (
        result["n_missing_priority"] / result["n_tickets"]
    )
    return result.reset_index()


# Chi chay voi du lieu da duoc phep phan tich:
# summary = summarize_for_data_card(df)
# print(summary.to_string(index=False))
```

**Đọc đúng mục đích của mã:**

- Hàm kiểm tra các cột bắt buộc, ID phiếu và nhãn, tránh im lặng tạo báo cáo với dữ liệu sai định dạng.
- Mẫu số của mỗi tỷ lệ là **số phiếu trong nhóm**, không phải số mẫu toàn bộ.
- Hàm không tính độ bao phủ của **quần thể ngoài CRM** vì những trường hợp đó không nằm trong `df`.
- Hàm không khẳng định sự thiếu dữ liệu là ngẫu nhiên và cũng không tự suy ra hiệu năng mô hình.
- Kết quả nhóm nhỏ cần được **kiểm tra quyền công bố** trước khi đưa vào tài liệu chia sẻ.
- Mã chỉ minh họa thao tác thống kê; không chạy trên dữ liệu thực của người học trong bài này.

Ngoài việc tạo thống kê, một pipeline quản trị dữ liệu có thể kiểm tra phiên bản schema, ghi hash snapshot, đánh dấu những trường thay đổi định nghĩa và mở yêu cầu rà soát data card. **Không tự động xác nhận «đủ đại diện»** chỉ dựa trên việc các ô dữ liệu không rỗng.

## 13. Từ giới hạn dữ liệu đến quyết định sử dụng

Một data card nên liên kết **phát hiện → tác động → hành động → điều kiện kết luận**.

| Phát hiện | Tác động tiềm năng | Hành động cần làm | Kết luận hiện tại |
| --- | --- | --- | --- |
| Không có trung tâm C | Không biết phân phối/hiệu năng trên C | Thu thập, đánh giá C riêng hoặc giới hạn phạm vi triển khai | Chưa thể tuyên bố phù hợp cho C. |
| A chiếm 80% mẫu nhưng dự kiến 50% phiếu mới | Điểm tổng có thể nghiêng về A | Phân tích theo trung tâm, so với cơ cấu mục tiêu, cân nhắc đánh giá có trọng số phù hợp | Kết quả mẫu không đại diện tự động cho phân phối mới. |
| Priority thiếu 30% ở B | Cách xử lý thiếu có thể gây sai lệch theo nhóm | Điều tra quy trình, kiểm thử tiền xử lý trên train và theo dõi hiệu năng tại B | Chưa thể coi tính thiếu là không ảnh hưởng. |
| Có nhiều phiếu trên một khách hàng | Nguy cơ phụ thuộc mẫu và leakage qua nhóm | Kiểm tra số khách hàng duy nhất; chia nhóm nếu đánh giá khách hàng mới | Điểm trên phiếu có thể không khái quát sang khách hàng mới. |
| Nhãn cần thông tin sau 48 giờ | Không thể dùng nhãn tức thời; có nguy cơ label leakage | Đóng cửa sổ quan sát, chỉ dùng feature có tại $t_0$ | Phải kiểm tra thời gian sẵn có từng cột. |
| Kênh ngoài CRM không được ghi | Thiếu nhóm quần thể mục tiêu | Đối chiếu thống kê nguồn khác, quyết định thu thập bổ sung | Không có cơ sở suy ra cho kênh ngoài CRM. |
| Quy trình thay đổi sau tháng 6 | Có thể xảy ra temporal shift | Đánh giá ngoài mẫu theo thời gian, theo dõi drift | Chưa xác minh dữ liệu cho giai đoạn mới. |

Khi một giới hạn có tác động lớn nhưng chưa thể giải quyết, phương án có trách nhiệm có thể là **giảm phạm vi dùng**, triển khai thử có kiểm soát, yêu cầu người giám sát hoặc tạm dừng đến khi có thêm bằng chứng.

## 14. Bảo trì data card và vòng đời dữ liệu

Data card cần được **cập nhật theo thay đổi thực tế**, không chỉ được viết một lần khi dự án bắt đầu.

### 14.1. Những thay đổi nên tạo bản rà soát hoặc phiên bản mới

- Nguồn hệ thống hoặc tiêu chí thu thập thay đổi.
- Mở rộng sang trung tâm, ngôn ngữ, khu vực hoặc kênh mới.
- Quy tắc nhãn thay đổi (ví dụ từ 48 giờ thành SLA riêng từng loại phiếu).
- Hệ thống được bổ sung cột mới hoặc thay đơn vị, mã danh mục, định nghĩa timestamp.
- Thay đổi cơ chế loại trùng hoặc lọc những phiếu chưa đủ thời gian theo dõi.
- Phát hiện nhãn sai trên một nhóm lớn, phải sửa snapshot.
- Bổ sung dữ liệu ngoài khoảng thời gian trước và thay đổi cách chia.
- Có yêu cầu pháp lý/hợp đồng mới, thay đổi quyền truy cập hoặc thời hạn lưu.
- Kết quả giám sát cho thấy phân phối và sai số khác đáng kể với lúc phê duyệt.

### 14.2. Lịch sử phiên bản gợi ý

| Phiên bản | Nội dung thay đổi | Tác động cần rà soát |
| --- | --- | --- |
| `v1.0` | Snapshot và data card đầu tiên | Xác nhận nguồn, định nghĩa nhãn và phạm vi. |
| `v1.1` | Sửa câu mô tả, không thay bytes của dữ liệu | Kiểm tra tài liệu và minh bạch sửa đổi. |
| `v2.0` | Thay logic nhãn hoặc mở rộng dữ liệu | Kiểm tra lại training/evaluation, so sánh được với phiên bản cũ hay không. |

Quy ước version là **ví dụ**, không phải chuẩn bắt buộc. Quan trọng là nhóm có thể đối chiếu **mô hình nào dùng phiên bản nào**, và ai có quyền cập nhật hoặc ngừng sử dụng một snapshot.

### 14.3. Những ai nên tham gia đánh giá?

- **Data owner/steward:** xác nhận nguồn, cách thu thập và quyền dùng.
- **Người gán nhãn/chuyên gia nghiệp vụ:** xác nhận nhãn, ngoại lệ và chi phí sai.
- **Data/ML engineer:** kiểm tra schema, ETL, thời điểm feature, split và khả năng tái tạo.
- **Người đánh giá mô hình:** xem mức bao phủ, sai số và đánh giá theo nhóm.
- **Đầu mối quyền riêng tư/an toàn/pháp chế khi phù hợp:** xem dữ liệu nhạy cảm, điều kiện chia sẻ và rủi ro lạm dụng.
- **Người quyết định triển khai:** xác nhận phạm vi áp dụng và điều kiện theo dõi.

Nếu tổ chức nhỏ, một người có thể phụ trách nhiều vai trò; tuy nhiên **trách nhiệm và bằng chứng kiểm tra vẫn cần rõ ràng**.

## 15. Bài tập tự kiểm tra

### Bài 1: Chỉ ra quần thể mục tiêu và mẫu quan sát

Một tổ chức muốn triển khai dự báo cho phiếu hỗ trợ của A, B và C, nhưng bộ dữ liệu chỉ lấy từ CRM của A và B.

**Câu hỏi:** Dữ liệu đại diện được cho phạm vi nào? Có thể tuyên bố mô hình đã được đánh giá cho C không?

**Tự đối chiếu:** Dữ liệu quan sát mới có thể mô tả **phiếu CRM A/B theo tiêu chí và khoảng thời gian đã nêu**. Chưa có bằng chứng về C, nên không thể tuyên bố mô hình đã được đánh giá hay phù hợp cho C. Ngay với A/B, cần kiểm tra mức bao phủ của CRM và những phiếu bị loại.

### Bài 2: Tính tỷ lệ theo đúng mẫu số

Trung tâm A có 8.000 phiếu, 1.500 nhãn dương; B có 2.000 phiếu, 500 nhãn dương.

**Câu hỏi:** Tính tỷ lệ dương tại A, B và toàn mẫu.

**Tự đối chiếu:** A: $1500/8000=18{,}75\%$; B: $500/2000=25\%$; toàn mẫu: $(1500+500)/(8000+2000)=20\%$. Không lấy trung bình đơn giản $(18{,}75+25)/2$ rồi gọi đó là tỷ lệ toàn bộ mẫu, vì hai nhóm có kích thước khác nhau.

### Bài 3: Phân biệt thiếu giá trị và thiếu nhóm

Trong dữ liệu A/B, `priority_at_creation` thiếu 1.000/10.000 hàng. Không có phiếu C.

**Câu hỏi:** Hai vấn đề có thể cùng giải quyết bằng điền `priority_at_creation` không?

**Tự đối chiếu:** Không. Thiếu priority là **missing values trên các hàng đã có**; thiếu C là **coverage gap**. Điền một cột không tạo dữ liệu thật cho nhóm chưa được thu thập.

### Bài 4: Kiểm tra tỷ lệ thiếu theo nhóm

A thiếu priority 400/8.000; B thiếu 600/2.000.

**Câu hỏi:** Vì sao chỉ ghi «10% thiếu» là chưa đủ?

**Tự đối chiếu:** Tỷ lệ toàn bộ là $(400+600)/10\,000=10\%$, nhưng A chỉ thiếu $5\%$ còn B thiếu $30\%$. Tính thiếu phân bố không đều, có thể liên quan quy trình và ảnh hưởng khác nhau tới mô hình trên các nhóm.

### Bài 5: Nhận diện label leakage

Mô hình dự báo trễ 48 giờ tại thời điểm tạo phiếu. Bộ feature có `resolved_at` và «số lần nhắc trong 24 giờ sau tạo».

**Câu hỏi:** Các cột đó có phù hợp không?

**Tự đối chiếu:** Không. Cả hai đều chứa thông tin chỉ có **sau** $t_0$; `resolved_at` còn được dùng để tạo nhãn. Cần chỉ dùng những đặc trưng thực sự sẵn có trước hoặc tại thời điểm dự báo, với lịch sử trạng thái đáng tin.

### Bài 6: Đọc giới hạn của tập test

Nhóm chia train tháng 1–4, validation tháng 5, test tháng 6 và đạt điểm cao.

**Câu hỏi:** Có thể khẳng định mô hình tốt trên trung tâm C và trong năm tiếp theo chưa?

**Tự đối chiếu:** Chưa. Test tháng 6 đo hiệu năng trên các phiếu thuộc phạm vi có dữ liệu trong giai đoạn đó. Chưa có dữ liệu C và chưa kiểm chứng trước những thay đổi về quy trình, quần thể hay thời gian tương lai.

### Bài 7: Kiểm tra suy diễn từ số liệu

B có tỷ lệ trễ 25%, A 18,75%. Một người kết luận «quy trình ở B gây trễ hơn A đúng 6,25 điểm phần trăm».

**Câu hỏi:** Điểm nào chưa hợp lý?

**Tự đối chiếu:** Chênh lệch $6{,}25$ điểm phần trăm là **mô tả tỷ lệ trong bộ dữ liệu**, không chứng minh quan hệ nhân quả. Loại phiếu, mức khó, kênh, thời gian và cách đo có thể khác nhau. Phải ghi đúng phạm vi và chưa khẳng định nguyên nhân.

### Bài 8: Viết giới hạn có thể hành động

Data card ghi: «Có thể còn thiếu một số dữ liệu.»

**Câu hỏi:** Viết lại để người ra quyết định biết cần làm gì.

**Tự đối chiếu:** Ví dụ: «Snapshot chỉ gồm phiếu CRM của A và B trong 01–06/2025; không có phiếu C và chưa kiểm tra kênh điện thoại ngoài CRM. Trước khi triển khai cho C hoặc toàn bộ kênh tiếp nhận, cần thu thập và đánh giá riêng những nhóm đó; hiện chỉ kết luận trong phạm vi A/B CRM đã quan sát.»

### Bài 9: Phân biệt điểm dương và độ chính xác

Bộ dữ liệu có 2.000/10.000 phiếu `late48=1`. Một báo cáo viết «mô hình chính xác 20%».

**Câu hỏi:** Vì sao phát biểu này sai?

**Tự đối chiếu:** $20\%$ ở đây là **tỷ lệ nhãn dương trong dữ liệu**, không phải chỉ số hiệu năng của mô hình. Độ chính xác phải được tính từ **dự đoán và nhãn thật** trên tập đánh giá thích hợp; data card chỉ cung cấp thông tin bối cảnh và cơ sở dữ liệu.

### Bài 10: Quyết định cập nhật phiên bản

Quy định nghiệp vụ thay nhãn từ «chưa giải quyết sau 48 giờ» sang «quá SLA riêng cho từng loại yêu cầu».

**Câu hỏi:** Có nên giữ nguyên dataset ID và data card mà không ghi thay đổi không?

**Tự đối chiếu:** Không. Định nghĩa nhãn và có thể cả phân phối lớp đã thay đổi. Cần ghi lịch sử/phiên bản mới, cập nhật quy tắc tính nhãn, kiểm tra lại dữ liệu và tính so sánh được của các mô hình hoặc thực nghiệm đã dùng nhãn cũ.

## 16. Checklist trước khi công bố hoặc sử dụng data card

- [ ] **Mục đích và đơn vị quan sát** được nêu rõ; không nhầm số hàng với số cá nhân.
- [ ] Phân biệt **quần thể mục tiêu**, khung lấy mẫu, tập quan sát được và phạm vi triển khai.
- [ ] Có nguồn, thời gian, địa điểm/kênh, tiêu chí lọc và snapshot/version truy vết được.
- [ ] Giải thích **đối tượng/tình huống được bao gồm và không được bao gồm**.
- [ ] Các thống kê kèm **tử số, mẫu số, nhóm và khoảng thời gian**.
- [ ] Có thông tin về nhãn, cách gán/kiểm tra nhãn, ngoại lệ và thời điểm xác nhận.
- [ ] Phân tích tỷ lệ thiếu, trùng lặp, hợp lệ và chất lượng **theo nhóm quan trọng**.
- [ ] Rà soát nguy cơ **feature/label leakage**, phụ thuộc đối tượng và cách chia dữ liệu.
- [ ] Nêu rõ giới hạn sử dụng, các quần thể chưa được kiểm chứng và điều kiện cần thu thập thêm.
- [ ] Xem xét bảo vệ dữ liệu, mục đích sử dụng, quyền chia sẻ và nguy cơ tái nhận diện.
- [ ] Nêu người chịu trách nhiệm, trạng thái rà soát, lịch sử và kế hoạch cập nhật.
- [ ] Kết luận chỉ nói những điều **được bằng chứng của phiên bản dữ liệu hiện tại hỗ trợ**.

## Ghi nhớ

**Data card** là lời giải thích có kiểm chứng về **bộ dữ liệu được tạo ra như thế nào, chứa những gì, có thể đại diện cho phạm vi nào và không được suy rộng tới đâu**. Phạm vi đại diện phải gắn với **quần thể mục tiêu, khung lấy mẫu và sự khác biệt giữa dữ liệu quan sát với môi trường triển khai**, không chỉ với kích thước mẫu lớn.

Hãy trình bày số liệu theo đúng đơn vị, có tử số và mẫu số; ghi các nhóm chưa xuất hiện, nhãn chưa chắc chắn, trường bị thiếu, quy trình có thể tạo leakage và các giới hạn quyền riêng tư. Nếu một thông tin quan trọng chưa được đo, hãy **nêu rõ chưa biết và hành động cần làm**, thay vì giả định rằng nó không ảnh hưởng.

Trong toàn bộ quy trình xây dựng hệ thống AI và ML, data card giúp nhóm **chọn bài toán phù hợp với dữ liệu, thiết kế đánh giá đáng tin, phân tích sai số có bối cảnh và đưa ra quyết định triển khai trong phạm vi đã được chứng minh**, chứ không chỉ chạy mô hình đến khi có một con số đẹp.

