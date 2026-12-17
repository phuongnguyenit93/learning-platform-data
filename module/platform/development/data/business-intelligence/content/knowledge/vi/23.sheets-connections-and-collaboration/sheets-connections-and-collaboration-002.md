# Dùng nhận xét và chế độ xem bộ lọc khi nhiều người cùng chỉnh sửa

## 1. Cộng tác trên cùng bảng tính cần cả trao đổi lẫn góc nhìn riêng

Một nhóm kinh doanh cùng rà soát bảng đơn hàng trong Google Sheets. Người phụ trách dữ liệu cần xác minh mã trùng, nhân viên vùng Bắc muốn xem các dòng đang chờ xử lý của mình, còn quản lý muốn xem toàn bộ ngoại lệ. Nếu mọi người dùng chung một bộ lọc thông thường, thao tác lọc của người này có thể làm thay đổi những gì người khác đang nhìn. Nếu trao đổi qua tin nhắn rời rạc, câu hỏi dễ tách khỏi đúng ô dữ liệu và khó biết ai chịu trách nhiệm trả lời.

Google Sheets có hai tính năng hỗ trợ hai nhu cầu khác nhau:

- **Comments (nhận xét):** tạo cuộc trao đổi gắn với ô hoặc vùng dữ liệu, có thể trả lời, @mention người liên quan và giải quyết khi hoàn tất.
- **Filter views (chế độ xem bộ lọc):** lưu một cách lọc/sắp xếp riêng để mỗi cộng tác viên xem tập dòng phù hợp với công việc của mình mà không phải thay đổi bộ lọc đang dùng chung.

Trong **BUSINESS_INTELLIGENCE**, nhận xét giúp làm rõ ngoại lệ, định nghĩa và quyết định xử lý; filter views giúp các vai trò xem đúng tập dòng cần làm. Cả hai hỗ trợ quy trình kiểm tra số liệu, chuẩn hóa chỉ số và cập nhật báo cáo với Google Sheets. Chúng không tự bảo đảm dữ liệu đúng, không thay thế quyền truy cập và cũng không thay thế kiểm soát thay đổi.

Sau bài học, người học có thể:

1. Phân biệt comment, note và trao đổi ngoài bảng tính.
2. Tạo nhận xét có ngữ cảnh, @mention đúng người, giao việc khi tính năng hỗ trợ và giải quyết nhận xét sau khi có bằng chứng.
3. Tạo, đặt tên, dùng và chia sẻ Filter views cho những vai trò khác nhau.
4. Giải thích sự khác nhau giữa filter thông thường và filter view khi nhiều người cùng mở bảng tính.
5. Kết hợp comment, cột Owner/Status, quyền Editor/Commenter/Viewer, protected ranges và version history để giảm sửa nhầm.
6. Thiết kế quy trình cộng tác có thể kiểm tra lại, không để nhận xét chưa xử lý biến mất khỏi danh sách công việc.

## 2. Comments, notes và trao đổi bên ngoài khác nhau thế nào?

Google Sheets cho phép gắn **comment** hoặc **note** với một ô. Hai loại này có mục đích khác nhau:

| Cơ chế | Dùng khi nào? | Đặc điểm |
| --- | --- | --- |
| **Comment** | Cần hỏi, trả lời, yêu cầu xác minh hoặc ghi nhận quyết định | Có thể có thread trao đổi, phản hồi, @mention, resolve và xem lại lịch sử nhận xét |
| **Note** | Cần để lại định nghĩa ngắn hoặc hướng dẫn cố định ngay tại ô | Là chú thích tĩnh, không phải cuộc thảo luận có người nhận và trạng thái xử lý |
| **Cột Owner/Status** | Cần quản lý công việc theo dòng dữ liệu | Cho phép lọc ai xử lý, đang chờ hay đã hoàn tất; phù hợp tổng hợp tiến độ |
| **Email/chat riêng** | Cần trao đổi rộng hoặc thông báo ngoài bảng tính | Không tự gắn vào đúng ô; phải dẫn lại link và vị trí dữ liệu nếu nội dung liên quan đến một dòng cụ thể |

**Ví dụ:** ô `C5` có vùng `Trung Bộ` nhưng danh mục chuẩn chỉ có `Bắc`, `Nam`, `Miền Trung`. Một comment có thể hỏi chủ dữ liệu xem đây là lỗi nhập hay vùng mới. Sau khi xác minh, người phụ trách cập nhật nguồn và trả lời ngay trong thread. Một note ở header `NetRevenueVND` có thể giải thích đơn vị là VND chưa VAT; không cần mở một cuộc thảo luận cho định nghĩa ổn định đó.

Để thêm note, chọn ô rồi dùng **Insert → Note** hoặc menu chuột phải tương ứng. Note phù hợp với định nghĩa ngắn, ví dụ “Đơn vị: VND, chưa VAT”; nếu cần người khác trả lời hoặc xác nhận, hãy dùng Comment.

### 2.1. Tạo comment và trả lời trong đúng ngữ cảnh

Trên Google Sheets bản web:

1. Chọn ô hoặc vùng liên quan, ví dụ `C5`.
2. Chọn **Insert → Comment**, hoặc dùng nút/biểu tượng comment theo giao diện.
3. Viết câu hỏi cụ thể, nêu điều cần xác minh và bằng chứng đang có.
4. Chọn **Comment** để đăng.
5. Người nhận có thể mở thread, trả lời, bổ sung bằng chứng và trao đổi tiếp trong cùng ngữ cảnh.

