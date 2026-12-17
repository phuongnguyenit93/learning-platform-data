# Xây dựng phân tích tình huống và độ nhạy theo giả định

> **Chương:** Phân tích kinh doanh  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **phân tích tình huống (scenario analysis)**, **phân tích độ nhạy (sensitivity analysis)**, **dự báo (forecast)** và **mục tiêu kế hoạch (target)**.
- Chuyển một quyết định kinh doanh thành mô hình **đầu vào → công thức → chỉ số kết quả**, với giả định và đơn vị được công bố rõ ràng.
- Tạo các tình huống **cơ sở**, **bất lợi** và **thuận lợi** mà các giả định không mâu thuẫn với nhau.
- Thực hiện phân tích **một biến**, **hai biến**, xác định **điểm hòa vốn** và trình bày kết quả dạng bảng/biểu đồ độ nhạy.
- Đối soát kết quả tính toán, kiểm tra miền hợp lệ và nhận diện các giới hạn như quan hệ phụ thuộc, năng lực cung ứng hoặc dữ liệu thiếu.
- Xây bảng tính và báo cáo BI có tham số giả định, ghi nhận phiên bản, nguồn dữ liệu và quyết định hành động, tránh nhầm kết quả mô phỏng với doanh thu thực tế.

## 2. Phân tích tình huống và độ nhạy giải quyết câu hỏi gì?

Một dashboard BI thông thường cho biết **điều gì đã xảy ra**: doanh thu tháng trước, lợi nhuận hiện tại hoặc khu vực không đạt kế hoạch. Nhà quản lý còn cần biết **điều gì có thể xảy ra nếu một số điều kiện thay đổi**.

Ví dụ: “Nếu số đơn giảm 10%, giá bán giảm 5% và chi phí đầu vào tăng 5% cùng lúc, lợi nhuận tháng tới sẽ ra sao?” hoặc “Khi các yếu tố khác không đổi, lợi nhuận nhạy nhất với giá bán, số đơn hay chi phí nguyên liệu?”

Đây là hai bài toán liên quan nhưng khác nhau:

| Phương pháp | Thao tác với giả định | Câu hỏi trả lời | Đầu ra |
|---|---|---|---|
| **Phân tích tình huống** | Thay đổi **một nhóm giả định có liên hệ** cùng lúc | “Nếu môi trường kinh doanh diễn biến theo kịch bản này?” | Giá trị KPI cho từng tình huống và chênh so với cơ sở |
| **Phân tích độ nhạy một biến** | Thay **một đầu vào**, giữ các đầu vào khác ở mức tham chiếu | “KPI biến động bao nhiêu khi X thay đổi?” | Bảng ±, biểu đồ tornado, thứ tự yếu tố tác động |
| **Phân tích độ nhạy hai biến** | Cho **hai đầu vào** biến thiên trên một lưới giá trị | “Tổ hợp giá và số đơn nào khiến lợi nhuận âm?” | Ma trận kết quả và vùng rủi ro |
| **Phân tích điểm hòa vốn/ngưỡng** | Tìm giá trị đầu vào khiến KPI đạt mức mục tiêu | “Cần tối thiểu bao nhiêu đơn để không lỗ?” | Điểm ngưỡng và khoảng cách với mức hiện tại |
| **Dự báo** | Ước lượng diễn biến tương lai bằng dữ liệu và giả thuyết dự báo | “Kết quả kỳ tới có khả năng là bao nhiêu?” | Giá trị/chuỗi dự báo, có thể kèm khoảng bất định |

**Tình huống không tự động là dự báo.** Việc đặt tên “lạc quan” không có nghĩa kịch bản đó có xác suất xảy ra cụ thể. Kết quả của mô hình chỉ đúng **nếu các giả định được đặt ra đúng**; muốn gắn xác suất hoặc khoảng tin cậy cần thêm phương pháp và bằng chứng thích hợp.

### 2.1. Xác định quyết định trước khi lập mô hình

Một phân tích đáng dùng nên trả lời được:

1. **Quyết định:** tăng giá, điều chỉnh chiết khấu, tăng tồn kho hay kiểm soát chi phí?
2. **Chỉ tiêu ra quyết định:** lợi nhuận mô phỏng, doanh thu thuần, dòng tiền, mức tồn cần thiết?
3. **Đường cơ sở:** dùng kỳ nào, phạm vi nào, dữ liệu đã đủ và được đối soát chưa?
4. **Biến có thể điều khiển:** giá, chương trình giảm giá, định phí hoặc năng suất.
5. **Biến khó kiểm soát:** nhu cầu thị trường, tỷ giá, chi phí đầu vào, hành vi đối thủ.
6. **Giới hạn:** năng lực cửa hàng, trần giá, tồn kho, chính sách phê duyệt.
7. **Hành động sau phân tích:** khi kết quả vượt một ngưỡng, ai quyết định và quyết định gì?

Nếu chưa có quyết định hoặc KPI cụ thể, một bảng với hàng chục biến giả định thường chỉ tạo nhiều con số mà không giúp người dùng hành động.

## 3. Thiết kế mô hình từ driver đến KPI

**Driver** là biến đầu vào có tác động đến kết quả. Trong báo cáo bán lẻ, có thể bắt đầu bằng số đơn, số đơn vị trung bình mỗi đơn, giá bán bình quân, tỷ lệ giảm giá, chi phí biến đổi trên đơn vị và chi phí cố định.

Một mô hình minh họa theo tháng:

| Ký hiệu | Driver/KPI | Định nghĩa | Đơn vị |
|---|---|---|---|
| `N` | Số đơn | Số đơn dự kiến được hoàn tất trong tháng | đơn/tháng |
| `U` | Số lượng bình quân/đơn | Số đơn vị bán trung bình trên một đơn | đơn vị/đơn |
| `P` | Giá bán gộp bình quân | Giá mỗi đơn vị trước giảm giá | nghìn VND/đơn vị |
| `d` | Tỷ lệ giảm giá | Giảm giá tính theo tỷ lệ doanh thu gộp | số thập phân, ví dụ 0,10 |
| `C` | Biến phí/đơn vị | Giá vốn và chi phí biến đổi được quy ước cho mỗi đơn vị | nghìn VND/đơn vị |
| `F` | Định phí tháng | Khoản chi phí giả định không đổi trong miền phân tích | nghìn VND/tháng |
| `Q` | Số đơn vị bán | `N × U` | đơn vị/tháng |
| `G` | Doanh thu gộp | `Q × P` | nghìn VND/tháng |
| `R` | Doanh thu thuần | `Q × P × (1 − d)` | nghìn VND/tháng |
| `V` | Tổng biến phí | `Q × C` | nghìn VND/tháng |
| `M` | Lợi nhuận đóng góp | `R − V` | nghìn VND/tháng |
| `L` | Kết quả lợi nhuận mô phỏng | `M − F` | nghìn VND/tháng |

