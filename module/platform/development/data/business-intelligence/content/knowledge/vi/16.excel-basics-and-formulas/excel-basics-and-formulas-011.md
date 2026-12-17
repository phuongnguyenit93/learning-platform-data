# Chuẩn hóa văn bản, dấu cách và ký tự điều khiển trước khi tra cứu

## 1. Vì sao hai chuỗi trông giống nhau vẫn tra cứu không khớp?

Trong báo cáo bán hàng, mã hàng `SP-0012` từ bảng giao dịch có thể không khớp với mã hàng cùng tên trong danh mục sản phẩm. Nguyên nhân không nhất thiết là thiếu sản phẩm: một mã chứa khoảng trắng đầu dòng, mã khác có **khoảng trắng không ngắt** (non-breaking space), ký tự xuống dòng khi sao chép từ PDF, hoặc một **ký tự vô hình** do xuất từ hệ thống khác. Trên màn hình, các chuỗi thường trông gần như giống nhau; trong dữ liệu, chúng có thể là những chuỗi ký tự khác nhau.

Với module **BUSINESS_INTELLIGENCE**, lỗi này làm hỏng chuỗi công việc **chuẩn hóa chỉ số → kết nối dữ liệu → lập mô hình → báo cáo trong Excel, Power BI, Tableau hoặc Looker**. Khi mã tra cứu không khớp, doanh thu có thể rơi vào nhóm “Không xác định”, bảng tra cứu báo `#N/A`, tổng số sau kết nối giảm, hoặc hai mã khác nhau bị gộp nhầm thành một.

**Mục tiêu bài học** là chuẩn hóa văn bản bằng công thức Excel trước khi dùng `XLOOKUP`, `VLOOKUP` hay `INDEX`/`MATCH`, đồng thời phân biệt thao tác **làm sạch có thể tự động** với thay đổi **ý nghĩa của khóa** cần được nghiệp vụ phê duyệt.

Sau bài này, người học có thể:

1. Nhận diện khoảng trắng ASCII, tab, xuống dòng, khoảng trắng Unicode và ký tự có độ rộng bằng 0.
2. Dùng `LEN`, `UNICODE`, `TRIM`, `CLEAN`, `SUBSTITUTE`, `UPPER` và `LET` để khảo sát, chuẩn hóa chuỗi.
3. Tạo **khóa tra cứu chuẩn** ở **cả bảng giao dịch lẫn bảng danh mục**, rồi tra cứu khớp chính xác.
4. Phát hiện mã không tồn tại và **khóa bị trùng sau chuẩn hóa** thay vì lấy bừa kết quả khớp đầu tiên.
5. Đối soát tỷ lệ tra cứu thành công, giữ nguyên dữ liệu nguồn và đưa quy tắc vào quy trình cập nhật báo cáo.

## 2. Hiểu các ký tự có thể gây lỗi tra cứu

Không phải mọi “khoảng trắng” đều có cùng mã ký tự hoặc được Excel xử lý giống nhau.

| Ký tự | Mã số thường dùng | Nguồn phát sinh | Cách xử lý thường gặp với **mã SKU** |
|---|---:|---|---|
| Dấu cách thông thường | U+0020, mã 32 | Gõ tay, CSV | Bỏ đầu/cuối; **không mặc nhiên xóa giữa mã**. |
| Tab | U+0009, mã 9 | TSV, dữ liệu dán từ bảng | Thay bằng dấu cách trước khi thu gọn. |
| Xuống dòng LF | U+000A, mã 10 | Ô nhiều dòng, dữ liệu từ web | Thay bằng dấu cách khi là dấu phân cách; không ghép hai từ. |
| Xuống dòng CR | U+000D, mã 13 | Tệp, hệ thống cũ | Thay bằng dấu cách trước khi làm sạch. |
| Khoảng trắng không ngắt (NBSP) | U+00A0, 160 | HTML, PDF, trang web | Ánh xạ về dấu cách thường theo hợp đồng dữ liệu. |
| Khoảng trắng hẹp không ngắt (NNBSP) | U+202F, 8239 | Nội dung Unicode, định dạng số | Ánh xạ về dấu cách thường nếu đúng ngữ nghĩa cột. |
| Zero-width space | U+200B, 8203 | Sao chép từ web, xử lý văn bản | Với khóa SKU theo danh mục: thường loại bỏ **sau kiểm tra**. |
| BOM/zero-width no-break space | U+FEFF, 65279 | Đầu tệp UTF-8, copy/paste | Bỏ nếu lọt vào giá trị mã và không có ý nghĩa nghiệp vụ. |

`U+` là cách biểu diễn **mã điểm Unicode**, không phải biểu diễn của ký tự khi nhìn trên màn hình. Ví dụ:

- `"SP-0013"` và `"SP-0013"&UNICHAR(160)` có bề ngoài gần giống nhưng chuỗi sau dài thêm một ký tự NBSP.
- `"SP-00"&UNICHAR(8203)&"21"` nhìn giống `SP-0021` nhưng có ký tự U+200B chen giữa.
- `"BẮC"&CHAR(10)&"BỘ"` nên trở thành **“BẮC BỘ”** nếu xuống dòng đóng vai trò phân cách từ; nếu chỉ áp dụng `CLEAN` ngay, hai từ có thể bị nối thành **“BẮCBỘ”**.

**Lưu ý quan trọng:** dấu cách hoặc ký tự zero-width có thể mang ý nghĩa thực trong **tên riêng, ngôn ngữ khác hoặc văn bản tự do**. Quy tắc xóa ký tự chỉ nên tự động áp dụng cho các **trường khóa mà hợp đồng nguồn xác nhận** không dùng những ký tự đó làm thành phần có nghĩa. Không dùng một công thức “xóa mọi khoảng trắng” cho cả tên khách hàng, mô tả sản phẩm và mã SKU.

