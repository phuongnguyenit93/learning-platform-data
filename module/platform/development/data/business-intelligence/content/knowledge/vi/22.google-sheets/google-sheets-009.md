# Sửa lỗi tiêu đề, cột trộn kiểu, giá trị ngày và tham số trong QUERY

Một bảng Google Sheets có thể nhìn rất bình thường: có tiêu đề, ngày đặt hàng, số lượng và tiền bán. Nhưng khi dùng hàm **QUERY** để lọc đơn theo tháng hoặc cộng tiền theo kênh, một số dòng lại biến mất, ngày không lọc đúng hoặc kết quả chỉ còn tiêu đề. Nguyên nhân thường nằm ở **vùng dữ liệu và số hàng tiêu đề**, **cột có nhiều kiểu dữ liệu**, **ngày đang được lưu thành văn bản** hoặc **tham số được ghép vào câu truy vấn sai cách**.

Trong chương **Google Sheets** của mô-đun **Business Intelligence (BI)**, bài này hướng dẫn cách chẩn đoán và sửa bốn nhóm lỗi trên bằng một bảng đơn hàng mẫu. Người học sẽ hiểu cú pháp QUERY, chuẩn hóa dữ liệu bằng cột phụ, lọc ngày bằng date literal, tạo truy vấn phụ thuộc lựa chọn của người dùng và đối soát kết quả trước khi dùng trong báo cáo.

> **Nguyên tắc:** QUERY chỉ xử lý đúng khi **vùng nguồn, hàng tiêu đề, kiểu dữ liệu và điều kiện truy vấn** được xác định rõ. Một dòng không xuất hiện trong kết quả chưa chắc đã không tồn tại trong nguồn; có thể giá trị của nó đã bị QUERY coi là NULL do cột trộn kiểu.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Hiểu ba đối số của **QUERY(data, query, headers)** và chọn đúng số hàng tiêu đề.
2. Sửa vùng dữ liệu có tiêu đề rỗng, trùng tên, nhiều hàng hoặc chọn sai điểm bắt đầu.
3. Giải thích vì sao QUERY có thể coi giá trị thiểu số trong cột trộn kiểu là **NULL**.
4. Chuẩn hóa số, mã và ngày bằng các cột phụ để truy vấn có kiểu dữ liệu nhất quán.
5. Dùng **date literal** đúng định dạng và lọc khoảng ngày không bỏ sót ngày cuối.
6. Ghép tham số từ ô lựa chọn vào chuỗi truy vấn, đồng thời kiểm soát kiểu, định dạng và giá trị nhập.
7. Đối soát số dòng, tổng tiền và ngoại lệ trước khi đưa kết quả QUERY vào báo cáo BI.

## 2. Hiểu đúng cú pháp QUERY

Cú pháp hàm:

~~~excel
=QUERY(data, query, [headers])
~~~

| Đối số | Ý nghĩa | Ví dụ |
|---|---|---|
| **data** | Vùng dữ liệu hoặc mảng cần truy vấn. | A1:F9 hoặc J1:P9. |
| **query** | Chuỗi lệnh theo ngôn ngữ truy vấn của Google Visualization API. | "select A, E where F = 'COMPLETED'". |
| **headers** | Số hàng đầu của vùng data được xem là tiêu đề. Có thể bỏ qua để Sheets tự đoán. | 1 nếu vùng bắt đầu bằng một hàng tên cột; 0 nếu chỉ có dữ liệu. |

**QUERY không phải SQL đầy đủ.** Cú pháp có các mệnh đề quen thuộc như **select, where, group by, order by, pivot, label, limit**, nhưng cần tuân theo ngôn ngữ truy vấn được Google Sheets hỗ trợ. Không thể sao chép mọi câu SQL từ cơ sở dữ liệu rồi kỳ vọng QUERY chạy nguyên trạng.

Ví dụ đơn giản, nếu A1:F9 có một hàng tiêu đề:

~~~excel
=QUERY(A1:F9,"select A, E where F = 'COMPLETED'",1)
~~~

Công thức lấy cột mã đơn và tiền bán của các dòng có trạng thái COMPLETED. Số **1** ở cuối nói rằng **hàng đầu tiên của vùng A1:F9 là tiêu đề**.

### 2.1. Ba đối số có ba nhiệm vụ khác nhau

- **data** quyết định truy vấn nhìn thấy những dòng/cột nào.
- **query** quyết định chọn, lọc, nhóm, sắp xếp và đặt nhãn kết quả.
- **headers** giúp QUERY hiểu phần đầu vùng data là tiêu đề hay dữ liệu.

Không dùng đối số thứ ba để truyền tháng, kênh hoặc trạng thái. **headers không phải tham số lọc**. Muốn truy vấn thay đổi theo lựa chọn của người dùng, phải xây chuỗi query có tham chiếu đến ô tham số, sẽ trình bày ở mục 8.

### 2.2. Tham chiếu cột trong chuỗi query

Với một vùng ô trực tiếp, có thể dùng chữ cái cột:

~~~excel
=QUERY(A1:F9,"select A, C, E where F = 'COMPLETED'",1)
~~~

Khi data là một mảng được tạo bằng công thức như **{A2:A, C2:C, E2:E}**, thường dùng tên cột dạng **Col1, Col2, Col3**:

~~~excel
=QUERY(
    {A2:A,C2:C,E2:E},
    "select Col1, Col3 where Col2 = 'WEB'",
    0
)
~~~

Trong ví dụ thứ hai, mảng không chứa hàng tiêu đề nên headers = **0**. Tham chiếu cột phải theo thứ tự cột bên trong mảng, không theo chữ cái cột gốc.

### 2.3. Các mệnh đề thường dùng

