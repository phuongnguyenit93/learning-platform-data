# Chọn phương án thay thế khi người nhận dùng phiên bản thiếu hàm mảng động

> **Chương:** Mảng động trong Excel  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định những phần của file đang phụ thuộc vào **mảng động (dynamic arrays)** và phiên bản Excel người nhận có thực sự hỗ trợ các hàm đó không.
- Phân biệt lỗi thiếu hàm với lỗi **vùng kết quả bị chặn (spill)**, dữ liệu không khớp và nguồn không thể làm mới.
- Chọn giữa **bản giá trị cố định**, **công thức truyền thống với cột phụ**, **PivotTable**, **Power Query** và mô hình dữ liệu chung dựa trên nhu cầu người nhận.
- Thay những trường hợp thông dụng của `FILTER`, `SORT`, `UNIQUE`, `SEQUENCE` và `XLOOKUP` bằng phương án có thể kiểm chứng.
- Giữ đúng grain, khóa giao dịch, điều kiện lọc, đơn vị tiền và tổng KPI sau khi thay công thức.
- Bàn giao file có **hướng dẫn refresh, mốc dữ liệu, phạm vi hỗ trợ và bộ kiểm thử tương thích**.

## 2. Hiểu đúng vấn đề tương thích

Người lập báo cáo có thể sử dụng Excel hỗ trợ `FILTER`, `SORT`, `UNIQUE` và kết quả tràn nhiều ô từ một công thức. Người nhận lại dùng phiên bản hoặc môi trường Excel không nhận diện các hàm này. File có thể mở được nhưng xuất hiện `#NAME?`, tên hàm có tiền tố `_xlfn.`, hoặc chỉ giữ lại **giá trị được lưu từ lần tính trước**.

Không có một quy tắc “mọi phiên bản Excel đều hỗ trợ giống nhau”. Khả năng sử dụng phụ thuộc **phiên bản, kênh cập nhật, hệ điều hành và ứng dụng web/desktop**. Ngay cả trong môi trường hỗ trợ các hàm mảng động cơ bản, những hàm mới hơn như `VSTACK` hay `MAP` có thể không hiện diện. Do đó, phải kiểm tra **đúng hàm và chức năng** chứ không chỉ hỏi người nhận có Excel hay không.

### 2.1. Mảng động là gì?

Một công thức `FILTER` có thể trả về **4 dòng × 4 cột** khi tìm thấy bốn giao dịch; nếu dữ liệu thay đổi, kết quả có thể tự giãn ra thành năm hoặc sáu dòng. Phần ô kết quả bên ngoài ô công thức chính gọi là **vùng spill**.

Trên Excel cũ, cách thực hiện thường là:

- **Tính ở từng dòng** bằng những công thức riêng và sao chép xuống một vùng định sẵn.
- **Lọc/sắp xếp bằng giao diện** và làm lại khi dữ liệu cập nhật.
- **Tạo PivotTable hoặc Power Query** nếu môi trường người nhận có chức năng và quyền làm mới.
- **Xuất giá trị cố định** nếu người nhận chỉ cần xem.

Không nên cố chuyển một công thức tràn thành `VLOOKUP` đơn giản: hàm tra cứu thường trả **một** kết quả, trong khi yêu cầu có thể là một **danh sách nhiều giao dịch**.

### 2.2. Những câu hỏi bắt buộc trước khi chọn fallback

| Câu hỏi | Ý nghĩa |
|---|---|
| Người nhận chỉ xem hay còn sửa dữ liệu? | Chỉ xem có thể dùng Snapshot; cần sửa phải có logic tính lại |
| Có phải đổi bộ lọc cửa hàng/trạng thái thường xuyên không? | Cần công thức legacy, Pivot hoặc query có tham số |
| Có cần số liệu **tự cập nhật** ngay khi đổi một ô không? | Pivot/Power Query thường yêu cầu Refresh; công thức legacy có thể recalculation |
| Dữ liệu có thể tăng từ 100 lên 50.000 dòng không? | Vùng công thức cố định dễ thiếu; query hoặc nguồn BI có thể phù hợp hơn |
| Người nhận có Power Query/được truy cập nguồn không? | Không được giả định từ máy người tạo |
| Có dữ liệu nhạy cảm cần giới hạn người xem không? | File xuất phải đúng quyền; ẩn sheet không thay thế bảo mật |
| Có thể chạy test trên **đúng phiên bản người nhận** không? | Đây là điều kiện nghiệm thu thực tế |

## 3. Chọn phương án theo mục tiêu sử dụng

| Nhu cầu | Phương án ưu tiên | Giới hạn cần công bố |
|---|---|---|
| Chỉ đọc một báo cáo đã chốt | **Snapshot** bằng Paste Special → Values | Không tự làm mới |
| Xem chi tiết theo bộ lọc trên Excel cũ | **Cột phụ + INDEX/MATCH/COUNTIFS** | Phải chuẩn bị đủ dòng, kiểm vùng dữ liệu |
| Chỉ cần tổng doanh thu hoặc nhóm cửa hàng | **SUMIFS / PivotTable** | Không thay toàn bộ danh sách FILTER |
| Lọc/sắp/loại trùng định kỳ | **Power Query** nếu có và được phép Refresh | Cần nguồn, kết nối và thao tác làm mới |
| Không có Power Query, dữ liệu nhỏ | AutoFilter, Advanced Filter, Sort thủ công có quy trình | Phải thao tác lại khi nguồn đổi |
| Dữ liệu lớn, nhiều bộ phận và nhiều phiên bản Excel | Tập dữ liệu/view hoặc semantic model BI dùng chung | Cần quản trị nguồn, quyền và định nghĩa KPI |
| Cần giữ đầy đủ tính năng hiện đại, có thể đổi môi trường | Nâng cấp/thống nhất phiên bản được phê duyệt | Chi phí và kiểm thử triển khai |

**Thứ tự ưu tiên:** đúng dữ liệu → đúng KPI → đúng quyền → đúng nhu cầu sử dụng → trải nghiệm thuận tiện. Một bản tương thích không bắt buộc phải giống từng hiệu ứng của Excel mới.

~~~mermaid
flowchart TD
    A[File có công thức mảng động] --> B{Chỉ cần xem kỳ đã chốt?}
    B -- Có --> C[Snapshot và mốc as-of]
    B -- Không --> D{Bản người nhận hỗ trợ hàm?}
    D -- Có --> E[Giữ công thức và kiểm spill]
    D -- Không --> F{Cần làm mới lặp lại?}
    F -- Không --> G[Helper và công thức legacy]
    F -- Có --> H{Power Query hỗ trợ và có quyền refresh?}
    H -- Có --> I[Query + Table/Pivot]
    H -- Không --> J{Cần chủ yếu nhóm và tổng?}
    J -- Có --> K[PivotTable hoặc SUMIFS]
    J -- Không --> L[Helper, xử lý ở nguồn hoặc BI]
    C --> M[Kiểm thử trên máy nhận]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

