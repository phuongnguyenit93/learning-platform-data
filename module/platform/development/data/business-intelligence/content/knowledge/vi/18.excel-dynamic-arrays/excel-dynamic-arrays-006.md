# Ghép dữ liệu bằng VSTACK và kiểm tra thứ tự cột trước khi ghép

## 1. Vì sao ghép đúng số dòng vẫn có thể tạo báo cáo BI sai?

Trong công việc **BUSINESS_INTELLIGENCE**, người phân tích thường nhận hai tệp hoặc hai bảng Excel: một bảng bán hàng từ website, một bảng từ cửa hàng. Cả hai đều có các trường như mã đơn, ngày bán, kênh và doanh thu. Nhu cầu là ghép chúng thành **một tập dữ liệu chung** để tạo PivotTable, biểu đồ và dashboard trong Excel, hoặc chuyển sang Power BI, Tableau, Looker.

Với Excel hỗ trợ mảng động, `VSTACK` có thể ghép các bảng **theo chiều dọc**, không cần sao chép/dán từng kỳ. Tuy nhiên, công thức **không dựa vào tên cột để tự căn chỉnh**. Nó đặt **cột thứ nhất của bảng sau dưới cột thứ nhất của bảng trước**, rồi tiếp tục theo vị trí. Nếu bảng WEB có thứ tự `OrderID – SaleDate – Channel – NetRevenueVND`, còn bảng STORE lại có thứ tự `NetRevenueVND – OrderID – Channel – SaleDate`, kết quả vẫn có thể tràn ra đủ sáu dòng, nhưng nhiều ô nằm dưới **tiêu đề sai**.

Điều nguy hiểm nhất là một phần dữ liệu sai kiểu vẫn **trông hợp lý với Excel**. Ngày Excel thực chất được lưu dưới dạng số sê-ri, nên nếu ngày bán rơi vào cột doanh thu, một phép `SUM` có thể vẫn trả ra một số thay vì lỗi. Do đó, ngoài số dòng và tổng tiền, người dùng cần kiểm tra **hợp đồng cột, kiểu dữ liệu, khóa, phân nhóm và độ đầy đủ**.

Bài học thuộc chương **Mảng động trong Excel**. Sau khi hoàn thành, người học có thể:

1. Giải thích cú pháp, đặc tính tràn (*spill*) và cách `VSTACK` xử lý số cột khác nhau.
2. Phát hiện lỗi ghép theo vị trí khi hai nguồn cùng tên trường nhưng **thứ tự cột khác nhau**.
3. Dùng `HSTACK` với **tham chiếu theo tên cột**, hoặc `CHOOSECOLS` và `XMATCH`, để đưa nguồn về cùng một schema trước khi ghép.
4. Phân biệt **thiếu trường bắt buộc**, **cột dư**, **ô trống**, **số 0 hợp lệ** và **dữ liệu sai kiểu**.
5. Đối soát số dòng, doanh thu, phân kênh, ngày và khóa đơn; xử lý `#N/A`, `#SPILL!` và thay đổi schema.
6. Áp dụng quy trình cho bảng Excel thường, Excel Table, Power Query và báo cáo BI có thể cập nhật.

## 2. VSTACK làm gì và không làm gì?

Hàm `VSTACK` ghép các mảng theo chiều **dọc**:

```excel
=VSTACK(array1,[array2],[array3],...)
```

Ví dụ đơn giản:

```excel
=VSTACK(A2:C4,E2:G5)
```

Nếu mảng thứ nhất có **3 hàng × 3 cột**, mảng thứ hai có **4 hàng × 3 cột**, kết quả có **7 hàng × 3 cột**. Trong dữ liệu lớn, `VSTACK` tiện hơn việc copy từng bảng, vì khi nguồn tham chiếu thay đổi kích thước, kết quả mảng động có thể tính lại.

### 2.1. Các quy tắc phải ghi nhớ

| Tình huống | VSTACK thực hiện | Điều phải kiểm tra |
| --- | --- | --- |
| Hai mảng cùng số cột, cùng thứ tự | Nối hàng của mảng sau xuống dưới mảng trước | Tên cột và ý nghĩa phải thật sự tương đương |
| Hai mảng cùng số cột, **khác thứ tự** | **Vẫn nối theo vị trí**, không theo tên | Dữ liệu có thể nằm dưới tiêu đề sai mà không báo lỗi |
| Mảng sau **nhiều cột hơn** | Kết quả có số cột bằng mảng rộng nhất | Mảng hẹp hơn được đệm `#N/A` ở các cột thiếu |
| Mảng sau **ít cột hơn** | Kết quả vẫn rộng bằng mảng rộng nhất | Vùng đệm `#N/A` cần được xử lý theo hợp đồng |
| Ghép cả hàng tiêu đề từ nhiều bảng | Tiêu đề lặp thành **hàng dữ liệu** ở giữa | Chỉ nên thêm **một** hàng tiêu đề ở đầu kết quả |
| Dữ liệu nguồn thay đổi/thêm dòng | Công thức có thể tự tính lại và spill lớn hơn | Phải chừa vùng trống và kiểm tra dữ liệu mới |

**Công thức cơ bản không kiểm tra được tên trường.** `VSTACK` không xác nhận rằng cột `C` của nguồn thứ hai cũng là `Channel`, và không tự chuyển ngày thành kiểu ngày hoặc tiền thành VND.

### 2.2. Các hàm liên quan

