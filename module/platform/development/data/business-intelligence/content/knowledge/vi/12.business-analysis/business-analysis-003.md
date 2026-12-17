# Phân tích đóng góp, cơ cấu và các yếu tố tạo tăng trưởng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **tỷ trọng trong tổng (cơ cấu)**, **đóng góp vào biến động**, **tốc độ tăng trưởng riêng của nhóm** và **đóng góp vào tốc độ tăng trưởng chung**.
2. Tính mức tăng tuyệt đối, tăng trưởng %, thay đổi tỷ trọng theo **điểm phần trăm (percentage point)**; giải thích đúng các đóng góp âm hoặc vượt 100%.
3. Phân rã biến động doanh thu thành **tác động sản lượng và giá**, mở rộng thành **quy mô – cơ cấu – giá** theo quy ước phân rã được công bố.
4. Nhận diện các sai lệch do bộ lọc, mức hạt, kỳ so sánh, nhóm sản phẩm thay đổi, dữ liệu hoàn/hủy và số liệu đến muộn.
5. Xây bảng đối soát, gợi ý hướng điều tra và truyền đạt kết luận có điều kiện trên Excel, Power BI, Tableau hoặc Looker.

## 1. Câu hỏi kinh doanh đằng sau ba kiểu phân tích

Một nhà quản lý nói: *“Doanh thu toàn công ty tăng 15%, vậy tăng từ đâu và có bền vững không?”* Con số tăng trưởng chung chưa đủ để đưa ra quyết định. Cần tách ít nhất ba câu hỏi:

| Góc nhìn | Câu hỏi | Ví dụ đầu ra |
|---|---|---|
| **Đóng góp (contribution)** | Nhóm sản phẩm/cửa hàng nào làm tổng doanh thu tăng hoặc giảm bao nhiêu? | Sản phẩm C đóng góp +11,5 triệu, trong khi B kéo giảm −6,6 triệu |
| **Cơ cấu (composition/mix)** | Phần doanh thu của mỗi nhóm chiếm bao nhiêu trong tổng, và tỷ trọng dịch chuyển thế nào? | Tỷ trọng B giảm từ 37,50% còn 23,48% |
| **Yếu tố tạo tăng trưởng (growth drivers)** | Doanh thu đổi vì bán nhiều/ít đơn vị hơn, giá bán thực thu khác đi, hay tỷ lệ sản phẩm cao/thấp giá thay đổi? | Sản lượng, mức giá thực thu và cơ cấu mỗi yếu tố tạo ra một phần chênh lệch |

Đây là nội dung của **phân tích kinh doanh trong BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, lập mô hình dữ liệu và dùng báo cáo để hiểu *cái gì thay đổi*, *thành phần nào liên quan* và *nên kiểm tra hành động nào tiếp theo*. Mục đích không chỉ tạo biểu đồ đẹp, mà hỗ trợ quyết định có căn cứ bằng dữ liệu đã đối soát.

**Phân biệt kết quả và nguyên nhân:** việc doanh thu sản phẩm C tăng cùng thời điểm chạy một chiến dịch không chứng minh chiến dịch **gây ra** mức tăng. Phân rã số học mô tả nguồn đóng góp và mối quan hệ kế toán; việc khẳng định tác động nhân quả cần thêm bằng chứng về giá, nhu cầu, kênh, cạnh tranh, thời vụ hoặc thiết kế đánh giá phù hợp.

## 2. Chuẩn bị một kỳ so sánh nhất quán

Trước khi tính tỷ trọng hoặc tăng trưởng, cần chốt **hợp đồng phân tích**:

| Thành phần | Cần thống nhất | Rủi ro khi bỏ qua |
|---|---|---|
| **Chỉ số gốc** | Doanh thu thuần hay doanh thu gộp, theo đặt hàng, giao hàng hay hạch toán? | Các nhóm so sánh số khác định nghĩa |
| **Đơn vị** | VND, triệu VND; số lượng chiếc, kg hay thùng | Cộng các đại lượng không tương thích |
| **Kỳ thời gian** | Kỳ gốc và kỳ hiện tại; giờ chốt; số ngày tương ứng; múi giờ | Kỳ hiện tại thiếu ngày làm tăng trưởng thấp giả |
| **Phạm vi** | Cửa hàng, kênh, vùng, nhóm khách, trạng thái đơn, hàng hoàn | Mẫu số và tử số thuộc tập khác nhau |
| **Mức hạt** | Một dòng giao dịch, một dòng sản phẩm, một ngày/cửa hàng/SKU | JOIN một-nhiều làm nhân bản doanh thu |
| **Phân nhóm** | SKU, nhóm hàng, phiên bản phân loại, sản phẩm mới/ngừng bán | Tăng trưởng do đổi nhóm chứ không do doanh thu thực |
| **Độ đầy đủ** | Kỳ chốt hay chưa; hoàn trả và sự kiện đến muộn tính vào ngày nào | Lệch số giữa các lần mở báo cáo |
| **Mục đích quyết định** | Muốn bảo vệ doanh thu, tăng lợi nhuận hay điều phối nguồn lực? | Chỉ nhìn doanh thu mà bỏ qua giá vốn/biên lợi nhuận |

