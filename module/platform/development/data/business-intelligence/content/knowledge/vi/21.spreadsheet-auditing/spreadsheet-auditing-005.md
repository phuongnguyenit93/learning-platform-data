# Kiểm tra sai số làm tròn theo dòng và sau khi cộng toàn bộ giao dịch

Một bảng tính bán hàng có thể cho ra hai tổng tiền khác nhau dù mọi dòng đều dùng cùng một công thức tính giá. Nguyên nhân thường gặp là **thời điểm làm tròn**: làm tròn từng dòng trước khi cộng, hay giữ độ chính xác của từng dòng rồi mới làm tròn tổng. Cả hai cách đều có thể đúng về mặt tính toán, nhưng chúng trả lời **hai quy tắc nghiệp vụ khác nhau**. Nếu không xác định quy tắc được hệ thống nguồn áp dụng, người làm báo cáo có thể kết luận nhầm rằng dữ liệu bị thiếu hoặc tự sửa số để ép hai tổng bằng nhau.

Trong chương **Kiểm toán bảng tính** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn kiểm tra sai số làm tròn ở cấp dòng, hóa đơn và toàn kỳ; phân biệt **giá trị lưu trữ** với **định dạng hiển thị**; nhận diện khác biệt giữa Excel, Power Query và DAX; và xây dựng phép đối soát có thể giải thích được khi báo cáo được cập nhật.

> **Nguyên tắc:** Phải xác định **đơn vị tiền, độ chính xác đầu vào, cấp làm tròn và phương pháp làm tròn** trước khi so sánh tổng. Không thể kết luận một tổng là sai chỉ vì nó khác tổng được tính theo một cấp làm tròn khác.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **tổng các dòng đã làm tròn** có thể khác **tổng chính xác rồi mới làm tròn**.
2. Phân biệt làm tròn ở cấp **dòng hàng, hóa đơn, ngày/kỳ báo cáo** và chọn đúng cấp theo chính sách nghiệp vụ.
3. Dùng **ROUND, ROUNDUP, ROUNDDOWN** trong Excel và xác định tác động của số âm, số ở đúng điểm giữa.
4. Nhận biết sự khác nhau giữa làm tròn của **Excel, Power Query M và DAX**, tránh thay đổi số do chuyển công cụ.
5. Tạo bảng kiểm tra **số tiền trước/sau làm tròn, chênh lệch, số dòng bị ảnh hưởng và tổng chênh lệch**.
6. Đối soát kết quả theo cùng phạm vi, đơn vị, trạng thái và cấp tổng hợp trước khi công bố KPI.

## 2. Làm tròn là gì và tại sao phải kiểm toán?

**Làm tròn (rounding)** chuyển một giá trị có nhiều chữ số thập phân thành giá trị có ít chữ số hơn theo một quy tắc đã chọn. Ví dụ:

- 12.345,678 VND làm tròn đến **đồng nguyên** có thể thành 12.346 VND.
- 12.345,678 VND làm tròn đến **hai chữ số thập phân** thành 12.345,68 VND.
- 12.345,678 VND chỉ định dạng hiển thị **12.346** chưa chắc đã lưu giá trị 12.346 trong ô.

Trong báo cáo BI, chênh lệch có thể phát sinh khi:

- **Đơn giá × số lượng** tạo ra phần lẻ do giảm giá, chiết khấu hoặc phân bổ.
- Thuế, phí hoặc tỷ giá được tính ở từng dòng hoặc ở cấp hóa đơn.
- Một công cụ làm tròn **từng dòng**, công cụ khác làm tròn **sau khi cộng**.
- Dữ liệu được chuyển từ Excel sang Power Query, Data Model, DAX hoặc hệ thống kế toán với quy tắc midpoint khác nhau.
- Một báo cáo chỉ ẩn phần thập phân bằng định dạng số, còn công thức tổng vẫn cộng giá trị chưa làm tròn.

### 2.1. Ba cấp làm tròn cần phân biệt

| Cấp | Cách thực hiện | Ví dụ câu hỏi |
|---|---|---|
| **Cấp dòng (line-level)** | Tính và làm tròn từng dòng hàng, sau đó cộng các giá trị đã làm tròn. | Mỗi dòng hóa đơn phải ghi nhận số tiền nguyên VND như thế nào? |
| **Cấp hóa đơn/giao dịch (document-level)** | Cộng các dòng chưa làm tròn thuộc cùng hóa đơn, rồi làm tròn tổng hóa đơn. Sau đó cộng các hóa đơn đã làm tròn. | Tổng phải thu của từng hóa đơn là bao nhiêu? |
| **Cấp kỳ/báo cáo (aggregate-level)** | Cộng tất cả giá trị chưa làm tròn trong phạm vi kỳ, rồi làm tròn một lần. | Tổng tiền của toàn tháng sau khi cộng tất cả dòng là bao nhiêu? |

Ba kết quả **không nhất thiết bằng nhau**. Khi một hóa đơn có nhiều dòng, kết quả cấp dòng có thể khác cấp hóa đơn; kết quả cấp hóa đơn lại có thể khác tổng kỳ làm tròn một lần.

### 2.2. Quy tắc nghiệp vụ phải được xác nhận

Trước khi xây công thức, hãy hỏi:

1. **Đơn vị tiền nào?** VND nguyên, USD hai chữ số thập phân, hay tiền có độ chính xác khác?
2. **Đầu vào có độ chính xác bao nhiêu?** Đơn giá gốc, tỷ giá, phần trăm giảm, thuế suất được lưu bao nhiêu chữ số?
3. **Làm tròn ở đâu?** Từng dòng hàng, từng hóa đơn, từng lần thanh toán, từng ngày hay chỉ tổng kỳ?
4. **Làm tròn theo cách nào?** Làm tròn gần nhất, luôn lên, luôn xuống, midpoint away-from-zero hay ties-to-even?
5. **Có quy tắc riêng theo loại giao dịch không?** Hàng hoàn, chiết khấu, thuế, ngoại tệ, phí hoặc bút toán điều chỉnh có thể cần cách tính riêng.
6. **Nguồn nào có thẩm quyền?** Hệ thống đơn hàng, hóa đơn, kế toán hay hợp đồng KPI đã phê duyệt?