| Mệnh đề | Tác dụng | Ví dụ |
|---|---|---|
| **select** | Chọn cột hoặc phép tổng hợp. | select A, sum(E) |
| **where** | Lọc dòng theo điều kiện. | where F = 'COMPLETED' |
| **group by** | Nhóm dữ liệu để tính tổng/đếm. | group by C |
| **order by** | Sắp xếp kết quả. | order by sum(E) desc |
| **label** | Đổi nhãn cột kết quả. | label sum(E) 'Tong tien' |
| **limit** | Giới hạn số dòng trả về. | limit 10 |

Một ví dụ tổng tiền theo kênh:

~~~excel
=QUERY(
    A1:F9,
    "select C, sum(E) where F = 'COMPLETED' group by C label C 'Kenh', sum(E) 'Tong tien VND'",
    1
)
~~~

Nếu dữ liệu có kiểu và tiêu đề đúng, kết quả sẽ có một dòng cho mỗi kênh, với tổng tiền tương ứng.

## 3. Chuẩn bị bảng đơn hàng mẫu

Giả sử sheet **Nguon** có vùng A1:F9 với sáu cột:

| Cột | Tiêu đề | Ý nghĩa |
|---|---|---|
| A | MaDon | Mã đơn hàng. |
| B | NgayDat | Ngày đặt hàng. |
| C | Kenh | Kênh bán WEB, POS hoặc APP. |
| D | SoLuong | Số lượng sản phẩm. |
| E | TienVND | Giá trị tiền hàng theo VND. |
| F | TrangThai | COMPLETED hoặc CANCELLED. |

Bộ dữ liệu có **8 đơn giả định** trong tháng 11/2026. Một số giá trị được cố ý nhập dưới dạng văn bản để minh họa lỗi kiểu dữ liệu.

| MaDon | NgayDat gốc | Kenh | SoLuong gốc | TienVND gốc | TrangThai |
|---|---|---|---|---:|---|
| DH001 | 02/11/2026 (ngày thật) | WEB | 2 (số) | 300.000 (số) | COMPLETED |
| DH002 | 03/11/2026 (ngày thật) | POS | "2" (text) | 250.000 (số) | COMPLETED |
| DH003 | "04/11/2026" (text) | WEB | 1 (số) | 180.000 (số) | COMPLETED |
| DH004 | 05/11/2026 (ngày thật) | APP | "ba" (text) | 500.000 (số) | COMPLETED |
| DH005 | 06/11/2026 (ngày thật) | WEB | 1 (số) | 0 (số) | CANCELLED |
| DH006 | 07/11/2026 (ngày thật) | POS | 1 (số) | "Chưa chốt" (text) | COMPLETED |
| DH007 | *(trống)* | APP | 1 (số) | 120.000 (số) | COMPLETED |
| DH008 | 08/11/2026 (ngày thật) | WEB | 2 (số) | 400.000 (số) | COMPLETED |

Đây là **dữ liệu học tập**, không phải giao dịch thực. Với bảng mẫu:

- Có **8 dòng nguồn**.
- Có **7 dòng trạng thái COMPLETED** và 1 dòng CANCELLED.
- Trong 7 dòng COMPLETED, DH004 có số lượng sai kiểu, DH006 có tiền sai kiểu và DH007 thiếu ngày.
- Sau khi chuẩn hóa và chỉ lấy dòng có dữ liệu hợp lệ cho phép phân tích ngày, số lượng, tiền, còn **4 đơn hợp lệ**: DH001, DH002, DH003, DH008.
- Tổng tiền của bốn đơn hợp lệ là **300.000 + 250.000 + 180.000 + 400.000 = 1.130.000 VND**.

## 4. Lỗi tiêu đề và đối số headers

QUERY cần biết **bao nhiêu hàng đầu của vùng data là tiêu đề**. Nếu khai báo sai, kết quả có thể chứa hàng tiêu đề như dữ liệu, bỏ mất dòng đầu hoặc tự đoán kiểu cột không như mong muốn.

### 4.1. Dùng headers = 1 khi vùng có một hàng tên cột

Với vùng A1:F9:

~~~excel
=QUERY(A1:F9,"select A, C, E where F = 'COMPLETED'",1)
~~~

Hàng 1 gồm MaDon, NgayDat, Kenh, SoLuong, TienVND, TrangThai; **headers = 1** là phù hợp.

Nếu dùng headers = **0**, QUERY có thể xem hàng tiêu đề là một hàng dữ liệu. Khi đó chuỗi "TienVND" ở cột tiền hoặc "SoLuong" ở cột số lượng có thể gây ảnh hưởng tới việc nhận diện kiểu dữ liệu và kết quả lọc.

### 4.2. Vùng không có tiêu đề thì dùng headers = 0

Nếu vùng data bắt đầu từ A2:F9, tức đã bỏ hàng tên cột:

~~~excel
=QUERY(A2:F9,"select A, C, E where F = 'COMPLETED'",0)
~~~

Khai báo **1** trong trường hợp này sẽ làm QUERY coi dòng dữ liệu đầu tiên là tiêu đề, khiến DH001 không còn được xử lý như một dòng thông thường.

### 4.3. Nhiều hàng tiêu đề hoặc hàng tiêu đề đặt sai vị trí

Ví dụ sheet có:

| Dòng | Nội dung |
|---|---|
| 1 | Báo cáo đơn hàng tháng 11/2026 |
| 2 | Mã đơn, Ngày đặt, Kênh, Số lượng, Tiền, Trạng thái |
| 3 trở đi | Các đơn hàng |

Nếu chọn A1:F10 và đặt headers = 1, QUERY coi tiêu đề báo cáo là tên cột, còn hàng 2 bị hiểu thành dữ liệu. Cách sửa tốt nhất là chọn vùng bắt đầu từ **hàng 2**, hoặc chuẩn hóa sheet để chỉ còn **một hàng tiêu đề thực**:

~~~excel
=QUERY(A2:F10,"select A, C, E where F = 'COMPLETED'",1)
~~~

Tham số headers có thể nhận **số hàng tiêu đề**, ví dụ 2 nếu vùng thực sự có hai hàng header hợp lệ. Tuy nhiên, nhiều tầng tiêu đề, ô gộp và hàng tiêu đề không đồng nhất thường gây khó khăn cho việc truy vấn; nên tạo một vùng dữ liệu chuẩn có **một hàng header**.

### 4.4. Tiêu đề trống, trùng tên và tên không ổn định

Trước khi dùng QUERY, hãy:

1. Đảm bảo mỗi cột có **một tên không rỗng**.
2. Không gộp nhiều ô trong hàng tiêu đề.
3. Không dùng cùng một tên cho hai cột khác nhau, ví dụ hai cột cùng ghi "Ngày".
4. Tránh thay tên cột theo từng tháng, chẳng hạn "Tien 10", "Tien 11", nếu chúng cùng một ý nghĩa.
5. Đặt tên trường ổn định, có thể không dấu để dễ tham chiếu và tích hợp.

Khi QUERY truy vấn trực tiếp vùng, dùng chữ cái cột trong chuỗi query nên ít phụ thuộc vào tên hiển thị. Nhưng **headers vẫn phải được khai báo đúng** để tránh lẫn hàng dữ liệu và header.

### 4.5. Khi không chắc số hàng tiêu đề

Có thể bỏ đối số thứ ba hoặc truyền **-1** để Sheets tự đoán. Đây là cách tiện cho thử nghiệm nhanh, nhưng với báo cáo định kỳ nên **khai báo tường minh 0 hoặc 1** (hoặc số hàng thực tế) để tránh kết quả thay đổi khi dữ liệu mới được nạp.

## 5. Vì sao cột trộn kiểu làm QUERY mất dòng?

Google Sheets QUERY xác định **kiểu dữ liệu chiếm đa số trong mỗi cột**. Các giá trị thuộc kiểu dữ liệu thiểu số có thể được coi là **NULL** trong truy vấn. Vì vậy, một giá trị nhìn thấy trong ô nguồn không nhất thiết được QUERY xử lý như giá trị có kiểu đúng.

### 5.1. Ví dụ cột SoLuong

Cột D có các giá trị:

| MaDon | SoLuong trong ô | Kiểu lưu |
|---|---:|---|
| DH001 | 2 | Số |
| DH002 | "2" | Văn bản |
| DH003 | 1 | Số |
| DH004 | "ba" | Văn bản |
| DH005 | 1 | Số |
| DH006 | 1 | Số |
| DH007 | 1 | Số |
| DH008 | 2 | Số |

Trong cột này, dữ liệu số chiếm đa số. QUERY có thể coi **"2"** và **"ba"** là NULL trong ngữ cảnh truy vấn số. Vì thế:

~~~excel
=QUERY(A1:F9,"select A, D where D > 0",1)
~~~

có thể bỏ qua DH002 dù ô hiển thị ký tự **2**, bởi giá trị ở đó được lưu thành text. DH004 cũng không phải số lượng hợp lệ.

**Đổi định dạng cột D sang Number không tự chuyển các chuỗi đã nhập thành số.** Cần chuyển kiểu thực tế bằng VALUE hoặc quy trình làm sạch.

### 5.2. Ví dụ cột TienVND

Trong cột E, bảy dòng có số và DH006 chứa **"Chưa chốt"**. Nếu QUERY nhận kiểu số cho cột này, giá trị text có thể trở thành NULL. Khi tính:

~~~excel
=QUERY(A1:F9,"select C, sum(E) where F = 'COMPLETED' group by C",1)
~~~

kết quả tổng có thể không bao gồm tiền của DH006. Không nên hiểu khoản này là **0 VND**: đó là **giá trị không hợp lệ/chưa chốt**, cần ghi nhận ngoại lệ riêng.

### 5.3. Ví dụ cột NgayDat

Nếu phần lớn B là ngày thực (serial number được định dạng ngày) nhưng DH003 là chuỗi văn bản **"04/11/2026"**, QUERY có thể coi giá trị text đó là NULL khi truy vấn theo ngày. Đơn DH003 có thể biến mất khi lọc khoảng tháng 11 dù mắt thường thấy ngày 04/11/2026.

### 5.4. Đừng ép mọi thứ thành text để tránh lỗi

Chuyển tất cả cột sang text có thể khiến QUERY giữ được chuỗi, nhưng:

- Không thể cộng tiền đúng bằng phép SUM nếu giá trị vẫn là văn bản.
- So sánh "100" và "20" theo chuỗi khác so sánh số 100 và 20.
- Lọc ngày theo chuỗi phụ thuộc định dạng và thứ tự năm-tháng-ngày.
- Các phép tính và biểu đồ sau đó có thể sai.

**Cách làm phù hợp:** giữ nguyên cột nguồn để truy vết; tạo **cột chuẩn hóa riêng** có một kiểu thống nhất, đồng thời có **cột trạng thái chất lượng** để đánh dấu dữ liệu không chuyển đổi được.

## 6. Tạo vùng dữ liệu chuẩn hóa trước khi QUERY

Trong cùng sheet Nguon, tạo bảng phụ ở J1:P9 với các tiêu đề:

| Cột | Tiêu đề chuẩn | Kiểu mong muốn |
|---|---|---|
| J | MaDon | Text |
| K | NgayDatChuan | Date |
| L | Kenh | Text |
| M | SoLuongChuan | Number |
| N | TienVNDChuan | Number |
| O | TrangThai | Text |
| P | KiemTra | Text |

