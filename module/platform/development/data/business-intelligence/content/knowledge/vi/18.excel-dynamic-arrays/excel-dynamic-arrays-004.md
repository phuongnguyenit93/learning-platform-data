# Sắp xếp nhiều tiêu chí bằng SORTBY và xử lý đồng hạng khi lấy nhóm đầu

Trong **Business Intelligence (BI)**, bảng xếp hạng giúp trả lời những câu hỏi như: *Cửa hàng nào bán tốt nhất? Nếu hai cửa hàng có doanh số bằng nhau thì ưu tiên biên lợi nhuận hay tỷ lệ giao đúng hẹn? Khi chọn Top 4, có nên hiển thị cả những cửa hàng cùng doanh số với vị trí thứ tư không?* Câu trả lời phụ thuộc **quy tắc nghiệp vụ**, không chỉ một nút Sort trong Excel.

**Mảng động (dynamic arrays)** trong Excel cho phép công thức trả về nhiều hàng/cột và tự mở rộng kết quả (*spill*). Kết hợp `SORTBY`, `TAKE`, `FILTER`, `LET` và các hàm hỗ trợ, ta có thể tạo bảng xếp hạng tự cập nhật theo dữ liệu. Tuy nhiên, người làm báo cáo phải giải thích rõ **thứ tự ưu tiên**, **định nghĩa đồng hạng** và **cách lấy Top N** để cùng một bảng nguồn cho kết quả nhất quán khi dùng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Dùng `SORTBY` để sắp xếp theo **nhiều tiêu chí có thứ tự ưu tiên**, tăng/giảm độc lập.
- Tạo kết quả **đúng N dòng** bằng `TAKE` sau khi đã giải quyết trường hợp bằng điểm.
- Phân biệt **Top N đúng số dòng**, **Top N có tất cả đồng hạng theo KPI chính** và **đồng hạng theo toàn bộ tiêu chí kinh doanh**.
- Dùng `FILTER`, `LET` và ngưỡng tại vị trí thứ N để đưa các dòng đồng hạng vào kết quả có kiểm soát.
- Kiểm tra `#SPILL!`, nguồn dữ liệu không hợp lệ, khóa trùng, trạng thái lọc và các kết quả xếp hạng có thể gây hiểu lầm.

## 1. Từ câu hỏi xếp hạng đến hợp đồng chỉ số

Một yêu cầu “Lấy **Top 4 cửa hàng**” vẫn thiếu thông tin. Ít nhất cần trả lời:

| Câu hỏi thiết kế | Cách xác định trong ví dụ bài học |
|---|---|
| **Top theo chỉ số nào?** | Doanh số sau chiết khấu, tính bằng **triệu VND**. |
| **Ở mức chi tiết nào?** | Một dòng cho **một cửa hàng** trong một kỳ báo cáo đã chốt. |
| **Nếu doanh số bằng nhau?** | Ưu tiên **biên lợi nhuận cao hơn**, rồi **tỷ lệ giao đúng hẹn cao hơn**. |
| **Nếu mọi chỉ số kinh doanh vẫn bằng nhau?** | Dùng `store_id` tăng dần để thứ tự hiển thị **xác định**, không dựa vào vị trí dòng nguồn. |
| **Top 4 có nghĩa đúng 4 dòng?** | Có, nếu là danh sách có **4 vị trí/4 suất**; không, nếu chính sách yêu cầu **giữ mọi cửa hàng đồng hạng** tại ngưỡng. |
| **Đồng hạng theo điều gì?** | Phải nói rõ **chỉ doanh số**, hay **doanh số + biên lợi nhuận + đúng hẹn**. |
| **Lọc theo vùng có ảnh hưởng không?** | Nếu có, xác định xếp hạng **trong vùng được chọn** hay **toàn công ty rồi mới lọc**. |
| **Khi nào số liệu hợp lệ?** | Cùng kỳ, cùng định nghĩa KPI, cùng trạng thái dữ liệu, các tỷ lệ đã tính theo mẫu số đúng. |

**Xếp hạng không đồng nghĩa với khuyến nghị kinh doanh**. Một cửa hàng có doanh số cao nhưng biên lợi nhuận thấp có thể đứng đầu theo doanh số, song không nhất thiết là lựa chọn tối ưu để đầu tư. Hãy chọn các tiêu chí và thứ tự theo **quyết định cần hỗ trợ**, không tự đưa tất cả cột số vào phép sắp xếp.

## 2. Chuẩn bị bộ dữ liệu tự chứa

Tạo worksheet tên **`Data`**. Nhập các cột từ `A1:F11` theo bảng dưới đây. Mỗi cửa hàng có một `store_id` duy nhất; tên người và số liệu đều **giả định để học**, không phải dữ liệu của doanh nghiệp thật.

| Hàng Excel | A — `store_id` | B — `store_name` | C — `region` | D — `net_sales_million_vnd` | E — `margin_pct` | F — `on_time_pct` |
|---:|---|---|---|---:|---:|---:|
| 2 | S01 | An | Bắc | 150 | 20% | 95% |
| 3 | S02 | Bình | Nam | **180** | 18% | 96% |
| 4 | S03 | Chi | Bắc | **180** | **22%** | 93% |
| 5 | S04 | Dũng | Trung | **160** | **25%** | **94%** |
| 6 | S05 | Em | Nam | **160** | **25%** | 90% |
| 7 | S06 | Giang | Bắc | **160** | **25%** | **94%** |
| 8 | S07 | Hà | Trung | 140 | 30% | 97% |
| 9 | S08 | Huy | Nam | 120 | 21% | 98% |
| 10 | S09 | Lan | Bắc | **180** | **22%** | 93% |
| 11 | S10 | Minh | Trung | 110 | 19% | 92% |

**Quy ước dữ liệu:**

