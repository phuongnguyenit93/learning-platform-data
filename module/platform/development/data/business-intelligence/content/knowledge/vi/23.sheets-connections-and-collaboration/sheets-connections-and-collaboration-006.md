# Giảm chuỗi IMPORTRANGE và đối soát dữ liệu cập nhật ở các thời điểm khác nhau

> **Chương:** Kết nối và cộng tác Sheets  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Google Sheets, Excel, Power BI, Tableau hoặc Looker.

Một bảng tính báo cáo thường lấy dữ liệu từ nhiều nhóm: đơn hàng, thanh toán, hoàn tiền, tồn kho hoặc mục tiêu kinh doanh. Người tạo có thể nối các file Google Sheets theo chuỗi: file nguồn A nhập vào file trung gian B, file C lại dùng IMPORTRANGE từ B, rồi dashboard D nhập tiếp từ C. Khi A cập nhật, mỗi mắt xích phải nhận và tính lại; báo cáo cuối có thể chậm, tạm thời trộn các phiên bản hoặc hiển thị lỗi dù từng file vẫn mở được.

Một rủi ro khác xảy ra khi các nguồn được cập nhật ở **những thời điểm khác nhau**. Báo cáo lấy doanh số lúc 07:00 nhưng lấy hoàn tiền lúc 09:00 có thể cho ra một con số tính được về mặt công thức nhưng **không đại diện cho một thời điểm dữ liệu thống nhất**.

Bài học này hướng dẫn thiết kế kết nối theo kiểu **mỗi nguồn nhập trực tiếp vào một vùng staging của báo cáo**, tái sử dụng dữ liệu đã nhập thay vì lặp IMPORTRANGE trong nhiều công thức, và đối soát **snapshot/cutoff** trước khi cộng hoặc so sánh các nguồn. Mục tiêu là giảm độ phức tạp, tăng khả năng truy vết và ngăn công bố KPI từ các tập dữ liệu chưa đồng bộ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách IMPORTRANGE lấy dữ liệu từ một bảng tính Google Sheets khác và những giới hạn của cơ chế cập nhật.
2. Nhận diện chuỗi kết nối nhiều tầng, công thức nhập lặp và vùng tham chiếu quá rộng.
3. Thiết kế kiến trúc một bước (one-hop): mỗi nguồn kết nối trực tiếp vào một tab staging, các phép tính tiếp theo dùng dữ liệu cục bộ.
4. Phân biệt **thời điểm nghiệp vụ**, **data_as_of/cutoff**, **published_at** và **destination_refreshed_at**.
5. Đối soát nhiều nguồn theo kỳ và mốc dữ liệu chung, phân biệt nguồn mới hơn với nguồn có cùng snapshot.
6. Kiểm tra khóa, số dòng, trạng thái, tổng tiền, quyền truy cập và lỗi IMPORTRANGE.
7. Quyết định khi nào được tiếp tục, khi nào phải BLOCKED và khi nào cần snapshot bất biến để phát hành báo cáo.

## 2. IMPORTRANGE làm gì?

IMPORTRANGE là hàm Google Sheets dùng để **nhập một vùng ô từ một bảng tính Google Sheets khác**. Cú pháp:

~~~excel
=IMPORTRANGE(spreadsheet_url, range_string)
~~~

Trong đó:

- `spreadsheet_url`: URL hoặc khóa định danh của bảng tính nguồn.
- `range_string`: tên sheet và địa chỉ vùng cần nhập, ví dụ `Sales_Export!A1:H`.

Ví dụ, nếu ô `Config!B2` chứa URL bảng tính nguồn:

~~~excel
=IMPORTRANGE(Config!B2,"Sales_Export!A1:H")
~~~

Công thức trên đưa dữ liệu từ vùng `A1:H` của tab `Sales_Export` vào vị trí đặt công thức. Hàng đầu thường chứa tiêu đề. Các ô được nhập thể hiện **giá trị hiện có** của nguồn; công thức, quyền chỉnh sửa, cấu trúc bảo vệ và Named functions của file nguồn không được biến thành một bản sao workbook có thể chỉnh sửa từ đích.

### 2.1. Kết nối lần đầu và quyền truy cập

Khi kết nối hai bảng tính lần đầu, Google Sheets có thể hiển thị `#REF!` kèm yêu cầu **Connect these sheets / Allow access**. Người có quyền phù hợp phải xác nhận cho bảng tính đích lấy dữ liệu từ nguồn.

Sau khi cấp quyền:

- Công thức có thể nhập vùng đã chỉ định.
- Nếu quyền nguồn bị thu hồi, file bị xóa hoặc người dùng không còn quyền truy cập, dữ liệu có thể không cập nhật được.
- Quyền kết nối không đồng nghĩa với quyền sửa dữ liệu nguồn.
- **Mọi editor của bảng tính đích cần được xem xét cẩn thận:** sau khi kết nối được cấp, editor của file đích có thể sử dụng IMPORTRANGE để yêu cầu nhập các vùng khác của file nguồn. Vì vậy, không chia sẻ file đích cho người không được phép xem dữ liệu nguồn.

Không đưa mật khẩu, token hoặc thông tin đăng nhập vào ô Config để thay thế quyền Google. Sử dụng cơ chế chia sẻ và quyền của tổ chức.

### 2.2. IMPORTRANGE không phải cơ sở dữ liệu thời gian thực

IMPORTRANGE cập nhật theo cơ chế tính toán/kết nối của Google Sheets. Khi nguồn thay đổi, các file nhận đang mở có thể cần thời gian để tải lại; hàm cũng phải chờ các phép tính ở file nguồn hoàn tất trước khi trả kết quả. Google hiện mô tả việc tự kiểm tra cập nhật **mỗi giờ khi file đích đang mở**, nhưng đây không phải cam kết làm mới theo phút hoặc SLA cho báo cáo chốt. Nhiều công thức phụ thuộc hoặc chuỗi kết nối có thể làm chậm hơn. Không nên giả định rằng mọi file đích đều nhận **cùng một snapshot trong cùng một thời điểm**.

Đối với dashboard theo dõi vận hành, độ trễ có thể chấp nhận nếu được công bố rõ. Đối với báo cáo chốt số, cần snapshot, cutoff và kiểm tra hoàn tất trước khi phát hành.

## 3. Vì sao chuỗi IMPORTRANGE nhiều tầng dễ gây vấn đề?

Ví dụ kiến trúc nhiều tầng:

~~~text
Spreadsheet A: dữ liệu bán hàng
       |
       | IMPORTRANGE
       v
Spreadsheet B: bảng hợp nhất
       |
       | IMPORTRANGE
       v
Spreadsheet C: tính KPI
       |
       | IMPORTRANGE
       v
Spreadsheet D: dashboard quản lý
~~~

Khi A thay đổi, B phải nhận lại dữ liệu, C phải nhận phiên bản mới từ B, rồi D mới có thể nhận kết quả mới từ C. Các lần cập nhật không nhất thiết hoàn tất đồng thời.

Các rủi ro chính:

1. **Độ trễ cộng dồn:** mỗi tầng chờ dữ liệu đầu vào và tính lại; dashboard có thể tạm hiển thị dữ liệu cũ.
2. **Khó xác định nguồn lỗi:** lỗi có thể nằm ở kết nối A→B, công thức B, kết nối B→C hoặc filter tại D.
3. **Lệch snapshot:** một tầng đã nhận bản mới, tầng khác còn giữ bản cũ; các nguồn bị ghép từ những mốc khác nhau.
4. **Lặp logic:** nhiều file cùng tính trạng thái, tháng, chiết khấu hoặc KPI theo quy tắc khác nhau.
5. **Tăng tải và khó bảo trì:** nhiều công thức nhập lặp, vùng lớn, nhiều file phụ thuộc và quyền kết nối khó kiểm soát.
6. **Khó kiểm toán:** người xem không biết con số cuối cùng bắt nguồn từ snapshot nào và đã qua bao nhiêu lần biến đổi.

Không tạo vòng tham chiếu, ví dụ A nhập từ B trong khi B cũng nhập từ A; vòng lặp có thể khiến dữ liệu không trả về được. Chuỗi nhiều tầng không phải lúc nào cũng sai. Có thể cần file trung gian để quản trị quyền hoặc phân tách nhóm. Tuy nhiên, nếu mỗi tầng chỉ chuyển tiếp dữ liệu mà không có chức năng rõ ràng, hãy cân nhắc bỏ tầng đó hoặc thay bằng một nguồn xuất đã chuẩn hóa.

## 4. Kiến trúc one-hop: mỗi nguồn nhập trực tiếp vào staging

Một bố cục dễ theo dõi hơn:

~~~text
Spreadsheet Sales ─────── IMPORTRANGE ──────> Sales_Stage
                                                |
Spreadsheet Returns ──── IMPORTRANGE ──────> Returns_Stage
                                                |
                                      Kiểm tra snapshot/cutoff
                                                |
                                       Công thức tổng hợp cục bộ
                                                |
                                      Report / Pivot / Dashboard
~~~

Nguyên tắc:

- Mỗi bảng tính nguồn cần thiết được kết nối **trực tiếp** với file báo cáo/staging.
- Dữ liệu nhập được đặt ở tab riêng, ví dụ `Sales_Stage` và `Returns_Stage`.
- Các phép lọc, SUMIFS, COUNTIFS, QUERY, đối soát và biểu đồ đọc dữ liệu **ngay trong file đích**.
- Không tạo một chuỗi file chỉ để chuyển tiếp cùng một bảng dữ liệu.
- Nếu nhiều báo cáo cần cùng một dữ liệu đã chuẩn hóa, cân nhắc một **bảng xuất chuẩn có chủ sở hữu**, thay vì để từng báo cáo tự nối chuỗi khác nhau.

Nếu dữ liệu nằm ở nhiều tab **trong cùng một spreadsheet**, có thể tham chiếu trực tiếp các tab trong file đó. Không cần IMPORTRANGE để nối hai sheet cùng workbook.

Nếu nhiều dashboard cùng dùng một bảng đã chuẩn hóa, bảng đó nên là **nguồn xuất có thẩm quyền được tạo trực tiếp từ quy trình dữ liệu**. Tránh dựng một workbook trung gian chỉ nhập dữ liệu từ nguồn A rồi để các dashboard lại nhập tiếp từ workbook trung gian ấy; đó vẫn là chuỗi nhiều tầng. Nếu cần một lớp staging trung tâm thực sự nhập dữ liệu, hãy giữ các phép tính/dashboard cùng file hoặc chọn kiến trúc kho dữ liệu có quản trị thay cho một chuỗi spreadsheet chuyển tiếp.

### 4.1. Tổ chức các tab trong file báo cáo

| Tab | Vai trò | Ai nên sửa? |
|---|---|---|
| `Config` | URL nguồn, kỳ báo cáo, cutoff bắt buộc và tham số được duyệt | Chủ sở hữu workbook |
| `Sales_Stage` | Vùng IMPORTRANGE doanh số | Công thức kết nối; hạn chế sửa tay |
| `Returns_Stage` | Vùng IMPORTRANGE hoàn tiền | Công thức kết nối; hạn chế sửa tay |
| `Control` | Trạng thái kết nối, snapshot, cutoff, số dòng và kiểm tra chất lượng | Người vận hành/QA theo quyền |
| `Report` | KPI, tổng theo kỳ, cửa hàng và các phép đối soát | Công thức được quản lý |
| `Dashboard` | Biểu đồ và chỉ số dành cho người xem | Người xem chỉ cần quyền xem |

Tab staging nên có màu/ghi chú hoặc vùng bảo vệ để người dùng không vô tình dán đè lên công thức nhập. Không đặt ghi chú hay số liệu thủ công vào giữa vùng tràn của IMPORTRANGE.

## 5. Nhập một lần, tái sử dụng nhiều lần

### 5.1. Cách dễ tạo tải không cần thiết

Ví dụ một công thức tính doanh số trực tiếp từ nguồn:

~~~excel
=SUMIF(
  IMPORTRANGE(Config!B2,"Sales_Export!C2:C"),
  "COMPLETED",
  IMPORTRANGE(Config!B2,"Sales_Export!D2:D")
)
~~~

Công thức này gọi IMPORTRANGE nhiều lần cho các cột của cùng một bảng. Nếu tiếp tục sao chép mô hình đó sang nhiều ô hoặc nhiều KPI, số lần nhập và phụ thuộc tăng lên.

Một anti-pattern khác là để mỗi ô dashboard tự nhập lại cùng một vùng:

~~~excel
=COUNTIF(IMPORTRANGE(Config!B2,"Sales_Export!C2:C"),"COMPLETED")
~~~

~~~excel
=SUMIF(IMPORTRANGE(Config!B2,"Sales_Export!C2:C"),"COMPLETED",IMPORTRANGE(Config!B2,"Sales_Export!D2:D"))
~~~

~~~excel
=UNIQUE(IMPORTRANGE(Config!B2,"Sales_Export!B2:B"))
~~~

Mỗi công thức tạo thêm một đường nhập dữ liệu cần theo dõi.

### 5.2. Cách tổ chức staging

Tại `Sales_Stage!A1`, đặt một công thức nhập bảng:

~~~excel
=IMPORTRANGE(Config!B2,"BI_Export!A1:H")
~~~

Tại `Returns_Stage!A1`:

~~~excel
=IMPORTRANGE(Config!B3,"BI_Export!A1:H")
~~~

Sau đó, các KPI dùng vùng staging:

~~~excel
=SUMIFS(
  Sales_Stage!D2:D,
  Sales_Stage!C2:C,"COMPLETED"
)
~~~

~~~excel
=COUNTIF(Sales_Stage!C2:C,"COMPLETED")
~~~

~~~excel
=SUMIFS(
  Returns_Stage!D2:D,
  Returns_Stage!C2:C,"POSTED"
)
~~~

Mỗi nguồn có một tab nhập riêng; công thức tổng hợp cục bộ không gọi lại IMPORTRANGE. Nếu nguồn có nhiều tab/định dạng, chủ nguồn nên chuẩn bị một **BI_Export** có schema thống nhất để giảm số kết nối và đơn giản hóa bảo trì.

### 5.3. Chọn vùng nhập có kiểm soát

Không nên nhập toàn bộ sheet hoặc quá nhiều cột khi báo cáo chỉ cần một tập nhỏ. Có thể dùng:

- `BI_Export!A1:H5000` nếu số dòng tối đa đã biết và có cảnh báo khi nguồn vượt 5.000 dòng.
- `BI_Export!A1:H` nếu số dòng tăng thường xuyên và cần nhập toàn bộ các hàng của đúng 8 cột.

