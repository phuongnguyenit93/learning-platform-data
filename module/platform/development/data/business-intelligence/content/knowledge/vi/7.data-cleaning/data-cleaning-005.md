# Kiểm tra giá trị bất thường và xác minh trước khi điều chỉnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị bất thường (anomaly/outlier)**, **lỗi dữ liệu đã xác nhận** và **ngoại lệ nghiệp vụ hợp lệ**.
2. Chọn quy tắc kiểm tra dựa trên định nghĩa KPI, mức hạt, kiểu dữ liệu và ngữ cảnh nghiệp vụ; giải thích vai trò, giới hạn của ngưỡng thống kê.
3. Thực hiện quy trình **phát hiện → khoanh vùng → đối chiếu nguồn → xác minh → quyết định xử lý → ghi vết → kiểm tra tác động**.
4. Đề xuất cách giữ nguyên dữ liệu gốc, ghi nhận căn cứ điều chỉnh và bảo vệ báo cáo khi trường hợp bất thường chưa được giải quyết.
5. Thiết kế các phép kiểm tra và chỉ số giám sát chất lượng dữ liệu trước khi phát hành báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Vì sao không được tự động xóa mọi giá trị lớn hoặc nhỏ bất thường?

Trong hệ thống **BUSINESS_INTELLIGENCE**, chất lượng số liệu quyết định độ tin cậy của KPI, mô hình dữ liệu, bảng tính và dashboard hỗ trợ quyết định kinh doanh. Một giao dịch có giá trị lớn đột biến có thể là lỗi nhập liệu, nhưng cũng có thể là đơn bán sỉ có thật. Một đơn giá bằng 0 có thể là lỗi, hoặc là hàng tặng theo chương trình được phê duyệt.

**Giá trị bất thường là tín hiệu cần điều tra, chưa phải kết luận dữ liệu sai.** Nếu tự xóa các đơn hàng lớn vì chúng làm lệch biểu đồ, báo cáo doanh thu sẽ thấp hơn thực tế. Ngược lại, nếu để nguyên một số tiền bị nhân thêm một chữ số, báo cáo có thể thổi phồng doanh thu và khiến nhà quản lý quyết định sai.

| Khái niệm | Ví dụ | Hành động đúng ở bước đầu |
|---|---|---|
| **Giá trị hiếm gặp** | Một đơn có 50 sản phẩm trong khi phần lớn chỉ có 1–3 | Gắn cờ, kiểm tra phân khúc khách và đơn đặt hàng |
| **Vi phạm quy tắc dữ liệu** | Số tiền dòng bán khác số lượng × đơn giá − giảm giá, với cùng quy tắc thuế | Kiểm tra nguyên nhân ở nguồn hoặc quy tắc tính |
| **Lỗi đã xác nhận** | Chứng từ gốc ghi 120.000 VND nhưng trường báo cáo ghi 1.200.000 VND | Sửa qua quy trình được duyệt, giữ lịch sử thay đổi |
| **Ngoại lệ hợp lệ** | Sản phẩm cao cấp giá 1.200.000 VND, mã và hóa đơn khớp | Giữ dữ liệu; có thể phân tích riêng để giải thích |
| **Chưa đủ bằng chứng** | Dòng bán có số lượng âm nhưng chưa biết là hoàn hàng hay lỗi | Giữ trạng thái cần xác minh; không tự đoán giá trị mới |

Quy trình làm sạch trong BI cần hỗ trợ cả **tính chính xác** và **khả năng truy vết**: người khác phải biết đã thay đổi giá trị nào, vì sao, dựa trên bằng chứng gì, ai duyệt và bản báo cáo nào sử dụng kết quả.

## 2. Xác định ngữ cảnh trước khi kiểm tra

Một ngưỡng chung như “doanh thu trên 1 triệu là sai” thường không đáng tin vì các sản phẩm, cửa hàng và khách hàng có hành vi khác nhau. Trước khi xây quy tắc, cần thống nhất:

| Thành phần | Cần xác định | Rủi ro nếu bỏ qua |
|---|---|---|
| **Đối tượng và mức hạt** | Mỗi dòng là một dòng sản phẩm, một đơn, một lượt thanh toán hay ảnh chụp tổng? | Đánh dấu đơn lớn sai vì lẫn đơn và dòng hàng; JOIN gây trùng |
| **Ý nghĩa nghiệp vụ** | Giao dịch bán, hoàn tiền, hàng mẫu, đơn hủy có được ghi cùng bảng không? | Xem số tiền âm hoặc bằng 0 hợp lệ là lỗi |
| **Đơn vị và loại tiền** | VND, nghìn VND, triệu VND hay ngoại tệ; số lượng tính bằng chiếc hay thùng? | Chênh lệch 1.000 hoặc 1.000.000 lần do khác đơn vị |
| **Thời gian** | Ngày phát sinh, ngày ghi sổ, thời điểm chốt, múi giờ, dữ liệu đến muộn | So sánh nhầm kỳ hoặc báo cáo chưa chốt |
| **Quy tắc tiền** | Giảm giá trước/sau thuế, phí vận chuyển, hoàn một phần, làm tròn | Báo lỗi công thức dù cách tính khác nhau hợp lệ |
| **Phân khúc so sánh** | SKU, nhóm giá, cửa hàng, kênh bán, khách sỉ/lẻ, mùa vụ | Coi sản phẩm cao cấp hoặc ngày cao điểm là bất thường |
| **Tính duy nhất** | Khóa giao dịch và quy tắc trạng thái hợp lệ | Nhân bản số tiền sau JOIN rồi tưởng doanh thu tăng |
| **Người quyết định** | Ai sở hữu định nghĩa KPI, ai được phê duyệt điều chỉnh? | Sửa dữ liệu theo phỏng đoán của người làm báo cáo |

Một điểm cần tách bạch: **giá trị hợp lệ về mặt kỹ thuật** (ví dụ trường tiền là số) chưa chắc **đúng nghiệp vụ**; và **khác mức thông thường** chưa chắc **sai dữ liệu**.

## 3. Nhận diện những loại bất thường thường gặp

### 3.1. Bất thường theo miền giá trị hoặc quy tắc bắt buộc

Đây là những trường hợp có thể kiểm tra bằng ràng buộc đã xác nhận:

- Ngày phát sinh không thể phân tích vì sai định dạng, thiếu múi giờ hoặc nằm ngoài phạm vi hệ thống cho phép.
- Mã SKU không tồn tại trong danh mục tại ngày có hiệu lực.
- Mã giao dịch phải duy nhất nhưng xuất hiện nhiều lần trong cùng phiên bản dữ liệu.
- Với giao dịch bán thông thường, số lượng dương và số tiền sau giảm giá phải khớp công thức đã chốt. Giao dịch hoàn tiền cần quy tắc riêng.
- Phần trăm chiết khấu vượt phạm vi chính sách **nếu** không có chương trình ngoại lệ được phê duyệt.

Vi phạm quy tắc mạnh có thể cho thấy dữ liệu cần chặn khỏi báo cáo, nhưng vẫn phải phân biệt **lỗi ở trường đầu vào**, **lỗi trong quy tắc kiểm tra** và **trường hợp nghiệp vụ mới chưa được đặc tả**.

### 3.2. Bất thường thống kê

Khi dữ liệu không có ranh giới đúng/sai rõ ràng, có thể dùng thống kê để chọn các bản ghi cần xem trước:

| Phương pháp | Ý tưởng | Khi phù hợp | Giới hạn |
|---|---|---|---|
| **Ngưỡng nghiệp vụ** | Gắn cờ khi số lượng, số tiền hoặc tốc độ đổi vượt mốc do người phụ trách xác nhận | Có giới hạn vận hành hay chính sách cụ thể | Ngưỡng có thể lỗi thời khi sản phẩm hoặc quy mô thay đổi |
| **IQR (khoảng tứ phân vị)** | Đánh dấu giá trị ngoài khoảng từ Q1 − 1,5 × IQR đến Q3 + 1,5 × IQR | Dữ liệu số có phân phối tương đối ổn định theo nhóm so sánh | Nhạy với cỡ mẫu, mùa vụ, phân phối lệch và cách tính tứ phân vị |
| **Z-score** | Đánh giá khoảng cách đến trung bình theo độ lệch chuẩn | Dữ liệu tương đối đối xứng, đủ quan sát | Trung bình/độ lệch chuẩn bị ảnh hưởng bởi ngoại lệ; không phù hợp khi độ lệch chuẩn bằng 0 |
| **Median + MAD** | Đo độ lệch so với trung vị bằng trung vị độ lệch tuyệt đối | Nhóm có vài giá trị rất lớn/nhỏ | Cần xử lý MAD bằng 0 và chọn ngưỡng theo bối cảnh |
| **Biến động theo thời gian** | So với cùng ngày trong tuần, cùng mùa hoặc đường cơ sở | Theo dõi doanh thu, đơn hàng, tỷ lệ lỗi theo kỳ | Khuyến mại, nghỉ lễ và thay đổi định nghĩa KPI có thể tạo đột biến thật |

