# Chuẩn hóa đơn vị đo, tiền tệ và phương pháp quy đổi

Trong hệ thống **Business Intelligence (BI)**, dữ liệu từ nhiều nguồn thường được ghi theo những quy ước khác nhau: cùng một khối lượng có nơi dùng gam, nơi dùng kilôgam; doanh thu có thể ghi bằng VND, USD hoặc EUR; tỷ lệ phần trăm có thể được lưu thành `0,075` hoặc `7,5`. Nếu cộng, so sánh hoặc vẽ biểu đồ trực tiếp, báo cáo có thể sai dù dữ liệu đầu vào không bị nhập nhầm.

Chuẩn hóa giúp hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách quy định **đơn vị gốc**, **đơn vị chuẩn**, **phương pháp chuyển đổi**, **thời điểm áp dụng** và **cách trình bày**. Các nguyên tắc dưới đây có thể dùng khi lập mô hình dữ liệu và triển khai bảng tính, Power BI, Tableau hoặc Looker.

> **Nguyên tắc cốt lõi:** Chỉ cộng hoặc so sánh trực tiếp các giá trị có cùng ý nghĩa, cùng đơn vị, cùng kỳ đo và cùng cơ sở quy đổi. Luôn giữ thông tin đủ để truy ngược giá trị đã chuẩn hóa về giá trị nguồn.

## 1. Kết quả học tập

Sau khi học xong, bạn có thể:

1. Phân biệt đơn vị nguồn, đơn vị chuẩn trong mô hình BI và định dạng hiển thị trên dashboard.
2. Lập bảng quy đổi đơn vị đo có quy tắc rõ ràng, xử lý được cả đơn vị ghép như VND/kg.
3. Đọc đúng hướng tỷ giá tiền tệ, chọn thời điểm tỷ giá phù hợp với mục đích báo cáo và tính doanh thu quy đổi.
4. Thiết kế cấu trúc dữ liệu và quy trình kiểm tra để tránh nhân đôi bản ghi, dùng thiếu tỷ giá hoặc làm tròn quá sớm.
5. Diễn giải được vì sao báo cáo quy đổi theo tỷ giá giao dịch, tỷ giá cuối kỳ và tỷ giá cố định có thể cho ra những con số khác nhau.

## 2. Những khái niệm cần phân biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Giá trị nguồn** (*raw value*) | Hệ thống ban đầu ghi con số nào? | `750` |
| **Đơn vị nguồn** (*source unit*) | Con số đó đang được đo bằng gì? | `g` |
| **Đơn vị chuẩn** (*canonical unit*) | Doanh nghiệp thống nhất lưu/tổng hợp bằng gì? | `kg` |
| **Giá trị chuẩn hóa** (*normalized value*) | Sau quy đổi, con số có giá trị bao nhiêu? | `0,75 kg` |
| **Đơn vị hiển thị** (*display unit*) | Người xem dashboard cần thấy theo thang nào? | `0,75 kg` hoặc `750 g` |
| **Phương pháp quy đổi** | Dùng công thức, hệ số, bảng tỷ giá nào? | `kg = g / 1000` |
| **Ngày/giờ hiệu lực** | Công thức hay tỷ giá nào có hiệu lực với bản ghi? | Tỷ giá dùng cho giao dịch ngày 20/11/2026 |
| **Nguồn quy ước** | Ai quy định và duy trì bảng chuyển đổi? | Bộ phận dữ liệu và tài chính xác nhận |

Ba lớp rất dễ bị nhầm:

- **Giá trị nguồn:** cần lưu để đối soát và phát hiện lỗi từ hệ thống nhập liệu.
- **Giá trị chuẩn hóa:** phục vụ nối bảng, tính toán, lọc và tổng hợp nhất quán.
- **Giá trị trình bày:** phục vụ người xem, có thể rút gọn thành nghìn, triệu hoặc tỷ nhưng không làm thay đổi dữ liệu chuẩn bên dưới.

Ví dụ, **1.250.000.000 VND** vẫn nên là cùng một giá trị trong mô hình dù được hiển thị thành **1,25 tỷ VND**. Không được có chỗ coi `1,25` là số VND, chỗ khác coi là tỷ VND mà không ghi đơn vị.

## 3. Chuẩn hóa đơn vị đo vật lý và đơn vị nghiệp vụ

### 3.1. Xác định đại lượng trước khi chọn đơn vị

