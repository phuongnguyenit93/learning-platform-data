# Tra cứu hai chiều theo mã sản phẩm và tháng báo cáo

## 1. Vì sao BI cần tra cứu theo cả sản phẩm lẫn tháng?

Trong báo cáo kinh doanh, câu hỏi **“Sản phẩm SP03 đạt doanh thu bao nhiêu trong tháng 03/2026?”** không thể được giải quyết chỉ bằng một chiều tra cứu. Người phân tích phải xác định đồng thời:

- **Dòng** chứa mã sản phẩm `SP03`.
- **Cột** đại diện cho kỳ báo cáo `03/2026`.
- **Ô giao nhau** chứa chỉ số được yêu cầu, đúng đơn vị và trạng thái dữ liệu.

Tình huống thường gặp là bảng Excel có **mã sản phẩm ở cột đầu** và **các tháng ở hàng tiêu đề**. Một file khác có **mục tiêu doanh thu** cùng cấu trúc. Người quản lý muốn chọn sản phẩm và tháng để thấy **thực tế, kế hoạch, chênh lệch và tỷ lệ đạt mục tiêu** mà không phải tìm ô thủ công.

Đây là **tra cứu hai chiều (two-way lookup)**: lấy dữ liệu bằng **hai khóa tọa độ**. Nó khác với dùng hai tiêu chí `MaSP` và `Ky` để tra trên **bảng dài**, dù cả hai có thể giải cùng câu hỏi nghiệp vụ.

Bài thuộc chương **Tra cứu và đối chiếu Excel** của module **BUSINESS_INTELLIGENCE**. Các nguyên tắc về khóa, chỉ số, kỳ, đối soát và cập nhật có thể dùng khi chuẩn hóa báo cáo bằng **Excel**, hoặc tổ chức nguồn dữ liệu cho **Power BI, Tableau và Looker**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định đúng **bảng nguồn, cột khóa dòng, hàng khóa cột và miền giá trị**.
2. Tra cứu bằng **INDEX + MATCH + MATCH**, giải thích vị trí dòng/cột tương đối.
3. Viết phiên bản hiện đại với **XLOOKUP lồng nhau** hoặc **INDEX + XMATCH + XMATCH** khi Excel hỗ trợ.
4. Chuẩn hóa **mã sản phẩm và kỳ tháng** để tránh sai vì text, ngày, số hoặc khoảng trắng.
5. Phát hiện **khóa không có, khóa bị trùng, ô trống, số 0 thật và lỗi công thức**.
6. So **thực tế với mục tiêu** bằng cùng cặp sản phẩm–tháng và đối soát tổng theo hàng/cột.
7. Quyết định khi nào nên giữ bảng rộng, khi nào nên **unpivot thành bảng dài** rồi dùng SUMIFS/PivotTable hoặc mô hình BI.
8. Thiết kế bộ kiểm thử, bài tập và quy trình cập nhật an toàn cho báo cáo lặp lại.

## 2. Hiểu đúng hình dạng dữ liệu và độ hạt

Một bảng doanh thu dạng **rộng (wide)** thường như sau:

| | Tháng 01 | Tháng 02 | Tháng 03 | Tháng 04 |
|---|---:|---:|---:|---:|
| SP01 | Giá trị | Giá trị | Giá trị | Giá trị |
| SP02 | Giá trị | Giá trị | Giá trị | Giá trị |
| SP03 | Giá trị | Giá trị | Giá trị | Giá trị |

**Cột đầu** biểu diễn chiều **sản phẩm**, còn **hàng tiêu đề** biểu diễn chiều **thời gian**. Mỗi ô giao nhau có một giá trị tổng hợp cho **một sản phẩm × một tháng**. Đây là **độ hạt logic** của phép đo, dù về vật lý các giá trị đang được trải thành nhiều cột.

Để tra cứu đáng tin cậy, cần cam kết:

- Mỗi **`MaSP`** xuất hiện **một lần** trong danh sách dòng của bảng này.
- Mỗi **tháng** xuất hiện **một lần** trên hàng tiêu đề.
- Tất cả ô trong miền dữ liệu biểu thị **cùng một chỉ số, cùng đơn vị và cùng quy tắc ghi nhận**.
- Nếu số liệu chưa có, ô **trống hoặc có trạng thái thiếu dữ liệu**; không tự coi là doanh thu bằng 0.
- Nguồn **doanh thu thực tế** và **mục tiêu** có khóa và kỳ tương ứng; nếu khác phạm vi thì phải nêu rõ.

### 2.1. Không nhầm “tra cứu hai chiều” với “join hai bảng”

- **INDEX/MATCH hai chiều:** tìm một ô từ một **ma trận**.
- **XLOOKUP một chiều:** tìm một khóa rồi trả một giá trị hoặc một hàng/cột, có thể **lồng hai lần** để lấy ô.
- **SUMIFS nhiều điều kiện:** tính tổng những dòng trên **bảng dài** thỏa đồng thời mã sản phẩm và kỳ.
- **Join/merge:** bổ sung thuộc tính hoặc dữ liệu từ **bảng khác** theo khóa.
- **Unpivot:** biến tên cột tháng thành giá trị của cột `Ky` và một cột `DoanhThu`.

Những kỹ thuật này liên quan nhau nhưng không thay thế nhau trong mọi cấu trúc.

## 3. Tình huống xuyên suốt và cấu trúc workbook

Giả sử một nhóm BI chuẩn bị báo cáo doanh thu thuần vận hành theo tháng năm 2026. Tất cả giá trị bên dưới tính bằng **triệu VND**; là số liệu **minh họa đã chốt và đối soát**, không tự động đồng nghĩa doanh thu kế toán.

Workbook có ba trang:

1. **`DT_Thang`:** ma trận doanh thu thực tế.
2. **`KH_Thang`:** ma trận kế hoạch/mục tiêu doanh thu.
3. **`TraCuu`:** vùng người dùng chọn mã sản phẩm, kỳ và đọc kết quả.

Mã sản phẩm dạng text `SP01`, `SP02`… được xem là **khóa nghiệp vụ duy nhất** trong mỗi ma trận. Các kỳ đều là **ngày đầu tháng thực sự của Excel**, chỉ được định dạng hiển thị thành `yyyy-mm`; chúng **không phải chuỗi** `"2026-03"`.

### 3.1. Trang DT_Thang: doanh thu thực tế

Đặt dữ liệu ở miền **A1:E6**:

| Dòng Excel | A: MaSP | B: 2026-01 | C: 2026-02 | D: 2026-03 | E: 2026-04 |
|---:|---|---:|---:|---:|---:|
| **2** | SP01 | 120 | 135 | 150 | 145 |
| **3** | SP02 | 80 | 84 | 90 | 96 |
| **4** | SP03 | 60 | 72 | 68 | 75 |
| **5** | SP04 | 40 | 45 | 50 | 48 |
| **6** | SP05 | 100 | 95 | 110 | 120 |

Lưu ý về ô tiêu đề:

- `B1` chứa ngày thực `01/01/2026`, hiển thị `2026-01`.
- `C1` chứa `01/02/2026`, hiển thị `2026-02`.
- `D1` chứa `01/03/2026`, hiển thị `2026-03`.
- `E1` chứa `01/04/2026`, hiển thị `2026-04`.
- Ô `A1` chứa tên cột `MaSP`; không nằm trong miền khóa tháng.

**Miền khóa dòng:** `DT_Thang!$A$2:$A$6`.

**Miền khóa cột:** `DT_Thang!$B$1:$E$1`.

**Ma trận giá trị:** `DT_Thang!$B$2:$E$6`.

Ký hiệu `$A$2:$A$6` là tham chiếu **tuyệt đối**; khi sao chép công thức sang nơi khác, địa chỉ cố định không tự dịch.

### 3.2. Trang KH_Thang: mục tiêu theo cùng khóa

Trang **`KH_Thang`** dùng cùng cấu trúc A1:E6, các tháng tiêu đề cũng là **ngày thực**:

| Dòng Excel | A: MaSP | B: 2026-01 | C: 2026-02 | D: 2026-03 | E: 2026-04 |
|---:|---|---:|---:|---:|---:|
| **2** | SP01 | 125 | 130 | 145 | 150 |
| **3** | SP02 | 85 | 85 | 95 | 100 |
| **4** | SP03 | 65 | 70 | 70 | 80 |
| **5** | SP04 | 42 | 47 | 52 | 50 |
| **6** | SP05 | 98 | 100 | 105 | 115 |

Mục tiêu là **doanh thu triệu VND theo một sản phẩm × một tháng**, không phải doanh thu theo từng cửa hàng. Nếu nguồn mục tiêu thực tế được lập ở cấp cửa hàng–sản phẩm–tháng, phải có quy tắc tổng hợp lên đúng độ hạt trước khi tra cứu, tránh lấy ngẫu nhiên một dòng.

### 3.3. Trang TraCuu: đầu vào và đầu ra

| Ô | Vai trò | Giá trị minh họa |
|---|---|---|
| `B2` | **Mã sản phẩm cần tra** | `SP03` (text) |
| `B3` | **Tháng cần tra** | ngày `01/03/2026`, hiển thị `2026-03` |
| `B4` | **Doanh thu thực tế** | 68 triệu VND |
| `B5` | **Mục tiêu** | 70 triệu VND |
| `B6` | **Chênh lệch thực tế − mục tiêu** | −2 triệu VND |
| `B7` | **Tỷ lệ đạt mục tiêu** | 97,14% |
| `B8` | **Trạng thái/kiểm soát** | Đã chốt, đủ dữ liệu, khóa hợp lệ |

**Kết quả kỳ vọng:** tìm `SP03` trên dòng thứ ba của miền A2:A6; tìm `2026-03` ở cột thứ ba của miền B1:E1. Ô giao là `D4 = 68`.

## 4. INDEX: lấy giá trị theo vị trí dòng và cột

Hàm `INDEX` trong cách dùng dạng mảng có cấu trúc:

~~~excel
=INDEX(array;row_num;column_num)
~~~

Nếu `array` là ma trận `DT_Thang!$B$2:$E$6`, thì:

~~~excel
=INDEX(DT_Thang!$B$2:$E$6;3;3)
~~~

trả về **68** vì:

- Dòng **3** tính từ `B2:E2` là **hàng Excel 4**, tương ứng `SP03`.
- Cột **3** tính từ `B2:B6` là **cột Excel D**, tương ứng tháng 03.
- Hai con số **3;3** là **vị trí tương đối trong miền giá trị**, **không phải** hàng 3 và cột C của worksheet.

Nhập cố định `3;3` chỉ có ích khi giải thích. Nếu thêm hoặc sắp xếp lại sản phẩm/tháng, vị trí có thể đổi. Ta cần tìm vị trí bằng `MATCH`.

## 5. MATCH: xác định tọa độ bằng khóa thực tế

Cú pháp:

~~~excel
=MATCH(lookup_value;lookup_array;match_type)
~~~

Trong trường hợp này, **`match_type = 0`** có nghĩa là **khớp chính xác**.

### 5.1. Xác định dòng theo mã sản phẩm

Tại `TraCuu`, với `B2="SP03"`:

~~~excel
=MATCH($B$2;DT_Thang!$A$2:$A$6;0)
~~~

Kết quả là **3**, vì `SP03` là phần tử thứ ba của `A2:A6`.

### 5.2. Xác định cột theo tháng

Nếu `B3` là **ngày Excel thực** `01/03/2026`:

~~~excel
=MATCH($B$3;DT_Thang!$B$1:$E$1;0)
~~~

Kết quả là **3**, vì tháng 03 là phần tử thứ ba của `B1:E1`.

**Vì sao bắt buộc dùng 0?** Nếu bỏ đối số cuối, `MATCH` mặc định dùng kiểu so khớp có tính xấp xỉ trong nhiều trường hợp. Điều đó có thể chọn một sản phẩm/tháng **không đúng khóa**, đặc biệt khi danh sách chưa được sắp hợp lệ. Với mã sản phẩm và tháng báo cáo cần **đúng chính xác**, luôn chủ động nêu `0`.

## 6. Công thức tra cứu hai chiều INDEX + MATCH + MATCH

Đặt tại **`TraCuu!B4`**:

~~~excel
=INDEX(
    DT_Thang!$B$2:$E$6;
    MATCH($B$2;DT_Thang!$A$2:$A$6;0);
    MATCH($B$3;DT_Thang!$B$1:$E$1;0)
)
~~~

Dòng đầu của `INDEX` chọn miền giá trị; `MATCH` thứ nhất tìm **vị trí dòng**, `MATCH` thứ hai tìm **vị trí cột**.

~~~mermaid
flowchart LR
    A["TraCuu!B2 = SP03"] --> B["MATCH mã trong A2:A6 = 3"]
    C["TraCuu!B3 = 01/03/2026"] --> D["MATCH kỳ trong B1:E1 = 3"]
    B --> E["INDEX(B2:E6; 3; 3)"]
    D --> E
    E --> F["68 triệu VND"]
~~~

### 6.1. Công thức cho mục tiêu

Tại **`TraCuu!B5`**, dùng **KH_Thang**:

~~~excel
=INDEX(
    KH_Thang!$B$2:$E$6;
    MATCH($B$2;KH_Thang!$A$2:$A$6;0);
    MATCH($B$3;KH_Thang!$B$1:$E$1;0)
)
~~~

Với `SP03`, tháng 03/2026, kết quả **70 triệu VND**. Không dùng vị trí dòng/cột tìm được từ bảng `DT_Thang` để index thẳng sang `KH_Thang` nếu hai bảng có thể **khác thứ tự dòng hoặc cột**. Tìm khóa **trong chính bảng mục tiêu** giúp tránh phụ thuộc thứ tự vật lý.

### 6.2. Chênh lệch và tỷ lệ đạt

Giả sử cả hai giá trị đã xác minh hợp lệ, tại **`B6`**:

~~~excel
=B4-B5
~~~

Kết quả **68 − 70 = −2 triệu VND**.

Tại **`B7`**:

~~~excel
=IF(B5=0;NA();B4/B5)
~~~

Kết quả **68/70 ≈ 97,14%** khi định dạng ô dạng Percentage với hai chữ số thập phân.

`NA()` biểu thị **không thể đánh giá tỷ lệ khi mục tiêu bằng 0**, thay vì báo 0% hoặc 100% giả. Khi triển khai báo cáo chính thức, nên dùng một trường **trạng thái/giải thích** tương ứng với `#N/A` hoặc phép hiển thị trống có ghi chú. Nếu `B4` hay `B5` chưa xác minh, **không tính chênh lệch/tỷ lệ như giá trị chính thức**.

### 6.3. Vì sao không lấy trung bình các tỷ lệ?

Tỷ lệ đạt mục tiêu cho toàn danh mục là:

~~~text
Tỷ lệ đạt toàn danh mục = SUM(DoanhThuThucTe) / SUM(MucTieu)
~~~

**Không** lấy trung bình không trọng số `B7` của từng sản phẩm vì mẫu số mục tiêu của các sản phẩm khác nhau. Một nhóm có mục tiêu 500 triệu đóng góp vào kết quả tổng khác nhóm chỉ có mục tiêu 20 triệu.

## 7. Tham chiếu tuyệt đối, tương đối và kiểu dữ liệu đầu vào

### 7.1. Tại sao cần dấu `$`?

| Tham chiếu | Khi sao chép công thức | Khi nào dùng |
|---|---|---|
| `B2` | Hàng và cột có thể dịch | Giá trị của dòng hiện tại trong bảng. |
| `$B$2` | Cố định hàng 2, cột B | Ô chọn mã sản phẩm trên trang TraCuu. |
| `B$1` | Giữ hàng 1, cột thay đổi | Sao công thức ngang theo tiêu đề tháng. |
| `$A2` | Giữ cột A, hàng thay đổi | Sao công thức dọc theo danh sách mã. |
| `$B$2:$E$6` | Miền cố định | Ma trận nguồn đã xác định. |