**Ví dụ IQR để phát hiện, không tự sửa:** giả sử giá trị đơn của một nhóm khách tương đồng (nghìn VND) là **90, 95, 100, 105, 110, 115, 500**. Với quy ước lấy trung vị của hai nửa và bỏ trung vị chung khi có 7 điểm: Q1 = 95, Q3 = 115, IQR = 20; ngưỡng trên = 115 + 1,5 × 20 = **145**. Giá trị **500** bị gắn cờ. Đây có thể là lỗi nhập giá trị hoặc một đơn sỉ hợp lệ. Các phần mềm có nhiều quy ước tính tứ phân vị khác nhau, nên phải thống nhất phương pháp trước khi kiểm thử hoặc đối chiếu.

Không dùng một ngưỡng cho tất cả SKU, khu vực hoặc thời kỳ nếu phân phối giữa các nhóm khác biệt. Tỷ lệ lỗi phát hiện cao trong mùa khuyến mại có thể cho biết **mô hình phát hiện không còn phù hợp**, thay vì cho biết dữ liệu bỗng sai hàng loạt.

### 3.3. Bất thường trong quan hệ và kết quả tổng hợp

Có những lỗi chỉ lộ ra khi nối bảng hoặc dựng KPI:

- Doanh thu toàn công ty khác tổng doanh thu các vùng không chồng lặp, dù cùng kỳ và cùng định nghĩa.
- Sau JOIN, số dòng bán tăng mạnh vì một giao dịch nối với nhiều sự kiện giao hàng; SUM tiền bị nhân đôi.
- Tỷ lệ hoàn tăng bất thường vì mẫu số loại mất nhóm đơn trong khi tử số vẫn giữ.
- Tồn kho cuối kỳ bị cộng qua nhiều bản chụp ngày và thành số lớn vô lý.
- Báo cáo hôm nay khác bản đã chốt hôm qua do nguồn cập nhật trạng thái cũ nhưng không có lịch sử phiên bản.

Các dấu hiệu này cần kiểm tra **mức hạt, khóa, quan hệ, filter context, thời điểm chốt và công thức KPI**, chứ không nên sửa từng ô trên dashboard.

## 4. Quy trình xác minh trước khi điều chỉnh

~~~mermaid
flowchart TD
    A["Phát hiện dấu hiệu bất thường"] --> B["Ghi cờ và khoanh vùng phạm vi"]
    B --> C["Kiểm tra quy tắc, đơn vị, grain và dữ liệu nguồn"]
    C --> D{"Đã đủ bằng chứng?"}
    D -->|Chưa| E["Chờ xác minh; gắn nhãn và quản lý rủi ro báo cáo"]
    D -->|Có| F{"Bản ghi có sai không?"}
    F -->|Không| G["Giữ nguyên; ghi ngoại lệ hợp lệ"]
    F -->|Có| H["Phê duyệt cách khắc phục tại nguồn hoặc tầng xử lý"]
    H --> I["Ghi lịch sử trước/sau và phiên bản"]
    I --> J["Đối soát lại KPI; đánh giá báo cáo bị ảnh hưởng"]
    G --> J
    E --> K["Thu thập thêm chứng từ hoặc quyết định nghiệp vụ"]
    K --> C
~~~

### Bước 1 — Phát hiện và ghi nhận bằng chứng ban đầu

Lưu khóa bản ghi, tên nguồn, thời điểm phát hiện, quy tắc kiểm tra và giá trị quan sát. Ví dụ: “Dòng **SL04** có `net_amount_vnd = 1.200.000`; `quantity × unit_price − discount = 120.000`; chênh lệch 1.080.000 VND”. Không chỉ ghi “số này nhìn sai”.

### Bước 2 — Khoanh vùng ảnh hưởng

Xác định lỗi thuộc một bản ghi, một SKU, một cửa hàng, một lần tải hay toàn bộ mô hình. Kiểm tra bản ghi có bị trùng sau JOIN, bị nhân đơn vị, thiếu dữ liệu nguồn hoặc đang ở trạng thái chưa chốt. Đếm số dòng bị ảnh hưởng và KPI/visual đang dùng trường đó.

### Bước 3 — Đối chiếu nguồn có thẩm quyền

Tra hóa đơn, phiếu nhập/xuất, đơn đặt hàng, nhật ký giao dịch, bảng giá có ngày hiệu lực hoặc chính sách khuyến mại. Nếu hai nguồn không nhất quán, ghi rõ nguồn nào được coi là chuẩn và **ai quyết định**. Một bản Excel gửi qua tin nhắn không tự động là nguồn đáng tin hơn hệ thống giao dịch.