Vùng chuẩn hóa sẽ giữ **các trường số/ngày có kiểu đồng nhất** để QUERY sử dụng; cột KiemTra giữ lý do thiếu hoặc sai kiểu. Đặt công thức ở hàng 2 và để các ô bên dưới trống cho ARRAYFORMULA tự mở rộng.

### 6.1. Sao chép mã đơn và kênh

Tại J2:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",A2:A))
~~~

Tại L2:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",C2:C))
~~~

Mã đơn và kênh là trường text. Không ép mã đơn thành số.

### 6.2. Chuẩn hóa ngày

Giả định ngày dạng text trong nguồn được viết cố định **DD/MM/YYYY** theo quy ước Việt Nam. Tại K2:

~~~excel
=ARRAYFORMULA(
    IF(
        A2:A="",
        "",
        IF(
            ISNUMBER(B2:B),
            TO_DATE(B2:B),
            IFERROR(
                DATE(
                    VALUE(RIGHT(B2:B,4)),
                    VALUE(MID(B2:B,4,2)),
                    VALUE(LEFT(B2:B,2))
                ),
                ""
            )
        )
    )
)
~~~

Giải thích:

- Nếu B là ngày thật của Sheets, giá trị lưu là số serial; giữ nó và chuyển hiển thị sang Date bằng TO_DATE.
- Nếu B là chuỗi DD/MM/YYYY, tách ngày, tháng, năm rồi tạo ngày bằng DATE.
- Nếu chuỗi không đúng mẫu, công thức trả rỗng ở cột chuẩn hóa; cột kiểm tra ở mục 6.5 sẽ báo lỗi.

**Không dùng cách tách DD/MM/YYYY cho mọi nguồn một cách máy móc.** Nếu nguồn gửi ISO YYYY-MM-DD, MM/DD/YYYY hoặc có timestamp/múi giờ, cần đổi quy tắc phân tích theo định dạng có thẩm quyền. DATEVALUE phụ thuộc locale của bảng tính; công thức tách thành phần chỉ phù hợp khi định dạng đầu vào đã biết chắc.

### 6.3. Chuẩn hóa số lượng

Tại M2:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",IFERROR(VALUE(D2:D),"")))
~~~

VALUE chuyển chuỗi số như **"2"** thành số 2. Chuỗi không phải số như **"ba"** trả rỗng ở cột chuẩn hóa để không lọt vào phép tính.

### 6.4. Chuẩn hóa tiền

Tại N2:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",IFERROR(VALUE(E2:E),"")))
~~~

Chuỗi **"Chưa chốt"** không thể chuyển thành số, vì vậy N6 để trống. Không tự thay thành 0, bởi **chưa chốt** khác với **0 VND**.

Nếu dữ liệu nguồn dùng dấu phân cách hàng nghìn/thập phân theo locale khác, hãy kiểm tra cài đặt **File → Settings → Locale** và định dạng thật của nguồn. VALUE không thể tự suy ra đúng mọi cách viết số từ nhiều quốc gia.

### 6.5. Giữ trạng thái kiểm tra riêng

Tại O2:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",F2:F))
~~~

Tại P2:

~~~excel
=ARRAYFORMULA(
    IF(
        A2:A="",
        "",
        IF(
            B2:B="",
            "THIEU_NGAY",
            IF(
                K2:K="",
                "SAI_DINH_DANG_NGAY",
                IF(
                    D2:D="",
                    "THIEU_SO_LUONG",
                    IF(
                        M2:M="",
                        "SAI_DINH_DANG_SO_LUONG",
                        IF(
                            E2:E="",
                            "THIEU_TIEN",
                            IF(N2:N="","SAI_DINH_DANG_TIEN","OK")
                        )
                    )
                )
            )
        )
    )
)
~~~

Kết quả dự kiến:

| MaDon | NgayDatChuan | SoLuongChuan | TienVNDChuan | TrangThai | KiemTra |
|---|---|---:|---:|---|---|
| DH001 | 02/11/2026 | 2 | 300.000 | COMPLETED | OK |
| DH002 | 03/11/2026 | 2 | 250.000 | COMPLETED | OK |
| DH003 | 04/11/2026 | 1 | 180.000 | COMPLETED | OK |
| DH004 | 05/11/2026 | *(trống)* | 500.000 | COMPLETED | SAI_DINH_DANG_SO_LUONG |
| DH005 | 06/11/2026 | 1 | 0 | CANCELLED | OK |
| DH006 | 07/11/2026 | 1 | *(trống)* | COMPLETED | SAI_DINH_DANG_TIEN |
| DH007 | *(trống)* | 1 | 120.000 | COMPLETED | THIEU_NGAY |
| DH008 | 08/11/2026 | 2 | 400.000 | COMPLETED | OK |

**Lưu ý thứ tự kiểm tra:** cột P minh họa việc ưu tiên báo một lỗi đầu tiên theo thứ tự ngày → số lượng → tiền. Nếu một dòng có nhiều lỗi đồng thời, công thức trên chỉ hiển thị lỗi đầu tiên. Trong quy trình thực tế nên có cờ riêng cho từng trường hoặc một bảng ngoại lệ có nhiều mã lỗi, để không che các vấn đề còn lại.

### 6.6. QUERY trên vùng chuẩn hóa

Vì J1:P9 có một hàng tiêu đề và các cột ngày/số đã được chuẩn hóa, công thức có thể lọc:

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col2, Col3, Col4, Col5 where Col6 = 'COMPLETED' and Col7 = 'OK' order by Col2",
    1
)
~~~

Kết quả có **DH001, DH002, DH003, DH008**; không còn DH004, DH006, DH007 vì dữ liệu cần xử lý; DH005 bị loại theo trạng thái khi áp dụng điều kiện COMPLETED.

Tổng tiền bốn dòng hợp lệ là **1.130.000 VND**. Đây là tổng trên tập **đã hoàn tất và đủ dữ liệu theo các kiểm tra minh họa**, không phải tổng toàn bộ nguồn 8 dòng.