- `HSTACK`: ghép mảng theo **chiều ngang**. Khi dùng các cột cùng số dòng, ta có thể sắp lại thứ tự cột bằng cách gọi tên cột theo thứ tự mong muốn.
- `CHOOSECOLS`: lấy các cột từ một mảng theo **chỉ số vị trí**; phối hợp `XMATCH` để tìm vị trí theo **tên header**.
- `XMATCH`: xác định vị trí của tên cột trong hàng tiêu đề. Nếu trường không có, có thể trả `#N/A`, giúp phát hiện thay đổi schema.
- `LET`: đặt tên các mảng trung gian trong một công thức, tránh lặp biểu thức dài.
- `DROP`, `CHOOSECOLS`, `ROWS`, `UNIQUE`: hỗ trợ kiểm tra mảng kết quả, phân biệt header với dữ liệu và kiểm tra khóa.
- `FILTER`: chỉ giữ các hàng phù hợp điều kiện sau khi đã có schema thống nhất.

**Khả năng tương thích:** các công thức mảng động hiện đại cần phiên bản Excel hỗ trợ `VSTACK` và các hàm liên quan (chẳng hạn các bản Microsoft 365/Excel mới có hỗ trợ). Không mặc định Excel đời cũ hoặc mọi trình xem bảng tính đều tính được. Nếu công cụ đích không hỗ trợ, cân nhắc **Power Query Append** với mapping cột có kiểm soát.

## 3. Tình huống xuyên suốt: hai nguồn doanh thu, hai thứ tự cột

Tất cả số liệu dưới đây là **ví dụ giả định**. Cả hai nguồn đã đối soát dữ liệu bán hàng trong ba ngày **01–03/11/2026**, đơn vị tiền **VND**, chưa VAT, đã phản ánh giảm trừ theo quy tắc nội bộ. **Mỗi dòng là một đơn hoàn tất duy nhất** trong ví dụ; số `0` là doanh thu thuần hợp lệ bằng 0, không phải thiếu nguồn. Các giá trị ngày được nhập dưới dạng **ngày thật trong Excel**, hiển thị `dd/mm/yyyy`.

### 3.1. Bảng nguồn thứ nhất: tblWeb

Tạo một sheet `Web` và một **Excel Table** (Insert → Table hoặc `Ctrl+T`) có tên **`tblWeb`**. Thứ tự cột từ trái sang phải là:

| OrderID | SaleDate | Channel | NetRevenueVND |
| --- | --- | --- | ---: |
| W01 | 01/11/2026 | WEB | 400.000 |
| W02 | 02/11/2026 | WEB | **0** |
| W03 | 03/11/2026 | WEB | 600.000 |

Kết quả kiểm soát của nguồn WEB:

- **3 dòng** đơn hàng; các mã W01, W02, W03 khác nhau.
- Tổng doanh thu `400.000 + 0 + 600.000 = 1.000.000 VND`.
- Cột thứ nhất `OrderID` là **text**; cột thứ hai `SaleDate` là **ngày Excel**; cột thứ tư `NetRevenueVND` là **số**.

### 3.2. Bảng nguồn thứ hai: tblStore

Tạo sheet `Store` và Table tên **`tblStore`**. Cùng bốn khái niệm nhưng thứ tự cột được nguồn gửi **khác với WEB**:

| NetRevenueVND | OrderID | Channel | SaleDate |
| ---: | --- | --- | --- |
| 900.000 | S01 | STORE | 01/11/2026 |
| 300.000 | S02 | STORE | 02/11/2026 |
| 500.000 | S03 | STORE | 03/11/2026 |

Kết quả kiểm soát của nguồn STORE:

- **3 dòng** đơn hàng; các mã S01, S02, S03 khác nhau.
- Tổng doanh thu `900.000 + 300.000 + 500.000 = 1.700.000 VND`.
- Cột **thứ nhất là tiền**, cột **thứ hai là mã đơn**, cột **thứ tư là ngày**.

Hợp đồng dữ liệu đích được chốt thống nhất:

| Vị trí đích | Tên cột chuẩn | Kiểu/ngữ nghĩa | Quy tắc kiểm tra |
| ---: | --- | --- | --- |
| 1 | `OrderID` | Text, định danh đơn; trong ví dụ duy nhất toàn tập | Không rỗng, không trùng theo khóa nghiệp vụ |
| 2 | `SaleDate` | Ngày Excel thật, theo ngày nghiệp vụ Việt Nam | Thuộc cửa sổ 01–03/11 và đúng kiểu ngày |
| 3 | `Channel` | Text: WEB hoặc STORE | Thuộc từ điển kênh đã duyệt |
| 4 | `NetRevenueVND` | Số tiền VND, gồm số 0 hợp lệ | Không phải text/serial ngày; đối soát nguồn |

Trong dữ liệu doanh nghiệp thật, có thể phải có thêm `TenantID`, `SourceSystem`, loại tiền hoặc phiên bản cập nhật. Khóa `OrderID` chỉ được xem là duy nhất trên toàn bộ hai nguồn nếu **hợp đồng nguồn đã xác nhận**; không suy ra tính duy nhất chỉ vì ví dụ dùng tiền tố W/S.

## 4. Thử ghép sai để thấy vấn đề thứ tự cột

Trên sheet `Report`, nhập công thức sau ở một vùng trống, chẳng hạn `J2`:

```excel
=VSTACK(tblWeb[#Headers],tblWeb,tblStore)
```