Không tự chọn cấp làm tròn chỉ vì cách đó tạo ra một tổng “đẹp” hoặc khớp với một file khác. Người sở hữu KPI/tài chính cần xác nhận quy tắc chính thức.

## 3. Bộ dữ liệu minh họa: năm giao dịch có phần lẻ 0,5 VND

Giả sử có năm giao dịch độc lập. Mỗi dòng trong bảng là **một giao dịch một dòng hàng**, tiền tệ là **VND**, không có thuế hoặc phí khác. Giá trị giảm giá được lưu dưới dạng phần trăm số học; mọi dữ liệu đều là **giả định để học**, không phải giao dịch thực.

| MaDong | MaGiaoDich | TienGocVND | GiamGiaPct | TienChinhXacVND |
|---|---|---:|---:|---:|
| D01 | GD001 | 1.115 | 10% | **1.003,5** |
| D02 | GD002 | 1.115 | 10% | **1.003,5** |
| D03 | GD003 | 1.115 | 10% | **1.003,5** |
| D04 | GD004 | 1.115 | 10% | **1.003,5** |
| D05 | GD005 | 1.115 | 10% | **1.003,5** |
| **Tổng** | **5 giao dịch** | **5.575** | — | **5.017,5** |

**Công thức giá trị chính xác:**

~~~text
TienChinhXac = TienGoc × (1 - GiamGiaPct)
~~~

Mỗi dòng:

~~~text
1.115 × (1 - 10%) = 1.003,5 VND
~~~

Để minh họa quy tắc **làm tròn đến VND nguyên theo midpoint away-from-zero**, từng dòng thành **1.004 VND**. Tổng của năm dòng đã làm tròn là **5.020 VND**.

Nếu giữ độ chính xác và cộng trước:

~~~text
5 × 1.003,5 = 5.017,5 VND
ROUND(5.017,5; 0) = 5.018 VND
~~~

**Chênh lệch giữa hai cách là 2 VND:**

~~~text
5.020 - 5.018 = 2 VND
~~~

Đây là **chênh lệch do cấp làm tròn**, không tự động là lỗi cộng. Theo quy tắc làm tròn từng dòng, 5.020 VND là tổng hợp lệ; theo quy tắc chỉ làm tròn tổng, 5.018 VND là kết quả hợp lệ. Muốn kết luận số nào phải được ghi nhận, cần biết chính sách của giao dịch nguồn.

### 3.1. Bảng phân rã phần chênh lệch

| Đại lượng | Giá trị |
|---|---:|
| Tổng chính xác chưa làm tròn | **5.017,5 VND** |
| Tổng làm tròn từng dòng | **5.020 VND** |
| Điều chỉnh làm tròn ở từng dòng | **+0,5 VND × 5 = +2,5 VND** |
| Tổng chính xác làm tròn một lần | **5.018 VND** |
| Điều chỉnh làm tròn ở cấp tổng | **+0,5 VND** |
| Chênh lệch hai kết quả đã làm tròn | **+2 VND** |

Không nhầm **2,5 VND điều chỉnh cộng dồn ở cấp dòng** với **2 VND chênh lệch giữa hai tổng đã làm tròn**. Hai số đo hai phép so sánh khác nhau.

### 3.2. Ví dụ một hóa đơn có nhiều dòng

Giả sử một hóa đơn có hai dòng, mỗi dòng có số tiền chính xác **1.002,5 VND**:

| Dòng | Tiền chính xác | Làm tròn từng dòng đến 0 chữ số |
|---|---:|---:|
| D01 | 1.002,5 | 1.003 |
| D02 | 1.002,5 | 1.003 |
| **Tổng** | **2.005,0** | **2.006** |

- **Theo dòng:** 1.003 + 1.003 = **2.006 VND**.
- **Theo hóa đơn:** ROUND(1.002,5 + 1.002,5; 0) = ROUND(2.005; 0) = **2.005 VND**.

Nếu chính sách yêu cầu ghi nhận tổng tiền **mỗi hóa đơn**, kết quả 2.005 VND là số cần đối soát; nếu hệ thống xác định số tiền cho từng dòng rồi cộng, kết quả 2.006 VND có thể là số chính thức. Không được tự lấy một trong hai làm chuẩn khi chưa xác nhận quy tắc.

## 4. ROUND trong Excel: giá trị tính toán khác định dạng hiển thị

### 4.1. Công thức ROUND

Cú pháp:

~~~excel
=ROUND(number, num_digits)
~~~

- **number:** số cần làm tròn.
- **num_digits:** số chữ số muốn giữ. **0** là số nguyên; **2** là hai chữ số thập phân; **-2** là làm tròn đến hàng trăm.

Với Excel, khi giá trị nằm đúng giữa hai mức, **ROUND làm tròn ra xa 0**:

| Công thức | Kết quả | Giải thích |
|---|---:|---|
| =ROUND(1003.5,0) | **1004** | 0,5 được làm tròn ra xa 0. |
| =ROUND(1003.49,0) | **1003** | Phần lẻ nhỏ hơn 0,5. |
| =ROUND(-1003.5,0) | **-1004** | Số âm cũng làm tròn ra xa 0. |
| =ROUND(1234.567,2) | **1234,57** | Giữ hai chữ số thập phân. |
| =ROUND(1234.567,-2) | **1200** | Làm tròn đến hàng trăm. |