Một đơn vị chỉ có ý nghĩa khi gắn với **đại lượng** mà nó biểu diễn. Một số ví dụ:

| Đại lượng | Đơn vị nguồn có thể gặp | Đơn vị chuẩn đề xuất cho ví dụ |
|---|---|---|
| Khối lượng hàng hóa | g, kg, tấn hệ mét | kg |
| Chiều dài vận chuyển | m, km | km |
| Dung tích | mL, L | L |
| Thời lượng xử lý | giây, phút, giờ | giây |
| Tiền tệ báo cáo tại Việt Nam | VND, USD, EUR | VND, kèm giá trị gốc |
| Số lượng bán | chiếc, hộp, thùng | đơn vị bán cơ sở đã định nghĩa cho từng sản phẩm |
| Tỷ lệ | số thập phân hoặc % | tỷ số không thứ nguyên, ví dụ `0,075` |

Đây là **gợi ý thiết kế trong ví dụ**, không phải đơn vị bắt buộc cho mọi doanh nghiệp. Chọn đơn vị chuẩn theo nhu cầu phân tích và phạm vi dữ liệu. Không thể quy đổi **hộp → chiếc** chỉ bằng một hằng số toàn hệ thống nếu mỗi mã hàng có số chiếc/hộp khác nhau. Trong trường hợp ấy, hệ số quy đổi phải đi theo mã sản phẩm, quy cách đóng gói và thời gian hiệu lực.

### 3.2. Công thức quy đổi thông thường

Với đại lượng có hệ số nhân:

**Giá trị chuẩn = Giá trị nguồn × Hệ số đổi từ đơn vị nguồn sang đơn vị chuẩn.**

Một số hệ số chính xác theo định nghĩa:

| Quy đổi | Công thức | Ví dụ |
|---|---|---|
| g → kg | `kg = g / 1000` | 750 g = **0,75 kg** |
| tấn hệ mét → kg | `kg = tấn × 1000` | 1,2 tấn = **1.200 kg** |
| m → km | `km = m / 1000` | 3.500 m = **3,5 km** |
| mL → L | `L = mL / 1000` | 250 mL = **0,25 L** |
| phút → giây | `giây = phút × 60` | 2,5 phút = **150 giây** |
| giờ → giây | `giây = giờ × 3600` | 1,5 giờ = **5.400 giây** |

Ví dụ kho có hai kiện hàng: kiện A nặng **750 g**, kiện B nặng **1,2 kg**. Tổng khối lượng chuẩn là `0,75 + 1,2 = 1,95 kg`, không phải `750 + 1,2 = 751,2 kg`.

**Không phải phép đổi đơn vị nào cũng chỉ có phép nhân.** Nhiệt độ là ví dụ quen thuộc:

**°F = (°C × 9/5) + 32.**

Chẳng hạn 20°C = 68°F. Không thể dùng tỷ lệ `°F = °C × 1,8` vì thiếu độ lệch 32; cũng không nên cộng các nhiệt độ như cộng khối lượng. Khi cần tính nhiệt độ trung bình, phải xét trọng số và ý nghĩa đo trước khi tổng hợp.

### 3.3. Đơn vị ghép: quy đổi cả tử số và mẫu số

Đơn giá, năng suất và chi phí thường có đơn vị dạng **A/B**: VND/kg, VND/giờ, sản phẩm/phút. Khi đổi đơn vị ở mẫu số, hệ số có thể đi theo chiều ngược với trực giác.

Giả sử giá niêm yết là **6.000 VND/100 g**:

**6.000 VND / 100 g × 1.000 g/kg = 60.000 VND/kg.**

Hoặc, nếu năng suất là **2 sản phẩm/phút**, thì:

**2 sản phẩm/phút × 60 phút/giờ = 120 sản phẩm/giờ.**

Để kiểm tra nhanh, hãy viết đơn vị đi theo phép tính và rút gọn như phân số. Nếu kết quả cần là VND/kg nhưng biểu thức cuối cùng vẫn mang đơn vị VND/g, công thức chưa được quy đổi hoàn chỉnh.

### 3.4. Đơn vị phần trăm và điểm phần trăm

Tỷ lệ thường được lưu ở dạng **thập phân** để tiện tính toán:

- `0,075` tương đương **7,5%**, không phải 0,075%.
- Khi tỷ lệ chuyển đổi tăng từ **7,5% lên 8,0%**, chênh lệch tuyệt đối là **0,5 điểm phần trăm**.
- Mức tăng tương đối của tỷ lệ là `(8,0% - 7,5%) / 7,5% ≈ 6,67%`.

