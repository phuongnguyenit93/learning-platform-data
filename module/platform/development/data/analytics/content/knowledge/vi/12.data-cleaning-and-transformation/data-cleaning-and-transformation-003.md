# Lựa chọn bỏ qua, điền khuyết hoặc mô hình hóa dữ liệu thiếu

> **Chương:** Làm sạch và biến đổi  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nhận diện đúng loại giá trị thiếu, đánh giá tác động tới KPI và mô hình; quyết định khi nào có thể bỏ dòng/cột, khi nào điền khuyết và khi nào cần mô hình hóa cơ chế thiếu; kiểm tra độ nhạy và lưu dấu vết xử lý để kết quả có thể tái lập.

## 1. Dữ liệu thiếu là một vấn đề phân tích, không chỉ là ô trống

Một người quản lý hỏi: **“Doanh thu tháng này của hai kênh Organic và Paid là bao nhiêu?”** Bảng đơn hàng có một số giao dịch `completed` nhưng cột `amount_vnd` bị trống. Ba thao tác thường thấy là:

- **Bỏ qua** những dòng chưa có tiền rồi cộng số còn lại;
- **Điền khuyết (imputation)** bằng một giá trị đại diện, chẳng hạn trung vị theo kênh;
- **Mô hình hóa** số tiền hoặc xác suất một giao dịch được ghi nhận tiền, rồi tính ước lượng có kèm giả định và độ bất định.

Các cách trên **không tương đương nhau**. Chúng trả lời những câu hỏi khác nhau và có thể tạo kết quả chênh đáng kể. Quan trọng hơn, với **chỉ số kế toán hoặc quyết toán**, giá trị thay thế dự đoán **không được gọi là doanh thu thực đã xác nhận**. Nên ưu tiên sửa nguồn, truy vết và đối soát trước khi cân nhắc ước lượng phục vụ phân tích.

Trước mọi xử lý, hãy ghi:

1. **Đơn vị phân tích (grain):** một dòng là một đơn, một dòng sản phẩm, một khách hàng hay một thời điểm?
2. **Biến bị thiếu:** khóa định danh, ngày, tiền, đặc điểm khách hàng, kết quả khảo sát hay nhãn của mô hình?
3. **Tổng thể và KPI mục tiêu:** muốn tổng tiền thực, trung bình trên tất cả đơn, tỷ lệ chuyển đổi hay dự đoán cho khách tương lai?
4. **Nguồn thiếu và cơ chế thiếu:** vì sao dữ liệu vắng mặt, mức thiếu bao nhiêu, tập trung ở nhóm nào?
5. **Hậu quả của quyết định xử lý:** bỏ dòng có làm mất nhóm khách quan trọng; điền khuyết có làm co biến thiên; mô hình có rò rỉ thông tin từ tập kiểm thử?

## 2. Phân biệt NULL, không áp dụng và giá trị 0

Các dấu hiệu `NULL` trong SQL, `NaN`/`pd.NA` trong pandas, `NA` trong R và ô trống trong CSV thường được dùng để **đại diện dữ liệu thiếu**, nhưng **ý nghĩa nghiệp vụ phải được xác định riêng**.

| Trường hợp | Ví dụ | Có nên biến thành 0? |
|:--|:--|:--|
| **Giá trị chưa biết** | Đơn hoàn tất nhưng hệ thống chưa đồng bộ số tiền. | **Không**. 0 khẳng định giá trị bằng 0, khác với chưa biết. |
| **Giá trị chưa phát sinh** | Đơn đang mở, chưa có thời điểm giao hàng. | **Không tự động**. Đây có thể là thiếu *theo cấu trúc* vì sự kiện chưa xảy ra. |
| **Không áp dụng** | Khách không dùng mã khuyến mại, trường `coupon_code` để trống. | Thường giữ trạng thái “không áp dụng”; có thể mã hóa thành nhóm riêng sau khi xác nhận. |
| **Giá trị 0 hợp lệ** | Chiết khấu bằng 0 VND đối với đơn không giảm giá. | **Có thể giữ 0**, vì đây là giá trị quan sát thực. |
| **Lỗi phân tích cú pháp** | `"1.200,50"` không được đọc đúng thành số. | **Không**. Phải sửa quy tắc nhập số và kiểm tra nguồn. |
| **Giá trị bị che theo quyền truy cập** | Trường có mặt ở hệ thống nhưng không được cấp quyền đọc. | Không vượt quyền truy cập; báo hạn chế và xử lý theo quy định. |

