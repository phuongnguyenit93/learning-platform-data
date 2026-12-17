# Chuẩn hóa khóa bằng REGEX và tra cứu bằng XLOOKUP hoặc INDEX kết hợp MATCH

## 1. Vì sao tra cứu thất bại dù mã nhìn giống nhau?

Trong báo cáo kinh doanh, một mã sản phẩm có thể đi qua POS, ERP, file nhà cung cấp, biểu mẫu Google Sheets và danh mục nội bộ. Một nguồn gửi SP-0001, nguồn khác gửi " sp-0001 ", một file CSV có khoảng trắng không ngắt dòng, còn người nhập thủ công chèn khoảng trắng giữa tiền tố và số.

Các giá trị đó **có thể cùng biểu diễn một mã nghiệp vụ**, nhưng công thức tra cứu không nhất thiết coi chúng là một khóa giống nhau. Hậu quả thường gặp:

- XLOOKUP hoặc MATCH trả **không tìm thấy** dù người dùng nhìn thấy mã có vẻ giống.
- Một mã bị tách thành hai nhóm trong Pivot Table vì chữ hoa/thường hoặc khoảng trắng.
- Hai mã khác nhau bị gộp nhầm sau khi xóa dấu gạch hoặc bỏ số 0 đầu.
- Một mã danh mục xuất hiện hai lần sau chuẩn hóa; XLOOKUP trả kết quả đầu tiên và che lỗi trùng.
- Dòng giao dịch không ánh xạ được sản phẩm nhưng bị thay bằng 0, khiến tổng doanh thu phân tích thấp hơn nguồn.
- Mã sản phẩm được lưu dạng số nên mất số 0 đầu; công thức không thể tự khôi phục thông tin đã mất.

**Chuẩn hóa khóa** là quá trình đưa các cách biểu diễn được phép về một dạng chuẩn theo quy ước nghiệp vụ. **Tra cứu** dùng khóa chuẩn đó để tìm một bản ghi trong bảng danh mục hoặc bảng tham chiếu. Hai việc phải được thiết kế cùng nhau: chuẩn hóa quá mạnh có thể làm hai mã khác nhau thành một mã; chuẩn hóa quá yếu khiến một mã bị chia thành nhiều giá trị.

Bài thuộc chương **Google Sheets** trong module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng **Excel, Power BI, Tableau hoặc Looker**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Định nghĩa hợp đồng khóa gồm kiểu dữ liệu, tiền tố, độ dài, dấu phân cách và quy tắc khoảng trắng.
2. Dùng **REGEXREPLACE** để chuẩn hóa khoảng trắng, ký tự ẩn và chữ hoa/thường trong Google Sheets.
3. Dùng **REGEXMATCH** để kiểm tra mã có đúng mẫu đã thống nhất.
4. Giải thích giới hạn của regex RE2 trong Google Sheets và xử lý mã Unicode có kiểm soát.
5. Dùng **XLOOKUP** hoặc **INDEX + MATCH** với so khớp chính xác để lấy tên/nhóm sản phẩm.
6. Phát hiện khóa trống, khóa không có danh mục và khóa trùng sau chuẩn hóa.
7. Thiết kế cột trạng thái, bảng ngoại lệ và phép đối soát để không biến lỗi tra cứu thành doanh thu bằng 0.
8. Tổ chức cập nhật danh mục, phân quyền, lịch sử phiên bản và kiểm tra trước khi dùng kết quả cho quyết định kinh doanh.

## 2. Định nghĩa khóa chuẩn trước khi viết REGEX

Trước khi làm công thức, hãy viết rõ **một mã hợp lệ trông như thế nào**. Ví dụ trong bài, mã sản phẩm tuân theo quy tắc:

- Tiền tố cố định: SP.
- Sau tiền tố là dấu gạch nối ASCII: dấu trừ thông thường.
- Tiếp theo là đúng **bốn chữ số** từ 0 đến 9.
- Toàn bộ mã viết hoa.
- Không chứa khoảng trắng.
- Mã được lưu dưới dạng **text**, kể cả phần số có số 0 đầu.
- Mỗi mã chuẩn chỉ có **một dòng** trong danh mục sản phẩm.

Mẫu hợp lệ:

| Mã chuẩn | Kết quả |
|---|---|
| SP-0001 | Hợp lệ |
| SP-0120 | Hợp lệ |
| SP-9999 | Hợp lệ |

Mẫu không hợp lệ theo quy ước:

| Giá trị | Lý do |
|---|---|
| SP-001 | Thiếu một chữ số |
| SP0001 | Thiếu dấu gạch nối |
| SP-00A1 | Có chữ cái trong phần số |
| SP-00001 | Thừa một chữ số |
| PR-0001 | Sai tiền tố |
| 0001 | Thiếu tiền tố |
| SP–0001 | Có thể dùng dấu gạch ngang Unicode khác dấu ASCII |

**Không phải hệ thống nào cũng phải dùng mẫu SP-0000.** Đây chỉ là hợp đồng khóa của ví dụ. Khi triển khai thật, hãy lấy quy tắc từ chủ sở hữu danh mục hoặc hệ thống nguồn. Nếu dấu gạch nối, khoảng trắng hoặc chữ hoa/thường có ý nghĩa phân biệt hai mã, không được xóa hoặc thay chúng tùy tiện.

### 2.1. Khóa không phải tên hiển thị

Tên sản phẩm có thể thay đổi từ “Bàn phím cơ A” thành “Bàn phím A phiên bản mới”. Mã sản phẩm được quản trị tốt sẽ giữ ổn định. Vì vậy:

- Dùng **ProductCode** làm khóa tra cứu.
- Dùng **ProductName**, **ProductGroup** làm thuộc tính trả về hoặc phân tích.
- Không tra cứu theo tên nếu tên có thể trùng, đổi ngôn ngữ hoặc được nhập tự do.
- Không dùng vị trí dòng trong danh mục làm định danh.
- Không ghép mã với tên thành chuỗi dài rồi dùng chuỗi đó làm khóa chính.

### 2.2. Phân biệt khóa chuẩn và giá trị gốc

Giữ hai cột riêng:

| Cột | Mục đích |
|---|---|
| **MaSP_Goc** | Bằng chứng nguyên bản từ nguồn; không ghi đè. |
| **MaSP_Chuan** | Giá trị đã chuẩn hóa theo quy tắc đã phê duyệt. |

Giữ giá trị gốc giúp truy vết nguồn gửi sai, xác định quy tắc nào đã biến đổi mã và khôi phục khi chuẩn hóa nhầm. **Không xóa dữ liệu gốc sau khi tạo cột chuẩn.**

## 3. Cấu trúc workbook Google Sheets dùng xuyên suốt

Tạo ba trang tính:

1. **DM_SanPham:** danh mục sản phẩm và khóa chuẩn duy nhất.
2. **GiaoDich:** mã gốc từ nguồn, khóa chuẩn, kết quả tra cứu và số tiền.
3. **KiemTra:** thống kê khóa trùng, mã chưa ánh xạ, tổng doanh thu và trạng thái đối soát.