Ví dụ: nếu so tháng 11 đủ 30 ngày với tháng 12 mới có 10 ngày, phần trăm tăng trưởng theo tháng không trả lời cùng câu hỏi như tăng trưởng **cùng số ngày đã trôi qua**. Chỉ so các kỳ tương đương hoặc nêu rõ kết quả là **lũy kế tới ngày**, không tự ngoại suy phần tháng còn lại.

## 3. Bộ dữ liệu xuyên suốt: ba sản phẩm qua hai kỳ

Giả sử một doanh nghiệp bán ba nhóm sản phẩm **A, B, C** trong hai kỳ so sánh **K0 (kỳ gốc)** và **K1 (kỳ hiện tại)**. Dữ liệu **giả định**, chỉ dùng để thực hành:

- K0 và K1 có cùng thời lượng và chính sách ghi nhận doanh thu; tất cả giao dịch thuộc phạm vi đã chốt, không thiếu hay nhân bản.
- Số lượng là **chiếc**, cùng cách đo giữa các nhóm; không có sản phẩm mới hoặc mất hẳn.
- **Giá thực thu bình quân** là doanh thu thuần trên một chiếc, đã phản ánh chính sách giá/chiết khấu trong kỳ; đơn vị **nghìn VND/chiếc**. Không suy đây là giá niêm yết cố định.
- **Doanh thu thuần** được ghi bằng **triệu VND**. Mối quan hệ: `Doanh thu (triệu VND) = Số chiếc × Giá thực thu (nghìn VND) / 1.000`.

| Sản phẩm | SL K0 (chiếc) | Giá K0 (nghìn VND) | Doanh thu K0 (triệu VND) | SL K1 (chiếc) | Giá K1 (nghìn VND) | Doanh thu K1 (triệu VND) |
|---|---:|---:|---:|---:|---:|---:|
| **A** | 100 | 200 | **20,0** | 120 | 210 | **25,2** |
| **B** | 80 | 300 | **24,0** | 60 | 290 | **17,4** |
| **C** | 50 | 400 | **20,0** | 75 | 420 | **31,5** |
| **Tổng** | **230** | — | **64,0** | **255** | — | **74,1** |

Các phép tính tự kiểm tra: A K1 = 120 × 210 / 1.000 = **25,2 triệu**; B K1 = 60 × 290 / 1.000 = **17,4 triệu**; C K1 = 75 × 420 / 1.000 = **31,5 triệu**.

Toàn công ty:

~~~text
Doanh thu K0                = 20,0 + 24,0 + 20,0 = 64,0 triệu VND
Doanh thu K1                = 25,2 + 17,4 + 31,5 = 74,1 triệu VND
Mức thay đổi tuyệt đối      = 74,1 - 64,0        = 10,1 triệu VND
Tăng trưởng tương đối       = 10,1 / 64,0 * 100% = 15,78125% ≈ 15,78%
~~~

**Mẫu số của tăng trưởng** là doanh thu kỳ gốc. Chỉ khi đã thống nhất K0, K1 và cùng phạm vi thì câu “tăng 15,78%” mới có ý nghĩa.

## 4. Phân tích cơ cấu: một nhóm chiếm bao nhiêu trong tổng?

### 4.1. Công thức tỷ trọng

~~~text
Tỷ trọng nhóm i tại kỳ t (%) = Doanh thu nhóm i tại kỳ t
                              / Tổng doanh thu cùng phạm vi tại kỳ t * 100%

Thay đổi tỷ trọng (điểm %)  = Tỷ trọng K1 - Tỷ trọng K0
~~~

**Mẫu số phải thuộc cùng kỳ và cùng bộ lọc với tử số**. Ví dụ tỷ trọng A trong doanh thu toàn công ty K0 là `20/64 = 31,25%`, còn trong K1 là `25,2/74,1 ≈ 34,01%`.

| Sản phẩm | Tỷ trọng K0 | Tỷ trọng K1 | Dịch chuyển cơ cấu |
|---|---:|---:|---:|
| A | **31,25%** | **34,01%** | **+2,76 điểm %** |
| B | **37,50%** | **23,48%** | **−14,02 điểm %** |
| C | **31,25%** | **42,51%** | **+11,26 điểm %** |
| **Tổng** | **100,00%** | **100,00%** | **0,00 điểm %** |

**Diễn giải đúng:** tỷ trọng C tăng **11,26 điểm phần trăm**, không phải “tăng 11,26%”. Nếu cần nói **tỷ lệ tăng tương đối của chính tỷ trọng**, phải dùng công thức `(42,51% − 31,25%) / 31,25%`, cho khoảng **36,03%**; đây là một câu hỏi khác.

Một nhóm có thể **tăng doanh thu nhưng giảm tỷ trọng** nếu tổng tăng nhanh hơn nhóm. Ngược lại, tỷ trọng có thể tăng khi doanh thu nhóm đi ngang nhưng các nhóm khác giảm. Cơ cấu không tự trả lời câu hỏi “nhóm đó có lớn lên về giá trị tuyệt đối hay không”.

### 4.2. Lọc trong dashboard làm đổi ý nghĩa mẫu số

Giả sử trang báo cáo có slicer “Khu vực”, “Kênh”, “Sản phẩm”. Khi người dùng chọn khu vực miền Nam, tỷ trọng A có thể được hiểu là:

- **Trong miền Nam đang chọn:** doanh thu A tại miền Nam / tổng doanh thu miền Nam.
- **Trong toàn công ty:** doanh thu A tại miền Nam / tổng doanh thu cả nước.

Hai kết quả không tương đương. Phải ghi rõ mẫu số **giữ hay bỏ** bộ lọc nào. Đối với biểu đồ cơ cấu từng nhóm sản phẩm, mẫu số thường giữ lọc **kỳ, khu vực, kênh** nhưng bỏ lọc **nhóm sản phẩm của dòng đang tính**. Nếu người dùng chọn riêng A và B, cũng cần xác định mẫu số là **A+B được chọn** hay **A+B+C**.

Vì vậy, với Power BI, Tableau, Looker hoặc bảng tính Pivot, một tên như “% cơ cấu” chưa đủ; cần ghi **“% doanh thu trong tổng phạm vi đang chọn”** hay **“% doanh thu toàn công ty”**.

## 5. Phân tích đóng góp vào mức tăng ròng

### 5.1. Ba loại tỷ lệ thường bị gọi chung là “đóng góp”

Với sản phẩm i:

~~~text
Thay đổi doanh thu nhóm:    Delta_i = Doanh thu_i,K1 - Doanh thu_i,K0

Tăng trưởng riêng nhóm:     g_i = Delta_i / Doanh thu_i,K0 * 100%

Đóng góp vào tăng trưởng
chung (điểm %):             c_i = Delta_i / Tổng doanh thu K0 * 100%

Tỷ trọng trong MỨC THAY
ĐỔI RÒNG của tổng (%):       k_i = Delta_i / Delta_tổng * 100%
~~~

Các khái niệm trên cùng mô tả một biến động nhưng có **mẫu số khác nhau**:

- `g_i`: nhóm đó tăng/giảm bao nhiêu phần trăm **so với chính nhóm ở K0**.
- `c_i`: nhóm đó làm thay đổi **bao nhiêu điểm phần trăm** của tốc độ tăng trưởng chung so với quy mô toàn công ty K0.
- `k_i`: nhóm đó chiếm bao nhiêu phần trăm **chênh lệch ròng K1−K0**, nên có thể âm hoặc hơn 100%.

### 5.2. Bảng đóng góp

| Nhóm | K0 (triệu) | K1 (triệu) | Chênh lệch (triệu) | Tăng trưởng riêng | Đóng góp vào tăng trưởng chung | Tỷ trọng trong chênh lệch ròng |
|---|---:|---:|---:|---:|---:|---:|
| A | 20,0 | 25,2 | **+5,2** | **+26,00%** | **+8,13 điểm %** | **+51,49%** |
| B | 24,0 | 17,4 | **−6,6** | **−27,50%** | **−10,31 điểm %** | **−65,35%** |
| C | 20,0 | 31,5 | **+11,5** | **+57,50%** | **+17,97 điểm %** | **+113,86%** |
| **Tổng** | **64,0** | **74,1** | **+10,1** | **+15,78%** | **+15,78 điểm %** | **+100,00%** |

Khi làm tròn hai chữ số, cộng từng đóng góp theo điểm % có thể khác hàng tổng **0,01 điểm %**. Đối soát phải dựa trên **số chưa làm tròn**:

~~~text
Tăng trưởng chung chính xác
  = 5,2/64,0 + (-6,6)/64,0 + 11,5/64,0
  = 8,125% - 10,3125% + 17,96875%
  = 15,78125%.

Đóng góp vào thay đổi ròng
  = 5,2/10,1 + (-6,6)/10,1 + 11,5/10,1
  = 100%.
~~~

**Vì sao C đóng góp hơn 100% mức tăng ròng?** C tăng **11,5 triệu**, lớn hơn tổng tăng **10,1 triệu**, do B kéo giảm **6,6 triệu** và A bù thêm **5,2 triệu**. Con số 113,86% không phải lỗi phép tính; đó là **đóng góp dương bị bù trừ bởi đóng góp âm**.

**Không gắn nhãn “% đóng góp tăng trưởng” thiếu mẫu số**. Hãy đặt tên rõ “Đóng góp theo điểm % vào tăng trưởng chung” hoặc “% trong chênh lệch ròng”. Biểu đồ waterfall thường phù hợp để trình bày chênh lệch K0→K1, nhưng các cột cần lấy từ **giá trị chênh lệch tuyệt đối**, không từ các tỷ lệ phần trăm khác mẫu số.

### 5.3. Trường hợp không nên tính phần trăm

- **Tổng chênh lệch bằng 0:** `k_i = Delta_i / Delta_tổng` không xác định, dù các nhóm có thể tăng/giảm bù trừ mạnh. Trình bày **chênh lệch tuyệt đối** và nhóm tăng/giảm riêng.
- **Giá trị K0 của nhóm bằng 0:** tăng trưởng riêng `g_i` không xác định, không gắn “tăng vô hạn %”. Dùng nhãn **nhóm mới phát sinh**, giá trị K1 và mức tăng tuyệt đối.
- **Doanh thu bằng 0 hoặc âm do hoàn trả ròng:** tỷ lệ tăng trưởng có thể khó diễn giải. Cần xem định nghĩa chỉ số và tách trường hợp đặc biệt, không tự áp dụng công thức tỷ lệ như với số dương.
- **Nhóm thay đổi phân loại:** nếu chuyển SKU từ B sang C, cơ cấu và đóng góp theo nhóm có thể biến động mà tổng công ty không đổi. Cần có dữ liệu lịch sử hoặc quy tắc quy đổi danh mục nhất quán.

