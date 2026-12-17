# Phân nhóm đơn hàng bằng IF, IFS và điều kiện AND hoặc OR

## 1. Vì sao cần phân nhóm đơn hàng trong báo cáo BI?

Dữ liệu bán hàng thường có hàng nghìn hoặc hàng triệu đơn, nhưng người quản lý cần những nhóm dễ hành động hơn, chẳng hạn **đơn giá trị cao**, **đơn cần ưu tiên chăm sóc**, **đơn giao trễ cần xử lý** hoặc **đơn không đủ điều kiện tính doanh thu**. Các nhóm giúp lọc dữ liệu, lập bảng tổng hợp, xây cảnh báo và so sánh hiệu quả vận hành.

Trong **Excel**, các hàm **IF**, **IFS**, **AND** và **OR** cho phép viết quy tắc phân loại một cách tường minh. Tuy nhiên, một công thức chạy không lỗi **chưa chắc đúng nghiệp vụ**. Nếu kiểm tra giá trị đơn trước khi kiểm tra trạng thái, một đơn đã hủy trị giá 3 triệu VND có thể bị gắn nhãn “đơn ưu tiên”, làm sai bảng điều khiển.

Bài thuộc chương **Excel và công thức cơ bản** của module **BUSINESS_INTELLIGENCE**. Kiến thức giúp chuẩn hóa chỉ số, làm sạch dữ liệu, tạo bảng tổng hợp và hỗ trợ quyết định bằng **Excel**, sau đó có thể chuyển quy tắc đã kiểm chứng sang **Power BI, Tableau, Looker hoặc kho dữ liệu** để dùng chung.

### Kết quả học tập

Sau bài học, người học có thể:

1. Đọc và viết công thức **IF** với điều kiện đúng/sai, phân biệt tham chiếu tương đối và tuyệt đối.
2. Phân nhóm nhiều mức bằng **IF lồng nhau** hoặc **IFS**, đặt các ngưỡng theo đúng thứ tự và có nhánh mặc định.
3. Kết hợp **AND** và **OR** để diễn đạt điều kiện đồng thời hoặc thay thế; đặt ngoặc khi lồng các điều kiện.
4. Phân biệt **trạng thái đơn không hợp lệ**, **giá trị thực bằng 0** và **dữ liệu thiếu hoặc sai kiểu**.
5. Áp dụng công thức cho cả vùng dữ liệu hoặc **Excel Table** với structured references.
6. Đối soát nhóm bằng **COUNTIF, COUNTIFS, SUMIF/SUMIFS**, kiểm thử trường hợp biên và giải thích kết quả cho báo cáo BI.

## 2. Hiểu vai trò của bốn hàm