Các ví dụ công thức dùng dấu chấm phẩy **;** giữa đối số theo cấu hình locale thường gặp ở bảng tính tiếng Việt. Nếu Google Sheets của bạn dùng dấu phẩy **,**, hãy đổi dấu phân cách đối số theo **File → Settings → Locale**; không thay dấu phân cách hàng nghìn trong dữ liệu số.

### 3.1. Trang DM_SanPham

| Hàng | A: MaSP_Goc | B: MaSP_Chuan | C: TenSP | D: NhomSP | E: TrangThai |
|---:|---|---|---|---|---|
| 2 | SP-0001 | SP-0001 | Laptop A | Máy tính | ACTIVE |
| 3 | SP-0002 | SP-0002 | Chuột B | Phụ kiện | ACTIVE |
| 4 | SP-0003 | SP-0003 | Bàn phím C | Phụ kiện | ACTIVE |
| 5 | SP-0004 | SP-0004 | Màn hình D | Màn hình | ACTIVE |

Trong bảng danh mục, cột B phải là **khóa chuẩn duy nhất**, không rỗng và đúng mẫu. Cột C/D/E là thuộc tính. Nếu danh mục có nhiều phiên bản hoặc mã cũ được thay thế, cần quản lý trạng thái và hiệu lực thay vì xóa lịch sử mà không có dấu vết.

Nếu cột A nhận mã thô từ hệ thống khác, hãy tạo cột B bằng **cùng quy tắc chuẩn hóa ở mục 6**. Nếu cột B đã là mã chuẩn do chủ danh mục cung cấp, vẫn cần kiểm tra REGEXMATCH và tính duy nhất trước khi dùng.

### 3.2. Trang GiaoDich

| Hàng | A: MaGD | B: MaSP_Goc | C: MaSP_Chuan | D: TrangThaiTraCuu | E: TenSP | F: SoLuong | G: DonGiaVND | H: TrangThaiDon | I: GiaTriDongVND |
|---:|---|---|---|---|---|---:|---:|---|---:|
| 2 | T001 |  sp-0001  | SP-0001 | HỢP LỆ | Laptop A | 2 | 150.000 | PAID | 300.000 |
| 3 | T002 | sp-0002 | SP-0002 | HỢP LỆ | Chuột B | 1 | 200.000 | PAID | 200.000 |
| 4 | T003 | SP - 0003 | SP-0003 | HỢP LỆ | Bàn phím C | 3 | 100.000 | PAID | 300.000 |
| 5 | T004 | SP-0001 | SP-0001 | HỢP LỆ | Laptop A | 1 | 150.000 | PAID | 150.000 |
| 6 | T005 | SP-0009 | SP-0009 | KHÔNG CÓ DANH MỤC | — | 1 | 90.000 | PAID | 90.000 |
| 7 | T006 | SP-0002 | SP-0002 | HỢP LỆ | Chuột B | 2 | 200.000 | CANCELLED | 400.000 |
| 8 | T007 | SP-0004  | SP-0004 | HỢP LỆ | Màn hình D | 1 | 80.000 | PAID | 80.000 |
| 9 | T008 | SP-0003 | SP-0003 | HỢP LỆ | Bàn phím C | 1 | 100.000 | PAID | 100.000 |

Trong dòng T007, sau mã có một **khoảng trắng không ngắt dòng (non-breaking space)**. Nó khó nhận ra bằng mắt và không nhất thiết được xử lý như dấu cách thông thường. Ví dụ này giúp kiểm tra một nguồn dữ liệu thường gây lỗi khi copy từ web hoặc xuất CSV.

Khi mở rộng bảng, có thể thêm cột **J: KiemTraDinhDang** để lưu kết quả REGEXMATCH và **K: NhomSP** để tra nhóm sản phẩm. Hai cột này là cột kiểm soát/thuộc tính bổ sung, không thay đổi ý nghĩa các cột A:I.

**Đơn vị:** tất cả tiền là VND, cột số tiền chứa số thực của Sheets, không chứa chuỗi có chữ “đ”. Trạng thái PAID là tập đủ điều kiện cho phép tính doanh thu vận hành trong ví dụ; CANCELLED không được tính vào doanh thu PAID.

## 4. Những loại ký tự làm khóa không khớp

Một khóa nhìn giống nhau có thể khác nhau ở ký tự thực:

| Vấn đề | Ví dụ | Rủi ro |
|---|---|---|
| Khoảng trắng đầu/cuối | SP-0001 có dấu cách hai bên | So khớp không tìm thấy. |
| Nhiều khoảng trắng ở giữa | SP - 0001 | Không giống SP-0001 nếu chưa chuẩn hóa. |
| Chữ hoa/thường | sp-0001 | Các nguồn có cách viết khác nhau. |
| Non-breaking space | SP-0001 kèm NBSP | TRIM thông thường có thể không loại bỏ. |
| Narrow no-break space | Ký tự U+202F | Có thể xuất hiện khi copy nội dung có định dạng. |
| Zero-width space | Ký tự U+200B | Không nhìn thấy bằng mắt nhưng vẫn nằm trong chuỗi. |
| Dấu gạch khác mã Unicode | SP–0001 | Không giống dấu gạch nối ASCII. |
| Số 0 đầu bị mất | 0001 thành 1 | Thông tin đã mất khi nhập dạng số. |
| Ký tự Unicode tổ hợp | Một chữ có thể có biểu diễn Unicode khác nhau | So sánh chuỗi có thể không như kỳ vọng. |

**Không phải mọi khác biệt đều nên được xóa.** Dấu gạch nối có thể là thành phần bắt buộc của mã. Nếu tự xóa mọi ký tự không phải chữ/số, hai mã hợp lệ khác nhau có thể bị gộp thành một.

## 5. Các hàm REGEX trong Google Sheets

Google Sheets có ba hàm thường dùng:

| Hàm | Chức năng | Dùng trong bài |
|---|---|---|
| **REGEXREPLACE** | Thay phần khớp regex bằng chuỗi thay thế. | Xóa khoảng trắng không được phép. |
| **REGEXMATCH** | Kiểm tra chuỗi có khớp mẫu hay không; trả TRUE/FALSE. | Kiểm tra định dạng khóa. |
| **REGEXEXTRACT** | Trích phần chuỗi khớp mẫu. | Tách tiền tố hoặc phần số khi có nhu cầu. |

Google Sheets dùng **RE2** cho các hàm regex. Cú pháp RE2 khác một số engine PCRE; không giả định mọi tính năng regex trên công cụ khác đều được hỗ trợ. Google Sheets cũng có giới hạn đối với **Unicode character class matching**. Vì vậy ví dụ trong bài dùng mẫu mã ASCII rõ ràng như [A-Z] và [0-9], không dựa vào Unicode class để xử lý toàn bộ chữ cái tiếng Việt.

### 5.1. Một số thành phần regex cơ bản

| Mẫu | Ý nghĩa |
|---|---|
| ^ | Bắt đầu chuỗi. |
| $ | Kết thúc chuỗi. |
| [A-Z] | Một chữ cái ASCII viết hoa từ A đến Z. |
| [0-9] | Một chữ số từ 0 đến 9. |
| {4} | Lặp đúng bốn lần. |
| + | Một hoặc nhiều lần. |
| \s | Ký tự khoảng trắng theo lớp regex được hỗ trợ. |
| \s+ | Một hoặc nhiều khoảng trắng liên tiếp. |
| - | Dấu gạch nối ASCII trong ví dụ. |