### Bước 4 — Phân loại kết quả xác minh

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **CONFIRMED_ERROR** | Bằng chứng đủ rõ rằng dữ liệu hoặc xử lý hiện tại sai | Chốt giá trị đúng/cách khắc phục, xin phê duyệt nếu cần |
| **VALID_EXCEPTION** | Hiếm gặp nhưng có chứng từ hoặc quy tắc nghiệp vụ hợp lệ | Giữ giá trị; lưu giải thích và cân nhắc tách nhóm khi phân tích |
| **UNRESOLVED** | Còn thiếu chứng cứ, nguồn mâu thuẫn hoặc chưa có quy tắc | Không tự sửa; gắn cờ, chuyển chủ sở hữu xác minh |
| **RULE_FALSE_POSITIVE** | Dữ liệu đúng nhưng quy tắc phát hiện không phù hợp | Giữ dữ liệu; sửa/phiên bản hóa quy tắc phát hiện |

Một bản ghi chỉ nên có trạng thái **CORRECTED** sau khi lỗi đã xác nhận được xử lý và phép kiểm tra sau sửa đạt yêu cầu; “đã gắn cờ” không có nghĩa “đã làm sạch”.

### Bước 5 — Chọn cách xử lý phù hợp

- **Sửa tại nguồn khi có thể:** người có thẩm quyền cập nhật bản ghi/hạch toán điều chỉnh theo quy trình của hệ thống giao dịch; đồng bộ lại BI.
- **Áp dụng quy tắc sửa ở tầng xử lý:** khi nguồn không thể sửa ngay, tạo trường giá trị chuẩn hóa hoặc sự kiện điều chỉnh có dấu vết, kèm lý do, người phê duyệt và phiên bản quy tắc.
- **Cách ly bản ghi (quarantine):** dùng khi dữ liệu không đáng tin và mức rủi ro không cho phép đưa thẳng vào KPI; báo cáo phải ghi rõ số bản ghi/tổng giá trị bị tạm giữ và quy tắc phạm vi.
- **Giữ nguyên có gắn cờ:** dùng khi bản ghi hợp lệ hoặc chưa thể quyết định, nếu chính sách báo cáo cho phép. Với số liệu chưa xác minh có tác động lớn, có thể tạm hoãn công bố hoặc trình bày trạng thái dữ liệu chưa chốt thay vì tạo số chắc chắn giả.

**Không thay ngoại lệ bằng trung bình, cắt ngọn (winsorize), điền 0 hoặc xóa dòng chỉ vì vượt ngưỡng thống kê.** Những kỹ thuật này có thể phù hợp với một số mô hình phân tích khi được thiết kế và đánh giá thiên lệch, nhưng không tự động phù hợp cho KPI tài chính hoặc báo cáo điều hành cần đối soát.

### Bước 6 — Lưu lịch sử và kiểm tra tác động

Sau điều chỉnh, kiểm tra tổng nguồn với tổng fact, độ lệch KPI, các nhóm lọc, lịch sử kỳ báo cáo và báo cáo phụ thuộc. Ghi phiên bản công thức, thời điểm hiệu lực, lần cập nhật và khả năng tái dựng số trước/sau. Nếu bản đã công bố bị sai trọng yếu, phải theo quy trình thông báo và tái phát hành của tổ chức.

## 5. Ví dụ thực hành: phát hiện một giá trị sai giữa các ngoại lệ hợp lệ

Giả sử dữ liệu **tám dòng bán** của cửa hàng giả định trong **ngày 03/11/2026**, tiền tệ **VND**. Mỗi dòng có một `sale_line_id` duy nhất, trạng thái **POSTED**, và được ghi nhận là sự kiện bán trong ví dụ. Doanh thu thuần dòng bán theo quy ước mẫu là:

~~~text
net_amount_expected_vnd = quantity * unit_price_vnd - discount_vnd
~~~

Quy ước ví dụ: đơn giá và giảm giá đã được chọn trên cùng cơ sở thuế; không cộng phí vận chuyển; không có hoàn tiền trong bảng; giá trị tiền đều là số nguyên VND. Một chương trình hàng mẫu được phép ghi dòng có đơn giá 0; việc có tính hàng mẫu vào “sản lượng bán” hay không phải được định nghĩa riêng.

| Mã dòng | SKU | Số lượng | Đơn giá (VND) | Giảm giá (VND) | Doanh thu ghi nhận (VND) | Ngữ cảnh ban đầu |
|---|---|---:|---:|---:|---:|---|
| SL01 | A | 2 | 100.000 | 0 | 200.000 | Bán thông thường |
| SL02 | A | 1 | 120.000 | 20.000 | 100.000 | Có chiết khấu |
| SL03 | A | 3 | 90.000 | 0 | 270.000 | Bán thông thường |
| **SL04** | A | 1 | 120.000 | 0 | **1.200.000** | Chưa rõ vì sao số tiền lớn |
| SL05 | B | 1 | 1.200.000 | 0 | 1.200.000 | SKU cao cấp |
| SL06 | A | 1 | 0 | 0 | 0 | Có thể là hàng mẫu |
| SL07 | A | 50 | 100.000 | 0 | 5.000.000 | Có thể là bán sỉ |
| SL08 | A | 1 | 100.000 | 0 | 100.000 | Bán thông thường |