## 6. Phân rã tăng trưởng thành sản lượng và giá thực thu

### 6.1. Đồng nhất thức doanh thu

Với mỗi nhóm sản phẩm, giả sử số lượng và đơn giá có thể so sánh qua hai kỳ:

~~~text
R0_i = Q0_i * P0_i
R1_i = Q1_i * P1_i

R1_i - R0_i
    = (Q1_i - Q0_i) * P0_i
    + Q1_i * (P1_i - P0_i)
~~~

Trong đó:

- **Tác động sản lượng** `(Q1−Q0)×P0`: nếu giữ giá thực thu bình quân K0, việc đổi số chiếc làm doanh thu đổi bao nhiêu?
- **Tác động giá** `Q1×(P1−P0)`: với lượng bán K1, sự thay đổi giá thực thu bình quân giữa hai kỳ làm doanh thu đổi bao nhiêu?

Đây là **phương pháp thay thế liên hoàn theo thứ tự sản lượng trước, giá sau**. Có thể chọn thứ tự khác; khi cả Q và P đổi, phần tương tác được phân bổ khác nhau. Phải nêu rõ quy ước, không gọi đây là phép đo nhân quả tuyệt đối của chính sách giá. Trong tình huống mẫu, để chuyển từ nghìn đồng sang triệu đồng, chia mỗi thành phần cho **1.000**.

### 6.2. Kết quả cho từng nhóm

| Nhóm | Tác động SL: (Q1−Q0)×P0 / 1.000 | Tác động giá: Q1×(P1−P0) / 1.000 | Tổng thay đổi doanh thu |
|---|---:|---:|---:|
| A | (120−100)×200/1.000 = **+4,0** | 120×(210−200)/1.000 = **+1,2** | **+5,2** |
| B | (60−80)×300/1.000 = **−6,0** | 60×(290−300)/1.000 = **−0,6** | **−6,6** |
| C | (75−50)×400/1.000 = **+10,0** | 75×(420−400)/1.000 = **+1,5** | **+11,5** |
| **Tổng (triệu VND)** | **+8,0** | **+2,1** | **+10,1** |

Diễn giải thận trọng: trên các nhóm tương đương, **sự thay đổi số chiếc** giải thích +8,0 triệu theo giá K0 và **sự thay đổi giá thực thu bình quân** giải thích +2,1 triệu theo lượng K1. Phần giá thực thu có thể phản ánh giá niêm yết, giảm giá, điều khoản bán hoặc các thay đổi khác *bên trong chính nhóm sản phẩm*; không tự suy rằng bộ phận kinh doanh đã tăng bảng giá gây ra toàn bộ tác động.

Ở nhóm B, cả lượng và giá đều giảm. Vì vậy, thay vì thông báo mơ hồ “B đang giảm doanh thu”, nhà quản lý có thể điều tra riêng **mức giảm số lượng 20 chiếc** và **mức giảm giá thực thu 10 nghìn/chiếc**, sau đó mới tìm lý do nghiệp vụ.

### 6.3. Tại sao có nhiều cách phân bổ tương tác?

Một đồng nhất thức khác cũng chính xác:

~~~text
R1 - R0 = (Q1 - Q0) * P1 + Q0 * (P1 - P0)
~~~

Ở công thức này, thay đổi sản lượng được định giá theo **giá K1**, còn thay đổi giá được nhân với **lượng K0**. Hai cách phân rã đều cộng đúng mức chênh, nhưng phân bổ phần tương tác `(Q1−Q0)×(P1−P0)` khác nhau. Một số phương pháp dùng cách chia đều tương tác hoặc chỉ số chuẩn để tăng khả năng so sánh.

**Nguyên tắc:** chọn một phương pháp hợp với quyết định và tài liệu hóa, áp dụng nhất quán qua kỳ, không trộn số của hai phương pháp trong cùng waterfall. Đối với dữ liệu có SKU mới, SKU mất, lượng hoặc giá K0 bằng 0, cần thiết kế nhóm **“sản phẩm mới/ngừng bán/không đủ điều kiện phân rã”** thay vì tự tạo giá đối chứng không tồn tại.

## 7. Khi muốn tách riêng yếu tố cơ cấu: quy mô – mix – giá

Phân rã hai yếu tố ở mục 6 cho thấy lượng thay đổi theo từng nhóm, nhưng phần **“sản lượng” +8,0 triệu** đã chứa cả:

- Tổng số chiếc toàn công ty tăng từ 230 lên 255.
- Phân bố chiếc bán ra chuyển giữa nhóm giá thấp/cao: B giảm, C tăng.

Nếu câu hỏi quản trị cần tách hai ảnh hưởng này, đặt:

~~~text
T_t = tổng số chiếc bán ra kỳ t
s_i,t = Q_i,t / T_t                 (tỷ trọng số chiếc của nhóm i)
p_i,t = giá thực thu mỗi chiếc

R_t = T_t * SUM_i(s_i,t * p_i,t)
~~~