**Cần phân biệt “thiếu thật” và “thiếu sau JOIN”.** Một mã khách hàng không khớp bảng danh mục có thể làm `region` thành `NaN` dù thông tin vùng tồn tại ở nguồn khác. Hãy kiểm tra khóa, quan hệ 1–n và kết quả đối soát trước khi quyết định điền vùng.

Không điền `0` hay chuỗi `"Unknown"` cho mọi cột cùng lúc. Mỗi biến có một **miền giá trị, quy tắc nghiệp vụ và mục đích phân tích** khác nhau.

## 3. Các cơ chế dữ liệu thiếu: MCAR, MAR và MNAR

Giả sử `Y` là giá trị cần phân tích và `R=1` nghĩa là `Y` được quan sát; `R=0` nghĩa là thiếu. `X` là những đặc điểm **đã quan sát được**, như kênh bán hàng, thời điểm hay phiên bản ứng dụng.

| Cơ chế | Ý nghĩa | Ví dụ có thể xảy ra | Hệ quả |
|:--|:--|:--|:--|
| **MCAR — Missing Completely At Random** | Xác suất thiếu không phụ thuộc giá trị `Y` hoặc các biến liên quan trong tổng thể. | Một lỗi truyền ngẫu nhiên làm mất bản ghi ở các nhóm với xác suất như nhau. | Bỏ dòng hoàn chỉnh có thể vẫn cho ước lượng không chệch đối với một số tham số, nhưng mất thông tin và giảm độ chính xác. |
| **MAR — Missing At Random** | Sau khi điều kiện hóa trên các biến `X` đã quan sát phù hợp, xác suất thiếu không còn phụ thuộc **giá trị `Y` chưa thấy**. | Số tiền vắng nhiều hơn ở kênh Paid vì loại kết nối, và trong từng nhóm điều kiện đã biết việc thiếu không còn liên quan số tiền. | Có thể dùng điền khuyết, trọng số hoặc mô hình có điều kiện trên `X`, nếu giả định và độ phủ dữ liệu phù hợp. |
| **MNAR — Missing Not At Random** | Ngay cả sau khi xét thông tin quan sát, việc thiếu vẫn liên quan đến giá trị chưa quan sát hoặc cơ chế khác không đo được. | Giao dịch giá trị rất cao dễ bị giữ lại để kiểm tra, nên tiền chưa đến bảng phân tích. | Không thể chữa hoàn toàn bằng chỉ các cột nhìn thấy; cần thông tin nguồn, mô hình cơ chế thiếu và phân tích độ nhạy. |

**Điểm quan trọng:** thấy tỷ lệ thiếu khác giữa Organic và Paid **không tự chứng minh MAR**. Tương tự, một phép kiểm định không tìm được mối liên hệ có ý nghĩa thống kê không chứng minh MCAR. **Không thể xác nhận MNAR hay bác bỏ nó hoàn toàn chỉ từ các giá trị đã quan sát**, vì phần quan trọng nhất đang vắng mặt.

Phân biệt hai góc nhìn:

- **Thiếu giá trị trong một bản ghi đã thấy:** đơn tồn tại nhưng `amount_vnd` không có.
- **Thiếu cả bản ghi khỏi nguồn:** đơn không xuất hiện trong bảng đích. `isna()` trên cột tiền **không phát hiện** trường hợp này; cần đối soát số đơn, ID, partition và snapshot từ nguồn độc lập.

Một đánh giá chất lượng dữ liệu phải xử lý cả hai nếu câu hỏi kinh doanh cần **toàn bộ tổng thể**.

## 4. Bộ dữ liệu minh họa: doanh thu thiếu không đều theo kênh

**Tình huống giả định:** có **10 đơn hàng `completed`** trong tháng 11/2026, mỗi mã đơn xuất hiện đúng một lần. `amount_vnd` là doanh thu của **cả đơn** sau các khoản giảm giá đã được xác nhận; mọi số tiền thực không âm. Ba đơn chưa nhận được trường tiền từ nguồn, nhưng số đơn và kênh đã có.

| order_id | channel | status | amount_vnd |
|:--|:--|:--|--:|
| O101 | Organic | completed | 100.000 |
| O102 | Organic | completed | 120.000 |
| O103 | Organic | completed | **NA** |
| O104 | Organic | completed | 160.000 |
| O105 | Organic | completed | 180.000 |
| P201 | Paid | completed | 200.000 |
| P202 | Paid | completed | **NA** |
| P203 | Paid | completed | 300.000 |
| P204 | Paid | completed | **NA** |
| P205 | Paid | completed | 400.000 |