Điểm phần trăm đo **độ chênh của hai tỷ lệ**, còn phần trăm thay đổi đo **mức biến động tương đối so với giá trị ban đầu**. Trong Excel hoặc công cụ BI, nếu dữ liệu đã lưu là `0,075`, chỉ cần định dạng hiển thị thành phần trăm; không nhân thêm 100 rồi lại định dạng `%`.

## 4. Chuẩn hóa tiền tệ: nhận diện mã, hướng và đơn vị tỷ giá

Tiền tệ vừa là đơn vị đo, vừa chịu ảnh hưởng của thời điểm. Nếu một báo cáo bán hàng nhận đơn bằng nhiều đồng tiền, không được cộng trực tiếp `120 USD + 20 EUR` thành `140` rồi gán nhãn VND hay USD.

### 4.1. Lưu mã tiền tệ riêng với số tiền

Nên lưu `amount_original` và `currency_code` ở các cột tách biệt. Mã tiền tệ ba chữ cái như **VND**, **USD**, **EUR** giúp tránh nhập nhằng ký hiệu `$` giữa nhiều loại đô la. Số tiền được lưu bằng kiểu thập phân đủ chính xác, hạn chế dùng kiểu dấu phẩy động nhị phân cho dữ liệu tài chính.

Khi đổi tiền sang đồng tiền báo cáo, dùng công thức:

**Số tiền quy đổi = Số tiền gốc × Tỷ giá biểu thị số đơn vị tiền báo cáo cho 1 đơn vị tiền gốc.**

Ví dụ giả định:

> **1 USD = 25.000 VND** nghĩa là tỷ giá `VND_per_USD = 25000`.

Khi đó **120 USD × 25.000 VND/USD = 3.000.000 VND**.

Nếu tỷ giá được cung cấp theo **hướng ngược lại** (`USD_per_VND`), phải chia hoặc đảo tỷ giá đúng cách. Với ví dụ trên, **1 VND = 0,00004 USD**, và để đổi **3.000.000 VND sang USD**, tính `3.000.000 / 25.000 = 120 USD`.

**Không thể dùng một con số tỷ giá nếu chưa biết rõ cặp đồng tiền, chiều niêm yết và đơn vị của tỷ giá.**

### 4.2. Ví dụ tổng hợp đa tiền tệ

Giả sử hai giao dịch cùng được ghi nhận ngày **20/11/2026** và doanh nghiệp dùng các tỷ giá quản trị giả định:

| Giao dịch | Giá trị gốc | Tỷ giá giả định | Giá trị báo cáo |
|---|---:|---:|---:|
| A | 120 USD | 25.000 VND/USD | 3.000.000 VND |
| B | 20 EUR | 27.000 VND/EUR | 540.000 VND |
| **Tổng** | **Không cộng tiền khác loại** | — | **3.540.000 VND** |

Các tỷ giá trong bài **chỉ là số giả định dùng để luyện tập**, không đại diện cho tỷ giá thực tế hoặc chính sách của tổ chức nào. Việc quy đổi hợp lệ khi các giao dịch dùng **cùng phương pháp tỷ giá được doanh nghiệp phê duyệt** cho cùng mục tiêu báo cáo.

### 4.3. Khi cần tỷ giá chéo

Giả sử có hai tỷ giá tương thích cùng thời điểm:

- `1 EUR = 1,08 USD`.
- `1 USD = 25.000 VND`.

Suy ra: **1 EUR = 1,08 × 25.000 = 27.000 VND**.

Đây là phương pháp **quy đổi qua đồng tiền trung gian**. Khi áp dụng phải bảo đảm hai tỷ giá có cùng loại giá, thời điểm hoặc quy tắc hiệu lực tương thích. Không tùy tiện trộn một tỷ giá mua với một tỷ giá bán, hoặc tỷ giá của hai ngày khác nhau, nếu định nghĩa nghiệp vụ không cho phép.

## 5. Chọn phương pháp quy đổi phù hợp với câu hỏi kinh doanh

Không tồn tại một “tỷ giá đúng” cho mọi loại báo cáo. Định nghĩa KPI cần nêu mục đích và chính sách lựa chọn tỷ giá.