Trong công thức tra cứu tại `B4`, `$B$2` và `$B$3` là hai **ô nhập thông số**, không phải phần tử thuộc ma trận. Cố định chúng giúp sao chép công thức mà không đổi nguồn khóa.

### 7.2. Mã sản phẩm nên là text ổn định

Nếu mã là `"0015"`, đổi thành số `15` sẽ làm mất hai số 0 đầu. Các hệ thống cũng có thể dùng `SP01` và `sp01` không nhất quán. Cần:

- Nhập/đọc mã sản phẩm theo **kiểu text**.
- Chuẩn hóa khoảng trắng và định dạng tại tầng nguồn.
- Giữ một bảng danh mục mã hợp lệ và kiểm tra khóa trùng.
- Không dùng **tên sản phẩm** làm khóa vì tên có thể thay đổi hoặc trùng.
- Không gộp mã sản phẩm với tên rồi dùng nhãn hiển thị làm khóa tra cứu.

Excel thường **không phân biệt chữ hoa/chữ thường** trong `MATCH` văn bản thông thường. Nếu hệ thống nguồn phân biệt `sp01` và `SP01` là hai mã khác, phải chuẩn hóa/quản lý danh mục phù hợp trước khi áp dụng `MATCH`.

## 8. Tháng báo cáo: ngày thực, không chỉ nhãn nhìn thấy

Một ô định dạng hiển thị `2026-03` có thể là:

1. **Ngày thực 01/03/2026**, được hiển thị `yyyy-mm`.
2. **Chuỗi text** `"2026-03"`.
3. **Một ngày khác trong tháng**, ví dụ `15/03/2026`, nhưng lại bị định dạng chỉ hiện `yyyy-mm`.

Ba trường hợp **nhìn giống nhau nhưng so khớp không giống nhau**.

### 8.1. Tạo khóa tháng bằng DATE

Ở `TraCuu!B3`, có thể nhập công thức:

~~~excel
=DATE(2026;3;1)
~~~

Sau đó định dạng `yyyy-mm`. Ô có kiểu ngày Excel nên `MATCH(B3;DT_Thang!B1:E1;0)` có thể khớp với `D1=DATE(2026;3;1)`.

Nếu người dùng chọn **bất kỳ ngày nào trong tháng**, chuẩn hóa về **ngày đầu tháng**:

~~~excel
=DATE(YEAR(B3);MONTH(B3);1)
~~~

Tuy nhiên, **không đặt công thức này ngay trong B3 nếu B3 đang là ô đầu vào ngày** vì sẽ tạo tham chiếu vòng. Có thể đặt ở `C3` để dùng làm **khóa tháng đã chuẩn hóa**, rồi thay `$B$3` trong phép tra bằng `$C$3`.

### 8.2. Kiểm tra kiểu và hiển thị

~~~excel
=ISNUMBER(B3)
~~~

Với ngày Excel hợp lệ, kết quả thường là **TRUE** do Excel lưu ngày bằng số seri. Nhưng **ISNUMBER = TRUE** không tự chứng minh đó là ngày đầu tháng đúng lịch; còn phải kiểm tra:

~~~excel
=AND(ISNUMBER(B3);DAY(B3)=1)
~~~

Nếu nguồn cố ý dùng khóa tháng dạng text `yyyy-mm`, có thể chuẩn hóa **cả hai bên thành text cùng quy tắc**. Không trộn khóa text với ngày thật rồi cố che lỗi bằng giá trị mặc định 0. Khi làm việc với định dạng locale, dùng `DATE(YEAR;MONTH;1)` thường rõ hơn việc ép từ một chuỗi ngày mơ hồ.

### 8.3. Tháng mới chưa có trong tiêu đề

Nếu `B3` chọn 05/2026 nhưng bảng chỉ tới 04/2026, phép `MATCH` tháng sẽ trả **`#N/A`**. Đây là tín hiệu **không tìm thấy kỳ trong ma trận**, **không phải** doanh thu tháng 05 bằng 0. Cần phân biệt:

- **Chưa đến kỳ**.
- **Kỳ đã đến nhưng nguồn chưa được nạp**.
- **Kỳ đã có dữ liệu nhưng cấu trúc bảng chưa cập nhật**.
- **Kỳ không có giao dịch được xác nhận bằng 0**.

Lý do phải đến từ trạng thái dữ liệu hoặc người sở hữu nguồn, không đoán chỉ từ lỗi MATCH.

## 9. XLOOKUP lồng nhau: cách viết hiện đại

Trong những phiên bản Excel có **XLOOKUP** và hỗ trợ mảng động thích hợp (ví dụ Microsoft 365), có thể lồng hai `XLOOKUP` để tra ô giao nhau.

### 9.1. Tìm tháng trước, rồi tìm sản phẩm

Đặt tại `TraCuu!B4`:

~~~excel
=XLOOKUP(
    $B$2;
    DT_Thang!$A$2:$A$6;
    XLOOKUP(
        $B$3;
        DT_Thang!$B$1:$E$1;
        DT_Thang!$B$2:$E$6;
        NA();
        0
    );
    NA();
    0
)
~~~

**Diễn giải:**

1. `XLOOKUP` **bên trong** tìm tháng trên hàng B1:E1 và trả về **cột giá trị tương ứng cho cả năm sản phẩm**.
2. `XLOOKUP` **bên ngoài** tìm mã trên A2:A6 và trả về giá trị **đúng sản phẩm** trong cột vừa tìm.
3. `0` ở vị trí `match_mode` yêu cầu **khớp chính xác**.
4. `NA()` đánh dấu không tìm thấy; người triển khai nên đưa thông báo thân thiện ở giao diện sau khi kiểm tra khóa/kỳ.

Kết quả `SP03`, tháng 03 là **68**.

**Lưu ý phiên bản:** `XLOOKUP` không có trong một số phiên bản Excel cũ; biểu thức trả về mảng có thể phụ thuộc khả năng xử lý mảng của bản Excel. Khi phải chia sẻ workbook cho người dùng phiên bản không hỗ trợ, dùng **INDEX + MATCH + MATCH**.

### 9.2. Tìm sản phẩm trước, rồi tìm tháng

Một biểu thức tương đương:

~~~excel
=XLOOKUP(
    $B$3;
    DT_Thang!$B$1:$E$1;
    XLOOKUP(
        $B$2;
        DT_Thang!$A$2:$A$6;
        DT_Thang!$B$2:$E$6;
        NA();
        0
    );
    NA();
    0
)
~~~

Lần này tra sản phẩm trước để trả cả **hàng doanh thu của SP03**, rồi chọn tháng trên hàng đó. Đầu ra vẫn là **một số**. Dùng cách nào cũng cần giữ miền khóa và miền giá trị **cùng kích thước tương ứng**.

### 9.3. INDEX + XMATCH + XMATCH

Nếu Excel có `XMATCH`, có thể dùng cú pháp tương tự `MATCH` với khả năng mới:

~~~excel
=INDEX(
    DT_Thang!$B$2:$E$6;
    XMATCH($B$2;DT_Thang!$A$2:$A$6;0);
    XMATCH($B$3;DT_Thang!$B$1:$E$1;0)
)
~~~

Đối với hai khóa cần **đúng chính xác**, lợi ích quan trọng không phải là dùng hàm mới bằng mọi giá, mà là **công thức diễn đạt rõ hai chiều** và vẫn có phép kiểm soát dữ liệu.

## 10. So sánh INDEX/MATCH, XLOOKUP, VLOOKUP và HLOOKUP