## 4. Bộ dữ liệu xuyên suốt: báo cáo bán hàng

Dùng dữ liệu giả lập của `POS_A` cho **kỳ 11/2026**. Một dòng biểu diễn **một đơn hàng**, có `OrderID` duy nhất trong nguồn; tiền tính bằng **nghìn VND**, đã là doanh thu thuần của đơn theo định nghĩa nguồn. Trạng thái `COMPLETED` mới được tính vào KPI doanh thu hoàn tất. Không có hoàn tiền, thuế, dữ liệu đến muộn hay mã đơn trùng trong bộ mẫu.

Tạo sheet `Nguon` với tiêu đề **A1:D1** và dữ liệu **A2:D9**:

| Dòng | A: OrderID | B: StoreCode | C: Status | D: Net_kVND |
|---|---|---|---|---:|
| 2 | O201 | HCM01 | COMPLETED | 180 |
| 3 | O202 | HN01 | COMPLETED | 220 |
| 4 | O203 | HCM01 | PENDING | 150 |
| 5 | O204 | HCM01 | COMPLETED | 300 |
| 6 | O205 | DN01 | COMPLETED | 130 |
| 7 | O206 | HCM01 | COMPLETED | 120 |
| 8 | O207 | HN01 | CANCELLED | 90 |
| 9 | O208 | HCM01 | COMPLETED | 240 |

Đặt **J2 = HCM01** là ô chọn cửa hàng. Các cột **E và F** để dành cho công thức phụ khi cần. Có thể tạo Excel Table `tblSales` từ bốn cột nguồn A:D; không chèn hàng “Tổng” vào Table dữ liệu.

### 4.1. Đáp án chuẩn để đối soát

- **8 dòng** mọi trạng thái; tổng số tiền mọi trạng thái = `180+220+150+300+130+120+90+240 = 1.430`.
- **6 đơn COMPLETED** toàn bộ cửa hàng; Net = `180+220+300+130+120+240 = 1.190`.
- **5 dòng HCM01** mọi trạng thái, Net = `180+150+300+120+240 = 990`.
- **4 đơn HCM01 và COMPLETED**: O201/180, O204/300, O206/120, O208/240; **tổng 840**.
- **Sắp Net giảm dần** trong bốn đơn HCM01 hoàn tất: O204/300, O208/240, O201/180, O206/120.
- Mã cửa hàng duy nhất: **HCM01, HN01, DN01** (**3 mã**).

Các con số trên **không được đổi** chỉ vì người tạo dùng FILTER mà người nhận dùng INDEX/MATCH. Việc một đơn PENDING có Net dự kiến không làm nó trở thành doanh thu hoàn tất.

### 4.2. Chuẩn hóa nguồn

- `OrderID` và `StoreCode` lưu dạng Text, tránh mất số 0 đầu nếu có.
- `Net_kVND` phải là số, không phải chuỗi hiển thị giống số.
- `Status` lấy từ danh mục chuẩn, không lẫn `Done`/`OK` với `COMPLETED` nếu chưa ánh xạ.
- Chọn đúng **kỳ dữ liệu và mốc as-of**; không so bản cũ với bản đã refresh rồi quy cho khác biệt hàm.
- Một dòng của ví dụ là một đơn; trong nguồn nhiều dòng sản phẩm, phải đổi định nghĩa grain và đếm đơn duy nhất theo khóa phù hợp.

## 5. Cách làm khi Excel hỗ trợ FILTER/SORT/UNIQUE

### 5.1. Lọc theo cửa hàng và trạng thái

Tại một vùng trống, chẳng hạn G7, sử dụng:

~~~excel
=FILTER(
    $A$2:$D$9,
    ($B$2:$B$9=$J$2)*($C$2:$C$9="COMPLETED"),
    "Không có giao dịch"
)
~~~

Kết quả tràn từ G7 sang J10: bốn dòng HCM01 hoàn tất. Phép nhân hai điều kiện Boolean diễn đạt **AND** theo từng hàng.

### 5.2. Lọc và sắp Net giảm dần

~~~excel
=IF(
    COUNTIFS($B$2:$B$9,$J$2,$C$2:$C$9,"COMPLETED")=0,
    "Không có giao dịch",
    SORT(
        FILTER(
            $A$2:$D$9,
            ($B$2:$B$9=$J$2)*($C$2:$C$9="COMPLETED")
        ),
        4,-1
    )
)
~~~

Cột thứ **4** của mảng là Net; `-1` nghĩa là sắp giảm dần. Kết quả: **O204/300, O208/240, O201/180, O206/120**. Trường hợp không có dòng khớp được kiểm trước, tránh cố sắp một thông báo văn bản theo cột thứ tư.

### 5.3. Danh sách cửa hàng riêng biệt

~~~excel
=UNIQUE($B$2:$B$9)
~~~

Kết quả theo thứ tự xuất hiện: HCM01, HN01, DN01. Muốn sắp alphabet và loại ô trống:

~~~excel
=SORT(UNIQUE(FILTER($B$2:$B$9,$B$2:$B$9<>"")))
~~~

**Lưu ý:** `UNIQUE` theo một cột chỉ loại trùng mã ở cột ấy, không tự xác định “giao dịch trùng” trong một bảng có nhiều dòng hàng. Xác định khóa nghiệp vụ trước khi deduplicate.

## 6. Phương án 1: bản giá trị tĩnh (Snapshot)

Chọn phương án này nếu người nhận chỉ cần **xem hoặc lưu một kết quả đã chốt**, không cần đổi cửa hàng và không cần tính lại.

### 6.1. Các bước

1. Trên máy hỗ trợ công thức mới, tính và **đối soát** bốn giao dịch HCM01 COMPLETED, Net **840 nghìn VND**.
2. Copy vùng kết quả rồi **Paste Special → Values** sang sheet `Snapshot_HCM01`; không ghi đè sheet công thức gốc.
3. Ghi rõ `Kỳ = 11/2026`, `Store = HCM01`, `Status = COMPLETED` và `Đơn vị = nghìn VND`.
4. Gắn nhãn **“Snapshot — giá trị cố định, không tự cập nhật”**.
5. Lưu `source_version`, `generated_at` hoặc `as_of_at` từ thông tin **thực sự có**, cùng tên người chịu trách nhiệm.
6. Mở bản Snapshot bằng đúng Excel người nhận, kiểm tra bốn dòng và tổng 840.
7. Giữ bản có công thức mới ở nơi được quản trị để phát hành snapshot tiếp theo khi nguồn đổi.