Một comment hữu ích nên trả lời được bốn câu hỏi:

- **Ô/dòng nào có vấn đề?** Ví dụ `Orders!C5`, mã đơn `ORD-104`.
- **Vấn đề quan sát được là gì?** `Trung Bộ` không khớp danh mục vùng đang dùng.
- **Cần ai xác minh điều gì?** Chủ danh mục xác nhận vùng chuẩn và mã nguồn.
- **Bằng chứng nào cho phép đóng việc?** Xác nhận từ hệ thống nguồn hoặc người sở hữu danh mục.

Không viết nhận xét kiểu “xem lại”, “số sai” hoặc “xử lý giúp” mà không nêu ô, lý do và hành động cần thiết. Khi comment gắn với một ô, người đọc có thể quay lại đúng vị trí thay vì phải dò toàn bảng.

### 2.2. @mention và giao việc

Trong nội dung comment, gõ `@` rồi chọn người cộng tác từ danh sách gợi ý hoặc nhập địa chỉ được hỗ trợ. Ví dụ:

```text
@An, vui lòng đối chiếu Region của ORD-104 với danh mục được duyệt.
Nếu đây là vùng mới, gửi mã vùng và người phê duyệt trước khi cập nhật.
Vui lòng phản hồi trong thread này khi có kết quả.
```

Người được nhắc đến có thể nhận thông báo tùy quyền truy cập, thiết lập tài khoản và cách thông báo của Google. **@mention không tự cấp quyền chỉnh sửa dữ liệu**; nếu người nhận chưa có quyền truy cập, chủ sở hữu cần chia sẻ đúng vai trò.

Một số tài khoản/giao diện Google Workspace hỗ trợ tùy chọn **Assign to / Giao cho** trong comment. Nếu tùy chọn xuất hiện:

1. @mention đúng người chịu trách nhiệm.
2. Bật **Assign to** và xác nhận người nhận.
3. Theo dõi trạng thái nhiệm vụ trong comment.
4. Chỉ đánh dấu hoàn tất sau khi kết quả được xác minh.

Nếu tài khoản không có tính năng giao việc, không giả định rằng @mention tự tạo một task có hạn xử lý. Dùng thêm cột `Owner`, `Status` và `DueDate` trong bảng để quản lý trách nhiệm. Comment là nơi thảo luận; cột trạng thái là nơi tổng hợp tiến độ.

### 2.3. Resolve và xem lại comment đã giải quyết

Khi vấn đề đã được xử lý:

1. Trả lời trong thread, nêu kết quả và bằng chứng.
2. Cập nhật dữ liệu ở nguồn có thẩm quyền hoặc vùng dữ liệu được phép chỉnh sửa.
3. Chọn **Resolve** (biểu tượng dấu kiểm hoặc tùy chọn trong thread) để đóng comment.
4. Nếu cần xem lại, mở **Comment history / Comments** từ khu vực nhận xét để tìm các thread đã giải quyết; tùy giao diện có thể mở lại hoặc tiếp tục thảo luận.

**Resolve không xóa lịch sử trao đổi và không tự sửa giá trị ô.** Nó chỉ thể hiện rằng cuộc trao đổi đã được đóng. Không resolve comment chỉ vì đã đọc hoặc đã @mention người khác; cần có kết quả xử lý đủ bằng chứng.

## 3. Dữ liệu mẫu cho quy trình cộng tác

Tạo một spreadsheet có sheet `Orders`. Dữ liệu dưới đây là **giả định phục vụ học tập**, đơn vị tiền là **VND thuần chưa VAT**. Mỗi dòng là một đơn hàng trong kỳ tháng 11/2026. Theo chính sách minh họa, doanh thu 0 là giá trị hợp lệ; các dòng `REVIEW` chưa được dùng để công bố KPI phân nhóm cho tới khi xử lý xong.

| Hàng | OrderID | SubmittedAt | Region | Channel | NetRevenueVND | DataStatus | Owner | EvidenceNote |
| ---: | --- | --- | --- | --- | ---: | --- | --- | --- |
| 2 | ORD-101 | 02/11/2026 | Bắc | WEB | 450.000 | ACCEPTED | Lan | Đã đối soát |
| 3 | ORD-102 | 03/11/2026 | Nam | STORE | 700.000 | REVIEW | Minh | Chờ chứng từ |
| 4 | ORD-103 | 04/11/2026 | Bắc | WEB | **0** | ACCEPTED | Lan | Đơn miễn phí hợp lệ |
| 5 | ORD-104 | 05/11/2026 | Trung Bộ | WEB | 520.000 | REVIEW | An | Vùng chưa khớp danh mục |
| 6 | ORD-102 | 06/11/2026 | Nam | STORE | 750.000 | REVIEW | Minh | Mã trùng, giá trị khác |
| 7 | ORD-106 | 07/11/2026 | Bắc | MOBILE | 300.000 | REVIEW | An | Kênh chưa có trong danh mục |
| 8 | ORD-107 | 08/11/2026 | Nam | WEB | 620.000 | ACCEPTED | Lan | Đã đối soát |
| 9 | ORD-108 | 09/11/2026 | Bắc | STORE | 200.000 | REVIEW | Minh | Chưa có phiếu đối soát |