- `net_sales_million_vnd` là **số** `150`, `180`, ...; không nhập chữ “triệu” vào ô D.
- `margin_pct` và `on_time_pct` là **tỷ lệ số** của Excel, ví dụ `22%` được lưu dưới dạng `0,22`, không phải số nguyên `22` rồi định dạng phần trăm.
- Cả 10 dòng thuộc **cùng một kỳ đã chốt**, cùng công thức và phạm vi số liệu; giá trị không thiếu.
- `store_id` là khóa **duy nhất, không rỗng**. Không dùng `store_name` làm khóa vì tên có thể trùng.
- Mỗi tỷ lệ trong E/F đã được tính theo định nghĩa riêng trước khi vào bảng này. **Không lấy trung bình đơn giản các tỷ lệ cửa hàng** để suy ra KPI toàn doanh nghiệp khi mẫu số khác nhau.

Một số con số đối soát: tổng doanh số của 10 cửa hàng là **1.540 triệu VND**; vùng Bắc **670**, Nam **460**, Trung **410** triệu VND. Tổng vùng `670 + 460 + 410 = 1.540`.

### 2.1. Chuẩn bị khu vực báo cáo

Tạo worksheet tên **`Report`**; nhập **`4` vào ô `H2`** để chọn số dòng Top N. Đặt các công thức kết quả **ngoài Excel Table**, tại những vùng trống không chồng lấn; ví dụ:

```text
Report!A5:F14    Bảng sắp xếp đủ 10 cửa hàng.
Report!H5:M14    Bảng Top N đúng số dòng (tối đa 10).
Report!A18:F27   Top N gồm cả đồng hạng theo doanh số.
Report!H18:M27   Top N gồm cả đồng hạng theo bộ tiêu chí kinh doanh.
```

Các vùng trên là **vị trí dự kiến để công thức spill**, không cần điền sẵn dữ liệu vào các ô còn lại. Công thức chỉ nhập vào **ô trên cùng bên trái** của từng vùng. Nên dùng **Data Validation → Whole number → between 1 and 10** cho `Report!H2` và kiểm tra thêm giá trị nếu ô được nhập qua thao tác dán/API.

## 3. `SORTBY`: sắp theo tiêu chí thứ nhất, rồi mới đến tiêu chí tiếp theo

Cú pháp cơ bản:

```excel
=SORTBY(array,by_array1,[sort_order1],[by_array2,sort_order2],...)
```

- `array`: **toàn bộ hàng/cột** cần trả về, ví dụ `Data!A2:F11`.
- `by_array1`: cột khóa ưu tiên đầu tiên, phải có **số phần tử phù hợp** với chiều sắp xếp của `array`.
- `sort_order1`: `1` = tăng dần, `-1` = giảm dần. Các cặp khóa tiếp theo chỉ dùng khi các khóa ưu tiên trước **bằng nhau**.
- `SORTBY` sắp các **hàng nguyên vẹn**, giúp `store_id`, tên, vùng và KPI luôn đi cùng nhau.

### 3.1. Sắp xếp theo doanh số giảm dần

Tại `Report!A5`:

```excel
=SORTBY(Data!$A$2:$F$11,Data!$D$2:$D$11,-1)
```

Các cửa hàng có doanh số **180** nằm trước nhóm **160**, rồi 150, 140, 120, 110. Nhưng trong nhóm 180, bạn **chưa quy định tiêu chí tiếp theo**: đừng dựa vào thứ tự xuất hiện trong nguồn rồi kết luận Excel đã xếp hạng công bằng.

### 3.2. Sắp theo bốn khóa, trong đó khóa cuối chỉ để phân xử thứ tự

Thay công thức tại `Report!A5` bằng:

```excel
=SORTBY(
    Data!$A$2:$F$11,
    Data!$D$2:$D$11,-1,
    Data!$E$2:$E$11,-1,
    Data!$F$2:$F$11,-1,
    Data!$A$2:$A$11, 1
)
```

**Thứ tự quyết định:**

1. **Doanh số** (D) lớn hơn đứng trước.
2. Nếu doanh số bằng nhau, **biên lợi nhuận** (E) lớn hơn đứng trước.
3. Nếu cả hai bằng nhau, **tỷ lệ đúng hẹn** (F) lớn hơn đứng trước.
4. Nếu cả ba chỉ số bằng nhau, dùng **`store_id` (A) tăng dần** để kết quả luôn xác định.

Kết quả mong đợi:

| Vị trí sau sắp | `store_id` | Doanh số | Biên lợi nhuận | Đúng hẹn | Lý do đứng ở vị trí này |
|---:|---|---:|---:|---:|---|
| **1** | **S03** | 180 | 22% | 93% | Biên 22% hơn S02. |
| **2** | **S09** | 180 | 22% | 93% | Bằng ba KPI với S03; ID S03 đứng trước S09. |
| **3** | **S02** | 180 | 18% | 96% | Doanh số 180; biên 18% sau nhóm 22%. |
| **4** | **S04** | 160 | 25% | 94% | Nhóm 160; tỷ lệ đúng hẹn cao hơn S05. |
| **5** | **S06** | 160 | 25% | 94% | Bằng ba KPI với S04; ID đứng sau. |
| **6** | **S05** | 160 | 25% | 90% | Cùng doanh số và biên, nhưng đúng hẹn thấp hơn. |
| **7** | S01 | 150 | 20% | 95% | Doanh số 150. |
| **8** | S07 | 140 | 30% | 97% | Biên tốt nhưng ưu tiên đầu vẫn là doanh số. |
| **9** | S08 | 120 | 21% | 98% | Doanh số 120. |
| **10** | S10 | 110 | 19% | 92% | Doanh số 110. |