**Công thức chính:**

`L = N × U × [P × (1 − d) − C] − F`

`Tỷ suất lợi nhuận mô phỏng = L / R`, khi `R ≠ 0`.

Tên **“lợi nhuận mô phỏng”** được dùng cố ý: mô hình đơn giản này chưa xét thuế thu nhập, lãi vay, khấu hao, hoàn trả, phí khác hoặc những yếu tố kế toán có thể quan trọng. Không tự gọi `L` là lợi nhuận kế toán hay dòng tiền khi chưa đối chiếu đầy đủ chính sách doanh nghiệp.

### 3.1. Phân loại đầu vào và giả định

| Nhóm | Ví dụ | Cách lấy và kiểm soát |
|---|---|---|
| **Đầu vào thực tế** | Đơn hoàn tất tháng trước, giá và chiết khấu bình quân | Lấy từ dữ liệu đã đối soát và đúng cut-off |
| **Đầu vào từ kế hoạch** | Giá mục tiêu, ngân sách cố định | Chủ kế hoạch phê duyệt, gắn phiên bản |
| **Giả định thị trường** | Nhu cầu giảm 10%, giá mua tăng 5% | Ghi nguồn, chuyên gia xác nhận và phạm vi hợp lý |
| **Biến điều khiển** | Chính sách tăng giá hoặc giảm khuyến mại | Thử nhiều mức, xét tác động đến nhu cầu |
| **Ràng buộc** | Công suất tối đa, giá tối thiểu, lượng hàng sẵn có | Ngăn người dùng tạo tổ hợp không thể thực hiện |

### 3.2. Kiểm tra miền hợp lệ

Ngay tại lớp đầu vào, nên quy định:

- `N ≥ 0`; số đơn trong kịch bản ở dạng số nguyên nếu mô hình phục vụ quyết định số đơn thực tế.
- `U > 0` khi có đơn; số lượng bình quân có thể là **số thập phân** vì là trung bình.
- `P ≥ 0`, `C ≥ 0`, `F ≥ 0`.
- `0 ≤ d ≤ 1`; nếu giảm giá 110% xuất hiện, phải chặn hoặc yêu cầu giải thích.
- Các đơn vị tiền thống nhất; không trộn **VND** với **nghìn VND**.
- Những yếu tố khác được giữ không đổi phải được **ghi rõ**, không được để người dùng tự suy ra.

Mô hình không tự phản ánh giá thay đổi thì khách hàng sẽ mua ít đi, hay chiết khấu tăng thì số đơn sẽ tăng. Nếu quan hệ đó quan trọng, cần **mô hình nhu cầu hoặc giả định bổ sung có bằng chứng**, không dùng độc lập giá và số đơn như thể chắc chắn không ảnh hưởng nhau.

## 4. Ví dụ cơ sở: một tháng hoạt động bán lẻ

Giả định chuỗi cửa hàng muốn đánh giá lợi nhuận quản trị của **tháng tới** dựa trên mức vận hành tham chiếu. Các giá trị sau là **dữ liệu mô phỏng phục vụ học tập**, không phải dữ liệu của doanh nghiệp thật.

### 4.1. Bộ driver cơ sở

| Driver | Giá trị cơ sở | Đơn vị/giải thích |
|---|---:|---|
| `N` — Số đơn hoàn tất | 1.000 | đơn/tháng |
| `U` — Đơn vị/đơn | 1,5 | trung bình |
| `P` — Giá bán gộp bình quân | 200 | nghìn VND/đơn vị |
| `d` — Giảm giá | 10% | trên doanh thu gộp |
| `C` — Biến phí/đơn vị | 110 | nghìn VND/đơn vị |
| `F` — Định phí | 80.000 | nghìn VND/tháng, tức 80 triệu VND |

**Tính tuần tự:**

1. Số đơn vị bán: `Q = 1.000 × 1,5 = 1.500`.
2. Doanh thu gộp: `G = 1.500 × 200 = 300.000` nghìn VND.
3. Giảm giá: `300.000 × 10% = 30.000` nghìn VND.
4. Doanh thu thuần: `R = 300.000 − 30.000 = 270.000` nghìn VND.
5. Tổng biến phí: `V = 1.500 × 110 = 165.000` nghìn VND.
6. Lợi nhuận đóng góp: `M = 270.000 − 165.000 = 105.000` nghìn VND.
7. Lợi nhuận mô phỏng: `L = 105.000 − 80.000 = 25.000` nghìn VND.
8. Tỷ suất lợi nhuận mô phỏng: `25.000 / 270.000 ≈ 9,26%`.

**Đối soát độc lập:** lãi đóng góp mỗi đơn vị `200 × 0,90 − 110 = 70` nghìn VND; `1.500 × 70 − 80.000 = 25.000`. Hai cách tính phải khớp.

Các con số trong bài được trình bày theo **nghìn VND**, vì vậy `25.000` tương đương **25 triệu VND**, không phải 25.000 VND.

## 5. Phân tích tình huống: thay đổi nhiều giả định cùng lúc

Trong tình huống thực tế, biến động thường xảy ra đồng thời. Một kịch bản giá nguyên liệu tăng có thể đi kèm doanh số chậm lại và khuyến mại mạnh hơn. Mục tiêu là xây **các câu chuyện kinh doanh nhất quán**, không phải đổi tùy ý cho kết quả đẹp.

### 5.1. Thiết lập ba tình huống

Giữ `U = 1,5` và `F = 80.000` nghìn VND trong cả ba trường hợp để thấy tác động của các driver còn lại.

| Driver | Bất lợi | Cơ sở | Thuận lợi |
|---|---:|---:|---:|
| Số đơn `N` | 900 (−10%) | 1.000 | 1.100 (+10%) |
| Giá bán `P` | 190 (−5%) | 200 | 210 (+5%) |
| Tỷ lệ giảm giá `d` | 12% (+2 điểm %) | 10% | 8% (−2 điểm %) |
| Biến phí/đơn vị `C` | 115,5 (+5%) | 110 | 104,5 (−5%) |
| Đơn vị/đơn `U` | 1,5 | 1,5 | 1,5 |
| Định phí `F` | 80.000 | 80.000 | 80.000 |