**Ưu điểm:** dễ mở trên nhiều phiên bản, không gặp lỗi tên hàm trong vùng đã dán giá trị. **Nhược điểm:** thay J2, thêm đơn mới hoặc refresh dữ liệu **không làm Snapshot đổi theo**.

### 6.2. Những điều không được bỏ qua

- Không dán chỉ **giá trị số** mà thiếu mã đơn, cột trạng thái, đơn vị và điều kiện lọc.
- Không trình bày kết quả chụp tháng trước là doanh thu mới nhất của tháng này.
- Nếu xuất CSV, phải kiểm UTF-8, dấu phân cách, số 0 đầu trong mã và kiểu ngày; CSV không giữ công thức hay nhiều worksheet.
- Nếu người nhận chỉ được xem tổng doanh thu của vùng, không gửi kèm toàn bộ raw data của các vùng khác; ẩn sheet không thay thế quyền truy cập.


## 7. Phương án 2: thay FILTER bằng cột phụ và INDEX/MATCH

Nếu người nhận cần **đổi J2 để xem từng giao dịch** nhưng không có FILTER, có thể tạo **số thứ tự cho các dòng khớp** rồi tra từng dòng bằng công thức truyền thống. Cách này không dùng công thức mảng CSE.

### 7.1. Cột phụ MatchSeq

Tại `E1` đặt tiêu đề `MatchSeq`, tại **E2**:

~~~excel
=IF(
    AND($B2=$J$2,$C2="COMPLETED"),
    COUNT($E$1:E1)+1,
    ""
)
~~~

Sao chép E2 xuống E9. `COUNT($E$1:E1)` đếm các **số thứ tự đã có ở phía trên**, không đếm ô trống hay tiêu đề chữ. Với J2 = HCM01, kết quả:

| Hàng | OrderID | Status | E: MatchSeq |
|---|---|---|---:|
| 2 | O201 | COMPLETED | 1 |
| 3 | O202 | COMPLETED | *Trống vì HN01* |
| 4 | O203 | PENDING | *Trống* |
| 5 | O204 | COMPLETED | 2 |
| 6 | O205 | COMPLETED | *Trống vì DN01* |
| 7 | O206 | COMPLETED | 3 |
| 8 | O207 | CANCELLED | *Trống* |
| 9 | O208 | COMPLETED | 4 |

Các số 1, 2, 3, 4 đánh dấu **vị trí thứ tự trong danh sách lọc**, không phải mã giao dịch.

### 7.2. Tạo vùng kết quả

Ở vùng trống đặt `G6 = OrderID` và `H6 = Net_kVND`.

Tại **G7**:

~~~excel
=IFERROR(
    INDEX($A$2:$A$9,
          MATCH(ROWS($G$7:G7),$E$2:$E$9,0)),
    ""
)
~~~

Tại **H7**:

~~~excel
=IFERROR(
    INDEX($D$2:$D$9,
          MATCH(ROWS($G$7:G7),$E$2:$E$9,0)),
    ""
)
~~~

Sao chép hai công thức **G7:H7 xuống G14:H14** để chuẩn bị 8 vị trí kết quả, đủ cho **8 dòng nguồn hiện tại**.

- `ROWS($G$7:G7)` tạo số 1 ở dòng 7, 2 ở dòng 8... mà không cần `SEQUENCE`.
- `MATCH(...,0)` tìm thứ tự khớp chính xác trong cột phụ.
- `INDEX` trả OrderID và Net tương ứng.
- `IFERROR(...,"")` để trống ô khi đã lấy hết số dòng phù hợp.

Kết quả không sắp xếp:

| OrderID | Net_kVND |
|---|---:|
| O201 | 180 |
| O204 | 300 |
| O206 | 120 |
| O208 | 240 |

**Count = 4; Sum = 840** nghìn VND.

### 7.3. Trường hợp đổi cửa hàng và không có kết quả

Đổi `J2` thành HN01 ⇒ danh sách chỉ có **O202/220**; O207 bị loại vì CANCELLED. Đổi thành DN01 ⇒ chỉ **O205/130**.

Để người dùng phân biệt “không có kết quả” với “công thức đã bị lỗi”, đặt một ô thông báo:

~~~excel
=IF(
    COUNTIFS($B$2:$B$9,$J$2,
             $C$2:$C$9,"COMPLETED")=0,
    "Không có đơn COMPLETED ở cửa hàng đã chọn",
    ""
)
~~~

`IFERROR` ở vùng kết quả **không được dùng như bằng chứng dữ liệu hợp lệ**. Trước khi công bố phải có Audit riêng kiểm mã, trạng thái, kiểu tiền và phạm vi dữ liệu.

### 7.4. Những giới hạn bắt buộc nêu rõ

1. Công thức ở ví dụ dùng **vùng nguồn cố định đến hàng 9**. Khi thêm dữ liệu ở hàng 10, phải cập nhật các tham chiếu hoặc dùng nguồn Table/thiết kế vùng có thể mở rộng.
2. Vùng kết quả được chuẩn bị **8 hàng**, không tự spill. Nếu số dòng khớp vượt số hàng đã chuẩn bị, giao dịch cuối **bị bỏ sót khỏi báo cáo**.
3. Cần kiểm số dòng đã hiển thị với `COUNTIFS` của nguồn, và kiểm tổng với `SUMIFS` độc lập.
4. Khi workbook dùng **Manual Calculation**, đổi J2 chưa chắc cập nhật ngay; cần hướng dẫn recalculation và kiểm số liệu.
5. Công thức ở đây phù hợp với dữ liệu đã có **một dòng trên một đơn**. Nếu nguồn gồm nhiều dòng hàng cho một đơn, không được xem số dòng kết quả là số đơn duy nhất.

Có thể giảm rủi ro thiếu vùng bằng **Excel Table** và công thức calculated column trong nguồn, nhưng phải xác minh cách bảng mở rộng và cách vùng kết quả được kéo theo trên bản người nhận.

## 8. Phương án 3: thay SORT bằng SortRank có xử lý đồng hạng

Muốn sắp **Net giảm dần** mà không có SORT, thêm cột `F: SortRank`. Mỗi dòng khớp sẽ nhận thứ hạng duy nhất.

### 8.1. Công thức thứ hạng ổn định

Tại F1 ghi `SortRank`; tại F2:

~~~excel
=IF(
    E2="","",
    COUNTIFS($B$2:$B$9,$J$2,
             $C$2:$C$9,"COMPLETED",
             $D$2:$D$9,">"&D2)
    +
    COUNTIFS($B$2:B2,$J$2,
             $C$2:C2,"COMPLETED",
             $D$2:D2,D2)
)
~~~