| Phương pháp | Cách lấy tỷ giá | Trường hợp sử dụng minh họa | Điều cần ghi rõ |
|---|---|---|---|
| **Theo ngày giao dịch** | Tỷ giá hiệu lực của từng giao dịch hoặc ngày nghiệp vụ. | Phân tích doanh số đã quy đổi tại thời điểm phát sinh. | Ngày nào là ngày giao dịch, múi giờ, giờ chốt tỷ giá. |
| **Theo ngày thanh toán** | Tỷ giá hiệu lực khi ghi nhận thanh toán. | Theo dõi dòng tiền thực thu theo quy ước quản trị. | Phương thức thanh toán, ngày ghi nhận tiền và khoản phí liên quan. |
| **Theo cuối kỳ** | Tỷ giá tại ngày chốt kỳ theo chính sách được duyệt. | Một số báo cáo quy đổi số dư tại thời điểm cuối kỳ. | Tài khoản/số dư nào áp dụng; không dùng máy móc cho mọi doanh thu. |
| **Theo bình quân kỳ** | Tỷ giá bình quân theo định nghĩa trong kỳ. | Một số báo cáo kết quả tổng hợp theo chính sách. | Cách lấy bình quân, nguồn tỷ giá và kỳ áp dụng. |
| **Theo tỷ giá kế hoạch/cố định** | Một tỷ giá tham chiếu thống nhất cho kỳ phân tích. | So sánh hiệu quả vận hành ít bị ảnh hưởng bởi biến động tỷ giá. | Phiên bản tỷ giá kế hoạch và sự khác biệt so với kết quả thực tế. |

Các cách trên là **lựa chọn quy ước phân tích**. Việc quy đổi phục vụ báo cáo tài chính/kế toán phải tuân theo chuẩn mực và chính sách kế toán áp dụng; không suy ra quy tắc kế toán chỉ từ nhu cầu của dashboard.

### 5.1. Vì sao cùng doanh thu gốc có thể thành hai số báo cáo?

Giả sử một doanh nghiệp có hai giao dịch, mỗi giao dịch **100 USD**:

| Ngày giao dịch | Số tiền | Tỷ giá theo ngày giả định | Doanh thu quy đổi |
|---|---:|---:|---:|
| 01/11/2026 | 100 USD | 25.000 VND/USD | 2.500.000 VND |
| 20/11/2026 | 100 USD | 25.500 VND/USD | 2.550.000 VND |
| **Tổng** | **200 USD** | — | **5.050.000 VND** |

Nếu dùng tỷ giá giả định **25.500 VND/USD** cho toàn bộ 200 USD, kết quả là **5.100.000 VND**. Chênh lệch **50.000 VND** xuất hiện do **phương pháp quy đổi**, không phải vì giao dịch gốc thay đổi.

Vì vậy, biểu đồ thời gian cần nêu rõ: “Doanh thu quy đổi VND theo tỷ giá ngày giao dịch”, “Doanh thu VND theo tỷ giá kế hoạch” hoặc định nghĩa tương đương. Có thể giữ song song các thước đo này khi phục vụ những quyết định khác nhau, nhưng phải đặt tên phân biệt.

### 5.2. Tỷ giá bình quân không nhất thiết là trung bình đơn giản

Nếu muốn suy ra **tỷ giá thực tế bình quân theo giá trị** cho một nhóm giao dịch cùng đồng tiền gốc, có thể dùng:

**Tỷ giá bình quân theo giá trị = Tổng tiền báo cáo đã quy đổi / Tổng tiền gốc.**

Trong ví dụ hai giao dịch 100 USD ở trên, tỷ giá ngầm định = `5.050.000 / 200 = 25.250 VND/USD`.

Đây là phép tính từ hai giao dịch có trọng số bằng nhau nên bằng trung bình đơn giản hai tỷ giá. Nếu giao dịch lần lượt là 100 USD và 900 USD thì phải dùng trọng số theo số tiền: `(100 × 25.000 + 900 × 25.500)/1000 = 25.450 VND/USD`, không phải 25.250. Với khoản âm hoặc dòng hoàn trả, cần xác định cách tính và diễn giải riêng theo chính sách báo cáo; không mặc định một tỷ giá bình quân có ý nghĩa trong mọi trường hợp.

## 6. Thời gian, phiên bản và nguồn tỷ giá

### 6.1. Không có ngày hiệu lực thì chưa đủ dữ liệu