Không có `PRACTICE_CONTEXT` riêng trong đề bài, vì vậy đây là một **ví dụ độc lập**, không cộng gộp với ví dụ của các bài khác.

### 4.1. Đo lượng thiếu trước khi quyết định xử lý

| Chỉ tiêu | Organic | Paid | Toàn bộ |
|:--|--:|--:|--:|
| Tổng đơn `completed` | 5 | 5 | **10** |
| Đơn có tiền đã biết | 4 | 3 | **7** |
| Đơn thiếu tiền | 1 | 2 | **3** |
| Tỷ lệ thiếu | **20%** | **40%** | **30%** |
| Tổng tiền **đã quan sát** (VND) | 560.000 | 900.000 | **1.460.000** |

Tỷ lệ thiếu Paid gấp đôi Organic **trên mẫu nhỏ này**; đó là tín hiệu cần kiểm tra pipeline và nguồn, **chưa chứng minh** cơ chế thiếu hay rằng doanh thu thật cao/thấp ở nhóm chưa có số tiền.

Những số **1.460.000 VND** và **7 đơn có tiền** được tính từ phần dữ liệu hiện có. Không gọi 1.460.000 VND là **tổng doanh thu cuối kỳ của 10 đơn**, vì tiền của 3 đơn vẫn chưa biết.

## 5. Lựa chọn 1 — Bỏ dòng/cột thiếu: khi nào được?

### 5.1. Complete-case analysis (chỉ dùng bản ghi đầy đủ)

Nếu lọc `amount_vnd.notna()` thì còn **7/10 đơn**, tổng giá trị **1.460.000 VND** và trung bình của **những đơn có tiền**:

```text
1.460.000 / 7 = 208.571,43 VND/đơn có tiền đã ghi nhận
```

Con số trung bình này là **thống kê mô tả có điều kiện trên việc được quan sát**, không mặc nhiên là trung bình của **cả 10 đơn**. Nếu những đơn bị thiếu có giá trị khác, trung bình toàn bộ có thể cao hoặc thấp hơn.

**Bỏ dòng** có thể phù hợp khi:

- Chỉ tiêu cần tính **vốn được định nghĩa trên tập có dữ liệu**, và phạm vi đó được ghi rõ.
- Tỷ lệ thiếu nhỏ, tác động lên tính đại diện được kiểm tra, và một giả định mạnh như MCAR có căn cứ phù hợp với mục tiêu ước lượng.
- Bản ghi chắc chắn **không thuộc tổng thể mục tiêu** theo quy tắc nghiệp vụ đã xác nhận, chẳng hạn các đơn chưa phát sinh tiền được loại khỏi KPI *doanh thu completed* vì trạng thái của chúng không phải `completed`.

**Không nên bỏ im lặng** các đơn `completed` thiếu tiền rồi báo tỷ lệ hoặc doanh thu trên mọi đơn. Cũng không xóa cột `amount_vnd` chỉ vì thiếu 30% nếu đó là biến trung tâm của câu hỏi.

### 5.2. Bỏ cột và bỏ dòng khác nhau thế nào?

| Phương án | Lợi ích | Đánh đổi |
|:--|:--|:--|
| Bỏ dòng thiếu `Y` | Nhanh, đơn giản; không cần tạo giá trị giả. | Mất mẫu, có thể lệch cơ cấu; nếu `Y` là kết quả thì dự báo/ước lượng toàn bộ không còn đúng phạm vi. |
| Bỏ cột thiếu nhiều | Giảm độ phức tạp cho mô hình khi biến không thiết yếu. | Mất tín hiệu; ngưỡng tỷ lệ thiếu không đủ quyết định thay ý nghĩa kinh doanh. |
| Giữ dữ liệu thiếu và báo thống kê phần quan sát | Trung thực về dữ liệu hiện có. | KPI chưa hoàn chỉnh; cần nguồn đối soát hoặc ước lượng có nhãn rõ ràng. |

**Không có một ngưỡng chung** như “thiếu trên 20% thì xóa cột”. Cần xét giá trị dự báo của cột, chi phí nhập bù, cơ chế thiếu và độ quan trọng đối với quyết định.

## 6. Lựa chọn 2 — Điền khuyết: làm thế nào và giới hạn ở đâu?

**Điền khuyết đơn (single imputation)** thay mỗi giá trị thiếu bằng một con số được chọn theo quy tắc. Các cách thông dụng:

- **Hằng số 0:** chỉ phù hợp khi **0 là giá trị nghiệp vụ xác nhận**. Không dùng cho đơn completed mà tiền chưa biết.
- **Trung vị/trung bình toàn mẫu:** dễ thực hiện; nhưng có thể bỏ qua khác biệt theo kênh, loại sản phẩm hoặc thời gian.
- **Trung vị/trung bình theo nhóm:** dùng thông tin `channel`, cửa hàng, loại giao dịch… khi số quan sát mỗi nhóm đủ và quan hệ có ý nghĩa.
- **Điền theo thời gian:** forward fill có thể hợp với trạng thái tồn kho được cập nhật gián đoạn, **không hợp mặc định** với tiền các đơn hàng khác nhau. Cần xác định đơn vị, giới hạn độ trễ và không dùng thông tin tương lai ngoài thời điểm dự đoán.
- **Dự đoán từ mô hình:** hồi quy, cây hoặc mô hình khác học từ các bản ghi quan sát; vẫn phải xét thiên lệch nhãn thiếu và độ bất định.

### 6.1. Ví dụ hai quy tắc điền khuyết tạo hai tổng khác nhau

Các khoản tiền đã biết, sắp tăng dần, là:

```text
100.000; 120.000; 160.000; 180.000; 200.000; 300.000; 400.000 VND
```

**Trung vị chung** của 7 số là **180.000 VND**. Điền 3 đơn thiếu bằng 180.000:

```text
Tổng sau điền trung vị toàn mẫu
= 1.460.000 + 3 × 180.000
= 2.000.000 VND
```

**Trung vị theo kênh**:

- Organic: trung vị của `[100.000, 120.000, 160.000, 180.000]` là **140.000 VND**; điền O103.
- Paid: trung vị của `[200.000, 300.000, 400.000]` là **300.000 VND**; điền P202 và P204.

```text
Tổng sau điền trung vị theo kênh
= 1.460.000 + 140.000 + 2 × 300.000
= 2.200.000 VND

Trung bình trên 10 đơn sau điền
= 2.200.000 / 10
= 220.000 VND/đơn
```

| Cách trình bày | Giá trị (VND) | Được phép kết luận gì? |
|:--|--:|:--|
| Tổng đã biết (7 đơn có tiền) | **1.460.000** | Đây là tổng số tiền đã quan sát, **không phải toàn kỳ**. |
| Điền trung vị chung cho 3 đơn | **2.000.000** | Kịch bản ước lượng với giả định thiếu gần giống phân bố chung. |
| Điền trung vị theo kênh | **2.200.000** | Kịch bản ước lượng có xét kênh, dựa trên giả định về phần thiếu trong từng kênh. |

**Khoảng chênh 200.000 VND giữa hai phép điền là độ nhạy đối với phương pháp**, không phải khoảng tin cậy thống kê. Không có căn cứ từ bảng này để nói 2.200.000 VND là “doanh thu thật”. Muốn biết tiền thực của O103/P202/P204, cần đối soát hoặc truy vết nguồn giao dịch.

### 6.2. Vì sao điền một giá trị cố định có thể nguy hiểm?

Khi thay nhiều giá trị thiếu bằng cùng trung vị, phương sai thường bị **co lại**, tương quan giữa các biến có thể bị thay đổi, và phép kiểm định hoặc khoảng tin cậy ngây thơ có thể **đánh giá thiếu độ bất định**. Dùng dữ liệu điền khuyết cho một biểu đồ minh họa có điều kiện khác với dùng nó như dữ liệu quan sát thực để báo cáo P-value hay lợi nhuận.

Nên lưu **hai cột riêng**: `amount_vnd` gốc và `amount_imputed_vnd` phục vụ phân tích; thêm `amount_was_missing` để người đọc biết dòng nào đã được thay thế. Không âm thầm ghi đè giá trị nguồn, và không dùng `fillna(0)` chỉ để code hết báo lỗi.

## 7. Lựa chọn 3 — Mô hình hóa dữ liệu thiếu và độ bất định

Khi thiếu nhiều, có mối liên hệ với nhóm quan sát hoặc cần suy luận thống kê, cần đi xa hơn một phép `fillna`. Ba hướng thường dùng:

### 7.1. Mô hình hóa xác suất được quan sát