Các quy tắc phát hiện được **đề xuất để kiểm tra**, không phải quy tắc tự sửa:

1. **R1 — Sai công thức:** doanh thu ghi nhận khác số lượng × đơn giá − giảm giá trong cùng quy ước tiền. SL04 bị gắn cờ vì giá trị tính lại là **120.000 VND**, khác **1.200.000 VND** đang ghi nhận.
2. **R2 — Đơn giá cao khác thường theo nhóm:** SL05 có đơn giá cao hơn hàng SKU A, nhưng điều này không bất thường nếu đối chiếu đúng danh mục SKU B cao cấp.
3. **R3 — Đơn giá bằng 0:** SL06 cần đối chiếu mã chương trình hàng mẫu. Nếu được phê duyệt, đây là ngoại lệ hợp lệ.
4. **R4 — Số lượng lớn:** SL07 với 50 sản phẩm cần đối chiếu đơn đặt hàng sỉ. Nếu chứng từ xác nhận 50 sản phẩm, không được tự giảm xuống 5.

### 5.1. Kết quả xác minh

Giả sử người phụ trách đã đối chiếu được những bằng chứng sau:

| Mã dòng | Kết luận | Bằng chứng giả định | Quyết định xử lý |
|---|---|---|---|
| SL04 | **CONFIRMED_ERROR** | Hóa đơn và nhật ký POS đều ghi 1 × 120.000 VND, không giảm giá | Đưa doanh thu chuẩn hóa về **120.000 VND**, lưu giá trị gốc |
| SL05 | **VALID_EXCEPTION** | SKU B là dòng cao cấp; bảng giá và hóa đơn khớp 1.200.000 VND | Giữ nguyên |
| SL06 | **VALID_EXCEPTION** | Mã chương trình hàng mẫu có hiệu lực; giá 0 được phê duyệt | Giữ nguyên doanh thu 0; đánh dấu hàng mẫu để tính các KPI khác đúng phạm vi |
| SL07 | **VALID_EXCEPTION** | Đơn bán sỉ xác nhận 50 sản phẩm với giá 100.000 VND/sản phẩm | Giữ nguyên 5.000.000 VND |

Các kết luận trên chỉ đúng với **bằng chứng giả định của tình huống minh họa**. Trong hệ thống thực, nếu chưa có tài liệu đối chiếu thì cần giữ trạng thái **UNRESOLVED**, không mặc định các dòng này đã được xác minh.

### 5.2. Tác động đến doanh thu báo cáo

~~~text
Doanh thu theo dữ liệu ghi nhận ban đầu:
  200.000 + 100.000 + 270.000 + 1.200.000
  + 1.200.000 + 0 + 5.000.000 + 100.000
  = 8.070.000 VND

SL04 sau khi xác minh:
  1 * 120.000 - 0 = 120.000 VND

Giá trị ghi nhận vượt thực tế của SL04:
  1.200.000 - 120.000 = 1.080.000 VND

Doanh thu sau điều chỉnh có kiểm soát:
  8.070.000 - 1.080.000 = 6.990.000 VND
~~~

**Số dòng vẫn là 8.** SL05 và SL07 có giá trị lớn nhưng đã xác minh hợp lệ nên giữ nguyên. SL06 giá 0 cũng hợp lệ theo chương trình. Nếu xóa tất cả dòng “giá cao” hay “số lượng lớn”, kết quả sẽ thấp sai lệch nghiêm trọng. Bài học của tình huống là **điều chỉnh đúng SL04 vì có bằng chứng**, không điều chỉnh theo cảm tính.

### 5.3. Tạo hồ sơ điều chỉnh để có thể kiểm tra lại

Một nhật ký điều chỉnh của SL04 có thể ghi:

| Trường | Nội dung ví dụ |
|---|---|
| `issue_id` | DQ-20261103-004 |
| `source_system`, `record_key` | POS, SL04 |
| `rule_id`, `rule_version` | R1_AMOUNT_MATCH, v1 |
| `field` | `reported_net_amount_vnd` |
| `original_value` | 1.200.000 |
| `verified_value` | 120.000 |
| `reason` | Lệch công thức; chứng từ nguồn xác nhận số tiền đúng |
| `evidence_ref` | Tham chiếu hóa đơn/nhật ký POS trong hệ thống có phân quyền |
| `reviewer` / `approver` | Người kiểm tra và người duyệt cụ thể khi vận hành |
| `decision_at`, `effective_at` | Thời điểm phê duyệt và thời điểm điều chỉnh có hiệu lực |
| `applied_run_id` | ID lần xử lý đưa thay đổi vào BI |
| `affected_reports` | Danh sách KPI/dashboard sử dụng giá trị dòng bán |