## 7. Sửa lỗi giá trị ngày trong QUERY

Ngày trong Google Sheets được lưu dưới dạng giá trị số ngày; định dạng ô chỉ thay cách hiển thị. Một chuỗi **"04/11/2026"** có thể trông giống ngày nhưng vẫn là text. QUERY cần cột ngày có kiểu phù hợp để so sánh bằng date literal.

### 7.1. Cú pháp date literal

Trong ngôn ngữ truy vấn, ngày được viết:

~~~text
date 'YYYY-MM-DD'
~~~

Ví dụ:

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col2, Col5 where Col2 >= date '2026-11-01' and Col2 < date '2026-12-01'",
    1
)
~~~

Truy vấn này chỉ minh họa **điều kiện ngày**; nó chưa lọc trạng thái hay cột KiemTra. Vì vậy kết quả có thể chứa đơn CANCELLED hoặc dòng có tiền chưa chuẩn hóa. Khi dùng làm báo cáo chính thức, bổ sung điều kiện trạng thái và chất lượng như công thức ở mục 6.6.

Ngày trong chuỗi query dùng định dạng **YYYY-MM-DD**, không phụ thuộc cách hiển thị ngày DD/MM/YYYY trên sheet.

### 7.2. Lọc trọn một tháng

Để lấy tháng 11/2026, dùng:

~~~excel
where K >= date '2026-11-01'
  and K < date '2026-12-01'
~~~

Khoảng **từ ngày đầu tháng (bao gồm) đến ngày đầu tháng kế tiếp (không bao gồm)** tránh bỏ sót thời điểm cuối ngày nếu cột có datetime. Với cột chỉ chứa Date, cũng cho kết quả đúng và dễ tái sử dụng.

Không viết:

~~~text
where K >= '01/11/2026'
~~~

vì đây là so sánh với chuỗi, không phải date literal. Cũng không viết ngày theo định dạng hiển thị DD/MM/YYYY bên trong date literal.

### 7.3. Kiểm tra ngày có thực sự là ngày

Một vài phép kiểm tra trong sheet:

- Đổi định dạng ô sang **Format → Number → Date**; nếu ô vẫn là chuỗi hoặc không được diễn giải như ngày, cần kiểm tra kiểu.
- Dùng **ISNUMBER** cho một giá trị ngày thật: ngày trong Sheets thường có giá trị số serial.
- Dùng **DATEVALUE** khi nguồn là chuỗi ngày mà locale và định dạng đầu vào đã được xác nhận.
- So sánh ngày nhỏ nhất/lớn nhất trong vùng chuẩn hóa với phạm vi báo cáo.

Ví dụ:

~~~excel
=ISNUMBER(B2)
=DATEVALUE("04/11/2026")
~~~

DATEVALUE phụ thuộc locale bảng tính. Với nguồn nhiều định dạng, hãy chuẩn hóa từng nguồn riêng trước khi ghép; không dựa vào một công thức đoán ngày theo cả DD/MM và MM/DD.

### 7.4. Không có ngày không đồng nghĩa ngày bằng 0

Nếu ngày đặt bị thiếu, không gán mặc định ngày 01/01/1970 hoặc ngày hiện tại chỉ để QUERY không bỏ dòng. Dòng đó phải mang trạng thái **THIEU_NGAY**, được giữ trong danh sách ngoại lệ và không tham gia phân tích tháng cho tới khi nguồn được xác minh.

## 8. Truyền tham số động vào QUERY

Trong Google Sheets, QUERY nhận **chuỗi query**, không có cơ chế bind parameter kiểu prepared statement như một số hệ quản trị cơ sở dữ liệu. Có thể tạo query động bằng cách **nối chuỗi** với giá trị ở các ô tham số.

### 8.1. Tạo vùng tham số

Trên sheet BaoCao:

| Ô | Tên tham số | Giá trị minh họa |
|---|---|---|
| H2 | Kênh | WEB |
| H3 | Từ ngày | 01/11/2026 (giá trị Date) |
| H4 | Đến ngày | 30/11/2026 (giá trị Date) |

Đặt Data validation cho H2 từ danh sách **WEB, POS, APP**. H3 và H4 phải là ngày thật; H3 không lớn hơn H4.

### 8.2. Ghép tham số văn bản và ngày

Truy vấn danh sách đơn COMPLETED, hợp lệ, theo kênh và khoảng ngày đã chọn:

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col2, Col3, Col4, Col5 where Col6 = 'COMPLETED' and Col7 = 'OK' and Col3 = '"&
    SUBSTITUTE(H2,"'","\'")&
    "' and Col2 >= date '"&TEXT(H3,"yyyy-mm-dd")&
    "' and Col2 < date '"&TEXT(H4+1,"yyyy-mm-dd")&
    "' order by Col2",
    1
)
~~~

Với **H2 = WEB**, H3 = 01/11/2026 và H4 = 30/11/2026, kết quả gồm:

| MaDon | NgayDat | Kenh | SoLuong | TienVND |
|---|---|---|---:|---:|
| DH001 | 02/11/2026 | WEB | 2 | 300.000 |
| DH003 | 04/11/2026 | WEB | 1 | 180.000 |
| DH008 | 08/11/2026 | WEB | 2 | 400.000 |

**Tổng = 880.000 VND**.

Giải thích:

- **SUBSTITUTE** minh họa cách escape dấu nháy đơn trong tham số văn bản trước khi đưa vào literal của query. Nếu có giá trị tùy ý từ người dùng, cần kiểm soát ký tự và dùng danh sách hợp lệ; tốt nhất không cho nhập trực tiếp một đoạn cú pháp QUERY.
- **TEXT(H3, "yyyy-mm-dd")** chuyển ngày thật thành chuỗi date literal theo định dạng mà query cần.
- **H4+1** biến ngày kết thúc bao gồm thành mốc đầu ngày tiếp theo để điều kiện dùng **<**.
- Đối số cuối **1** vẫn là số hàng tiêu đề của vùng J1:P9; nó không thay đổi theo kênh hay ngày.

