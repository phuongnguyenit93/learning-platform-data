# Nhận diện lỗi nhập liệu, lỗi đo lường và lỗi chuyển đổi

## Mục tiêu học tập

Trong chương **Tính chính xác** của module **DATA_QUALITY**, câu hỏi trung tâm không phải chỉ là “giá trị có đúng định dạng không?” mà là **“giá trị có phản ánh đúng sự thật nghiệp vụ hoặc đại lượng thực tế mà nó đại diện không?”**.

Một cột số cân nặng có thể không NULL, có kiểu NUMERIC, nằm trong khoảng cho phép và vẫn sai vì nhân viên gõ nhầm, cảm biến đo lệch hoặc pipeline chuyển đơn vị không đúng. Ba lỗi này có biểu hiện giống nhau tại bảng đích nhưng **nguyên nhân gốc, bằng chứng và cách khắc phục khác nhau**.

Bài học kết nối đánh giá độ chính xác với những chiều chất lượng khác của DATA_QUALITY: **đầy đủ, hợp lệ, nhất quán, duy nhất và kịp thời**. Người học sẽ thực hành data profiling, thiết kế quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và kiểm soát pipeline bằng **SQL/PostgreSQL** và **Java 17**.

Sau bài học, bạn có thể:

1. Nhận diện và phân biệt **lỗi nhập liệu (data-entry error)**, **lỗi đo lường (measurement error)** và **lỗi chuyển đổi (transformation error)**.
2. Phân biệt **độ chính xác**, **tính hợp lệ**, **độ đầy đủ** và **độ chụm/độ lặp lại**, tránh lấy kiểm tra kiểu dữ liệu làm bằng chứng đúng sự thật.
3. Xây dựng chuỗi bằng chứng **giá trị tham chiếu → đầu vào thô → số đo → kết quả biến đổi**, truy vết sai lệch ở đúng công đoạn.
4. Đo tỷ lệ đạt theo **dung sai được phê duyệt**, số trường hợp vi phạm và số **chưa thể đánh giá** với tử số, mẫu số rõ ràng.
5. Viết SQL và Java để so sánh giá trị, phát hiện sai lệch có hệ thống, lỗi đơn vị, thiếu dữ liệu và kết quả không khớp nguồn.
6. Đề xuất cách xác minh, quarantine, sửa nguồn, replay và giám sát ngăn lỗi tái diễn.

> **Nguyên tắc:** Sai lệch ở bảng đích không tự cho biết do ai hoặc bước nào gây ra. Muốn phân loại nguyên nhân, cần **bằng chứng độc lập**, **dữ liệu trước/sau từng công đoạn** và **hợp đồng đo lường rõ ràng**.

## 1. Độ chính xác là gì và khác những chiều chất lượng khác thế nào?

**Accuracy (độ chính xác)** là mức độ giá trị dữ liệu phù hợp với sự thật hoặc **giá trị tham chiếu đáng tin cậy**, trong bối cảnh sử dụng và mức dung sai đã xác định.

Ví dụ: hệ thống ghi trọng lượng kiện hàng là **1.250 g**, trong khi cân chuẩn và quy trình kiểm định tại cùng thời điểm xác nhận **1.000 g**. Trọng lượng ghi nhận có kiểu số hợp lệ nhưng không chính xác.

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Đầy đủ (completeness)** | Giá trị hoặc bản ghi cần có đã xuất hiện chưa? | Trọng lượng không NULL |
| **Hợp lệ (validity)** | Giá trị có tuân theo kiểu, miền và luật quy định không? | Trọng lượng là số không âm |
| **Chính xác (accuracy)** | Giá trị có khớp thực tế/nguồn chứng thực trong dung sai không? | Giá trị đúng trọng lượng thực trong ±5 g |
| **Nhất quán (consistency)** | Những bản biểu diễn cùng khái niệm có phù hợp quy tắc liên hệ không? | Trọng lượng g = trọng lượng kg × 1.000 |
| **Duy nhất (uniqueness)** | Có đúng một bản ghi cho khóa nghiệp vụ cần duy nhất không? | Không có hai sự kiện cân trùng event_id |
| **Kịp thời (timeliness)** | Thời gian nhận, đo hoặc cập nhật có đáp ứng yêu cầu không? | Kết quả cân được xử lý trong thời hạn SLA |

Một giá trị có thể **hợp lệ về định dạng nhưng không chính xác**, hoặc chính xác ở thời điểm đo nhưng **không còn hiện hành** khi được sử dụng. Tương tự, hai hệ thống có thể nhất quán vì cùng sao chép **một giá trị sai**: consistency không tự chứng minh accuracy.

### 1.1. Độ chính xác, độ chụm và độ phân giải

Trong lĩnh vực đo lường, cần phân biệt:

- **Độ chính xác (accuracy):** mức gần đúng so với giá trị tham chiếu.
- **Độ chụm (precision/repeatability):** các lần đo lặp lại gần nhau đến mức nào, trong điều kiện quy định.
- **Độ phân giải (resolution):** bước thay đổi nhỏ nhất mà thiết bị hoặc hệ thống thể hiện được.
- **Độ lệch (bias):** sai số có hướng, thường được ước lượng từ nhiều mẫu so với chuẩn.
- **Độ không đảm bảo đo (measurement uncertainty):** biểu diễn mức độ không chắc chắn của kết quả đo, phụ thuộc phương pháp và chuẩn.

Một cân luôn đọc **1.010 g** khi đặt vật chuẩn **1.000 g** có thể rất lặp lại nhưng bị **lệch +10 g**. Một cân đọc 992, 1.009, 1.002 và 997 g có độ phân tán đáng kể dù trung bình gần 1.000 g. Không nên thay thế đánh giá accuracy bằng kiểm tra “số liệu khá ổn định”.

### 1.2. Cần một nguồn sự thật phù hợp

Một giá trị tham chiếu có thể đến từ:

- Chứng từ nghiệp vụ đã được đối soát với chủ nguồn.
- Cân chuẩn/thiết bị đã được hiệu chuẩn còn hiệu lực.
- Bảng master có quyền sở hữu và quy trình kiểm soát thay đổi.
- Số liệu đo độc lập được kiểm chứng tại cùng đối tượng và cùng thời điểm.
- Quy tắc đối soát giữa các chứng từ, chẳng hạn giá trị giao dịch xác nhận từ cổng thanh toán.

**Không nên mặc nhiên coi cùng một bảng hay bản sao của nó là nguồn sự thật.** Nếu hai cột đều được tạo từ cùng raw input lỗi, chúng có thể khớp nhau hoàn toàn mà vẫn sai. Cần ghi rõ **nguồn tham chiếu, thời điểm, phiên bản, đơn vị, độ tin cậy và phạm vi áp dụng**.

## 2. Ba nhóm lỗi cần phân biệt

### 2.1. Lỗi nhập liệu

Lỗi nhập liệu xuất hiện khi giá trị được ghi vào hệ thống **không khớp với thông tin người dùng hoặc chứng từ cần nhập**.