Giữ nguyên **bản dữ liệu gốc** trong khu vực lưu thích hợp và áp dụng thay đổi có kiểm soát tại nguồn hoặc tầng chuyển đổi. Không ghi đè âm thầm một ô Excel rồi gửi báo cáo mới mà không có nhật ký, vì sau đó không thể giải thích chênh lệch giữa các lần phát hành.

## 6. Triển khai phép kiểm tra với SQL và bảng tính

### 6.1. Quy tắc SQL dùng để gắn cờ

Giả sử bảng `sales_line_staging` có mức hạt **một dòng bán có khóa duy nhất**; các cột tiền là kiểu số thập phân chính xác, cùng đơn vị VND và đã chuẩn hóa. Đây là truy vấn kiểm tra, **không thực hiện UPDATE hoặc DELETE**:

~~~sql
SELECT
    sale_line_id,
    sku,
    quantity,
    unit_price_vnd,
    discount_vnd,
    reported_net_amount_vnd,
    quantity * unit_price_vnd - discount_vnd AS expected_net_amount_vnd,
    CASE
        WHEN quantity IS NULL
          OR unit_price_vnd IS NULL
          OR discount_vnd IS NULL
          OR reported_net_amount_vnd IS NULL
        THEN 'MISSING_REQUIRED_FIELD'
        WHEN quantity <= 0
        THEN 'CHECK_QUANTITY_AND_EVENT_TYPE'
        WHEN ABS(
            reported_net_amount_vnd
            - (quantity * unit_price_vnd - discount_vnd)
        ) > 0
        THEN 'AMOUNT_MISMATCH'
        WHEN unit_price_vnd = 0
        THEN 'CHECK_ZERO_PRICE_PROGRAM'
        WHEN quantity > 20
        THEN 'CHECK_BULK_ORDER'
        ELSE 'NO_FLAG'
    END AS anomaly_flag
FROM sales_line_staging
WHERE posting_date = DATE '2026-11-03'
  AND posting_status = 'POSTED';
~~~

Trong ví dụ, **SL04** nhận `AMOUNT_MISMATCH`; **SL06** cần xác minh hàng mẫu; **SL07** cần kiểm tra đơn sỉ. **SL05 không bị gắn cờ trong truy vấn này** vì công thức tiền khớp; một phép kiểm tra phân phối giá có thể đánh dấu SL05 nếu so sai phân khúc. Để phát hiện giá quá cao, cần so đơn giá với dữ liệu tham chiếu của **cùng SKU, thời điểm hiệu lực và điều kiện bán**, không chỉ nhìn giá trị tuyệt đối.

Các ngưỡng `quantity > 20` và chênh lệch tiền bằng 0 trong truy vấn chỉ là **giả định minh họa**. Dự án thực phải phê duyệt quy tắc, xác định đơn vị/làm tròn, phân biệt bán với hoàn và thay đổi ngưỡng khi nghiệp vụ thay đổi. Nếu một bản ghi vi phạm nhiều quy tắc, nên thiết kế bảng kết quả **một dòng cho mỗi cặp (record_id, rule_id)** hoặc lưu danh sách cờ; biểu thức `CASE` trên chỉ cho cờ ưu tiên đầu tiên.

### 6.2. Kiểm tra trong Excel hoặc Power Query

Với bảng Excel có cột `Quantity`, `UnitPriceVND`, `DiscountVND` và `ReportedNetVND`, có thể tạo cột tính:

~~~text
ExpectedNetVND = Quantity * UnitPriceVND - DiscountVND
DifferenceVND  = ReportedNetVND - ExpectedNetVND
~~~

Nếu dùng **Excel Table** và các trường không bị thiếu, công thức tham khảo:

~~~excel
=[@Quantity]*[@UnitPriceVND]-[@DiscountVND]
~~~

Một cột `Flag` có thể đánh dấu chênh lệch khác 0 với điều kiện dữ liệu cùng phạm vi. Với **Power Query**, nên giữ các bước chuyển kiểu, làm sạch, nối tham chiếu và gắn cờ thành quy trình có thể chạy lại; không tự sửa trong từng ô kết quả. Lưu lại giá trị gốc và phiên bản tệp nguồn để đối chiếu.

### 6.3. Đưa kết quả lên dashboard mà không che giấu rủi ro