Vùng cố định có thể bỏ sót dòng mới nếu vượt giới hạn; vùng mở rộng có thể nhập nhiều ô trống hơn và tăng khối lượng tính toán. **Chọn theo quy mô thật và thêm kiểm tra số dòng**, không dùng một địa chỉ tùy tiện.

Nếu dữ liệu đã lên tới hàng trăm nghìn hoặc nhiều triệu bản ghi, Google Sheets có thể không còn là lớp tích hợp phù hợp. Cân nhắc BigQuery, cơ sở dữ liệu, Connected Sheets hoặc pipeline dữ liệu có kiểm soát.

## 6. Schema xuất chuẩn để nhiều nguồn có thể đối soát

Để công thức và kiểm tra dùng chung, mỗi nguồn có thể xuất một tab `BI_Export` với các cột:

| Cột | Tên trường | Ý nghĩa |
|---|---|---|
| A | `record_id` | Khóa duy nhất của dòng sự kiện trong snapshot |
| B | `event_date` | Ngày nghiệp vụ dùng để lọc kỳ |
| C | `event_status` | Trạng thái của sự kiện |
| D | `amount_vnd` | Giá trị số VND |
| E | `snapshot_id` | Mã snapshot của nguồn |
| F | `data_as_of` | Cutoff dữ liệu mà snapshot cam kết bao phủ |
| G | `published_at` | Thời điểm nguồn hoàn tất xuất/publish |
| H | `publish_status` | `READY` hoặc trạng thái chưa sẵn sàng |

Các nguồn có thể dùng cùng tên cột nhưng ý nghĩa trạng thái riêng:

- Nguồn Sales: `COMPLETED`, `PENDING`.
- Nguồn Returns: `POSTED`, `PENDING`.

Nếu hai nguồn có hạt dữ liệu khác nhau, không ép chúng thành cùng một loại khóa. Chỉ chuẩn hóa **hợp đồng xuất và metadata**; khóa của giao dịch bán và khóa của sự kiện hoàn tiền vẫn là hai miền khác nhau.

### 6.1. Phân biệt bốn mốc thời gian

| Trường thời gian | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| `event_date` | 2026-03-31 | Sự kiện thuộc kỳ nghiệp vụ nào? |
| `data_as_of` | 2026-04-01 09:00 +07:00 | Snapshot đã bao gồm dữ liệu đến cutoff nào? |
| `published_at` | 2026-04-01 11:00 +07:00 | Nguồn hoàn tất xuất dữ liệu lúc nào? |
| `destination_refreshed_at` | 2026-04-01 11:08 +07:00 | File báo cáo nhận/tính lại dữ liệu lúc nào? |

**Không đồng nhất published_at với data_as_of.** Nguồn có thể hoàn tất publish lúc 11:00 nhưng snapshot cam kết chứa sự kiện đến 09:00. Nguồn khác có thể publish lúc 10:00 với cùng cutoff 09:00; hai nguồn vẫn có thể đối soát cùng thời điểm nghiệp vụ.

Thời điểm phải được lưu theo kiểu date-time thực hoặc một biểu diễn ISO 8601 có timezone được chuyển đổi nhất quán. Nếu spreadsheet dùng timezone Asia/Ho_Chi_Minh, phải thống nhất cách chuyển timestamp UTC sang giờ Việt Nam trước khi so sánh. Chuỗi text trông giống ngày giờ không đảm bảo so sánh đúng.

## 7. Tình huống đối soát: doanh số và hoàn tiền cập nhật lệch giờ

Ví dụ giả lập cho kỳ nghiệp vụ **tháng 03/2026**. Chỉ số cần tính:

\[
\text{Net collected value}
=\text{Sales COMPLETED}-\text{Returns POSTED}
\]

Đây là chỉ số vận hành của ví dụ, không mặc định là doanh thu kế toán. Hai nguồn độc lập:

- Sales cập nhật đơn bán.
- Returns cập nhật các sự kiện hoàn tiền đã ghi nhận.

### 7.1. Snapshot cutoff 07:00 ngày 01/04/2026

| Nguồn | Snapshot | data_as_of | published_at | Giá trị được tính |
|---|---|---|---|---:|
| Sales | `S-0700` | 01/04/2026 07:00 +07 | 08:00 +07 | **1.200.000 VND** |
| Returns | `R-0700` | 01/04/2026 07:00 +07 | 08:30 +07 | **100.000 VND** |

Hai nguồn có cùng cutoff 07:00. Dù publish lệch 30 phút, nếu cả hai trạng thái `READY` và snapshot đầy đủ theo cam kết, kết quả:

\[
1200000-100000=\boxed{1100000\ \text{VND}}
\]

### 7.2. Snapshot cutoff 09:00 ngày 01/04/2026

Sau cutoff 07:00, hai sự kiện mới được ghi nhận:

- Một đơn bán hoàn tất **80.000 VND**, event time 08:15.
- Một khoản hoàn tiền đã POSTED **50.000 VND**, event time 08:30.

Snapshot 09:00 vì vậy có:

| Nguồn | Snapshot | data_as_of | published_at | Giá trị được tính |
|---|---|---|---|---:|
| Sales | `S-0900` | 01/04/2026 09:00 +07 | 11:00 +07 | **1.280.000 VND** |
| Returns | `R-0900` | 01/04/2026 09:00 +07 | 10:00 +07 | **150.000 VND** |

Hai nguồn cùng cutoff 09:00; thời điểm publish khác nhau nhưng đều READY. Kết quả:

\[
1280000-150000=\boxed{1130000\ \text{VND}}
\]

Nếu báo cáo chạy lúc 10:30, Returns đã publish snapshot 09:00 nhưng Sales chưa hoàn tất publish. Dù cutoff mong muốn là 09:00, báo cáo vẫn phải **BLOCKED** cho đến khi Sales snapshot S-0900 sẵn sàng.

### 7.3. Kết hợp hai cutoff khác nhau sẽ tạo số không đáng tin

Nếu lấy Sales S-0700 (1.200.000 VND) và Returns R-0900 (150.000 VND):

\[
1200000-150000=\boxed{1050000\ \text{VND}}
\]

Phép trừ đúng về số học, nhưng **không đúng về tính nhất quán thời điểm**. Nó đã trừ khoản hoàn tiền ghi nhận lúc 08:30 trong khi tập Sales chưa bao gồm đơn bán phát sinh lúc 08:15. Số 1.050.000 không đại diện cho cutoff 07:00 hoặc 09:00.

| Kết hợp snapshot | Sales | Returns | Kết quả số học | Trạng thái |
|---|---:|---:|---:|---|
| S-0700 + R-0700 | 1.200.000 | 100.000 | **1.100.000** | ALIGNED |
| S-0700 + R-0900 | 1.200.000 | 150.000 | **1.050.000** | **BLOCKED** |
| S-0900 + R-0900 | 1.280.000 | 150.000 | **1.130.000** | ALIGNED |

Điểm quan trọng: **thời điểm publish khác nhau không tự động làm nguồn lệch cutoff**; ngược lại, hai file vừa mới Refresh cũng không chứng minh chúng cùng cutoff. Phải so sánh metadata của snapshot.

## 8. Cấu hình file đích và công thức nhập dữ liệu

Trong file báo cáo, tạo sheet `Config`:

| Ô | Nội dung |
|---|---|
| B2 | URL spreadsheet nguồn Sales |
| B3 | URL spreadsheet nguồn Returns |
| B4 | Ngày bắt đầu kỳ: 2026-03-01 |
| B5 | Ngày bắt đầu kỳ kế tiếp: 2026-04-01 |
| B6 | Cutoff bắt buộc: 2026-04-01 09:00 +07 |

Tại `Sales_Stage!A1`:

~~~excel
=IMPORTRANGE(Config!B2,"BI_Export!A1:H")
~~~

Tại `Returns_Stage!A1`:

~~~excel
=IMPORTRANGE(Config!B3,"BI_Export!A1:H")
~~~

Trong lần kết nối đầu, xác nhận **Allow access** cho từng nguồn. Kiểm tra dữ liệu đã vào đủ tám cột và không có lỗi kết nối. Các công thức sau đó chỉ đọc tab staging.

**Đối với snapshot đã duyệt:** nguồn nên xuất tab hoặc file snapshot có version rõ, chẳng hạn `BI_Export_S0900`, và không sửa nội dung snapshot sau khi công bố. Nếu `BI_Export` là tab live luôn bị ghi đè, báo cáo đang dùng dữ liệu live; không được coi một công thức IMPORTRANGE trỏ tới đó là bằng chứng lưu trữ bất biến.

### 8.1. Kiểm tra số dòng và khóa

Số dòng Sales đã nhập:

~~~excel
=COUNTA(Sales_Stage!A2:A)
~~~

Số record_id duy nhất:

~~~excel
=COUNTUNIQUE(FILTER(Sales_Stage!A2:A,Sales_Stage!A2:A<>""))
~~~

Làm tương tự cho Returns. Nếu số dòng lớn hơn số khóa duy nhất, cần điều tra record trùng trước khi tổng hợp. Nếu nguồn có nhiều dòng cùng khóa hợp lệ do mô hình sự kiện, phải xác định đúng grain và khóa sự kiện thay vì ép mọi bảng dùng một khóa đơn.

Nếu mọi record đều phải có amount dạng số, so sánh thêm `=COUNT(Sales_Stage!D2:D)` với `=COUNTA(Sales_Stage!A2:A)`. Hai số phải bằng nhau trong bộ dữ liệu mẫu; nếu không, kiểm tra ô tiền trống hoặc được nhập dưới dạng text. Không dùng phép kiểm tra này nếu hợp đồng dữ liệu cho phép amount rỗng ở một loại sự kiện — khi đó phải định nghĩa rõ loại sự kiện nào được phép rỗng.

Với nguồn hoàn tiền, kiểm tra tương tự bằng `=COUNT(Returns_Stage!D2:D)` và `=COUNTA(Returns_Stage!A2:A)`.

### 8.2. Kiểm tra snapshot và cutoff bằng LET

Các dòng xuất trong mỗi tab staging phải thuộc **một snapshot**, có cùng data_as_of và publish_status READY. Đặt công thức tại `Control!B2`:

~~~excel
=LET(
  sales_records,FILTER(Sales_Stage!A2:A,Sales_Stage!A2:A<>""),
  return_records,FILTER(Returns_Stage!A2:A,Returns_Stage!A2:A<>""),
  sales_snapshots,FILTER(Sales_Stage!E2:E,Sales_Stage!A2:A<>""),
  return_snapshots,FILTER(Returns_Stage!E2:E,Returns_Stage!A2:A<>""),
  sales_cutoffs,FILTER(Sales_Stage!F2:F,Sales_Stage!A2:A<>""),
  return_cutoffs,FILTER(Returns_Stage!F2:F,Returns_Stage!A2:A<>""),
  sales_published,FILTER(Sales_Stage!G2:G,Sales_Stage!A2:A<>""),
  return_published,FILTER(Returns_Stage!G2:G,Returns_Stage!A2:A<>""),
  sales_states,FILTER(Sales_Stage!H2:H,Sales_Stage!A2:A<>""),
  return_states,FILTER(Returns_Stage!H2:H,Returns_Stage!A2:A<>""),
  IFERROR(
    IF(
      AND(
        COUNTA(sales_records)=ROWS(sales_records),
        COUNTA(return_records)=ROWS(return_records),
        COUNTUNIQUE(sales_records)=ROWS(sales_records),
        COUNTUNIQUE(return_records)=ROWS(return_records),
        COUNTA(sales_snapshots)=ROWS(sales_snapshots),
        COUNTA(return_snapshots)=ROWS(return_snapshots),
        COUNTUNIQUE(sales_snapshots)=1,
        COUNTUNIQUE(return_snapshots)=1,
        COUNTUNIQUE(sales_cutoffs)=1,
        COUNTUNIQUE(return_cutoffs)=1,
        COUNTUNIQUE(sales_published)=1,
        COUNTUNIQUE(return_published)=1,
        COUNTA(sales_cutoffs)=ROWS(sales_cutoffs),
        COUNTA(return_cutoffs)=ROWS(return_cutoffs),
        COUNTA(sales_published)=ROWS(sales_published),
        COUNTA(return_published)=ROWS(return_published),
        COUNTA(sales_states)=ROWS(sales_states),
        COUNTA(return_states)=ROWS(return_states),
        INDEX(sales_snapshots,1)<>"",
        INDEX(return_snapshots,1)<>"",
        INDEX(sales_cutoffs,1)=Config!B6,
        INDEX(return_cutoffs,1)=Config!B6,
        INDEX(sales_published,1)<>"",
        INDEX(return_published,1)<>"",
        COUNTUNIQUE(sales_states)=1,
        COUNTUNIQUE(return_states)=1,
        INDEX(sales_states,1)="READY",
        INDEX(return_states,1)="READY"
      ),
      "ALIGNED",
      "BLOCKED"
    ),
    "BLOCKED"
  )
)
~~~

Giải thích:

- record_id phải không rỗng và duy nhất trong từng nguồn; một nguồn không được append trùng cùng một snapshot.
- Mỗi nguồn phải có đúng một snapshot_id khác rỗng trong vùng dữ liệu đang nhập.
- Mỗi nguồn phải có đúng một data_as_of; hai cutoff phải bằng cutoff yêu cầu tại Config!B6.
- Mỗi nguồn phải có đúng một published_at khác rỗng; hai thời điểm publish không cần giống nhau.
- Mỗi nguồn phải có một publish_status thống nhất và giá trị là READY.
- Nếu một nguồn chưa có dữ liệu, đang lỗi kết nối hoặc chưa publish, công thức trả BLOCKED.

**Phạm vi của công thức mẫu:** mỗi tab export phải có ít nhất một dòng dữ liệu để metadata được lặp lại trên các dòng. Nếu một nguồn hợp lệ nhưng kỳ đó **không có sự kiện nào**, không để vùng trống rồi suy ra số 0. Hãy xuất thêm một manifest/control row hoặc một vùng manifest riêng có snapshot_id, data_as_of, published_at và publish_status; điều chỉnh công thức alignment để đọc manifest đó. Khi đó trạng thái READY và số giao dịch bằng 0 mới được xác nhận độc lập.

**Không chỉ dựa vào công thức này:** giữ nguyên lỗi IMPORTRANGE trên tab staging để người vận hành nhìn thấy nguyên nhân. Control chỉ là cổng trạng thái tổng hợp; không dùng IFERROR để biến vùng staging lỗi thành bảng rỗng trông như nguồn không có giao dịch.