Công thức thêm một hàng header từ WEB, sau đó ghép ba dòng WEB và ba dòng STORE. Về kích thước, kết quả có **7 hàng × 4 cột** (gồm một header và sáu dòng dữ liệu).

Nhưng **dòng STORE bị lệch cột**. Với dòng S01, kết quả được đặt theo vị trí như sau:

| Header của kết quả | Dòng S01 thực tế đang nằm dưới header | Đúng hay sai? |
| --- | --- | --- |
| `OrderID` | **900000** | Sai: đây là doanh thu |
| `SaleDate` | **S01** | Sai: đây là mã đơn |
| `Channel` | **STORE** | Đúng do tình cờ cùng vị trí |
| `NetRevenueVND` | **ngày 01/11/2026** | Sai: đây là ngày Excel |

Nếu cột doanh thu trong mảng spill có định dạng tiền, ngày thật có thể hiện thành **một số sê-ri ngày** thay vì ngày. Vì số sê-ri cũng là số Excel, một phép tổng đơn giản **có thể không báo lỗi** nhưng cộng các số ngày vào doanh thu. Kiểm tra `COUNT` hoặc `ISNUMBER` riêng cột doanh thu cũng **chưa đủ**, vì ngày Excel đúng kiểu số về mặt kỹ thuật.

**Quy tắc quan trọng:** số dòng bằng `3+3=6` và số cột bằng `4` chỉ chứng minh được **kích thước**, không chứng minh được **ý nghĩa từng cột**.

### 4.1. Ghép cả tiêu đề của cả hai nguồn cũng sai

Ví dụ:

```excel
=VSTACK(tblWeb[#Headers],tblWeb,tblStore[#Headers],tblStore)
```

Lúc này bảng chứa **hai hàng header**, trong đó header STORE bị coi như một hàng dữ liệu. Nếu đưa thẳng vào PivotTable hoặc định dạng kiểu dữ liệu, cột ngày có thể chứa text và cột tiền có thể chứa tên trường.

**Giải pháp:** thiết lập **một schema đích chuẩn**, chỉ thêm **một hàng tiêu đề**, còn mỗi nguồn phải được **chuẩn hóa thứ tự và kiểu dữ liệu trước khi VSTACK**.

## 5. Giải pháp chính: HSTACK theo tên trường, sau đó VSTACK

Thay vì ghép nguyên bảng có thứ tự tùy ý, hãy lấy từng cột bằng **structured reference** của Table theo đúng tên, rồi `HSTACK` về thứ tự chuẩn.

Ở một vùng trống của sheet `Report`, ví dụ ô **`J2`**, nhập:

```excel
=LET(
    web,HSTACK(
        tblWeb[OrderID],
        tblWeb[SaleDate],
        tblWeb[Channel],
        tblWeb[NetRevenueVND]
    ),
    store,HSTACK(
        tblStore[OrderID],
        tblStore[SaleDate],
        tblStore[Channel],
        tblStore[NetRevenueVND]
    ),
    headers,HSTACK("OrderID","SaleDate","Channel","NetRevenueVND"),
    VSTACK(headers,web,store)
)
```

**Cách hoạt động:**

1. `web` có **3 hàng × 4 cột**, lấy từ `tblWeb` theo **tên cột**.
2. `store` cũng có **3 hàng × 4 cột**, nhưng thứ tự đã được sắp lại từ bảng STORE.
3. `headers` chỉ có **1 hàng × 4 cột**, gắn đúng với thứ tự hai mảng đã chuẩn hóa.
4. `VSTACK` tạo một mảng có **7 hàng × 4 cột**, tại `J2:M8` nếu vị trí và vùng tràn trống.

**Kết quả mong đợi:**

| OrderID | SaleDate | Channel | NetRevenueVND |
| --- | --- | --- | ---: |
| W01 | 01/11/2026 | WEB | 400.000 |
| W02 | 02/11/2026 | WEB | **0** |
| W03 | 03/11/2026 | WEB | 600.000 |
| S01 | 01/11/2026 | STORE | 900.000 |
| S02 | 02/11/2026 | STORE | 300.000 |
| S03 | 03/11/2026 | STORE | 500.000 |
| **Tổng kiểm soát** | | | **2.700.000** |

Hàng **Tổng kiểm soát** trong bảng trên chỉ là phép tính giải thích; công thức `VSTACK` thực tế **không tạo hàng tổng này**. Nếu muốn một hàng tổng ở phía dưới, nên tính riêng ở ô kiểm soát thay vì đưa vào tập dòng giao dịch phục vụ PivotTable.

### 5.1. Lưu ý về kiểu ngày sau khi spill

`VSTACK` và `HSTACK` có thể trả giá trị ngày dưới dạng **số sê-ri ngày Excel** khi ô đích đang định dạng `General`. Đó là cách lưu ngày của Excel, **không có nghĩa ngày bị mất**. Hãy định dạng **cột `SaleDate` của vùng kết quả** thành `dd/mm/yyyy`; dùng một phép kiểm tra ngày thực, không chỉ nhìn hình thức.

Không tự dùng `TEXT(tblWeb[SaleDate],"dd/mm/yyyy")` để làm đẹp mảng nguồn trước khi ghép, vì `TEXT` trả **chuỗi văn bản**. Chuỗi ấy có thể gây lỗi khi lọc theo ngày hoặc tính tuần/tháng, và việc đảo ngày–tháng phụ thuộc định dạng. Duy trì **ngày Excel thật**, chỉ đổi cách hiển thị.