**Giảm giá 10% → 12% là tăng 2 điểm phần trăm**, không phải tăng 2% tương đối. Còn biến phí 110 → 115,5 là **tăng 5% tương đối**. Nếu một bảng nhập liệu trộn hai cách diễn đạt này, kết quả có thể sai đáng kể.

Các kịch bản là **những tập giả định giả lập**, không được hiểu là ba giá trị dự báo có xác suất. Khi doanh nghiệp dùng thực tế, chủ sở hữu kịch bản cần giải thích lý do có thể đồng thời tăng giá và tăng số đơn trong tình huống thuận lợi, chẳng hạn sức cầu mạnh hơn hoặc thay đổi cơ cấu khách hàng. Nếu không có cơ sở, phải xem lại tổ hợp giả định.

### 5.2. Tính kết quả từng tình huống

| KPI (nghìn VND, trừ Q) | Bất lợi | Cơ sở | Thuận lợi |
|---|---:|---:|---:|
| Số đơn vị `Q` | 1.350 | 1.500 | 1.650 |
| Doanh thu gộp `G` | 256.500 | 300.000 | 346.500 |
| Giảm giá | 30.780 | 30.000 | 27.720 |
| Doanh thu thuần `R` | 225.720 | 270.000 | 318.780 |
| Biến phí `V` | 155.925 | 165.000 | 172.425 |
| Lợi nhuận đóng góp `M` | 69.795 | 105.000 | 146.355 |
| Định phí `F` | 80.000 | 80.000 | 80.000 |
| **Lợi nhuận mô phỏng `L`** | **−10.205** | **25.000** | **66.355** |
| Chênh lợi nhuận so với cơ sở | −35.205 | 0 | +41.355 |

**Đối soát tình huống bất lợi:**

`Q = 900 × 1,5 = 1.350` đơn vị.

Giá thuần mỗi đơn vị: `190 × (1 − 0,12) = 167,2` nghìn VND.

Lợi nhuận: `1.350 × (167,2 − 115,5) − 80.000 = 1.350 × 51,7 − 80.000 = −10.205` nghìn VND.

**Đối soát tình huống thuận lợi:**

`Q = 1.100 × 1,5 = 1.650` đơn vị.

`L = 1.650 × [210 × (1 − 0,08) − 104,5] − 80.000 = 1.650 × 88,7 − 80.000 = 66.355` nghìn VND.

Điểm quan trọng không chỉ là lợi nhuận dao động từ lỗ đến lãi; **cần giải thích driver nào thay đổi, mức nào, và tổ hợp đó có khả thi không**.

### 5.3. Diễn giải để ra quyết định

- **Cơ sở:** 25 triệu VND lợi nhuận mô phỏng, dùng làm mốc so sánh.
- **Bất lợi:** lỗ mô phỏng 10,205 triệu VND; có thể cần xác định kế hoạch ứng phó chi phí, giảm giá và lượng đơn.
- **Thuận lợi:** 66,355 triệu VND, nhưng không nên lấy làm ngân sách cam kết nếu chưa có bằng chứng về các giả định.
- **Khoảng kết quả của ba trường hợp:** từ `−10.205` đến `66.355` nghìn VND chỉ phản ánh **ba tổ hợp đã thử**, không phải khoảng tin cậy thống kê hay biên trên/dưới chắc chắn.

Có thể bổ sung xác suất vào phân tích nếu doanh nghiệp có phương pháp ước lượng và chủ sở hữu phê duyệt. Nếu không, **không gọi trung bình cộng ba tình huống là lợi nhuận kỳ vọng**.

## 6. Phân tích độ nhạy một biến (one-way sensitivity)

Ở phần này, **chỉ thay một driver mỗi lần**, còn mọi driver khác giữ giá trị cơ sở của mục 4. Việc này trả lời “KPI nhạy như thế nào với một giả định?” và giúp ưu tiên nghiên cứu biến đầu vào.

### 6.1. Bảng độ nhạy của lợi nhuận

| Driver thử nghiệm | Mức thấp | Lợi nhuận tại mức thấp | Mức cao | Lợi nhuận tại mức cao | Biên độ lợi nhuận |
|---|---:|---:|---:|---:|---:|
| **Giá bán P ±5%** | 190 | 11.500 | 210 | 38.500 | **27.000** |
| **Số đơn N ±10%** | 900 | 14.500 | 1.100 | 35.500 | **21.000** |
| **Biến phí C ±5%** | 104,5 | 33.250 | 115,5 | 16.750 | **16.500** |
| **Định phí F ±10%** | 72.000 | 33.000 | 88.000 | 17.000 | **16.000** |
| **Giảm giá d ±2 điểm %** | 8% | 31.000 | 12% | 19.000 | **12.000** |

*Toàn bộ lợi nhuận và chi phí trên tính bằng nghìn VND; mức giá/biến phí tính bằng nghìn VND mỗi đơn vị.*

**Ví dụ kiểm tra giá bán:** tại `P = 190` và mọi yếu tố khác ở cơ sở, `L = 1.500 × (190 × 0,90 − 110) − 80.000 = 11.500`. Tại `P = 210`, `L = 38.500`.

**Ví dụ kiểm tra biến phí:** tại `C = 115,5`, `L = 1.500 × (180 − 115,5) − 80.000 = 16.750`. Biến phí giảm xuống `104,5` cho lợi nhuận `33.250`.

Bảng có thể được vẽ thành **tornado chart**: mỗi thanh thể hiện khoảng lợi nhuận của một driver và sắp xếp theo chiều dài. Trong **miền thử nghiệm đã chọn**, giá bán có biên độ lớn nhất (**27.000 nghìn VND**).

**Không kết luận giá luôn là yếu tố rủi ro nhất trong mọi hoàn cảnh.** Thứ tự nhạy cảm phụ thuộc **phạm vi biến thiên** ta gán cho mỗi driver. So ±5% giá với ±50% số đơn có thể dẫn tới thứ tự khác; biến động lịch sử và tính khả thi nên được xem xét khi chọn khoảng thử.

### 6.2. Độ nhạy không đồng nghĩa quan hệ nhân quả

Khi giữ `N = 1.000` và tăng giá từ 200 lên 210, mô hình tính lợi nhuận tăng 13.500 nghìn VND. Điều đó **không chứng minh** việc tăng giá ngoài đời sẽ đem lại đúng mức tăng này.

Nếu giá cao hơn làm nhu cầu giảm, hiệu ứng tổng phải kết hợp một **hàm nhu cầu hoặc tình huống tương ứng**. Mô hình one-way là cách xác định tác động toán học **trong điều kiện các biến khác giữ nguyên**, không phải mô hình hành vi đã được kiểm nghiệm.

