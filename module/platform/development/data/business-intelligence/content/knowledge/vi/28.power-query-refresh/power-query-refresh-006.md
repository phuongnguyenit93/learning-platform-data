# Xử lý mức riêng tư của nguồn khi kết hợp tệp nội bộ với nguồn trực tuyến

## Mục tiêu bài học

Một báo cáo BI có thể cần kết hợp dữ liệu đơn hàng từ workbook nội bộ với bảng tham chiếu sản phẩm, tỷ giá hoặc danh mục công khai trên Internet. Hai nguồn có thể được đọc thành công riêng lẻ nhưng khi Merge hoặc Append lại phát sinh cảnh báo quyền riêng tư hay lỗi `Formula.Firewall`.

Nguyên nhân không chỉ nằm ở thông tin đăng nhập. Power Query còn đánh giá **mức riêng tư (Privacy Level)** của từng nguồn và cách dữ liệu có thể được truyền giữa các nguồn trong quá trình biến đổi, đặc biệt khi có query folding. Cấu hình không phù hợp có thể làm refresh bị chặn; bỏ qua kiểm soát có thể khiến dữ liệu nội bộ bị gửi tới một dịch vụ bên ngoài.

Bài học này hướng dẫn cách **xử lý mức riêng tư của nguồn khi kết hợp tệp nội bộ với nguồn trực tuyến** bằng Power Query trong Excel và Power BI.

Sau bài học, bạn có thể:

- Phân biệt quyền truy cập nguồn, thông tin xác thực và mức riêng tư của nguồn.
- Giải thích các mức None, Private, Organizational và Public.
- Phân loại tệp nội bộ, SharePoint nội bộ, API có xác thực và dữ liệu Internet công khai.
- Hiểu vai trò của Data Privacy Firewall và query folding.
- Nhận diện các lỗi `Formula.Firewall` thường gặp.
- Cấu hình Privacy Level ở cấp nguồn và tùy chọn kết hợp dữ liệu ở cấp workbook/file.
- Tổ chức query staging riêng cho nguồn nội bộ và nguồn trực tuyến.
- Kết hợp bảng nội bộ với dữ liệu tham chiếu công khai mà không gửi khóa hoặc thông tin nhạy cảm ra ngoài.
- Đánh giá tác động hiệu năng của buffering và tránh dùng `Table.Buffer` như một cách vượt kiểm soát.
- Kiểm tra lại quyền riêng tư khi triển khai lên Power BI Service hoặc Power Query Online.

Bài thuộc chương **Làm mới truy vấn Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

> **Tình huống minh họa:** Nhóm BI có workbook bán hàng nội bộ và một tệp danh mục sản phẩm công khai trên Internet. Workbook chứa số đơn và giá trị giao dịch, được xem là dữ liệu nội bộ cần bảo vệ. Tệp danh mục chỉ chứa mã và tên nhóm sản phẩm đã công khai. Các dữ liệu và giá trị trong ví dụ là giả định.

## 1. Vì sao Power Query có mức riêng tư?

### 1.1. Kết hợp nguồn có thể làm dữ liệu di chuyển giữa các hệ thống

Giả sử một query đọc bảng đơn hàng nội bộ, lọc theo mã sản phẩm rồi gọi một API công khai để lấy thông tin. Nếu Power Query hoặc connector đẩy điều kiện lọc xuống dịch vụ trực tuyến, giá trị lấy từ dữ liệu nội bộ có thể trở thành tham số của yêu cầu bên ngoài.

Ví dụ, một query có thể vô tình gửi mã khách hàng, mã hợp đồng hoặc danh sách sản phẩm chưa công bố tới endpoint công khai. Người viết query có thể chỉ định thực hiện phép Merge, nhưng cơ chế tối ưu hóa có thể thay đổi nơi thực hiện một số bước.

### 1.2. Query folding có thể thay đổi nơi phép tính được thực hiện

Query folding là quá trình Power Query chuyển một số bước M như lọc, chọn cột, đổi tên hoặc nối bảng thành câu lệnh mà nguồn dữ liệu có thể thực thi. Việc này thường cải thiện tốc độ vì nguồn xử lý dữ liệu gần nơi lưu trữ.

Tuy nhiên, nếu một bước được fold sang nguồn khác, dữ liệu hoặc điều kiện từ nguồn thứ nhất có thể được gửi sang nguồn thứ hai. Data Privacy Firewall giúp ngăn việc truyền dữ liệu không mong muốn giữa các vùng riêng tư.

### 1.3. Mức riêng tư không phải là quyền truy cập tệp

Cần phân biệt ba lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Credentials / Authentication | Tài khoản nào được phép kết nối? | Tài khoản tổ chức đăng nhập SharePoint |
| Access permissions | Người dùng có quyền đọc hoặc ghi nguồn không? | Quyền đọc thư mục SharePoint |
| Privacy Level | Dữ liệu từ nguồn này được phép kết hợp/truyền sang nguồn khác ở mức nào? | Private, Organizational, Public |

Đặt nguồn là Private không tự thu hồi quyền đọc của người khác đối với workbook. Đặt nguồn là Public cũng không làm một API yêu cầu đăng nhập trở thành nguồn công khai. Mức riêng tư là quy tắc cách ly dữ liệu trong quá trình kết hợp, không thay thế phân quyền nguồn và phân quyền đầu ra báo cáo.

## 2. Bốn mức riêng tư của nguồn

Power Query có bốn lựa chọn mức riêng tư phổ biến: None, Private, Organizational và Public.

| Mức | Ý nghĩa | Hành vi kết hợp | Ví dụ phù hợp |
|---|---|---|---|
| **Private** | Dữ liệu nhạy cảm hoặc bí mật, chỉ người được phép mới được xem | Không cho dữ liệu từ nguồn Private fold sang nguồn khác | Workbook lương, dữ liệu khách hàng, hồ sơ nhân sự, giao dịch chưa công bố |
| **Organizational** | Dữ liệu dành cho nhóm/tổ chức đáng tin cậy | Có thể fold với nguồn Organizational và Private; không fold sang Public | SharePoint nội bộ, SQL Server trong mạng công ty |
| **Public** | Dữ liệu công khai, ai cũng có thể xem | Có thể fold với các mức khác | Website công khai, dữ liệu mở, bảng tham chiếu đã công bố |
| **None** | Không khai báo mức riêng tư | Không có quy tắc cách ly từ thiết lập này; cần thận trọng | Môi trường thử nghiệm được kiểm soát khi chính sách cho phép |