### 5.2. Nếu bảng thay đổi thứ tự cột, công thức an toàn còn đúng không?

Với công thức `HSTACK(tblStore[OrderID],...)`, Excel tham chiếu **theo tên trường**, nên việc người dùng kéo đổi vị trí các cột trong `tblStore` không làm mất ý định sắp cột đầu ra.

Nếu nguồn **đổi tên hoặc xóa** trường bắt buộc, structured reference sẽ cần sửa hoặc báo lỗi; đây là tín hiệu **thay đổi schema** cần điều tra. Không nên đặt `IFERROR(...,0)` quanh toàn công thức để làm bảng “chạy lại” với doanh thu giả.

## 6. Phương án thứ hai: CHOOSECOLS + XMATCH theo tên header

`CHOOSECOLS` hữu ích khi muốn chọn các cột của bảng bằng vị trí. Với bảng STORE hiện tại:

- `OrderID` nằm ở **cột 2**.
- `SaleDate` nằm ở **cột 4**.
- `Channel` nằm ở **cột 3**.
- `NetRevenueVND` nằm ở **cột 1**.

Vì vậy:

```excel
=CHOOSECOLS(tblStore,2,4,3,1)
```

trả về đúng thứ tự mong muốn **trong cấu trúc hiện tại**. Nhưng nếu nguồn lại đổi thứ tự, số `2,4,3,1` có thể sai mà vẫn chạy. Một cách linh hoạt hơn là tìm vị trí bằng `XMATCH`:

```excel
=CHOOSECOLS(
    tblStore,
    XMATCH("OrderID",tblStore[#Headers],0),
    XMATCH("SaleDate",tblStore[#Headers],0),
    XMATCH("Channel",tblStore[#Headers],0),
    XMATCH("NetRevenueVND",tblStore[#Headers],0)
)
```

`XMATCH` với đối số `0` yêu cầu **khớp chính xác tên header**. Nếu tên trường `NetRevenueVND` bị thay bằng `Revenue`, công thức không còn được phép âm thầm lấy một cột khác ở vị trí thứ nhất. Cần cập nhật hợp đồng mapping, xác nhận định nghĩa và thử lại.

### 6.1. Ghép hoàn chỉnh theo header động

Phương án dưới đây dùng `XMATCH` cho **cả hai nguồn** để không phụ thuộc thứ tự ban đầu:

```excel
=LET(
    w,CHOOSECOLS(
        tblWeb,
        XMATCH("OrderID",tblWeb[#Headers],0),
        XMATCH("SaleDate",tblWeb[#Headers],0),
        XMATCH("Channel",tblWeb[#Headers],0),
        XMATCH("NetRevenueVND",tblWeb[#Headers],0)
    ),
    s,CHOOSECOLS(
        tblStore,
        XMATCH("OrderID",tblStore[#Headers],0),
        XMATCH("SaleDate",tblStore[#Headers],0),
        XMATCH("Channel",tblStore[#Headers],0),
        XMATCH("NetRevenueVND",tblStore[#Headers],0)
    ),
    VSTACK(HSTACK("OrderID","SaleDate","Channel","NetRevenueVND"),w,s)
)
```

Kết quả và số tiền đối soát phải **giống phương án HSTACK**. Ưu điểm của `XMATCH` là thể hiện rõ việc **kiểm tra tồn tại tên header**. Nếu có nhiều bảng lớn, việc lập **bảng mapping cột** hoặc dùng Power Query để chuẩn hóa schema trước có thể dễ bảo trì hơn một công thức quá dài.

### 6.2. Không đủ khi chỉ trùng tên trường

Giả sử cả hai nguồn đều có tên `Amount` nhưng:

- Nguồn A lưu **VND**.
- Nguồn B lưu **nghìn VND**.

Dù `XMATCH("Amount",...)` đều tìm được đúng cột, việc ghép trực tiếp vẫn **sai đơn vị**. Tương tự, `SaleDate` của nguồn A có thể là ngày bán, còn nguồn B là ngày nạp; `OrderID` có thể chỉ duy nhất trong từng hệ thống. Vì vậy, chuẩn hóa **thứ tự cột** là cần thiết nhưng chưa đủ: phải khớp **ý nghĩa, đơn vị, thời gian và khóa**.

## 7. Kiểm tra kết quả sau ghép bằng các hàm mảng động

Giả sử công thức an toàn `VSTACK` đang đặt tại `Report!J2` và spill thành `J2:M8`, với **hàng đầu là header**. Excel dùng cú pháp `J2#` để tham chiếu **toàn bộ vùng mảng tràn** tại J2; không viết một địa chỉ cố định như `J2:M8` khi muốn tự mở rộng theo dữ liệu nguồn.

Để phân biệt dữ liệu và header:

```excel
=DROP(J2#,1)
```

`DROP(...,1)` bỏ **hàng đầu tiên**, trả sáu hàng giao dịch, không kèm header. Với công thức kiểm soát, có thể lồng `DROP` vào `LET` để tránh lặp:

```excel
=LET(
    data,DROP(J2#,1),
    ROWS(data)
)
```

Kết quả **6 dòng**. Kiểm tra số hàng nguồn độc lập:

```excel
=ROWS(tblWeb)+ROWS(tblStore)
```

Kết quả cũng là **6**. Đây là kiểm tra khối lượng, **chưa chứng minh schema đúng**.