Mỗi tỷ giá quy đổi dùng cho BI nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `from_currency` | Mã tiền nguồn, ví dụ USD. |
| `to_currency` | Mã tiền báo cáo, ví dụ VND. |
| `rate` | Số đơn vị `to_currency` tương ứng với 1 đơn vị `from_currency`. |
| `effective_date` hoặc `valid_from/valid_to` | Ngày hoặc khoảng thời gian áp dụng tỷ giá. |
| `rate_type` | Loại tỷ giá theo ngày, thanh toán, cuối kỳ, kế hoạch… |
| `rate_source` | Nguồn cung cấp tỷ giá hoặc dữ liệu đã được xác nhận. |
| `rate_version` / `loaded_at` | Phiên bản hay thời điểm nạp để có thể kiểm tra thay đổi. |

Phải ghi rõ **múi giờ ngày nghiệp vụ**. Một giao dịch lúc 00:10 ngày 01/12 tại Việt Nam vẫn có thể là ngày 30/11 ở nơi khác. Nếu nhóm theo ngày UTC nhưng tra tỷ giá theo ngày Việt Nam, kết quả dễ lệch ở ranh giới kỳ.

Nếu không có tỷ giá đúng ngày, có thể có các chính sách thay thế như **dùng tỷ giá hợp lệ gần nhất trước ngày giao dịch** hoặc **đợi bổ sung tỷ giá**. Mỗi chính sách phải được xác nhận trước và lưu dấu cách lựa chọn. Không tự nội suy hay lấy tỷ giá tương lai vì “gần hơn” nếu nghiệp vụ chưa cho phép.

### 6.2. Những trường hợp đặc biệt cần chốt quy tắc

1. **Ngày không có tỷ giá:** cuối tuần, ngày nghỉ hoặc nhà cung cấp cập nhật chậm; cần nêu quy tắc fallback và giới hạn số ngày cho phép.
2. **Cặp tiền nguồn = tiền báo cáo:** có thể dùng tỷ giá chuẩn `1 VND/VND` và ghi rõ đó là trường hợp đồng tiền gốc.
3. **Đổi đồng tiền báo cáo:** đổi từ VND sang USD phải dùng cặp tỷ giá và phép tính đã định nghĩa; không thay nhãn trục biểu đồ.
4. **Tỷ giá bị chỉnh sửa sau khi xuất bản báo cáo:** cần chính sách mở lại kỳ, phiên bản tỷ giá và lịch sử điều chỉnh.
5. **Hoàn tiền sau ngày bán:** chọn cách quy đổi khoản hoàn tiền theo ngày hoàn, theo tỷ giá của giao dịch gốc hoặc theo chính sách khác, và duy trì thống nhất trong KPI.
6. **Nhiều mức tỷ giá:** xác định sử dụng tỷ giá mua, bán, tham chiếu hoặc tỷ giá nội bộ; chúng có ý nghĩa khác nhau.

## 7. Thiết kế mô hình dữ liệu hỗ trợ chuẩn hóa

Một mô hình minh họa gồm ba phần:

- **Bảng giao dịch** `fact_sales`: `sale_id`, `business_date_vn`, `net_amount_original`, `currency_code`, `quantity_original`, `quantity_unit`.
- **Bảng đơn vị** `dim_unit_conversion`: `from_unit`, `to_unit`, `factor`, `valid_from`, `valid_to`, và `product_id` khi quy cách sản phẩm quyết định hệ số.
- **Bảng tỷ giá** `fx_rate_vnd`: `rate_date`, `currency_code`, `rate_type`, `vnd_per_unit`, `rate_source`, `version`.

**Độ hạt phải rõ ràng:** một dòng giao dịch, một dòng quy đổi cho một tổ hợp khóa có hiệu lực. Nếu bảng tỷ giá chứa hai dòng cho cùng `rate_date + currency_code + rate_type + version` mà truy vấn không xử lý, phép nối có thể nhân đôi doanh thu.

Luồng xử lý đề xuất:

```mermaid
flowchart LR
    A[Dữ liệu nguồn: số tiền và đơn vị gốc] --> B[Kiểm tra kiểu dữ liệu và mã đơn vị]
    B --> C[Tra hệ số đơn vị và tỷ giá đúng kỳ]
    C --> D[Chuẩn hóa về đơn vị chuẩn]
    D --> E[Đối soát và gắn cờ ngoại lệ]
    E --> F[Kho dữ liệu / semantic layer]
    F --> G[Excel, Power BI, Tableau, Looker]
```

Nên giữ cả **số tiền gốc** và **số tiền báo cáo đã quy đổi**. Không ghi đè số tiền gốc; cách này cho phép truy vết khi tỷ giá thay đổi hoặc khi cần báo cáo lại theo một loại tỷ giá khác.