## 3. Phân biệt ba nhóm vấn đề trước khi sửa

| Nhóm vấn đề | Ví dụ | Quyết định nên làm |
|---|---|---|
| **Ký tự ngoài ý muốn ở rìa** | `" SP-0012 "`, `"SP-0013" & NBSP` | Chuẩn hóa khoảng trắng đầu/cuối; lưu giá trị gốc. |
| **Ký tự điều khiển không mang nghĩa trong mã** | Mã SKU bị gắn tab hoặc newline ở cuối, U+200B chen giữa | Thay/loại theo quy tắc cho loại mã; kiểm tra kết quả sau chuẩn hóa. |
| **Có thể là thay đổi nội dung thật** | `SP-00 12` khác `SP-0012`; mã thiếu chữ số; mã thuộc danh mục mới | **Không** tự nối chữ hoặc đoán mã; gắn “cần xác minh”. |

Trong Excel, nên giữ ít nhất hai cột:

- **`raw_code`:** chuỗi gốc từ nguồn, không sửa/ghi đè để còn điều tra và tái dựng.
- **`lookup_key`:** giá trị chuẩn hóa để so với danh mục, có phiên bản quy tắc rõ ràng.

Kèm cột **`lookup_status`** phân biệt “khớp chính xác”, “không có mã trong danh mục”, “khóa chuẩn bị trùng” và “thiếu mã”. Từng nhóm cần có cách xử lý khác nhau; **`IFERROR` trả chuỗi rỗng cho mọi lỗi** sẽ che mất cơ hội phát hiện vấn đề dữ liệu.

Đối với mã như `0012`, phải **nhập dữ liệu dưới dạng text ngay từ đầu**. Nếu Excel đã chuyển `0012` thành số `12`, các số 0 ở đầu có thể đã mất, không thể phục hồi đúng trong mọi trường hợp chỉ bằng `TRIM` hay `TEXT`. Nếu hệ thống định nghĩa khóa dài cố định 4 chữ số, `TEXT(12,"0000")` có thể dựng lại `0012`, nhưng phải dựa trên hợp đồng khóa chứ không suy đoán.

## 4. Bộ dữ liệu thực hành: bảy lượt nhập và bốn mã chuẩn

Giả sử một nhóm BI nhận danh sách mã sản phẩm từ phiếu bán hàng rồi muốn tra tên sản phẩm trong bảng danh mục. Dữ liệu sau là **ví dụ học tập**, không phải dữ liệu doanh nghiệp thực tế. Mỗi `Txx` là một **lượt nhập**; lặp cùng SKU ở nhiều lượt là hợp lệ. Quy tắc khóa: ký tự Latin và chữ số không phân biệt hoa/thường; dấu cách đầu/cuối, tab/xuống dòng ngoài ý muốn, NBSP, NNBSP, U+200B và BOM **không có ý nghĩa trong mã**; **dấu cách thông thường bên trong mã vẫn được giữ** để kiểm tra, không tự xóa.

### 4.1. Bảng giao dịch ở A1:E8

Đặt `A1:E1` lần lượt là `input_id`, `raw_code`, `lookup_key`, `lookup_status`, `product_name`. Dữ liệu nhập tại `A2:B8`:

| Hàng | input_id | Nội dung tạo ô `B` | Ký tự đáng chú ý | Khóa mong đợi ở `C` |
|---|---|---|---|---|
| 2 | T01 | Nhập text ` sp-0012 ` (có dấu cách ở hai đầu) | Hai dấu cách U+0020 | **SP-0012** |
| 3 | T02 | `="SP-0013"&UNICHAR(160)` | NBSP ở cuối | **SP-0013** |
| 4 | T03 | `="SP-0020"&CHAR(10)` | Xuống dòng LF cuối mã | **SP-0020** |
| 5 | T04 | `="SP-00"&UNICHAR(8203)&"21"` | Zero-width space ở giữa | **SP-0021** |
| 6 | T05 | Nhập text `SP-00 12` | Một dấu cách **nằm trong mã** | **SP-00 12**; *không tự sửa thành SP-0012* |
| 7 | T06 | `="sp-0012"&CHAR(9)` | Tab cuối mã; chữ thường | **SP-0012** |
| 8 | T07 | Nhập text `SP-0099` | Định dạng bình thường, mã chưa có trong danh mục | **SP-0099** |

Những ô có ký tự vô hình nên được **tạo bằng công thức đúng như bảng** thay vì gõ một ký tự không thể nhìn thấy; như vậy người học có thể lặp lại phép thử. Trong tệp thật, chúng thường đến từ CSV, Power Query hoặc copy/paste và không nhất thiết hiển thị rõ.

### 4.2. Bảng danh mục ở H1:K5

Đặt các tiêu đề: `H1 = master_code_raw`, `I1 = product_name`, `J1 = master_key`, `K1 = key_count`.

| Hàng | Nội dung tạo `H` | `I`: tên sản phẩm | `J`: khóa chuẩn mong đợi |
|---|---|---|---|
| 2 | Nhập text `sp-0012` | Bộ quét mã | SP-0012 |
| 3 | `="SP-0013"&UNICHAR(160)` | Giá đỡ | SP-0013 |
| 4 | Nhập text `SP-0020` | Tem nhãn | SP-0020 |
| 5 | `="sp-0021"&UNICHAR(65279)` | Dây cáp | SP-0021 |