### 7.1. Đối soát tổng tiền

Ở một ô kiểm tra trống **ngoài vùng `J2#`**, nhập:

```excel
=SUM(CHOOSECOLS(DROP(J2#,1),4))
```

Kết quả phải là **2.700.000 VND**. So với tổng nguồn:

```excel
=SUM(tblWeb[NetRevenueVND])+SUM(tblStore[NetRevenueVND])
```

Kết quả cũng là **2.700.000 VND**; sai khác phải bằng **0** (trong ví dụ số nguyên VND). Nếu dữ liệu thật có nhiều đơn vị tiền, cần quy đổi theo **quy tắc được duyệt** trước khi cộng. Không trộn VND và USD vì hai cột cùng tên `Amount`.

**Lưu ý:** chỉ kiểm tra tổng là **không đủ**. Một cột chứa ngày Excel dạng số có thể cho tổng nhìn hợp lệ; nhân dòng và mất dòng thậm chí có thể vô tình triệt tiêu chênh lệch. Phải so thêm **khóa, kiểu, phân nhóm, số dòng và ngoại lệ**.

### 7.2. Kiểm tra số giá trị số và giữ số 0

`NetRevenueVND` của sáu dòng trong ví dụ đều là số, kể cả W02 bằng **0**:

```excel
=COUNT(CHOOSECOLS(DROP(J2#,1),4))
```

Kết quả **6**, không phải 5. Nếu `COUNT` nhỏ hơn `ROWS`, cần xem ô thiếu, text hoặc công thức trả chuỗi rỗng. Nếu `COUNT` vẫn bằng số dòng, **chưa đủ** để khẳng định cột đúng: ngày Excel cũng là số. Phải kiểm tra giá trị tiền trong phạm vi dự kiến và nguồn gốc cột.

Không tự `COALESCE` ô trống về 0 hoặc bọc `IFERROR(...,0)` quanh dữ liệu chỉ để qua kiểm thử. **Thiếu doanh thu** và **doanh thu thật bằng 0** là hai trạng thái nghiệp vụ khác nhau.

### 7.3. Đối soát theo kênh

Kênh WEB phải có **3 dòng / 1.000.000 VND**, STORE **3 dòng / 1.700.000 VND**. Có thể đếm các giá trị ở cột thứ ba của mảng:

```excel
=SUM(--(CHOOSECOLS(DROP(J2#,1),3)="WEB"))
```

Kết quả **3**. Tổng tiền riêng WEB:

```excel
=LET(
    data,DROP(J2#,1),
    SUM(FILTER(CHOOSECOLS(data,4),
               CHOOSECOLS(data,3)="WEB"))
)
```

Kết quả **1.000.000 VND**; tương tự STORE bằng **1.700.000 VND**. `FILTER` ở đây chỉ áp dụng khi biết nhóm WEB có trong dữ liệu và kỳ đã đủ. Nếu không có hàng phù hợp, `FILTER` không có tham số `if_empty` có thể báo `#CALC!`; khi sử dụng với nhóm tùy chọn, hãy thiết kế trạng thái **không có hàng** riêng thay vì tự coi mọi lỗi là 0.

### 7.4. Kiểm tra khóa và tính duy nhất

Với giả định `OrderID` duy nhất trên toàn tập dữ liệu mẫu:

```excel
=ROWS(UNIQUE(CHOOSECOLS(DROP(J2#,1),1)))
```

Kết quả **6 khóa duy nhất** và bằng **6 dòng**. Nếu thực tế hai nguồn đều có mã `001` nhưng là hai đơn khác nhau, kiểm tra duy nhất chỉ theo `OrderID` sẽ báo sai. Khi đó cần thêm `SourceSystem`/`TenantID` và kiểm tra **khóa ghép** ở đúng grain.

Không dùng `UNIQUE` để **xóa trùng trước khi hiểu nguyên nhân**: một cặp dòng hoàn toàn giống có thể là nạp lặp, nhưng cũng có thể là hai sự kiện riêng nếu thiếu ID phân biệt. Khử trùng chỉ sau khi có quy tắc nguồn được phê duyệt.

### 7.5. Kiểm tra ngày và mã kênh

Kiểm tra trực quan **ngày thực thuộc 01–03/11/2026**, mã kênh thuộc `WEB/STORE`, và mã đơn là text. Có thể đếm bản ghi có mã kênh đúng bằng:

```excel
=LET(
    data,DROP(J2#,1),
    SUM(--(CHOOSECOLS(data,3)="WEB"))+
    SUM(--(CHOOSECOLS(data,3)="STORE"))
)
```

Kết quả phải bằng **6**. Tuy nhiên đây không phải bộ kiểm tra schema đầy đủ; các mã trống, ngày dạng text hoặc VND được lưu thành số sai đơn vị phải được kiểm tra thêm. Khi cần tự động hóa, thiết kế cột cờ chất lượng theo từng trường trước khi công bố.

## 8. #N/A, #SPILL! và những lỗi mảng động khác

### 8.1. VSTACK hai mảng khác số cột

Giả sử nguồn STORE có thêm cột thứ năm `PromotionCode` nhưng WEB chỉ có bốn cột:

```excel
=VSTACK(tblWeb,tblStore)
```

Kết quả rộng **5 cột**. Vì WEB hẹp hơn, ở phần cột thứ năm của các dòng WEB, `VSTACK` có thể chèn **`#N/A`** để đệm. Không tự bọc `IFERROR(VSTACK(...),"")`: việc che tất cả lỗi có thể biến một trường bắt buộc thiếu hoặc phép tính sai thành ô trống trông bình thường.