Sao chép F2 xuống F9. Công thức chỉ tính cho dòng có MatchSeq:

- Phần thứ nhất đếm **số dòng khớp có tiền lớn hơn** tiền của dòng đang xét.
- Phần thứ hai đếm **số dòng khớp có tiền bằng** từ đầu bảng đến dòng hiện tại.
- Mỗi dòng có thứ hạng **1, 2, 3...**, kể cả khi hai dòng có Net bằng nhau. Khi bằng nhau, dòng xuất hiện trước trong nguồn đứng trước.

Với HCM01:

| OrderID | Net_kVND | MatchSeq | SortRank |
|---|---:|---:|---:|
| O201 | 180 | 1 | 3 |
| O204 | 300 | 2 | 1 |
| O206 | 120 | 3 | 4 |
| O208 | 240 | 4 | 2 |

### 8.2. Lấy dòng theo SortRank

Thay `MATCH` trên cột E thành `MATCH` trên cột F. Ở G7:

~~~excel
=IFERROR(
    INDEX($A$2:$A$9,
          MATCH(ROWS($G$7:G7),$F$2:$F$9,0)),
    ""
)
~~~

Ở H7:

~~~excel
=IFERROR(
    INDEX($D$2:$D$9,
          MATCH(ROWS($G$7:G7),$F$2:$F$9,0)),
    ""
)
~~~

Sao chép xuống vùng dự kiến; kết quả:

| OrderID | Net_kVND |
|---|---:|
| O204 | 300 |
| O208 | 240 |
| O201 | 180 |
| O206 | 120 |

**Tổng vẫn bằng 840**. Sắp xếp chỉ đổi thứ tự, không được thay danh sách giao dịch hay KPI.

### 8.3. Khi nào nên dùng phương án khác?

Công thức `COUNTIFS` có thể chậm trên bảng lớn do phải quét nhiều dòng cho từng bản ghi. Nếu cần sắp theo nhiều điều kiện, ví dụ **Net giảm dần rồi ngày tăng dần rồi OrderID**, một chuỗi helper dài có thể khó bảo trì.

Khi đó ưu tiên:

- **Data → Sort** có nhiều mức, với quy trình lặp lại được ghi rõ.
- **PivotTable** cho danh sách tổng hợp hoặc xếp hạng danh mục.
- **Power Query** để lọc/sắp dữ liệu nguồn và Refresh.
- Xử lý ở **view dữ liệu chuẩn** nếu nhiều báo cáo cùng cần thứ tự này.

Trong trường hợp có **giá trị Net bằng nhau**, bắt buộc định nghĩa thứ tự phụ. Không dùng `RANK.EQ` riêng rồi `MATCH` trên hạng vì hai dòng bằng giá trị có thể cùng rank khiến một dòng bị lấy hai lần hoặc bị bỏ sót.

## 9. Phương án 4: thay UNIQUE bằng PivotTable, Advanced Filter hoặc helper

### 9.1. Dùng công cụ sẵn có

Với danh sách cửa hàng trong `B2:B9`:

- **PivotTable:** đặt StoreCode vào Rows; Refresh khi nguồn thay đổi.
- **Data → Advanced Filter:** chọn **Unique records only** và Copy to another location. Đây là **bản kết quả tĩnh**, phải chạy lại khi có mã mới.
- **Power Query:** lấy cột StoreCode, chuẩn hóa kiểu dữ liệu, Remove Duplicates, sắp xếp và làm mới.
- **Remove Duplicates** của Excel chỉ nên dùng trên **bản sao hoặc bảng danh mục phụ**; không xóa các dòng giao dịch thật chỉ vì nhiều đơn cùng cửa hàng.

### 9.2. Unique bằng công thức truyền thống

Trên một sheet riêng `DanhMucLegacy`, đặt bản sao/liên kết StoreCode vào `B2:B9`; `F1` là nhãn helper. F2:

~~~excel
=IF(
    OR(B2="",COUNTIF($B$2:B2,B2)>1),
    "",
    COUNT($F$1:F1)+1
)
~~~

Công thức đánh số **lần xuất hiện đầu tiên** của mỗi mã, bỏ các lần lặp. Sao chép xuống F9.

G7:

~~~excel
=IFERROR(
    INDEX($B$2:$B$9,
          MATCH(ROWS($G$7:G7),$F$2:$F$9,0)),
    ""
)
~~~

Sao chép G7:G14. Kết quả theo thứ tự gặp đầu tiên: **HCM01, HN01, DN01**.

Không mặc định danh sách đã sắp alphabet. Nếu cần, thực hiện Sort riêng. `COUNTIF` thông thường không phân biệt hoa/thường; nếu mã nghiệp vụ phân biệt hoa/thường, phải xác định quy tắc so khác hoặc chuẩn hóa hợp lệ từ nguồn.

### 9.3. Unique theo nhiều trường

`UNIQUE(StoreCode)` khác với UNIQUE theo bộ (`StoreCode`, `Status`) hoặc khóa giao dịch (`SourceSystem`, `OrderID`). Nếu cần danh sách cặp giá trị:

- Dùng PivotTable với hai cấp Rows.
- Dùng Advanced Filter/Power Query chọn **đúng bộ cột** rồi Remove Duplicates.
- Hoặc đánh dấu lần đầu bằng `COUNTIFS` trên nhiều cột, sau đó lấy kết quả qua helper.

**Không chọn cột số tiền để làm tiêu chí giao dịch trùng**: hai đơn hợp lệ có thể cùng giá trị Net.

## 10. Các công thức mới khác và bản thay thế

| Nhu cầu từ hàm mới | Phương án Excel truyền thống/khác | Điều cần lưu ý |
|---|---|---|
| `SEQUENCE` tạo dãy 1..N | Fill Series; `=ROWS($A$2:A2)` rồi kéo | Phải chuẩn bị số hàng; không tự nở |
| `FILTER` trả nhiều dòng | AutoFilter, helper + INDEX/MATCH, Power Query | Đối soát số dòng và trạng thái rỗng |
| `SORT` / `SORTBY` | Data → Sort nhiều mức, helper rank, Power Query | Quy tắc xử lý dòng bằng nhau |
| `UNIQUE` | PivotTable, Advanced Filter, Power Query, helper | Đúng trường khóa/nhóm |
| `VSTACK` ghép dọc | Power Query Append, chép vào bảng hợp nhất có kiểm soát | Không cộng bản ghi trùng nguồn một cách âm thầm |
| `HSTACK` ghép ngang | INDEX/MATCH theo khóa, Power Query Merge | Ghép theo vị trí dễ lệch dòng |
| `TAKE` / `DROP` | Đánh số thứ tự và INDEX, chọn Top N/Filter | Cần xác định thứ tự trước khi cắt |
| `CHOOSECOLS` | Chọn cột tại nguồn, INDEX hoặc Power Query | Phải giữ đủ khóa để truy vết |
| `LET` | Helper cells và tên vùng | Công thức có thể lặp, tốn tính toán |
| `LAMBDA` / `MAP` / `BYROW` | Calculated columns, Power Query hoặc xử lý ở nguồn | Có thể cần thiết kế lại thuật toán |
| `XLOOKUP` | INDEX/MATCH khớp chính xác, VLOOKUP(...,FALSE) nếu đúng cấu trúc | Kiểm khóa không có/trùng |