Danh mục có **bốn mã riêng biệt sau chuẩn hóa**. Đây là giả định quan trọng: **mỗi `master_key` phải ứng với đúng một sản phẩm**. Nếu quy tắc chuẩn hóa khiến hai mã gốc khác nhau rơi vào cùng một khóa chuẩn, phải kiểm tra xung đột trước khi tra cứu.

## 5. Phát hiện ký tự ẩn bằng công thức Excel

Đừng xóa dấu cách theo cảm giác. Trước khi đặt quy tắc, hãy **khảo sát độ dài và mã ký tự** ở vị trí đáng nghi.

| Công thức kiểm tra | Với ô ví dụ | Kết quả mong đợi |
|---|---|---|
| `=LEN(B2)` | ` sp-0012 ` | **9** ký tự, trong khi mã chuẩn dài 7. |
| `=LEN(B3)` | SP-0013 + NBSP | **8** ký tự. |
| `=UNICODE(RIGHT(B3,1))` | Ký tự cuối T02 | **160** (U+00A0). |
| `=UNICODE(RIGHT(B4,1))` | Ký tự cuối T03 | **10** (LF). |
| `=UNICODE(MID(B5,6,1))` | Ký tự vô hình giữa T04 | **8203** (U+200B). |
| `=UNICODE(MID(B6,6,1))` | Dấu cách giữa T05 | **32** (U+0020). |

`LEN` giúp thấy số ký tự nhiều hơn dự kiến nhưng **không tự giải thích vì sao**. `UNICODE` lấy mã Unicode của ký tự đầu trong đoạn text đang kiểm tra; `LEFT`, `RIGHT`, `MID` cho phép chọn vị trí đó. `CODE` có thể hữu ích với ký tự thuộc bảng mã thông thường nhưng phụ thuộc bộ mã ký tự của môi trường; khi điều tra Unicode, ưu tiên `UNICODE`.

Trong Excel có mảng động (Microsoft 365 và các phiên bản hỗ trợ), có thể liệt kê mã Unicode của từng ký tự trong ô không rỗng:

~~~excel
=IF(B3="","",
   TEXTJOIN(" | ",TRUE,
      UNICODE(MID(B3,SEQUENCE(LEN(B3)),1))
   )
)
~~~

Với T02, kết quả kết thúc bằng **160**, giúp xác nhận ký tự NBSP bị ẩn. Công thức mảng động này không dành cho Excel cũ không có `SEQUENCE`; có thể thay bằng các cột phụ với `MID`/`UNICODE` theo từng vị trí.

**Độ dài và mã Unicode là dữ liệu chẩn đoán, không phải tiêu chí để tự đổi mã.** Cần so với cấu trúc mã hợp lệ của nguồn và danh mục trước khi quyết định sửa hoặc chặn.

## 6. TRIM, CLEAN và SUBSTITUTE: làm được gì, không làm được gì?

### 6.1. TRIM: xử lý dấu cách thông thường

`TRIM(text)` loại dấu cách U+0020 ở hai đầu và thu gọn các cụm **dấu cách thông thường** bên trong thành một dấu cách:

~~~excel
=TRIM("  Khu vực   Bắc  ")
~~~

Kết quả: **`Khu vực Bắc`**. Nhưng `TRIM` **không xử lý đầy đủ NBSP U+00A0, NNBSP U+202F hoặc zero-width space U+200B**. Vì vậy, chỉ dùng `=TRIM(B3)` với T02 chưa bảo đảm cho ra `SP-0013`.

Một dấu cách **còn lại trong mã SKU** như `SP-00 12` vẫn là dấu cách sau `TRIM`; đây là hành vi **có ích** trong ví dụ, vì nó ngăn tự động nhập nhằng với `SP-0012`. Với văn bản tự do, gom nhiều dấu cách nội bộ có thể hợp lý; với mã khóa có định dạng cố định, hãy xác minh cấu trúc trước khi loại bất kỳ dấu cách nào trong lõi.

### 6.2. CLEAN: bỏ nhiều ký tự điều khiển, nhưng chưa đủ cho Unicode

`CLEAN(text)` được thiết kế để loại các ký tự điều khiển không in trong dải mã ASCII **0–31**, bao gồm tab 9, LF 10 và CR 13. Nó **không xử lý mọi ký tự Unicode vô hình** và không nên được xem là trình làm sạch văn bản hoàn chỉnh.

Ví dụ:

~~~excel
=CLEAN("BẮC"&CHAR(10)&"BỘ")
~~~

Kết quả có thể thành **`BẮCBỘ`**, làm mất ranh giới từ. Nếu xuống dòng thực chất là dấu phân cách hai từ, thay xuống dòng bằng **dấu cách** rồi mới dùng `TRIM`/`CLEAN` sẽ phù hợp hơn.

### 6.3. SUBSTITUTE: thay đúng ký tự đã xác định

`SUBSTITUTE(text,old_text,new_text)` thay một chuỗi con cụ thể. Có thể thay NBSP bằng dấu cách thường:

~~~excel
=TRIM(SUBSTITUTE(B3,UNICHAR(160)," "))
~~~

Với T02, kết quả là **`SP-0013`**. `SUBSTITUTE` **không tự tìm mọi loại khoảng trắng**; cần nêu rõ từng mã ký tự. Trên các hệ thống có ký tự đặc thù khác, bổ sung quy tắc theo bằng chứng, không thêm một danh sách xóa tùy tiện.

**Thứ tự xử lý có ý nghĩa:** thay CR/LF/tab bằng dấu cách **trước** khi `CLEAN` loại những ký tự điều khiển còn sót; chuyển NBSP/NNBSP thành dấu cách thông thường **trước** khi `TRIM` thu gọn; xử lý zero-width/BOM theo hợp đồng trường; sau cùng mới quyết định thay đổi chữ hoa/thường.