**Cách xử lý:** quyết định `PromotionCode` là trường **tùy chọn** hay **bắt buộc**.

- Nếu **không thuộc schema báo cáo**, bỏ nó **có chủ đích** bằng `HSTACK`/`CHOOSECOLS` trước `VSTACK`.
- Nếu **thuộc schema nhưng nguồn WEB không có**, xác định giá trị thiếu phù hợp và trạng thái đi kèm; không mặc định điền 0 hoặc ký tự rỗng làm mã khuyến mại thực.
- Nếu trường bắt buộc của một nguồn biến mất, coi là **schema drift** phải điều tra, không chỉ là vấn đề định dạng.

### 8.2. Lỗi #SPILL!

Khi công thức ở `J2` muốn tạo vùng `J2:M8` nhưng ô trong vùng đã có nội dung, bị gộp (*merged cells*) hoặc không đủ chỗ trống, Excel có thể báo **`#SPILL!`**.

Quy trình:

1. Chọn ô công thức, kiểm tra **vùng được dự định spill**.
2. Dọn các ô đang cản trở hoặc đặt công thức ở một khu vực dành riêng; tránh gộp ô trong vùng đích.
3. **Không đặt công thức spill bên trong chính một Excel Table**: Tables là nguồn rất tốt, nhưng công thức mảng động nên đặt **ngoài Table**.
4. Khi nguồn tăng dòng, chừa đủ chỗ cho mảng mở rộng; đừng đặt các ô ghi chú ngay dưới vùng spill.
5. Giữ tham chiếu `J2#` cho các phép kiểm soát/báo cáo muốn theo kích thước mảng mới.

Nếu công thức có khả năng trả về số hàng rất lớn, nên đánh giá giới hạn bảng tính, hiệu suất và nhu cầu thực tế; đôi khi Power Query hoặc mô hình dữ liệu sẽ ổn định hơn so với một công thức spill quá dài.

### 8.3. Lỗi #CALC!, #REF! và tên trường thay đổi

- `#CALC!` có thể gặp khi `FILTER` không có dòng phù hợp và không có giá trị `if_empty`. Đây không nhất thiết là dữ liệu sai, nhưng cần phân biệt **không có hàng hợp lệ** với **nguồn chưa nạp**.
- `#REF!` hoặc công thức tham chiếu không hợp lệ có thể phát sinh khi cột nguồn bị xóa/đổi tên. Cần cập nhật mapping và rà soát schema.
- Tham chiếu tới spill range có thể bị lỗi khi dùng liên kết giữa workbook đóng/mở hoặc trong môi trường không hỗ trợ đầy đủ tính năng. Cần kiểm tra hành vi của phiên bản Excel và cách phân phối workbook.

Đừng dùng `IFERROR(...,0)` để làm biến mất cả ba nhóm lỗi: mỗi loại có ý nghĩa khác nhau với chất lượng và tính đầy đủ của báo cáo.

## 9. Quy trình tiếp nhận nhiều nguồn: chuẩn hóa trước, VSTACK sau

```mermaid
flowchart TD
    A["Nguồn WEB: OrderID, SaleDate, Channel, NetRevenueVND"] --> C["Xác nhận hợp đồng schema và KPI"]
    B["Nguồn STORE: NetRevenueVND, OrderID, Channel, SaleDate"] --> C
    C --> D["Kiểm tra tên, ý nghĩa, đơn vị, kiểu, khóa và độ mới"]
    D --> E{"Các trường bắt buộc đủ và hợp lệ?"}
    E -->|Không| F["Cách ly/cập nhật mapping, báo owner"]
    E -->|Có| G["HSTACK/CHOOSECOLS theo thứ tự đích"]
    G --> H["VSTACK các mảng đã chuẩn hóa"]
    H --> I["Đối soát hàng, khóa, tiền, ngày, kênh"]
    I --> J{"Đạt tiêu chí nghiệm thu?"}
    J -->|Chưa| F
    J -->|Đạt| K["PivotTable, dashboard Excel hoặc BI semantic dataset"]
    K --> L["Giám sát refresh và thay đổi schema"]
```

**Hợp đồng schema ngắn** cho ví dụ:

| Thuộc tính | Cam kết kiểm tra trước khi ghép |
| --- | --- |
| Nguồn | WEB và STORE đã đối soát cùng kỳ 01–03/11 |
| Grain | Một đơn hoàn tất / một dòng, không nhân dòng |
| Cột bắt buộc | `OrderID`, `SaleDate`, `Channel`, `NetRevenueVND` |
| Đơn vị doanh thu | VND, chưa VAT, cùng chính sách giảm trừ |
| Khóa | Duy nhất theo phạm vi được phê duyệt; nếu cần thì thêm nguồn/tenant |
| Ngày | Ngày nghiệp vụ Việt Nam, là kiểu ngày Excel |
| Giá trị 0 | Doanh thu 0 có thể hợp lệ, không đồng nghĩa thiếu |
| Độ mới | Hai nguồn chốt cùng phạm vi trước khi tổng hợp |
| Chủ sở hữu | Nhóm phụ trách từng nguồn và người duyệt mapping |

### 9.1. Không chỉ so số dòng sau khi refresh