| Cách làm | Mức phù hợp với bảng sản phẩm × tháng | Lưu ý |
|---|---|---|
| **INDEX + MATCH + MATCH** | **Rất phù hợp** và rộng rãi tương thích. | Hai vị trí được tìm độc lập; dùng `0` để khớp chính xác. |
| **INDEX + XMATCH + XMATCH** | Phù hợp trong Excel hỗ trợ XMATCH. | Dùng đúng chế độ khớp và kiểm soát phiên bản. |
| **XLOOKUP lồng nhau** | Phù hợp, dễ hiểu như hai lần tìm khóa. | Cần phiên bản có XLOOKUP/mảng động phù hợp. |
| **VLOOKUP + MATCH** | Có thể dùng cho bảng mã sản phẩm ở cột trái. | Phải xác định đúng chỉ số cột trong `table_array`, rủi ro khi chèn cột. |
| **HLOOKUP + MATCH** | Có thể dùng khi tháng nằm trên hàng đầu. | Vị trí hàng phải được tính đúng; dễ nhầm nếu thêm dòng tiêu đề. |
| **Tra thủ công hoặc dùng số cột cố định** | Chỉ phù hợp kiểm tra một lần. | Dễ sai khi thêm/sắp xếp lại mã/tháng. |
| **SUMIFS trên bảng dài** | Tốt khi cần **tổng hợp** theo nhiều khóa. | Không nên dùng để che trùng khóa khi kỳ vọng một bản ghi duy nhất. |

### 10.1. VLOOKUP + MATCH chính xác

Với nguồn `DT_Thang!$A$1:$E$6`, công thức:

~~~excel
=VLOOKUP(
    $B$2;
    DT_Thang!$A$2:$E$6;
    MATCH($B$3;DT_Thang!$A$1:$E$1;0);
    FALSE
)
~~~

**Vì sao MATCH trên A1:E1 thay vì B1:E1?** Đối số `col_index_num` của `VLOOKUP` đếm cột từ **A** trong `table_array = A2:E6`. Đối với tháng 03 tại cột D, `MATCH` trên A1:E1 trả **4** (A là cột 1), khớp chỉ số cột D. Nếu MATCH trên B1:E1 trả **3** nhưng dùng trực tiếp làm cột VLOOKUP, hàm lấy cột C tức tháng 02, **sai kỳ mà không báo lỗi**.

`FALSE` buộc VLOOKUP **khớp chính xác mã sản phẩm**.

**Cẩn trọng với việc chèn cột:** VLOOKUP dùng chỉ số cột tương đối; nếu công thức được viết với số `4` cố định hoặc miền/hàng tháng không cập nhật đồng bộ, kết quả có thể sai. INDEX/MATCH hai chiều có cấu trúc tọa độ rõ hơn.

## 11. Khóa duy nhất: tra đúng vị trí chưa chắc đúng dữ liệu

Các hàm `MATCH`, `XLOOKUP` thường trả **lần khớp đầu tiên** theo quy tắc tìm kiếm mặc định. Nếu có **hai dòng SP03** trong cùng bảng, công thức vẫn có thể trả một con số mà không cảnh báo rằng dữ liệu đang có **khóa trùng**.

Tương tự, nếu tiêu đề tháng 03 xuất hiện hai lần, tra cứu có thể lấy cột tháng 03 đầu tiên, bỏ qua cột còn lại.

### 11.1. Kiểm tra khóa sản phẩm và tháng

Trước khi dùng kết quả chính thức:

~~~excel
=COUNTIF(DT_Thang!$A$2:$A$6;$B$2)
~~~

Kết quả kỳ vọng **1** cho mã được chọn.

~~~excel
=COUNTIF(DT_Thang!$B$1:$E$1;$B$3)
~~~

Kết quả kỳ vọng **1** cho tháng được chọn.

| Kết quả COUNTIF | Diễn giải |
|---:|---|
| **0** | Không có khóa trong phạm vi; kiểm tra nhập sai hoặc chưa có dữ liệu. |
| **1** | Tìm đúng một khóa ở chiều đó. |
| **Từ 2 trở lên** | Trùng khóa; không nên chọn bản ghi đầu tiên và coi là kết quả chuẩn. |

**Đếm 1 ở từng chiều là điều kiện cần, chưa đủ**: phải kiểm tra **kiểu dữ liệu, định nghĩa chỉ số, phạm vi, trạng thái chốt** và việc ô giao nhau có số hợp lệ hay không.

### 11.2. Phân biệt không tìm thấy với trùng khóa

Trên trang `TraCuu` có thể tạo thông báo kiểm tra riêng:

~~~excel
=IF($B$2="";"Chưa chọn mã";
   IF(COUNTIF(DT_Thang!$A$2:$A$6;$B$2)=0;"Không tìm thấy mã";
      IF(COUNTIF(DT_Thang!$A$2:$A$6;$B$2)>1;"Trùng mã";
         "Mã hợp lệ"
      )
   )
)
~~~

Tạo một ô kiểm tra tháng tương tự, đổi `A2:A6` thành `B1:E1` và dùng `B3`.

Một thông báo **“Không tìm thấy”** không nên tự đổi thành `0`. Một thông báo **“Trùng mã”** phải được xử lý ở nguồn theo đúng **độ hạt**: có thể dữ liệu cần thêm chiều cửa hàng/kênh, hoặc dữ liệu bị nạp lặp.

## 12. Xử lý #N/A, ô trống, số 0 thật và lỗi khác

### 12.1. Không dùng IFERROR(...;0) một cách máy móc

Công thức này trông tiện:

~~~excel
=IFERROR(INDEX(...);0)
~~~

nhưng **không nên dùng để công bố KPI** vì một lỗi khóa tháng, mã không tồn tại, miền sai hoặc dữ liệu nguồn lỗi có thể bị biến thành **doanh thu 0**. Người xem sẽ hiểu là không bán được hàng dù hệ thống thực ra chưa tra được số.

Nếu muốn thông báo thân thiện khi không tìm được khóa:

~~~excel
=IFNA(
    INDEX(
        DT_Thang!$B$2:$E$6;
        MATCH($B$2;DT_Thang!$A$2:$A$6;0);
        MATCH($B$3;DT_Thang!$B$1:$E$1;0)
    );
    "Không tìm thấy mã hoặc tháng"
)
~~~

`IFNA` xử lý **`#N/A`**, không nuốt toàn bộ mọi loại lỗi như `IFERROR`. Tuy vậy, `IFNA` vẫn **không phát hiện khóa trùng** và thông báo trên chỉ là nguyên nhân thường gặp, cần kiểm tra thêm. Khi báo cáo phải có **số để tính toán tiếp**, nên đặt **trạng thái ở ô riêng** thay vì trộn text với số trong cùng cột measure.

### 12.2. Excel có thể biến ô trống được tham chiếu thành số 0

Trong một số ngữ cảnh trả giá trị, truy cập một ô nguồn trống bằng `INDEX` có thể khiến kết quả hiển thị như **0**. Do đó, nếu ô nguồn trống có nghĩa **chưa nhận dữ liệu**, cần kiểm tra ô giao **trước khi coi số 0 là thật**.

Với dữ liệu đã bảo đảm **hai khóa tồn tại duy nhất**, có thể dùng:

~~~excel
=IF(
    ISBLANK(
        INDEX(DT_Thang!$B$2:$E$6;
              MATCH($B$2;DT_Thang!$A$2:$A$6;0);
              MATCH($B$3;DT_Thang!$B$1:$E$1;0))
    );
    "Chưa nhận dữ liệu";
    INDEX(DT_Thang!$B$2:$E$6;
          MATCH($B$2;DT_Thang!$A$2:$A$6;0);
          MATCH($B$3;DT_Thang!$B$1:$E$1;0))
)
~~~

**Giới hạn:** `ISBLANK` nhận biết **ô thật sự rỗng**, nhưng một ô có **công thức trả chuỗi rỗng `""`** không nhất thiết được `ISBLANK` xem là trống. Cần thống nhất cách nguồn biểu diễn dữ liệu thiếu và nên có **cột/bảng trạng thái tải và kiểm tra chất lượng** riêng.