Định nghĩa `R=1` khi biết `amount_vnd`. Ước lượng `P(R=1 | X)` từ thông tin quan sát trước thời điểm cần dự đoán: kênh, phương thức thanh toán, thiết bị, nhà cung cấp, ngày chạy batch… Với giả định **MAR có điều kiện trên `X`**, xác suất quan sát được ước lượng tốt và **dương** cho mọi nhóm cần suy rộng, có thể xét:

- **Inverse Probability Weighting (IPW):** mỗi giá trị `Y` quan sát được nhận trọng số ngược `1 / P(R=1|X)` để bù nhóm khó quan sát.
- **Điền khuyết theo mô hình có điều kiện:** dự đoán `Y` từ những biến có sẵn và dùng thông tin đó để xử lý phần thiếu.
- **Phương pháp kết hợp mô hình kết quả và mô hình quan sát:** hữu ích trong một số thiết kế, nhưng phụ thuộc cách xác định tổng thể, biến đầu vào và giả định.

Với tổng thể có `N` đơn đã biết và một xác suất quan sát `π_i` được chỉ định/ước lượng cho từng đơn, một dạng ước lượng tổng dưới các giả định thích hợp là:

```text
Ước lượng tổng kiểu IPW = Σ trên các đơn có tiền (amount_i / π_i)
```

Đây là **ước lượng**, không tự khôi phục được số tiền thực từng đơn. Nếu một nhóm luôn có `π_i = 0` hoặc gần 0, trọng số không xác định/rất lớn và kết quả kém ổn định. Với xác suất ước lượng, cần xem xét sai số mô hình và cách tính bất định.

### 7.2. Multiple imputation (điền khuyết nhiều lần)

Thay vì một giá trị cố định cho mỗi ô thiếu, multiple imputation tạo **nhiều bộ dữ liệu hoàn chỉnh hợp lý** từ mô hình có điều kiện phù hợp. Phân tích mỗi bộ rồi **kết hợp ước lượng và phương sai**, chẳng hạn bằng nguyên tắc Rubin khi các điều kiện áp dụng được thỏa mãn. Cách này thể hiện phần bất định do dữ liệu thiếu tốt hơn điền trung vị một lần.

Các điều kiện cần quan tâm: biến giúp giải thích việc thiếu và giá trị cần dự đoán phải được đưa vào mô hình phù hợp; cấu trúc biến liên tục/rời rạc, ràng buộc không âm, phân nhóm, mối quan hệ theo thời gian và thiết kế mẫu cần được tôn trọng. **Multiple imputation không tự chữa MNAR**, dữ liệu nguồn sai hoặc một mô hình điền khuyết thiếu cấu trúc quan trọng.

### 7.3. MNAR: kiểm tra độ nhạy thay vì giả vờ biết số thiếu

Nếu số tiền rất cao dễ bị giữ lại để xác minh, cơ chế thiếu có thể phụ thuộc **chính số tiền chưa thấy**. Khi đó một mô hình chỉ dùng kênh có thể vẫn sai. Các lựa chọn gồm:

- Phỏng vấn chủ hệ thống, đối soát batch lỗi hoặc lấy mẫu bổ sung **theo quyền truy cập cho phép**.
- Mô hình *pattern-mixture*, *selection model* hoặc kịch bản hiệu chỉnh có tham số rõ ràng, tùy mức độ kỹ thuật và dữ liệu.
- Kiểm tra **điểm đảo chiều quyết định**: giả sử các giá trị thiếu cao/thấp hơn giá trị điền khuyết một tỷ lệ, kết luận quản lý có thay đổi không?

**Ví dụ giới hạn:** nếu điều kiện nghiệp vụ độc lập xác nhận **mỗi số tiền thiếu nằm trong [0, 500.000] VND**, tổng 10 đơn nằm trong:

```text
Cận dưới = 1.460.000 + 3 × 0       = 1.460.000 VND
Cận trên = 1.460.000 + 3 × 500.000 = 2.960.000 VND
```

Khoảng này là **biên xác định từ giả định giới hạn giá trị**, không phải khoảng tin cậy 95%. Nếu **không có** giới hạn trên đáng tin, chỉ biết tiền không âm thì không thể đưa ra cận trên hữu hạn từ những dữ liệu đã thấy. Ví dụ nêu cận 500.000 **chỉ là giả định minh họa**, không suy từ số lớn nhất quan sát được là 400.000.

## 8. Mã Python kiểm tra và so sánh phương án

Đoạn mã dưới đây tạo đúng **10 đơn giả định**, dùng `pandas` để đo tỷ lệ thiếu theo kênh và giữ nguyên cột tiền gốc. Đây là **mã minh họa để người học chạy**, không phải tuyên bố đã thực thi trong quá trình viết bài.