Mẫu:

~~~text
^SP-[0-9]{4}$
~~~

có nghĩa: bắt đầu chuỗi, đúng tiền tố SP-, đúng bốn chữ số và kết thúc chuỗi. Nhờ dấu neo đầu và cuối, chuỗi XXSP-0001YY không được chấp nhận chỉ vì bên trong có đoạn trông giống mã.

## 6. Chuẩn hóa khoảng trắng bằng REGEXREPLACE

### 6.1. Công thức chuẩn hóa cho mã ASCII của bài

Giả sử mã gốc nằm tại GiaoDich!B2, nhập vào GiaoDich!C2:

~~~excel
=IF(
    B2="";
    "";
    UPPER(
        REGEXREPLACE(
            SUBSTITUTE(
                SUBSTITUTE(
                    SUBSTITUTE(TO_TEXT(B2);CHAR(160);" ");
                    UNICHAR(8239);" "
                );
                UNICHAR(8203);""
            );
            "\s+";
            ""
        )
    )
)
~~~

Công thức thực hiện lần lượt:

1. TO_TEXT(B2) đưa giá trị sang văn bản để xử lý chuỗi. Việc này **không khôi phục được số 0 đầu đã mất** nếu nguồn đã lưu mã dưới dạng số.
2. CHAR(160) thay non-breaking space phổ biến bằng dấu cách thông thường.
3. UNICHAR(8239) thay narrow no-break space bằng dấu cách.
4. UNICHAR(8203) loại zero-width space.
5. REGEXREPLACE(...;"\s+";"") bỏ các cụm khoảng trắng theo quy tắc mã sản phẩm của bài.
6. UPPER(...) đưa mã về chữ hoa.
7. IF(B2="";"";...) giữ ô trống là trống, không biến nó thành một khóa giả.

Kết quả:

| MaSP_Goc | MaSP_Chuan |
|---|---|
|  sp-0001  | SP-0001 |
| sp-0002 | SP-0002 |
| SP - 0003 | SP-0003 |
| SP-0004 kèm NBSP | SP-0004 |
| SP-0009 | SP-0009 |

**Công thức này xóa toàn bộ khoảng trắng**, phù hợp với hợp đồng mã sản phẩm quy định không có khoảng trắng ở bất kỳ vị trí nào. Không dùng nó cho tên khách hàng hoặc địa chỉ, nơi khoảng trắng giữa các từ có ý nghĩa.

### 6.2. Nếu dấu gạch Unicode được nguồn coi là tương đương

Một số nguồn có thể xuất dấu gạch ngang dài – (U+2013) thay cho dấu gạch nối ASCII. Chỉ khi **chủ sở hữu danh mục xác nhận chúng cùng ý nghĩa**, có thể thêm bước mapping rõ:

~~~excel
=SUBSTITUTE(A2;UNICHAR(8211);"-")
~~~

Đưa bước này vào trước REGEXMATCH. Không xóa tất cả dấu câu hoặc đổi mọi loại dash theo suy đoán. Dấu gạch khác có thể là một phần của mã khác.

### 6.3. TRIM và CLEAN có đủ không?

- **TRIM** xử lý khoảng trắng đầu/cuối và khoảng trắng lặp theo hành vi của Sheets, nhưng **không bảo đảm loại NBSP**.
- **CLEAN** loại một số ký tự không in được ASCII, nhưng **không phải bộ chuẩn hóa mọi ký tự Unicode ẩn**.
- **SUBSTITUTE** với mã ký tự cụ thể hữu ích khi biết chính xác ký tự nguồn.
- **REGEXREPLACE** xử lý mẫu khoảng trắng nhất quán sau khi thay các ký tự đặc biệt đã biết.

Nên giữ các bước chuẩn hóa **rõ ràng và có thể giải thích**. Một công thức quá rộng có thể làm mất thông tin mà không để lại dấu vết.

## 7. Kiểm tra định dạng bằng REGEXMATCH

Sau khi chuẩn hóa, tại GiaoDich!J2 hoặc một cột kiểm tra riêng:

~~~excel
=IF(
    C2="";
    "TRỐNG";
    IF(
        REGEXMATCH(C2;"^SP-[0-9]{4}$");
        "ĐÚNG MẪU";
        "SAI MẪU"
    )
)
~~~

Kết quả:

- SP-0001 → ĐÚNG MẪU.
- SP-0099 → ĐÚNG MẪU.
- SP-99 → SAI MẪU.
- SP0001 → SAI MẪU.
- SP-00A1 → SAI MẪU.
- Ô trống → TRỐNG.

### 7.1. REGEXMATCH không chứng minh mã có trong danh mục

Một chuỗi SP-9999 có thể đúng mẫu nhưng **chưa từng được cấp trong danh mục**. Cần phân biệt:

1. **Đúng định dạng:** thỏa quy tắc hình thức.
2. **Tồn tại trong danh mục:** có một bản ghi tương ứng.
3. **Khóa duy nhất:** chỉ có đúng một bản ghi.
4. **Đang hoạt động:** sản phẩm được phép dùng trong kỳ.
5. **Được phép giao dịch:** phù hợp trạng thái/hiệu lực và quyền nghiệp vụ.

Đừng hiển thị một trạng thái chung “Hợp lệ” nếu chỉ kiểm tra REGEXMATCH.

### 7.2. Không xóa dấu tiếng Việt khỏi tên sản phẩm để làm khóa

Tên “Bàn phím C” và “Ban phim C” có thể là hai cách hiển thị hoặc hai giá trị khác nhau tùy hệ thống. Regex ASCII không đại diện đầy đủ cho chữ tiếng Việt có dấu. Hãy dùng **mã ổn định ASCII** làm khóa; giữ nguyên tên có dấu làm nhãn. Nếu hệ thống bắt buộc dùng mã Unicode, cần quy tắc chuẩn hóa Unicode và bảng mapping được kiểm thử ở nguồn.

## 8. Số 0 đầu và kiểu dữ liệu text

Mã 0007 là một **định danh**, không phải số lượng bảy. Nếu Google Sheets nhập mã đó vào ô kiểu Number, giá trị có thể thành 7. Công thức TO_TEXT(7) chỉ trả văn bản 7, không thể biết rằng nguồn từng có bốn chữ số.

Cách phòng ngừa:

1. Đặt cột mã thành **Format → Number → Plain text** trước khi dán/import dữ liệu.
2. Khi nhập CSV, xác định cột mã là text ở bước nhập.
3. Không dùng phép cộng, trừ hay làm tròn trên khóa.
4. Nếu độ dài cố định, kiểm tra mẫu và độ dài sau khi nhận nguồn.
5. Nếu số 0 đầu đã mất, chỉ khôi phục bằng quy tắc được xác nhận (ví dụ mã luôn có bốn số), không tự PAD số cho mọi cột số.

Với mã sản phẩm trong bài có tiền tố SP-, giữ text ngay từ đầu là cách an toàn.

## 9. Kiểm tra khóa duy nhất trong danh mục

Tra cứu chỉ đáng tin khi bảng danh mục có **một dòng cho mỗi khóa chuẩn**.

Tại DM_SanPham!F2, kiểm tra số lần xuất hiện của khóa chuẩn:

~~~excel
=IF(
    B2="";
    "TRỐNG";
    IF(
        COUNTIF($B$2:$B$5;B2)=1;
        "DUY NHẤT";
        "TRÙNG KHÓA"
    )
)
~~~

Kết quả mong đợi là **DUY NHẤT** cho cả bốn sản phẩm.

### 9.1. Trùng sau chuẩn hóa nguy hiểm hơn trùng nguyên bản

Giả sử danh mục nhận hai dòng:

| MaSP_Goc | MaSP_Chuan |
|---|---|
| SP-0002 | SP-0002 |
| sp - 0002 | SP-0002 |

Hai chuỗi gốc khác nhau nhưng cùng thành khóa chuẩn. Nếu không kiểm tra, XLOOKUP thường trả bản ghi khớp đầu tiên theo hướng tìm kiếm; người dùng không thấy cảnh báo rằng danh mục đang mơ hồ.

**Không tự chọn bản ghi đầu tiên.** Phải xác minh hai dòng là:

- Một bản ghi trùng do nạp lặp.
- Hai phiên bản lịch sử cần quản lý hiệu lực.
- Hai thực thể khác nhau nhưng đang bị chuẩn hóa gộp nhầm.
- Một lỗi nhập liệu cần chủ danh mục xử lý.

### 9.2. Công thức kiểm tra số lượng khóa trùng

Với khóa đang kiểm tra tại B2:

~~~excel
=COUNTIF($B$2:$B$5;B2)
~~~

- **0:** không có trong danh mục.
- **1:** có một bản ghi.
- **Từ 2 trở lên:** trùng khóa chuẩn.

Có thể dùng conditional formatting để tô các dòng có COUNTIF lớn hơn 1, nhưng màu chỉ là cách trình bày; cần có **cột trạng thái và danh sách ngoại lệ** để xử lý.

## 10. Tra cứu bằng XLOOKUP trong Google Sheets

XLOOKUP phù hợp khi muốn tìm một khóa trong một vùng và trả về thuộc tính từ vùng tương ứng.

### 10.1. Lấy tên sản phẩm

Giả sử:

- GiaoDich!C2:C là khóa chuẩn giao dịch.
- DM_SanPham!B2:B5 là khóa chuẩn danh mục.
- DM_SanPham!C2:C5 là tên sản phẩm.

Tại GiaoDich!E2:

~~~excel
=IF(
    C2="";
    "";
    IF(
        COUNTIF(DM_SanPham!$B$2:$B$5;C2)=1;
        XLOOKUP(
            C2;
            DM_SanPham!$B$2:$B$5;
            DM_SanPham!$C$2:$C$5;
            "KHÔNG TÌM THẤY";
            0
        );
        ""
    )
)
~~~

Các đối số:

1. C2: khóa cần tìm.
2. DM_SanPham!B2:B5: vùng khóa.
3. DM_SanPham!C2:C5: vùng trả về.
4. "KHÔNG TÌM THẤY": giá trị nếu không có kết quả.
5. 0: yêu cầu so khớp chính xác.

Google Sheets XLOOKUP hỗ trợ khóa tìm kiếm, vùng tra, vùng trả về, giá trị khi không tìm thấy, chế độ khớp và hướng tìm kiếm. Trong ví dụ, dùng **exact match**. Dù XLOOKUP có thể trả kết quả đầu tiên, công thức vẫn kiểm tra COUNTIF bằng 1 trước để chặn khóa trùng.

### 10.2. Lấy nhóm sản phẩm

Tại GiaoDich!K2 nếu cột K được dùng cho nhóm:

~~~excel
=IF(
    COUNTIF(DM_SanPham!$B$2:$B$5;C2)=1;
    XLOOKUP(
        C2;
        DM_SanPham!$B$2:$B$5;
        DM_SanPham!$D$2:$D$5;
        "KHÔNG TÌM THẤY";
        0
    );
    ""
)
~~~

Cùng khóa chuẩn có thể tra nhiều thuộc tính; hãy giữ công thức và trạng thái nhất quán.

### 10.3. Không nên dùng giá trị mặc định bằng 0

Công thức sau có thể che lỗi:

~~~excel
=IFNA(XLOOKUP(C2;DM_SanPham!B2:B5;DM_SanPham!C2:C5);0)
~~~

Tên sản phẩm không tìm thấy sẽ biến thành số 0. Nếu giá trị trả về là doanh thu hoặc mục tiêu, 0 còn dễ bị hiểu là **không có bán hàng**. Dùng thông báo rõ như “KHÔNG TÌM THẤY” ở cột trạng thái; không gộp lỗi tra cứu với giá trị nghiệp vụ.

## 11. Tra cứu bằng INDEX kết hợp MATCH

Nếu phiên bản Google Sheets hoặc quy trình workbook không dùng XLOOKUP, có thể sử dụng INDEX + MATCH.

### 11.1. Cú pháp và ý nghĩa

~~~excel
=INDEX(vùng_trả_về; MATCH(khóa_cần_tìm; vùng_khóa; 0))
~~~

- **MATCH** xác định vị trí tương đối của khóa.
- Số **0** yêu cầu khớp chính xác.
- **INDEX** trả về giá trị ở vị trí đó trong vùng kết quả.

Tại GiaoDich!E2:

~~~excel
=IF(
    C2="";
    "";
    IF(
        COUNTIF(DM_SanPham!$B$2:$B$5;C2)=1;
        INDEX(
            DM_SanPham!$C$2:$C$5;
            MATCH(C2;DM_SanPham!$B$2:$B$5;0)
        );
        ""
    )
)
~~~

Với khóa SP-0003, MATCH trả vị trí **3** trong vùng B2:B5, INDEX lấy tên ở vị trí thứ ba trong C2:C5 là **Bàn phím C**.

### 11.2. Bắt lỗi #N/A đúng chỗ

Nếu chỉ muốn thông báo khi không tìm thấy:

~~~excel
=IFNA(
    INDEX(
        DM_SanPham!$C$2:$C$5;
        MATCH(C2;DM_SanPham!$B$2:$B$5;0)
    );
    "KHÔNG TÌM THẤY"
)
~~~

IFNA chỉ xử lý #N/A; nó không sửa #REF!, lỗi kiểu dữ liệu hoặc khóa trùng. Cần kiểm tra uniqueness trước nếu kết quả phải có đúng một bản ghi.

### 11.3. Vì sao luôn ghi số 0 trong MATCH?

Nếu bỏ đối số cuối, MATCH mặc định có thể sử dụng chế độ khớp gần đúng. Với khóa mã sản phẩm, không nên trả một mã “gần nhất”. Dùng:

~~~excel
=MATCH(C2;DM_SanPham!$B$2:$B$5;0)
~~~

Không dùng 1 hoặc -1 cho mã sản phẩm thông thường. Các chế độ xấp xỉ chỉ dùng khi nghiệp vụ thực sự cần tìm ngưỡng, chẳng hạn bậc giá đã sắp xếp và được kiểm soát.

## 12. XLOOKUP hay INDEX + MATCH?

