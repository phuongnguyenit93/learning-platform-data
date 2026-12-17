# Hiển thị ngoại lệ và hỗ trợ tìm nguyên nhân biến động

Trong **Business Intelligence (BI)**, bảng điều khiển (*dashboard*) không chỉ báo cáo “đã bán bao nhiêu” mà còn phải giúp người ra quyết định trả lời ba câu hỏi: **Điều gì đang khác thường? Khác thường ở đâu và lớn đến mức nào? Cần kiểm tra thông tin gì trước khi hành động?** Nếu dashboard chỉ hiển thị vài thẻ KPI tổng, một vấn đề nghiêm trọng ở một cửa hàng hoặc kênh bán có thể bị mức tăng ở nhóm khác che lấp. Ngược lại, nếu cứ thấy số giảm là gắn nhãn “bất thường”, hệ thống có thể tạo quá nhiều cảnh báo sai và khiến người dùng mất tin tưởng.

Bài học thuộc chương **Bảng điều khiển** của module `BUSINESS_INTELLIGENCE`. Nội dung kết hợp chuẩn hóa chỉ số, mô hình dữ liệu, kiểm tra số liệu và cách thiết kế luồng phân tích trên **Excel, Power BI, Tableau hoặc Looker** để dashboard vừa *phát hiện ngoại lệ* vừa *hỗ trợ tìm hiểu nguyên nhân* mà không khẳng định quan hệ nhân quả khi chưa có bằng chứng.

Sau bài học, bạn có thể:

- Phân biệt **ngoại lệ kinh doanh**, **biến động thông thường** và **ngoại lệ do chất lượng dữ liệu**.
- Định nghĩa đường cơ sở, kỳ so sánh, ngưỡng cảnh báo và mức độ ưu tiên có thể giải thích được.
- Tổ chức dashboard theo luồng **phát hiện → định vị → phân rã → kiểm chứng → hành động**.
- Dùng chênh lệch tuyệt đối, chênh lệch tương đối và phân rã các yếu tố để không bỏ sót biến động bị bù trừ.
- Triển khai phép tính bằng SQL, measure BI và kiểm thử dữ liệu, trạng thái bộ lọc, quyền truy cập và chất lượng cảnh báo.

## 1. Ngoại lệ là gì và vì sao KPI tổng có thể che giấu vấn đề?

Trong ngữ cảnh dashboard, **ngoại lệ (exception)** là tình huống thỏa một tiêu chí đã được định nghĩa là đáng chú ý hoặc cần xử lý. **Bất thường (anomaly)** thường là giá trị hoặc mẫu biến động khác rõ với hành vi kỳ vọng theo một phương pháp thống kê hay mô hình; không phải mọi anomaly đều là sự cố kinh doanh.

| Tình huống | Ví dụ | Cách diễn giải hợp lý |
|---|---|---|
| **Ngoại lệ so mục tiêu** | Doanh số thấp hơn mục tiêu 12%. | Không đạt kế hoạch; cần kiểm tra mức ảnh hưởng và tính hợp lệ của mục tiêu. |
| **Ngoại lệ so kỳ trước** | Doanh số kênh web giảm 42,31% trong hai tuần tương đương. | Biến động mạnh cần điều tra; chưa chứng minh nguyên nhân. |
| **Ngoại lệ về quy trình** | Đơn hàng chờ xử lý quá SLA đã cam kết. | Vi phạm ngưỡng vận hành có định nghĩa. |
| **Ngoại lệ chất lượng dữ liệu** | Dữ liệu một cửa hàng chưa tải đủ, khóa giao dịch bị trùng. | Chưa đủ tin cậy để kết luận KPI kinh doanh; cần xử lý nguồn. |
| **Giá trị khác thường nhưng hợp lý** | Doanh số tăng mạnh do đợt khuyến mãi đã lên lịch. | Có thể là biến động dự kiến; vẫn cần ghi sự kiện giải thích. |
| **Biến động nhỏ trong dao động bình thường** | Doanh số ngày dao động vài phần trăm theo thứ trong tuần. | Không nên tự sinh cảnh báo nghiêm trọng. |

Điều quan trọng: **tín hiệu cần chú ý không đồng nghĩa với bằng chứng nguyên nhân**. Một nhóm doanh số giảm có thể liên quan đến lượng đơn, giá trị mỗi đơn, cơ cấu sản phẩm, hoàn trả, nguồn dữ liệu hoặc mùa vụ. Dashboard trước hết giúp phát hiện *nơi cần đặt câu hỏi*, sau đó cung cấp đường dẫn để kiểm chứng.

### 1.1. Ba câu hỏi không được trộn lẫn

1. **Cái gì thay đổi?** Chỉ số hiện tại so với mốc nào, chênh bao nhiêu, tại thời điểm nào?
2. **Phần nào đóng góp vào thay đổi?** Cửa hàng, kênh, nhóm sản phẩm hay thành phần công thức nào tạo chênh lệch số học?
3. **Vì sao thay đổi?** Giả thuyết nguyên nhân nào được xác nhận bằng dữ liệu, đối chứng, thử nghiệm hoặc bằng chứng vận hành?

Hai câu đầu thường giải được bằng **phân rã dữ liệu mô tả**. Câu thứ ba có thể đòi hỏi dữ liệu bổ sung và phương pháp phân tích khác; không nên viết tiêu đề “do chiến dịch X gây giảm doanh thu” chỉ vì hai đường biểu đồ biến động cùng lúc.

## 2. Xác định đường cơ sở và điều kiện so sánh

Trước khi đánh dấu ngoại lệ, cần thống nhất **giá trị kỳ vọng/baseline**. Cùng một số 150 triệu đồng có thể tốt hoặc xấu tùy ngữ cảnh.

| Baseline | Câu hỏi trả lời | Điều kiện để dùng đúng |
|---|---|---|
| **Mục tiêu/kế hoạch** | Có đạt ngưỡng quản trị đã phê duyệt? | Kế hoạch cùng KPI, cùng kỳ, cùng phạm vi cửa hàng/kênh, phiên bản hợp lệ. |
| **Kỳ trước tương đương** | Hoạt động thay đổi thế nào so với chu kỳ gần nhất? | Cùng số ngày, thứ trong tuần, độ đầy đủ dữ liệu và các bộ lọc thích hợp. |
| **Cùng kỳ năm trước** | Có thay đổi so mùa vụ tương đương? | Kiểm soát lịch nghỉ lễ, số ngày, thay đổi phạm vi và chính sách kế toán. |
| **Trung bình/đường cơ sở lịch sử** | Có vượt khỏi dao động thường thấy? | Đủ quan sát, lịch sử không bị đổi định nghĩa, xét mùa vụ và ngoại lệ quá khứ. |
| **SLA/giới hạn rủi ro** | Có vi phạm ngưỡng bắt buộc? | Ngưỡng, cách đo, thời điểm hiệu lực và cách xử lý trường hợp biên rõ ràng. |

Ví dụ, để so hai tuần bán hàng, nên lấy **hai khoảng 7 ngày đầy đủ** cùng lịch thứ Hai–Chủ nhật thay vì so 5 ngày của tuần đang chạy với 7 ngày tuần trước. Nếu tuần hiện tại chưa chốt, dùng **week-to-date so với số ngày tương ứng**, kèm `as_of` và trạng thái cập nhật.

### 2.1. Bộ quy tắc ngoại lệ phải có hợp đồng

