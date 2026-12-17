# Tổ chức tab dữ liệu, công thức và báo cáo khi chuyển từ Excel sang Sheets

> **Chương:** Google Sheets  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế cấu trúc tab (worksheet) rõ ràng cho một workbook BI trên Google Sheets, tách dữ liệu nguồn, danh mục, mục tiêu, phép tính và báo cáo.
- Chuyển một workbook Excel sang Google Sheets có kiểm soát, nhận diện công thức và tính năng cần kiểm tra hoặc xây dựng lại.
- Chuẩn hóa **locale, múi giờ, kiểu ngày, số, mã và đơn vị tiền** trước khi dùng công thức.
- Sử dụng các công thức Google Sheets như `SUMIFS`, `COUNTIFS`, `FILTER`, `SORT`, `UNIQUE`, `QUERY` và `ARRAYFORMULA` đúng phạm vi.
- Tổ chức danh sách chọn, named ranges, filter views, PivotTable và biểu đồ để người dùng nhập, kiểm tra và xem báo cáo.
- Kiểm soát chia sẻ, vùng được phép sửa, lịch sử phiên bản và quy trình làm mới dữ liệu.
- Đối soát số dòng, tổng tiền, KPI và trạng thái cập nhật trước khi phát hành báo cáo hoặc kết nối sang Power BI, Tableau hay Looker.

## 2. Từ Excel sang Google Sheets: cần chuyển cả quy trình, không chỉ tệp

Một workbook Excel có thể gồm dữ liệu nguồn, nhiều sheet tính, PivotTable, Power Query, Power Pivot, macro VBA, slicer, liên kết ngoài và biểu đồ. Khi chuyển sang Google Sheets, **không phải mọi tính năng đều có chức năng tương đương**.

Ví dụ, một báo cáo doanh thu theo cửa hàng có thể đang dùng:

- Excel Table và structured references để mở rộng vùng dữ liệu.
- Công thức `XLOOKUP`, `FILTER`, `SORT` hoặc `UNIQUE`.
- Power Query để nhập và làm sạch tệp CSV mỗi ngày.
- Power Pivot/Data Model và DAX để tính KPI.
- VBA để tạo báo cáo, gửi email hoặc cập nhật file.
- PivotTable và slicer để người dùng phân tích.

Google Sheets có công thức mảng, hàm tra cứu, QUERY, PivotTable, biểu đồ, Apps Script và các chức năng cộng tác riêng. Tuy nhiên, **Power Query, Power Pivot/DAX và VBA không tự chuyển thành một hệ thống tương đương chỉ bằng thao tác mở tệp**. Một số công thức có thể đổi cú pháp; một số quy trình phải thiết kế lại.

### 2.1. Xác định nhu cầu trước khi chuyển

| Nhu cầu của người dùng | Câu hỏi cần trả lời |
|---|---|
| Nhập giao dịch | Ai được sửa dữ liệu? Cột nào bắt buộc? Mã lấy từ danh mục nào? |
| Làm sạch dữ liệu | Quy trình Excel Power Query đang làm gì? Có thể dùng Sheets formulas, Apps Script hay nguồn dữ liệu chuẩn không? |
| Tính KPI | Measure đang tính ở grain nào? Tử số, mẫu số, trạng thái và kỳ có giống nhau không? |
| Báo cáo tương tác | Người xem cần filter, filter view, PivotTable hay dashboard? |
| Làm mới | Ai tải tệp? Nguồn có thể thay đổi? Làm mới bằng thao tác, công thức liên kết hay lịch tự động? |
| Phân quyền | Người nhận là Viewer, Commenter hay Editor? Có được xem dữ liệu chi tiết không? |
| Lưu vết | Có cần biết ai sửa, khi nào, theo phiên bản nào và ai duyệt phát hành không? |

**Không nên chuyển nguyên một file có nhiều chức năng rồi chỉ kiểm tra xem nó mở được.** Cần xác định đầu ra nghiệp vụ và kiểm thử từng chức năng quan trọng.

## 3. Thiết kế cấu trúc tab cho workbook BI

Một file dễ bảo trì cần cho người dùng biết **tab nào chứa dữ liệu gốc, tab nào được phép nhập, tab nào chứa công thức và tab nào là báo cáo**. Có thể dùng tiền tố số để sắp xếp thứ tự.

| Tên tab gợi ý | Vai trò | Quyền chỉnh sửa đề xuất |
|---|---|---|
| `00_Readme` | Mục đích, chủ sở hữu, kỳ dữ liệu, đơn vị, hướng dẫn refresh | Chủ báo cáo |
| `01_Transactions` | Dữ liệu giao dịch đã nhập/chuẩn hóa | Người nạp dữ liệu hoặc quy trình import |
| `02_Stores` | Danh mục cửa hàng và vùng | Chủ danh mục |
| `03_Targets` | Mục tiêu đã duyệt theo cửa hàng/kỳ | Chủ kế hoạch |
| `04_Calculations` | Công thức, cờ kiểm tra và chỉ số trung gian | Người thiết kế |
| `05_Summary` | KPI tổng hợp theo cửa hàng/kỳ | Người thiết kế |
| `06_Pivot` | PivotTable phục vụ phân tích | Người thiết kế |
| `07_Dashboard` | KPI cards, biểu đồ và hướng dẫn đọc | Người xem |
| `08_Audit` | Đối soát, lỗi dữ liệu, trạng thái refresh | Người kiểm tra |

Đây là **mẫu bố cục**, không phải mọi file đều cần đủ chín tab. File nhỏ có thể gộp `04_Calculations` vào `05_Summary`; file có dữ liệu nhạy cảm có thể cần tách workbook nguồn và workbook báo cáo theo quyền.

### 3.1. Quy tắc đặt tên và trình bày

- Tên tab ngắn, nhất quán, không dùng nhiều tên như `DataNew`, `DataFinal2`, `DataFinalLast`.
- Dùng tiền tố số để giữ thứ tự; tên cột ổn định, dễ dùng trong công thức và kết nối BI.
- Dòng đầu là tiêu đề; mỗi cột một loại dữ liệu; không merge cell trong vùng dữ liệu.
- Không chèn dòng tổng phụ, chú thích hoặc tiêu đề lặp vào giữa bảng giao dịch.
- Dùng màu tab có ý nghĩa nhất quán: nguồn, danh mục, tính toán, báo cáo; không dùng màu thay cho trạng thái dữ liệu.
- Ghi rõ **đơn vị, kỳ, mốc dữ liệu và chủ sở hữu** trong `00_Readme`.
- Giữ vùng nguồn và vùng công thức riêng; bảo vệ cột công thức khỏi việc sửa nhầm.
- Không đặt nhiều bảng độc lập cạnh nhau nếu chúng sẽ được lọc, sắp xếp hoặc mở rộng riêng.

### 3.2. Grain và cấu trúc bảng

Một dòng dữ liệu phải đại diện cho **một đơn vị quan sát** đã định nghĩa. Ví dụ:

- Một dòng cho một đơn hàng: khóa có thể là `OrderID` nếu mã duy nhất toàn hệ thống.
- Một dòng cho một dòng hàng: khóa có thể là `OrderID + LineNo + SourceSystem`.
- Một dòng mục tiêu: `Month + StoreCode + PlanVersion`.

Không gộp một bảng giao dịch ở grain dòng hàng với một bảng mục tiêu ở grain tháng × cửa hàng rồi SUM cả hai sau JOIN tùy tiện. Khi đưa sang Google Sheets, công thức dễ viết nhưng **sai grain vẫn làm KPI sai**.

## 4. Bộ dữ liệu thực hành: doanh thu cửa hàng tháng 11/2026

### 4.1. Phạm vi và giả định

Dùng dữ liệu giả lập của nguồn POS cho kỳ **11/2026**, múi giờ nghiệp vụ **Asia/Ho_Chi_Minh**. Tiền tính bằng **nghìn VND**.

- Mỗi dòng là **một đơn hàng**; `OrderID` duy nhất trong bộ mẫu.
- `Qty` là số nguyên; `UnitPrice_kVND` là đơn giá nghìn VND.
- `DiscountRate` lưu dưới dạng số thập phân, ví dụ 10% là 0,10.
- `Net_kVND = Qty × UnitPrice_kVND × (1 − DiscountRate)`.
- Chỉ `COMPLETED` được tính vào KPI doanh thu hoàn tất.
- `PENDING` và `CANCELLED` vẫn được giữ trong dữ liệu để theo dõi trạng thái.
- Không có hoàn trả, nhiều tiền tệ, dữ liệu đến muộn hoặc trùng mã trong bộ mẫu.