Với điều kiện toàn bộ sản phẩm đều đo bằng **đơn vị số lượng có thể so sánh**, danh mục nhóm cố định và có giá đối chứng ở cả hai kỳ, một phân rã **theo thứ tự quy mô → cơ cấu → giá** là:

~~~text
Tác động quy mô = (T1 - T0) * SUM_i(s_i,0 * p_i,0)
Tác động cơ cấu = T1 * SUM_i((s_i,1 - s_i,0) * p_i,0)
Tác động giá    = T1 * SUM_i(s_i,1 * (p_i,1 - p_i,0))

Tổng ba tác động = R1 - R0.
~~~

Trong ví dụ (đơn vị tiền ở các phép tính dưới đây là **triệu VND**):

~~~text
T0 = 100 + 80 + 50 = 230 chiếc
T1 = 120 + 60 + 75 = 255 chiếc

R0/T0 = 64,0 / 230 ≈ 0,27826087 triệu VND/chiếc

Giá trị lượng K1 theo giá từng nhóm K0:
  120*0,200 + 60*0,300 + 75*0,400
  = 24 + 18 + 30 = 72,0 triệu

Tác động quy mô = (255-230)*(64,0/230)
                 ≈ +6,95652 triệu

Tác động cơ cấu = 72,0 - 255*(64,0/230)
                 ≈ +1,04348 triệu

Tác động giá    = 120*(0,210-0,200)
                 + 60*(0,290-0,300)
                 + 75*(0,420-0,400)
                 = +2,10000 triệu

Tổng            ≈ 6,95652 + 1,04348 + 2,10000
                 = +10,10000 triệu VND.
~~~

Làm tròn hai chữ số cho waterfall: **quy mô +6,96 triệu**, **cơ cấu +1,04 triệu**, **giá +2,10 triệu**, tổng **+10,10 triệu**.

**Diễn giải:** với giá K0 cố định, tăng tổng số chiếc làm doanh thu cao hơn khoảng 6,96 triệu; thay đổi tỷ trọng số chiếc theo hướng nhóm có giá K0 cao hơn làm tăng thêm khoảng 1,04 triệu; thay đổi giá thực thu của các nhóm làm tăng 2,10 triệu. Đây là một **quy ước phân rã chính xác về mặt số học**, không khẳng định đã xác định tác động nhân quả thuần của từng quyết định.

### 7.1. “Cơ cấu doanh thu” và “cơ cấu sản lượng” không giống nhau

| Nhóm | Tỷ trọng chiếc K0 | Tỷ trọng chiếc K1 | Tỷ trọng doanh thu K0 | Tỷ trọng doanh thu K1 |
|---|---:|---:|---:|---:|
| A | 100/230 = **43,48%** | 120/255 = **47,06%** | **31,25%** | **34,01%** |
| B | 80/230 = **34,78%** | 60/255 = **23,53%** | **37,50%** | **23,48%** |
| C | 50/230 = **21,74%** | 75/255 = **29,41%** | **31,25%** | **42,51%** |

Tác động mix ở công thức ba yếu tố dựa trên **tỷ trọng số lượng**; còn cơ cấu dùng trong biểu đồ doanh thu là **tỷ trọng giá trị doanh thu**. Khi giá các nhóm khác nhau, hai loại tỷ trọng khác nhau ngay cả trong cùng một kỳ.

**Giới hạn thiết yếu:** nếu đang gộp gạo theo kg, vé dịch vụ theo lượt và máy móc theo chiếc, `T = tổng số lượng` không mang ý nghĩa kinh doanh chung. Không dùng phân rã quy mô–mix–giá ba yếu tố bằng tổng số lượng không đồng nhất. Có thể phân rã từng nhóm có đơn vị phù hợp, sử dụng chỉ số giá/lượng được thiết kế riêng, hoặc dừng ở phân rã đóng góp theo giá trị doanh thu.

## 8. Đi từ phát hiện sang câu hỏi hành động

Một phân tích có ích cho quyết định không dừng ở “C tăng mạnh, B giảm”. Nên thực hiện các bước:

1. **Xác định biến động đáng chú ý:** tổng tăng 15,78%, nhưng B giảm 6,6 triệu. C tăng 11,5 triệu, chiếm 42,51% doanh thu kỳ mới.
2. **Tách yếu tố có thể quan sát:** B giảm 20 chiếc và giảm 10 nghìn VND giá thực thu/chiếc; C tăng 25 chiếc và tăng 20 nghìn VND/chiếc.
3. **Khoanh vùng có kiểm soát:** xem B giảm tại cửa hàng/kênh/nhóm khách nào, trong ngày nào, SKU nào; kiểm tra có đổi danh mục hoặc hoàn trả dồn kỳ.
4. **Tìm giả thuyết có thể kiểm chứng:** hết hàng, đối thủ giảm giá, thay đổi chiết khấu, chiến dịch dừng, kênh bán chuyển dịch hoặc mùa vụ.
5. **Kiểm tra chỉ số bổ trợ:** số khách, số đơn, lượng khách quay lại, tồn kho, tỷ lệ hủy/hoàn, chi phí và biên lợi nhuận. Không quyết định tăng khuyến mại chỉ dựa trên doanh thu.
6. **Đề xuất hành động có người phụ trách:** ví dụ kiểm tra tồn kho B tại các cửa hàng có giảm sản lượng, xác minh chính sách giá, rồi theo dõi kết quả sau điều chỉnh.