Mỗi quy tắc nên công bố các trường sau:

- **Tên và hướng KPI:** doanh số giảm là bất lợi; tỷ lệ lỗi tăng là bất lợi; độ trễ có thể có giới hạn tuyệt đối.
- **Grain kiểm tra:** toàn công ty, cửa hàng, cửa hàng × kênh, ngày hay từng giao dịch.
- **Baseline và khoảng thời gian:** kế hoạch, kỳ trước, trung bình lịch sử; kỳ đã chốt hay đang chạy.
- **Ngưỡng tuyệt đối và tương đối:** tỷ lệ lớn nhưng chỉ lệch vài đồng chưa chắc cần báo động; chênh tuyệt đối lớn trên nền khổng lồ có thể không bất thường.
- **Điều kiện dữ liệu:** tối thiểu bao nhiêu giao dịch, độ phủ và tình trạng nạp nguồn nào mới được phép đánh giá.
- **Cấp độ và xử lý:** ai nhận, thời hạn kiểm tra, cách xác nhận/đóng cảnh báo, cơ chế chống lặp.
- **Phiên bản và người phê duyệt:** khi ngưỡng đổi, báo cáo lịch sử được diễn giải theo quy tắc nào.

**Không có ngưỡng chung cho mọi doanh nghiệp.** Ví dụ `−15%` có thể là mức bình thường của một chiến dịch nhiều biến động nhưng rất nghiêm trọng với một KPI tuân thủ. Ngưỡng cần dựa trên rủi ro, chi phí hành động, lịch sử và mức báo động sai chấp nhận được.

## 3. Ví dụ xuyên suốt: tổng doanh số gần như không đổi nhưng một nhóm giảm mạnh

Toàn bộ dữ liệu sau là **giả định phục vụ học tập**. Một doanh nghiệp bán lẻ có ba cửa hàng **A, B, C**, mỗi cửa hàng có hai kênh **web** và **store**. Doanh số là tổng doanh số bán **sau chiết khấu** từ những giao dịch hợp lệ; không bao gồm hoàn trả, thuế và phí giao hàng trong ví dụ. Đơn vị là **triệu VND**.

Hai kỳ đã đóng và được xác nhận đầy đủ:

- **Tuần trước:** từ 06/07/2026 đến hết 12/07/2026 (thứ Hai–Chủ nhật).
- **Tuần hiện tại:** từ 13/07/2026 đến hết 19/07/2026 (thứ Hai–Chủ nhật).
- **Mốc cập nhật:** `20/07/2026 08:00`, múi giờ `Asia/Ho_Chi_Minh`. Hai kỳ có cùng định nghĩa KPI, bộ cửa hàng và kênh; mỗi dòng tổng hợp là duy nhất theo `(tuần, cửa hàng, kênh)`.

### 3.1. Dữ liệu đối chiếu cơ sở

| Cửa hàng | Kênh | Tuần trước | Tuần hiện tại | Chênh lệch | Biến động so tuần trước |
|---|---|---:|---:|---:|---:|
| A | web | 240 | 300 | +60 | +25,00% |
| A | store | 460 | 480 | +20 | +4,35% |
| B | web | 260 | **150** | **−110** | **−42,31%** |
| B | store | 340 | 330 | −10 | −2,94% |
| C | web | 220 | 270 | +50 | +22,73% |
| C | store | 480 | 440 | −40 | −8,33% |
| **Tổng** | | **2.000** | **1.970** | **−30** | **−1,50%** |

Hai kết luận đồng thời đúng:

1. **Toàn doanh nghiệp giảm nhẹ 1,50%**, tương đương **30 triệu VND**.
2. **B/web giảm mạnh 42,31%**, tương đương **110 triệu VND**. Mức tăng của các nhóm khác đã bù phần lớn mức giảm này.

Nếu dashboard chỉ có thẻ “Doanh số toàn công ty: −1,5%”, quản lý có thể bỏ qua B/web. Đây là lý do dashboard cần **phân rã đóng góp**, không chỉ báo số tổng.

### 3.2. Đối soát theo hai chiều

| Cửa hàng | Tuần trước | Tuần hiện tại | Chênh | Biến động |
|---|---:|---:|---:|---:|
| A | 700 | 780 | **+80** | +11,43% |
| B | 600 | 480 | **−120** | **−20,00%** |
| C | 700 | 710 | **+10** | +1,43% |
| **Tổng** | **2.000** | **1.970** | **−30** | **−1,50%** |

Theo kênh: **web** = `720 → 720`, chênh **0**; **store** = `1.280 → 1.250`, chênh **−30**. Tuy nhiên, web **không hề ổn định ở mọi nơi**: `A/web +60`, `B/web −110`, `C/web +50`, tổng bằng 0. Một đồ thị chỉ theo **kênh** cũng che mất ngoại lệ B/web. Vì vậy, cần hỗ trợ đi từ **công ty → cửa hàng → kênh trong cửa hàng** hoặc ma trận hai chiều.

### 3.3. Quy tắc cảnh báo giả định

Để thực hành, chủ sở hữu KPI đặt quy tắc cho **mỗi tổ hợp cửa hàng × kênh** của hai tuần đã chốt:

> Đánh dấu **giảm mạnh cần kiểm tra** khi **doanh số giảm ít nhất 15% so tuần trước** *và* **mức giảm tuyệt đối từ 50 triệu VND trở lên**.

Với số liệu này, **B/web** bị đánh dấu (`−42,31%`, `−110`). `C/store` giảm `−40`, không đạt điều kiện chênh tuyệt đối; `B/store` chỉ giảm `−10`. Có thể định nghĩa thêm tín hiệu **tăng mạnh đáng chú ý** khi tăng ít nhất **20%** và **tăng từ 50 triệu VND**: `A/web +60` và `C/web +50` thỏa điều kiện. Các tín hiệu tăng này không phải lỗi, nhưng giúp giải thích vì sao biến động tổng gần bằng 0.

Tại cấp cửa hàng, B cũng giảm **−120 (−20%)**; đây là **tổng hợp có chứa B/web** chứ không phải một tổn thất độc lập để cộng thêm vào −110. Dashboard có thể hiển thị cảnh báo ở nhiều cấp, nhưng danh sách “nguyên nhân đóng góp” phải tránh **đếm trùng giữa cấp cha và cấp con**.

## 4. Thiết kế cấu trúc dashboard: từ ngoại lệ đến bằng chứng

Một dashboard hỗ trợ điều tra nên cho người dùng câu trả lời nhanh, sau đó chỉ ra **đường hành động**:

```mermaid
flowchart TD
    A[Tổng quan: giảm 30 triệu, -1,50%] --> B[Danh sách ngoại lệ đã qua kiểm tra dữ liệu]
    B --> C[Định vị: cửa hàng B giảm 120 triệu]
    C --> D[Phân rã: B/web giảm 110 triệu]
    D --> E[Phân rã số học: số đơn và giá trị mỗi đơn]
    E --> F[Đối chiếu nguồn: giao dịch, sản phẩm, traffic, vận hành]
    F --> G[Giả thuyết có bằng chứng và mức tin cậy]
    G --> H[Hành động, người phụ trách, thời hạn, theo dõi]
```

### 4.1. Tầng 1 — Hiện trạng, phạm vi và độ tin cậy

Khu vực đầu trang cần trả lời được ngay:

- **KPI nào:** doanh số sau chiết khấu; đơn vị **triệu VND**.
- **So với mốc nào:** tuần 13–19/07/2026 so với 06–12/07/2026.
- **Kết quả tổng:** `1.970` so `2.000`, chênh `−30` (`−1,50%`).
- **Ngoại lệ cần chú ý:** một tổ hợp **B/web −110 (−42,31%)** theo quy tắc đã phê duyệt.
- **Độ tin cậy:** hai tuần đều đã chốt; dữ liệu nguồn đã được kiểm tra đủ, `as_of 20/07/2026 08:00 +07`.

Nếu nguồn chưa hoàn tất, thay thẻ kết luận bằng nhãn **“Chưa đủ dữ liệu để đánh giá”** và chỉ hiển thị cảnh báo chất lượng dữ liệu. Không dán nhãn “đang giảm mạnh” lên một nhóm chỉ vì dữ liệu của nó đến trễ.

### 4.2. Tầng 2 — Danh sách ngoại lệ có thứ tự ưu tiên

Hiển thị một **bảng/khối ngoại lệ** thay vì bắt người dùng tự tìm màu đỏ trên mọi biểu đồ:

| Nhóm | Hướng | Chênh tuyệt đối | Chênh tương đối | Quy tắc | Tình trạng xử lý |
|---|---|---:|---:|---|---|
| **B/web** | Giảm | **−110 triệu** | **−42,31%** | Giảm ≥15% và ≥50 triệu | Cần kiểm tra |
| A/web | Tăng | +60 triệu | +25,00% | Tăng ≥20% và ≥50 triệu | Đáng chú ý |
| C/web | Tăng | +50 triệu | +22,73% | Tăng ≥20% và ≥50 triệu | Đáng chú ý |

Nên hỗ trợ **sắp theo tác động tuyệt đối**, hướng bất lợi hay mức ưu tiên đã được phê duyệt. Không dùng màu đơn thuần để thể hiện trạng thái; kèm chữ **Giảm mạnh**, **Tăng mạnh**, **Chưa xác nhận dữ liệu** và nhãn số. Một nhóm có chênh tương đối lớn nhưng nền rất nhỏ có thể cần được xếp khác với nhóm làm hụt hàng trăm triệu.

### 4.3. Tầng 3 — Phân rã theo cấp và đóng góp biến động

Một biểu đồ thanh phân kỳ từ mốc **0 triệu VND** theo cửa hàng cho thấy `B −120`, `A +80`, `C +10`. Khi chọn B, biểu đồ tiếp theo theo kênh cho thấy `web −110` và `store −10`. Một **ma trận cửa hàng × kênh** với số chênh lệch cho phép nhìn ngay các bù trừ `+60 −110 +50 = 0` trong kênh web.

Có thể dùng **waterfall** để giải thích cách tổng từ 2.000 thành 1.970 bằng sáu đóng góp **không chồng lấn**. Điều kiện quan trọng: sáu dòng cửa hàng × kênh bao phủ đầy đủ, loại trừ nhau và dùng cùng một định nghĩa KPI. Không ghép đồng thời “B −120” và “B/web −110” thành hai thanh đóng góp, vì đó là **hai cấp của cùng dữ liệu**.

### 4.4. Tầng 4 — Chi tiết, giả thuyết và hành động

Chọn B/web nên mở trang **đã giữ đúng bộ lọc** `cửa hàng=B`, `kênh=web`, `kỳ=13–19/07` và kỳ so sánh. Trang đó có thể hiển thị:

- Xu hướng từng ngày và so **cùng thứ trong tuần trước**, nếu nguồn có dữ liệu ngày đã chốt.
- Số đơn, giá trị trung bình/đơn, nhóm sản phẩm, tỷ lệ hủy/hoàn và dữ liệu truy cập web nếu đã định nghĩa cùng phạm vi.
- Thống kê chất lượng dữ liệu, trạng thái nạp và tỷ lệ bản ghi chưa khớp.
- Bảng giao dịch đủ quyền để đối soát, danh sách giả thuyết, người được giao xác minh và kết quả kiểm tra.

**Không tự tạo dữ liệu chi tiết từ bảng tổng theo tuần.** Nếu chỉ có sáu dòng trong mục 3, chưa thể biết ngày nào giảm hoặc sản phẩm nào gây ra chênh lệch. Dashboard phải ghi rõ thông tin còn thiếu và dẫn đến nguồn cần bổ sung.

## 5. Phân biệt phân rã số học với xác định nguyên nhân

Trong ví dụ, giả định đã đối soát thêm số **đơn bán hợp lệ** của **B/web** từ fact giao dịch. Giá trị tiền vẫn tính bằng **triệu VND**:

| Chỉ số B/web | Tuần trước | Tuần hiện tại | Biến động |
|---|---:|---:|---:|
| Doanh số | **260** | **150** | −110 (−42,31%) |
| Số đơn | **20** | **15** | −5 (−25,00%) |
| Giá trị bình quân/đơn (AOV) | **13** | **10** | −3 (−23,08%) |

Nếu doanh số được định nghĩa bằng `doanh số = số đơn × giá trị bình quân/đơn`, có thể viết một **phân rã chính xác** (theo thứ tự cố định: thay đổi số đơn trước, rồi thay đổi AOV):

\[
\Delta R = (N_1-N_0)\times P_0 + N_1\times(P_1-P_0)
\]

Trong đó `N` là số đơn, `P` là doanh số bình quân trên đơn, chỉ số `0` là kỳ trước và `1` là kỳ hiện tại.

\[
(15-20)\times13 + 15\times(10-13)
= -65-45=\boxed{-110\ \text{triệu VND}}.
\]

Vậy, **theo quy tắc phân rã đã chọn**, thay đổi số đơn đóng góp **−65 triệu**, thay đổi AOV đóng góp **−45 triệu**. Đây là **đẳng thức số học**, không chứng minh “mất đơn là nguyên nhân độc lập gây −65” hoặc “chính sách giá gây −45”. Hơn nữa, nếu chọn thứ tự phân rã khác, số đóng góp cho từng thành phần có thể đổi dù tổng vẫn là −110; cần công bố phương pháp cố định.

### 5.1. Làm thế nào để kiểm chứng giả thuyết?

Giả sử có dữ liệu lượt truy cập web (*sessions*) đúng phạm vi B/web và hai tuần, đã kiểm tra cách gán đơn cho sessions:

| Chỉ số phụ | Tuần trước | Tuần hiện tại | Nhận xét |
|---|---:|---:|---|
| Sessions | 400 | 375 | Giảm 25 (−6,25%). |
| Đơn hợp lệ | 20 | 15 | Giảm 5 (−25,00%). |
| Số đơn / sessions | 5,00% | 4,00% | Giảm **1 điểm phần trăm**, nếu định nghĩa hai tập dữ liệu cho phép tính tỷ lệ này. |

Điều này **gợi ý** cần kiểm tra cả lưu lượng và tỷ lệ tạo đơn, nhưng **không chứng minh** kênh web gặp lỗi hoặc quảng cáo kém. Sessions có thể bị đo khác, đơn có thể không được quy thuộc một-một theo sessions, cơ cấu người dùng có thể thay đổi và giá trị đơn có thể bị ảnh hưởng bởi nhóm sản phẩm hoặc khuyến mãi.

Một đường kiểm chứng có thể như sau:

1. **Loại trừ lỗi dữ liệu trước:** đối chiếu đơn trong hệ thống nguồn với fact BI, thời gian chốt, ghi nhận hoàn/huỷ, số đơn trùng, mapping kênh.
2. **Định vị về thời gian:** phân rã doanh số theo từng ngày **khi đã có dữ liệu ngày**, so cùng thứ trong tuần trước, xem có điểm gãy không.
3. **Kiểm tra luồng web:** sessions, tỷ lệ chuyển đổi được định nghĩa chuẩn, lỗi thanh toán, thay đổi gắn thẻ phân tích, sự cố triển khai.
4. **Kiểm tra cơ cấu bán:** giá trị đơn, giá/mix sản phẩm, thiếu hàng, khuyến mãi, chính sách vận chuyển.
5. **Thu thập bằng chứng ngoài dashboard:** nhật ký hệ thống, lịch chiến dịch, phỏng vấn vận hành, thử nghiệm hoặc phân tích có nhóm đối chứng nếu muốn kết luận nhân quả.

**Nhận định có thể công bố:** “B/web giảm 110 triệu; số đơn giảm từ 20 còn 15 và AOV giảm từ 13 còn 10. Cần kiểm chứng dữ liệu nguồn, chuyển đổi và cơ cấu sản phẩm.” **Nhận định chưa được phép:** “Lỗi website gây giảm 110 triệu” nếu chưa có kiểm tra chứng minh.

## 6. Định nghĩa mức độ ưu tiên thay vì tô đỏ mọi biến động

Một bảng ngoại lệ hữu ích có thể kết hợp **mức tác động**, **tỷ lệ thay đổi**, **độ tin cậy dữ liệu**, **độ kéo dài** và **rủi ro kinh doanh**:

| Yếu tố | Câu hỏi | Ví dụ cách sử dụng |
|---|---|---|
| Tác động tiền/số đơn | Nếu không xử lý, ảnh hưởng tuyệt đối ra sao? | B/web giảm 110 triệu có thể ưu tiên hơn nhóm giảm 2 triệu dù cùng tỷ lệ. |
| Mức lệch tương đối | Có lớn so với quy mô của chính nhóm đó? | B/web giảm 42,31%. |
| Độ tin cậy | Nguồn đã chốt? Mẫu số đủ lớn? Có lỗi liên kết không? | Chặn nhãn “ngoại lệ kinh doanh” nếu dữ liệu chưa đầy đủ. |
| Độ kéo dài | Biến động một kỳ hay nhiều kỳ liên tiếp? | Tăng ưu tiên khi cùng vấn đề lặp nhiều ngày/tuần. |
| Tính hành động | Có người chịu trách nhiệm và hướng kiểm tra cụ thể? | Gắn chủ sở hữu kênh web, thời hạn kiểm tra. |
| Mức độ rủi ro | Liên quan SLA, khách hàng trọng yếu, tuân thủ? | Một số lỗi ít giao dịch vẫn cần xử lý ngay nếu ảnh hưởng pháp lý. |

Ví dụ, bảng có thể hiển thị **Mới**, **Đang điều tra**, **Đã xác nhận nguyên nhân**, **Đã xử lý**, **Đang theo dõi**. Đây là **trạng thái quy trình xử lý**, không phải trạng thái số liệu. Một ngoại lệ có thể đã xử lý hành động nhưng dashboard vẫn hiển thị lịch sử biến động để người dùng kiểm chứng kết quả.

### 6.1. Chống cảnh báo quá nhiều và cảnh báo trùng

- **Ưu tiên theo cấp dữ liệu:** cảnh báo B ở cấp cửa hàng và B/web ở cấp chi tiết có thể là cùng vấn đề; dùng nhóm liên quan/quan hệ cha–con, không cộng tác động.
- **Ngưỡng duy trì/cooldown:** với KPI dao động quanh ngưỡng, có thể yêu cầu vượt ngưỡng trong nhiều kỳ hoặc dùng ngưỡng đóng cảnh báo khác ngưỡng mở. Phải tài liệu hóa để không che sự cố ngắn nhưng nghiêm trọng.
- **Phân biệt mùa vụ/sự kiện đã biết:** ngày lễ, ra mắt sản phẩm, đóng cửa kế hoạch có thể tạo biến động kỳ vọng; lưu sự kiện trên timeline thay vì tự động gỡ mọi cảnh báo.
- **Phân quyền nhận cảnh báo:** người phụ trách B/web nhận vấn đề chi tiết; quản lý vùng có thể nhận tổng hợp. Không gửi dữ liệu doanh số ngoài quyền qua thông báo hoặc email.
- **Ghi nhận phản hồi:** người dùng đánh dấu cảnh báo có ích/sai, lý do và kết quả xử lý để điều chỉnh ngưỡng theo thực tế.

## 7. Chọn biểu đồ và luồng tương tác để người xem không hiểu sai

| Câu hỏi | Cách hiển thị nên ưu tiên | Lưu ý |
|---|---|---|
| Hiện tại khác baseline bao nhiêu? | KPI có giá trị hiện tại, kỳ trước, chênh tuyệt đối và %. | Nhãn đầy đủ kỳ, đơn vị, trạng thái dữ liệu. |
| Ngoại lệ nào cần kiểm tra trước? | Bảng ngoại lệ xếp hạng theo tác động/ưu tiên. | Có ngưỡng áp dụng và lý do bị gắn cờ. |
| Nhóm nào làm biến động tổng? | Thanh phân kỳ theo chênh; waterfall theo **nhóm không chồng lấn**. | Không trộn nhóm cha và con trong tổng đóng góp. |
| Xu hướng bắt đầu thay đổi từ khi nào? | Đường ngày/tuần với đường baseline và chú thích sự kiện. | Đủ dữ liệu, cùng thứ/ngày phù hợp và không nối các ngày thiếu như số 0. |
| Chênh lệch nằm ở giao điểm nào? | Ma trận cửa hàng × kênh kèm giá trị và dấu. | Tổng theo hàng/cột phải khớp. |
| Thành phần công thức nào thay đổi? | Bảng N, AOV và phân rã cơ học; biểu đồ có dấu +/- rõ. | Phân rã không đồng nghĩa với chứng minh nguyên nhân. |
| Bản ghi nào tạo nên biến động? | Bảng drill-through có lọc và đối soát. | Tôn trọng RLS và quyền xuất dữ liệu. |

### 7.1. Wireframe đề xuất

```text
┌───────────────────────────────────────────────────────────────────────┐
│ DOANH SỐ SAU CHIẾT KHẤU — SO SÁNH 2 TUẦN ĐÃ CHỐT                   │
│ Hiện tại: 13–19/07/2026 | Trước: 06–12/07/2026 | As-of 20/07 08:00│
├───────────────────────────────────────────────────────────────────────┤
│ HIỆN TẠI 1.970    KỲ TRƯỚC 2.000    CHÊNH -30    BIẾN ĐỘNG -1,50%  │
│ Tình trạng dữ liệu: ĐẦY ĐỦ  |  Có ngoại lệ: B/web giảm mạnh        │
├──────────────────────────────────┬────────────────────────────────────┤
│ DANH SÁCH NGOẠI LỆ              │ PHÂN RÃ CHÊNH LỆCH               │
│ B/web  -110   -42,31%            │ B  -120                          │
│ A/web   +60   +25,00%            │ A   +80                          │
│ C/web   +50   +22,73%            │ C   +10                          │
├──────────────────────────────────┴────────────────────────────────────┤
│ CHỌN B/WEB → SỐ ĐƠN: 20 → 15  |  AOV: 13 → 10  |  CHÊNH: -110      │
│ Phân rã: số đơn -65, AOV -45  |  Trạng thái: cần kiểm chứng      │
├───────────────────────────────────────────────────────────────────────┤
│ BẰNG CHỨNG / HÀNH ĐỘNG: log nguồn, sản phẩm, truy cập web, chủ sở hữu│
│ [Định nghĩa KPI] [Nguồn] [Truy giao dịch] [Đặt lại bộ lọc]          │
└───────────────────────────────────────────────────────────────────────┘
```