Tạo vùng A1:H9 rồi dùng **Insert → Table** nếu giao diện hỗ trợ hoặc giữ dữ liệu ở dạng bảng có header nhất quán. Trong Google Sheets, filter views hoạt động trên một vùng dữ liệu có header; cần chọn đủ toàn bộ cột để bộ lọc không tách rời `Owner`, `DataStatus` khỏi đơn hàng.

### 3.1. Các kiểm soát độc lập

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Tổng dòng dữ liệu | **8** |
| OrderID duy nhất | **7** |
| Dòng thuộc trạng thái ACCEPTED | **3** |
| Dòng thuộc trạng thái REVIEW | **5** |
| Doanh thu ACCEPTED | **1.070.000 VND** |
| Tổng giá trị số ở tất cả dòng | **3.540.000 VND** |
| Giá trị số thuộc REVIEW | **2.470.000 VND** |

Các số trên chỉ là số kiểm soát cho bài tập. Hai dòng `ORD-102` cùng xuất hiện và có giá trị khác nhau; không được tự xóa một dòng hoặc cộng cả hai vào KPI đã duyệt trước khi xác minh. `Trung Bộ` và `MOBILE` cần được xác nhận với chủ danh mục. Doanh thu 0 của `ORD-103` là hợp lệ theo giả định.

Nếu muốn đặt công thức kiểm soát trong sheet `Summary`, nhập **mỗi công thức vào một ô riêng**:

```gs
=COUNTA(Orders!A2:A9)
=COUNTUNIQUE(FILTER(Orders!A2:A9,Orders!A2:A9<>""))
=COUNTIF(Orders!F2:F9,"ACCEPTED")
=COUNTIF(Orders!F2:F9,"REVIEW")
=SUMIF(Orders!F2:F9,"ACCEPTED",Orders!E2:E9)
=SUMIF(Orders!F2:F9,"REVIEW",Orders!E2:E9)
```

Kết quả lần lượt **8, 7, 3, 5, 1.070.000 và 2.470.000 VND**. Công thức chỉ phản ánh trạng thái đang ghi trong bảng; nó không tự xác minh rằng người dùng đã xử lý đúng các ngoại lệ.

## 4. Tạo comment để xử lý ngoại lệ theo dòng

### 4.1. Comment cho vùng không hợp lệ

Chọn `Orders!C5` (giá trị `Trung Bộ`) và tạo comment:

```text
@An, ORD-104 đang có Region = "Trung Bộ", trong khi danh mục hiện hành
chỉ có Bắc, Nam và Miền Trung. Vui lòng kiểm tra mã vùng ở nguồn.
Nếu là vùng mới, gửi mã chuẩn và xác nhận phê duyệt; chưa đổi ô này
trước khi có bằng chứng.
```

Giao việc cho An nếu giao diện có tùy chọn Assign to. Trạng thái `REVIEW` tiếp tục được giữ cho tới khi vùng được xác minh và danh mục được cập nhật đúng quy trình.

### 4.2. Comment cho khóa trùng

Chọn `Orders!A3` hoặc `Orders!A6` và tạo comment:

```text
@Minh, OrderID ORD-102 xuất hiện ở hai dòng với doanh thu 700.000
và 750.000 VND. Vui lòng đối chiếu chứng từ/hệ thống nguồn để xác định
đây là bản gửi lại, bản sửa hay hai giao dịch có khóa sai.
Không xóa dòng trước khi xác định grain và bản ghi chính thức.
```

Nên ghi nhận cả hai vị trí liên quan trong cùng thread hoặc tạo nhận xét ở từng dòng với liên kết chéo. Đừng coi timestamp mới hơn là bằng chứng duy nhất rằng dòng sau đúng.

### 4.3. Comment cho kênh chưa có trong danh mục

Chọn `Orders!D7` (`MOBILE`):

```text
@An, vui lòng xác nhận MOBILE là kênh mới hay lỗi nhập.
Nếu là kênh mới, bổ sung mã/nhãn vào danh mục được duyệt và cập nhật
quy tắc báo cáo; nếu là lỗi, cung cấp giá trị nguồn đúng.
```

Không tự đổi `MOBILE` thành `WEB` chỉ vì cùng thuộc bán trực tuyến. Kênh là chiều phân tích; phân loại sai có thể làm thay đổi tỷ trọng và quyết định đầu tư.

### 4.4. Comment cho chứng từ còn thiếu

Chọn `Orders!H9`:

```text
@Minh, ORD-108 chưa có phiếu đối soát. Vui lòng đính kèm đường dẫn
chứng từ được phép chia sẻ hoặc ghi mã tham chiếu nguồn và cập nhật
trạng thái khi hoàn tất.
```

Không đưa dữ liệu cá nhân hoặc tài liệu hạn chế quyền vào comment nếu tất cả người có quyền xem spreadsheet không được phép xem tài liệu đó. Dùng liên kết tới kho tài liệu có phân quyền phù hợp.

### 4.5. Đóng comment sau khi xử lý

Khi An xác minh `Trung Bộ` thực sự phải là `Miền Trung`, quy trình mẫu là:

1. Chủ danh mục cập nhật giá trị chuẩn hoặc người có quyền sửa dòng theo quy trình.
2. Người xử lý trả lời comment, ghi nguồn xác nhận và thời điểm.
3. `DataStatus` được cập nhật sau khi các kiểm tra liên quan đạt.
4. Comment được Resolve.
5. Người kiểm tra xem lại dòng trong filter view `REVIEW` để chắc chắn nó đã rời khỏi tập ngoại lệ.