## 7. Công thức LET chuẩn hóa khóa SKU

Giả sử dùng Excel có `LET` (Microsoft 365/Excel 2021 trở lên theo mức hỗ trợ phiên bản). Nhập công thức sau vào **`C2`** rồi sao chép xuống **`C8`**. Công thức **không sửa dữ liệu tại cột B**:

~~~excel
=LET(
  raw_text, B2,
  after_nbsp, SUBSTITUTE(raw_text, UNICHAR(160), " "),
  after_nnbsp, SUBSTITUTE(after_nbsp, UNICHAR(8239), " "),
  after_tab, SUBSTITUTE(after_nnbsp, CHAR(9), " "),
  after_lf, SUBSTITUTE(after_tab, CHAR(10), " "),
  after_cr, SUBSTITUTE(after_lf, CHAR(13), " "),
  after_zwsp, SUBSTITUTE(after_cr, UNICHAR(8203), ""),
  after_bom, SUBSTITUTE(after_zwsp, UNICHAR(65279), ""),
  UPPER(TRIM(CLEAN(after_bom)))
)
~~~

**Từng bước có chủ đích:**

1. `raw_text` giữ giá trị gốc.
2. `after_nbsp` và `after_nnbsp` đổi hai loại khoảng trắng không ngắt thành **dấu cách thường** để `TRIM` xử lý được.
3. `after_tab`, `after_lf`, `after_cr` đổi các ký tự điều khiển phân cách thành **dấu cách**, tránh dính hai từ/mảnh mã liền nhau.
4. `after_zwsp`, `after_bom` bỏ U+200B và U+FEFF **theo hợp đồng khóa SKU của bài học**.
5. `CLEAN` loại các ký tự điều khiển dải 0–31 còn sót; `TRIM` bỏ khoảng trắng đầu/cuối và thu gọn cụm dấu cách thường.
6. `UPPER` thống nhất chữ hoa vì mã SKU được quy định **không phân biệt hoa/thường**. Với khóa phân biệt chữ hoa, bỏ bước này.

**Dùng lại cùng công thức cho bảng danh mục:** nhập vào **`J2`**, thay duy nhất tham chiếu `B2` ở dòng `raw_text` thành `H2`, rồi sao chép đến `J5`. Không chỉ làm sạch cột giao dịch: một mã danh mục còn NBSP/BOM vẫn có thể khiến tra cứu sai.

Ví dụ `B5` chứa U+200B bên trong sẽ thành `SP-0021`. Nhưng `B6` là `SP-00 12`: công thức **giữ dấu cách nội bộ**, do vậy **không** biến nó thành `SP-0012`. Đây là ranh giới có ý thức giữa **làm sạch biểu diễn** và **sửa nội dung có thể khác mã**.

**Phân cách tham số Excel:** ví dụ dùng dấu phẩy `,` theo cú pháp trong môi trường tương thích. Một số thiết lập vùng của Excel dùng dấu chấm phẩy `;` làm ký tự phân cách đối số; khi nhập công thức cần đổi đúng ký tự theo cấu hình. Không thay dấu phẩy trong **chuỗi văn bản hoặc dữ liệu tiền tệ** một cách máy móc.

### Nếu chỉ có Excel cũ không hỗ trợ LET

Có thể dùng **cột phụ theo từng bước** (NBSP → tab/newline → zero-width → TRIM/CLEAN → UPPER). Cách này dài hơn nhưng dễ kiểm thử từng biến đổi. Nếu không có `XLOOKUP`, sử dụng `INDEX`/`MATCH` như mục 8, sau khi đã xác nhận khóa duy nhất. Không nhất thiết phải viết một công thức lồng dài khó bảo trì.

## 8. Tra cứu bằng khóa đã chuẩn hóa ở cả hai phía

Sau khi có `C2:C8` và `J2:J5`, kiểm tra **khóa danh mục** có duy nhất hay không. Ở **`K2`**, dùng:

~~~excel
=COUNTIF($J$2:$J$5,J2)
~~~

Sao chép xuống K5; trong dữ liệu mẫu, mọi giá trị đều là **1**. Nếu thêm một dòng danh mục có mã gốc `"sp-0013 "`, cả mã mới và mã `SP-0013` cũ đều chuẩn hóa thành `SP-0013`; khi đó số lần xuất hiện là **2**, phải điều tra. `XLOOKUP` trả **lần khớp đầu tiên** theo thứ tự tra cứu thông thường, nên không được coi đây là ánh xạ một–một an toàn khi có trùng.

Ở **`D2`**, gắn trạng thái:

~~~excel
=IF(C2="","THIẾU MÃ",
   IF(COUNTIF($J$2:$J$5,C2)=0,"KHÔNG CÓ TRONG DANH MỤC",
      IF(COUNTIF($J$2:$J$5,C2)>1,"TRÙNG KHÓA CHUẨN",
         "SẴN SÀNG TRA CỨU"
      )
   )
)
~~~

Ở **`E2`**, chỉ tra khi trạng thái an toàn:

~~~excel
=IF(
  D2="SẴN SÀNG TRA CỨU",
  XLOOKUP(C2,$J$2:$J$5,$I$2:$I$5,"KHÔNG TÌM THẤY",0),
  "CẦN KIỂM TRA"
)
~~~

`XLOOKUP` với `match_mode = 0` dùng **khớp chính xác**. Tránh dùng tra cứu gần đúng (ví dụ `VLOOKUP` mặc định của đối số thứ tư khi bỏ qua) với các khóa sản phẩm. Nếu dùng Excel cũ và khóa danh mục đã được xác nhận duy nhất, có thể thay phép tra cứu bằng:

~~~excel
=IF(
  D2="SẴN SÀNG TRA CỨU",
  IFERROR(INDEX($I$2:$I$5,MATCH(C2,$J$2:$J$5,0)),"KHÔNG TÌM THẤY"),
  "CẦN KIỂM TRA"
)
~~~

Trong bộ ví dụ, kết quả mong đợi:

| Lượt | Khóa sau chuẩn hóa | Trạng thái | Tên sản phẩm |
|---|---|---|---|
| T01 | SP-0012 | SẴN SÀNG TRA CỨU | Bộ quét mã |
| T02 | SP-0013 | SẴN SÀNG TRA CỨU | Giá đỡ |
| T03 | SP-0020 | SẴN SÀNG TRA CỨU | Tem nhãn |
| T04 | SP-0021 | SẴN SÀNG TRA CỨU | Dây cáp |
| T05 | SP-00 12 | KHÔNG CÓ TRONG DANH MỤC | CẦN KIỂM TRA |
| T06 | SP-0012 | SẴN SÀNG TRA CỨU | Bộ quét mã |
| T07 | SP-0099 | KHÔNG CÓ TRONG DANH MỤC | CẦN KIỂM TRA |

**Phân biệt hai loại lặp:** T01 và T06 có cùng `lookup_key` ở bảng giao dịch vì **hai lượt nhập của cùng SKU**, điều này có thể hoàn toàn bình thường. Trùng ở **bảng danh mục khóa → tên sản phẩm** mới là vi phạm của quan hệ một khóa một kết quả trong ví dụ.

**Giới hạn của COUNTIF:** điều kiện tra cứu của `COUNTIF` có thể coi `*` và `?` là ký tự đại diện (wildcards). Bài này giả định mã SKU chỉ gồm chữ Latin, chữ số và dấu gạch nối, nên không có wildcard. Nếu khóa thật có `*`, `?` hoặc `~`, cần escape theo quy tắc `COUNTIF` hoặc dùng phép so chuỗi phù hợp để đếm chính xác; đừng coi `COUNTIF(range,key)` luôn là phép so literal với mọi loại mã.

## 9. Đối soát tỷ lệ tra cứu và dữ liệu bị ảnh hưởng

Đừng dừng ở nhận xét “`XLOOKUP` không còn lỗi”. Cần đo **bao nhiêu lượt nhập đã ghép được**, **bao nhiêu cần xem xét**, và **có mất doanh thu/dòng dữ liệu nào khi JOIN hay không**.

Trong bảng ví dụ, có **7 lượt nhập**, **5 lượt tra thành công** (T01, T02, T03, T04, T06) và **2 lượt không có khóa trong danh mục** (T05, T07):

| Chỉ số | Phép tính | Kết quả |
|---|---|---|
| Số lượt nhập | `COUNTA(A2:A8)` | **7** |
| Số lượt khớp | `COUNTIF(D2:D8,"SẴN SÀNG TRA CỨU")` | **5** |
| Tỷ lệ khớp | Số lượt khớp / 7 | **71,43%** |
| Số lượt chưa tra được | 7 − 5 | **2** |
| Tỷ lệ chưa tra được | 2 / 7 | **28,57%** |
| Số mã sản phẩm chuẩn khác nhau được khớp | SP-0012, SP-0013, SP-0020, SP-0021 | **4** |

Ví dụ công thức tỷ lệ, với input_id đầy đủ ở `A2:A8`:

~~~excel
=IFERROR(
  COUNTIF(D2:D8,"SẴN SÀNG TRA CỨU")/COUNTA(A2:A8),
  ""
)
~~~

Định dạng ô kết quả thành **Percentage với hai chữ số thập phân**. Việc trả chuỗi rỗng ở đây chỉ phục vụ trường hợp **không có lượt nhập để tính tỷ lệ**; trong báo cáo vận hành nên hiện chú thích “Không có lượt nhập” thay vì ngụy trang thành 0%. Ở nguồn thật, mẫu số phải tính theo đúng tập bản ghi đủ điều kiện; số lượt nhập không đồng nghĩa số mã SKU duy nhất.

**Nếu đang nối doanh thu:** không được loại toàn bộ đơn chưa tra được chỉ vì tên sản phẩm thiếu, rồi công bố tổng doanh thu đã làm sạch như thể bao phủ toàn bộ nguồn. Nên giữ dòng giao dịch, gắn trạng thái/nhóm “Chưa xác định” theo chính sách và đối soát **tổng số dòng, tổng tiền trước–sau**, đồng thời báo phần doanh thu đang treo chờ ánh xạ.

### Những kiểm tra cần bổ sung trước khi dùng trong BI

- **Độ đầy đủ mã nguồn:** bao nhiêu ô rỗng hoặc chỉ chứa ký tự bị loại, bao nhiêu khóa ngoài danh mục?
- **Độ duy nhất bảng danh mục:** `COUNTIF` trên `master_key`; khóa nào bị gộp do chuẩn hóa?
- **Tính ổn định theo kỳ:** tỷ lệ khớp tuần này so với tuần trước; xuất hiện mã mới có thể là sản phẩm mới thật chứ không phải lỗi đánh máy.
- **Độ tin cậy của kiểu dữ liệu:** mã có số 0 đầu, tiền bị đọc thành text, ký tự tiếng Việt bị biến mã khi nhập từ CSV.
- **Tính đúng của quan hệ:** danh mục có phiên bản hiệu lực, tên sản phẩm đổi, sản phẩm ngừng bán; nối phải chọn đúng một bản ghi hoặc đúng quy tắc as-of.
- **Truy vết quy tắc:** lưu công thức/phiên bản làm sạch, nguồn, thời điểm xử lý và danh sách khóa bất thường để có thể giải thích báo cáo.