### 4.2. Dữ liệu giao dịch

Tab `01_Transactions`, tiêu đề ở hàng 1:

| OrderID | OrderDate | StoreCode | ProductCode | Qty | UnitPrice_kVND | DiscountRate | Status | Net_kVND |
|---|---|---|---|---:|---:|---:|---|---:|
| O301 | 03/11/2026 | HCM01 | P001 | 2 | 100 | 10% | COMPLETED | 180 |
| O302 | 03/11/2026 | HN01 | P010 | 1 | 200 | 0% | COMPLETED | 200 |
| O303 | 04/11/2026 | HCM01 | P020 | 3 | 50 | 20% | PENDING | 120 |
| O304 | 05/11/2026 | HCM01 | P010 | 4 | 80 | 5% | COMPLETED | 304 |
| O305 | 06/11/2026 | DN01 | P001 | 2 | 120 | 15% | CANCELLED | 204 |
| O306 | 07/11/2026 | HN01 | P020 | 1 | 300 | 10% | COMPLETED | 270 |
| O307 | 08/11/2026 | DN01 | P010 | 2 | 75 | 0% | COMPLETED | 150 |
| O308 | 09/11/2026 | HCM01 | P001 | 1 | 240 | 0% | COMPLETED | 240 |

### 4.3. Danh mục và mục tiêu

Tab `02_Stores`:

| StoreCode | StoreName | Region |
|---|---|---|
| HCM01 | Cửa hàng TP.HCM | Nam |
| HN01 | Cửa hàng Hà Nội | Bắc |
| DN01 | Cửa hàng Đà Nẵng | Trung |

Tab `03_Targets` — grain **một tháng × một cửa hàng**:

| Month | StoreCode | TargetNet_kVND |
|---|---|---:|
| 01/11/2026 | HCM01 | 700 |
| 01/11/2026 | HN01 | 500 |
| 01/11/2026 | DN01 | 200 |

### 4.4. Đáp án chuẩn để đối soát

- Tổng `Net_kVND` của **mọi trạng thái**: **1.668** nghìn VND.
- Tổng `Net_kVND` của **COMPLETED**: **1.344** nghìn VND, **6 đơn**.
- Doanh thu COMPLETED theo cửa hàng: HCM01 **724**, HN01 **470**, DN01 **150**.
- Tổng mục tiêu: **1.400** nghìn VND.
- Tỷ lệ đạt mục tiêu toàn bộ: **1.344 / 1.400 = 96,00%**.
- Tỷ lệ theo cửa hàng: HCM01 **103,43%**, HN01 **94,00%**, DN01 **75,00%**.
- Trung bình không trọng số của ba tỷ lệ cửa hàng: khoảng **90,81%**, không phải Attainment tổng **96,00%**.

Các số này là **kết quả kỳ vọng** cho các công thức và báo cáo ở các phần sau. Không cộng PENDING/CANCELLED vào doanh thu hoàn tất.

## 5. Locale, múi giờ và kiểu dữ liệu trước khi viết công thức

### 5.1. Đặt locale và timezone

Trong Google Sheets, mở **File → Settings** và kiểm tra:

- **Locale:** quy định cách hiển thị ngày, số thập phân, dấu phân cách hàng nghìn và một số quy ước nhập liệu.
- **Time zone:** chọn múi giờ nghiệp vụ, ví dụ `Asia/Ho_Chi_Minh`.
- **Function language:** nếu tùy chọn ngôn ngữ hàm được bật, thống nhất tên hàm theo cài đặt của file.

Ví dụ trong bài dùng tên hàm tiếng Anh và dấu phẩy `,` để phân cách tham số. Với locale khác, công thức có thể cần dấu chấm phẩy `;`. **Không sao chép công thức chỉ vì cú pháp đúng trên máy người tạo**; thử ngay trong file đích.

### 5.2. Ngày và thời gian

Chuỗi `03/11/2026` có thể bị hiểu khác nhau nếu file dùng locale tháng/ngày hoặc ngày/tháng. Khi trao đổi dữ liệu, ưu tiên ngày ISO như `2026-11-03`, hoặc nhập qua nguồn có kiểu ngày đã xác nhận.

- Định dạng ô thành Date không biến chuỗi văn bản thành ngày hợp lệ.
- Kiểm tra giá trị ngày và kỳ nghiệp vụ trước khi nhóm theo tháng.
- Thời điểm lưu UTC cần được quy đổi theo múi giờ báo cáo trước khi cắt ngày.
- Đừng dùng ngày trên máy tính người xem thay cho ngày nghiệp vụ của giao dịch.

### 5.3. Mã, tiền và tỷ lệ

| Trường | Kiểu nên dùng | Lỗi thường gặp |
|---|---|---|
| `OrderID`, `StoreCode`, `ProductCode` | Plain text | Mất số 0 đầu hoặc đổi mã thành số |
| `Qty` | Number, số nguyên | Giá trị text hoặc số thập phân |
| `UnitPrice_kVND`, `Net_kVND` | Number | Chuỗi có dấu phân cách khác locale |
| `DiscountRate` | Number, định dạng Percent | Nhập 10 thay vì 10% (0,10) |
| `OrderDate` | Date | Chuỗi ngày bị parse sai |

Nếu một cột có cả số và văn bản, công thức tổng có thể bỏ qua các giá trị text hoặc cho kết quả không như mong đợi. Hãy chuẩn hóa kiểu dữ liệu trong bước nhập, không che lỗi bằng `IFERROR(...,0)`.

## 6. Công thức cơ bản và khác biệt khi chuyển từ Excel

### 6.1. Tham chiếu sheet

Trong Google Sheets, tham chiếu sheet có dấu cách hoặc ký tự đặc biệt thường được đặt trong dấu nháy đơn:

~~~excel
='01_Transactions'!A2
=SUM('01_Transactions'!I2:I5000)
~~~

Tên sheet và phạm vi cần chính xác. Khi đổi tên tab, kiểm tra các công thức, biểu đồ, PivotTable và truy vấn phụ thuộc.

### 6.2. SUMIFS và COUNTIFS

Tổng doanh thu COMPLETED của HCM01:

~~~excel
=SUMIFS(
  '01_Transactions'!$I$2:$I$5000,
  '01_Transactions'!$C$2:$C$5000,$A2,
  '01_Transactions'!$H$2:$H$5000,"COMPLETED"
)
~~~

Trong đó `$A2` là StoreCode của dòng tổng hợp. Sao chép xuống HN01 và DN01.

Nếu bộ dữ liệu **một dòng trên một đơn**, đếm số đơn COMPLETED bằng:

~~~excel
=COUNTIFS(
  '01_Transactions'!$C$2:$C$5000,$A2,
  '01_Transactions'!$H$2:$H$5000,"COMPLETED"
)
~~~

Nếu nguồn có nhiều dòng hàng trên một đơn, `COUNTIFS` sẽ đếm **dòng**, không phải số đơn duy nhất. Khi đó dùng `COUNTUNIQUE(FILTER(...))` theo khóa đơn đầy đủ, hoặc tổng hợp dữ liệu về grain đơn trước khi đếm.

Ví dụ đếm OrderID duy nhất theo cửa hàng và trạng thái, đồng thời trả 0 khi không có dòng khớp:

~~~excel
=IFNA(
  COUNTUNIQUE(
    FILTER(
      '01_Transactions'!$A$2:$A$5000,
      '01_Transactions'!$C$2:$C$5000=$A2,
      '01_Transactions'!$H$2:$H$5000="COMPLETED",
      '01_Transactions'!$A$2:$A$5000<>""
    )
  ),
  0
)
~~~

### 6.3. IF, IFERROR và trạng thái thiếu

Tỷ lệ đạt mục tiêu ở `05_Summary`, giả sử B2 là Actual và C2 là Target:

~~~excel
=IF(NOT(ISNUMBER(C2)),"",IF(C2=0,"",B2/C2))
~~~

Target trống hoặc bằng 0 thì kết quả để trống để người dùng xử lý trạng thái riêng. **Thiếu Target không đồng nghĩa đạt 0%**.

Có thể thêm cột trạng thái:

~~~excel
=IF(C2="","MISSING_TARGET",IF(C2=0,"ZERO_TARGET","OK"))
~~~