| Biểu hiện | Ví dụ | Cách xác minh |
|---|---|---|
| Gõ thiếu/thừa chữ số | 2.500 g bị nhập thành 250 g | So sánh bản nhập với phiếu cân/chứng từ gốc |
| Đảo vị trí ký tự | Mã đơn AB123 thành AB132 | So sánh định danh với nguồn chuẩn |
| Chọn sai đối tượng | Trọng lượng của đơn A ghi vào đơn B | So khớp khóa nghiệp vụ, thời điểm và chứng từ |
| Dấu thập phân/locale khác nhau | 1,250 được hiểu thành 1250 thay vì 1,25 | Xác nhận ngôn ngữ/định dạng nguồn |
| Copy–paste hoặc giá trị mặc định | Nhiều dòng dùng một địa chỉ, số tiền hoặc ngày giống nhau | Kiểm tra lịch sử sửa và bản nguồn |
| Nhập trường đúng kiểu nhưng sai ý nghĩa | Giá hàng được nhập vào trường phí vận chuyển | So sánh nhãn, đơn vị, quy tắc nghiệp vụ |

**Phòng ngừa:** thiết kế biểu mẫu có nhãn/đơn vị rõ, gợi ý từ hệ thống nguồn đáng tin, kiểm tra chéo, quyền xác nhận với giao dịch quan trọng và lưu **audit trail** giá trị trước/sau. Không tự thay một số bất thường bằng số trung bình khi chưa có căn cứ.

### 2.2. Lỗi đo lường

Lỗi đo lường xảy ra khi thiết bị hoặc quy trình đo tạo ra số khác giá trị tham chiếu, ngay cả khi hệ thống lưu đúng số mà cảm biến phát ra.

Các nguồn thường gặp:

- **Sai lệch hiệu chuẩn:** offset hoặc hệ số khuếch đại làm số đo luôn cao/thấp hơn chuẩn.
- **Trôi (drift):** độ lệch tăng dần theo thời gian, tuổi thiết bị hoặc nhiệt độ.
- **Nhiễu/sai số ngẫu nhiên:** dao động do môi trường, vị trí đặt vật, rung động.
- **Độ phân giải/làm tròn tại thiết bị:** cân chỉ hiển thị bước 10 g, không thể giả định chính xác tới 1 g.
- **Sai điều kiện đo:** vật chưa ổn định, thao tác đo không đúng, nhầm đơn vị, đo sai đối tượng.
- **Sai mốc thời gian:** đo đúng một thời điểm nhưng đối chiếu với giá trị chuẩn của thời điểm khác.
- **Cảm biến bão hòa/ngoài dải:** thiết bị báo giá trị giới hạn hoặc mã lỗi như một số bình thường.

Có thể chẩn đoán bằng phép đo đối chứng, thí nghiệm lặp lại, phân bố sai số theo thiết bị/ca làm việc, thời gian từ lần hiệu chuẩn và kiểm tra điều kiện vận hành. Một mẫu lệch **30 g** cho biết có sự cố cần điều tra, **chưa đủ** để kết luận chắc chắn cân bị hỏng.

### 2.3. Lỗi chuyển đổi

Lỗi chuyển đổi xảy ra khi **giá trị đầu vào phù hợp** nhưng kết quả của bước parse, chuẩn hóa, mapping hoặc tính toán **không bảo toàn ý nghĩa theo hợp đồng**.

| Loại chuyển đổi | Ví dụ sai | Hệ quả |
|---|---|---|
| Đơn vị đo | Đầu vào 1.201 g nhưng nhân 1.000 rồi vẫn gắn nhãn g | Giá trị phóng đại 1.000 lần |
| Locale và decimal | Chuỗi 1.250,50 được xử lý sai theo dấu thập phân | Tiền hoặc số đo thay đổi lớn |
| Kiểu số | Chuyển DECIMAL sang INTEGER không xét quy tắc làm tròn | Mất phần lẻ |
| Múi giờ | Chuyển một timestamp local thành UTC nhưng không biết timezone nguồn | Sự kiện bị dịch giờ/ngày |
| Mapping trường | Gán gross_weight vào net_weight | Giá trị có vẻ hợp lý nhưng sai nghĩa |
| JOIN | Ghép khóa không đủ, lấy số đo của đơn khác | Sai số theo đối tượng, có thể bị nhân dòng |
| Dedup | Giữ bản cũ, bỏ bản hiệu chỉnh mới | Đích không phản ánh giá trị đã được sửa |
| Tổng hợp | Cộng order_total sau JOIN một–nhiều | Giá trị bị nhân bản |
| Quy tắc mặc định | NULL bị đổi thành 0 và đánh dấu là đã đo | Lỗi đầy đủ bị che khuất |

**Dấu hiệu quan trọng:** nếu giá trị sensor/raw khớp chuẩn nhưng giá trị đã biến đổi sai, hãy kiểm tra **pipeline mapping, unit conversion, version, locale và xử lý join** trước khi đổ lỗi cho thiết bị hoặc người nhập.

## 3. Cây quyết định để xác định lỗi nằm ở đâu

Một tuyến dữ liệu hữu ích để khảo sát:

~~~mermaid
flowchart TD
    A["Đối tượng, thời điểm, chuẩn tham chiếu"] --> B["Raw do người nhập"]
    A --> C["Đo từ thiết bị"]
    B --> D["Landing / staging giữ nguyên dữ liệu"]
    C --> D
    D --> E["Parse và chuyển đổi theo contract"]
    E --> F["Bảng phục vụ báo cáo / ra quyết định"]
    A -. "Đối soát độc lập" .-> G["Chênh với chuẩn?"]
    B -. "Gõ nhầm hoặc sai chứng từ?" .-> G
    C -. "Sai số/hiệu chuẩn?" .-> G
    E -. "Mapping/đơn vị?" .-> G
    F --> G
    G --> H["Phân loại + mức ảnh hưởng + owner"]
    H --> I["Quarantine / sửa nguồn / replay có kiểm soát"]
~~~

### 3.1. Các câu hỏi theo trình tự

1. **Đang đo đúng đối tượng không?** Khóa sản phẩm, sự kiện, khách hàng, đơn hàng và granularity đã khớp chưa?
2. **Có chuẩn độc lập không?** Chuẩn đáng tin, đúng đơn vị và cùng thời điểm hay chỉ là bản sao của raw?
3. **Giá trị gốc có còn không?** Nếu hệ thống chỉ giữ target sau biến đổi, việc truy nguyên có thể không còn chắc chắn.
4. **Raw do nhập tay có khớp chứng từ không?** Nếu không, có khả năng lỗi nhập liệu.
5. **Số đo thiết bị có khớp phép đo chuẩn trong dung sai không?** Nếu không, xem xét quá trình đo.
6. **Target có bằng đúng kết quả hàm biến đổi được phê duyệt từ raw không?** Nếu không, xem xét lỗi chuyển đổi.
7. **Có nhiều lỗi đồng thời không?** Một bản ghi có thể sai từ khi nhập và sai tiếp khi chuyển đổi.
8. **Lỗi có lan tới quyết định không?** Giá trị đã được dùng để tính tiền, phân tuyến vận chuyển hay đánh giá SLA chưa?