**Chú ý:** S02 có tỷ lệ đúng hẹn **96%** cao hơn S03 **93%** nhưng vẫn xếp sau vì **biên lợi nhuận được ưu tiên trước tỷ lệ đúng hẹn**. Đây là quy tắc **xếp theo thứ tự từ điển của nhiều tiêu chí**, không phải tính trung bình các KPI hay một “điểm tổng hợp”. Nếu muốn chấm điểm có trọng số, doanh nghiệp phải định nghĩa công thức điểm **riêng**.

## 4. Lấy đúng N dòng đầu bằng `TAKE`

Với yêu cầu “Danh sách đúng **4 cửa hàng** để trao thưởng” hoặc “4 vị trí cần kiểm tra”, việc cố định **đúng N dòng** là chính sách hợp lệ. Sau khi sắp có **khóa phân xử duy nhất**, dùng `TAKE`.

Tại `Report!H5`:

```excel
=LET(
    ordered,SORTBY(
        Data!$A$2:$F$11,
        Data!$D$2:$D$11,-1,
        Data!$E$2:$E$11,-1,
        Data!$F$2:$F$11,-1,
        Data!$A$2:$A$11, 1
    ),
    n,MIN($H$2,ROWS(ordered)),
    TAKE(ordered,n)
)
```

- `LET` đặt tên kết quả sắp xếp **`ordered`** và số hàng lấy **`n`**, giúp không lặp lại công thức dài.
- `ROWS(ordered)` đếm số dòng; `MIN` giữ `n` không vượt số dòng thực có.
- `TAKE(ordered,n)` trả đúng `n` dòng đầu tiên theo thứ tự đã xác định.

Khi `Report!H2 = 4`, kết quả có **đúng 4 cửa hàng**: **S03, S09, S02, S04**. S06 cũng có doanh số 160, biên 25%, đúng hẹn 94% **giống hệt S04**, nhưng **không nằm trong Top 4 đúng dòng** vì khóa phụ `store_id` phân xử vị trí. Điều đó không có nghĩa S06 hoạt động kém hơn S04 theo các KPI đang xét.

**Tiền điều kiện:** `H2` phải là số nguyên dương. Nếu `n=0`, `TAKE` có thể trả lỗi `#CALC!`; nếu nhập văn bản hoặc số âm, phải báo `INVALID_N` thay vì coi là yêu cầu hợp lệ. Quy trình nhập có thể khóa ô `H2` bằng Data Validation, đồng thời kiểm tra thêm trong công thức sản xuất.

### 4.1. Công thức thay thế khi Excel chưa hỗ trợ `TAKE`

Một số phiên bản có `SORTBY`, `FILTER`, `SEQUENCE` nhưng chưa có `TAKE`. Có thể thay dòng `TAKE(ordered,n)` bằng:

```excel
FILTER(ordered,SEQUENCE(ROWS(ordered))<=n,"NO_ROWS")
```

Đây là **phần thay thế bên trong cùng `LET`**: `SEQUENCE` sinh vị trí `1,2,...,10`; `FILTER` giữ các dòng vị trí không vượt `n`. Công thức cũng cần điều kiện `n` nguyên dương. Nếu phiên bản Excel không có **mảng động**, phải chuyển cách triển khai hoặc nâng phiên bản; không thể chỉ thay tên hàm.

## 5. “Top N có đồng hạng” thực sự có thể mang ba ý nghĩa

Với **Top 4** và dòng thứ tư **S04** (doanh số 160, biên 25%, đúng hẹn 94%), hãy so ba chính sách:

| Chính sách | Tiêu chí xác định đồng hạng ở ranh giới | Cửa hàng xuất hiện | Số dòng |
|---|---|---|---:|
| **A. Đúng N dòng** | Xếp đủ các khóa; `store_id` chọn thứ tự cuối. | **S03, S09, S02, S04** | **4** |
| **B. Giữ mọi đồng hạng theo doanh số chính** | Cùng doanh số với người thứ tư là **160**. | **S03, S09, S02, S04, S06, S05** | **6** |
| **C. Giữ mọi đồng hạng theo bộ KPI kinh doanh** | Cùng **doanh số 160 + biên 25% + đúng hẹn 94%** ở ranh giới. | **S03, S09, S02, S04, S06** | **5** |

Các kết quả **4, 6 và 5 đều có thể đúng**, nhưng cho **những quy tắc khác nhau**. Chính sách B thường phù hợp nếu thông điệp là *“mọi cửa hàng có doanh số nằm trong ngưỡng Top 4”*. Chính sách C phù hợp nếu doanh nghiệp xem cả ba KPI là **thứ tự ưu tiên để xác định hạng kinh doanh**. Chính sách A phù hợp nếu cần đúng số vị trí có hạn và đã thống nhất tiêu chí phân xử.

**Đừng dùng mã cửa hàng để tuyên bố hai nhóm không còn đồng hạng về hiệu quả.** `store_id` là khóa kỹ thuật nhằm ổn định trình tự hiển thị, không phải điểm đánh giá kinh doanh. Nếu thưởng phải phân biệt bằng một tiêu chí khác, hãy phê duyệt tiêu chí nghiệp vụ đó trước.

## 6. Lấy Top N kèm tất cả cửa hàng đồng hạng theo doanh số

Ý tưởng: sắp xếp bảng trước, lấy **doanh số của dòng thứ N** làm **ngưỡng chặn**, rồi giữ **mọi dòng có doanh số lớn hơn hoặc bằng ngưỡng**.

Tại `Report!A18`:

```excel
=LET(
    ordered,SORTBY(
        Data!$A$2:$F$11,
        Data!$D$2:$D$11,-1,
        Data!$E$2:$E$11,-1,
        Data!$F$2:$F$11,-1,
        Data!$A$2:$A$11, 1
    ),
    n,MIN($H$2,ROWS(ordered)),
    cutoff,INDEX(ordered,n,4),
    FILTER(ordered,CHOOSECOLS(ordered,4)>=cutoff,"NO_ROWS")
)
```

Giải thích:

1. `ordered` là bảng đã sắp **một cách xác định**.
2. `INDEX(ordered,n,4)` lấy **doanh số cột thứ 4** của dòng thứ N; với N = 4 là **160**.
3. `CHOOSECOLS(ordered,4)` trích cột doanh số của **toàn bộ bảng đã sắp**.
4. `FILTER(...,sales>=cutoff)` giữ ba dòng doanh số 180 **và cả ba dòng 160**. Kết quả **6 dòng**.

Thứ tự trong kết quả vẫn giữ quy tắc `SORTBY` ban đầu (S04, S06, S05 nằm trong nhóm 160 theo biên, đúng hẹn, ID). **Số dòng không cố định bằng 4**, nên tiêu đề báo cáo phải ghi, ví dụ **“Top 4 theo doanh số, bao gồm các cửa hàng đồng hạng tại ranh giới (6 cửa hàng)”**.

### 6.1. Kiểm tra logic bằng `RANK.EQ`

Tại `Data!G1` ghi `sales_rank`, tại `Data!G2` nhập và kéo đến G11:

```excel
=RANK.EQ(D2,$D$2:$D$11,0)
```

Các cửa hàng doanh số 180 cùng **hạng 1**; ba cửa hàng doanh số 160 cùng **hạng 4**; S01 doanh số 150 có **hạng 7**. Vì vậy nếu giữ các dòng có `sales_rank <= 4` thì có **6 cửa hàng**. Đây là kiểu **competition ranking**: hạng sau một nhóm đồng hạng sẽ bỏ qua các số vị trí đã dùng.

`RANK.EQ` trên **một cột doanh số** không xét biên lợi nhuận hay tỷ lệ giao đúng hẹn. Nó kiểm tra được **chính sách B**, nhưng không thể thay thế chính sách C nếu đồng hạng phải theo cả bộ tiêu chí. `RANK.EQ` cũng **khác dense rank**: nếu xếp theo *4 mức doanh số khác nhau*, có thể lấy nhiều hơn 6 dòng, không phải “Top 4 cửa hàng”.

## 7. Giữ đồng hạng theo toàn bộ tiêu chí kinh doanh

Nếu thứ tự kinh doanh gồm **doanh số giảm → biên lợi nhuận giảm → đúng hẹn giảm**, thì dòng đứng thứ N và mọi dòng có **cùng bộ ba chỉ số** là đồng hạng. Khóa `store_id` chỉ dùng để sắp cho ổn định, **không được đưa vào tiêu chí xét đồng hạng kinh doanh**.

Tại `Report!H18`:

```excel
=LET(
    ordered,SORTBY(
        Data!$A$2:$F$11,
        Data!$D$2:$D$11,-1,
        Data!$E$2:$E$11,-1,
        Data!$F$2:$F$11,-1,
        Data!$A$2:$A$11, 1
    ),
    n,MIN($H$2,ROWS(ordered)),
    sales,CHOOSECOLS(ordered,4),
    margin,CHOOSECOLS(ordered,5),
    ontime,CHOOSECOLS(ordered,6),
    cutoffSales,INDEX(ordered,n,4),
    cutoffMargin,INDEX(ordered,n,5),
    cutoffOntime,INDEX(ordered,n,6),
    keep,(sales>cutoffSales)
        +((sales=cutoffSales)*(margin>cutoffMargin))
        +((sales=cutoffSales)*(margin=cutoffMargin)*(ontime>=cutoffOntime)),
    FILTER(ordered,keep>0,"NO_ROWS")
)
```

Công thức so các **bộ tiêu chí theo ưu tiên**. Một dòng được giữ nếu:

1. Doanh số **cao hơn** doanh số tại ranh giới; **hoặc**
2. Doanh số **bằng ranh giới** nhưng biên lợi nhuận **cao hơn**; **hoặc**
3. Doanh số và biên **bằng ranh giới**, còn đúng hẹn **cao hơn hoặc bằng** đúng hẹn tại ranh giới.

Các phép `*` hoạt động như **AND**, các phép `+` hoạt động như **OR** trên những mảng điều kiện Boolean; điều kiện cuối dùng `>=` để **giữ cả những dòng thật sự đồng hạng**. Khóa ID không xuất hiện trong `keep` vì đó không phải KPI.

Với N = 4, ranh giới là `(160,25%,94%)`; kết quả **S03, S09, S02, S04, S06** — **5 dòng**. S05 có `(160,25%,90%)`, thấp hơn về tiêu chí thứ ba nên **không đồng hạng theo cả bộ ba**, dù cùng doanh số 160.

**Quan trọng:** ba tỷ lệ/doanh số phải là **số hợp lệ**. Nếu hai tỷ lệ được tính bằng phép chia số thực và hiển thị cùng `94,0%` nhưng giá trị gốc hơi khác nhau, Excel sẽ so **giá trị gốc**, không phải chữ đang hiển thị. Quy tắc đồng hạng phải quyết định dùng giá trị chính xác hay **tỷ lệ đã làm tròn theo chuẩn chính sách**; không tự thêm một mức dung sai mơ hồ để ép các dòng thành đồng hạng.

## 8. Giới hạn N, thay đổi dữ liệu và tính ổn định của kết quả

### 8.1. N cần được kiểm tra trước khi đưa vào `TAKE` hoặc `INDEX`

Các công thức chính giả định `Report!H2` chứa **số nguyên dương**. Để xử lý cả trường hợp người dùng dán văn bản, số âm hoặc số thập phân, có thể bọc công thức Top N đúng dòng như sau:

```excel
=IF(NOT(ISNUMBER($H$2)),"INVALID_N",
   IF(OR($H$2<1,$H$2<>INT($H$2)),"INVALID_N",
      LET(
          ordered,SORTBY(Data!$A$2:$F$11,
              Data!$D$2:$D$11,-1,Data!$E$2:$E$11,-1,
              Data!$F$2:$F$11,-1,Data!$A$2:$A$11,1),
          TAKE(ordered,MIN($H$2,ROWS(ordered)))
      )
   )
)
```