| Tiêu chí | XLOOKUP | INDEX + MATCH |
|---|---|---|
| Cách đọc | Một hàm thể hiện rõ vùng tìm và vùng trả. | Hai hàm lồng nhau, cần hiểu vị trí tương đối. |
| Khớp chính xác | Có thể chỉ rõ match_mode = 0; mặc định thường là exact. | MATCH cần đối số 0. |
| Không tìm thấy | Có đối số missing_value. | Thường xử lý bằng IFNA. |
| Trả về nhiều cột | Có thể trả một vùng kết quả tương ứng. | Cần mở rộng vùng INDEX hoặc dùng công thức riêng. |
| Tương thích | Cần môi trường Sheets hỗ trợ XLOOKUP. | Cách làm lâu đời, dễ chuyển đổi trong nhiều bảng tính. |
| Khóa trùng | Có thể trả lần khớp đầu tiên. | MATCH cũng thường trả lần khớp đầu tiên. |
| Kiểm soát chất lượng | Vẫn cần COUNTIF/kiểm tra khóa. | Vẫn cần COUNTIF/kiểm tra khóa. |

**Không có hàm nào tự phát hiện khóa trùng.** Chọn XLOOKUP hay INDEX/MATCH theo khả năng tương thích và cách đội ngũ duy trì công thức; chất lượng tra cứu vẫn phụ thuộc khóa chuẩn, uniqueness và quy tắc xử lý ngoại lệ.

## 13. Tách ba trạng thái: sai định dạng, không có danh mục, trùng khóa

Một cột trạng thái riêng giúp người vận hành biết phải sửa ở đâu.

Giả sử khóa chuẩn nằm tại GiaoDich!C2, mẫu đúng là SP- cộng bốn chữ số, khóa danh mục ở DM_SanPham!B2:B5. Công thức:

~~~excel
=IF(
    C2="";
    "TRỐNG";
    IF(
        NOT(REGEXMATCH(C2;"^SP-[0-9]{4}$"));
        "SAI ĐỊNH DẠNG";
        IF(
            COUNTIF(DM_SanPham!$B$2:$B$5;C2)=0;
            "KHÔNG CÓ DANH MỤC";
            IF(
                COUNTIF(DM_SanPham!$B$2:$B$5;C2)>1;
                "TRÙNG KHÓA DANH MỤC";
                "HỢP LỆ"
            )
        )
    )
)
~~~

Bảng trạng thái:

| Trạng thái | Ý nghĩa | Chủ thể xử lý thường gặp |
|---|---|---|
| **TRỐNG** | Không nhận được mã. | Chủ sở hữu nguồn hoặc người nhập. |
| **SAI ĐỊNH DẠNG** | Không theo hợp đồng khóa. | Đầu mối nhập liệu/tích hợp. |
| **KHÔNG CÓ DANH MỤC** | Mã đúng mẫu nhưng chưa được cấp hoặc chưa đồng bộ. | Chủ danh mục sản phẩm. |
| **TRÙNG KHÓA DANH MỤC** | Có nhiều bản ghi cùng khóa chuẩn. | Quản trị master data. |
| **HỢP LỆ** | Đúng mẫu và có duy nhất một bản ghi. | Có thể tra cứu thuộc tính tiếp theo. |

**Không dùng một trạng thái “Lỗi” chung cho mọi trường hợp** nếu đội vận hành cần biết nơi sửa. Sai định dạng và không có danh mục là hai nguyên nhân khác nhau.

## 14. Kết quả ví dụ và đối soát doanh thu

Với bộ dữ liệu tám giao dịch ở mục 3:

- Có **7 dòng PAID**, 1 dòng CANCELLED.
- Một dòng PAID mang mã SP-0009 đúng định dạng nhưng không có trong danh mục.
- Sáu dòng PAID còn lại được ánh xạ duy nhất.
- Doanh thu PAID toàn nguồn là **1.220.000 VND**.
- Doanh thu PAID đã ánh xạ được sản phẩm là **1.130.000 VND**.
- Doanh thu PAID chưa ánh xạ là **90.000 VND**.
- Dòng CANCELLED có giá trị **400.000 VND**, không thuộc doanh thu PAID.

### 14.1. Đối soát theo sản phẩm đã ánh xạ

| Mã sản phẩm | Doanh thu PAID đã ánh xạ (VND) |
|---|---:|
| SP-0001 | **450.000** |
| SP-0002 | **200.000** |
| SP-0003 | **400.000** |
| SP-0004 | **80.000** |
| **Tổng** | **1.130.000** |

~~~text
SP-0001 = 300.000 + 150.000 = 450.000
SP-0002 = 200.000
SP-0003 = 300.000 + 100.000 = 400.000
SP-0004 = 80.000

Tổng đã ánh xạ = 450.000 + 200.000 + 400.000 + 80.000
                = 1.130.000 VND

Mã SP-0009 chưa có danh mục = 90.000 VND

Tổng PAID nguồn = 1.130.000 + 90.000
                = 1.220.000 VND
~~~

### 14.2. Công thức tổng hợp có kiểm soát

Doanh thu PAID đã ánh xạ:

~~~excel
=SUMIFS(
    GiaoDich!$I$2:$I$9;
    GiaoDich!$H$2:$H$9;"PAID";
    GiaoDich!$D$2:$D$9;"HỢP LỆ"
)
~~~

Doanh thu PAID chưa ánh xạ:

~~~excel
=SUMIFS(
    GiaoDich!$I$2:$I$9;
    GiaoDich!$H$2:$H$9;"PAID";
    GiaoDich!$D$2:$D$9;"KHÔNG CÓ DANH MỤC"
)
~~~

Tổng doanh thu PAID nguồn:

~~~excel
=SUMIFS(
    GiaoDich!$I$2:$I$9;
    GiaoDich!$H$2:$H$9;"PAID"
)
~~~

Số dòng PAID chưa ánh xạ:

~~~excel
=COUNTIFS(
    GiaoDich!$H$2:$H$9;"PAID";
    GiaoDich!$D$2:$D$9;"KHÔNG CÓ DANH MỤC"
)
~~~

Kết quả phải là **1 dòng, 90.000 VND**. Khi mã được thêm vào danh mục và kiểm tra lại, doanh thu có thể chuyển từ nhóm chưa ánh xạ sang sản phẩm tương ứng; **tổng PAID nguồn vẫn phải là 1.220.000 VND**.

### 14.3. Vì sao không thay “không tìm thấy” bằng 0?

Nếu mã SP-0009 bị đổi thành doanh thu 0 hoặc bị bỏ khỏi báo cáo mà không có bảng ngoại lệ, người xem chỉ thấy tổng sản phẩm **1.130.000 VND** và có thể tưởng đó là tổng PAID đầy đủ.

Báo cáo nên trình bày riêng:

- Doanh thu PAID toàn nguồn: **1.220.000 VND**.
- Doanh thu PAID đã ánh xạ: **1.130.000 VND**.
- Doanh thu PAID chưa ánh xạ: **90.000 VND**.
- Trạng thái: **chưa hoàn tất đối soát danh mục**.

Không công bố phân tích theo sản phẩm như dữ liệu đầy đủ cho đến khi ngoại lệ được xử lý hoặc có chấp thuận rõ ràng cho việc hiển thị phần chưa phân loại.

## 15. Chuẩn hóa ở một nơi và tái sử dụng

