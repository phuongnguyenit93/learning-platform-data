# Phân biệt mã không tồn tại với giá trị tra về bằng không

> **Chương:** Tra cứu và đối chiếu Excel  
> **Phạm vi:** Business Intelligence (BI): chuẩn hóa chỉ số, xây dựng bảng tính đối soát, kiểm tra dữ liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một bảng đối chiếu tiền thanh toán có hai kết quả hiển thị cùng là **0 VND**:

- Đơn **PAY-102** tồn tại trong hệ thống thanh toán và đã được xác nhận có giá trị quyết toán **0 VND**.
- Đơn **PAY-999** không có mã tương ứng trong dữ liệu thanh toán.

Nếu dùng công thức `=IFERROR(XLOOKUP(...),0)`, cả hai dễ bị hiển thị là **0**. Khi tổng hợp báo cáo, nhóm vận hành có thể hiểu sai rằng đơn PAY-999 đã đối soát xong, dù thực tế chưa có bằng chứng mã ấy tồn tại.

Vì vậy, đối chiếu đáng tin cậy phải trả lời **hai câu hỏi riêng**: **(1) Khóa có tồn tại đúng một bản ghi trong phạm vi tìm kiếm không? (2) Nếu có, giá trị được phê duyệt là bao nhiêu?** Không lấy giá trị 0 làm bằng chứng một bản ghi không tồn tại, và cũng không biến lỗi không tìm thấy thành giá trị 0.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mã không tồn tại**, **mã có giá trị bằng 0**, **mã có ô giá trị trống**, **mã trùng**, và **mã có giá trị khác 0**.
2. Dùng `XLOOKUP`, `XMATCH`, `COUNTIF`, `VLOOKUP` hoặc `INDEX/MATCH` với yêu cầu **khớp chính xác** và nhánh không tìm thấy rõ ràng.
3. Nhận diện vì sao `IFERROR(...,0)`, `IFNA(...,0)` hoặc đối số `if_not_found=0` có thể làm mất thông tin quan trọng.
4. Thiết kế bảng đối soát có **cờ tồn tại, số lần khớp, trạng thái chất lượng, số tiền tra được và chênh lệch**.
5. Xử lý mã có số 0 đầu, khoảng trắng, sai kiểu, khóa lặp và khóa chỉ có ý nghĩa khi kết hợp với kỳ hoặc hệ thống nguồn.
6. Kiểm thử tổng đối soát, số dòng ngoại lệ, an toàn dữ liệu và tính nhất quán giữa Excel với các báo cáo BI.

## 2. “Không tìm thấy” không phải là một con số

Một công thức tra cứu chỉ dùng để **lấy giá trị** chưa đủ để chứng minh một mã đã khớp đúng. Cần nhận diện tối thiểu năm trạng thái:

| Trạng thái | Mã trong bảng nguồn? | Giá trị/điều kiện | Ý nghĩa đối soát |
|---|---|---|---|
| `NOT_FOUND` | **Không có** trong đúng phạm vi tra | Không có giá trị xác minh | Cần kiểm tra nguồn, kỳ, cách chuẩn hóa mã hoặc nguồn đến muộn |
| `PRESENT_ZERO` | Có **đúng một** dòng hợp lệ | Giá trị số **0** | Mã có thật và số 0 là kết quả nghiệp vụ được xác nhận |
| `PENDING` / `INVALID_AMOUNT` | Có **đúng một** dòng | Giá trị chưa đến, ô giá trị trống sai quy tắc hoặc sai kiểu | Có mã nhưng **chưa được phép coi là 0** |
| `PRESENT_NONZERO` | Có **đúng một** dòng hợp lệ | Giá trị số khác 0, có thể âm | Có thể đối chiếu số tiền theo định nghĩa KPI |
| `DUPLICATE` | Có **từ hai dòng trở lên** theo khóa lẽ ra duy nhất | Một hoặc nhiều giá trị có thể khác nhau | Cần kiểm tra mức hạt, lịch sử cập nhật, khóa ghép và quy tắc chọn bản ghi |

`INVALID_AMOUNT` là lỗi chất lượng dữ liệu khi mã có thật nhưng cột tiền chứa văn bản, lỗi Excel hoặc không có số dù trạng thái yêu cầu số. **Mã có mặt không đồng nghĩa số đo dùng được**.

### 2.1. Câu hỏi có giá trị quản trị

- `NOT_FOUND`: Có cần nạp lại hệ thống, tra bảng kỳ khác, kiểm tra mã không?
- `PRESENT_ZERO`: Có hợp lệ theo nghiệp vụ, ví dụ đơn miễn phí, bù trừ đủ, không phát sinh công nợ?
- `PENDING`: Cần đợi duyệt, điều tra dữ liệu chưa nhận hoặc chặn xuất KPI?
- `DUPLICATE`: Hai dòng là lỗi nạp trùng hay các phiên bản có thời gian hiệu lực khác nhau?
- `PRESENT_NONZERO`: Giá trị có bằng nguồn đối chiếu sau khi áp cùng tiền tệ, kỳ và phạm vi không?

Một bảng đối chiếu tốt giữ **trạng thái và số tiền trong các cột riêng**, thay vì cố ép cả hai vào một ô có thể là số 0 hoặc dòng chữ “Not found”.

## 3. Phải chốt mức hạt và phạm vi khóa trước khi tra cứu

Giả sử `tblLedger` là dữ liệu thanh toán đã nhận, còn `tblCheck` là danh sách mã từ hệ thống bán hàng cần so với dữ liệu thanh toán.

| Thành phần | Quy tắc trong ví dụ |
|---|---|
| Đối tượng | Một mã quyết toán `code` |
| Khóa kỳ vọng | Mỗi `code` xuất hiện **đúng một lần** trong snapshot thanh toán được phép dùng |
| Mã | Dữ liệu văn bản, **giữ nguyên số 0 đầu và mã gốc**; quy tắc phân biệt hoa/thường do nghiệp vụ quyết định |
| Tiền | `net_vnd`, đơn vị VND, có thể bằng 0 hoặc âm |
| Trạng thái nguồn | `VERIFIED` (số đã được xác minh) hoặc `PENDING` (chưa có số xác minh) |
| Snapshot | Hai bảng cùng kỳ và điểm cắt dữ liệu đã thống nhất |
| Chênh lệch | **Tiền ở Ledger − tiền ở hệ thống bán hàng** |

**Trong ví dụ các mã đều có dạng `PAY-...` không chứa dấu `*` hoặc `?`, không có khóa trùng khác kiểu chữ và đã được chuẩn hóa.** Điều kiện này giúp `COUNTIF` và `XMATCH` minh họa đúng. Dữ liệu thật cần kiểm tra mã có ký tự đặc biệt, khoảng trắng và phạm vi hệ thống.