Không resolve chỉ vì đã sửa chữ trong ô. Cần bảo đảm danh mục chuẩn và các báo cáo phụ thuộc cũng đã được làm mới.

## 5. Filter thông thường và Filter views

### 5.1. Filter thông thường là bộ lọc trên sheet

Chọn vùng có header rồi dùng **Data → Create a filter** (hoặc nút Filter trên thanh công cụ). Các nút lọc xuất hiện ở header; người dùng có thể lọc giá trị hoặc sắp xếp dữ liệu.

Filter thông thường phù hợp khi cả nhóm thống nhất cần xem **một trạng thái lọc chung**. Tuy nhiên, bộ lọc này gắn với sheet/range đang được lọc và thao tác của một cộng tác viên có thể làm thay đổi góc nhìn chung của những người khác.

Ví dụ Lan lọc `Region = Bắc`, trong khi Minh đang kiểm tra `Region = Nam`. Nếu cả hai cùng thao tác trên filter thông thường, người này có thể làm thay đổi bộ lọc mà người kia đang dùng. Đây là lý do cần Filter views khi nhiều người cần các góc nhìn riêng đồng thời.

### 5.2. Filter view là góc nhìn lọc/sắp xếp được lưu

Filter view lưu **điều kiện lọc và cách sắp xếp** trên dữ liệu nguồn. Người dùng có thể tạo nhiều view có tên khác nhau, mở view phù hợp với nhiệm vụ và sử dụng trong khi cộng tác viên khác mở view khác.

| Đặc điểm | Filter thông thường | Filter view |
| --- | --- | --- |
| Phạm vi hiển thị | Trạng thái lọc của sheet/range được chia sẻ | Góc nhìn lọc/sắp xếp được lưu riêng |
| Nhiều người cùng làm | Có thể ảnh hưởng góc nhìn của nhau | Mỗi người có thể mở một view khác nhau cùng lúc |
| Lưu nhiều cách xem | Không quản lý thành nhiều view có tên | Có thể đặt tên và lưu nhiều view |
| Dữ liệu gốc | Không xóa dòng, chỉ ẩn dòng theo lọc | Không sao chép hoặc xóa dòng; chỉ thay đổi cách nhìn |
| Dùng cho | Cả nhóm thống nhất một bộ lọc | Các vai trò cần tập dòng khác nhau |

**Filter view không phải bản sao dữ liệu và không phải phân quyền.** Khi một người sửa giá trị ô trong view, giá trị nguồn thay đổi và cộng tác viên khác cũng nhìn thấy thay đổi đó khi họ xem cùng dòng. Filter view chỉ cô lập **cách lọc/sắp xếp**, không cô lập chỉnh sửa dữ liệu.

### 5.3. Tạo Filter view trên Google Sheets

Nên dùng Google Sheets trên trình duyệt máy tính để tạo và quản lý đầy đủ filter views:

1. Chọn vùng dữ liệu có header, ví dụ `Orders!A1:H9`, hoặc một ô bên trong vùng liên tục.
2. Mở **Data → Create filter view**. Trong một số giao diện, có thể vào **Data → Filter views → Create new filter view**.
3. Một thanh tối xuất hiện phía trên vùng dữ liệu; các nút lọc nằm ở header.
4. Đặt tên view ở thanh trên, ví dụ `FV_Review_Bac`.
5. Tại cột `Region`, chọn **Bắc**.
6. Tại cột `DataStatus`, chọn **REVIEW**.
7. Nếu cần, lọc thêm `Owner` hoặc sắp xếp theo `SubmittedAt`.
8. Đóng view bằng nút **Close (X)** ở thanh filter view; cấu hình đã lưu để mở lại theo menu Filter views.

Tên mục có thể thay đổi theo giao diện. Nếu đang ở filter thông thường, hãy xóa/tắt bộ lọc chung trước khi tạo filter view để tránh nhầm hai cơ chế.

### 5.4. Tạo các view theo vai trò

Với dữ liệu mẫu, có thể tạo:

| Tên Filter view | Điều kiện | Ai có thể dùng |
| --- | --- | --- |
| `FV_All_Review` | `DataStatus = REVIEW` | Quản lý chất lượng dữ liệu |
| `FV_Review_Bac` | `Region = Bắc` AND `DataStatus = REVIEW` | Người xử lý ngoại lệ vùng Bắc |
| `FV_Review_Nam` | `Region = Nam` AND `DataStatus = REVIEW` | Người xử lý ngoại lệ vùng Nam |
| `FV_Review_An` | `Owner = An` AND `DataStatus = REVIEW` | An theo dõi việc được giao |
| `FV_Accepted` | `DataStatus = ACCEPTED` | Người xem dữ liệu đã đạt kiểm tra |

Kết quả:

- `FV_All_Review`: **5 dòng** gồm ORD-102 (hai dòng), ORD-104, ORD-106 và ORD-108.
- `FV_Review_Bac`: **2 dòng** ORD-106 và ORD-108.
- `FV_Review_Nam`: **2 dòng** ORD-102.
- `FV_Review_An`: **2 dòng** ORD-104 và ORD-106.
- `FV_Accepted`: **3 dòng** ORD-101, ORD-103 và ORD-107.

Các điều kiện trong cùng một cột/giữa nhiều cột phải được cấu hình đúng. Khi chọn Region = Bắc và DataStatus = REVIEW, logic là **Bắc AND REVIEW**, không phải Bắc OR REVIEW.