**Lưu ý thiết lập vùng:** Công thức dùng tên hàm tiếng Anh và dấu phẩy ngăn cách đối số. Một số Excel theo thiết lập vùng dùng dấu chấm phẩy; hãy thay dấu phân cách theo cấu hình máy. Dấu thập phân hiển thị cũng có thể là dấu phẩy hoặc dấu chấm.

### 4.2. Tạo cột tính và cột làm tròn trong Excel Table

Giả sử Excel Table tên **tblGiaoDich** có các cột **MaDong**, **TienGocVND**, **GiamGiaPct**. Thêm hai calculated columns:

**TienChinhXacVND**

~~~excel
=[@TienGocVND]*(1-[@GiamGiaPct])
~~~

**TienLamTronTheoDongVND**

~~~excel
=ROUND([@TienChinhXacVND],0)
~~~

Khi công thức được áp dụng đúng cho cả cột, mỗi dòng có cả **giá trị trước làm tròn** và **giá trị sau làm tròn**. Giữ cả hai giúp người kiểm toán giải thích được phần chênh, thay vì chỉ nhìn số cuối.

### 4.3. Tổng hai cách làm tròn

Đặt các công thức ở **ngoài Table**:

**Tổng theo dòng đã làm tròn**

~~~excel
=SUM(tblGiaoDich[TienLamTronTheoDongVND])
~~~

Kết quả: **5.020 VND**.

**Tổng chính xác rồi làm tròn một lần**

~~~excel
=ROUND(SUM(tblGiaoDich[TienChinhXacVND]),0)
~~~

Kết quả: **5.018 VND**.

**Chênh lệch hai chính sách**

~~~excel
=SUM(tblGiaoDich[TienLamTronTheoDongVND])-ROUND(SUM(tblGiaoDich[TienChinhXacVND]),0)
~~~

Kết quả: **+2 VND**. Nếu chính sách đã được phê duyệt là làm tròn từng dòng, tổng theo dòng là tổng chuẩn; phép tính cấp tổng đóng vai trò **phân tích chênh lệch**, không phải số thay thế.

### 4.4. Chỉ định dạng hiển thị không làm thay đổi giá trị

Giả sử một ô lưu **1.003,5** nhưng được định dạng Number với **0 chữ số thập phân**, màn hình có thể hiển thị **1.004**. Giá trị lưu trữ vẫn là **1.003,5**; khi cộng năm ô đó, Excel cộng các giá trị đầy đủ, không tự cộng các con số đã làm tròn trên màn hình.

| Thao tác | Giá trị lưu | Hiển thị có thể thấy | Khi SUM |
|---|---:|---:|---|
| Định dạng Number, 0 decimal | 1.003,5 | 1.004 | Cộng **1.003,5** |
| Công thức =ROUND(A2,0) | 1.004 | 1.004 | Cộng **1.004** |

Đây là nguyên nhân phổ biến khiến người dùng nhìn năm dòng đều là **1.004**, nhưng tổng hiển thị lại không phải **5.020**. Muốn thay đổi **giá trị** phải dùng công thức làm tròn hoặc xử lý ở tầng dữ liệu; đổi định dạng chỉ thay cách hiển thị.

## 5. Phân biệt ROUND, ROUNDUP và ROUNDDOWN

| Hàm | Quy tắc | Ví dụ dương | Ví dụ âm |
|---|---|---|---|
| **ROUND** | Làm tròn đến gần nhất; midpoint ra xa 0. | ROUND(2.5,0) = **3** | ROUND(-2.5,0) = **-3** |
| **ROUNDUP** | Luôn làm tròn **ra xa 0** ở chữ số bị loại. | ROUNDUP(2.1,0) = **3** | ROUNDUP(-2.1,0) = **-3** |
| **ROUNDDOWN** | Luôn làm tròn **về phía 0**. | ROUNDDOWN(2.9,0) = **2** | ROUNDDOWN(-2.9,0) = **-2** |

Ví dụ kiểm tra:

~~~excel
=ROUND(2.5,0)
=ROUND(-2.5,0)
=ROUNDUP(2.01,0)
=ROUNDDOWN(-2.99,0)
~~~

Kết quả lần lượt là **3, -3, 3, -2**.

**Không nhầm ROUNDDOWN với INT.** ROUNDDOWN(-2.9,0) trả **-2** (về phía 0), còn INT(-2.9) trả **-3** (xuống số nguyên nhỏ hơn hoặc bằng giá trị). Dùng INT để xử lý hoàn tiền âm có thể làm số tiền lệch.

### 5.1. Làm tròn đến số chữ số khác nhau

Với số tiền VND thường làm tròn đến **0 chữ số thập phân**, nhưng số lượng hoặc tỷ lệ có thể cần độ chính xác khác:

- **Tiền nguyên VND:** =ROUND([@TienChinhXacVND],0).
- **Tỷ lệ phần trăm hai chữ số:** =ROUND([@TyLe],4) nếu tỷ lệ được lưu dưới dạng 0–1 và muốn hiển thị 2 chữ số %; ví dụ 0,123456 → 12,35%.
- **Đơn giá ngoại tệ hai chữ số:** =ROUND([@Amount],2) nếu hợp đồng quy định đơn vị tiền có hai chữ số thập phân.

Độ chính xác lưu trữ và số chữ số hiển thị phải được mô tả riêng. Không mặc định mọi trường số đều làm tròn đến số nguyên.

## 6. Xác định cấp làm tròn trong một quy trình giao dịch

### 6.1. Làm tròn từng dòng

Với quy tắc dòng hàng:

1. Tính tiền gốc/giảm giá/thuế của dòng theo công thức đã duyệt.
2. Làm tròn số tiền dòng đến đơn vị tiền được quy định.
3. Lưu giá trị dòng đã làm tròn làm cơ sở cộng hóa đơn/kỳ.
4. Tổng báo cáo là tổng các giá trị dòng đã ghi nhận.

Trong Excel:

~~~excel
=SUM(tblGiaoDich[TienLamTronTheoDongVND])
~~~