**Không dùng trật tự này để gán nguyên nhân một cách tự động.** Ví dụ một số đo sai có thể đã bị pipeline chuyển đổi đúng về mặt kỹ thuật; trách nhiệm nguồn dữ liệu vẫn khác với trách nhiệm xử lý.

### 3.2. Hồ sơ bằng chứng cần giữ

Mỗi phát hiện nên lưu: sample_id, khóa nghiệp vụ, phiên bản đối tượng, **giá trị thô**, **giá trị sau parse**, **giá trị đích**, **giá trị tham chiếu**, đơn vị, thời gian đo và thời gian nhận, **thiết bị/nhân viên/nguồn**, phiên bản chuyển đổi, mã lỗi, mức sai lệch, người xác nhận và trạng thái xử lý.

Dữ liệu nhạy cảm chỉ nên lưu ở hệ thống được phân quyền; log giám sát nên dùng số đếm, mã lỗi và tham chiếu phù hợp thay vì sao chép toàn bộ thông tin cá nhân.

## 4. Bộ dữ liệu thực hành: phát hiện lỗi theo từng công đoạn

Giả định một hệ thống cân kiện hàng, với **giá trị chuẩn bằng gam (g)** đã được một quy trình cân đối chứng độc lập xác nhận tại thời điểm phù hợp. Nhân viên có thể nhập trọng lượng, cảm biến tự gửi số đo, và một pipeline sử dụng **số cảm biến** để tạo giá trị target.

Trong bài, hợp đồng giả định:

- **Trọng lượng tham chiếu:** chuẩn đã được xác nhận; đây là giả định để thực hành, không phải mọi hệ thống đều có chuẩn hoàn hảo.
- **Sai khác cho phép đối với cảm biến và giá trị cuối:** trị tuyệt đối chênh lệch **≤ 5 g**.
- **So sánh nhập tay:** yêu cầu khớp chính xác từng gam theo chứng từ của mẫu, không có ngưỡng làm tròn.
- **Bước chuyển đổi đang được kiểm tra:** số cảm biến đã ở đơn vị g nên pipeline phải **bảo toàn số**; không nhân hoặc chia thêm.
- **Grain:** một dòng cho một sample_id trong lô đã chốt.
- **Dữ liệu thiếu:** NULL là chưa có giá trị để kiểm chứng, không tự coi là 0 g hay là PASS.

### 4.1. Bảng dữ liệu minh họa

| Mẫu | Chuẩn g | Nhập tay g | Cảm biến g | Target g | Dấu hiệu ban đầu |
|---|---:|---:|---:|---:|---|
| T101 | 1000 | 1000 | 1002 | 1002 | Đo và chuyển trong dung sai |
| T102 | 2500 | **250** | 2501 | 2501 | Nhập thiếu một chữ số |
| T103 | 800 | 800 | **830** | 830 | Số đo cách chuẩn 30 g |
| T104 | 1200 | 1200 | 1201 | **1201000** | Target nhân sai 1.000 lần |
| T105 | 500 | **NULL** | 501 | 501 | Thiếu giá trị nhập tay; cảm biến vẫn có số |
| T106 | 1500 | 1500 | 1498 | **NULL** | Mất giá trị target |
| T107 | 3000 | 3000 | 3002 | 3002 | Trong dung sai |
| T108 | 600 | 600 | 605 | 605 | Đúng **ranh giới 5 g** |

Tập này cố ý chứa cả **lỗi được chứng minh**, **giá trị thiếu** và **giá trị đúng trong dung sai** để tránh kết luận “mọi số khác chuẩn đều sai”.

### 4.2. Phân loại sơ bộ

- **T102:** nhập tay 250 g thay vì 2500 g; cần đối chiếu phiếu nhập và lịch sử sửa để quy kết nguyên nhân. Target vẫn gần chuẩn vì pipeline lấy số từ cảm biến. **Lỗi ở một nhánh không nhất thiết lan tới đầu ra.**
- **T103:** cảm biến lệch +30 g; quá dung sai. Cần kiểm tra điều kiện cân, thiết bị, phép đo đối chứng và hiệu chuẩn trước khi kết luận nguyên nhân cơ học.
- **T104:** raw sensor 1201 g là trong dung sai nhưng target 1201000 g. Với hợp đồng bảo toàn đơn vị g, đây là **vi phạm chuyển đổi đã được xác lập**.
- **T105:** thiếu trọng lượng nhập tay (completeness), nhưng target vẫn đúng trong dung sai vì lấy từ cảm biến. Không nên tính trường nhập tay thiếu như một **số nhập sai**.
- **T106:** pipeline không đưa ra số target. Đây là lỗi đầy đủ/khả dụng ở đích; không có số cuối để kết luận nó đúng hay sai so với chuẩn.
- **T108:** sai lệch đúng bằng 5 g nên **đạt** theo điều kiện “≤ 5 g”; nếu dùng “< 5 g” thì không đạt. Hợp đồng phải nêu toán tử chính xác.

### 4.3. Tính tay những chỉ số cần thiết

Với **8 mẫu kỳ vọng**:

| Quy tắc | PASS | FAIL | UNKNOWN/thiếu bằng chứng | Tỷ lệ PASS nghiêm ngặt |
|---|---:|---:|---:|---:|
| Nhập tay khớp chính xác chuẩn | 6 | 1 | 1 (T105) | **6/8 = 75,00%** |
| Cảm biến cách chuẩn không quá 5 g | 7 | 1 | 0 | **7/8 = 87,50%** |
| Target bảo toàn giá trị cảm biến | 6 | 1 | 1 (T106) | **6/8 = 75,00%** |
| Target cách chuẩn không quá 5 g | 5 | 2 | 1 (T106) | **5/8 = 62,50%** |

Ở quy tắc kiểm tra target bảo toàn sensor, nếu chỉ xét các cặp **có cả hai giá trị**, tỷ lệ là **6/7 = 85,71%**. Ở quy tắc target khớp chuẩn trong dung sai, tỷ lệ **đã kiểm chứng được** là **5/7 = 71,43%**. Đây là **hai mẫu số khác nhau** so với tỷ lệ nghiêm ngặt 6/8 và 5/8; cần công bố cả số UNKNOWN để không làm đẹp chỉ số bằng cách bỏ các bản ghi thiếu.

**Phân hoạch:** với mỗi quy tắc trên toàn bộ 8 mẫu, **D = PASS + FAIL + UNKNOWN**. Nếu không có bản ghi đủ điều kiện (**D=0**), tỷ lệ phải là **N/A**, không tự nhận 100%.

## 5. Thực hành SQL: dựng ba tầng dữ liệu và đối soát

Ví dụ chạy trên **PostgreSQL** với bảng tạm. Dữ liệu là giả lập phục vụ học tập; không cần truy cập hệ thống thực.

### 5.1. Tạo dữ liệu chuẩn, raw và target

~~~sql
CREATE TEMP TABLE reference_weights (
    sample_id             text PRIMARY KEY,
    reference_weight_g    numeric(14, 2) NOT NULL,
    reference_version     text NOT NULL
);

CREATE TEMP TABLE raw_weight_events (
    sample_id             text PRIMARY KEY,
    entered_weight_g      numeric(14, 2),
    sensor_weight_g       numeric(14, 2),
    device_id             text NOT NULL,
    event_at              timestamptz NOT NULL
);