Không dùng `IFERROR(B2/C2,0)` nếu 0% sẽ khiến người xem tưởng cửa hàng có mục tiêu hợp lệ nhưng không tạo doanh thu.


## 7. Tính Net theo dòng và dùng ARRAYFORMULA

### 7.1. Công thức cho một dòng

Nếu nguồn không cung cấp `Net_kVND`, đặt công thức tại I2:

~~~excel
=IF(
  OR(A2="",E2="",F2="",G2=""),
  "",
  ROUND(E2*F2*(1-G2),2)
)
~~~

Sao chép công thức xuống các hàng cần dùng. Ví dụ O301: `2 × 100 × (1 − 10%) = 180` nghìn VND.

Công thức trả trống khi thiếu OrderID, Qty, UnitPrice hoặc DiscountRate. Nó **không xác nhận Status**; KPI doanh thu hoàn tất vẫn phải lọc `COMPLETED`.

### 7.2. Công thức mảng cho cả cột

Google Sheets hỗ trợ `ARRAYFORMULA` để áp dụng phép tính theo một vùng:

~~~excel
=ARRAYFORMULA(
  IF(
    A2:A5000="",
    "",
    IF(
      (E2:E5000="")+(F2:F5000="")+(G2:G5000=""),
      "",
      ROUND(E2:E5000*F2:F5000*(1-G2:G5000),2)
    )
  )
)
~~~

Đặt **một lần tại I2**. Không nhập công thức thủ công vào I3:I5000 vì kết quả mảng cần mở rộng xuống các hàng bên dưới.

Công thức dùng vùng giới hạn đến hàng 5000 để tránh tính toán trên toàn cột không cần thiết. Khi dữ liệu có thể vượt mức đó, cần tăng giới hạn có kiểm soát hoặc dùng thiết kế nguồn/query phù hợp.

**Lưu ý vận hành:**

- Cột I là **cột công thức**, người nhập chỉ sửa A:H.
- Giữ vùng kết quả bên dưới I2 trống; dữ liệu cản đường có thể làm công thức mảng không mở rộng.
- Kiểm thử dòng có OrderID nhưng thiếu Qty/Price/Discount; công thức để trống để Audit phát hiện.
- Không coi `ARRAYFORMULA` là bước kiểm tra trùng khóa hoặc xác thực danh mục.
- Nếu người nhận tải xuống lại Excel, hãy kiểm tra công thức mảng có chuyển đổi đúng không; không giả định hành vi spill giống hệt Excel.

### 7.3. Kiểm tra tính toán theo dữ liệu mẫu

| OrderID | Qty × UnitPrice × (1 − Discount) | Net kỳ vọng |
|---|---|---:|
| O301 | 2 × 100 × 90% | 180 |
| O302 | 1 × 200 × 100% | 200 |
| O303 | 3 × 50 × 80% | 120 |
| O304 | 4 × 80 × 95% | 304 |
| O305 | 2 × 120 × 85% | 204 |
| O306 | 1 × 300 × 90% | 270 |
| O307 | 2 × 75 × 100% | 150 |
| O308 | 1 × 240 × 100% | 240 |

Tổng Net tất cả trạng thái là **1.668**. Nếu công thức chỉ tính cho `COMPLETED`, tổng sẽ là **1.344**; cần xác định rõ cột Net đang biểu diễn giá trị giao dịch hay KPI doanh thu đã ghi nhận.

## 8. FILTER, SORT, UNIQUE và QUERY trong Google Sheets

Google Sheets có các hàm lọc, sắp xếp và loại trùng hữu ích cho báo cáo. Cú pháp và cách tham chiếu không phải lúc nào cũng giống Excel; cần thử trong file đích và kiểm tra vùng kết quả.

### 8.1. FILTER danh sách giao dịch theo cửa hàng

Giả sử `J2` là mã cửa hàng cần xem. Tại vùng trống trên tab `07_Dashboard` hoặc tab chi tiết:

~~~excel
=IFNA(
  FILTER(
    '01_Transactions'!A2:I5000,
    '01_Transactions'!C2:C5000=$J$2,
    '01_Transactions'!H2:H5000="COMPLETED"
  ),
  "Không có giao dịch"
)
~~~

`FILTER` nhận nhiều điều kiện; trong ví dụ cả hai điều kiện đều phải đúng. Nếu J2 là HCM01, kết quả gồm O301, O304, O308.

Thông báo “Không có giao dịch” không phải một bản ghi. Đặt công thức ở vùng trống đủ rộng; không đặt chú thích hoặc tổng trong vùng kết quả có thể mở rộng.

### 8.2. SORT danh sách theo Net giảm dần

~~~excel
=IFNA(
  SORT(
    FILTER(
      '01_Transactions'!A2:I5000,
      '01_Transactions'!C2:C5000=$J$2,
      '01_Transactions'!H2:H5000="COMPLETED"
    ),
    9,FALSE
  ),
  "Không có giao dịch"
)
~~~

Cột thứ 9 là `Net_kVND`; `FALSE` nghĩa là sắp giảm dần. Kết quả HCM01:

| OrderID | Net_kVND |
|---|---:|
| O304 | 304 |
| O308 | 240 |
| O301 | 180 |

Nếu có hai đơn cùng Net, có thể thêm tiêu chí sắp xếp phụ, ví dụ `OrderDate` tăng dần hoặc `OrderID` tăng dần, để kết quả ổn định. Không để thứ tự thay đổi ngẫu nhiên giữa các lần làm mới nếu người dùng cần đối chiếu.

### 8.3. UNIQUE danh mục cửa hàng

~~~excel
=SORT(
  UNIQUE(
    FILTER(
      '01_Transactions'!C2:C5000,
      '01_Transactions'!C2:C5000<>""
    )
  )
)
~~~

Kết quả: **DN01, HCM01, HN01**. Dùng danh sách này làm đầu vào cho danh sách chọn hoặc bộ lọc; nếu danh mục cửa hàng chính thức nằm ở tab `02_Stores`, ưu tiên lấy từ danh mục đó thay vì suy ra từ giao dịch. Giao dịch chưa phát sinh ở một cửa hàng mới không nên làm cửa hàng đó biến mất khỏi danh mục.

### 8.4. QUERY tổng hợp theo cửa hàng

Google Sheets có hàm `QUERY`, sử dụng ngôn ngữ truy vấn kiểu Google Visualization API. Cú pháp **không phải SQL đầy đủ**; một số kiểu dữ liệu và biểu thức có quy tắc riêng.

~~~excel
=QUERY(
  '01_Transactions'!A1:I5000,
  "select C, sum(I) where H = 'COMPLETED' group by C order by sum(I) desc label sum(I) 'Net_kVND'",
  1
)
~~~

Kết quả:

| StoreCode | Net_kVND |
|---|---:|
| HCM01 | 724 |
| HN01 | 470 |
| DN01 | 150 |

Tham số cuối `1` khai báo vùng nguồn có một hàng tiêu đề. Nếu dữ liệu không có tiêu đề hoặc có nhiều dòng header, cần sửa tham số và vùng nguồn.

**Cảnh báo về kiểu dữ liệu:** trong một cột có lẫn số và văn bản, QUERY có thể xác định kiểu theo phần lớn dữ liệu và coi giá trị khác kiểu là null. Chuẩn hóa kiểu dữ liệu trước khi truy vấn; không dùng QUERY để che các ô tiền bị nhập dạng text.

### 8.5. Khi nào dùng SUMIFS, FILTER hay QUERY?

| Công cụ | Dùng khi | Kết quả |
|---|---|---|
| `SUMIFS` | Cần một số KPI theo các điều kiện | Một giá trị |
| `FILTER` | Cần các dòng giao dịch thỏa điều kiện | Danh sách nhiều dòng |
| `SORT(FILTER(...))` | Cần danh sách đã lọc và sắp xếp | Danh sách nhiều dòng có thứ tự |
| `UNIQUE` | Cần danh mục giá trị riêng biệt | Danh sách không trùng |
| `QUERY` | Cần lọc, nhóm, tổng hợp và chọn cột trong một biểu thức | Bảng kết quả |
| PivotTable | Cần giao diện nhóm/lọc tương tác | Báo cáo tổng hợp có thể refresh |

Không dùng QUERY cho mọi thứ chỉ vì nó giống SQL. Công thức ngắn và rõ nhất cho nhu cầu thực tế thường dễ bảo trì hơn.