Nếu một `code` được dùng lại ở nhiều **tháng, nhà cung cấp hoặc hệ thống**, nó không phải khóa duy nhất toàn bảng. Khi ấy **khóa tra cứu phải ghép** `source_system + period + code` hoặc một tổ hợp được nghiệp vụ phê duyệt. Không đánh dấu `DUPLICATE` cho hai phiên bản khác kỳ nếu chúng không xung đột về mức hạt; cũng không chọn tùy tiện dòng đầu tiên.

## 4. Bộ dữ liệu mẫu: có số 0 thật và mã không tìm thấy

**Bộ số giả lập độc lập**, dùng để người học đối chiếu đáp án mà không phụ thuộc tệp bên ngoài.

### 4.1. Sheet Ledger: nguồn cần tra

Chuyển dữ liệu trên sheet `Ledger` thành **Excel Table** tên `tblLedger` với ba cột thực `code`, `net_vnd`, `value_state`. Cột **Dòng** và **Giải thích** trong bảng bên dưới chỉ là chú thích học tập, không thuộc Table cần nhập. Giữ ô tiền của PAY-103 **trống thực sự**; không nhập ký tự `-`, số 0 hoặc chuỗi chữ “blank” vào Excel.

| Dòng | code | net_vnd (VND) | value_state | Giải thích |
|---|---|---:|---|---|
| L-01 | PAY-101 | 250.000 | VERIFIED | Số dương hợp lệ |
| L-02 | PAY-102 | **0** | VERIFIED | **Số 0 được xác minh** |
| L-03 | PAY-103 | *(ô trống)* | PENDING | Có mã nhưng chưa nhận số |
| L-04 | PAY-104 | −50.000 | VERIFIED | Điều chỉnh giảm hợp lệ trong ví dụ |
| L-05 | PAY-105 | 120.000 | VERIFIED | Một dòng của khóa lặp |
| L-06 | PAY-105 | 130.000 | VERIFIED | Dòng thứ hai của cùng khóa |
| L-07 | PAY-106 | 80.000 | VERIFIED | Số dương hợp lệ |

Việc có hai dòng PAY-105 được cố ý đưa vào bài để kiểm tra **khóa không duy nhất**. Không tự kết luận số phải lấy là 120.000, 130.000 hay 250.000 khi chưa có quy tắc nguồn và grain phù hợp.

### 4.2. Sheet Check: những mã cần đối chiếu

Chuyển danh sách này thành Excel Table `tblCheck` với cột `code`, `sales_net_vnd`; các số đều là VND đã được xác minh ở phía bán hàng cho kỳ tương ứng.

| code | sales_net_vnd (VND) | Mục đích thử |
|---|---:|---|
| PAY-101 | 250.000 | Khớp số dương |
| PAY-102 | 0 | Khớp **số 0 thực** |
| PAY-103 | 45.000 | Khóa có mặt nhưng giá trị Ledger chưa sẵn sàng |
| PAY-104 | −50.000 | Khớp số âm |
| PAY-105 | 120.000 | Khóa bị trùng ở Ledger |
| PAY-106 | 75.000 | Có mã nhưng **lệch số tiền** |
| PAY-999 | 0 | **Mã không tồn tại ở Ledger**, dù phía bán hàng bằng 0 |

Mỗi bảng có mức hạt/định nghĩa riêng. **Không lấy tổng hai bảng trừ nhau ngay** vì bảng Ledger có mã lặp và thiếu giá trị; bảng Check có mã PAY-999 không có đối ứng.

### 4.3. Đáp án trạng thái độc lập

| code | Số dòng khớp ở Ledger | Kết luận tồn tại | Giá trị Ledger có thể sử dụng? |
|---|---:|---|---|
| PAY-101 | 1 | `PRESENT_NONZERO` | 250.000 |
| PAY-102 | 1 | **`PRESENT_ZERO`** | **0** |
| PAY-103 | 1 | `PENDING` | Chưa có |
| PAY-104 | 1 | `PRESENT_NONZERO` | −50.000 |
| PAY-105 | **2** | `DUPLICATE` | **Chưa chọn** |
| PAY-106 | 1 | `PRESENT_NONZERO` | 80.000 |
| PAY-999 | **0** | **`NOT_FOUND`** | **Không có** |

**Điểm phân biệt quan trọng:** PAY-102 có `match_count = 1`, `net_vnd = 0`; PAY-999 có `match_count = 0`, không được phép coi là số 0 từ Ledger. Trên màn hình tổng hợp, trạng thái của hai dòng này phải khác nhau.

## 5. Vì sao các công thức “chống lỗi” thông dụng dễ làm sai?

### 5.1. IFERROR biến mọi lỗi thành 0

~~~excel
=IFERROR(XLOOKUP(A2,tblLedger[code],tblLedger[net_vnd]),0)
~~~

**Vấn đề:** khi mã không tồn tại, `XLOOKUP` thường trả `#N/A`, nhưng `IFERROR(...,0)` biến nó thành **0**. `IFERROR` còn che **những lỗi khác** như lỗi nguồn, lỗi kiểu hoặc công thức sai. Không nên dùng số 0 làm giá trị thay thế mặc định cho đối soát.

Tương tự, công thức:

~~~excel
=IFNA(XLOOKUP(A2,tblLedger[code],tblLedger[net_vnd]),0)
~~~

chỉ xử lý lỗi `#N/A` nhưng **vẫn** biến “không tìm thấy” thành 0. `IFNA` hữu ích hơn `IFERROR` khi muốn chỉ xử lý một loại lỗi, nhưng **giá trị thay thế vẫn phải phù hợp nghiệp vụ**.

### 5.2. Đối số if_not_found của XLOOKUP

~~~excel
=XLOOKUP(A2,tblLedger[code],tblLedger[net_vnd],0,0)
~~~

Đối số thứ tư là `if_not_found`, ở đây chính là **số 0**. Nó sẽ khiến PAY-999 không phân biệt được với PAY-102 về mặt giá trị. Thay bằng nhãn hoặc lỗi rõ:

~~~excel
=XLOOKUP(A2,tblLedger[code],tblLedger[net_vnd],"NOT_FOUND",0)
~~~

hoặc:

~~~excel
=XLOOKUP(A2,tblLedger[code],tblLedger[net_vnd],NA(),0)
~~~

Đối số thứ năm `0` là **khớp chính xác** (*exact match*), không phải mốc trả về khi thiếu. Trong XLOOKUP, khớp chính xác vốn là mặc định, nhưng viết `0` giúp người đọc thấy ý định.

**Giới hạn còn lại:** XLOOKUP lấy **một** dòng khớp (mặc định là lần xuất hiện đầu tiên); với PAY-105 nó có thể lấy 120.000 và bỏ qua 130.000. Nó cũng có thể hiển thị **0 cho ô nguồn trống thực sự**, nên chỉ đổi `if_not_found` **chưa đủ** để phân biệt `PENDING` với `PRESENT_ZERO`.