### 6.3. Đặt tiêu chí chọn phạm vi đầu vào

Khoảng độ nhạy có thể được xác định từ:

- Phân vị hoặc độ biến động của dữ liệu lịch sử cùng mùa/khu vực, sau khi loại vấn đề chất lượng dữ liệu.
- Biên giá/budget hoặc mức chiết khấu thực sự được phép vận hành.
- Kịch bản của bộ phận mua hàng, thị trường hoặc chủ quản lý kinh doanh.
- Tham số kỹ thuật như sức chứa cửa hàng, tồn kho và năng lực giao hàng.

Đừng lấy biến động quá khứ làm bảo đảm biến động tương lai sẽ nằm trong cùng khoảng. Với biến bất định cao, hãy ghi rõ đó là **giả định phục vụ kiểm tra**, không phải một dự báo có xác suất.

## 7. Phân tích độ nhạy hai biến (two-way sensitivity)

Để biết **tổ hợp giá bán và số đơn** nào đe dọa lợi nhuận, thay hai biến cùng lúc; những yếu tố khác giữ ở cơ sở: `U = 1,5`, `d = 10%`, `C = 110`, `F = 80.000`.

Lợi nhuận mô phỏng:

`L(N,P) = N × 1,5 × [P × 0,90 − 110] − 80.000`.

| Giá P / Số đơn N | 900 đơn | 1.000 đơn | 1.100 đơn |
|---|---:|---:|---:|
| **190 nghìn VND** | 2.350 | 11.500 | 20.650 |
| **200 nghìn VND** | 14.500 | **25.000** | 35.500 |
| **210 nghìn VND** | 26.650 | 38.500 | 50.350 |

*Mỗi ô là lợi nhuận mô phỏng, đơn vị nghìn VND. Đây là phân tích hai biến, không phải ba tình huống ở mục 5.*

Ví dụ ô `N = 900` và `P = 190`:

`900 × 1,5 × [190 × 0,90 − 110] − 80.000 = 1.350 × 61 − 80.000 = 2.350` nghìn VND.

Tất cả chín ô trong miền thử nghiệm hai biến này vẫn dương vì **chỉ giá và số đơn thay đổi**, không đồng thời tăng biến phí và tỷ lệ giảm giá như tình huống bất lợi. Đây là lý do không được nhầm bảng hai biến với kết quả kịch bản tổng hợp.

**Gợi ý trực quan hóa:** dùng ma trận/heatmap với giá ở hàng, số đơn ở cột; tô điểm nhận diện các ô có `L < 0` hoặc dưới ngưỡng lợi nhuận tối thiểu đã được phê duyệt. Không mã hóa màu thay cho nhãn số; luôn hiển thị đơn vị và các biến được giữ nguyên.

## 8. Điểm hòa vốn và giá trị ngưỡng

Ngoài giá trị trong một tình huống, nhà quản lý thường muốn biết **điều kiện tối thiểu để tránh lỗ**.

### 8.1. Hòa vốn theo số đơn vị

Với cơ sở, đóng góp mỗi đơn vị:

`m = P × (1 − d) − C = 200 × 0,90 − 110 = 70` nghìn VND/đơn vị.

Điều kiện không lỗ:

`Q × 70 − 80.000 ≥ 0`, suy ra `Q ≥ 80.000 / 70 ≈ 1.142,86`.

Nếu bán số đơn vị nguyên và các giả định giữ nguyên, cần **ít nhất 1.143 đơn vị**. Tại 1.143 đơn vị: `1.143 × 70 − 80.000 = 10` nghìn VND; tại 1.142 đơn vị: `−60` nghìn VND.

Với trung bình **1,5 đơn vị/đơn**, số đơn quy đổi là `1.142,86 / 1,5 ≈ 761,90`, thường trình bày **khoảng 762 đơn** theo mô hình kỳ vọng. Tuy nhiên, **1,5 là trung bình** chứ không phải số đơn vị cố định ở từng đơn; số đơn thực tế cần để đạt 1.143 đơn vị còn phụ thuộc cơ cấu giỏ hàng.

### 8.2. Hòa vốn theo giá

Giữ `Q = 1.500`, điều kiện hòa vốn theo giá:

`P ≥ (C + F/Q) / (1 − d)`, nếu `d < 1`.

Thay số: `P ≥ (110 + 80.000/1.500) / 0,90 ≈ 181,4815` nghìn VND/đơn vị. Nếu giá chỉ được đặt đến 0,01 nghìn VND, mức thấp nhất không lỗ là **181,49 nghìn VND/đơn vị** sau khi làm tròn lên.

Giá thấp hơn ngưỡng đó, trong giả định mọi yếu tố khác không đổi, có thể dẫn đến lỗ. Đây **không** phải khuyến nghị đặt giá thực tế; giá ảnh hưởng nhu cầu, đối thủ, thương hiệu và mức tồn, những yếu tố chưa có trong công thức.

### 8.3. Khi nào mô hình hòa vốn không dùng được?

Nếu `P × (1 − d) − C ≤ 0`, mỗi đơn vị bán không tạo đóng góp dương để bù định phí, nên **không có điểm hòa vốn dương** bằng việc đơn thuần bán thêm số lượng trong mô hình này. Cần thay đổi giá, chiết khấu, biến phí hoặc cấu trúc chi phí.

Cũng phải xét giới hạn năng lực: nếu số đơn vị hòa vốn lớn hơn công suất hoặc lượng hàng có thể cung ứng, điểm hòa vốn **đúng về toán học nhưng không khả thi về vận hành**.

## 9. Xây mô hình có kiểm soát trong Excel

Excel phù hợp cho một mô hình nhỏ, dễ xem công thức và thử tình huống bằng bảng. Không nên sửa chồng các con số “thực tế” khi đổi giả định.

### 9.1. Tách vùng input và output

Ví dụ bố trí một worksheet:

| Ô | Tên trường | Giá trị/công thức |
|---|---|---|
| B2 | Orders | `1000` |
| B3 | Units per order | `1.5` |
| B4 | Price (nghìn VND) | `200` |
| B5 | Discount rate | `10%` |
| B6 | Unit variable cost (nghìn VND) | `110` |
| B7 | Fixed cost (nghìn VND) | `80000` |
| B9 | Units | `=B2*B3` |
| B10 | Gross revenue | `=B9*B4` |
| B11 | Discount amount | `=B10*B5` |
| B12 | Net revenue | `=B10-B11` |
| B13 | Variable cost | `=B9*B6` |
| B14 | Contribution | `=B12-B13` |
| B15 | Modeled profit | `=B14-B7` |
| B16 | Modeled profit margin | `=IF(B12=0,NA(),B15/B12)` |
| B17 | Break-even units | `=IF(B4*(1-B5)<=B6,NA(),ROUNDUP(B7/(B4*(1-B5)-B6),0))` |