### 6.2. Làm tròn từng hóa đơn

Khi chính sách yêu cầu **làm tròn ở cấp hóa đơn**, phải:

1. Giữ giá trị chính xác từng dòng.
2. Nhóm các dòng theo **khóa hóa đơn duy nhất**.
3. Cộng giá trị chính xác trong từng hóa đơn.
4. Làm tròn tổng hóa đơn.
5. Cộng các hóa đơn đã làm tròn để có tổng kỳ.

Nếu một hóa đơn có nhiều dòng, không thể thay cách này bằng tổng các dòng đã làm tròn. Có thể dùng **Power Query Group By** theo InvoiceKey để tính tổng chính xác rồi làm tròn, hoặc dùng DAX measure phù hợp.

Ví dụ DAX nếu **InvoiceKey là khóa hóa đơn duy nhất trong toàn bộ tập**:

~~~dax
Sales Rounded per Invoice :=
SUMX(
    VALUES(FactSales[InvoiceKey]),
    ROUND(
        CALCULATE(SUM(FactSales[NetExactVND])),
        0
    )
)
~~~

Measure duyệt từng hóa đơn trong ngữ cảnh lọc hiện tại, cộng các dòng chính xác của hóa đơn đó, làm tròn hóa đơn, rồi cộng các hóa đơn đã làm tròn. Nếu mã hóa đơn chỉ duy nhất trong từng hệ thống, **InvoiceKey phải là khóa ghép hoặc khóa kỹ thuật đã chuẩn hóa**; không nhóm chỉ bằng mã có thể lặp.

### 6.3. Làm tròn sau khi cộng toàn kỳ

Nếu chính sách yêu cầu giữ độ chính xác đến cuối kỳ:

~~~excel
=ROUND(SUM(tblGiaoDich[TienChinhXacVND]),0)
~~~

Đây là phép **cộng các giá trị chưa làm tròn rồi làm tròn một lần**. Không dùng cách này để thay tổng tiền hóa đơn đã phát hành nếu chứng từ nguồn đã ghi nhận số tiền theo từng hóa đơn và cần đối soát với chứng từ.

### 6.4. Không tự chuyển cấp làm tròn khi phân tích

Một báo cáo quản trị có thể hiển thị tổng tháng theo giá trị chính xác rồi làm tròn, trong khi sổ giao dịch cộng các dòng đã làm tròn. Hai tổng cần được đặt tên và giải thích khác nhau, ví dụ:

- **Tổng tiền theo số tiền dòng đã ghi nhận**.
- **Tổng giá trị tính chính xác, làm tròn ở cấp báo cáo**.
- **Chênh lệch do phương pháp làm tròn**.

Không đặt cả hai cột tên **Doanh thu** mà không cho biết cấp tính. Người đọc có thể tưởng dữ liệu bị lệch hoặc cộng nhầm.

## 7. Khác biệt giữa Excel, Power Query và DAX

Khi một phép tính được chuyển từ Excel sang Power Query hoặc Data Model, **cùng giá trị đầu vào chưa chắc cho cùng kết quả midpoint** nếu công cụ sử dụng quy tắc mặc định khác nhau.

### 7.1. Excel ROUND

Excel ROUND làm tròn midpoint **ra xa 0**:

| Đầu vào | Excel ROUND(...,0) |
|---:|---:|
| 2,5 | **3** |
| 3,5 | **4** |
| -2,5 | **-3** |
| -3,5 | **-4** |

### 7.2. Power Query M Number.Round

Trong Power Query M, Number.Round(number, digits) mặc định dùng **RoundingMode.ToEven** (làm tròn về số chẵn gần nhất) cho trường hợp midpoint:

| Đầu vào | Number.Round(x,0) mặc định ToEven | Excel ROUND(x,0) |
|---:|---:|---:|
| 2,5 | **2** | **3** |
| 3,5 | **4** | **4** |
| -2,5 | **-2** | **-3** |
| -3,5 | **-4** | **-4** |

Nếu chính sách muốn Power Query khớp với Excel ROUND, hãy chỉ định rõ:

~~~powerquery
Number.Round(
    [TienChinhXacVND],
    0,
    RoundingMode.AwayFromZero
)
~~~

Nếu chính sách thực sự là **ties-to-even**, giữ mặc định hoặc nêu rõ RoundingMode.ToEven. Điều quan trọng là **không dựa vào mặc định mà không kiểm tra**. Một thay đổi nhỏ trong bước Power Query có thể làm số giao dịch khác hệ thống nguồn ở các giá trị midpoint.

### 7.3. DAX ROUND

Trong DAX, ROUND làm tròn midpoint **ra xa 0**, tương tự quy tắc Excel ROUND:

~~~dax
Net Rounded :=
ROUND(
    SUM(FactSales[NetExactVND]),
    0
)
~~~

Đây là measure **làm tròn tổng trong filter context hiện tại**, không phải tổng các dòng đã làm tròn. Nếu cần quy tắc cấp dòng, tạo cột dòng đã làm tròn ở Power Query hoặc tính theo từng dòng trong measure:

~~~dax
Net Rounded by Line :=
SUMX(
    FactSales,
    ROUND(FactSales[NetExactVND], 0)
)
~~~

Hai measure có thể cho kết quả khác:

- **Net Rounded by Line**: làm tròn từng dòng, rồi cộng.
- **Net Rounded**: cộng chính xác trong ngữ cảnh hiện tại, rồi làm tròn tổng.

### 7.4. Kiểu số và độ chính xác