Thứ tự `IF` có chủ đích: **kiểm tra có phải số trước** rồi mới gọi `INT`. Nếu N = 99 trên bảng 10 dòng, `MIN` sẽ giới hạn về **10 dòng**, nhưng báo cáo phải ghi rõ đây là **toàn bộ tập cửa hàng hiện có**, không ngầm gọi là “99 cửa hàng”. Nếu muốn **báo lỗi** khi N vượt số dòng, có thể thay `MIN` bằng một điều kiện kiểm tra riêng và thông báo `N_TOO_LARGE`.

### 8.2. Nếu cần lọc theo vùng trước khi xếp hạng

Giả sử `Report!H3` là vùng người dùng chọn, ví dụ **`Bắc`**. Câu hỏi *“Top 2 trong vùng Bắc”* khác *“Top 2 toàn công ty, sau đó chỉ hiện cửa hàng ở Bắc”*. Nếu cần **Top trong vùng**, phải `FILTER` **dữ liệu trước**, rồi **SORTBY bằng các cột của chính tập đã lọc**:

```excel
=IF(COUNTIF(Data!$C$2:$C$11,$H$3)=0,"NO_MATCH",
   LET(
       subset,FILTER(Data!$A$2:$F$11,Data!$C$2:$C$11=$H$3),
       ordered,SORTBY(subset,
           CHOOSECOLS(subset,4),-1,
           CHOOSECOLS(subset,5),-1,
           CHOOSECOLS(subset,6),-1,
           CHOOSECOLS(subset,1),1),
       TAKE(ordered,MIN(2,ROWS(ordered)))
   )
)
```

Vùng Bắc có S01, S03, S06, S09; theo quy tắc trên, **Top 2 là S03 và S09**. Không dùng `SORTBY(FILTER(Data!A2:F11,...),Data!D2:D11,-1)`: mảng đã lọc có ít dòng hơn nhưng cột khóa **vẫn là cả 10 dòng**, dễ gây lỗi hoặc sai phạm vi.

Trong môi trường có phân quyền theo vùng, **lọc giao diện không thay thế RLS**. Nguồn dữ liệu đưa cho người xem phải đã tuân thủ quyền truy cập trước khi họ xếp hạng hoặc xuất bảng.

### 8.3. Dữ liệu thêm mới hoặc đổi kỳ

Các ví dụ sử dụng vùng cố định `A2:F11` để dễ kiểm tra. Khi có cửa hàng thứ 11, vùng này **không tự mở rộng**. Nên chuyển dữ liệu thành **Excel Table** và đặt tên `StoreKPI`, với cột đúng như tiêu đề:

```excel
=SORTBY(
    StoreKPI[[store_id]:[on_time_pct]],
    StoreKPI[net_sales_million_vnd],-1,
    StoreKPI[margin_pct],-1,
    StoreKPI[on_time_pct],-1,
    StoreKPI[store_id],1
)
```

Công thức mảng động phải đặt **bên ngoài Table** để có chỗ spill; nguồn dữ liệu **có thể** là Table. Một bảng mới thêm dòng sẽ tự được đưa vào `StoreKPI`, còn thứ tự Top N có thể thay đổi do **dữ liệu thật đổi**, không phải do Excel nhớ “vị trí cũ”. Nếu kỳ báo cáo đổi từ tháng sang tuần, phải xác nhận mọi cột dùng **cùng kỳ** trước khi so.

## 9. Vì sao không thể lấy hàng đầu rồi mới xử lý đồng hạng tùy ý?

Một cách làm dễ sai là:

1. Sắp theo **chỉ doanh số** mà không có quy tắc phụ.
2. Lấy 4 dòng đầu vì bảng đang có 4 hàng nổi bật.
3. Nhìn thấy S04 được chọn, tự giải thích S06 bị loại do “thứ hạng kém”.

Vấn đề: dòng nguồn có thể bị **đảo thứ tự**, người dùng Sort thủ công hoặc thêm dữ liệu; nếu tiêu chí phụ chưa được công bố, dòng cuối được chọn có thể thay đổi và **không công bằng**. Tương tự, `SORTBY` đủ bốn khóa cho kết quả xác định nhưng **không tự quyết định chính sách đồng hạng**: việc giữ thêm S06/S05 cần thực hiện ở **bước chọn Top N**, không phải ở hàm sắp.

Ba cách xử lý đáng tin cậy là:

- **Đúng N:** công bố thứ tự phân xử đến **khóa duy nhất**, rồi dùng `TAKE`.
- **Top N theo KPI chính:** xác định **giá trị KPI tại dòng thứ N**, dùng `FILTER` với điều kiện `>= cutoff`.
- **Top N theo bộ KPI:** dùng **so sánh bộ khóa** tại dòng ranh giới, bao gồm mọi giá trị **không kém ranh giới** theo thứ tự ưu tiên, không coi khóa kỹ thuật là chỉ số hiệu quả.

Nếu cần trao thưởng hoặc phân bổ một số suất hữu hạn, quyết định nghiệp vụ cần chốt cách xử lý đồng hạng **trước khi** xem kết quả; không thay quy tắc sau khi thấy tên người hoặc cửa hàng được chọn.