**Lưu ý dấu phân cách:** Công thức minh họa dùng dấu phẩy giữa các đối số. Tùy Locale của bảng tính, có thể cần dùng dấu chấm phẩy. Cấu trúc chuỗi query bên trong vẫn cần dấu nháy đơn cho literal text và date.

### 8.3. Truyền tham số số

Giả sử H5 chứa **số lượng tối thiểu**. Dùng VALUE để xác nhận tham số là số trước khi ghép:

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col4, Col5 where Col6 = 'COMPLETED' and Col7 = 'OK' and Col4 >= "&VALUE(H5),
    1
)
~~~

Với H5 = **2**, kết quả chỉ gồm những đơn hợp lệ có số lượng từ 2 trở lên. Không đặt số vào dấu nháy đơn nếu muốn so sánh kiểu số.

### 8.4. Kiểm soát tham số trước khi truy vấn

Một vùng tham số tốt cần:

- **Dropdown** cho kênh, trạng thái, nhóm sản phẩm.
- **Date validation** cho ngày đầu và ngày cuối.
- **Numeric validation** cho số lượng tối thiểu, doanh thu tối thiểu.
- Kiểm tra **ngày bắt đầu ≤ ngày kết thúc** và tham số không rỗng.
- Hiển thị rõ lựa chọn hiện hành trên báo cáo.
- Không cho người dùng tự nhập đoạn query tùy ý hoặc tên cột tùy ý.

QUERY không có tham số bind độc lập; ghép chuỗi thiếu kiểm soát có thể làm câu truy vấn sai hoặc bị thay đổi ý nghĩa khi giá trị chứa dấu nháy. Dùng giá trị từ danh sách đã kiểm soát và escape literal phù hợp.

## 9. Nhóm và tổng hợp sau khi sửa dữ liệu

Khi các cột đã có kiểu thống nhất, QUERY có thể thực hiện phép tổng hợp.

### 9.1. Tổng tiền theo kênh

~~~excel
=QUERY(
    {J1:P9},
    "select Col3, sum(Col5) where Col6 = 'COMPLETED' and Col7 = 'OK' group by Col3 label Col3 'Kenh', sum(Col5) 'Tong tien VND'",
    1
)
~~~

Kết quả:

| Kenh | Tong tien VND |
|---|---:|
| POS | **250.000** |
| WEB | **880.000** |
| **Tổng đối soát** | **1.130.000** |

APP không có dòng nào vừa COMPLETED vừa KiemTra = OK trong bộ mẫu. Nếu cần hiển thị cả kênh không có kết quả, phải tạo bảng danh mục kênh đầy đủ rồi kết hợp với kết quả tổng hợp; QUERY chỉ nhóm các giá trị thực sự xuất hiện trong tập đã lọc.

### 9.2. Đếm dòng và phân biệt đơn

Đếm số dòng hợp lệ:

~~~excel
=QUERY(
    {J1:P9},
    "select count(Col1) where Col6 = 'COMPLETED' and Col7 = 'OK'",
    1
)
~~~

Kết quả là **4 dòng** trong bộ dữ liệu đã chuẩn hóa.

QUERY không phải lúc nào cũng thuận tiện để tính **COUNT DISTINCT** theo cách người dùng mong muốn. Nếu cần số đơn phân biệt, có thể dùng:

~~~excel
=IFERROR(
    COUNTUNIQUE(
        FILTER(
            J2:J9,
            O2:O9="COMPLETED",
            P2:P9="OK"
        )
    ),
    0
)
~~~

Kết quả ví dụ là **4 đơn** vì mỗi mã đơn trong tập hợp lệ đang chỉ xuất hiện một lần. Trong dữ liệu thực, một đơn có thể có nhiều dòng sản phẩm; cần xác định đúng **mã đơn phân biệt**, không lấy COUNT dòng làm số đơn.

Nếu tập lọc không có dòng nào, **IFERROR(...,0)** trả 0 cho chỉ số đếm; vẫn giữ trạng thái không có dòng riêng khi hiển thị danh sách.

### 9.3. Dùng label để đặt tên kết quả

QUERY có thể đặt tên cột tổng hợp bằng **label**:

~~~excel
=QUERY(
    {J1:P9},
    "select Col3, sum(Col5) where Col6 = 'COMPLETED' and Col7 = 'OK' group by Col3 label sum(Col5) 'Tien ban (VND)'",
    1
)
~~~

Tên nhãn kết quả nên có **đơn vị** và ý nghĩa rõ ràng. Tránh nhãn chung như “Value” khi báo cáo có nhiều trường tiền hoặc số lượng.