Trong Power BI, Tableau hoặc Looker, nhóm BI có thể xây một trang **giám sát chất lượng dữ liệu** bên cạnh báo cáo nghiệp vụ:

| Chỉ số giám sát | Mục đích |
|---|---|
| Tổng số bản ghi được kiểm tra | Xác định phạm vi và mẫu số |
| Số bản ghi gắn cờ theo quy tắc | Khoanh vùng nguyên nhân và xu hướng lỗi |
| Số đã xác nhận lỗi / ngoại lệ hợp lệ / chưa giải quyết | Phân biệt phát hiện với kết quả điều tra |
| Tổng giá trị tiền bị ảnh hưởng đã xác nhận | Đánh giá mức trọng yếu với KPI |
| Giờ dữ liệu chốt và giờ kiểm tra cuối | Biết kết quả đã cập nhật đến đâu |
| Số trường hợp quá hạn xử lý | Theo dõi trách nhiệm và tiến độ xác minh |

**Không mặc định số bản ghi bị gắn cờ là “số bản ghi sai”.** Nếu dữ liệu chưa xác minh ảnh hưởng tới quyết định quan trọng, giao diện cần hiển thị trạng thái chưa chốt, hoặc áp dụng cơ chế tạm dừng phát hành theo chính sách. Một thẻ KPI “sạch” nhưng âm thầm loại dữ liệu chưa xác minh có thể còn gây hiểu lầm hơn một cảnh báo rõ ràng.

## 7. Cách đánh giá chất lượng sau khi xử lý

Nên có bộ tiêu chí nghiệm thu riêng cho công việc làm sạch:

1. **Bảo toàn phạm vi:** số dòng trước và sau biến đổi khớp kỳ vọng; nếu loại hoặc cách ly, có danh sách và lý do. Với tình huống mục 5, cả **8 dòng** vẫn được lưu và truy xuất được.
2. **Đối soát công thức:** những dòng bán có quy tắc chuẩn đã chốt phải khớp số lượng × đơn giá − giảm giá; ngoại lệ đã phê duyệt được giải thích bằng mã lý do.
3. **Đối soát tổng:** sau sửa SL04, doanh thu thuần mẫu phải bằng **6.990.000 VND**, tổng phần chênh được ghi là **1.080.000 VND**.
4. **Đúng trạng thái xác minh:** SL04 là lỗi đã điều chỉnh; SL05, SL06, SL07 là ngoại lệ hợp lệ theo bằng chứng của ví dụ; không đếm những dòng này vào KPI “lỗi đã xác nhận”.
5. **Có thể truy vết:** từ số báo cáo lần được về khóa bản ghi, giá trị trước/sau, quy tắc, người phê duyệt và lần xử lý áp dụng.
6. **Kiểm soát thay đổi:** quy tắc phát hiện và điều chỉnh có phiên bản; thay đổi logic phải kiểm tra lại các kỳ, phân khúc và báo cáo liên quan.
7. **Theo dõi dữ liệu đến muộn:** khi nguồn sửa giao dịch đã chốt, xác định chính sách tính lại hoặc hạch toán điều chỉnh, tránh âm thầm làm lịch sử biến động.

### Các lỗi thực hành cần tránh

| Sai lầm | Vì sao nguy hiểm | Thực hành phù hợp |
|---|---|---|
| Tự xóa 1% giá trị cao nhất | Có thể xóa phần lớn doanh thu hợp lệ của nhóm khách sỉ | Kiểm tra theo SKU, loại khách, giao dịch và chứng từ |
| Thay giá trị thiếu hoặc bất thường bằng 0 | Làm thay đổi tổng và che giấu trạng thái không biết | Gắn cờ thiếu/chưa giải quyết, xử lý theo quy tắc được duyệt |
| Dùng công thức kiểm tra không cùng đơn vị | Báo lỗi hàng loạt hoặc bỏ sót sai lệch | Chuẩn hóa loại tiền, cơ sở thuế, đơn vị và làm tròn |
| Xem giá trị âm là sai trong mọi bảng | Giao dịch hoàn/điều chỉnh có thể mang dấu âm hợp lệ | Kiểm tra loại sự kiện và chính sách hạch toán |
| Chỉ sửa trên dashboard hoặc file xuất | Không sửa nguyên nhân, lần chạy sau lỗi tái diễn | Khắc phục tại nguồn hoặc mô hình xử lý có phiên bản |
| Ghi đè dữ liệu gốc không lưu lịch sử | Không tái hiện được số cũ khi kiểm toán hoặc giải thích | Lưu dữ liệu thô, bản sửa có người duyệt và log |
| Coi mọi cờ thống kê là lỗi dữ liệu | Tăng báo động giả, loại các sự kiện kinh doanh quan trọng | Xác minh với nguồn và người phụ trách |
| Chỉ kiểm tra từng dòng, bỏ qua quan hệ bảng | JOIN có thể nhân đôi tổng dù từng dòng nguồn đều đúng | Kiểm tra grain, cardinality, khóa và tổng sau JOIN |