## 9. Tính KPI cục bộ sau khi nguồn đã nhập

Sau khi `Control!B2` là ALIGNED, tổng Sales COMPLETED của kỳ:

~~~excel
=SUMIFS(
  Sales_Stage!D2:D,
  Sales_Stage!C2:C,"COMPLETED",
  Sales_Stage!B2:B,">="&Config!B4,
  Sales_Stage!B2:B,"<"&Config!B5
)
~~~

Kỳ vọng tại cutoff 09:00 là **1.280.000 VND**.

Tổng Returns POSTED:

~~~excel
=SUMIFS(
  Returns_Stage!D2:D,
  Returns_Stage!C2:C,"POSTED",
  Returns_Stage!B2:B,">="&Config!B4,
  Returns_Stage!B2:B,"<"&Config!B5
)
~~~

Kỳ vọng **150.000 VND**.

Net collected value chỉ được tính khi cutoff aligned:

~~~excel
=IF(
  Control!B2="ALIGNED",
  Report!B5-Report!B6,
  "BLOCKED"
)
~~~

Trong ví dụ, B5 là Sales COMPLETED, B6 là Returns POSTED; kết quả **1.130.000 VND**.

### 9.1. Kiểm tra số dòng và trạng thái

Sales:

~~~excel
=COUNTIF(Sales_Stage!C2:C,"COMPLETED")
~~~

Kỳ vọng **4** đơn hoàn tất tại cutoff 09:00, gồm ba đơn trước 07:00 và một đơn mới 80.000 VND. Đơn PENDING không được tính.

Returns:

~~~excel
=COUNTIF(Returns_Stage!C2:C,"POSTED")
~~~

Kỳ vọng **2** khoản đã POSTED tại cutoff 09:00. Khoản PENDING 20.000 VND không được trừ.

### 9.2. Phân biệt số 0, không có dòng và chưa có dữ liệu

Ba tình huống khác nhau:

- Có giao dịch hợp lệ giá trị **0**: Count tăng, Sum không đổi.
- Không có giao dịch trong kỳ: Count bằng 0, Sum thường bằng 0; cần nhãn NO_ROWS nếu báo cáo cần phân biệt.
- Nguồn chưa nhập hoặc snapshot chưa READY: trạng thái **BLOCKED/NOT_REFRESHED**, không ghi là 0.

Không dùng riêng SUMIFS = 0 để kết luận nguồn không có giao dịch. Hãy kiểm tra thêm COUNTIFS và trạng thái nguồn.

## 10. Vì sao phải so cutoff, không chỉ so published_at?

Giả sử Sales publish lúc 11:00, Returns publish lúc 10:00. Nếu cả hai cùng cam kết data_as_of 09:00 và đều READY, chúng có thể được đối soát hợp lệ. Thời gian publish khác nhau chỉ phản ánh quy trình xử lý khác nhau.

Ngược lại, nếu Sales publish lúc 08:00 với cutoff 07:00, Returns publish lúc 10:00 với cutoff 09:00, thì dữ liệu không cùng thời điểm. Dù file đích vừa tính lại cả hai công thức, snapshot vẫn lệch.

**Cách hiểu đúng:**

| Kiểm tra | Có cần bằng nhau? | Lý do |
|---|---|---|
| Reporting period | **Có** | Hai nguồn phải cùng kỳ nghiệp vụ đang tính |
| data_as_of | **Có** trong phép đối soát yêu cầu một cutoff chung | Đảm bảo hai nguồn cùng mốc bao phủ |
| publish_status | **Phải đều READY** | Không dùng snapshot đang xử lý |
| snapshot_id | **Không cần giống nhau** | Mỗi nguồn có mã snapshot riêng; cần mỗi nguồn chỉ có một mã |
| published_at | **Không nhất thiết** | Hai hệ thống có thể hoàn tất xuất ở các giờ khác nhau |
| destination_refreshed_at | **Không nhất thiết** nhưng phải sau khi các nguồn READY | Thời điểm file đích nhận dữ liệu có thể khác thời điểm nguồn publish |

Nếu nghiệp vụ cho phép đối soát lệch cutoff, phải có **quy tắc độ trễ/SLA được phê duyệt**, ví dụ chấp nhận chênh tối đa 15 phút và xác định cách xử lý sự kiện đến muộn. Không tự đặt dung sai sau khi thấy số không khớp.

## 11. Chọn cách xử lý khi các nguồn cập nhật khác thời điểm

### 11.1. Chờ nguồn còn thiếu đến cutoff chung

Nếu báo cáo yêu cầu cutoff 09:00, nhưng Sales chưa publish S-0900:

1. Giữ trạng thái BLOCKED.
2. Không phát hành KPI kết hợp Sales 07:00 với Returns 09:00.
3. Chờ Sales hoàn tất snapshot 09:00 và xác nhận READY.
4. Refresh vùng staging, kiểm tra snapshot/cutoff và đối soát lại.

Đây là lựa chọn phù hợp khi thời gian phát hành có thể chờ nguồn hoàn tất.

### 11.2. Lùi cả hai nguồn về cutoff chung gần nhất

Nếu không thể chờ Sales 09:00, có thể dùng **cả Sales S-0700 và Returns R-0700** nếu hai snapshot còn được lưu và đều READY. Khi đó báo cáo công bố rõ:

`Data as of: 01/04/2026 07:00 +07`

Net = **1.100.000 VND**. Không gắn nhãn dữ liệu 09:00.

### 11.3. Dùng snapshot bất biến cho báo cáo chốt

Với báo cáo đã ký duyệt, không nên chỉ phụ thuộc vào hai tab nguồn live có thể thay đổi bất kỳ lúc nào. Có thể:

- Xuất các snapshot có mã riêng và cutoff rõ ràng.
- Nhập snapshot đó vào staging, kiểm tra, sau đó lưu một bản phát hành chỉ đọc.
- Ghi snapshot_id, data_as_of, published_at, thời điểm đích nhận dữ liệu và kết quả đối soát.
- Nếu cần tái lập, dùng đúng snapshot và quy tắc đã lưu; không refresh lại từ tab live rồi tuyên bố đó là bản cũ.

IMPORTRANGE là công cụ kết nối tiện lợi, không phải cơ chế lưu trữ lịch sử snapshot bất biến.

### 11.4. Xử lý dữ liệu đến muộn/restatement

Nếu nguồn bổ sung một giao dịch có event_date tháng 03 sau khi báo cáo tháng 03 đã phát hành, chủ KPI cần quyết định:

- **Restate:** dựng phiên bản báo cáo tháng 03 mới, có version và lý do điều chỉnh.
- **Ghi nhận kỳ sau:** nếu chính sách ghi nhận cho phép, đưa vào kỳ sau và công bố quy tắc.
- **Giữ nguyên:** chỉ khi sự kiện không thuộc KPI hoặc đã được loại theo quy tắc đã duyệt.

Không âm thầm thay số trên file đã phát hành. Ghi lại snapshot cũ, snapshot mới, chênh lệch và người phê duyệt.

## 12. Giảm số công thức IMPORTRANGE và tối ưu hiệu năng

### 12.1. Một lần nhập cho một nguồn trong một file đích

Mẫu tổ chức:

| Nguồn | Vùng nhập staging | Nơi tính KPI |
|---|---|---|
| Sales spreadsheet | Sales_Stage!A:H | Report đọc Sales_Stage |
| Returns spreadsheet | Returns_Stage!A:H | Report đọc Returns_Stage |
| Targets spreadsheet (nếu cần) | Targets_Stage!A:D | Dashboard đọc Targets_Stage |

Đây là nguyên tắc tổ chức, không phải giới hạn cứng của Google Sheets. Có thể cần nhiều vùng nhập nếu nguồn có schema khác nhau; hãy đặt từng kết nối tại một nơi có chủ sở hữu và kiểm tra.

### 12.2. Không dùng cả cột vô hạn nếu nguồn rất lớn

Ví dụ `A1:H` chỉ nhập tám cột nhưng có thể gồm rất nhiều hàng. Nếu nguồn lớn và quy mô có giới hạn, chọn vùng có kiểm soát và thêm kiểm tra overflow. Nếu vùng cố định tới hàng 5.000, số dòng nguồn lớn hơn khả năng nhập phải làm báo cáo BLOCKED thay vì âm thầm bỏ phần dư.

Google hiện công bố giới hạn **10 MB dữ liệu nhận cho mỗi yêu cầu IMPORTRANGE**. Vì vậy, giảm số cột, giới hạn vùng hoặc tổng hợp ngay ở nguồn trước khi nhập có thể cải thiện độ ổn định. Nếu chỉ cần một tổng từ một triệu dòng, có thể tính tổng tại nguồn đã được kiểm tra rồi nhập bảng kết quả nhỏ; đừng kéo toàn bộ chi tiết sang file đích nếu báo cáo không cần chúng.

### 12.3. Không tạo chuỗi bằng cách xuất lại dữ liệu đã nhập

Tránh:

~~~text
Source A -> Import B -> Export B -> Import C -> Export C -> Import Dashboard
~~~

Ưu tiên:

~~~text
Source A -> Staging A ─┐
                      ├-> Reconcile -> Dashboard
Source B -> Staging B ─┘
~~~

Nếu một lớp trung gian là bắt buộc vì quản trị quyền hoặc chuẩn hóa dùng chung, lớp đó phải có **chức năng rõ**, schema, cutoff và chủ sở hữu. Không để một file trung gian chỉ chuyển nguyên dữ liệu mà không có lý do vận hành.

### 12.4. Với dữ liệu lớn, chuyển sang tầng dữ liệu phù hợp

Khi bảng tính trở nên chậm, công thức import lớn hoặc nhiều người dùng cùng lúc:

- Chuẩn hóa dữ liệu tại BigQuery/kho dữ liệu hoặc cơ sở dữ liệu.
- Dùng Connected Sheets/connector phù hợp nếu tổ chức đã cấu hình.
- Xây dựng pipeline nạp và kiểm tra snapshot có log.
- Để Google Sheets làm lớp phân tích nhẹ, kiểm tra hoặc nhập tham số; không buộc nó làm kho dữ liệu nhiều triệu dòng.

Quyết định chuyển công cụ dựa trên **khối lượng, độ mới, số người dùng, quyền và khả năng kiểm toán**, không chỉ vì một công thức đang chạy chậm.

## 13. Quyền truy cập và bảo mật khi kết nối nhiều bảng tính

### 13.1. Editor của file đích có thể lấy dữ liệu nguồn

Khi kết nối đã được cấp, người có quyền chỉnh sửa bảng tính đích có thể sử dụng IMPORTRANGE để yêu cầu dữ liệu từ những vùng khác của bảng tính nguồn. Do đó:

- Chỉ chia sẻ quyền Editor cho người cần sửa file đích.
- Không kết nối một nguồn chứa dữ liệu nhạy cảm vào file đích có nhiều editor không được phép xem.
- Tách nguồn nhạy cảm thành bảng xuất chỉ chứa cột/dòng được phép.
- Kiểm tra sheet ẩn, tab staging, công thức, dữ liệu đã nhập và file xuất trước khi chia sẻ.
- Khi nhân sự rời nhóm, rà soát quyền trên cả nguồn và đích; thu hồi quyền không còn cần thiết.

Ẩn tab hoặc Protect range không thay thế quyền truy cập ở cấp nguồn. Một người có thể không nhìn thấy tab nhưng vẫn có khả năng truy cập dữ liệu qua công thức nếu quyền bảng tính cho phép.

### 13.2. Quyền kết nối và quyền xem báo cáo là hai việc

Người vận hành cần đủ quyền để thiết lập kết nối và refresh. Người đọc dashboard có thể chỉ cần quyền xem file đích. Không cấp quyền nguồn rộng hơn mức cần thiết chỉ để giải quyết lỗi kết nối.

Khi nhận yêu cầu Allow access, xác nhận:

1. Đúng URL nguồn và đúng chủ sở hữu.
2. File đích có danh sách editor phù hợp với dữ liệu nguồn.
3. Vùng export chỉ chứa dữ liệu được phép chia sẻ.
4. Có người chịu trách nhiệm khi quyền bị thu hồi hoặc nguồn đổi cấu trúc.

Không sao chép credentials hoặc token vào ô Config. IMPORTRANGE sử dụng quyền của Google Sheets; không phải nơi lưu bí mật truy cập hệ thống khác.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `#REF!` yêu cầu kết nối | Chưa cấp Allow access cho cặp nguồn–đích | Xác nhận URL và quyền, sau đó cấp quyền đúng |
| `#REF!` sau khi đã kết nối | Nguồn bị xóa, đổi quyền, range không còn hợp lệ hoặc kết nối lỗi | Kiểm tra file nguồn, tab, quyền và range string |
| `#N/A` hoặc dữ liệu không hiện | QUERY/FILTER không có dòng khớp hoặc nguồn chưa có dữ liệu | Kiểm tra điều kiện lọc và trạng thái nguồn; phân biệt NO_ROWS với NOT_REFRESHED |
| Dashboard vẫn là số cũ | IMPORTRANGE chưa nhận thay đổi hoặc file trung gian chưa cập nhật | Kiểm tra từng tầng, ưu tiên loại bỏ chain và xác nhận snapshot |
| KPI thay đổi giữa hai lần mở file | Nguồn live đổi snapshot hoặc recalc chưa đồng bộ | Ghi data_as_of, snapshot_id và dùng bản snapshot cho release |
| Sales và Returns đều mới nhưng net lệch | Cutoff khác nhau hoặc status/period khác nhau | So data_as_of, reporting period và định nghĩa status |
| Số dòng đích ít hơn nguồn | Range cố định quá ngắn hoặc export chưa đầy đủ | Kiểm tra overflow, row count và vùng import |
| Dữ liệu nhập chậm | Nhiều IMPORTRANGE, vùng quá rộng hoặc chuỗi phụ thuộc | Nhập một lần vào staging, giảm cột/hàng và loại bỏ chain |
| Dữ liệu trùng | Nguồn append lặp hoặc snapshot cũ chưa được thay thế | Kiểm tra record_id, snapshot_id, chiến lược replace/upsert |
| Giá trị tiền thành text | Schema nguồn không chuẩn hoặc có ký tự định dạng | Chuẩn hóa kiểu số tại nguồn; không dùng VALUE bừa bãi trên toàn vùng |
| Công thức phân tích cú pháp | Dấu phân cách đối số theo Locale | Kiểm tra File → Settings → Locale; đổi dấu phân cách phù hợp |
| Người đọc không được phép vẫn lấy được dữ liệu | Chia sẻ Editor file đích quá rộng | Rà soát editor, thu hẹp export và quyền nguồn |