## 10. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Kết quả có cả hàng tiêu đề như dữ liệu | headers đặt 0 trong khi vùng có header. | Chọn đúng vùng và khai báo 1. |
| Mất dòng đầu tiên | headers đặt 1 trong khi vùng không có header. | Nếu vùng bắt đầu từ hàng dữ liệu, đặt 0. |
| Một số số lượng biến mất | Cột trộn số và text; kiểu đa số là numeric. | Tạo cột VALUE chuẩn hóa và cột kiểm tra. |
| Tổng tiền thấp hơn nguồn | Một vài giá trị tiền text bị coi là NULL. | So số dòng và kiểm tra cột tiền chuẩn hóa. |
| Không lọc được ngày | Ngày là text, sai locale hoặc sai date literal. | Chuẩn hóa kiểu Date và dùng date 'YYYY-MM-DD'. |
| Kết quả tháng bị thiếu ngày cuối | Dùng điều kiện sai hoặc mốc kết thúc không bao gồm. | Dùng >= ngày đầu và < ngày đầu tháng kế tiếp. |
| Query báo lỗi parse | Sai dấu nháy, tên cột, mệnh đề hoặc dấu phân cách hàm. | Kiểm tra chuỗi query và đối số headers. |
| Tham số ngày trả kết quả rỗng | H3/H4 là text hoặc TEXT tạo định dạng sai. | Đổi tham số thành Date thật, kiểm tra TEXT. |
| Tham số kênh làm query lỗi | Literal chứa dấu nháy đơn hoặc giá trị không nằm trong danh sách. | Dùng dropdown, escape literal và xác thực tham số. |
| Không thấy nhóm APP dù có trong nguồn | Không có dòng APP thỏa tất cả điều kiện lọc. | Phân biệt không có kết quả với lỗi QUERY. |
| Ngày hiển thị đúng nhưng không lọc được | Định dạng ô giống ngày nhưng giá trị lưu vẫn là text. | Dùng ISNUMBER và cột ngày chuẩn hóa. |
| QUERY tổng khác SUM trên nguồn | Tập lọc, dòng lỗi, giá trị NULL hoặc trạng thái không cùng phạm vi. | Đối soát số dòng, điều kiện, tổng và ngoại lệ. |

### 10.1. Kiểm tra chuỗi query riêng

Khi QUERY báo lỗi cú pháp, hãy tạo truy vấn đơn giản nhất trước:

~~~excel
=QUERY({J1:P9},"select Col1",1)
~~~

Sau đó thêm từng điều kiện:

~~~excel
=QUERY({J1:P9},"select Col1 where Col6 = 'COMPLETED'",1)
~~~

Rồi mới thêm điều kiện chất lượng và ngày:

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col2, Col5 where Col6 = 'COMPLETED' and Col7 = 'OK' and Col2 >= date '2026-11-01'",
    1
)
~~~

Tách nhỏ giúp xác định lỗi nằm ở **vùng data, tiêu đề, điều kiện, date literal hay tham số ghép chuỗi**.

## 11. Đối soát kết quả QUERY với bảng nguồn

Một truy vấn chạy không báo lỗi vẫn có thể bỏ sót dữ liệu. Trước khi dùng kết quả cho KPI, cần kiểm tra **số dòng, tổng tiền và trạng thái ngoại lệ**.

### 11.1. Số dòng theo trạng thái

Trong bảng chuẩn hóa:

| Phân loại | Mã đơn | Số dòng |
|---|---|---:|
| COMPLETED và OK | DH001, DH002, DH003, DH008 | **4** |
| COMPLETED nhưng sai số lượng | DH004 | **1** |
| COMPLETED nhưng sai tiền | DH006 | **1** |
| COMPLETED nhưng thiếu ngày | DH007 | **1** |
| CANCELLED và dữ liệu hợp lệ | DH005 | **1** |
| **Tổng nguồn** | DH001–DH008 | **8** |

Đối soát số dòng: **4 + 1 + 1 + 1 + 1 = 8**. Không được coi bảy dòng COMPLETED là bảy dòng đã sẵn sàng tính KPI; ba dòng trong số đó còn lỗi chất lượng.

### 11.2. Đối soát tổng tiền

Tổng tiền của tập **COMPLETED + OK**:

~~~excel
=SUMIFS(N2:N9,O2:O9,"COMPLETED",P2:P9,"OK")
~~~

Kết quả: **1.130.000 VND**.

Tổng tiền của các dòng COMPLETED nhưng không đạt kiểm tra cần được theo dõi riêng. DH004 có tiền 500.000 nhưng số lượng sai; DH006 có tiền dạng text chưa chuyển được thành số; DH007 có tiền 120.000 nhưng thiếu ngày. Không cộng 500.000 hoặc 120.000 vào KPI theo tháng chỉ vì chúng là số nhìn thấy ở cột nguồn, khi ngày/số lượng cần thiết chưa được xác minh.

### 11.3. Không tự biến NULL thành 0

Trong QUERY, một giá trị thuộc kiểu dữ liệu thiểu số có thể được coi là NULL. **NULL** nghĩa là không có giá trị hợp lệ theo kiểu đang được truy vấn, không phải số 0. Nếu dùng IFERROR hoặc thay mọi ô trống bằng 0, báo cáo có thể che lỗi dữ liệu và làm sai phép tổng hợp.

Giữ riêng:

- **0 VND**: giá trị số hợp lệ bằng không, như DH005.
- **NULL/blank do sai kiểu**: không chuyển đổi được, như DH006.
- **Thiếu giá trị**: không được nhập, như ngày của DH007.
- **Chưa áp dụng**: trường không cần cho loại giao dịch cụ thể, nếu nghiệp vụ cho phép.

Các trạng thái này cần được phân loại trước khi công bố tổng hoặc tỷ lệ.

## 12. Bài thực hành: sửa tiêu đề, kiểu dữ liệu, ngày và tham số

Sử dụng đúng tám dòng nguồn ở mục 3. Ngày text có định dạng **DD/MM/YYYY**; số lượng và tiền có các giá trị text như bảng; bảng tính sử dụng Locale Việt Nam.

### Yêu cầu