Nếu một ô là **0 thật** và kỳ đã chốt, phải giữ **0**. Nếu **mục tiêu bằng 0**, phép tính `Actual/Target` không xác định theo quy tắc hiện tại, không trả “đạt 100%”.

### 12.3. Thứ tự ưu tiên xử lý lỗi

1. **Kiểm tra quyền và phạm vi** của người dùng.
2. **Kiểm tra trạng thái kỳ**: đã chốt, tạm, chưa nhận, lỗi.
3. **Kiểm tra hai khóa** có tồn tại, đúng kiểu và duy nhất.
4. **Kiểm tra ô giá trị** là số hợp lệ, zero thật hay giá trị thiếu.
5. **Tính actual, target, gap và tỷ lệ** khi đủ điều kiện.
6. **Hiển thị thông điệp rõ** và cho phép chọn lại mã/kỳ hoặc xem trạng thái nguồn.

Đừng dùng một thông điệp “Không có dữ liệu” cho tất cả các nguyên nhân. Đặc biệt, **không có quyền xem** không có nghĩa **không có giao dịch**.

## 13. Tạo vùng tra cứu có kiểm soát cho người dùng

### 13.1. Data Validation giảm lỗi gõ khóa

Đối với `TraCuu!B2`, có thể tạo **Data Validation → List** từ danh sách mã sản phẩm **duy nhất, hợp lệ**. Đối với `B3`, dùng danh sách tháng được phép hoặc một ô chọn ngày được chuẩn hóa thành đầu tháng.

Cách làm này giảm lỗi nhập `SP 03`, `sp03 `, `2026/3`, nhưng **không thay thế kiểm tra** trong công thức vì người dùng có thể dán giá trị, dữ liệu nguồn thay đổi hoặc danh sách chưa được cập nhật.

### 13.2. Thiết kế giao diện tra cứu

Một vùng đơn giản:

~~~text
TRA CỨU DOANH THU THEO SẢN PHẨM VÀ THÁNG

Mã sản phẩm:       [ SP03      ]
Kỳ báo cáo:        [ 2026-03   ]  (ngày thực 01/03/2026)
Trạng thái kỳ:     [ Đã chốt   ]

Doanh thu thực tế:   68 triệu VND
Mục tiêu:            70 triệu VND
Gap:                 -2 triệu VND
Đạt mục tiêu:        97,14%

Nguồn: DT_Thang + KH_Thang | Kỳ đã kiểm chứng: 03/2026
~~~

Nếu `B2` hoặc `B3` chưa được chọn, hiển thị **“Chọn mã sản phẩm và tháng”** thay vì một số 0. Với số liệu chưa chốt, có thể hiển thị trạng thái tạm được phép, nhưng không gắn nhãn kết quả cuối.

### 13.3. Công thức có cổng khóa trước khi tra

Một cách giảm việc tra nhầm **cho ma trận doanh thu** là kiểm tra cả hai khóa:

~~~excel
=IF(OR($B$2="";$B$3="");"Chưa chọn đủ";
   IF(AND(
      COUNTIF(DT_Thang!$A$2:$A$6;$B$2)=1;
      COUNTIF(DT_Thang!$B$1:$E$1;$B$3)=1
   );
      INDEX(DT_Thang!$B$2:$E$6;
            MATCH($B$2;DT_Thang!$A$2:$A$6;0);
            MATCH($B$3;DT_Thang!$B$1:$E$1;0));
      "Không tìm thấy hoặc trùng khóa"
   )
)
~~~

Đây là **ví dụ hướng dẫn logic**, chưa kiểm tra thiếu số trong ô giao và **trộn số với text** trong một ô, nên không dùng trực tiếp ô kết quả này làm nguồn cho KPI số học mà không có tầng kiểm soát riêng.

**Thiết kế tốt hơn trong báo cáo chính thức:** một ô/khu vực **kiểm tra điều kiện**, một ô số **chỉ cho giá trị số hợp lệ**, và một ô **thông báo trạng thái**. Khi thiếu hoặc sai, không công bố tỷ lệ đạt mục tiêu như một kết quả hợp lệ.

## 14. Đối soát toàn ma trận: tra cứu một ô chưa đủ

Hàm tra cứu có thể đúng cho một ô nhưng nguồn tổng thể vẫn có **thiếu sản phẩm, thừa tháng, số sai hoặc tổng không khớp**. Cần lập các **control totals** để kiểm chứng trước khi dùng số cho quyết định.

### 14.1. Tổng theo từng sản phẩm

| MaSP | Tổng doanh thu 01–04/2026 (triệu VND) | Tổng mục tiêu (triệu VND) |
|---|---:|---:|
| SP01 | 120 + 135 + 150 + 145 = **550** | 125 + 130 + 145 + 150 = **550** |
| SP02 | 80 + 84 + 90 + 96 = **350** | 85 + 85 + 95 + 100 = **365** |
| SP03 | 60 + 72 + 68 + 75 = **275** | 65 + 70 + 70 + 80 = **285** |
| SP04 | 40 + 45 + 50 + 48 = **183** | 42 + 47 + 52 + 50 = **191** |
| SP05 | 100 + 95 + 110 + 120 = **425** | 98 + 100 + 105 + 115 = **418** |
| **Tổng** | **1.783** | **1.809** |

Kiểm tra trực tiếp:

~~~excel
=SUM(DT_Thang!B2:E6)
=SUM(KH_Thang!B2:E6)
~~~

Kết quả lần lượt là **1.783** và **1.809 triệu VND**.

### 14.2. Tổng theo từng tháng

| Tháng | Doanh thu thực tế | Mục tiêu | Gap thực tế − mục tiêu |
|---|---:|---:|---:|
| 2026-01 | **400** | **415** | **−15** |
| 2026-02 | **431** | **432** | **−1** |
| 2026-03 | **468** | **467** | **+1** |
| 2026-04 | **484** | **495** | **−11** |
| **Tổng** | **1.783** | **1.809** | **−26** |

Tổng qua **dòng** và tổng qua **cột** phải trùng:

~~~text
Thực tế: 550 + 350 + 275 + 183 + 425
        = 400 + 431 + 468 + 484
        = 1.783 triệu VND

Mục tiêu: 550 + 365 + 285 + 191 + 418
         = 415 + 432 + 467 + 495
         = 1.809 triệu VND

Gap toàn kỳ = 1.783 − 1.809 = −26 triệu VND
Tỷ lệ đạt   = 1.783 / 1.809 ≈ 98,56%
~~~

**Lưu ý:** Hai tổng theo hàng/cột khớp nhau có nghĩa phép cộng trong ma trận **nhất quán nội bộ**, chưa chứng minh **toàn bộ giao dịch nguồn đã được nạp đủ**. Cần thêm đối soát với bảng nguồn, số sản phẩm/kỳ dự kiến và dấu kiểm chất lượng.

### 14.3. Cẩn thận với SUM bỏ qua ô trống

`SUM` thường bỏ qua ô trống. Vì vậy bảng có một ô **chưa nhận dữ liệu** vẫn có thể cho ra một tổng số trông bình thường. Cần kiểm tra **số ô có giá trị, số kỳ/sản phẩm đầy đủ và trạng thái chốt**, không coi tổng Excel tự động là bằng chứng đầy đủ.

Với ma trận năm sản phẩm × bốn tháng, có **20 cặp sản phẩm–tháng kỳ vọng**. Nếu tất cả kỳ và nguồn phải đầy đủ, cần xác minh **20 ô đủ điều kiện** (bao gồm 0 hợp lệ) trước khi công bố tổng chính thức.

## 15. Bảng rộng hay bảng dài: khi nào dùng SUMIFS?

Bảng dạng rộng thuận tiện cho **báo cáo trình bày** khi số tháng giới hạn. Nhưng để mở rộng qua nhiều kỳ, lọc thêm vùng/kênh, ghép mục tiêu và xây dashboard, dạng **dài (long/tidy)** thường dễ quản lý hơn.