Khi nhiều công thức cùng lặp lại REGEXREPLACE, rủi ro mỗi nơi dùng một quy tắc khác nhau tăng lên. Nên tạo **cột MaSP_Chuan duy nhất** trong nguồn hoặc một bước chuẩn hóa có kiểm soát.

### 15.1. Vì sao không nhúng regex vào mọi XLOOKUP?

Công thức lồng dài có thể viết được, nhưng khó kiểm toán:

~~~excel
=XLOOKUP(
    UPPER(REGEXREPLACE(SUBSTITUTE(B2;CHAR(160);"");"\s+";""));
    DM_SanPham!B2:B5;
    DM_SanPham!C2:C5
)
~~~

Công thức này chỉ làm sạch một loại ký tự được nêu; nếu bảng danh mục dùng quy tắc khác, hai phía vẫn không đồng nhất. Người sửa công thức có thể quên thay đổi cả hai nơi.

**Cách khuyến nghị:**

1. Giữ mã gốc.
2. Tạo cột khóa chuẩn.
3. Kiểm tra định dạng.
4. Kiểm tra duy nhất và trạng thái danh mục.
5. Tra cứu bằng cột chuẩn.
6. Đối soát số dòng và giá trị chưa ánh xạ.

### 15.2. Khi có nhiều nguồn

Nếu POS, ERP và file nhập tay có quy tắc khác nhau, có thể tạo bảng mapping:

| Nguồn | Mã gốc | Mã chuẩn | Trạng thái mapping |
|---|---|---|---|
| POS_A | sp 0001 | SP-0001 | APPROVED |
| ERP_B | SP-0001 | SP-0001 | APPROVED |
| CSV_C | SP–0001 | SP-0001 | APPROVED nếu đã xác nhận dash tương đương |
| MANUAL | SP-001 | — | REJECTED |

Mapping có người sở hữu và thời điểm hiệu lực sẽ dễ truy vết hơn việc thêm ngoại lệ tùy tiện vào một công thức regex chung.

## 16. Kiểm tra khóa và lookup bằng Data validation

Google Sheets hỗ trợ **Data → Data validation** để giảm lỗi nhập mã.

Có thể thiết lập:

- Dropdown từ danh sách khóa chuẩn DM_SanPham!B2:B.
- Chỉ chấp nhận giá trị từ danh sách.
- Hiển thị cảnh báo hoặc từ chối giá trị ngoài danh sách tùy quy trình.
- Dùng một vùng danh mục có tên hoặc phạm vi ổn định để tái sử dụng.

**Data validation không thay thế kiểm tra sau nhập.** Người dùng có thể dán nhiều ô, dữ liệu nhập từ kết nối hoặc nguồn tự động có thể không đi qua thao tác chọn dropdown; danh mục cũng có thể thay đổi sau khi nhập. Vẫn phải chạy kiểm tra REGEXMATCH, COUNTIF và trạng thái lookup.

### 16.1. Tạo danh sách ngoại lệ

Trang KiemTra có thể lọc các dòng:

- TRỐNG.
- SAI ĐỊNH DẠNG.
- KHÔNG CÓ DANH MỤC.
- TRÙNG KHÓA DANH MỤC.

Mỗi ngoại lệ nên có:

| Trường | Ý nghĩa |
|---|---|
| MaGD | Dòng giao dịch cần xử lý. |
| MaSP_Goc | Giá trị nhận từ nguồn. |
| MaSP_Chuan | Kết quả chuẩn hóa. |
| TrangThaiTraCuu | Nguyên nhân ngoại lệ. |
| GiaTriDongVND | Giá trị tiền có liên quan. |
| Nguon/Batch | File hoặc hệ thống gửi. |
| NguoiXuLy | Đầu mối phụ trách. |
| NgayXuLy | Ngày cập nhật mapping. |
| GhiChu | Quyết định chuẩn hóa và bằng chứng. |

Không xóa dòng ngoại lệ khỏi nguồn để làm dashboard đẹp hơn. Hãy xử lý tại danh mục hoặc công khai phần chưa phân loại.

## 17. Các giới hạn cần biết về REGEX và Unicode

### 17.1. RE2 không phải PCRE

Google Sheets dùng engine **RE2**. Một số biểu thức quen thuộc trong PCRE hoặc JavaScript có thể không được hỗ trợ theo cùng cách, chẳng hạn lookbehind hoặc backreference trong mẫu. Viết regex ngắn, dễ kiểm tra và chỉ dùng tính năng được Sheets hỗ trợ.

### 17.2. Mã Unicode có thể có nhiều biểu diễn

Một ký tự hiển thị giống nhau đôi khi có thể được biểu diễn bằng các chuỗi code point khác nhau (ví dụ chữ có dấu được tạo thành một ký tự dựng sẵn hoặc chữ cái cộng dấu kết hợp). Google Sheets không cung cấp một hàm NFC/NFD tổng quát để chuẩn hóa mọi chuỗi Unicode trong công thức thông thường.

Với khóa sản phẩm, giải pháp tốt nhất là **mã định danh ổn định theo bộ ký tự được quy định**, thường là ASCII. Nếu mã nghiệp vụ bắt buộc chứa Unicode:

- Chủ sở hữu dữ liệu phải quy định cách chuẩn hóa Unicode.
- Kiểm tra mẫu thực tế từ mọi hệ thống nguồn.
- Dùng bảng mapping cho trường hợp đặc biệt.
- Không tự xóa dấu hoặc thay ký tự nhìn giống nhau mà không có phê duyệt.
- Kiểm thử khóa sau import/export và khi copy giữa ứng dụng.

### 17.3. Chữ hoa/thường và tính duy nhất

UPPER đưa khóa về dạng chữ hoa theo quy tắc chuyển đổi của Sheets. Các hàm tra cứu thông thường không nên được dùng để phân biệt mã chỉ khác chữ hoa/thường. Nếu hệ thống nguồn coi ab01 và AB01 là hai mã khác nhau, cần quy tắc tra cứu phân biệt hoa/thường (ví dụ kết hợp EXACT/FILTER) và kiểm thử riêng; không chuẩn hóa UPPER.

## 18. Hiệu năng và cách mở rộng bảng tính

Khi dữ liệu tăng từ vài trăm lên hàng trăm nghìn dòng, việc chạy REGEXREPLACE và XLOOKUP lặp đi lặp lại trên toàn cột có thể làm Sheets chậm.

### 18.1. Giảm tính toán không cần thiết

- Giới hạn phạm vi hợp lý thay vì tham chiếu toàn cột trong nhiều công thức nặng khi không cần.
- Tạo cột chuẩn hóa một lần, không lặp regex trong từng measure.
- Chỉ tra thuộc tính cần dùng; tránh hàng chục công thức XLOOKUP lặp lại cùng khóa khi có thể tổ chức bảng tham chiếu phù hợp.
- Tránh công thức volatile không cần thiết.
- Kiểm tra công thức mảng và phạm vi kết quả khi dùng ARRAYFORMULA.
- Với dữ liệu lớn hoặc nhiều nguồn, cân nhắc chuẩn hóa bằng pipeline/Power Query/warehouse trước khi tải vào Sheets.

### 18.2. ARRAYFORMULA có thể hữu ích nhưng cần kiểm tra