## 10. Lỗi công thức thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `#SPILL!` | Có chữ/số/ô gộp trong vùng cần spill; công thức đặt trong Table. | Dọn vùng kết quả, bỏ merge phù hợp, đặt công thức ngoài Table. |
| `#NAME?` | Phiên bản Excel không hỗ trợ `TAKE`/`CHOOSECOLS`/hàm khác, hoặc gõ sai tên hàm. | Kiểm tra khả năng của bản Excel; dùng biến thể `FILTER`/`SEQUENCE` hoặc công cụ hỗ trợ. |
| `#VALUE!` | `array` và `by_array` của `SORTBY` khác chiều/số dòng, hoặc lỗi kiểu dữ liệu. | Lấy khóa từ **cùng tập hàng**, đặc biệt sau `FILTER`. |
| `#CALC!` | `FILTER` không có kết quả và thiếu đối số `if_empty`, hoặc `TAKE` yêu cầu 0 dòng. | Cung cấp `"NO_MATCH"`, kiểm tra N nguyên dương. |
| Xếp 95% sau 9% bất thường | Có cột tỷ lệ là **văn bản** hoặc nhập `95` thay vì `95%`. | Chuẩn hóa kiểu dữ liệu và cách lưu tỷ lệ. |
| Thứ tự giữa các lần đổi nguồn không ổn định | Không có khóa phân xử hoặc `store_id` bị trùng. | Thêm khóa ổn định duy nhất; kiểm tra tính duy nhất. |
| Top 4 trả 6 dòng | Công thức cố ý giữ đồng hạng ở ranh giới. | Ghi đúng nhãn “Top 4 **bao gồm đồng hạng**”; không cắt bớt âm thầm. |
| Top sau chọn vùng khác Top trước khi chọn | Xếp hạng lại trong tập đã lọc, hoặc lọc sau xếp hạng. | Chốt phạm vi tính Top N trước hay sau bộ lọc. |
| Chọn nhầm tiêu chí phụ | Dùng `F` (đúng hẹn) trước `E` (biên) trong `SORTBY`. | Đối chiếu thứ tự khóa với hợp đồng KPI. |
| Dữ liệu thêm không vào kết quả | Dùng vùng cố định, không tự mở rộng. | Dùng Excel Table hoặc mở rộng phạm vi dữ liệu có kiểm tra. |
| Cùng số hiển thị nhưng không được coi đồng hạng | Giá trị gốc của tỷ lệ là số có phần lẻ khác nhau. | Quy định độ chính xác/việc làm tròn để xếp hạng; kiểm tra số thực. |

### 10.1. Không dùng `IFERROR(...,0)` để che dữ liệu lỗi

Nếu một cửa hàng có **doanh số chưa nạp đủ**, đặt 0 để bảng được sắp “đẹp” có thể đẩy cửa hàng xuống cuối và tạo quyết định sai. Hãy giữ trạng thái `PENDING`, `INVALID`, `NO_DATA` bên cạnh dữ liệu; chỉ xếp hạng khi tập dữ liệu đã được xác nhận **đủ phạm vi**. Nếu mô hình cần xếp hạng **chỉ nhóm hợp lệ**, hãy `FILTER` theo trạng thái hợp lệ trước rồi mới `SORTBY`.

### 10.2. Các phép đo tỷ lệ và mẫu số

`margin_pct` và `on_time_pct` có thể khác độ tin cậy giữa cửa hàng lớn và nhỏ. Ví dụ, đúng hẹn 100% trên 2 đơn **không tương đương** 100% trên 20.000 đơn về độ ổn định thống kê. Nếu dùng tỷ lệ làm tiêu chí xếp hạng, nên công bố **mẫu số tối thiểu**, mức độ đầy đủ và cách xử lý nhóm mẫu nhỏ theo chính sách được duyệt. Không tự kết luận một tỷ lệ cao hơn nghĩa là vận hành tốt hơn về mặt nhân quả.

## 11. Trình bày bảng xếp hạng để người xem hiểu chính sách

Một báo cáo Top N hữu ích nên hiển thị **thứ tự, chỉ số, quy tắc đồng hạng và bối cảnh lọc**, không chỉ các tên cửa hàng.

```text
TOP 4 CỬA HÀNG — 1 KỲ ĐÃ CHỐT
Ưu tiên: doanh số ↓, biên lợi nhuận ↓, đúng hẹn ↓, mã cửa hàng ↑
Chính sách: đúng 4 dòng (mã cửa hàng phân xử thứ tự cuối)

1. S03  180 triệu | biên 22% | đúng hẹn 93%
2. S09  180 triệu | biên 22% | đúng hẹn 93%
3. S02  180 triệu | biên 18% | đúng hẹn 96%
4. S04  160 triệu | biên 25% | đúng hẹn 94%

Lưu ý: S06 bằng S04 về ba KPI kinh doanh, nhưng nằm ngoài 4 vị trí.
```

Nếu đổi sang **Top 4 gồm mọi đồng hạng theo doanh số**, nhãn phải đổi thành **“6 cửa hàng được hiển thị vì có đồng hạng doanh số tại 160 triệu”**. Khi dùng màu hoặc số thứ tự, không gắn nhãn “hạng 5” cho S06 nếu chính sách đồng hạng xem S04 và S06 là **cùng mức KPI**; có thể hiển thị thêm một cột **`sales_rank = 4`** hoặc nhãn **“Cùng nhóm 160”**.

Trong **Excel**, công thức spill là kết quả sống; không nên tự sửa một ô trong giữa vùng spill. Với **Power BI**, có thể dùng measure xếp hạng/TOPN và bộ lọc theo ngữ cảnh, nhưng phải kiểm tra **hành vi đồng hạng của chính hàm DAX** thay vì giả định nó luôn trả đúng N như `TAKE`. **Tableau** và **Looker** có cơ chế sắp/xếp và Top N khác nhau; cách triển khai có thể khác, song hợp đồng **thứ tự ưu tiên, Top N và đồng hạng** phải giống nhau để kết quả được đối soát.

## 12. Bộ kiểm thử chấp nhận bảng Top N