Có thể trình bày trên dashboard theo ba lớp:

| Lớp | Thành phần báo cáo | Câu hỏi |
|---|---|---|
| Tổng quan | KPI doanh thu K0, K1, tăng trưởng % và trạng thái chốt kỳ | Công ty đang tăng hay giảm? |
| Phân rã | Waterfall giá trị chênh lệch, bảng đóng góp âm/dương và cơ cấu theo nhóm | Nhóm nào kéo lên hoặc kéo xuống? |
| Điều tra | Bộ lọc sản phẩm/kênh/cửa hàng, lượng và giá thực thu, drill-down tới chi tiết | Tín hiệu nào cần xác minh trước hành động? |

**Không đồng nhất “đóng góp doanh thu” với “đóng góp lợi nhuận”.** Chẳng hạn C có doanh thu tăng mạnh nhưng có thể biên gộp thấp nếu giá vốn hoặc khuyến mại tăng. Nếu mục tiêu là lợi nhuận, cần thêm dữ liệu giá vốn cùng mức hạt và cùng phạm vi để phân tích **lợi nhuận gộp = doanh thu thuần − giá vốn**, rồi mới kết luận.

## 9. Cách triển khai trong Excel, SQL và công cụ dashboard

### 9.1. Trong Excel

Với mỗi dòng sản phẩm trong một bảng tính, giả sử:

| Cột | Nội dung |
|---|---|
| B | Số lượng K0 |
| C | Giá K0 (nghìn VND) |
| D | Doanh thu K0 (triệu VND) |
| E | Số lượng K1 |
| F | Giá K1 (nghìn VND) |
| G | Doanh thu K1 (triệu VND) |

Một số công thức cho dòng 2:

~~~excel
D2 = B2*C2/1000
G2 = E2*F2/1000
H2 = G2-D2                        // chênh lệch triệu VND
I2 = IF(D2=0,NA(),H2/D2)          // tốc độ tăng trưởng riêng
J2 = IF(SUM($G$2:$G$4)=0,NA(),G2/SUM($G$2:$G$4))
K2 = (E2-B2)*C2/1000              // tác động số lượng
L2 = E2*(F2-C2)/1000              // tác động giá
~~~

Các ký hiệu `D2 =`, `G2 =` ở trên là **nhãn giải thích**, không phải chuỗi công thức nhập nguyên văn vào ô; tại ô D2 nhập `=B2*C2/1000`, tương tự những ô khác. Trong Excel thật, ghi chú cuối dòng bắt đầu bằng `//` **không thuộc cú pháp công thức**; bỏ chú thích khi sao chép. Đặt định dạng phần trăm cho I/J và dùng số chưa làm tròn để đối soát.

Nên đặt tên rõ ô tổng K0/K1, giữ đơn vị thống nhất và kiểm tra việc lọc PivotTable có khiến mẫu số “tổng đang chọn” thay đổi hay không. Bảng tỷ trọng nên tính từ **các giá trị đã tổng hợp**, không cộng tỷ trọng các dòng.

### 9.2. Trong SQL

Giả sử đã có bảng `mart_product_period` với **một dòng trên mỗi (period_key, product_id)**, mỗi dòng chứa `units` và `net_revenue_million`, cùng quy tắc tiền và cùng định danh sản phẩm ở hai kỳ. Truy vấn sau minh họa tính đóng góp, tỷ trọng và tăng trưởng; cú pháp có thể cần điều chỉnh theo hệ quản trị.

~~~sql
WITH by_product AS (
    SELECT
        product_id,
        SUM(CASE WHEN period_key = 'K0'
                 THEN net_revenue_million ELSE 0 END) AS revenue_k0,
        SUM(CASE WHEN period_key = 'K1'
                 THEN net_revenue_million ELSE 0 END) AS revenue_k1,
        SUM(CASE WHEN period_key = 'K0'
                 THEN units ELSE 0 END) AS units_k0,
        SUM(CASE WHEN period_key = 'K1'
                 THEN units ELSE 0 END) AS units_k1
    FROM mart_product_period
    WHERE period_key IN ('K0', 'K1')
    GROUP BY product_id
),
totals AS (
    SELECT
        product_id,
        revenue_k0,
        revenue_k1,
        units_k0,
        units_k1,
        SUM(revenue_k0) OVER () AS total_k0,
        SUM(revenue_k1) OVER () AS total_k1
    FROM by_product
)
SELECT
    product_id,
    revenue_k0,
    revenue_k1,
    revenue_k1 - revenue_k0 AS delta_revenue,
    100.0 * revenue_k1 / NULLIF(total_k1, 0)
        AS share_k1_pct,
    100.0 * (revenue_k1 - revenue_k0)
          / NULLIF(revenue_k0, 0)
        AS product_growth_pct,
    100.0 * (revenue_k1 - revenue_k0)
          / NULLIF(total_k0, 0)
        AS contribution_to_total_growth_pp,
    100.0 * (revenue_k1 - revenue_k0)
          / NULLIF(total_k1 - total_k0, 0)
        AS share_of_net_change_pct
FROM totals
ORDER BY product_id;
~~~