1. Viết công thức QUERY lấy mã đơn và tiền của các dòng COMPLETED từ vùng A1:F9. Giải thích tại sao phải dùng headers = 1.
2. Vì sao QUERY trên cột D có thể bỏ DH002 dù ô hiển thị "2"? Nêu cách chuẩn hóa số lượng mà không xóa bản gốc.
3. Tạo cột ngày chuẩn hóa K2 cho cả ngày thật và chuỗi DD/MM/YYYY. Dòng nào thiếu ngày hoặc sai định dạng?
4. Tạo vùng J1:P9 với các cột chuẩn hóa và trạng thái kiểm tra. Viết công thức QUERY chỉ lấy đơn COMPLETED và KiemTra = OK trong tháng 11/2026.
5. Dùng tham số H2 = WEB, H3 = 01/11/2026, H4 = 30/11/2026 để lọc động. Kết quả gồm mã đơn nào và tổng tiền bao nhiêu?
6. Viết QUERY tổng tiền theo kênh trên các dòng COMPLETED + OK. Vì sao APP không xuất hiện trong kết quả?
7. Đề xuất ba phép đối soát để xác nhận QUERY không làm mất dòng hoặc biến dữ liệu chưa chốt thành 0.

### Đáp án tự đối chiếu

**1. Truy vấn cơ bản:**

~~~excel
=QUERY(A1:F9,"select A, E where F = 'COMPLETED'",1)
~~~

Vùng A1:F9 chứa **một hàng tiêu đề**, do đó headers = **1**. Lưu ý do cột tiền trộn kiểu, kết quả truy vấn trên dữ liệu thô có thể coi DH006 là NULL ở cột tiền; đây là ví dụ để nhận diện lỗi, chưa phải báo cáo cuối.

**2. DH002:** giá trị "2" được lưu dưới dạng text trong cột có đa số giá trị số. QUERY có thể coi nó là NULL. Dùng cột phụ:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",IFERROR(VALUE(D2:D),"")))
~~~

Giữ nguyên cột D nguồn; công thức tạo cột số lượng chuẩn hóa, đồng thời cần cột trạng thái để phân biệt số hợp lệ với "ba".

**3. Ngày chuẩn hóa:** dùng công thức ở K2 mục 6.2. DH003 được chuyển thành ngày 04/11/2026; DH007 thiếu ngày nên vẫn trống và được gắn THIEU_NGAY. Nếu chuỗi không theo DD/MM/YYYY, đánh dấu SAI_DINH_DANG_NGAY.

**4. QUERY trên vùng chuẩn hóa:**

~~~excel
=QUERY(
    {J1:P9},
    "select Col1, Col2, Col3, Col4, Col5 where Col6 = 'COMPLETED' and Col7 = 'OK' and Col2 >= date '2026-11-01' and Col2 < date '2026-12-01' order by Col2",
    1
)
~~~

Kết quả **DH001, DH002, DH003, DH008**, tổng **1.130.000 VND**.

**5. Truy vấn động:** ghép điều kiện kênh với H2, ngày đầu H3 và ngày cuối H4 theo công thức ở mục 8.2. Với WEB, kết quả **DH001, DH003, DH008**; tổng **300.000 + 180.000 + 400.000 = 880.000 VND**.

**6. Tổng theo kênh:**

~~~excel
=QUERY(
    {J1:P9},
    "select Col3, sum(Col5) where Col6 = 'COMPLETED' and Col7 = 'OK' group by Col3",
    1
)
~~~

Kết quả POS **250.000 VND**, WEB **880.000 VND**. APP không xuất hiện vì DH004 có số lượng sai kiểu và không đạt P = OK; không có dòng APP nào còn lại trong tập đã lọc.

**7. Ba phép đối soát:**

- Đếm số dòng theo các nhóm COMPLETED + OK, COMPLETED có lỗi và CANCELLED; tổng phải bằng **8 dòng nguồn**.
- So tổng tiền chuẩn hóa của tập COMPLETED + OK với kết quả QUERY; phải cùng **1.130.000 VND**.
- Kiểm tra riêng DH006 (tiền text) và DH007 (thiếu ngày); không được biến các giá trị này thành 0 hoặc tự gán vào tháng 11.

## 13. Checklist trước khi dùng QUERY trong báo cáo BI

- [ ] Vùng data bắt đầu đúng hàng và không lẫn tiêu đề báo cáo với tiêu đề cột.
- [ ] Đối số **headers** được khai báo rõ là 0, 1 hoặc số hàng tiêu đề thực tế.
- [ ] Mỗi cột có một kiểu dữ liệu thống nhất; không trộn số, text và ngày trong cùng trường chuẩn hóa.
- [ ] Cột nguồn gốc được giữ lại để truy vết; cột chuẩn hóa có công thức và quy tắc rõ.
- [ ] Giá trị không chuyển đổi được được đánh dấu ngoại lệ, không thay tự động bằng 0.
- [ ] Ngày được chuẩn hóa theo định dạng nguồn và Locale đã xác nhận.
- [ ] Điều kiện ngày dùng **date 'YYYY-MM-DD'** và khoảng ngày có mốc cuối phù hợp.
- [ ] Tham số động được lấy từ ô có Data validation, đúng kiểu số/ngày/text.
- [ ] Giá trị text ghép vào query được kiểm soát dấu nháy; không cho nhập đoạn cú pháp tùy ý.
- [ ] Câu query được thử từ đơn giản đến phức tạp để xác định lỗi.
- [ ] Tổng tiền, số dòng và trạng thái ngoại lệ được đối soát với bảng nguồn.
- [ ] Báo cáo ghi rõ phạm vi, kỳ, trạng thái và thời điểm dữ liệu được cập nhật.

**Kết luận:** Sửa lỗi QUERY không chỉ là chỉnh một câu lệnh. Người làm BI cần kiểm tra **đúng hàng tiêu đề**, bảo đảm **mỗi cột có kiểu nhất quán**, chuẩn hóa **giá trị ngày và số** theo định dạng có thẩm quyền, rồi mới truyền tham số và tổng hợp. Khi các dòng không hợp lệ được giữ lại dưới dạng ngoại lệ và kết quả QUERY được đối soát bằng số dòng/tổng tiền, Google Sheets có thể trở thành một lớp phân tích linh hoạt mà vẫn bảo toàn khả năng truy vết và độ tin cậy của báo cáo.