Một nguồn có thể tải thiếu một đơn và tải trùng một đơn khác: `ROWS` vẫn bằng kỳ vọng, nhưng doanh thu thay đổi. Hoặc nguồn đổi thứ tự cột mà giữ nguyên số dòng: `ROWS` và `COLUMNS` vẫn đúng, nhưng trường bị đặt sai.

Trước khi đưa kết quả vào báo cáo chính thức, ít nhất cần:

1. **Xác nhận danh sách trường bắt buộc** và thứ tự/ý nghĩa đích.
2. **Kiểm tra kiểu dữ liệu:** ngày là ngày, mã đơn là khóa, doanh thu là VND dạng số; phát hiện ngày bị rơi vào cột tiền.
3. **Kiểm tra số hàng:** `ROWS(đích dữ liệu) = tổng số hàng nguồn hợp lệ`.
4. **Kiểm tra tổng tiền từng nguồn** và tổng gộp; phải khớp phạm vi và kỳ.
5. **Kiểm tra số hàng/tổng tiền từng kênh:** các nhóm WEB/STORE được nhận đúng, không lẫn hoặc rỗng.
6. **Kiểm tra khóa trùng** theo đúng grain, không tự khử trùng dựa trên toàn bộ dòng.
7. **Kiểm tra độ đầy đủ và ngoại lệ:** nguồn chưa tải hết, trường bắt buộc thiếu và giá trị sai kiểu không bị coi là 0.
8. **Ghi metadata:** bản nguồn, thời điểm xử lý, người duyệt mapping và thay đổi schema.

### 9.2. Lúc nào nên dùng Power Query Append?

`VSTACK` phù hợp khi các nguồn nhỏ/vừa, đã có schema rõ, cần tính lại nhanh trong Excel và người bảo trì hiểu công thức. **Power Query Append** thường đáng cân nhắc khi:

- Nhiều tệp hoặc nhiều kỳ được nạp định kỳ, cần lưu các bước chuyển đổi, đổi tên/căn chỉnh cột và kiểm tra kiểu.
- Nguồn có nhiều cột tùy chọn, thay đổi định dạng, cần phát hiện schema drift.
- Cần các bước xử lý lỗi, chuẩn hóa mã, ghi log và kiểm tra bản ghi trước khi tải báo cáo.
- Dữ liệu rất lớn hoặc phải tích hợp với hệ thống BI khác và không muốn một vùng spill trở thành tầng tích hợp duy nhất.

**Khác biệt quan trọng:** các thao tác Append có thể căn chỉnh trường theo **tên cột** trong Power Query, còn `VSTACK` trực tiếp căn theo **vị trí**. Dù chọn công cụ nào, vẫn phải kiểm tra ý nghĩa tên trường, đơn vị, grain, lỗi trùng và độ đủ nguồn.

## 10. Kiểm thử nghiệm thu kết quả xuyên suốt

| Kiểm tra | Kết quả đúng cho ví dụ |
| --- | --- |
| Schema | `OrderID – SaleDate – Channel – NetRevenueVND` |
| Hàng header | **1** hàng ở đầu, không có header lặp giữa dữ liệu |
| Số dòng dữ liệu | **6** (WEB 3 + STORE 3) |
| Số OrderID duy nhất | **6** theo giả định hai nguồn dùng mã không trùng |
| Tổng tiền WEB | **1.000.000 VND** |
| Tổng tiền STORE | **1.700.000 VND** |
| Tổng tiền toàn bộ | **2.700.000 VND** |
| Số giá trị số trong cột tiền | **6**, có một giá trị **0** hợp lệ |
| Ngày trong tập mẫu | Đúng ba ngày 01, 02, 03/11/2026, không phải chuỗi mã đơn |
| Kênh | Chỉ `WEB` và `STORE`, mỗi kênh 3 dòng |
| Công thức mảng | Không `#SPILL!`, không `#N/A` do bề rộng lệch |
| Kiểm tra sau đổi thứ tự nguồn | Kết quả **không đổi** với công thức dựa vào tên cột |
| Kiểm tra sau thiếu một cột bắt buộc | Phát hiện lỗi schema, **không** âm thầm thay bằng cột bên cạnh |

Với dữ liệu đã đủ và kiểm soát được, dashboard có thể nêu nhận định “Tổng doanh thu thuần của hai nguồn 01–03/11 là **2,7 triệu VND**, trong đó STORE **1,7 triệu (≈62,96%)** và WEB **1,0 triệu (≈37,04%)**”. Nếu một nguồn chưa hoàn tất, không công bố tỷ trọng như kết quả chốt dù công thức có thể tính được.

## 11. Bài thực hành: ghép hai nguồn có cột dư và khóa trùng theo hệ thống

**Tình huống độc lập** với ví dụ WEB/STORE ở trên. Trong kỳ **10–14/11/2026**, bộ phận BI cần ghép doanh thu của một nền tảng trực tuyến với hệ thống điểm bán. Mỗi dòng là **một đơn hoàn tất**, số tiền VND; ngày đã được nhập dạng ngày Excel thật. Hai nguồn có ID đơn **chỉ duy nhất trong từng hệ thống**, nên một mã có thể xuất hiện ở cả hai.

**Excel Table `tblOnline`** có bốn cột theo thứ tự:

| OrderID | SaleDate | Channel | NetRevenueVND |
| --- | --- | --- | ---: |
| O01 | 10/11/2026 | ONLINE | 250.000 |
| O02 | 11/11/2026 | ONLINE | 350.000 |