Google Sheets có thể dùng ARRAYFORMULA để áp dụng một phép biến đổi cho nhiều dòng. Ví dụ, tùy cách bố trí dữ liệu và phạm vi:

~~~excel
=ARRAYFORMULA(
    IF(
        B2:B="";
        "";
        UPPER(
            REGEXREPLACE(
                SUBSTITUTE(B2:B;CHAR(160);" ");
                "\s+";
                ""
            )
        )
    )
)
~~~

Đây là minh họa cho một dải dữ liệu đơn giản; để xử lý đầy đủ NBSP, narrow no-break và zero-width như công thức từng dòng ở mục 6, hãy mở rộng cùng các bước SUBSTITUTE. Không đặt dữ liệu thủ công bên dưới vùng kết quả mảng vì có thể chặn kết quả tràn. Hãy kiểm tra khi thêm dòng và khi thay đổi vùng nguồn.

## 19. Cập nhật danh mục và kiểm toán sau refresh

Một mã mới xuất hiện trong giao dịch có thể là:

- Sản phẩm mới chưa được thêm danh mục.
- Mã cũ đã ngừng hiệu lực.
- Lỗi nhập liệu.
- Mã từ nguồn khác chưa có mapping.
- Một mã đã đổi do chuyển hệ thống.

Không tự thêm mọi mã lạ vào danh mục chỉ để XLOOKUP trả kết quả. Cần có quy trình chủ sở hữu danh mục duyệt.

### 19.1. Quy trình cập nhật

1. Nhận batch dữ liệu mới, ghi nguồn và thời điểm.
2. Giữ nguyên mã gốc.
3. Chạy chuẩn hóa theo phiên bản quy tắc đã duyệt.
4. Kiểm tra mẫu REGEX và danh sách khóa trùng.
5. Liệt kê mã không có danh mục và số tiền/số dòng liên quan.
6. Chủ danh mục quyết định tạo mã mới, mapping alias hoặc từ chối.
7. Cập nhật bảng danh mục có lịch sử phiên bản/người duyệt.
8. Tính lại lookup và đối soát tổng nguồn trước/sau.
9. Ghi thời điểm công bố và số dòng ngoại lệ còn lại.

### 19.2. Lưu ý về lịch sử

Nếu mã SP-0002 được đổi thành SP-0200, không nên ghi đè lịch sử mà không có quy tắc. Tùy nghiệp vụ, có thể:

- Giữ mã cũ như alias ánh xạ về mã mới.
- Quản lý ngày hiệu lực của mapping.
- Lưu bảng danh mục phiên bản theo thời gian.
- Giữ khóa giao dịch lịch sử như lúc phát sinh và bổ sung khóa chuẩn phục vụ báo cáo.

Việc chọn cách nào phụ thuộc vào việc doanh nghiệp muốn **báo cáo theo mã tại thời điểm giao dịch** hay **gom lịch sử về mã hiện hành**. Cần thống nhất trước khi dùng để so sánh xu hướng.

## 20. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| XLOOKUP không tìm thấy mã nhìn giống | Khoảng trắng, NBSP, zero-width hoặc dash khác. | Giữ mã gốc, chuẩn hóa hai phía cùng quy tắc. |
| REGEXMATCH trả FALSE | Mã sai tiền tố/độ dài hoặc regex chưa đúng hợp đồng. | Xác minh mẫu và nguồn, không nới regex tùy tiện. |
| SP-0009 đúng mẫu nhưng lookup lỗi | Chưa có mã trong danh mục. | Tạo ngoại lệ và chuyển chủ danh mục duyệt. |
| XLOOKUP trả một tên nhưng danh mục có hai mã chuẩn giống nhau | Hàm trả khớp đầu tiên. | COUNTIF uniqueness và xử lý duplicate. |
| Mã 0007 thành 7 | Cột đã bị lưu dạng số. | Nhập/import dưới dạng Plain text; khôi phục chỉ khi quy tắc được xác nhận. |
| SP–0001 không khớp SP-0001 | Dấu gạch Unicode khác. | Mapping ký tự rõ ràng nếu hai dấu được xác nhận tương đương. |
| REGEXREPLACE xóa nhầm một phần mã | Mẫu quá rộng hoặc bỏ dấu câu có ý nghĩa. | Chỉ chuẩn hóa thành phần được hợp đồng cho phép. |
| Mã tiếng Việt mất dấu | Regex ASCII được dùng sai mục đích. | Dùng ID ổn định; không transliterate nhãn. |
| Lookup ra 0 khi không có mã | IFNA/IFERROR dùng giá trị thay thế 0. | Trả trạng thái “KHÔNG TÌM THẤY”, đối soát riêng. |
| Tổng theo sản phẩm thấp hơn nguồn | Có giao dịch chưa ánh xạ bị bỏ khỏi tổng nhóm. | Đối soát doanh thu matched + unmatched = nguồn đủ điều kiện. |
| COUNTIF trùng sau chuẩn hóa | Hai mã gốc hội tụ về một khóa chuẩn. | Xác định alias, duplicate hay va chạm do quy tắc. |
| Data validation không chặn giá trị dán | Dán/import có thể không đi qua thao tác dropdown như dự kiến. | Kiểm tra sau nhập bằng công thức và bảng ngoại lệ. |
| Công thức chạy chậm | Regex và lookup lặp trên toàn cột/phạm vi lớn. | Tạo cột chuẩn một lần, giới hạn vùng và cân nhắc pipeline. |
| Công thức đúng nhưng thuộc tính sản phẩm cũ | Danh mục/mapping chưa refresh hoặc dùng snapshot cũ. | Ghi version, thời điểm và cập nhật nguồn. |

## 21. Bài tập độc lập: chuẩn hóa mã nhà cung cấp và tra cứu danh mục

**Tình huống mới, độc lập với bộ SP-0001 đến SP-0004.** Một nhóm BI nhận mã nhà cung cấp từ biểu mẫu và muốn tra tên nhà cung cấp, nhóm hàng trong Google Sheets. Quy ước mã chuẩn là:

- Tiền tố NCC-.
- Bốn chữ số ASCII.
- Chữ hoa.
- Không có khoảng trắng.
- Mã lưu dưới dạng text.
- Mỗi mã chuẩn chỉ có một bản ghi danh mục.

### 21.1. Danh mục NCC

| NCC_Goc | NCC_Chuan | TenNCC | Nhom |
|---|---|---|---|
| NCC-0101 | NCC-0101 | Công ty An | Nguyên liệu |
| NCC-0102 | NCC-0102 | Công ty Bình | Bao bì |
| NCC-0103 | NCC-0103 | Công ty Chi | Thiết bị |

### 21.2. Dữ liệu nhập

| MaPhieu | NCC_Goc | GiaTriVND |
|---|---|---:|
| P01 | " ncc-0101 " | 1.200.000 |
| P02 | "NCC - 0102" | 800.000 |
| P03 | "NCC-0103 " | 500.000 |
| P04 | NCC-0199 | 300.000 |
| P05 | NCC-0101 | 700.000 |
| P06 | NCC-0102 | 400.000 |

### 21.3. Yêu cầu thực hành