**Không bọc IMPORTRANGE bằng IFERROR(...,"") để che mọi lỗi.** Làm vậy có thể khiến nguồn hỏng trông như bảng không có dòng. Hãy để lỗi kết nối nhìn thấy trên staging và dùng Control báo BLOCKED.

## 15. SOP cập nhật và đối soát hai nguồn

Quy trình sau dùng khi cập nhật báo cáo theo một cutoff chung:

~~~text
BƯỚC 1. Xác định kỳ báo cáo và cutoff được duyệt
   |
   v
BƯỚC 2. Yêu cầu từng chủ nguồn publish snapshot cùng data_as_of
   |
   v
BƯỚC 3. Kiểm tra snapshot_id, publish_status, published_at
   |
   v
BƯỚC 4. IMPORTRANGE trực tiếp từng nguồn vào tab staging
   |
   v
BƯỚC 5. Kiểm tra kết nối, số dòng, khóa và kiểu dữ liệu
   |
   v
BƯỚC 6. So data_as_of với cutoff chung; nguồn phải READY
   |
   +---- chưa khớp / chưa READY ----> BLOCKED, chờ hoặc lùi cutoff chung
   |
   v
BƯỚC 7. SUMIFS/COUNTIFS/QUERY trên dữ liệu staging cục bộ
   |
   v
BƯỚC 8. Đối soát tổng, số dòng, trạng thái và số 0 hợp lệ
   |
   v
BƯỚC 9. Kiểm tra dashboard, quyền và snapshot đầu ra
   |
   v
BƯỚC 10. Ghi log, phê duyệt và phát hành
~~~

### 15.1. Điều kiện chặn phát hành

Đặt trạng thái BLOCKED nếu:

- Một nguồn không kết nối được, còn lỗi hoặc chưa publish READY.
- Hai nguồn có data_as_of khác nhau trong quy trình yêu cầu cutoff chung.
- Snapshot chứa nhiều mã snapshot/cutoff do vô tình ghép nhiều lần nạp.
- Nguồn thiếu kỳ, khóa, trạng thái hoặc số dòng không giải thích được.
- KPI không đối soát được với công thức độc lập.
- Người vận hành không xác định được dữ liệu đích đang dùng snapshot nào.
- Quyền truy cập file đích có thể làm lộ dữ liệu nguồn.

Không đổi trạng thái BLOCKED thành ALIGNED chỉ vì hai tổng tiền tình cờ bằng nhau. **Tính nhất quán snapshot là một điều kiện độc lập với việc hai tổng bằng nhau.**

### 15.2. Log một lần cập nhật

| Trường | Ví dụ |
|---|---|
| `report_period` | 2026-03 |
| `required_cutoff` | 2026-04-01T09:00:00+07:00 |
| `sales_snapshot_id` | S-0900 |
| `sales_data_as_of` | 2026-04-01T09:00:00+07:00 |
| `sales_published_at` | 2026-04-01T11:00:00+07:00 |
| `returns_snapshot_id` | R-0900 |
| `returns_data_as_of` | 2026-04-01T09:00:00+07:00 |
| `returns_published_at` | 2026-04-01T10:00:00+07:00 |
| `destination_refreshed_at` | 2026-04-01T11:08:00+07:00 |
| `sales_completed_vnd` | 1.280.000 |
| `returns_posted_vnd` | 150.000 |
| `net_collected_vnd` | 1.130.000 |
| `alignment_status` | ALIGNED |

Đây là ví dụ log để học; trong môi trường thực, lưu theo quy trình và quyền của nhóm. Không cần dùng hàm NOW() làm bằng chứng thời điểm phát hành vì NOW() là hàm biến động và có thể đổi khi bảng tính tính lại. Dùng mốc ghi nhận thực tế của lần chạy hoặc log có kiểm soát.

## 16. Tiêu chí chấp nhận có thể kiểm thử

Dùng bộ số tháng 03/2026 ở mục 7 và kiến trúc staging ở mục 8:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kết nối lần đầu Sales bằng IMPORTRANGE | Đúng spreadsheet, tab và vùng A:H; sau Allow access dữ liệu hiển thị |
| **AC-02** | Kết nối Returns vào tab staging riêng | Không cần đi qua file trung gian; schema đủ 8 cột |
| **AC-03** | Dashboard tính KPI từ staging | Các công thức tổng hợp không gọi lại IMPORTRANGE |
| **AC-04** | Dùng chuỗi A→B→C→Dashboard trong bản thử | Phát hiện các tầng phụ thuộc và đề xuất one-hop hoặc giải thích rõ chức năng từng tầng |
| **AC-05** | Snapshot Sales S-0700 và Returns R-0700 | Cùng cutoff 07:00; net **1.100.000 VND**, ALIGNED |
| **AC-06** | Sales S-0700 kết hợp Returns R-0900 | Net số học 1.050.000 nhưng trạng thái **BLOCKED** vì cutoff lệch |
| **AC-07** | Snapshot Sales S-0900 và Returns R-0900 | Cùng cutoff 09:00; Sales **1.280.000**, Returns **150.000**, net **1.130.000 VND** |
| **AC-08** | Returns đã READY lúc 10:00 nhưng Sales 09:00 còn IN_PROGRESS lúc 10:30 | **BLOCKED**, không phát hành trước khi cả hai nguồn READY |
| **AC-09** | Sales và Returns có cùng data_as_of nhưng published_at khác nhau | Được ALIGNED nếu snapshot đơn nhất, READY và cutoff đúng |
| **AC-10** | Một tab staging có hai snapshot_id bị append chung | Control phát hiện nhiều snapshot và BLOCKED |
| **AC-11** | Một nguồn có hai data_as_of trong cùng vùng nhập | Control BLOCKED |
| **AC-12** | Vùng import cố định tới hàng 5.000 nhưng nguồn có 5.200 dòng | Phát hiện overflow, không công bố 200 dòng bị bỏ sót |
| **AC-13** | Nguồn có PENDING | Không cộng vào Sales COMPLETED hoặc Returns POSTED |
| **AC-14** | Một giao dịch hợp lệ có amount_vnd = 0 | Count vẫn ghi nhận một dòng; không phân loại là nguồn trống |
| **AC-15** | Quyền nguồn bị thu hồi sau lần kết nối | Lỗi kết nối được nhìn thấy; trạng thái báo cáo BLOCKED, không biến thành 0 |
| **AC-16** | Editor mới được thêm vào file đích | Kiểm tra quyền nguồn và danh sách editor trước khi cho phép xem staging |
| **AC-17** | Snapshot đã duyệt được lưu bất biến | Mở lại đúng snapshot và tái lập KPI cùng cutoff |
| **AC-18** | Hai nguồn không thể cùng đạt cutoff mong muốn | Chọn lùi cả hai về cutoff chung đã READY hoặc giữ BLOCKED; không ghép tùy tiện |

Với mỗi AC, lưu **snapshot_id, data_as_of, published_at, số dòng, khóa, giá trị mong đợi, giá trị thực, trạng thái và người kiểm tra**. Các AC-06, AC-08, AC-10, AC-11, AC-12, AC-15 là kiểm thử lỗi; PASS nghĩa là phát hiện và chặn đúng, không phải chấp nhận kết quả sai.