```python
import pandas as pd

orders = pd.DataFrame(
    [
        ("O101", "Organic", 100000),
        ("O102", "Organic", 120000),
        ("O103", "Organic", None),
        ("O104", "Organic", 160000),
        ("O105", "Organic", 180000),
        ("P201", "Paid", 200000),
        ("P202", "Paid", None),
        ("P203", "Paid", 300000),
        ("P204", "Paid", None),
        ("P205", "Paid", 400000),
    ],
    columns=["order_id", "channel", "amount_vnd"],
)

# Giá trị None được biểu diễn là NaN trong cột số.
orders["amount_vnd"] = pd.to_numeric(orders["amount_vnd"], errors="raise")
orders["amount_was_missing"] = orders["amount_vnd"].isna()

assert orders["order_id"].is_unique
assert len(orders) == 10
assert int(orders["amount_was_missing"].sum()) == 3
assert orders["amount_vnd"].dropna().ge(0).all()

missing_by_channel = orders.groupby("channel").agg(
    total_orders=("order_id", "size"),
    missing_orders=("amount_was_missing", "sum"),
)
missing_by_channel["missing_rate"] = (
    missing_by_channel["missing_orders"]
    / missing_by_channel["total_orders"]
)
print(missing_by_channel)
# Organic: 1/5 = 20%; Paid: 2/5 = 40%.

# Tổng tiền đã quan sát, KHÔNG phải tổng doanh thu toàn bộ 10 đơn.
observed = orders.loc[orders["amount_vnd"].notna()]
observed_total = int(observed["amount_vnd"].sum())
observed_mean = observed["amount_vnd"].mean()
assert len(observed) == 7
assert observed_total == 1460000
assert round(observed_mean, 2) == 208571.43

# Phương án minh họa 1: dùng một trung vị toàn mẫu.
overall_median = orders["amount_vnd"].median()
overall_filled = orders["amount_vnd"].fillna(overall_median)
assert overall_median == 180000
assert int(overall_filled.sum()) == 2000000

# Phương án minh họa 2: dùng trung vị riêng cho từng kênh.
channel_medians = (
    orders.groupby("channel")["amount_vnd"].transform("median")
)
orders["amount_imputed_vnd"] = orders["amount_vnd"].fillna(channel_medians)
assert orders["amount_imputed_vnd"].notna().all()
assert int(orders["amount_imputed_vnd"].sum()) == 2200000
assert orders.loc[
    orders["order_id"].eq("O103"), "amount_imputed_vnd"
].iloc[0] == 140000
assert orders.loc[
    orders["order_id"].eq("P202"), "amount_imputed_vnd"
].iloc[0] == 300000

print("Tổng đã quan sát:", observed_total)            # 1460000
print("Kịch bản trung vị chung:", int(overall_filled.sum()))  # 2000000
print("Kịch bản theo kênh:", int(orders["amount_imputed_vnd"].sum()))
# 2200000. Các giá trị điền khuyết là ƯỚC LƯỢNG.
```

### Những kiểm tra code chưa thể thay thế

- `pd.to_numeric(errors="raise")` kiểm tra khả năng chuyển sang số nhưng **không** tự phát hiện sai đơn vị tiền hoặc giao dịch thiếu cả dòng.
- Nếu dữ liệu CSV dùng `"1.200,50"` theo dấu thập phân tiếng Việt, cần chuẩn hóa theo hợp đồng nhập dữ liệu; không tự chuyển chuỗi sai rồi tạo `NaN` bằng `errors="coerce"` mà không lưu số lượng lỗi.
- `groupby(...).transform("median")` trong ví dụ học dùng **cùng mẫu để tính và minh họa kịch bản**, không có tập đánh giá ngoài. Khi xây mô hình dự báo, **chỉ học giá trị điền khuyết trên tập train**, rồi áp đúng tham số ấy cho validation/test. Không tính lại median trên cả tập train + test, vì đó là **rò rỉ dữ liệu (data leakage)**.
- Nếu dùng kênh để điền, phải có quy tắc khi tập test có **kênh mới chưa thấy trong train**; có thể dùng fallback được thiết kế từ train và đánh dấu ngoại lệ, không bỏ qua âm thầm.
- Muốn so sai số phương pháp điền khuyết trong nghiên cứu, có thể **giấu có kiểm soát** một phần giá trị đã biết thuộc tập train rồi kiểm tra độ lệch dự đoán; nhưng kết quả này **không chứng minh** phương pháp đúng cho giá trị thật bị thiếu khi cơ chế thiếu khác.