## 9. Danh sách chọn, named ranges và kiểm soát dữ liệu nhập

### 9.1. Danh mục chuẩn

Trên tab `02_Stores`, giữ danh sách mã cửa hàng duy nhất, tên và vùng. Trên một tab danh mục khác hoặc khu vực riêng, có thể lưu sản phẩm và trạng thái.

| Status hợp lệ | Ý nghĩa |
|---|---|
| COMPLETED | Đơn đã hoàn tất theo quy tắc nguồn |
| PENDING | Đang chờ xử lý |
| CANCELLED | Đã hủy |

Mã là khóa; tên hiển thị có thể thay đổi theo chuẩn hóa. Không dùng tên cửa hàng tự do làm khóa liên kết nếu các hệ thống khác đang dùng `StoreCode`.

### 9.2. Tạo dropdown bằng Data validation

Trong Google Sheets:

1. Chọn vùng cần nhập, ví dụ `01_Transactions!C2:C5000`.
2. Mở **Data → Data validation → Add rule**.
3. Chọn tiêu chí **Dropdown (from a range)**.
4. Chọn vùng danh mục cửa hàng trong `02_Stores`.
5. Chọn cách xử lý dữ liệu ngoài danh sách: **Reject input** khi bắt buộc mã chuẩn, hoặc **Show a warning** khi nghiệp vụ có ngoại lệ được phép.
6. Lưu quy tắc và thử cả mã hợp lệ, mã không tồn tại, ô trống.

Tạo tương tự cho ProductCode và Status. Có thể dùng **Named ranges** để công thức dễ đọc; tuy nhiên, cần kiểm tra tên vùng và quy tắc validation khi thêm mã mới hoặc đổi tên tab.

### 9.3. Ràng buộc số, ngày và chiết khấu

| Trường | Quy tắc đề xuất | Ví dụ |
|---|---|---|
| OrderDate | Is valid date, trong kỳ báo cáo | 01–30/11/2026 |
| Qty | Number, integer, từ 1 đến 50 | 2 |
| UnitPrice_kVND | Number lớn hơn 0 và không quá 500 | 100 |
| DiscountRate | Number từ 0 đến 0,30 | 10% |
| Status | Dropdown từ danh mục chuẩn | COMPLETED |

Data validation giúp giảm lỗi khi nhập trực tiếp, nhưng **không thay thế audit sau khi dán, import hoặc đồng bộ**. Thay đổi StoreCode sau khi chọn ProductCode cũng có thể làm cặp mã cũ không còn hợp lệ; cần kiểm tra lại tổ hợp.

### 9.4. Cột kiểm tra sau nhập

Ví dụ cột `J: RowCheck`:

~~~excel
=IF(
  A2="",
  "",
  IF(
    OR(B2="",C2="",D2="",E2="",F2="",G2="",H2=""),
    "INCOMPLETE",
    IF(
      OR(NOT(ISNUMBER(B2)),NOT(ISNUMBER(E2)),NOT(ISNUMBER(F2)),NOT(ISNUMBER(G2))),
      "INVALID_TYPE",
      IF(
        OR(E2<1,E2<>INT(E2),F2<=0,G2<0,G2>0.3),
        "INVALID_VALUE",
        "OK"
      )
    )
  )
)
~~~

Sao chép xuống phạm vi nhập hoặc dùng ARRAYFORMULA phù hợp. Cột kiểm tra này chưa xác minh khóa duy nhất hay mã có tồn tại trong danh mục; nên bổ sung COUNTIF/COUNTIFS hoặc bước kiểm tra riêng trước khi phát hành.

### 9.5. Bảo vệ vùng công thức và danh mục

Dùng **Data → Protect sheets and ranges** để hạn chế ai được sửa cột công thức, danh mục và vùng tổng hợp. Chỉ mở quyền nhập ở các cột cần thiết.

Bảo vệ vùng giúp tránh sửa nhầm; **không phải bảo mật dữ liệu**. Người có quyền xem workbook có thể vẫn xem các tab được bảo vệ. Nếu người nhận không được phép xem raw data, cần tách file hoặc chỉ chia sẻ tập dữ liệu đã lọc/phân quyền.


## 10. PivotTable và báo cáo tổng hợp

PivotTable trong Google Sheets phù hợp khi người dùng cần nhóm dữ liệu theo cửa hàng, sản phẩm, trạng thái hoặc kỳ mà không phải viết công thức riêng cho từng nhóm.

### 10.1. Tạo PivotTable

1. Chọn vùng dữ liệu có tiêu đề trên tab `01_Transactions`, ví dụ `A1:I5000`.
2. Mở **Insert → Pivot table** và chọn tạo trên sheet mới hoặc vị trí phù hợp.
3. Trong Pivot table editor, thêm `StoreCode` vào **Rows**.
4. Thêm `Status` vào **Filters** và chỉ chọn `COMPLETED`.
5. Thêm `Net_kVND` vào **Values**, xác nhận phép tổng hợp là **SUM**.
6. Đặt tên tab kết quả là `06_Pivot`; ghi rõ kỳ và đơn vị.
7. So tổng Grand Total với công thức `SUMIFS` độc lập.

Kết quả mẫu:

| StoreCode | SUM Net COMPLETED (nghìn VND) |
|---|---:|
| HCM01 | 724 |
| HN01 | 470 |
| DN01 | 150 |
| **Grand Total** | **1.344** |

Nếu PivotTable dùng vùng nguồn cố định đến hàng 5000, dữ liệu mới trong vùng này có thể được đưa vào theo phạm vi đã chọn; dòng vượt ra ngoài vùng cần được mở rộng nguồn. Không giả định mọi PivotTable tự nhận mọi hàng được thêm ở bất kỳ vị trí nào.

### 10.2. Pivot theo tháng và trạng thái

Có thể thêm `OrderDate` vào Rows rồi nhóm theo tháng nếu dữ liệu ngày hợp lệ. Nếu cần báo cáo nhiều năm, nên có cột `MonthStart` hoặc `YearMonth` rõ ràng; không nhóm theo tên tháng đơn lẻ vì tháng 11/2025 và 11/2026 có thể bị gộp.

### 10.3. Slicer và filter views

- **Filter:** áp dụng bộ lọc cho vùng dữ liệu; có thể ảnh hưởng cách nhìn của những người cùng chỉnh file.
- **Filter view:** tạo một chế độ lọc riêng để từng người xem dữ liệu theo nhu cầu mà không làm thay đổi góc nhìn của đồng nghiệp.
- **Slicer:** có thể điều khiển PivotTable hoặc biểu đồ có cùng tập dữ liệu phù hợp; không nên giả định slicer sẽ lọc mọi công thức SUMIFS trên workbook.

Nếu dashboard có KPI dùng công thức và biểu đồ dùng PivotTable, cần kiểm tra chúng **cùng nhận một lựa chọn lọc** hay không. Nếu không, ghi rõ phạm vi hoặc thiết kế bộ lọc điều khiển chung.

## 11. Thiết kế dashboard dễ đọc và dễ kiểm tra

Một dashboard trên Google Sheets nên trả lời nhanh ba câu hỏi: **kết quả là bao nhiêu, so với mục tiêu thế nào, và cần điều tra ở đâu?**

### 11.1. Bố cục đề xuất

| Vùng | Nội dung |
|---|---|
| Hàng đầu | Tiêu đề, kỳ báo cáo, as-of, đơn vị, người sở hữu |
| KPI cards | Net COMPLETED, Target, Attainment %, số đơn |
| Phân tích | Doanh thu theo cửa hàng, theo thời gian, theo trạng thái |
| Ngoại lệ | Dòng thiếu mã, thiếu Target, trạng thái chưa hoàn tất, lỗi dữ liệu |
| Hướng dẫn | Định nghĩa KPI, bộ lọc đang áp dụng, cách liên hệ chủ báo cáo |

Ví dụ KPI theo cửa hàng:

| StoreCode | Actual COMPLETED | Target | Attainment |
|---|---:|---:|---:|
| HCM01 | 724 | 700 | 103,43% |
| HN01 | 470 | 500 | 94,00% |
| DN01 | 150 | 200 | 75,00% |
| **Total** | **1.344** | **1.400** | **96,00%** |