### 5.3. VLOOKUP và INDEX/MATCH cũng cần quy tắc

~~~excel
=IFNA(VLOOKUP(A2,Ledger!$A$2:$B$8,2,FALSE),"NOT_FOUND")
~~~

- `FALSE` yêu cầu **khớp chính xác**. Không bỏ trống đối số cuối rồi vô tình dùng chế độ gần đúng.
- `VLOOKUP` ở ví dụ tìm trong cột đầu `Ledger!A` và trả cột thứ hai `Ledger!B`; vị trí và số cột phải đúng.
- Với cùng khóa trùng, `VLOOKUP` cũng không xác nhận được tính duy nhất.

~~~excel
=IFNA(INDEX(Ledger!$B$2:$B$8,MATCH(A2,Ledger!$A$2:$A$8,0)),"NOT_FOUND")
~~~

- `MATCH(...,0)` tìm **khớp chính xác**.
- `INDEX` lấy phần tử ở vị trí được tìm thấy.
- Cả hai phương pháp không thay thế kiểm tra **mã tồn tại đúng một lần** và **giá trị có hợp lệ không**.

Các công thức này dùng khi cần tương thích với phiên bản Excel chưa hỗ trợ `XLOOKUP`/`XMATCH`. Trong môi trường có XLOOKUP, thường ưu tiên nó vì không yêu cầu cột tra phải nằm bên trái cột trả kết quả, nhưng không vì thế mà bỏ kiểm tra chất lượng.

## 6. Quy trình đáng tin: kiểm tra số lần khớp trước, lấy số tiền sau

**Không bắt đầu bằng tiền trả về.** Bắt đầu bằng số lần khóa xuất hiện trong nguồn đã chọn.

### 6.1. Cột match_count

Trong Table `tblCheck`, thêm cột `match_count` và nhập vào ô đầu tiên của cột:

~~~excel
=COUNTIF(tblLedger[code],[@code])
~~~

Excel Table thường tự điền cùng công thức cho các dòng còn lại. Kết quả cho bộ mẫu là **1, 1, 1, 1, 2, 1, 0** tương ứng thứ tự mã ở `tblCheck`.

Quy ước xử lý:

- `match_count=0`: trả `NOT_FOUND`.
- `match_count=1`: được phép đi tiếp tới kiểm tra giá trị.
- `match_count>1`: trả `DUPLICATE` và **chưa dùng** số tiền để kết luận khớp.

**Lưu ý kỹ thuật:** `COUNTIF` thường so khớp văn bản không phân biệt chữ hoa/thường; dấu `*` và `?` trong tiêu chí có ý nghĩa ký tự đại diện. Nếu khóa thật có wildcard, khác biệt hoa/thường mang ý nghĩa nghiệp vụ hoặc có nhiều kiểu ID, cần chuẩn hóa/thoát wildcard hoặc dùng cơ chế so khóa chặt chẽ hơn; không tự coi `COUNTIF` là phép so sánh nhị phân tuyệt đối.

### 6.2. Kiểm tra trạng thái của số tiền ở bảng nguồn

Trong `tblLedger`, thêm cột `amount_quality`:

~~~excel
=IF(
    [@value_state]="VERIFIED",
    IFERROR(IF(ISNUMBER([@net_vnd]),"VALID","INVALID_AMOUNT"),"INVALID_AMOUNT"),
    IF(
        [@value_state]="PENDING",
        IF(ISBLANK([@net_vnd]),"PENDING","PENDING_NOT_BLANK"),
        "INVALID_STATE"
    )
)
~~~

Giải thích:

- `VERIFIED` phải có số **thực sự kiểu số**. Số 0 và số âm hợp lệ theo ví dụ đều cho `VALID`.
- `VERIFIED` nhưng tiền trống/văn bản/lỗi là `INVALID_AMOUNT`, không phải `PRESENT_ZERO`. `IFERROR` tại đây **chuyển lỗi tính toán sang nhãn lỗi rõ ràng**, không biến chúng thành 0 hay đánh dấu đã khớp.
- `PENDING` phải có ô tiền thực sự trống, cho `PENDING`; nếu có giá trị, cần kiểm tra trạng thái chưa khớp dữ liệu.
- Một ô **có công thức trả chuỗi rỗng `""`** không giống ô trống thật: `ISBLANK` thường trả `FALSE`. Nếu nguồn dùng `""` làm ký hiệu thiếu, phải chuẩn hóa trạng thái ở bước nạp dữ liệu, không dựa riêng vào mắt nhìn thấy ô trắng.

Quy tắc `PENDING` với ô tiền trống là **quy ước của ví dụ**, không phải chuẩn cho mọi nguồn. Nguồn thực có thể gửi mã trạng thái khác; điều quan trọng là có **trạng thái dữ liệu riêng**, không suy diễn từ một ô hiển thị 0.

### 6.3. Cột lookup_status

Trong `tblCheck`, sau khi đã có `match_count` và `tblLedger[amount_quality]`, thêm cột `lookup_status`:

~~~excel
=LET(
    k,[@code],
    n,[@match_count],
    IF(
        n=0,"NOT_FOUND",
        IF(
            n>1,"DUPLICATE",
            LET(
                p,XMATCH(k,tblLedger[code],0),
                q,INDEX(tblLedger[amount_quality],p),
                v,INDEX(tblLedger[net_vnd],p),
                IF(
                    q<>"VALID",q,
                    IF(v=0,"PRESENT_ZERO","PRESENT_NONZERO")
                )
            )
        )
    )
)
~~~

Ở đây:

- `n=0` được xử lý **trước** khi gọi `XMATCH`, tránh tra mã không tồn tại.
- `n>1` dừng tại `DUPLICATE`, không mặc định chọn dòng đầu.
- Khi `n=1`, `XMATCH(...,0)` tìm đúng vị trí của mã trong bảng nguồn.
- `q` xác nhận tiền **hợp lệ về loại và trạng thái**; chỉ sau đó mới so giá trị bằng 0.

Kết quả `lookup_status`: PAY-101 `PRESENT_NONZERO`; PAY-102 `PRESENT_ZERO`; PAY-103 `PENDING`; PAY-104 `PRESENT_NONZERO`; PAY-105 `DUPLICATE`; PAY-106 `PRESENT_NONZERO`; PAY-999 `NOT_FOUND`.

**Tính năng:** `LET`, `XMATCH` và structured references có ở những phiên bản Excel hiện đại (như Microsoft 365, Excel 2021 trở lên đối với LET/XMATCH); nếu tổ chức dùng phiên bản cũ, giữ **các bước logic như trên** nhưng triển khai bằng cột phụ, `MATCH(...,0)` và `INDEX`. Ngôn ngữ Excel và cài đặt vùng có thể yêu cầu **dấu chấm phẩy `;` thay cho dấu phẩy `,`** giữa các đối số; không thay dấu phân cách trong literal mã hoặc tên Table.