## 9. Cây quyết định: bỏ, điền hay mô hình hóa?

| Câu hỏi cần quyết định | Cách tiếp cận nên ưu tiên | Điều kiện phải công bố |
|:--|:--|:--|
| Có thể lấy lại giá trị đúng từ nguồn không? | **Sửa nguồn/nhập bù/đối soát** trước các phép thay thế. | Dấu vết thay đổi và mốc snapshot. |
| Giá trị vốn **không áp dụng** hoặc thực sự bằng 0? | Giữ nhãn `not_applicable` hoặc 0 **nếu nghiệp vụ xác nhận**. | Không trộn với `unknown`. |
| Chỉ mô tả riêng **nhóm có đủ thông tin**? | Dùng complete-case với mẫu số rõ ràng. | Không suy rộng ngoài nhóm quan sát nếu thiếu có chọn lọc. |
| Cần tạo đặc trưng đầu vào cho mô hình dự đoán? | Có thể điền theo train, kèm cờ thiếu và đánh giá cross-validation. | Chống leakage, kiểm tra hiệu năng theo nhóm và mức độ ổn định. |
| Cần ước lượng tổng thể từ mẫu bị thiếu theo X? | Cân nhắc imputation/IPW/multiple imputation theo MAR với giả định được biện hộ. | Độ phủ, tính dương, mô hình, phương sai và độ nhạy. |
| Nghi MNAR hoặc không có dữ liệu để nhận diện cơ chế thiếu? | Phân tích kịch bản, cận/biên có điều kiện, xin bổ sung dữ liệu. | Trình bày kết luận phụ thuộc giả định nào và khi nào không thể kết luận. |
| Phải công bố KPI tài chính cuối kỳ? | **Không dùng doanh thu điền khuyết làm số đã xác nhận**; đối soát và chốt nguồn. | Nếu báo tạm, tách số quan sát và phần ước lượng, gắn nhãn sơ bộ. |

Không có phương pháp “tốt nhất” đúng cho mọi cột. Lựa chọn phụ thuộc **mục tiêu phân tích, cơ chế thiếu, chi phí sai lệch và bằng chứng có sẵn**.

## 10. Quy trình triển khai có kiểm soát

Một pipeline làm sạch đáng tin nên thực hiện theo thứ tự:

1. **Kiểm kê dữ liệu thiếu:** số dòng, tỷ lệ theo từng cột và từng nhóm; phân biệt `NA`, chuỗi rỗng, mã `-999` được quy ước là thiếu, giá trị 0 hợp lệ và bản ghi không tồn tại. Mã quy ước phải được xác nhận từ metadata nguồn.
2. **Kiểm tra grain và nguồn gốc:** các khóa có trùng không, có bị mất dòng do JOIN, lọc trạng thái, nạp trễ hoặc sai thời gian? Không bắt đầu bằng `fillna`.
3. **Tìm mẫu hình thiếu:** theo ngày, thiết bị, kênh, phân khúc, phương thức thanh toán; kiểm tra sự thay đổi sau các lần triển khai hệ thống.
4. **Xác định KPI và loại rủi ro:** thiếu tiền, thiếu nhãn chuyển đổi và thiếu thông tin mô tả khách hàng có tác động khác nhau. Dùng mức độ tin cậy phù hợp với quyết định.
5. **So các phương án có căn cứ:** số quan sát, complete-case, trung vị có điều kiện, mô hình ước lượng, kịch bản nhạy cảm. **Không chọn cách chỉ vì nó cho KPI đẹp nhất.**
6. **Tách dữ liệu train/validation/test nếu có dự báo:** mọi thống kê điền khuyết, mô hình hoặc lựa chọn đặc trưng phải được fit **bên trong tập train của mỗi fold**, sau đó áp lên tập validation/test.
7. **Giữ cột gốc và nhật ký biến đổi:** cột cờ thiếu, phương pháp, tham số, phiên bản mã, danh sách ngoại lệ, nguồn và mốc `as_of`.
8. **Báo cáo phạm vi kết luận:** tỷ lệ thiếu, giả định MCAR/MAR/MNAR (nếu áp dụng), chênh giữa các kịch bản và lý do dữ liệu chưa thể coi là hoàn tất.

### Khi dùng R thay Python