Khi dùng dấu phân cách công thức theo thiết lập vùng của Excel, có thể cần dùng dấu chấm phẩy thay dấu phẩy. Giá trị `1.5` cũng có thể nhập là `1,5` tùy thiết lập ngôn ngữ; điều quan trọng là ô thực sự là **số**, không phải chuỗi.

**Kiểm tra đầu ra khi nhập dữ liệu cơ sở:** `B9 = 1500`, `B12 = 270000`, `B15 = 25000`, `B17 = 1143`.

### 9.2. Bảng ba tình huống

Tạo bảng riêng: mỗi cột là Bất lợi, Cơ sở hoặc Thuận lợi; mỗi hàng là **đầu vào gốc và output tính bằng cùng công thức**. Khi thay driver theo kịch bản, không nhập tay vào ô lợi nhuận kết quả. Khóa các ô công thức hoặc phân biệt màu/vùng nhập để tránh vô tình sửa mô hình.

### 9.3. Data Table và độ nhạy

- Với **một biến**, dùng bảng giá thử của `P` (190, 200, 210) và công thức đầu ra tham chiếu ô lợi nhuận, hoặc dùng **What-If Analysis → Data Table** với input cell đúng.
- Với **hai biến**, đặt số đơn ở hàng, giá bán ở cột (hoặc ngược lại), chỉ định chính xác **row input cell** và **column input cell**. Đối chiếu ô giữa phải bằng **25.000**.
- Dùng **Scenario Manager** hoặc vùng giả định riêng nếu tổ chức đã chuẩn hóa cách làm, nhưng vẫn cần lưu nguồn và phiên bản của bộ giả định.
- Dùng **Goal Seek** để tìm giá, lượng hoặc mức giảm giá đạt một KPI mục tiêu, rồi kiểm tra ràng buộc nghiệp vụ.

Các tình huống nên được lưu **riêng theo phiên bản**, không chỉ có tên “Scenario 1”. Nên có mô tả, người nhập, thời điểm, phạm vi và giả định đã được duyệt.

## 10. Triển khai trong SQL, Power BI, Tableau và Looker

### 10.1. SQL: giữ một bảng driver và nhiều bộ giả định

Khi nhiều người cùng xem phân tích, nên tách **các driver cơ sở** khỏi **các bộ giả định có tên**. Ví dụ PostgreSQL dưới đây tự chứa ba tình huống của mục 5; dấu phần trăm giảm giá được lưu ở dạng số thập phân.

~~~sql
WITH baseline AS (
    SELECT
        1000::numeric AS orders,
        1.5::numeric AS units_per_order,
        200::numeric AS price_kvnd,
        0.10::numeric AS discount_rate,
        110::numeric AS unit_cost_kvnd,
        80000::numeric AS fixed_cost_kvnd
),
scenarios (
    scenario_name, orders_factor, price_factor,
    discount_point_change, cost_factor
) AS (
    VALUES
        ('Bat loi',    0.90::numeric, 0.95::numeric,  0.02::numeric, 1.05::numeric),
        ('Co so',      1.00::numeric, 1.00::numeric,  0.00::numeric, 1.00::numeric),
        ('Thuan loi',  1.10::numeric, 1.05::numeric, -0.02::numeric, 0.95::numeric)
),
drivers AS (
    SELECT
        s.scenario_name,
        b.orders * s.orders_factor AS orders,
        b.units_per_order,
        b.price_kvnd * s.price_factor AS price_kvnd,
        b.discount_rate + s.discount_point_change AS discount_rate,
        b.unit_cost_kvnd * s.cost_factor AS unit_cost_kvnd,
        b.fixed_cost_kvnd
    FROM baseline AS b
    CROSS JOIN scenarios AS s
)
SELECT
    scenario_name,
    ROUND(orders * units_per_order, 2) AS units_estimated,
    ROUND(orders * units_per_order * price_kvnd, 2) AS gross_kvnd,
    ROUND(orders * units_per_order * price_kvnd * (1 - discount_rate), 2)
        AS net_kvnd,
    ROUND(orders * units_per_order * unit_cost_kvnd, 2)
        AS variable_cost_kvnd,
    ROUND(
        orders * units_per_order
            * (price_kvnd * (1 - discount_rate) - unit_cost_kvnd)
        - fixed_cost_kvnd, 2
    ) AS modeled_profit_kvnd
FROM drivers
ORDER BY scenario_name;
~~~

Kỳ vọng lợi nhuận: **Bất lợi −10.205**, **Cơ sở 25.000**, **Thuận lợi 66.355** nghìn VND. Trong hệ thống thực tế, baseline cần lấy từ **một bảng dữ liệu đã đối soát, có kỳ/snapshot**, và bảng scenario cần có `scenario_id`, `version`, `owner`, `approved_at` và trạng thái. Không ghi đè các giao dịch thật bằng số dự kiến.

### 10.2. Power BI: tham số giả định không làm thay đổi số thực tế

Có thể dùng các bảng tham số **không có quan hệ (disconnected tables)** và `SELECTEDVALUE` để chọn giá trị giả định. DAX minh họa độc lập cho đúng bộ số của bài:

~~~dax
Modeled Profit (kVND) :=
VAR Orders =
    SELECTEDVALUE ( 'pOrders'[orders], 1000 )
VAR UnitsPerOrder = 1.5
VAR UnitPrice =
    SELECTEDVALUE ( 'pPrice'[price_kvnd], 200 )
VAR Discount =
    SELECTEDVALUE ( 'pDiscount'[discount_rate], 0.10 )
VAR UnitCost =
    SELECTEDVALUE ( 'pUnitCost'[unit_cost_kvnd], 110 )
VAR FixedCost = 80000
RETURN
    Orders * UnitsPerOrder
        * ( UnitPrice * ( 1 - Discount ) - UnitCost )
        - FixedCost
~~~

Các bảng `pOrders`, `pPrice`, `pDiscount` và `pUnitCost` là **đầu vào giả định**, không phải bảng giao dịch. Khi triển khai trên nhiều vùng/kỳ, không dùng cố định `1000` hoặc `80000` như baseline chung cho tất cả ngữ cảnh lọc; hãy tạo các measure baseline từ semantic model đúng phạm vi, rồi áp dụng tham số lên các measure đó.