## 10. Những lỗi chuẩn hóa gây sai số hơn cả lỗi #N/A

| Cách xử lý sai | Ví dụ | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|---|
| **Xóa mọi dấu cách** bằng `SUBSTITUTE(text," ","")` | `SP-00 12` thành `SP-0012` | Hai mã có thể không cùng ý nghĩa; hợp nhất giả. | Trim đầu/cuối, giữ khoảng trắng lõi đáng ngờ và báo lỗi. |
| Dùng `CLEAN` trước khi thay ký tự phân cách | `"BẮC"&CHAR(10)&"BỘ"` thành `BẮCBỘ` | Hai từ bị dính. | Thay LF/CR/tab bằng dấu cách rồi mới làm sạch. |
| Chỉ làm sạch một bảng | Bên giao dịch đúng, bên danh mục còn NBSP | Vẫn không khớp. | Cùng một hàm chuẩn hóa cho cả hai phía. |
| Dùng `XLOOKUP` mà không kiểm tra trùng khóa | Hai hàng danh mục cùng mã chuẩn | Lấy kết quả đầu tiên tùy thứ tự bảng. | Chặn khóa trùng, xử lý danh mục trước. |
| Ép định danh thành số | `0012` → `12` | Mất thông tin không thể luôn suy ngược. | Nhập cột mã dưới dạng text. |
| Xóa dấu tiếng Việt để tra tên | “Hòa” và “Hoa” bị xem như nhau | Có thể gộp sai người/địa danh. | Dùng mã định danh; chỉ bỏ dấu nếu nghiệp vụ phê duyệt. |
| Dùng `LOWER/UPPER` cho khóa phân biệt hoa/thường | `ab12` và `AB12` | Nhầm khóa độc lập thành một. | Giữ nguyên kiểu chữ khi hệ nguồn phân biệt. |
| Thấy mã khớp nhưng không đối soát số dòng | JOIN một-nhiều | Nhân doanh thu hoặc trùng đơn. | Kiểm tra grain, unique key và tổng trước/sau. |
| Che mọi lỗi bằng `IFERROR(...,"")` | Khóa không tồn tại và lỗi công thức đều trống | Không thể điều tra nguyên nhân. | Gắn trạng thái phân loại; chỉ xử lý lỗi có chủ đích. |

**Unicode còn có vấn đề dạng chuẩn hóa tổ hợp:** hai chuỗi nhìn giống nhau có thể dùng **ký tự dựng sẵn** và **chữ cái + dấu kết hợp** khác nhau. Công thức `TRIM/CLEAN/SUBSTITUTE` cơ bản **không bảo đảm chuẩn hóa Unicode NFC/NFD**. Với dữ liệu tên người hoặc nhãn nhiều ngôn ngữ, cân nhắc một bước ETL có chức năng chuẩn hóa Unicode được kiểm chứng và tránh tự đồng nhất những chuỗi khác nghĩa.

Không tự thay **khoảng trắng có nghĩa trong tên sản phẩm** thành chuỗi dính liền. Một quy tắc hợp lệ cho khóa SKU vẫn có thể không phù hợp cho tên khách hàng, địa chỉ hoặc mô tả giao dịch.

## 11. Kiểm tra nguồn CSV, web và dữ liệu sao chép

Lỗi ký tự thường bắt đầu **trước công thức tra cứu**, trong cách nhận dữ liệu:

1. **CSV/TSV:** xác nhận encoding UTF-8, dấu phân cách, trường có nháy kép và newline trong một ô; không mở theo chế độ tự suy đoán nếu mã có số 0 đầu.
2. **Sao chép web/PDF:** chú ý NBSP, NNBSP, U+200B, BOM và dòng bị ngắt; dùng `LEN/UNICODE` để xác nhận thay vì xóa bừa.
3. **Nhập dữ liệu:** khai báo cột mã là **Text** trong bước nhập/Power Query, hạn chế tự nhận định dạng ngày/number.
4. **Hệ thống nguồn:** yêu cầu data contract: charset, kiểu, định dạng mã, có phân biệt hoa/thường không, quy tắc null và danh sách mã hợp lệ.
5. **Sao chép công thức:** kiểm tra Excel đang dùng dấu `,` hay `;` cho đối số; kiểm tra cột tính có được điền đủ các hàng mới khi bảng mở rộng không.

Với dữ liệu không tin cậy khi **xuất tệp**, chuỗi bắt đầu bằng các ký tự như `=`, `+`, `-` hoặc `@` có thể được một số ứng dụng bảng tính coi là công thức. Đây là vấn đề khác với tra cứu khóa. Nếu xuất XLSX, ghi trường text không tin cậy thành **ô text thực sự**, không biến nó thành công thức; nếu xuất CSV để mở trong bảng tính, dùng chính sách giảm thiểu **formula injection** phù hợp với ứng dụng đích. Không chỉnh sửa nội dung khóa gốc một cách âm thầm để “chống lỗi”.

## 12. Khi nhiều dữ liệu: dùng Excel Table hoặc Power Query

Với một vài chục hàng, công thức ô dễ học và kiểm tra. Với hàng chục nghìn hoặc nhiều đợt cập nhật, nên đặt bảng giao dịch và danh mục vào **Excel Table** để công thức tự mở rộng theo dòng mới, hoặc dùng **Power Query** để chuẩn hóa có thể lặp lại khi Refresh. Trong cả hai trường hợp, vẫn cần giữ cột raw và bảng kiểm tra khóa không khớp.

### 12.1. Với Excel Table