### 5.5. Hai người dùng các Filter views khác nhau cùng lúc

Ví dụ:

1. Lan mở `FV_Review_Bac` để kiểm tra ORD-106 và ORD-108.
2. Minh mở `FV_Review_Nam` để xử lý hai dòng ORD-102.
3. An mở `FV_Review_An` để kiểm tra ORD-104 và ORD-106.
4. Quản lý mở `FV_All_Review` để theo dõi cả năm ngoại lệ.

Mỗi người có thể xem tập dòng theo view của mình mà không phải liên tục đổi bộ lọc chung cho cả sheet. Tuy nhiên, nếu An cập nhật `DataStatus` của ORD-104 từ REVIEW sang ACCEPTED sau khi được duyệt, dữ liệu nguồn thay đổi; các view có điều kiện tương ứng sẽ phản ánh trạng thái mới khi được tính lại/hiển thị.

**Một Filter view đã lưu có thể được người khác mở và sử dụng.** Nếu chỉnh sửa chính cấu hình của view đã lưu, đó là thay đổi đối với view dùng chung đó; hãy đặt tên rõ, thống nhất người quản lý view và tránh thay cấu hình khi người khác đang dựa vào nó.

### 5.6. Chia sẻ link tới Filter view

Khi mở một filter view đã lưu, URL trên trình duyệt có thể chứa thông tin nhận diện view. Có thể sao chép URL đó để gửi cho cộng tác viên:

- Người nhận vẫn phải có quyền truy cập spreadsheet.
- Link tới filter view **không tự cấp quyền** xem hoặc chỉnh sửa dữ liệu.
- Nếu người nhận không có quyền hoặc view đã bị xóa/đổi, họ có thể không mở được view như mong đợi.
- Khi gửi link, nói rõ mục đích, ví dụ “Mở view `FV_Review_Bac` để xử lý các dòng REVIEW của vùng Bắc”.

Không gửi link tài liệu nhạy cảm tới người không có quyền chỉ vì filter view đã ẩn những dòng khác. Ẩn dòng không phải kiểm soát bảo mật.

## 6. Phối hợp comment với Filter views để xử lý công việc

Comment trả lời **vì sao cần xử lý** và **ai đang xác minh**; Filter view trả lời **những dòng nào đang thuộc phạm vi công việc**. Kết hợp hai tính năng giúp biến bảng dữ liệu thành một quy trình xử lý ngoại lệ.

### 6.1. Quy trình cho một dòng REVIEW

1. Dòng được phát hiện có vấn đề và mang `DataStatus = REVIEW`.
2. Tạo comment ở ô liên quan, mô tả vấn đề và @mention người có trách nhiệm.
3. Người được giao mở filter view theo `Owner` hoặc `Region` để xem các dòng mình cần xử lý.
4. Người đó trả lời trong comment với bằng chứng, cập nhật giá trị theo quyền và quy trình được duyệt.
5. Người kiểm tra độc lập xác nhận thay đổi, cập nhật `DataStatus` sang `ACCEPTED` nếu mọi điều kiện đạt.
6. Resolve comment; dòng tự rời khỏi các view lọc `REVIEW` và xuất hiện trong `FV_Accepted`.

### 6.2. Đừng dùng comment thay cho trạng thái công việc

Một comment có thể chứa câu “Minh sẽ xử lý”, nhưng rất khó tổng hợp có bao nhiêu việc đang chờ Minh nếu không có cột Owner. Nên có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `DataStatus` | ACCEPTED / REVIEW / REJECTED theo quy tắc chất lượng |
| `Owner` | Người chịu trách nhiệm tiếp theo |
| `DueDate` | Hạn xử lý nếu quy trình có SLA |
| `IssueType` | DUPLICATE_ID / UNKNOWN_REGION / UNKNOWN_CHANNEL / MISSING_EVIDENCE |
| `ResolutionNote` | Kết luận ngắn và nguồn xác minh |
| `ReviewedBy` | Người kiểm tra/duyệt |
| `ReviewedAt` | Thời điểm chấp nhận kết quả |

Comment là phần thảo luận có thể dài; cột trạng thái là **dữ liệu có cấu trúc** để lọc, đếm và báo cáo. Không dùng nội dung text trong comment làm nguồn duy nhất cho KPI tiến độ.

### 6.3. Trạng thái và việc Resolve phải nhất quán

| Tình huống | DataStatus | Comment |
| --- | --- | --- |
| Chưa có ai xác minh | REVIEW | Chưa resolve |
| Đã có người trả lời nhưng thiếu bằng chứng | REVIEW | Chưa resolve; yêu cầu bổ sung |
| Đã sửa nguồn nhưng chưa kiểm tra lại | REVIEW | Chưa resolve |
| Đã kiểm tra, phê duyệt và cập nhật | ACCEPTED | Resolve sau khi ghi kết quả |
| Không thể chấp nhận theo chính sách | REJECTED hoặc trạng thái loại riêng | Resolve với lý do và người duyệt |

Không nên đóng comment chỉ để làm sạch giao diện trong khi `DataStatus` vẫn REVIEW. Ngược lại, nếu status đã ACCEPTED nhưng comment còn mở, người xem có thể hiểu rằng vấn đề vẫn chưa kết thúc. Hãy xử lý hai trạng thái đồng bộ.

## 7. Quyền truy cập, vùng được bảo vệ và an toàn khi cùng chỉnh sửa

### 7.1. Chọn đúng vai trò chia sẻ