| Ca kiểm thử | Thao tác | Kết quả mong đợi với dữ liệu mẫu |
|---|---|---|
| T01 — Tổng nguồn | Cộng doanh số 10 dòng. | **1.540 triệu VND**. |
| T02 — Đúng thứ tự `SORTBY` | Sắp D ↓, E ↓, F ↓, A ↑. | **S03, S09, S02, S04, S06, S05, S01, S07, S08, S10**. |
| T03 — Top 4 đúng dòng | `TAKE(ordered,4)`. | **S03, S09, S02, S04**; đúng **4** dòng. |
| T04 — Top 4 gồm đồng hạng doanh số | Cutoff doanh số = **160**. | **6** dòng: S03, S09, S02, S04, S06, S05. |
| T05 — Top 4 gồm đồng hạng đủ ba KPI | Cutoff `(160,25%,94%)`. | **5** dòng: S03, S09, S02, S04, S06. |
| T06 — Giảm N từ 4 xuống 2 | Thay `Report!H2=2`. | Top đúng dòng: **S03, S09**; đồng hạng doanh số: **S03, S09, S02**. |
| T07 — Tăng N đến 10 | Thay H2=10. | Trả toàn bộ **10** dòng ở cả ba chính sách. |
| T08 — Lọc vùng trước xếp | Chọn `Bắc`, lấy Top 2. | **S03, S09**; không lẫn cửa hàng vùng khác. |
| T09 — Đảo vị trí dòng nguồn | Hoán đổi hai dòng `Data` nhưng giữ ID và KPI. | Thứ tự **không đổi** nhờ khóa ID duy nhất. |
| T10 — ID trùng/thiếu | Sửa trùng một `store_id` trong bản thử. | Kiểm tra tính duy nhất **FAIL**; không công bố bảng xếp hạng như dữ liệu đúng. |
| T11 — N không hợp lệ | Thử H2=0, âm, văn bản hoặc số lẻ. | Thông báo `INVALID_N`/Data Validation chặn, không lặng lẽ tính Top. |
| T12 — Spill bị chặn | Gõ giá trị vào một ô thuộc vùng kết quả. | Excel báo `#SPILL!`; loại vật cản và kiểm tra lại. |

### 12.1. Kiểm tra khóa và các giá trị đầu vào

Với mỗi cửa hàng tại `Data!A2`, có thể đặt một cột kiểm tra ngoài vùng nguồn hoặc dùng công thức kiểm thử:

```excel
=AND(A2<>"",COUNTIF($A$2:$A$11,A2)=1,
     ISNUMBER(D2),D2>=0,
     ISNUMBER(E2),E2>=0,E2<=1,
     ISNUMBER(F2),F2>=0,F2<=1)
```

Kéo xuống 10 dòng; yêu cầu **10/10 TRUE** trước khi phát hành. Với chỉ số lợi nhuận hoặc doanh số có thể âm trong bối cảnh khác, phải **đổi điều kiện miền giá trị theo hợp đồng chỉ số**, không áp giới hạn ví dụ này một cách máy móc.

Có thể kiểm tra tổng doanh số của dữ liệu gốc và bảng sắp:

```excel
=SUM(Data!$D$2:$D$11)
=SUM(CHOOSECOLS(Report!A5#,4))
```

Cả hai phải bằng **1.540 triệu VND** khi `Report!A5#` là bảng sắp đủ 10 dòng. Dấu `#` trong `A5#` là **toán tử tham chiếu toàn bộ vùng spill**; nếu ô đầu bị lỗi hoặc công thức đổi chỗ, tham chiếu phải cập nhật tương ứng.

**Không** dùng tổng của Top 4 để đối chiếu tổng toàn bộ cửa hàng. Top 4 chỉ là **một tập con**; muốn kiểm tra tính toàn vẹn, phải so thứ tự sắp đầy đủ trước, rồi kiểm tra riêng những dòng được chọn theo từng chính sách.

## 13. Bài tập thực hành

Dùng **đúng 10 cửa hàng và quy ước ở mục 2**, cho `Report!H2 = 4`. Các phần bài tập **chưa phải đáp án**; hãy thử công thức trước khi xem phần tự đối chiếu.

1. Viết `SORTBY` sắp theo doanh số giảm, biên lợi nhuận giảm, đúng hẹn giảm, `store_id` tăng. Cho biết ba cửa hàng đầu và lý do S02 đứng sau S09 dù đúng hẹn cao hơn.
2. Viết `LET` + `TAKE` lấy **đúng 4 dòng**. Nêu ID của bốn cửa hàng. Nếu người dùng đảo thứ tự các dòng nguồn nhưng không đổi dữ liệu, Top 4 có đổi không?
3. Tính **doanh số ranh giới** tại vị trí thứ 4 và liệt kê các cửa hàng trong chính sách **bao gồm đồng hạng theo doanh số**. Vì sao số dòng khác 4?
4. Nếu đồng hạng được định nghĩa bằng cả **doanh số, biên lợi nhuận và đúng hẹn**, số dòng là bao nhiêu? Vì sao S05 bị loại nhưng S06 được giữ?
5. Đổi `H2` thành **2**. Tính danh sách đúng 2 dòng, danh sách gồm đồng hạng theo doanh số và danh sách gồm đồng hạng theo ba KPI.
6. Viết công thức `RANK.EQ` xếp hạng doanh số. Cho biết hạng của S02, S04 và S01. Vì sao không thể dùng một mình `RANK.EQ` để phân xử biên lợi nhuận?
7. Chỉ chọn vùng **Bắc** rồi lấy Top 2 theo chính các tiêu chí cũ. Dòng nào được chọn? Vì sao lọc **sau** khi lấy Top 2 toàn công ty có thể cho kết quả khác?
8. Bạn đưa `SORTBY` vào bên trong một Excel Table và gặp `#SPILL!`. Hãy giải thích và sửa mà không chép tay kết quả.
9. Một quản lý muốn trao **đúng bốn suất** nhưng lại yêu cầu công bằng cho cửa hàng đồng hạng cả ba KPI. Những quyết định chính sách nào phải được thống nhất trước khi phát hành danh sách?
10. Có một cửa hàng được thêm mới nhưng chưa có dữ liệu doanh số, Excel tạm đặt 0. Có nên đưa vào bảng Top N ngay như một kết quả hợp lệ không? Cần kiểm tra gì?