**Excel Table `tblOutlet`** có **năm cột**, thứ tự khác, và cột ghi chú không cần đưa vào báo cáo:

| NetRevenueVND | OrderID | Channel | SaleDate | PromoNote |
| ---: | --- | --- | --- | --- |
| 450.000 | O01 | OUTLET | 12/11/2026 | Khuyến mại A |
| 100.000 | O03 | OUTLET | 13/11/2026 | Không |
| **0** | O04 | OUTLET | 14/11/2026 | Đơn có số thuần bằng 0 |

**Yêu cầu:**

1. Nếu chỉ dùng `VSTACK(tblOnline,tblOutlet)`, rủi ro nào xuất hiện vì **thứ tự cột** và **số cột** khác nhau? Vì sao không nên dùng `IFERROR(...,"")` để che mọi lỗi?
2. Thiết kế kết quả **5 cột chuẩn**: `SourceSystem – OrderID – SaleDate – Channel – NetRevenueVND`. Điền `SourceSystem = ONLINE_SYS` cho bảng thứ nhất, `OUTLET_SYS` cho bảng thứ hai. Không lấy `PromoNote` vào kết quả.
3. Viết công thức `LET` kết hợp `HSTACK` và `VSTACK` để tạo **một header và năm dòng dữ liệu**. Đặt công thức ngoài Excel Table.
4. Tính tổng tiền mỗi nguồn, tổng gộp, số dòng dữ liệu và số giá trị số ở cột tiền (bao gồm giá trị 0).
5. Đếm số `OrderID` riêng biệt **khi bỏ qua nguồn**, rồi đếm số **cặp `(SourceSystem, OrderID)`**. Có được tự xóa một dòng `O01` không?
6. Đề xuất năm phép kiểm tra giúp phát hiện đảo thứ tự cột, thiếu cột bắt buộc, dữ liệu ngày dạng text, doanh thu sai đơn vị và trùng khóa theo nguồn.

**Tự đối chiếu sau khi tự làm:**

- Nếu `VSTACK` trực tiếp hai bảng, cột đầu của OUTLET là **tiền** nhưng bị đặt dưới `OrderID`; cột thứ tư OUTLET là **ngày** nhưng bị đặt dưới `NetRevenueVND`. OUTLET có cột thứ năm, nên các dòng ONLINE bị đệm **`#N/A`** ở cột thứ năm. Đây là lỗi **schema**, không chỉ lỗi hiển thị.
- Công thức gợi ý để ghép **đúng tên, đúng thứ tự**, thêm nguồn bằng một cột động có cùng số hàng:

  ```excel
  =LET(
      a,HSTACK(
          IF(tblOnline[OrderID]<>"","ONLINE_SYS",""),
          tblOnline[OrderID],
          tblOnline[SaleDate],
          tblOnline[Channel],
          tblOnline[NetRevenueVND]
      ),
      b,HSTACK(
          IF(tblOutlet[OrderID]<>"","OUTLET_SYS",""),
          tblOutlet[OrderID],
          tblOutlet[SaleDate],
          tblOutlet[Channel],
          tblOutlet[NetRevenueVND]
      ),
      VSTACK(
          HSTACK("SourceSystem","OrderID","SaleDate","Channel","NetRevenueVND"),
          a,b
      )
  )
  ```

  Các cột phải được tham chiếu theo tên và có số hàng khớp trong mỗi Table. Nếu ID trống, cần **gắn ngoại lệ và ngừng công bố**, không xem một chuỗi rỗng là khóa hợp lệ. Công thức minh họa chỉ tạo cột nguồn theo ID; kiểm tra thiếu ID phải làm riêng.
- ONLINE: `250.000 + 350.000 = 600.000` VND. OUTLET: `450.000 + 100.000 + 0 = 550.000` VND. Tổng **1.150.000 VND**; có **5 dòng**, **5 giá trị tiền dạng số**.
- Có **4 mã OrderID phân biệt** (`O01, O02, O03, O04`) nhưng **5 khóa ghép (SourceSystem, OrderID)**. Hai dòng `O01` thuộc **hai hệ thống**, không được tự xóa chỉ vì tên mã giống nhau.
- Nếu công thức đặt ở `J2`, vùng spill dự kiến có **6 hàng (1 header + 5 dữ liệu) × 5 cột**, chưa tính những ô kiểm soát đặt ngoài vùng. Kiểm tra `ROWS(DROP(J2#,1))=5`, tổng cột tiền `SUM(CHOOSECOLS(DROP(J2#,1),5))=1150000` và tính duy nhất theo **hai cột nguồn + mã**.
- Bộ kiểm thử cần gồm: schema theo tên và đơn vị, `ROWS`, `SUM` từng nguồn/tổng, kiểu ngày, giá trị số 0, khóa ghép, bảng ngoại lệ và trạng thái đủ kỳ. Không được tuyên bố dữ liệu đã chốt chỉ vì phép `VSTACK` không báo lỗi.

**Ghi nhớ:** `VSTACK` ghép **theo vị trí cột**, không tự so khớp tên header. Trước khi ghép nhiều nguồn để tính KPI hoặc dựng dashboard, hãy **xác định schema đích, sắp lại từng nguồn bằng tên trường, kiểm tra đơn vị và kiểu dữ liệu, rồi đối soát số dòng–khóa–doanh thu**. Mảng động giúp tự cập nhật bảng; **hợp đồng cột và kiểm soát chất lượng** mới giúp bảng cập nhật đúng.