### 2.1. Private

Dùng Private khi nguồn chứa thông tin cần giới hạn người xem hoặc có thể gây rủi ro nếu được gửi sang hệ thống khác. Ví dụ:

- Dữ liệu lương, thưởng, đánh giá nhân viên.
- Danh sách khách hàng có thông tin liên hệ.
- Đơn hàng, giá mua, chiết khấu theo hợp đồng.
- Kế hoạch kinh doanh hoặc số liệu chưa công bố.

Nguồn Private không được fold dữ liệu sang nguồn khác, kể cả một nguồn Private khác. Power Query có thể cần cách ly hoặc buffer dữ liệu để ngăn việc gửi ngược dữ liệu ra nguồn đích.

### 2.2. Organizational

Dùng Organizational khi dữ liệu chỉ dành cho tổ chức hoặc nhóm được tin cậy, nhưng có thể kết hợp trong phạm vi đó.

Ví dụ:

- Danh mục sản phẩm trên SharePoint nội bộ.
- Bảng kế hoạch đã được chia sẻ cho nhóm BI.
- Cơ sở dữ liệu vận hành nội bộ có phân quyền.
- Tệp trên ổ đĩa mạng chỉ người trong tổ chức truy cập được.

Organizational không đồng nghĩa dữ liệu có thể công khai. Mức này cho phép kết hợp trong phạm vi tin cậy phù hợp và không cho fold dữ liệu sang nguồn Public.

### 2.3. Public

Chỉ dùng Public khi dữ liệu thực sự công khai và tổ chức chấp nhận việc nó được sử dụng trong kết hợp với các nguồn khác.

Ví dụ:

- Bảng mã quốc gia từ một cổng dữ liệu mở.
- Danh mục phân loại sản phẩm đã phát hành công khai.
- Tỷ giá lịch sử từ nguồn công khai được phép sử dụng.
- Nội dung website không yêu cầu quyền truy cập và không chứa dữ liệu nội bộ.

Một API có URL Internet không mặc nhiên là Public. API có token, dữ liệu khách hàng hoặc nội dung chỉ dành cho khách hàng trả phí có thể cần phân loại Organizational hoặc Private.

### 2.4. None

None có nghĩa là không đặt mức riêng tư cho nguồn. Đây không phải một nhãn đồng nghĩa với Public và không phải lựa chọn mặc định an toàn.

Chỉ dùng None trong môi trường được kiểm soát, có phê duyệt và có biện pháp bảo vệ khác. Không dùng None chỉ vì không biết nên chọn mức nào hoặc vì Power Query đang báo lỗi kết hợp.

### 2.5. Vị trí lưu trữ không quyết định mức riêng tư

Một tệp nằm trên máy tính cá nhân có thể chứa dữ liệu Private, dữ liệu Organizational hoặc bản sao dữ liệu Public. Một URL trên Internet cũng có thể yêu cầu đăng nhập và chỉ dành cho một nhóm người dùng.

Hãy phân loại dựa trên **nội dung, đối tượng được phép xem, mục đích sử dụng và chính sách của tổ chức**, không dựa riêng vào đường dẫn tệp hoặc loại connector.

## 3. Chọn mức riêng tư cho từng nguồn

### 3.1. Ma trận phân loại ví dụ BI

| Nguồn | Tình huống | Mức thường phù hợp |
|---|---|---|
| `C:\BI\InternalSales.xlsx` | Có giá trị giao dịch và thông tin khách hàng | Private |
| SharePoint nội bộ | Danh mục sản phẩm chỉ chia sẻ cho nhóm BI | Organizational |
| SQL Server nội bộ | Dữ liệu vận hành dành cho nhân viên được cấp quyền | Organizational hoặc Private tùy phân loại |
| Website dữ liệu mở | Bảng danh mục công khai | Public |
| API đối tác có token | Dữ liệu theo hợp đồng, không công khai | Organizational hoặc Private theo hợp đồng |
| Workbook chứa bảng sao chép từ website công khai | Không có dữ liệu nội bộ | Public nếu nội dung thực sự công khai |

### 3.2. Ví dụ kết hợp tệp nội bộ và nguồn trực tuyến

Trong bài thực hành:

- `InternalSales.xlsx`: có order_id, category_code và amount_vnd; dữ liệu giao dịch nội bộ, đặt **Private** nếu tổ chức xem đây là dữ liệu mật.
- `category-map.csv`: chỉ có category_code và category_name đã công khai, đặt **Public**.
- Query cuối Merge hai bảng để thêm tên nhóm sản phẩm vào giao dịch.

Không gửi order_id, số tiền, tên khách hàng hoặc danh sách mã nội bộ làm tham số truy vấn cho website công khai. Tải bảng tham chiếu công khai độc lập rồi kết hợp trong Power Query theo chính sách nguồn.

### 3.3. Khi nào nguồn nội bộ là Organizational thay vì Private?

Nếu workbook chỉ chứa số liệu tổng hợp đã được phê duyệt để chia sẻ trong phạm vi tổ chức, Organizational có thể phù hợp. Nếu có dữ liệu khách hàng, giá hợp đồng hoặc thông tin chưa công bố, Private có thể phù hợp hơn.

Nếu chưa rõ phân loại, hỏi chủ dữ liệu hoặc người phụ trách bảo mật. Không tự hạ mức riêng tư để query chạy được.

## 4. Data Privacy Firewall hoạt động ra sao?

### 4.1. Firewall kiểm soát luồng dữ liệu giữa các nguồn

Power Query phân tích nguồn dữ liệu và cách các bước M tham chiếu lẫn nhau. Nó có thể chia query thành các vùng xử lý (partitions) và kiểm soát dữ liệu đi qua ranh giới giữa các vùng.

Khi một vùng tham chiếu dữ liệu từ vùng khác, Firewall có thể cho phép, từ chối hoặc buffer dữ liệu trước khi chuyển tiếp. Buffer giúp ngăn các bước tiếp theo fold ngược về nguồn ban đầu trong một số trường hợp.

### 4.2. Vì sao có thể xuất hiện Formula.Firewall?