Google Sheets dùng các vai trò chia sẻ phổ biến:

| Vai trò | Phù hợp với | Điều cần lưu ý |
| --- | --- | --- |
| **Viewer** | Người chỉ cần xem báo cáo | Chỉ xem; muốn trao đổi bằng comment cần được cấp vai trò Commenter hoặc Editor |
| **Commenter** | Người cần góp ý hoặc xác minh qua nhận xét | Có thể trao đổi mà không cần quyền sửa ô dữ liệu |
| **Editor** | Người được giao nhập/cập nhật dữ liệu hoặc quản lý workbook | Có thể thay đổi dữ liệu và cấu trúc trong phạm vi quyền được phép |

Áp dụng **least privilege**: cấp quyền thấp nhất đủ để hoàn thành công việc. Người chỉ cần xác nhận một vùng không nhất thiết phải có quyền chỉnh toàn bộ bảng.

### 7.2. Protect sheets and ranges

Khi có cột công thức, danh mục hoặc KPI chỉ một số người được sửa:

1. Chọn sheet hoặc vùng, ví dụ `Orders!A1:H9` hoặc chỉ cột công thức.
2. Mở **Data → Protect sheets and ranges**.
3. Đặt mô tả vùng được bảo vệ.
4. Thiết lập người được phép chỉnh sửa theo quy trình và quyền của workbook.
5. Kiểm tra bằng một tài khoản/role phù hợp trước khi vận hành.

Protected ranges giúp giảm sửa nhầm. Chúng **không phải cơ chế ẩn dữ liệu hoặc bảo mật tuyệt đối**: người có quyền xem spreadsheet vẫn có thể nhìn thấy dữ liệu trong sheet. Nếu dữ liệu chứa thông tin nhạy cảm, hãy tách dữ liệu theo quyền ở nguồn hoặc dùng hệ thống có kiểm soát truy cập phù hợp; không dựa vào filter view hoặc ẩn sheet.

### 7.3. Tránh hai người cùng sửa một ô

Google Sheets hỗ trợ cộng tác trực tiếp, nhưng nhóm vẫn nên phân định vùng/đầu việc. Nếu hai người cùng sửa một ô quan trọng, một thay đổi có thể ghi đè thay đổi kia hoặc gây khó khăn khi xác định giá trị cuối cùng.

Thực hành tốt:

- Giao rõ Owner cho từng dòng hoặc nhóm dòng.
- Dùng comment để bàn giao và ghi kết luận.
- Bảo vệ cột công thức, danh mục và trường do một vai trò quản lý.
- Nếu cần nhập song song, mỗi người nhập ở tab/form riêng rồi hợp nhất qua quy trình kiểm tra.
- Trước khi sửa hàng loạt, thông báo phạm vi và thời điểm; tránh sắp xếp/xóa dòng trong khi người khác đang xử lý theo số dòng.

## 8. Theo dõi thay đổi bằng Version history và lịch sử comment

Comments và Filter views không phải nhật ký đầy đủ mọi thay đổi của workbook. Khi cần điều tra ai đã sửa dữ liệu, sử dụng các công cụ lịch sử phù hợp:

### 8.1. Version history

Mở **File → Version history → See version history** để xem các phiên bản được lưu, người chỉnh sửa và thời điểm theo khả năng lịch sử của tệp. Có thể đặt tên một phiên bản trước đợt cập nhật lớn, ví dụ `Trước khi chuẩn hóa danh mục 11-2026`.

Trước khi khôi phục phiên bản cũ:

1. Xác định phiên bản chứa giá trị đúng và khoảng thời gian bị ảnh hưởng.
2. Kiểm tra các thay đổi hợp lệ khác được thực hiện sau phiên bản đó.
3. Nếu chỉ một vài ô sai, cân nhắc sửa đúng ô thay vì khôi phục toàn workbook và làm mất thay đổi mới của cộng tác viên khác.
4. Ghi lại lý do, người phê duyệt và kết quả kiểm tra sau khi khôi phục.

### 8.2. Show edit history của một ô

Trong một số trường hợp, nhấp chuột phải vào ô và chọn **Show edit history** giúp xem các thay đổi giá trị ở ô đó, người thay đổi và thời điểm. Tính năng này hữu ích khi một ô doanh thu hoặc trạng thái bất ngờ đổi.

Lịch sử ô không phải nhật ký toàn diện cho mọi thay đổi cấu trúc/định dạng/công thức hoặc mọi thao tác của workbook. Khi cần điều tra sâu, kết hợp Version history, comment, dữ liệu nguồn và nhật ký nghiệp vụ.

### 8.3. Comment history

Mở khu vực **Comments / Comment history** để tìm các thread đang mở hoặc đã resolve. Dùng nó để xác định:

- Vấn đề được nêu ban đầu là gì.
- Ai đã được @mention/giao xử lý.
- Bằng chứng và kết luận cuối cùng.
- Thời điểm comment được resolve.

Một comment đã resolve không chứng minh giá trị ô hiện tại vẫn đúng sau lần refresh tiếp theo. Cần tái kiểm tra dữ liệu khi nguồn hoặc quy tắc thay đổi.

## 9. Công thức tổng hợp hỗ trợ theo dõi công việc

Giả sử `Orders` có `NetRevenueVND` ở E, `DataStatus` ở F và `Owner` ở G như bảng mẫu. Có thể tạo sheet `CollabSummary`; nhập **mỗi công thức vào một ô riêng**:

```gs
=COUNTIF(Orders!F2:F,"REVIEW")
=COUNTIF(Orders!F2:F,"ACCEPTED")
=COUNTIFS(Orders!G2:G,"An",Orders!F2:F,"REVIEW")
=COUNTIFS(Orders!G2:G,"Minh",Orders!F2:F,"REVIEW")
=SUMIF(Orders!F2:F,"REVIEW",Orders!E2:E)
```

Kết quả với dữ liệu mẫu:

| Chỉ số | Kết quả |
| --- | ---: |
| Dòng REVIEW | **5** |
| Dòng ACCEPTED | **3** |
| REVIEW do An phụ trách | **2** |
| REVIEW do Minh phụ trách | **3** |
| Giá trị số đang REVIEW | **2.470.000 VND** |

Các số này phản ánh cột `DataStatus` và `Owner` hiện tại. Chúng không tự đếm số comment chưa resolve; nếu cần theo dõi comment, nhóm phải duy trì trạng thái công việc rõ ràng và kiểm tra comment history. Không dùng `DataStatus` làm đại diện cho comment status nếu hai quy trình có thể khác nhau.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Filter của Lan làm Minh mất tập dòng đang xem | Dùng filter thông thường chung | Tạo Filter views riêng và đặt tên theo nhiệm vụ |
| Không thấy menu Create filter view | Chưa chọn vùng dữ liệu phù hợp, đang dùng giao diện hạn chế hoặc quyền không đủ | Mở trên trình duyệt máy tính, kiểm tra quyền và vùng header |
| Filter view chỉ lọc vài cột, Owner/Status không đi cùng | Vùng filter không bao phủ toàn bộ bảng | Tạo lại view trên toàn vùng A:H có header |
| Người khác không mở được link filter view | Không có quyền spreadsheet hoặc view đã thay đổi/xóa | Cấp đúng quyền tài liệu và gửi lại link view |
| Người nhận comment không thể sửa ô | Được cấp Commenter/Viewer thay vì Editor hoặc vùng được bảo vệ | Xác nhận vai trò; chỉ nâng quyền nếu nhiệm vụ thực sự cần sửa |
| @mention không giao task | Tài khoản/giao diện không hỗ trợ Assign to hoặc chưa bật tùy chọn | Dùng Owner/Status/Deadline trong bảng; không coi mention là task tự động |
| Comment đã resolve nhưng dòng vẫn REVIEW | Chưa cập nhật DataStatus hoặc chưa xác minh đủ | Kiểm tra nguồn và trạng thái; chỉ đổi status sau khi duyệt |
| Dòng đã ACCEPTED nhưng comment còn mở | Chưa resolve thread hoặc còn câu hỏi chưa trả lời | Đọc thread và đóng khi đã có kết luận |
| Filter view không bảo vệ dữ liệu | Người dùng nhầm việc ẩn dòng với phân quyền | Dùng Share permissions, protected ranges hoặc tách nguồn dữ liệu theo quyền |
| Hai người ghi đè giá trị | Cùng sửa một ô mà không có phân công | Xác định Owner, dùng comment bàn giao và xem Version history nếu cần |
| Tổng trong Summary không đổi dù comment đã đóng | Resolve comment không thay đổi dữ liệu hoặc công thức | Kiểm tra ô nguồn, trạng thái và công thức; comment chỉ là trao đổi |

## 11. Checklist vận hành bảng tính cộng tác

Trước khi chia sẻ:

1. Có một nguồn dữ liệu chuẩn, header và khóa rõ ràng; không dùng comment để thay thế cột dữ liệu.
2. Có các trường `Owner`, `DataStatus` và loại ngoại lệ nếu cần theo dõi công việc.
3. Đã chọn vai trò Viewer, Commenter hoặc Editor theo nhiệm vụ.
4. Các vùng công thức/danh mục được bảo vệ khỏi sửa nhầm; không coi bảo vệ vùng là bảo mật dữ liệu.
5. Có Filter views được đặt tên rõ và bao phủ toàn bộ bảng.

Trong khi cộng tác:

1. Comment nêu đúng ô, vấn đề, bằng chứng cần có và người chịu trách nhiệm.
2. @mention đúng người; giao task bằng Assign to nếu tài khoản hỗ trợ, nếu không dùng Owner/Status.
3. Người xử lý dùng Filter view của mình, không thay filter chung của sheet.
4. Không xóa dòng trùng hoặc sửa danh mục theo suy đoán.
5. Không để hai người cùng thay đổi một ô quan trọng mà không có phối hợp.

Trước khi phát hành:

1. Các comment liên quan KPI đã có kết luận; thread được resolve sau khi kiểm tra.
2. `DataStatus` nhất quán với kết quả xác minh.
3. Tổng dòng, tổng tiền và các nhóm phân loại được đối soát lại.
4. Filter view và filter thông thường được reset/đặt trạng thái rõ trước khi xuất báo cáo.
5. Người xem biết phạm vi lọc, kỳ, đơn vị và thời điểm cập nhật.
6. Có Version history hoặc mốc phiên bản phù hợp để khôi phục/điều tra.

## 12. Bài thực hành độc lập: cộng tác rà soát yêu cầu dịch vụ

**Tình huống độc lập** với bảng Orders phía trên. Một nhóm BI dùng Google Sheets để cùng rà soát yêu cầu dịch vụ trong tháng 12/2026. Người điều phối muốn hai nhân viên làm việc đồng thời: Hạnh xử lý miền Đông, Quân xử lý miền Tây; quản lý xem tất cả dòng đang REVIEW.