**Grand Total Attainment** được tính `1.344/1.400 = 96%`, không phải trung bình cộng ba tỷ lệ cửa hàng (90,81%). Nếu muốn hiển thị trung bình cửa hàng, phải đặt tên riêng là **Average Store Attainment**.

### 11.2. Tạo biểu đồ

Chọn bảng tổng hợp đã kiểm tra rồi dùng **Insert → Chart**. Chọn loại biểu đồ theo câu hỏi:

- **Column/Bar:** so doanh thu giữa cửa hàng.
- **Line:** xem xu hướng theo thời gian.
- **Stacked column:** so cơ cấu khi các thành phần không chồng lấn và có cùng đơn vị.
- **Combo chart:** dùng khi hai chuỗi có thang đo khác nhau, nhưng cần nhãn trục rõ.
- **Scorecard/KPI:** chỉ hiển thị số tổng đã được kiểm tra và có đơn vị.

Không tạo biểu đồ trực tiếp từ bảng nguồn có dòng tổng, ghi chú hoặc dữ liệu lỗi. Trước khi vẽ, kiểm thứ tự kỳ, đơn vị, filter và cách xử lý giá trị trống.

### 11.3. Định dạng có điều kiện và cảnh báo

Có thể dùng **Format → Conditional formatting** để tô các dòng chưa đạt mục tiêu hoặc cần kiểm tra. Ví dụ:

- Attainment dưới 100%: đánh dấu cần xem xét.
- `RowCheck` khác `OK`: đánh dấu lỗi dữ liệu.
- Target bằng 0 hoặc thiếu: hiển thị trạng thái riêng.

Màu chỉ là tín hiệu hỗ trợ. Hãy thêm nhãn như `MISSING_TARGET`, `ZERO_TARGET`, `NEED_REVIEW`; không dùng đỏ/xanh làm cách truyền tải duy nhất.

## 12. Chia sẻ, phân quyền và bảo vệ dữ liệu

### 12.1. Vai trò chia sẻ

Google Sheets thường có các vai trò chia sẻ chính:

- **Viewer:** xem nội dung.
- **Commenter:** xem và bình luận.
- **Editor:** sửa nội dung trong phạm vi quyền được cấp.

Chia sẻ theo **người hoặc nhóm cần dùng**, không đặt “Anyone with the link” nếu dữ liệu chưa được phép công khai. Kiểm tra quyền kế thừa từ thư mục Drive và quy định của tổ chức.

### 12.2. Protected sheets and ranges không phải RLS

Có thể bảo vệ tab công thức, danh mục hoặc vùng KPI qua **Data → Protect sheets and ranges** để giới hạn ai được chỉnh sửa. Nhưng điều đó **không che dữ liệu khỏi người có quyền xem workbook**.

Nếu một nhóm chỉ được xem cửa hàng HCM01, không gửi cả bảng giao dịch HN01/DN01 rồi chỉ ẩn tab. Hãy tạo **tệp hoặc tập dữ liệu đã lọc theo quyền** ở nguồn phù hợp; kiểm tra cả bản tải xuống và quyền chia sẻ.

### 12.3. Kiểm soát nhập và duyệt

- Người nhập chỉ được sửa cột được giao.
- Người quản lý danh mục duyệt mã mới và thay đổi hiệu lực.
- Người kiểm tra BI xác nhận `08_Audit` trước khi phát hành.
- Dùng **Version history → See version history** để xem lịch sử chỉnh sửa và khôi phục phiên bản khi cần.
- Đặt tên phiên bản quan trọng, ví dụ `Approved_2026-11` hoặc `Published_2026-11-v1`, theo chính sách tổ chức.
- Ghi lại người duyệt và thời điểm phát hành trong `00_Readme` hoặc vùng metadata.

Lịch sử phiên bản hỗ trợ truy vết, nhưng không thay thế nhật ký nghiệp vụ hoặc kho dữ liệu có quản lý nếu cần audit chính thức.

## 13. Làm mới dữ liệu và kết nối workbook

### 13.1. Quy trình refresh thủ công

Với báo cáo nhận file POS hằng ngày:

1. Nhận file từ nguồn được phê duyệt.
2. Kiểm tra định dạng, kỳ, timezone, mã, kiểu số và tiêu đề.
3. Nạp vào vùng staging hoặc thay dữ liệu ở `01_Transactions` theo quy trình được duyệt.
4. Chạy kiểm tra số dòng, trùng OrderID, giá trị Net, Status và mã cửa hàng.
5. Xác nhận các công thức, PivotTable và biểu đồ đã cập nhật.
6. Đối soát tổng Net COMPLETED và Target.
7. Ghi `last_refresh_at`, nguồn, batch/file ID và trạng thái PASS/FAIL.
8. Chỉ chuyển dashboard sang trạng thái đã phát hành khi kiểm tra đạt.

Không dán file mới lên vùng dữ liệu đã có công thức hoặc validation mà chưa kiểm thử; thao tác paste có thể thay đổi định dạng, công thức hoặc quy tắc nhập.

### 13.2. IMPORTRANGE giữa hai Google Sheets

Khi cần đọc dữ liệu từ một spreadsheet khác, Google Sheets có hàm `IMPORTRANGE`:

~~~excel
=IMPORTRANGE(
  "spreadsheet_url",
  "01_Transactions!A1:I5000"
)
~~~

Lần đầu kết nối có thể yêu cầu người dùng **Allow access**. Cần biết:

- Người thực hiện phải có quyền truy cập nguồn.
- Khi nguồn thay đổi, dữ liệu đích có thể cập nhật với độ trễ; không coi đây là luồng đồng bộ tức thời.
- Nhiều lớp IMPORTRANGE lồng nhau có thể làm workbook chậm và khó truy vết.
- Không dùng IMPORTRANGE để vượt qua quyền truy cập hoặc chia sẻ dữ liệu người nhận không được phép xem.
- Ghi nguồn, thời điểm cập nhật và trạng thái kiểm tra ở workbook đích.

Nếu báo cáo quan trọng, cân nhắc quy trình nạp dữ liệu được quản trị hoặc bảng dữ liệu tập trung thay vì phụ thuộc chuỗi tham chiếu giữa nhiều file.

### 13.3. Apps Script và tự động hóa

Google Apps Script có thể hỗ trợ các tác vụ như chuẩn hóa dữ liệu, tạo bản snapshot, gửi thông báo hoặc chạy tác vụ theo lịch. Nhưng:

- **VBA không tự chuyển thành Apps Script**; cần viết lại bằng JavaScript theo API của Google.
- Script có thể cần quyền người dùng và phê duyệt truy cập.
- Trigger, hạn mức thực thi và quyền sở hữu script cần được quản trị.
- Không đưa mật khẩu, token hoặc bí mật vào ô tính hoặc mã chia sẻ.
- Không gửi email/báo cáo tự động cho danh sách người nhận chưa được chủ sở hữu phê duyệt.
- Có log lỗi, trạng thái lần chạy và cách chạy lại an toàn; tránh tạo bản ghi trùng khi trigger chạy lặp.

Với tác vụ lặp lại đơn giản, có thể bắt đầu bằng quy trình thủ công có checklist; chỉ tự động hóa khi đã xác định đầu vào, quyền, lỗi và cách phục hồi.

## 14. Chuyển workbook Excel: những điểm phải kiểm tra

### 14.1. Quy trình chuyển tệp

1. Giữ nguyên **bản Excel gốc** làm bản đối chiếu và phương án quay lại.
2. Tải tệp `.xlsx` lên Google Drive.
3. Mở bằng Google Sheets và chọn **File → Save as Google Sheets** nếu cần chuyển thành định dạng Sheets.
4. Kiểm tra tên tab, công thức, định dạng, ngày, số, named ranges, validation, biểu đồ và PivotTable.
5. Xây dựng lại các phần không tương thích: Power Query, Power Pivot/DAX, VBA, kết nối ngoài hoặc logic phức tạp.
6. Chạy bộ kiểm thử trên **bản Google Sheets đã chuyển đổi**, không chỉ so giao diện.
7. Chốt người sở hữu, quyền chia sẻ và quy trình refresh trước khi thay thế workbook cũ.

### 14.2. Các tính năng cần rà soát riêng