### 7.1. Ví dụ SQL tính doanh thu VND

Giả sử:

- `fact_sales` có **một dòng trên một giao dịch**, `net_amount_original` đã trừ giảm giá/hoàn tiền theo quy tắc thống nhất và không có NULL.
- `business_date_vn` là ngày nghiệp vụ theo giờ Việt Nam.
- `fx_rate_vnd` có **chính xác tối đa một dòng** cho mỗi tổ hợp `rate_date, currency_code, rate_type` được sử dụng, kể cả dòng VND có `vnd_per_unit = 1`.
- Tỷ giá `vnd_per_unit` có đơn vị **VND trên một đơn vị tiền nguồn**; kiểu dữ liệu thập phân đủ chính xác.

```sql
SELECT
    COUNT(*) AS sales_count,
    COUNT(*) - COUNT(r.vnd_per_unit) AS missing_fx_count,
    CASE
        WHEN COUNT(*) = COUNT(r.vnd_per_unit)
        THEN SUM(s.net_amount_original * r.vnd_per_unit)
        ELSE NULL
    END AS net_revenue_vnd
FROM fact_sales AS s
LEFT JOIN fx_rate_vnd AS r
    ON r.rate_date = s.business_date_vn
   AND r.currency_code = s.currency_code
   AND r.rate_type = 'DAILY_MGMT'
WHERE s.business_date_vn >= DATE '2026-11-01'
  AND s.business_date_vn < DATE '2026-12-01';
```

Điểm cần chú ý:

- **LEFT JOIN** cho phép nhìn thấy giao dịch thiếu tỷ giá thay vì âm thầm loại chúng khỏi tổng.
- `missing_fx_count` cho biết bao nhiêu dòng không tìm được tỷ giá. Khi có thiếu, phép tính tổng trả về **NULL** để tránh xuất bản một tổng thiếu dữ liệu.
- Chỉ được tin kết quả sau khi **kiểm tra tính duy nhất** của bảng tỷ giá và xác thực mã tiền. Khóa không duy nhất sẽ nhân bản giao dịch dù `missing_fx_count = 0`.
- Đối với dữ liệu có giá trị tiền gốc NULL hoặc tỷ giá `0`/âm bất hợp lệ, cần kiểm tra đầu vào riêng. Việc xử lý hoàn tiền âm và giao dịch điều chỉnh phải theo quy ước cụ thể.

Trong dự án thực tế, có thể chuẩn hóa ở bước ETL/ELT, trong mô hình ngữ nghĩa (semantic layer) hoặc khi tạo measure. Dù dùng cách nào, chỉ nên có **một định nghĩa có thẩm quyền** cho cùng loại tỷ giá và KPI.

### 7.2. Trong Excel, Power BI, Tableau và Looker

**Excel.** Nếu B2 là `net_amount_original` và C2 là `vnd_per_unit` đúng ngày, ô D2:

```excel
=IF(OR(B2="",C2=""),"",B2*C2)
```

Sau đó kiểm tra mọi dòng đã được tra tỷ giá trước khi tổng hợp; `SUM` bỏ qua ô trống nên có thể tạo ra tổng thiếu dữ liệu nếu không phát hiện ngoại lệ.

**Power BI.** Khi mô hình đã gắn quan hệ đúng độ hạt giữa giao dịch và bảng tỷ giá, có thể xây dựng measure từ **giá trị chuẩn hóa** hoặc dùng phép tính theo từng dòng (`SUMX`) có kiểm tra tình trạng thiếu tỷ giá. Không chỉ dùng `SUM(NetAmountOriginal)` nếu các dòng còn mang nhiều đồng tiền.

**Tableau / Looker.** Xác định trường tiền chuẩn hóa, đơn vị, loại tỷ giá và điều kiện join tại tầng dữ liệu hoặc semantic layer. Ghi đầy đủ tên measure, ví dụ **Net Revenue (VND, Daily Management Rate)**, để người xem hiểu nguyên tắc quy đổi trước khi so sánh các báo cáo.

## 8. Độ chính xác, làm tròn và cách hiển thị

**Chuẩn hóa giá trị không đồng nghĩa với làm tròn giá trị.** Nên phân biệt:

1. **Độ chính xác lưu trữ:** dùng kiểu decimal/numeric phù hợp cho giá trị tiền và tỷ giá; độ chính xác phải đủ cho loại tiền, nghiệp vụ và phép nhân.
2. **Độ chính xác tính toán:** dùng đầy đủ chữ số theo chính sách; tránh làm tròn mỗi bước trung gian nếu không có lý do nghiệp vụ.
3. **Độ chính xác trình bày:** có thể hiển thị `3.540.000 VND` thành `3,54 triệu VND` để dễ đọc.
4. **Quy tắc làm tròn:** ghi rõ vị trí và chế độ làm tròn (ví dụ half-up hoặc half-even) khi yêu cầu đối soát giữa công cụ. Làm tròn ở từng dòng có thể khác làm tròn tổng.

Ví dụ ba giá trị chuẩn hóa là **1,4 VND**, **1,4 VND**, **1,4 VND**. Nếu làm tròn từng dòng đến VND theo quy tắc gần nhất, tổng hiển thị các dòng là **3 VND**; nếu cộng giá trị chưa làm tròn trước, `1,4 × 3 = 4,2 VND`, tổng làm tròn thành **4 VND**. Cần chọn cách xử lý theo yêu cầu báo cáo, lưu dấu quy tắc và tránh giải thích hai kết quả như lỗi nhập liệu.

Không tự mặc định tất cả đồng tiền đều có hai chữ số thập phân. Cần tra quy tắc độ chia nhỏ của từng đồng tiền và quy định kế toán, hóa đơn liên quan. Khi dashboard trình bày tiền ở đơn vị triệu hoặc tỷ, ghi nhãn rõ `Triệu VND`, `Tỷ VND`; khi trình bày tỷ lệ, ghi rõ `%` hoặc `điểm phần trăm`.

## 9. Các kiểm tra chất lượng trước khi xuất bản báo cáo

| Kiểm tra | Điều kiện cần đạt | Hậu quả nếu bỏ qua |
|---|---|---|
| Mã đơn vị hợp lệ | Mọi dòng có đơn vị được nhận diện và cùng hệ đại lượng. | Cộng nhầm kg với g hoặc lít với kg. |
| Hệ số đúng phạm vi | Hệ số áp dụng cho đúng sản phẩm/đối tượng và thời điểm. | Quy đổi sai hộp sang chiếc khi đổi quy cách đóng gói. |
| Mã tiền hợp lệ | Cặp tiền nguồn – tiền báo cáo và chiều tỷ giá rõ ràng. | Nhân tỷ giá theo chiều ngược. |
| Tỷ giá bao phủ | Mọi giao dịch phải tìm được đúng tỷ giá theo chính sách. | Tổng quy đổi bị thiếu do join không ra dòng. |
| Tỷ giá duy nhất | Mỗi khóa tra cứu chỉ khớp một dòng tỷ giá. | Doanh thu nhân đôi sau join. |
| Độ chính xác | Kiểu dữ liệu và bước làm tròn nhất quán. | Chênh lệch nhỏ tích lũy thành sai số lớn. |
| Tính nhất quán kỳ | Ngày nghiệp vụ và ngày tỷ giá dùng cùng múi giờ/quy ước. | Sai kỳ hoặc lệch tỷ giá ở ranh giới ngày. |
| Đối soát | Truy ngược được từ giá trị chuẩn sang dữ liệu nguồn. | Khó giải thích chênh lệch giữa hệ thống vận hành và dashboard. |

Khi phát hiện thiếu mã đơn vị, không tìm thấy tỷ giá hoặc hệ số ngoài phạm vi hiệu lực, nên **gắn cờ ngoại lệ và chặn KPI tổng liên quan** cho đến khi xử lý. Việc mặc định đổi tiền theo tỷ giá 1 hay quy đổi đơn vị theo hệ số 1 chỉ vì không tra được dữ liệu có thể làm báo cáo sai nghiêm trọng.

### Những sai lầm thường gặp

- Chỉ thay nhãn `g` thành `kg` nhưng không chia 1.000.
- Lưu “doanh thu” thành số gộp từ nhiều tiền tệ mà không có cột `currency_code`.
- Dùng tỷ giá cuối tháng để tính lại lịch sử giao dịch mà không ghi rằng phương pháp đã thay đổi.
- Dùng một bảng tỷ giá với nhiều phiên bản nhưng join thiếu trường `rate_type` hoặc `version`.
- Làm tròn từng bản ghi rồi tổng hợp và mong kết quả khớp với tổng chưa làm tròn.
- Hiển thị 0% khi thực tế **không đủ dữ liệu** để tính tỷ lệ.