### 6.4. Cột matched_amount: chỉ trả số khi đủ điều kiện

Thêm cột `matched_amount` trong `tblCheck`:

~~~excel
=IF(
    OR([@lookup_status]="PRESENT_ZERO",[@lookup_status]="PRESENT_NONZERO"),
    XLOOKUP([@code],tblLedger[code],tblLedger[net_vnd],NA(),0),
    ""
)
~~~

Ô `matched_amount` của PAY-102 là **số 0** (kiểu số). Với PAY-103, PAY-105 và PAY-999, ô được thiết kế **không có số được phép sử dụng**; công thức trả chuỗi rỗng để dễ trình bày.

**Quan trọng:** Chuỗi `""` trong `matched_amount` chỉ là **cách hiển thị của cột này**, không thay thế `lookup_status`. Khi tổng hợp hoặc xuất sang hệ BI, phải đưa cả trạng thái và chỉ lấy dòng hợp lệ; không được thay chuỗi rỗng bằng số 0 để tính thành công đối soát.

### 6.5. Cột variance_vnd và review_status

Thêm `variance_vnd`, định nghĩa **Ledger − Sales**:

~~~excel
=IF(
    OR([@lookup_status]="PRESENT_ZERO",[@lookup_status]="PRESENT_NONZERO"),
    [@matched_amount]-[@sales_net_vnd],
    ""
)
~~~

Thêm `review_status` để người nhận báo cáo phân biệt khớp số 0 và khớp khác 0:

~~~excel
=IF(
    OR([@lookup_status]="PRESENT_ZERO",[@lookup_status]="PRESENT_NONZERO"),
    IF(
        [@variance_vnd]=0,
        IF([@lookup_status]="PRESENT_ZERO","MATCH_ZERO","MATCH"),
        "DIFFERENCE"
    ),
    [@lookup_status]
)
~~~

Bước này giả định `tblCheck[sales_net_vnd]` đã được xác nhận là số hợp lệ theo cùng đồng tiền và kỳ. Nếu giá trị Sales thiếu hoặc là văn bản, phải có bước chất lượng dữ liệu riêng trước khi trừ; một ô trống bên Sales **không được phép bị Excel diễn giải là 0** rồi ghi `MATCH_ZERO`.

## 7. Đọc kết quả: số 0 thật không được “thất lạc” trong ngoại lệ

Sau khi chạy các công thức, đầu ra mong đợi:

| code | match_count | lookup_status | matched_amount (VND) | variance_vnd (VND) | review_status |
|---|---:|---|---:|---:|---|
| PAY-101 | 1 | PRESENT_NONZERO | 250.000 | 0 | **MATCH** |
| PAY-102 | 1 | **PRESENT_ZERO** | **0** | 0 | **MATCH_ZERO** |
| PAY-103 | 1 | PENDING | *(không tính)* | *(không tính)* | **PENDING** |
| PAY-104 | 1 | PRESENT_NONZERO | −50.000 | 0 | **MATCH** |
| PAY-105 | 2 | DUPLICATE | *(không tính)* | *(không tính)* | **DUPLICATE** |
| PAY-106 | 1 | PRESENT_NONZERO | 80.000 | **+5.000** | **DIFFERENCE** |
| PAY-999 | 0 | NOT_FOUND | *(không tính)* | *(không tính)* | **NOT_FOUND** |

**Không được đếm PAY-102 là mã thiếu**, dù `matched_amount=0`. **Không được đếm PAY-999 là đã khớp**, dù `sales_net_vnd=0`. Trạng thái `MATCH_ZERO` phải là kết quả của **khóa tồn tại đúng một lần, nguồn xác minh tiền bằng 0 và phía Sales cũng bằng 0**.

### 7.1. Tổng đối soát trên cùng một tập mã hợp lệ

Chỉ bốn mã có `lookup_status` là `PRESENT_ZERO` hoặc `PRESENT_NONZERO`: PAY-101, PAY-102, PAY-104, PAY-106.

\[
\text{Ledger đủ điều kiện}=250000+0-50000+80000=\boxed{280000\ \text{VND}}
\]

\[
\text{Sales cùng tập mã}=250000+0-50000+75000=\boxed{275000\ \text{VND}}
\]

\[
\text{Chênh lệch}=280000-275000=\boxed{+5000\ \text{VND}}
\]

Tổng này cố ý **chưa bao gồm** PAY-103 (chưa có số xác minh), PAY-105 (khóa trùng) và PAY-999 (mã không tìm thấy). Không được gọi nó là “tổng toàn bộ hệ thống”: đó là **tổng các mã đủ điều kiện đối soát tại snapshot và quy tắc của bài**.

Nếu dùng Excel Table, một cách tính trên tập trạng thái hợp lệ:

~~~excel
=SUMIFS(tblCheck[matched_amount],tblCheck[lookup_status],"PRESENT_*")
~~~

và:

~~~excel
=SUMIFS(tblCheck[sales_net_vnd],tblCheck[lookup_status],"PRESENT_*")
~~~

Kết quả lần lượt **280.000** và **275.000 VND**. Mẫu tìm `"PRESENT_*"` chỉ phù hợp khi hai trạng thái hợp lệ được đặt tên theo quy ước nêu ở trên. Trong hệ thống thật có thể dùng cột `is_reconciliable` kiểu Boolean đã được chuẩn hóa, tránh lệ thuộc vào chuỗi tiền tố.

### 7.2. Đếm trạng thái để theo dõi chất lượng

| Trạng thái review | Số mã |
|---|---:|
| MATCH | 2 |
| MATCH_ZERO | 1 |
| DIFFERENCE | 1 |
| PENDING | 1 |
| DUPLICATE | 1 |
| NOT_FOUND | 1 |
| **Tổng** | **7** |

Tập `MATCH` + `MATCH_ZERO` có **3 mã khớp**, nhưng chỉ **4 mã đủ điều kiện** để so tiền; một trong bốn có chênh 5.000 VND. Đừng dùng tỷ lệ “số mã đã xử lý/7” nếu chưa thống nhất cách tính trạng thái chờ, trùng và không tìm thấy.

## 8. Ô trống, số 0, chuỗi "0" và lỗi Excel có thể trông giống nhau

### 8.1. Bốn trường hợp cần phân biệt

| Nội dung tại ô Ledger | Tính chất | Cách xử lý gợi ý |
|---|---|---|
| `0` dạng số, `VERIFIED` | Giá trị 0 hợp lệ | `PRESENT_ZERO` |
| Ô **trống thật** và `PENDING` | Chưa có số xác minh | `PENDING` |
| Công thức `=""` trong ô tiền | Có công thức trả chuỗi rỗng; không phải ô trống thật | Kiểm tra quy tắc nguồn, không coi là tiền 0 |
| Chuỗi văn bản `"0"` | Trông giống số 0 nhưng sai kiểu dữ liệu | Chuẩn hóa kiểu trước khi xét hợp lệ |