| Thành phần Excel | Khi chuyển sang Google Sheets |
|---|---|
| Công thức cơ bản như `SUMIFS`, `COUNTIFS` | Thường có hàm tương ứng; kiểm cú pháp, locale và kết quả |
| FILTER, SORT, UNIQUE | Có hàm tương ứng trong Sheets; vẫn cần kiểm phạm vi, kiểu dữ liệu và hành vi kết quả |
| XLOOKUP | Có thể dùng hàm tương ứng nếu được hỗ trợ; kiểm khớp chính xác và trường hợp không tìm thấy |
| Structured references của Excel Table | Có thể cần thay bằng tham chiếu vùng hoặc thiết kế lại công thức |
| Power Query | Không chuyển thành quy trình query tương đương tự động; xem xét Sheets formulas, Apps Script hoặc ETL |
| Power Pivot/Data Model và DAX | Không tự chuyển thành mô hình measure tương đương; cần thiết kế lại hoặc dùng nền tảng BI |
| VBA/Macro | VBA không chạy như VBA trong Sheets; cần viết lại bằng Apps Script nếu thực sự cần |
| PivotTable | Kiểm tra lại trường, phép tổng hợp, filter, nguồn và khả năng refresh |
| Slicer, biểu đồ, conditional formatting | Kiểm tương tác, phạm vi nguồn và cách hiển thị |
| External links và connections | Xác thực nguồn, quyền và độ trễ; có thể cần thay bằng IMPORTRANGE hoặc pipeline |

Không phải tính năng nào cũng mất khi import; mức chuyển đổi phụ thuộc loại đối tượng, phiên bản và cấu trúc workbook. **Chỉ xác nhận tương thích sau khi thử đúng tệp và đúng quy trình người dùng cần.**

### 14.3. Những khác biệt công thức thường gặp

- Công thức Excel dùng structured references như `tblSales[Net_kVND]` có thể phải đổi thành tham chiếu vùng hoặc công thức khác.
- Tên hàm, đối số và khả năng hỗ trợ có thể khác; không giả định mọi hàm DAX/Excel có cùng tên và ngữ nghĩa trong Sheets.
- Dấu phân cách tham số và cách hiểu ngày/số phụ thuộc locale.
- Google Sheets có `QUERY`, nhưng đó là ngôn ngữ truy vấn riêng, **không phải SQL đầy đủ**.
- Mảng kết quả và `ARRAYFORMULA` có hành vi riêng; kiểm vùng tràn và công thức nhập một ô.
- Công thức liên kết tới file khác cần quyền và có thể cập nhật chậm.

Nếu công thức chuyển đổi cho ra số, vẫn cần so với **bản Excel gốc trên cùng dữ liệu và cùng bộ lọc**. Số hiển thị giống nhau ở một dòng chưa chứng minh toàn bộ workbook tương thích.


## 15. Xây dựng tab Summary với công thức kiểm chứng được

### 15.1. Bố cục tab Summary

Trên tab `05_Summary`:

- `J1`: kỳ báo cáo, ví dụ ngày đầu tháng `01/11/2026`.
- `A1:F1`: StoreCode, Actual COMPLETED, Target, Attainment, Completed Orders, Target Status.
- `A2:A4`: HCM01, HN01, DN01.
- `A5`: Total.

Tại B2 — Actual COMPLETED:

~~~excel
=SUMIFS(
  '01_Transactions'!$I$2:$I$5000,
  '01_Transactions'!$C$2:$C$5000,$A2,
  '01_Transactions'!$H$2:$H$5000,"COMPLETED"
)
~~~

Tại C2 — Target theo tháng và cửa hàng:

~~~excel
=IF(
  COUNTIFS('03_Targets'!$A$2:$A$1000,$J$1,'03_Targets'!$B$2:$B$1000,$A2)=0,
  "",
  IF(
    COUNTIFS('03_Targets'!$A$2:$A$1000,$J$1,'03_Targets'!$B$2:$B$1000,$A2)>1,
    "DUPLICATE_TARGET",
    SUMIFS(
      '03_Targets'!$C$2:$C$1000,
      '03_Targets'!$A$2:$A$1000,$J$1,
      '03_Targets'!$B$2:$B$1000,$A2
    )
  )
)
~~~

Công thức này giả định `03_Targets` có cột A là Month, B là StoreCode và C là TargetNet. Trong triển khai thật, phải kiểm **một dòng Target duy nhất** cho mỗi Month × Store × PlanVersion được chọn; nếu có hai phiên bản, không SUM cả hai một cách vô thức.

Tại D2 — Attainment:

~~~excel
=IF(NOT(ISNUMBER(C2)),"",IF(C2=0,"",B2/C2))
~~~

Tại E2 — số đơn COMPLETED:

~~~excel
=COUNTIFS(
  '01_Transactions'!$C$2:$C$5000,$A2,
  '01_Transactions'!$H$2:$H$5000,"COMPLETED"
)
~~~

Trong bộ dữ liệu này mỗi dòng là một đơn nên COUNTIFS đếm được số đơn. Nếu nguồn có nhiều dòng sản phẩm cho cùng OrderID, hãy đếm khóa đơn duy nhất hoặc tổng hợp về grain đơn trước khi tính.

Tại F2 — trạng thái mục tiêu:

~~~excel
=IF(
  C2="","MISSING_TARGET",
  IF(C2="DUPLICATE_TARGET","DUPLICATE_TARGET",
    IF(NOT(ISNUMBER(C2)),"INVALID_TARGET",
      IF(C2=0,"ZERO_TARGET","OK")
    )
  )
)
~~~

Sao chép B2:F2 xuống hàng 4.

### 15.2. Tính Grand Total đúng

Tại hàng 5:

~~~excel
B5 = SUM(B2:B4)
C5 = SUM(C2:C4)
D5 = IF(C5=0,"",B5/C5)
E5 = SUM(E2:E4)
~~~

Đây là các công thức riêng cho từng ô, không phải một công thức nhiều dòng nhập nguyên khối. Kết quả:

| StoreCode | Actual | Target | Attainment | Orders |
|---|---:|---:|---:|---:|
| HCM01 | 724 | 700 | 103,43% | 3 |
| HN01 | 470 | 500 | 94,00% | 2 |
| DN01 | 150 | 200 | 75,00% | 1 |
| **Total** | **1.344** | **1.400** | **96,00%** | **6** |

**Không dùng `AVERAGE(D2:D4)` tại D5** để tính Attainment toàn bộ. Trung bình đơn giản khoảng **90,81%** trả lời một câu hỏi khác: mức đạt trung bình của một cửa hàng khi mỗi cửa hàng có trọng số như nhau.

### 15.3. Tỷ lệ theo vùng

Nếu thêm Region từ `02_Stores`, có thể tổng hợp theo vùng bằng `SUMIFS` hoặc PivotTable. Ví dụ vùng Nam có HCM01 Actual **724**, Target **700**, Attainment **103,43%**; vùng Bắc có HN01 Actual **470**, Target **500**, Attainment **94,00%**; vùng Trung có DN01 Actual **150**, Target **200**, Attainment **75,00%**.

Ở bộ mẫu mỗi vùng chỉ có một cửa hàng. Nếu có nhiều cửa hàng trong vùng, tỷ lệ vùng phải là **tổng Actual vùng / tổng Target vùng**, không phải trung bình các tỷ lệ cửa hàng trừ khi chỉ số được đặt tên rõ là Average Store Attainment.

## 16. Kiểm tra dữ liệu và đối soát trước khi phát hành

### 16.1. Các phép kiểm tra cơ bản

Tab `08_Audit` nên có tối thiểu:

| Kiểm tra | Công thức/ví dụ | Kết quả mẫu |
|---|---|---:|
| Số dòng có OrderID | `=COUNTA('01_Transactions'!A2:A5000)` | 8 |
| Số đơn COMPLETED | `=COUNTIF('01_Transactions'!H2:H5000,"COMPLETED")` | 6 |
| Tổng Net mọi trạng thái | `=SUM('01_Transactions'!I2:I5000)` | 1.668 |
| Tổng Net COMPLETED | `=SUMIFS('01_Transactions'!I2:I5000,'01_Transactions'!H2:H5000,"COMPLETED")` | 1.344 |
| Tổng Target | `=SUM('03_Targets'!C2:C1000)` | 1.400 |
| Số mã cửa hàng trong danh mục | `=COUNTA('02_Stores'!A2:A100)` | 3 |

### 16.2. Phát hiện OrderID trùng

Nếu một dòng là một đơn và OrderID phải duy nhất, thêm cột kiểm tra:

~~~excel
=IF(
  A2="",
  "",
  IF(COUNTIF($A$2:$A$5000,A2)>1,"DUPLICATE_ORDER","OK")
)
~~~