### 15.1. Unpivot thành một dòng trên mỗi sản phẩm × tháng

Từ ma trận thực tế, tạo bảng:

| MaSP | Ky | DoanhThuTrieuVND |
|---|---|---:|
| SP01 | 2026-01 | 120 |
| SP01 | 2026-02 | 135 |
| SP01 | 2026-03 | 150 |
| SP01 | 2026-04 | 145 |
| SP02 | 2026-01 | 80 |
| ... | ... | ... |
| SP03 | 2026-03 | 68 |
| ... | ... | ... |
| SP05 | 2026-04 | 120 |

Có **20 dòng** khi tất cả cặp sản phẩm–tháng tồn tại (5 sản phẩm × 4 tháng). Các giá trị `Ky` nên là **ngày đầu tháng kiểu Date**. Nếu một ô nguồn trống, cách unpivot của công cụ có thể bỏ qua/giữ giá trị thiếu tùy bước thực thi; cần kiểm tra **tập 20 cặp kỳ vọng**, không chỉ số dòng thực tế.

### 15.2. SUMIFS khi một cặp chỉ có một dòng

Giả sử bảng dài đặt tại trang `DT_Dai` trong:

- `A2:A21`: `MaSP`.
- `B2:B21`: `Ky` (ngày đầu tháng Excel).
- `C2:C21`: `DoanhThuTrieuVND`.

Công thức:

~~~excel
=SUMIFS(DT_Dai!$C$2:$C$21;
        DT_Dai!$A$2:$A$21;$B$2;
        DT_Dai!$B$2:$B$21;$B$3)
~~~

Với `TraCuu!B2=SP03` và `B3=01/03/2026`, kết quả **68**.

Tuy nhiên, `SUMIFS` là **phép tổng hợp**, không phải kiểm tra khóa duy nhất. Nếu nguồn vô tình có **hai dòng SP03–03/2026**, SUMIFS cộng cả hai; nếu thiếu dòng, thường trả **0**. Do đó:

~~~excel
=COUNTIFS(DT_Dai!$A$2:$A$21;$B$2;
          DT_Dai!$B$2:$B$21;$B$3)
~~~

phải bằng **1** nếu hợp đồng quy định **một sản phẩm–tháng chỉ có một bản ghi**. Nếu độ hạt nguồn là **giao dịch chi tiết** có nhiều dòng/sản phẩm/tháng, COUNTIFS có thể lớn hơn 1 **một cách hợp lệ**, và SUMIFS mới là phép tính đúng theo định nghĩa.

### 15.3. Với giao dịch ngày, phải lọc khoảng tháng

Nếu nguồn `Fact_Daily` có cột **ngày giao dịch thực**, không chỉ ngày đầu tháng:

- `A2:A1000`: MaSP.
- `B2:B1000`: NgayGiaoDich (ngày thực).
- `C2:C1000`: GiaTriVND.

Tổng doanh thu tháng được chọn:

~~~excel
=SUMIFS(
    Fact_Daily!$C$2:$C$1000;
    Fact_Daily!$A$2:$A$1000;$B$2;
    Fact_Daily!$B$2:$B$1000;">="&$B$3;
    Fact_Daily!$B$2:$B$1000;"<"&EDATE($B$3;1)
)
~~~

Điều kiện lấy từ **ngày đầu tháng được chọn** đến **trước ngày đầu tháng kế tiếp**. Nó phù hợp cả khi cột nguồn chứa **ngày giờ Excel**. Nếu B3 không phải ngày đầu tháng, hãy chuẩn hóa trước; không dùng trực tiếp một ngày 15/03 rồi mong tính cả tháng 03.

**Lưu ý đơn vị:** bảng `Fact_Daily` này minh họa **VND**, không phải triệu VND; nếu so với ma trận tính theo triệu VND, phải **quy đổi chia cho 1.000.000** tại tầng chuẩn hóa hoặc measure có nhãn rõ, không so trực tiếp.

## 16. Đặc biệt thận trọng với khóa trùng, sai độ hạt và thay đổi cấu trúc

### 16.1. Một mã xuất hiện hai lần có thể hợp lệ ở bảng chi tiết

Nếu bảng dữ liệu chứa **MaSP + MaCuaHang + Ky**, `SP03` xuất hiện nhiều dòng vì nhiều cửa hàng. `MATCH("SP03";A:A;0)` trên bảng đó chỉ trả một dòng đầu tiên: không phải toàn bộ doanh thu SP03.

Các phương án hợp lệ:

- **Tổng hợp trước** về **một dòng/sản phẩm × tháng** bằng PivotTable, Power Query hoặc SQL.
- **Giữ bảng dài** và dùng `SUMIFS` trên các dòng được phép cộng.
- **Bổ sung chiều tra cứu** như cửa hàng nếu câu hỏi nghiệp vụ cần một sản phẩm × cửa hàng × tháng.

Không xóa các dòng trùng mã một cách máy móc nếu thực tế đó là **nhiều cửa hàng hoặc nhiều giao dịch hợp lệ**.

### 16.2. Header tháng trùng hoặc đổi tên

Nếu hai cột cùng là `2026-03`, `MATCH` trả một cột đầu. Nếu cột bị đổi từ ngày thực sang text khi export CSV, `MATCH` có thể không tìm ra.

Cần kiểm tra **schema/kiểu header khi làm mới**, xác minh danh sách kỳ duy nhất và mapping kỳ nếu công cụ nguồn tự sinh tên cột. Không coi thêm tháng mới là “chỉ kéo thêm một cột” khi công thức phạm vi vẫn khóa đến E.

### 16.3. Mục tiêu thay đổi sau công bố

Target có thể có **phiên bản** hoặc ngày hiệu lực. Nếu mục tiêu SP03 tháng 03 được điều chỉnh từ **70** sang **75**, tỷ lệ đạt sẽ thay đổi từ **97,14%** sang **90,67%**, dù doanh thu thực tế vẫn **68**.

Cần biết:

- Số liệu mục tiêu **phiên bản nào** được phê duyệt cho kỳ?
- Có giữ mục tiêu cũ để so với kế hoạch ban đầu không?
- Mục tiêu mới có áp dụng hồi tố hay chỉ từ ngày có hiệu lực?
- Người nhận báo cáo có được thông báo rằng **định nghĩa/target thay đổi** không?

Đừng thay dữ liệu mục tiêu trong workbook được dùng nhiều nơi mà không có dấu vết.

## 17. Power Query và mô hình BI khi dữ liệu mở rộng

### 17.1. Quy trình thay ma trận tĩnh bằng luồng chuẩn hóa

~~~mermaid
flowchart LR
    A["Nguồn doanh thu, mã sản phẩm và thời gian"] --> B["Chuẩn hóa khóa, đơn vị, kỳ"]
    B --> C["Tổng hợp theo MaSP × Ky"]
    C --> D["Kiểm tra cặp khóa, tổng tiền, kỳ"]
    D --> E["Bảng dài: MaSP | Ky | Actual"]
    F["Kế hoạch đã phê duyệt"] --> G["Bảng dài: MaSP | Ky | Target"]
    G --> H["Semantic model hoặc trang tra cứu"]
    E --> H
    H --> I["Excel / Power BI / Tableau / Looker"]
~~~

Mỗi luồng dữ liệu cần có **trạng thái chốt, nguồn và phiên bản**; số liệu thực tế chưa đủ kỳ không được tự đưa vào mẫu số đánh giá hoàn thành mục tiêu chính thức.

### 17.2. Các bước Power Query minh họa