| Hàm | Cú pháp thường gặp | Ý nghĩa | Ví dụ mục đích |
|---|---|---|---|
| **IF** | \`IF(logical_test; value_if_true; value_if_false)\` | Chọn kết quả theo một điều kiện đúng/sai. | Đơn đạt từ 2 triệu VND gắn nhãn “Cao”, còn lại “Khác”. |
| **IFS** | \`IFS(test1; result1; test2; result2; ...)\` | Trả kết quả của **điều kiện TRUE đầu tiên**. | Chọn “Cao”, “Trung bình” hoặc “Thấp”. |
| **AND** | \`AND(test1; test2; ...)\` | TRUE khi **tất cả** điều kiện đều đúng. | Đơn đã thanh toán **và** giao trễ. |
| **OR** | \`OR(test1; test2; ...)\` | TRUE khi có **ít nhất một** điều kiện đúng. | Đơn từ 2 triệu **hoặc** khách VIP. |

**Lưu ý về dấu phân cách:** các công thức trong bài dùng dấu chấm phẩy **\`;\`** giữa các đối số, thường gặp trong cấu hình Excel sử dụng dấu phẩy làm ký hiệu thập phân. Nếu Excel của bạn dùng **dấu phẩy \`,\`** làm dấu phân cách đối số, thay các dấu \`;\` trong công thức thành \`,\`. Chẳng hạn:

~~~excel
=IF(B2>=2000000;"Cao";"Khác")
~~~

có dạng tương ứng ở cấu hình khác:

~~~excel
=IF(B2>=2000000,"Cao","Khác")
~~~

Tên hàm hiển thị có thể phụ thuộc phiên bản và ngôn ngữ Excel; ví dụ trong bài dùng **tên hàm tiếng Anh**. Chuỗi văn bản đặt trong dấu nháy kép \`"..." \`; giá trị số như \`2000000\` không đặt trong dấu nháy. Ký tự **\`=\`** ở đầu cho Excel biết đây là công thức.

## 3. Bộ dữ liệu mẫu: 12 đơn và ba quyết định phân nhóm

Giả sử bạn có bảng Excel trên trang tính **DonHang** từ hàng 1 đến hàng 13. Hàng 1 là tiêu đề, hàng 2–13 là dữ liệu. Mỗi dòng đại diện **một đơn hàng ở trạng thái hiện hành**, \`MaDon\` là khóa duy nhất; tiền là **VND**, không trộn nghìn VND hoặc ngoại tệ.

| Hàng | A: MaDon | B: GiaTriVND | C: SoLuong | D: TrangThai | E: Kenh | F: VIP | G: SoNgayTre |
|---:|---|---:|---:|---|---|---|---:|
| 2 | D01 | 2.500.000 | 4 | PAID | Online | Có | 0 |
| 3 | D02 | 1.500.000 | 2 | PAID | Cửa hàng | Không | 3 |
| 4 | D03 | 800.000 | 1 | PAID | Online | Không | 3 |
| 5 | D04 | 400.000 | 1 | PAID | Đại lý | Có | 2 |
| 6 | D05 | 3.000.000 | 5 | CANCELLED | Online | Có | — |
| 7 | D06 | 2.000.000 | 3 | PAID | Cửa hàng | Không | 4 |
| 8 | D07 | 799.999 | 1 | PAID | Online | Không | 1 |
| 9 | D08 | 1.200.000 | 2 | PENDING | Online | Có | — |
| 10 | D09 | 5.000.000 | 6 | PAID | Đại lý | Không | 0 |
| 11 | D10 | 850.000 | 2 | REFUNDED | Cửa hàng | Không | — |
| 12 | D11 | 600.000 | 1 | PAID | Online | Không | 0 |
| 13 | D12 | 2.200.000 | 3 | PAID | Online | Không | 5 |

**Quy ước dữ liệu:**

- \`PAID\` là đơn **thanh toán hợp lệ** được đưa vào phép phân nhóm doanh thu của bài.
- \`PENDING\`, \`CANCELLED\`, \`REFUNDED\` lần lượt là chờ thanh toán, đã hủy và hoàn toàn bộ; **không tính vào giá trị của các đơn PAID**.
- \`GiaTriVND\` là giá trị thuần đã được quy tắc nghiệp vụ xác nhận. Không tự động coi đó là doanh thu kế toán.
- \`VIP = Có/Không\` là nhãn nghiệp vụ đã được chuẩn hóa từ nguồn, không phải trường Excel Boolean.
- \`SoNgayTre\` là số ngày trễ được xác nhận cho đơn \`PAID\`: **0** nghĩa là đúng hạn hoặc không trễ; số dương là trễ. Dấu **—** trong bảng minh họa nghĩa là **ô G thực tế để trống**, không gõ ký tự gạch ngang vào Excel.
- Trong dữ liệu mẫu, tất cả cột tiền và số ngày trễ của các đơn \`PAID\` đều là **số hợp lệ**; phần xử lý dữ liệu lỗi được trình bày riêng.
- Một đơn được đặt vào **đúng một nhóm giá trị**, **đúng một nhóm ưu tiên** và **đúng một mức cảnh báo**. Ba hệ phân loại là **ba mục đích khác nhau**, không cộng chồng như cùng một chiều.

### 3.1. Ba yêu cầu nghiệp vụ

1. **Nhóm giá trị:** đơn \`PAID\` từ **2.000.000 VND trở lên** → \`Cao\`; từ **800.000 đến dưới 2.000.000** → \`Trung bình\`; dưới **800.000** → \`Thấp\`. Trạng thái khác \`PAID\` → \`Không tính\`.
2. **Nhóm ưu tiên:** đơn \`PAID\` có **giá trị ≥ 2.000.000 VND HOẶC VIP = Có** → \`Ưu tiên\`; các đơn \`PAID\` còn lại → \`Thông thường\`; các đơn khác → \`Không tính\`.
3. **Cảnh báo giao trễ:** với đơn \`PAID\`, nếu trễ **hơn 2 ngày** và (**giá trị ≥ 2.000.000 VND HOẶC kênh = Cửa hàng**) → \`Xử lý gấp\`; nếu trễ hơn 2 ngày nhưng không thuộc nhóm gấp → \`Theo dõi\`; còn lại → \`Bình thường\`. Với đơn chưa \`PAID\`, cảnh báo này là \`Không áp dụng\`.

**Tại sao phải ghi quy tắc trước khi viết công thức?** Vì “từ 2 triệu” khác “trên 2 triệu”; “trễ hơn 2 ngày” khác “trễ từ 2 ngày”; “hoặc VIP” không được phép bỏ qua điều kiện đã thanh toán. Viết quy tắc bằng lời là bước xác nhận với chủ chỉ số, không chỉ là mô tả kỹ thuật.

## 4. IF cơ bản: một điều kiện, hai kết quả

Cú pháp:

~~~excel
=IF(điều_kiện; kết_quả_nếu_đúng; kết_quả_nếu_sai)
~~~

Công thức đơn giản ở **H2**:

~~~excel
=IF(B2>=2000000;"Cao";"Chưa cao")
~~~

Với D01, \`B2=2500000\` nên kết quả là **Cao**. Nếu kéo xuống hàng D02, \`B3=1500000\`, kết quả là **Chưa cao**.

Tuy nhiên, công thức này **chưa phù hợp để đưa vào báo cáo** vì D05 bị hủy nhưng có giá trị 3.000.000 VND cũng sẽ được gắn \`Cao\`. Đây là ví dụ cho thấy **công thức đúng cú pháp chưa chắc đáp ứng đúng tập đối tượng**.

### 4.1. Thêm điều kiện loại đơn không hợp lệ

~~~excel
=IF(D2="PAID";IF(B2>=2000000;"Cao";"Chưa cao");"Không tính")
~~~

Cách đọc từ ngoài vào trong:

1. Kiểm tra \`D2="PAID"\`.
2. Nếu **không**, trả về \`Không tính\` mà không phân loại theo tiền.
3. Nếu **có**, kiểm tra \`B2>=2000000\` để chọn \`Cao\` hoặc \`Chưa cao\`.

Đây là **IF lồng nhau**. Bạn có thể xuống dòng khi soạn công thức cho dễ đọc; điều quan trọng là đủ dấu ngoặc mở/đóng và thứ tự điều kiện đúng.

### 4.2. Ý nghĩa các toán tử thường dùng

| Toán tử | Ví dụ | Kết quả có nghĩa |
|---|---|---|
| \`=\` | \`D2="PAID"\` | Đã thanh toán. |
| \`<>\` | \`D2<>"PAID"\` | Khác PAID. |
| \`>=\` | \`B2>=2000000\` | Từ 2 triệu **trở lên**. |
| \`>\` | \`G2>2\` | Trễ **hơn** 2 ngày. |
| \`<=\` | \`G2<=2\` | Không quá 2 ngày. |
| \`<\` | \`B2<800000\` | Dưới 800.000. |

**Lỗi ngưỡng phổ biến:** dùng \`>\` thay vì \`>=\` làm D06 đúng **2.000.000 VND** rơi sai nhóm; dùng \`>=2\` cho điều kiện “trễ hơn 2 ngày” làm D04 trễ đúng **2 ngày** bị đưa vào cảnh báo quá sớm.

## 5. Phân ba mức bằng IF lồng nhau

Ở cột **I** đặt tên \`NhomGiaTri\`, nhập tại **I2**:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IF(B2>=2000000;"Cao";
      IF(B2>=800000;"Trung bình";"Thấp")
   )
)
~~~

### 5.1. Vì sao phải kiểm tra ngưỡng cao trước?

Excel đánh giá nhánh \`IF\` lần lượt:

1. **Không phải PAID?** → \`Không tính\`.
2. **PAID và ≥ 2.000.000?** → \`Cao\`.
3. **Nếu chưa đạt 2.000.000 nhưng ≥ 800.000?** → \`Trung bình\`.
4. **Còn lại** → \`Thấp\`.

Khi đi vào bước 3, ta đã biết giá trị **nhỏ hơn 2.000.000**, nên không cần viết lại điều kiện \`B2<2000000\`. Nhưng nếu **đảo ngược thứ tự**:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IF(B2>=800000;"Trung bình";
      IF(B2>=2000000;"Cao";"Thấp")
   )
)
~~~

thì mọi đơn \`PAID\` ≥ 2.000.000 đã thỏa \`>=800000\` và bị trả về **Trung bình**; nhánh \`Cao\` không bao giờ chạy. Đây là lỗi ưu tiên điều kiện.

### 5.2. Các điểm biên phải kiểm tra

| Giá trị đơn PAID | Nhóm kỳ vọng | Giải thích |
|---:|---|---|
| 799.999 VND | **Thấp** | Nhỏ hơn 800.000. |
| 800.000 VND | **Trung bình** | Bằng ngưỡng dưới. |
| 1.999.999 VND | **Trung bình** | Chưa đạt 2.000.000. |
| 2.000.000 VND | **Cao** | Bằng ngưỡng cao. |
| 2.000.001 VND | **Cao** | Trên ngưỡng. |
| 3.000.000 VND nhưng CANCELLED | **Không tính** | Trạng thái loại trừ được kiểm tra trước. |

Bảng này nên được dùng như một bộ **test case**, không chỉ kiểm tra một vài đơn có số đẹp.

## 6. IFS: cách diễn đạt nhiều nhánh dễ đọc hơn

Hàm **IFS** nhận các cặp **điều kiện – kết quả** và trả kết quả của **điều kiện TRUE đầu tiên**. Trên phiên bản Excel có hỗ trợ IFS, công thức cho cột I có thể viết:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IFS(
      B2>=2000000;"Cao";
      B2>=800000;"Trung bình";
      TRUE;"Thấp"
   )
)
~~~

**Cùng kết quả với IF lồng nhau** ở mục 5 trên bộ dữ liệu hợp lệ.

### 6.1. Vì sao có \`TRUE;"Thấp"\`?

Nếu không có nhánh mặc định:

~~~excel
=IFS(B2>=2000000;"Cao";B2>=800000;"Trung bình")
~~~

thì với giá trị **400.000**, cả hai điều kiện đều FALSE; Excel có thể trả **\`#N/A\`** vì không điều kiện nào khớp. Cặp \`TRUE;"Thấp"\` đóng vai trò **mặc định cuối cùng**.

**Đặt TRUE ở cuối.** Nếu đặt \`TRUE;"Thấp"\` đầu tiên, mọi dòng sẽ trả \`Thấp\`, các điều kiện sau không được chọn.

### 6.2. IF hay IFS?

| Trường hợp | Cách nên cân nhắc |
|---|---|
| Một điều kiện nhị phân | **IF** ngắn và dễ đọc. |
| Hai hoặc ba mức phân nhóm theo ngưỡng | **IFS** thường trực quan nếu phiên bản Excel hỗ trợ. |
| Nhiều ngưỡng lồng ghép phức tạp | Tách thành bảng quy tắc/tra cứu hoặc nhiều cột trung gian, tránh công thức khó bảo trì. |
| Cần tương thích với Excel cũ không hỗ trợ IFS | Dùng **IF lồng nhau** và kiểm thử công thức trên môi trường người nhận. |
| Nhóm có điều kiện ưu tiên nghiệp vụ khác nhau | Chốt thứ tự rồi viết **IFS với điều kiện ưu tiên cao hơn trước**. |

IFS không làm mất nhu cầu **định nghĩa nhóm đúng**; nó chỉ giúp viết những nhánh đã được thiết kế.

## 7. AND và OR: “và” khác “hoặc”

### 7.1. Bảng chân trị

| Điều kiện A | Điều kiện B | \`AND(A;B)\` | \`OR(A;B)\` |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |

- **AND:** tất cả các tiêu chí bắt buộc cùng đúng.
- **OR:** ít nhất một trong các tiêu chí đủ để chấp nhận.
- Với nhiều điều kiện, \`AND\` đòi hỏi **tất cả**, còn \`OR\` đòi hỏi **ít nhất một**.

### 7.2. Ví dụ riêng lẻ

~~~excel
=AND(D2="PAID";B2>=2000000)
~~~

D01 trả **TRUE** vì vừa là PAID vừa đạt từ 2 triệu.

~~~excel
=OR(E2="Online";E2="Đại lý")
~~~

D01 trả **TRUE** vì kênh Online. D02 \`Cửa hàng\` trả **FALSE** trong ví dụ này.

~~~excel
=AND(D2="PAID";OR(B2>=2000000;F2="Có"))
~~~

Đây là **một điều kiện đồng thời** với **một điều kiện lựa chọn**:

> “Đơn phải PAID **và** (giá trị từ 2 triệu **hoặc** khách VIP).”

Dấu ngoặc cho thấy điều kiện \`PAID\` là **bắt buộc cho cả hai nhánh** ưu tiên. Nếu viết:

~~~excel
=OR(AND(D2="PAID";B2>=2000000);F2="Có")
~~~

thì **mọi đơn VIP**, kể cả CANCELLED/PENDING, sẽ thỏa điều kiện. D05 và D08 trong bảng mẫu minh họa lỗi này. Hai công thức không tương đương.

### 7.3. Dùng bảng logic trước khi gõ công thức

| Đơn PAID? | Giá trị ≥ 2 triệu? | VIP = Có? | Kết quả ưu tiên |
|---|---|---|---|
| Có | Có | Không | Ưu tiên |
| Có | Không | Có | Ưu tiên |
| Có | Không | Không | Thông thường |
| Không | Có | Có | Không tính |
| Không | Không | Có | Không tính |

Bảng logic giúp chuyển yêu cầu nghiệp vụ thành công thức không bỏ sót điều kiện loại trừ.

## 8. Kết hợp IF, AND và OR để phân nhóm đơn ưu tiên

Tại **J2**, tạo cột \`NhomUuTien\`:

~~~excel
=IF(
   AND(D2="PAID";OR(B2>=2000000;F2="Có"));
   "Ưu tiên";
   IF(D2="PAID";"Thông thường";"Không tính")
)
~~~

**Cách đọc:**

1. Nếu **PAID và (giá trị cao hoặc VIP)** → \`Ưu tiên\`.
2. Nếu không thuộc nhóm ưu tiên nhưng vẫn **PAID** → \`Thông thường\`.
3. Nếu không **PAID** → \`Không tính\`.

Có thể diễn đạt tương đương bằng cách đặt cổng trạng thái bên ngoài:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IF(OR(B2>=2000000;F2="Có");"Ưu tiên";"Thông thường")
)
~~~

Hai công thức tương đương **khi các giá trị trong dữ liệu sạch và trạng thái được chuẩn hóa**. Dạng thứ hai thường dễ đọc hơn; dạng thứ nhất làm rõ cách lồng **AND và OR**.

### 8.1. Kiểm tra trên một số đơn mẫu

| Mã đơn | Trạng thái | Giá trị | VIP | Nhóm ưu tiên | Vì sao? |
|---|---|---:|---|---|---|
| D01 | PAID | 2.500.000 | Có | **Ưu tiên** | Giá trị cao và VIP. |
| D04 | PAID | 400.000 | Có | **Ưu tiên** | Giá trị thấp nhưng VIP. |
| D06 | PAID | 2.000.000 | Không | **Ưu tiên** | Vừa đạt ngưỡng 2 triệu. |
| D09 | PAID | 5.000.000 | Không | **Ưu tiên** | Giá trị cao. |
| D12 | PAID | 2.200.000 | Không | **Ưu tiên** | Giá trị cao. |
| D02 | PAID | 1.500.000 | Không | **Thông thường** | Không đạt điều kiện nào của OR. |
| D05 | CANCELLED | 3.000.000 | Có | **Không tính** | Không đủ điều kiện PAID. |
| D08 | PENDING | 1.200.000 | Có | **Không tính** | Chưa thanh toán. |

**Đúng kỳ vọng:** 5 đơn ưu tiên, 4 đơn thông thường và 3 đơn không tính. Đừng tạo biểu đồ “phần trăm đơn ưu tiên” với mẫu số **tất cả 12 đơn** nếu KPI yêu cầu **phần trăm trên các đơn PAID**: mẫu số đúng là **9**, do đó tỷ lệ = **5/9 ≈ 55,56%**.

## 9. IFS với AND/OR: mức cảnh báo giao trễ

Nhóm cảnh báo phức tạp hơn vì phải chốt **thứ tự ưu tiên**:

1. Đơn không \`PAID\`: \`Không áp dụng\`.
2. Đơn PAID nhưng **thiếu \`SoNgayTre\`**: \`Thiếu dữ liệu\`, không được xem là không trễ.
3. Đơn PAID có \`SoNgayTre>2\` **và** (giá trị ≥ 2 triệu **hoặc** kênh \`Cửa hàng\`): \`Xử lý gấp\`.
4. Đơn PAID \`SoNgayTre>2\` còn lại: \`Theo dõi\`.
5. Các đơn PAID khác: \`Bình thường\`.

Tại **K2**, tạo cột \`CanhBao\`:

~~~excel
=IF(D2<>"PAID";"Không áp dụng";
   IF(G2="";"Thiếu dữ liệu";
      IFS(
         AND(G2>2;OR(B2>=2000000;E2="Cửa hàng"));"Xử lý gấp";
         G2>2;"Theo dõi";
         TRUE;"Bình thường"
      )
   )
)
~~~

### 9.1. Vì sao nhánh gấp đứng trước?

Nếu kiểm tra \`G2>2;"Theo dõi"\` **trước** nhánh \`AND(G2>2;OR(...))\`, mọi đơn cần xử lý gấp cũng trễ hơn 2 ngày và sẽ bị dừng ở nhánh **Theo dõi**; mức \`Xử lý gấp\` không bao giờ đạt.

Ví dụ cụ thể:

| Đơn | Giá trị | Kênh | Ngày trễ | Cảnh báo đúng |
|---|---:|---|---:|---|
| D02 | 1.500.000 | Cửa hàng | 3 | **Xử lý gấp** vì kênh Cửa hàng. |
| D03 | 800.000 | Online | 3 | **Theo dõi** vì trễ nhưng không cao giá trị/không kênh Cửa hàng. |
| D04 | 400.000 | Đại lý | 2 | **Bình thường** vì chưa quá 2 ngày. |
| D06 | 2.000.000 | Cửa hàng | 4 | **Xử lý gấp** vì đạt cả hai tiêu chí trong OR. |
| D12 | 2.200.000 | Online | 5 | **Xử lý gấp** vì giá trị cao. |
| D05 | 3.000.000 | Online | Trống | **Không áp dụng** vì đã hủy. |

Kết quả toàn bộ dữ liệu: **3 đơn Xử lý gấp**, **1 đơn Theo dõi**, **5 đơn Bình thường** và **3 đơn Không áp dụng**. Như vậy **3 + 1 + 5 = 9 đơn PAID**, khớp số đơn đủ điều kiện.

### 9.2. Phân biệt cảnh báo nghiệp vụ và lỗi dữ liệu

Đơn đã thanh toán mà \`SoNgayTre\` chưa được gửi không phải \`Bình thường\`. Nó phải được gắn **Thiếu dữ liệu** và chuyển tới nhóm vận hành nguồn, không tự đưa vào nhóm giao đúng hạn. Tương tự, nếu giá trị tiền bị thiếu hoặc sai kiểu, không nên quyết định \`Xử lý gấp\` chỉ dựa trên phép so có thể cho kết quả sai.

**Cột cảnh báo** là trạng thái để người dùng quyết định xử lý; công thức này không tự gửi thông báo hoặc tạo ticket. Nếu cần tự động hóa, hệ thống phải có quy trình, quyền, tần suất và cơ chế tránh gửi lặp.

## 10. Đọc kết quả tổng hợp của 12 đơn

Sau khi điền công thức xuống **I2:I13**, **J2:J13**, **K2:K13**, kết quả kỳ vọng:

| MaDon | I: NhomGiaTri | J: NhomUuTien | K: CanhBao |
|---|---|---|---|
| D01 | Cao | Ưu tiên | Bình thường |
| D02 | Trung bình | Thông thường | Xử lý gấp |
| D03 | Trung bình | Thông thường | Theo dõi |
| D04 | Thấp | Ưu tiên | Bình thường |
| D05 | Không tính | Không tính | Không áp dụng |
| D06 | Cao | Ưu tiên | Xử lý gấp |
| D07 | Thấp | Thông thường | Bình thường |
| D08 | Không tính | Không tính | Không áp dụng |
| D09 | Cao | Ưu tiên | Bình thường |
| D10 | Không tính | Không tính | Không áp dụng |
| D11 | Thấp | Thông thường | Bình thường |
| D12 | Cao | Ưu tiên | Xử lý gấp |

Đây là **ba chiều phân loại độc lập**:

- \`NhomGiaTri\`: mức giá trị đơn.
- \`NhomUuTien\`: điều kiện phục vụ chăm sóc.
- \`CanhBao\`: mức độ cần xử lý trễ hạn.

Một đơn có thể đồng thời **Cao + Ưu tiên + Bình thường** (D01), hoặc **Trung bình + Thông thường + Xử lý gấp** (D02). **Không cộng số lượng qua ba cột** vì cùng một đơn xuất hiện trong mỗi hệ phân loại một lần.

### 10.1. Đối soát số lượng

| Chỉ số kiểm soát | Giá trị mong đợi |
|---|---:|
| Tổng dòng đơn nguồn | **12** |
| Đơn PAID | **9** |
| Đơn không PAID | **3** |
| Nhóm Cao / Trung bình / Thấp | **4 / 2 / 3** |
| Ưu tiên / Thông thường | **5 / 4** |
| Xử lý gấp / Theo dõi / Bình thường | **3 / 1 / 5** |

Phải kiểm tra **9 = 4 + 2 + 3 = 5 + 4 = 3 + 1 + 5**, đồng thời ba dòng \`Không tính\` là những trạng thái không PAID. Nếu số lượng không khớp, xem ngay dữ liệu thiếu, ngưỡng chồng nhau hoặc nhánh mặc định.

## 11. Phân biệt số 0, ô trống, số lưu dạng text và trạng thái lạ

Trong thực tế, nguồn Excel/CSV có thể không sạch như ví dụ. Các công thức phân nhóm cần cơ chế phát hiện lỗi trước khi báo cáo.

### 11.1. Sai loại dữ liệu tiền

| Giá trị ô B | Rủi ro | Hành động đúng |
|---|---|---|
| Số **0** thật | Có thể là đơn hợp lệ được giảm giá toàn bộ, tùy định nghĩa nghiệp vụ. | Cho phép hoặc cảnh báo theo quy tắc; không tự xem là thiếu. |
| Ô **trống** | Không biết giá trị đơn. | Gắn \`Thiếu giá trị\`; không phân nhóm \`Thấp\`. |
| Chuỗi \`"2000000"\` | Trông như số nhưng có thể là text. | Chuyển kiểu có kiểm soát, không dựa vào so sánh ngầm. |
| Chuỗi \`"2.000.000 đ"\` | Có ký hiệu tiền và dấu phân cách. | Parse theo locale/đơn vị nguồn; kiểm tra sau chuyển. |
| Số âm | Có thể là hoàn/điều chỉnh hoặc dữ liệu sai, không phải đơn PAID thông thường. | Xác định ngữ nghĩa và trạng thái trước khi xếp nhóm. |
| \`#VALUE!\`, \`#N/A\` | Có lỗi công thức/tham chiếu nguồn. | Khoanh lỗi, không dùng \`IFERROR(...;"Thấp")\` để che vấn đề. |

### 11.2. Tạo cột kiểm tra chất lượng trước khi phân nhóm

Giả sử thêm cột **H: KiemTraGiaTri**. Công thức H2:

~~~excel
=IF(D2<>"PAID";"Không áp dụng";
   IF(B2="";"Thiếu giá trị";
      IF(NOT(ISNUMBER(B2));"Sai kiểu";
         IF(B2<0;"Giá trị âm";"Hợp lệ")
      )
   )
)
~~~

**Ý nghĩa:** với đơn PAID, chỉ đánh dấu \`Hợp lệ\` khi ô tiền có giá trị (bao gồm **0**), đúng kiểu số và không âm. Công thức này **không thay thế kiểm tra trạng thái nguồn**; cần chuẩn hóa danh sách \`PAID, PENDING, CANCELLED, REFUNDED\` và xử lý trạng thái lạ trước khi áp dụng.

Khi có cột H, công thức I có thể thêm cổng chất lượng:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IF(H2<>"Hợp lệ";"Cần kiểm tra";
      IFS(B2>=2000000;"Cao";
          B2>=800000;"Trung bình";
          TRUE;"Thấp")
   )
)
~~~

Tương tự, **nhóm ưu tiên và cảnh báo** không được đánh giá dựa trên tiền **chưa hợp lệ** nếu ngưỡng tiền là một điều kiện quan trọng. Có thể đặt thêm \`Cần kiểm tra\` cho J/K trước khi xét ngưỡng. Mục tiêu là **bảo toàn ngoại lệ**, không đẩy nó vào nhóm giá trị thấp hoặc trạng thái bình thường.

### 11.3. Làm sạch văn bản có kiểm soát

Ví dụ giá trị \`"PAID "\` có khoảng trắng cuối và \`"Có "\` có khoảng trắng cuối có thể không khớp chuỗi mong đợi. Có thể chuẩn hóa bằng \`TRIM\` ở bước chuẩn bị dữ liệu:

~~~excel
=TRIM(D2)
~~~

Hàm \`TRIM\` xử lý khoảng trắng thông thường; một số ký tự đặc biệt như **non-breaking space** trong dữ liệu sao chép từ web có thể cần cách làm sạch khác, ví dụ kết hợp \`SUBSTITUTE\` và kiểm tra mã ký tự. Không sửa tùy tiện ký tự dấu tiếng Việt hoặc trộn tên kênh không cùng quy ước.

**So sánh text thông thường của Excel không phân biệt hoa/thường** trong nhiều phép so sánh phổ biến, nhưng không nên dựa vào điều này thay cho **danh mục trạng thái chuẩn hóa** và kiểm tra dữ liệu đầu vào.

### 11.4. Dùng Data Validation để giảm lỗi nhập

Có thể chọn cột \`TrangThai\` → **Data → Data Validation → List** với các giá trị được phép. Làm tương tự cho \`VIP\` và \`Kenh\`. Điều này hỗ trợ người nhập dữ liệu, **không chứng minh dữ liệu nạp từ API/CSV tự động đã sạch**. Luồng nạp cần thêm kiểm tra chất lượng ở nguồn hoặc Power Query.

## 12. Kéo công thức và tham chiếu ô đúng cách

### 12.1. Tham chiếu tương đối

Công thức tại I2 dùng \`B2\` và \`D2\`. Khi kéo xuống I3, Excel điều chỉnh thành \`B3\`, \`D3\`, v.v. Đây là **tham chiếu tương đối**.

Ví dụ:

~~~excel
I2: =IF(D2<>"PAID";"Không tính";IF(B2>=2000000;"Cao";IF(B2>=800000;"Trung bình";"Thấp")))
I3: =IF(D3<>"PAID";"Không tính";IF(B3>=2000000;"Cao";IF(B3>=800000;"Trung bình";"Thấp")))
~~~

**Không** thay \`B2\` bằng \`$B$2\` khi kéo cho từng dòng, nếu không tất cả các đơn có thể lấy **giá trị của D01** để phân loại.

### 12.2. Tham chiếu tuyệt đối cho bảng ngưỡng

Nếu doanh nghiệp muốn thay ngưỡng mà không sửa toàn bộ công thức, tạo bảng tham số ngoài vùng dữ liệu, chẳng hạn:

| Ô | Giá trị |
|---|---:|
| N2 | 2.000.000 |
| N3 | 800.000 |

Công thức:

~~~excel
=IF(D2<>"PAID";"Không tính";
   IFS(B2>=$N$2;"Cao";
       B2>=$N$3;"Trung bình";
       TRUE;"Thấp")
)
~~~

- \`B2\` là **tương đối** để thay theo đơn.
- \`$N$2\` và \`$N$3\` là **tuyệt đối** để không đổi vị trí bảng ngưỡng khi sao chép.
- Các ngưỡng phải được **kiểm tra N2 > N3**, có đơn vị VND, ngày hiệu lực và người phê duyệt. Nếu N2 và N3 bị đảo, phân nhóm sẽ sai dù công thức không lỗi.

Phím **F4** khi chỉnh tham chiếu trong Excel thường hỗ trợ chuyển giữa các kiểu \`A1\`, \`$A$1\`, \`A$1\`, \`$A1\`. Trên một số bàn phím cần kết hợp phím chức năng phù hợp.

## 13. Dùng Excel Table để công thức tự mở rộng

Với vùng **A1:K13**, sau khi đã có các cột H–K, có thể chọn bảng và dùng **Insert → Table** hoặc **Ctrl+T**; xác nhận hàng đầu là tiêu đề và đặt tên bảng chẳng hạn **Orders**.

Trong Excel Table, công thức theo dòng có thể dùng **structured references**, giúp ít phụ thuộc vào số hàng cố định:

~~~excel
=IF([@TrangThai]<>"PAID";"Không tính";
   IFS([@GiaTriVND]>=2000000;"Cao";
       [@GiaTriVND]>=800000;"Trung bình";
       TRUE;"Thấp")
)
~~~

Tương ứng công thức ưu tiên:

~~~excel
=IF([@TrangThai]<>"PAID";"Không tính";
   IF(OR([@GiaTriVND]>=2000000;[@VIP]="Có");
      "Ưu tiên";"Thông thường")
)
~~~

Với Table:

- \`[@TrangThai]\` là giá trị **TrangThai của dòng hiện tại**.
- \`Orders[GiaTriVND]\` là **cả cột** của bảng \`Orders\`, dùng trong công thức tổng hợp.
- Khi thêm đơn đúng cấu trúc, Excel Table thường mở rộng vùng và điền công thức cột tính toán; vẫn cần kiểm tra xem nguồn nhập có giữ đúng kiểu và công thức hay không.

**Đừng tạo cả tham chiếu theo dòng lẫn tổng cột ở nơi cần chỉ một giá trị.** Ví dụ \`[@GiaTriVND]\` không đồng nghĩa \`Orders[GiaTriVND]\`. Ngoài ra, nếu tên cột chứa dấu cách hoặc ký tự đặc biệt, cú pháp structured reference có thể cần định dạng phù hợp.

### 13.1. Tách bảng quy tắc khỏi dữ liệu

Khi doanh nghiệp có hàng chục mức và điều kiện theo **kênh, hạng khách, thời điểm hiệu lực**, một công thức IFS rất dài khó kiểm soát. Nên cân nhắc:

1. **Bảng tham số ngưỡng** có phiên bản và người duyệt.
2. **Bảng ánh xạ trạng thái/kênh** dùng cho các trường danh mục.
3. **Các cột logic trung gian** để kiểm thử riêng \`LaDonHopLe\`, \`GiaTriCao\`, \`LaVIP\`, \`QuaHan\`.
4. **Power Query hoặc SQL** để triển khai quy tắc dùng chung nhiều báo cáo, thay vì sao chép công thức mỗi nơi một kiểu.

Excel phù hợp để thiết kế/thử quy tắc, nhưng **không tự động là nguồn sự thật duy nhất** của mọi KPI nếu tổ chức sử dụng nhiều công cụ BI.

## 14. Đối soát nhóm bằng COUNTIF, COUNTIFS và SUMIFS

Phân loại xong phải kiểm tra **độ đầy đủ và tính loại trừ nhau** của các nhóm. Có thể dùng bảng kiểm tra ngoài vùng dữ liệu.

### 14.1. Kiểm tra số lượng đơn

~~~excel
=COUNTA(A2:A13)                         // 12 mã đơn
=COUNTIF(D2:D13;"PAID")                 // 9 đơn PAID
=COUNTIF(I2:I13;"Cao")                  // 4 đơn Cao
=COUNTIF(I2:I13;"Trung bình")           // 2 đơn Trung bình
=COUNTIF(I2:I13;"Thấp")                 // 3 đơn Thấp
=COUNTIF(I2:I13;"Không tính")           // 3 đơn loại khỏi tính giá trị
=COUNTIF(J2:J13;"Ưu tiên")              // 5 đơn ưu tiên
=COUNTIF(J2:J13;"Thông thường")         // 4 đơn thông thường
=COUNTIF(K2:K13;"Xử lý gấp")            // 3 đơn xử lý gấp
=COUNTIF(K2:K13;"Theo dõi")             // 1 đơn theo dõi
=COUNTIF(K2:K13;"Bình thường")          // 5 đơn bình thường
~~~

**Các phần sau ký hiệu \`//\` là chú thích để đọc trong tài liệu, không phải cú pháp Excel.** Khi dán vào Excel, chỉ lấy **phần công thức bên trái** của mỗi dòng.

Có thể dùng **COUNTIFS** để kiểm tra nhóm theo đúng trạng thái:

~~~excel
=COUNTIFS(D2:D13;"PAID";I2:I13;"Cao")
~~~

Kết quả kỳ vọng **4**. Nếu \`COUNTIF(I2:I13;"Cao")\` khác kết quả này, có nguy cơ đơn không PAID bị gắn nhãn Cao.

### 14.2. Đối soát giá trị tiền

~~~excel
=SUMIFS(B2:B13;D2:D13;"PAID")
~~~

Giá trị kỳ vọng là **15.799.999 VND**. Phân rã theo nhóm:

| Nhóm giá trị PAID | Mã đơn | Số đơn | Tổng giá trị (VND) |
|---|---|---:|---:|
| **Cao** | D01, D06, D09, D12 | 4 | **11.700.000** |
| **Trung bình** | D02, D03 | 2 | **2.300.000** |
| **Thấp** | D04, D07, D11 | 3 | **1.799.999** |
| **Tổng** | | **9** | **15.799.999** |

Có thể kiểm tra trực tiếp bằng:

~~~excel
=SUMIFS(B2:B13;D2:D13;"PAID";I2:I13;"Cao")
=SUMIFS(B2:B13;D2:D13;"PAID";I2:I13;"Trung bình")
=SUMIFS(B2:B13;D2:D13;"PAID";I2:I13;"Thấp")
~~~

Ba kết quả phải cộng thành **15.799.999 VND**.

**Không dùng \`SUM(B2:B13)\` làm “doanh thu thanh toán”** vì nó bao gồm đơn CANCELLED, PENDING và REFUNDED trong bộ dữ liệu minh họa. Tập đơn hợp lệ cần được xác định trước khi cộng.

### 14.3. Bảng điều khiển nhóm

Sau kiểm thử, có thể tạo PivotTable:

- **Rows:** \`NhomGiaTri\` hoặc \`NhomUuTien\`.
- **Values:** số đơn duy nhất, tổng \`GiaTriVND\` trên **đơn PAID**.
- **Filters:** \`TrangThai = PAID\`, kỳ báo cáo, kênh, vùng nếu có.
- **Optional:** mức \`CanhBao\` để giao phần việc cần xử lý.

Nếu bảng nguồn ở độ hạt **dòng sản phẩm trong đơn**, \`COUNTROWS\` hoặc đếm dòng có thể **không phải số đơn**; cần đếm khóa \`MaDon\` duy nhất ở đúng phạm vi. Không tự cộng các tỷ lệ từ PivotTable để tính tỷ lệ toàn kỳ; tính lại từ tử số và mẫu số.

## 15. Kiểm thử ở các trường hợp biên và lỗi nguồn

Một quy tắc phân loại dùng để ra quyết định nên có **bảng kiểm thử trước khi đưa vào báo cáo**.

| Ca | Trạng thái | Giá trị | VIP | Kênh | Số ngày trễ | Kết quả kiểm tra |
|---|---|---:|---|---|---:|---|
| T01 | PAID | 2.000.000 | Không | Online | 0 | Nhóm **Cao**, **Ưu tiên**, cảnh báo Bình thường. |
| T02 | PAID | 800.000 | Không | Online | 0 | Nhóm **Trung bình**, Thông thường. |
| T03 | PAID | 799.999 | Không | Online | 0 | Nhóm **Thấp**, Thông thường. |
| T04 | CANCELLED | 3.000.000 | Có | Online | Trống | **Không tính/Không áp dụng**, không lọt nhóm ưu tiên. |
| T05 | PAID | 400.000 | Có | Đại lý | 2 | Nhóm Thấp nhưng **Ưu tiên**; không cảnh báo quá hạn. |
| T06 | PAID | 1.500.000 | Không | Cửa hàng | 3 | **Xử lý gấp**, dù dưới 2 triệu. |
| T07 | PAID | 800.000 | Không | Online | 3 | **Theo dõi**, không xử lý gấp. |
| T08 | PAID | 2.200.000 | Không | Online | 5 | **Xử lý gấp**. |
| T09 | PAID | **Trống** | Không | Online | 0 | **Cần kiểm tra**, không tự phân nhóm Thấp. |
| T10 | PAID | \`"2000000"\` dạng text | Không | Online | 0 | Cần kiểm tra/chuyển kiểu hợp lệ trước khi phân loại. |
| T11 | PAID | 0 | Không | Online | 0 | Xử lý theo quy tắc cho đơn thuần bằng 0; **không đồng nghĩa thiếu**. |
| T12 | UNKNOWN | 5.000.000 | Có | Online | Trống | Báo trạng thái **không thuộc danh mục**, không mặc định là PAID. |
| T13 | PAID | 1.000.000 | Không | Online | **Trống** | Cảnh báo **Thiếu dữ liệu**, không mặc định Bình thường. |

### 15.1. Thứ tự kiểm thử nên đi từ logic tới tổng hợp

1. **Kiểm thử một dòng:** các ca biên và dữ liệu lỗi.
2. **Kiểm thử tất cả các dòng mẫu:** đối chiếu kết quả dự kiến từng \`MaDon\`.
3. **Kiểm thử tổng nhóm:** số lượng PAID và số tiền qua các nhóm phải khớp.
4. **Kiểm thử thay đổi quy tắc:** khi ngưỡng thay đổi, điểm biên có chuyển nhóm đúng không?
5. **Kiểm thử báo cáo:** PivotTable, dashboard, bộ lọc có sử dụng đúng nhóm và đúng nguồn tiền không?
6. **Kiểm thử quyền và phiên bản:** nếu người dùng chỉ được xem một vùng, tổng nhóm chỉ tính trong vùng họ có quyền; phải ghi phiên bản quy tắc và ngày hiệu lực.

Một công thức đúng trên 12 dòng mẫu chưa bảo đảm đúng với hàng trăm nghìn dòng. Cần thêm **validation đầu vào, kiểm tra khóa, kiểm soát thay đổi và đối soát sau refresh**.

## 16. Lỗi Excel thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Excel báo lỗi cú pháp | Dùng dấu phẩy thay chấm phẩy hoặc ngược lại; thiếu dấu ngoặc, thiếu nháy. | Xác định dấu phân cách theo Excel hiện dùng; kiểm tra cặp ngoặc và \`"..." \`. |
| \`#NAME?\` | Tên hàm sai, viết text không có nháy, hoặc phiên bản không hỗ trợ IFS. | Kiểm tra tên hàm/phiên bản; nếu cần dùng IF lồng nhau. |
| \`#N/A\` từ IFS | Không có nhánh điều kiện nào TRUE. | Thêm \`TRUE;"Mặc định"\` ở cuối **nếu nghiệp vụ cho phép**. |
| Mọi đơn PAID thành “Trung bình” | Kiểm tra ngưỡng 800.000 trước 2.000.000. | Đặt điều kiện từ ngưỡng cao xuống ngưỡng thấp. |
| Đơn hủy xuất hiện ở nhóm Ưu tiên | \`OR(VIP;...)\` đứng ngoài điều kiện PAID. | Dùng \`AND(PAID;OR(giá trị cao;VIP))\`. |
| Giá trị đúng 2.000.000 bị nhóm thấp | Dùng \`>\` thay \`>=\`. | Test ranh giới bằng, trên và dưới ngưỡng. |
| Đơn trễ đúng 2 ngày bị xử lý gấp | Dùng \`G>=2\` thay \`G>2\`. | Diễn giải “hơn 2 ngày” thật chính xác. |
| Ô trống bị nhóm “Thấp” | Không kiểm tra giá trị thiếu trước phép so ngưỡng. | Dùng cột kiểm tra chất lượng, trả \`Cần kiểm tra\`. |
| Kéo công thức cho mọi dòng cho kết quả giống nhau | Cố định \`$B$2\` nhầm chỗ. | Dùng tham chiếu tương đối cho dòng và tuyệt đối cho ngưỡng. |
| Chuỗi VIP \`"Có "\` không khớp | Khoảng trắng/ký tự lạ. | Chuẩn hóa đầu vào và dùng Data Validation. |
| Tổng PivotTable khác tổng nguồn hợp lệ | Dùng sai tập trạng thái, số tiền sai đơn vị, join nhân dòng hoặc thiếu nguồn. | Kiểm tra grain, khóa, trạng thái và đối soát SUMIFS. |
| Công thức \`IFERROR(...;"Thấp")\` làm hết lỗi nhưng tăng đơn Thấp | Che lỗi nguồn thay vì xử lý. | Báo \`Cần kiểm tra\` và giữ số dòng lỗi. |
| Đổi ngưỡng làm báo cáo lịch sử khác nhau | Không lưu phiên bản quy tắc/ngày hiệu lực. | Lưu ruleset, ngày áp dụng, phê duyệt và quyết định có tính lại lịch sử hay không. |

## 17. Bài tập độc lập: phân loại tám đơn hàng

**Tình huống mới**, không cộng với bộ 12 đơn ở trên. Một doanh nghiệp có bảng dữ liệu sau. Mỗi dòng là **một đơn duy nhất**, giá trị **VND**, trạng thái \`PAID\` đủ điều kiện, \`CANCELLED\` và \`REFUNDED\` không đủ điều kiện. \`SoNgayTre\` là số đã xác minh cho đơn PAID.

| MaDon | GiaTriVND | TrangThai | Kenh | VIP | SoNgayTre |
|---|---:|---|---|---|---:|
| M01 | 3.200.000 | PAID | Online | Không | 0 |
| M02 | 1.000.000 | PAID | Cửa hàng | Có | 3 |
| M03 | 750.000 | PAID | Online | Không | 4 |
| M04 | 2.000.000 | PAID | Đại lý | Không | 2 |
| M05 | 5.000.000 | CANCELLED | Online | Có | — |
| M06 | 1.200.000 | PAID | Cửa hàng | Không | 1 |
| M07 | 800.000 | PAID | Online | Có | 0 |
| M08 | 2.500.000 | REFUNDED | Đại lý | Không | — |

**Quy tắc dùng trong bài tập:**

- \`Cao\` nếu giá trị ≥ 2.000.000; \`Trung bình\` nếu từ 800.000 đến dưới 2.000.000; \`Thấp\` nếu dưới 800.000; chỉ phân loại giá trị cho PAID.
- \`Ưu tiên\` khi PAID **và** (giá trị ≥ 2.000.000 **hoặc** VIP = Có).
- \`Xử lý gấp\` khi PAID, trễ **hơn 2 ngày** và (giá trị ≥ 2.000.000 **hoặc** kênh = Cửa hàng). Đơn PAID trễ hơn 2 ngày còn lại là \`Theo dõi\`; không trễ hơn 2 ngày là \`Bình thường\`.
- Các đơn không PAID mang nhãn \`Không tính\` hoặc \`Không áp dụng\` tương ứng; dấu **—** thể hiện ô trống, không phải ngày trễ bằng 0.

### Yêu cầu

1. Viết công thức dùng **IF lồng nhau** để phân ba nhóm giá trị và có nhánh không PAID.
2. Viết công thức tương đương bằng **IFS** có nhánh \`TRUE\` cuối.
3. Viết điều kiện kết hợp **AND + OR** cho nhóm ưu tiên; chỉ rõ vì sao \`PAID\` không thể chỉ áp dụng vào một nhánh.
4. Dựng công thức cảnh báo giao trễ bằng **IF + IFS + AND + OR**.
5. Liệt kê nhóm của từng đơn, tính số lượng mỗi nhóm giá trị, nhóm ưu tiên và cảnh báo.
6. Tính tổng giá trị của các đơn PAID và phân rã theo **Cao/Trung bình/Thấp**.
7. Nếu có thêm một đơn \`PAID\` có giá trị trống, bạn có được cho vào \`Thấp\` không? Đề xuất cách kiểm tra.
8. Nêu ít nhất **bốn test case** cho lỗi ranh giới/điều kiện; một test case phải kiểm tra đơn CANCELLED giá trị cao và VIP.

### Hướng dẫn tự đối chiếu

Giả sử bạn nhập bảng bài tập vào \`A1:F9\`, trong đó **A=MaDon, B=GiaTriVND, C=TrangThai, D=Kenh, E=VIP, F=SoNgayTre**. Công thức hàng 2:

**Nhóm giá trị dùng IF:**

~~~excel
=IF(C2<>"PAID";"Không tính";
   IF(B2>=2000000;"Cao";
      IF(B2>=800000;"Trung bình";"Thấp")))
~~~

**Nhóm giá trị dùng IFS:**

~~~excel
=IF(C2<>"PAID";"Không tính";
   IFS(B2>=2000000;"Cao";
       B2>=800000;"Trung bình";
       TRUE;"Thấp"))
~~~

**Nhóm ưu tiên:**

~~~excel
=IF(C2<>"PAID";"Không tính";
   IF(OR(B2>=2000000;E2="Có");"Ưu tiên";"Thông thường"))
~~~

**Mức cảnh báo:**

~~~excel
=IF(C2<>"PAID";"Không áp dụng";
   IF(F2="";"Thiếu dữ liệu";
      IFS(AND(F2>2;OR(B2>=2000000;D2="Cửa hàng"));"Xử lý gấp";
          F2>2;"Theo dõi";
          TRUE;"Bình thường")))
~~~

**Kết quả từng đơn:**

| MaDon | Nhóm giá trị | Ưu tiên | Cảnh báo |
|---|---|---|---|
| M01 | Cao | Ưu tiên | Bình thường |
| M02 | Trung bình | Ưu tiên | Xử lý gấp |
| M03 | Thấp | Thông thường | Theo dõi |
| M04 | Cao | Ưu tiên | Bình thường |
| M05 | Không tính | Không tính | Không áp dụng |
| M06 | Trung bình | Thông thường | Bình thường |
| M07 | Trung bình | Ưu tiên | Bình thường |
| M08 | Không tính | Không tính | Không áp dụng |

**Số lượng:** PAID có **6 đơn**; Cao **2**, Trung bình **3**, Thấp **1**. Nhóm Ưu tiên **4**, Thông thường **2**. Cảnh báo Xử lý gấp **1**, Theo dõi **1**, Bình thường **4**. Hai đơn không PAID không được đưa vào các nhóm này.

**Tổng tiền PAID:**

~~~text
M01 + M02 + M03 + M04 + M06 + M07
= 3.200.000 + 1.000.000 + 750.000
  + 2.000.000 + 1.200.000 + 800.000
= 8.950.000 VND

Nhóm Cao          = 3.200.000 + 2.000.000 = 5.200.000 VND
Nhóm Trung bình   = 1.000.000 + 1.200.000 + 800.000
                  = 3.000.000 VND
Nhóm Thấp         = 750.000 VND

Đối soát          = 5.200.000 + 3.000.000 + 750.000
                  = 8.950.000 VND
~~~

Nếu có thêm đơn PAID nhưng **giá trị trống**, đưa vào **\`Cần kiểm tra\`**, không tự xếp Thấp và không đưa tiền thiếu vào bảng tổng như 0. Test case nên bao gồm: **799.999 vs 800.000**, **1.999.999 vs 2.000.000**, **trễ đúng 2 ngày vs hơn 2 ngày**, **CANCELLED + VIP Có + giá trị lớn**, **PAID + tiền trống**, **PAID + VIP Có + tiền thấp**.

## 18. Từ công thức Excel tới quy tắc BI được quản trị

Một nhóm phân loại ban đầu có thể là công thức thử nghiệm trong workbook, nhưng nếu tổ chức dùng nó để phân công chăm sóc khách hàng, đánh giá nhân viên hoặc gửi báo cáo định kỳ, cần chuẩn hóa như một quy tắc nghiệp vụ.

### 18.1. Phiếu định nghĩa nhóm

| Thuộc tính | Ví dụ |
|---|---|
| Tên quy tắc | \`ORDER_VALUE_TIER\` |
| Độ hạt | Một đơn thanh toán hợp lệ, khóa \`MaDon\` duy nhất. |
| Tập áp dụng | \`TrangThai = PAID\`; loại PENDING/CANCELLED/REFUNDED. |
| Ngưỡng | Cao ≥ 2.000.000; Trung bình ≥ 800.000 và dưới 2.000.000; Thấp dưới 800.000 VND. |
| Kết quả ngoài tập | \`Không tính\`. |
| Dữ liệu thiếu | \`Cần kiểm tra\`; không suy thành \`Thấp\`. |
| Phiên bản/ngày hiệu lực | Quy tắc đã được chủ KPI xác nhận. |
| Chủ sở hữu | Bộ phận kinh doanh/chăm sóc khách hàng cùng nhóm BI. |
| Kiểm thử | Điểm biên, trạng thái loại trừ, tổng số và tổng tiền theo nhóm. |
| Báo cáo phụ thuộc | PivotTable Excel, dashboard Power BI hoặc các bảng điều khiển được phép. |

### 18.2. Có nên tính lại nhóm của kỳ cũ khi ngưỡng đổi?

Giả sử quý sau doanh nghiệp đổi ngưỡng cao từ **2 triệu** lên **3 triệu VND**. Đơn D01 sẽ từ Cao thành Trung bình theo quy tắc mới. Nếu dùng công thức ngưỡng mới trên toàn bộ lịch sử, số đơn Cao tháng trước có thể đổi dù dữ liệu giao dịch không đổi.

Cần quyết định cùng chủ KPI:

- **Áp dụng hồi tố:** lịch sử được phân lại để so theo một định nghĩa duy nhất.
- **Giữ phiên bản tại thời điểm phát sinh:** lịch sử giữ nhóm cũ, kỳ mới dùng quy tắc mới.
- **Cung cấp hai cách nhìn:** nhóm theo định nghĩa hiện tại và nhóm theo định nghĩa lịch sử, mỗi cách ghi nhãn rõ.

Không có phương án luôn đúng; quan trọng là **không thay ngưỡng âm thầm** rồi so KPI của hai kỳ như thể định nghĩa chưa đổi.

### 18.3. Khi nhiều công cụ cùng dùng quy tắc

Nếu Excel và Power BI tính nhóm bằng hai công thức riêng dễ xảy ra lệch ranh giới, sai trạng thái hoặc quên cập nhật ngưỡng. Có thể triển khai phân nhóm tại **Power Query/SQL/lớp dữ liệu chuẩn hóa** hoặc quản trị bảng quy tắc dùng chung; Excel đóng vai trò thử nghiệm và kiểm chứng.

**IF/IFS không thay thế kiểm soát dữ liệu nguồn và mô hình.** Khi bảng giao dịch có nhiều dòng trên một đơn (dòng sản phẩm, sự kiện trạng thái), phải xác định lại grain và khóa trước khi phân loại và đếm.

## 19. Checklist trước khi dùng kết quả phân nhóm trên dashboard

- [ ] Mỗi dòng đầu vào đại diện cho **đúng một đơn** hoặc có quy tắc xử lý khi một đơn có nhiều dòng.
- [ ] Đã thống nhất danh mục trạng thái và tập đơn được phép phân loại.
- [ ] Ngưỡng có **đơn vị, dấu bằng, ngày hiệu lực và chủ phê duyệt** rõ.
- [ ] IF/IFS có nhánh mặc định đúng; IFS không đặt \`TRUE\` quá sớm.
- [ ] Khi kết hợp AND/OR, các điều kiện bắt buộc nằm **ngoài** những lựa chọn thay thế theo đúng logic.
- [ ] Dữ liệu text trạng thái/VIP/kênh đã chuẩn hóa; tiền và số ngày trễ đúng kiểu.
- [ ] NULL, sai kiểu, số âm và lỗi công thức được **giữ thành ngoại lệ**, không âm thầm chuyển thành nhóm thấp hoặc bình thường.
- [ ] Các điểm biên **800.000, 2.000.000 và 2 ngày trễ** đã được kiểm thử.
- [ ] Công thức khi kéo xuống dùng tham chiếu tương đối cho dữ liệu dòng và tuyệt đối cho ngưỡng tham số.
- [ ] Số nhóm **Cao + Trung bình + Thấp** bằng số đơn PAID đủ điều kiện.
- [ ] Số nhóm **Ưu tiên + Thông thường** bằng số đơn PAID đủ điều kiện.
- [ ] Tổng giá trị tiền theo các nhóm bằng tổng giá trị hợp lệ của đơn PAID.
- [ ] Bảng tổng hợp có thể phân biệt **Không tính** với **Cần kiểm tra**, và mẫu số tỷ lệ được ghi rõ.
- [ ] Quy tắc nhóm có thể truy vết trong workbook/semantic model, nhất là sau khi đổi ngưỡng.
- [ ] Đã kiểm tra công thức trên **phiên bản Excel** và cấu hình dấu phân cách thực tế của người dùng.

**Ghi nhớ:** **IF** dùng để chọn nhánh, **IFS** dùng để liệt kê các mức theo thứ tự, **AND** diễn đạt điều kiện phải đồng thời đúng, còn **OR** diễn đạt các điều kiện thay thế. Đối với báo cáo BI, thành công không chỉ là ô Excel hiện đúng chữ “Cao” hay “Ưu tiên”, mà là **mỗi đơn được phân loại đúng theo định nghĩa đã duyệt, dữ liệu lỗi không bị che giấu, và số lượng/tổng tiền vẫn đối soát được**.