Giả sử đặt tên bảng giao dịch là `tblInput`, danh mục là `tblMaster`, cột chuẩn hóa là `lookup_key` và `master_key`. Ý tưởng:

~~~excel
=XLOOKUP(
  [@lookup_key],
  tblMaster[master_key],
  tblMaster[product_name],
  "KHÔNG TÌM THẤY",
  0
)
~~~

Đây là **công thức tra cứu**, cần kết hợp kiểm tra **khóa duy nhất** như mục 8 trước khi dùng làm nguồn báo cáo. Structured references giúp tránh vùng tra cứu cố định `$J$2:$J$5` bị bỏ sót khi danh mục thêm dòng. Nếu quy tắc chuẩn hóa thay đổi, kiểm tra lại toàn bộ khóa và kết quả tra cứu thay vì chỉ sửa vài ô.

### 12.2. Mẫu logic Power Query (ngôn ngữ M)

Trong Power Query, có thể xây một bước thêm cột `lookup_key` theo quy tắc tương tự. Ví dụ sau giả định nguồn là **Excel Table `tblInput`** có cột `raw_code` vốn đã được nhập là text:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblInput"]}[Content],
    AddLookupKey = Table.AddColumn(
        Source,
        "lookup_key",
        each
            let
                raw_text = [raw_code],
                nbsp = if raw_text = null then null
                       else Text.Replace(raw_text, Character.FromNumber(160), " "),
                nnbsp = if nbsp = null then null
                        else Text.Replace(nbsp, Character.FromNumber(8239), " "),
                tabs = if nnbsp = null then null
                       else Text.Replace(nnbsp, Character.FromNumber(9), " "),
                lines_lf = if tabs = null then null
                           else Text.Replace(tabs, Character.FromNumber(10), " "),
                lines_cr = if lines_lf = null then null
                           else Text.Replace(lines_lf, Character.FromNumber(13), " "),
                zwsp = if lines_cr = null then null
                       else Text.Replace(lines_cr, Character.FromNumber(8203), ""),
                bom = if zwsp = null then null
                      else Text.Replace(zwsp, Character.FromNumber(65279), ""),
                cleaned = if bom = null then null
                          else Text.Trim(Text.Clean(bom)),
                tokens = if cleaned = null then null
                         else List.Select(Text.Split(cleaned, " "), each _ <> ""),
                normalized = if tokens = null then null
                             else Text.Upper(Text.Combine(tokens, " "))
            in
                normalized,
        type nullable text
    )
in
    AddLookupKey
~~~

Trong mẫu M, `Text.Split` + `List.Select` + `Text.Combine` thu gọn **các cụm dấu cách thông thường bên trong chuỗi** thành một dấu cách, vì `Text.Trim` chủ yếu xử lý đầu/cuối. Khi triển khai thực tế, vẫn phải kiểm thử cách **`Text.Clean`** và **`Text.Trim`** của môi trường Power Query xử lý tập ký tự nguồn; hai hàm **không mặc nhiên giống hệt** mọi chi tiết của Excel `CLEAN/TRIM`. Nên xác nhận cùng **các ca thử** của mục 13, quản lý quy tắc trong một bước/hàm tái sử dụng và chỉ Merge với danh mục sau khi kiểm tra khóa chuẩn không trùng.

**Với Power BI/Tableau/Looker:** tốt nhất đưa khóa sạch và trạng thái ánh xạ vào tầng dữ liệu/ETL hoặc semantic model được kiểm soát. Nếu Excel làm sạch theo một công thức còn Power BI tự dùng một công thức khác, số lượng “Không xác định” có thể không khớp giữa các báo cáo. Quy ước chuẩn hóa phải được kiểm thử và công bố như một phần của hợp đồng dữ liệu.

## 13. Bộ kiểm thử có kết quả mong đợi

Trước khi áp dụng lên nhiều bảng, dùng một bộ test nhỏ và lưu cùng phiên bản công thức:

| Test | Dữ liệu đầu vào | Kết quả kỳ vọng | Ý nghĩa |
|---|---|---|---|
| T01 | ` sp-0012 ` | SP-0012 | Bỏ dấu cách thường ở rìa, chuẩn hóa hoa. |
| T02 | `"SP-0013"&UNICHAR(160)` | SP-0013 | Thay NBSP rồi Trim. |
| T03 | `"SP-0020"&CHAR(10)` | SP-0020 | Xử lý newline cuối chuỗi. |
| T04 | `"SP-00"&UNICHAR(8203)&"21"` | SP-0021 | Bỏ zero-width đã được quy ước. |
| T05 | `SP-00 12` | SP-00 12, **không khớp danh mục** | Không xóa khoảng trắng trong lõi mã. |
| T06 | `"sp-0012"&CHAR(9)` | SP-0012 | Xử lý tab cuối chuỗi. |
| T07 | `SP-0099` | SP-0099, **chưa có danh mục** | Tra cứu thất bại không phải luôn do ký tự bẩn. |
| T08 | `"BẮC"&CHAR(10)&"BỘ"` | BẮC BỘ | Bảo toàn ranh giới từ trong text có nghĩa. |
| T09 | Một mã danh mục thứ hai cũng chuẩn hóa thành SP-0013 | **TRÙNG KHÓA CHUẨN** | Không tra cứu tùy tiện bản đầu tiên. |
| T10 | Mã rỗng/chỉ chứa ký tự bị loại | Khóa chuẩn rỗng; trạng thái **THIẾU MÃ** | Không ánh xạ thành mã giả. |

Ngoài giá trị từng ô, hãy kiểm tra:

- **Đủ dòng:** số input_id trước và sau khi tra cứu không đổi; không mất giao dịch vì không có tên sản phẩm.
- **Danh mục duy nhất:** mọi `master_key` khác rỗng có tối đa một bản ghi hợp lệ cho một kỳ/phiên bản.
- **Không hợp nhất giả:** mã có khoảng trắng nội bộ đáng ngờ không bị tự động sửa thành mã khác.
- **Kết quả cuối:** T01–T07 khớp **5/7**, không khớp **2/7**; sau khi thay công thức hoặc nạp danh mục mới, tỷ lệ thay đổi phải giải thích được.
- **Giá trị/đơn vị tiền:** nếu thêm số tiền giao dịch, tổng tiền của nguồn và kết quả sau nối phải đối soát được; bản ghi chưa ánh xạ phải được báo riêng.
- **Phiên bản:** khi thay quy tắc bỏ ký tự Unicode hoặc thêm danh mục, lưu thời điểm và phiên bản để giải thích vì sao báo cáo trước/sau khác nhau.

## 14. Bài tập áp dụng

Sử dụng đúng hai bảng mẫu ở mục 4, cùng quy tắc chuẩn hóa mã SKU đã nêu. Không tự chỉnh `raw_code` hoặc thêm mã mà đề bài chưa yêu cầu.

**Yêu cầu:**

1. Với T02 và T04, viết công thức xác định mã Unicode của ký tự ẩn; nêu kết quả.
2. Dùng `TRIM` đơn thuần với T02 có đảm bảo loại NBSP không? Viết cách xử lý đúng và giải thích thứ tự thao tác.
3. Chuẩn hóa bảy khóa giao dịch và bốn khóa danh mục; nêu những lượt tra cứu thành công, không thành công và tỷ lệ khớp.
4. T05 chứa một dấu cách giữa mã. Có nên dùng `SUBSTITUTE(B6," ","")` để “sửa” T05 thành SP-0012 không? Vì sao?
5. Giả sử thêm dòng thứ năm trong danh mục: mã gốc `sp-0013 `, tên sản phẩm `Giá đỡ (bản cũ)`. Sau chuẩn hóa, vấn đề gì phát sinh? Nếu chạy `XLOOKUP` không có kiểm tra trùng khóa, có thể xảy ra điều gì?
6. Sau khi **xác nhận với nguồn** rằng T07 thực sự là sản phẩm mới SP-0099, doanh nghiệp thêm **một dòng duy nhất** SP-0099 vào danh mục. Tỷ lệ tra cứu khớp mới là bao nhiêu? T05 lúc đó ra sao?
7. Nếu file giao dịch từ hệ thống có mã `0012` được Excel tự ép thành số 12, điều gì đã mất? Nêu cách phòng ngừa trong lần nhập sau.
8. Khi làm dashboard theo sản phẩm, có nên loại hai lượt chưa tra được và dùng tổng số lượt còn lại để báo “toàn bộ hoạt động” không? Đề xuất một chỉ số chất lượng cần công bố.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | `=UNICODE(RIGHT(B3,1))` → **160**; `=UNICODE(MID(B5,6,1))` → **8203**. |
| 2 | **Không.** `TRIM` chủ yếu xử lý dấu cách thông thường U+0020. Dùng `=TRIM(SUBSTITUTE(B3,UNICHAR(160)," "))` để đổi NBSP thành dấu cách thường rồi Trim. |
| 3 | T01, T02, T03, T04, T06 khớp; T05, T07 chưa khớp. **5/7 = 71,43%**; danh mục ban đầu có bốn khóa chuẩn khác nhau. |
| 4 | **Không tự sửa.** Dấu cách nội bộ có thể là dấu hiệu mã gõ sai hoặc một mã khác; thay hết dấu cách có thể tạo ánh xạ giả sang SP-0012. Giữ trạng thái “chưa có trong danh mục”, hỏi nguồn. |
| 5 | Hai dòng danh mục cùng `master_key = SP-0013`; cần kiểm tra/gộp theo hợp đồng nguồn và phiên bản. `XLOOKUP` thông thường có thể trả về **dòng đầu tiên**, giấu xung đột tên sản phẩm. |
| 6 | T07 bắt đầu khớp; **6/7 ≈ 85,71%**, còn **T05** không khớp do dấu cách nội bộ chưa được xác minh. |
| 7 | Số 0 ở đầu khóa có thể đã mất. Lần sau chỉ định cột mã là **Text** khi nhập, không dùng kiểu Number tự nhận diện. |
| 8 | **Không.** Giữ giao dịch chưa ánh xạ và báo tỷ lệ khớp **71,43%** trên bảy lượt, cùng số/tổng tiền chưa gắn được sản phẩm nếu có dữ liệu tiền. Không tự bỏ phần thiếu làm sai mẫu số doanh nghiệp. |

## 15. Ghi nhớ

Tra cứu tốt bắt đầu **trước hàm XLOOKUP**: khảo sát chuỗi nguồn, phân biệt ký tự điều khiển và khoảng trắng Unicode, dùng `SUBSTITUTE` đúng mã, `TRIM` và `CLEAN` theo thứ tự, rồi chuẩn hóa hoa/thường **nếu hợp đồng khóa cho phép**. Tạo khóa sạch ở **cả hai bảng**, kiểm tra **tính duy nhất** của danh mục, tra cứu khớp chính xác và giữ trạng thái các dòng chưa ánh xạ để đối soát. Khi quy tắc được lưu, kiểm thử và dùng chung giữa Excel, Power BI, Tableau hoặc Looker, hệ thống báo cáo sẽ ít mất dữ liệu, ít gộp nhầm và đáng tin cậy hơn cho quyết định kinh doanh.