Truy vấn cố ý dùng `NULLIF` để tránh phép chia cho 0. **Không mặc nhiên thay NULL bằng 0%** khi kỳ gốc hoặc chênh lệch ròng bằng 0. Với dữ liệu thật, nếu một sản phẩm thiếu kỳ K0/K1, việc dùng `ELSE 0` chỉ đúng khi **không có giao dịch được xác nhận là doanh thu 0**, không phải khi pipeline thiếu dữ liệu; cần kiểm tra độ đầy đủ trước.

Để tính volume–price effect, có thể dùng kết quả ở CTE `by_product`, tính `price_k0 = revenue_k0/units_k0` và `price_k1 = revenue_k1/units_k1` với đơn vị **triệu VND/chiếc**:

~~~sql
-- Công thức tại từng dòng sản phẩm sau khi tính đúng units và giá:
-- volume_effect = (units_k1 - units_k0) * price_k0
-- price_effect  = units_k1 * (price_k1 - price_k0)
-- delta_revenue = volume_effect + price_effect
--
-- Chỉ áp dụng nếu lượng/giá đủ điều kiện và cùng đơn vị.
~~~

Nếu bảng nguồn đang ở cấp dòng sản phẩm giao dịch, hãy tổng hợp về `(kỳ, sản phẩm)` **trước** khi thực hiện các phép tính này. Đừng JOIN trực tiếp với bảng nhiều chiến dịch, nhiều sự kiện giao hàng hoặc dimension lịch sử theo khóa không duy nhất, vì SUM doanh thu có thể bị nhân bản.

### 9.3. Trong Power BI, Tableau hoặc Looker

Những nguyên tắc có thể chuyển giữa công cụ:

- Định nghĩa **measure tổng doanh thu K0/K1** với phạm vi thời gian nhất quán; không lấy tổng tỷ lệ của visual để suy ra KPI.
- Tạo measure `delta`, `growth`, `share`, `contribution_pp` từ những measure gốc; thể hiện **đơn vị và mẫu số** trong nhãn hoặc tooltip.
- Với tỷ trọng sản phẩm, cấu hình mẫu số có chủ đích: bỏ ngữ cảnh **nhóm sản phẩm** cần so sánh trong khi giữ các lọc thời gian, vùng, kênh thích hợp.
- Kiểm tra tổng khi drill-down, khi bật/tắt slicer, khi một nhóm không xuất hiện trong một kỳ và khi lọc dẫn tới mẫu số bằng 0.
- Waterfall dùng **chênh lệch giá trị**, biểu đồ cơ cấu dùng **giá trị nhóm chia tổng cùng kỳ**, biểu đồ driver dùng **thành phần phân rã khớp tổng**.

Các nền tảng khác nhau về cơ chế filter context, calculated field, join, relationship và cách tổng được tính. Vì vậy, định nghĩa nghiệp vụ và bộ số nghiệm thu phải được kiểm tra trên **công cụ thực tế**; không suy rằng một measure có cùng tên sẽ tự cho kết quả giống nhau.

## 10. Bộ kiểm tra nghiệm thu và các lỗi diễn giải phổ biến

| Điều kiện kiểm tra | Kết quả đúng trên dữ liệu mẫu |
|---|---|
| Tổng hai kỳ | K0 **64,0 triệu**, K1 **74,1 triệu** |
| Mức chênh và tăng trưởng | **+10,1 triệu**, **+15,78%** |
| Tổng tỷ trọng mỗi kỳ | **100%** trước làm tròn |
| Tổng thay đổi tỷ trọng | **0 điểm phần trăm** trước làm tròn |
| Tổng đóng góp vào tăng trưởng chung | **+15,78125 điểm %** trước làm tròn |
| Tổng chênh lệch theo nhóm | **+5,2 − 6,6 + 11,5 = +10,1 triệu** |
| Tổng volume–price hai yếu tố | **+8,0 + 2,1 = +10,1 triệu** |
| Tổng quy mô–mix–giá ba yếu tố | **+6,95652 + 1,04348 + 2,1 = +10,1 triệu** |
| Tổng share trong chênh lệch ròng | **100%**, có thể có nhóm âm hoặc lớn hơn 100% |
| Mẫu số bằng 0 / nhóm mới | Tỷ lệ không xác định; giải thích bằng mức chênh tuyệt đối hoặc nhóm riêng |

Những sai lầm cần tránh:

1. **Nhầm tăng trưởng với tỷ trọng.** C tăng 57,5% so với K0 nhưng chiếm 42,51% doanh thu K1; hai tỷ lệ không cùng nghĩa.
2. **Nhầm % với điểm %.** B giảm tỷ trọng 14,02 **điểm phần trăm**, không phải giảm 14,02% doanh thu.
3. **Cộng tỷ lệ thay cho cộng giá trị.** Tổng trưởng nhóm phải tính lại từ doanh thu K0/K1 hoặc từ mức chênh tuyệt đối đã đối soát.
4. **Bỏ đóng góp âm khi làm waterfall.** Làm vậy khiến tổng thay đổi không còn bằng số trên KPI.
5. **Gọi biến động giá thực thu là tác động tăng giá niêm yết.** Giá thực thu cũng thay đổi do chiết khấu, chương trình bán và cấu trúc bên trong nhóm.
6. **Cộng số lượng khác đơn vị trong phân rã mix.** Nếu nhóm đo bằng kg, chiếc và lượt, cần thay đổi phương pháp.
7. **So kỳ thiếu ngày hoặc chưa chốt với kỳ đầy đủ.** Phải dùng mốc tương ứng, cảnh báo dữ liệu cũ/chưa đủ.
8. **Thấy tương quan rồi kết luận nhân quả.** Chỉ coi các số trên là điểm xuất phát để đặt giả thuyết và kiểm chứng.
9. **Dùng taxonomy thay đổi để giải thích tăng trưởng thật.** Cần bảng ánh xạ danh mục và quy tắc phân loại qua kỳ.
10. **Bỏ qua lợi nhuận và rủi ro.** Tăng doanh thu nhờ hạ giá bán chưa chắc cải thiện lợi nhuận.