Đây là **wireframe**, không phải bản dashboard tương tác đã triển khai. Nội dung trang con phải cập nhật khi người dùng chọn nhóm khác. Không để dòng “B/web giảm mạnh” cố định nếu bộ lọc đã chuyển sang C/store.

### 7.2. Nguyên tắc tương tác

1. **Kỳ và phạm vi luôn hiển thị:** biết đang so hai tuần nào, những cửa hàng/kênh nào, tỷ giá và đơn vị nào nếu có chuyển đổi tiền tệ.
2. **Một hành động rõ ràng:** chọn B trên biểu đồ cửa hàng phải lọc hoặc điều hướng nhất quán tới B/web và B/store; có cách trở về tổng.
3. **Giữ bối cảnh qua drill-through:** các giá trị B/web và kỳ so sánh còn được giữ khi vào bảng giao dịch, đồng thời áp đúng quyền của người xem.
4. **Không che công thức trong màu:** màu có thể biểu thị hướng tốt/xấu theo KPI, nhưng phải có **số, dấu, ngưỡng, chú giải**; người khó phân biệt màu vẫn đọc được.
5. **Phân biệt dữ liệu trống và số 0:** không coi nhóm chưa nạp đủ là nhóm doanh số bằng 0, và không coi tỷ lệ trên mẫu số 0 là 0%.
6. **Xuất dữ liệu có kiểm soát:** bảng tải ra chỉ chứa phạm vi có quyền, kỳ/as-of và thông tin định nghĩa cần thiết để người khác đối soát.

## 8. Tính ngoại lệ và phân rã trên SQL PostgreSQL

Đoạn SQL dưới đây **tự chứa đúng sáu tổ hợp** của ví dụ. Trong sản xuất, nguồn nên là fact hoặc mart đã chuẩn hóa, có một dòng mỗi `(week_start, store_id, channel)` và cùng điều kiện giao dịch hợp lệ. Ở đây, SQL tính **tổng theo cửa hàng**, **tổng toàn công ty** cùng các dòng chi tiết, rồi phân loại theo ngưỡng minh họa.

```sql
-- PostgreSQL: giá trị doanh số tính bằng triệu VND.
WITH sample(store_id, channel, prior_sales, current_sales) AS (
    VALUES
        ('A', 'web',   240::numeric, 300::numeric),
        ('A', 'store', 460::numeric, 480::numeric),
        ('B', 'web',   260::numeric, 150::numeric),
        ('B', 'store', 340::numeric, 330::numeric),
        ('C', 'web',   220::numeric, 270::numeric),
        ('C', 'store', 480::numeric, 440::numeric)
),
scoped AS (
    SELECT
        CASE WHEN GROUPING(store_id) = 1 THEN 'ALL' ELSE store_id END AS store_id,
        CASE WHEN GROUPING(channel) = 1 THEN 'ALL' ELSE channel END AS channel,
        CASE
            WHEN GROUPING(store_id) = 1 THEN 'company'
            WHEN GROUPING(channel) = 1 THEN 'store'
            ELSE 'store_channel'
        END AS analysis_level,
        SUM(prior_sales) AS prior_sales,
        SUM(current_sales) AS current_sales
    FROM sample
    GROUP BY GROUPING SETS ((store_id, channel), (store_id), ())
),
measured AS (
    SELECT
        *,
        current_sales - prior_sales AS delta_sales,
        ROUND(
            100.0 * (current_sales - prior_sales)
            / NULLIF(prior_sales, 0), 2
        ) AS delta_pct
    FROM scoped
)
SELECT
    analysis_level, store_id, channel,
    prior_sales, current_sales, delta_sales, delta_pct,
    CASE
        WHEN prior_sales IS NULL OR prior_sales = 0 THEN 'NO_BASELINE'
        WHEN delta_sales <= -50 AND delta_pct <= -15 THEN 'MAJOR_DROP'
        WHEN delta_sales >=  50 AND delta_pct >=  20 THEN 'MAJOR_RISE'
        ELSE 'NORMAL_RANGE'
    END AS exception_state
FROM measured
ORDER BY
    CASE analysis_level
        WHEN 'company' THEN 0
        WHEN 'store' THEN 1
        ELSE 2 END,
    store_id, channel;
```

Kết quả đối soát mong đợi:

- Cấp **company**: `prior=2000`, `current=1970`, `delta=-30`, `delta_pct=-1.50`.
- Cấp **store**: A `+80 (+11.43%)`, B `−120 (−20.00%)`, C `+10 (+1.43%)`.
- Cấp **store_channel**: B/web nhận `MAJOR_DROP`; A/web và C/web nhận `MAJOR_RISE`. B ở cấp cửa hàng cũng có thể nhận `MAJOR_DROP` vì là tổng hợp của các dòng B, **không cộng hai cảnh báo này như hai tổn thất**.

**Chú ý phạm vi:** `GROUPING SETS` tạo **nhiều cấp phân tích** trong cùng kết quả. Không được `SUM(delta_sales)` trên **toàn bộ** kết quả này; nó sẽ cộng lại cùng dữ liệu ở cấp chi tiết, cấp cửa hàng và cấp công ty. Khi cần tính mức đóng góp cho toàn hệ thống, chỉ lấy **một cấp phân hoạch không chồng lấn**, ví dụ `analysis_level='store_channel'`.

### 8.1. Kiểm soát baseline bằng 0 và dữ liệu chưa chốt

`NULLIF(prior_sales, 0)` trả `NULL` thay vì chia 0. Ví dụ nhóm mới mở tuần trước doanh số 0, tuần hiện tại có 80: **chênh tuyệt đối là +80** nhưng **tỷ lệ phần trăm không xác định theo công thức tăng trưởng thông thường**. Không hiển thị `+∞%`, cũng không tự gán `+100%`.

Truy vấn trên **giả định đầu vào đủ dữ liệu và đã chốt**. Trong thực tế, trước `sample` cần xác định ngày, trạng thái pipeline, bộ lọc giao dịch hợp lệ, đồng tiền, mục tiêu và quyền truy cập. Nếu một kênh chưa nạp xong, phải có trường `data_status`/`is_complete`; **không gọi `COALESCE(NULL,0)` để khiến nó bị phát hiện là giảm 100%**.

### 8.2. Phân rã N × AOV bằng SQL

Với chi tiết B/web đã kiểm tra ở mục 5, có thể tái tạo phép phân rã:

```sql
WITH x AS (
    SELECT
        20::numeric AS prior_orders,
        260::numeric AS prior_sales,
        15::numeric AS current_orders,
        150::numeric AS current_sales
), aov AS (
    SELECT
        *,
        prior_sales / NULLIF(prior_orders, 0) AS prior_aov,
        current_sales / NULLIF(current_orders, 0) AS current_aov
    FROM x
)
SELECT
    current_sales - prior_sales AS total_delta,
    (current_orders - prior_orders) * prior_aov AS order_effect,
    current_orders * (current_aov - prior_aov) AS aov_effect
FROM aov;
-- Kết quả: total_delta = -110, order_effect = -65, aov_effect = -45.
```

Phải kiểm tra **cùng định nghĩa số đơn và doanh số**: nếu AOV tính từ tập đơn khác với tập bán hợp lệ, đẳng thức có thể không khớp. Khi cùng một đơn có nhiều dòng hàng, hãy đếm `DISTINCT order_id` đúng grain và cộng doanh số đúng phạm vi trước khi chia.

## 9. Áp dụng trong Excel, Power BI, Tableau và Looker

### 9.1. Excel

Với một Excel Table tên `WeeklySales` có các cột `store_id`, `channel`, `prior_sales`, `current_sales`, thêm cột:

**Chênh lệch doanh số:**

```excel
=[@current_sales]-[@prior_sales]
```

**Biến động %:**

```excel
=IF([@prior_sales]=0,"N/A",([@current_sales]-[@prior_sales])/[@prior_sales])
```

**Cờ giảm mạnh theo quy tắc minh họa:**

```excel
=IF([@prior_sales]<=0,"Không đủ baseline",IF(AND([@current_sales]-[@prior_sales]<=-50,([@current_sales]-[@prior_sales])/[@prior_sales]<=-15%),"Giảm mạnh","Không gắn cờ"))
```

Cấu hình dấu `,`/`;` trong công thức tùy bản Excel. **Conditional Formatting** giúp tô nổi nhóm bất lợi, nhưng nên giữ thêm cột **trạng thái chữ** để tránh phụ thuộc màu. Dùng PivotTable để phân rã theo cửa hàng/kênh và kiểm tra tổng; không cộng trung bình các tỷ lệ % của nhóm để suy ra tỷ lệ toàn công ty. Nếu file Excel được tạo từ bản trích xuất, cần ghi kỳ, `as_of`, phiên bản quy tắc, quyền truy cập và hạn sử dụng dữ liệu.

### 9.2. Power BI

Mô hình sao có `DimStore`, `DimChannel`, `DimDate` và fact doanh số. Dùng **một measure chung** cho mọi biểu đồ. Ví dụ với dữ liệu tuần đã tổng hợp, có thể tạo các measure theo cột `period_type` và kỳ so sánh **đã được chọn/chuẩn hóa**:

```dax
Net Sales = SUM('SalesWeekly'[net_sales])

Current Sales =
CALCULATE([Net Sales], 'SalesWeekly'[period_type] = "CURRENT")

Prior Sales =
CALCULATE([Net Sales], 'SalesWeekly'[period_type] = "PRIOR")

Sales Delta = [Current Sales] - [Prior Sales]
Sales Delta % = DIVIDE([Sales Delta], [Prior Sales])

Exception State =
VAR Previous = [Prior Sales]
VAR Difference = [Sales Delta]
VAR Relative = [Sales Delta %]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(Previous) || Previous = 0, "NO_BASELINE",
        Difference <= -50 && Relative <= -0.15, "MAJOR_DROP",
        Difference >= 50 && Relative >= 0.20, "MAJOR_RISE",
        "NORMAL_RANGE"
    )
```

Đây là **mẫu** dành cho bảng đã xác nhận có đúng các kỳ `CURRENT`/`PRIOR` trong phạm vi của visual. Trong dữ liệu thật, slicer thời gian phải chọn được **hai kỳ tương đương**, không khiến `Current Sales` và `Prior Sales` bị lọc mất một trong hai kỳ; có thể cần bảng kỳ độc lập hoặc measure DAX dùng bảng ngày và logic time intelligence đã được duyệt.

Định dạng `Sales Delta %` là phần trăm; không nhân 100 trong measure. Quan trọng hơn, khi visual tính `Exception State` ở **cấp cửa hàng**, mức −50 triệu có ý nghĩa khác với khi tính ở **cấp SKU**: cần chỉ định grain áp dụng ngưỡng, hoặc tạo bảng ngoại lệ riêng ở cấp `(store, channel)` để không tự dùng một ngưỡng cho mọi phép drill-down.

### 9.3. Tableau

Trong Tableau, sử dụng calculated fields cho chênh lệch, phần trăm và trạng thái dựa trên **cùng nguồn/semantic layer**. Khi tạo biểu đồ phân kỳ, dùng số chênh lệch làm độ dài thanh, mốc 0 rõ và cho phép lọc theo cửa hàng/kênh. Cần kiểm tra mức chi tiết (*Level of Detail*) và hành vi bộ lọc: một phép tính `FIXED` hoặc bảng tính window có thể giữ/bỏ bộ lọc khác với mong đợi; đối soát lại với SQL cho từng phạm vi. Tooltip nên hiển thị giá trị trước/sau, chênh, ngưỡng và `as_of`.

### 9.4. Looker

Trong Looker, định nghĩa measure tổng doanh số, các dimension cửa hàng/kênh/kỳ và phép tính chênh lệch tại **grain đúng**, tránh nhân dòng qua join. Có thể xây một Explore hoặc mart ngoại lệ đã chuẩn hóa để dashboard hiển thị danh sách ưu tiên và drill-down. `access_filter`/quyền ở nguồn phải hạn chế dữ liệu theo người dùng; một cảnh báo chia sẻ qua email không được lộ số liệu ngoài phạm vi. Nếu dùng cảnh báo dựa trên query/threshold, kiểm tra thời điểm chạy sau khi pipeline dữ liệu hoàn tất và thiết kế chống gửi lặp.

## 10. Chất lượng dữ liệu: ngoại lệ giả do dữ liệu thiếu hoặc sai

Một bảng ngoại lệ kinh doanh chỉ đáng tin khi các phép đo đầu vào đã qua **cổng kiểm tra chất lượng**:

| Kiểm tra | Lỗi có thể phát hiện | Cách xử lý |
|---|---|---|
| **Trạng thái kỳ** | Một ngày của tuần hiện tại chưa tải; doanh số thấp giả. | Chỉ so các kỳ hoàn tất tương đương hoặc báo `PENDING_DATA`. |
| **Trùng dòng fact** | Một đơn được nạp hai lần làm doanh số tăng giả. | Kiểm tra `sale_id` hoặc khóa `(source, order_id, line_no)` và phiên bản. |
| **Đổi định nghĩa KPI** | Tuần trước dùng đơn `PAID`, tuần này dùng `DELIVERED`. | Dùng metric contract cùng phiên bản hoặc ghi rõ điều chỉnh lịch sử. |
| **Sai múi giờ** | Giao dịch cuối ngày rơi sang tuần khác. | Chuẩn hóa ngày kinh doanh trước khi tổng hợp. |
| **Khóa kênh/cửa hàng thiếu** | Giao dịch biến mất khỏi nhóm B/web hoặc bị gom thành `Unknown`. | Theo dõi `UNMAPPED`, đối soát tổng fact và tổng phân nhóm. |
| **Thay đổi cơ cấu cửa hàng** | Tuần mới mở/đóng một cửa hàng làm phạm vi không so sánh được. | Tách so “cùng tập cửa hàng” với so “toàn bộ tập hiện tại”, đặt tên rõ. |
| **Giá trị 0 và `NULL`** | Nguồn thiếu bị coi là doanh số 0, cảnh báo giảm 100%. | Chỉ coi 0 khi nguồn đã xác minh đủ; `NULL` có mã lý do. |
| **Hoàn trả/hủy/điều chỉnh** | Giao dịch hoàn trả đến muộn làm kỳ trước thay đổi. | Công bố quy tắc xử lý, lưu `as_of` và phiên bản restatement. |
| **Phân quyền RLS** | Một quản lý không được xem B nhưng bảng ngoại lệ vẫn hiển thị B. | Áp quyền lên dữ liệu trước khi tính KPI và tạo thông báo. |