| Kiểu dữ liệu | Đặc điểm cần lưu ý |
|---|---|
| **Excel worksheet number** | Số thông thường dùng biểu diễn số thực dấu phẩy động; một số số thập phân không biểu diễn chính xác tuyệt đối ở dạng nhị phân. |
| **Power Query Decimal Number** | Số thập phân dạng floating-point; phù hợp nhiều phép tính nhưng cần hiểu giới hạn độ chính xác. |
| **Power Query Fixed Decimal Number / Currency.Type** | Kiểu thập phân cố định có độ chính xác 4 chữ số thập phân; hữu ích cho một số phép tính tiền, nhưng phải xác nhận độ chính xác đầu vào không cần nhiều hơn. |
| **Data Model Decimal Number** | Kiểu số thập phân trong model có đặc tính độ chính xác riêng; kiểm tra kết quả ở giá trị midpoint. |
| **Data Model Currency / Fixed Decimal** | Kiểu cố định 4 chữ số thập phân; phù hợp nhiều tình huống tiền, nhưng không thay thế chính sách làm tròn của giao dịch. |

**Định dạng Currency trên worksheet không tự chuyển số thành kiểu fixed decimal**. Định dạng chỉ thay đổi cách hiển thị. Khi dùng kiểu fixed decimal, vẫn cần kiểm tra độ chính xác 4 chữ số thập phân có đủ cho tỷ giá, phân bổ hoặc phép tính trung gian của nghiệp vụ hay không.

### 7.5. Bộ kiểm thử chuyển công cụ

Trước khi chuyển công thức từ Excel sang Power Query/DAX, tạo một tập test có:

- Giá trị **x.49, x.50, x.51**.
- Giá trị dương và âm.
- Giá trị gần 0 và số tiền lớn.
- Giá trị có nhiều chữ số thập phân.
- Giao dịch có giảm giá, thuế, tỷ giá hoặc hoàn tiền nếu có trong nghiệp vụ.

So kết quả theo **từng dòng, từng hóa đơn và toàn kỳ**, không chỉ so Grand Total. Nếu có sai khác, kiểm tra **kiểu số, quy tắc midpoint, số chữ số, cấp làm tròn và thứ tự phép tính**.

## 8. Xây dựng bảng kiểm toán sai số làm tròn trong Excel

Một bảng kiểm toán nên lưu **giá trị trước làm tròn, giá trị sau làm tròn, điều chỉnh và trạng thái kiểm tra**. Không nên chỉ giữ một cột tổng cuối.

### 8.1. Cấu trúc bảng tblAuditRounding

| Cột | Ý nghĩa |
|---|---|
| **MaDong** | Khóa duy nhất của dòng giao dịch. |
| **MaGiaoDich** | Khóa hóa đơn/giao dịch; có thể lặp nếu một chứng từ nhiều dòng. |
| **TienChinhXacVND** | Giá trị tính trước làm tròn. |
| **TienLamTronTheoDongVND** | Giá trị sau làm tròn ở cấp dòng. |
| **DieuChinhLamTronVND** | Số tiền chênh giữa giá trị đã làm tròn và giá trị chính xác. |
| **CoPhanLe** | Cờ cho biết dòng có phần lẻ cần làm tròn hay không. |
| **QuyTacLamTron** | Mã quy tắc đã áp dụng, ví dụ LINE_AWAY_FROM_ZERO. |

### 8.2. Công thức cho từng dòng

**TienLamTronTheoDongVND**

~~~excel
=ROUND([@TienChinhXacVND],0)
~~~

**DieuChinhLamTronVND**

~~~excel
=[@TienLamTronTheoDongVND]-[@TienChinhXacVND]
~~~

**CoPhanLe**

~~~excel
=IF(
    ABS([@TienChinhXacVND]-ROUND([@TienChinhXacVND],0))>0.0000001,
    "CO_PHAN_LE",
    "SO_NGUYEN"
)
~~~

Ngưỡng 0.0000001 chỉ là **tolerance kỹ thuật minh họa** để tránh một số sai khác biểu diễn rất nhỏ của số thực bị coi là phần lẻ nghiệp vụ. Trong quy trình thật, phải chọn độ chính xác phù hợp với kiểu dữ liệu và đơn vị tiền; không dùng ngưỡng này để bỏ qua chênh lệch tiền thật.

### 8.3. Công thức đối soát tổng

| Chỉ số | Công thức | Kết quả bộ dữ liệu |
|---|---|---:|
| Tổng trước làm tròn | =SUM(tblAuditRounding[TienChinhXacVND]) | **5.017,5** |
| Tổng sau làm tròn từng dòng | =SUM(tblAuditRounding[TienLamTronTheoDongVND]) | **5.020** |
| Tổng làm tròn một lần | =ROUND(SUM(tblAuditRounding[TienChinhXacVND]),0) | **5.018** |
| Chênh lệch hai cách | Tổng theo dòng − Tổng làm tròn một lần | **+2** |
| Tổng điều chỉnh dòng | =SUM(tblAuditRounding[DieuChinhLamTronVND]) | **+2,5** |
| Số dòng có phần lẻ | =COUNTIF(tblAuditRounding[CoPhanLe],"CO_PHAN_LE") | **5** |

**Kiểm tra quan hệ số học:** tổng tiền sau làm tròn dòng = tổng tiền chính xác + tổng điều chỉnh dòng = **5.017,5 + 2,5 = 5.020 VND**. Đây là đối soát nội bộ cho chính sách làm tròn dòng.

## 9. Kiểm toán ở cấp hóa đơn và cấp kỳ

Nếu một bảng có nhiều dòng trên mỗi hóa đơn, không thể lấy tổng làm tròn dòng làm kết quả hóa đơn nếu chính sách yêu cầu làm tròn sau khi cộng hóa đơn.

### 9.1. Bảng tổng hợp cấp hóa đơn

Với bảng có cột **MaGiaoDich** và **TienChinhXacVND**, tạo một bảng tổng hợp có **một dòng/mã giao dịch**:

| MaGiaoDich | Tổng chính xác | Tổng làm tròn hóa đơn |
|---|---:|---:|
| GD001 | 2.005,0 | **2.005** |
| GD002 | 1.003,5 | **1.004** |