Đặt thẻ **Actual** và **Scenario** riêng. Tham số What-if chỉ phục vụ mô phỏng và **không phải** cơ chế kiểm soát phân quyền hay bằng chứng giá trị tương lai chắc chắn xảy ra.

### 10.3. Tableau: parameter và calculated field

Với các tham số người dùng như `[Orders Assumption]`, `[Units Per Order]`, `[Price Assumption]`, `[Discount Assumption]`, `[Unit Variable Cost]` và `[Fixed Cost Assumption]`, phép tính mô phỏng có thể là:

~~~text
[Orders Assumption]
* [Units Per Order]
* (
    [Price Assumption] * (1 - [Discount Assumption])
    - [Unit Variable Cost]
  )
- [Fixed Cost Assumption]
~~~

Đây là ví dụ tính từ **các parameter vô hướng**, chưa kết hợp từng dòng fact. Khi dùng giá bán, sản lượng hoặc chiết khấu khác nhau theo vùng/sản phẩm, cần định nghĩa grain giả định tương ứng; không nhân một giá bình quân toàn công ty vào từng dòng chi tiết mà không có quy tắc trọng số.

### 10.4. Looker: lớp đo lường và bảng giả định có quản trị

Trong Looker, có thể tổ chức bộ driver cơ sở và bảng tình huống ở kho dữ liệu, công bố các trường và measure đã kiểm soát qua LookML/Explore, để người dùng chọn kịch bản và so sánh kết quả theo phân quyền.

Cần đặc biệt kiểm tra:

- Bảng scenario có **một dòng cho mỗi (`scenario_id`, `version`, `phạm vi phân tích`)** theo grain đã chốt.
- Khi JOIN fact với scenario, không tạo fan-out khiến giá trị Actual bị lặp.
- Measure lợi nhuận, đơn vị, ngày/kỳ và quyền được mô tả rõ; không sửa metric Actual để hiển thị giá trị Scenario.
- Việc chọn kịch bản trên một Explore không mặc định làm thay đổi các dashboard khác nếu chúng không dùng cùng model/định nghĩa.

**Looker** dùng LookML khác với **Looker Studio**; cần xác định sản phẩm và nguồn dữ liệu thật trước khi thiết kế trải nghiệm mô phỏng.

### 10.5. Nguyên tắc chung cho mọi công cụ

| Yếu tố | Điều cần thống nhất |
|---|---|
| **Baseline** | Cùng kỳ, nguồn, phiên bản dữ liệu, điều kiện KPI và múi giờ |
| **Scenario** | Mỗi bộ giả định có ID/phiên bản, người sở hữu và trạng thái |
| **Công thức** | Không có biến bị tính hai lần hoặc bị nhân do JOIN sai grain |
| **Đơn vị** | Nghìn VND, đơn, đơn vị/đơn, tỷ lệ và điểm phần trăm |
| **Quyền** | Người dùng chỉ mô phỏng trên phạm vi họ được phép truy cập |
| **Đối soát** | Kết quả cơ sở và các bộ mẫu khớp ở Excel/SQL/BI trong giới hạn làm tròn |
| **Công bố** | Dán nhãn “Mô phỏng theo giả định”, phân biệt với Actual/Forecast/Plan |

## 11. Thiết kế dashboard phân tích tình huống

Một bố cục dễ dùng gồm:

~~~text
+---------------------------------------------------------------------+
| PHÂN TÍCH TÌNH HUỐNG LỢI NHUẬN                                     |
| Kỳ cơ sở [Tháng ...]   Dữ liệu as-of [...]   Phiên bản [...]        |
+---------------------------------------------------------------------+
| Chọn tình huống [Cơ sở / Bất lợi / Thuận lợi]                       |
| Số đơn [...]  Giá [...]  Giảm giá [...]  Biến phí [...]  Định phí |
+--------------------------+----------------------+-------------------+
| Net Revenue              | Modeled Profit       | Chênh so cơ sở    |
| nghìn VND                | nghìn VND            | nghìn VND         |
+--------------------------+----------------------+-------------------+
| Bảng driver và giả định | Kết quả 3 tình huống | Tornado một biến |
+---------------------------------------------------------------------+
| Heatmap Giá × Số đơn     | Điểm hòa vốn | Cảnh báo miền giả định |
+---------------------------------------------------------------------+
| Ghi chú: Mô phỏng, không phải số thực tế hoặc dự báo chắc chắn.     |
+---------------------------------------------------------------------+
~~~

### 11.1. Những tương tác cần có

- Chọn kịch bản **được đặt tên** và xem toàn bộ driver của nó, không chỉ xem kết quả.
- Cho phép thay tham số trong miền hợp lệ, có cách **khôi phục cơ sở**.
- Hiển thị thay đổi theo **giá trị tuyệt đối và phần trăm** khi mẫu số có nghĩa; tránh phần trăm gây hiểu nhầm khi lợi nhuận cơ sở bằng 0 hoặc âm.
- Hiển thị biểu đồ độ nhạy **một biến** tách khỏi bảng tình huống nhiều biến.
- Đánh dấu những ô **dưới mức lợi nhuận tối thiểu**, không chỉ dùng màu mà thiếu chú giải.
- Thể hiện **phạm vi dữ liệu, đơn vị, kỳ, thời điểm as-of và người phê duyệt giả định**.

Một dashboard không nên mặc định đổi từ “bất lợi” sang “cơ sở” khi người dùng đổi vùng nếu baseline của vùng chưa sẵn sàng. Nên thông báo khi thiếu dữ liệu hoặc không thể tính, thay vì giữ giá trị cũ dưới một nhãn lọc mới.

## 12. Kiểm tra mô hình và giới hạn của phân tích

### 12.1. Kiểm thử tính đúng số học