Khi tra cứu tới một **ô trống**, một số phép tham chiếu/tra cứu của Excel có thể cho kết quả hiển thị là **0**. Điều này không làm mã trở thành `NOT_FOUND`; nó chỉ cho thấy **không thể suy trạng thái nguồn từ giá trị số đang hiển thị**. Mã vẫn có thể đã khớp, nhưng giá trị cần kiểm tra riêng.

`ISBLANK(reference)` xác định ô **thực sự không chứa gì**; ô có công thức trả `""` **không** thỏa `ISBLANK`. `ISNUMBER(reference)` chỉ xác nhận kiểu số, **không tự xác nhận tính hợp lệ nghiệp vụ**. Với nguồn phức tạp, nên lưu **cờ có/không có giá trị, trạng thái xác minh, thời điểm hiệu lực** ở bảng dữ liệu và đối soát trước khi sử dụng.

### 8.2. Lỗi Excel không phải giá trị kinh doanh

- `#N/A`: thường báo thiếu kết quả tra cứu; cũng có thể là một ô nguồn có lỗi `#N/A`. **Cần phân biệt nguồn lỗi với không tìm thấy** bằng `match_count`.
- `#VALUE!`: công thức hoặc dữ liệu sai kiểu, không phải 0.
- `#REF!`: tham chiếu bị hỏng, không phải mã không tồn tại.
- `#SPILL!`: vùng tràn bị chặn với công thức mảng động, không phải tiền âm/dương.
- `#CALC!`: lỗi tính toán của các công thức mảng trong một số phiên bản Excel.

Không dùng `IFERROR(...,0)` để dập mọi lỗi này. Trường hợp phải có một giá trị thay thế để báo cáo hiển thị, hãy giữ **cột trạng thái nguồn và cờ lỗi** riêng; không công bố số thay thế như số liệu đã kiểm định.

## 9. Khóa trùng, khóa ghép và bẫy "lấy dòng đầu"

### 9.1. Vì sao lấy dòng đầu chưa đủ?

`XLOOKUP("PAY-105",tblLedger[code],tblLedger[net_vnd])` có thể trả **120.000** do đó là dòng PAY-105 đầu tiên. Nhưng bảng còn **130.000** ở một dòng khác. Một phép tra cứu thành công về cú pháp **không chứng minh kết quả là bản ghi đúng**.

Trước khi dùng `XLOOKUP` cho một bảng dự kiến 1 dòng/mã, hãy kiểm tra:

~~~excel
=COUNTIF(tblLedger[code],[@code])
~~~

Tại PAY-105, kết quả là **2**. Không dùng `SUMIF` để tự cộng hai dòng nếu chưa biết chúng là **hai khoản thanh toán hợp lệ** hay **hai bản cập nhật của cùng một khoản**. Cũng không xóa trùng bằng một `Remove Duplicates` tùy ý làm mất lịch sử.

### 9.2. Có thể cần khóa ghép thay vì khóa đơn

Nếu cùng mã `PAY-105` tồn tại tại kỳ **2026-11** và **2026-12** là hợp lệ, bảng nguồn có thể cần cả `code` lẫn `report_month`. Kiểm tra đúng hạt:

~~~excel
=COUNTIFS(
    tblLedger[code],[@code],
    tblLedger[report_month],[@report_month]
)
~~~

Công thức này là **mẫu cho bảng đã bổ sung cột `report_month`**, không áp trực tiếp vào bảng mẫu mục 4 vốn chưa có cột ấy.

Nếu một khóa còn phụ thuộc `source_system` hoặc `tenant_id`, thêm đúng trường vào điều kiện. Chỉ sau khi xác định số dòng khớp trong **phạm vi thích hợp** mới chọn bản ghi, xử lý lịch sử hoặc kết luận lỗi trùng.

### 9.3. Khi trùng là lịch sử phiên bản

Nguồn có thể lưu nhiều bản ghi của cùng một mã với `updated_at`, `version` hoặc `valid_from/valid_to`. Nếu nghiệp vụ yêu cầu phiên bản có hiệu lực tại điểm cắt, phải:

1. Chọn đúng kỳ, tenant và hệ thống nguồn.
2. Chọn phiên bản theo quy tắc **hiệu lực và ưu tiên được phê duyệt**, có thứ tự xử lý hòa điểm.
3. Kiểm tra chỉ còn một bản ghi hợp lệ trên mỗi khóa.
4. Giữ dấu vết `source_row_id`, phiên bản và lý do chọn.

Không áp dụng `XLOOKUP` trên dữ liệu lịch sử thô rồi xem “dòng đầu tiên” là phiên bản chính thức.

## 10. Chuẩn hóa mã trước khi kết luận NOT_FOUND

Một mã có thể tồn tại trong nghiệp vụ nhưng không được tìm thấy do **định dạng**:

| Tình huống | Ví dụ | Cách kiểm tra |
|---|---|---|
| Số 0 đầu | `"0007"` khác số `7` khi ID được định nghĩa là chuỗi | Lưu ID kiểu **text** ngay khi nhập; không dùng VALUE để bỏ số 0 |
| Khoảng trắng | `"PAY-101 "` có khoảng trắng cuối | Kiểm tra ký tự ẩn, chuẩn hóa theo quy tắc; `TRIM` chỉ xử lý một số loại khoảng trắng |
| Khoảng trắng không ngắt | Dữ liệu sao chép chứa `CHAR(160)` | Cân nhắc `SUBSTITUTE(text,CHAR(160)," ")` trước khi `TRIM` |
| Hoa/thường | `pay-101` và `PAY-101` | Xác nhận ID có phân biệt hoa/thường; `COUNTIF/XMATCH` thường không phân biệt |
| Ký tự đại diện | `PAY*01`, `PAY?01` là mã thực | `COUNTIF` diễn giải `*`/`?` như wildcard nếu chưa thoát |
| Kiểu số/text | Bên A có ID số, bên B là chuỗi | Chuẩn hóa kiểu **theo định nghĩa mã**, không ép mọi mã thành số |
| Trùng namespace | `PAY-001` xuất hiện ở hai hệ thống | Tra thêm `source_system` hoặc `tenant_id` |
| Khác kỳ | Mã có trong tháng trước nhưng không có ở tháng hiện tại | Trả `NOT_FOUND_IN_SCOPE`; không lấy kỳ khác để lấp thiếu |

**Đừng chuẩn hóa một cách phá hủy khóa.** Nếu hệ thống định nghĩa `"0007"` và `"7"` là hai mã khác nhau, phép chuyển cả hai thành số 7 sẽ tạo **trùng giả**. Nếu thực tế doanh nghiệp quy định chúng là cùng một mã, việc chuẩn hóa phải có đặc tả và cột raw_id để truy vết.

Ví dụ làm sạch chuỗi mã với khoảng trắng thông thường/không ngắt (chỉ áp dụng khi nghiệp vụ cho phép loại bỏ khoảng trắng ngoài):