Ví dụ GD001 có hai dòng 1.002,5 VND, tổng chính xác 2.005,0 và làm tròn thành 2.005 VND. GD002 có một dòng 1.003,5, làm tròn thành 1.004 VND. Tổng theo hóa đơn = **3.009 VND**. Nếu làm tròn từng dòng của GD001, hóa đơn đó có thể thành **2.006 VND**, lệch 1 VND.

### 9.2. Các phép đối soát cần tách

| Phép đối soát | So sánh | Mục đích |
|---|---|---|
| **Dòng** | Giá trị chính xác vs giá trị dòng đã làm tròn. | Xác minh quy tắc từng dòng và số dòng chịu điều chỉnh. |
| **Hóa đơn** | Tổng các dòng chính xác trong hóa đơn vs tổng hóa đơn đã làm tròn. | Kiểm tra cấp chứng từ. |
| **Kỳ** | Tổng các hóa đơn đã làm tròn vs tổng kỳ làm tròn một lần. | Giải thích chênh lệch giữa báo cáo tổng hợp và sổ giao dịch. |
| **Nguồn** | Tổng theo chính sách đã duyệt vs tổng hệ thống có thẩm quyền. | Xác định có lỗi tính, thiếu dòng hoặc khác chính sách hay không. |

### 9.3. Sai số làm tròn không phải sai số dữ liệu

Hãy phân biệt:

- **Sai khác được giải thích bởi quy tắc làm tròn:** giá trị từng dòng và cấp tổng đều tính đúng theo hai chính sách đã nêu.
- **Sai số do công thức:** áp dụng sai phần trăm, sai số chữ số, sai dấu hoặc sai thứ tự phép tính.
- **Sai số do dữ liệu:** thiếu dòng, trùng giao dịch, sai đơn giá, kiểu text, sai tỷ giá hoặc ngày.
- **Sai lệch phạm vi:** so tháng đã lọc với toàn kỳ, chỉ cộng đơn hoàn tất ở một file nhưng bao gồm đơn hủy ở file kia.

Chỉ gọi là **sai số làm tròn** khi đã loại trừ các nguyên nhân còn lại và chứng minh chênh lệch có thể tái tạo bằng quy tắc làm tròn được áp dụng.

## 10. Các phép thử kiểm toán cần có

Một bài kiểm toán nên có các ca thử biên, không chỉ kiểm tra một tổng có vẻ hợp lý.

| Ca thử | Dữ liệu đầu vào | Điều cần xác minh |
|---|---:|---|
| **Dưới midpoint** | 1.003,49 | ROUND đến 0 chữ số → 1.003. |
| **Đúng midpoint dương** | 1.003,50 | Excel ROUND → 1.004. |
| **Trên midpoint** | 1.003,51 | ROUND → 1.004. |
| **Midpoint âm** | -1.003,50 | Excel ROUND → -1.004; ROUNDDOWN → -1.003. |
| **Không có phần lẻ** | 1.003,00 | Giá trị không thay đổi. |
| **Nhiều chữ số** | 1.234,567 | ROUND đến hai chữ số → 1.234,57. |
| **Gần 0** | 0,49 và -0,49 | ROUND đến 0 → 0 và 0; cần kiểm tra cách xử lý số tiền rất nhỏ theo chính sách. |
| **Tổng nhiều dòng** | Năm dòng 1.003,5 | Tổng theo dòng = 5.020; tổng chính xác làm tròn = 5.018. |
| **Dòng hoàn tiền** | Số âm có phần lẻ | Dấu âm và quy tắc hoàn tiền phải đối xứng/đúng chính sách. |

### 10.1. Kiểm tra thứ tự phép tính

Các phép tính có thể không giao hoán với làm tròn:

**Làm tròn sau khi giảm giá:**

~~~excel
=ROUND([@TienGocVND]*(1-[@GiamGiaPct]),0)
~~~

**Làm tròn tiền giảm trước, rồi trừ:**

~~~excel
=[@TienGocVND]-ROUND([@TienGocVND]*[@GiamGiaPct],0)
~~~

Hai công thức **có thể khác nhau**. Với tiền gốc 1.115 VND và giảm 10%:

- Giá trị sau giảm chính xác = **1.003,5**; ROUND = **1.004 VND**.
- Tiền giảm chính xác = **111,5**; ROUND = **112 VND**.
- Tiền gốc trừ tiền giảm đã làm tròn = **1.115 − 112 = 1.003 VND**.

Khác biệt **1 VND** phát sinh chỉ vì thay đổi **thứ tự làm tròn**. Chính sách phải xác định làm tròn **tiền giảm** hay làm tròn **số tiền còn phải trả**; không tùy ý đổi công thức khi muốn khớp tổng.

### 10.2. Tỷ giá và phân bổ chi phí

Khi đổi ngoại tệ, cùng một phép tính có thể có các cấp:

1. Quy đổi từng dòng theo tỷ giá và làm tròn từng dòng.
2. Cộng nguyên tệ trong hóa đơn, quy đổi tổng hóa đơn rồi làm tròn.
3. Cộng các khoản đã quy đổi theo giao dịch rồi làm tròn tổng kỳ.

Phải lưu **CurrencyCode, tỷ giá, ngày hiệu lực, nguồn tỷ giá, số chữ số và cấp làm tròn**. Không cộng USD và VND trực tiếp; cũng không dùng một tỷ giá hiện tại để tính lại giao dịch lịch sử nếu chính sách yêu cầu tỷ giá tại ngày giao dịch.

Với phân bổ phí vận chuyển hoặc chiết khấu chung cho nhiều dòng, tổng phần phân bổ có thể lệch do mỗi dòng được làm tròn. Quy tắc thường cần một **dòng điều chỉnh/phần dư phân bổ** được chủ sở hữu nghiệp vụ phê duyệt để tổng phần phân bổ bằng đúng tổng nguồn. Không tự dồn phần dư vào dòng cuối mà không có quy định.