## 17. Bài tập độc lập: đối soát thanh toán và hoàn tiền dịch vụ

**Bộ dữ liệu riêng**, không cộng với ví dụ Sales/Returns ở mục 7. Nhóm dịch vụ muốn tính:

\[
\text{Net collected}
=\text{Payments SETTLED}-\text{Refunds POSTED}
\]

Kỳ nghiệp vụ là **tháng 09/2026**. Mỗi nguồn có snapshot và data_as_of riêng; hai nguồn phải dùng cutoff chung.

### 17.1. Các snapshot

| Cutoff | Payments | Settled | Refunds | Posted | Net |
|---|---|---:|---|---:|---:|
| 01/10/2026 12:00 +07 | P-1200 | 650.000 | R-1200 | 50.000 | **600.000** |
| 01/10/2026 14:00 +07 | P-1400 | 740.000 | R-1400 | 80.000 | **660.000** |
| Kết hợp P-1200 + R-1400 | P-1200 | 650.000 | R-1400 | 80.000 | **570.000 – BLOCKED** |

Tại cutoff 14:00, Payments đã có thêm khoản SETTLED **90.000 VND** vào 13:15; Refunds có thêm khoản POSTED **30.000 VND** vào 13:30. Nguồn Payments publish lúc 15:00, Refunds publish lúc 14:45, nhưng cả hai cùng cam kết data_as_of 14:00.

### 17.2. Dữ liệu cần dùng

Payments:

| payment_id | event_date | status | amount_vnd |
|---|---|---|---:|
| P-01 | 2026-09-05 | SETTLED | 400.000 |
| P-02 | 2026-09-12 | SETTLED | 250.000 |
| P-03 | 2026-09-18 | PENDING | 100.000 |
| P-04 | 2026-09-28 | SETTLED, có từ cutoff 14:00 | 90.000 |

Refunds:

| refund_id | event_date | status | amount_vnd |
|---|---|---|---:|
| R-01 | 2026-09-10 | POSTED | 50.000 |
| R-02 | 2026-09-20 | PENDING | 30.000 |
| R-03 | 2026-09-29 | POSTED, có từ cutoff 14:00 | 30.000 |

**Yêu cầu:**

1. Tính Payments SETTLED, Refunds POSTED và Net tại cutoff 12:00.
2. Tính lại tại cutoff 14:00; giải thích vì sao published_at của hai nguồn khác nhau nhưng cutoff vẫn aligned.
3. Tính kết quả số học nếu ghép P-1200 với R-1400 và giải thích vì sao phải BLOCKED.
4. Đề xuất các cột metadata tối thiểu trong tab export và công thức kiểm tra cutoff/snapshot.
5. Viết một công thức SUMIFS cho Payments và một công thức cho Refunds từ staging.
6. Nêu cách giảm chuỗi IMPORTRANGE nếu ba dashboard cùng cần bảng Payments.
7. Nêu điều kiện để snapshot 14:00 có thể được dùng làm báo cáo chốt.

### 17.3. Gợi ý tự đối chiếu

- Cutoff **12:00**: Payments SETTLED = **650.000 VND**; Refunds POSTED = **50.000 VND**; Net = **600.000 VND**. P-03 và R-02 đang PENDING, không tính.
- Cutoff **14:00**: Payments SETTLED = **740.000 VND**; Refunds POSTED = **80.000 VND**; Net = **660.000 VND**.
- Kết hợp P-1200 + R-1400: **650.000 − 80.000 = 570.000 VND**, nhưng BLOCKED vì hai cutoff 12:00 và 14:00 khác nhau.
- P-1400 publish 15:00, R-1400 publish 14:45; hai nguồn vẫn aligned nếu data_as_of đều 14:00, publish_status READY và báo cáo đích đã nhận đủ snapshot.
- Mỗi nguồn cần record_id, event_date, event_status, amount_vnd, snapshot_id, data_as_of, published_at và publish_status.
- Mỗi dashboard không nên tự nối một chuỗi file khác nhau. Đặt một staging chuẩn cho Payments trong file tích hợp/nguồn xuất có chủ sở hữu; dashboard đọc vùng đã chuẩn hóa hoặc nhập trực tiếp từ nguồn chuẩn theo one-hop.
- Chỉ dùng snapshot 14:00 khi **cả hai nguồn đã READY**, cùng kỳ, cùng cutoff, đúng số dòng/trạng thái, quyền hợp lệ, KPI đã đối soát và snapshot được giữ lại để tái lập.

## 18. Checklist trước khi phát hành báo cáo dùng IMPORTRANGE

- [ ] Mỗi nguồn có chủ sở hữu, URL, tab export và schema rõ ràng?
- [ ] Đã loại bỏ các tầng IMPORTRANGE chỉ chuyển tiếp dữ liệu mà không có chức năng cần thiết?
- [ ] Mỗi nguồn được nhập vào một tab staging riêng và KPI đọc dữ liệu staging cục bộ?
- [ ] Vùng import chỉ chứa các cột cần thiết và có kiểm tra giới hạn số dòng?
- [ ] Kết nối lần đầu đã Allow access đúng nguồn; quyền editor file đích phù hợp?
- [ ] Tab staging không bị ghi đè, không có dữ liệu thủ công chen vào vùng nhập?
- [ ] Có snapshot_id, data_as_of, published_at và publish_status cho mỗi nguồn?
- [ ] data_as_of là datetime thực, đúng timezone và cùng cutoff yêu cầu?
- [ ] published_at được phân biệt với cutoff nghiệp vụ?
- [ ] Mỗi nguồn chỉ chứa một snapshot trong vùng dữ liệu đang đối soát?
- [ ] Số dòng, khóa, kiểu ngày, kiểu tiền và trạng thái được kiểm tra?
- [ ] Sales/Returns hoặc các nguồn khác cùng kỳ và cùng quy tắc KPI?
- [ ] Các nguồn đều READY trước khi tính Net hoặc KPI kết hợp?
- [ ] Đã phân biệt 0 hợp lệ, không có dòng và chưa cập nhật?
- [ ] Công thức SUMIFS/COUNTIFS được kiểm tra bằng đáp án độc lập?
- [ ] Lỗi IMPORTRANGE hiển thị rõ; không bị IFERROR đổi thành blank/0?
- [ ] Dashboard, bản xuất và quyền truy cập đúng với snapshot đã kiểm tra?
- [ ] Snapshot đã phát hành có thể tái lập và có log lần refresh?

**Tài liệu tham khảo:** [IMPORTRANGE — Google Docs Editors Help](https://support.google.com/docs/answer/3093340).

**Ghi nhớ:** Giảm chuỗi IMPORTRANGE bằng cách **kết nối trực tiếp vào staging, nhập mỗi nguồn một lần và tái sử dụng dữ liệu cục bộ**. Khi ghép nhiều nguồn, đừng chỉ hỏi file nào vừa cập nhật; hãy kiểm tra **kỳ nghiệp vụ, snapshot_id, data_as_of và trạng thái READY**. Hai nguồn có thể publish ở hai giờ khác nhau nhưng vẫn cùng cutoff; hai nguồn vừa refresh cũng có thể đang lệch cutoff. Chỉ tính và phát hành KPI khi dữ liệu đã được đối soát trên một mốc nhất quán, hoặc khi có quy tắc độ trễ được chủ sở hữu nghiệp vụ phê duyệt.