Một số thông báo thường gặp:

~~~text
Formula.Firewall: Query 'Query1' (step 'Source') references other queries or steps,
so it may not directly access a data source. Please rebuild this data combination.
~~~

~~~text
Formula.Firewall: Query 'Query1' (step 'Source') is accessing data sources
that have privacy levels which cannot be used together. Please rebuild this data combination.
~~~

Thông báo thứ nhất thường liên quan cách query vừa tham chiếu query khác vừa truy cập trực tiếp một nguồn dữ liệu trong cùng vùng xử lý. Thông báo thứ hai thường liên quan các nguồn có mức riêng tư không tương thích trong vùng đang được đánh giá.

Đây không nhất thiết là bằng chứng dữ liệu đã bị rò rỉ. Đó là cảnh báo hoặc cơ chế chặn khi Power Query không thể chứng minh cách kết hợp là an toàn theo cấu hình hiện tại.

### 4.3. Firewall và query folding có liên quan

Ví dụ một workbook nội bộ được đặt Private, còn nguồn SQL được đặt Organizational. Nếu phép Merge có thể fold và khiến dữ liệu Private được gửi sang SQL, Power Query có thể chặn việc trao đổi đó.

Trong trường hợp khác, Power Query có thể đọc hai nguồn riêng, buffer dữ liệu rồi thực hiện phép kết hợp trong mashup engine. Cách thực hiện cụ thể phụ thuộc connector, cấu trúc query, mức riêng tư và phiên bản ứng dụng.

Không kết luận rằng mọi lần kết hợp Private với Public đều bị cấm hoặc mọi lần kết hợp đều tự động an toàn. Hãy xem nguồn nào có thể nhận dữ liệu từ nguồn nào và kiểm tra kế hoạch thực thi thực tế.

### 4.4. Cấu trúc query ảnh hưởng đến phân vùng

Một cách tổ chức dễ kiểm tra là tách:

~~~text
qInternalSales
  Chỉ truy cập workbook nội bộ
  Làm sạch và chuẩn hóa bảng giao dịch

qPublicCategory
  Chỉ truy cập bảng tham chiếu công khai
  Chuẩn hóa mã và tên nhóm

qSalesEnriched
  Tham chiếu hai query staging
  Merge theo category_code
  Không tạo yêu cầu Web chứa giá trị lấy từ giao dịch nội bộ
~~~

Tách query theo nguồn giúp dễ đọc, kiểm tra quyền và xác định bước gây lỗi. Tuy nhiên, đây không phải mẹo bảo đảm mọi Formula.Firewall đều biến mất; mức riêng tư và cách query được đánh giá vẫn có hiệu lực.

## 5. Thiết lập mức riêng tư trong Excel và Power BI Desktop

### 5.1. Đặt mức riêng tư cho một nguồn

Trong Power BI Desktop:

1. Chọn **File → Options and settings → Data source settings**.
2. Chọn nguồn cần chỉnh.
3. Chọn **Edit Permissions**.
4. Trong **Privacy Levels**, chọn Private, Organizational hoặc Public phù hợp.
5. Chọn OK và đóng hộp thoại.
6. Mở lại Edit Permissions để xác minh lựa chọn đã lưu.

Trong Excel:

1. Mở tab **Data**.
2. Chọn **Get Data → Data Source Settings**.
3. Chọn nguồn.
4. Chọn **Edit Permissions**.
5. Chọn mức riêng tư phù hợp.
6. Chọn OK và kiểm tra lại.

Trong Power Query Editor, có thể mở **Home → Data source settings** để chỉnh quyền cho nguồn của file hiện tại, tùy ứng dụng và phiên bản.

### 5.2. Mức riêng tư toàn cục và mức riêng tư của file

Một nguồn có thể có thiết lập ở phạm vi quyền toàn cục hoặc phạm vi file/workbook hiện tại. Hãy kiểm tra đúng phạm vi đang được dùng.

- **Global permissions:** thiết lập kết nối đã lưu cho ứng dụng/người dùng.
- **Current file/workbook permissions:** thiết lập áp dụng cho file hiện tại.

Không giả định thay đổi trong workbook này sẽ tự thay đổi mọi workbook khác. Cũng không giả định mọi máy của thành viên nhóm có cùng cấu hình toàn cục.

### 5.3. Cài đặt tùy chọn kết hợp dữ liệu là thiết lập khác

Ngoài mức riêng tư của từng nguồn, ứng dụng còn có tùy chọn quyết định có thực thi các mức này khi kết hợp hay không.

Trong Power BI Desktop:

1. Chọn **File → Options and settings → Options**.
2. Trong phần **Global** hoặc **Current file**, chọn **Privacy**.
3. Chọn tùy chọn kết hợp dữ liệu theo Privacy Level của từng nguồn.
4. Xác nhận và mở lại để kiểm tra.

Trong Excel:

1. Chọn **Data → Get Data → Query Options**.
2. Chọn **Global** hoặc **Current Workbook → Privacy**.
3. Chọn tùy chọn kết hợp theo Privacy Level của từng nguồn.
4. Xác nhận và kiểm tra lại.

Tên mục có thể khác nhẹ theo phiên bản. Phạm vi Global ảnh hưởng nhiều query của người dùng; phạm vi Current file/workbook chỉ áp dụng cho file hiện tại. Tùy chọn mặc định là kết hợp dữ liệu theo Privacy Level đã đặt cho từng nguồn/file. Tên lựa chọn cụ thể có thể khác giữa phạm vi Global và Current file/workbook; hãy giữ chế độ thực thi privacy level theo chính sách của tổ chức.

### 5.4. Không nhầm None với Ignore Privacy Levels

Hai lựa chọn khác nhau:

- **None:** mức riêng tư của một nguồn cụ thể không được thiết lập.
- **Ignore Privacy Levels / Fast Combine:** ứng dụng bỏ qua các mức riêng tư khi kết hợp dữ liệu.

Fast Combine không chỉ đổi một nguồn thành Public. Nó bỏ qua lớp kiểm soát riêng tư khi kết hợp và có thể khiến dữ liệu nhạy cảm bị gửi đến nguồn không được phép.

Không bật tùy chọn Ignore chỉ để làm mất Formula.Firewall. Chỉ cân nhắc trong môi trường thử nghiệm hoặc tình huống được tổ chức phê duyệt sau khi đánh giá luồng dữ liệu và rủi ro.