### Đáp án tự đối chiếu

1. Công thức mục 3.2. Ba dòng đầu **S03, S09, S02**. Biên 22% của S03/S09 ưu tiên hơn biên 18% của S02 dù S02 đúng hẹn 96%.
2. Công thức mục 4, kết quả **S03, S09, S02, S04**. Khi khóa `store_id` duy nhất và công thức đúng, hoán đổi thứ tự hàng nguồn **không đổi** thứ tự sau `SORTBY`.
3. Doanh số tại dòng thứ tư là **160 triệu**; cả **S03, S09, S02, S04, S06, S05** được giữ (**6** dòng). `FILTER` đưa vào mọi dòng có doanh số ≥160, không cắt đồng hạng ở 4 dòng.
4. Có **5 dòng**: **S03, S09, S02, S04, S06**. S04/S06 đều `(160,25%,94%)`; S05 có đúng hẹn **90%**, thấp hơn tiêu chí thứ ba.
5. Top 2 đúng dòng **S03, S09**. Theo doanh số tại ranh giới **180**: **S03, S09, S02** (**3 dòng**). Theo cả ba KPI, ranh giới `(180,22%,93%)`: **S03, S09** (**2 dòng**); S02 có biên 18%, không đồng hạng.
6. `=RANK.EQ(D2,$D$2:$D$11,0)` và sao chép theo dòng; **S02 hạng 1**, **S04 hạng 4**, **S01 hạng 7**. Chỉ số hạng này dựa **một cột D**, không biết tiêu chí E/F.
7. Top 2 Bắc là **S03, S09**. Xếp hạng trong vùng phải lọc nguồn trước; nếu lấy Top 2 toàn công ty rồi lọc, số lượng trong một vùng có thể ít hơn 2 và bỏ lỡ cửa hàng tiếp theo của vùng.
8. Công thức mảng động cần tràn sang các ô bên cạnh/bên dưới và **không spill bên trong vùng Excel Table**. Đặt công thức **ngoài Table**, dọn các ô cản và dùng Table chỉ làm nguồn bằng structured references.
9. Chọn **đúng 4 suất** với quy tắc phân xử (ưu tiên KPI tiếp theo, vòng kiểm tra, quy tắc phê duyệt) hoặc cho phép **mở rộng số suất khi đồng hạng**; phải công bố ý nghĩa `store_id` chỉ là khóa kỹ thuật và không mặc định nó phản ánh hiệu suất.
10. **Không tự động.** Phải phân biệt **doanh số 0 đã xác nhận** với **chưa có dữ liệu**. Kiểm tra trạng thái nạp, kỳ, định nghĩa KPI, tỷ lệ E/F và khóa cửa hàng; chỉ xếp khi dữ liệu hợp lệ và có chính sách xử lý nhóm mới.

## 14. Checklist đưa bảng xếp hạng vào báo cáo BI

| Nội dung cần xác nhận | Tiêu chí hoàn thành |
|---|---|
| **Mục tiêu quyết định** | Báo cáo Top N phục vụ trao thưởng, theo dõi hiệu suất hay cảnh báo? |
| **Định nghĩa KPI** | Doanh số, biên lợi nhuận, đúng hẹn có cùng kỳ, phạm vi, đơn vị và điều kiện đủ dữ liệu? |
| **Grain** | Một dòng cho một cửa hàng/kỳ; ID duy nhất và không trùng dữ liệu khi join. |
| **Thứ tự ưu tiên** | `SORTBY` sắp đúng doanh số ↓, biên ↓, đúng hẹn ↓, ID ↑ hoặc quy tắc đã phê duyệt. |
| **Ý nghĩa Top N** | Đúng N dòng hay Top N bao gồm đồng hạng? Đồng hạng theo KPI nào? |
| **Khóa phân xử** | Có khóa duy nhất để ổn định thứ tự; không giả coi khóa kỹ thuật là KPI. |
| **Tham số N** | Số nguyên dương, được giới hạn/kiểm soát và hiển thị trên tiêu đề. |
| **Bộ lọc** | Xếp trong phạm vi đã chọn hay xếp toàn bộ rồi lọc? Kết quả và nhãn khớp. |
| **Nguồn động** | Có Excel Table, spill không bị cản, công thức nằm ngoài Table. |
| **Chất lượng** | Không nhầm dữ liệu thiếu thành 0; các tỷ lệ đúng kiểu, mẫu số và độ chính xác. |
| **Đối soát** | Tổng nguồn 1.540; Top 4 đúng dòng 4; theo doanh số 6; theo ba KPI 5. |
| **Bảo mật** | Bảng xếp hạng và export chỉ chứa cửa hàng người xem được cấp quyền. |
| **Đa công cụ** | Excel, Power BI, Tableau, Looker dùng cùng chính sách Top N và đồng hạng. |

**Ghi nhớ:** `SORTBY` trả lời **“xếp thứ tự theo những tiêu chí nào, ưu tiên ra sao?”**; `TAKE` trả lời **“lấy đúng bao nhiêu dòng đầu?”**; `FILTER` với giá trị ranh giới trả lời **“những dòng đồng hạng nào cần được giữ thêm?”**. Trong BI, quy tắc đồng hạng phải là **quyết định nghiệp vụ minh bạch**, không phải tác dụng phụ của vị trí hàng Excel. Khi kết hợp thứ tự có khóa phân xử, phạm vi lọc rõ ràng, dữ liệu hợp lệ và kiểm thử ranh giới, bảng Top N mới đáng tin để hỗ trợ ra quyết định.