1. Viết công thức REGEXREPLACE chuẩn hóa khoảng trắng, NBSP, zero-width và chữ hoa.
2. Viết REGEXMATCH kiểm tra mẫu NCC- cộng bốn chữ số.
3. Viết COUNTIF kiểm tra khóa danh mục có duy nhất hay không.
4. Viết XLOOKUP trả tên NCC khi khóa có đúng một bản ghi.
5. Viết INDEX + MATCH thay thế XLOOKUP với so khớp chính xác.
6. Phân loại P04: đúng định dạng nhưng chưa có danh mục hay sai định dạng?
7. Tính tổng giá trị đã ánh xạ và chưa ánh xạ.
8. Nếu danh mục thêm một dòng có mã gốc ncc - 0102, sau chuẩn hóa điều gì xảy ra?
9. Vì sao không nên dùng IFERROR(...;0) cho tên hoặc giá trị tra cứu?
10. Nêu tối thiểu năm bước kiểm tra trước khi phát hành bảng tổng hợp theo nhà cung cấp.

### 21.4. Đáp án tự đối chiếu

**Câu 1.** Công thức tại cột NCC_Chuan, giả sử NCC_Goc ở B2:

~~~excel
=IF(
    B2="";
    "";
    UPPER(
        REGEXREPLACE(
            SUBSTITUTE(
                SUBSTITUTE(
                    SUBSTITUTE(TO_TEXT(B2);CHAR(160);" ");
                    UNICHAR(8239);" "
                );
                UNICHAR(8203);""
            );
            "\s+";
            ""
        )
    )
)
~~~

Kết quả P01–P06 lần lượt là NCC-0101, NCC-0102, NCC-0103, NCC-0199, NCC-0101 và NCC-0102.

**Câu 2.**

~~~excel
=REGEXMATCH(C2;"^NCC-[0-9]{4}$")
~~~

Kết quả các mã trên đều TRUE theo mẫu, bao gồm NCC-0199.

**Câu 3.** Với danh mục khóa chuẩn ở DM_NCC!B2:B4:

~~~excel
=COUNTIF(DM_NCC!$B$2:$B$4;C2)
~~~

P01/P02/P03/P05/P06 có số lần khớp **1**; P04 có **0**.

**Câu 4.**

~~~excel
=IF(
    COUNTIF(DM_NCC!$B$2:$B$4;C2)=1;
    XLOOKUP(C2;DM_NCC!$B$2:$B$4;DM_NCC!$C$2:$C$4;"KHÔNG TÌM THẤY";0);
    "KHÔNG CÓ HOẶC TRÙNG KHÓA"
)
~~~

P04 trả trạng thái không có danh mục. Trong triển khai, nên tách rõ trường hợp 0 và lớn hơn 1.

**Câu 5.**

~~~excel
=IFNA(
    INDEX(
        DM_NCC!$C$2:$C$4;
        MATCH(C2;DM_NCC!$B$2:$B$4;0)
    );
    "KHÔNG TÌM THẤY"
)
~~~

**Câu 6.** P04 có mẫu NCC-0199 đúng định dạng nhưng COUNTIF bằng **0**, do đó **không có trong danh mục**.

**Câu 7.**

~~~text
Đã ánh xạ = 1.200.000 + 800.000 + 500.000 + 700.000 + 400.000
           = 3.600.000 VND

Chưa ánh xạ = 300.000 VND

Tổng nguồn = 3.600.000 + 300.000
           = 3.900.000 VND
~~~

**Câu 8.** Nếu dòng ncc - 0102 được chuẩn hóa thành NCC-0102, danh mục sẽ có **hai khóa chuẩn trùng**. Không tự chọn bản ghi đầu tiên; phải xác minh đó là bản trùng, alias hay lỗi dữ liệu và xử lý trước khi công bố.

**Câu 9.** IFERROR(...;0) làm mất khác biệt giữa **không tìm thấy**, **trùng khóa**, **lỗi tham chiếu** và giá trị bằng 0. Tên nhà cung cấp không tìm thấy không phải tên số 0; giá trị tiền không ánh xạ không được coi là khoản không phát sinh.

**Câu 10.** Tối thiểu: giữ mã gốc; chuẩn hóa hai phía theo cùng quy tắc; kiểm tra regex; kiểm tra danh mục duy nhất; phân loại mã không có danh mục; đối soát tổng đã ánh xạ + chưa ánh xạ với tổng nguồn; ghi version/ngày cập nhật và người duyệt.

## 22. Checklist trước khi dùng khóa chuẩn và lookup trong báo cáo BI

- [ ] Chủ sở hữu dữ liệu đã duyệt **mẫu mã và quy tắc chuẩn hóa**.
- [ ] Mã được giữ dạng **text**, không mất số 0 đầu.
- [ ] Có cột **mã gốc** và **mã chuẩn** riêng.
- [ ] Hai phía nguồn và danh mục dùng **cùng một công thức/quy tắc**.
- [ ] Khoảng trắng thường, NBSP, narrow no-break và zero-width được kiểm tra khi có bằng chứng nguồn.
- [ ] Không xóa dấu gạch hoặc dấu câu có ý nghĩa chỉ để lookup thành công.
- [ ] REGEXMATCH xác minh đúng định dạng, không nhầm với việc tồn tại trong danh mục.
- [ ] Regex được viết theo engine RE2 của Google Sheets, không giả định PCRE/Unicode class hỗ trợ giống nhau.
- [ ] Không loại dấu tiếng Việt khỏi nhãn để tạo khóa tùy tiện.
- [ ] Danh mục có khóa chuẩn **không rỗng và duy nhất** sau chuẩn hóa.
- [ ] COUNTIF phân biệt 0, 1 và lớn hơn 1.
- [ ] XLOOKUP dùng khớp chính xác hoặc INDEX/MATCH có đối số MATCH là 0.
- [ ] Không để hàm trả khớp đầu tiên che khóa trùng.
- [ ] Giá trị không tìm thấy có **trạng thái riêng**, không đổi thành 0.
- [ ] Bảng ngoại lệ có mã gốc, khóa chuẩn, nguồn, số tiền, trạng thái và người xử lý.
- [ ] Tổng đã ánh xạ + chưa ánh xạ đối soát với tổng nguồn đủ điều kiện.
- [ ] Data validation được dùng như lớp giảm lỗi, không thay kiểm tra sau nhập.
- [ ] Quy tắc mapping mới có người duyệt, thời điểm và phiên bản.
- [ ] Sau khi cập nhật danh mục, đã tính lại/Refresh và kiểm tra lại tổng, số dòng và nhóm.
- [ ] Dashboard ghi rõ phạm vi dữ liệu, thời điểm cập nhật và ngoại lệ còn tồn tại.

**Ghi nhớ:** REGEX giúp chuẩn hóa chuỗi theo một hợp đồng khóa; XLOOKUP hoặc INDEX + MATCH tìm bản ghi theo khóa đã chuẩn hóa. Nhưng **một chuỗi đúng mẫu chưa chắc có trong danh mục, một kết quả tra được chưa chắc duy nhất, và một mã không tìm thấy không có nghĩa giá trị kinh doanh bằng 0**. Chỉ khi giữ dữ liệu gốc, kiểm tra định dạng, uniqueness, ngoại lệ và tổng đối soát, bảng tính mới cung cấp số liệu đáng tin cho quyết định kinh doanh.