Tạo sheet `Requests`:

| Hàng | RequestID | Region | RequestType | AmountVND | Status | Owner | Evidence |
| ---: | --- | --- | --- | ---: | --- | --- | --- |
| 2 | R-001 | Đông | Bảo trì | 500.000 | ACCEPTED | Hạnh | Đã xác nhận |
| 3 | R-002 | Tây | Lắp đặt | 1.200.000 | REVIEW | Quân | Thiếu biên bản |
| 4 | R-003 | Đông | Bảo trì | 0 | ACCEPTED | Hạnh | Miễn phí theo hợp đồng |
| 5 | R-004 | Miền Đông | Lắp đặt | 800.000 | REVIEW | Hạnh | Vùng cần xác minh |
| 6 | R-002 | Tây | Lắp đặt | 1.350.000 | REVIEW | Quân | Mã trùng, giá trị khác |
| 7 | R-006 | Đông | Khác | 400.000 | REVIEW | Hạnh | Loại yêu cầu chưa chuẩn |
| 8 | R-007 | Tây | Bảo trì | 600.000 | ACCEPTED | Quân | Đã xác nhận |
| 9 | R-008 | Đông | Lắp đặt | 900.000 | REVIEW | Quân | Chờ chứng từ |

Danh mục vùng hợp lệ: `Đông`, `Tây`. Mỗi RequestID phải duy nhất trong kỳ. Số tiền 0 là hợp lệ. Người xử lý chỉ được sửa các trường được phân công; quản lý phê duyệt thay đổi danh mục.

**Yêu cầu:**

1. Chọn vai trò chia sẻ phù hợp cho Hạnh, Quân và quản lý; nêu khi nào cần Editor, Commenter hoặc Viewer.
2. Tạo ba Filter views: `FV_Review_Dong`, `FV_Review_Tay` và `FV_All_Review`. Ghi điều kiện từng view.
3. Viết một comment @mention Hạnh tại ô Region của R-004 và một comment @mention Quân tại một trong hai dòng R-002. Nội dung phải nêu bằng chứng cần xác minh.
4. Giải thích cách giao việc bằng Assign to nếu tính năng có sẵn, và cách theo dõi bằng Owner/Status nếu không có.
5. Tính số dòng REVIEW, ACCEPTED, số RequestID duy nhất và tổng AmountVND của từng trạng thái.
6. Mô tả cách Resolve comment và cập nhật Status sau khi người phụ trách cung cấp bằng chứng.
7. Nêu cách dùng Version history nếu một người vô tình xóa một dòng đang được người khác rà soát.

### 12.1. Phần tự đối chiếu

- `FV_Review_Dong`: Region = Đông **AND** Status = REVIEW; có R-006 và R-008 (**2 dòng**). R-004 có giá trị `Miền Đông`, nên vẫn cần xác minh và không tự xuất hiện trong view Đông cho tới khi chuẩn hóa.
- `FV_Review_Tay`: Region = Tây **AND** Status = REVIEW; có hai dòng R-002 (**2 dòng**).
- `FV_All_Review`: Status = REVIEW; có **5 dòng** gồm R-002 (hai dòng), R-004, R-006 và R-008.
- Có **8 dòng**, **7 RequestID duy nhất**, **3 dòng ACCEPTED**, **5 dòng REVIEW**.
- Tổng tiền ACCEPTED = `500.000 + 0 + 600.000 = 1.100.000 VND`.
- Tổng tiền REVIEW = `1.200.000 + 800.000 + 1.350.000 + 400.000 + 900.000 = 4.650.000 VND`.
- Tổng số tiền dạng số = **5.750.000 VND**. Hai dòng R-002 có cùng mã nhưng khác số tiền; không tự chọn bản mới hơn. R-004 có vùng chưa nằm trong danh mục; R-006 có loại yêu cầu ngoài danh mục; R-008 thiếu chứng từ.
- Sau khi Quân xác minh R-002 là một bản gửi lặp và chủ dữ liệu xác định bản chính thức, cập nhật theo quy trình, ghi bằng chứng vào comment, cập nhật Status và chỉ Resolve sau khi người kiểm tra xác nhận. Không tự động xóa một trong hai dòng chỉ vì thời gian tạo khác nhau.
- Nếu dòng bị xóa, mở **File → Version history → See version history**, xác định phiên bản trước khi xóa và kiểm tra các thay đổi hợp lệ khác trước khi khôi phục. Nếu chỉ cần phục hồi một dòng, cân nhắc tái tạo đúng dữ liệu từ nguồn đã xác nhận thay vì khôi phục toàn bộ workbook và ghi đè thay đổi mới.

**Ghi nhớ:** Comments giúp cộng tác viên hỏi, trả lời, @mention và ghi nhận quyết định ngay tại ô liên quan; Filter views giúp mỗi người xem tập dòng phù hợp mà không thay đổi góc nhìn của người khác. Kết hợp chúng với **Owner, Status, quyền truy cập phù hợp, vùng được bảo vệ và Version history** sẽ tạo quy trình làm việc có trách nhiệm. Filter view không khóa dữ liệu, comment không thay đổi giá trị ô và Resolve không chứng minh KPI đã đúng; dữ liệu chỉ sẵn sàng cho báo cáo sau khi được xác minh và đối soát.