Nếu kiểm tra chất lượng thất bại, dashboard có thể hiển thị **ngoại lệ dữ liệu** riêng với hành động của đội dữ liệu, nhưng không được viết “B/web giảm mạnh” như một sự thật kinh doanh khi chưa xác minh được tính đầy đủ của B/web.

### 10.1. Sai lệch do quy mô nhóm và nhiều phép thử

Một nhóm có doanh số tuần trước 1 triệu và tuần này 0,5 triệu giảm **50%**, nhưng tác động chỉ **0,5 triệu**. Vì vậy ngưỡng kép trong ví dụ (ít nhất 15% và ít nhất 50 triệu) giúp lọc bớt nhiễu quy mô nhỏ, nhưng có thể bỏ qua nhóm nhỏ **rủi ro cao**; không được áp máy móc cho mọi KPI.

Khi dashboard kiểm tra hàng nghìn nhóm mỗi ngày, **một số nhóm sẽ có biến động cực đoan chỉ do ngẫu nhiên**. Có thể cân nhắc quy tắc tối thiểu mẫu số, baseline theo thứ trong tuần, khoảng dự báo hoặc phương pháp kiểm soát cảnh báo nhiều phép thử; các kỹ thuật này cần đánh giá dữ liệu và nghiệp vụ. Không tự tuyên bố mức biến động “có ý nghĩa thống kê” nếu mới chỉ vượt một ngưỡng % kinh doanh.

## 11. Thiết kế quy trình hành động từ cảnh báo

Dashboard hỗ trợ vận hành tốt cần liên kết **một ngoại lệ** với **người chịu trách nhiệm và kết quả xử lý** mà không mất lịch sử:

| Trường | Ví dụ cho B/web | Tác dụng |
|---|---|---|
| `exception_id` | Mã định danh duy nhất của cảnh báo/kỳ/phạm vi. | Không tạo bản xử lý trùng khi refresh. |
| `metric_key`, `scope` | `net_sales`, `B/web`. | Biết KPI và nhóm nào liên quan. |
| `current_period`, `baseline_period` | 13–19/07 và 06–12/07/2026. | Người xử lý thấy rõ so sánh. |
| `observed`, `baseline`, `delta` | 150; 260; −110 triệu. | Chỉ số đủ đối soát. |
| `rule_version`, `data_as_of` | Quy tắc giảm mạnh; 20/07/2026 08:00. | Có thể tái tạo lý do cảnh báo. |
| `owner` | Người phụ trách kênh web cửa hàng B. | Có người nhận trách nhiệm. |
| `workflow_state` | `NEW` → `INVESTIGATING` → `VERIFIED`/`CLOSED`. | Phân biệt chưa kiểm tra và đã xác minh. |
| `hypothesis`, `evidence` | Cần kiểm tra chuyển đổi và mix sản phẩm. | Không trộn nghi vấn với kết luận. |
| `next_action`, `due_date` | Đối soát nguồn, đánh giá thông số kênh. | Cảnh báo gắn với việc cần làm. |

Một cảnh báo nên có **ngày phát hiện**, số lần tái phát và lý do đóng. Đổi định nghĩa ngưỡng không nên tự động xóa dấu vết những cảnh báo đã phát hành. Nếu dữ liệu đến muộn và tính lại khiến cảnh báo không còn hợp lệ, ghi trạng thái **đã điều chỉnh do dữ liệu** và phiên bản mới, không âm thầm ghi đè kết luận cũ.

**Ví dụ câu thông báo có trách nhiệm:** “B/web có doanh số tuần 13–19/07 giảm 110 triệu (−42,31%) so tuần 06–12/07; hai kỳ đã chốt. Đây là tín hiệu cần kiểm tra, chưa xác định nguyên nhân. Người phụ trách: vận hành kênh web B.” Không tự phát tán báo cáo chi tiết hoặc giao dịch nhạy cảm ngoài quyền của người nhận.

## 12. Bộ kiểm thử chấp nhận dashboard ngoại lệ

| Ca kiểm thử | Cách kiểm | Kết quả mong đợi |
|---|---|---|
| **Tổng toàn công ty** | Cộng đúng sáu tổ hợp tuần trước/hiện tại. | **2.000 → 1.970**, chênh **−30 (−1,50%)**. |
| **Phân rã cửa hàng** | Cộng A, B, C theo từng kỳ. | A **+80**, B **−120**, C **+10**, tổng **−30**. |
| **Phân rã kênh** | Cộng `web` và `store` riêng. | Web **0**, store **−30**, tổng **−30**. |
| **Ngoại lệ cấp lá** | Áp cả ngưỡng 15% và 50 triệu. | **B/web** giảm mạnh; **A/web**, **C/web** tăng mạnh theo ngưỡng tăng riêng. |
| **Không đếm trùng cấp** | Kiểm tra waterfall/danh sách ảnh hưởng. | Không cộng `B −120` với `B/web −110` như hai tổn thất. |
| **Phân rã số đơn/AOV** | Dùng hai kỳ B/web đã đối soát. | `−65 + (−45) = −110` triệu. |
| **Giữ đúng bộ lọc** | Chọn B rồi web và drill-through. | Giá trị **260 → 150**, ngưỡng/đơn vị và kỳ so sánh không đổi. |
| **Độ đầy đủ** | Mô phỏng thiếu dữ liệu tuần hiện tại. | Không báo giảm kinh doanh giả; chuyển sang `PENDING_DATA`. |
| **Baseline = 0** | Tạo nhóm mới chỉ có doanh số tuần hiện tại. | Chênh tuyệt đối có thể hiện; phần trăm `N/A`, không vô cực. |
| **Dữ liệu thiếu và số 0** | Kiểm tra dòng 0 xác nhận và `NULL` chưa rõ. | Hai trạng thái có nhãn khác nhau. |
| **Đổi ngày/kỳ** | Thử tuần đang diễn ra so với tuần trước đã chốt. | Không so 3 ngày với 7 ngày; dùng WTD hoặc thông báo không tương đương. |
| **RLS và export** | Đăng nhập người chỉ được xem một cửa hàng. | Không thấy/không tải nhóm của cửa hàng ngoài quyền. |
| **Lặp lại refresh** | Chạy lại cùng đầu vào và mốc `as_of`. | Chênh/KPI giống cũ; không sinh cảnh báo trùng vô hạn. |
| **Khả năng đọc** | Thử người không phân biệt màu và màn hình nhỏ. | Đọc được nhãn, dấu, đơn vị, ngưỡng và hành động. |

Khi các kiểm thử sai, ưu tiên sửa **dữ liệu, grain, công thức và quan hệ mô hình** trước khi tinh chỉnh biểu đồ. Một đường màu đỏ có vẻ hợp lý không chứng minh measure đúng.