CREATE TEMP TABLE curated_weights (
    sample_id             text PRIMARY KEY,
    target_weight_g       numeric(14, 2),
    pipeline_version      text NOT NULL
);

INSERT INTO reference_weights VALUES
('T101', 1000, 'REF-V1'),
('T102', 2500, 'REF-V1'),
('T103',  800, 'REF-V1'),
('T104', 1200, 'REF-V1'),
('T105',  500, 'REF-V1'),
('T106', 1500, 'REF-V1'),
('T107', 3000, 'REF-V1'),
('T108',  600, 'REF-V1');

INSERT INTO raw_weight_events VALUES
('T101', 1000, 1002, 'S01', TIMESTAMPTZ '2026-11-05 08:01:00+07'),
('T102',  250, 2501, 'S01', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('T103',  800,  830, 'S02', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('T104', 1200, 1201, 'S01', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('T105', NULL,  501, 'S01', TIMESTAMPTZ '2026-11-05 08:05:00+07'),
('T106', 1500, 1498, 'S01', TIMESTAMPTZ '2026-11-05 08:06:00+07'),
('T107', 3000, 3002, 'S01', TIMESTAMPTZ '2026-11-05 08:07:00+07'),
('T108',  600,  605, 'S01', TIMESTAMPTZ '2026-11-05 08:08:00+07');

INSERT INTO curated_weights VALUES
('T101', 1002,    'PIPE-1'),
('T102', 2501,    'PIPE-1'),
('T103',  830,    'PIPE-1'),
('T104', 1201000, 'PIPE-1'),
('T105',  501,    'PIPE-1'),
('T106', NULL,    'PIPE-1'),
('T107', 3002,    'PIPE-1'),
('T108',  605,    'PIPE-1');
~~~

Dù bảng mẫu có khóa chính để đơn giản hóa đối soát, nguồn raw trong hệ thống thật có thể chứa **event trùng, bản sửa và sự kiện đến muộn**. Raw landing cần lưu đủ chứng cứ trước khi dedup, đồng thời chọn đúng một phiên bản hợp lệ cho phép đo đã xác định.

### 5.2. Tạo một báo cáo theo bản ghi với bốn phép kiểm

**Lấy bảng chuẩn làm gốc của LEFT JOIN** để các mẫu biến mất khỏi raw/target không tự rời khỏi mẫu số:

~~~sql
CREATE TEMP VIEW accuracy_audit AS
SELECT
    ref.sample_id,
    ref.reference_weight_g,
    raw.entered_weight_g,
    raw.sensor_weight_g,
    dest.target_weight_g,
    raw.device_id,
    raw.event_at,
    CASE
        WHEN raw.entered_weight_g IS NULL THEN 'UNKNOWN'
        WHEN raw.entered_weight_g = ref.reference_weight_g
            THEN 'PASS'
        ELSE 'FAIL'
    END AS entry_verdict,
    CASE
        WHEN raw.sensor_weight_g IS NULL THEN 'UNKNOWN'
        WHEN abs(raw.sensor_weight_g - ref.reference_weight_g) <= 5
            THEN 'PASS'
        ELSE 'FAIL'
    END AS sensor_verdict,
    CASE
        WHEN raw.sensor_weight_g IS NULL
          OR dest.target_weight_g IS NULL THEN 'UNKNOWN'
        WHEN dest.target_weight_g = raw.sensor_weight_g
            THEN 'PASS'
        ELSE 'FAIL'
    END AS transform_verdict,
    CASE
        WHEN dest.target_weight_g IS NULL THEN 'UNKNOWN'
        WHEN abs(dest.target_weight_g - ref.reference_weight_g) <= 5
            THEN 'PASS'
        ELSE 'FAIL'
    END AS final_verdict
FROM reference_weights AS ref
LEFT JOIN raw_weight_events AS raw USING (sample_id)
LEFT JOIN curated_weights AS dest USING (sample_id);
~~~

Xem những dòng không đạt hoặc chưa xác minh:

~~~sql
SELECT
    sample_id, reference_weight_g,
    entered_weight_g, sensor_weight_g, target_weight_g,
    entry_verdict, sensor_verdict, transform_verdict, final_verdict
FROM accuracy_audit
WHERE entry_verdict <> 'PASS'
   OR sensor_verdict <> 'PASS'
   OR transform_verdict <> 'PASS'
   OR final_verdict <> 'PASS'
ORDER BY sample_id;
~~~

Kết quả có các mẫu **T102, T103, T104, T105, T106**. T108 không bị báo lỗi vì chênh đúng 5 g vẫn đạt; T107 và T101 cũng đạt bốn quy tắc.

Lưu ý: **UNKNOWN** ở T105/T106 phản ánh phép so sánh chưa đủ dữ liệu; đồng thời một quy tắc completeness riêng có thể đánh giá trường NULL là **FAIL** nếu trường đó bắt buộc. Không nên đánh đồng **độ chính xác chưa chứng minh** với **một giá trị đã chứng minh sai**.

### 5.3. Tổng hợp tử số, mẫu số và tỷ lệ

~~~sql
SELECT
    count(*) AS expected_samples,

    count(*) FILTER (WHERE entry_verdict = 'PASS') AS entry_pass,
    count(*) FILTER (WHERE entry_verdict = 'FAIL') AS entry_fail,
    count(*) FILTER (WHERE entry_verdict = 'UNKNOWN') AS entry_unknown,

    count(*) FILTER (WHERE sensor_verdict = 'PASS') AS sensor_pass,
    count(*) FILTER (WHERE sensor_verdict = 'FAIL') AS sensor_fail,
    count(*) FILTER (WHERE sensor_verdict = 'UNKNOWN') AS sensor_unknown,

    count(*) FILTER (WHERE transform_verdict = 'PASS') AS transform_pass,
    count(*) FILTER (WHERE transform_verdict = 'FAIL') AS transform_fail,
    count(*) FILTER (WHERE transform_verdict = 'UNKNOWN') AS transform_unknown,

    count(*) FILTER (WHERE final_verdict = 'PASS') AS final_pass,
    count(*) FILTER (WHERE final_verdict = 'FAIL') AS final_fail,
    count(*) FILTER (WHERE final_verdict = 'UNKNOWN') AS final_unknown,

    round(
        100.0 * count(*) FILTER (WHERE final_verdict = 'PASS')
        / nullif(count(*), 0), 2
    ) AS strict_final_accuracy_pct,

    round(
        100.0 * count(*) FILTER (WHERE final_verdict = 'PASS')
        / nullif(count(*) FILTER (
            WHERE final_verdict IN ('PASS', 'FAIL')
        ), 0), 2
    ) AS verified_only_final_accuracy_pct
FROM accuracy_audit;
~~~

Kỳ vọng: **8 mẫu**; entry P/F/Q = **6/1/1**, sensor **7/1/0**, transform **6/1/1**, final **5/2/1**; strict final accuracy **62,50%**, verified-only final accuracy **71,43%**.

Các số đếm phải thỏa:

~~~text
8 = 6 + 1 + 1   (nhập tay)
8 = 7 + 1 + 0   (cảm biến)
8 = 6 + 1 + 1   (chuyển đổi)
8 = 5 + 2 + 1   (target đối chiếu chuẩn)
~~~

Nếu D=0, phép chia có **NULL** nhờ NULLIF; cần trình bày là **không có mẫu đủ điều kiện để đánh giá**. Ngoài ra, một bảng target có thể thiếu hẳn sample_id; khi đó LEFT JOIN dựa trên danh sách kỳ vọng giúp giữ mẫu trong báo cáo và ghi rõ missing record.

### 5.4. Đo sai số tuyệt đối, sai số có dấu và phân bố theo thiết bị

Tính chênh có dấu **sensor − reference**, sai số tuyệt đối và các thống kê theo thiết bị:

~~~sql
SELECT
    device_id,
    count(*) AS paired_count,
    round(avg(sensor_weight_g - reference_weight_g), 2)
        AS mean_signed_error_g,
    round(avg(abs(sensor_weight_g - reference_weight_g)), 2)
        AS mean_absolute_error_g,
    max(abs(sensor_weight_g - reference_weight_g))
        AS max_absolute_error_g,
    count(*) FILTER (
        WHERE abs(sensor_weight_g - reference_weight_g) > 5
    ) AS outside_tolerance_count
FROM accuracy_audit
WHERE sensor_weight_g IS NOT NULL
  AND reference_weight_g IS NOT NULL
  AND device_id IS NOT NULL
GROUP BY device_id
ORDER BY device_id;
~~~

Trong bộ mẫu, **S02 có một số đo** với sai số +30 g, vì vậy không thể kết luận cảm biến S02 có bias ổn định chỉ bằng một điểm. Với S01, các sai số đều trong dung sai; vẫn cần nhiều điểm chuẩn, nhiều dải trọng lượng và thời gian để đánh giá hiệu chuẩn hoặc drift.

Trên **toàn bộ 8 mẫu**, tổng sai số có dấu của cảm biến là **+40 g**, trung bình **+5 g**; tổng sai số tuyệt đối là **44 g**, MAE **5,50 g**. Hai trung bình này bị ảnh hưởng mạnh bởi trường hợp T103 và **không thay thế tỷ lệ vượt dung sai**.

Chú ý không đo error của target bằng cách cộng sai số có dấu rồi kết luận “gần 0 là tốt”: sai số dương và âm có thể **triệt tiêu**. MAE, phân vị sai số, độ lệch có dấu và tỷ lệ vượt dung sai cung cấp những góc nhìn khác nhau.

### 5.5. Phát hiện chuyển đổi sai và xác định mức ảnh hưởng

~~~sql
SELECT
    sample_id,
    sensor_weight_g AS raw_value_g,
    target_weight_g AS processed_value_g,
    target_weight_g - sensor_weight_g AS transform_delta_g,
    CASE
        WHEN sensor_weight_g IS NULL THEN 'SOURCE_VALUE_MISSING'
        WHEN target_weight_g IS NULL THEN 'TARGET_VALUE_MISSING'
        WHEN target_weight_g = sensor_weight_g THEN 'PRESERVED'
        ELSE 'TRANSFORM_MISMATCH'
    END AS transfer_status
FROM accuracy_audit
ORDER BY sample_id;
~~~

Kết quả:

- T104: sensor **1201 g**, target **1201000 g** ⇒ độ chênh **+1.199.799 g** giữa raw và target. Theo quy tắc bảo toàn giá trị, đây là lỗi chuyển đổi.
- T106: raw **1498 g**, target NULL ⇒ thiếu giá trị ở đích; không tự tính bằng 0.
- Các mẫu còn lại: target bằng đúng giá trị sensor.

Một tỷ số target/raw bằng **1.000** ở T104 là tín hiệu mạnh của lỗi đơn vị, nhưng chỉ xác định nguyên nhân sau khi kiểm tra **code, phiên bản mapping, metadata đơn vị, test case** và lịch sử thực thi. Không tự sửa bằng cách chia mọi giá trị lớn cho 1.000; việc đó có thể làm hỏng các đơn hàng nặng thực sự.

### 5.6. Bẫy về GROUP BY, JOIN và nguồn tham chiếu

Không chỉ truy vấn bảng target rồi đếm “có vẻ hợp lệ”. Các trường hợp sau cần tránh:

~~~sql
-- SAI cho accuracy: chỉ kiểm tra giá trị thuộc khoảng
-- không chứng minh khớp trọng lượng thực tế.
SELECT count(*)
FROM curated_weights
WHERE target_weight_g BETWEEN 0 AND 100000;

-- SAI cho accuracy: làm mất các mẫu có target NULL.
SELECT count(*)
FROM curated_weights
WHERE target_weight_g IS NOT NULL;
~~~

Nếu bản ghi target bị mất hoàn toàn hoặc sai sample_id, hai truy vấn trên không phát hiện **đối tượng kỳ vọng nhưng vắng mặt**. Phải so sánh tập khóa với nguồn độc lập và kiểm tra trùng trước khi tính tỷ lệ.

Khi JOIN từ một sample sang nhiều bản ghi raw (retry, nhiều lần đo), cần xác định **phiên bản nào là số đo được chấp nhận** và giữ grain. Chỉ dùng DISTINCT hoặc MAX không đủ bảo đảm đúng ngữ nghĩa: phép đo mới nhất có thể là lần đo lại chưa xác minh.

## 6. Nhận diện lỗi trong Java 17 mà không che khuất dữ liệu thiếu

Một chương trình Java có thể nhận các giá trị số từ nguồn, phân loại độ chính xác và lưu mã nguyên nhân. Để tránh sai số nhị phân khi so sánh decimal, ví dụ dùng **BigDecimal**. Quy tắc dung sai trong Java phải **giống SQL**: trị tuyệt đối chênh lệch **≤ 5 g**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.function.Function;

public final class AccuracyInspector {
    enum Verdict {
        PASS, FAIL, UNKNOWN
    }

    record Sample(
        String sampleId,
        BigDecimal referenceG,
        BigDecimal entryG,
        BigDecimal sensorG,
        BigDecimal targetG
    ) {}

    record Inspection(
        Verdict entry,
        Verdict sensor,
        Verdict transform,
        Verdict finalTarget
    ) {}

    record Counts(long pass, long fail, long unknown) {
        public long denominator() {
            return pass + fail + unknown;
        }

        public String strictPassPercent() {
            long d = denominator();
            if (d == 0) return "N/A";
            return BigDecimal.valueOf(pass)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(d), 2, RoundingMode.HALF_UP)
                + "%";
        }
    }

    private static final BigDecimal TOLERANCE_G =
        new BigDecimal("5.00");

    private static BigDecimal decimal(String text) {
        return text == null ? null : new BigDecimal(text);
    }

    private static Verdict exact(
        BigDecimal actual, BigDecimal expected) {
        if (actual == null || expected == null) return Verdict.UNKNOWN;
        return actual.compareTo(expected) == 0
            ? Verdict.PASS : Verdict.FAIL;
    }

    private static Verdict withinTolerance(
        BigDecimal actual, BigDecimal expected) {
        if (actual == null || expected == null) return Verdict.UNKNOWN;
        return actual.subtract(expected).abs()
            .compareTo(TOLERANCE_G) <= 0
                ? Verdict.PASS : Verdict.FAIL;
    }

    public static Inspection inspect(Sample row) {
        return new Inspection(
            exact(row.entryG(), row.referenceG()),
            withinTolerance(row.sensorG(), row.referenceG()),
            exact(row.targetG(), row.sensorG()),
            withinTolerance(row.targetG(), row.referenceG())
        );
    }

    private static Counts count(
        List<Sample> rows, Function<Inspection, Verdict> metric) {
        long pass = 0, fail = 0, unknown = 0;
        for (Sample row : rows) {
            Verdict result = metric.apply(inspect(row));
            switch (result) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
            }
        }
        return new Counts(pass, fail, unknown);
    }

    public static void main(String[] args) {
        List<Sample> rows = List.of(
            new Sample("T101", decimal("1000"), decimal("1000"),
                       decimal("1002"), decimal("1002")),
            new Sample("T102", decimal("2500"), decimal("250"),
                       decimal("2501"), decimal("2501")),
            new Sample("T103", decimal("800"), decimal("800"),
                       decimal("830"), decimal("830")),
            new Sample("T104", decimal("1200"), decimal("1200"),
                       decimal("1201"), decimal("1201000")),
            new Sample("T105", decimal("500"), null,
                       decimal("501"), decimal("501")),
            new Sample("T106", decimal("1500"), decimal("1500"),
                       decimal("1498"), null),
            new Sample("T107", decimal("3000"), decimal("3000"),
                       decimal("3002"), decimal("3002")),
            new Sample("T108", decimal("600"), decimal("600"),
                       decimal("605"), decimal("605"))
        );

        System.out.println(
            "Entry: " + count(rows, Inspection::entry));
        System.out.println(
            "Sensor: " + count(rows, Inspection::sensor));
        System.out.println(
            "Transform: " + count(rows, Inspection::transform));
        Counts finalResult = count(rows, Inspection::finalTarget);
        System.out.println("Final: " + finalResult);
        System.out.println(
            "Strict final pass = " + finalResult.strictPassPercent());
    }
}
~~~

Khi chạy với tám mẫu minh họa, chương trình tính:

~~~text
Entry:     pass=6, fail=1, unknown=1
Sensor:    pass=7, fail=1, unknown=0
Transform: pass=6, fail=1, unknown=1
Final:     pass=5, fail=2, unknown=1
Strict final pass = 62.50%
~~~

**Giới hạn của code:** Đây là phép đánh giá trên các record đã ghép đúng sample_id, không phải hệ thống lấy chuẩn tự động. Ở production phải kiểm soát **nguồn tham chiếu, version, đơn vị, thời điểm đo, dedup và phân quyền** trước khi gọi hàm. Không dùng một trường **referenceG** do chính nguồn chưa đáng tin tự khai báo để chứng minh accuracy.

Java đang gán NULL là UNKNOWN **đối với accuracy**; cần một kiểm tra completeness riêng nếu entry hoặc target bắt buộc có giá trị. Với dữ liệu lỗi kiểu chuỗi không parse được, nên giữ nguyên raw và mã lỗi **PARSE_ERROR**; không làm mất hàng bằng cách bắt exception rồi bỏ qua.

## 7. Phân biệt lỗi ngẫu nhiên, sai lệch hệ thống và bất thường

### 7.1. Phân tích sai số theo nhiều mẫu

Cho giá trị tham chiếu **rᵢ** và số đo **xᵢ** trong cùng đơn vị:

~~~text
Signed error eᵢ    = xᵢ - rᵢ
Absolute error aᵢ  = |xᵢ - rᵢ|

Mean signed error  = SUM(eᵢ) / n
MAE                = SUM(|eᵢ|) / n
RMSE               = SQRT(SUM(eᵢ²) / n)

Pass within tolerance =
  COUNT(|eᵢ| <= approved_tolerance) / n_eligible
~~~

Các chỉ số cung cấp thông tin khác nhau:

- **Mean signed error** giúp phát hiện xu hướng số đo thường cao hoặc thấp so với chuẩn; sai số âm/dương có thể triệt tiêu.
- **MAE** thể hiện độ lớn sai số trung bình, không phân biệt hướng.
- **RMSE** nhạy với các sai số lớn, hữu ích khi lỗi cực đoan gây tác động mạnh.
- **Tỷ lệ vượt dung sai** trả lời đúng yêu cầu nghiệp vụ “bao nhiêu mẫu chấp nhận được?”.
- **Sai số theo thiết bị, ca làm việc và khoảng trọng lượng** giúp tìm nguyên nhân có tính hệ thống mà tỷ lệ chung che khuất.

Ví dụ thử cùng một quả cân chuẩn **1.000 g** tại bốn lần, thiết bị trả **1.010, 1.011, 1.009, 1.010 g**. Dữ liệu có độ chụm cao nhưng bias xấp xỉ **+10 g**; nếu dung sai **±5 g**, cả bốn phép đo đều không đạt. Một thiết bị khác có kết quả phân tán mạnh nhưng trung bình gần 1.000 g có thể có vấn đề về độ lặp lại.

### 7.2. Anomaly không tự chứng minh nguyên nhân

Nếu thấy một máy cân đột ngột báo **1201000 g** thay vì khoảng 1200 g, đó là **tín hiệu bất thường**. Nó có thể là lỗi cảm biến, sai đơn vị, sai parse hoặc một kiện hàng thực sự nặng. Muốn xác định, cần:

1. Kiểm tra **đơn vị và raw sensor** của cùng mẫu.
2. So sánh số đo với **giá trị tham chiếu độc lập**.
3. Đối chiếu **pipeline mapping và phiên bản triển khai**.
4. Phân tích các bản ghi xung quanh, cùng nguồn/thiết bị/ca.
5. Xác minh với người sở hữu dữ liệu và ghi **kết luận có bằng chứng**.

Một thuật toán outlier, z-score hoặc threshold chỉ là **công cụ ưu tiên điều tra**, không phải nhãn sự thật cho mọi bản ghi.

### 7.3. Dung sai tuyệt đối và tương đối

Dung sai **±5 g** phù hợp với ví dụ nhưng không nhất thiết phù hợp cho mọi vật:

- Với mẫu **50 g**, sai 5 g tương đương 10%.
- Với mẫu **5.000 g**, sai 5 g tương đương 0,1%.

Có thể cần quy tắc theo dải cân, ví dụ **max(dung sai tuyệt đối tối thiểu, tỷ lệ phần trăm giá trị tham chiếu)** hoặc chính sách thiết bị đã được phê duyệt. Trường hợp r=0 không thể dùng công thức **|x-r|/|r|**; cần quy định xử lý riêng thay vì chia cho 0.

Quan trọng: chỉ áp một ngưỡng sau khi xác định **đại lượng, đơn vị, nguồn chuẩn, mức rủi ro và giới hạn kỹ thuật đo**; không tùy ý chọn 5 g vì có vẻ thuận tiện.

## 8. Đánh giá ảnh hưởng đến nghiệp vụ

Một lỗi kỹ thuật có thể dẫn tới những kết quả khác nhau:

| Sai lệch | Hậu quả có thể xảy ra | Hành động gợi ý |
|---|---|---|
| Nhập 250 thay 2500 g | Tính phí, phân tuyến hoặc nhãn vận chuyển sai nếu dùng trường nhập tay | Xác minh chứng từ và sửa đầu vào có audit |
| Sensor lệch 30 g | Phân loại kiện cận ngưỡng không đúng | Đối chứng lại, xem phạm vi mẫu bị ảnh hưởng bởi thiết bị |
| Chuyển 1201 g thành 1201000 g | Phí vận chuyển cực lớn, cảnh báo trọng lượng hoặc hàng bị từ chối | Chặn đầu ra, rollback/mapping fix và replay |
| Target NULL | Không thể tính phí hay phân tuyến theo cân nặng | Giữ bản ghi cần giá trị, truy vết điểm mất trong pipeline |
| Số đo sai nhưng có vẻ hợp lệ | Dashboard không báo lỗi kiểu dữ liệu | Bổ sung kiểm tra so với nguồn chuẩn độc lập |
| JOIN ghép sai sample_id | Giá trị có thể thuộc đối tượng khác | Đối soát khóa và grain, kiểm tra tính duy nhất |

Để định lượng ảnh hưởng, xác định rõ **số đối tượng bị ảnh hưởng, phạm vi thời gian, giá trị sai lệch, quyết định phụ thuộc và khả năng sửa/replay**. Trong ví dụ T104, chênh raw–target rất lớn nhưng không thể suy ra tự động số tiền thiệt hại nếu chưa biết **công thức phí vận chuyển** và hệ thống có thực sự sử dụng target đó hay không.

Đừng tự sửa số bất thường bằng cách chia 1.000 hoặc thay bằng giá trị trung bình. Sửa dữ liệu cần **chứng cứ nguồn**, quy tắc biến đổi được duyệt, idempotency và lịch sử trước/sau để phục vụ kiểm toán.

## 9. Kiểm soát theo từng tầng pipeline

~~~mermaid
flowchart LR
    A["Biểu mẫu / thiết bị"] --> B["Raw landing<br/>giữ byte và metadata"]
    B --> C["Profiling + parse"]
    C --> D["Chuyển đổi theo contract"]
    D --> E["Đối chiếu nguồn chuẩn"]
    E --> F{"PASS / FAIL / UNKNOWN"}
    F -->|PASS| G["Bảng phục vụ / công bố"]
    F -->|FAIL| H["Quarantine + ticket"]
    F -->|UNKNOWN| I["Chờ xác minh / bổ sung nguồn"]
    H --> J["Sửa nguồn hoặc rule"]
    I --> J
    J --> K["Replay có kiểm soát"]
    K --> E
~~~

### 9.1. Quy tắc ở từng bước

| Tầng | Kiểm soát hữu ích | Mục đích |
|---|---|---|
| **Biểu mẫu** | Đơn vị rõ ràng, giới hạn nhập, đối chiếu chứng từ | Giảm lỗi nhập liệu |
| **Thiết bị** | Kiểm định/hiệu chuẩn, theo dõi drift và trạng thái lỗi | Giảm lỗi đo lường |
| **Raw landing** | Giữ raw, timestamp, event_id, version, số lượng nhận | Không làm mất bằng chứng |
| **Parse / staging** | Regex, parse nghiêm ngặt, domain, NULL, lỗi phân cách | Phân biệt dữ liệu hỏng định dạng và sai sự thật |
| **Transform** | Unit tests, so sánh trước/sau, version mapping, invariant | Ngăn lỗi đơn vị và công thức |
| **Đối soát** | So với chuẩn độc lập theo cùng khóa/thời điểm | Đo accuracy thực tế |
| **Publish** | Ngưỡng chất lượng, trạng thái nguồn, hành động theo severity | Không phát hành dữ liệu không đáng tin |
| **Monitoring** | Chỉ số theo thiết bị, kênh, thời gian, tỷ lệ UNKNOWN | Phát hiện drift và lỗ hổng giám sát |

**Các phép đo không thay thế nhau.** Một bản ghi đạt giá trị format nhưng chưa có chuẩn để đối soát chỉ nên được công bố “valid format”; không nên tự gắn “accurate”.

### 9.2. Quarantine và xử lý lỗi có kiểm soát

Khi một phép đo có trạng thái **FAIL** hoặc **UNKNOWN**, không nên đơn giản xóa khỏi dataset rồi báo tỷ lệ đạt trên những dòng còn lại.

Nên giữ:

- **Raw record** hoặc đường dẫn tới dữ liệu gốc, có quyền truy cập phù hợp.
- **Mã lỗi:** ENTRY_MISMATCH, SENSOR_OUT_OF_TOLERANCE, TRANSFORM_MISMATCH, TARGET_MISSING, REFERENCE_UNAVAILABLE, UNIT_AMBIGUOUS.
- **Nguồn, device_id, pipeline_version, thời điểm đo/nhận, ID của batch**.
- **Giá trị tham chiếu và version/nguồn xác minh**, nếu được phép lưu.
- **Hành động:** chặn giao dịch, sửa giá trị từ nguồn, đo lại, sửa mapping, replay hoặc xác nhận ngoại lệ.
- **Kết quả tính lại** và liên kết với lần đánh giá cũ.

Quyết định có chặn toàn lô hay chỉ giữ bản ghi phụ thuộc **rủi ro nghiệp vụ**. Lỗi nhân 1.000 trong cân nặng dùng tính phí có thể cần chặn các bản ghi liên quan ngay, dù pass rate toàn batch vẫn cao.

### 9.3. Theo dõi theo chuỗi thời gian, không chỉ từng bản ghi

Để phát hiện lỗi lặp lại hoặc thay đổi sau một lần deploy, lưu lịch sử:

| Chỉ số | Tử số/mẫu số hoặc đơn vị | Phát hiện |
|---|---|---|
| Entry mismatch rate | Bản nhập sai đã xác minh / bản nhập có chuẩn | Lỗi nhập theo người/biểu mẫu/ca |
| Sensor tolerance pass rate | Số đo đạt dung sai / số đo phải đối chiếu | Trôi đo, sai thiết bị |
| Transform preservation rate | Target khớp raw theo rule / cặp có đủ bằng chứng | Lỗi mapping/đơn vị |
| End-to-end accuracy | Target đạt so với chuẩn / tập phải kiểm chứng | Tác động lên dữ liệu sử dụng |
| Reference coverage | Số đối tượng có chuẩn được xác nhận / số đối tượng cần chuẩn | Nguy cơ chỉ báo cáo trên nhóm dễ kiểm tra |
| Missing target rate | Đối tượng thiếu target / đối tượng kỳ vọng | Vấn đề completeness |
| Volume/freshness | Số nhận, số kỳ vọng, thời gian batch cuối | Pipeline ngừng nhưng tỷ lệ “đạt” giả |
| Quarantine/replay count | Số giữ, số sửa, số replay thành công | Hiệu quả ứng cứu |

Một nguồn chỉ có tỷ lệ chuẩn đối chiếu 30% không nên quảng bá accuracy 99% mà không nêu **70% chưa được xác minh**. Lưu P/F/UNKNOWN, D, source, window, rule version, số lượng mẫu và **trạng thái PROVISIONAL/FINAL** để so sánh các kỳ trên cùng nền tảng.

## 10. Bài tập thực hành

### Bài 1 — Phân biệt loại lỗi

Phân loại từng tình huống, ghi thêm bằng chứng cần xác minh:

1. Phiếu cân chuẩn ghi 2.500 g, nhân viên nhập 250 g.
2. Cân lặp lại ba lần trên vật chuẩn 1.000 g, cho kết quả 1.010, 1.011 và 1.009 g.
3. Raw ghi 1.201 g nhưng bảng báo cáo là 1.201.000 g, cả hai cột đều được ghi nhãn g.
4. Giá trị của target bị NULL dù raw có số cân.
5. Raw và target đều ghi 830 g, nhưng cân đối chứng xác nhận 800 g.

### Bài 2 — Chỉ số trên tám mẫu

Từ bảng ở mục 4, tính riêng **P/F/UNKNOWN** cho nhập tay, cảm biến, bảo toàn chuyển đổi và target so với chuẩn trong dung sai 5 g. Tính **strict pass rate** và **verified-only pass rate** cho target.

### Bài 3 — Đọc đúng chỉ số độ chụm

Một thiết bị báo 1.010, 1.011, 1.009 và 1.010 g cho cùng vật chuẩn 1.000 g. Số đo có chụm không? Có đạt dung sai ±5 g không? Vì sao không dùng trung bình để tự khẳng định tất cả các phép đo đều chính xác?

### Bài 4 — Đánh giá việc tự sửa dữ liệu

Một engineer đề nghị “mọi target lớn hơn 100.000 g đều chia cho 1.000”. Hãy nêu ít nhất ba rủi ro và một phương án có thể kiểm toán.

### Bài 5 — Truy vết pipeline

Tại bước landing có 1.000 sample_id kỳ vọng; bảng staging chỉ giữ 970 mẫu; target chỉ còn 950 mẫu. Trên 950 mẫu có 20 target NULL và 10 target quá dung sai. Bạn có đủ cơ sở kết luận “accuracy = 940/950” không? Cần xác định những gì trước?

### Bài 6 — Thiết kế một quy tắc DQ

Hãy soạn metric “trọng lượng target đúng so với chuẩn” có: grain, scope, chuẩn tham chiếu, dung sai, PASS/FAIL/UNKNOWN, tử số/mẫu số, thời điểm, ngưỡng, owner, hành động khi không đạt và lịch sử kết quả.

### Gợi ý đáp án

1. (1) **Lỗi nhập liệu**; (2) **sai lệch đo lường có tính hệ thống cần kiểm tra hiệu chuẩn**; (3) **vi phạm chuyển đổi/đơn vị**; (4) **thiếu giá trị target**, cần truy vết pipeline; (5) **có số đo không khớp chuẩn**, cần điều tra thiết bị/điều kiện đo. Không quy kết người hoặc thiết bị khi chưa đủ bằng chứng.
2. Entry **6/1/1**, sensor **7/1/0**, transform **6/1/1**, final **5/2/1**. Strict final **5/8 = 62,50%**; verified-only final **5/7 ≈ 71,43%**. Dù entry T102 sai, target T102 vẫn đúng dung sai do dùng sensor.
3. Các số đo **chụm** nhưng đều lệch khoảng +10 g nên **không đạt** ±5 g; trung bình gần nhau không bảo đảm accuracy.
4. Quy tắc có thể sửa sai kiện hàng thực sự nặng; trộn đơn vị khác; làm mất bằng chứng; che bug mapping và đổi kết quả đã công bố. Cần đối soát raw, metadata đơn vị, phiên bản transform và nguồn chuẩn; sửa rule có kiểm thử, replay theo khóa và lưu audit.
5. **Không.** Thiếu 30 mẫu trước staging, 20 mẫu tiếp tục mất trước target và 20 giá trị NULL. Cần xác định grain, mẫu số **1.000 đối tượng kỳ vọng**, bao phủ chuẩn tham chiếu, 10 vi phạm đã được xác minh so với chuẩn hay chỉ vượt một ngưỡng định dạng, cùng PASS/FAIL/UNKNOWN. Chưa được gắn nhãn accuracy cho đối tượng không có bằng chứng.
6. Ví dụ: **metric_id=TARGET_WEIGHT_ACCURACY, version=1**, scope các kiện trong batch và đủ chuẩn đối chiếu, grain sample_id, PASS khi |target_g−reference_g|≤5 g, FAIL khi vượt dung sai, UNKNOWN khi thiếu target hoặc chuẩn. Lưu D=P+F+Q, source/ref version, timestamp, thiết bị, phân khúc, ngưỡng và owner; các bản UNKNOWN không được tự coi là PASS.

## 11. Checklist trước khi kết luận dữ liệu “chính xác”

- [ ] Đã xác định **người sử dụng, quyết định, đối tượng, grain và mục đích đo**.
- [ ] Có **nguồn tham chiếu độc lập**, còn hiệu lực, đúng đối tượng và thời điểm.
- [ ] Đã thống nhất **đơn vị, precision/scale, dung sai và quy tắc ranh giới**.
- [ ] Đã phân biệt **lỗi nhập liệu, lỗi đo lường và lỗi chuyển đổi**, không suy nguyên nhân chỉ từ target.
- [ ] Có **giá trị raw, staging, target, phiên bản pipeline và metadata nguồn/thiết bị** để truy vết.
- [ ] Đã kiểm tra **validity và completeness** riêng, không coi format đúng là accuracy.
- [ ] Có **tử số, mẫu số, PASS, FAIL, UNKNOWN** và phạm vi không có chuẩn để đánh giá.
- [ ] Đã xem xét **bias, MAE, lỗi cực đoan, drift và phân khúc** bên cạnh pass rate.
- [ ] Đã kiểm tra **JOIN, dedup, đơn vị, locale, timezone, làm tròn và bản ghi mất** ở pipeline.
- [ ] Có **quarantine, mã lỗi, owner, hành động và replay idempotent** được kiểm soát.
- [ ] Đã lưu **lịch sử metric, tham chiếu, version và tác động tới nghiệp vụ**.
- [ ] Không tự động sửa bằng cách **điền 0, nội suy, chia 1.000 hay xóa outlier** khi chưa có căn cứ.

**Kết luận:** Nhận diện lỗi nhập liệu, lỗi đo lường và lỗi chuyển đổi đòi hỏi theo dấu **sự thật tham chiếu**, **giá trị được ghi nhận**, **kết quả thiết bị** và **bước chuyển đổi**. Khi tách được nguyên nhân và đo sai lệch đúng phương pháp, nhóm DATA_QUALITY mới có thể sửa lỗi tại nguồn, kiểm soát pipeline bằng SQL/Java và cung cấp những con số **đáng tin cậy cho quyết định nghiệp vụ**, thay vì chỉ những giá trị có định dạng hợp lệ.