### 10.1. Thay SEQUENCE bằng công thức tăng dần

Để liệt kê 30 ngày tháng 11/2026, tại G7:

~~~excel
=DATE(2026,11,1)+ROWS($G$7:G7)-1
~~~

Sao chép **30 dòng**, định dạng ô thành Date. Kết quả là 01–30/11/2026. Khi sang tháng 2 có 28 hoặc 29 ngày, phải thay số dòng dự kiến hoặc áp dụng điều kiện dừng theo ngày cuối tháng; không tự coi 30 dòng là số ngày mọi tháng.

### 10.2. Thay XLOOKUP bằng INDEX/MATCH chính xác

Giả định bảng danh mục cửa hàng ở `L2:M5`, mã ở cột L và tên ở M; muốn lấy tên cho mã tại B2:

~~~excel
=IF(
    COUNTIF($L$2:$L$5,B2)=0,
    "NOT_FOUND",
    IF(
        COUNTIF($L$2:$L$5,B2)>1,
        "DUPLICATE_KEY",
        INDEX($M$2:$M$5,MATCH(B2,$L$2:$L$5,0))
    )
)
~~~

`MATCH(...,0)` yêu cầu khớp **chính xác**. `XLOOKUP` không nhất thiết là một hàm spill, nhưng cũng có thể **không hỗ trợ trên Excel cũ**. Không biến `NOT_FOUND` thành số 0, đặc biệt khi kết quả cần dùng để tính tiền.

## 11. PivotTable hoặc SUMIFS: khi chỉ cần tổng KPI

Nếu câu hỏi của người nhận là “doanh thu hoàn tất theo cửa hàng”, **không cần tái tạo FILTER** để có từng đơn.

### 11.1. Lập PivotTable

1. Chọn bảng dữ liệu chuẩn `tblSales`.
2. Insert → PivotTable.
3. `StoreCode` vào Rows.
4. `Net_kVND` vào Values, đặt phép tổng hợp là **Sum**, không phải Count.
5. `Status` vào Filters và chọn **COMPLETED**.
6. Refresh và đối chiếu:

| StoreCode | Net COMPLETED (nghìn VND) |
|---|---:|
| HCM01 | 840 |
| HN01 | 220 |
| DN01 | 130 |
| **Grand Total** | **1.190** |

### 11.2. SUMIFS thay cho bảng lọc khi chỉ cần một giá trị

~~~excel
=SUMIFS($D$2:$D$9,
        $B$2:$B$9,"HCM01",
        $C$2:$C$9,"COMPLETED")
~~~

Kết quả **840**. Nếu có Excel Table:

~~~excel
=SUMIFS(tblSales[Net_kVND],
        tblSales[StoreCode],$J$2,
        tblSales[Status],"COMPLETED")
~~~

Ưu điểm của `SUMIFS`: công thức ngắn, không cần dynamic arrays, phù hợp KPI có tham số. Nhưng nó **không tạo danh sách giao dịch chi tiết**.

PivotTable cho phép người dùng nhóm/lọc nhiều chiều; tuy nhiên cần **Refresh**, xác nhận nguồn mở rộng và số liệu đầu vào đúng kiểu. Khi grain là dòng sản phẩm, `Count of OrderID` không phải số đơn duy nhất; chức năng Distinct Count phụ thuộc khả năng Data Model của môi trường, cần kiểm thử.

## 12. Power Query: lựa chọn cho quy trình làm mới lặp lại

Power Query có thể lọc, sắp xếp, chọn cột và nạp kết quả thành **Excel Table thông thường** mà không cần FILTER tràn. Nhưng phiên bản và quyền của người nhận phải hỗ trợ **chạy/refresh query**.

### 12.1. Các bước thực hành

1. Chọn `tblSales`, mở **Data → Get Data / From Table/Range** theo giao diện đang dùng.
2. Xác nhận `OrderID`, `StoreCode`, `Status` là Text; `Net_kVND` là số.
3. Lọc `StoreCode = HCM01` và `Status = COMPLETED`.
4. Sort `Net_kVND` giảm dần, thêm `OrderID` để có thứ tự phụ ổn định.
5. **Close & Load** ra bảng kết quả, không chèn đè nguồn gốc.
6. Refresh; kiểm **4 dòng, Net 840**.
7. Nếu cần đổi HCM01 bằng giá trị ô J2, tạo một **tham số có nguồn rõ** và cấu hình query đọc tham số. Không mặc định chỉ thay J2 là Power Query tự Refresh.

### 12.2. Ví dụ M

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblSales"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"OrderID", type text},
            {"StoreCode", type text},
            {"Status", type text},
            {"Net_kVND", type number}
        }
    ),
    Filtered = Table.SelectRows(
        Typed,
        each [StoreCode] = "HCM01" and [Status] = "COMPLETED"
    ),
    Sorted = Table.Sort(
        Filtered,
        {
            {"Net_kVND", Order.Descending},
            {"OrderID", Order.Ascending}
        }
    ),
    Selected = Table.SelectColumns(
        Sorted,
        {"OrderID", "StoreCode", "Status", "Net_kVND"}
    )
in
    Selected
~~~

Kết quả đúng thứ tự: **O204/300, O208/240, O201/180, O206/120**. Ví dụ cố định HCM01; muốn tương tác với tham số của người dùng phải bổ sung bước đọc tham số và thử refresh trên môi trường nhận.

### 12.3. Rủi ro khi bàn giao Power Query

- Người nhận có thể **không có chức năng hoặc quyền kết nối** với file/DB nguồn.
- Kết quả query được lưu trước đó **không có nghĩa dữ liệu hiện tại đã làm mới thành công**.
- Khi bảng nguồn thêm cột, đổi tên hoặc thay kiểu, các bước M có thể lỗi.
- Bản Excel và hệ điều hành có thể hỗ trợ Power Query khác nhau; cần thử đúng nền tảng.
- Không nhúng thông tin đăng nhập bí mật vào workbook chỉ để query chạy được.