Nếu OrderID chỉ duy nhất trong từng nguồn hoặc cửa hàng, phải kiểm khóa ghép bằng COUNTIFS, ví dụ SourceSystem + StoreCode + OrderID. Không dùng COUNTIF trên một cột nếu khóa nghiệp vụ cần nhiều thành phần.

### 16.3. Kiểm tra mã không tồn tại

Ví dụ kiểm StoreCode có trong danh mục:

~~~excel
=IF(
  C2="",
  "MISSING_STORE",
  IF(COUNTIF('02_Stores'!$A$2:$A$100,C2)=0,"UNKNOWN_STORE","OK")
)
~~~

Tương tự kiểm ProductCode với danh mục sản phẩm và Status với tập trạng thái được duyệt. Một dropdown hợp lệ không đảm bảo dữ liệu dán/import không chứa mã ngoài danh mục.

### 16.4. Kiểm tra tổng tỷ lệ và đơn vị

- Đối chiếu **Actual COMPLETED = 1.344**, không phải tổng mọi trạng thái 1.668.
- Đối chiếu **Target = 1.400**, đúng kỳ và đúng phiên bản.
- Attainment toàn bộ **96%**; không lấy trung bình tỷ lệ cửa hàng.
- Mọi giá trị tiền trong bảng mẫu đều là **nghìn VND**; nếu dashboard hiển thị triệu VND, phải chia 1.000 và ghi nhãn.
- Kiểm tra các trường ngày thực sự là Date, không phải chuỗi.
- Khi refresh, ghi thời điểm, nguồn và batch ID để tái hiện số liệu.

### 16.5. Trạng thái phát hành

Có thể đặt cột `AuditStatus` với các giá trị:

- `PASS`: mọi kiểm tra bắt buộc đạt.
- `NEED_REVIEW`: có dòng lỗi hoặc thiếu dữ liệu cần người xử lý.
- `STALE`: dữ liệu chưa được refresh theo lịch.
- `NOT_APPROVED`: chưa có xác nhận của chủ nghiệp vụ.

Không đổi trạng thái sang PASS chỉ vì dashboard không hiển thị lỗi công thức. Phải kiểm dữ liệu, quyền và tổng KPI.

## 17. Quy trình vận hành và quản trị workbook

### 17.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| Chủ nghiệp vụ | Duyệt định nghĩa doanh thu, Target, trạng thái và kỳ |
| Chủ dữ liệu | Cung cấp nguồn, schema, thời điểm và chất lượng dữ liệu |
| Người quản lý danh mục | Quản lý StoreCode, ProductCode, hiệu lực mã |
| Người thiết kế Sheets | Tổ chức tab, công thức, PivotTable và dashboard |
| Người kiểm tra BI | Đối soát số dòng, tổng, ngoại lệ và quyền |
| Người phát hành | Chốt phiên bản, trạng thái và nhóm người nhận |

Một người có thể kiêm nhiều vai trò ở nhóm nhỏ, nhưng trách nhiệm **duyệt nghiệp vụ** và **sửa dữ liệu nguồn** cần được phân định rõ.

### 17.2. Chu trình cập nhật

~~~mermaid
flowchart TD
    A[Nhận file nguồn và metadata] --> B[Kiểm tra locale, schema, kỳ và quyền]
    B --> C[Nạp vào tab Transactions]
    C --> D[Tính Net và chạy Audit]
    D --> E{Dữ liệu đạt?}
    E -- Không --> F[Đưa lỗi vào danh sách xử lý]
    F --> C
    E -- Có --> G[Cập nhật Summary, Pivot và Dashboard]
    G --> H[Đối soát KPI với nguồn]
    H --> I{Chủ nghiệp vụ duyệt?}
    I -- Không --> F
    I -- Có --> J[Ghi version, as-of và phát hành]
~~~

Quy trình này có thể bắt đầu thủ công. Khi tự động hóa bằng Apps Script hoặc kết nối nguồn, vẫn giữ các bước kiểm tra và trạng thái phát hành; automation không tự chứng minh số liệu đúng.

### 17.3. Lưu phiên bản và tài liệu

Trong `00_Readme`, ghi:

- Mục đích workbook và nhóm người dùng.
- Chủ sở hữu nghiệp vụ, chủ dữ liệu và người hỗ trợ.
- Định nghĩa KPI, trạng thái được tính, grain và khóa.
- Kỳ, timezone, đơn vị tiền và quy tắc làm tròn.
- Nguồn dữ liệu, cách refresh và giới hạn cập nhật.
- Thời điểm gần nhất đã kiểm tra, trạng thái PASS/FAIL và người duyệt.
- Cách yêu cầu mã mới hoặc báo lỗi dữ liệu.

Trước một lần phát hành lớn, đặt tên phiên bản trong **Version history**. Khi sửa công thức hoặc đổi định nghĩa KPI, lưu phiên bản và ghi thay đổi; không âm thầm thay kết quả đã công bố.

## 18. Kiểm thử nghiệm thu khi chuyển từ Excel sang Sheets

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Mở file chuyển đổi và kiểm tên tab | Đúng cấu trúc, không thiếu tab thiết yếu |
| **AC-02** | Kiểm locale và timezone | Ngày, số, phần trăm và múi giờ đúng cấu hình |
| **AC-03** | Kiểm mã có số 0 đầu | OrderID/StoreCode giữ nguyên kiểu Text |
| **AC-04** | Tính Net từng dòng | 180, 200, 120, 304, 204, 270, 150, 240 |
| **AC-05** | Tổng Net mọi trạng thái | **1.668 nghìn VND** |
| **AC-06** | Tổng Net COMPLETED | **1.344 nghìn VND** |
| **AC-07** | Tổng COMPLETED theo cửa hàng | HCM01 724, HN01 470, DN01 150 |
| **AC-08** | Target theo cửa hàng | HCM01 700, HN01 500, DN01 200 |
| **AC-09** | Grand Total Attainment | **96,00%**, không phải trung bình 90,81% |
| **AC-10** | Chọn FILTER HCM01 + COMPLETED | O301, O304, O308 |
| **AC-11** | SORT Net giảm dần | O304/304, O308/240, O301/180 |
| **AC-12** | UNIQUE StoreCode | DN01, HCM01, HN01 |
| **AC-13** | QUERY theo cửa hàng | 724, 470, 150 cho ba cửa hàng |
| **AC-14** | Dropdown StoreCode | Chỉ nhận mã hợp lệ theo chính sách |
| **AC-15** | Dán mã ngoài danh mục | Audit phát hiện UNKNOWN_STORE |
| **AC-16** | Thêm giao dịch mới trong vùng nguồn | Công thức, Pivot và dashboard nhận đúng dòng mới |
| **AC-17** | Thêm dòng vượt phạm vi nguồn | Phát hiện cần mở rộng vùng; không bỏ sót âm thầm |
| **AC-18** | Thay đổi Target | Summary tính lại theo tháng/cửa hàng và kiểm phiên bản kế hoạch |
| **AC-19** | Refresh PivotTable/IMPORTRANGE | Trạng thái cập nhật và tổng được xác minh |
| **AC-20** | Kiểm quyền Viewer/Editor | Viewer không sửa; Editor chỉ sửa đúng vùng được cấp |
| **AC-21** | Người không được xem dữ liệu cửa hàng khác | Không truy cập raw data qua tab ẩn hoặc bản tải xuống |
| **AC-22** | Chuyển công thức/biểu đồ từ Excel | Kết quả và tương tác thiết yếu đã được kiểm trên Sheets |
| **AC-23** | Công thức lỗi hoặc nguồn trống | Audit báo rõ, không đổi lỗi thành 0 giả |
| **AC-24** | Đối chiếu với Excel gốc cùng snapshot | Tổng, số dòng và KPI khớp theo định nghĩa đã thống nhất |

Mỗi ca kiểm thử cần ghi phiên bản tệp, nguồn, kỳ, filter, thao tác, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Nếu một tính năng không được chuyển đổi, ghi rõ cách thay thế và người chịu trách nhiệm.

## 19. Bài tập thực hành độc lập

Một nhóm BI cần chuyển báo cáo POS từ Excel sang Google Sheets cho kỳ **12/2026**. Mỗi dòng là một đơn, tiền tính bằng **nghìn VND**, dữ liệu giả lập dưới đây không cộng với ví dụ ở mục 4.