## 8. Bài thực hành tự kiểm tra

Một cửa hàng giả định có dữ liệu `POSTED` trong ngày **05/11/2026**, cùng đơn vị VND và cùng quy ước doanh thu dòng bán `số lượng × đơn giá − giảm giá`:

| Mã dòng | SKU | Số lượng | Đơn giá (VND) | Giảm giá (VND) | Doanh thu ghi nhận (VND) | Thông tin thêm |
|---|---|---:|---:|---:|---:|---|
| C01 | A | 1 | 100.000 | 0 | 100.000 | Bán thông thường |
| C02 | A | 25 | 80.000 | 0 | 2.000.000 | Có thể là đơn sỉ |
| C03 | A | 1 | 90.000 | 10.000 | 800.000 | Cần kiểm tra tiền sau giảm |
| C04 | A | 1 | 0 | 0 | 0 | Có thể là hàng mẫu |

Giả sử chỉ có chứng từ xác nhận **C02 là đơn sỉ hợp lệ** và **C03 có giá trị đúng trên hóa đơn là 80.000 VND**. Hiện **chưa có chứng từ xác nhận C04**.

**Yêu cầu:**

1. Tính doanh thu ghi nhận ban đầu và chỉ ra dòng nào vi phạm công thức doanh thu mẫu.
2. Phân loại C02, C03, C04 thành **ngoại lệ hợp lệ**, **lỗi đã xác nhận** hoặc **chưa đủ bằng chứng**. Giải thích vì sao không được tự xóa C02 hoặc tự điền C04 theo suy đoán.
3. Tính doanh thu sau khi chỉ điều chỉnh các lỗi **đã xác nhận**. Ghi rõ điều kiện giới hạn của con số khi C04 còn chờ xác minh.
4. Đề xuất tối thiểu năm trường cho nhật ký xử lý và hai phép đối soát trước khi hiển thị kết quả trên dashboard.
5. Nêu cách xử lý nếu cùng lúc một số bản ghi bán bị nhân đôi sau JOIN với bảng nhiều trạng thái giao hàng.

### Gợi ý tự đối chiếu

- Doanh thu ban đầu = 100.000 + 2.000.000 + 800.000 + 0 = **2.900.000 VND**. C03 có số đúng theo công thức = 1 × 90.000 − 10.000 = **80.000 VND**, lệch **720.000 VND**. C01 và C02 khớp công thức; C04 bằng 0 cũng khớp nhưng cần kiểm tra tính hợp lệ nghiệp vụ.
- **C02 = VALID_EXCEPTION** theo chứng từ đơn sỉ; **C03 = CONFIRMED_ERROR** theo hóa đơn; **C04 = UNRESOLVED** vì chưa có bằng chứng chương trình hàng mẫu.
- Sau khi điều chỉnh riêng C03: **2.900.000 − 720.000 = 2.180.000 VND**. Đây là tổng tạm tính theo phạm vi bốn dòng và giả định giữ giá trị ghi nhận 0 cho C04; **chưa phải số cuối đã được xác nhận đầy đủ** cho tới khi C04 được xử lý theo chính sách.
- Nhật ký nên có `record_id`, `rule_id/version`, `original_value`, `verified_value`, `evidence_ref`, `reviewer/approver`, `decision_at`, `run_id` và trạng thái. Đối soát tổng tiền theo nguồn và fact sau sửa, cùng kiểm tra khóa bản ghi duy nhất.
- Nếu JOIN nhân bản dòng bán, cần sửa mức hạt/quan hệ trong mô hình và đối soát cardinality trước khi tính SUM; không xóa ngẫu nhiên những dòng trùng trên bảng kết quả.

## Ghi nhớ

**Phát hiện bất thường không đồng nghĩa xác nhận lỗi; xác nhận lỗi cũng chưa đồng nghĩa được tự ý sửa.** Một quy trình làm sạch dữ liệu đáng tin phải nắm ngữ cảnh, dùng phép kiểm tra phù hợp, xác minh với nguồn có thẩm quyền, ghi quyết định và bảo toàn lịch sử trước/sau điều chỉnh. Khi điều chỉnh, luôn kiểm tra lại mức hạt, tổng tiền, KPI, lịch cập nhật và phạm vi báo cáo bị ảnh hưởng. Nhờ vậy, bảng tính và dashboard BI phản ánh dữ liệu có thể giải thích, đối soát và sử dụng có trách nhiệm trong quyết định kinh doanh.