Nếu người nhận phải làm việc offline và chỉ cần một kỳ đã khóa, Snapshot thường đơn giản và an toàn hơn.


## 13. Có nên thay bằng công thức mảng CSE truyền thống?

Trên một số bản Excel cũ, công thức mảng truyền thống được nhập bằng **Ctrl+Shift+Enter (CSE)**. Đây không phải cùng cơ chế với **dynamic arrays** tự spill.

| Tiêu chí | Dynamic arrays | Công thức mảng CSE cũ |
|---|---|---|
| Kết quả nhiều ô | Có thể tự mở rộng theo kết quả | Thường cần chọn **vùng đầu ra cố định** |
| Cách nhập | Nhập công thức ở ô gốc trong phiên bản hỗ trợ | Nhập/hoàn tất bằng CSE theo bản Excel liên quan |
| Sửa từng ô kết quả | Không sửa riêng ô trong vùng spill | Không thể sửa riêng một phần của vùng công thức mảng |
| Bảo trì | Dễ hơn khi các hàm được hỗ trợ | Dễ sai khi người nhận không biết cách nhập/sửa |
| Thêm dòng mới | Có thể thay đổi kích thước spill | Có thể bị giới hạn bởi vùng đầu ra đã chọn |

Một số công thức CSE cũ dùng `IF`, `SMALL`, `INDEX` và `ROW` để lọc danh sách. Chúng có thể hoạt động nhưng thường dài, khó giải thích, dễ sinh lỗi `#NUM!` khi không còn dòng phù hợp.

Với báo cáo BI nhiều người sử dụng, **không chọn CSE làm giải pháp mặc định** nếu helper + `INDEX/MATCH`, PivotTable hoặc Power Query đã đáp ứng yêu cầu. Nếu thật sự dùng CSE, cần có tài liệu sửa công thức, chọn vùng, giới hạn số dòng và kiểm thử trực tiếp trên bản Excel nhận.

## 14. Chẩn đoán lỗi tương thích, spill và dữ liệu rỗng

| Dấu hiệu | Khả năng thường gặp | Cách xử lý |
|---|---|---|
| `#NAME?` hoặc `_xlfn.FILTER` | Excel không hiểu hàm hoặc tên hàm bị sai | Xác nhận phiên bản, hỗ trợ hàm, cú pháp |
| `#SPILL!` | Có hỗ trợ mảng động nhưng **vùng kết quả bị chặn** | Kiểm ô bên dưới/bên cạnh, ô hợp nhất, vị trí Table |
| `#CALC!` khi FILTER không tìm thấy dòng | Hàm không có mảng hợp lệ để hiển thị nếu thiếu nhánh rỗng | Thêm `if_empty` hoặc nhãn không có dữ liệu |
| `#REF!` | Tham chiếu sheet, Table hoặc file nguồn không còn hợp lệ | Kiểm tên nguồn, đường dẫn và quyền truy cập |
| `#VALUE!` | Kiểu dữ liệu hoặc kích thước điều kiện không hợp lệ | Kiểm vùng điều kiện, cột số, sort index |
| Kết quả vẫn thấy nhưng không đổi | Cached values, chế độ tính Manual hoặc Snapshot | So với nguồn, chạy recalculation/refresh phù hợp |
| Công thức chỉ cho một giá trị | Có thể bị `@` (implicit intersection) hoặc logic chỉ trả một ô | Kiểm công thức, mục đích và bản Excel |

**Không nhầm `#SPILL!` với thiếu hàm.** Khi Excel có dynamic arrays nhưng vùng spill bị chặn, người nhận thường cần **xóa nội dung chắn, bỏ merge hoặc đặt công thức ra ngoài Excel Table**. Đổi thành công thức legacy có thể không cần thiết.

### 14.1. Kiểm vùng spill

- Đặt công thức **bên ngoài** vùng dữ liệu của Excel Table, dù nguồn có thể là Table.
- Đảm bảo các ô sẽ nhận kết quả không chứa dữ liệu khác hoặc ô hợp nhất.
- Giữ vùng đủ chỗ khi số dòng lọc tăng; không đặt ghi chú/tổng ngay dưới vùng spill.
- Chỉnh công thức ở **ô đầu**, không sửa một ô con của kết quả.
- Khi dùng tham chiếu vùng spill như `G7#`, kiểm xem bản người nhận có hỗ trợ cú pháp đó hay không.

### 14.2. Bản có kết quả lưu sẵn không bảo đảm tính lại

Một workbook có thể chứa **giá trị đã được tính lần cuối** trên máy người tạo. Excel phiên bản cũ đôi khi vẫn hiển thị con số ấy dù không thể đánh giá công thức mới. Người dùng đổi dữ liệu hoặc đổi cửa hàng nhưng kết quả không cập nhật.

Vì vậy, kiểm thử tương thích phải bao gồm:

1. Mở workbook trên bản Excel nhận.
2. Thay `J2` từ HCM01 sang HN01.
3. Yêu cầu chạy lại phép tính hoặc Refresh theo cách file được thiết kế.
4. So danh sách/kết quả với dữ liệu nguồn: chỉ O202/220.
5. Quay về HCM01 và xác nhận 4 dòng/840.
6. Đóng/mở lại file, kiểm phiên bản và trạng thái cập nhật.

**Nếu người nhận chỉ nhận Snapshot**, phép thử đổi J2 **không áp dụng**; thay vào đó phải kiểm nhãn “không tự cập nhật” và quy trình phát hành bản mới.

## 15. Thiết kế hợp đồng bàn giao file

Một bộ workbook dùng chung có thể có các sheet:

- **Nguon:** dữ liệu A:D với grain/khóa và loại tiền rõ.
- **Modern:** FILTER/SORT/UNIQUE dành cho Excel đủ hỗ trợ.
- **Legacy:** helper + INDEX/MATCH/SUMIFS với giới hạn vùng minh bạch.
- **Snapshot:** kết quả chỉ xem, có thời điểm phát hành.
- **Audit:** số dòng, tổng tiền, tình trạng nguồn, lỗi và kết quả kiểm thử.
- **HuongDan:** phiên bản hỗ trợ, thao tác làm mới, người chịu trách nhiệm.

Không bắt buộc tạo tất cả các sheet cho mỗi bài toán. Nếu người nhận chỉ cần tổng tháng, một Snapshot chuẩn và metadata có thể đủ; nếu người nhận cần tương tác hằng tuần, phải có phiên bản **thật sự tính lại hoặc refresh được**.

### 15.1. Metadata nên ghi