## 11. Chẩn đoán nguyên nhân khi tổng không khớp

Khi tổng trong Excel khác hệ thống nguồn, kiểm tra theo trình tự:

1. **Cùng phạm vi:** cùng kỳ, trạng thái giao dịch, đơn vị tiền, công ty, kênh và quyền lọc chưa?
2. **Cùng độ hạt:** một file tính dòng, file kia tính hóa đơn hay đơn hàng?
3. **Cùng giá trị gốc:** đơn giá, số lượng, giảm giá, thuế, tỷ giá có cùng nguồn và độ chính xác?
4. **Cùng thứ tự tính:** giảm trước hay sau làm tròn; thuế tính trên số đã giảm hay giá gốc?
5. **Cùng quy tắc midpoint:** away-from-zero hay ties-to-even?
6. **Cùng cấp làm tròn:** dòng, hóa đơn hay toàn kỳ?
7. **Không thiếu/trùng dòng:** khóa giao dịch có duy nhất, nguồn đã nạp đủ và không bị nhân sau JOIN?
8. **Định dạng có che giá trị không:** ô hiển thị số nguyên nhưng giá trị thật có phần lẻ?
9. **Đã refresh đúng chưa:** Power Query, Data Model, PivotTable hoặc kết nối báo cáo có đang dùng dữ liệu mới?

### 11.1. Bảng giải trình chênh lệch

Một báo cáo kiểm toán nên có các trường:

| Trường | Mục đích |
|---|---|
| **KyBaoCao / MaNguon** | Xác định phạm vi đối chiếu. |
| **SoDongNguon / SoDongSauXuLy** | Phát hiện thiếu hoặc nhân dòng. |
| **TongChinhXac** | Tổng trước làm tròn. |
| **TongTheoDong** | Tổng sau khi làm tròn từng dòng. |
| **TongTheoHoaDon** | Tổng sau khi cộng và làm tròn từng hóa đơn. |
| **TongTheoKy** | Tổng cộng trước, làm tròn một lần. |
| **ChenhLechLamTron** | So sánh các cấp làm tròn. |
| **ChenhLechKhac** | Phần chưa giải thích bởi quy tắc làm tròn. |
| **QuyTac / NguoiPheDuyet** | Bằng chứng chính sách và owner. |
| **TrangThaiDoiSoat** | Đã khớp, chênh lệch được giải thích hoặc cần điều tra. |

**Không đặt ngưỡng sai lệch tùy tiện.** Nếu chính sách cho phép chênh lệch 1 VND ở mỗi hóa đơn thì phải nêu rõ căn cứ, cách cộng dồn và cách xử lý ngoại lệ. Một chênh lệch nhỏ ở một dòng có thể tích lũy thành giá trị lớn khi số dòng tăng.

## 12. Lỗi thường gặp khi làm tròn và kiểm toán

| Lỗi | Vì sao nguy hiểm? | Cách khắc phục |
|---|---|---|
| **Chỉ định dạng 0 decimal, tưởng giá trị đã được làm tròn** | SUM vẫn cộng số thập phân ẩn. | Tạo cột ROUND riêng nếu chính sách yêu cầu làm tròn giá trị. |
| **Làm tròn từng dòng nhưng so với tổng làm tròn một lần** | Hai cấp làm tròn có thể khác hợp lệ. | So cùng cấp trước, rồi giải thích chênh lệch giữa các cấp. |
| **Không ghi rõ ROUND mode** | Excel và Power Query mặc định có thể khác midpoint. | Chỉ định quy tắc rõ ở từng công cụ, kiểm thử số midpoint. |
| **Dùng ROUNDDOWN cho số âm nhưng nghĩ là floor** | ROUNDDOWN hướng về 0; INT hướng về âm vô cực. | Chọn hàm theo ý nghĩa nghiệp vụ và test hoàn tiền. |
| **Làm tròn tiền giảm và tiền sau giảm không thống nhất** | Có thể lệch 1 đơn vị do thứ tự tính. | Chốt công thức và thứ tự phép tính. |
| **Làm tròn ở nhiều tầng** | Mỗi lần làm tròn có thể tạo thêm chênh lệch. | Giữ giá trị chính xác; chỉ làm tròn ở cấp được duyệt. |
| **Dùng số đã làm tròn để tính lại KPI khác** | Mất độ chính xác, chênh lệch cộng dồn. | Giữ cột chính xác và cột báo cáo riêng; dùng đúng loại theo KPI. |
| **Gộp nhiều tiền tệ rồi mới làm tròn** | Tổng không cùng đơn vị. | Quy đổi theo chính sách và giữ mã tiền/tỷ giá. |
| **Không kiểm tra dòng hoàn/âm** | Sai dấu hoặc quy tắc làm tròn bất đối xứng. | Có test dương, âm, midpoint và hoàn tiền. |
| **Tự sửa tổng để khớp hệ thống** | Che lỗi nguồn, thiếu dòng hoặc sai chính sách. | Truy ngược đến dòng và ghi nhận điều chỉnh có phê duyệt. |

## 13. Bài thực hành: xác định chênh lệch và chọn cấp làm tròn

Sử dụng bảng năm giao dịch ở mục 3. Mỗi dòng là **một giao dịch độc lập**, tiền tệ **VND**, mức làm tròn cuối là **0 chữ số**, quy tắc midpoint theo **Excel ROUND (away-from-zero)**. Chưa có thuế, hoàn tiền hoặc phí khác.

### Yêu cầu