## 13. Bài tập thực hành

Dùng **đúng sáu tổ hợp dữ liệu ở mục 3** và quy tắc cảnh báo giả định. Hãy tự giải trước khi đọc phần tự đối chiếu.

1. Tính tổng doanh số hai tuần, chênh tuyệt đối và chênh tương đối. Vì sao chỉ nhìn KPI tổng có thể bỏ sót vấn đề?
2. Nhóm theo từng cửa hàng; tính chênh lệch của A, B và C. Cửa hàng nào giảm lớn nhất?
3. Nhóm theo kênh `web`/`store`. Vì sao kết quả web không đổi không chứng minh kênh web ổn định ở từng cửa hàng?
4. Áp quy tắc **giảm ít nhất 15% và ít nhất 50 triệu** cho sáu tổ hợp. Những nhóm nào bị đánh dấu? Nếu xét thêm quy tắc tăng ít nhất 20% và ít nhất 50 triệu, nhóm nào được đánh dấu tăng?
5. Với B/web, dùng số đơn `20 → 15` và AOV `13 → 10` để phân rã chênh −110 theo công thức ở mục 5. Hai phần đóng góp có ý nghĩa gì, và chưa chứng minh được điều gì?
6. Một người làm waterfall dùng thanh `B −120`, `B/web −110`, `A +80`, `C +10` và tuyên bố tổng −140. Sai ở đâu?
7. Giả sử tuần hiện tại của B/web còn thiếu một ngày do pipeline nạp chậm; dashboard nên làm gì với cờ giảm mạnh trước khi dữ liệu được đối soát?
8. Nếu baseline của nhóm mới bằng 0 và doanh số hiện tại 80 triệu, chênh phần trăm có tính được không? Bạn sẽ hiển thị thông tin nào?
9. Giả sử cửa hàng B có nguyên nhân nghi ngờ là lỗi thanh toán web. Những dữ liệu **ngoài bảng doanh số sáu dòng** cần thu thập để kiểm tra giả thuyết? Có nên viết nguyên nhân vào tiêu đề trước khi xác minh không?
10. Hãy nêu một ví dụ cảnh báo ở cấp cửa hàng và cảnh báo ở cấp cửa hàng × kênh **cùng mô tả một vấn đề**, và cách dashboard tránh đếm trùng.

### Đáp án tự đối chiếu

1. Tuần trước **2.000**, tuần hiện tại **1.970**, chênh **−30 triệu VND**, tương ứng `−30/2000 = −1,50%`. B/web **−110** bị A/web và C/web bù đáng kể, nên KPI tổng che mất chênh lớn ở nhóm nhỏ.
2. **A +80**, **B −120**, **C +10** triệu; B giảm lớn nhất. Tổng ba chênh là **−30**.
3. Web `240+260+220 = 720`, hiện tại `300+150+270 = 720`, chênh **0**. Nhưng các biến động từng nhóm `+60 −110 +50 = 0`, nên có **bù trừ**.
4. Nhóm **B/web** giảm `110/260 ≈ 42,31%`, đạt cả hai điều kiện. **A/web** tăng `60/240=25,00%`; **C/web** tăng `50/220≈22,73%` và đều đạt ngưỡng tăng minh họa.
5. Phần số đơn `(15−20)×13 = −65`; phần AOV `15×(10−13) = −45`; cộng **−110 triệu**. Đây chỉ là **phân rã số học theo thứ tự được chọn**; chưa chứng minh thiếu lưu lượng, lỗi kỹ thuật hay chính sách giá là nguyên nhân.
6. B/web là **thành phần của B**, không phải nhóm độc lập với B. Phép tính `−120 −110 +80 +10` **đếm trùng** và cho −140 sai. Chọn chỉ các cửa hàng (`−120 +80 +10 = −30`) hoặc chỉ sáu tổ hợp (`+60 +20 −110 −10 +50 −40 = −30`).
7. Chuyển sang **cảnh báo chất lượng dữ liệu/đang chờ** và không kết luận giảm mạnh cho kỳ chưa đủ; kiểm tra, bổ sung rồi đánh giá lại với `as_of` mới.
8. Chênh tuyệt đối **+80 triệu**, nhưng phần trăm so baseline 0 **không xác định**. Hiển thị “Nhóm mới/không có baseline”, số tiền +80 và quy tắc xử lý nhóm mới riêng.
9. Cần log lỗi thanh toán và tỷ lệ thành công, số lần thử checkout, sessions và đơn theo định nghĩa phù hợp, thay đổi triển khai, điều chỉnh hoàn/hủy, thời gian theo ngày/giờ và dữ liệu chất lượng nguồn. **Không** viết lỗi thanh toán là nguyên nhân khi chưa có bằng chứng kiểm chứng.
10. Cấp cửa hàng B giảm **−120** và cấp B/web giảm **−110** cùng phản ánh vấn đề tại B. Hiển thị quan hệ **cha–con** trong đường drill-down, chỉ tính tổng tác động trên một cấp phân hoạch không chồng lấn.

## 14. Checklist trước khi phát hành dashboard ngoại lệ

| Cần xác nhận | Tiêu chí nghiệm thu |
|---|---|
| **Câu hỏi và quyết định** | Ngoại lệ nào cần xử lý, theo vai trò nào, và quyết định nào được hỗ trợ? |
| **Định nghĩa KPI** | Grain, điều kiện đủ, ngày nghiệp vụ, đơn vị tiền, quyền lọc và cách xử lý hoàn/hủy nhất quán. |
| **Đường cơ sở** | Kỳ so sánh tương đương; có phân biệt kế hoạch, kỳ trước và lịch sử dự báo. |
| **Quy tắc cảnh báo** | Có ngưỡng và hướng, điều kiện dữ liệu, mức ưu tiên, phiên bản và người duyệt. |
| **Phân rã** | Tổng đóng góp theo một cấp không chồng lấn đối soát được tổng chung. |
| **Chẩn đoán** | Có đường từ cảnh báo → phân rã → bản ghi/nguồn và ghi rõ giả thuyết chưa kiểm chứng. |
| **Mẫu số và `NULL`** | Không tạo % vô cực, không coi dữ liệu chưa nạp là 0, không trung bình các tỷ lệ sai. |
| **Bảo mật** | Truy vấn, drill-through, thông báo và export đều tuân thủ quyền người xem. |
| **Hiển thị** | Có nhãn số, dấu, đơn vị, kỳ, chú giải và thông tin cập nhật, không phụ thuộc màu. |
| **Vận hành** | Cảnh báo có mã, người phụ trách, trạng thái, cách đóng và lịch sử điều chỉnh. |
| **Đối soát** | Bộ dữ liệu mẫu cho cùng kết quả trong SQL, Excel, Power BI, Tableau/Looker. |

**Ghi nhớ:** Dashboard phát hiện ngoại lệ tốt không dừng ở việc **tô đỏ giá trị thấp**. Nó phải xác nhận **dữ liệu đủ tin cậy**, so với **baseline phù hợp**, tìm được **nhóm đóng góp không chồng lấn**, giúp người xem truy đến **bằng chứng và giả thuyết cần kiểm chứng**, rồi gắn kết quả với **hành động có người phụ trách**. Phân rã biến động cho biết *phần nào thay đổi*; chỉ việc kiểm chứng độc lập mới cho phép kết luận *vì sao thay đổi*.