~~~excel
=TRIM(SUBSTITUTE(A2,CHAR(160)," "))
~~~

`TRIM` không giải quyết mọi ký tự Unicode ẩn và không tự biết quy tắc ID. Khi số lượng mã lớn, nên làm sạch tập trung bằng Power Query/nguồn dữ liệu rồi dùng **khóa chuẩn và khóa gốc** song song để điều tra.

## 11. Đối chiếu hai chiều: không chỉ nhìn từ danh sách Check

Ví dụ đang thực hiện **Check → Ledger**: mã nào phía Sales không tìm thấy ở Ledger? Nhưng một hệ thống BI cần kiểm tra cả **Ledger → Check**: Ledger có khoản nào không có mã tương ứng trong Sales?

Một bảng đối soát hai chiều nên có:

1. `source_system` và `snapshot_id` của hai nguồn.
2. Khóa đã chuẩn hóa và khóa gốc.
3. `match_count` từ Check sang Ledger và ngược lại.
4. Trạng thái tiền của cả hai nguồn.
5. Số tiền chênh lệch **chỉ khi cả hai phía hợp lệ và đúng hạt**.
6. Nhãn nguyên nhân hoặc người xử lý ngoại lệ.

Trong bộ mẫu, Ledger có đúng các mã từ PAY-101 tới PAY-106; phía Check có thêm **PAY-999**. Hai dòng PAY-105 ở Ledger cần điều tra **dù Check có đúng một dòng PAY-105**. Không dùng tổng số mã duy nhất của hai nguồn bằng nhau làm bằng chứng mọi khóa đã khớp.

### 11.1. Bảng tổng hợp nên hiện cả chất lượng lẫn tiền

Một giao diện theo dõi đối soát nên gồm:

| Chỉ số | Kết quả ví dụ |
|---|---:|
| Mã yêu cầu đối chiếu | 7 |
| Mã Ledger khớp đúng một dòng, số tiền hợp lệ | 4 |
| Mã khớp số tiền (gồm một mã bằng 0) | 3 |
| Mã lệch số tiền | 1 |
| Mã chờ giá trị | 1 |
| Mã có nhiều dòng nguồn | 1 |
| Mã không tìm thấy | 1 |
| Tổng tiền Ledger trên tập đủ điều kiện | 280.000 VND |
| Tổng tiền Sales trên cùng tập | 275.000 VND |
| Chênh lệch Ledger − Sales | +5.000 VND |

Đừng gộp `NOT_FOUND` với `PRESENT_ZERO` chỉ để các số cộng được trong một ô. **Số lượng ngoại lệ là KPI chất lượng dữ liệu khác với số tiền.**

### 11.2. Kiểm tra tổng theo phạm vi tương đương

Nếu lấy tổng toàn bộ bảy dòng của `tblLedger` có tiền số (bỏ ô trống), tổng thô là:

\[
250000+0-50000+120000+130000+80000=530000\ \text{VND}
\]

Tổng của bảy giá trị Sales trong `tblCheck` là:

\[
250000+0+45000-50000+120000+75000+0=440000\ \text{VND}
\]

Chênh thô **90.000 VND** không phải một “lỗi 90.000” đã xác minh: dữ liệu Ledger chứa **hai dòng PAY-105**, và Sales chứa khoản chưa có số Ledger cùng mã không tìm thấy. Sau khi giới hạn về **bốn khóa hợp lệ duy nhất**, chênh cần điều tra là **+5.000 VND**. Các ngoại lệ khác vẫn phải xử lý **riêng**, không được biến mất vì đã loại khỏi tổng.

## 12. Khi dùng Power Query và các công cụ BI khác

### 12.1. Power Query: giữ null khác 0

Trong Power Query, quy trình khuyến nghị:

1. Nhập hai bảng, gắn kiểu cho `code` là **text**, cho tiền là **number/decimal/currency phù hợp** và giữ `null` khi nguồn thực sự thiếu.
2. Kiểm tra tính duy nhất của khóa theo scope; `Group By` đếm số dòng mỗi khóa.
3. Dùng **Left Outer Merge** từ danh sách cần đối chiếu sang bảng Ledger đã kiểm tra, mở rộng cột có kiểm soát và đếm dòng trước/sau.
4. Gắn cờ **có dòng match** dựa trên khóa/ID nguồn, **không dựa trên việc cột tiền bằng 0 hoặc null**.
5. Tách `NOT_FOUND`, `PRESENT_ZERO`, `PENDING`, `DUPLICATE`, `DIFFERENCE`; nếu mở rộng Merge làm tăng dòng, đó là dấu hiệu cần kiểm tra cardinality.
6. Đối soát kết quả và lưu snapshot/quy tắc chuyển đổi trước khi Load sang Excel hoặc Data Model.

Trong Power Query, `null` và **0** là hai giá trị khác nhau. **Không áp dụng Replace Values: null → 0** trên cột tiền trước khi xác minh ý nghĩa của null. Tương tự, Merge trả một bảng liên kết trống khác với bảng liên kết có một dòng nhưng `net_vnd=null`.

### 12.2. Power BI, Tableau và Looker

| Công cụ | Cách tiếp cận | Kiểm tra |
|---|---|---|
| **Power BI** | Tạo bảng đối soát đã phân loại ở nguồn/Power Query; semantic model có measure đếm từng trạng thái và tổng tiền của dòng đủ điều kiện | DAX `BLANK()` và số 0 không được tự gom chung; RLS, drill/export không lộ mã ngoài quyền |
| **Tableau** | Kết nối dữ liệu đã chuẩn hóa và có cờ tồn tại/quality; hiển thị `NOT_FOUND` khác `ZERO` bằng nhãn | Lọc `NULL` không làm mất toàn bộ ngoại lệ; JOIN/relationship không nhân dòng |
| **Looker** | Dùng view/Explore có khóa và measure được chứng nhận, trường trạng thái riêng và điều kiện lọc để tính KPI đối soát | Định nghĩa `relationship`, `primary_key` đúng grain; null/zero/duplicate không bị measure che giấu |
| **Excel** | XLOOKUP hoặc INDEX/MATCH + kiểm tra số lần khớp + quy tắc giá trị, Table và tổng đối soát | Công thức không trượt dải, dữ liệu nguồn cập nhật và trạng thái vẫn rõ khi xuất bảng |

Không khẳng định cùng một công thức Excel tự chạy được trong DAX, Tableau calculated fields hay LookML. **Định nghĩa trạng thái và đáp án đối soát** mới là thứ phải thống nhất giữa các nền tảng; triển khai kỹ thuật tùy hệ thống.

### 12.3. Khi snapshot thay đổi