1. **Import** bảng nguồn; xác nhận `MaSP` kiểu text, các cột doanh thu kiểu number và đơn vị đúng.
2. Giữ `MaSP`, chọn các cột tháng để **Unpivot Columns**.
3. Đổi cột `Attribute` thành `Ky`, `Value` thành `DoanhThuTrieuVND`.
4. Phân tích kỳ thành **ngày đầu tháng** với quy tắc định dạng nguồn cụ thể, không ép chuỗi ngày mơ hồ.
5. Đối soát **số cặp khóa**, tổng tiền theo sản phẩm/tháng và tháng kỳ vọng.
6. Làm tương tự với bảng target, đồng thời kiểm tra phiên bản mục tiêu.
7. Giữ hai bảng riêng hoặc ghép theo `MaSP + Ky` **sau khi kiểm tra tính duy nhất**. Nếu ghép hai phía bị trùng khóa, doanh thu/mục tiêu có thể bị nhân dòng.
8. Tải bảng dài vào Excel Data Model hoặc hệ thống BI; giữ ma trận rộng chỉ như **dạng trình bày** nếu người dùng cần.

### 17.3. Khi nào có thể dùng một bảng fact chung?

Nếu dữ liệu actual và target **cùng độ hạt** và đã thống nhất cùng `MaSP, Ky`, có thể tạo một bảng với:

| MaSP | Ky | ActualTrieuVND | TargetTrieuVND |
|---|---|---:|---:|
| SP03 | 2026-03 | 68 | 70 |

Nhưng nếu actual là **giao dịch chi tiết** còn target là **một dòng/sản phẩm–tháng**, join trực tiếp target vào từng giao dịch sẽ **lặp mục tiêu** và làm SUM(Target) tăng sai. Nên tổng hợp actual trước hoặc thiết kế các fact khác nhau cùng liên kết qua chiều sản phẩm/lịch và dùng measures đúng độ hạt.

## 18. Đối chiếu với SQL và các công cụ BI

Bài tập Excel là mô hình nhỏ của một câu hỏi dùng chung: **lọc đúng sản phẩm và tháng để trả một KPI nhất quán**.

### 18.1. SQL trên bảng dài

Giả sử warehouse có bảng `fact_product_month` đã tổng hợp, **một dòng/MaSP × Ky**, cột `actual_vnd` và `target_vnd` cùng đơn vị VND, kỳ dạng ngày đầu tháng:

~~~sql
-- Ví dụ cú pháp PostgreSQL; dữ liệu ở đây là VND.
SELECT
    product_code,
    month_key,
    actual_vnd,
    target_vnd,
    actual_vnd - target_vnd AS gap_vnd,
    CASE
        WHEN target_vnd > 0
        THEN actual_vnd::numeric / target_vnd
        ELSE NULL
    END AS attainment_rate
FROM fact_product_month
WHERE product_code = 'SP03'
  AND month_key = DATE '2026-03-01';
~~~

Để kết quả có thể đối chiếu với **68** và **70 triệu VND** trong ma trận, bảng SQL ở ví dụ phải có `actual_vnd = 68000000`, `target_vnd = 70000000`. Chênh lệch là **−2.000.000 VND**, đạt **97,14%**.

Nếu bảng warehouse không bảo đảm duy nhất `product_code, month_key`, truy vấn có thể trả **nhiều dòng** và cần xử lý độ hạt ở nguồn; không dùng `LIMIT 1` để che vấn đề.

### 18.2. Excel, Power BI, Tableau, Looker

| Công cụ | Triển khai phù hợp | Điểm cần xác minh |
|---|---|---|
| **Excel** | INDEX/MATCH/MATCH, XLOOKUP lồng, Data Validation, PivotTable, SUMIFS trên bảng dài. | Ngày thực vs text, tham chiếu phạm vi, khóa trùng và khả năng refresh. |
| **Power BI** | Bảng fact sản phẩm–tháng, bảng chiều sản phẩm/lịch, measures Actual/Target/Gap/Attainment. | Độ hạt, quan hệ, filter context và không cộng các tỷ lệ hàng. |
| **Tableau** | Dữ liệu dạng dài, chọn sản phẩm/tháng bằng filters, tổng hợp theo đúng level of detail. | Join và quan hệ nhiều-nhiều; không suy số 0 từ kỳ thiếu dữ liệu. |
| **Looker** | Explore có dimension sản phẩm/tháng và các measures được quản trị trong semantic model. | Khóa chính, join fanout, filter, giới hạn quyền và định nghĩa metric. |

Không nhất thiết phải **chuyển từng công thức Excel thành một hàm tương tự** trong công cụ khác. Điều nên chuyển là **hợp đồng số liệu**: mã sản phẩm, kỳ, chỉ số, đơn vị, trạng thái dữ liệu và cách đối soát.

## 19. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `#N/A` khi tra mã SP03 | Mã không tồn tại hoặc có ký tự/khoảng trắng khác. | Kiểm tra `COUNTIF`, kiểu text và danh mục mã. |
| `#N/A` khi tra tháng | Ô chọn là text, header là ngày; hoặc chưa có kỳ. | Dùng ngày đầu tháng thực, kiểm tra `ISNUMBER`, `MATCH` và danh sách kỳ. |
| Trả tháng 02 khi chọn tháng 03 | Sai `col_index_num` trong VLOOKUP hoặc MATCH trên sai miền. | Đảm bảo MATCH đếm cột từ đúng `table_array`, hoặc dùng INDEX/MATCH hai chiều. |
| Công thức trả số nhưng không đúng | Mã hoặc tháng trùng, lấy bản ghi đầu tiên. | Kiểm tra khóa duy nhất; xử lý đúng grain. |
| Thêm tháng 05 nhưng không tra được | Miền nguồn vẫn `B:E`. | Mở rộng vùng/Excel Table hoặc chuyển sang bảng dài được quản trị. |
| Ô thiếu số trông như 0 | Tham chiếu ô rỗng/IFERROR che lỗi. | Kiểm tra trạng thái nguồn và `ISBLANK` phù hợp. |
| Tỷ lệ đạt bị chia 0 | Target bằng 0 hoặc chưa có. | Trả N/A và giải thích, không tự gán 100%. |
| Hai bảng actual/target trả lệch sản phẩm | Giả định cùng thứ tự dòng/cột. | Tra khóa độc lập trên từng bảng. |
| Tổng mục tiêu bị nhân đôi | Join mục tiêu tháng vào nhiều giao dịch. | Đối soát grain và tổng trước/sau join. |
| SUMIFS trả 0 nhưng nguồn chưa có dòng | SUMIFS không phân biệt không khớp và tổng bằng 0. | Kiểm tra `COUNTIFS` và trạng thái đầy đủ. |
| Tổng đúng nhưng báo cáo một ô sai | Dữ liệu bị chuyển giữa hai mã/tháng, tổng triệt tiêu chênh lệch. | Đối soát từng cặp khóa, theo sản phẩm và theo tháng. |
| File người dùng không nhận XLOOKUP | Phiên bản Excel không hỗ trợ. | Dùng INDEX/MATCH/MATCH và kiểm thử môi trường. |
| Đổi target làm báo cáo lịch sử đổi số | Không quản lý phiên bản mục tiêu. | Lưu target version, ngày hiệu lực và lịch sử phê duyệt. |

## 20. Bài tập độc lập: tra cứu theo sản phẩm và tháng

**Bộ dữ liệu mới**, không cộng với ví dụ `SP01`–`SP05` ở trên. Một cửa hàng có bốn sản phẩm, ba tháng **01–03/2026 đã chốt**, đơn vị **triệu VND**. Mỗi mã xuất hiện một lần và các tiêu đề tháng đều là **ngày đầu tháng kiểu Excel Date**, được định dạng `yyyy-mm`.

Trang `Actual` (A1:D5):

| A: MaSP | B: 2026-01 | C: 2026-02 | D: 2026-03 |
|---|---:|---:|---:|
| P11 | 30 | 36 | 45 |
| P12 | 20 | 25 | 24 |
| P13 | 50 | 48 | 54 |
| P14 | 10 | 12 | 15 |

Trang `Target` (A1:D5), cấu trúc tương ứng:

| A: MaSP | B: 2026-01 | C: 2026-02 | D: 2026-03 |
|---|---:|---:|---:|
| P11 | 32 | 34 | 44 |
| P12 | 22 | 24 | 28 |
| P13 | 48 | 50 | 52 |
| P14 | 12 | 13 | 16 |