## 11. Bài thực hành: hai kênh bán hàng

Một doanh nghiệp giả định có hai kênh **Online** và **Cửa hàng**. Hai kỳ đều chốt đầy đủ, cùng thời lượng, một sản phẩm đồng nhất tính theo **chiếc**; doanh thu thuần tính theo triệu VND, giá thực thu theo **nghìn VND/chiếc**, không có hoàn trả trong bộ dữ liệu học tập này.

| Kênh | SL K0 | Giá K0 | Doanh thu K0 (triệu) | SL K1 | Giá K1 | Doanh thu K1 (triệu) |
|---|---:|---:|---:|---:|---:|---:|
| Online | 100 | 100 | **10,0** | 150 | 90 | **13,5** |
| Cửa hàng | 50 | 200 | **10,0** | 40 | 220 | **8,8** |
| **Tổng** | **150** | — | **20,0** | **190** | — | **22,3** |

Hãy tính và giải thích trước khi xem gợi ý:

1. Doanh thu tổng K0/K1, chênh lệch tuyệt đối và tăng trưởng % toàn doanh nghiệp.
2. Tăng trưởng riêng từng kênh; tỷ trọng doanh thu K0/K1 và dịch chuyển cơ cấu theo **điểm %**.
3. Mức đóng góp theo giá trị và **điểm % vào tăng trưởng chung**; kênh nào kéo giảm tổng?
4. Phân rã chênh lệch từng kênh thành **tác động số lượng theo giá K0** và **tác động giá theo lượng K1**, rồi đối soát tổng.
5. Nếu nhà quản lý kết luận *“Online tăng vì đã hạ giá”*, bạn sẽ phản biện và yêu cầu thêm bằng chứng gì?
6. Đề xuất hai phép kiểm tra để chắc chắn kết quả không bị nhân bản sau JOIN và không dùng sai kỳ khi đưa lên dashboard.

### Gợi ý tự đối chiếu

- Doanh thu tổng tăng từ **20,0 lên 22,3 triệu**; chênh **+2,3 triệu**, tăng trưởng **+11,50%**.
- Online tăng **3,5/10,0 = +35%**; Cửa hàng giảm **1,2/10,0 = −12%**. K0 mỗi kênh chiếm **50%**. K1 Online chiếm **13,5/22,3 ≈ 60,54%** (+10,54 điểm %), Cửa hàng **39,46%** (−10,54 điểm %).
- Đóng góp vào tăng trưởng chung: Online **+3,5/20 × 100 = +17,50 điểm %**, Cửa hàng **−1,2/20 × 100 = −6,00 điểm %**; tổng **+11,50 điểm %**. Tỷ trọng trong chênh lệch ròng lần lượt khoảng **+152,17%** và **−52,17%**.
- Online: sản lượng `(150−100)×100/1000 = +5,0 triệu`; giá `150×(90−100)/1000 = −1,5 triệu`; tổng **+3,5**. Cửa hàng: sản lượng `(40−50)×200/1000 = −2,0`; giá `40×(220−200)/1000 = +0,8`; tổng **−1,2**. Gộp cả hai: tác động lượng **+3,0**, giá **−0,7**, tổng **+2,3 triệu**.
- Giảm giá thực thu Online đóng góp **âm −1,5 triệu** theo phương pháp phân rã, trong khi lượng bán tăng đóng góp **+5,0 triệu**. Sự tăng lượng có thể liên quan giảm giá nhưng không được chứng minh bằng bảng số; cần thêm tồn kho, chiến dịch, lượt truy cập, tỷ lệ chuyển đổi, đối thủ hoặc một thiết kế đánh giá tác động.
- Kiểm tra khóa dòng fact duy nhất và tổng tiền **trước/sau JOIN**; kiểm tra kỳ chốt, vùng giờ và chỉ lấy các giao dịch hợp lệ có cùng định nghĩa doanh thu trong hai kỳ.

## Ghi nhớ

**Cơ cấu** cho biết mỗi nhóm chiếm bao nhiêu trong tổng; **đóng góp** cho biết nhóm tạo ra bao nhiêu phần thay đổi ròng; **phân rã yếu tố** giúp mô tả phần chênh gắn với sản lượng, giá thực thu và thay đổi tỷ trọng sản lượng. Mỗi phép tính chỉ đáng tin khi **mẫu số, kỳ, phạm vi, mức hạt, đơn vị và phương pháp phân rã** đã được thống nhất. Một phân tích BI tốt luôn đối soát các thành phần về tổng, nêu rõ giới hạn diễn giải và nối kết quả với câu hỏi tiếp theo cần kiểm chứng trước khi ra quyết định kinh doanh.