| Trường | Nội dung |
|---|---|
| `BusinessPeriod` | 11/2026 |
| `SourceSystem` | POS_A |
| `DatasetVersion` | Phiên bản bản dữ liệu đã dùng |
| `Filter` | StoreCode=HCM01, Status=COMPLETED |
| `Unit` | Nghìn VND |
| `AsOfAt` | Mốc dữ liệu có thật từ nguồn; không tự bịa timestamp |
| `FileMode` | MODERN / LEGACY / SNAPSHOT |
| `RefreshMethod` | Recalculate / Refresh Pivot / Refresh Query / xuất lại snapshot |
| `Owner` | Người chịu trách nhiệm nội dung và xử lý lỗi |
| `AuditExpected` | 4 đơn, Net 840 |

### 15.2. Các bất biến phải giữ

Bất kể bản nào, đầu ra cần có:

1. `OrderID` ở kiểu Text, không mất số 0 đầu.
2. Chỉ bao gồm đơn `COMPLETED` khi KPI được định nghĩa là doanh thu hoàn tất.
3. Cùng kỳ, cửa hàng, đơn vị và phiên bản dữ liệu.
4. Trạng thái **không có dòng** được giải thích rõ, không tự tạo giao dịch có tiền 0.
5. Số dòng và tổng Net bằng đáp án chuẩn trên bộ dữ liệu đã kiểm tra.
6. Quyền truy cập đúng: không gửi chi tiết dữ liệu nhạy cảm cho người không được phép.
7. Những thay đổi ở nguồn được làm mới theo **cách đã công bố**, không âm thầm hiện cached data.

Đừng gửi toàn bộ sheet nguồn nhạy cảm trong file “chỉ xem tổng” rồi cho rằng ẩn sheet đã bảo vệ dữ liệu.

## 16. Bộ kiểm thử chấp nhận

| Mã | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **AC-01** | Mở nguồn mẫu | 8 dòng, tổng Net mọi trạng thái **1.430** |
| **AC-02** | Chỉ lọc COMPLETED toàn bộ cửa hàng | 6 đơn, Net **1.190** |
| **AC-03** | Chọn HCM01 + COMPLETED | 4 đơn, Net **840** |
| **AC-04** | Không sắp danh sách HCM01 | O201/180, O204/300, O206/120, O208/240 |
| **AC-05** | Sắp Net giảm dần | O204/300, O208/240, O201/180, O206/120 |
| **AC-06** | Chọn HN01 + COMPLETED | Chỉ O202/220; O207 CANCELLED không có |
| **AC-07** | Chọn DN01 + COMPLETED | Chỉ O205/130 |
| **AC-08** | Chọn mã cửa hàng không có dòng phù hợp | Thông báo/bảng rỗng đúng, không hiển thị tiền 0 giả |
| **AC-09** | Lấy danh sách cửa hàng UNIQUE | HCM01, HN01, DN01; tổng 3 mã |
| **AC-10** | PivotTable SUM Net theo cửa hàng, lọc COMPLETED | HCM01 840, HN01 220, DN01 130 |
| **AC-11** | Thêm hai dòng cùng số tiền trong tập phù hợp | SortRank không trùng hạng, không mất giao dịch |
| **AC-12** | Nguồn thêm dòng thứ 9 | Vùng legacy và vùng kết quả được mở rộng; không bỏ sót |
| **AC-13** | Mở bản Legacy trên Excel thiếu FILTER/SORT | Bản legacy vẫn tính đúng, không phụ thuộc hàm mới |
| **AC-14** | Thay J2 trên bản Legacy rồi tính lại | Kết quả đổi đúng cửa hàng, tổng và số dòng |
| **AC-15** | Mở Snapshot và thay J2 | Snapshot giữ giá trị cố định, nhãn không-refresh rõ ràng |
| **AC-16** | Power Query Refresh khi mất quyền nguồn | Hiển thị lỗi và trạng thái làm mới, không coi cache là dữ liệu mới |
| **AC-17** | Dữ liệu Net trở thành text | Audit báo sai kiểu; không dùng tổng bị thiếu |
| **AC-18** | Mã đơn có số 0 đầu | Được giữ là Text khi nhập/xuất |
| **AC-19** | Thử công thức mảng động bị che ô spill | Phân biệt `#SPILL!` với `#NAME?` do thiếu hàm |
| **AC-20** | Cùng snapshot so Modern, Legacy và Snapshot | Cùng 4 dòng/840; sai lệch được báo rõ |
| **AC-21** | Xem trên tài khoản không có quyền chi tiết | Không lộ dữ liệu ngoài phạm vi người nhận |

**Cách lập bằng chứng:** lưu phiên bản Excel/OS, dữ liệu đầu vào, bộ lọc, thao tác Refresh/recalculation, kết quả kỳ vọng, số thực tế, PASS/FAIL và ảnh/chú thích nếu cần. Bản cũ **mở được** nhưng không tính lại **không đạt** khi hợp đồng yêu cầu tương tác.

## 17. Bài tập thực hành độc lập

Một đội BI phải gửi file cho nhóm vận hành dùng Excel **không có FILTER, SORT, UNIQUE** nhưng vẫn hỗ trợ `COUNTIFS`, `INDEX`, `MATCH` và PivotTable. Người nhận muốn xem **danh sách đơn COMPLETED theo cửa hàng**, đôi khi sắp Net giảm dần, và cập nhật dữ liệu hàng tuần.

Dữ liệu dưới đây là **một tình huống độc lập** với mục 4, kỳ **12/2026**, nguồn `POS_B`, tiền tính bằng **nghìn VND**; mỗi dòng là một đơn duy nhất:

| OrderID | StoreCode | Status | Net_kVND |
|---|---|---|---:|
| Q301 | DN01 | COMPLETED | 100 |
| Q302 | HCM01 | COMPLETED | 250 |
| Q303 | HCM01 | PENDING | 80 |
| Q304 | DN01 | COMPLETED | 180 |
| Q305 | HCM01 | COMPLETED | 150 |
| Q306 | DN01 | CANCELLED | 60 |
| Q307 | DN01 | COMPLETED | 180 |

### Yêu cầu

1. Với Excel hiện đại, viết công thức `FILTER` để lấy **DN01 + COMPLETED** và `SORT` để sắp Net giảm dần.
2. Chọn một giải pháp cho người dùng cần **thay cửa hàng và xem từng đơn**; một giải pháp cho người quản lý chỉ cần **bản tĩnh cuối tuần**.
3. Với Excel cũ, mô tả cách dùng `MatchSeq`, `SortRank` và `INDEX/MATCH`; nêu cách giữ thứ tự khi **hai đơn cùng Net 180**.
4. Tính số đơn và tổng Net DN01 COMPLETED; tổng Net COMPLETED toàn công ty.
5. Liệt kê StoreCode duy nhất và cách tái tạo sau lần Refresh nguồn tiếp theo.
6. Giả sử tuần sau thêm **Q308 / DN01 / COMPLETED / 90**. Những gì sẽ sai nếu vùng nguồn/công thức vẫn cố định ở bảy dòng cũ, hoặc vùng kết quả chỉ chuẩn bị ba hàng?
7. Đề xuất năm ca kiểm thử trên phiên bản Excel nhận, bao gồm tình huống không có kết quả, khóa văn bản và tổng KPI.