1. Tạo cột **TienChinhXacVND** và **TienLamTronTheoDongVND**. Ghi công thức Excel Table cho từng cột.
2. Tính tổng **trước làm tròn**, tổng **sau khi làm tròn từng dòng** và tổng **sau khi cộng chính xác rồi làm tròn một lần**.
3. Tính **chênh lệch giữa hai tổng đã làm tròn** và tổng điều chỉnh làm tròn của năm dòng. Vì sao hai số này khác nhau?
4. Nếu Power Query dùng Number.Round([TienChinhXacVND],0) mặc định, kết quả có khác Excel ROUND với dữ liệu năm dòng này không? Nêu một giá trị midpoint cho thấy khác biệt giữa hai mặc định.
5. Giả sử một hóa đơn có hai dòng **1.002,5 VND** mỗi dòng. So sánh tổng theo dòng và tổng theo hóa đơn.
6. Giả sử số tiền một giao dịch hoàn là **-1.003,5 VND**. So sánh ROUND, ROUNDUP và ROUNDDOWN đến 0 chữ số.
7. Đề xuất các kiểm tra trước khi kết luận tổng trong dashboard sai do làm tròn.

### Đáp án tự đối chiếu

**1. Công thức Excel:**

~~~excel
TienChinhXacVND:
=[@TienGocVND]*(1-[@GiamGiaPct])

TienLamTronTheoDongVND:
=ROUND([@TienChinhXacVND],0)
~~~

**2. Ba tổng:**

- Tổng chính xác = **5 × 1.003,5 = 5.017,5 VND**.
- Tổng làm tròn từng dòng = **5 × 1.004 = 5.020 VND**.
- Tổng làm tròn một lần = **ROUND(5.017,5;0) = 5.018 VND**.

**3. Chênh lệch:**

- Chênh lệch giữa hai tổng đã làm tròn = **5.020 − 5.018 = +2 VND**.
- Tổng điều chỉnh làm tròn từng dòng = **5 × (1.004 − 1.003,5) = +2,5 VND**.
- Chênh lệch khác nhau vì cách thứ hai chỉ làm tròn tổng một lần, điều chỉnh **+0,5 VND**; hiệu giữa hai kết quả là **2,5 − 0,5 = 2 VND**.

**4. Power Query:** Với **1.003,5**, mặc định ties-to-even cũng trả **1.004**, nên bộ dữ liệu năm dòng không thể hiện khác biệt giữa hai công cụ. Ví dụ **2,5**: Excel ROUND trả **3**, Power Query Number.Round mặc định ToEven trả **2**. Để Power Query khớp Excel ROUND, chỉ định RoundingMode.AwayFromZero.

**5. Một hóa đơn hai dòng:**

- Làm tròn từng dòng: **1.003 + 1.003 = 2.006 VND**.
- Cộng chính xác rồi làm tròn hóa đơn: **ROUND(2.005;0) = 2.005 VND**.
- Chênh lệch = **1 VND**.

**6. Giao dịch hoàn -1.003,5 VND:**

- **ROUND(-1.003,5;0) = -1.004 VND**.
- **ROUNDUP(-1.003,5;0) = -1.004 VND** (ra xa 0).
- **ROUNDDOWN(-1.003,5;0) = -1.003 VND** (về phía 0).

**7. Kiểm tra:** cùng kỳ, cùng trạng thái, cùng tiền tệ, cùng độ hạt, cùng giá trị gốc, thứ tự công thức, quy tắc midpoint, cấp làm tròn, số dòng không trùng/không thiếu, kiểu số và refresh. Chỉ kết luận sai số làm tròn khi phần chênh được tái tạo bằng quy tắc đã phê duyệt.

## 14. Checklist trước khi công bố số tiền đã làm tròn

- [ ] Đã ghi rõ **đơn vị tiền và số chữ số thập phân** được phép.
- [ ] Có định nghĩa riêng cho **giá trị chính xác**, **giá trị làm tròn** và **giá trị hiển thị**.
- [ ] Đã xác định cấp làm tròn là **dòng, hóa đơn, giao dịch hay toàn kỳ**.
- [ ] Phương pháp midpoint được xác nhận: **away-from-zero, ties-to-even** hoặc quy tắc khác.
- [ ] Thứ tự tính giảm giá, thuế, phí, tỷ giá và phân bổ đã được KPI owner phê duyệt.
- [ ] Đã kiểm tra số dương, số âm, midpoint, gần 0 và giá trị có nhiều chữ số thập phân.
- [ ] Excel, Power Query và DAX dùng **cùng quy tắc đã chọn**, không dựa vào mặc định không được kiểm chứng.
- [ ] Không nhầm định dạng ẩn số lẻ với công thức làm tròn giá trị.
- [ ] Có bảng đối soát **trước làm tròn, sau làm tròn từng dòng, sau làm tròn hóa đơn và sau làm tròn tổng kỳ** khi phù hợp.
- [ ] Số dòng, khóa giao dịch, phạm vi kỳ và trạng thái nguồn đã được kiểm tra trước khi so tổng.
- [ ] Chênh lệch làm tròn được ghi riêng và có cách giải thích/tolerance được phê duyệt.
- [ ] Các giao dịch hoàn, tiền âm, nhiều loại tiền và tỷ giá được xử lý theo quy tắc riêng phù hợp.
- [ ] Sau khi làm mới nguồn, đã chạy lại các ca thử và xác nhận kết quả không thay đổi ngoài dự kiến.

**Kết luận:** Sai số làm tròn không thể được đánh giá chỉ bằng cách nhìn hai tổng tiền khác nhau. Người làm BI cần lưu **giá trị chính xác**, tính **giá trị theo cấp làm tròn được phê duyệt**, so sánh với **các cấp tổng hợp khác** và ghi nhận phần chênh có thể giải thích. Khi Excel, Power Query và DAX được cấu hình cùng một quy tắc và các giao dịch được đối soát đúng phạm vi, báo cáo sẽ nhất quán hơn và người ra quyết định có thể hiểu rõ số tiền nào là số ghi nhận chính thức, số nào chỉ là phép phân tích đối chiếu.