Trang `TraCuu`:

- `B2`: nhập mã `P12`.
- `B3`: ngày thực `DATE(2026;3;1)`.
- `B4`: actual.
- `B5`: target.
- `B6`: gap.
- `B7`: tỷ lệ đạt mục tiêu.

### Yêu cầu

1. Xác định miền khóa sản phẩm, khóa tháng và giá trị của trang `Actual`.
2. Viết công thức **INDEX + MATCH + MATCH** tra `P12` tháng 03.
3. Viết công thức tương ứng trên trang `Target`.
4. Tính **gap** và **tỷ lệ đạt** của `P12` tháng 03; giải thích ý nghĩa.
5. Tính tổng actual, target, gap và tỷ lệ đạt của **toàn bộ ba tháng** bằng phép tổng có kiểm soát.
6. Tính tổng thực tế và mục tiêu riêng cho **tháng 03**; đối chiếu kết quả với tổng theo sản phẩm.
7. Nếu bảng Actual có thêm **một dòng P12 trùng**, vì sao công thức vẫn có thể trả số nhưng không đáng tin? Nêu cách phát hiện.
8. Nếu `B3` chứa chuỗi `"2026-03"` thay vì ngày thực, cần xử lý thế nào?
9. Nếu chọn tháng 04 chưa có trong ma trận, có nên hiển thị **actual = 0** không?
10. Đề xuất cách đổi dữ liệu sang bảng dài và dùng `SUMIFS` nếu dự án mở rộng thêm kênh bán và cửa hàng.

### Hướng dẫn tự đối chiếu

**Câu 1.** Trang Actual:

- Khóa dòng: `Actual!$A$2:$A$5`.
- Khóa cột: `Actual!$B$1:$D$1`.
- Giá trị: `Actual!$B$2:$D$5`.

**Câu 2.** Tại `TraCuu!B4`:

~~~excel
=INDEX(Actual!$B$2:$D$5;
       MATCH($B$2;Actual!$A$2:$A$5;0);
       MATCH($B$3;Actual!$B$1:$D$1;0))
~~~

Kết quả **24 triệu VND**.

**Câu 3.** Tại `TraCuu!B5`:

~~~excel
=INDEX(Target!$B$2:$D$5;
       MATCH($B$2;Target!$A$2:$A$5;0);
       MATCH($B$3;Target!$B$1:$D$1;0))
~~~

Kết quả **28 triệu VND**.

**Câu 4.**

~~~text
Gap = 24 − 28 = −4 triệu VND
Tỷ lệ đạt = 24 / 28 × 100% ≈ 85,71%
~~~

`P12` chưa đạt mục tiêu của tháng 03, thiếu **4 triệu VND**; không suy diễn nguyên nhân từ riêng hai con số này.

**Câu 5.**

~~~text
Tổng actual:
  P11: 30 + 36 + 45 = 111
  P12: 20 + 25 + 24 = 69
  P13: 50 + 48 + 54 = 152
  P14: 10 + 12 + 15 = 37
  Tổng = 111 + 69 + 152 + 37 = 369 triệu VND

Tổng target:
  P11: 32 + 34 + 44 = 110
  P12: 22 + 24 + 28 = 74
  P13: 48 + 50 + 52 = 150
  P14: 12 + 13 + 16 = 41
  Tổng = 110 + 74 + 150 + 41 = 375 triệu VND

Gap toàn kỳ = 369 − 375 = −6 triệu VND
Tỷ lệ đạt toàn kỳ = 369 / 375 × 100% = 98,40%
~~~

**Câu 6.**

~~~text
Tháng 03 actual = 45 + 24 + 54 + 15 = 138 triệu VND
Tháng 03 target = 44 + 28 + 52 + 16 = 140 triệu VND
Gap tháng 03 = −2 triệu VND

Các tháng còn lại:
  Jan actual 110, target 114
  Feb actual 121, target 121
  Mar actual 138, target 140
  Tổng actual 110+121+138 = 369
  Tổng target 114+121+140 = 375
~~~

**Câu 7.** `MATCH` thường lấy lần khớp đầu tiên; kiểm tra `COUNTIF(Actual!$A$2:$A$5;$B$2)` có phải 1 trên dữ liệu nguồn sau cập nhật hay không. Khi thêm dòng, **mở rộng phạm vi kiểm tra và miền tra cứu** tương ứng; không loại dòng trùng trước khi biết nó là lỗi hay một độ hạt hợp lệ.

**Câu 8.** Chuẩn hóa đầu vào sang ngày `01/03/2026` bằng `DATE(2026;3;1)` hoặc công thức chuyển đổi chuỗi có quy tắc; đặt định dạng `yyyy-mm`. Không trộn chuỗi với ngày thực.

**Câu 9.** **Không.** `#N/A` do thiếu header không có nghĩa doanh thu bằng 0. Hiển thị “Chưa có kỳ báo cáo này” hoặc trạng thái dữ liệu phù hợp.

**Câu 10.** Dùng bảng dài `MaSP, CuaHang, Kenh, Ky, DoanhThu` ở độ hạt đúng; tổng hợp theo `MaSP + Ky` khi yêu cầu tra chung các cửa hàng, hoặc dùng **SUMIFS** với đủ các tiêu chí cần lọc. Kiểm tra trùng và số tiền trước/sau chuyển.

## 21. Checklist trước khi đưa tra cứu hai chiều vào báo cáo

- [ ] Xác định **một ô giao nhau** đại diện cho chỉ số nào, ở độ hạt nào.
- [ ] Mã sản phẩm có **kiểu text ổn định** và danh mục hợp lệ.
- [ ] Tiêu đề tháng có **kiểu dữ liệu thống nhất**, tốt nhất ngày đầu tháng thực.
- [ ] Không có **mã trùng** ở hàng khóa hoặc **tháng trùng** ở tiêu đề.
- [ ] INDEX nhận đúng **miền giá trị**, không lẫn hàng tiêu đề hoặc cột khóa.
- [ ] MATCH/XMATCH dùng **khớp chính xác** khi tra mã và tháng.
- [ ] Tham chiếu tuyệt đối/tương đối được dùng đúng khi sao công thức.
- [ ] Bảng Actual và Target được tra **độc lập theo khóa**, không giả định cùng thứ tự.
- [ ] Actual/Target cùng **kỳ, phạm vi, định nghĩa và đơn vị**.
- [ ] **#N/A, thiếu kỳ, khóa trùng, ô trống, số 0 thật** có cách xử lý riêng.
- [ ] Không dùng `IFERROR(...;0)` để che lỗi nguồn hay dữ liệu chưa nhận.
- [ ] Gap là `Actual − Target`; tỷ lệ đạt có kiểm soát target bằng 0/thiếu.
- [ ] Đối soát **từng cặp mã–tháng, tổng theo sản phẩm, theo tháng và toàn bộ**.
- [ ] Khi số lượng kỳ/chiều tăng, cân nhắc **Power Query + bảng dài + SUMIFS/PivotTable**.
- [ ] Mọi bảng phục vụ quyết định có **trạng thái chốt, phiên bản mục tiêu, nguồn và ngày cập nhật**.
- [ ] Công thức được thử trên **phiên bản Excel và cấu hình dấu phân cách** thực tế của người dùng.

**Ghi nhớ:** Tra cứu hai chiều đúng nghĩa là tìm **một sản phẩm và một tháng duy nhất** để lấy giá trị tại giao điểm. `INDEX + MATCH + MATCH` là nền tảng vững chắc, `XLOOKUP` lồng nhau là lựa chọn hiện đại khi được hỗ trợ, còn `SUMIFS` phù hợp hơn với dữ liệu dạng dài cần tổng hợp. Trên hết, số trả về chỉ đáng tin khi **khóa, kỳ, đơn vị, độ hạt và trạng thái dữ liệu** đều được kiểm chứng.