### Gợi ý tự đối chiếu

- **DN01 + COMPLETED**: Q301/100, Q304/180, Q307/180 ⇒ **3 đơn, tổng 460 nghìn VND**.
- **Sắp Net giảm dần**: Q304/180, Q307/180, Q301/100; hai đơn 180 phải giữ **hai hàng khác nhau**, ưu tiên thứ tự gốc để phá hòa.
- **HCM01 + COMPLETED**: Q302/250, Q305/150 ⇒ **2 đơn, Net 400**; Q303 PENDING không được tính.
- **Tổng COMPLETED toàn bộ**: `460+400=860` nghìn VND, **5 đơn**.
- **StoreCode duy nhất**: **DN01 và HCM01**, tổng 2 mã.
- **Khi thêm Q308/90**: DN01 COMPLETED thành **4 đơn, Net 550**; toàn bộ COMPLETED thành **950**. Nếu chỉ chừa ba hàng kết quả, Q308 bị mất khỏi danh sách; nếu vùng nguồn còn cố định, mọi công thức có thể không biết dòng mới.
- **Bàn giao**: bản legacy với helper và kiểm vùng đầu ra cho người dùng cần tương tác; bản Snapshot có nhãn as-of cho người chỉ xem. Chạy thử đổi bộ lọc, cập nhật nguồn, kiểm tie-break và số tổng trước khi gửi.

## 18. Những lỗi phổ biến

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ thay FILTER bằng một VLOOKUP | Mất các giao dịch sau dòng đầu tiên | Helper + INDEX/MATCH hoặc query |
| Tin rằng file mở được là đã tương thích | Cached value không cập nhật | Thay bộ lọc và tính/refresh trên máy nhận |
| Gửi Snapshot nhưng gắn nhãn “live” | Dùng dữ liệu đã cũ để quyết định | Nhãn Snapshot, as-of và phiên bản |
| Bỏ qua giới hạn số hàng kết quả | Dòng mới bị mất | Cảnh báo Count và mở rộng vùng |
| Dùng RANK.EQ mà không xử lý tie | Hai đơn cùng tiền bị mất một | SortRank có thứ tự phụ ổn định |
| Chỉ kiểm SUM sau khi sắp xếp | Dòng lỗi có thể triệt tiêu tổng | Kiểm thêm số dòng, khóa và từng trạng thái |
| Remove Duplicates trên giao dịch nguồn | Xóa đơn hợp lệ | Chỉ deduplicate danh mục theo khóa đã chốt |
| PivotTable không Refresh | Tổng sai kỳ mới | Quy trình Refresh và đối chiếu SUMIFS |
| Power Query không có quyền nguồn | Không thể cập nhật | Kiểm quyền và trạng thái refresh |
| Ẩn lỗi nguồn bằng IFERROR(...,0) | Giá trị sai bị xem là doanh thu bằng 0 | Audit và nhãn lỗi rõ ràng |
| Mã Text bị chuyển thành số | Mất số 0 đầu và sai khóa | Bảo toàn kiểu từ lúc nhập |
| Kéo công thức legacy nhưng nguồn Table tăng | Tham chiếu vẫn ở hàng cũ | Kiểm vùng nguồn và kết quả theo mỗi lần |
| Đưa công thức spill vào vùng Table | Vùng spill không hoạt động như mong muốn | Đặt ngoài Table, giữ vùng trống |
| Gửi dữ liệu nhạy cảm trong sheet ẩn | Rủi ro lộ dữ liệu | Xuất đúng phạm vi và phân quyền |
| Các bản dùng định nghĩa Status khác nhau | KPI không còn so sánh được | Một hợp đồng KPI dùng chung |

## 19. Checklist trước khi phát hành

| Kiểm tra | Điều kiện PASS |
|---|---|
| **Nhu cầu** | Phân biệt xem tĩnh, lọc chi tiết, nhóm/tổng hoặc refresh |
| **Môi trường** | Biết phiên bản/thiết bị người nhận và các hàm có hỗ trợ |
| **Nguồn** | Grain, khóa, Status, tiền, đơn vị, kỳ và as-of chuẩn |
| **Fallback** | Lựa chọn Snapshot / helper / Pivot / Query có lý do |
| **Không phụ thuộc hàm thiếu** | Bản legacy không cần FILTER/SORT/UNIQUE để cập nhật |
| **Vùng kết quả** | Có đủ hàng và quy trình mở rộng khi nguồn tăng |
| **Sắp xếp** | Có tie-break; không làm mất/cộng trùng giao dịch |
| **Kỳ và quyền** | Người nhận chỉ thấy dữ liệu được phép |
| **Refresh** | Hướng dẫn rõ và kiểm trạng thái sau làm mới |
| **Không dữ liệu** | Trạng thái rỗng được giải thích, không bịa giao dịch |
| **Đối soát** | Count và Sum Net đúng bộ lọc, khớp bản chuẩn |
| **Metadata** | Có phiên bản, kỳ, nguồn, đơn vị, as-of và chủ sở hữu |
| **Nghiệm thu** | Kết quả PASS trên **đúng bản Excel người nhận** |

## 20. Ghi nhớ

Khi người nhận thiếu hàm mảng động, **đừng thay công thức một cách máy móc**. Hãy xác định họ cần **xem số**, **lọc chi tiết**, **tổng hợp** hay **làm mới lặp lại**, rồi chọn giải pháp phù hợp:

- **Snapshot** cho báo cáo giá trị cố định, có nhãn không tự cập nhật.
- **Cột phụ + INDEX/MATCH** cho danh sách lọc/sắp xếp trên Excel cũ, kèm kiểm số hàng và thứ tự khi đồng hạng.
- **SUMIFS / PivotTable** khi câu hỏi chủ yếu là tổng doanh thu theo nhóm.
- **Power Query hoặc dữ liệu BI dùng chung** khi cần xử lý và refresh nhiều lần, nếu môi trường cho phép.

Luôn thử trên máy người nhận, kiểm cả **số dòng, khóa, KPI, trạng thái rỗng, tình huống dữ liệu tăng và quyền truy cập**. Bản thay thế thành công phải giữ được **ngữ nghĩa nghiệp vụ và kết quả đáng tin cậy**, đồng thời nói rõ điều gì có thể hoặc không thể tự cập nhật.