## 10. Bài thực hành có đáp án

Một doanh nghiệp bán lẻ thống nhất:

- Khối lượng chuẩn: **kg**.
- Đồng tiền báo cáo: **VND**.
- Doanh thu quy đổi theo **tỷ giá quản trị của ngày giao dịch**.
- Đơn giá chuẩn: **VND/kg**.
- Dữ liệu giả định trong cùng ngày **20/11/2026**, chưa xét thuế hoặc phí.

| Giao dịch | Khối lượng gốc | Doanh thu gốc | Tỷ giá giả định |
|---|---:|---:|---:|
| A | 750 g | 120 USD | 25.000 VND/USD |
| B | 1,2 kg | 20 EUR | 27.000 VND/EUR |

**Yêu cầu:**

1. Quy đổi khối lượng từng giao dịch và khối lượng tổng sang kg.
2. Quy đổi doanh thu từng giao dịch sang VND; tính tổng doanh thu chuẩn.
3. Tính **doanh thu trung bình trên kg** cho cả hai giao dịch, ghi đúng đơn vị.
4. Giải thích điều gì xảy ra nếu thiếu tỷ giá EUR/VND hoặc nếu bảng tỷ giá khớp hai dòng cho giao dịch B.
5. Cho biết có nên tính tỷ giá bình quân giữa `25.000 VND/USD` và `27.000 VND/EUR` hay không.

### Đáp án tự đối chiếu

| Kết quả | Giao dịch A | Giao dịch B | Cộng gộp |
|---|---:|---:|---:|
| Khối lượng chuẩn | 0,75 kg | 1,20 kg | **1,95 kg** |
| Doanh thu chuẩn | 3.000.000 VND | 540.000 VND | **3.540.000 VND** |

**Doanh thu trên kg toàn bộ = 3.540.000 VND / 1,95 kg ≈ 1.815.384,62 VND/kg.**

Nếu thiếu tỷ giá EUR/VND, tổng doanh thu quy đổi **chưa xác định đầy đủ**, dù đã quy đổi được giao dịch A. Nếu bảng tỷ giá khớp hai dòng cho B, phép nối có thể **đếm doanh thu B hai lần**, khiến tổng bị thổi phồng. Không lấy bình quân `25.000` và `27.000` vì hai con số có **đơn vị khác nhau**: VND/USD và VND/EUR. Muốn so sánh hoặc tổng hợp phải đưa về cùng cặp tiền và tuân theo định nghĩa tỷ giá cần phân tích.

## 11. Mẫu quy ước để sử dụng trong dự án BI

Một “hợp đồng dữ liệu” ngắn giúp đội ngũ lập mô hình và báo cáo triển khai thống nhất:

| Nội dung cần chốt | Quy ước minh họa |
|---|---|
| Đại lượng | Khối lượng hàng hóa bán được. |
| Đơn vị nguồn | `g`, `kg` hoặc `t` (tấn hệ mét). |
| Đơn vị chuẩn | `kg`. |
| Công thức quy đổi | `g / 1000`; `kg × 1`; `t × 1000`. |
| Đồng tiền báo cáo | `VND`. |
| Hướng tỷ giá | `VND_per_original_currency`. |
| Loại tỷ giá | `DAILY_MGMT` (theo ngày giao dịch). |
| Ngày nghiệp vụ | Ngày giao dịch theo `Asia/Ho_Chi_Minh`. |
| Xử lý thiếu hệ số/tỷ giá | Gắn cờ, đối soát; không âm thầm đưa vào tổng thiếu. |
| Độ chính xác và làm tròn | Lưu decimal đầy đủ; làm tròn ở lớp hiển thị theo quy tắc đã phê duyệt. |
| Chủ sở hữu quy ước | Nhóm dữ liệu phối hợp với chủ sở hữu chỉ số và bộ phận tài chính. |
| Kiểm soát thay đổi | Ghi phiên bản, ngày áp dụng và tác động tới các kỳ đã báo cáo. |

Khi đơn vị đo, tiền tệ và phương pháp quy đổi đã được mô tả như trên, cùng một dữ liệu sẽ được tính **nhất quán** trong Excel, Power BI, Tableau hoặc Looker. Người xem có thể phân biệt biến động kinh doanh thật với biến động do thay đổi tỷ giá, quy cách đo hoặc cách trình bày—điều kiện cần để dashboard hỗ trợ quyết định đáng tin cậy.