| Mã | Ca thử | Kết quả kỳ vọng |
|---|---|---|
| **AC-01** | Bộ driver cơ sở mục 4 | `Q=1.500`, Gross `300.000`, Net `270.000` |
| **AC-02** | Kết quả cơ sở | Biến phí `165.000`, đóng góp `105.000`, lợi nhuận `25.000` |
| **AC-03** | Tình huống bất lợi | Net `225.720`, lợi nhuận **−10.205** |
| **AC-04** | Tình huống thuận lợi | Net `318.780`, lợi nhuận **66.355** |
| **AC-05** | Chỉ giảm giá bán 5% | Lợi nhuận **11.500**; các driver khác không đổi |
| **AC-06** | Chỉ tăng số đơn 10% | Lợi nhuận **35.500** |
| **AC-07** | Chỉ tăng biến phí 5% | Lợi nhuận **16.750** |
| **AC-08** | Ma trận hai biến P=190, N=900 | Lợi nhuận **2.350** |
| **AC-09** | Ma trận hai biến P=210, N=1.100 | Lợi nhuận **50.350** |
| **AC-10** | Hòa vốn theo số đơn vị ở cơ sở | **1.143** đơn vị nếu chỉ bán số nguyên |
| **AC-11** | Đầu vào giảm giá lớn hơn 100% hoặc giá âm | Bị chặn hoặc có thông báo rõ; không công bố kết quả không hợp lệ |
| **AC-12** | Cùng scenario và baseline trên Excel, SQL, Power BI | Kết quả khớp trong sai số làm tròn đã thống nhất |
| **AC-13** | Chọn vùng/kỳ người dùng không có quyền | Không lộ baseline, kết quả mô phỏng hoặc dữ liệu chi tiết trái phép |
| **AC-14** | Đổi phiên bản baseline hoặc giả định | Có thể tái hiện kết quả cũ và giải thích chênh lệch |

### 12.2. Các giới hạn không được bỏ qua

**Quan hệ phụ thuộc.** Giá, giảm giá, lượng đơn và cơ cấu sản phẩm có thể cùng thay đổi. One-way không đo được tất cả tương tác; tình huống nhiều biến cần được lựa chọn dựa trên hiểu biết nghiệp vụ.

**Giới hạn năng lực.** Bán 1.650 đơn vị có thể vượt khả năng cung ứng; khi đó biến phí và định phí có thể thay đổi theo bậc, làm mô hình tuyến tính không còn phù hợp.

**Độ trễ dữ liệu.** Baseline lấy từ dữ liệu tháng trước còn thiếu giao dịch hoặc chưa xử lý hoàn trả có thể khiến toàn bộ tình huống sai từ gốc.

**Không đồng nhất đơn vị.** Giá trong nghìn VND nhưng chi phí trong VND sẽ tạo chênh lệch 1.000 lần. Cần chuẩn hóa trước khi chạy mô hình.

**Tổng hợp trung bình.** Nhân một giá bán trung bình với tổng lượng có thể cho kết quả sai nếu giá, giảm giá hoặc mix khác nhau theo sản phẩm/kênh. Khi có sự khác biệt lớn, tính theo **grain nhóm sản phẩm × kênh × thời gian**, rồi tổng hợp các kết quả đã chuẩn hóa.

**Mô hình không đầy đủ.** Bài chưa xét thuế, vốn lưu động, tiền mặt, độ co giãn cầu, chi phí marketing, tỷ lệ hoàn trả hoặc chi phí cố định tăng theo công suất. Chỉ dùng để trả lời các quyết định nằm trong phạm vi giả định đã công bố.

**Độ chính xác không đồng nghĩa độ chắc chắn.** Con số 66.355 nghìn VND có thể chính xác theo công thức nhưng không có nghĩa lợi nhuận tương lai chắc chắn là 66,355 triệu VND.

## 13. Quản trị giả định và quá trình ra quyết định

Một bảng scenario dùng chung trong BI nên có:

| Trường | Ý nghĩa |
|---|---|
| `scenario_id` / `scenario_name` | Khóa và tên tình huống không bị nhầm |
| `scenario_version` | Phiên bản giả định phục vụ tái hiện |
| `baseline_period` / `baseline_as_of` | Kỳ và snapshot cơ sở |
| `scope` | Công ty, vùng, kênh, sản phẩm hoặc cửa hàng áp dụng |
| `driver_name` / `assumption_value` / `unit` | Tên biến, giá trị, đơn vị và cách hiểu |
| `source_of_assumption` | Nguồn nghiên cứu, kế hoạch hoặc nhận định người phụ trách |
| `owner` / `approval_status` / `approved_at` | Người phụ trách và trạng thái phê duyệt |
| `created_at` / `updated_at` | Theo dõi thay đổi |
| `limitations` | Ràng buộc năng lực, giả định độc lập và phần ngoài phạm vi |

**Đầu vào mô phỏng không phải giao dịch thật.** Không ghi scenario vào fact_sales_line khiến báo cáo thực tế tính gộp doanh số giả định. Tách bảng thực tế, bảng giả định và kết quả mô phỏng để người dùng có thể đổi kịch bản mà không làm mất số gốc.

### 13.1. Quy trình phê duyệt và phản hồi

1. Nhà phân tích đề xuất bộ driver, công thức và bảng tình huống.
2. Chủ sở hữu KPI xác nhận phạm vi, công thức và giả định nào do bộ phận nào phụ trách.
3. Nhóm dữ liệu xác nhận baseline, đơn vị, grain và cut-off.
4. Kiểm thử số học, miền đầu vào và trường hợp biên; so kết quả Excel/SQL/BI.
5. Chủ quyết định duyệt các tình huống sẽ dùng trong cuộc họp; đánh dấu kịch bản chưa duyệt nếu chỉ để khám phá.
6. Khi xuất báo cáo, lưu ID phiên bản và phương án hành động gắn với từng ngưỡng.
7. Sau kỳ thực tế, so **kết quả thực tế với kịch bản** để học về độ chính xác của giả định, nhưng không gán nhãn “dự báo sai” cho một stress-test vốn không nhằm dự báo.

### 13.2. Mẫu kết luận hướng đến hành động

> Ở bộ giả định cơ sở, lợi nhuận mô phỏng đạt **25 triệu VND/tháng**. Nếu số đơn giảm 10%, giá bán giảm 5%, giảm giá tăng 2 điểm phần trăm và biến phí/đơn vị tăng 5%, kết quả chuyển thành **lỗ 10,205 triệu VND/tháng**. Trong các khoảng thử một biến đã chọn, giá bán tạo biên độ lợi nhuận lớn nhất. Cần kiểm tra khả năng duy trì mức giá, kế hoạch khuyến mại và ràng buộc nhu cầu trước khi phê duyệt hành động.