| OrderID | OrderDate | StoreCode | Qty | UnitPrice_kVND | DiscountRate | Status |
|---|---|---|---:|---:|---:|---|
| S401 | 02/12/2026 | HCM01 | 2 | 100 | 10% | COMPLETED |
| S402 | 03/12/2026 | HN01 | 1 | 250 | 0% | COMPLETED |
| S403 | 04/12/2026 | HCM01 | 3 | 40 | 0% | PENDING |
| S404 | 05/12/2026 | DN01 | 2 | 80 | 5% | COMPLETED |
| S405 | 06/12/2026 | HN01 | 2 | 120 | 10% | CANCELLED |
| S406 | 07/12/2026 | HCM01 | 1 | 300 | 0% | COMPLETED |

**Target theo cửa hàng:**

| StoreCode | TargetNet_kVND |
|---|---:|
| HCM01 | 500 |
| HN01 | 300 |
| DN01 | 200 |

### Yêu cầu

1. Đề xuất tên và chức năng ít nhất sáu tab, phân biệt nguồn, danh mục, mục tiêu, tính toán, báo cáo và audit.
2. Nêu cài đặt locale/timezone cần kiểm tra trước khi nhập ngày 02/12/2026.
3. Viết công thức tính Net theo dòng và tổng Net của các giao dịch COMPLETED.
4. Viết SUMIFS tính Actual COMPLETED theo StoreCode, VLOOKUP hoặc SUMIFS để lấy Target, và công thức Attainment có xử lý Target=0.
5. Tạo danh sách giao dịch COMPLETED của HCM01 bằng FILTER, sắp Net giảm dần.
6. Viết QUERY tổng hợp Net COMPLETED theo cửa hàng.
7. Đề xuất Data validation cho StoreCode và Status; giải thích vì sao vẫn cần audit sau paste/import.
8. Tính Attainment tổng bằng tổng Actual chia tổng Target; so với trung bình không trọng số của các tỷ lệ cửa hàng.
9. Nêu cách bảo vệ công thức, chia sẻ Viewer/Editor và ghi phiên bản trước phát hành.
10. Nêu ít nhất năm ca kiểm thử khi so bản Google Sheets với Excel gốc.

### Gợi ý tự đối chiếu

- Net S401: `2 × 100 × 90% = 180`.
- Net S402: `1 × 250 = 250`.
- Net S403: `3 × 40 × 100% = 120` (PENDING, không tính KPI COMPLETED).
- Net S404: `2 × 80 × 95% = 152`.
- Net S405: `2 × 120 × 90% = 216` (CANCELLED, không tính KPI COMPLETED).
- Net S406: `1 × 300 = 300`.
- Tổng Net mọi trạng thái = `180+250+120+152+216+300 = 1.218` nghìn VND.
- Tổng Net COMPLETED = `180+250+152+300 = 882` nghìn VND.
- Actual COMPLETED: HCM01 **480**, HN01 **250**, DN01 **152**.
- Tổng Target = `500+300+200 = 1.000`.
- Attainment tổng = `882/1.000 = 88,20%`.
- Tỷ lệ cửa hàng: HCM01 **96%**, HN01 **83,33%**, DN01 **76%**; trung bình không trọng số khoảng **85,11%**, khác Attainment tổng **88,20%**.
- HCM01 COMPLETED có hai đơn S401/180 và S406/300; sau SORT giảm dần: S406/300 rồi S401/180.
- QUERY tổng hợp COMPLETED: HCM01 480, HN01 250, DN01 152.

## 20. Lỗi thường gặp và checklist trước phát hành

### 20.1. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ upload rồi coi workbook đã chuyển hoàn chỉnh | Mất hoặc thay đổi công thức, macro, query và tương tác | Lập danh sách tính năng, chuyển và test từng phần |
| Không thống nhất locale | Ngày 03/11 bị đọc thành 11/03; số tiền sai | Đặt Locale và timezone trước khi nhập |
| Mã định danh bị đọc thành số | Mất số 0 đầu, sai khóa | Định dạng Plain text từ đầu |
| Trộn số và text trong cột tiền | SUM/QUERY cho kết quả thiếu | Chuẩn hóa kiểu dữ liệu và audit |
| Công thức mảng bị chặn | ARRAYFORMULA không mở rộng | Giữ vùng đầu ra trống, không nhập tay vào ô con |
| Dùng QUERY như SQL đầy đủ | Cú pháp hoặc kết quả không như mong đợi | Học cú pháp QUERY riêng và kiểm đầu ra |
| Lấy danh mục từ giao dịch hiện có | Mã cửa hàng chưa phát sinh bị bỏ khỏi dropdown | Dùng danh mục chuẩn làm nguồn |
| Dùng COUNTIFS đếm đơn khi nguồn có nhiều dòng/đơn | Số đơn bị đếm thừa | Đếm distinct key hoặc tổng hợp về grain đơn |
| Pivot không nhận dòng mới | Báo cáo thiếu giao dịch | Kiểm phạm vi nguồn và refresh |
| Slicer không lọc công thức KPI | Dashboard hiển thị hai phạm vi khác nhau | Kiểm từng thành phần tương tác |
| Dùng IMPORTRANGE như đồng bộ tức thời | Số liệu trễ hoặc phụ thuộc quyền | Ghi trạng thái refresh, giảm lớp tham chiếu |
| Ẩn tab để bảo mật | Người xem vẫn có thể đọc raw data | Tách file hoặc giới hạn dữ liệu ở nguồn |
| Bảo vệ range nhưng chia sẻ Editor quá rộng | Người dùng sửa vùng ngoài nhiệm vụ | Phân quyền theo nhóm và thử bằng tài khoản thực |
| Chuyển VBA sang Apps Script bằng copy/paste | Automation không chạy hoặc chạy sai quyền | Viết lại, phê duyệt quyền, kiểm quota và log |
| Không ghi version/as-of | Không tái hiện được báo cáo đã phát hành | Lưu mốc dữ liệu và phiên bản đã duyệt |

### 20.2. Checklist trước phát hành

| Câu hỏi | Điều kiện đạt |
|---|---|
| **Cấu trúc tab** | Nguồn, danh mục, mục tiêu, tính toán, báo cáo và audit có vai trò rõ |
| **Grain và khóa** | Mỗi dòng có định nghĩa và khóa nghiệp vụ |
| **Locale/timezone** | Ngày, số, phần trăm và thời gian hiểu đúng |
| **Công thức** | SUMIFS/FILTER/QUERY/ARRAYFORMULA trả kết quả kiểm chứng được |
| **Dữ liệu** | Mã chuẩn, kiểu tiền đúng, không trùng/thiếu bắt buộc |
| **Target** | Đúng tháng, cửa hàng và phiên bản đã duyệt |
| **Pivot/dashboard** | Phạm vi lọc, đơn vị và tổng KPI nhất quán |
| **Quyền** | Người xem không truy cập dữ liệu ngoài phạm vi; người sửa đúng vùng |
| **Refresh** | Có chủ sở hữu, nguồn, mốc cập nhật và trạng thái PASS/FAIL |
| **Version history** | Có bản phát hành và ghi nhận thay đổi quan trọng |
| **Đối soát** | Số dòng, tổng Net và KPI khớp với nguồn |
| **Nghiệm thu** | Các ca kiểm thử chạy trên file Sheets đích và có bằng chứng |

## 21. Ghi nhớ

Chuyển từ Excel sang Google Sheets là **chuyển cả cấu trúc dữ liệu, công thức, báo cáo, quyền và quy trình làm mới**. Hãy tổ chức tab có vai trò rõ, xác định grain/khóa, đặt locale và timezone trước khi nhập, dùng công thức phù hợp và giữ danh mục chuẩn làm nguồn kiểm soát.

Google Sheets cung cấp FILTER, SORT, UNIQUE, QUERY, ARRAYFORMULA, PivotTable, biểu đồ, Data validation và Apps Script, nhưng các chức năng như Power Query, Power Pivot/DAX và VBA cần được thiết kế lại hoặc thay bằng giải pháp phù hợp. Trước khi phát hành, phải **đối soát số dòng, tổng tiền, KPI, quyền truy cập và trạng thái refresh**, đồng thời lưu phiên bản và mốc dữ liệu. Một workbook BI tốt phải giúp người dùng **nhập đúng, đọc đúng, kiểm tra được và biết số liệu đã cập nhật đến đâu**.