Trong R, `is.na(x)` nhận diện giá trị thiếu; `sum(is.na(x))` đếm số thiếu; `complete.cases(df)` tìm các dòng có dữ liệu đầy đủ trên các cột đang xét. Có thể nhóm theo `channel` bằng `dplyr` để tính median của phần đã quan sát (`median(x, na.rm = TRUE)`), rồi điền vào một **cột mới**. Với suy luận nhiều lần điền khuyết, có thể tham khảo các thư viện chuyên dụng như `mice`, nhưng cần đánh giá **giả định và cách gộp bất định**, không chỉ gọi hàm cho dữ liệu hết `NA`.

## 11. Bài tập tự kiểm tra

**Tình huống độc lập với bảng 10 đơn ở trên:** có **6 đơn completed**, ba đơn thuộc Web và ba đơn thuộc App. `amount_vnd` là số tiền đơn nếu đã ghi nhận:

| order_id | channel | amount_vnd |
|:--|:--|--:|
| W01 | Web | 100.000 |
| W02 | Web | NA |
| W03 | Web | 200.000 |
| A01 | App | 300.000 |
| A02 | App | NA |
| A03 | App | NA |

Giả định đơn tồn tại và khóa hợp lệ, tiền thật không âm, không có thêm thông tin đối soát giá trị thiếu. **Không dùng dữ liệu của ví dụ trước** để điền vào bài tập này.

Hãy trả lời trước khi xem đáp án:

1. Tổng đơn, số đơn có tiền, tỷ lệ thiếu toàn bộ và tỷ lệ thiếu theo từng kênh là bao nhiêu?
2. Tổng tiền đã biết và trung bình **trên các đơn có tiền** là bao nhiêu? Có được gọi tổng đó là doanh thu hoàn chỉnh cho 6 đơn không?
3. Nếu điền mỗi giá trị thiếu bằng **trung vị chung** của những số đã biết, tổng giả định là bao nhiêu?
4. Nếu điền bằng **trung vị theo kênh**, tổng giả định là bao nhiêu? Hai cách chênh nhau bao nhiêu?
5. Nêu hai điều kiện/kiểm tra cần làm trước khi sử dụng một trong các tổng sau điền trong quyết định kinh doanh.

### Đáp án tự đối chiếu

1. **6 đơn**, **3 đơn có tiền**, **3 thiếu → 50%** toàn bộ. Web thiếu **1/3 = 33,33%**; App thiếu **2/3 = 66,67%**.
2. Tổng tiền đã biết = `100.000 + 200.000 + 300.000 = 600.000 VND`. Trung bình trên 3 đơn có tiền là **200.000 VND/đơn quan sát**. **Không** thể gọi 600.000 VND là tổng doanh thu thực của toàn bộ 6 đơn.
3. Trung vị chung của `[100.000, 200.000, 300.000]` là **200.000 VND**. Điền 3 giá trị thiếu: `600.000 + 3 × 200.000 = 1.200.000 VND`.
4. Web có hai giá trị `100.000` và `200.000` nên trung vị **150.000 VND**. App chỉ có `300.000` nên trung vị **300.000 VND**. Tổng kịch bản nhóm: `600.000 + 150.000 + 2 × 300.000 = 1.350.000 VND`; cao hơn cách dùng trung vị chung **150.000 VND**. App chỉ có **một giá trị quan sát**, nên ước lượng trung vị nhóm rất mong manh.
5. Ví dụ: (a) **truy vết nguồn để lấy đúng ba giá trị thiếu** và kiểm tra dữ liệu đến muộn; (b) kiểm tra mức thiếu theo kênh, tính đại diện và giả định cơ chế thiếu, làm phân tích độ nhạy. Nếu chỉ sử dụng kịch bản điền khuyết, **phải ghi rõ đó là ước lượng**, không công bố như doanh thu quyết toán.

## 12. Ghi nhớ

**“Thiếu” không có nghĩa là “bằng 0”, “không áp dụng” hay “có thể bỏ mà không ảnh hưởng”.** Bỏ dòng thay đổi tập được phân tích; điền trung vị đưa giả định vào dữ liệu và thường làm giảm biến thiên; mô hình hóa cần giả định về cơ chế thiếu và phải thể hiện độ bất định. Trong DATA_ANALYTICS, hãy **đo tỷ lệ thiếu, xác định grain, đối soát nguồn, giữ dữ liệu gốc và so sánh độ nhạy giữa các phương án** trước khi sử dụng kết quả để khám phá, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm hoặc dự báo.