Đây là **cách diễn giải kết quả của dữ liệu giả lập**; trong báo cáo thực tế phải nêu kỳ, phiên bản, người sở hữu giả định và bằng chứng hỗ trợ các mức thay đổi.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Trộn số Actual với đầu vào giả định | Dashboard không phân biệt dữ liệu thật và giả định | Tách mô hình, nhãn, màu/định nghĩa và nguồn |
| Thay nhiều biến nhưng gọi là độ nhạy một biến | Không biết tác động riêng của từng driver | Dùng hai loại phân tích và nhãn rõ ràng |
| Gọi kịch bản “thuận lợi” là dự báo nhiều khả năng nhất | Người dùng hiểu nhầm xác suất | Ghi rõ xác suất nếu đã có mô hình; nếu không thì để trống |
| Dùng tỷ lệ % thay cho điểm phần trăm | Giá trị giảm giá sai, lợi nhuận sai | Ghi đơn vị thay đổi ngay trong bảng driver |
| Thay giá mà bỏ qua tác động đến số đơn | Mô hình quá lạc quan hoặc phi thực tế | Thử tương tác giá–nhu cầu hoặc mô hình co giãn |
| Thay chi phí cố định như biến phí hoặc ngược lại | Sai ngưỡng hòa vốn | Định nghĩa rõ chi phí theo đơn vị và theo kỳ |
| Tạo nhiều kịch bản từ bảng fact JOIN sai grain | Nhân doanh thu và chi phí ngay từ baseline | Kiểm tra khóa, cardinality, tổng trước/sau JOIN |
| Sử dụng số trung bình trên mix thay đổi mạnh | Sai lệch khi tổng hợp | Tính theo nhóm đủ chi tiết rồi cộng |
| Không chặn đầu vào vô lý | Mô hình sinh chiết khấu >100%, giá âm | Validation và cảnh báo rõ |
| Chỉ chọn một con số kết quả | Không giải thích được nguyên nhân và khả năng ứng phó | Hiển thị driver, chênh lệch, ngưỡng và hạn chế |
| Không lưu phiên bản | Không tái hiện được quyết định trước đây | Lưu scenario_id, version, snapshot và người phê duyệt |

## 15. Bài tập vận dụng

Một cửa hàng muốn đánh giá **lợi nhuận mô phỏng theo tháng** từ đơn bán đã hoàn tất. Sử dụng dữ liệu giả lập riêng dưới đây, **không cộng với bộ số liệu ở mục 4–8**.

**Giả định cơ sở:**

| Driver | Giá trị |
|---|---:|
| Số đơn/tháng | 600 |
| Số đơn vị bình quân/đơn | 2 |
| Giá gộp/đơn vị | 120 nghìn VND |
| Tỷ lệ giảm giá | 5% |
| Biến phí/đơn vị | 70 nghìn VND |
| Định phí/tháng | 40.000 nghìn VND |

Giữ các quy tắc như mô hình chính: doanh thu thuần = số đơn vị × giá × (1 − giảm giá); biến phí = số đơn vị × biến phí đơn vị; lợi nhuận = doanh thu thuần − biến phí − định phí. Chưa xét thuế, hoàn hàng, giới hạn công suất và phản ứng của nhu cầu theo giá.

**Nhiệm vụ:**

1. Tính số đơn vị bán, gross, discount, net, tổng biến phí, lợi nhuận đóng góp, lợi nhuận và tỷ suất lợi nhuận cơ sở.
2. Lập một tình huống bất lợi với **số đơn giảm 15%**, **giảm giá tăng từ 5% lên 8%**, **biến phí/đơn vị tăng 10%**; các biến còn lại giữ nguyên. Tính net, biến phí và lợi nhuận.
3. Phân tích độ nhạy **chỉ số đơn tăng 10%** trong khi mọi biến khác giữ mức cơ sở. Lợi nhuận đổi bao nhiêu?
4. Phân tích độ nhạy **chỉ giá bán giảm 5%** trong khi số đơn, giảm giá, biến phí và định phí giữ nguyên. Lợi nhuận là bao nhiêu?
5. Tìm số đơn vị tối thiểu cần bán để không lỗ ở giá và chi phí cơ sở. Nếu `U = 2` đơn vị/đơn ổn định, ước lượng số đơn tối thiểu.
6. Nêu hai giới hạn nghiệp vụ khiến kết quả mô phỏng chưa thể dùng như dự báo chính thức.

### Gợi ý tự đối chiếu

- **Cơ sở:** `Q = 600 × 2 = 1.200` đơn vị; gross `1.200 × 120 = 144.000`; discount `7.200`; net **136.800**; biến phí **84.000**; đóng góp **52.800**; lợi nhuận **12.800** nghìn VND; tỷ suất `12.800/136.800 ≈ 9,36%`.
- **Bất lợi:** `N = 510`, `Q = 1.020`, giảm giá **8%**, biến phí/đơn vị **77**. Net `1.020 × 120 × 0,92 = 112.608`; biến phí `1.020 × 77 = 78.540`; đóng góp `34.068`; lợi nhuận **−5.932** nghìn VND.
- **Chỉ số đơn +10%:** `N = 660`, `Q = 1.320`, đóng góp/đơn vị `120×0,95−70 = 44`; lợi nhuận `1.320×44−40.000 = 18.080` nghìn VND, tăng **5.280** so với cơ sở.
- **Chỉ giá −5%:** `P = 114`, doanh thu thuần `1.200×114×0,95 = 129.960`, đóng góp `129.960−84.000 = 45.960`, lợi nhuận **5.960** nghìn VND.
- **Hòa vốn:** đóng góp mỗi đơn vị `114−70 = 44`; `Q ≥ 40.000/44 ≈ 909,09`, nên cần tối thiểu **910 đơn vị**. Nếu mỗi đơn có trung bình chính xác **2 đơn vị**, số đơn tương đương tối thiểu **455**.
- **Giới hạn:** giá có thể làm lượng mua thay đổi; công suất và tồn kho có thể không đủ; biến phí có thể tăng theo mức bán; kết quả chưa xét thuế/phí hay khác biệt mix. Cần xác nhận ràng buộc và dữ liệu trước khi dùng làm dự báo.

## 16. Ghi nhớ

**Phân tích tình huống** thay một tập driver để xem tác động kết hợp; **phân tích độ nhạy** cô lập tác động của một hoặc hai biến; **điểm hòa vốn** cho biết ngưỡng cần đạt. Cả ba cần một mô hình đầu vào–công thức–KPI rõ ràng, đường cơ sở được đối soát, đơn vị nhất quán và giả định có người chịu trách nhiệm. Hãy giữ **Actual, Plan, Forecast và Scenario** tách biệt, kiểm thử đầu ra số học, ghi rõ phạm vi thay đổi và những tương tác chưa được mô hình hóa. Khi dùng Excel, Power BI, Tableau hoặc Looker, giá trị lớn nhất không nằm ở số kịch bản được tạo ra mà ở **quyết định được cải thiện nhờ hiểu yếu tố tác động, rủi ro và ngưỡng hành động**.