Giá trị PAY-103 có thể chuyển từ `PENDING` sang số 0 hoặc số dương sau khi dữ liệu đến; PAY-999 có thể xuất hiện ở Ledger ngày hôm sau. Vì vậy trạng thái đối soát **phụ thuộc snapshot**. Một báo cáo phát hành phải lưu:

- Snapshot và thời điểm tải **của cả hai phía**.
- Phiên bản quy tắc chuẩn hóa mã, chọn bản ghi và kiểm tra giá trị.
- Tổng và số dòng theo trạng thái tại thời điểm phát hành.
- Bản ghi ngoại lệ, người xử lý và trạng thái điều tra.

Không ghi đè lịch sử `NOT_FOUND` chỉ vì bản dữ liệu mới đã có mã, nếu cần tái lập quyết định trước đó. Có thể dùng `current_status` để phản ánh hiện tại và lưu `status_history` phục vụ kiểm toán.

## 13. Thiết kế báo cáo ngoại lệ có thể hành động

Một danh sách lỗi hữu ích không chỉ ghi **“0”** hoặc **“N/A”**. Gợi ý cột:

| Trường | Vì sao cần? |
|---|---|
| `code_raw`, `code_normalized` | Điều tra lỗi mã, số 0 đầu và khoảng trắng |
| `source_system`, `period`, `snapshot_id` | Xác định đúng phạm vi đối chiếu |
| `match_count`, `lookup_status` | Phân biệt không tồn tại, có 0, trùng và thiếu tiền |
| `sales_net_vnd`, `ledger_net_vnd`, `variance_vnd` | Chỉ tính chênh khi hai phía hợp lệ |
| `reason_code`, `owner`, `detected_at` | Phân công tra cứu nguồn và xử lý |
| `resolution_status`, `resolved_at` | Theo dõi đã xác minh, sửa nguồn hay đang chờ |
| `rule_version` | Tái lập kết quả khi quy tắc tra cứu thay đổi |

Ví dụ: PAY-999 (`NOT_FOUND`) cần kiểm tra giao dịch đã phát sinh ở Sales nhưng chưa được chuyển tới Ledger. PAY-102 (`MATCH_ZERO`) **không cần escalated như mã thiếu** chỉ vì tiền bằng 0, trừ khi nghiệp vụ có một quy tắc riêng cấm hoặc yêu cầu duyệt số 0.

**Cảnh báo riêng:** nếu nguồn vốn phải có 0 mà nguồn thực tế gửi trống, đó là **lỗi chất lượng dữ liệu**, không được người lập báo cáo tự thay bằng 0 để đóng ngoại lệ.

## 14. Bộ tiêu chí nghiệm thu

Các ca dưới đây dùng bảng giả lập mục 4 và 7. Trước khi chạy, xác nhận các cột `code` là text và hai bảng sử dụng đúng snapshot:

| AC | Thao tác/đầu vào | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Tra PAY-102, `net_vnd=0`, `VERIFIED` | `match_count=1`, `PRESENT_ZERO`, `matched_amount=0`, `MATCH_ZERO` |
| **AC-02** | Tra PAY-999 trong Ledger | `match_count=0`, `NOT_FOUND`; không hiển thị như giá trị Ledger 0 |
| **AC-03** | Tra PAY-103 có mã nhưng `PENDING` và ô tiền trống | `match_count=1`, `PENDING`; không gán `PRESENT_ZERO` |
| **AC-04** | Tra PAY-104 có tiền âm `−50.000` và đúng với Sales | `PRESENT_NONZERO`, số âm được giữ nguyên, `MATCH` |
| **AC-05** | Tra PAY-105 có hai dòng Ledger | `match_count=2`, `DUPLICATE`; không chọn 120.000 hoặc 130.000 làm số chính thức |
| **AC-06** | Tra PAY-106 có Ledger 80.000 và Sales 75.000 | `DIFFERENCE`, `variance_vnd=+5.000` theo quy tắc Ledger − Sales |
| **AC-07** | Tính tổng trên bốn khóa đơn nhất có tiền hợp lệ | Ledger **280.000**, Sales **275.000**, chênh **+5.000 VND** |
| **AC-08** | Đếm trạng thái review của bảy mã | MATCH **2**, MATCH_ZERO **1**, DIFFERENCE **1**, PENDING **1**, DUPLICATE **1**, NOT_FOUND **1** |
| **AC-09** | Thay tiền PAY-102 từ 0 thành 10.000 và giữ Sales bằng 0 | Mã vẫn tồn tại, đổi sang `PRESENT_NONZERO`; chênh thành **+10.000**, không thành `NOT_FOUND` |
| **AC-10** | Xóa mã PAY-102 khỏi Ledger và chạy trên snapshot thử | `NOT_FOUND`; không kế thừa trạng thái `MATCH_ZERO` của snapshot trước |
| **AC-11** | Để `value_state=VERIFIED` nhưng `net_vnd` là ô trống hoặc văn bản `"0"` | `INVALID_AMOUNT`; không chấp nhận là số 0 hợp lệ |
| **AC-12** | Thêm hai hàng cùng mã vào Ledger, kiểm tra row count sau Merge | Phát hiện tăng dòng/khóa trùng; không phát hành tổng cộng trùng |
| **AC-13** | Thêm mã có số 0 đầu và mã chứa wildcard `*` | Không tự mất số 0 đầu; kiểm tra cơ chế khớp chính xác theo đặc tả, không dùng COUNTIF sai nghĩa |
| **AC-14** | Mã giống nhau nhưng ở hai kỳ khác nhau trong bảng mở rộng | Khóa ghép kỳ+mã phân loại đúng; không tự coi là trùng nếu hai kỳ hợp lệ |
| **AC-15** | Làm mới nguồn mới hơn nhưng chưa nhận dữ liệu PAY-999 | Hiển thị mốc dữ liệu, trạng thái nguồn và tồn đọng; không tự ép tiền 0 để đóng sự cố |
| **AC-16** | Truy cập bằng người dùng chỉ có quyền một cửa hàng | Không lộ mã/tiền cửa hàng khác qua bảng, tổng, tooltip, export hoặc drill |
| **AC-17** | Chạy lại cùng snapshot, cùng quy tắc, cùng quyền | `match_count`, trạng thái và chênh lệch **không đổi**; có mã phiên bản và bằng chứng |

Ghi bằng chứng cho từng AC: **mã nguồn, dữ liệu thử, kiểu khóa, trạng thái tiền, kỳ, snapshot, công thức, kết quả mong đợi, kết quả thực tế, PASS/FAIL/BLOCKED**. Nếu các kiểm thử về `NOT_FOUND` và `PRESENT_ZERO` chưa đạt, chưa được công bố tỷ lệ đối soát thành công.

## 15. Bài tập độc lập: đối chiếu hóa đơn phải trả

**Đề bài riêng**, không cộng số với PAY-101…PAY-999. Nhóm kế toán cần đối chiếu một danh sách hóa đơn giữa `tblInvoiceLedger` và `tblInvoiceCheck`. Cả hai đã được giới hạn về **cùng kỳ, cùng tiền tệ VND, một snapshot nguồn**; kỳ vọng mỗi mã hóa đơn một dòng trong Ledger.