## 6. Thiết lập trong Power Query Online và Power BI Service

### 6.1. Privacy Level của connection trong Power Query Online

Với các trải nghiệm Power Query Online có hỗ trợ privacy level:

1. Mở **Manage connections** trong Power Query Online hoặc phần quản lý kết nối của dịch vụ.
2. Chọn connection cần chỉnh.
3. Mở Settings/Edit.
4. Chọn Privacy Level phù hợp trong phần General.
5. Lưu thay đổi; một số luồng có thể yêu cầu nhập lại credentials.
6. Mở lại connection để xác minh.

Mức riêng tư gắn với connection và trải nghiệm sản phẩm cụ thể. Không áp dụng máy móc đường dẫn giao diện Desktop cho mọi loại dataflow hoặc connector trực tuyến.

### 6.2. Tùy chọn kết hợp trong project

Một số trải nghiệm Power Query Online có tùy chọn **Home → Options → Project → Privacy → Allow combining data from multiple sources**.

Bật tùy chọn này có thể cho phép kết hợp nhiều nguồn trong project và có thể làm lộ dữ liệu nhạy cảm nếu thiết kế query không an toàn. Chỉ thay đổi khi chính sách tổ chức cho phép và người phụ trách đã hiểu nguồn nào có thể nhận dữ liệu.

### 6.3. Kiểm tra lại khi publish và refresh trên Service

Thiết lập trong Power BI Desktop không thay thế cấu hình connection/gateway trên môi trường dịch vụ. Khi publish:

- Xác nhận credentials của từng nguồn.
- Xác nhận privacy level của cloud connection hoặc gateway connection.
- Xác nhận tài khoản refresh có quyền đọc từng nguồn.
- Chạy thử refresh trên Service.
- Kiểm tra trạng thái và lỗi trong refresh history.

Microsoft lưu ý tùy chọn Ignore Privacy Levels của Desktop không áp dụng cho semantic model theo cách người dùng có thể suy ra từ file PBIX; không dựa vào Fast Combine của Desktop để bảo đảm hành vi sau khi publish. Hãy cấu hình và kiểm thử trên đúng môi trường đích.

### 6.4. Trải nghiệm sản phẩm có thể khác nhau

Power Query trong Excel, Power BI Desktop, Power Query Online và các loại dataflow không phải lúc nào cũng có cùng giao diện hoặc cùng khả năng cấu hình. Một số trải nghiệm Power Platform dataflow không cung cấp privacy level theo cùng cách. Hãy kiểm tra đúng loại sản phẩm, connection và gateway đang triển khai.

## 7. Thực hành: kết hợp tệp bán hàng nội bộ với bảng tham chiếu công khai

### 7.1. Nguồn nội bộ

Giả sử workbook `InternalSales.xlsx` có bảng `Sales`:

| order_id | category_code | amount_vnd |
|---|---|---:|
| I001 | A | 1.000.000 |
| I002 | B | 500.000 |
| I003 | A | 750.000 |

Đây là dữ liệu giao dịch nội bộ. Đặt mức Private nếu nội dung được tổ chức phân loại là mật; nếu chỉ dành cho nhóm nhân viên đáng tin cậy và được phép chia sẻ nội bộ, phân loại Organizational theo chính sách.

Query `qInternalSales` chỉ truy cập workbook nội bộ:

~~~powerquery
let
    Source = Excel.Workbook(
        File.Contents("C:\BI\InternalSales.xlsx"),
        null,
        true
    ),
    SalesTable = Source{[Item = "Sales", Kind = "Table"]}[Data],
    Typed = Table.TransformColumnTypes(
        SalesTable,
        {
            {"order_id", type text},
            {"category_code", type text},
            {"amount_vnd", Int64.Type}
        }
    )
in
    Typed
~~~

Đường dẫn là ví dụ. Thay bằng đường dẫn được quản lý trong môi trường của bạn. Không đưa workbook có dữ liệu thật vào thư mục công khai.

### 7.2. Nguồn trực tuyến công khai

Giả sử tổ chức đã xác nhận một CSV công khai có schema `category_code, category_name`. URL dưới đây là placeholder, cần thay bằng endpoint thực tế đã được phê duyệt.

Nội dung tham chiếu giả định:

~~~csv
category_code,category_name
A,Electronics
B,Home
C,Services
~~~

Query `qPublicCategory`:

~~~powerquery
let
    Source = Csv.Document(
        Web.Contents(
            "https://public.example.org/reference/category-map.csv"
        ),
        [
            Delimiter = ",",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    Headers = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    Typed = Table.TransformColumnTypes(
        Headers,
        {
            {"category_code", type text},
            {"category_name", type text}
        }
    )
in
    Typed
~~~

Chỉ đặt nguồn này là Public khi nội dung thực sự công khai và được phép sử dụng. Nếu endpoint yêu cầu token hoặc cung cấp nội dung theo hợp đồng, phân loại theo mức Organizational/Private tương ứng.

### 7.3. Merge hai query đã staging

Tạo query `qSalesEnriched` chỉ tham chiếu hai query staging:

~~~powerquery
let
    Sales = qInternalSales,
    Category = qPublicCategory,
    Merged = Table.NestedJoin(
        Sales,
        {"category_code"},
        Category,
        {"category_code"},
        "Category",
        JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(
        Merged,
        "Category",
        {"category_name"},
        {"category_name"}
    )
in
    Expanded
~~~

Kết quả mong đợi:

| order_id | category_code | amount_vnd | category_name |
|---|---|---:|---|
| I001 | A | 1.000.000 | Electronics |
| I002 | B | 500.000 | Home |
| I003 | A | 750.000 | Electronics |

Tổng amount là **2.250.000 VND**, có 3 đơn. Đây là phép kết hợp để bổ sung nhãn tham chiếu. Dữ liệu giao dịch được đọc từ workbook nội bộ; bảng danh mục công khai được đọc độc lập.

### 7.4. Vì sao không gửi mã nội bộ sang URL công khai?

Không viết query tạo URL như sau nếu mã là dữ liệu nội bộ:

~~~powerquery
Web.Contents(
    "https://public.example.org/lookup?order_id=" & [order_id]
)
~~~

Đoạn trên có thể gửi order_id đến website. Nếu order_id hoặc giá trị khác là thông tin cần bảo vệ, đây là luồng dữ liệu không phù hợp.

Nếu cần tra cứu theo mã nội bộ, dùng nguồn dịch vụ đã được tổ chức phê duyệt, có hợp đồng bảo mật và mức riêng tư tương ứng. Nếu dữ liệu tham chiếu công khai có thể tải toàn bộ, hãy tải độc lập rồi Merge tại Power Query thay vì gửi từng mã nội bộ ra Internet.

### 7.5. Kiểm tra privacy level trước khi refresh

Trong ví dụ:

- InternalSales.xlsx: Private hoặc Organizational theo phân loại thực tế.
- Public category map: Public.
- Query kết hợp: chỉ Merge dữ liệu đã được đọc và chuẩn hóa.
- Không dùng cột giao dịch nội bộ để tạo URL, tham số API hoặc bộ lọc gửi đến website.

Firewall có thể buffer dữ liệu hoặc yêu cầu cấu trúc query khác tùy connector và cách đánh giá. Hãy chạy thử và xác minh luồng dữ liệu; ví dụ này không phải cam kết rằng mọi connector sẽ có cùng kế hoạch thực thi.

## 8. Tổ chức query để dễ kiểm soát

### 8.1. Tách query nguồn

Nên có query staging riêng cho từng nguồn:

- `qInternalSales_Raw`: chỉ đọc tệp nội bộ.
- `qInternalSales_Staged`: chuẩn hóa nội bộ, giữ source metadata.
- `qPublicCategory_Raw`: chỉ đọc nguồn trực tuyến công khai.
- `qPublicCategory_Staged`: chuẩn hóa bảng tham chiếu.
- `qSalesEnriched`: kết hợp các query staging.
- `qPrivacyExceptions`: theo dõi các nguồn chưa được phân loại hoặc lỗi kết hợp.

Không đặt nhiều nguồn vào một query dài khó xác định ranh giới. Tách theo nguồn giúp dễ rà soát credentials, privacy level, query folding và lỗi refresh.

### 8.2. Giữ cột cần thiết trước khi kết hợp

Nếu query cuối chỉ cần category_code, category_name và amount_vnd, không cần đưa email, số điện thoại hoặc ghi chú khách hàng vào phép Merge.

Giảm số cột nhạy cảm trong query downstream giúp giảm nguy cơ vô tình dùng chúng trong bộ lọc hoặc tham số của nguồn khác. Đây là biện pháp tối thiểu hóa dữ liệu, không thay thế Privacy Level.

### 8.3. Tránh dùng dữ liệu Private làm tham số của nguồn Public

Các mẫu cần rà soát kỹ:

- Dùng danh sách customer_id để tạo query string gửi tới website.
- Dùng giá trị từ workbook nội bộ để tạo đường dẫn file trên dịch vụ bên ngoài.
- Truyền danh sách mã sản phẩm chưa công bố làm bộ lọc API công khai.
- Gửi thông tin giao dịch làm tham số tìm kiếm của dịch vụ Internet.

Nếu cần lọc nguồn ngoài, dùng tham số công khai, giá trị cấu hình không nhạy cảm hoặc dịch vụ nội bộ đã được phê duyệt.

### 8.4. Tách staging không phải cách vượt Firewall

Tạo query riêng là cách làm rõ dependency và có thể giúp Power Query phân vùng/buffer đúng. Nó không làm một nguồn Private trở thành Public và không cho phép gửi dữ liệu nhạy cảm ra ngoài.

Nếu query vẫn bị chặn, hãy kiểm tra mức riêng tư, thông điệp lỗi, bước truy cập nguồn và phiên bản Power Query đang dùng.

## 9. Hiểu thay đổi về Data Privacy Firewall trong Power BI Desktop

Power Query có thể phân vùng các bước query để kiểm soát việc tham chiếu query khác và truy cập nguồn trực tiếp. Hành vi cụ thể đã có thay đổi theo phiên bản sản phẩm.

### 9.1. Power BI Desktop từ phiên bản tháng 7/2026

Từ bản Power BI Desktop tháng 7/2026, có thiết lập trong **File → Options and settings → Options → Global → Preview features**:

**Allow data privacy firewall partitions that reference other partitions to also access data sources**

Thiết lập này cho phép một số partition vừa tham chiếu partition khác vừa truy cập nguồn dữ liệu khi privacy level của các nguồn tương thích. Trong các phiên bản mới có thiết lập này bật mặc định theo tài liệu Microsoft.

### 9.2. Thiết lập mới không tắt Privacy Firewall

Ngay cả khi bật tùy chọn trên:

- Privacy Level của từng nguồn vẫn được đánh giá.
- Các tổ hợp không tương thích vẫn có thể bị chặn.
- Tổ chức vẫn có thể yêu cầu cách ly chặt hơn.
- Không được coi thiết lập này là quyền gửi dữ liệu Private sang Public.

### 9.3. Phiên bản cũ có thể báo lỗi với cấu trúc query khác

Trong các phiên bản cũ hoặc khi thiết lập trên bị tắt, một query vừa tham chiếu query khác vừa truy cập trực tiếp một nguồn có thể báo:

~~~text
references other queries or steps, so it may not directly access a data source
~~~

Các bước xử lý phù hợp có thể gồm tách query staging, đưa logic truy cập nguồn về query nguồn riêng hoặc điều chỉnh cấu trúc theo hướng dẫn của phiên bản đang dùng. Không tự động tắt Firewall để loại bỏ thông báo.

### 9.4. Kiểm tra phiên bản trước khi áp dụng hướng dẫn

Khi đọc hướng dẫn trên Internet, xem ngày cập nhật và phiên bản Power BI Desktop. Một workaround từng cần thiết có thể không còn cần trong bản mới; ngược lại, môi trường Excel hoặc Power Query Online có thể có hành vi khác Desktop.

## 10. Hiệu năng và buffering khi kết hợp các nguồn

### 10.1. Vì sao kết hợp nguồn có thể chậm hơn?

Khi các nguồn có mức riêng tư khác nhau, Power Query có thể phải buffer dữ liệu qua ranh giới riêng tư. Điều này có thể:

- Tăng lượng dữ liệu cần giữ trong bộ nhớ.
- Giảm khả năng query folding.
- Làm tăng thời gian refresh.
- Tăng số lần đọc nguồn trong quá trình phân tích quyền riêng tư hoặc preview.

Đây là chi phí của việc cách ly dữ liệu. Không nên đánh đổi kiểm soát dữ liệu chỉ để giảm vài giây refresh khi nguồn có thông tin nhạy cảm.

### 10.2. Giảm dữ liệu trước khi kết hợp

Có thể tối ưu mà vẫn giữ Privacy Level:

- Chỉ chọn cột cần thiết.
- Lọc theo điều kiện không nhạy cảm và được phép.
- Chuẩn hóa kiểu dữ liệu ở query nguồn.
- Giảm số dòng ở nguồn theo yêu cầu nghiệp vụ hợp lệ.
- Tải bảng tham chiếu công khai một lần nếu quy trình cho phép.
- Tránh gọi cùng một endpoint nhiều lần trong các query không cần thiết.
- Dùng staging query và theo dõi thời gian refresh.

### 10.3. Table.Buffer không phải biện pháp bảo mật

`Table.Buffer` có thể buộc Power Query materialize một bảng trong bộ nhớ và làm thay đổi hành vi folding trong một số tình huống. Tuy nhiên:

- Nó không đổi Privacy Level của nguồn.
- Nó không cấp quyền truy cập.
- Nó không bảo đảm dữ liệu nhạy cảm không bị gửi ra ngoài.
- Nó có thể làm tăng bộ nhớ và thời gian xử lý.
- Nó có thể ngăn các phép biến đổi được fold về nguồn.

Không thêm `Table.Buffer` như phản xạ đầu tiên khi gặp Formula.Firewall. Trước hết hãy xác định luồng dữ liệu và nguyên nhân lỗi. Chỉ dùng buffering khi hiểu rõ tác động và đã đo hiệu năng.

### 10.4. Không nhầm hiệu năng với an toàn

Một query chạy nhanh hơn sau khi bỏ qua Privacy Level không chứng minh query an toàn hơn hoặc tốt hơn. Đánh giá thay đổi phải bao gồm:

- Kết quả nghiệp vụ có còn đúng không?
- Dữ liệu nào được gửi đến nguồn nào?
- Mức riêng tư có còn được thực thi không?
- Thời gian refresh thay đổi ra sao?
- Quy trình có hoạt động giống nhau trên môi trường publish không?

## 11. Chẩn đoán lỗi Formula.Firewall

Khi refresh lỗi, thực hiện theo thứ tự:

### Bước 1 — Xác định query và bước lỗi

Đọc đầy đủ thông báo. Ghi lại:

- Tên query.
- Tên step.
- Loại lỗi Formula.Firewall hay lỗi credentials.
- Nguồn dữ liệu liên quan.
- Thao tác vừa thêm trước khi lỗi xuất hiện.

Không sửa ngẫu nhiên nhiều bước trước khi biết lỗi nằm ở đâu.

### Bước 2 — Kiểm tra tất cả nguồn dữ liệu

Mở Data Source Settings và xác định:

- Query đang sử dụng những nguồn nào?
- Nguồn nào là file local, SharePoint, SQL, Web hoặc API?
- Nguồn nào chưa có Privacy Level?
- Mức hiện tại có đúng phân loại dữ liệu không?
- Credentials còn hợp lệ không?

Nếu một nguồn chưa được phân loại, hỏi owner dữ liệu trước khi chọn mức.

### Bước 3 — Kiểm tra luồng dữ liệu và query folding

Xem query có:

- Dùng giá trị từ một nguồn để tạo URL hoặc SQL statement cho nguồn khác không?
- Merge hai nguồn trong cùng một bước có thể fold không?
- Tham chiếu query khác rồi truy cập nguồn trực tiếp không?
- Gửi khóa nội bộ hoặc bộ lọc nhạy cảm sang endpoint bên ngoài không?

Đây là bước quan trọng nhất để xác định rủi ro thực sự.

### Bước 4 — Tách query nguồn và query kết hợp

Nếu cấu trúc đang khó kiểm tra:

1. Tạo query staging chỉ đọc nguồn nội bộ.
2. Tạo query staging chỉ đọc nguồn trực tuyến.
3. Chuẩn hóa schema riêng.
4. Tạo query kết hợp chỉ tham chiếu các staging query.
5. Kiểm thử lại trên bản sao.

Kiểm tra tài liệu phiên bản nếu dùng Power BI Desktop mới có tùy chọn partition mới từ tháng 7/2026.

### Bước 5 — Xác minh privacy level và thử lại

Chọn mức theo phân loại đã duyệt. Refresh lại và xác nhận kết quả. Không hạ Private xuống Organizational hoặc Public chỉ vì muốn cho phép query fold.

### Bước 6 — Kiểm tra môi trường đích

Nếu Desktop chạy thành công nhưng Service thất bại, kiểm tra credentials, gateway, connection privacy level và refresh history trên Service. Không giả định cấu hình local được mang nguyên sang môi trường dịch vụ.

## 12. Các lỗi thường gặp và cách xử lý

| Lỗi/tình huống | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Formula.Firewall: privacy levels cannot be used together | Cách kết hợp có thể truyền dữ liệu qua vùng riêng tư không tương thích | Rà soát phân loại nguồn, folding và cấu trúc query |
| Formula.Firewall: references other queries or steps | Query tham chiếu query khác và truy cập trực tiếp nguồn theo quy tắc partition hiện tại | Tách staging hoặc kiểm tra tùy chọn/phiên bản Desktop |
| Một nguồn chưa có privacy level | Chưa khai báo mức riêng tư | Xác nhận với owner và đặt mức đúng |
| Refresh Desktop được nhưng Service lỗi | Credentials, gateway hoặc connection setting khác | Cấu hình và kiểm tra trên Service |
| Refresh chậm sau khi bật privacy | Buffering hoặc mất query folding | Giảm cột/dòng, tối ưu staging, đo lại |
| Merge với Web làm lộ mã nội bộ trong URL | Query truyền giá trị nguồn nội bộ tới endpoint | Dừng thiết kế đó; dùng nguồn được phê duyệt hoặc tải bảng công khai độc lập |
| Bật Fast Combine thì hết lỗi | Privacy Firewall bị bỏ qua | Khôi phục kiểm soát và sửa luồng dữ liệu theo chính sách |

### 12.1. Không phải mọi lỗi refresh đều là Formula.Firewall

Lỗi đăng nhập, token hết hạn, đường dẫn tệp sai, gateway offline hoặc schema thay đổi có thể có thông báo khác. Không thay Privacy Level để xử lý lỗi credentials hoặc đường dẫn.

### 12.2. Không chọn mức riêng tư theo mục tiêu “cho chạy được”

Nếu một nguồn chứa dữ liệu khách hàng mà bị đặt Public, query có thể chạy nhưng phân loại dữ liệu sai. Đó là lỗi kiểm soát nghiêm trọng. Mức riêng tư phải phản ánh đúng dữ liệu, không phản ánh mức dễ dàng khi refresh.

## 13. Quản trị và bàn giao quy tắc riêng tư

Với báo cáo được nhiều người sử dụng, nên có bảng quản lý nguồn:

| Trường cấu hình | Nội dung cần ghi |
|---|---|
| source_name | Tên nguồn dữ liệu |
| owner | Chủ sở hữu dữ liệu |
| connector | File, SharePoint, SQL, Web, API |
| data_classification | Public, Internal, Confidential hoặc nhãn nội bộ |
| privacy_level | Private, Organizational, Public hoặc None được phê duyệt |
| credentials_owner | Tài khoản/nhóm chịu trách nhiệm kết nối |
| allowed_combination | Nguồn nào được phép kết hợp |
| destination | Workbook, semantic model hoặc dịch vụ đích |
| review_date | Ngày rà soát gần nhất |

### 13.1. Phân loại nguồn trước khi viết query

Không để người lập báo cáo tự đoán mức riêng tư. Owner dữ liệu hoặc bộ phận được giao trách nhiệm phân loại nên xác nhận:

- Nội dung có dữ liệu cá nhân hay bí mật thương mại không?
- Ai được phép xem nguồn?
- Nguồn có thực sự công khai không?
- Có hợp đồng hoặc điều khoản hạn chế sử dụng không?
- Có được phép truyền giá trị từ nguồn này sang nguồn khác không?

### 13.2. Kiểm tra khi có thay đổi

Rà soát lại khi:

- Nguồn chuyển từ local sang SharePoint hoặc cloud.
- Workbook bắt đầu chứa thêm thông tin khách hàng.
- API đổi endpoint hoặc yêu cầu token.
- Bảng tham chiếu công khai được thay bằng dịch vụ đối tác.
- Query thêm Merge, dynamic URL hoặc filter lấy từ nguồn khác.
- Báo cáo chuyển từ Desktop sang Service hoặc gateway mới.

### 13.3. Ghi nhận ngoại lệ

Nếu tổ chức phê duyệt một nguồn dùng None hoặc cho phép bỏ qua Privacy Level trong môi trường cụ thể, ghi lại:

- Người phê duyệt.
- Phạm vi áp dụng.
- Lý do.
- Các nguồn và dữ liệu được phép kết hợp.
- Thời hạn rà soát.
- Điều kiện khôi phục thiết lập an toàn.

Không dùng thiết lập thử nghiệm như mặc định cho workbook sản xuất.

## 14. Bài tập thực hành

Dùng tình huống InternalSales.xlsx và bảng category-map.csv ở mục 7. Workbook nội bộ chứa giao dịch; bảng danh mục trên Internet là dữ liệu công khai đã được phê duyệt.

### Bài 1 — Phân loại nguồn

Chọn Privacy Level phù hợp và giải thích cho các nguồn:

1. Workbook có dữ liệu đơn hàng và khách hàng.
2. Danh mục sản phẩm trên SharePoint nội bộ, chỉ nhóm BI truy cập.
3. CSV trên cổng dữ liệu mở.
4. API của đối tác yêu cầu token và cung cấp dữ liệu theo hợp đồng.
5. Workbook chỉ chứa bản sao của một bảng công khai.

### Bài 2 — Phân biệt ba lớp kiểm soát

1. Credentials giải quyết câu hỏi nào?
2. Quyền truy cập nguồn giải quyết câu hỏi nào?
3. Privacy Level giải quyết câu hỏi nào?
4. Đặt nguồn là Public có làm dữ liệu tự động công khai cho mọi người không?
5. Đặt nguồn là Private có tự thay đổi quyền chia sẻ workbook không?

### Bài 3 — Hiểu Firewall

1. Query folding là gì?
2. Vì sao dữ liệu từ workbook nội bộ có thể bị gửi sang nguồn trực tuyến?
3. Data Privacy Firewall giúp ngăn rủi ro nào?
4. Formula.Firewall có luôn có nghĩa dữ liệu đã bị rò rỉ không?
5. Vì sao cần kiểm tra cả cấu trúc query và Privacy Level?

### Bài 4 — Thiết kế query

1. Viết sơ đồ ba query staging/kết hợp cho tình huống bán hàng.
2. Query nào chỉ truy cập workbook nội bộ?
3. Query nào chỉ truy cập dữ liệu công khai?
4. Query nào thực hiện Merge?
5. Vì sao không truyền order_id nội bộ vào URL công khai?

### Bài 5 — Chẩn đoán lỗi

Một query Merge workbook Private với nguồn SQL Organizational và báo lỗi privacy levels cannot be used together.

1. Những bước kiểm tra nào cần làm?
2. Vì sao không nên đổi workbook thành Public?
3. Khi nào có thể cần buffer dữ liệu?
4. Nếu cần gửi điều kiện lọc sang SQL, ai phải xác nhận tính hợp lệ của luồng dữ liệu?

### Bài 6 — Desktop và Service

1. Nêu đường dẫn đặt Privacy Level trong Power BI Desktop.
2. Nêu đường dẫn đặt Privacy Level trong Excel.
3. Sau khi publish, cần kiểm tra gì trên Service?
4. Vì sao không dựa vào Fast Combine của Desktop để kết luận Service sẽ có cùng hành vi?

### Bài 7 — Đánh giá Fast Combine

Một báo cáo chạy chậm và người lập query đề xuất chọn Ignore the Privacy Levels.

1. Fast Combine làm thay đổi điều gì?
2. Rủi ro nếu workbook có dữ liệu khách hàng là gì?
3. Nêu ít nhất ba cách tối ưu trước khi xem xét thay đổi kiểm soát riêng tư.
4. Trường hợp nào cần owner hoặc bộ phận bảo mật phê duyệt?

### Bài 8 — Thiết kế checklist nghiệm thu

Tạo checklist trước khi refresh báo cáo có cả nguồn nội bộ và trực tuyến. Checklist cần có phân loại nguồn, credentials, Privacy Level, luồng dữ liệu, query folding, lỗi Firewall, kiểm tra đầu ra và xác nhận trên môi trường đích.

## 15. Gợi ý tự đối chiếu

### Bài 1

- Workbook đơn hàng và khách hàng: Private nếu chứa dữ liệu mật; Organizational nếu chỉ là dữ liệu được phép chia sẻ trong nhóm tin cậy theo chính sách.
- SharePoint nội bộ: Organizational.
- CSV cổng dữ liệu mở: Public.
- API đối tác có token: Organizational hoặc Private theo hợp đồng và nội dung.
- Workbook sao chép dữ liệu công khai: Public nếu nội dung thực sự không chứa dữ liệu bổ sung nhạy cảm.

### Bài 2

Credentials xác định tài khoản được dùng để kết nối. Quyền nguồn xác định tài khoản/người dùng có được phép đọc hoặc ghi nguồn không. Privacy Level xác định mức cách ly dữ liệu khi kết hợp nguồn. Public không tự mở quyền truy cập của nguồn; Private không thay đổi ACL hoặc quyền chia sẻ workbook.

### Bài 3

Query folding chuyển một số phép biến đổi M thành thao tác tại nguồn. Khi fold, Power Query có thể gửi điều kiện hoặc dữ liệu lấy từ nguồn khác đến dịch vụ đích. Firewall kiểm soát nguy cơ truyền dữ liệu ngoài vùng tin cậy. Formula.Firewall thường là cơ chế chặn/cảnh báo, không phải bằng chứng đã xảy ra rò rỉ. Cần xem cả privacy level và dependency/partition của query.

### Bài 4

- qInternalSales: chỉ đọc workbook nội bộ.
- qPublicCategory: chỉ đọc CSV công khai.
- qSalesEnriched: tham chiếu hai query trên và Merge theo category_code.
- Không truyền order_id ra URL vì đây là dữ liệu giao dịch nội bộ; nếu endpoint công khai nhận giá trị đó, thông tin có thể rời khỏi vùng tin cậy.

### Bài 5

Xác định nguồn và bước lỗi, xem query folding, kiểm tra mức riêng tư và luồng dữ liệu. Không đổi workbook Private thành Public vì sẽ phân loại sai nội dung. Buffer có thể cần khi Power Query phải cách ly dữ liệu qua partition, nhưng có chi phí bộ nhớ và không thay thế privacy level. Owner dữ liệu và bộ phận bảo mật phải xác nhận việc truyền bộ lọc sang SQL có nằm trong phạm vi được phép.

### Bài 6

Power BI Desktop: File → Options and settings → Data source settings → Edit Permissions. Excel: Data → Get Data → Data Source Settings → Edit Permissions. Sau publish, kiểm tra credentials, gateway/cloud connection, privacy level và refresh history. Fast Combine của Desktop không phải bằng chứng về thiết lập hoặc hành vi của semantic model trên Service.

### Bài 7

Fast Combine bỏ qua các mức riêng tư khi kết hợp, có thể cho phép dữ liệu nhạy cảm đi tới nguồn không được phép. Trước tiên tối ưu cột/dòng, giảm số lần gọi nguồn, tách staging, kiểm tra query folding và đo refresh. Chỉ xem xét thay đổi kiểm soát khi có đánh giá và phê duyệt của owner/bộ phận bảo mật trong phạm vi cụ thể.

### Bài 8

Checklist nên xác nhận:

- Từng nguồn có owner và phân loại dữ liệu.
- Privacy Level đúng với nội dung và đối tượng được phép xem.
- Credentials và quyền truy cập còn hiệu lực.
- Không gửi khóa hoặc dữ liệu Private tới endpoint Public.
- Query folding và các bước Merge được rà soát.
- Không bật Ignore Privacy Levels nếu chưa có phê duyệt.
- Unknown source hoặc nguồn chưa phân loại được cách ly.
- Số dòng, tổng tiền, số đơn và các KPI đối soát được.
- Refresh Desktop và Service đều được kiểm tra.
- Có người chịu trách nhiệm, thời điểm refresh và log lỗi.

## Ghi nhớ để áp dụng

Privacy Level là một phần của thiết kế luồng dữ liệu trong Power Query. Hãy phân loại nguồn theo nội dung và phạm vi tin cậy, tách query staging theo nguồn, kiểm tra query folding và để Data Privacy Firewall kiểm soát việc trao đổi dữ liệu.

Trước khi kết hợp tệp nội bộ với nguồn trực tuyến, hãy xác nhận: **nguồn nào chứa dữ liệu nhạy cảm? Nguồn nào thực sự công khai? Giá trị nào có thể được gửi sang endpoint khác? Query folding có thể chuyển điều kiện hoặc dữ liệu đi đâu? Cấu hình Desktop có được tái xác nhận trên Service không?**

Không dùng Fast Combine hoặc mức Public để làm mất lỗi khi chưa hiểu nguyên nhân. Một lần refresh chỉ được xem là đạt khi dữ liệu đúng, nguồn được phân loại đúng và luồng dữ liệu phù hợp với chính sách của tổ chức.

## Tài liệu tham khảo

- [Microsoft Learn — Privacy levels in Power Query](https://learn.microsoft.com/power-query/privacy-levels)
- [Microsoft Learn — Behind the scenes of the Data Privacy Firewall](https://learn.microsoft.com/power-query/dataprivacyfirewall)
- [Microsoft Learn — Query evaluation and query folding](https://learn.microsoft.com/power-query/power-query-folding)
- [Microsoft Learn — Allow data privacy firewall partitions that reference other partitions to also access data sources](https://learn.microsoft.com/power-bi/connect-data/desktop-data-privacy-firewall-partitions)
- [Microsoft Support — Set privacy levels (Power Query)](https://support.microsoft.com/en-us/excel/set-privacy-levels-power-query)