### 15.1. Dữ liệu nguồn

`tblInvoiceLedger`:

| invoice_id | payable_vnd | value_state |
|---|---:|---|
| INV-11 | 300.000 | VERIFIED |
| INV-12 | **0** | VERIFIED |
| INV-13 | *(ô trống)* | PENDING |
| INV-14 | 90.000 | VERIFIED |
| INV-14 | 95.000 | VERIFIED |
| INV-15 | −20.000 | VERIFIED |
| INV-16 | 40.000 | VERIFIED |

`tblInvoiceCheck`:

| invoice_id | expected_vnd |
|---|---:|
| INV-11 | 300.000 |
| INV-12 | 0 |
| INV-13 | 70.000 |
| INV-14 | 90.000 |
| INV-15 | −20.000 |
| INV-16 | 42.000 |
| INV-99 | 0 |

### 15.2. Yêu cầu thực hành

1. Viết công thức đếm số dòng theo `invoice_id` trong Ledger. Xác định mã nào **không tồn tại, có đúng một dòng, bị lặp**.
2. Thiết kế cột `lookup_status`: `NOT_FOUND`, `DUPLICATE`, `PENDING`, `PRESENT_ZERO`, `PRESENT_NONZERO` và `INVALID_AMOUNT` nếu nguồn lỗi.
3. Giải thích vì sao `=IFNA(XLOOKUP(...),0)` không được dùng làm điều kiện duy nhất để tuyên bố một hóa đơn đã đối soát.
4. Chỉ trên những hóa đơn có **một mã hợp lệ, số tiền nguồn đã xác minh**, tính tổng Ledger, tổng Check và chênh **Ledger − Check**.
5. Lập bảng số lượng `MATCH`, `MATCH_ZERO`, `DIFFERENCE`, `PENDING`, `DUPLICATE`, `NOT_FOUND`. Mã nào phải chuyển cho người xử lý ngoại lệ?
6. Viết hai AC: một AC bảo đảm **INV-12 bằng 0 nhưng có thật**, một AC bảo đảm **INV-99 không tồn tại** không bị đếm là khớp vì phía Check cũng bằng 0.

### 15.3. Gợi ý tự đối chiếu

| invoice_id | match_count | lookup_status | Kết luận so tiền |
|---|---:|---|---|
| INV-11 | 1 | PRESENT_NONZERO | MATCH: 300.000 = 300.000 |
| INV-12 | 1 | **PRESENT_ZERO** | **MATCH_ZERO: 0 = 0** |
| INV-13 | 1 | PENDING | Chưa đối soát tiền |
| INV-14 | **2** | DUPLICATE | Không chọn dòng đầu |
| INV-15 | 1 | PRESENT_NONZERO | MATCH: −20.000 = −20.000 |
| INV-16 | 1 | PRESENT_NONZERO | **DIFFERENCE: 40.000 − 42.000 = −2.000** |
| INV-99 | **0** | **NOT_FOUND** | Không có giá trị Ledger |

Tập hợp lệ duy nhất có tiền xác minh gồm **INV-11, INV-12, INV-15, INV-16**:

\[
\text{Ledger}=300000+0-20000+40000=\boxed{320000\ \text{VND}}
\]

\[
\text{Check}=300000+0-20000+42000=\boxed{322000\ \text{VND}}
\]

\[
\text{Chênh lệch}=320000-322000=\boxed{-2000\ \text{VND}}
\]

Số lượng trạng thái cuối: **MATCH 2**, **MATCH_ZERO 1**, **DIFFERENCE 1**, **PENDING 1**, **DUPLICATE 1**, **NOT_FOUND 1**. INV-16 cần điều tra sai khác 2.000 VND; INV-13 cần chờ/kiểm tra nguồn; INV-14 cần giải quyết khóa trùng; INV-99 cần xác minh mã và luồng nhận dữ liệu. INV-12 không được đưa vào danh sách “không tồn tại”.

## 16. Checklist trước khi phát hành báo cáo đối soát

- [ ] Đã định nghĩa **grain**, namespace, khóa và phạm vi snapshot/kỳ cho hai bảng?
- [ ] Có kiểm tra số lần mã khớp **trước** khi lấy tiền hoặc dùng `XLOOKUP`?
- [ ] Không dùng `IFERROR(...,0)`, `IFNA(...,0)` hoặc `if_not_found=0` để gộp `NOT_FOUND` vào số 0?
- [ ] Có cột riêng cho **mã có thật, số 0 được xác minh, giá trị chờ, khóa lặp và dữ liệu lỗi**?
- [ ] Tiền dạng số 0 có thể được phân biệt với ô trống, chuỗi `""` và văn bản `"0"`?
- [ ] `XLOOKUP`/`XMATCH`/`MATCH` dùng chế độ khớp chính xác; `VLOOKUP` dùng `FALSE`?
- [ ] Có phát hiện mã trùng thay vì âm thầm chọn bản ghi đầu tiên hoặc cộng các phiên bản?
- [ ] Đã kiểm tra mã có **số 0 đầu, khoảng trắng, ký tự đại diện, kiểu số/text và phạm vi kỳ**?
- [ ] Có cột chất lượng dữ liệu ở **cả hai phía**, không chỉ Ledger?
- [ ] Chênh lệch chỉ tính khi cả hai mã/giá trị hợp lệ, đúng kỳ, đơn vị và trạng thái?
- [ ] Tổng tiền đối soát có dùng **cùng tập khóa đủ điều kiện**, không trộn tổng thô với tổng đã lọc?
- [ ] Có đếm ngoại lệ `NOT_FOUND`, `DUPLICATE`, `PENDING`, `DIFFERENCE` riêng và chỉ định người xử lý?
- [ ] Thử refresh, nguồn đến muộn, lỗi tiền và khóa trùng không làm thay đổi trạng thái một cách âm thầm?
- [ ] Quyền dữ liệu được kiểm soát tại nguồn/truy vấn, kể cả sheet ẩn, PivotTable, file xuất và dashboard BI?
- [ ] Có thể tái lập số từ ID nguồn, snapshot, công thức, quy tắc chuẩn hóa và bộ tiêu chí nghiệm thu?

**Ghi nhớ:** **Giá trị 0 là dữ liệu; không tìm thấy là trạng thái của phép tra cứu.** Để phân biệt đáng tin cậy, hãy kiểm tra **mã có đúng một bản ghi không**, xác minh **số tiền có thật và hợp lệ không**, rồi mới so sánh tiền. Cách tách trạng thái khỏi số đo giúp báo cáo Excel và các hệ BI tránh biến ngoại lệ thành “khớp 0”, giữ đúng tổng đối soát và cho người phụ trách biết trường hợp nào cần xử lý.
